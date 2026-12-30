# Living Feature Map (`specs/feature-map.md`)

> Scannable, user-facing map of every surface provided by the `trimarketer-vibecoding` plugin and how each is verified at runtime.

## Local Boot & Runtime Surface
- **Install Path:** `~/.gemini/config/plugins/trimarketer-vibecoding` (or symlink from your clone)
- **Runtime Dependencies:** Python 3 (stdlib only) + Bash
- **1-Command Verify:** `./scripts/verify.sh`

---

## Plugin Surfaces

### 1. PreToolUse Safety Guard (`hooks.json` + `hooks/protect-secrets.py`)
- **Surface / Entry:** Antigravity `PreToolUse` matcher `write_file|edit_file|run_command`
- **Core Behavior:** Denies direct edits/writes to secret files (`.env*`, private keys, `.netrc`, `.pypirc`); requires `force_ask` on destructive git commands (`push -f`/`+refspec`, `reset --hard`, `clean -f/--force`, staging secrets) and shell writes to secret files.
- **Key Edge Cases:** Allows `.env.example`/`.sample`/`.template`/`.schema`; handles `git -C`, compound `git add`, wrapper commands (`env -u`, `sudo -u`), quoted strings, and malformed/non-object JSON fail-open.
- **Runtime Proof:** `tests/test_protect_secrets.py` + `scripts/verify.sh` stage `[5/5]`

### 2. Global Engineering Gate (`rules/AGENTS.md`)
- **Surface / Entry:** Always-on plugin rule loaded into every coding conversation
- **Core Behavior:** Enforces Skill Entry Gate (with direct `SKILL.md` paths), No Spec/Plan No Code, Code Over Prose, Locked Verification, and Independent Convergence.
- **Key Edge Cases:** Ignored for non-coding tasks; capped at ≤ 30 lines / ≤ 3,000 bytes to protect context budget.
- **Runtime Proof:** `scripts/check_hygiene.py`

### 3. Independent Convergence Auditor (`agents/trimarketer-verifier.md`)
- **Surface / Entry:** Subagent `trimarketer-verifier` (`read_file`, `run_command`)
- **Core Behavior:** Runs verification commands and audits `<base-sha>` diffs + untracked files in **Feature Mode** (against `spec.md`) or **Harden Mode** (against approved Hardening Plan).
- **Runtime Proof:** Frontmatter & version check in `scripts/verify.sh` + live invocation during feature convergence

### 4. Core Engineering Skills (`skills/`)
- **Surface / Entry:** `trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden` + `skills/trimarketer-build/resources/` templates
- **Core Behavior:** 3-Tier daily build workflow (including brownfield tripwires, systematic debugging, optional Interactive HTML Mockup gate, and clean-slate reset rule), `Surface → Run → Drive → Observe` harness setup (`verify.template.sh` fails closed on `TODO`), and periodic anti-slop hardening.
- **Runtime Proof:** Frontmatter, relative link, and fail-closed template checks in `scripts/verify.sh`

### 5. Repo Self-Verification Harness (`scripts/verify.sh` + `scripts/check_hygiene.py`)
- **Surface / Entry:** CLI `./scripts/verify.sh`
- **Core Behavior:** Validates plugin/hook manifests, Python/Bash syntax, version sync, `AGENTS.md` context budgets, all unit tests, and live hook execution.
- **Runtime Proof:** `tests/test_check_hygiene.py` + direct `./scripts/verify.sh` execution
