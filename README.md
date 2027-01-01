# trimarketer.vibecoding (v2.3.0)

[![Verify Plugin](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml/badge.svg)](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Lightweight, verifiable AI coding for Antigravity, Claude Code, and OpenAI Codex.**

`trimarketer.vibecoding` is a language-agnostic engineering framework built for solo builders and small teams who want AI coding agents to **prove their work before calling it done**—from one single repository with **zero external dependencies**.

- **What problem it solves:** Stops agents from coding before aligning on intent, silently reading or overwriting `.env` secrets, breaking working brownfield codebases, or declaring "Done" when only mocked unit tests passed.
- **Who it is for:** Developers and technical founders using **Antigravity**, **Claude Code**, or **OpenAI Codex CLI** across TypeScript, Python, Rust, Go, or any POSIX-compatible stack.
- **What you get:** Risk-first 3-tier sizing, a unified 0-LLM-token `PreToolUse` safety hook (covering `write_file`/`Write`/`Edit`/`apply_patch`, `read_file`/`Read`, and `run_command`/`Bash`), a single fail-closed `./scripts/verify.sh` static + runtime harness, and a bounded fresh-context auditor (`trimarketer-verifier`).

> **Core philosophy (Inverse Trust Pyramid):** *Spec aligns intent; Types/Linters/Hooks block errors at 0 LLM tokens; Runtime Harnesses prove truth; Small loops prevent entropy; Compound pushes lessons down into code.*

---

## Quick Start (Pick Your Platform)

### Requirements
- **Antigravity** (App, IDE, or CLI `1.6+`), **Claude Code**, or **OpenAI Codex CLI**
- **Python 3.9+** (standard library only — zero external packages)
- **Bash**

### 1. Antigravity *(1-Command Native Plugin)*

```bash
agy plugin install https://github.com/trimarketer/trimarketer-vibecoding
agy plugin list
```

- Installs **3 skills, 1 agent, 1 rule, and 1 hook** with `0` warnings under `agy plugin validate . --strict`.
- **Update:** Re-run `agy plugin install https://github.com/trimarketer/trimarketer-vibecoding`.
- **Uninstall:** `agy plugin uninstall trimarketer-vibecoding` (or toggle/uninstall in **Customizations → Plugins**).
- **Contributor symlink mode:**
  ```bash
  git clone https://github.com/trimarketer/trimarketer-vibecoding.git
  cd trimarketer-vibecoding && python3 scripts/install.py --target antigravity --scope global
  ```

### 2. Claude Code *(Idempotent Installer or Native Plugin Manifest)*

**Option A — Recommended (installs skills, verifier subagent, `PreToolUse` hook in `settings.json`, AND fenced `CLAUDE.md` rule):**

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
cd trimarketer-vibecoding

# Global install (~/.claude/)
python3 scripts/install.py --target claude --scope global

# Or single-project install (<project>/.claude/ + <project>/CLAUDE.md)
python3 scripts/install.py --target claude --scope project --project-dir /path/to/your-repo
```

- Safe by design: preserves existing `CLAUDE.md` content (uses `<!-- trimarketer-vibecoding:start/end -->` fences) and merges `PreToolUse` cleanly into existing `settings.json` (fails closed without modifying files if existing JSON is malformed).
- Preview without writing: add `--dry-run`. Cleanly revert anytime: add `--uninstall`.

**Option B — Native Claude Code plugin / marketplace layout:**
This repository also ships `.claude-plugin/plugin.json` and `.claude-plugin/marketplace.json` pointing to shared `./skills`, `./adapters/claude/agents`, and `./adapters/claude/hooks.json` (`${CLAUDE_PLUGIN_ROOT}`). *(Note: Claude Code plugins do not automatically inject a global `CLAUDE.md`, so Option A is recommended if you want the always-on 16-line engineering gate too.)*

### 3. OpenAI Codex CLI *(Idempotent Installer + Native Marketplace)*

**Option A — Recommended (installs skills to `.agents/skills/`, read-only TOML verifier to `.codex/agents/`, `PreToolUse` hook in `.codex/hooks.json`, AND fenced `AGENTS.md` rule):**

```bash
git clone https://github.com/trimarketer/trimarketer-vibecoding.git
cd trimarketer-vibecoding

# Global install (~/.codex/ + ~/.agents/skills/)
python3 scripts/install.py --target codex --scope global

# Or single-project install (<project>/.codex/ + <project>/.agents/skills/ + <project>/AGENTS.md)
python3 scripts/install.py --target codex --scope project --project-dir /path/to/your-repo
```

- Preview with `--dry-run`; remove cleanly anytime with `--uninstall` (existing `AGENTS.md` and custom hooks stay untouched).

**Option B — Native Codex CLI Plugin Marketplace *(skills bundle)*:**

```bash
codex plugin marketplace add /path/to/trimarketer-vibecoding
codex plugin add trimarketer-vibecoding@trimarketer-vibecoding
```

*(Note: Codex CLI currently loads user/project `PreToolUse` hooks from `~/.codex/hooks.json` or `.codex/hooks.json` rather than plugin bundles, so run Option A if you want the `apply_patch` + `Bash` safety hook and read-only `trimarketer-verifier.toml` subagent wired automatically.)*

> **Install all three at once:** `python3 scripts/install.py --target all --scope global`

---

## Adopting Safely in Existing (Brownfield) Projects

Most real-world AI coding happens inside **existing repositories**—often built across multiple sessions or models, with partial tests, dirty working trees, or `>600`-line files. `trimarketer.vibecoding` treats safe brownfield takeover as a primary workflow.

### 1. Day-1 Safe Onboarding *(Zero Application-Code Changes)*

Paste this prompt into Antigravity, Claude Code, or Codex to establish a truthful verification baseline before changing any business logic:

```text
Onboard this existing project to trimarketer.vibecoding safely (Brownfield mode — do NOT modify application code).
Activate the `trimarketer-verify-setup` and `trimarketer-build` skills.

1. Run `git status --short`. If uncommitted changes exist (especially >10 dirty files), report them without resetting, deleting, or touching `.env`, databases, or WIP files.
2. Inspect existing build/lint/test commands and any existing `AGENTS.md` / `CLAUDE.md`.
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
| **Primary model & scope** | Ad-hoc chat instructions | Cross-agent SDD CLI (`specify`) & `/speckit.*` artifact pipeline (greenfield + brownfield `--here`) | Comprehensive multi-platform skill library (~14 skills: brainstorm, worktrees, TDD, subagent or single-context `executing-plans`) | Lightweight multi-platform framework (**Antigravity + Claude Code + Codex**) with one shared source of truth, deterministic hooks, fail-closed runtime harnesses, and bounded audits |
| **Always-on context footprint** | `0 B` | Per-command slash templates + `constitution.md` | Bootstrap skill router + on-demand skills | **`16` lines / `~1.9 KB`** (each platform rule mechanically capped at `≤30` lines / `3,000 B` by CI) |
| **External dependencies** | None | Python CLI (`uv` / `specify-cli`) | Platform plugin / skill files | **Zero external packages** (Python 3.9+ stdlib + POSIX Bash only) |
| **Small-fix ceremony** | None | Structured spec/plan slash flow | Structured skill chains | **Risk-first 3-Tier sizing** (low-risk Tier 1 skips spec/plan & subagent audit; high-risk 1-liners auto-escalate) |
| **Secret & git guardrails** | Prompt reminders only | Prompt / constitution rules | Prompt / skill discipline | **Unified 0-LLM-token `PreToolUse` hook** (`deny` secret writes/`apply_patch`, `force_ask`/`ask` secret reads & destructive git/shell ops) |
| **Runtime & review closure** | Agent self-report | Task implementation checklist | TDD + subagent or batch review | **Fail-closed 5-stage `scripts/verify.sh`** (`PASS` / audited `N/A` / `INCOMPLETE` exit `2`) + 1 `<base-sha>` auditor capped at 2 rounds |

> **Note on verifiable claims:** The table above compares concrete architectural mechanisms (byte budgets, dependency counts, hook enforcement, and exit-code contracts) rather than claiming universal token or speed superiority across models.

---

## Safety Model & Multi-Platform Verification Boundaries

`trimarketer.vibecoding` separates **deterministic code enforcement** from **agent instructions** so solo builders and small teams know exactly what is guaranteed mechanically:

1. **Why "0-LLM-token safety hook":** `hooks/protect-secrets.py` runs locally via Python 3 stdlib (`shlex` POSIX tokenizer) in ~15 ms with **zero extra LLM API calls** (the active coding conversation still uses normal model context).
2. **Unified Dual-Dialect `PreToolUse` Protection (`hooks/protect-secrets.py`):**
   - **Antigravity (`toolCall` → `{decision, reason}`):**
     - `write_file` / `edit_file` on secret files (`.env*`, `.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.p8`, `id_rsa`, `id_ed25519`, `id_ecdsa`, `id_dsa`, `.netrc`, `.pypirc`) → **`deny`** (`.env.example`/`.sample`/`.template`/`.schema` → `allow`).
     - `read_file` on secret files → **`force_ask`**.
     - `run_command` executing destructive git ops (`push -f`/`--force`/`--force-with-lease`/`+refspec`, `reset --hard`, `clean -f/--force`, `git add <secret>`, including `git -C` & `env`/`sudo`/`sh -c` wrappers) or shell secret writes (`>`, `>>`, `cp`, `mv`, `tee`, `sed -i`) → **`force_ask`**.
   - **Claude Code & OpenAI Codex (`tool_name` / `hook_event_name` → `{hookSpecificOutput}`):**
     - `Write` / `Edit` / `MultiEdit` and Codex `apply_patch` (`Add File`, `Update File`, `Delete File`, `Move to`) targeting secret files → **`permissionDecision: "deny"`**.
     - `Read` on secret files → **`permissionDecision: "ask"`**.
     - `Bash` running destructive git ops or shell secret writes → **`permissionDecision: "ask"`**.
3. **Platform & threat-model boundaries (Not an OS sandbox):**
   - Arbitrary shell reads inside `run_command`/`Bash`, network access, and verifier command execution remain governed by each platform's execution sandbox (`sandbox_mode = "read-only"` on Codex; `Read/Grep/Glob/Bash` on Claude Code; `read_file/run_command` on Antigravity) plus mandatory pre/post `git status --porcelain` integrity snapshots.
   - **Intentional Fail-Open on Malformed Stdin:** Unparseable JSON or unrecognized tool names return `allow` (`exit 0`) so IDE/CLI updates never deadlock your session.
4. **Honest Platform Verification Coverage:**
   - **Antigravity (`1.6+`):** Verified end-to-end via `agy plugin validate . --strict --json` (`0` findings), `agy plugin install`, unit tests, and matcher-routed smoke checks.
   - **OpenAI Codex CLI (`0.180+`):** Verified via isolated `CODEX_HOME` `codex plugin marketplace add` + `codex plugin add`, TOML parsing, `apply_patch` + `Bash` protocol tests, and `scripts/install.py` round-trips.
   - **Claude Code:** Verified via `.claude-plugin/{plugin,marketplace}.json` schema checks, `${CLAUDE_PLUGIN_ROOT}` matcher-routed `hookSpecificOutput` protocol tests (`Read`/`Write`/`Edit`/`MultiEdit`/`Bash`), and `scripts/install.py` round-trips in `/tmp` *(live interactive `claude` CLI session testing requires a machine with Claude Code installed)*.

---

## Architecture

```text
trimarketer-vibecoding/
├── plugin.json                              # Antigravity plugin manifest (v2.3.0) + logo
├── assets/logo.svg                          # Minimal geometric plugin badge (128x128, <1 KB)
├── hooks.json                               # Antigravity PreToolUse matcher
├── rules/AGENTS.md                          # Antigravity always-on coding gate (≤30 lines / ≤3,000 B)
├── agents/trimarketer-verifier.md           # Antigravity fresh-context auditor
├── .claude-plugin/
│   ├── plugin.json                          # Claude Code plugin manifest (v2.3.0)
│   └── marketplace.json                     # Claude Code marketplace catalog
├── .codex-plugin/
│   └── plugin.json                          # Codex plugin manifest (v2.3.0)
├── .agents/
│   ├── plugins/marketplace.json             # Codex CLI marketplace catalog
│   └── rules/repo-constitution.md           # Repo-only contributor rules (clean under agy --strict)
├── adapters/
│   ├── claude/                              # Thin Claude Code adapter (CLAUDE.md, hooks.json, verifier .md)
│   └── codex/                               # Thin Codex adapter (AGENTS.md, hooks.json, read-only verifier .toml)
├── hooks/
│   └── protect-secrets.py                   # Unified 0-LLM-token guard (Antigravity + Claude Code + Codex)
├── skills/                                  # Single source of truth shared across all 3 platforms
│   ├── trimarketer-build/                   #   Risk-first 3-Tier workflow + templates (verify.template.sh, spec, plan)
│   ├── trimarketer-verify-setup/            #   Fail-closed runtime harness setup (PASS / N/A / INCOMPLETE exit 2)
│   └── trimarketer-harden/                  #   Periodic anti-slop cleanup & 0-LLM-token rule promotion
├── scripts/
│   ├── install.py                           # Zero-dependency idempotent installer/uninstaller (global & project)
│   ├── verify.sh                            # Self-verification harness (5 fail-closed stages)
│   └── check_hygiene.py                     # Version sync, context budgets, multi-platform schemas & g+w check
├── tests/
│   ├── test_protect_secrets.py              # Locked tests for Antigravity PreToolUse guard
│   ├── test_check_hygiene.py                # Locked tests for hygiene, budgets & strict layout
│   ├── test_verify_harness.py               # Locked tests for fail-closed Stage [5/5] & matcher dispatch
│   └── test_multi_platform.py               # Locked tests for Claude/Codex hook dialect, adapters, installer & Codex CLI
├── specs/feature-map.md                     # Living map of all surfaces and runtime proofs
├── .github/workflows/ci.yml                 # GitHub Actions CI (Ubuntu) running ./scripts/verify.sh
├── CONTRIBUTING.md
└── LICENSE                                  # MIT
```

## Self-Verification

```bash
./scripts/verify.sh
```

If Antigravity CLI (`agy`) or Codex CLI (`codex`) is installed, `./scripts/verify.sh` automatically validates strict Antigravity packaging and isolated Codex marketplace/plugin installation as well. For multi-user shared checkouts requiring group-writable (`g+w`) permissions:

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
