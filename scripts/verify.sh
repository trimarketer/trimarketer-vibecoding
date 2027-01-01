#!/usr/bin/env bash
# trimarketer.vibecoding — Self-Verification Harness (v2.3.1)
# Proves manifests, hooks (Antigravity + Claude Code + Codex), installer, templates, skills, and tests work.
# Pass `--require-all-clis` for full 3-CLI release sign-off (exits 2 INCOMPLETE if agy, claude, or codex is missing).

set -euo pipefail

REQUIRE_ALL_CLIS=0
for arg in "$@"; do
  case "$arg" in
    --require-all-clis)
      REQUIRE_ALL_CLIS=1
      ;;
    *)
      echo "ERROR: Unknown option '$arg' (supported: --require-all-clis)" >&2
      exit 1
      ;;
  esac
done

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

export PYTHONDONTWRITEBYTECODE=1

echo "=== [1/5] Manifest, Multi-Platform Schema & Live CLI Validation ==="
python3 - <<'PY'
import json
import os
import re
import sys

with open("plugin.json", encoding="utf-8") as f:
    plugin = json.load(f)
if not plugin.get("name") or not plugin.get("description"):
    sys.exit("plugin.json must define non-empty 'name' and 'description'")

md_files_to_check_links = ["README.md", "CONTRIBUTING.md"]

for entry in sorted(os.listdir("skills")):
    skill_file = os.path.join("skills", entry, "SKILL.md")
    if not os.path.isfile(skill_file):
        continue
    with open(skill_file, encoding="utf-8") as f:
        text = f.read()
    if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
        sys.exit(f"Invalid YAML frontmatter in {skill_file}")
    md_files_to_check_links.append(skill_file)

for doc_file in md_files_to_check_links:
    if not os.path.isfile(doc_file):
        continue
    with open(doc_file, encoding="utf-8") as f:
        text = f.read()
    for match in re.finditer(r"\[[^\]]+\]\((\./[^)#]+|\.\./[^)#]+)", text):
        target = os.path.normpath(os.path.join(os.path.dirname(doc_file) or ".", match.group(1)))
        if not os.path.exists(target):
            sys.exit(f"Broken relative link in {doc_file}: {match.group(1)}")

for agent_dir in ("agents", os.path.join("adapters", "claude", "agents")):
    for entry in sorted(os.listdir(agent_dir)):
        if not entry.endswith(".md"):
            continue
        agent_file = os.path.join(agent_dir, entry)
        with open(agent_file, encoding="utf-8") as f:
            text = f.read()
        if not text.startswith("---\n") or "\nname:" not in text or "\ndescription:" not in text:
            sys.exit(f"Invalid YAML frontmatter in {agent_file}")

print("Manifests, frontmatter, and relative links OK")
PY

MISSING_CLIS=()

if command -v agy >/dev/null 2>&1; then
  agy plugin validate "$REPO_ROOT" --strict >/dev/null
  echo "Antigravity CLI strict validation (agy plugin validate --strict) OK"
else
  MISSING_CLIS+=("agy")
  echo "INFO: agy CLI not installed on PATH (live agy validation skipped)"
fi

if command -v claude >/dev/null 2>&1; then
  claude plugin validate "$REPO_ROOT" >/dev/null
  claude plugin validate "$REPO_ROOT/.claude-plugin/plugin.json" >/dev/null
  echo "Claude Code CLI validation (claude plugin validate . & .claude-plugin/plugin.json) OK"
else
  MISSING_CLIS+=("claude")
  echo "INFO: claude CLI not installed on PATH (live claude plugin validate skipped)"
fi

if command -v codex >/dev/null 2>&1; then
  echo "OpenAI Codex CLI detected ($(codex --version 2>&1 | head -n 1)); isolated live tests run in Stage [4/5]"
else
  MISSING_CLIS+=("codex")
  echo "INFO: codex CLI not installed on PATH (live codex CLI validation skipped)"
fi

if [ "$REQUIRE_ALL_CLIS" -eq 1 ] && [ "${#MISSING_CLIS[@]}" -gt 0 ]; then
  echo "INCOMPLETE: missing required platform CLI(s) for full 3-platform release sign-off: ${MISSING_CLIS[*]}. Install missing CLI(s) and re-run './scripts/verify.sh --require-all-clis'." >&2
  exit 2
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

echo "=== [3/5] Hygiene, Version Sync, Context Budget & Multi-Platform Schema Check ==="
python3 scripts/check_hygiene.py

echo "=== [4/5] Automated Unit & Regression Tests ==="
python3 -m unittest discover -s tests -v

