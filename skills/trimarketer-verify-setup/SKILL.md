---
name: trimarketer-verify-setup
description: >-
  Project-local runtime verification harness generator for trimarketer.vibecoding v2.3
  (inspired by Lauren Tan's pstack /create-verification-skill). Use when setting up
  a new or existing project's verification script (scripts/verify.sh) and living
  feature map (specs/feature-map.md) so agents prove real runtime behavior instead
  of relying only on mocked unit tests.
---

# trimarketer-verify-setup — Runtime Verification Harness Setup (v2.3)

> **Goal:** Give both you and `trimarketer-verifier` one fail-closed command (`./scripts/verify.sh`) that proves the **real** application passes static checks, passes tests, builds, and works at runtime — without reporting false GREEN on unconfigured checks.

Follow the **4-Step Runtime Playbook** (`Surface → Run → Drive → Observe`):

---

## Step 1: Surface (Map What Real Users Touch)
Inspect the repository to discover every real user-facing surface:
- Web UI routes / pages
- HTTP / GraphQL / RPC API endpoints
- CLI commands / scripts
- Background jobs or database migrations

Record a clean, scannable inventory in `specs/feature-map.md` (3–5 lines per feature) using [feature-map.template.md](../trimarketer-build/resources/feature-map.template.md).

## Step 2: Run (Learn How the App Actually Boots)
Inspect build configs (`package.json`, `pyproject.toml`, `Cargo.toml`, `Makefile`, `docker-compose.yml`, `.env.example`):
- Exact type-check, lint, test, and build commands
- Local dev/start command, port, and healthcheck endpoint
- Required environment variables and local seed/reset commands (never read or print real secrets from `.env`)

## Step 3: Drive (Create Fail-Closed `scripts/verify.sh`)
Create or update `scripts/verify.sh` (starting from [verify.template.sh](../trimarketer-build/resources/verify.template.sh)) and make it executable (`chmod +x scripts/verify.sh`):
1. **Static Gate (`[1/5]` & `[2/5]`):** Strict type-check/compiler + linter/formatter check.
2. **Test Gate (`[3/5]`):** Unit + integration test suite.
3. **Build Gate (`[4/5]`):** Production compile/bundle check (or explicit `echo "N/A (build): interpreted stack"` when no build step exists).
4. **Runtime Smoke Gate (`[5/5]` — Never Leave Unconfigured `SKIP`):**
   Configure Stage `[5/5]` to produce **one** of three honest outcomes:
   - **`PASS` (`exit 0` — Runnable App / API / UI / CLI):** Drive the real surface — boot the app briefly (cleaning up background processes via `trap`), hit `/health` or critical endpoints with `curl -fsS`, run a lightweight Playwright `@smoke` check, or invoke the CLI binary with real test flags/fixtures and assert stdout + exit status.
   - **`N/A (runtime)` (`exit 0` — Pure Library / Static Package Only):** Allowed **only** when the repository has no runnable server, UI, or CLI (e.g., pure library, type definitions, static config pack). Must state the concrete reason (`echo "N/A (runtime): <reason>"`), which `trimarketer-verifier` audits against `specs/feature-map.md`.
   - **`INCOMPLETE` (`exit 2` — Missing Local Prerequisite):** When a runnable app cannot boot locally yet (e.g., missing database container, external sandbox credentials, or hardware device), fail closed with `echo "INCOMPLETE: <missing prerequisite>" >&2; exit 2`. Never exit `0` or claim full `DONE` while runtime proof is `INCOMPLETE`.

Make sure `scripts/verify.sh` uses `set -euo pipefail`, cleans up temporary servers/files on exit, and fails loudly when anything breaks.

## Step 4: Observe (Self-Test the Harness!)
1. Execute `./scripts/verify.sh` via your shell/terminal tool.
2. Confirm every configured stage runs cleanly (no placeholder `TODO` or silent `SKIP` stages exiting `0`). If Stage `[5/5]` exits `2` (`INCOMPLETE`), report the exact missing prerequisite to the user without masking the exit code.
3. Update the project's `AGENTS.md` to declare `./scripts/verify.sh` as the primary verification command.
4. Report the exact command output and baseline status honestly to the user.
