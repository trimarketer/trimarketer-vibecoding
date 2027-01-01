# Contributing to `trimarketer.vibecoding`

Thank you for helping improve this lightweight, verifiable, multi-platform engineering framework!

## Design Principles

1. **Zero external dependencies:** Hooks, installer, scripts, and tests must use Python 3.9+ standard library + POSIX Bash only.
2. **Single source of truth:** Keep core workflows in `skills/` and security parsing in `hooks/protect-secrets.py`. Platform differences belong strictly in thin manifests (`.claude-plugin/`, `.codex-plugin/`, `.agents/plugins/`) and `adapters/`.
3. **Lean context budget:** `rules/AGENTS.md`, `adapters/claude/CLAUDE.md`, and `adapters/codex/AGENTS.md` must each stay **≤ 30 lines / ≤ 3,000 bytes** (enforced by `scripts/check_hygiene.py`).
4. **Strict plugin layout:** Keep repository-development rules in `.agents/rules/repo-constitution.md` — never place a stray `AGENTS.md` at the repo root, which causes `agy plugin validate --strict` warnings.
5. **Code over prose:** If a bug class or convention can be checked mechanically by a test, schema, or linter, encode it there instead of adding prose reminders.
6. **Fail closed on templates & malformed user configs; fail open on malformed hook stdin:** All 5 unconfigured `verify.template.sh` stages must exit non-zero (`exit 1`, or `exit 2` when configured as `INCOMPLETE`); `scripts/install.py` must fail closed on invalid existing JSON without modifying disk; `PreToolUse` hooks must never crash the agent loop on invalid stdin.

## Local Setup & Verification

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
cd trimarketer-vibecoding
./scripts/verify.sh
```

`./scripts/verify.sh` runs all 5 fail-closed checks:
1. Plugin manifests, YAML frontmatter, relative Markdown links, and `agy plugin validate . --strict` (when `agy` CLI is installed)
2. Python AST & Bash syntax checks + fail-closed `verify.template.sh` check
3. Version sync, context budgets, logo presence, and multi-platform (`Antigravity`, `Claude Code`, `Codex`) manifest/hook/TOML checks
4. Locked unit & regression tests (`unittest`, including isolated `/tmp` installer and Codex CLI checks)
5. End-to-end runtime hook smoke tests routed dynamically through Antigravity, Claude Code, and Codex `hooks.json` matchers

## Pull Request Checklist

- Keep PRs focused and atomic (one logical improvement per PR).
- Add or update regression tests in `tests/` for any change to `hooks/`, `adapters/`, `scripts/`, or `verify.template.sh`.
- Bump `plugin.json` (and `.claude-plugin/{plugin,marketplace}.json`, `.codex-plugin/plugin.json`) version **only** when user-facing behavior changes, and keep version headers in `README.md`, rules, agents, and skills in sync.
- Confirm `./scripts/verify.sh` exits `0` before opening a PR.
