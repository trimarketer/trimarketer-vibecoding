# Contributing to `trimarketer.vibecoding`

Thank you for helping improve this lightweight, verifiable, multi-platform engineering framework!

## Design Principles

1. **Zero external dependencies:** Hooks, installer, scripts, and tests must use Python 3.9+ standard library + POSIX Bash only.
2. **Single source of truth & explicit platform contracts:** Keep core workflows in `skills/` and security parsing in `hooks/protect-secrets.py`, passing explicit `--platform antigravity|claude|codex` from every hook entry point so platform permission semantics never collide.
3. **Lean context budget:** `rules/AGENTS.md`, `adapters/claude/CLAUDE.md`, and `adapters/codex/AGENTS.md` must each stay **≤ 30 lines / ≤ 3,000 bytes** (enforced by `scripts/check_hygiene.py`).
4. **Strict plugin layout:** Keep repository-development rules in `.agents/rules/repo-constitution.md` — never place a stray `AGENTS.md` at the repo root, which causes `agy plugin validate --strict` warnings.
5. **User data preservation:** Never add recursive `rmtree` deletions on user directories or clobber sibling hook handlers in `scripts/install.py`; maintain SHA-256 ownership tracking and transactional rollback.
6. **Fail closed on templates & release CLI gates:** Unconfigured `verify.template.sh` stages exit `1`; missing required CLIs under `./scripts/verify.sh --require-all-clis` exit `2` (`INCOMPLETE`).

## Local Setup & Verification

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
cd trimarketer-vibecoding
./scripts/verify.sh
git diff --check
```

For full 3-CLI release verification (requires `agy`, `claude`, and `codex` on `PATH`; exits `2` `INCOMPLETE` if any is absent):

```bash
./scripts/verify.sh --require-all-clis
```

## Pull Request Checklist

- Keep PRs focused and atomic (one logical improvement per PR).
- Add or update regression tests in `tests/` for any change to `hooks/`, `adapters/`, `scripts/`, or `verify.template.sh`.
- Bump `plugin.json`, `.claude-plugin/{plugin,marketplace}.json`, `.codex-plugin/plugin.json`, and `INSTALLER_VERSION` together when user-facing behavior changes, and keep version headers in `README.md`, rules, agents, and skills in sync.
- Confirm `./scripts/verify.sh` and `git diff --check` exit `0` before opening a PR.
