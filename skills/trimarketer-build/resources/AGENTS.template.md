# Project Constitution (`AGENTS.md`)

> Keep this file ultra-lean (< 80–120 lines). Follow the **Inverse Trust Pyramid**: encode every mechanical rule as a Type, Linter rule, or Test first — only keep high-judgment rules here that machines cannot enforce.

## 1. Project Overview
- **Product:** <One-sentence description>
- **Primary Stack & Versions:** <e.g., TypeScript 5 (strict), Next.js, PostgreSQL + Drizzle, Vitest, Biome>
- **Dependency Rule:** Do not add new packages without explicit user approval.

## 2. Architecture Boundaries
- `<src/core>/` — Pure business logic (NO direct UI or DB driver imports)
- `<src/infra>/` — Database, auth, payment, external APIs, filesystem
- `<src/app>/` — UI routes, API handlers, CLI entrypoints (validate inputs at boundary, call `core`)
- `specs/` — Living `feature-map.md` + active delta folders (`specs/<feature>/spec.md`, `plan.md`)

## 3. Verification Harness (Single Source of Truth)
- **Primary 1-Command Verify:** `./scripts/verify.sh` *(runs type-check, lint, tests, build, and runtime smoke checks)*
- **Fallback Individual Commands:**
  - Type-check / Compile: `<command>`
  - Lint / Format: `<command>`
  - Tests: `<command>`
  - Build: `<command>`

## 4. Code & Comment Hygiene
- Separate structural refactors from behavioral edits (*Tidy First*).
- **No permission-slip comments:** Never write comments excusing hacks or restating obvious code. Only comment non-obvious invariants (*WHY*) or external reference URLs.
- Never weaken types (`any`, `@ts-ignore`, `# type: ignore`, `.unwrap()`) or disable lint rules without user approval.
- Never commit secrets or edit `.env` directly (update `.env.example` only).

## 5. High-Judgment Lessons (Only What Cannot Be Linted Yet)
<!-- Promote recurring items down into linter/type rules during `trimarketer-harden` -->
- <Example: Keep point deduction and voucher issuance inside one DB transaction.>
