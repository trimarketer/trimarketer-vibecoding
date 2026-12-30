#!/usr/bin/env python3
"""Regression tests for verify.template.sh fail-closed stages (F01) and hooks.json dispatch (F02)."""

import json
import os
import re
import subprocess
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_SH = os.path.join(
    REPO_ROOT, "skills", "trimarketer-build", "resources", "verify.template.sh"
)
HOOKS_JSON = os.path.join(REPO_ROOT, "hooks.json")


def _configure_stages_1_to_4(template_text: str) -> str:
    """Replace only stages [1/5]..[4/5] fail-closed placeholders with `true`, leaving [5/5] untouched."""
    lines = template_text.splitlines()
    out: list[str] = []
    in_stage_5 = False
    skip_exit = False
    for line in lines:
        if "[5/5]" in line:
            in_stage_5 = True
        if not in_stage_5 and line.startswith('echo "ERROR: configure '):
            out.append("true")
            skip_exit = True
            continue
        if skip_exit and line.strip() == "exit 1":
            skip_exit = False
            continue
        out.append(line)
    return "\n".join(out) + "\n"


class TestVerifyTemplateFailClosed(unittest.TestCase):
    def test_raw_template_fails_closed(self) -> None:
        proc = subprocess.run(
            ["bash", TEMPLATE_SH],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertNotIn("=== VERIFY PASSED ===", proc.stdout)

    def test_stages_1_to_4_configured_still_fails_closed_when_stage_5_unconfigured(
        self,
    ) -> None:
        with open(TEMPLATE_SH, encoding="utf-8") as f:
            raw = f.read()
        partially_configured = _configure_stages_1_to_4(raw)
        proc = subprocess.run(
            ["bash", "-c", partially_configured],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(
            proc.returncode,
            0,
            msg="Stage [5/5] must fail closed when runtime check is still unconfigured!",
        )
        self.assertNotIn("=== VERIFY PASSED ===", proc.stdout)

    def test_passes_when_stage_5_configured_with_smoke_or_explicit_na(self) -> None:
        with open(TEMPLATE_SH, encoding="utf-8") as f:
            raw = f.read()
        self.assertIn("N/A (runtime):", raw)
        self.assertIn("INCOMPLETE:", raw)
        part = _configure_stages_1_to_4(raw)
        idx = part.index('echo "=== [5/5]')
        head = part[:idx]
        tail_na = (
            'echo "=== [5/5] Runtime Smoke Check ==="\n'
            'echo "N/A (runtime): pure stdlib library covered by subprocess tests"\n'
            'echo "=== VERIFY PASSED ==="\n'
        )
        proc = subprocess.run(
            ["bash", "-c", head + tail_na],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, msg=proc.stderr)
        self.assertIn("=== VERIFY PASSED ===", proc.stdout)

        tail_incomplete = (
            'echo "=== [5/5] Runtime Smoke Check ==="\n'
            'echo "INCOMPLETE: local database container is not running" >&2\n'
            "exit 2\n"
            'echo "=== VERIFY PASSED ==="\n'
        )
        proc_inc = subprocess.run(
            ["bash", "-c", head + tail_incomplete],
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc_inc.returncode, 2)
        self.assertNotIn("=== VERIFY PASSED ===", proc_inc.stdout)


class TestHooksJsonMatcherDispatch(unittest.TestCase):
    def test_hooks_json_matcher_routes_all_required_tools_end_to_end(self) -> None:
        with open(HOOKS_JSON, encoding="utf-8") as f:
            hooks = json.load(f)

        pre_groups = []
        for spec in hooks.values():
            if isinstance(spec, dict) and spec.get("enabled", True) is not False:
                pre_groups.extend(spec.get("PreToolUse", []))

        self.assertTrue(pre_groups, "Expected active PreToolUse hook groups in hooks.json")

        cases = [
            ("read_file", {"Path": ".env"}, "force_ask"),
            ("read_file", {"Path": ".env.example"}, "allow"),
            ("write_file", {"Path": ".env"}, "deny"),
            ("edit_file", {"Path": "id_rsa"}, "deny"),
            ("run_command", {"CommandLine": "git -C /tmp push -f"}, "force_ask"),
            ("run_command", {"CommandLine": "git status"}, "allow"),
        ]

        for tool_name, args, expected_decision in cases:
            with self.subTest(tool=tool_name, args=args):
                matched_commands: list[str] = []
                for group in pre_groups:
                    matcher = group.get("matcher", "")
                    matches = matcher in ("*", "") or bool(
                        re.search(matcher, tool_name)
                    )
                    if matches:
                        for handler in group.get("hooks", []):
                            matched_commands.append(handler["command"])

                self.assertTrue(
                    matched_commands,
                    f"No PreToolUse matcher in hooks.json matched tool '{tool_name}'",
                )

                payload = json.dumps(
                    {"toolCall": {"id": "smoke_1", "name": tool_name, "args": args}}
                )
                for cmd in matched_commands:
                    proc = subprocess.run(
                        cmd,
                        shell=True,
                        cwd=REPO_ROOT,
                        input=payload,
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    out = json.loads(proc.stdout)
                    self.assertEqual(out.get("decision"), expected_decision)


if __name__ == "__main__":
    unittest.main()
