"""Deterministic positive/negative checks for the maintained-code health guard."""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GUARD_PATH = REPO_ROOT / "skills/sadskill/tools/code-health.py"
SPEC = importlib.util.spec_from_file_location("sadskill_code_health", GUARD_PATH)
guard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(guard)


class CodeHealthGuardTests(unittest.TestCase):
    def setUp(self):
        self.sandbox = tempfile.TemporaryDirectory()
        self.addCleanup(self.sandbox.cleanup)
        self.root = Path(self.sandbox.name)
        subprocess.run(["git", "init", "-q", str(self.root)], check=True)
        self.policy()

    def policy(self, caps=None, **overrides):
        data = {
            "schema_version": 1,
            "baseline_commit": "a" * 40,
            "default_max_lines": 500,
            "oversized_files": caps or {},
        }
        data.update(overrides)
        (self.root / guard.BASELINE_NAME).write_text(json.dumps(data), encoding="utf-8")

    def write(self, relative, lines):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# line\n" * lines, encoding="utf-8")
        return path

    def report(self):
        return guard.check_repo(self.root)

    def assert_violation(self, message):
        self.assertTrue(any(message in item for item in self.report()["violations"]), self.report())

    def test_untracked_new_file_boundary_and_growth(self):
        self.write("scripts/new.py", 500)
        self.assertEqual(self.report()["violations"], [])
        self.write("scripts/new.py", 501)
        self.assert_violation("scripts/new.py: 501 physical lines exceeds cap 500")
        self.write("scripts/upper.PY", 501)
        self.assert_violation("scripts/upper.PY: 501 physical lines exceeds cap 500")

    def test_legacy_frozen_cap_and_shrink(self):
        self.policy({"scripts/legacy.py": 550})
        self.write("scripts/legacy.py", 550)
        self.assertEqual(self.report()["violations"], [])
        self.write("scripts/legacy.py", 551)
        self.assert_violation("scripts/legacy.py: 551 physical lines exceeds cap 550")
        self.write("scripts/legacy.py", 499)
        self.assertEqual(self.report()["violations"], [])

    def test_rename_does_not_inherit_legacy_cap(self):
        self.policy({"scripts/legacy.py": 550})
        old = self.write("scripts/legacy.py", 550)
        old.rename(self.root / "scripts/new.py")
        report = self.report()
        self.assertTrue(any("stale legacy cap" in item for item in report["violations"]))
        self.assertTrue(any("scripts/new.py: 550 physical lines exceeds cap 500" in item for item in report["violations"]))

    def test_duplicate_caps_and_unknown_schema_are_rejected(self):
        (self.root / guard.BASELINE_NAME).write_text(
            '{"schema_version":1,"baseline_commit":"' + "a" * 40 +
            '","default_max_lines":500,"oversized_files":{"scripts/a.py":550,"scripts/a.py":900}}',
            encoding="utf-8",
        )
        with self.assertRaisesRegex(guard.GuardError, "duplicate JSON policy key"):
            self.report()
        self.policy(extra_field=True)
        with self.assertRaisesRegex(guard.GuardError, "exactly the documented schema keys"):
            self.report()

    def test_unsafe_and_out_of_scope_baseline_paths_are_rejected(self):
        for path in (
            "../escape.py", "/escape.py", "scripts/../escape.py",
            "scripts//escape.py", "scripts/./escape.py", "C:/escape.py",
            "scripts\\escape.py", "scripts/bad\nname.py",
            "tests/test_fake.py", "benchmarks/fixtures/fake.py",
            "skills/sadskill/vendor/fake.py", "README.md",
        ):
            with self.subTest(path=path):
                self.policy({path: 600})
                with self.assertRaises(guard.GuardError):
                    self.report()

    def test_invalid_thresholds_and_baseline_identity(self):
        for cap in (500, True, 501.5, "600"):
            with self.subTest(cap=cap):
                self.policy({"scripts/a.py": cap})
                with self.assertRaisesRegex(guard.GuardError, "legacy cap must be an integer"):
                    self.report()
        self.policy(default_max_lines=999)
        with self.assertRaisesRegex(guard.GuardError, "default_max_lines"):
            self.report()
        self.policy(baseline_commit="short")
        with self.assertRaisesRegex(guard.GuardError, "baseline_commit"):
            self.report()

    def test_excludes_fixtures_vendor_and_ignored_untracked_not_tracked(self):
        for path in (
            "tests/test_large.py", "benchmarks/fixtures/fixture.py",
            "skills/sadskill/vendor/sample.py", "fixtures/sample.sh", "vendor/sample.py",
        ):
            self.write(path, 700)
        (self.root / ".gitignore").write_text("generated/\n", encoding="utf-8")
        self.write("generated/ignored.py", 700)
        self.write("bin/sad", 500)
        self.write("scripts/runtime.sh", 500)
        self.write("skills/sadskill/tools/packaged.py", 500)
        self.assertEqual(
            [row["path"] for row in self.report()["files"]],
            ["bin/sad", "scripts/runtime.sh", "skills/sadskill/tools/packaged.py"],
        )
        self.assertEqual(self.report()["violations"], [])
        subprocess.run(["git", "-C", str(self.root), "add", "-f", "generated/ignored.py"], check=True)
        self.assert_violation("generated/ignored.py: 700 physical lines exceeds cap 500")

    def link(self, link, target, directory=False):
        try:
            link.symlink_to(target, target_is_directory=directory)
        except (OSError, NotImplementedError) as exc:
            self.skipTest(f"Symlink creation unavailable on this test host: {type(exc).__name__}")

    def test_symlink_source_and_policy_are_refused(self):
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / "outside.py"
        target.write_text("# not repo source\n", encoding="utf-8")
        self.link(self.root / "escape.py", target)
        self.assert_violation("escape.py")
        policy_file = self.root / guard.BASELINE_NAME
        external_policy = Path(outside.name) / "policy.json"
        external_policy.write_bytes(policy_file.read_bytes())
        policy_file.unlink()
        self.link(policy_file, external_policy)
        with self.assertRaises(guard.GuardError):
            self.report()

    def hardlink(self, link, target):
        try:
            os.link(target, link)
        except (OSError, NotImplementedError, AttributeError) as exc:
            self.skipTest(f"Hardlink creation unavailable on this test host: {type(exc).__name__}")
        self.assertGreater(target.stat().st_nlink, 1)

    def test_hardlinked_source_is_not_parsed_or_reported_as_advisory(self):
        outside = tempfile.TemporaryDirectory(dir=self.root.parent)
        self.addCleanup(outside.cleanup)
        target = Path(outside.name) / "outside.py"
        target.write_text("def outside_synthetic_advisory():\n" + "    pass\n" * 102, encoding="utf-8")
        self.hardlink(self.root / "inside.py", target)
        report = self.report()
        self.assertTrue(any("multi-link regular file refused: inside.py" in item for item in report["violations"]))
        self.assertEqual(report["files"], [])
        self.assertEqual(report["advisories"], [])
        self.assertNotIn("outside_synthetic_advisory", json.dumps(report))

    def test_hardlinked_baseline_is_refused_before_parsing(self):
        outside = tempfile.TemporaryDirectory(dir=self.root.parent)
        self.addCleanup(outside.cleanup)
        policy_file = self.root / guard.BASELINE_NAME
        target = Path(outside.name) / "outside-policy.json"
        target.write_bytes(policy_file.read_bytes())
        policy_file.unlink()
        self.hardlink(policy_file, target)
        with self.assertRaisesRegex(guard.GuardError, "multi-link regular file refused: code-health-baseline.json"):
            self.report()

    def test_tracked_source_under_symlinked_ancestor_is_refused(self):
        self.write("scripts/inside.py", 1)
        subprocess.run(["git", "-C", str(self.root), "add", "scripts/inside.py"], check=True)
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        (Path(outside.name) / "inside.py").write_text("# outside\n", encoding="utf-8")
        shutil.rmtree(self.root / "scripts")
        self.link(self.root / "scripts", Path(outside.name), directory=True)
        self.assert_violation("scripts/inside.py")

    def test_non_utf8_source_and_malformed_json_fail(self):
        (self.root / "bad.py").write_bytes(bytes([255, 254]))
        self.assert_violation("bad.py")
        (self.root / guard.BASELINE_NAME).write_text("{", encoding="utf-8")
        with self.assertRaisesRegex(guard.GuardError, "malformed baseline JSON"):
            self.report()

    def test_git_fsmonitor_is_not_invoked(self):
        script = self.root / "fsmonitor.sh"
        script.write_text("#!/bin/sh\ntouch fsmonitor-ran\n", encoding="utf-8")
        script.chmod(0o755)
        subprocess.run(["git", "-C", str(self.root), "config", "core.fsmonitor", str(script)], check=True)
        self.assertEqual(self.report()["violations"], [])
        self.assertFalse((self.root / "fsmonitor-ran").exists())

    def test_python_complexity_is_advisory_and_syntax_fails(self):
        source = self.root / "noisy.py"
        source.write_text(
            "def branching():\n" + "    if True:\n        pass\n" * 20
            + "\ndef long_function():\n" + "    pass\n" * 101,
            encoding="utf-8",
        )
        report = self.report()
        self.assertEqual(report["violations"], [])
        self.assertEqual(
            [(a["function"], a["physical_span"], a["branch_nodes"]) for a in report["advisories"]],
            [("branching", 41, 20), ("long_function", 102, 0)],
        )
        source.write_text("def broken(:\n", encoding="utf-8")
        self.assert_violation("Python syntax is invalid")

    def test_explicit_root_and_cli_read_only_result(self):
        source = self.write("scripts/new.py", 501)
        with self.assertRaisesRegex(guard.GuardError, "Git worktree root"):
            guard.check_repo(source.parent)
        policy = self.root / guard.BASELINE_NAME
        original = (source.read_bytes(), policy.read_bytes())
        result = subprocess.run(
            [sys.executable, str(GUARD_PATH), "--project-root", str(self.root), "--json"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, check=False,
        )
        self.assertEqual(result.returncode, 1)
        self.assertIn("exceeds cap 500", json.loads(result.stdout)["violations"][0])
        self.assertEqual((source.read_bytes(), policy.read_bytes()), original)


class CurrentTreeCodeHealthTests(unittest.TestCase):
    def test_measured_source_and_frozen_caps(self):
        policy = guard.load_baseline(REPO_ROOT)
        self.assertEqual(policy["baseline_commit"], "32617b7e642ac7b5dcc6e521c7a9062a5659b090")
        self.assertEqual(policy["oversized_files"], {
            "scripts/doctor.py": 720,
            "scripts/manifest.py": 942,
            "scripts/sad_memory.py": 947,
            "scripts/sadskill-update.py": 2206,
            "scripts/verify-evidence.py": 1245,
            "scripts/verify.py": 896,
            "skills/sadskill/tools/verify-evidence.py": 1245,
        })
        report = guard.check_repo(REPO_ROOT)
        self.assertEqual(report["violations"], [])
        actual = {item["path"]: item["physical_lines"] for item in report["files"]}
        self.assertIn("skills/sadskill/tools/code-health.py", actual)
        self.assertGreaterEqual(len(actual), 34)
        for path, cap in policy["oversized_files"].items():
            self.assertLessEqual(actual[path], cap)


if __name__ == "__main__":
    unittest.main()
