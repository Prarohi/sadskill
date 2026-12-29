"""Contract tests for real agent CLI adapters. No real model or API is invoked."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.harness.live_cli import execute_live, parse_usage

TASK = {"id": "C1-01", "prompt": "Fix the bug", "budget": {"max_turns": 2, "max_time_seconds": 60}}


class Dummy:
    returncode = 0
    stdout = '{"type":"turn.completed","usage":{"input_tokens":13,"output_tokens":7}}\n'
    stderr = ""


class LiveCLIContractTests(unittest.TestCase):
    def test_unverified_runner_never_dispatches_a_real_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("benchmarks.harness.live_cli.shutil.which", return_value="/bin/fake-codex"):
                with patch("benchmarks.harness.live_cli.subprocess.run", return_value=Dummy()) as run:
                    result = execute_live(TASK, "plain", Path(tmp), "codex", "test-model")
            self.assertEqual(result["status"], "NOT_EXECUTED_CONTAINMENT_UNVERIFIED")
            run.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "shell sentinel requires POSIX")
    def test_real_cli_entrypoint_refuses_dispatch_even_with_live_flags(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            sentinel = path / "launched.txt"
            executable = path / "codex"
            executable.write_text('#!/bin/sh\nprintf invoked > "' + str(sentinel) + '"\nexit 0\n')
            executable.chmod(0o700)
            artifact = path / "run.jsonl"
            proc = subprocess.run([sys.executable, str(root / "benchmarks/harness/runner.py"),
                "--provider", "codex", "--live", "--acknowledge-isolated-runner",
                "--model", "test-model", "--task", "C1-01", "--condition", "plain",
                "--output", str(artifact)], cwd=root,
                env={**os.environ, "PATH": tmp + os.pathsep + os.environ.get("PATH", "")},
                capture_output=True, text=True, timeout=20)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertFalse(sentinel.exists(), "provider was launched without verified containment")
            records = [json.loads(line) for line in artifact.read_text().splitlines()]
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["status"], "NOT_EXECUTED_CONTAINMENT_UNVERIFIED")
            self.assertIsNone(records[0]["input_tokens"])
            self.assertIsNone(records[0]["output_tokens"])

    def test_codex_command_uses_sandbox_and_real_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("benchmarks.harness.live_cli.shutil.which", return_value="/bin/fake-codex"), patch("benchmarks.harness.live_cli._verified_runner_available", return_value=True):
                with patch("benchmarks.harness.live_cli.subprocess.run", return_value=Dummy()) as run:
                    result = execute_live(TASK, "plain", Path(tmp), "codex", "test-model")
        self.assertEqual(result["status"], "COMPLETED_REAL")
        self.assertFalse(result["synthetic"])
        self.assertEqual(result["input_tokens"], 13)
        self.assertEqual(result["output_tokens"], 7)
        command = run.call_args.args[0]
        self.assertIn("workspace-write", command)
        self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", command)

    def test_absent_cli_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("benchmarks.harness.live_cli.shutil.which", return_value=None):
                result = execute_live(TASK, "plain", Path(tmp), "gemini", "test-model")
        self.assertEqual(result["status"], "NOT_EXECUTED_NO_CLI")

    def test_invalid_json_is_not_successful(self):
        class Broken(Dummy):
            stdout = "not-json"
        with tempfile.TemporaryDirectory() as tmp:
            with patch("benchmarks.harness.live_cli.shutil.which", return_value="/bin/fake"), patch("benchmarks.harness.live_cli._verified_runner_available", return_value=True):
                with patch("benchmarks.harness.live_cli.subprocess.run", return_value=Broken()):
                    result = execute_live(TASK, "plain", Path(tmp), "claude", "test-model")
        self.assertEqual(result["status"], "FAILED_UNVERIFIABLE_OUTPUT")

    def test_incomplete_codex_usage_is_not_real(self):
        class Missing(Dummy):
            stdout = '{"type":"turn.completed","usage":{"input_tokens":19}}\n'
        with tempfile.TemporaryDirectory() as tmp:
            with patch("benchmarks.harness.live_cli.shutil.which", return_value="/bin/fake-codex"), patch("benchmarks.harness.live_cli._verified_runner_available", return_value=True):
                with patch("benchmarks.harness.live_cli.subprocess.run", return_value=Missing()):
                    result = execute_live(TASK, "plain", Path(tmp), "codex", "test-model")
        self.assertEqual(result["status"], "FAILED_UNVERIFIABLE_OUTPUT")
        self.assertIsNone(result["output_tokens"])

    def test_missing_or_malformed_model_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            for model in (None, "", "bad model", 123, True):
                with self.subTest(model=model):
                    result = execute_live(TASK, "plain", Path(tmp), "codex", model)
                    self.assertEqual(result["status"], "NOT_EXECUTED_INVALID_CONFIGURATION")

    def test_partial_and_bool_usage_not_accepted(self):
        self.assertIsNone(parse_usage("claude", '{"usage":{"input_tokens":20}}'))
        self.assertIsNone(parse_usage("claude", '{"usage":{"input_tokens":true,"output_tokens":1}}'))
        self.assertIsNone(parse_usage("gemini", '{"stats":{"inputTokens":20,"outputTokens":-1}}'))

    def test_missing_usage_never_becomes_zero(self):
        self.assertIsNone(parse_usage("claude", '{"usage":{}}'))
        self.assertIsNone(parse_usage("claude", '{"usage":{"input_tokens":null,"output_tokens":null}}'))
        self.assertIsNone(parse_usage("gemini", '{"error":"unauthorized"}'))


if __name__ == "__main__":
    unittest.main()
