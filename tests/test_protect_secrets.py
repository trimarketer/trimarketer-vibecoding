#!/usr/bin/env python3
"""Unit tests for hooks/protect-secrets.py (PreToolUse 0-token safety guard)."""

import json
import os
import subprocess
import sys
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOOK_SCRIPT = os.path.join(REPO_ROOT, "hooks", "protect-secrets.py")


def run_hook(payload: object) -> dict:
    raw = payload if isinstance(payload, str) else json.dumps(payload)
    proc = subprocess.run(
        [sys.executable, HOOK_SCRIPT],
        input=raw,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"Hook exited {proc.returncode}; stdout={proc.stdout!r}; stderr={proc.stderr!r}"
        )
    data = json.loads(proc.stdout)
    allowed_keys = {"decision", "reason"}
    extra_keys = set(data.keys()) - allowed_keys
    if extra_keys:
        raise AssertionError(f"Unexpected protojson keys in hook output: {extra_keys}")
    return data


def tool_payload(name: str, args: dict) -> dict:
    return {"toolCall": {"id": "test_1", "name": name, "args": args}}


class TestProtectSecretsFileTools(unittest.TestCase):
    def test_denies_env_and_key_writes(self) -> None:
        secret_paths = [
            ".env",
            "/tmp/project/.env",
            "/tmp/project/.env.local",
            "/tmp/project/.env.production",
            "/tmp/project/.env.development.local",
            "/tmp/project/.ENV",
            "/tmp/keys/server.key",
            "/tmp/keys/cert.pem",
            "/tmp/keys/store.p12",
            "/tmp/keys/store.pfx",
            "/tmp/keys/trust.jks",
            "/tmp/keys/AuthKey_12345.p8",
            "/home/user/.ssh/id_rsa",
            "/home/user/.ssh/id_ed25519",
            "/home/user/.ssh/id_ecdsa",
            "/home/user/.ssh/id_dsa",
            "/home/user/.netrc",
            "/home/user/.pypirc",
        ]
        for tool_name in ("write_file", "edit_file"):
            for path in secret_paths:
                with self.subTest(tool=tool_name, path=path):
                    res = run_hook(tool_payload(tool_name, {"Path": path}))
                    self.assertEqual(res["decision"], "deny")
                    self.assertIn("reason", res)

    def test_allows_env_templates_and_normal_files(self) -> None:
        safe_paths = [
            ".env.example",
            "/tmp/project/.env.sample",
            "/tmp/project/.env.template",
            "/tmp/project/.env.schema",
            "/tmp/project/.ENV.EXAMPLE",
            "/tmp/project/src/env.ts",
            "/tmp/project/README.md",
        ]
        for tool_name in ("write_file", "edit_file"):
            for path in safe_paths:
                with self.subTest(tool=tool_name, path=path):
                    res = run_hook(tool_payload(tool_name, {"Path": path}))
                    self.assertEqual(res["decision"], "allow")

    def test_supports_alternative_path_arg_keys(self) -> None:
        for key in ("Path", "TargetFile", "AbsolutePath", "path"):
            with self.subTest(key=key):
                res = run_hook(tool_payload("write_file", {key: "/tmp/.env"}))
                self.assertEqual(res["decision"], "deny")

    def test_gates_read_file_on_secrets_with_force_ask(self) -> None:
        for secret in (".env", "/tmp/.env.local", "/home/user/.ssh/id_rsa", "certs/server.key", "AuthKey_1.p8", ".netrc", ".pypirc"):
            with self.subTest(secret=secret):
                res = run_hook(tool_payload("read_file", {"Path": secret}))
                self.assertEqual(res["decision"], "force_ask")
                self.assertIn("reason", res)

        for safe in (".env.example", ".env.sample", ".env.template", ".env.schema", "README.md", "src/index.ts"):
            with self.subTest(safe=safe):
                res = run_hook(tool_payload("read_file", {"Path": safe}))
                self.assertEqual(res["decision"], "allow")


