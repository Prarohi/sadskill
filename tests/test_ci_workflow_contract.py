"""Regression checks for the CI job contracts.

These static checks catch accidental workflow regressions; GitHub Actions runs
at the exact PR head are the source of truth for actual successful execution.
"""
from pathlib import Path
import re
import unittest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "ci.yml"


class CIWorkflowContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")

    def test_preview_and_main_share_required_workflows(self):
        for name in ("ci.yml", "codeql.yml", "sandbox-integration.yml"):
            workflow = (WORKFLOW.parent / name).read_text(encoding="utf-8")
            with self.subTest(name=name):
                trigger = workflow.split("permissions:", 1)[0]
                for event in ("push", "pull_request"):
                    section = trigger.split(event + ":", 1)[1].split("branches:", 1)[1].splitlines()[0]
                    self.assertIn("main, main-preview", section)

    def test_required_jobs_retained(self):
        for name in ("Verify sadskill (Node", "Native PostgreSQL RLS"):
            self.assertIn(name, self.workflow)
        self.assertIn("node-version: [20, 22]", self.workflow)

    def test_nonprivileged_checkout_and_timeouts(self):
        self.assertIn("permissions:\n  contents: read", self.workflow)
        self.assertIn("timeout-minutes: 30", self.workflow)
        self.assertIn("timeout-minutes: 10", self.workflow)
        self.assertIn("fail-fast: false", self.workflow)

    def test_contract_directory_is_explicitly_executed(self):
        self.assertIn("python3 -m unittest discover -s tests/skill-contract", self.workflow)
        self.assertIn("python3 -m unittest discover -s tests -v", self.workflow)

    def test_concurrent_prs_do_not_cancel_each_other(self):
        self.assertIn("github.event.pull_request.number || github.ref", self.workflow)
        self.assertIn("cancel-in-progress: true", self.workflow)

    def test_vendor_hash_check_is_a_required_ci_step(self):
        self.assertIn("bash scripts/update-vendor.sh --check", self.workflow)

    def test_native_platform_smoke_jobs_are_not_misrepresented(self):
        self.assertIn("Native macOS install/restore smoke", self.workflow)
        self.assertIn("Native Windows skill-content smoke (not companion CLI)", self.workflow)
        self.assertIn("test_portable_skill_content.py", self.workflow)

    def test_workflow_actions_use_immutable_commit_pins(self):
        for path in sorted(WORKFLOW.parent.glob("*.yml")):
            workflow = path.read_text(encoding="utf-8")
            for action in re.findall(r"(?m)^\s*(?:-\s+)?uses:\s*([^#\s]+)", workflow):
                with self.subTest(workflow=path.name, action=action):
                    if action.startswith("./"):
                        continue
                    self.assertRegex(action, r"^[^@]+@[0-9a-f]{40}$")

    def test_checkout_credentials_are_not_persisted(self):
        for path in sorted(WORKFLOW.parent.glob("*.yml")):
            workflow = path.read_text(encoding="utf-8")
            lines = workflow.splitlines()
            for index, line in enumerate(lines):
                if not re.match(r"^\s*uses:\s*actions/checkout@", line):
                    continue
                indent = len(line) - len(line.lstrip())
                end = index + 1
                while end < len(lines):
                    next_line = lines[end]
                    if next_line.strip() and len(next_line) - len(next_line.lstrip()) < indent:
                        break
                    end += 1
                with self.subTest(workflow=path.name, line=index + 1):
                    self.assertRegex("\n".join(lines[index:end]),
                                     r"(?m)^\s+persist-credentials:\s*false\s*$")

    def test_integrity_and_negative_control_preserved(self):
        self.assertIn("git diff --check", self.workflow)
        self.assertIn("npx --yes skills@1.7.4 add . -l", self.workflow)
        self.assertIn("test_rls.py --disable-rls", self.workflow)


if __name__ == "__main__":
    unittest.main()
