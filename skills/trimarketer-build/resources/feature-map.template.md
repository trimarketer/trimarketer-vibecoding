# Living Feature Map (`specs/feature-map.md`)

> Scannable, user-facing map of what this application actually does and how to verify it at runtime. Keep each feature to 3–5 lines. Update whenever user-facing surfaces change.

## Local Boot & Runtime Surface
- **Start Command:** `<e.g., pnpm dev>`
- **Base URL / Port:** `<e.g., http://localhost:3000>`
- **Seed / Reset Data:** `<e.g., pnpm db:seed or N/A>`
- **1-Command Verify:** `./scripts/verify.sh`

---

## Features

### 1. <Feature Name>
- **Surface / Entry:** `<Route / API endpoint / CLI command>`
- **Core Behavior:** `<1-line summary of observable user behavior>`
- **Key Edge Cases:** `<e.g., invalid input -> 400; duplicate click -> idempotent>`
- **Runtime Proof:** `<Exact command or test file proving it works, e.g., tests/e2e/auth.spec.ts or curl check>`
