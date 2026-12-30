#!/usr/bin/env python3
"""
Mechanical hygiene checks for the trimarketer-vibecoding repository:
1. Version sync between plugin.json and docs/rules/agents/skills.
2. Context budget guard on rules/AGENTS.md and .agents/rules/repo-constitution.md
   (plus blocking stray root AGENTS.md that breaks `agy plugin validate --strict`).
3. Plugin manifest (logo existence, allowed keys) and hooks.json integrity
   (valid regex matchers covering all required tools + executable hook scripts).
4. Optional shared-repository group-writable (g+w) permission check.
"""

from __future__ import annotations

import argparse
import json
import os
import re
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

REQUIRED_HOOK_TOOLS = ("read_file", "write_file", "edit_file", "run_command")

MINOR_VERSION_FILES = [
    "rules/AGENTS.md",
    "agents/trimarketer-verifier.md",
    "skills/trimarketer-build/SKILL.md",
    "skills/trimarketer-harden/SKILL.md",
    "skills/trimarketer-verify-setup/SKILL.md",
]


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

    global_rule = os.path.join(root, "rules", "AGENTS.md")
    if not os.path.isfile(global_rule):
        errors.append("Missing rules/AGENTS.md")
    else:
        with open(global_rule, "rb") as f:
            raw = f.read()
        lines = raw.decode("utf-8").splitlines()
        if len(lines) > MAX_GLOBAL_RULE_LINES:
            errors.append(
                f"Context budget exceeded in rules/AGENTS.md: "
                f"{len(lines)} lines > {MAX_GLOBAL_RULE_LINES} max"
            )
        if len(raw) > MAX_GLOBAL_RULE_BYTES:
            errors.append(
                f"Context budget exceeded in rules/AGENTS.md: "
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

    hooks_path = os.path.join(root, "hooks.json")
    if not os.path.isfile(hooks_path):
        errors.append("Missing hooks.json")
        return errors

    try:
        with open(hooks_path, encoding="utf-8") as f:
            hooks = json.load(f)
    except Exception as exc:
        return errors + [f"Invalid JSON in hooks.json: {exc}"]

    if not isinstance(hooks, dict) or not hooks:
        return errors + ["hooks.json must be a non-empty JSON object"]

    active_matchers: list[str] = []
    for hook_name, spec in hooks.items():
        if not isinstance(spec, dict):
            errors.append(f"Hook '{hook_name}' in hooks.json must be an object")
            continue
        is_enabled = spec.get("enabled", True) is not False
        pre_groups = spec.get("PreToolUse", [])
        if not isinstance(pre_groups, list):
            errors.append(f"PreToolUse in hook '{hook_name}' must be a list")
            continue
        for group in pre_groups:
            if not isinstance(group, dict) or "matcher" not in group:
                errors.append(f"Missing 'matcher' in PreToolUse group of '{hook_name}'")
                continue
            matcher = str(group.get("matcher") or "")
            try:
                re.compile(matcher)
            except re.error as exc:
                errors.append(
                    f"Invalid PreToolUse matcher regex {matcher!r} in '{hook_name}': {exc}"
                )
                continue
            if is_enabled:
                active_matchers.append(matcher)

            handlers = group.get("hooks", [])
            if not isinstance(handlers, list) or not handlers:
                errors.append(f"Empty 'hooks' handler list in '{hook_name}'")
                continue
            for handler in handlers:
                if not isinstance(handler, dict) or handler.get("type") != "command":
                    errors.append(
                        f"Handler in '{hook_name}' must declare type='command'"
                    )
                    continue
                cmd = str(handler.get("command") or "").strip()
                if not cmd:
                    errors.append(f"Empty handler command in '{hook_name}'")
                    continue
                for part in cmd.split():
                    if part.startswith("./"):
                        script_full = os.path.normpath(os.path.join(root, part))
                        if not os.path.isfile(script_full):
                            errors.append(
                                f"Missing hook script referenced by hooks.json: {part}"
                            )
                        elif not os.access(script_full, os.X_OK):
                            errors.append(
                                f"Hook script referenced by hooks.json is not executable: "
                                f"{part} (fix: chmod +x '{part}')"
                            )

    for required_tool in REQUIRED_HOOK_TOOLS:
        covered = any(
            m in ("*", "") or bool(re.search(m, required_tool))
            for m in active_matchers
        )
        if not covered:
            errors.append(
                f"hooks.json PreToolUse matcher does not cover required tool '{required_tool}'"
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
        "version sync, context budget, plugin/hooks schema, g+w permissions"
        if args.check_shared_perms
        else "version sync, context budget, plugin/hooks schema"
    )
    print(f"Hygiene checks OK ({label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
