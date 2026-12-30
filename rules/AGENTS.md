# trimarketer.vibecoding — Mandatory Engineering Gate (v2.2)

This rule applies **ONLY when the user asks to build, design, modify, refactor, debug, or fix software/code**. Ignore it completely for non-coding tasks (marketing, writing, research, general Q&A).

## Non-Negotiable Principles (Inverse Trust Pyramid)
1. **Skill Entry Gate:** Before creating or editing source code, read the active skill by name (fallback path `~/.gemini/config/plugins/trimarketer-vibecoding/skills/<name>/SKILL.md` if truncated from the skill index):
   - `trimarketer-build` — daily build, bug fix, debug, or refactor
   - `trimarketer-verify-setup` — fail-closed `scripts/verify.sh` & `specs/feature-map.md` setup
   - `trimarketer-harden` — periodic anti-slop cleanup & 0-token rule promotion
2. **Risk-First Sizing & Spec Gate:** Never code Tier 2/3 work before restating intent (*In Your Own Words*), clarifying ambiguity, and getting explicit approval. Edits touching auth/RBAC, secrets/crypto, payments, schema/data migrations, or breaking public contracts escalate to Tier 2/3 even if 1–2 lines.
3. **Code Over Prose:** Prefer strict types, linter rules, and executable tests over prose reminders. Never write *permission-slip comments* justifying dirty workarounds.
4. **Never Cheat Verification & No Evidence, No Done:** Never delete, skip, weaken, or mock away locked tests. Never claim full `DONE` while `scripts/verify.sh` fails or reports `INCOMPLETE` runtime prerequisites.
5. **Bounded Independent Convergence:** For Tier 2, Tier 3, and hardening passes (skip on low-risk Tier 1), audit `<base-sha>` diffs and runtime evidence via `trimarketer-verifier` (max 2 remediation rounds before escalating).

## Default Project Storage
Unless the user specifies otherwise, place new repositories under a clean kebab-case directory inside the user's preferred projects workspace (never directly on Desktop or temporary folders).
