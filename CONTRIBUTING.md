# Contributing to `trimarketer.vibecoding`

Thank you for helping improve this lightweight, language-agnostic engineering plugin!

## Design Principles

1. **Zero external dependencies:** Hooks, scripts, and tests must use Python 3 standard library + POSIX Bash only.
2. **Lean context budget:** `rules/AGENTS.md` is loaded into every coding session and must stay **≤ 30 lines / ≤ 3,000 bytes** (enforced by `scripts/check_hygiene.py`). Keep heavy procedures inside `skills/` (progressive disclosure).
3. **Code over prose:** If a bug class or convention can be checked mechanically by a test, schema, or linter, encode it there instead of adding prose reminders.
4. **Fail closed on templates, fail open on malformed hook stdin:** Unconfigured `verify.template.sh` stages must exit non-zero; `PreToolUse` hooks must never crash the agent loop on invalid JSON input.

## Local Setup & Verification

```bash
git clone https://github.com/<your-username>/trimarketer-vibecoding.git
cd trimarketer-vibecoding
./scripts/verify.sh
```

`./scripts/verify.sh` runs all 5 checks:
1. Plugin/hook manifest schema, YAML frontmatter, and relative Markdown links
2. Python AST & Bash syntax checks + fail-closed `verify.template.sh` check
3. Version sync and `AGENTS.md` context budget checks
4. Locked unit tests (`unittest`)
5. Runtime hook smoke test via `hooks.json`

## Pull Request Checklist

- Keep PRs focused and atomic (one logical improvement per PR).
- Add or update unit tests in `tests/` for any change to `hooks/` or `scripts/`.
- Bump `plugin.json` version **only** when user-facing plugin behavior changes, and keep version headers in `README.md`, `rules/AGENTS.md`, `agents/*.md`, and `skills/*/SKILL.md` in sync.
- Confirm `./scripts/verify.sh` exits `0` before opening a PR.
