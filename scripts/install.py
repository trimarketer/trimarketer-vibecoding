#!/usr/bin/env python3
"""
Zero-dependency, idempotent multi-platform installer for trimarketer.vibecoding (v2.3.0).
Supports Antigravity, Claude Code, and OpenAI Codex CLI across global and project scopes,
preserving existing user rules/hooks via fenced blocks and non-destructive JSON merging.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import sys

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL_NAMES = ("trimarketer-build", "trimarketer-verify-setup", "trimarketer-harden")
HOOK_FILENAME = "trimarketer-protect-secrets.py"
MARKER_START = "<!-- trimarketer-vibecoding:start -->"
MARKER_END = "<!-- trimarketer-vibecoding:end -->"

CLAUDE_MATCHER = "Read|Write|Edit|MultiEdit|Bash"
CODEX_MATCHER = "Bash|apply_patch|Read|Write|Edit"


def _log(msg: str, dry_run: bool = False) -> None:
    prefix = "[dry-run] " if dry_run else ""
    print(f"{prefix}{msg}")


def _load_json_object_strict(path: str) -> dict:
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception as exc:
        raise ValueError(f"Invalid JSON in existing file '{path}': {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"Expected top-level JSON object in '{path}'")
    return data


def _is_managed_hook_group(group: object) -> bool:
    if not isinstance(group, dict):
        return False
    handlers = group.get("hooks")
    if not isinstance(handlers, list):
        return False
    for h in handlers:
        if isinstance(h, dict) and HOOK_FILENAME in str(h.get("command") or ""):
            return True
    return False


def _prepare_merged_hook_json(
    config_path: str, matcher: str, command: str
) -> dict:
    data = _load_json_object_strict(config_path)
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

    filtered = [g for g in pre_list if not _is_managed_hook_group(g)]
    filtered.append(
        {
            "matcher": matcher,
            "hooks": [
                {
                    "type": "command",
                    "command": command,
                    "timeout": 10,
                }
            ],
        }
    )
    hooks_obj["PreToolUse"] = filtered
    data["hooks"] = hooks_obj
    return data


def _prepare_uninstalled_hook_json(config_path: str) -> dict | None:
    if not os.path.exists(config_path):
        return None
    data = _load_json_object_strict(config_path)
    hooks_obj = data.get("hooks")
    if not isinstance(hooks_obj, dict):
        return None
    pre_list = hooks_obj.get("PreToolUse")
    if not isinstance(pre_list, list):
        return None
    filtered = [g for g in pre_list if not _is_managed_hook_group(g)]
    hooks_obj["PreToolUse"] = filtered
    data["hooks"] = hooks_obj
    return data


def _write_json(path: str, data: dict, dry_run: bool) -> None:
    _log(f"Update JSON config: {path}", dry_run)
    if dry_run:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
        f.write("\n")


def _upsert_fenced_markdown(path: str, snippet_path: str, dry_run: bool) -> None:
    with open(snippet_path, encoding="utf-8") as f:
        snippet = f.read().strip()
    block = f"{MARKER_START}\n{snippet}\n{MARKER_END}"

    if os.path.isfile(path):
        with open(path, encoding="utf-8") as f:
            existing = f.read()
        pattern = re.compile(
            re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END),
            re.DOTALL,
        )
        if pattern.search(existing):
            updated = pattern.sub(lambda _: block, existing, count=1)
        elif existing.strip():
            updated = existing.rstrip() + "\n\n" + block + "\n"
        else:
            updated = block + "\n"
    else:
        updated = block + "\n"

    _log(f"Upsert fenced rules in: {path}", dry_run)
    if dry_run:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(updated)


def _remove_fenced_markdown(path: str, dry_run: bool) -> None:
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8") as f:
        existing = f.read()
    pattern = re.compile(
        r"\n*" + re.escape(MARKER_START) + r".*?" + re.escape(MARKER_END) + r"\n*",
        re.DOTALL,
    )
    if not pattern.search(existing):
        return
    remaining = pattern.sub("\n\n", existing).strip()
    if not remaining:
        _log(f"Remove empty managed rule file: {path}", dry_run)
        if not dry_run:
            os.remove(path)
    else:
        _log(f"Remove fenced rules from: {path}", dry_run)
        if not dry_run:
            with open(path, "w", encoding="utf-8") as f:
                f.write(remaining + "\n")


def _install_skills(skills_dst_root: str, dry_run: bool) -> None:
    for skill in SKILL_NAMES:
        src = os.path.join(REPO_ROOT, "skills", skill)
        dst = os.path.join(skills_dst_root, skill)
        _log(f"Install skill '{skill}' -> {dst}", dry_run)
        if dry_run:
            continue
        os.makedirs(skills_dst_root, exist_ok=True)
        if os.path.islink(dst):
            os.unlink(dst)
        elif os.path.isdir(dst):
            shutil.rmtree(dst)
        shutil.copytree(src, dst)


def _uninstall_skills(skills_dst_root: str, dry_run: bool) -> None:
    for skill in SKILL_NAMES:
        dst = os.path.join(skills_dst_root, skill)
        if not (os.path.exists(dst) or os.path.islink(dst)):
            continue
        _log(f"Remove skill '{skill}' <- {dst}", dry_run)
        if dry_run:
            continue
        if os.path.islink(dst):
            os.unlink(dst)
        elif os.path.isdir(dst):
            shutil.rmtree(dst)


def _copy_file(src: str, dst: str, executable: bool, dry_run: bool) -> None:
    _log(f"Copy file -> {dst}", dry_run)
    if dry_run:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
    os.chmod(dst, 0o755 if executable else 0o644)


def _remove_file(path: str, dry_run: bool) -> None:
    if not (os.path.exists(path) or os.path.islink(path)):
        return
    _log(f"Remove file <- {path}", dry_run)
    if not dry_run:
        os.unlink(path)


def install_claude(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    if scope == "global":
        base = os.path.join(home, ".claude")
        rule_path = os.path.join(base, "CLAUDE.md")
        hook_dst = os.path.join(base, "hooks", HOOK_FILENAME)
        hook_cmd = f"python3 {shlex.quote(hook_dst)}"
    else:
        base = os.path.join(project_dir, ".claude")
        rule_path = os.path.join(project_dir, "CLAUDE.md")
        hook_dst = os.path.join(base, "hooks", HOOK_FILENAME)
        hook_cmd = f'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/{HOOK_FILENAME}"'

    settings_path = os.path.join(base, "settings.json")
    # Validate & prepare existing JSON first (fail closed before writing any files)
    merged_settings = _prepare_merged_hook_json(settings_path, CLAUDE_MATCHER, hook_cmd)

    _install_skills(os.path.join(base, "skills"), dry_run)
    _copy_file(
        os.path.join(REPO_ROOT, "adapters", "claude", "agents", "trimarketer-verifier.md"),
        os.path.join(base, "agents", "trimarketer-verifier.md"),
        executable=False,
        dry_run=dry_run,
    )
    _copy_file(
        os.path.join(REPO_ROOT, "hooks", "protect-secrets.py"),
        hook_dst,
        executable=True,
        dry_run=dry_run,
    )
    _write_json(settings_path, merged_settings, dry_run)
    _upsert_fenced_markdown(
        rule_path, os.path.join(REPO_ROOT, "adapters", "claude", "CLAUDE.md"), dry_run
    )


def uninstall_claude(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    if scope == "global":
        base = os.path.join(home, ".claude")
        rule_path = os.path.join(base, "CLAUDE.md")
    else:
        base = os.path.join(project_dir, ".claude")
        rule_path = os.path.join(project_dir, "CLAUDE.md")

    settings_path = os.path.join(base, "settings.json")
    cleaned = _prepare_uninstalled_hook_json(settings_path)

    _uninstall_skills(os.path.join(base, "skills"), dry_run)
    _remove_file(os.path.join(base, "agents", "trimarketer-verifier.md"), dry_run)
    _remove_file(os.path.join(base, "hooks", HOOK_FILENAME), dry_run)
    if cleaned is not None:
        _write_json(settings_path, cleaned, dry_run)
    _remove_fenced_markdown(rule_path, dry_run)


def install_codex(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    if scope == "global":
        codex_dir = os.path.join(home, ".codex")
        skills_dir = os.path.join(home, ".agents", "skills")
        rule_path = os.path.join(codex_dir, "AGENTS.md")
        hook_dst = os.path.join(codex_dir, "hooks", HOOK_FILENAME)
        hook_cmd = f"python3 {shlex.quote(hook_dst)}"
    else:
        codex_dir = os.path.join(project_dir, ".codex")
        skills_dir = os.path.join(project_dir, ".agents", "skills")
        rule_path = os.path.join(project_dir, "AGENTS.md")
        hook_dst = os.path.join(codex_dir, "hooks", HOOK_FILENAME)
        hook_cmd = f"python3 ./.codex/hooks/{HOOK_FILENAME}"

    hooks_json_path = os.path.join(codex_dir, "hooks.json")
    # Validate & prepare existing JSON first (fail closed before writing any files)
    merged_hooks = _prepare_merged_hook_json(hooks_json_path, CODEX_MATCHER, hook_cmd)

    _install_skills(skills_dir, dry_run)
    _copy_file(
        os.path.join(REPO_ROOT, "adapters", "codex", "agents", "trimarketer-verifier.toml"),
        os.path.join(codex_dir, "agents", "trimarketer-verifier.toml"),
        executable=False,
        dry_run=dry_run,
    )
    _copy_file(
        os.path.join(REPO_ROOT, "hooks", "protect-secrets.py"),
        hook_dst,
        executable=True,
        dry_run=dry_run,
    )
    _write_json(hooks_json_path, merged_hooks, dry_run)
    _upsert_fenced_markdown(
        rule_path, os.path.join(REPO_ROOT, "adapters", "codex", "AGENTS.md"), dry_run
    )


def uninstall_codex(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    if scope == "global":
        codex_dir = os.path.join(home, ".codex")
        skills_dir = os.path.join(home, ".agents", "skills")
        rule_path = os.path.join(codex_dir, "AGENTS.md")
    else:
        codex_dir = os.path.join(project_dir, ".codex")
        skills_dir = os.path.join(project_dir, ".agents", "skills")
        rule_path = os.path.join(project_dir, "AGENTS.md")

    hooks_json_path = os.path.join(codex_dir, "hooks.json")
    cleaned = _prepare_uninstalled_hook_json(hooks_json_path)

    _uninstall_skills(skills_dir, dry_run)
    _remove_file(os.path.join(codex_dir, "agents", "trimarketer-verifier.toml"), dry_run)
    _remove_file(os.path.join(codex_dir, "hooks", HOOK_FILENAME), dry_run)
    if cleaned is not None:
        _write_json(hooks_json_path, cleaned, dry_run)
    _remove_fenced_markdown(rule_path, dry_run)


def install_antigravity(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    plugins_dir = (
        os.path.join(home, ".gemini", "config", "plugins")
        if scope == "global"
        else os.path.join(project_dir, ".agents", "plugins")
    )
    dst = os.path.join(plugins_dir, "trimarketer-vibecoding")
    _log(f"Symlink Antigravity plugin -> {dst}", dry_run)
    if dry_run:
        return
    os.makedirs(plugins_dir, exist_ok=True)
    if os.path.islink(dst):
        os.unlink(dst)
    elif os.path.isdir(dst):
        shutil.rmtree(dst)
    os.symlink(REPO_ROOT, dst)


def uninstall_antigravity(scope: str, home: str, project_dir: str, dry_run: bool) -> None:
    plugins_dir = (
        os.path.join(home, ".gemini", "config", "plugins")
        if scope == "global"
        else os.path.join(project_dir, ".agents", "plugins")
    )
    dst = os.path.join(plugins_dir, "trimarketer-vibecoding")
    if not (os.path.exists(dst) or os.path.islink(dst)):
        return
    _log(f"Remove Antigravity plugin <- {dst}", dry_run)
    if dry_run:
        return
    if os.path.islink(dst):
        os.unlink(dst)
    elif os.path.isdir(dst):
        shutil.rmtree(dst)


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
        help="Preview changes without modifying the filesystem",
    )
    args = parser.parse_args(argv)

    targets = (
        ("antigravity", "claude", "codex")
        if args.target == "all"
        else (args.target,)
    )
    home = os.path.abspath(args.home)
    project_dir = os.path.abspath(args.project_dir)

    try:
        for target in targets:
            if target == "claude":
                (uninstall_claude if args.uninstall else install_claude)(
                    args.scope, home, project_dir, args.dry_run
                )
            elif target == "codex":
                (uninstall_codex if args.uninstall else install_codex)(
                    args.scope, home, project_dir, args.dry_run
                )
            elif target == "antigravity":
                (uninstall_antigravity if args.uninstall else install_antigravity)(
                    args.scope, home, project_dir, args.dry_run
                )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    action = "Uninstalled" if args.uninstall else "Installed"
    print(f"{action} trimarketer.vibecoding ({', '.join(targets)}; scope={args.scope}).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
