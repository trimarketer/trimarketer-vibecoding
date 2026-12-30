# Living Feature Map (`specs/feature-map.md`)

> Scannable, user-facing map of every surface provided by the `trimarketer-vibecoding` plugin (`v2.2.0`) and how each is verified at runtime.

## Local Boot & Runtime Surface
- **1-Command Install:** `agy plugin install https://github.com/trimarketer/trimarketer-vibecoding` (or clone/symlink to `~/.gemini/config/plugins/trimarketer-vibecoding`)
- **Runtime Dependencies:** Python 3 (stdlib only) + POSIX Bash (`0` external packages)
- **1-Command Verify:** `./scripts/verify.sh` (plus `agy plugin validate . --strict` when `agy` CLI is present)

---

## Plugin Surfaces

### 1. PreToolUse Safety Guard (`hooks.json` + `hooks/protect-secrets.py`)
- **Surface / Entry:** Antigravity `PreToolUse` matcher `read_file|write_file|edit_file|run_command`
- **Core Behavior:** Denies (`deny`) direct `write_file`/`edit_file` edits to secret files (`.env*`, private keys, `.netrc`, `.pypirc`); gates (`force_ask`) `read_file` on secret files so raw credentials do not silently enter LLM context; gates (`force_ask`) destructive git commands (`push -f`/`+refspec`, `reset --hard`, `clean -f/--force`, staging secrets) and shell writes to secret files.
- **Key Edge Cases:** Allows `.env.example`/`.sample`/`.template`/`.schema` across read/write/edit; handles `git -C`, compound `git add`, wrapper commands (`env -u`, `sudo -u`, `sh -c`), quoted strings, and malformed/unknown JSON fail-open (`allow`).
- **Runtime Proof:** `tests/test_protect_secrets.py` + `tests/test_verify_harness.py` + `scripts/verify.sh` stage `[5/5]` (end-to-end matcher dispatch)

### 2. Global Engineering Gate (`rules/AGENTS.md`)
- **Surface / Entry:** Always-on plugin rule loaded into every coding conversation
- **Core Behavior:** Enforces portable Skill Entry Gate (by skill name with fallback path), Risk-First Tiering & Spec Gate (high-risk 1-liners escalate to Tier 2/3), Code Over Prose, Locked Verification (`INCOMPLETE` never counts as `DONE`), and Bounded Independent Convergence (`trimarketer-verifier` on Tier 2/3 & hardening, max 2 rounds).
- **Key Edge Cases:** Ignored for non-coding tasks; mechanically capped at ≤ 30 lines / ≤ 3,000 bytes.
- **Runtime Proof:** `scripts/check_hygiene.py` + `tests/test_check_hygiene.py`

### 3. Independent Convergence Auditor (`agents/trimarketer-verifier.md`)
- **Surface / Entry:** Subagent `trimarketer-verifier` (`read_file`, `run_command` — no file-edit tools)
- **Core Behavior:** Captures pre/post `git status --porcelain` snapshots to prove source non-mutation, runs `./scripts/verify.sh`, rejects unconfigured/`INCOMPLETE` runtime checks or unjustified `N/A (runtime)` claims on runnable apps, and audits `<base-sha>` diffs + untracked files without post-hoc scope creep.
- **Runtime Proof:** Frontmatter & version check in `scripts/verify.sh` + fresh-context invocation during Tier 2/3 convergence

### 4. Core Engineering Skills & Templates (`skills/`)
- **Surface / Entry:** `trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden` + `skills/trimarketer-build/resources/` templates
- **Core Behavior:** Risk-first 3-Tier workflow (Vertical-Slice TDD or Suite-First Progressive GREEN, Brownfield `>10`-dirty-file and `>600`-line tripwires, optional HTML Mockup gate, max 2-round convergence budget), `Surface → Run → Drive → Observe` harness setup (`verify.template.sh` fails closed across all 5 stages, supporting `PASS` / audited `N/A (runtime)` / `INCOMPLETE` exit `2`), and periodic anti-slop hardening.
- **Runtime Proof:** `tests/test_verify_harness.py` + frontmatter, relative link, and fail-closed template checks in `scripts/verify.sh`

### 5. Repo Self-Verification & Strict Packaging (`scripts/verify.sh` + `scripts/check_hygiene.py` + `assets/logo.svg` + `.agents/rules/repo-constitution.md`)
- **Surface / Entry:** CLI `./scripts/verify.sh` and `agy plugin validate . --strict --json`
- **Core Behavior:** Validates plugin manifest & `assets/logo.svg`, `hooks.json` regex matchers covering all 4 required tools, executable hook scripts, Python/Bash syntax, version sync, context budgets, absence of stray root `AGENTS.md`, unit/regression tests, and live matcher-routed hook execution.
- **Runtime Proof:** `tests/test_check_hygiene.py` + `tests/test_verify_harness.py` + `./scripts/verify.sh` + `agy plugin validate . --strict --json`
