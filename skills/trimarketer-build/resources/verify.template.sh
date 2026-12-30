#!/usr/bin/env bash
# trimarketer.vibecoding — Single-Command Deterministic Verification Harness
# Replace each unconfigured stage below to match your project's stack.
# Every unconfigured stage intentionally fails closed (exit 1) so verify.sh never reports a false GREEN.
# Both coding agents and trimarketer-verifier run this script as the single source of truth.

set -euo pipefail

echo "=== [1/5] Type-check / Compile ==="
# Example TS:   pnpm tsc --noEmit
# Example Py:   uv run pyright
# Example Rust: cargo check --all-targets
echo "ERROR: configure type-check command in scripts/verify.sh" >&2
exit 1

echo "=== [2/5] Lint & Format Check ==="
# Example TS:   pnpm biome check .
# Example Py:   uv run ruff check .
# Example Rust: cargo clippy --all-targets -- -D warnings
echo "ERROR: configure lint command in scripts/verify.sh" >&2
exit 1

echo "=== [3/5] Automated Tests ==="
# Example TS:   pnpm vitest run
# Example Py:   uv run pytest
# Example Rust: cargo test
echo "ERROR: configure test command in scripts/verify.sh" >&2
exit 1

echo "=== [4/5] Build ==="
# Example TS:   pnpm build
# Example Rust: cargo build
# Interpreted stacks without a build step: replace lines below with `echo "N/A (build): interpreted stack"`
echo "ERROR: configure build command (or mark N/A for interpreted stacks) in scripts/verify.sh" >&2
exit 1

echo "=== [5/5] Runtime Smoke Check ==="
# Prove the real surface boots and responds — do not rely solely on mocked unit tests.
# Choose ONE of three explicit outcomes (never leave an unconfigured SKIP):
#   1. Runnable App / API / UI / CLI (PASS -> exit 0):
#      curl -fsS http://localhost:3000/api/health > /dev/null
#      pnpm playwright test --grep @smoke
#   2. Non-runtime library / static package (N/A -> exit 0, audited by trimarketer-verifier):
#      echo "N/A (runtime): pure library covered by deterministic test suite"
#   3. Blocked by missing local service/env prerequisite (INCOMPLETE -> exit 2, blocks claiming DONE):
#      echo "INCOMPLETE: local database container is not running" >&2; exit 2
echo "ERROR: configure runtime smoke check (or explicit 'echo \"N/A (runtime): <reason>\"' for non-runtime packages) in scripts/verify.sh" >&2
exit 1

echo "=== VERIFY PASSED ==="
