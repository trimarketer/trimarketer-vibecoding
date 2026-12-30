# Project Constitution (`.agents/rules/repo-constitution.md` — `trimarketer-vibecoding` Repo Only)

> Scoped strictly to developing **this** plugin repository. Stored under `.agents/rules/` so Antigravity loads it during workspace development without triggering `agy plugin validate --strict` warnings on root `AGENTS.md`. Global cross-project engineering rules live in `rules/AGENTS.md` — do not duplicate them here.

## 1. Project Overview
- **Product:** `trimarketer.vibecoding` — lightweight, verifiable, language-agnostic Antigravity engineering plugin (rules, skills, read-only verifier agent, deterministic `PreToolUse` safety hook).
- **Primary Stack & Versions:** Antigravity Plugin Spec (`plugin.json`, `hooks.json`, `assets/logo.svg`), Python 3 (stdlib only — zero external packages), POSIX Bash.
- **Dependency Rule:** Keep zero external runtime/test dependencies so hooks and verification work identically across macOS and Linux.

## 2. Architecture Boundaries
- `rules/AGENTS.md` — Global mandatory gate loaded across all coding workspaces (must stay ≤ 30 lines / ≤ 3,000 bytes).
- `hooks.json` + `hooks/` — 0-LLM-token `PreToolUse` guards (`read_file|write_file|edit_file|run_command`); strict protojson output (`decision`, optional `reason`), fail-open on malformed input.
- `agents/` — Independent fresh-context auditors (`trimarketer-verifier.md`).
- `skills/` — Progressive-disclosure workflows (`trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden`) + `resources/` templates.
- `assets/logo.svg` — Minimal square geometric plugin icon (`128x128` viewBox, ~10% margin).
- `scripts/` — Repo self-verification (`verify.sh`, `check_hygiene.py`).
- `tests/` — Subprocess-level locked unit & regression tests (`unittest`).
- `specs/` — Living `feature-map.md` + optional retained feature deltas (`specs/<feature>/spec.md`, `plan.md`).

## 3. Verification Harness (Single Source of Truth)
- **Primary 1-Command Verify:** `./scripts/verify.sh`
- **Strict CLI Validation:** `agy plugin validate . --strict --json` (must exit `0` with `"findings": []`)
- **Individual Checks:**
  - Hygiene / Version / Context Budget / Hooks Schema: `python3 scripts/check_hygiene.py`
  - Unit & Regression Tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`

## 4. Repo-Specific Hygiene & High-Judgment Lessons
- Never place an `AGENTS.md` at the repository root (breaks `agy plugin validate --strict`); keep repo-only development rules in `.agents/rules/repo-constitution.md`.
- Bump `plugin.json` version only when user-facing plugin behavior changes; keep `README.md`, `rules/AGENTS.md`, `agents/*.md`, and `skills/*/SKILL.md` version headers in sync (enforced mechanically by `check_hygiene.py`).
- Never leave unconfigured `TODO` or silent `SKIP` stages exiting `0` in `verify.template.sh` (all 5 stages fail closed until configured).
- Keep all tests and scripts portable across macOS and Linux (`--check-shared-perms` stays opt-in so standard `git clone` permissions pass CI).
