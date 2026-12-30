---
name: trimarketer-harden
description: >-
  Periodic codebase hardening and anti-slop cleanup workflow for trimarketer.vibecoding v2.2
  (inspired by Lauren Tan's Inverse Trust Pyramid & Dual-Mode Spark vs Harden). Use when
  the user wants to clean up AI-generated slop, remove permission-slip comments, split
  bloated files, tighten types/security, or convert recurring AGENTS.md/git lessons into
  deterministic 0-LLM-token linter/compiler rules before packaging or releasing.
---

# trimarketer-harden — Periodic Hardening & Trust Pyramid Upgrade (v2.2)

> **Goal:** Reverse entropy after rapid feature building. Push recurring prose rules down the **Inverse Trust Pyramid** into 0-LLM-token deterministic checks (types, linters, tests), eliminate AI slop, and leave the codebase cleaner without breaking behavior.

---

## Step 1: Establish Baseline (Do Not Break Working Code)
1. Check `git status` and record `<base-sha>` (`git rev-parse HEAD`). Warn the user if the working tree is dirty.
2. Run `./scripts/verify.sh` (or the project's full test/lint/build suite) to verify the starting baseline is GREEN.

## Step 2: Audit Across 4 Hardening Lenses (Read-Only First)
Inspect the codebase, `AGENTS.md`, and recent `git log -n 20` for concrete issues across 4 categories:

1. **Trust Pyramid Escalation (Prose → 0-LLM-Token Rules):**
   - Scan `AGENTS.md` Section 5 (Compound Lessons) and recent bug-fix commits.
   - Identify any rule written in prose (*"don't import X from Y"*, *"never use `any`"*, *"always handle promise errors"*, *"ban console.log"*) that can be enforced mechanically by the project's **linter, compiler/tsconfig, or custom lint rule**.
2. **Slop & Comment Purge:**
   - Find *permission-slip comments* (comments excusing hacky workarounds or `TODO`/`FIXME` left behind), redundant comments restating obvious code, dead/unused code, and copy-pasted duplicate blocks.
   - Find type escapes (`any`, `as unknown as`, `@ts-ignore`, `@ts-expect-error`, `# type: ignore`, `.unwrap()`, `eslint-disable`).
3. **Structural & Boundary Hygiene:**
   - Flag oversized god-files (> 300–400 lines doing multiple unrelated jobs) or deeply nested functions.
   - Verify `AGENTS.md` architecture boundaries (`src/core/` must not import UI or DB drivers directly).
4. **Security & Runtime Sanity:**
   - Check input validation at external boundaries (API routes, forms, CLI args).
   - Confirm `.gitignore` blocks `.env` / secrets and no hardcoded tokens or debug endpoints exist.
   - Check `specs/feature-map.md` for drift against actual routes/commands.

## Step 3: Present Hardening Plan & Get Approval
Present a concise, prioritized report grouped by impact:
- **A. New 0-LLM-Token Guardrails** (lint/compiler rules to add + prose lines to DELETE from `AGENTS.md` once enforced mechanically)
- **B. Slop & Type Tightening** (exact files/lines)
- **C. Structural Splits & Security Fixes** (exact files/lines)

**HARD GATE:** Wait for the user to approve which items to apply (all or selected subset).

## Step 4: Execute Safely & Re-Verify
1. Apply approved changes in **small, atomic commits** — strictly separating structural/cleanup changes from any bug fix (*Tidy First*).
2. When adding a new linter/type rule, fix every existing violation and **delete the now-redundant prose rule from `AGENTS.md`** so `AGENTS.md` stays lean (< 120 lines).
3. Run `./scripts/verify.sh` (full verification) after each batch.
4. Invoke **`trimarketer-verifier`** in **Harden Mode** with `<base-sha>`, the approved Hardening Plan items, `AGENTS.md`, and `scripts/verify.sh` to confirm zero behavioral regressions and clean diff (bounded to **max 2 remediation rounds** before escalating to the user).
5. Deliver a before/after summary: rules promoted to deterministic linters/types, lines/slop removed, and verification evidence.
