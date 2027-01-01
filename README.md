# trimarketer.vibecoding (v2.3.1)

[![Verify Plugin](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml/badge.svg)](https://github.com/trimarketer/trimarketer-vibecoding/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)

**Lightweight, verifiable AI coding for Antigravity, Claude Code, and OpenAI Codex.**

`trimarketer.vibecoding` is a language-agnostic engineering framework built for solo builders and small teams who want AI coding agents to **prove their work before calling it done**—from one single repository with **zero external dependencies**.

- **What problem it solves:** Stops agents from coding before aligning on intent, silently reading or overwriting `.env` secrets, bypassing native CLI permission prompts, breaking working brownfield codebases, or declaring "Done" when only mocked unit tests passed.
- **Who it is for:** Developers and technical founders using **Antigravity**, **Claude Code**, or **OpenAI Codex CLI** across TypeScript, Python, Rust, Go, or any POSIX-compatible stack.
- **What you get:** Risk-first 3-tier sizing, an explicit per-platform 0-LLM-token `PreToolUse` safety hook (`--platform antigravity|claude|codex`), an ownership-tracked transactional installer (`scripts/install.py`), a single fail-closed `./scripts/verify.sh` harness, and a bounded fresh-context auditor (`trimarketer-verifier`).

> **Core philosophy (Inverse Trust Pyramid):** *Spec aligns intent; Types/Linters/Hooks block errors at 0 LLM tokens; Runtime Harnesses prove truth; Small loops prevent entropy; Compound pushes lessons down into code.*

---

## Quick Start, Upgrade & Uninstall (By Platform)

### Requirements
- **Antigravity** (App, IDE, or CLI `1.6+`), **Claude Code** (`2.1+`), or **OpenAI Codex CLI** (`0.180+`)
- **Python 3.9+** (standard library only — zero external packages) and **Bash**

### 1. Antigravity

- **Fresh Install / Upgrade from `v2.3.0`:**
  ```bash
  agy plugin install https://github.com/trimarketer/trimarketer-vibecoding
  ```
- **Verify Enabled:**
  ```bash
  agy plugin list
  ```
  Confirm `trimarketer-vibecoding (enabled, 2.3.1)` shows **3 skills, 1 agent, 1 rule, 1 hook**.
- **Uninstall:**
  ```bash
  agy plugin uninstall trimarketer-vibecoding
  ```
  *(Contributor symlink alternative: `python3 scripts/install.py --target antigravity --scope global` and `--uninstall`; refuses to overwrite or delete an unowned directory.)*

### 2. Claude Code

- **Fresh Install (Recommended — installs skills, verifier `.md`, `PreToolUse` hook, and fenced `CLAUDE.md` gate):**
  ```bash
  git clone https://github.com/trimarketer/trimarketer-vibecoding.git
  cd trimarketer-vibecoding

  # Global (~/.claude/)
  python3 scripts/install.py --target claude --scope global

  # Or single project (<project>/.claude/ + <project>/CLAUDE.md)
  python3 scripts/install.py --target claude --scope project --project-dir /path/to/your-repo
  ```
- **Upgrade from `v2.3.0`:**
  ```bash
  cd /path/to/trimarketer-vibecoding && git pull
  python3 scripts/install.py --target claude --scope global
  ```
  Unmodified `v2.3.0` files are recognized automatically by SHA-256 digest and upgraded to `v2.3.1` with `--platform claude` hook wiring and `.trimarketer-vibecoding-manifest.json` ownership tracking. Any custom files (e.g., `custom.md`), sibling `PreToolUse` handlers, or local edits are preserved (conflicts abort safely before writing).
- **Native Plugin Alternative (Claude Code `2.1.275+`):**
  ```text
  /plugin install trimarketer-vibecoding --marketplace trimarketer/trimarketer-vibecoding
  ```
  `.claude-plugin/plugin.json` (`"agents": "./adapters/claude/agents/trimarketer-verifier.md"`) and `.claude-plugin/marketplace.json` are included for native Claude plugin loading (`"${CLAUDE_PLUGIN_ROOT}/hooks/protect-secrets.py" --platform claude`).
- **Verify Enabled:** Run `claude plugin validate .` (for native plugin check) or inspect `/hooks` and `/agents` inside a Claude Code session to confirm `trimarketer-verifier` and `trimarketer-protect-secrets.py --platform claude` are active.
- **Uninstall:**
  ```bash
  python3 scripts/install.py --target claude --scope global --uninstall
  ```

### 3. OpenAI Codex CLI

- **Fresh Install (Recommended — installs skills, read-only TOML verifier, `PreToolUse` hook, and fenced `AGENTS.md` gate):**
  ```bash
  git clone https://github.com/trimarketer/trimarketer-vibecoding.git
  cd trimarketer-vibecoding

  # Global (~/.codex/ + ~/.agents/skills/)
  python3 scripts/install.py --target codex --scope global

  # Or single project (<project>/.codex/ + <project>/.agents/skills/ + <project>/AGENTS.md)
  python3 scripts/install.py --target codex --scope project --project-dir /path/to/your-repo
  ```
  > **Hook trust & project relocation note:** Codex requires trusting user/project hooks when prompted (or re-trusting when hook contents change). For `--scope project`, `install.py` writes a quoted absolute script path into `<project>/.codex/hooks.json` so hooks work reliably even when Codex runs commands from nested subdirectories or folders containing spaces. If you move or rename `<project>`, re-run `python3 scripts/install.py --target codex --scope project --project-dir <new-path>` to refresh that path.
- **Upgrade from `v2.3.0`:**
  ```bash
  cd /path/to/trimarketer-vibecoding && git pull
  python3 scripts/install.py --target codex --scope global
  ```
- **Verify Enabled:**
  ```bash
  codex debug prompt-input --enable multi_agent_v2 | grep -E "trimarketer-(build|verify-setup|harden|verifier)"
  ```
- **Uninstall:**
  ```bash
  python3 scripts/install.py --target codex --scope global --uninstall
  ```

> **Transactional Multi-Target Install:** `python3 scripts/install.py --target all --scope global` validates preflight across all 3 platforms before writing any file (use `--dry-run` to preview) and automatically rolls back earlier targets if any mid-flight write error occurs.

---

### Installer (`scripts/install.py`) vs. Native Marketplace Comparison

| Platform & Method | `3` Shared Skills | Always-On Rule (`≤16` lines) | `trimarketer-verifier` Subagent | `PreToolUse` Safety Hook | Ownership & Rollback |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Antigravity:** `agy plugin install <url>` | Yes | Yes (`rules/AGENTS.md`) | Yes (`agents/*.md`) | Yes (`hooks.json`) | Managed by `agy` CLI |
| **Claude Code:** `scripts/install.py --target claude` | Yes | Yes (fenced `CLAUDE.md`) | Yes (`.claude/agents/*.md`) | Yes (handler-merged `settings.json`) | SHA-256 manifest + rollback |
| **Claude Code:** Native `.claude-plugin/` | Yes | Manual (`CLAUDE.md` not injected by plugins) | Yes (`./adapters/claude/agents/trimarketer-verifier.md`) | Yes (`${CLAUDE_PLUGIN_ROOT}`) | Managed by Claude plugin cache |
| **OpenAI Codex:** `scripts/install.py --target codex` | Yes (`.agents/skills/`) | Yes (fenced `AGENTS.md`) | Yes (`.codex/agents/*.toml`) | Yes (handler-merged `.codex/hooks.json`) | SHA-256 manifest + rollback |
| **OpenAI Codex:** `codex plugin marketplace add` + `plugin add` | Yes | Manual (`AGENTS.md` separate) | Manual (`.codex/agents/` separate) | Not bundled (`plugin_hooks` removed in Codex CLI) | Managed by Codex plugin cache |

---

## Adopting Safely in Existing (Brownfield) Projects

### 1. Day-1 Safe Onboarding *(Zero Application-Code Changes)*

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

## Safety Model, Platform Permission Matrix & Limitations

`hooks/protect-secrets.py` executes locally via Python 3.9+ stdlib (`shlex` POSIX tokenizer) in ~15 ms with **0 extra LLM calls** and enforces each platform's exact `PreToolUse` permission protocol via `--platform antigravity|claude|codex`:

| Action Category | Antigravity (`--platform antigravity`) | Claude Code (`--platform claude`) | OpenAI Codex (`--platform codex`) |
| :--- | :--- | :--- | :--- |
| **Normal / safe calls & `.env.example`/`.sample`/`.template`/`.schema`** | `{"decision": "allow"}` | **Empty stdout + `exit 0`** *(neutral passthrough — never bypasses Claude's interactive permission prompts)* | **Empty stdout + `exit 0`** *(neutral passthrough)* |
| **Direct secret file writes/edits/patches** (`.env*`, `.pem`, `.key`, `.p12`, `.pfx`, `.jks`, `.p8`, `id_rsa`, `id_ed25519`, `id_ecdsa`, `id_dsa`, `.netrc`, `.pypirc`) | `{"decision": "deny"}` (`write_file`, `edit_file`) | `permissionDecision: "deny"` (`Write`, `Edit`, `MultiEdit`, `NotebookEdit`) | `permissionDecision: "deny"` (`Write`, `Edit`, `apply_patch` across `Add/Update/Delete File` & `Move to` source + dest) |
| **Secret file reads (`read_file` / `Read`)** | `{"decision": "force_ask"}` | `permissionDecision: "ask"` | `permissionDecision: "deny"` *(Codex `PreToolUse` does not support `ask`; instructs manual review)* |
| **Destructive git (`push -f`/`+refspec`, `reset --hard`, `clean -f`, `git add <secret>`) & shell writes to secrets (`>`, `>>`, `cp`, `mv`, `tee`, `sed -i`)** | `{"decision": "force_ask"}` (`run_command`) | `permissionDecision: "ask"` (`Bash`) | `permissionDecision: "deny"` + manual terminal guidance (`Bash`) |
| **Malformed stdin / unknown tool** | Fail-open `{"decision": "allow"}` | Fail-open empty stdout (`exit 0`) | Fail-open empty stdout (`exit 0`) |

### Honest Threat-Model Boundaries & Required Permissions
- **Not an OS sandbox / no total shell-read guarantee:** Arbitrary shell commands that read files inside `run_command`/`Bash` (e.g., custom scripts or `cat`), network calls, and subagent execution remain governed by each host's terminal permission and sandbox settings (`sandbox_mode = "read-only"` on Codex; `Read, Grep, Glob, Bash` on Claude Code; `read_file, run_command` on Antigravity) plus mandatory pre/post `git status --porcelain` verifier snapshots.
- **Required local permissions:** Write access to the chosen install scope (`~/.gemini/config/plugins`, `~/.claude`, `~/.codex`, `~/.agents/skills`, or `<project>/.claude` / `<project>/.codex`), plus interactive hook trust confirmation on Codex CLI.

---

## 3-Level Verification Matrix & Self-Verification

`trimarketer.vibecoding` distinguishes three strict levels of verification proof rather than conflating unit tests with live CLI sessions:

| Platform | Level 1: Installed Files, Ownership & Hook Protocol | Level 2: Native CLI Loads / Validates Components | Level 3: Live In-Session Hook Interception |
| :--- | :--- | :--- | :--- |
| **Antigravity (`1.6+`)** | **Verified** (`tests/test_protect_secrets.py`, `test_verify_harness.py`, `test_v231_regressions.py`) | **Verified** (`agy plugin validate . --strict --json` -> `exit 0`, `"findings": []`; `agy plugin list`) | **Verified** when plugin is enabled in Antigravity session |
| **OpenAI Codex (`0.180+`)** | **Verified** (`tests/test_multi_platform.py`, `test_v231_regressions.py` with spaces & nested subdirs) | **Verified** in isolated `CODEX_HOME` (`codex plugin marketplace add`, `codex plugin add`, `codex debug prompt-input --enable multi_agent_v2`) | Requires trusted `hooks.json` inside an authenticated live `codex` turn |
| **Claude Code (`2.1.358`)** | **Verified** (`tests/test_multi_platform.py`, `test_v231_regressions.py` with spaced `CLAUDE_PLUGIN_ROOT`) | **Verified** (`claude plugin validate .` & `claude plugin validate .claude-plugin/plugin.json` -> `Validation passed`; `./scripts/verify.sh --require-all-clis` -> `exit 0`) | Requires an authenticated live `claude` session |

Run deterministic self-verification (portable across macOS & Linux):

```bash
./scripts/verify.sh
```

Enforce full 3-CLI release sign-off (fails closed with `INCOMPLETE` exit code `2` if any of `agy`, `claude`, or `codex` is missing on `PATH`):

```bash
./scripts/verify.sh --require-all-clis
```

For multi-user shared checkouts requiring group-writable (`g+w`) permissions:

```bash
python3 scripts/check_hygiene.py --check-shared-perms
```

---

## Landscape Comparison (Architectural Properties)

| Dimension | Raw Prompting ("Vibe Coding") | `github/spec-kit` | `obra/superpowers` | `trimarketer.vibecoding` |
| :--- | :--- | :--- | :--- | :--- |
| **Primary model & scope** | Ad-hoc chat instructions | Cross-agent SDD CLI (`specify`) & `/speckit.*` artifact pipeline (greenfield + brownfield `--here`) | Comprehensive multi-platform skill library (~14 skills: brainstorm, worktrees, TDD, subagent or single-context `executing-plans`) | Lightweight multi-platform framework (**Antigravity + Claude Code + Codex**) with one shared source of truth, platform-isolated hooks, fail-closed harnesses, and bounded audits |
| **Always-on context footprint** | `0 B` | Per-command slash templates + `constitution.md` | Bootstrap skill router + on-demand skills | **`16` lines / `~1.9 KB`** (each platform rule mechanically capped at `≤30` lines / `3,000 B` by CI) |
| **External dependencies** | None | Python CLI (`uv` / `specify-cli`) | Platform plugin / skill files | **Zero external packages** (Python 3.9+ stdlib + POSIX Bash only) |
| **Secret & git guardrails** | Prompt reminders only | Prompt / constitution rules | Prompt / skill discipline | **Platform-isolated 0-LLM-token `PreToolUse` hook** (preserves native interactive prompts via empty-stdout passthrough on Claude/Codex; blocks `.env` edits/`apply_patch`) |
| **Installer safety** | N/A | Project scaffold init | Plugin / git clone | **SHA-256 ownership manifest + handler-level JSON merge + transactional `--target all` rollback** |
| **Runtime & review closure** | Agent self-report | Task implementation checklist | TDD + subagent or batch review | **Fail-closed 5-stage `scripts/verify.sh`** (`PASS` / audited `N/A` / `INCOMPLETE` exit `2`) + 1 `<base-sha>` auditor capped at 2 rounds |

---

## Architecture

```text
trimarketer-vibecoding/
├── plugin.json                              # Antigravity plugin manifest (v2.3.1) + logo
├── assets/logo.svg                          # Minimal geometric plugin badge (128x128, <1 KB)
├── hooks.json                               # Antigravity PreToolUse (--platform antigravity)
├── rules/AGENTS.md                          # Antigravity always-on coding gate (≤30 lines / ≤3,000 B)
├── agents/trimarketer-verifier.md           # Antigravity fresh-context auditor
├── .claude-plugin/
│   ├── plugin.json                          # Claude Code plugin manifest (v2.3.1, .md agent path)
│   └── marketplace.json                     # Claude Code marketplace catalog (v2.3.1)
├── .codex-plugin/
│   └── plugin.json                          # Codex plugin manifest (v2.3.1)
├── .agents/
│   ├── plugins/marketplace.json             # Codex CLI marketplace catalog
│   └── rules/repo-constitution.md           # Repo-only contributor rules (clean under agy --strict)
├── adapters/
│   ├── claude/                              # Claude adapter (CLAUDE.md, quoted hooks.json --platform claude, verifier .md)
│   └── codex/                               # Codex adapter (AGENTS.md, hooks.json --platform codex, verifier .toml)
├── hooks/
│   └── protect-secrets.py                   # 3-platform 0-LLM-token PreToolUse guard (--platform antigravity|claude|codex)
├── skills/                                  # Single source of truth shared across all 3 platforms
│   ├── trimarketer-build/                   #   Risk-first 3-Tier workflow + templates (verify.template.sh, spec, plan)
│   ├── trimarketer-verify-setup/            #   Fail-closed runtime harness setup (PASS / N/A / INCOMPLETE exit 2)
│   └── trimarketer-harden/                  #   Periodic anti-slop cleanup & 0-LLM-token rule promotion
├── scripts/
│   ├── install.py                           # Ownership-tracked, transactional multi-platform installer/uninstaller
│   ├── verify.sh                            # Self-verification harness (5 stages + --require-all-clis gate)
│   └── check_hygiene.py                     # Version sync, context budgets, multi-platform schemas & g+w check
├── tests/
│   ├── test_protect_secrets.py              # Locked tests for Antigravity PreToolUse guard
│   ├── test_check_hygiene.py                # Locked tests for hygiene, budgets & strict layout
│   ├── test_verify_harness.py               # Locked tests for fail-closed Stage [5/5] & matcher dispatch
│   ├── test_multi_platform.py               # Locked tests for Claude/Codex adapters, installer & Codex CLI
│   └── test_v231_regressions.py             # Locked v2.3.1 regressions (AC1-AC6 permission isolation & rollback)
├── specs/feature-map.md                     # Living map of all surfaces and runtime proofs
├── .github/workflows/ci.yml                 # GitHub Actions CI + release-cli-gate (--require-all-clis)
├── CONTRIBUTING.md
└── LICENSE                                  # MIT
```

## Acknowledgements

`trimarketer.vibecoding` is an independent open-source implementation written from scratch, inspired by engineering practices shared across the agentic coding community: **Lauren Tan** (`pstack` `/create-verification-skill`, Inverse Trust Pyramid), **Thariq Shihipar (`@trq212`)**, **`github/spec-kit`**, **`obra/superpowers`**, **Every Compound Engineering**, and **Anthropic `CLAUDE.md` best practices**.

## Contributing & License

See [CONTRIBUTING.md](./CONTRIBUTING.md). Licensed under [MIT](./LICENSE) — Copyright (c) 2026 TriMarketer.
