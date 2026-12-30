"""Unit tests for unified sad CLI (`bin/sad` and `scripts/sad_cli.py`).
"""

from pathlib import Path
import os
import pty
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SAD_BIN = ROOT / "bin" / "sad"


class SadCLITests(unittest.TestCase):
    def test_version_flag(self):
        res = subprocess.run([str(SAD_BIN), "--version"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0)
        self.assertIn("sadskill 0.5.0", res.stdout)

    def test_help_flag(self):
        res = subprocess.run([str(SAD_BIN), "--help"], capture_output=True, text=True)
        self.assertEqual(res.returncode, 0)
        self.assertIn("The Multi-Agent Engineering Confidence Layer", res.stdout)
        self.assertIn("init", res.stdout)
        self.assertIn("guard", res.stdout)
        self.assertIn("bench", res.stdout)

    def test_delegated_help_reaches_actual_commands(self):
        cases = (
            (["doctor", "--help"], "doctor.py", ["--enable-hooks", "--disable-hooks", "--json"]),
            (["doctor", "-h"], "doctor.py", ["--target", "--confirm-active"]),
            (["memory", "--help"], "sad_memory.py", ["search", "append-event", "compact"]),
            (["memory", "search", "-h"], "sad_memory.py", ["--query", "--project-root", "--format"]),
        )
        for args, script, expected in cases:
            with self.subTest(args=args):
                direct = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / script), *args[1:]],
                    capture_output=True, text=True, timeout=20,
                )
                result = subprocess.run(
                    [str(SAD_BIN), *args], capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(result.stdout, direct.stdout)
                for value in expected:
                    self.assertIn(value, result.stdout)

    def test_unknown_options_are_rejected_by_delegated_commands(self):
        cases = (
            (["doctor", "--not-a-real-option"], "doctor.py"),
            (["memory", "list-events", "--not-a-real-option"], "sad_memory.py"),
        )
        for args, script in cases:
            with self.subTest(args=args):
                result = subprocess.run(
                    [str(SAD_BIN), *args], capture_output=True, text=True, timeout=20,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn(script, result.stderr)
                self.assertIn("unrecognized arguments: --not-a-real-option", result.stderr)

    def test_memory_unsupported_platform_diagnostic_is_forwarded_without_writes(self):
        # Simulate the absence of the required no-follow flag in the child
        # interpreter. The wrapper must preserve the real refusal and exit code.
        with tempfile.TemporaryDirectory() as tmp_dir:
            root = Path(tmp_dir)
            project = root / "project"
            project.mkdir()
            (root / "sitecustomize.py").write_text("import os\nos.O_NOFOLLOW = 0\n", encoding="utf-8")
            env = {**os.environ, "PYTHONPATH": str(root), "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run(
                [str(SAD_BIN), "memory", "append-event", "--type", "custom",
                 "--payload", "{}", "--project-root", str(project)],
                capture_output=True, text=True, timeout=20, env=env,
            )
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("unavailable on this platform", result.stderr)
            self.assertFalse((project / ".sad").exists())

    def test_benchmark_help_discloses_simulation_and_live_requirements(self):
        result = subprocess.run(
            [str(SAD_BIN), "bench", "--help"], capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        help_text = " ".join(result.stdout.split())
        self.assertIn("mock is SIMULATED", help_text)
        self.assertIn("Live adapters are disabled by default", help_text)
        self.assertIn("explicit opt-in", help_text)
        self.assertIn("exact model", help_text)
        self.assertIn("disposable isolated runner", help_text)
        self.assertIn("Flags alone do not establish verified containment", help_text)
        self.assertNotIn("not yet implemented", help_text)

    def test_guard_subcommand_benign(self):
        res = subprocess.run(
            [str(SAD_BIN), "--no-color", "guard", "git status"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(res.returncode, 0)
        self.assertIn("[🛡️ SAFE]", res.stdout)

    def test_no_color_disables_ansi_on_a_tty(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            master, slave = pty.openpty()
            process = subprocess.Popen(
                [str(SAD_BIN), "--no-color", "init", "--project-root", tmp_dir],
                stdout=slave, stderr=slave, close_fds=True,
            )
            os.close(slave)
            chunks = []
            while True:
                try:
                    chunk = os.read(master, 4096)
                except OSError:
                    break
                if not chunk:
                    break
                chunks.append(chunk)
            result = process.wait()
            os.close(master)

        output = b"".join(chunks)
        self.assertEqual(result, 0, output.decode(errors="replace"))
        self.assertNotIn(b"\x1b[", output)

    def test_guard_subcommand_destructive(self):
        res = subprocess.run(
            [str(SAD_BIN), "--no-color", "guard", "git reset --hard"],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("[✕ FAIL]", res.stdout)
        self.assertIn("BLOCKED", res.stdout)

    def test_bench_mock_is_explicitly_synthetic(self):
        historical = ROOT / ".sad/benchmarks/c1-summary.md"
        prior = historical.read_bytes()
        with tempfile.TemporaryDirectory() as tmp_dir:
            output = Path(tmp_dir) / "mock.jsonl"
            res = subprocess.run(
                [str(SAD_BIN), "bench", "--provider", "mock", "--task", "C1-01", "--output", str(output)],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("SIMULATED", res.stdout)
            self.assertIn("MOCK fixture checks completed", res.stdout)
            self.assertNotIn("Benchmark run completed successfully!", res.stdout)
            self.assertTrue(output.exists())
            self.assertEqual(historical.read_bytes(), prior, "mock benchmark overwrote versioned evidence summary")
            report = output.with_name(output.name + ".summary.md")
            self.assertTrue(report.is_file())
            self.assertIn("NOT_EXECUTED", report.read_text())

    def test_bench_real_provider_fails_closed_without_adapter(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            output = Path(tmp_dir) / "real.jsonl"
            res = subprocess.run(
                [str(SAD_BIN), "bench", "--provider", "codex", "--task", "C1-01", "--output", str(output)],
                capture_output=True, text=True,
            )
            self.assertEqual(res.returncode, 2, res.stdout + res.stderr)
            self.assertIn("NOT EXECUTED", res.stderr)
            self.assertNotIn("Live-agent execution completed", res.stdout)

    def test_init_subcommand(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_root = Path(tmp_dir)
            res = subprocess.run(
                [str(SAD_BIN), "--no-color", "init", "--project-root", str(tmp_root)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0)
            self.assertIn("[✓ PASS]", res.stdout)
            sad_dir = tmp_root / ".sad"
            self.assertTrue((sad_dir / "events").exists())
            self.assertTrue((sad_dir / "evidence").exists())
            self.assertTrue((sad_dir / "benchmarks").exists())
            self.assertTrue((sad_dir / "decisions.md").exists())
            self.assertTrue((sad_dir / "history.md").exists())


if __name__ == "__main__":
    unittest.main()
