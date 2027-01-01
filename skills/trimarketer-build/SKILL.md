---
name: trimarketer-build
description: >-
  Core daily solo software engineering workflow for trimarketer.vibecoding v2.3.
  Use whenever the user asks to build, design, add features to, refactor, debug,
  or modify software in any language or stack. Enforces risk-first 3-tier sizing,
  In-Your-Own-Words + Attack-the-Premise clarification, Spec-Anchored planning,
  vertical-slice or progressive-green locked tests, fail-closed runtime verification
  (scripts/verify.sh), bounded independent auditing, and Inverse Trust Pyramid compounding.
---

# trimarketer.vibecoding — Core Engineering Workflow (v2.3)

> **First Principles Anchor (Inverse Trust Pyramid):**
> *Spec aligns intent; Types/Linters/Hooks block errors at 0 LLM tokens; Runtime Harnesses prove truth; Small loops prevent entropy; Compound pushes lessons down into code.*

---

## Step 0: Inspect & Triage (Risk-First 3-Tier Right-Sizing)

Before proposing anything, inspect the repository (`AGENTS.md`, `specs/feature-map.md`, `scripts/verify.sh`, build/package config, and affected files). Never guess APIs, libraries, or file paths.

Classify the request into **one** tier and state it in one line:

| Tier | Scope & Risk Profile | Required Flow | Approval Gates |
| :--- | :--- | :--- | :--- |
| **Tier 1 — Quick Fix** | Low-risk typo, UI polish, or isolated bug in 1–2 files with obvious root cause and zero contract/security impact | Reproduce → Minimal Fix → Deterministic Verify (`scripts/verify.sh`) → Diff Summary *(no verifier subagent required)* | 0–1 |
| **Tier 2 — Standard Feature** *(Default)* | New feature, business logic change, API/DB update, multi-file refactor, or moderate-risk contract change | In Your Own Words + Clarify & Mini-Spec → Plan & Tasks → Lock Verifier → Implement → Converge (`trimarketer-verifier`, max 2 rounds) → Compound | **2 gates:** Spec & Plan |
| **Tier 3 — Greenfield / High-Risk** | New project, auth/RBAC, secrets/crypto, payments/billing, destructive schema/data migration, core architecture | Bootstrap & Constitution (`AGENTS.md` + `verify.sh`) → In Your Own Words + Clarify & Spec → Plan & Risk Checklist → Lock Verifier (User-approved) → Implement → Converge → Compound | **3 gates:** Spec, Plan+Checklist, Locked Tests |

**Risk-First Escalation Rule:** Blast radius overrides line/file count. Even a 1-line edit touching **auth/permissions, secrets/crypto, billing/payments, schema/data migrations, or breaking public API/CLI contracts** must escalate to **Tier 2** or **Tier 3**. When unsure between two tiers, default to the **higher** tier unless the user explicitly downgrades it.

---

## Tier 1 Flow (Quick Fix & Systematic Debugging)
1. **Reproduce & isolate first:** Run the exact failing command/case and read the full error/stack trace. For non-obvious bugs, state **1 falsifiable root-cause hypothesis** before editing (never shotgun-edit multiple guesses at once).
2. **Minimal fix + regression check:** Edit only what is required; add a regression test for non-trivial bugs. No unrelated refactors or permission-slip comments.
3. **Verify:** Run `./scripts/verify.sh` (if present) or the project's deterministic checks (type-check, lint, test, build). Low-risk Tier 1 completes directly once deterministic checks pass — do not spawn `trimarketer-verifier` unless risk escalates to Tier 2.
4. **Report:** Root cause, files changed, and actual command output.

---

## Tier 2 & Tier 3 Flow (Closed-Loop Engineering)

### Phase 0: Project Bootstrap, Constitution & Brownfield Safety
- **New Project (Greenfield — Tier 3):**
  1. Create the repo at the active user's projects workspace (per `rules/AGENTS.md` Default Project Storage) unless specified otherwise, and run `git init`.
  2. Scaffold only what is needed (YAGNI — no empty placeholder folders):
     - `AGENTS.md` (< 80–120 lines via [AGENTS.template.md](./resources/AGENTS.template.md)), `README.md`, `specs/`
     - `.gitignore` (blocking `.env`, secrets, build/cache artifacts) and `.env.example`
     - Clean boundaries adapted to the stack (e.g., `src/core/`, `src/infra/`, `src/app/`, `tests/`)
     - Fail-closed deterministic harness from commit 1: strict type-checker/compiler, linter, fast test runner, plus `scripts/verify.sh` (via [verify.template.sh](./resources/verify.template.sh)) and `specs/feature-map.md` (via [feature-map.template.md](./resources/feature-map.template.md)).
  3. Confirm stack & `AGENTS.md` with the user, then make an initial checkpoint commit before Feature #1.
