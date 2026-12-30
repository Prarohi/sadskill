"""Regression checks for first-party link coverage and router inventory drift."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import verify


class RouterDocumentationTests(unittest.TestCase):
    def test_canonical_inventory_matches_documented_commands(self):
        skill = ROOT / "skills/sadskill"
        catalog = json.loads((skill / "references/commands.json").read_text())
        expected = {c["command"] for c in catalog["commands"]}
        entries = verify.documented_router_entries((skill / "references/command-router.md").read_text())
        self.assertEqual(len(entries), len(dict(entries)))
        self.assertEqual(set(dict(entries)), expected)
        self.assertEqual(dict(entries), {c["command"]: c["contract"] for c in catalog["commands"]})

    def test_command_integrity_rejects_missing_extra_duplicate_and_malformed_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            skill = project / "skills/sadskill"
            shutil.copytree(ROOT / "skills/sadskill", skill)
            shutil.copytree(ROOT / "commands", project / "commands")
            router = skill / "references/command-router.md"
            before = router.read_text()
            row = next(line for line in before.splitlines() if line.startswith("| writing |"))
            advice = next(line for line in before.splitlines() if line.startswith("| advice |"))
            variants = (
                (before.replace(advice, advice.replace("REVIEW_ONLY", "IMPLEMENT")), "contract mismatches: ['advice']"),
                (before.replace(row + "\n", ""), "missing: ['writing']"),
                (before.replace(row, row + "\n" + row.replace("| writing |", "| unknown |")), "extra: ['unknown']"),
                (before.replace(row, row + "\n" + row), "duplicates: ['writing']"),
                (before.replace("| Invocation after sadskill | Purpose | Execution contract |", "| Invalid header |"), "Could not validate"),
            )
            for text, expected in variants:
                with self.subTest(expected=expected):
                    router.write_text(text)
                    suite = verify.VerificationSuite()
                    with patch.object(verify, "REPO_ROOT", project), patch.object(verify, "SKILL_DIR", skill), contextlib.redirect_stdout(io.StringIO()):
                        suite.test_commands_integrity()
                    self.assertTrue(any(expected in e for e in suite.errors), suite.errors)

    def test_compact_router_can_omit_already_visible_task_without_contract_drift(self):
        cli = ROOT / "skills/sadskill/tools/skill-router.py"
        command = [sys.executable, str(cli), "--compact", "--invocation", "/sadskill advice animation SYNTHETIC-PRIVATE-TASK"]
        full = json.loads(subprocess.check_output(command, text=True))
        result = subprocess.run(command + ["--omit-task"], capture_output=True, text=True, check=True)
        self.assertNotIn("SYNTHETIC-PRIVATE-TASK", result.stdout)
        compact = json.loads(result.stdout)
        self.assertNotIn("task", compact)
        self.assertEqual(compact, {key: value for key, value in full.items() if key != "task"})
        self.assertEqual(compact["write_policy"], "NO_WRITES")
        invalid = subprocess.run([sys.executable, str(cli), "--omit-task", "--check"], capture_output=True, text=True)
        self.assertEqual(invalid.returncode, 2)

    def test_link_coverage_detects_missing_mode_workflow_template_and_command_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            skill = project / "skills/sadskill"
            paths = [project / "README.md", skill / "SKILL.md", skill / "modes/rumble.md", skill / "protocols/workflow.md", skill / "checklists/check.md", skill / "templates/sample.md", skill / "references/help.md", project / "commands/codex/sadskill.md"]
            for path in paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("[missing](missing.md)\n", encoding="utf-8")
            vendor = skill / "vendor/upstream.ref.md"
            vendor.parent.mkdir()
            vendor.write_text("[upstream-only](unvendored.md)\n")
            bad = verify.markdown_relative_link_failures(project, skill)
            self.assertEqual({path for path, _ in bad}, {str(path.relative_to(project)) for path in paths})
            for path in paths:
                (path.parent / "missing.md").touch()
            self.assertEqual(verify.markdown_relative_link_failures(project, skill), [])

    def test_link_checker_ignores_fenced_examples_and_rejects_package_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp)
            skill = project / "skills/sadskill"
            skill.mkdir(parents=True)
            (project / "README.md").touch()
            (skill / "target.md").touch()
            root_doc = skill / "SKILL.md"
            root_doc.write_text("[valid](target.md#section)\n```md\n[example](missing.md)\n```\n[section](#section)\n[external](https://example.com)\n[escape](../../README.md)\n")
            self.assertEqual(verify.markdown_relative_link_failures(project, skill), [("skills/sadskill/SKILL.md", "../../README.md")])


if __name__ == "__main__":
    unittest.main()
