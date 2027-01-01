# Project Constitution (`.agents/rules/repo-constitution.md` — `trimarketer-vibecoding` Repo Only)

> Scoped strictly to developing **this** plugin repository. Stored under `.agents/rules/` so Antigravity loads it during workspace development without triggering `agy plugin validate --strict` warnings on root `AGENTS.md`. Global cross-project engineering rules live in `rules/AGENTS.md` — do not duplicate them here.

## 1. Project Overview
- **Product:** `trimarketer.vibecoding` — lightweight, verifiable, language-agnostic AI engineering framework supporting **Antigravity**, **Claude Code**, and **OpenAI Codex CLI** from one shared repository.
- **Primary Stack & Versions:** Antigravity / Claude Code / Codex plugin & hook specs, Python 3 (stdlib only — zero external packages, Python 3.9+ compatible), POSIX Bash.
- **Dependency Rule:** Keep zero external runtime/test dependencies so hooks, installer, and verification work identically across macOS and Linux.

## 2. Architecture Boundaries
- `skills/` — Single source of truth for progressive-disclosure workflows (`trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden`) + `resources/` templates shared across all 3 platforms.
- `hooks/protect-secrets.py` — Unified 0-LLM-token `PreToolUse` guard auto-detecting Antigravity (`toolCall`) and Claude Code / Codex (`tool_name`, including `apply_patch`); fail-open on malformed stdin.
- `rules/AGENTS.md` + `adapters/claude/CLAUDE.md` + `adapters/codex/AGENTS.md` — Always-on coding gates (each mechanically capped at ≤ 30 lines / ≤ 3,000 bytes).
- `plugin.json`, `hooks.json`, `agents/`, `assets/logo.svg` — Native Antigravity plugin surface (must pass `agy plugin validate . --strict --json` with `0` findings).
- `.claude-plugin/` + `adapters/claude/` — Native Claude Code plugin/marketplace manifests, hooks, and verifier subagent.
- `.codex-plugin/` + `.agents/plugins/` + `adapters/codex/` — Native Codex plugin/marketplace manifests, hooks, and read-only TOML verifier subagent.
- `scripts/` — `install.py` (idempotent multi-platform installer/uninstaller), `verify.sh`, `check_hygiene.py`.
- `tests/` — Locked subprocess unit & regression tests (`unittest`).

## 3. Verification Harness (Single Source of Truth)
- **Primary 1-Command Verify:** `./scripts/verify.sh`
- **Strict Antigravity CLI Validation:** `agy plugin validate . --strict --json` (must exit `0` with `"findings": []`)
- **Individual Checks:**
  - Hygiene / Version / Context Budget / Multi-Platform Schema: `python3 scripts/check_hygiene.py`
  - Unit & Regression Tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`

## 4. Repo-Specific Hygiene & High-Judgment Lessons
- Never place an `AGENTS.md` at the repository root (breaks `agy plugin validate --strict`); keep repo-only development rules in `.agents/rules/repo-constitution.md`.
- Keep versions synchronized across `plugin.json`, `.claude-plugin/{plugin,marketplace}.json`, `.codex-plugin/plugin.json`, `README.md`, rules, agents, and skills (enforced mechanically by `check_hygiene.py`).
- Never leave unconfigured `TODO` or silent `SKIP` stages exiting `0` in `verify.template.sh`.
- All installer and live Codex CLI tests must run strictly in isolated temporary directories (`--home <tmp>` / `CODEX_HOME=<tmp>`).
