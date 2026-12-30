# Technical Plan: <Feature Name>

- **Spec:** `./spec.md`
- **Status:** Draft | Approved | In Progress | Done

## 1. Approach & Architecture Notes
<Brief explanation of HOW this fits cleanly into the existing architecture without violating AGENTS.md boundaries.>

## 2. Interfaces / Data / Contract Changes
- **Data / Schema:** <Tables, fields, migrations, or "None">
- **API / Public Interfaces:** <Endpoints, function signatures, input/output shapes>

## 3. Files to Create or Modify
- `[CREATE]` `<path/to/new_file>` — <Purpose>
- `[MODIFY]` `<path/to/existing_file>` — <Specific change>
- `[TEST]` `<path/to/test_file>` — <Covers AC-1, AC-2, AC-3>

## 4. Risk & Edge-Case Checklist (Required for Tier 3)
- [ ] Input validation & boundary values handled
- [ ] Duplicate / concurrent execution (idempotency / locking) handled
- [ ] Auth / permission checks enforced server-side
- [ ] Failure modes leave state consistent (no partial writes)
- [ ] No new unapproved dependencies or secret leaks

## 5. Locked Verifier Plan (Write & Confirm RED First)
- `Test 1:` <Maps to AC-1>
- `Test 2:` <Maps to AC-2>
- `Test 3:` <Maps to AC-3>
- **Verify command:** `<exact command>`

## 6. Atomic Tasks
- [ ] **T1:** <Write locked tests / verifier and confirm RED>
- [ ] **T2:** <Data / core domain implementation>
- [ ] **T3:** <Integration / API / UI wiring>
- [ ] **T4:** <Run full harness (type-check, lint, test, build) until GREEN>
- [ ] **T5:** <Run `trimarketer-verifier` convergence audit>
