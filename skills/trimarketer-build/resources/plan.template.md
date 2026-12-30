# Technical Plan: <Feature Name>

- **Spec:** `./spec.md`
- **Status:** Draft | Approved | In Progress | Done
- **TDD Execution Mode:** Vertical-Slice TDD *(Preferred — full `verify.sh` GREEN per slice)* | Suite-First Progressive GREEN *(Full test suite locked in T1; pre-existing + completed slice tests GREEN per task; full `verify.sh` GREEN on final implementation task)*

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

## 5. Locked Verifier Plan (Confirm RED Before Production Logic)
- `Test 1:` <Maps to AC-1>
- `Test 2:` <Maps to AC-2>
- `Test 3:` <Maps to AC-3>
- **Full verify command:** `./scripts/verify.sh` *(or exact project verification command)*

## 6. Atomic Tasks
*(Option A — Vertical-Slice TDD: each slice locks its test RED -> implements GREEN -> passes `./scripts/verify.sh`)*
- [ ] **T1 (Slice 1 — AC-1):** <Lock test RED -> implement -> full `./scripts/verify.sh` GREEN>
- [ ] **T2 (Slice 2 — AC-2/AC-3):** <Lock test RED -> implement -> full `./scripts/verify.sh` GREEN>
- [ ] **T3 (Convergence):** <Update `specs/feature-map.md` if surfaces changed & run `trimarketer-verifier` audit (max 2 remediation rounds)>

*(Option B — Suite-First Progressive GREEN: replace above when locking full Tier 3 suite upfront)*
<!--
- [ ] T1: Write full locked test suite; confirm new tests RED while 100% of pre-existing tests stay GREEN
- [ ] T2: Implement core domain slice (type-check + lint + pre-existing + T2 tests GREEN)
- [ ] T3: Implement integration / UI wiring until full `./scripts/verify.sh` exits 0 (100% GREEN)
- [ ] T4: Run `trimarketer-verifier` convergence audit (max 2 remediation rounds)
-->
