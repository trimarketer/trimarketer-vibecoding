#!/usr/bin/env python3
"""
trimarketer.vibecoding v2.3.1 — 0-LLM-token deterministic PreToolUse safety guard.
Separates permission contracts across Antigravity, Claude Code, and OpenAI Codex via `--platform`:
- Antigravity (`--platform antigravity` or `toolCall` envelope): returns `{decision: allow|force_ask|deny}`.
- Claude Code (`--platform claude`): neutral passthrough (exit 0, empty stdout) on safe calls so native
  interactive prompts are never bypassed; `ask` on secret reads & destructive git/shell ops; `deny` on
  direct secret writes/edits.
- OpenAI Codex (`--platform codex`): neutral passthrough (exit 0, empty stdout) on safe calls; `deny`
  (with manual-review guidance) on secret reads, secret writes, `apply_patch` (source & destination),
  and destructive git/shell ops since Codex PreToolUse does not support `ask`.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from typing import Iterable

ALLOWED_ENV_NAMES = {
    ".env.example",
    ".env.sample",
    ".env.template",
    ".env.schema",
}

SECRET_KEY_EXTENSIONS = {".pem", ".key", ".p12", ".pfx", ".jks", ".p8"}
SECRET_EXACT_NAMES = {"id_rsa", "id_ed25519", "id_ecdsa", "id_dsa", ".netrc", ".pypirc"}

CONTROL_OPERATORS = {";", "&&", "||", "|", "|&", "&", "\n"}
WRITE_REDIRECT_OPERATORS = {">", ">>", ">|", "<>", "&>", "&>>"}

GIT_GLOBAL_VALUE_FLAGS = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--super-prefix",
    "--config-env",
    "--exec-path",
}

WRAPPER_COMMANDS = {"command", "env", "sudo", "nohup", "time"}
WRAPPER_VALUE_FLAGS = {
    "env": {"-u", "--unset", "-C", "--chdir", "-S", "--split-string"},
    "sudo": {"-u", "--user", "-g", "--group", "-C", "-h", "-p", "-r", "-t"},
}
SHELL_INTERPRETERS = {"sh", "bash", "zsh"}
ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*$")
REFSPEC_FORCE_RE = re.compile(r"^([^:]*:)?\+.+")
PATCH_PATH_RE = re.compile(r"^\*\*\*\s+(?:Add File|Update File|Delete File|Move to):\s*(.+?)\s*$")


def is_secret_path(path_value: str) -> bool:
    if not path_value:
        return False
    cleaned = path_value.strip().strip("\"'")
    if not cleaned or cleaned.endswith("/"):
        return False
    base = os.path.basename(cleaned)
    lower = base.lower()
    if lower in ALLOWED_ENV_NAMES:
        return False
    if lower == ".env" or lower.startswith(".env."):
        return True
    if lower in SECRET_EXACT_NAMES:
        return True
    _, ext = os.path.splitext(lower)
    if ext in SECRET_KEY_EXTENSIONS:
        return True
    return False


def _tokenize_command(cmd: str) -> list[str]:
    normalized = re.sub(r"\\\r?\n", " ", cmd)
    lexer = shlex.shlex(normalized, posix=True, punctuation_chars=";&|<>\n")
    lexer.whitespace = " \t\r"
    lexer.whitespace_split = True
    try:
        return list(lexer)
    except ValueError:
        return re.findall(r"&&|\|\||>>|>\||<>|&>>|&>|[;&|<>\n]|[^\s;&|<>\n]+", normalized)


def _split_segments(tokens: Iterable[str]) -> list[list[str]]:
    segments: list[list[str]] = []
    current: list[str] = []
    for tok in tokens:
        if tok in CONTROL_OPERATORS:
            if current:
                segments.append(current)
                current = []
        else:
            current.append(tok)
    if current:
        segments.append(current)
    return segments


def _extract_redirection_targets(segment: list[str]) -> tuple[list[str], list[str]]:
    targets: list[str] = []
    cleaned: list[str] = []
    idx = 0
    length = len(segment)
    while idx < length:
        tok = segment[idx]
        if tok in WRITE_REDIRECT_OPERATORS:
            if idx + 1 < length:
                targets.append(segment[idx + 1])
                idx += 2
                continue
        elif tok.isdigit() and idx + 1 < length and segment[idx + 1] in WRITE_REDIRECT_OPERATORS:
            if idx + 2 < length:
                targets.append(segment[idx + 2])
                idx += 3
                continue
        cleaned.append(tok)
        idx += 1
    return cleaned, targets


def _strip_prefixes(segment: list[str]) -> list[str]:
    idx = 0
    length = len(segment)
    while idx < length:
        tok = segment[idx]
        if ENV_ASSIGN_RE.match(tok):
            idx += 1
            continue
        base = os.path.basename(tok)
        if base in WRAPPER_COMMANDS:
            value_flags = WRAPPER_VALUE_FLAGS.get(base, set())
            idx += 1
            while idx < length and segment[idx].startswith("-"):
                flag = segment[idx]
                if flag in value_flags and idx + 1 < length:
                    idx += 2
                    continue
                idx += 1
            continue
        break
    return segment[idx:]


def _has_short_flag(flag_token: str, letter: str) -> bool:
    return (
        len(flag_token) >= 2
        and flag_token.startswith("-")
        and not flag_token.startswith("--")
        and letter in flag_token[1:]
    )


def _inspect_git_segment(args: list[str]) -> str | None:
    idx = 0
    length = len(args)
    while idx < length and args[idx].startswith("-"):
        tok = args[idx]
        if tok in GIT_GLOBAL_VALUE_FLAGS:
            idx += 2
            continue
        idx += 1

    if idx >= length:
        return None

    subcmd = args[idx]
    subargs = args[idx + 1 :]

    if subcmd == "push":
        options_ended = False
        positionals: list[str] = []
        for tok in subargs:
            if not options_ended and tok == "--":
                options_ended = True
                continue
            if not options_ended and tok.startswith("-"):
                if (
                    tok in ("--force", "--force-with-lease", "--force-if-includes")
                    or tok.startswith("--force-with-lease=")
                    or _has_short_flag(tok, "f")
                ):
                    return "Destructive git force-push detected."
            else:
                positionals.append(tok)
        for refspec in positionals[1:]:
            if REFSPEC_FORCE_RE.match(refspec):
                return "Destructive git force-push refspec detected."
        return None

    if subcmd == "reset":
        for tok in subargs:
            if tok == "--":
                break
            if tok == "--hard":
                return "Destructive 'git reset --hard' detected."
        return None

    if subcmd == "clean":
        for tok in subargs:
            if tok == "--":
                break
            if tok == "--force" or _has_short_flag(tok, "f"):
                return "Destructive 'git clean -f/--force' detected."
        return None

    if subcmd == "add":
        options_ended = False
        for tok in subargs:
            if not options_ended and tok == "--":
                options_ended = True
                continue
            if not options_ended and tok.startswith("-"):
                continue
            if is_secret_path(tok):
                return f"Attempting to stage secret file '{os.path.basename(tok)}' in git."
        return None

    return None


def _inspect_shell_write_segment(exe: str, args: list[str]) -> str | None:
    if exe in ("cp", "mv"):
        positionals: list[str] = []
        options_ended = False
        idx = 0
        while idx < len(args):
            tok = args[idx]
            if not options_ended and tok == "--":
                options_ended = True
                idx += 1
                continue
            if not options_ended and tok.startswith("-"):
                if tok in ("-t", "--target-directory") and idx + 1 < len(args):
                    idx += 2
                    continue
                idx += 1
                continue
            positionals.append(tok)
            idx += 1
        if len(positionals) >= 2 and is_secret_path(positionals[-1]):
            return f"Shell '{exe}' targeting secret file '{os.path.basename(positionals[-1])}'."
        return None

    if exe == "tee":
        options_ended = False
        for tok in args:
            if not options_ended and tok == "--":
                options_ended = True
                continue
            if not options_ended and tok.startswith("-"):
                continue
            if is_secret_path(tok):
                return f"Shell 'tee' writing to secret file '{os.path.basename(tok)}'."
        return None

    if exe == "sed":
        in_place = False
        options_ended = False
        for tok in args:
            if not options_ended and tok == "--":
                options_ended = True
                continue
            if not options_ended and tok.startswith("-"):
                if tok == "--in-place" or tok.startswith("--in-place=") or _has_short_flag(tok, "i"):
                    in_place = True
                continue
            if in_place and is_secret_path(tok):
                return f"In-place 'sed' modifying secret file '{os.path.basename(tok)}'."
        return None

    return None


def inspect_command(cmd: str, depth: int = 0) -> str | None:
    tokens = _tokenize_command(cmd)
    for raw_segment in _split_segments(tokens):
        segment, redirect_targets = _extract_redirection_targets(raw_segment)
        for target in redirect_targets:
            if is_secret_path(target):
                return f"Shell redirection writing to secret file '{os.path.basename(target)}'."

        stripped = _strip_prefixes(segment)
        if not stripped:
            continue

        exe = os.path.basename(stripped[0])
        args = stripped[1:]

        if exe == "git":
            reason = _inspect_git_segment(args)
            if reason:
                return reason
            continue

        if exe in SHELL_INTERPRETERS and depth < 2:
            for idx, tok in enumerate(args):
                if tok in ("-c", "-lc") and idx + 1 < len(args):
                    nested = inspect_command(args[idx + 1], depth=depth + 1)
                    if nested:
                        return nested
            continue

        write_reason = _inspect_shell_write_segment(exe, args)
        if write_reason:
            return write_reason

    return None


def extract_patch_paths(patch_text: str) -> list[str]:
    paths: list[str] = []
    for line in patch_text.splitlines():
        match = PATCH_PATH_RE.match(line)
        if match:
            paths.append(match.group(1))
    return paths


def _parse_platform_arg(argv: list[str]) -> str:
    platform = "auto"
    idx = 1
    while idx < len(argv):
        arg = argv[idx]
        if arg == "--platform" and idx + 1 < len(argv):
            platform = argv[idx + 1].strip().lower()
            idx += 2
            continue
        if arg.startswith("--platform="):
            platform = arg.split("=", 1)[1].strip().lower()
        idx += 1
    return platform if platform in ("antigravity", "claude", "codex") else "auto"


def _emit_antigravity(decision: str, reason: str | None = None) -> None:
    out: dict[str, str] = {"decision": decision}
    if reason:
        out["reason"] = reason
    print(json.dumps(out))


def _emit_hook_specific(permission_decision: str, reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": permission_decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )


def _emit_claude(decision: str, detail: str | None = None) -> None:
    if decision == "allow":
        # Neutral passthrough: empty stdout + exit 0 preserves Claude Code's native permission flow.
        return
    mapped = "ask" if decision == "force_ask" else "deny"
    if mapped == "ask":
        reason = f"[trimarketer.vibecoding] {detail} Explicit confirmation required."
    else:
        reason = f"[trimarketer.vibecoding] {detail}"
    _emit_hook_specific(mapped, reason)


def _emit_codex(decision: str, detail: str | None = None, legacy_fallback: bool = False) -> None:
    if decision == "allow":
        # Neutral passthrough: empty stdout + exit 0 lets normal Codex execution proceed.
        return
    if decision == "force_ask":
        suffix = (
            "Blocked for safety (Codex PreToolUse does not support interactive 'ask'). "
            "Review carefully and run this action manually in your terminal if intended."
        )
        if legacy_fallback:
            suffix += (
                " (Tip: re-run 'python3 scripts/install.py' to pass explicit --platform claude|codex.)"
            )
        reason = f"[trimarketer.vibecoding] {detail} {suffix}"
    else:
        reason = f"[trimarketer.vibecoding] {detail}"
    _emit_hook_specific("deny", reason)


def _evaluate_file_paths(paths: Iterable[str], is_read: bool) -> tuple[str, str | None]:
    for path_val in paths:
        if is_secret_path(path_val):
            base_name = os.path.basename(path_val.strip().strip("\"'"))
            if is_read:
                return (
                    "force_ask",
                    f"Reading secret file '{base_name}' exposes sensitive values to model context.",
                )
            return (
                "deny",
                f"Blocked modifying secret file '{base_name}'. "
                "Edit secret files manually outside the agent, or update .env.example instead.",
            )
    return ("allow", None)


def _evaluate_claude_or_codex_payload(payload: dict) -> tuple[str, str | None]:
    tool_name = str(payload.get("tool_name") or "")
    raw_input = payload.get("tool_input")
    tool_input = raw_input if isinstance(raw_input, dict) else {}

    if tool_name == "Read":
        path_val = str(
            tool_input.get("file_path")
            or tool_input.get("path")
            or tool_input.get("Path")
            or ""
        )
        return _evaluate_file_paths([path_val], is_read=True)

    if tool_name in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        paths: list[str] = []
        primary = str(
            tool_input.get("file_path")
            or tool_input.get("notebook_path")
            or tool_input.get("path")
            or tool_input.get("Path")
            or ""
        )
        if primary:
            paths.append(primary)
        edits = tool_input.get("edits")
        if isinstance(edits, list):
            for item in edits:
                if isinstance(item, dict):
                    ep = str(item.get("file_path") or item.get("path") or "")
                    if ep:
                        paths.append(ep)
        return _evaluate_file_paths(paths, is_read=False)

    if tool_name == "apply_patch":
        patch_str = str(
            tool_input.get("command")
            or tool_input.get("input")
            or tool_input.get("patch")
            or ""
        )
        return _evaluate_file_paths(extract_patch_paths(patch_str), is_read=False)

    if tool_name == "Bash":
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        reason = inspect_command(cmd)
        if reason:
            return ("force_ask", reason)
        return ("allow", None)

    return ("allow", None)


def main() -> None:
    platform = _parse_platform_arg(sys.argv)

    try:
        raw = sys.stdin.read()
        if not raw.strip():
            if platform in ("claude", "codex"):
                return
            _emit_antigravity("allow")
            return
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            if platform in ("claude", "codex"):
                return
            _emit_antigravity("allow")
            return
    except Exception:
        if platform in ("claude", "codex"):
            return
        _emit_antigravity("allow")
        return

    if platform == "claude":
        decision, detail = _evaluate_claude_or_codex_payload(payload)
        _emit_claude(decision, detail)
        return

    if platform == "codex":
        decision, detail = _evaluate_claude_or_codex_payload(payload)
        _emit_codex(decision, detail, legacy_fallback=False)
        return

    # Antigravity explicit OR auto-detected `toolCall`
    tool_call = payload.get("toolCall")
    if platform == "antigravity" or isinstance(tool_call, dict):
        if not isinstance(tool_call, dict):
            _emit_antigravity("allow")
            return
        tool_name = str(tool_call.get("name") or "")
        raw_args = tool_call.get("args")
        args = raw_args if isinstance(raw_args, dict) else {}

        if tool_name in ("read_file", "write_file", "edit_file"):
            path_val = str(
                args.get("Path")
                or args.get("TargetFile")
                or args.get("AbsolutePath")
                or args.get("path")
                or ""
            )
            decision, detail = _evaluate_file_paths(
                [path_val], is_read=(tool_name == "read_file")
            )
            if decision == "allow":
                _emit_antigravity("allow")
            elif decision == "force_ask":
                _emit_antigravity(
                    "force_ask",
                    f"[trimarketer.vibecoding] {detail} Explicit confirmation required.",
                )
            else:
                _emit_antigravity("deny", f"[trimarketer.vibecoding] {detail}")
            return

        if tool_name == "run_command":
            cmd = str(args.get("CommandLine") or args.get("command") or "")
            reason = inspect_command(cmd)
            if reason:
                _emit_antigravity(
                    "force_ask",
                    f"[trimarketer.vibecoding] {reason} Explicit confirmation required.",
                )
                return

        _emit_antigravity("allow")
        return

    # Legacy fallback when --platform was omitted on a Claude/Codex-shaped payload:
    # never infer platform from tool_name; use fail-safe neutral passthrough + conservative deny.
    if "tool_name" in payload or "hook_event_name" in payload:
        decision, detail = _evaluate_claude_or_codex_payload(payload)
        _emit_codex(decision, detail, legacy_fallback=True)
        return

    _emit_antigravity("allow")


if __name__ == "__main__":
    main()
