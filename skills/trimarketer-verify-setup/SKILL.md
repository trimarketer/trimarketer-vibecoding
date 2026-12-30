---
name: trimarketer-verify-setup
description: >-
  Project-local runtime verification harness generator for trimarketer.vibecoding v2.1
  (inspired by Lauren Tan's pstack /create-verification-skill). Use when setting up
  a new or existing project's verification script (scripts/verify.sh) and living
  feature map (specs/feature-map.md) so agents prove real runtime behavior instead
  of relying only on mocked unit tests.
---

# trimarketer-verify-setup — Runtime Verification Harness Setup

> **Goal:** Give both you and `trimarketer-verifier` one deterministic command (`./scripts/verify.sh`) that proves the **real** application builds, passes static checks, passes tests, and works at runtime — without manual click-testing by the user.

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

## Step 3: Drive (Create `scripts/verify.sh`)
Create or update `scripts/verify.sh` (starting from [verify.template.sh](../trimarketer-build/resources/verify.template.sh)) and make it executable (`chmod +x scripts/verify.sh`):
1. **Static Gate (0-guesswork):** Strict type-check/compiler + linter/formatter check.
2. **Test Gate:** Unit + integration test suite.
3. **Build Gate:** Production compile/bundle check.
4. **Runtime Smoke Gate (Drive the real surface):**
   - **API / Web backend:** Boot app briefly (or target running dev server), hit `/health` or critical endpoints with `curl -fsS`, assert status + JSON shape, clean up background process cleanly via `trap`.
   - **Web UI:** Run lightweight Playwright `@smoke` test (or note exact browser verification flow if Playwright is not installed yet).
   - **CLI:** Execute the compiled CLI binary with test flags/fixtures and assert stdout + exit code.

Make sure `scripts/verify.sh` uses `set -euo pipefail`, cleans up any temporary test servers/files on exit, and fails loudly with clear error output when anything breaks.

## Step 4: Observe (Self-Test the Harness!)
1. Actually execute `./scripts/verify.sh` via `run_command`.
2. Confirm every stage runs cleanly and exits `0` with real evidence (no `TODO` placeholders left in active stages).
3. Update the project's `AGENTS.md` to declare `./scripts/verify.sh` as the primary verification command.
4. Report the exact output and list any missing prerequisites (e.g., local DB not started yet) clearly to the user.
