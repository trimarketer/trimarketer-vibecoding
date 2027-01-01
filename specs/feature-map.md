# Living Feature Map (`specs/feature-map.md`)

> Scannable, user-facing map of every surface provided by `trimarketer.vibecoding` (`v2.3.1`) across **Antigravity**, **Claude Code**, and **OpenAI Codex CLI**, and how each is verified.

## Local Boot & Runtime Surface
- **Antigravity Install:** `agy plugin install https://github.com/trimarketer/trimarketer-vibecoding`
- **Claude Code / Codex Install:** `python3 scripts/install.py --target claude|codex|all --scope global|project` (plus native `.claude-plugin/` and `.codex-plugin/` / `.agents/plugins/marketplace.json` manifests)
- **Runtime Dependencies:** Python 3.9+ (stdlib only) + POSIX Bash (`0` external packages)
- **1-Command Verify:** `./scripts/verify.sh` (or `./scripts/verify.sh --require-all-clis` to fail closed with `INCOMPLETE` exit `2` if any of `agy`, `claude`, or `codex` CLIs is missing)

---

## Plugin & Multi-Platform Surfaces

### 1. Platform-Isolated PreToolUse Safety Guard (`hooks/protect-secrets.py --platform antigravity|claude|codex`)
- **Surface / Entry:**
  - Antigravity: root `hooks.json` (`--platform antigravity`) -> `{"decision": "allow"|"force_ask"|"deny"}`
  - Claude Code: `adapters/claude/hooks.json` (`"${CLAUDE_PLUGIN_ROOT}/hooks/protect-secrets.py" --platform claude`) -> empty-stdout neutral passthrough on safe calls (preserving native interactive prompts), `ask` on confirmation-gated calls, `deny` on direct secret writes/edits
  - Codex CLI: `adapters/codex/hooks.json` (`--platform codex`) -> empty-stdout neutral passthrough on safe calls, `deny` (with manual-review instructions) on secret writes, `apply_patch` (`tool_input.command` source & destination paths), secret reads, and destructive git/shell ops
- **Runtime Proof:** `tests/test_protect_secrets.py` + `tests/test_multi_platform.py` + `tests/test_v231_regressions.py` + `scripts/verify.sh` Stage `[5/5]`

### 2. Always-On Engineering Gates (`rules/AGENTS.md`, `adapters/claude/CLAUDE.md`, `adapters/codex/AGENTS.md`)
- **Surface / Entry:** Concise coding-only gates (each `16` lines / `<2 KB`, mechanically capped at ≤ 30 lines / ≤ 3,000 bytes by `check_hygiene.py`).
- **Core Behavior:** Enforces Skill Entry Gate, Risk-First 3-Tier Sizing, Code Over Prose, Locked Verification (`INCOMPLETE` never counts as `DONE`), and Bounded Convergence (`≤2` rounds).

### 3. Independent Convergence Auditor (`agents/trimarketer-verifier.md`, `adapters/claude/agents/trimarketer-verifier.md`, `adapters/codex/agents/trimarketer-verifier.toml`)
- **Surface / Entry:** Fresh-context non-mutating auditor adapted to each platform's native tool/sandbox declaration (`.claude-plugin/plugin.json` points directly to `./adapters/claude/agents/trimarketer-verifier.md` per Claude Code `2.1.x` `.md` requirement).
- **Runtime Proof:** `scripts/check_hygiene.py` + `tests/test_v231_regressions.py` + live `codex debug prompt-input --enable multi_agent_v2` verification.

### 4. Shared Core Skills & Templates (`skills/`)
- **Surface / Entry:** Single source of truth for `trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden`, and `skills/trimarketer-build/resources/` templates across all 3 platforms.
- **Runtime Proof:** `tests/test_verify_harness.py` + frontmatter, relative link, and fail-closed checks in `scripts/verify.sh`.

### 5. Ownership-Tracked Transactional Installer (`scripts/install.py`)
- **Surface / Entry:** `python3 scripts/install.py --target antigravity|claude|codex|all [--scope global|project] [--dry-run] [--uninstall]`
- **Core Behavior:** Tracks SHA-256 ownership in `.trimarketer-vibecoding-manifest.json` (seamlessly upgrading unmodified `v2.3.0` files via `LEGACY_V230_DIGESTS`), writes quoted absolute Codex hook paths (safe across nested subdirectories and paths with spaces), preserves custom files (`custom.md`) and sibling `PreToolUse` handlers, validates Markdown fences strictly, performs multi-target preflight across `--target all`, and rolls back prior targets on mid-flight errors.
- **Runtime Proof:** `tests/test_v231_regressions.py` (`TestAC3...`, `TestAC4...`, `TestAC5...`) + `tests/test_multi_platform.py`.

### 6. Repo Self-Verification & Release CLI Gate (`scripts/verify.sh` + `scripts/check_hygiene.py` + `.github/workflows/ci.yml`)
- **Surface / Entry:** `./scripts/verify.sh`, `./scripts/verify.sh --require-all-clis`, `agy plugin validate . --strict --json`, `claude plugin validate`, and isolated `codex` CLI checks.
- **Runtime Proof:** `tests/test_check_hygiene.py` + `tests/test_v231_regressions.py` (`TestAC6ReleaseVerificationGates`).
