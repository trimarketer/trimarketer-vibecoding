# Contributing to `trimarketer.vibecoding`

Thank you for helping improve this lightweight, verifiable, language-agnostic engineering plugin!

## Design Principles

1. **Zero external dependencies:** Hooks, scripts, and tests must use Python 3 standard library + POSIX Bash only.
2. **Lean context budget:** `rules/AGENTS.md` is loaded into every coding session and must stay **≤ 30 lines / ≤ 3,000 bytes** (enforced by `scripts/check_hygiene.py`). Keep detailed procedures inside `skills/` (progressive disclosure).
3. **Strict plugin layout:** Keep repository-development rules in `.agents/rules/repo-constitution.md` — never place a stray `AGENTS.md` at the repo root, which causes `agy plugin validate --strict` warnings.
4. **Code over prose:** If a bug class or convention can be checked mechanically by a test, schema, or linter, encode it there instead of adding prose reminders.
5. **Fail closed on verification templates, fail open on malformed hook stdin:** All 5 unconfigured `verify.template.sh` stages must exit non-zero (`exit 1`, or `exit 2` when configured as `INCOMPLETE`); `PreToolUse` hooks must never crash the agent loop on invalid JSON input.

## Local Setup & Verification

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
cd trimarketer-vibecoding
./scripts/verify.sh
```

`./scripts/verify.sh` runs all 5 fail-closed checks:
1. Plugin manifest, YAML frontmatter, relative Markdown links, and `agy plugin validate . --strict` (when `agy` CLI is installed)
2. Python AST & Bash syntax checks + fail-closed `verify.template.sh` check
3. Version sync, `rules/AGENTS.md` & `.agents/rules/repo-constitution.md` budgets, logo presence, and `hooks.json` matcher/script checks
4. Locked unit and regression tests (`unittest`)
5. End-to-end runtime hook smoke test routed dynamically through `hooks.json` `matcher` regexes

## Pull Request Checklist

- Keep PRs focused and atomic (one logical improvement per PR).
- Add or update regression tests in `tests/` for any change to `hooks/`, `scripts/`, or `verify.template.sh`.
- Bump `plugin.json` version **only** when user-facing plugin behavior changes, and keep version headers in `README.md`, `rules/AGENTS.md`, `agents/*.md`, and `skills/*/SKILL.md` in sync.
- Confirm `./scripts/verify.sh` exits `0` before opening a PR.