- **Existing / External Project (Brownfield):**
  1. Run `git status --short` first: warn the user if uncommitted changes exist — and if **> 10 files are dirty** (or the repo has no `.git`), explicitly recommend a checkpoint commit before editing so 1-second rollback is preserved.
  2. If `AGENTS.md` or `scripts/verify.sh` is missing on an active repo, offer to initialize them safely via `trimarketer-verify-setup` (zero application-code edits during baseline setup).
  3. **God-File & Hardening Tripwire:** If any file you are about to modify exceeds **600 lines**, flag it to the user and extract cohesive new logic into a separate module instead of bloating the file further. After every **3–5 features/milestones**, suggest a `trimarketer-harden` pass.
  4. Run existing checks to get a baseline. Before changing critical **untested** legacy logic, write a brief **characterization test** locking current behavior.

### Phase 1: In Your Own Words, Attack the Premise & Mini-Spec
1. **Do NOT write code yet.**
2. Start your response with:
   - **In Your Own Words (3–5 concise bullets):** Restate the goal, user impact, and boundaries in plain language so hidden misunderstandings surface immediately.
   - **Attack the Premise (1–2 blunt points):** Challenge any risky assumption, simpler alternative, or potential over-engineering before building.
   - **Clarifying Questions (3–7 sharp questions):** Cover only genuine ambiguities (business rules, edge cases, failure behavior, out-of-scope limits). Skip anything answerable by reading the repo.
3. Once answered (or already unambiguous), write a concise delta spec at `specs/<kebab-feature-name>/spec.md` using [spec.template.md](./resources/spec.template.md).
4. **HARD GATE 1:** Present the spec summary and **STOP**. Wait for explicit user approval.
5. **Interactive HTML Mockup Gate *(UI-Heavy Tier 2/3 Only — Skip for Backend/API/CLI)*:** For new multi-screen UI flows, dashboards, or complex user journeys, offer to generate a single lightweight, clickable throwaway HTML mockup (no backend/DB) covering core flows and states so the user can click through and refine UX before Phase 2. Once approved, feed both `spec.md` and the mockup as context into `plan.md`.

### Phase 2: Plan, Tasks & Risk Checklist
1. Inspect all affected files first.
2. Write `specs/<kebab-feature-name>/plan.md` using [plan.template.md](./resources/plan.template.md): architecture approach, files to touch, interface/data contracts, TDD mode (**Vertical-Slice** vs **Suite-First Progressive GREEN**), verification strategy, and **3–6 atomic tasks**.
3. *(Tier 3 mandatory)* Include a **Risk & Edge-Case Checklist** (invalid inputs, idempotency/concurrency, auth/permissions, failure/rollback consistency, data integrity). If gaps emerge, update `spec.md` first.
4. **HARD GATE 2:** Present the plan and **STOP**. Wait for explicit user approval.

### Phase 3: Lock the Verifier (Test-First Harness)
Choose the TDD execution mode declared in `plan.md`:
- **Mode A — Vertical-Slice TDD *(Preferred)*:** Each behavior slice (`T1`, `T2`, ...) writes its locked test first, confirms **RED** for the expected reason, implements the slice to **GREEN**, and runs full `./scripts/verify.sh` (`exit 0`) before moving to the next slice.
- **Mode B — Suite-First Progressive GREEN *(Required when locking the entire Tier 3 test suite upfront for user sign-off)*:**
  1. Write automated tests covering all acceptance criteria and key edge cases from `spec.md`.
  2. Run the test suite: confirm the new feature tests **FAIL (RED)** for the expected reason while **100% of pre-existing tests remain GREEN**.
  3. *(Tier 3 mandatory)* **HARD GATE 3:** Show the locked test cases for quick user sign-off.
- **LOCK RULE (Both Modes):** Treat written tests as **locked**. Never delete tests, add `.skip`, weaken assertions, or mock away real behavior to turn tests green. If a test contradicts `spec.md`, ask the user before editing it.