echo "=== [5/5] Runtime Hook Smoke Check (Antigravity + Claude Code + Codex Matcher Dispatch) ==="
python3 - <<'PY'
import json
import os
import re
import subprocess
import sys

# 1. Antigravity hooks.json dispatch (explicit allow / force_ask / deny JSON)
with open("hooks.json", encoding="utf-8") as f:
    agy_hooks = json.load(f)
agy_groups = [
    g
    for spec in agy_hooks.values()
    if isinstance(spec, dict) and spec.get("enabled", True) is not False
    for g in spec.get("PreToolUse", [])
]
for payload, expected in (
    ({"toolCall": {"name": "read_file", "args": {"Path": ".env"}}}, "force_ask"),
    ({"toolCall": {"name": "read_file", "args": {"Path": ".env.example"}}}, "allow"),
    ({"toolCall": {"name": "write_file", "args": {"Path": ".env"}}}, "deny"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git -C /tmp push -f"}}}, "force_ask"),
    ({"toolCall": {"name": "run_command", "args": {"CommandLine": "git status"}}}, "allow"),
):
    tname = payload["toolCall"]["name"]
    cmds = [
        h["command"]
        for g in agy_groups
        if g.get("matcher", "") in ("*", "") or re.search(g["matcher"], tname)
        for h in g.get("hooks", [])
    ]
    if not cmds:
        sys.exit(f"Antigravity hooks.json matcher missed tool '{tname}'")
    proc = subprocess.run(cmds[0], shell=True, input=json.dumps(payload), text=True, capture_output=True)
    if proc.returncode != 0 or json.loads(proc.stdout).get("decision") != expected:
        sys.exit(f"Antigravity smoke failed for {tname}: rc={proc.returncode} out={proc.stdout!r}")

# 2. Claude Code adapter hooks.json dispatch (ask / deny JSON; empty stdout neutral passthrough on safe calls)
with open("adapters/claude/hooks.json", encoding="utf-8") as f:
    claude_groups = json.load(f)["hooks"]["PreToolUse"]
claude_env = os.environ.copy()
claude_env["CLAUDE_PLUGIN_ROOT"] = os.getcwd()
for payload, expected in (
    ({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": ".env"}}, "ask"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": ".env"}}, "deny"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git push -f origin main"}}, "ask"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "npm run build"}}, None),
):
    tname = payload["tool_name"]
    cmds = [
        h["command"]
        for g in claude_groups
        if re.search(g.get("matcher", ""), tname)
        for h in g.get("hooks", [])
    ]
    if not cmds:
        sys.exit(f"Claude hooks.json matcher missed tool '{tname}'")
    proc = subprocess.run(cmds[0], shell=True, env=claude_env, input=json.dumps(payload), text=True, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"Claude smoke exited {proc.returncode}: {proc.stderr}")
    if expected is None:
        if proc.stdout.strip() != "":
            sys.exit(f"Claude safe call must emit empty stdout, got: {proc.stdout!r}")
    elif json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] != expected:
        sys.exit(f"Claude smoke failed for {tname}: out={proc.stdout!r}")

# 3. Codex adapter hooks.json dispatch (deny on secret reads/writes/apply_patch & risky Bash; empty stdout on safe calls)
with open("adapters/codex/hooks.json", encoding="utf-8") as f:
    codex_groups = json.load(f)["hooks"]["PreToolUse"]
for payload, expected in (
    ({"hook_event_name": "PreToolUse", "tool_name": "apply_patch", "tool_input": {"command": "*** Begin Patch\n*** Add File: .env\n+K=1\n*** End Patch\n"}}, "deny"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": ".env"}}, "deny"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git reset --hard"}}, "deny"),
    ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "npm run build"}}, None),
):
    tname = payload["tool_name"]
    cmds = [
        h["command"]
        for g in codex_groups
        if re.search(g.get("matcher", ""), tname)
        for h in g.get("hooks", [])
    ]
    if not cmds:
        sys.exit(f"Codex hooks.json matcher missed tool '{tname}'")
    proc = subprocess.run(cmds[0], shell=True, input=json.dumps(payload), text=True, capture_output=True)
    if proc.returncode != 0:
        sys.exit(f"Codex smoke exited {proc.returncode}: {proc.stderr}")
    if expected is None:
        if proc.stdout.strip() != "":
            sys.exit(f"Codex safe call must emit empty stdout, got: {proc.stdout!r}")
    elif json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecision"] != expected:
        sys.exit(f"Codex smoke failed for {tname}: out={proc.stdout!r}")

print("Runtime hook smoke checks (Antigravity + Claude Code + Codex) OK")
PY

echo "=== VERIFY PASSED ==="
