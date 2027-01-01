#!/usr/bin/env python3
"""Locked tests for v2.3.0 multi-platform support (Antigravity + Claude Code + Codex)."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK_SCRIPT = os.path.join(REPO_ROOT, "hooks", "protect-secrets.py")
INSTALL_SCRIPT = os.path.join(REPO_ROOT, "scripts", "install.py")


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _read_bytes(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def _read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_claude_codex_hook(
    tool_name: str, tool_input: dict, platform: str = "claude"
) -> dict | None:
    """
    Execute protect-secrets.py with explicit --platform ('claude' or 'codex').
    Per official Claude Code & Codex hooks specs (v2.3.1 AC1):
    - Neutral/safe calls exit 0 with EMPTY stdout (returning None here so native permission prompts stay intact).
    - Blocked/confirmation-gated calls return the nested `hookSpecificOutput` dict.
    """
    payload = {
        "session_id": "sess_test_1",
        "cwd": "/tmp/project",
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
    }
    proc = subprocess.run(
        [sys.executable, HOOK_SCRIPT, "--platform", platform],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"Hook exited {proc.returncode}; stdout={proc.stdout!r}; stderr={proc.stderr!r}"
        )
    if not proc.stdout.strip():
        return None
    data = json.loads(proc.stdout)
    hso = data.get("hookSpecificOutput")
    if not isinstance(hso, dict):
        raise AssertionError(f"Expected hookSpecificOutput object, got: {data!r}")
    if hso.get("hookEventName") != "PreToolUse":
        raise AssertionError(f"Expected hookEventName='PreToolUse', got: {hso!r}")
    return hso


class TestProtectSecretsClaudeCodexDialect(unittest.TestCase):
    def test_denies_write_edit_multiedit_on_secrets_and_allows_templates(self) -> None:
        for tool in ("Write", "Edit"):
            for secret in (".env", "/tmp/.env.local", "/home/u/.ssh/id_rsa", "certs/server.key", ".netrc"):
                with self.subTest(tool=tool, secret=secret):
                    res = run_claude_codex_hook(tool, {"file_path": secret}, platform="claude")
                    assert res is not None
                    self.assertEqual(res.get("permissionDecision"), "deny")
                    self.assertTrue(res.get("permissionDecisionReason"))

            for safe in (".env.example", ".env.sample", ".env.template", ".env.schema", "src/app.py"):
                with self.subTest(tool=tool, safe=safe):
                    res = run_claude_codex_hook(tool, {"file_path": safe}, platform="claude")
                    self.assertIsNone(res)

        res_multi_deny = run_claude_codex_hook(
            "MultiEdit",
            {
                "file_path": "src/app.py",
                "edits": [{"file_path": ".env.production", "old_string": "a", "new_string": "b"}],
            },
            platform="claude",
        )
        assert res_multi_deny is not None
        self.assertEqual(res_multi_deny.get("permissionDecision"), "deny")

        res_multi_allow = run_claude_codex_hook(
            "MultiEdit",
            {"file_path": ".env.example", "edits": [{"old_string": "a", "new_string": "b"}]},
            platform="claude",
        )
        self.assertIsNone(res_multi_allow)

    def test_asks_on_read_secrets_and_allows_templates(self) -> None:
        for secret in (".env", "/tmp/app/.env.production", "keys/id_ed25519", "AuthKey_1.p8", ".pypirc"):
            with self.subTest(secret=secret):
                res = run_claude_codex_hook("Read", {"file_path": secret}, platform="claude")
                assert res is not None
                self.assertEqual(res.get("permissionDecision"), "ask")
                self.assertTrue(res.get("permissionDecisionReason"))

        for safe in (".env.example", ".env.template", "README.md", "src/index.ts"):
            with self.subTest(safe=safe):
                res = run_claude_codex_hook("Read", {"file_path": safe}, platform="claude")
                self.assertIsNone(res)

    def test_asks_on_destructive_bash_and_allows_safe_bash(self) -> None:
        risky = [
            "git push -f origin main",
            "git -C /tmp/repo reset --hard HEAD~1",
            "git clean -fd",
            "git add .env.local",
            "echo SECRET=1 > .env",
            "cp .env.example .env",
        ]
        for cmd in risky:
            with self.subTest(cmd=cmd):
                res = run_claude_codex_hook("Bash", {"command": cmd}, platform="claude")
                assert res is not None
                self.assertEqual(res.get("permissionDecision"), "ask")
                self.assertTrue(res.get("permissionDecisionReason"))

        safe = [
            "git status",
            "git add .env.example",
            "echo 'never run git push -f'",
            "python3 -m unittest discover -s tests",
        ]
        for cmd in safe:
            with self.subTest(cmd=cmd):
                res = run_claude_codex_hook("Bash", {"command": cmd}, platform="claude")
                self.assertIsNone(res)

    def test_denies_codex_apply_patch_on_secrets_and_allows_safe_patches(self) -> None:
        secret_patches = [
            "*** Begin Patch\n*** Add File: .env\n+SECRET=1\n*** End Patch\n",
            "*** Begin Patch\n*** Update File: apps/web/.env.local\n@@\n-A=1\n+A=2\n*** End Patch\n",
            "*** Begin Patch\n*** Delete File: ~/.ssh/id_rsa\n*** End Patch\n",
            "*** Begin Patch\n*** Update File: tmp.txt\n*** Move to: certs/server.key\n@@\n*** End Patch\n",
        ]
        for patch in secret_patches:
            with self.subTest(patch=patch.splitlines()[1]):
                res = run_claude_codex_hook("apply_patch", {"command": patch}, platform="codex")
                assert res is not None
                self.assertEqual(res.get("permissionDecision"), "deny")
                self.assertTrue(res.get("permissionDecisionReason"))

        safe_patch = (
            "*** Begin Patch\n"
            "*** Update File: .env.example\n"
            "@@\n-API_KEY=\n+API_KEY=example\n"
            "*** Update File: src/main.py\n"
            "@@\n+print('ok')\n"
            "*** End Patch\n"
        )
        res_safe = run_claude_codex_hook("apply_patch", {"command": safe_patch}, platform="codex")
        self.assertIsNone(res_safe)

    def test_claude_codex_unknown_tool_allows(self) -> None:
        self.assertIsNone(run_claude_codex_hook("WebSearch", {"query": ".env"}, platform="claude"))
        self.assertIsNone(run_claude_codex_hook("WebSearch", {"query": ".env"}, platform="codex"))


class TestMultiPlatformManifestsAndAdapters(unittest.TestCase):
    def test_claude_plugin_and_marketplace_manifests_and_hooks_dispatch(self) -> None:
        plugin_path = os.path.join(REPO_ROOT, ".claude-plugin", "plugin.json")
        market_path = os.path.join(REPO_ROOT, ".claude-plugin", "marketplace.json")
        self.assertTrue(os.path.isfile(plugin_path), "Missing .claude-plugin/plugin.json")
        self.assertTrue(os.path.isfile(market_path), "Missing .claude-plugin/marketplace.json")

        plugin = _read_json(plugin_path)
        self.assertEqual(plugin.get("name"), "trimarketer-vibecoding")
        self.assertEqual(plugin.get("version"), "2.3.1")
        for key in ("skills", "agents", "hooks"):
            rel = plugin.get(key)
            self.assertTrue(rel, f"Missing '{key}' in .claude-plugin/plugin.json")
            self.assertTrue(
                os.path.exists(os.path.normpath(os.path.join(REPO_ROOT, rel))),
                f"Broken path in .claude-plugin/plugin.json: {rel}",
            )

        market = _read_json(market_path)
        self.assertEqual(market.get("name"), "trimarketer-vibecoding")
        self.assertTrue(market.get("plugins"))

        claude_hooks = _read_json(os.path.join(REPO_ROOT, "adapters", "claude", "hooks.json"))
        pre_groups = claude_hooks.get("hooks", {}).get("PreToolUse", [])
        self.assertTrue(pre_groups)

        env = os.environ.copy()
        env["CLAUDE_PLUGIN_ROOT"] = REPO_ROOT
        for tool_name, tool_input, expected in (
            ("Read", {"file_path": ".env"}, "ask"),
            ("Write", {"file_path": ".env"}, "deny"),
            ("Edit", {"file_path": "id_rsa"}, "deny"),
            ("MultiEdit", {"file_path": ".env.local"}, "deny"),
            ("Bash", {"command": "git push -f origin main"}, "ask"),
            ("Bash", {"command": "git status"}, None),
        ):
            cmds = [
                h["command"]
                for g in pre_groups
                if re.search(g.get("matcher", ""), tool_name)
                for h in g.get("hooks", [])
            ]
            self.assertTrue(cmds, f"No Claude hook matcher matched {tool_name}")
            payload = json.dumps(
                {"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_input": tool_input}
            )
            proc = subprocess.run(
                cmds[0], shell=True, cwd=REPO_ROOT, env=env, input=payload, text=True, capture_output=True
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            if expected is None:
                self.assertEqual(proc.stdout.strip(), "")
            else:
                out = json.loads(proc.stdout)
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], expected)

        agent_md = _read_text(
            os.path.join(REPO_ROOT, "adapters", "claude", "agents", "trimarketer-verifier.md")
        )
        self.assertIn("tools: Read, Grep, Glob, Bash", agent_md)
        self.assertIn("v2.3", agent_md)

        claude_rule_bytes = _read_bytes(
            os.path.join(REPO_ROOT, "adapters", "claude", "CLAUDE.md")
        )
        self.assertLessEqual(len(claude_rule_bytes.decode("utf-8").splitlines()), 30)
        self.assertLessEqual(len(claude_rule_bytes), 3000)
        self.assertIn("v2.3", claude_rule_bytes.decode("utf-8"))

    def test_codex_plugin_marketplace_and_adapter_dispatch(self) -> None:
        plugin_path = os.path.join(REPO_ROOT, ".codex-plugin", "plugin.json")
        market_path = os.path.join(REPO_ROOT, ".agents", "plugins", "marketplace.json")
        self.assertTrue(os.path.isfile(plugin_path), "Missing .codex-plugin/plugin.json")
        self.assertTrue(os.path.isfile(market_path), "Missing .agents/plugins/marketplace.json")

        plugin = _read_json(plugin_path)
        self.assertEqual(plugin.get("name"), "trimarketer-vibecoding")
        self.assertEqual(plugin.get("version"), "2.3.1")

        market = _read_json(market_path)
        self.assertEqual(market.get("name"), "trimarketer-vibecoding")
        self.assertTrue(market.get("plugins"))

        codex_hooks = _read_json(os.path.join(REPO_ROOT, "adapters", "codex", "hooks.json"))
        pre_groups = codex_hooks.get("hooks", {}).get("PreToolUse", [])
        self.assertTrue(pre_groups)

        # Per Codex hooks spec (v2.3.1 AC1): PreToolUse does not support "ask", so risky Bash & secret Read return "deny"; safe calls emit empty stdout.
        for tool_name, tool_input, expected in (
            ("Bash", {"command": "git reset --hard"}, "deny"),
            ("Bash", {"command": "git status"}, None),
            ("apply_patch", {"command": "*** Begin Patch\n*** Add File: .env\n+A=1\n*** End Patch\n"}, "deny"),
            ("Read", {"file_path": ".env"}, "deny"),
            ("Write", {"file_path": ".env"}, "deny"),
            ("Edit", {"file_path": ".env"}, "deny"),
        ):
            cmds = [
                h["command"]
                for g in pre_groups
                if re.search(g.get("matcher", ""), tool_name)
                for h in g.get("hooks", [])
            ]
            self.assertTrue(cmds, f"No Codex hook matcher matched {tool_name}")
            payload = json.dumps(
                {"hook_event_name": "PreToolUse", "tool_name": tool_name, "tool_input": tool_input}
            )
            proc = subprocess.run(
                cmds[0], shell=True, cwd=REPO_ROOT, input=payload, text=True, capture_output=True
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            if expected is None:
                self.assertEqual(proc.stdout.strip(), "")
            else:
                out = json.loads(proc.stdout)
                self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], expected)

        toml_text = _read_text(
            os.path.join(REPO_ROOT, "adapters", "codex", "agents", "trimarketer-verifier.toml")
        )
        self.assertIn('name = "trimarketer-verifier"', toml_text)
        self.assertIn('sandbox_mode = "read-only"', toml_text)
        self.assertIn("v2.3", toml_text)
        if sys.version_info >= (3, 11):
            import tomllib

            parsed = tomllib.loads(toml_text)
            self.assertEqual(parsed["name"], "trimarketer-verifier")
            self.assertEqual(parsed["sandbox_mode"], "read-only")
            self.assertTrue(parsed.get("developer_instructions"))

        codex_rule_bytes = _read_bytes(
            os.path.join(REPO_ROOT, "adapters", "codex", "AGENTS.md")
        )
        self.assertLessEqual(len(codex_rule_bytes.decode("utf-8").splitlines()), 30)
        self.assertLessEqual(len(codex_rule_bytes), 3000)
        self.assertIn("v2.3", codex_rule_bytes.decode("utf-8"))


class TestMultiPlatformInstaller(unittest.TestCase):
    def _run_installer(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, INSTALL_SCRIPT, *args],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_claude_global_and_project_install_idempotent_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            fake_proj = os.path.join(tmp, "project")
            os.makedirs(os.path.join(fake_home, ".claude"), exist_ok=True)
            os.makedirs(os.path.join(fake_proj, ".claude"), exist_ok=True)

            user_claude_md = "# My Personal Claude Rules\n- Always prefer TypeScript.\n"
            user_settings = {
                "permissions": {"allow": ["Bash(npm test:*)"]},
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash",
                            "hooks": [{"type": "command", "command": "echo custom-user-hook"}],
                        }
                    ]
                },
            }
            with open(os.path.join(fake_home, ".claude", "CLAUDE.md"), "w", encoding="utf-8") as f:
                f.write(user_claude_md)
            with open(os.path.join(fake_home, ".claude", "settings.json"), "w", encoding="utf-8") as f:
                json.dump(user_settings, f)

            r1 = self._run_installer("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertEqual(r1.returncode, 0, msg=r1.stderr or r1.stdout)
            self.assertTrue(os.path.isfile(os.path.join(fake_home, ".claude", "skills", "trimarketer-build", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(fake_home, ".claude", "agents", "trimarketer-verifier.md")))
            hook_dst = os.path.join(fake_home, ".claude", "hooks", "trimarketer-protect-secrets.py")
            self.assertTrue(os.path.isfile(hook_dst))
            self.assertTrue(os.access(hook_dst, os.X_OK))

            md_after_1 = _read_text(os.path.join(fake_home, ".claude", "CLAUDE.md"))
            self.assertIn("My Personal Claude Rules", md_after_1)
            self.assertIn("<!-- trimarketer-vibecoding:start -->", md_after_1)

            settings_after_1 = _read_json(os.path.join(fake_home, ".claude", "settings.json"))
            self.assertEqual(settings_after_1["permissions"], user_settings["permissions"])
            self.assertEqual(len(settings_after_1["hooks"]["PreToolUse"]), 2)

            r2 = self._run_installer("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertEqual(r2.returncode, 0, msg=r2.stderr)
            self.assertEqual(_read_text(os.path.join(fake_home, ".claude", "CLAUDE.md")), md_after_1)
            self.assertEqual(_read_json(os.path.join(fake_home, ".claude", "settings.json")), settings_after_1)

            ru = self._run_installer("--target", "claude", "--scope", "global", "--home", fake_home, "--uninstall")
            self.assertEqual(ru.returncode, 0, msg=ru.stderr)
            self.assertFalse(os.path.exists(hook_dst))
            self.assertFalse(os.path.exists(os.path.join(fake_home, ".claude", "skills", "trimarketer-build")))
            md_after_u = _read_text(os.path.join(fake_home, ".claude", "CLAUDE.md"))
            self.assertIn("My Personal Claude Rules", md_after_u)
            self.assertNotIn("trimarketer-vibecoding:start", md_after_u)
            settings_after_u = _read_json(os.path.join(fake_home, ".claude", "settings.json"))
            self.assertEqual(len(settings_after_u["hooks"]["PreToolUse"]), 1)
            self.assertIn("custom-user-hook", settings_after_u["hooks"]["PreToolUse"][0]["hooks"][0]["command"])

            rp = self._run_installer("--target", "claude", "--scope", "project", "--project-dir", fake_proj)
            self.assertEqual(rp.returncode, 0, msg=rp.stderr)
            self.assertTrue(os.path.isfile(os.path.join(fake_proj, "CLAUDE.md")))
            proj_settings = _read_json(os.path.join(fake_proj, ".claude", "settings.json"))
            cmd_str = proj_settings["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            self.assertIn("$CLAUDE_PROJECT_DIR/.claude/hooks/trimarketer-protect-secrets.py", cmd_str)

            rpu = self._run_installer("--target", "claude", "--scope", "project", "--project-dir", fake_proj, "--uninstall")
            self.assertEqual(rpu.returncode, 0, msg=rpu.stderr)
            self.assertFalse(os.path.exists(os.path.join(fake_proj, "CLAUDE.md")))

    def test_codex_global_and_project_install_idempotent_and_uninstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            fake_proj = os.path.join(tmp, "project")
            os.makedirs(os.path.join(fake_home, ".codex"), exist_ok=True)
            os.makedirs(fake_proj, exist_ok=True)

            user_agents_md = "# User Global Codex Notes\n- Keep diffs tiny.\n"
            user_hooks = {
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Bash",
                            "hooks": [{"type": "command", "command": "echo existing-codex-hook"}],
                        }
                    ]
                }
            }
            with open(os.path.join(fake_home, ".codex", "AGENTS.md"), "w", encoding="utf-8") as f:
                f.write(user_agents_md)
            with open(os.path.join(fake_home, ".codex", "hooks.json"), "w", encoding="utf-8") as f:
                json.dump(user_hooks, f)

            r1 = self._run_installer("--target", "codex", "--scope", "global", "--home", fake_home)
            self.assertEqual(r1.returncode, 0, msg=r1.stderr or r1.stdout)
            self.assertTrue(os.path.isfile(os.path.join(fake_home, ".agents", "skills", "trimarketer-build", "SKILL.md")))
            self.assertTrue(os.path.isfile(os.path.join(fake_home, ".codex", "agents", "trimarketer-verifier.toml")))
            hook_dst = os.path.join(fake_home, ".codex", "hooks", "trimarketer-protect-secrets.py")
            self.assertTrue(os.path.isfile(hook_dst))
            self.assertTrue(os.access(hook_dst, os.X_OK))

            md_1 = _read_text(os.path.join(fake_home, ".codex", "AGENTS.md"))
            self.assertIn("User Global Codex Notes", md_1)
            self.assertIn("<!-- trimarketer-vibecoding:start -->", md_1)

            hooks_1 = _read_json(os.path.join(fake_home, ".codex", "hooks.json"))
            self.assertEqual(len(hooks_1["hooks"]["PreToolUse"]), 2)

            r2 = self._run_installer("--target", "codex", "--scope", "global", "--home", fake_home)
            self.assertEqual(r2.returncode, 0, msg=r2.stderr)
            self.assertEqual(_read_text(os.path.join(fake_home, ".codex", "AGENTS.md")), md_1)
            self.assertEqual(_read_json(os.path.join(fake_home, ".codex", "hooks.json")), hooks_1)

            ru = self._run_installer("--target", "codex", "--scope", "global", "--home", fake_home, "--uninstall")
            self.assertEqual(ru.returncode, 0, msg=ru.stderr)
            self.assertFalse(os.path.exists(hook_dst))
            self.assertFalse(os.path.exists(os.path.join(fake_home, ".codex", "agents", "trimarketer-verifier.toml")))
            self.assertFalse(os.path.exists(os.path.join(fake_home, ".agents", "skills", "trimarketer-build")))
            md_u = _read_text(os.path.join(fake_home, ".codex", "AGENTS.md"))
            self.assertIn("User Global Codex Notes", md_u)
            self.assertNotIn("trimarketer-vibecoding:start", md_u)
            hooks_u = _read_json(os.path.join(fake_home, ".codex", "hooks.json"))
            self.assertEqual(len(hooks_u["hooks"]["PreToolUse"]), 1)

            rp = self._run_installer("--target", "codex", "--scope", "project", "--project-dir", fake_proj)
            self.assertEqual(rp.returncode, 0, msg=rp.stderr)
            self.assertTrue(os.path.isfile(os.path.join(fake_proj, "AGENTS.md")))
            self.assertTrue(os.path.isfile(os.path.join(fake_proj, ".codex", "hooks.json")))
            self.assertTrue(os.path.isfile(os.path.join(fake_proj, ".agents", "skills", "trimarketer-build", "SKILL.md")))

            rpu = self._run_installer("--target", "codex", "--scope", "project", "--project-dir", fake_proj, "--uninstall")
            self.assertEqual(rpu.returncode, 0, msg=rpu.stderr)
            self.assertFalse(os.path.exists(os.path.join(fake_proj, "AGENTS.md")))

    def test_dry_run_makes_zero_filesystem_changes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            os.makedirs(fake_home)
            res = self._run_installer("--target", "all", "--scope", "global", "--home", fake_home, "--dry-run")
            self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)
            self.assertEqual(os.listdir(fake_home), [])

    def test_malformed_existing_json_fails_closed_without_truncating(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            claude_dir = os.path.join(fake_home, ".claude")
            os.makedirs(claude_dir)
            bad_settings = os.path.join(claude_dir, "settings.json")
            raw_bad = "{invalid json here"
            with open(bad_settings, "w", encoding="utf-8") as f:
                f.write(raw_bad)

            res = self._run_installer("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("json", (res.stderr + res.stdout).lower())
            self.assertEqual(_read_text(bad_settings), raw_bad)


class TestLiveCodexCliIsolated(unittest.TestCase):
    @unittest.skipUnless(shutil.which("codex"), "codex CLI not installed in this environment")
    def test_codex_cli_marketplace_and_plugin_add_in_isolated_codex_home(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            env = os.environ.copy()
            env["CODEX_HOME"] = tmp

            r_add_mkt = subprocess.run(
                ["codex", "plugin", "marketplace", "add", REPO_ROOT],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(r_add_mkt.returncode, 0, msg=r_add_mkt.stderr or r_add_mkt.stdout)

            r_add_plg = subprocess.run(
                ["codex", "plugin", "add", "trimarketer-vibecoding@trimarketer-vibecoding", "--json"],
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(r_add_plg.returncode, 0, msg=r_add_plg.stderr or r_add_plg.stdout)
            info = json.loads(r_add_plg.stdout)
            self.assertEqual(info.get("pluginId"), "trimarketer-vibecoding@trimarketer-vibecoding")
            self.assertEqual(info.get("version"), "2.3.1")


if __name__ == "__main__":
    unittest.main()
