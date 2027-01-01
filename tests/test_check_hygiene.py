#!/usr/bin/env python3
"""Locked unit tests for scripts/check_hygiene.py (AC-1, AC-2, AC-3)."""

import json
import os
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK_SCRIPT = os.path.join(REPO_ROOT, "scripts", "check_hygiene.py")


def run_hygiene(
    root: str, check_shared_perms: bool = False
) -> subprocess.CompletedProcess[str]:
    cmd = [sys.executable, CHECK_SCRIPT, "--root", root]
    if check_shared_perms:
        cmd.append("--check-shared-perms")
    return subprocess.run(
        cmd,
        text=True,
        capture_output=True,
        check=False,
    )


def make_clean_fixture(base_dir: str) -> str:
    os.chmod(base_dir, 0o775)
    files = {
        "plugin.json": json.dumps(
            {
                "name": "trimarketer-vibecoding",
                "version": "2.3.1",
                "description": "Test fixture plugin",
                "logo": "assets/logo.svg",
            }
        ),
        ".claude-plugin/plugin.json": json.dumps(
            {
                "name": "trimarketer-vibecoding",
                "version": "2.3.1",
                "skills": "./skills",
                "agents": "./adapters/claude/agents/trimarketer-verifier.md",
                "hooks": "./adapters/claude/hooks.json",
            }
        ),
        ".claude-plugin/marketplace.json": json.dumps(
            {
                "name": "trimarketer-vibecoding",
                "version": "2.3.1",
                "owner": {"name": "TriMarketer"},
                "plugins": [{"name": "trimarketer-vibecoding", "source": "./"}],
            }
        ),
        ".codex-plugin/plugin.json": json.dumps(
            {
                "name": "trimarketer-vibecoding",
                "version": "2.3.1",
                "skills": "./skills/",
            }
        ),
        ".agents/plugins/marketplace.json": json.dumps(
            {
                "name": "trimarketer-vibecoding",
                "plugins": [
                    {
                        "name": "trimarketer-vibecoding",
                        "source": {"source": "local", "path": "."},
                    }
                ],
            }
        ),
        "assets/logo.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"></svg>\n',
        "hooks.json": json.dumps(
            {
                "trimarketer-safety-guard": {
                    "PreToolUse": [
                        {
                            "matcher": "read_file|write_file|edit_file|run_command",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": "python3 ./hooks/protect-secrets.py --platform antigravity",
                                    "timeout": 10,
                                }
                            ],
                        }
                    ]
                }
            }
        ),
        "adapters/claude/hooks.json": json.dumps(
            {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Read|Write|Edit|MultiEdit|NotebookEdit|Bash",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/protect-secrets.py" --platform claude',
                                    "timeout": 10,
                                }
                            ],
                        }
                    ]
                }
            }
        ),
        "adapters/claude/CLAUDE.md": "# trimarketer.vibecoding — Mandatory Gate (v2.3)\n",
        "adapters/claude/agents/trimarketer-verifier.md": (
            "---\nname: trimarketer-verifier\ndescription: v2.3\ntools: Read, Grep, Glob, Bash\n---\n"
        ),
        "adapters/codex/hooks.json": json.dumps(
            {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash|apply_patch|Read|Write|Edit",
                            "hooks": [
                                {
                                    "type": "command",
                                    "command": "python3 ./hooks/protect-secrets.py --platform codex",
                                    "timeout": 10,
                                }
                            ],
                        }
                    ]
                }
            }
        ),
        "adapters/codex/AGENTS.md": "# trimarketer.vibecoding — Mandatory Gate (v2.3)\n",
        "adapters/codex/agents/trimarketer-verifier.toml": (
            'name = "trimarketer-verifier"\n'
            'description = "v2.3 auditor"\n'
            'sandbox_mode = "read-only"\n'
            'developer_instructions = "Audit v2.3"\n'
        ),
        "hooks/protect-secrets.py": "#!/usr/bin/env python3\nprint('{\"decision\":\"allow\"}')\n",
        "README.md": "# trimarketer.vibecoding (v2.3.1)\n",
        ".agents/rules/repo-constitution.md": "# Project Constitution\n\nPrimary verify: `./scripts/verify.sh`\n",
        "specs/feature-map.md": "# Living Feature Map\n\n- hooks/protect-secrets.py\n",
        "rules/AGENTS.md": "# trimarketer.vibecoding — Mandatory Engineering Gate (v2.3)\n",
        "agents/trimarketer-verifier.md": (
            "---\nname: trimarketer-verifier\ndescription: v2.3\n---\n"
            "# trimarketer-verifier (v2.3)\n"
        ),
        "skills/trimarketer-build/SKILL.md": (
            "---\nname: trimarketer-build\ndescription: v2.3\n---\n"
            "# trimarketer-build (v2.3)\n"
        ),
        "skills/trimarketer-harden/SKILL.md": (
            "---\nname: trimarketer-harden\ndescription: v2.3\n---\n"
        ),
        "skills/trimarketer-verify-setup/SKILL.md": (
            "---\nname: trimarketer-verify-setup\ndescription: v2.3\n---\n"
        ),
    }
    for rel, content in files.items():
        full = os.path.join(base_dir, rel)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        os.chmod(full, 0o775 if rel.endswith(".py") else 0o664)
    for root, dirs, _ in os.walk(base_dir):
        os.chmod(root, 0o775)
        for d in dirs:
            os.chmod(os.path.join(root, d), 0o775)
    return base_dir


