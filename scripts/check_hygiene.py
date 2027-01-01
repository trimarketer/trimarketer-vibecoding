#!/usr/bin/env python3
"""
Mechanical hygiene checks for the trimarketer-vibecoding repository (v2.3.1):
1. Version sync between plugin.json, README.md, Antigravity/Claude/Codex manifests, and skills/agents/rules.
2. Context budget guard on rules/AGENTS.md, adapters/claude/CLAUDE.md, adapters/codex/AGENTS.md
   (<=30 lines / <=3,000 bytes), and .agents/rules/repo-constitution.md (<=100 lines),
   plus blocking stray root AGENTS.md that breaks `agy plugin validate --strict`.
3. Plugin manifests (logo, allowed keys, relative paths, Claude `.md` agent file) and hooks.json
   integrity across Antigravity, Claude Code, and OpenAI Codex (regex matchers, explicit
   `--platform` flag, quoted `${CLAUDE_PLUGIN_ROOT}`, and executable scripts).
4. Optional shared-repository group-writable (g+w) permission check.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import stat
import sys

MAX_GLOBAL_RULE_LINES = 30
MAX_GLOBAL_RULE_BYTES = 3000
MAX_REPO_CONSTITUTION_LINES = 100

IGNORED_DIRS = {".git", "__pycache__"}
IGNORED_FILES = {".DS_Store"}

ALLOWED_PLUGIN_KEYS = {
    "name",
    "displayName",
    "version",
    "author",
    "description",
    "logo",
    "suggestedPrompts",
    "homepage",
    "repository",
    "disabled",
}

REQUIRED_ANTIGRAVITY_TOOLS = ("read_file", "write_file", "edit_file", "run_command")
REQUIRED_CLAUDE_TOOLS = ("Read", "Write", "Edit", "MultiEdit", "Bash")
REQUIRED_CODEX_TOOLS = ("Bash", "apply_patch", "Read", "Write", "Edit")

MINOR_VERSION_FILES = [
    "rules/AGENTS.md",
    "agents/trimarketer-verifier.md",
    "skills/trimarketer-build/SKILL.md",
    "skills/trimarketer-harden/SKILL.md",
    "skills/trimarketer-verify-setup/SKILL.md",
    "adapters/claude/CLAUDE.md",
    "adapters/claude/agents/trimarketer-verifier.md",
    "adapters/codex/AGENTS.md",
    "adapters/codex/agents/trimarketer-verifier.toml",
]

BUDGETED_RULE_FILES = [
    "rules/AGENTS.md",
    "adapters/claude/CLAUDE.md",
    "adapters/codex/AGENTS.md",
]


def _check_matcher_coverage(
    label: str,
    pre_groups: list,
    required_tools: tuple[str, ...],
    root: str,
    expected_platform: str,
    require_quoted_claude_root: bool = False,
) -> list[str]:
    errors: list[str] = []
    active_matchers: list[str] = []

    for group in pre_groups:
        if not isinstance(group, dict) or "matcher" not in group:
            errors.append(f"Missing 'matcher' in PreToolUse group of '{label}'")
            continue
        matcher = str(group.get("matcher") or "")
        try:
            re.compile(matcher)
        except re.error as exc:
            errors.append(
                f"Invalid PreToolUse matcher regex {matcher!r} in '{label}': {exc}"
            )
            continue
        active_matchers.append(matcher)

        handlers = group.get("hooks", [])
        if not isinstance(handlers, list) or not handlers:
            errors.append(f"Empty 'hooks' handler list in '{label}'")
            continue
        for handler in handlers:
            if not isinstance(handler, dict) or handler.get("type") != "command":
                errors.append(f"Handler in '{label}' must declare type='command'")
                continue
            cmd = str(handler.get("command") or "").strip()
            if not cmd:
                errors.append(f"Empty handler command in '{label}'")
                continue

            if require_quoted_claude_root and "${CLAUDE_PLUGIN_ROOT}" in cmd:
                if '"${CLAUDE_PLUGIN_ROOT}/' not in cmd:
                    errors.append(
                        f"Handler command in '{label}' must wrap ${{CLAUDE_PLUGIN_ROOT}} path in double quotes for space-containing install paths"
                    )

            try:
                parts = shlex.split(cmd, posix=True)
            except ValueError as exc:
                errors.append(f"Malformed shell quoting in '{label}' command {cmd!r}: {exc}")
                continue

            # Require explicit `--platform <expected_platform>` flag
            has_platform = False
            for idx, part in enumerate(parts):
                if part == "--platform" and idx + 1 < len(parts) and parts[idx + 1] == expected_platform:
                    has_platform = True
                elif part == f"--platform={expected_platform}":
                    has_platform = True
            if not has_platform:
                errors.append(
                    f"Handler command in '{label}' must pass explicit '--platform {expected_platform}'"
                )

            for part in parts:
                rel = None
                if part.startswith("./"):
                    rel = part
                elif part.startswith("${CLAUDE_PLUGIN_ROOT}/"):
                    rel = "./" + part[len("${CLAUDE_PLUGIN_ROOT}/") :]
                if rel:
                    script_full = os.path.normpath(os.path.join(root, rel))
                    if not os.path.isfile(script_full):
                        errors.append(
                            f"Missing hook script referenced by {label}: {rel}"
                        )
                    elif not os.access(script_full, os.X_OK):
                        errors.append(
                            f"Hook script referenced by {label} is not executable: "
                            f"{rel} (fix: chmod +x '{rel}')"
                        )

    for required_tool in required_tools:
        covered = any(
            m in ("*", "") or bool(re.search(m, required_tool))
            for m in active_matchers
        )
        if not covered:
            errors.append(
                f"{label} PreToolUse matcher does not cover required tool '{required_tool}'"
            )

    return errors


def check_version_sync(root: str) -> list[str]:
    errors: list[str] = []
    plugin_path = os.path.join(root, "plugin.json")
    if not os.path.isfile(plugin_path):
        return ["Missing plugin.json"]

    try:
        with open(plugin_path, encoding="utf-8") as f:
            plugin = json.load(f)
    except Exception as exc:
        return [f"Invalid JSON in plugin.json: {exc}"]

    version = str(plugin.get("version") or "").strip()
    match = re.match(r"^(\d+\.\d+)\.\d+$", version)
    if not match:
        return [f"plugin.json has invalid semver 'version': {version!r}"]
    major_minor = match.group(1)

    readme_path = os.path.join(root, "README.md")
    if not os.path.isfile(readme_path):
        errors.append("Missing README.md")
    else:
        with open(readme_path, encoding="utf-8") as f:
            readme_text = f.read()
        expected_tag = f"(v{version})"
        if expected_tag not in readme_text:
            errors.append(f"Version mismatch in README.md: expected '{expected_tag}'")

    for manifest_rel in (
        ".claude-plugin/plugin.json",
        ".claude-plugin/marketplace.json",
        ".codex-plugin/plugin.json",
    ):
        full = os.path.join(root, manifest_rel)
        if not os.path.isfile(full):
            errors.append(f"Missing expected manifest file: {manifest_rel}")
            continue
        try:
            with open(full, encoding="utf-8") as f:
                mdata = json.load(f)
        except Exception as exc:
            errors.append(f"Invalid JSON in {manifest_rel}: {exc}")
            continue
        if str(mdata.get("version") or "").strip() != version:
            errors.append(
                f"Version mismatch in {manifest_rel}: expected '{version}', got {mdata.get('version')!r}"
            )

    expected_minor = f"v{major_minor}"
    for rel in MINOR_VERSION_FILES:
        full = os.path.join(root, rel)
        if not os.path.isfile(full):
            errors.append(f"Missing expected versioned file: {rel}")
            continue
        with open(full, encoding="utf-8") as f:
            text = f.read()
        if expected_minor not in text:
            errors.append(f"Version mismatch in {rel}: expected '{expected_minor}'")

    return errors


def check_context_budget(root: str) -> list[str]:
    errors: list[str] = []

    for rel in BUDGETED_RULE_FILES:
        rule_path = os.path.join(root, rel)
        if not os.path.isfile(rule_path):
            errors.append(f"Missing {rel}")
            continue
        with open(rule_path, "rb") as f:
            raw = f.read()
        lines = raw.decode("utf-8").splitlines()
        if len(lines) > MAX_GLOBAL_RULE_LINES:
            errors.append(
                f"Context budget exceeded in {rel}: "
                f"{len(lines)} lines > {MAX_GLOBAL_RULE_LINES} max"
            )
        if len(raw) > MAX_GLOBAL_RULE_BYTES:
            errors.append(
                f"Context budget exceeded in {rel}: "
                f"{len(raw)} bytes > {MAX_GLOBAL_RULE_BYTES} max"
            )

    stray_root_agents = os.path.join(root, "AGENTS.md")
    if os.path.exists(stray_root_agents):
        errors.append(
            "Stray root AGENTS.md found (move repo-only rules to "
            ".agents/rules/repo-constitution.md so 'agy plugin validate --strict' passes)"
        )

    repo_constitution = os.path.join(root, ".agents", "rules", "repo-constitution.md")
    if not os.path.isfile(repo_constitution):
        errors.append("Missing .agents/rules/repo-constitution.md")
    else:
        with open(repo_constitution, encoding="utf-8") as f:
            lines = f.read().splitlines()
        if len(lines) > MAX_REPO_CONSTITUTION_LINES:
            errors.append(
                f"Context budget exceeded in .agents/rules/repo-constitution.md: "
                f"{len(lines)} lines > {MAX_REPO_CONSTITUTION_LINES} max"
            )

    return errors


def check_plugin_and_hooks(root: str) -> list[str]:
    errors: list[str] = []

    # 1. Antigravity plugin.json
    plugin_path = os.path.join(root, "plugin.json")
    if os.path.isfile(plugin_path):
        try:
            with open(plugin_path, encoding="utf-8") as f:
                plugin = json.load(f)
        except Exception as exc:
            errors.append(f"Invalid JSON in plugin.json: {exc}")
            plugin = {}

        if isinstance(plugin, dict):
            unknown = set(plugin.keys()) - ALLOWED_PLUGIN_KEYS
            if unknown:
                errors.append(
                    f"Unknown top-level keys in plugin.json: {sorted(unknown)}"
                )
            logo = str(plugin.get("logo") or "").strip()
            if not logo:
                errors.append("plugin.json must define a relative 'logo' path")
            elif logo.startswith("/") or "://" in logo:
                errors.append(
                    f"plugin.json 'logo' must be a relative path, got: {logo!r}"
                )
            elif not os.path.isfile(os.path.join(root, logo)):
                errors.append(
                    f"Missing plugin logo file referenced by plugin.json: {logo}"
                )

    # 2. Antigravity hooks.json
    hooks_path = os.path.join(root, "hooks.json")
    if not os.path.isfile(hooks_path):
        errors.append("Missing hooks.json")
    else:
        try:
            with open(hooks_path, encoding="utf-8") as f:
                hooks = json.load(f)
        except Exception as exc:
            errors.append(f"Invalid JSON in hooks.json: {exc}")
            hooks = None

        if hooks is not None:
            if not isinstance(hooks, dict) or not hooks:
                errors.append("hooks.json must be a non-empty JSON object")
            else:
                active_pre: list = []
                for hook_name, spec in hooks.items():
                    if not isinstance(spec, dict):
                        errors.append(f"Hook '{hook_name}' in hooks.json must be an object")
                        continue
                    pre_groups = spec.get("PreToolUse", [])
                    if not isinstance(pre_groups, list):
                        errors.append(f"PreToolUse in hook '{hook_name}' must be a list")
                        continue
                    if spec.get("enabled", True) is not False:
                        active_pre.extend(pre_groups)
                errors.extend(
                    _check_matcher_coverage(
                        "hooks.json",
                        active_pre,
                        REQUIRED_ANTIGRAVITY_TOOLS,
                        root,
                        expected_platform="antigravity",
                    )
                )

    # 3. Claude Code plugin manifest (.md agents rule) + hooks.json
    claude_plugin_path = os.path.join(root, ".claude-plugin", "plugin.json")
    if os.path.isfile(claude_plugin_path):
        try:
            with open(claude_plugin_path, encoding="utf-8") as f:
                cplugin = json.load(f)
            for key in ("skills", "hooks"):
                rel = str(cplugin.get(key) or "").strip()
                if not rel or not os.path.exists(os.path.normpath(os.path.join(root, rel))):
                    errors.append(
                        f"Missing or broken '{key}' path in .claude-plugin/plugin.json: {rel!r}"
                    )
            raw_agents = cplugin.get("agents")
            agent_entries = (
                [raw_agents]
                if isinstance(raw_agents, str)
                else (raw_agents if isinstance(raw_agents, list) else [])
            )
            if not agent_entries:
                errors.append("Missing 'agents' entry in .claude-plugin/plugin.json")
            for agent_rel in agent_entries:
                if not isinstance(agent_rel, str) or not agent_rel.endswith(".md"):
                    errors.append(
                        f".claude-plugin/plugin.json 'agents' entries must end with '.md', got: {agent_rel!r}"
                    )
                elif not os.path.isfile(os.path.normpath(os.path.join(root, agent_rel))):
                    errors.append(
                        f"Missing Claude agent file referenced by .claude-plugin/plugin.json: {agent_rel!r}"
                    )
        except Exception as exc:
            errors.append(f"Invalid JSON in .claude-plugin/plugin.json: {exc}")

    claude_hooks_path = os.path.join(root, "adapters", "claude", "hooks.json")
    if not os.path.isfile(claude_hooks_path):
        errors.append("Missing adapters/claude/hooks.json")
    else:
        try:
            with open(claude_hooks_path, encoding="utf-8") as f:
                chooks = json.load(f)
            pre = chooks.get("hooks", {}).get("PreToolUse", [])
            if not isinstance(pre, list):
                errors.append("adapters/claude/hooks.json must define hooks.PreToolUse list")
            else:
                errors.extend(
                    _check_matcher_coverage(
                        "adapters/claude/hooks.json",
                        pre,
                        REQUIRED_CLAUDE_TOOLS,
                        root,
                        expected_platform="claude",
                        require_quoted_claude_root=True,
                    )
                )
        except Exception as exc:
            errors.append(f"Invalid JSON in adapters/claude/hooks.json: {exc}")

    # 4. Codex marketplace, plugin manifest, hooks.json, and verifier TOML
    codex_plugin_path = os.path.join(root, ".codex-plugin", "plugin.json")
    if os.path.isfile(codex_plugin_path):
        try:
            with open(codex_plugin_path, encoding="utf-8") as f:
                xplugin = json.load(f)
            skills_rel = str(xplugin.get("skills") or "").strip()
            if not skills_rel or not os.path.isdir(
                os.path.normpath(os.path.join(root, skills_rel))
            ):
                errors.append(
                    f"Missing or broken 'skills' directory in .codex-plugin/plugin.json: {skills_rel!r}"
                )
        except Exception as exc:
            errors.append(f"Invalid JSON in .codex-plugin/plugin.json: {exc}")

    codex_market_path = os.path.join(root, ".agents", "plugins", "marketplace.json")
    if not os.path.isfile(codex_market_path):
        errors.append("Missing .agents/plugins/marketplace.json")
    else:
        try:
            with open(codex_market_path, encoding="utf-8") as f:
                cmkt = json.load(f)
            if not isinstance(cmkt, dict) or not cmkt.get("plugins"):
                errors.append(".agents/plugins/marketplace.json must define non-empty 'plugins'")
        except Exception as exc:
            errors.append(f"Invalid JSON in .agents/plugins/marketplace.json: {exc}")

    codex_hooks_path = os.path.join(root, "adapters", "codex", "hooks.json")
    if not os.path.isfile(codex_hooks_path):
        errors.append("Missing adapters/codex/hooks.json")
    else:
        try:
            with open(codex_hooks_path, encoding="utf-8") as f:
                xhooks = json.load(f)
            pre = xhooks.get("hooks", {}).get("PreToolUse", [])
            if not isinstance(pre, list):
                errors.append("adapters/codex/hooks.json must define hooks.PreToolUse list")
            else:
                errors.extend(
                    _check_matcher_coverage(
                        "adapters/codex/hooks.json",
                        pre,
                        REQUIRED_CODEX_TOOLS,
                        root,
                        expected_platform="codex",
                    )
                )
        except Exception as exc:
            errors.append(f"Invalid JSON in adapters/codex/hooks.json: {exc}")

    codex_toml_path = os.path.join(
        root, "adapters", "codex", "agents", "trimarketer-verifier.toml"
    )
    if not os.path.isfile(codex_toml_path):
        errors.append("Missing adapters/codex/agents/trimarketer-verifier.toml")
    else:
        with open(codex_toml_path, encoding="utf-8") as f:
            toml_text = f.read()
        if sys.version_info >= (3, 11):
            import tomllib

            try:
                parsed = tomllib.loads(toml_text)
                for req in ("name", "description", "sandbox_mode", "developer_instructions"):
                    if not parsed.get(req):
                        errors.append(
                            f"Missing required TOML key '{req}' in adapters/codex/agents/trimarketer-verifier.toml"
                        )
            except Exception as exc:
                errors.append(
                    f"Invalid TOML in adapters/codex/agents/trimarketer-verifier.toml: {exc}"
                )
        else:
            for req in ("name =", "description =", "sandbox_mode =", "developer_instructions ="):
                if req not in toml_text:
                    errors.append(
                        f"Missing required TOML key '{req}' in adapters/codex/agents/trimarketer-verifier.toml"
                    )

    return errors


def check_shared_permissions(root: str) -> list[str]:
    errors: list[str] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_DIRS)
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir != ".":
            mode = os.stat(dirpath).st_mode
            if not (mode & stat.S_IWGRP):
                errors.append(
                    f"Missing group-write (g+w) permission on directory '{rel_dir}' "
                    f"(fix: chmod g+w '{dirpath}')"
                )
        for fname in sorted(filenames):
            if fname in IGNORED_FILES or fname.startswith("._") or fname.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, fname)
            if os.path.islink(full):
                continue
            mode = os.stat(full).st_mode
            if not (mode & stat.S_IWGRP):
                rel = os.path.relpath(full, root)
                errors.append(
                    f"Missing group-write (g+w) permission on file '{rel}' "
                    f"(fix: chmod g+w '{full}')"
                )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Run repository hygiene checks.")
    parser.add_argument(
        "--root",
        default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        help="Repository root directory to inspect",
    )
    parser.add_argument(
        "--check-shared-perms",
        action="store_true",
        help="Also verify group-writable (g+w) mode bits for multi-user shared checkouts",
    )
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    errors = (
        check_version_sync(root)
        + check_context_budget(root)
        + check_plugin_and_hooks(root)
    )
    if args.check_shared_perms:
        errors += check_shared_permissions(root)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    label = (
        "version sync, context budget, multi-platform manifests/hooks, g+w permissions"
        if args.check_shared_perms
        else "version sync, context budget, multi-platform manifests/hooks"
    )
    print(f"Hygiene checks OK ({label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
