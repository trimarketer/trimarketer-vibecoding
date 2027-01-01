# Living Feature Map (`specs/feature-map.md`)

> Scannable, user-facing map of every surface provided by `trimarketer.vibecoding` (`v2.3.0`) across **Antigravity**, **Claude Code**, and **OpenAI Codex CLI**, and how each is verified.

## Local Boot & Runtime Surface
- **Antigravity Install:** `agy plugin install https://github.com/trimarketer/trimarketer-vibecoding`
- **Claude Code / Codex Install:** `python3 scripts/install.py --target claude|codex|all --scope global|project` (plus native `.claude-plugin/` and `.codex-plugin/` / `.agents/plugins/marketplace.json` manifests)
- **Runtime Dependencies:** Python 3 (stdlib only, 3.9+) + POSIX Bash (`0` external packages)
- **1-Command Verify:** `./scripts/verify.sh`

---

## Plugin & Multi-Platform Surfaces

### 1. Dual-Dialect PreToolUse Safety Guard (`hooks/protect-secrets.py` + platform `hooks.json`)
- **Surface / Entry:**
  - Antigravity: root `hooks.json` (`read_file|write_file|edit_file|run_command`) -> `{decision, reason}`
  - Claude Code: `adapters/claude/hooks.json` (`Read|Write|Edit|MultiEdit|Bash`) -> `{hookSpecificOutput}`
  - Codex CLI: `adapters/codex/hooks.json` (`Bash|apply_patch|Read|Write|Edit`) -> `{hookSpecificOutput}`
- **Core Behavior:** Denies direct edits/writes/patches (including Codex `apply_patch` `Add/Update/Delete File` & `Move to`) to secret files (`.env*`, private keys, `.netrc`, `.pypirc`); gates secret reads (`force_ask`/`ask`), destructive git ops (`push -f`/`+refspec`, `reset --hard`, `clean -f`, staging secrets), and shell writes to secrets.
- **Runtime Proof:** `tests/test_protect_secrets.py` + `tests/test_multi_platform.py` + `scripts/verify.sh` Stage `[5/5]`

### 2. Always-On Engineering Gates (`rules/AGENTS.md`, `adapters/claude/CLAUDE.md`, `adapters/codex/AGENTS.md`)
- **Surface / Entry:** Concise coding-only gates (each ≤ 30 lines / ≤ 3,000 bytes, enforced by `check_hygiene.py`).
- **Core Behavior:** Enforces Skill Entry Gate, Risk-First 3-Tier Sizing, Code Over Prose, Locked Verification (`INCOMPLETE` never counts as `DONE`), and Bounded Convergence (`≤2` rounds).

### 3. Independent Convergence Auditor (`agents/trimarketer-verifier.md`, `adapters/claude/agents/trimarketer-verifier.md`, `adapters/codex/agents/trimarketer-verifier.toml`)
- **Surface / Entry:** Fresh-context non-mutating auditor adapted to each platform's native tool/sandbox declaration (`read_file`/`run_command`, `Read/Grep/Glob/Bash`, `sandbox_mode = "read-only"`).
- **Core Behavior:** Captures pre/post `git status --porcelain`, audits Stage `[5/5]` runtime evidence, checks `<base-sha>` diffs and untracked files without post-hoc scope creep.

### 4. Shared Core Skills & Templates (`skills/`)
- **Surface / Entry:** Single source of truth for `trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden`, and `skills/trimarketer-build/resources/` templates across all 3 platforms.
- **Runtime Proof:** `tests/test_verify_harness.py` + frontmatter, relative link, and fail-closed checks in `scripts/verify.sh`.

### 5. Idempotent Multi-Platform Installer (`scripts/install.py`)
- **Surface / Entry:** `python3 scripts/install.py --target antigravity|claude|codex|all [--scope global|project] [--dry-run] [--uninstall]`
- **Core Behavior:** Installs skills, verifier agent, executable hook, non-destructive merged hook JSON, and fenced `<!-- trimarketer-vibecoding:start/end -->` rule blocks; fails closed on invalid existing JSON; cleanly reversible via `--uninstall`.
- **Runtime Proof:** `tests/test_multi_platform.py` (`TestMultiPlatformInstaller` in isolated `/tmp`).

### 6. Repo Self-Verification & Strict Packaging (`scripts/verify.sh` + `scripts/check_hygiene.py`)
- **Surface / Entry:** `./scripts/verify.sh`, `agy plugin validate . --strict --json`, and isolated `codex plugin marketplace add` / `codex plugin add`.
- **Runtime Proof:** `tests/test_check_hygiene.py` + `tests/test_multi_platform.py` + direct `./scripts/verify.sh` execution.
