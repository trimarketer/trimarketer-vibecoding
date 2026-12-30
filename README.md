# trimarketer.vibecoding (v2.1.0)

[![Verify Plugin](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml/badge.svg)](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

A lightweight, language-agnostic Antigravity engineering plugin that helps solo builders and small teams ship reliable software with AI coding agents—without heavyweight orchestration overhead.

It combines **Spec-Anchored Planning**, the **Inverse Trust Pyramid** (code/types/linters over prose), **Runtime Verification Harnesses**, **0-token Safety Hooks**, **Independent Convergence Auditing**, and **Compound Hardening**.

> **Core philosophy:** *Spec aligns intent; Types/Linters/Hooks block errors at 0 tokens; Runtime Harnesses prove truth; Small loops prevent entropy; Compound pushes lessons down into code.*

---

## Why `trimarketer.vibecoding`? (Quick Comparison)

| Dimension | Raw Prompting ("Vibe Coding") | Heavyweight Frameworks *(e.g. `superpowers`, `spec-kit`, 25+ skill packs)* | `trimarketer.vibecoding` |
| :--- | :--- | :--- | :--- |
| **Always-on context cost** | 0 | High (many skills/prompts competing for context) | **Ultra-lean** (`rules/AGENTS.md` ≤ 30 lines / 3 KB, enforced by CI) |
| **Dependencies** | None | CLI / Node / multiple external tools | **Zero** (Python 3 stdlib + Bash only) |
| **Small-fix friction** | None | Often heavy ceremony even for tiny fixes | **3-Tier right-sizing** (Tier 1 quick fix skips spec/plan ceremony) |
| **Secret & git safety** | Prompt reminders only | Varies (mostly prompt rules) | **0-token `PreToolUse` hook** (blocks `.env`/keys, gates force-push/hard-reset) |
| **Proof before "Done"** | Agent self-review | Multi-subagent loops per task (slow/token-heavy) | **Fail-closed `scripts/verify.sh`** + 1 fresh-context `<base-sha>` auditor |
| **Existing (Brownfield) repos** | Easy to break working code | Designed mostly for greenfield | **Safe brownfield onboarding** + `>600`-line god-file & dirty-tree tripwires |

---

## Architecture

```text
trimarketer-vibecoding/
├── plugin.json                              # Plugin manifest (v2.1.0)
├── hooks.json                               # [0-token] PreToolUse safety guard
├── hooks/
│   └── protect-secrets.py                   # Token-based guard: blocks secret writes & gates destructive git/shell ops
├── rules/
│   └── AGENTS.md                            # Ultra-lean always-on gate (coding tasks only + direct SKILL paths)
├── agents/
│   └── trimarketer-verifier.md              # Independent read-only auditor (Feature & Harden modes, base-sha diffs)
├── skills/
│   ├── trimarketer-build/                   # Daily 3-Tier workflow (Quick Fix / Feature / Greenfield)
│   │   ├── SKILL.md                         #   In Your Own Words, Mockup Gate, Locked Tests, Clean-Slate Reset
│   │   └── resources/
│   │       ├── AGENTS.template.md           #   Lean Project Constitution (<120 lines)
│   │       ├── spec.template.md             #   Concise Delta Spec
│   │       ├── plan.template.md             #   Technical Plan, Risk Checklist & Atomic Tasks
│   │       ├── feature-map.template.md      #   Living user-surface map
│   │       └── verify.template.sh           #   Fail-closed 1-command static + runtime verification harness
│   ├── trimarketer-verify-setup/            # 1-time/project runtime harness generator
│   │   └── SKILL.md                         #   Surface → Run → Drive → Observe
│   └── trimarketer-harden/                  # Periodic / pre-release hardening (anti-slop & trust pyramid upgrade)
│       └── SKILL.md                         #   Purge slop/comments & promote prose rules into 0-token linters
├── scripts/
│   ├── verify.sh                            # Self-verification harness (5 stages)
│   └── check_hygiene.py                     # Version sync, context budget & optional shared-permission guard
├── tests/
│   ├── test_protect_secrets.py              # Locked subprocess tests for PreToolUse safety hook
│   └── test_check_hygiene.py                # Locked subprocess tests for hygiene checks
├── specs/
│   └── feature-map.md                       # Living map of plugin surfaces and proofs
├── .github/workflows/ci.yml                 # Cross-OS CI running ./scripts/verify.sh
├── CONTRIBUTING.md
└── LICENSE                                  # MIT
```

## Requirements

- **Antigravity** (App, IDE, or CLI)
- **Python 3** (standard library only — zero external packages)
- **Bash**

## Installation

### Option A — Clone directly into your global Antigravity plugins folder

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git \
  ~/.gemini/config/plugins/trimarketer-vibecoding
```

### Option B — Clone elsewhere and symlink (recommended if you also develop the plugin)

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
ln -s "$(pwd)/trimarketer-vibecoding" ~/.gemini/config/plugins/trimarketer-vibecoding
```

Restart or refresh the plugins list if the UI does not pick up the new folder automatically.

## 3-Tier Daily Workflow

| Tier | Scope | Flow | Approval Gates |
| :--- | :--- | :--- | :---: |
| **Tier 1 — Quick Fix** | Typo, tiny tweak, isolated 1–2 file bug | Reproduce & hypothesize root cause → Minimal fix + regression check → Verify | 0–1 |
| **Tier 2 — Standard Feature** | New feature, logic/API/DB change, multi-file refactor | In Your Own Words + Clarify & Spec *(+ optional HTML Mockup for heavy UI)* → Plan → Locked Tests → Atomic Implement → `trimarketer-verifier` → Compound | 2 |
| **Tier 3 — Greenfield / High-Risk** | New project, auth/security, payments, schema migrations | Bootstrap (`AGENTS.md` + `verify.sh`) → Spec → Plan + Risk Checklist → User-approved Locked Tests → Implement → `trimarketer-verifier` → Compound | 3 |

## Adopting Safely in Existing (Brownfield) Projects

### 1. One-time safe onboarding (zero app-code changes)

```text
Onboard this existing project to trimarketer.vibecoding v2.1 safely (Brownfield mode — do NOT modify application code).
Read:
- ~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-verify-setup/SKILL.md
- ~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-build/SKILL.md

1. Run `git status --short`. If there are uncommitted changes or >10 dirty files, report them without resetting, deleting, or touching `.env`, databases, or WIP files.
2. Inspect existing build/lint/test commands and any existing `AGENTS.md`.
3. Only create or update `AGENTS.md` (<100 lines), `specs/feature-map.md`, and `scripts/verify.sh` (fail-closed, no fake-green `TODO` stages).
4. Run `./scripts/verify.sh` and honestly report the baseline without editing app code or skipping tests.
```

### 2. Daily feature / bug-fix prompt

```text
Implement the following using trimarketer.vibecoding v2.1 (safe Brownfield mode):
<DESCRIBE YOUR FEATURE OR BUG HERE>

Read `~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-build/SKILL.md` first.
Classify Tier 1/2/3, avoid editing unrelated files, extract new logic when touching files >600 lines, never modify `.env` or skip tests, stop at Spec/Plan gates for Tier 2/3, and only report done once `./scripts/verify.sh` exits 0 and `trimarketer-verifier` returns `VERDICT: PASS`.
```

## Key Features

- **0-token `PreToolUse` safety hook (`hooks/protect-secrets.py`):** Token-based POSIX parser (`shlex`) that denies `write_file`/`edit_file` on secret files (`.env*`, private keys, `.netrc`, `.pypirc`) while allowing `.env.example`/`.sample`/`.template`/`.schema`, and forces confirmation (`force_ask`) on destructive git commands (`push -f`/`+refspec`, `reset --hard`, `clean -f/--force`, staging secrets, including `git -C` and wrapper commands) and shell writes to secrets.
- **Brownfield tripwires & systematic debugging:** Warns on `>10` dirty files, flags files exceeding `600` lines, prompts periodic `trimarketer-harden` passes, and enforces 1-hypothesis debugging before editing.
- **Optional Interactive HTML Mockup Gate:** For UI-heavy Tier 2/3 features, lets you click through a lightweight throwaway HTML prototype before committing to backend/production code.
- **Independent convergence auditor (`trimarketer-verifier`):** Fresh read-only context auditing `<base-sha>` diffs and untracked files in **Feature Mode** or **Harden Mode**.
- **Lean context budget:** Always-on `rules/AGENTS.md` stays ≤ 30 lines / ≤ 3,000 bytes and includes direct `SKILL.md` paths so truncation of large skill indexes never breaks activation.

## Self-Verification

```bash
./scripts/verify.sh
```

For multi-user shared checkouts that also require group-writable (`g+w`) permissions:

```bash
python3 scripts/check_hygiene.py --check-shared-perms
```

## Acknowledgements

`trimarketer.vibecoding` is an independent implementation written from scratch, standing on the shoulders of ideas popularized by the agentic engineering community:

- **Lauren Tan** (`pstack` `/create-verification-skill`, Inverse Trust Pyramid, and Dual-Mode Spark vs. Harden)
- **Thariq Shihipar (`@trq212`)** (interview-driven specs, interactive HTML mockups, and clean-slate resets)
- **`github/spec-kit`** (constitution, spec, plan, and task separation)
- **`obra/superpowers`** (strict TDD and diff-scoped subagent review)
- **Every Compound Engineering** & **Anthropic `CLAUDE.md` best practices** (lean context, hooks over prose, and compounding lessons)

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md). Zero external dependencies, small atomic PRs, and green `./scripts/verify.sh` are required.

## License

[MIT](./LICENSE) — Copyright (c) 2026 TriMarketer.
