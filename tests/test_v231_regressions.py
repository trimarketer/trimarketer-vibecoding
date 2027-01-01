#!/usr/bin/env python3
"""Locked regression tests for v2.3.1 (AC1-AC6 compatibility, permission isolation, and transactional installer safety)."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
import base64
from unittest import mock

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK_SCRIPT = os.path.join(REPO_ROOT, "hooks", "protect-secrets.py")
INSTALL_SCRIPT = os.path.join(REPO_ROOT, "scripts", "install.py")
VERIFY_SCRIPT = os.path.join(REPO_ROOT, "scripts", "verify.sh")


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


def _read_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _run_hook_raw(payload: object, platform: str | None = None) -> subprocess.CompletedProcess[str]:
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    cmd = [sys.executable, HOOK_SCRIPT]
    if platform is not None:
        cmd.extend(["--platform", platform])
    return subprocess.run(
        cmd,
        input=raw,
        text=True,
        capture_output=True,
        check=False,
    )


def _snapshot_tree(root: str) -> dict[str, tuple[str, object]]:
    """Capture exact tree state (files + bytes, symlinks + target, empty dirs) for byte-for-byte rollback checks."""
    snap: dict[str, tuple[str, object]] = {}
    if not os.path.exists(root):
        return snap
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames.sort()
        filenames.sort()
        rel_dir = os.path.relpath(dirpath, root)
        if rel_dir != ".":
            if os.path.islink(dirpath):
                snap[rel_dir] = ("symlink", os.readlink(dirpath))
            else:
                snap[rel_dir] = ("dir", None)
        for d in list(dirnames):
            full_d = os.path.join(dirpath, d)
            if os.path.islink(full_d):
                snap[os.path.relpath(full_d, root)] = ("symlink", os.readlink(full_d))
                dirnames.remove(d)
        for fn in filenames:
            full_f = os.path.join(dirpath, fn)
            rel_f = os.path.relpath(full_f, root)
            if os.path.islink(full_f):
                snap[rel_f] = ("symlink", os.readlink(full_f))
            else:
                with open(full_f, "rb") as f:
                    snap[rel_f] = ("file", f.read())
    return snap


class TestAC1PlatformPermissionSeparation(unittest.TestCase):
    def test_same_risky_bash_diverges_across_antigravity_claude_and_codex(self) -> None:
        agy_proc = _run_hook_raw(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "git push -f origin main"}}},
            platform="antigravity",
        )
        self.assertEqual(agy_proc.returncode, 0, msg=agy_proc.stderr)
        self.assertEqual(json.loads(agy_proc.stdout)["decision"], "force_ask")

        shared_bash_event = {
            "session_id": "s1",
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "git push -f origin main"},
        }
        claude_proc = _run_hook_raw(shared_bash_event, platform="claude")
        self.assertEqual(claude_proc.returncode, 0, msg=claude_proc.stderr)
        claude_out = json.loads(claude_proc.stdout)["hookSpecificOutput"]
        self.assertEqual(claude_out["permissionDecision"], "ask")

        codex_proc = _run_hook_raw(shared_bash_event, platform="codex")
        self.assertEqual(codex_proc.returncode, 0, msg=codex_proc.stderr)
        codex_out = json.loads(codex_proc.stdout)["hookSpecificOutput"]
        self.assertEqual(codex_out["permissionDecision"], "deny")
        self.assertIn("manual", codex_out["permissionDecisionReason"].lower())

    def test_safe_operations_return_neutral_empty_stdout_on_claude_and_codex(self) -> None:
        safe_events = [
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "npm run build"}},
            {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": ".env.example"}},
            {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {"file_path": ".env.sample"}},
            {"hook_event_name": "PreToolUse", "tool_name": "Edit", "tool_input": {"file_path": "src/index.ts"}},
            {"hook_event_name": "PreToolUse", "tool_name": "WebSearch", "tool_input": {"query": ".env"}},
            "{malformed json",
            "",
        ]
        for platform in ("claude", "codex"):
            for ev in safe_events:
                with self.subTest(platform=platform, ev=str(ev)[:40]):
                    proc = _run_hook_raw(ev, platform=platform)
                    self.assertEqual(proc.returncode, 0, msg=proc.stderr)
                    self.assertEqual(
                        proc.stdout.strip(),
                        "",
                        f"{platform} must emit empty stdout for neutral passthrough, got {proc.stdout!r}",
                    )

        # Antigravity keeps explicit {"decision": "allow"}
        agy_safe = _run_hook_raw(
            {"toolCall": {"name": "run_command", "args": {"CommandLine": "npm run build"}}},
            platform="antigravity",
        )
        self.assertEqual(json.loads(agy_safe.stdout), {"decision": "allow"})

    def test_codex_denies_secret_reads_writes_and_apply_patch_command_source_and_dest(self) -> None:
        read_proc = _run_hook_raw(
            {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": ".env"}},
            platform="codex",
        )
        self.assertEqual(
            json.loads(read_proc.stdout)["hookSpecificOutput"]["permissionDecision"], "deny"
        )

        # Codex apply_patch real wire format uses tool_input.command; check Add, Update, Delete, Move to & Move from secret
        patches = [
            "*** Begin Patch\n*** Add File: .env\n+K=1\n*** End Patch\n",
            "*** Begin Patch\n*** Update File: config/.env.production\n@@\n-A=1\n+A=2\n*** End Patch\n",
            "*** Begin Patch\n*** Delete File: keys/id_rsa\n*** End Patch\n",
            "*** Begin Patch\n*** Update File: notes.txt\n*** Move to: .env.local\n@@\n*** End Patch\n",
            "*** Begin Patch\n*** Update File: .env\n*** Move to: notes_dump.txt\n@@\n*** End Patch\n",
        ]
        for patch_body in patches:
            with self.subTest(patch=patch_body.splitlines()[1]):
                proc = _run_hook_raw(
                    {
                        "hook_event_name": "PreToolUse",
                        "tool_name": "apply_patch",
                        "tool_input": {"command": patch_body},
                    },
                    platform="codex",
                )
                self.assertEqual(proc.returncode, 0)
                out = json.loads(proc.stdout)["hookSpecificOutput"]
                self.assertEqual(out["permissionDecision"], "deny")

        safe_patch_proc = _run_hook_raw(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "apply_patch",
                "tool_input": {
                    "command": "*** Begin Patch\n*** Update File: .env.example\n*** Move to: .env.template\n*** End Patch\n"
                },
            },
            platform="codex",
        )
        self.assertEqual(safe_patch_proc.stdout.strip(), "")

    def test_legacy_omitted_platform_flag_fails_safe_without_guessing_from_bash(self) -> None:
        safe_proc = _run_hook_raw(
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "npm test"}},
            platform=None,
        )
        self.assertEqual(safe_proc.returncode, 0)
        self.assertEqual(safe_proc.stdout.strip(), "")

        risky_proc = _run_hook_raw(
            {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git reset --hard"}},
            platform=None,
        )
        self.assertEqual(risky_proc.returncode, 0)
        out = json.loads(risky_proc.stdout)["hookSpecificOutput"]
        self.assertEqual(out["permissionDecision"], "deny")


class TestAC2ClaudeNativePluginAndSpacedPaths(unittest.TestCase):
    def test_claude_plugin_manifest_agents_ends_with_md_and_spaced_plugin_root_works(self) -> None:
        cplugin = _read_json(os.path.join(REPO_ROOT, ".claude-plugin", "plugin.json"))
        agents_val = cplugin.get("agents")
        self.assertIsInstance(agents_val, str)
        self.assertTrue(
            agents_val.endswith(".md"),
            f"Claude Code 2.1.x requires agents path ending in .md, got: {agents_val!r}",
        )
        self.assertTrue(os.path.isfile(os.path.normpath(os.path.join(REPO_ROOT, agents_val))))

        with tempfile.TemporaryDirectory() as tmp:
            spaced_root = os.path.join(tmp, "Claude Plugin Dir With Spaces")
            shutil.copytree(
                REPO_ROOT,
                spaced_root,
                ignore=shutil.ignore_patterns(".git", "__pycache__"),
            )
            chooks = _read_json(os.path.join(spaced_root, "adapters", "claude", "hooks.json"))
            cmd = chooks["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
            self.assertIn("--platform claude", cmd)

            env = os.environ.copy()
            env["CLAUDE_PLUGIN_ROOT"] = spaced_root

            p_ask = subprocess.run(
                cmd,
                shell=True,
                cwd=tmp,
                env=env,
                input=json.dumps(
                    {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "git clean -fd"}}
                ),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(p_ask.returncode, 0, msg=p_ask.stderr)
            self.assertEqual(json.loads(p_ask.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")

            p_safe = subprocess.run(
                cmd,
                shell=True,
                cwd=tmp,
                env=env,
                input=json.dumps(
                    {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "npm run build"}}
                ),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(p_safe.returncode, 0, msg=p_safe.stderr)
            self.assertEqual(p_safe.stdout.strip(), "")


class TestAC3CodexHookPathSpacesSubdirsAndLiveCli(unittest.TestCase):
    def test_codex_global_and_project_hooks_execute_from_nested_spaced_subdirs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            spaced_home = os.path.join(tmp, "My Home Dir")
            spaced_proj = os.path.join(tmp, "My Project Dir")
            nested_cwd = os.path.join(spaced_proj, "packages", "sub app")
            os.makedirs(nested_cwd, exist_ok=True)
            os.makedirs(spaced_home, exist_ok=True)

            for scope, flag, target_dir, hooks_rel in (
                ("global", "--home", spaced_home, os.path.join(".codex", "hooks.json")),
                ("project", "--project-dir", spaced_proj, os.path.join(".codex", "hooks.json")),
            ):
                r = subprocess.run(
                    [sys.executable, INSTALL_SCRIPT, "--target", "codex", "--scope", scope, flag, target_dir],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(r.returncode, 0, msg=r.stderr or r.stdout)
                hooks_cfg = _read_json(os.path.join(target_dir, hooks_rel))
                cmd = hooks_cfg["hooks"]["PreToolUse"][0]["hooks"][0]["command"]
                self.assertIn("--platform codex", cmd)
                self.assertNotIn("./.codex/", cmd)

                # Execute the exact generated command from a nested subdirectory!
                proc_deny = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=nested_cwd,
                    input=json.dumps(
                        {
                            "hook_event_name": "PreToolUse",
                            "tool_name": "apply_patch",
                            "tool_input": {"command": "*** Begin Patch\n*** Add File: .env\n+A=1\n*** End Patch\n"},
                        }
                    ),
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc_deny.returncode, 0, msg=proc_deny.stderr)
                self.assertEqual(
                    json.loads(proc_deny.stdout)["hookSpecificOutput"]["permissionDecision"],
                    "deny",
                )

                proc_safe = subprocess.run(
                    cmd,
                    shell=True,
                    cwd=nested_cwd,
                    input=json.dumps(
                        {
                            "hook_event_name": "PreToolUse",
                            "tool_name": "Bash",
                            "tool_input": {"command": "pytest"},
                        }
                    ),
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc_safe.returncode, 0, msg=proc_safe.stderr)
                self.assertEqual(proc_safe.stdout.strip(), "")

    @unittest.skipUnless(shutil.which("codex"), "codex CLI not installed")
    def test_live_codex_cli_loads_skills_agents_md_and_verifier(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            fake_proj = os.path.join(tmp, "proj")
            os.makedirs(os.path.join(fake_home, ".codex"), exist_ok=True)
            os.makedirs(fake_proj, exist_ok=True)
            subprocess.run(["git", "-C", fake_proj, "init", "-q"], check=True)

            r = subprocess.run(
                [sys.executable, INSTALL_SCRIPT, "--target", "codex", "--scope", "project", "--project-dir", fake_proj],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(r.returncode, 0, msg=r.stderr)

            env = os.environ.copy()
            env["HOME"] = fake_home
            env["CODEX_HOME"] = os.path.join(fake_home, ".codex")
            p = subprocess.run(
                ["codex", "debug", "prompt-input", "--enable", "multi_agent_v2"],
                cwd=fake_proj,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(p.returncode, 0, msg=p.stderr or p.stdout)
            combined = p.stdout
            for expected in (
                "trimarketer.vibecoding",
                "trimarketer-build",
                "trimarketer-verify-setup",
                "trimarketer-harden",
                "trimarketer-verifier",
            ):
                self.assertIn(expected, combined)


class TestAC4UserDataAndHookPreservation(unittest.TestCase):
    def _run_inst(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, INSTALL_SCRIPT, *args],
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )

    def test_preserves_custom_files_across_install_reinstall_twice_uninstall_twice_reinstall(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            os.makedirs(fake_home)

            # Fresh install
            self.assertEqual(
                self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home).returncode,
                0,
            )
            custom_file = os.path.join(
                fake_home, ".claude", "skills", "trimarketer-build", "custom.md"
            )
            with open(custom_file, "w", encoding="utf-8") as f:
                f.write("# User custom skill note\n")

            # Re-install twice
            for _ in range(2):
                res = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertTrue(os.path.isfile(custom_file), "Re-install deleted user custom.md!")
                self.assertEqual(_read_text(custom_file), "# User custom skill note\n")

            # Uninstall twice
            for _ in range(2):
                res = self._run_inst(
                    "--target", "claude", "--scope", "global", "--home", fake_home, "--uninstall"
                )
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertTrue(os.path.isfile(custom_file), "Uninstall deleted user custom.md!")
                self.assertFalse(
                    os.path.exists(
                        os.path.join(fake_home, ".claude", "skills", "trimarketer-build", "SKILL.md")
                    )
                )

            # Re-install after uninstall
            res_re = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertEqual(res_re.returncode, 0, msg=res_re.stderr)
            self.assertTrue(os.path.isfile(custom_file))
            self.assertTrue(
                os.path.isfile(
                    os.path.join(fake_home, ".claude", "skills", "trimarketer-build", "SKILL.md")
                )
            )

    def test_upgrades_unmodified_v230_without_manifest(self) -> None:
        # Exact compressed bytes of v2.3.0 (0e144ef) hooks/protect-secrets.py so shallow CI clones
        # (`actions/checkout@v4` depth=1), tarballs, and sibling repos test real SHA-256 upgrade!
        v230_hook_bytes = zlib.decompress(
            base64.b64decode(
                "eNrtG2tz28bxO3/FFelYoE1QljKZaRhLHkaiHU1lSSMpcVpJgWHgSCICARQH6BFJM/0R/YX9Jd3d"
                "O7wPFK3EmUlba4zHYW9v37v34Bd/Ws9Esv7RD9d5eMXi23QehV/2DMPopYm/cJJLnvJkeOV/5G7k"
                "+eGMXW0Ov2T//ue/2Etrf/+dlUaXPGQeQi380Bep77KjhJ9GUfC94Ew4U57eslnmJN6wd5LFcZSk"
                "go3D1J8lzpUP38wPKQDvOEHwgVnb7MOdx11f+FE4YAl3RBQ+fOgzJ/TYTuBkHmc7EVzW2WHMw/Ee"
                "vd30JA47dBb8A3z7MI+iS5tf8TBVbYQYW09iwD713cMsjbN0xO5iJFzgeLvFuMPh8AFGHfUststD"
                "nwvm+Ql3Uzb1A86uEz/lYp17firWYyd15wBgUquNAAOGn9Tje2wesAm0DNi7LEh9euwxSTlz4ji4"
                "tQlLn6URE9xNuBwIkA5BKc8HLE78Kyfl7JLfCqAu5Gniwj2+jf3E7Q/Y9RzpAglG16AiwI39hvzG"
                "WcQBXx8KdU853AEPtADNC2cI/L2JEhdG4jdx4Lt+yjLBE+ZG4dRPFk4K0mDmFEFsR1yCZOHah+FA"
                "5aAbsoc6wdgqOQcqjuGlz0TEEudawQnmJJyFUcoEAIVpcMviLAi4x/wQuF+ATAIcPuU36VPJi9Ae"
                "RZpkbupfcTaDbhFomcAFkCV7WHEm5gM2B8MEXgQH9bgBd0JmTdcti0AGTKTOrGRSSDsUcx4EygpK"
                "lYkheU1vmkQLZtvTLM0SbtvMX6DJQ0dgWpHQU20/g3Hnz5HInxKeP4l5ALadv9wKiTsFrQNJqnkP"
                "HM/5GPBeb7y/f/h+smtPDn6wD8bvJidsi90Bu4wZVXMwBpU20W7KjaQOR/YCTQ+93slk53hyav91"
                "8jd78uPp5OBk7/CAxjKGMV8YA+gCdkr3eGNT3qc3dP/5Usj3vxgPOZ7Jj+Od05Jgw/fsRDgIBk/c"
                "2/zqq42v8zfXK76oJ+kLEil5AyDu7RwenB4f7tuHR5Pj8enhsUT8DUI9e4bX+3u60oUa6HIeQuf3"
                "x3unE/t4srt3PAG66ii2EWxbXqn3K3p+pq7bOPjbvVP77f7ht+N9+4fx/vcT+83++G1FF9ZOLlnL"
                "LZ4sMFILYkzZcB0ll1aacF42YSQTseNWmkQGhm3FCZ/6N2Ur+cfMAsWVbfyGuxaEmblU4vvj8RGw"
                "Zu8cvns3PtiV7LnRYgEGjsxQX2aIzIvwHkbzLMaH1F9wkpLsruUQ+0JgNawMe1hWFoJ30eOObHDn"
                "xCo8nsgGAd6dWuCyYNjGg6KZxq7hAd+np5l8nyWRJErhndNVtkjAFJGBpX032d+39w5OJ8dHYHIT"
                "pU1BHT468v4L3B566Dzjk5O9twdgAwCV8CFIJYZYZSbGT2dj6++O9Yt9oR5eWl/bF8+3hs//bPR7"
                "x5M3J0eTHfvN4fHORNfbPPtpdPF81H99/mL4AjocjU93vrPh+p0O+vw5/YkX5uvR2PPYG2i//z72"
                "MA/Q8y4PeP78LoJAl0b90bl4bg5fvO7DHWnq9Tw+Zb6wZYzCPDM38WJfOUHGRxDgkj4mx4+QPkck"
                "d39K4bkCRM34DzBkScjeOIHg1EgBE2L3VgV8iGqMzb66G+fGGhBSwZx3ipL8EUKMJ659IM1YN/pL"
                "xgNdcRgsEkMcb4iv6BSmwiOHgSQIOWKLgIf0Yhbjy29+yFrBcsmoRb+tLRkODaSdmoBJB+oZSTtF"
                "Sg39p0nGWwS0o193Pxsqipu0wjj5CzSZhK7gDoFK1PUA3Y29xq80GJuqOv8XbquQYLoLrzSWAMq8"
                "M3i5kEjDCHJxANCeNGKRfQQDPj8/T15DSAXXYnABBEo9EIlQPZTchnQ1SwxQ60TCv9lC6uA5C900"
                "o6xpu5CpxZbxzbP7V9uAtoJsCOVPKiMj4DXYeXqeGNrPNgkOgArm0+S2JRlkz6SuchB+4/I4ZT+g"
                "dU+SJEpaPYDpqR96UIAB48+e3Z/D3/329v023F5t30NmgP/3Z4r2i/uzn85F/vIChFPyn7uspBTc"
                "draAKkmYpBAxKtI9ib9URqERpZK836j5GXg/u5C+myUJgIxKbZbfoPqBaHKJxqQGLjgGM1NfWlm2"
                "BFKA+RC19ip5Q6h+OVqXBOy3ANWHkjLSBxhqHacCy9EBgYVPtGhYOrbSZw6TKwMcK3Hc1E64nAeg"
                "PYLjz6DqMxVsRY6kljSDwqoU/IA1VaT6a+Wv4pn2m+/dwMtLZd/hLJ3DKzzkhEhG5IwAYV8pqFIC"
                "qL+tnMczgLnQaLerDmopGcd4wTY04xTjSU5zgVcGxo4Xba3Tly222TYHmBj4oXJdaQqS4qEvPB9q"
                "KFNW6E2aZNneGPcJXG4+lcvNbi6/fJzLPE02zbuCZaNqvgp+kNNUxBTMyLasFnmn5Tai++e2t1rF"
                "NVzgRJg4bKigymanoLrqg7rEphKO1F+vgutjUjljTwNnJgCppuQdgnBNxAUTRXjq9x8nuS2npm1e"
                "1GoKy+i3TQ1J6pJohUsCAy6rfOi8oz3AUifUSv4T9ZRw51ITcJGV0UVurnMH6tY5THKJdhMvsjCh"
                "SgQiKk8hG+pqWIXVLAZEey3799l2lTGUSfmxKf4aGNavXaBNWEkeKqDscbYxkqoq8rwfihgyij0r"
                "s70JXiuaXgkP7J4dRCF/xC2xc5dPEl0I8IihSY8tADXpQT/L1frs5nJbKCymVwm121st21Q6RQlI"
                "UCgzoahs0QnN2FBpJ2NHs1ID5B2hVsQ1IKMcI4ppgcaGKEvFbDkHwH9YmeJ3aNRm5kblpAhppRK0"
                "ofpAqBUS+RZOa422PzbpKsrXR31y2XiPBxrobWr9X7GIVk8rZXJCLtfVEJ8FGUjUWv2p5YdukHlc"
                "GH0tTim5hk81UW51d27GC0AG4081Hfr6iKcszNhtLB6Wy4W0zu2mkIqNGoZ2RdqwF23qRluBXIz+"
                "j8KsgGOYaNlNc31B5UqFQcPTCvzkw2v4avlb3XNoybRiqisY/lITL1OCtgcu0xqrsbiGPBJ5TPZb"
                "ewJ7VEL9fuxJJ1pqxZ/AfHMd+ykCcDxv5cD43xX0ulA2VtHaNWpFqlNjnOJCeoor9bhFkDozXt0q"
                "YWt32ir1YQ2lCEpcpqlaQ72MoL0JW+5F5eUEv+GqYlqpsMB1JC6ju0uLqYurqphWyYLLzaVaumjq"
                "FFnB1EXbVZB8ZuvSVrOfL9eWWVUul1ty/mbJRYcouTU001uduD5DDd/Z47Esp8WIK6FAeqWvrMkl"
                "e43l6kpetDYuGqwWDndCu3Jrd2C84ERSco39SZ3TNbE/rD0SI9E50KpSzp8SIP8fHSvKAhmu0UZq"
                "HiZXCZAr6kfwagLzQzsO5AJxXTX/M4qr1Rt+aJE4DH3VnX+Garu7JvGNrqhTyvqTmCv6aYLAI/a0"
                "pwhma6D2NTxG4E9vV/D+xy2qnWvzVNvcGhlAlRXDjBVPMmB+02ZXuZwOn7VbLP1i9T1xrvP8jcan"
                "3w7ot1a18ciMzBb5+jQOtWz5ujJQfWYiAXDwJsrRY75PYI+7f4WcTwkCEjtprWQfVzZj8qeOVc7a"
                "+h+dP1FdRvrliXKJ+Ua7pJh3P3tZWdpVCw/Ft4181aERm6C+M5ppDE86IfldC0L9ptRll04py8+P"
                "MFcWe5o9cnRDMmkoNDbr46CBQFIf5MGRh9kCT9jwrmqkVt3QeQ0rcD+1nAlhokM6brpgdaXnQvnh"
                "liQdWvQrBmgGhE8/VkWSEuwRScqSu63GjoJc1uI1o6xi0NY4VYCu4JS7Oh0oI3cUpnzG/eLOLVwC"
                "7NwKDPyQbKREJHegsV2YFWXRigT0rZ1sUOsUCFzjl5rrjBIZeRVJ34d0yMPc6Nf25wiu2JxbgKc4"
                "5YFCMz8/qKKykmglFAOFeCNBlKE5wuOAnu+SBPDoF4nhzsjRGfBVPT70OnwQcJwZstG4oN3wwgnj"
                "BPKCiUe+hl62iIUJsP1+jQmXDjiCVXv85qlcLBwVBw1HXBpIY46IIk9xWM6gRaviI/Wdi0gngYI7"
                "Aw9QTvBU5QGEQJCHUZ70VCeNCKx9pBJgJWESqlN+QMGZpvvxahK9M9onPGFkQPpQkTRuhzjqqGbp"
                "IfPm5voA0xoeZxzRxkJlUzcXjtKDciF0lPwUjHKWeX3fvOMYTiPYYYahQ6u6rJP30R6y6WvyMjHQ"
                "lSL0a7sVGxloAabGmf5s8AWd+GyXXQVLMDEz9GPyG5iIcQEdQ5yPXXG5a0XnK+uHQtkkPwtaOwaa"
                "8H9kUE14Qw3R/d5KzIOnh7ea7kv4/TaI3Etwt66Cs8L5UMO6gWeB6ydoIZ9lThDcYigRvsdZOoeC"
                "eEa1HVhYJg+AVQ90YjZMQe5NzmsR0zTodDAkXooZyhkWjh+ajQBSPxHjXGM9cyvA0IDjIZqT2Sql"
                "ACo3yLqttWOzIkOnkXKFybkNIgdjGPk2PlOd2hoXYgOw7oQuOgb1GVD4+tVUqBM/E7r51QC1Ai6F"
                "h96/YLu+E+DJ8Y1R16H3vpoYRIHtwjsdpiNmaHvZyOHKQ3QVtoteLcaL8/CyHi0hJVb8Iid3RpV0"
                "mAyoGrYBj61Gq9At4OtU5c2KKJlp7h569X3EnD6qCYtz41galkfp6Shqfpi+Od8soq3ksOVdSIKk"
                "/gjPvbbLQOC+hDmlecUbGmc55PijiIIs5atgjTthDKPXHaOaP4GgWZwmcZ3lMijT1ZZZUT1t1OSS"
                "bSSI7sIpH1XrH3ol0khZmFfkjdmN3KdFJZWS2ZGQ+1AWSkMsP+VIWvZZmylp5uErz5HavP/mqfBO"
                "/XjlV+crneyfHIY2R0t+RsMe+xlNEYKMAs6QtY6M2KiuRp/q9+7o1Ip4dneA8kMo63RRUn6pQJeN"
                "KlbJ53awovbVohUaOlY5xqfFopIUSW/hw/rg0ARfHfLo9w84uMinCy3a6cwTYgslCPodFaYDLJnw"
                "XvyWSpcWurem1MQBXPb2j6orEI7iQHPmoDqDVlD13vSztTzBV4ihdkMzhyg8hSDkQVbdoTRcEkr5"
                "gpaDEHLUtexSQYkdtDVbjeJYaQqhWyphatyq8HV5o0EEj7sHbAmSx0/zFrqWjkJ7C5/TU2jjvvxB"
                "YTtGuXNcHl3V8JvxdLnRuytafZHdP1uQaiHuXhXD9bCGgpYQ8Ntr61tHzDuLpU7J6cTaqqc+Y+FU"
                "k8AfsXKqMbC0dFpSafV6ICibdGnbpE3bxhm1bRv5WhxOr3v/AbzCmZM="
            )
        )
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            claude_dir = os.path.join(fake_home, ".claude")
            hook_dst = os.path.join(claude_dir, "hooks", "trimarketer-protect-secrets.py")
            os.makedirs(os.path.dirname(hook_dst), exist_ok=True)
            with open(hook_dst, "wb") as f:
                f.write(v230_hook_bytes)

            for src_rel, dst_rel in (
                ("adapters/claude/agents/trimarketer-verifier.md", "agents/trimarketer-verifier.md"),
                ("skills/trimarketer-build/SKILL.md", "skills/trimarketer-build/SKILL.md"),
                ("skills/trimarketer-harden/SKILL.md", "skills/trimarketer-harden/SKILL.md"),
                ("skills/trimarketer-verify-setup/SKILL.md", "skills/trimarketer-verify-setup/SKILL.md"),
            ):
                with open(os.path.join(REPO_ROOT, src_rel), "rb") as sf:
                    raw_bytes = sf.read()
                dst = os.path.join(claude_dir, dst_rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                with open(dst, "wb") as f:
                    f.write(raw_bytes)

            self.assertFalse(
                os.path.exists(os.path.join(claude_dir, ".trimarketer-vibecoding-manifest.json"))
            )
            res = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertEqual(res.returncode, 0, msg=res.stderr or res.stdout)
            self.assertTrue(
                os.path.isfile(os.path.join(claude_dir, ".trimarketer-vibecoding-manifest.json"))
            )
            self.assertIn("--platform", _read_text(hook_dst))

    def test_aborts_on_user_modified_or_unowned_conflicts(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            # 1. Unowned pre-existing file at managed target path must block fresh install
            conflict_agent = os.path.join(fake_home, ".claude", "agents", "trimarketer-verifier.md")
            os.makedirs(os.path.dirname(conflict_agent), exist_ok=True)
            with open(conflict_agent, "w", encoding="utf-8") as f:
                f.write("# User's own custom verifier agent\n")

            r_conflict = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertNotEqual(r_conflict.returncode, 0)
            self.assertEqual(_read_text(conflict_agent), "# User's own custom verifier agent\n")

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            # 2. Local user edit to an installed managed file must block re-install overwrite
            self.assertEqual(
                self._run_inst("--target", "codex", "--scope", "global", "--home", fake_home).returncode,
                0,
            )
            managed_skill = os.path.join(
                fake_home, ".agents", "skills", "trimarketer-build", "SKILL.md"
            )
            with open(managed_skill, "a", encoding="utf-8") as f:
                f.write("\n# My local tweak\n")

            r_edited = self._run_inst("--target", "codex", "--scope", "global", "--home", fake_home)
            self.assertNotEqual(r_edited.returncode, 0)
            self.assertIn("My local tweak", _read_text(managed_skill))

        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            # 3. Unowned real directory at Antigravity plugin target must NOT be rmtree'd
            unowned_plugin_dir = os.path.join(
                fake_home, ".gemini", "config", "plugins", "trimarketer-vibecoding"
            )
            os.makedirs(unowned_plugin_dir, exist_ok=True)
            keep_file = os.path.join(unowned_plugin_dir, "local-work.txt")
            with open(keep_file, "w", encoding="utf-8") as f:
                f.write("do not delete")

            r_agy = self._run_inst("--target", "antigravity", "--scope", "global", "--home", fake_home)
            self.assertNotEqual(r_agy.returncode, 0)
            self.assertTrue(os.path.isfile(keep_file))

    def test_preserves_sibling_handlers_custom_attributes_and_order_in_mixed_hook_group(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            claude_dir = os.path.join(fake_home, ".claude")
            os.makedirs(claude_dir)
            hook_path = os.path.join(claude_dir, "hooks", "trimarketer-protect-secrets.py")

            initial_settings = {
                "customTopKey": {"theme": "dark"},
                "hooks": {
                    "PreToolUse": [
                        {
                            "matcher": "Write",
                            "groupMeta": "g0",
                            "hooks": [
                                {
                                    "type": "command",
                                    # Substring trap: mentions filename as string arg to echo!
                                    "command": "echo checking trimarketer-protect-secrets.py log",
                                }
                            ],
                        },
                        {
                            "matcher": "Read|Write|Edit|MultiEdit|Bash",
                            "groupMeta": "mixed_group",
                            "hooks": [
                                {"type": "command", "command": "echo before-user-hook", "tag": "u1"},
                                {"type": "command", "command": f"python3 {hook_path}", "timeout": 10},
                                {"type": "command", "command": "echo after-user-hook", "tag": "u2"},
                            ],
                        },
                    ]
                },
            }
            settings_file = os.path.join(claude_dir, "settings.json")
            with open(settings_file, "w", encoding="utf-8") as f:
                json.dump(initial_settings, f)

            r_inst = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
            self.assertEqual(r_inst.returncode, 0, msg=r_inst.stderr)

            after_inst = _read_json(settings_file)
            self.assertEqual(after_inst["customTopKey"], {"theme": "dark"})
            groups = after_inst["hooks"]["PreToolUse"]
            # Group 0 (substring trap) untouched!
            self.assertEqual(
                groups[0]["hooks"][0]["command"],
                "echo checking trimarketer-protect-secrets.py log",
            )
            # Group 1 (mixed group) keeps before-user-hook, updated managed hook, after-user-hook in order!
            self.assertEqual(groups[1]["groupMeta"], "mixed_group")
            self.assertEqual(len(groups[1]["hooks"]), 3)
            self.assertEqual(groups[1]["hooks"][0]["command"], "echo before-user-hook")
            self.assertEqual(groups[1]["hooks"][0]["tag"], "u1")
            self.assertIn("--platform claude", groups[1]["hooks"][1]["command"])
            self.assertEqual(groups[1]["hooks"][2]["command"], "echo after-user-hook")
            self.assertEqual(groups[1]["hooks"][2]["tag"], "u2")

            # Uninstall removes ONLY the middle managed handler, keeping Group 1 & sibling handlers!
            r_un = self._run_inst(
                "--target", "claude", "--scope", "global", "--home", fake_home, "--uninstall"
            )
            self.assertEqual(r_un.returncode, 0, msg=r_un.stderr)
            after_un = _read_json(settings_file)
            groups_un = after_un["hooks"]["PreToolUse"]
            self.assertEqual(len(groups_un), 2)
            self.assertEqual(
                [h["command"] for h in groups_un[1]["hooks"]],
                ["echo before-user-hook", "echo after-user-hook"],
            )

    def test_rejects_malformed_or_duplicate_markdown_fences(self) -> None:
        bad_fences = [
            "# User\n<!-- trimarketer-vibecoding:start -->\nmissing end\n",
            "# User\n<!-- trimarketer-vibecoding:end -->\nmissing start\n",
            "<!-- trimarketer-vibecoding:end -->\n<!-- trimarketer-vibecoding:start -->\n",
            (
                "<!-- trimarketer-vibecoding:start -->\nA\n<!-- trimarketer-vibecoding:end -->\n"
                "<!-- trimarketer-vibecoding:start -->\nB\n<!-- trimarketer-vibecoding:end -->\n"
            ),
        ]
        for raw_md in bad_fences:
            with self.subTest(raw=raw_md[:35]):
                with tempfile.TemporaryDirectory() as tmp:
                    fake_home = os.path.join(tmp, "home")
                    os.makedirs(os.path.join(fake_home, ".claude"))
                    md_path = os.path.join(fake_home, ".claude", "CLAUDE.md")
                    with open(md_path, "w", encoding="utf-8") as f:
                        f.write(raw_md)
                    res = self._run_inst("--target", "claude", "--scope", "global", "--home", fake_home)
                    self.assertNotEqual(res.returncode, 0)
                    self.assertEqual(_read_text(md_path), raw_md)


class TestAC5TransactionalTargetAllAndRollback(unittest.TestCase):
    def test_target_all_preflight_aborts_when_last_target_has_bad_json_including_dry_run(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = os.path.join(tmp, "home")
            os.makedirs(os.path.join(fake_home, ".codex"))
            bad_hooks = os.path.join(fake_home, ".codex", "hooks.json")
            with open(bad_hooks, "w", encoding="utf-8") as f:
                f.write("{broken codex json")
            before = _snapshot_tree(fake_home)

            for extra in (["--dry-run"], []):
                res = subprocess.run(
                    [sys.executable, INSTALL_SCRIPT, "--target", "all", "--scope", "global", "--home", fake_home, *extra],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(res.returncode, 0)
                self.assertEqual(
                    _snapshot_tree(fake_home),
                    before,
                    f"--target all {extra} modified earlier targets despite bad JSON in final target!",
                )

    def test_target_all_rolls_back_earlier_targets_on_midflight_write_failure(self) -> None:
        spec = importlib.util.spec_from_file_location("install_mod", INSTALL_SCRIPT)
        assert spec and spec.loader
        install_mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = install_mod
        try:
            spec.loader.exec_module(install_mod)
        finally:
            sys.modules.pop(spec.name, None)

        for scope in ("global", "project"):
            with self.subTest(scope=scope):
                with tempfile.TemporaryDirectory() as tmp:
                    fake_home = os.path.join(tmp, "home")
                    fake_proj = os.path.join(tmp, "proj")
                    os.makedirs(fake_home)
                    os.makedirs(fake_proj)
                    root_to_watch = fake_home if scope == "global" else fake_proj
                    before_install = _snapshot_tree(root_to_watch)

                    real_replace = os.replace
                    calls = {"n": 0}

                    def failing_replace(src: str, dst: str) -> None:
                        calls["n"] += 1
                        if calls["n"] == 6:
                            raise OSError("Simulated mid-flight disk full failure on target #2/#3")
                        real_replace(src, dst)

                    argv = [
                        "--target",
                        "all",
                        "--scope",
                        scope,
                        "--home",
                        fake_home,
                        "--project-dir",
                        fake_proj,
                    ]
                    with mock.patch("os.replace", side_effect=failing_replace):
                        rc = install_mod.main(argv)
                    self.assertNotEqual(rc, 0)
                    self.assertEqual(
                        _snapshot_tree(root_to_watch),
                        before_install,
                        f"Install rollback incomplete for scope={scope}!",
                    )

                    # Now succeed full install, then test mid-flight failure during --uninstall rolls back!
                    self.assertEqual(install_mod.main(argv), 0)
                    installed_snap = _snapshot_tree(root_to_watch)
                    self.assertNotEqual(installed_snap, before_install)

                    un_calls = {"n": 0}
                    real_unlink = os.unlink

                    def failing_unlink(path: str) -> None:
                        if ".tmp." in os.path.basename(path):
                            real_unlink(path)
                            return
                        un_calls["n"] += 1
                        if un_calls["n"] == 5:
                            raise OSError("Simulated mid-flight permission error during uninstall")
                        real_unlink(path)

                    with mock.patch("os.unlink", side_effect=failing_unlink):
                        rc_un = install_mod.main([*argv, "--uninstall"])
                    self.assertNotEqual(rc_un, 0)
                    self.assertEqual(
                        _snapshot_tree(root_to_watch),
                        installed_snap,
                        f"Uninstall rollback incomplete for scope={scope}!",
                    )


class TestAC6ReleaseVerificationGates(unittest.TestCase):
    def test_verify_sh_require_all_clis_exits_2_incomplete_when_cli_missing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_bin:
            os.symlink(sys.executable, os.path.join(tmp_bin, "python3"))
            for tool in ("bash", "sh", "git", "dirname", "pwd", "uname", "env"):
                resolved = shutil.which(tool)
                if resolved and not os.path.exists(os.path.join(tmp_bin, tool)):
                    os.symlink(resolved, os.path.join(tmp_bin, tool))

            env = os.environ.copy()
            env["PATH"] = tmp_bin
            proc = subprocess.run(
                ["bash", VERIFY_SCRIPT, "--require-all-clis"],
                cwd=REPO_ROOT,
                env=env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(
                proc.returncode,
                2,
                msg=f"Expected exit code 2 (INCOMPLETE), got {proc.returncode}: {proc.stdout}\n{proc.stderr}",
            )
            self.assertIn("INCOMPLETE", proc.stdout + proc.stderr)
            self.assertNotIn("=== VERIFY PASSED ===", proc.stdout)


if __name__ == "__main__":
    unittest.main()
