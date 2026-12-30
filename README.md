# trimarketer.vibecoding (v2.2.0)

[![Verify Plugin](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml/badge.svg)](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Lightweight, verifiable AI coding for new and existing projects.**

`trimarketer.vibecoding` is a language-agnostic Antigravity engineering plugin built for solo builders and small teams who want AI coding agents to **prove their work before calling it done**—without drowning every session in prompt bloat or multi-agent ceremony.

- **What problem it solves:** Stops agents from coding before aligning on intent, silently reading or overwriting `.env` secrets, breaking working brownfield codebases, or declaring "Done" when only mocked unit tests passed.
- **Who it is for:** Developers and technical founders building or maintaining real software in Antigravity (App, IDE, or CLI) across TypeScript, Python, Rust, Go, or any POSIX-compatible stack.
- **What you get:** Risk-first 3-tier sizing, deterministic `PreToolUse` safety hooks (0 extra LLM calls), a single fail-closed `./scripts/verify.sh` static + runtime harness, and a bounded fresh-context auditor (`trimarketer-verifier`).

> **Core philosophy (Inverse Trust Pyramid):** *Spec aligns intent; Types/Linters/Hooks block errors at 0 LLM tokens; Runtime Harnesses prove truth; Small loops prevent entropy; Compound pushes lessons down into code.*

---

## Quick Start (1-Command Install)

### Requirements
- **Antigravity** (App, IDE, or CLI `1.6+`)
- **Python 3** (standard library only — zero external packages)
- **Bash**

### Option A — 1-Command CLI Install *(Recommended)*

```bash
agy plugin install https://github.com/trimarketer/trimarketer-vibecoding
```

Verify installation:

```bash
agy plugin list
```

You should see `trimarketer-vibecoding` enabled with **3 skills, 1 agent, 1 rule, and 1 hook**.
- **In Antigravity App / IDE:** Open **Customizations → Plugins** to inspect, toggle live, or uninstall the plugin.
- **Update:** Re-run `agy plugin install https://github.com/trimarketer/trimarketer-vibecoding`.
- **Uninstall:** Run `agy plugin uninstall trimarketer-vibecoding` (or uninstall from **Customizations → Plugins**).

### Option B — Clone & Symlink *(For contributors developing the plugin)*

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
ln -s "$(pwd)/trimarketer-vibecoding" ~/.gemini/config/plugins/trimarketer-vibecoding
```

### Option C — Direct Git Clone *(Without `agy` CLI in `PATH`)*

```bash
mkdir -p ~/.gemini/config/plugins
git clone https://github.com/trimarketer/trimarketer-vibecoding.git \
  ~/.gemini/config/plugins/trimarketer-vibecoding
```

*(If the Desktop UI was already open when creating a manual directory/symlink, refresh **Customizations → Plugins** or restart the app once.)*

---

## Adopting Safely in Existing (Brownfield) Projects

Most real-world AI coding happens inside **existing repositories**—often built across multiple sessions or models, with partial tests, dirty working trees, or `>600`-line files. `trimarketer.vibecoding` treats safe brownfield takeover as a primary workflow.

### 1. Day-1 Safe Onboarding *(Zero Application-Code Changes)*

Paste this prompt into an existing project to establish a truthful verification baseline before changing any business logic:

```text
Onboard this existing project to trimarketer.vibecoding safely (Brownfield mode — do NOT modify application code).
Activate the `trimarketer-verify-setup` and `trimarketer-build` skills.

1. Run `git status --short`. If uncommitted changes exist (especially >10 dirty files), report them without resetting, deleting, or touching `.env`, databases, or WIP files.
2. Inspect existing build/lint/test commands and any existing `AGENTS.md`.
3. Only create or update `AGENTS.md` (<100 lines), `specs/feature-map.md`, and `scripts/verify.sh` (fail-closed across all 5 stages; mark Stage [5/5] `INCOMPLETE` exit 2 if a local DB/service is missing rather than faking PASS).
4. Run `./scripts/verify.sh` and report the exact baseline output honestly without editing app code or skipping tests.
```

### 2. Daily Feature / Bug-Fix Prompt

```text
Implement the following using trimarketer.vibecoding (safe Brownfield mode):
<DESCRIBE YOUR FEATURE OR BUG HERE>

Activate the `trimarketer-build` skill first.
1. Classify Tier 1 / Tier 2 / Tier 3 using risk-first sizing (auth, secrets, payments, migrations, or breaking contracts always escalate to Tier 2/3).
2. Avoid unrelated edits, extract cohesive new modules instead of bloating files >600 lines, and never weaken locked tests or touch `.env`.
3. For Tier 1 low-risk quick fixes: reproduce, apply minimal fix + regression check, and pass `./scripts/verify.sh`.
4. For Tier 2/3 work: stop at Spec and Plan approval gates, pass `./scripts/verify.sh` (exit 0), and run `trimarketer-verifier` (max 2 remediation rounds) before reporting DONE.
```

---

## Risk-First 3-Tier Workflow

| Tier | Scope & Risk Profile | Flow | Approval Gates |
| :--- | :--- | :--- | :---: |
| **Tier 1 — Quick Fix** | Low-risk typo, UI polish, isolated 1–2 file bug with zero security/contract impact | Reproduce & 1-hypothesis root cause → Minimal fix + regression check → `./scripts/verify.sh` *(no verifier subagent needed)* | 0–1 |
| **Tier 2 — Standard Feature** | New feature, logic/API/DB update, multi-file refactor, or moderate contract change | In Your Own Words + Clarify & Spec *(+ optional HTML Mockup for heavy UI)* → Plan → Vertical-Slice / Progressive-GREEN Locked Tests → Implement → `trimarketer-verifier` (≤2 rounds) → Compound | 2 |
| **Tier 3 — Greenfield / High-Risk** | New project, auth/RBAC, secrets/crypto, payments, destructive schema/data migrations | Bootstrap (`AGENTS.md` + fail-closed `verify.sh`) → Spec → Plan + Risk Checklist → User-approved Locked Tests → Implement → `trimarketer-verifier` (≤2 rounds) → Compound | 3 |

---

## Landscape Comparison (Architectural Properties)

| Dimension | Raw Prompting ("Vibe Coding") | `github/spec-kit` | `obra/superpowers` | `trimarketer.vibecoding` |
| :--- | :--- | :--- | :--- | :--- |
| **Primary model & scope** | Ad-hoc chat instructions | Cross-agent SDD CLI (`specify`) & `/speckit.*` artifact pipeline (greenfield + brownfield `--here`) | Comprehensive multi-platform skill library (~14 skills: brainstorm, worktrees, TDD, subagent or single-context `executing-plans`) | Native Antigravity plugin focused on minimal context footprint, deterministic hooks, fail-closed runtime harnesses, and bounded audits |
| **Always-on context footprint** | `0 B` | Per-command slash templates + `constitution.md` | Bootstrap skill router + on-demand skills | **`17` lines / `~2.0 KB`** (`rules/AGENTS.md` mechanically capped at `≤30` lines / `3,000 B` by CI) |
| **External dependencies** | None | Python CLI (`uv` / `specify-cli`) | Platform plugin / skill files | **Zero external packages** (Python 3 stdlib + POSIX Bash only) |
| **Small-fix ceremony** | None | Structured spec/plan slash flow | Structured skill chains | **Risk-first 3-Tier sizing** (low-risk Tier 1 skips spec/plan & subagent audit; high-risk 1-liners auto-escalate) |
| **Secret & git guardrails** | Prompt reminders only | Prompt / constitution rules | Prompt / skill discipline | **Deterministic `PreToolUse` hook** (0 extra LLM calls: `deny` secret writes, `force_ask` secret reads & destructive git/shell ops) |
| **Runtime & review closure** | Agent self-report | Task implementation checklist | TDD + subagent or batch review | **Fail-closed 5-stage `scripts/verify.sh`** (`PASS` / audited `N/A` / `INCOMPLETE` exit `2`) + 1 `<base-sha>` auditor capped at 2 rounds |

> **Note on verifiable claims:** The table above compares concrete architectural mechanisms (byte budgets, dependency requirements, hook enforcement, and exit-code contracts) rather than claiming universal token or speed superiority across models.

---

## Safety Model & 4-Level Verification Boundaries

`trimarketer.vibecoding` separates **deterministic code enforcement** from **agent instructions** so solo builders and small teams know exactly what is guaranteed mechanically:

1. **Why "0-LLM-token safety hook":** `hooks/protect-secrets.py` runs locally via Python 3 stdlib (`shlex` POSIX tokenizer) in ~15 ms with **zero extra LLM API calls** (the active coding conversation itself still uses normal model context).
2. **Mechanically enforced by `hooks.json` + `hooks/protect-secrets.py`:**
   - **`deny` on `write_file` / `edit_file`:** Blocks direct modifications to `.env*` (while allowing `.env.example`, `.env.sample`, `.env.template`, `.env.schema`), private keys (`.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.p8`, `id_rsa`, `id_ed25519`, `id_ecdsa`, `id_dsa`), `.netrc`, and `.pypirc`.
   - **`force_ask` on `read_file`:** Requires explicit user confirmation before reading secret files into model context (templates like `.env.example` remain `allow`).
   - **`force_ask` on `run_command`:** Requires explicit user confirmation on destructive git operations (`git push -f`/`--force`/`--force-with-lease`/`+refspec`, `git reset --hard`, `git clean -f/--force`, `git add <secret>`, including `git -C` and `env`/`sudo`/`sh -c` wrappers) and shell writes (`>`, `>>`, `cp`, `mv`, `tee`, `sed -i`) targeting secret files.
3. **Platform & threat-model boundaries (Not an OS sandbox):**
   - Arbitrary shell reads or custom scripts inside `run_command`, network access, and `trimarketer-verifier`'s command execution remain governed by Antigravity's terminal execution policy. `trimarketer-verifier` has no file-editing tools (`read_file`, `run_command` only) and snapshots `git status --porcelain` before and after running `./scripts/verify.sh` to verify zero tracked source mutations.
   - **Intentional Fail-Open on Malformed Hook Stdin:** Following Antigravity's hook specification, unparseable JSON or unrecognized tool names return `{"decision": "allow"}` so future IDE tool additions never deadlock your session.
4. **4-Level Hook Verification Hierarchy:**
   - **Level 1 (Handler logic):** Subprocess unit tests in `tests/test_protect_secrets.py`.
   - **Level 2 (Manifest & matcher routing):** `scripts/check_hygiene.py`, `tests/test_verify_harness.py`, and `scripts/verify.sh` Stage `[5/5]` route payloads through `hooks.json` `matcher` regexes (failing closed if any required tool is uncovered).
   - **Level 3 (Platform strict loader):** Validated via `agy plugin validate . --strict --json` (`exit 0`, zero warnings).
   - **Level 4 (Live session activation):** Active automatically on matching tool calls once installed and enabled in Antigravity.

---

## Architecture

```text
trimarketer-vibecoding/
├── plugin.json                              # Plugin manifest (v2.2.0) + logo reference
├── assets/
│   └── logo.svg                             # Minimal geometric plugin badge (128x128, <1 KB)
├── hooks.json                               # PreToolUse matcher: read_file|write_file|edit_file|run_command
├── hooks/
│   └── protect-secrets.py                   # 0-LLM-token guard: denies secret edits, gates secret reads & destructive git/shell ops
├── rules/
│   └── AGENTS.md                            # Ultra-lean always-on coding gate (≤30 lines / ≤3,000 B)
├── agents/
│   └── trimarketer-verifier.md              # Fresh-context auditor (pre/post git status check, Feature & Harden modes)
├── skills/
│   ├── trimarketer-build/                   # Daily risk-first 3-Tier workflow
│   │   ├── SKILL.md                         #   In Your Own Words, Mockup Gate, Vertical-Slice/Progressive TDD, ≤2-round Convergence
│   │   └── resources/
│   │       ├── AGENTS.template.md           #   Lean Project Constitution (<120 lines)
│   │       ├── spec.template.md             #   Concise Delta Spec
│   │       ├── plan.template.md             #   Technical Plan, TDD Mode, Risk Checklist & Atomic Tasks
│   │       ├── feature-map.template.md      #   Living user-surface map
│   │       └── verify.template.sh           #   Fail-closed 5-stage static + runtime verification harness
│   ├── trimarketer-verify-setup/            # Project runtime harness generator
│   │   └── SKILL.md                         #   Surface → Run → Drive → Observe (PASS / N/A / INCOMPLETE exit 2)
│   └── trimarketer-harden/                  # Periodic / pre-release hardening
│       └── SKILL.md                         #   Purge slop/comments & promote prose rules into deterministic linters
├── scripts/
│   ├── verify.sh                            # Self-verification harness (5 fail-closed stages + strict agy validation)
│   └── check_hygiene.py                     # Version sync, context budget, hooks/logo schema & optional g+w check
├── tests/
│   ├── test_protect_secrets.py              # Locked subprocess tests for PreToolUse safety hook
│   ├── test_check_hygiene.py                # Locked subprocess tests for hygiene, hooks schema & strict layout
│   └── test_verify_harness.py               # Locked regression tests for Stage [5/5] fail-closed & matcher dispatch
├── specs/
│   └── feature-map.md                       # Living map of plugin surfaces and runtime proofs
├── .agents/rules/
│   └── repo-constitution.md                 # Repo-only contributor constitution (clean under agy plugin validate --strict)
├── .github/workflows/ci.yml                 # GitHub Actions CI (Ubuntu) running ./scripts/verify.sh
├── CONTRIBUTING.md
└── LICENSE                                  # MIT
```

## Self-Verification

```bash
./scripts/verify.sh
```

If Antigravity CLI (`agy`) is installed, Stage `[1/5]` also runs `agy plugin validate . --strict`. For multi-user shared checkouts that require group-writable (`g+w`) permissions:

```bash
python3 scripts/check_hygiene.py --check-shared-perms
```

## Acknowledgements

`trimarketer.vibecoding` is an independent open-source implementation written from scratch, inspired by engineering practices shared across the agentic coding community:

- **Lauren Tan** (`pstack` `/create-verification-skill`, Inverse Trust Pyramid, and Dual-Mode Spark vs. Harden)
- **Thariq Shihipar (`@trq212`)** (interview-driven specs, interactive HTML mockups, and clean-slate resets)
- **`github/spec-kit`** (constitution, spec, plan, and task separation)
- **`obra/superpowers`** (disciplined TDD and diff-scoped review workflows)
- **Every Compound Engineering** & **Anthropic `CLAUDE.md` best practices** (lean context, deterministic hooks over prose, and compounding lessons)

## Contributing

See [CONTRIBUTING.md](./CONTRIBUTING.md). Zero external dependencies, small atomic PRs, and green `./scripts/verify.sh` are required.

## License

[MIT](./LICENSE) — Copyright (c) 2026 TriMarketer.
