#!/usr/bin/env python3
"""
Mechanical hygiene checks for the trimarketer-vibecoding shared repository:
1. Version sync between plugin.json and docs/rules/agents/skills.
2. Context budget guard on rules/AGENTS.md and root AGENTS.md.
3. Shared-repository group-writable (g+w) permission check for multi-user editing.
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
MAX_ROOT_AGENTS_LINES = 100

IGNORED_DIRS = {".git", "__pycache__"}
IGNORED_FILES = {".DS_Store"}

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

    with open(plugin_path, encoding="utf-8") as f:
        plugin = json.load(f)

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

    root_agents = os.path.join(root, "AGENTS.md")
    if not os.path.isfile(root_agents):
        errors.append("Missing root AGENTS.md")
    else:
        with open(root_agents, encoding="utf-8") as f:
            lines = f.read().splitlines()
        if len(lines) > MAX_ROOT_AGENTS_LINES:
            errors.append(
                f"Context budget exceeded in AGENTS.md: "
                f"{len(lines)} lines > {MAX_ROOT_AGENTS_LINES} max"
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

    errors = check_version_sync(root) + check_context_budget(root)
    if args.check_shared_perms:
        errors += check_shared_permissions(root)
    if errors:
        for err in errors:
            print(f"ERROR: {err}", file=sys.stderr)
        return 1

    label = (
        "version sync, context budget, g+w permissions"
        if args.check_shared_perms
        else "version sync, context budget"
    )
    print(f"Hygiene checks OK ({label})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
