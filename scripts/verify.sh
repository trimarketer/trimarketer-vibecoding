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

with open("plugin.json", encoding="utf-8") as f:
    plugin = json.load(f)
if not plugin.get("name") or not plugin.get("description"):
    sys.exit("plugin.json must define non-empty 'name' and 'description'")

# Verify frontmatter & relative markdown links in skills, agents, and top-level docs
md_files_to_check_links = ["README.md", "CONTRIBUTING.md"]

for entry in sorted(os.listdir("skills")):
    skill_file = os.path.join("skills", entry, "SKILL.md")
    if not os.path.isfile(skill_file):
        continue
    text = open(skill_file, encoding="utf-8").read()
    if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
        sys.exit(f"Invalid YAML frontmatter in {skill_file}")
    md_files_to_check_links.append(skill_file)

for doc_file in md_files_to_check_links:
    if not os.path.isfile(doc_file):
        continue
    text = open(doc_file, encoding="utf-8").read()
    for match in re.finditer(r"\[[^\]]+\]\((\./[^)#]+|\.\./[^)#]+)", text):
        target = os.path.normpath(os.path.join(os.path.dirname(doc_file) or ".", match.group(1)))
        if not os.path.exists(target):
            sys.exit(f"Broken relative link in {doc_file}: {match.group(1)}")

for entry in sorted(os.listdir("agents")):
    if not entry.endswith(".md"):
        continue
    agent_file = os.path.join("agents", entry)
    text = open(agent_file, encoding="utf-8").read()
    if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
        sys.exit(f"Invalid YAML frontmatter in {agent_file}")

print("Manifests, frontmatter, and relative links OK")
PY

if command -v agy >/dev/null 2>&1; then
  agy plugin validate "$REPO_ROOT" --strict >/dev/null
  echo "Antigravity CLI strict validation (agy plugin validate --strict) OK"
fi

echo "=== [2/5] Static Syntax & Template Fail-Closed Check ==="
for py_file in hooks/*.py scripts/*.py tests/*.py; do
  python3 -m ast "$py_file" > /dev/null
done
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

echo "=== [5/5] Runtime Hook Smoke Check (via hooks.json matcher dispatch) ==="
python3 - <<'PY'
import json
import re
import subprocess
import sys

with open("hooks.json", encoding="utf-8") as f:
    hooks = json.load(f)

pre_groups = []
for spec in hooks.values():
    if isinstance(spec, dict) and spec.get("enabled", True) is not False:
        pre_groups.extend(spec.get("PreToolUse", []))

checks = [
    ({"toolCall": {"name": "read_file", "args": {"Path": ".env"}}}, "force_ask"),
    ({"toolCall": {"name": "read_file", "args": {"Path": ".env.example"}}}, "allow"),
    ({"toolCall": {"name": "write_file", "args": {"Path": ".env"}}}, "deny"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git -C /tmp push -f"}}}, "force_ask"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}, "allow"),
]

for payload, expected in checks:
    tool_name = payload["toolCall"]["name"]
    matched_cmds = []
    for group in pre_groups:
        matcher = group.get("matcher", "")
        if matcher in ("*", "") or re.search(matcher, tool_name):
            for handler in group.get("hooks", []):
                matched_cmds.append(handler["command"])
    if not matched_cmds:
        sys.exit(f"No PreToolUse matcher in hooks.json matched tool '{tool_name}'")
    for cmd in matched_cmds:
        proc = subprocess.run(cmd, shell=True, input=json.dumps(payload), text=True, capture_output=True)
        if proc.returncode != 0:
            sys.exit(f"Hook command failed ({proc.returncode}): {proc.stderr}")
        out = json.loads(proc.stdout)
        if out.get("decision") != expected:
            sys.exit(f"Tool '{tool_name}': expected {expected}, got {out}")

print("Runtime hook smoke check (matcher + command execution) OK")
PY

echo "=== VERIFY PASSED ==="
