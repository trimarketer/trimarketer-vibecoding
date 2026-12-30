#!/usr/bin/env bash
# trimarketer.vibecoding — Self-Verification Harness
# Proves plugin manifests, hooks, templates, skills, and unit tests are valid and working.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

export PYTHONDONTWRITEBYTECODE=1

echo "=== [1/5] Manifest & Plugin Schema Validation ==="
python3 - <<'PY'
import json
import os
import re
import sys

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

with open("plugin.json", encoding="utf-8") as f:
    plugin = json.load(f)
unknown = set(plugin.keys()) - ALLOWED_PLUGIN_KEYS
if unknown:
    sys.exit(f"Unknown top-level keys in plugin.json: {sorted(unknown)}")
if not plugin.get("name") or not plugin.get("description"):
    sys.exit("plugin.json must define non-empty 'name' and 'description'")

with open("hooks.json", encoding="utf-8") as f:
    hooks = json.load(f)
if not isinstance(hooks, dict) or not hooks:
    sys.exit("hooks.json must be a non-empty object")

for hook_name, spec in hooks.items():
    for group in spec.get("PreToolUse", []):
        if "matcher" not in group or not group.get("hooks"):
            sys.exit(f"Invalid PreToolUse group in hook '{hook_name}'")
        for handler in group["hooks"]:
            cmd = handler.get("command", "")
            parts = cmd.split()
            script_candidates = [p for p in parts if p.startswith("./")]
            for rel in script_candidates:
                if not os.path.isfile(rel):
                    sys.exit(f"Missing hook script referenced by hooks.json: {rel}")

# Verify frontmatter & relative markdown links in skills and agents
for root_dir, filename in (("skills", "SKILL.md"),):
    for entry in sorted(os.listdir(root_dir)):
        skill_file = os.path.join(root_dir, entry, filename)
        if not os.path.isfile(skill_file):
            continue
        text = open(skill_file, encoding="utf-8").read()
        if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
            sys.exit(f"Invalid YAML frontmatter in {skill_file}")
        for match in re.finditer(r"\[[^\]]+\]\((\./[^)]+|\.\./[^)]+)\)", text):
            target = os.path.normpath(os.path.join(os.path.dirname(skill_file), match.group(1)))
            if not os.path.exists(target):
                sys.exit(f"Broken relative link in {skill_file}: {match.group(1)}")

for entry in sorted(os.listdir("agents")):
    if not entry.endswith(".md"):
        continue
    agent_file = os.path.join("agents", entry)
    text = open(agent_file, encoding="utf-8").read()
    if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
        sys.exit(f"Invalid YAML frontmatter in {agent_file}")

print("Manifests, hooks.json, frontmatter, and relative links OK")
PY

echo "=== [2/5] Static Syntax & Template Fail-Closed Check ==="
python3 -m ast hooks/protect-secrets.py > /dev/null
python3 -m ast scripts/check_hygiene.py > /dev/null
python3 -m ast tests/test_protect_secrets.py > /dev/null
python3 -m ast tests/test_check_hygiene.py > /dev/null
bash -n scripts/verify.sh
bash -n skills/trimarketer-build/resources/verify.template.sh
if bash skills/trimarketer-build/resources/verify.template.sh >/dev/null 2>&1; then
  echo "ERROR: verify.template.sh exited 0 while unconfigured (must fail closed)" >&2
  exit 1
fi
echo "Syntax and fail-closed template checks OK"

echo "=== [3/5] Hygiene, Version Sync & Context Budget Check ==="
python3 scripts/check_hygiene.py

echo "=== [4/5] Automated Unit Tests ==="
python3 -m unittest discover -s tests -v

echo "=== [5/5] Runtime Hook Smoke Check (via hooks.json command) ==="
python3 - <<'PY'
import json
import subprocess
import sys

with open("hooks.json", encoding="utf-8") as f:
    hooks = json.load(f)

cmd = hooks["trimarketer-safety-guard"]["PreToolUse"][0]["hooks"][0]["command"]
checks = [
    ({"toolCall": {"name": "write_file", "args": {"Path": ".env"}}}, "deny"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git -C /tmp push -f"}}}, "force_ask"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}, "allow"),
]

for payload, expected in checks:
    proc = subprocess.run(cmd, shell=True, input=json.dumps(payload), text=True, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"Hook command failed ({proc.returncode}): {proc.stderr}")
    out = json.loads(proc.stdout)
    if out.get("decision") != expected:
        sys.exit(f"Expected {expected}, got {out}")

print("Runtime hook smoke check OK")
PY

echo "=== VERIFY PASSED ==="