### Phase 4: Implement Atomically (Small Loops & Clean Code)
1. Record the starting `<base-sha>` (`git rev-parse HEAD`) before the first task commit so Phase 5 can audit the full commit range.
2. Execute **one task at a time** from `plan.md`.
3. **Tidy First:** Separate structural refactors from behavioral edits; keep passing tests green between them.
4. **Comment Hygiene (Anti-Slop):** Never write *permission-slip comments* justifying dirty hacks/workarounds, nor redundant comments restating obvious code. Only comment non-obvious business invariants (*WHY*) or external reference URLs.
5. **Deterministic Check per Task:**
   - In **Mode A (Vertical-Slice)**, full `./scripts/verify.sh` must pass (`exit 0`) after every slice.
   - In **Mode B (Suite-First Progressive GREEN)**, intermediate tasks must pass type-check + lint + all pre-existing tests + all completed slice tests (zero regressions; unimplemented ACs scheduled for later tasks remain expected failures). The final implementation task **must** pass full `./scripts/verify.sh` (`exit 0`) before entering Phase 5.
   - If `./scripts/verify.sh` exits `2` (`INCOMPLETE` runtime prerequisite), do **not** mask it or claim full `DONE` — surface the missing prerequisite clearly.
6. **Git Checkpoints:** After each task reaches its expected green checkpoint, create a small local commit (or batch if preferred) for 1-second rollback. Never `git push` unless explicitly requested.
7. **3-Strike Stop & Clean-Slate Reset:** If the same error fails 3 consecutive times, STOP guessing, diagnose root cause from first principles, and escalate to the user if an assumption in `plan.md` is flawed. If an implementation diverges too far from `spec.md` or builds on a broken foundation, propose discarding the diverged edits and restarting cleanly with the refined spec/lessons rather than patching endlessly.

### Phase 5: Converge & Independent Verification (Bounded Loop)
1. If user-facing surfaces (UI routes, API endpoints, CLI commands) changed, update `specs/feature-map.md`.
2. Invoke **`trimarketer-verifier`** (fresh context) in **Feature Mode** with `<base-sha>`, plus paths to `spec.md`, `plan.md`, `AGENTS.md`, `specs/feature-map.md`, and `scripts/verify.sh` (or verification commands).
3. **Convergence Budget (Max 2 Remediation Rounds):**
   - If verdict is **FAIL**, fix every blocking spec/verification defect cited, re-run `./scripts/verify.sh`, and re-audit — **up to 2 remediation rounds maximum**.
   - If round 2 still returns **FAIL**, or if the exact same blocker repeats without progress, or if the verifier demands changes outside the approved `spec.md`, **STOP looping immediately** (never auto-PASS): escalate to the user with the verifier report, current evidence, and concrete options.
4. Once `VERDICT: PASS`, report changed files, real verification output, and any manual check needed.

### Phase 6: Compound — Push Lessons Down the Trust Pyramid
After every Tier 2 / Tier 3 task, ask: *Did we hit a recurring mistake, subtle trap, or bug class?* If yes, apply the **Escalation Ladder (strongest first)**:
1. **Level 1 (Best — 0 LLM tokens):** Propose a **Type constraint, Schema check, or Linter rule** so machines physically block the mistake forever.
2. **Level 2 (Strong):** Add a **regression test** or check inside `scripts/verify.sh`.
3. **Level 3 (Last resort only):** Add 1–2 concise lines to project `AGENTS.md` *only* when the rule cannot be encoded mechanically.

---

## Anti-Rationalization Table (Hard Blocks)

| Tempting Excuse | Mandatory Reality |
| :--- | :--- |
| *"It's only 2 lines in auth/migrations; I'll treat it as Tier 1."* | **FORBIDDEN.** High-risk domains (auth, secrets, payments, migrations, public contracts) always escalate to Tier 2/3. |
| *"I'll leave a comment explaining this temporary hack."* | **FORBIDDEN.** Permission-slip comments teach future agents to copy bad patterns. Fix the root cause. |
| *"This test is too strict; I'll relax the assertion or mock the core logic."* | **FORBIDDEN.** Fix the implementation, not the locked verifier. |
| *"Stage [5/5] isn't configured yet, or DB isn't running, so I'll mark it SKIP/DONE."* | **FORBIDDEN.** Unconfigured checks fail closed; missing prerequisites exit `2` (`INCOMPLETE`) and must be reported honestly. |
| *"I checked my own code and it matches the spec."* | Self-review has session bias. Run `trimarketer-verifier` on all Tier 2 & Tier 3 work. |