class TestCheckHygiene(unittest.TestCase):
    def test_passes_clean_fixture(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            res = run_hygiene(tmp)
            self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)

    def test_fails_on_version_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            readme = os.path.join(tmp, "README.md")
            with open(readme, "w", encoding="utf-8") as f:
                f.write("# trimarketer.vibecoding (v2.0.0)\n")
            os.chmod(readme, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("README.md", res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            skill = os.path.join(tmp, "skills", "trimarketer-harden", "SKILL.md")
            with open(skill, "w", encoding="utf-8") as f:
                f.write("---\nname: trimarketer-harden\ndescription: v2.0\n---\n")
            os.chmod(skill, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("trimarketer-harden/SKILL.md", res.stderr)

    def test_fails_on_context_budget_overflow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            rule_file = os.path.join(tmp, "rules", "AGENTS.md")
            with open(rule_file, "w", encoding="utf-8") as f:
                f.write("# v2.3\n" + ("- rule line\n" * 31))
            os.chmod(rule_file, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("rules/AGENTS.md", res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            rule_file = os.path.join(tmp, "rules", "AGENTS.md")
            with open(rule_file, "w", encoding="utf-8") as f:
                f.write("# v2.3\n" + ("x" * 3100) + "\n")
            os.chmod(rule_file, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("bytes", res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            root_agents = os.path.join(tmp, ".agents", "rules", "repo-constitution.md")
            with open(root_agents, "w", encoding="utf-8") as f:
                f.write("# Constitution\n" + ("- line\n" * 101))
            os.chmod(root_agents, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("repo-constitution.md", res.stderr)

    def test_fails_on_stray_root_agents_md_or_broken_hooks_config(self) -> None:
        # F09 regression: root AGENTS.md triggers agy plugin validate --strict warning
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            stray = os.path.join(tmp, "AGENTS.md")
            with open(stray, "w", encoding="utf-8") as f:
                f.write("# Stray root AGENTS.md\n")
            os.chmod(stray, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("AGENTS.md", res.stderr)

        # F02 regression: mutated matcher missing required tool must fail hygiene check
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            hooks_file = os.path.join(tmp, "hooks.json")
            with open(hooks_file, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "trimarketer-safety-guard": {
                            "PreToolUse": [
                                {
                                    "matcher": "nonexistent_tool",
                                    "hooks": [
                                        {
                                            "type": "command",
                                            "command": "python3 ./hooks/protect-secrets.py",
                                        }
                                    ],
                                }
                            ]
                        }
                    },
                    f,
                )
            os.chmod(hooks_file, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("matcher", res.stderr.lower())

        # F02 regression: non-executable hook script or missing logo file must fail
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            os.chmod(os.path.join(tmp, "hooks", "protect-secrets.py"), 0o644)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("executable", res.stderr.lower())

        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            os.remove(os.path.join(tmp, "assets", "logo.svg"))
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("logo", res.stderr.lower())

        # v2.3.1 regression: Claude plugin.json agents directory (not ending in .md) must fail
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            cp = os.path.join(tmp, ".claude-plugin", "plugin.json")
            with open(cp, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "name": "trimarketer-vibecoding",
                        "version": "2.3.1",
                        "skills": "./skills",
                        "agents": "./adapters/claude/agents",
                        "hooks": "./adapters/claude/hooks.json",
                    },
                    f,
                )
            os.chmod(cp, 0o664)
            res = run_hygiene(tmp)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(".md", res.stderr)

    def test_fails_on_missing_group_write_bit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            target = os.path.join(tmp, "README.md")
            os.chmod(target, 0o644)
            # Default portable mode (standard git clone umask 022) passes
            self.assertEqual(run_hygiene(tmp).returncode, 0)
            # Opt-in shared-checkout mode catches missing g+w
            res = run_hygiene(tmp, check_shared_perms=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("README.md", res.stderr)
            self.assertIn("chmod", res.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            make_clean_fixture(tmp)
            target_dir = os.path.join(tmp, "specs")
            os.chmod(target_dir, 0o755)
            res = run_hygiene(tmp, check_shared_perms=True)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("specs", res.stderr)
            self.assertIn("chmod", res.stderr)

    def test_repo_root_hygiene_passes(self) -> None:
        res = run_hygiene(REPO_ROOT)
        self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)
        self.assertFalse(os.path.exists(os.path.join(REPO_ROOT, "AGENTS.md")))
        self.assertTrue(
            os.path.isfile(
                os.path.join(REPO_ROOT, ".agents", "rules", "repo-constitution.md")
            )
        )
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, "assets", "logo.svg")))
        self.assertTrue(os.path.isfile(os.path.join(REPO_ROOT, "specs", "feature-map.md")))


if __name__ == "__main__":
    unittest.main()