class TestProtectSecretsGitCommands(unittest.TestCase):
    def test_gates_destructive_git_commands_and_global_flags(self) -> None:
        destructive = [
            "git push -f origin main",
            "git push origin main --force",
            "git push --force-with-lease origin main",
            "git push -uf origin main",
            "git push origin +main",
            "git push origin HEAD:+refs/heads/main",
            "git -C /tmp/repo push -f origin main",
            "git --git-dir=/tmp/repo/.git push --force",
            "git push origin main \\\n --force",
            "git reset --hard",
            "git reset --hard HEAD~1",
            "git -C /tmp/repo reset --hard",
            "git clean -f",
            "git clean -fd",
            "git clean -xdf",
            "git clean --force -d",
            "git -C /tmp/repo clean --force",
            "echo ok && git reset --hard",
            "env -u GIT_DIR git push -f origin main",
            "sudo -u root git reset --hard",
            "sh -c 'git push --force origin main'",
        ]
        for cmd in destructive:
            with self.subTest(cmd=cmd):
                res = run_hook(tool_payload("run_command", {"CommandLine": cmd}))
                self.assertEqual(res["decision"], "force_ask")

    def test_gates_staging_secret_files_including_bypasses(self) -> None:
        risky_add = [
            "git add .env",
            "git add .env.local",
            "git add .env.development.local",
            "git add ./app/.env",
            'git add ".env"',
            "git add '.env.production'",
            "git add .ENV",
            "git add .env.example .env.local",
            "git add .env.example && git add .env.local",
            "git -C /tmp/repo add .env",
            "git -C /tmp/repo add ./sub/.env.prod",
            "git add id_rsa",
            "git add certs/server.key",
            "git add AuthKey_123.p8",
        ]
        for cmd in risky_add:
            with self.subTest(cmd=cmd):
                res = run_hook(tool_payload("run_command", {"CommandLine": cmd}))
                self.assertEqual(res["decision"], "force_ask")

    def test_allows_safe_git_commands(self) -> None:
        safe = [
            "git status",
            "git diff HEAD~1",
            "git push origin main",
            "git push -u origin feature/x",
            "git reset --soft HEAD~1",
            "git clean -n",
            "git clean --dry-run -d",
            "git add .env.example",
            "git add ./app/.env.example",
            "git add .env.template README.md",
            "git -C /tmp/repo add .env.sample",
            "git commit -m 'docs: never run git push -f or git add .env'",
        ]
        for cmd in safe:
            with self.subTest(cmd=cmd):
                res = run_hook(tool_payload("run_command", {"CommandLine": cmd}))
                self.assertEqual(res["decision"], "allow")


class TestProtectSecretsShellWritesAndFalsePositives(unittest.TestCase):
    def test_gates_shell_writes_to_secret_files(self) -> None:
        shell_writes = [
            "echo SECRET=1 > .env",
            "echo SECRET=1 >> .env.local",
            "cat foo > ./app/.env",
            "cat <<EOF > .env\nKEY=1\nEOF",
            "cp .env.example .env",
            "mv tmp.txt .env.local",
            "echo X | tee .env",
            "echo X | tee -a .env.production",
            "sed -i '' 's/a/b/' .env",
        ]
        for cmd in shell_writes:
            with self.subTest(cmd=cmd):
                res = run_hook(tool_payload("run_command", {"CommandLine": cmd}))
                self.assertEqual(res["decision"], "force_ask")

    def test_allows_safe_shell_commands_and_non_git_strings(self) -> None:
        safe = [
            "echo 'never run git push -f'",
            'rg "git reset --hard" docs/',
            "python3 -c \"print('git clean -fd')\"",
            "echo FOO= > .env.example",
            "cp .env.template .env.example",
            "cat .env.example",
            "test -f .env && echo exists",
            "ls -la .env",
        ]
        for cmd in safe:
            with self.subTest(cmd=cmd):
                res = run_hook(tool_payload("run_command", {"CommandLine": cmd}))
                self.assertEqual(res["decision"], "allow")


class TestProtectSecretsProtocol(unittest.TestCase):
    def test_empty_and_malformed_input_fail_open(self) -> None:
        self.assertEqual(run_hook("")["decision"], "allow")
        self.assertEqual(run_hook("{not json")["decision"], "allow")
        self.assertEqual(run_hook("[]")["decision"], "allow")
        self.assertEqual(run_hook("null")["decision"], "allow")
        self.assertEqual(run_hook(tool_payload("unknown_tool", {"Path": ".env"}))["decision"], "allow")


if __name__ == "__main__":
    unittest.main()
