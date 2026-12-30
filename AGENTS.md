# Project Constitution (`AGENTS.md` — `trimarketer-vibecoding` Repo Only)

> Scoped strictly to developing **this** plugin repository. Global cross-project engineering rules live in `rules/AGENTS.md` — do not duplicate them here.

## 1. Project Overview
- **Product:** `trimarketer.vibecoding` — lightweight, language-agnostic Antigravity engineering plugin (rules, skills, read-only verifier agent, 0-token safety hook).
- **Primary Stack & Versions:** Antigravity Plugin Spec (`plugin.json`, `hooks.json`), Python 3 (stdlib only — zero external packages), POSIX Bash.
- **Dependency Rule:** Keep zero external runtime/test dependencies so hooks and verification work identically across macOS and Linux.

## 2. Architecture Boundaries
- `rules/AGENTS.md` — Global mandatory gate loaded across all coding workspaces (must stay ≤ 30 lines / ≤ 3,000 bytes).
- `hooks.json` + `hooks/` — 0-token `PreToolUse` guards; strict protojson output (`decision`, optional `reason`), fail-open on malformed input.
- `agents/` — Independent read-only auditors (`trimarketer-verifier.md`).
- `skills/` — Progressive-disclosure workflows (`trimarketer-build`, `trimarketer-verify-setup`, `trimarketer-harden`) + `resources/` templates.
- `scripts/` — Repo self-verification (`verify.sh`, `check_hygiene.py`).
- `tests/` — Subprocess-level locked unit tests (`unittest`).
- `specs/` — Living `feature-map.md` + optional retained feature deltas (`specs/<feature>/spec.md`, `plan.md`).

## 3. Verification Harness (Single Source of Truth)
- **Primary 1-Command Verify:** `./scripts/verify.sh`
- **Individual Checks:**
  - Hygiene / Version / Context Budget: `python3 scripts/check_hygiene.py`
  - Unit Tests: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v`

## 4. Repo-Specific Hygiene & High-Judgment Lessons
- Bump `plugin.json` version only when user-facing plugin behavior changes; keep `README.md`, `rules/AGENTS.md`, `agents/*.md`, and `skills/*/SKILL.md` version headers in sync (enforced mechanically by `check_hygiene.py`).
- Never leave unconfigured `TODO` stages exiting `0` in `verify.template.sh`.
- Keep all tests and scripts portable across macOS and Linux (`--check-shared-perms` stays opt-in so standard `git clone` permissions pass CI).
