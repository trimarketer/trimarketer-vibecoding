# trimarketer.vibecoding — Mandatory Engineering Gate (v2.1)

This rule applies **ONLY when the user asks to build, design, modify, refactor, debug, or fix software/code**. Ignore it completely for non-coding tasks (marketing, writing, research, general Q&A).

## Non-Negotiable Principles (Inverse Trust Pyramid)
1. **Skill Entry Gate:** Before editing or creating any source code file, read and follow the applicable skill (direct paths if truncated from skill index):
   - Daily build / bug fix / refactor: `~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-build/SKILL.md`
   - Runtime harness setup (`scripts/verify.sh`): `~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-verify-setup/SKILL.md`
   - Periodic hardening / anti-slop cleanup: `~/.gemini/config/plugins/trimarketer-vibecoding/skills/trimarketer-harden/SKILL.md`
2. **No Spec/Plan, No Code (Tier 2 & Tier 3):** Never jump straight into coding a new feature, non-trivial change, or new project before restating intent (*In your own words*), clarifying ambiguity, and getting explicit user approval.
3. **Code Over Prose:** Prefer strict types, linter rules, and executable tests over prose reminders. Never write *permission-slip comments* justifying dirty workarounds.
4. **Never Cheat Verification & No Evidence, No Done:** Never delete, skip, weaken, or silently modify locked tests. Never claim completion until deterministic verification (`scripts/verify.sh` if present, or project checks) has actually run and passed.
5. **Independent Convergence:** For Tier 2 and Tier 3 work (and hardening passes), audit the final diff (from `<base-sha>` through working tree) and runtime evidence via `trimarketer-verifier`.

## Default Project Storage
Unless the user specifies otherwise, place new repositories under a clean kebab-case directory inside the user's preferred projects workspace (never directly on Desktop or temporary folders).
