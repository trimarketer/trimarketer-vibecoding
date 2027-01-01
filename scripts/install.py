#!/usr/bin/env python3
"""
Zero-dependency, ownership-tracked, transactional multi-platform installer for
trimarketer.vibecoding (v2.3.1).

Supports Antigravity, Claude Code, and OpenAI Codex CLI across global and project scopes:
- Tracks managed files (SHA-256) and symlinks in `.trimarketer-vibecoding-manifest.json`
  (with seamless SHA-256 recognition of unmodified v2.3.0 files).
- Preserves custom user files inside skill directories, refuses to clobber user-edited
  or unowned files/directories, updates/removes only the managed hook handler inside
  shared PreToolUse groups, and validates Markdown fences strictly.
- Performs full preflight across all selected targets before mutating disk, writes files
  atomically (`os.replace`), and rolls back all changes if any mid-flight error occurs.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shlex
import sys
from dataclasses import dataclass
from typing import Union

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLER_VERSION = "2.3.1"
SKILL_NAMES = ("trimarketer-build", "trimarketer-verify-setup", "trimarketer-harden")
HOOK_FILENAME = "trimarketer-protect-secrets.py"
MANIFEST_FILENAME = ".trimarketer-vibecoding-manifest.json"
MARKER_START = "<!-- trimarketer-vibecoding:start -->"
MARKER_END = "<!-- trimarketer-vibecoding:end -->"

CLAUDE_MATCHER = "Read|Write|Edit|MultiEdit|NotebookEdit|Bash"
CODEX_MATCHER = "Bash|apply_patch|Read|Write|Edit"

REQUIRED_CLAUDE_TOOLS = ("Read", "Write", "Edit", "MultiEdit", "Bash")
REQUIRED_CODEX_TOOLS = ("Bash", "apply_patch", "Read", "Write", "Edit")

# Official SHA-256 digests of unmodified v2.3.0 (commit 0e144ef) installed artifacts
# so upgrading from v2.3.0 (which had no ownership manifest yet) works seamlessly
# without ever trusting arbitrary user files that happen to share the same filename.
LEGACY_V230_DIGESTS = frozenset(
    {
        "cbb653bffacb9e609810aa5e2c001dc0d4939f12df1ed7c998a81b821e98403c",
        "8cc2f1b74b0c6725cae9a818efc90ab8515d8de820d7c2b4de3930db00a9cc77",
        "aa586c4d89f6d660693aaefb9432c7f8c0b4cf69ad9c8b11b3309f6506a4b7af",
        "a833ed15b407c26d44513f573f10a20efe192bbcc031bb4fbea59b49f4594d02",
        "34bef6be019a2523c9256aa88812d3cfb0f26729f7724714b3fc1bf3a37cb34c",
        "0ac37c3717d47a5bd3795cb0365b241d0a89799615c4b79fd7dd08d6e54ff71c",
        "6e1b59dfebd231ff14f4dcff0042219f33c1230758bcca326dd8eaddadfc4825",
        "a65b8df5ab113bdfca0609a3605738d9afdfee5df0b59ae6a6d87a644dcb0056",
        "1399b83f6dec65463f4adc8c669b1e5a50baa0d2f936b8d10ade828f03aa4d54",
        "cfecf8ac4d3b1e3050cfe2fb8ad5e42b8e0407b9af24a8bdabb3df662768227d",
        "9890c9d79d13a6c3ad8e72007bd20a5a64e7c55005c2a5fa42d95ea98f6c749d",
    }
)


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return _sha256_bytes(f.read())


def _collect_current_repo_digests() -> set[str]:
    digests: set[str] = set()
    rel_candidates = [
        os.path.join("hooks", "protect-secrets.py"),
        os.path.join("adapters", "claude", "agents", "trimarketer-verifier.md"),
        os.path.join("adapters", "codex", "agents", "trimarketer-verifier.toml"),
    ]
    for skill in SKILL_NAMES:
        skill_root = os.path.join(REPO_ROOT, "skills", skill)
        for dirpath, _, filenames in os.walk(skill_root):
            for fn in filenames:
                if fn == ".DS_Store" or fn.endswith(".pyc"):
                    continue
                rel_candidates.append(os.path.relpath(os.path.join(dirpath, fn), REPO_ROOT))
    for rel in rel_candidates:
        full = os.path.join(REPO_ROOT, rel)
        if os.path.isfile(full):
            digests.add(_sha256_file(full))
    return digests


def _log(msg: str, dry_run: bool = False) -> None:
    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}{msg}")


def _check_writable_destination(path: str) -> None:
    """Verify the nearest existing ancestor directory is writable before mutating disk."""
    cur = os.path.abspath(path)
    if os.path.exists(cur) and not os.path.islink(cur):
        if not os.access(cur, os.W_OK):
            raise ValueError(f"Destination '{cur}' is not writable (permission denied).")
        return
    parent = os.path.dirname(cur)
    while parent and not os.path.exists(parent):
        nxt = os.path.dirname(parent)
        if nxt == parent:
            break
        parent = nxt
    if parent and os.path.exists(parent) and not os.access(parent, os.W_OK):
        raise ValueError(
            f"Parent directory '{parent}' for '{path}' is not writable (permission denied)."
        )


def _load_json_object_strict(path: str) -> dict:
    if not os.path.exists(path):
        if os.path.islink(path):
            raise ValueError(f"Broken symlink at JSON config path '{path}'.")
        return {}
    if os.path.isdir(path):
        raise ValueError(f"Expected JSON file at '{path}', found a directory.")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise ValueError(f"Invalid JSON in existing file '{path}': {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected top-level JSON object in '{path}'")
    return data


def _load_manifest(manifest_path: str) -> dict:
    if not os.path.exists(manifest_path):
        return {"schema": 1, "files": {}, "symlinks": {}, "created_dirs": []}
    data = _load_json_object_strict(manifest_path)
    files = data.get("files")
    symlinks = data.get("symlinks")
    created_dirs = data.get("created_dirs")
    if not isinstance(files, dict) or not isinstance(symlinks, dict):
        raise ValueError(f"Corrupted ownership manifest '{manifest_path}'.")
    return {
        "schema": 1,
        "files": {os.path.abspath(k): str(v) for k, v in files.items()},
        "symlinks": {os.path.abspath(k): str(v) for k, v in symlinks.items()},
        "created_dirs": [os.path.abspath(d) for d in (created_dirs if isinstance(created_dirs, list) else [])],
    }


def _verify_file_ownership(
    dst_path: str,
    manifest: dict,
    known_official_digests: set[str],
    action_label: str,
) -> bool:
    """
    Return True if `dst_path` exists and is safely owned by trimarketer.vibecoding,
    False if `dst_path` does not exist yet.
    Raise ValueError if `dst_path` exists with unowned content, local user edits, or wrong file type.
    """
    abs_dst = os.path.abspath(dst_path)
    if not os.path.lexists(abs_dst):
        return False
    if os.path.islink(abs_dst) or os.path.isdir(abs_dst):
        raise ValueError(
            f"Conflict during {action_label}: '{abs_dst}' is a symlink or directory where a managed file is expected. "
            "Move or back it up manually before retrying."
        )

    cur_sha = _sha256_file(abs_dst)
    recorded_sha = manifest["files"].get(abs_dst)
    if recorded_sha is not None:
        if cur_sha == recorded_sha or cur_sha in known_official_digests:
            return True
        raise ValueError(
            f"Conflict during {action_label}: managed file '{abs_dst}' has local user modifications. "
            "Back up or revert your changes before running install.py."
        )

    if cur_sha in known_official_digests:
        return True

    raise ValueError(
        f"Conflict during {action_label}: refusing to overwrite or delete unowned existing file '{abs_dst}'. "
        "Move or rename the conflicting file first."
    )


def _is_managed_handler(handler: object, expected_script_tokens: set[str]) -> bool:
    """
    Identify a PreToolUse command handler owned by trimarketer.vibecoding by parsing its command
    tokens rather than matching loose filename substrings (avoiding false matches on `echo ...`).
    """
    if not isinstance(handler, dict) or handler.get("type") != "command":
        return False
    cmd_str = str(handler.get("command") or "").strip()
    if not cmd_str:
        return False
    try:
        tokens = shlex.split(cmd_str, posix=True)
    except ValueError:
        tokens = cmd_str.split()
    if not tokens:
        return False

    exe_base = os.path.basename(tokens[0])
    script_candidate: str | None = None
    if exe_base.startswith("python"):
        for tok in tokens[1:]:
            if tok.startswith("-"):
                continue
            script_candidate = tok
            break
    else:
        script_candidate = tokens[0]

    if not script_candidate:
        return False
    normalized = script_candidate.strip("\"'")
    if normalized in expected_script_tokens:
        return True
    if os.path.isabs(normalized) and os.path.abspath(normalized) in expected_script_tokens:
        return True
    return False


def _matcher_covers_tools(matcher: str, required_tools: tuple[str, ...]) -> bool:
    try:
        compiled = re.compile(matcher)
    except re.error:
        return False
    return all(matcher in ("*", "") or bool(compiled.search(t)) for t in required_tools)


def _compute_merged_hook_json(
    config_path: str,
    target_matcher: str,
    new_command: str,
    expected_script_tokens: set[str],
    required_tools: tuple[str, ...],
) -> bytes:
    data = copy.deepcopy(_load_json_object_strict(config_path))
    hooks_obj = data.get("hooks")
    if hooks_obj is None:
        hooks_obj = {}
    elif not isinstance(hooks_obj, dict):
        raise ValueError(f"Expected 'hooks' object in JSON config '{config_path}'")

    pre_list = hooks_obj.get("PreToolUse")
    if pre_list is None:
        pre_list = []
    elif not isinstance(pre_list, list):
        raise ValueError(
            f"Expected 'hooks.PreToolUse' array in JSON config '{config_path}'"
        )

    new_groups: list = []
    placed = False
    for group in pre_list:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            new_groups.append(group)
            continue

        handlers = group["hooks"]
        managed_indices = [
            i for i, h in enumerate(handlers) if _is_managed_handler(h, expected_script_tokens)
        ]
        if not managed_indices:
            new_groups.append(group)
            continue

        only_managed = len(managed_indices) == len(handlers)
        group_matcher = str(group.get("matcher") or "")
        can_update_in_place = (not placed) and (
            only_managed or _matcher_covers_tools(group_matcher, required_tools)
        )

        updated_group = copy.deepcopy(group)
        if can_update_in_place:
            rebuilt_handlers: list = []
            updated_first = False
            for idx, h in enumerate(updated_group["hooks"]):
                if idx in managed_indices:
                    if not updated_first:
                        merged_h = copy.deepcopy(h)
                        merged_h["type"] = "command"
                        merged_h["command"] = new_command
                        merged_h.setdefault("timeout", 10)
                        rebuilt_handlers.append(merged_h)
                        updated_first = True
                    # Drop duplicate managed handlers within the same group
                else:
                    rebuilt_handlers.append(h)
            updated_group["hooks"] = rebuilt_handlers
            if only_managed:
                updated_group["matcher"] = target_matcher
            new_groups.append(updated_group)
            placed = True
        else:
            # Remove only our managed handler(s) from this group, preserving sibling user handlers!
            remaining_handlers = [
                h for idx, h in enumerate(updated_group["hooks"]) if idx not in managed_indices
            ]
            if remaining_handlers:
                updated_group["hooks"] = remaining_handlers
                new_groups.append(updated_group)

    if not placed:
        new_groups.append(
            {
                "matcher": target_matcher,
                "hooks": [
                    {
                        "type": "command",
                        "command": new_command,
                        "timeout": 10,
                    }
                ],
            }
        )

    hooks_obj["PreToolUse"] = new_groups
    data["hooks"] = hooks_obj
    return (json.dumps(data, indent=2) + "\n").encode("utf-8")


def _compute_uninstalled_hook_json(
    config_path: str, expected_script_tokens: set[str]
) -> bytes | None:
    if not os.path.exists(config_path):
        if os.path.islink(config_path):
            raise ValueError(f"Broken symlink at JSON config path '{config_path}'.")
        return None
    data = copy.deepcopy(_load_json_object_strict(config_path))
    hooks_obj = data.get("hooks")
    if not isinstance(hooks_obj, dict):
        return None
    pre_list = hooks_obj.get("PreToolUse")
    if not isinstance(pre_list, list):
        return None

    new_groups: list = []
    changed = False
    for group in pre_list:
        if not isinstance(group, dict) or not isinstance(group.get("hooks"), list):
            new_groups.append(group)
            continue
        handlers = group["hooks"]
        managed_indices = [
            i for i, h in enumerate(handlers) if _is_managed_handler(h, expected_script_tokens)
        ]
        if not managed_indices:
            new_groups.append(group)
            continue
        changed = True
        remaining = [h for idx, h in enumerate(handlers) if idx not in managed_indices]
        if remaining:
            updated_group = copy.deepcopy(group)
            updated_group["hooks"] = remaining
            new_groups.append(updated_group)

    if not changed:
        return None
    hooks_obj["PreToolUse"] = new_groups
    data["hooks"] = hooks_obj
    return (json.dumps(data, indent=2) + "\n").encode("utf-8")


def _validate_fence_markers(path: str, text: str) -> tuple[int, int] | None:
    n_start = text.count(MARKER_START)
    n_end = text.count(MARKER_END)
    if n_start == 0 and n_end == 0:
        return None
    if n_start != 1 or n_end != 1:
        raise ValueError(
            f"Malformed or duplicate trimarketer-vibecoding fence markers in '{path}' "
            f"(start={n_start}, end={n_end}). Fix the markers manually before retrying."
        )
    idx_start = text.index(MARKER_START)
    idx_end = text.index(MARKER_END)
    if idx_end < idx_start:
        raise ValueError(
            f"Reversed trimarketer-vibecoding fence markers in '{path}' (end appears before start)."
        )
    return (idx_start, idx_end + len(MARKER_END))


def _compute_upserted_fenced_markdown(path: str, snippet_path: str) -> bytes:
    with open(snippet_path, encoding="utf-8") as f:
        snippet = f.read().strip()
    block = f"{MARKER_START}\n{snippet}\n{MARKER_END}"

    if os.path.exists(path):
        if os.path.isdir(path) or os.path.islink(path):
            raise ValueError(f"Conflict: rule file path '{path}' is a directory or symlink.")
        with open(path, encoding="utf-8") as f:
            existing = f.read()
        span = _validate_fence_markers(path, existing)
        if span is not None:
            s_idx, e_idx = span
            updated = existing[:s_idx] + block + existing[e_idx:]
        elif existing.strip():
            updated = existing.rstrip() + "\n\n" + block + "\n"
        else:
            updated = block + "\n"
    else:
        if os.path.islink(path):
            raise ValueError(f"Conflict: broken symlink at rule file path '{path}'.")
        updated = block + "\n"

    return updated.encode("utf-8")


def _compute_removed_fenced_markdown(path: str) -> tuple[str, bytes | None]:
    """Return ('noop', None), ('delete', None), or ('write', new_bytes)."""
    if not os.path.exists(path):
        if os.path.islink(path):
            raise ValueError(f"Conflict: broken symlink at rule file path '{path}'.")
        return ("noop", None)
    if os.path.isdir(path):
        raise ValueError(f"Conflict: rule file path '{path}' is a directory.")
    with open(path, encoding="utf-8") as f:
        existing = f.read()
    span = _validate_fence_markers(path, existing)
    if span is None:
        return ("noop", None)
    s_idx, e_idx = span
    before = existing[:s_idx].rstrip()
    after = existing[e_idx:].lstrip()
    if before and after:
        remaining = before + "\n\n" + after
    else:
        remaining = before or after
    remaining = remaining.strip()
    if not remaining:
        return ("delete", None)
    return ("write", (remaining + "\n").encode("utf-8"))


@dataclass
class WriteFileOp:
    path: str
    content: bytes
    mode: int
    label: str


@dataclass
class SymlinkOp:
    path: str
    target: str
    label: str


@dataclass
class RemovePathOp:
    path: str
    label: str


@dataclass
class PruneDirsOp:
    dirs: list[str]


PlanOp = Union[WriteFileOp, SymlinkOp, RemovePathOp, PruneDirsOp]


class Transaction:
    """Executes preflight-validated filesystem operations with atomic writes and full rollback."""

    def __init__(self) -> None:
        # path -> ("absent", None, None) | ("file", bytes, mode) | ("symlink", target, None)
        self._backups: dict[str, tuple[str, object, int | None]] = {}
        self._created_dirs: list[str] = []

    def _ensure_dir(self, dir_path: str) -> None:
        abs_dir = os.path.abspath(dir_path)
        missing: list[str] = []
        cur = abs_dir
        while cur and not os.path.exists(cur):
            missing.append(cur)
            nxt = os.path.dirname(cur)
            if nxt == cur:
                break
            cur = nxt
        for d in reversed(missing):
            os.mkdir(d, 0o755)
            self._created_dirs.append(d)

    def _snapshot_once(self, path: str) -> None:
        abs_p = os.path.abspath(path)
        if abs_p in self._backups:
            return
        if not os.path.lexists(abs_p):
            self._backups[abs_p] = ("absent", None, None)
        elif os.path.islink(abs_p):
            self._backups[abs_p] = ("symlink", os.readlink(abs_p), None)
        else:
            st = os.stat(abs_p)
            with open(abs_p, "rb") as f:
                self._backups[abs_p] = ("file", f.read(), st.st_mode & 0o777)

    def write_file(self, path: str, content: bytes, mode: int) -> None:
        abs_p = os.path.abspath(path)
        self._ensure_dir(os.path.dirname(abs_p))
        self._snapshot_once(abs_p)
        tmp_p = f"{abs_p}.tmp.{os.getpid()}"
        try:
            with open(tmp_p, "wb") as f:
                f.write(content)
            os.chmod(tmp_p, mode)
            os.replace(tmp_p, abs_p)
        except Exception:
            if os.path.lexists(tmp_p):
                try:
                    os.unlink(tmp_p)
                except OSError:
                    pass
            raise

    def create_symlink(self, path: str, target: str) -> None:
        abs_p = os.path.abspath(path)
        self._ensure_dir(os.path.dirname(abs_p))
        self._snapshot_once(abs_p)
        tmp_link = f"{abs_p}.tmp.{os.getpid()}"
        try:
            if os.path.lexists(tmp_link):
                os.unlink(tmp_link)
            os.symlink(target, tmp_link)
            os.replace(tmp_link, abs_p)
        except Exception:
            if os.path.lexists(tmp_link):
                try:
                    os.unlink(tmp_link)
                except OSError:
                    pass
            raise

    def remove_path(self, path: str) -> None:
        abs_p = os.path.abspath(path)
        if not os.path.lexists(abs_p):
            return
        self._snapshot_once(abs_p)
        os.unlink(abs_p)

    def prune_empty_dirs(self, candidate_dirs: list[str]) -> None:
        # Sort deepest directories first so empty child -> parent chains clean up safely
        for d in sorted({os.path.abspath(p) for p in candidate_dirs}, key=len, reverse=True):
            if os.path.isdir(d) and not os.path.islink(d):
                try:
                    if not os.listdir(d):
                        os.rmdir(d)
                        # Record if an existing pre-run empty dir was removed so rollback recreates it
                        if d not in self._created_dirs:
                            self._backups.setdefault(d, ("dir", None, None))
                except OSError:
                    pass

    def rollback(self) -> list[str]:
        failures: list[str] = []
        # 1. Restore all snapshotted paths in reverse order
        for abs_p, (kind, payload, mode) in reversed(list(self._backups.items())):
            try:
                if kind == "absent":
                    if os.path.lexists(abs_p):
                        if os.path.isdir(abs_p) and not os.path.islink(abs_p):
                            os.rmdir(abs_p)
                        else:
                            os.unlink(abs_p)
                elif kind == "dir":
                    os.makedirs(abs_p, exist_ok=True)
                elif kind == "symlink":
                    os.makedirs(os.path.dirname(abs_p), exist_ok=True)
                    if os.path.lexists(abs_p):
                        os.unlink(abs_p)
                    os.symlink(str(payload), abs_p)
                elif kind == "file" and isinstance(payload, (bytes, bytearray)):
                    os.makedirs(os.path.dirname(abs_p), exist_ok=True)
                    if os.path.islink(abs_p):
                        os.unlink(abs_p)
                    with open(abs_p, "wb") as f:
                        f.write(payload)
                    if mode is not None:
                        os.chmod(abs_p, mode)
            except Exception as exc:
                failures.append(f"{abs_p}: {exc}")

        # 2. Remove newly created directories in reverse creation order
        for d in reversed(self._created_dirs):
            try:
                if os.path.isdir(d) and not os.path.islink(d) and not os.listdir(d):
                    os.rmdir(d)
            except Exception as exc:
                failures.append(f"{d}: {exc}")
        return failures


def _collect_skill_file_pairs(skills_dst_root: str) -> tuple[list[tuple[str, str, int]], list[str]]:
    """Return ([(src_file, dst_file, mode), ...], [managed_subdirs...]) without touching custom files."""
    pairs: list[tuple[str, str, int]] = []
    subdirs: list[str] = [skills_dst_root]
    for skill in SKILL_NAMES:
        src_skill = os.path.join(REPO_ROOT, "skills", skill)
        dst_skill = os.path.join(skills_dst_root, skill)
        subdirs.append(dst_skill)
        for dirpath, dirnames, filenames in os.walk(src_skill):
            dirnames.sort()
            filenames.sort()
            rel_sub = os.path.relpath(dirpath, src_skill)
            dst_dir = dst_skill if rel_sub == "." else os.path.join(dst_skill, rel_sub)
            subdirs.append(dst_dir)
            for fn in filenames:
                if fn == ".DS_Store" or fn.endswith(".pyc"):
                    continue
                src_f = os.path.join(dirpath, fn)
                dst_f = os.path.join(dst_dir, fn)
                mode = 0o755 if fn.endswith((".sh", ".py")) else 0o644
                pairs.append((src_f, dst_f, mode))
    return pairs, subdirs


def _plan_claude(
    scope: str,
    home: str,
    project_dir: str,
    uninstall: bool,
    official_digests: set[str],
) -> list[PlanOp]:
    if scope == "global":
        base = os.path.join(home, ".claude")
        rule_path = os.path.join(base, "CLAUDE.md")
        hook_dst = os.path.abspath(os.path.join(base, "hooks", HOOK_FILENAME))
        hook_cmd = f"python3 {shlex.quote(hook_dst)} --platform claude"
    else:
        base = os.path.join(project_dir, ".claude")
        rule_path = os.path.join(project_dir, "CLAUDE.md")
        hook_dst = os.path.abspath(os.path.join(base, "hooks", HOOK_FILENAME))
        hook_cmd = f'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{HOOK_FILENAME}" --platform claude'

    manifest_path = os.path.abspath(os.path.join(base, MANIFEST_FILENAME))
    settings_path = os.path.abspath(os.path.join(base, "settings.json"))
    agent_dst = os.path.abspath(os.path.join(base, "agents", "trimarketer-verifier.md"))
    skills_root = os.path.abspath(os.path.join(base, "skills"))

    _check_writable_destination(base)
    _check_writable_destination(rule_path)
    manifest = _load_manifest(manifest_path)

    expected_tokens = {
        hook_dst,
        f"$CLAUDE_PROJECT_DIR/.claude/hooks/{HOOK_FILENAME}",
        f"./.claude/hooks/{HOOK_FILENAME}",
    }
    skill_pairs, skill_dirs = _collect_skill_file_pairs(skills_root)
    managed_pairs = [
        *skill_pairs,
        (
            os.path.join(REPO_ROOT, "adapters", "claude", "agents", "trimarketer-verifier.md"),
            agent_dst,
            0o644,
        ),
        (os.path.join(REPO_ROOT, "hooks", "protect-secrets.py"), hook_dst, 0o755),
    ]

    ops: list[PlanOp] = []
    if not uninstall:
        merged_settings = _compute_merged_hook_json(
            settings_path, CLAUDE_MATCHER, hook_cmd, expected_tokens, REQUIRED_CLAUDE_TOOLS
        )
        upserted_md = _compute_upserted_fenced_markdown(
            rule_path, os.path.join(REPO_ROOT, "adapters", "claude", "CLAUDE.md")
        )
        new_manifest_files: dict[str, str] = {}
        for src_f, dst_f, mode in managed_pairs:
            _check_writable_destination(dst_f)
            _verify_file_ownership(dst_f, manifest, official_digests, "claude install")
            with open(src_f, "rb") as f:
                raw = f.read()
            new_manifest_files[os.path.abspath(dst_f)] = _sha256_bytes(raw)
            ops.append(WriteFileOp(dst_f, raw, mode, f"Install file -> {dst_f}"))

        ops.append(WriteFileOp(settings_path, merged_settings, 0o644, f"Update JSON config: {settings_path}"))
        ops.append(WriteFileOp(rule_path, upserted_md, 0o644, f"Upsert fenced rules in: {rule_path}"))

        manifest_bytes = (
            json.dumps(
                {
                    "schema": 1,
                    "version": INSTALLER_VERSION,
                    "target": "claude",
                    "scope": scope,
                    "files": new_manifest_files,
                    "symlinks": {},
                },
                indent=2,
            )
            + "\n"
        ).encode("utf-8")
        ops.append(WriteFileOp(manifest_path, manifest_bytes, 0o644, f"Record ownership manifest: {manifest_path}"))
    else:
        cleaned_settings = _compute_uninstalled_hook_json(settings_path, expected_tokens)
        md_action, md_bytes = _compute_removed_fenced_markdown(rule_path)

        candidate_files = sorted(
            set(manifest["files"].keys()) | {os.path.abspath(dst_f) for _, dst_f, _ in managed_pairs}
        )
        for dst_f in candidate_files:
            if _verify_file_ownership(dst_f, manifest, official_digests, "claude uninstall"):
                _check_writable_destination(dst_f)
                ops.append(RemovePathOp(dst_f, f"Remove file <- {dst_f}"))

        if cleaned_settings is not None:
            ops.append(WriteFileOp(settings_path, cleaned_settings, 0o644, f"Update JSON config: {settings_path}"))
        if md_action == "delete":
            ops.append(RemovePathOp(rule_path, f"Remove empty managed rule file: {rule_path}"))
        elif md_action == "write" and md_bytes is not None:
            ops.append(WriteFileOp(rule_path, md_bytes, 0o644, f"Remove fenced rules from: {rule_path}"))
        if os.path.lexists(manifest_path):
            ops.append(RemovePathOp(manifest_path, f"Remove ownership manifest <- {manifest_path}"))
        ops.append(
            PruneDirsOp([*skill_dirs, os.path.join(base, "agents"), os.path.join(base, "hooks"), base])
        )
    return ops


def _plan_codex(
    scope: str,
    home: str,
    project_dir: str,
    uninstall: bool,
    official_digests: set[str],
) -> list[PlanOp]:
    if scope == "global":
        codex_dir = os.path.join(home, ".codex")
        skills_root = os.path.abspath(os.path.join(home, ".agents", "skills"))
        rule_path = os.path.abspath(os.path.join(codex_dir, "AGENTS.md"))
    else:
        codex_dir = os.path.join(project_dir, ".codex")
        skills_root = os.path.abspath(os.path.join(project_dir, ".agents", "skills"))
        rule_path = os.path.abspath(os.path.join(project_dir, "AGENTS.md"))

    codex_dir = os.path.abspath(codex_dir)
    hook_dst = os.path.abspath(os.path.join(codex_dir, "hooks", HOOK_FILENAME))
    # AC3: Always quote absolute hook script path so execution works from nested subdirectories and paths with spaces.
    hook_cmd = f"python3 {shlex.quote(hook_dst)} --platform codex"

    manifest_path = os.path.join(codex_dir, MANIFEST_FILENAME)
    hooks_json_path = os.path.join(codex_dir, "hooks.json")
    agent_dst = os.path.join(codex_dir, "agents", "trimarketer-verifier.toml")

    _check_writable_destination(codex_dir)
    _check_writable_destination(skills_root)
    _check_writable_destination(rule_path)
    manifest = _load_manifest(manifest_path)

    expected_tokens = {
        hook_dst,
        f"./.codex/hooks/{HOOK_FILENAME}",
    }
    skill_pairs, skill_dirs = _collect_skill_file_pairs(skills_root)
    managed_pairs = [
        *skill_pairs,
        (
            os.path.join(REPO_ROOT, "adapters", "codex", "agents", "trimarketer-verifier.toml"),
            agent_dst,
            0o644,
        ),
        (os.path.join(REPO_ROOT, "hooks", "protect-secrets.py"), hook_dst, 0o755),
    ]

    ops: list[PlanOp] = []
    if not uninstall:
        merged_hooks = _compute_merged_hook_json(
            hooks_json_path, CODEX_MATCHER, hook_cmd, expected_tokens, REQUIRED_CODEX_TOOLS
        )
        upserted_md = _compute_upserted_fenced_markdown(
            rule_path, os.path.join(REPO_ROOT, "adapters", "codex", "AGENTS.md")
        )
        new_manifest_files: dict[str, str] = {}
        for src_f, dst_f, mode in managed_pairs:
            _check_writable_destination(dst_f)
            _verify_file_ownership(dst_f, manifest, official_digests, "codex install")
            with open(src_f, "rb") as f:
                raw = f.read()
            new_manifest_files[os.path.abspath(dst_f)] = _sha256_bytes(raw)
            ops.append(WriteFileOp(dst_f, raw, mode, f"Install file -> {dst_f}"))

        ops.append(WriteFileOp(hooks_json_path, merged_hooks, 0o644, f"Update JSON config: {hooks_json_path}"))
        ops.append(WriteFileOp(rule_path, upserted_md, 0o644, f"Upsert fenced rules in: {rule_path}"))

        manifest_bytes = (
            json.dumps(
                {
                    "schema": 1,
                    "version": INSTALLER_VERSION,
                    "target": "codex",
                    "scope": scope,
                    "files": new_manifest_files,
                    "symlinks": {},
                },
                indent=2,
            )
            + "\n"
        ).encode("utf-8")
        ops.append(WriteFileOp(manifest_path, manifest_bytes, 0o644, f"Record ownership manifest: {manifest_path}"))
    else:
        cleaned_hooks = _compute_uninstalled_hook_json(hooks_json_path, expected_tokens)
        md_action, md_bytes = _compute_removed_fenced_markdown(rule_path)

        candidate_files = sorted(
            set(manifest["files"].keys()) | {os.path.abspath(dst_f) for _, dst_f, _ in managed_pairs}
        )
        for dst_f in candidate_files:
            if _verify_file_ownership(dst_f, manifest, official_digests, "codex uninstall"):
                _check_writable_destination(dst_f)
                ops.append(RemovePathOp(dst_f, f"Remove file <- {dst_f}"))

        if cleaned_hooks is not None:
            ops.append(WriteFileOp(hooks_json_path, cleaned_hooks, 0o644, f"Update JSON config: {hooks_json_path}"))
        if md_action == "delete":
            ops.append(RemovePathOp(rule_path, f"Remove empty managed rule file: {rule_path}"))
        elif md_action == "write" and md_bytes is not None:
            ops.append(WriteFileOp(rule_path, md_bytes, 0o644, f"Remove fenced rules from: {rule_path}"))
        if os.path.lexists(manifest_path):
            ops.append(RemovePathOp(manifest_path, f"Remove ownership manifest <- {manifest_path}"))
        ops.append(
            PruneDirsOp(
                [
                    *skill_dirs,
                    os.path.dirname(skills_root),
                    os.path.join(codex_dir, "agents"),
                    os.path.join(codex_dir, "hooks"),
                    codex_dir,
                ]
            )
        )
    return ops


def _plan_antigravity(
    scope: str,
    home: str,
    project_dir: str,
    uninstall: bool,
) -> list[PlanOp]:
    plugins_dir = os.path.abspath(
        os.path.join(home, ".gemini", "config", "plugins")
        if scope == "global"
        else os.path.join(project_dir, ".agents", "plugins")
    )
    dst = os.path.join(plugins_dir, "trimarketer-vibecoding")
    manifest_path = os.path.join(plugins_dir, MANIFEST_FILENAME)

    _check_writable_destination(plugins_dir)
    manifest = _load_manifest(manifest_path)

    if os.path.lexists(dst):
        if os.path.islink(dst):
            cur_target = os.readlink(dst)
            recorded_target = manifest["symlinks"].get(dst)
            same_repo = os.path.realpath(dst) == os.path.realpath(REPO_ROOT)
            if recorded_target != cur_target and not same_repo:
                raise ValueError(
                    f"Conflict: symlink '{dst}' points to unowned target '{cur_target}'. "
                    "Remove or update it manually before running install.py."
                )
        else:
            raise ValueError(
                f"Conflict: '{dst}' exists as a regular directory/file (likely installed via 'agy plugin install' "
                "or custom work). Refusing recursive deletion; use 'agy plugin uninstall trimarketer-vibecoding' "
                "or move the directory aside first."
            )

    ops: list[PlanOp] = []
    if not uninstall:
        ops.append(SymlinkOp(dst, REPO_ROOT, f"Symlink Antigravity plugin -> {dst}"))
        manifest_bytes = (
            json.dumps(
                {
                    "schema": 1,
                    "version": INSTALLER_VERSION,
                    "target": "antigravity",
                    "scope": scope,
                    "files": {},
                    "symlinks": {dst: REPO_ROOT},
                },
                indent=2,
            )
            + "\n"
        ).encode("utf-8")
        ops.append(WriteFileOp(manifest_path, manifest_bytes, 0o644, f"Record ownership manifest: {manifest_path}"))
    else:
        if os.path.lexists(dst):
            ops.append(RemovePathOp(dst, f"Remove Antigravity plugin symlink <- {dst}"))
        if os.path.lexists(manifest_path):
            ops.append(RemovePathOp(manifest_path, f"Remove ownership manifest <- {manifest_path}"))
        ops.append(PruneDirsOp([plugins_dir, os.path.dirname(plugins_dir)]))
    return ops


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Install or uninstall trimarketer.vibecoding for Antigravity, Claude Code, or Codex."
    )
    parser.add_argument(
        "--target",
        required=True,
        choices=("antigravity", "claude", "codex", "all"),
        help="Target platform(s) to install or uninstall",
    )
    parser.add_argument(
        "--scope",
        default="global",
        choices=("global", "project"),
        help="Install globally under $HOME (default) or inside a single project directory",
    )
    parser.add_argument(
        "--project-dir",
        default=os.getcwd(),
        help="Target project directory when --scope project is used",
    )
    parser.add_argument(
        "--home",
        default=os.path.expanduser("~"),
        help="Override home directory when --scope global is used (useful for testing)",
    )
    parser.add_argument(
        "--uninstall",
        action="store_true",
        help="Remove trimarketer.vibecoding entries without touching user content",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate preflight across all targets and preview changes without modifying disk",
    )
    args = parser.parse_args(argv)

    targets = (
        ("antigravity", "claude", "codex")
        if args.target == "all"
        else (args.target,)
    )
    home = os.path.abspath(args.home)
    project_dir = os.path.abspath(args.project_dir)
    official_digests = set(LEGACY_V230_DIGESTS) | _collect_current_repo_digests()

    # Phase 1: Full multi-target preflight (zero disk mutations)
    planned_ops: list[PlanOp] = []
    try:
        for target in targets:
            if target == "claude":
                planned_ops.extend(
                    _plan_claude(args.scope, home, project_dir, args.uninstall, official_digests)
                )
            elif target == "codex":
                planned_ops.extend(
                    _plan_codex(args.scope, home, project_dir, args.uninstall, official_digests)
                )
            elif target == "antigravity":
                planned_ops.extend(
                    _plan_antigravity(args.scope, home, project_dir, args.uninstall)
                )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        for op in planned_ops:
            if not isinstance(op, PruneDirsOp):
                _log(op.label, dry_run=True)
        action = "Dry-run uninstall" if args.uninstall else "Dry-run install"
        print(f"{action} preflight OK ({', '.join(targets)}; scope={args.scope}).")
        return 0

    # Phase 2: Transactional execution with automatic rollback on mid-flight error
    tx = Transaction()
    try:
        for op in planned_ops:
            if isinstance(op, WriteFileOp):
                _log(op.label)
                tx.write_file(op.path, op.content, op.mode)
            elif isinstance(op, SymlinkOp):
                _log(op.label)
                tx.create_symlink(op.path, op.target)
            elif isinstance(op, RemovePathOp):
                _log(op.label)
                tx.remove_path(op.path)
            elif isinstance(op, PruneDirsOp):
                tx.prune_empty_dirs(op.dirs)
    except Exception as exc:
        rb_errors = tx.rollback()
        print(f"ERROR: Operation failed mid-flight: {exc}", file=sys.stderr)
        if rb_errors:
            print(
                "WARNING: Partial rollback — could not automatically restore:\n  "
                + "\n  ".join(rb_errors),
                file=sys.stderr,
            )
        else:
            print("Rolled back all filesystem changes made during this run.", file=sys.stderr)
        return 1

    action = "Uninstalled" if args.uninstall else "Installed"
    print(f"{action} trimarketer.vibecoding ({', '.join(targets)}; scope={args.scope}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
