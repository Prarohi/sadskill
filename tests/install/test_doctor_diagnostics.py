"""Doctor must distinguish usable local artifacts from incomplete installs."""

import json
from pathlib import Path
import shutil
import unittest

from tests.helpers import REPO_ROOT, SandboxCase


COMMANDS = tuple(sorted(p.stem for p in (Path(REPO_ROOT) / "commands/codex").glob("*.md")))
CLAUDE_COMMANDS = tuple(sorted(p.name for p in (Path(REPO_ROOT) / "commands/claude").glob("*.md")))
SKILL = "---\nname: sadskill\ndescription: Test skill\n---\n# sadskill\n"


class DoctorDiagnosticsTests(SandboxCase):
    def report(self, *args):
        result = self.run_doctor("--json", "--target", self.project, *args)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def registered_hook(self, content=None):
        hook = Path(self.home) / ".claude/hooks/git-guardrail.sh"
        if content is not None:
            self.write_file(self.home, ".claude/hooks/git-guardrail.sh", content)
        self.write_file(self.home, ".claude/settings.json", json.dumps({
            "hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [
                {"type": "command", "command": str(hook)}
            ]}]}
        }))
        return hook

    def test_confirmation_cannot_override_missing_or_failed_hook(self):
        for content in (None, "#!/bin/sh\nexit 1\n"):
            with self.subTest(content=content):
                self.registered_hook(content)
                result = self.report("--confirm-active")["claude_hook"]
                self.assertEqual(result["status"], "REGISTERED", result)

    def test_successful_local_hook_still_requires_host_confirmation(self):
        hook = self.registered_hook()
        hook.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(REPO_ROOT) / "scripts/git-guardrail.sh", hook)
        self.assertEqual(self.report()["claude_hook"]["status"], "LOCAL_TEST_PASSED")
        self.assertEqual(self.report("--confirm-active")["claude_hook"]["status"],
                         "HOST_VERIFIED_ACTIVE")

    def test_claude_hook_and_unrelated_commands_do_not_claim_companion_install(self):
        self.write_file(self.home, ".claude/commands/user-command.md", "# User command")
        self.write_file(self.home, ".claude/hooks/git-guardrail.sh", "#!/bin/sh\nexit 0\n")
        report = self.report()
        self.assertEqual(report["claude"]["status"], "NOT_INSTALLED")
        self.assertEqual(report["claude_hook"]["status"], "AVAILABLE")

    def test_claude_skill_directory_without_artifacts_is_partial(self):
        (Path(self.home) / ".claude/skills/sadskill").mkdir(parents=True)
        self.assertEqual(self.report()["claude"]["status"], "PARTIAL")

    def test_claude_missing_or_empty_expected_artifact_is_partial(self):
        skill = Path(self.write_file(self.home, ".claude/skills/sadskill/SKILL.md", SKILL))
        for name in CLAUDE_COMMANDS[:-1]:
            self.write_file(self.home, f".claude/commands/{name}", "# command\n")
        result = self.report()["claude"]
        self.assertEqual(result["status"], "PARTIAL", result)
        self.assertIn(f"{len(CLAUDE_COMMANDS)-1}/{len(CLAUDE_COMMANDS)}", result["details"])
        command = Path(self.write_file(self.home, f".claude/commands/{CLAUDE_COMMANDS[-1]}", ""))
        self.assertEqual(self.report()["claude"]["status"], "PARTIAL")
        command.write_text("# command\n")
        for missing_skill in ("", None):
            with self.subTest(skill=missing_skill):
                if missing_skill is None:
                    skill.unlink()
                else:
                    skill.write_text(missing_skill)
                self.assertEqual(self.report()["claude"]["status"], "PARTIAL")
        skill.write_text(SKILL)
        report = self.report("--confirm-active")
        self.assertEqual(report["claude"]["status"], "INSTALLED", report["claude"])
        self.assertIn("Host discovery and activation are not verified", report["claude"]["details"])
        self.assertEqual(report["claude_hook"]["status"], "NOT_INSTALLED")

    def test_claude_symlinked_artifacts_and_directories_are_not_counted(self):
        skill = Path(self.write_file(self.home, ".claude/skills/sadskill/SKILL.md", SKILL))
        for name in CLAUDE_COMMANDS:
            self.write_file(self.home, f".claude/commands/{name}", "# command\n")
        command = Path(self.home) / ".claude/commands" / CLAUDE_COMMANDS[-1]
        outside = Path(self.write_file(self.project, "outside.md", "# external artifact\n"))
        for artifact in (skill, command):
            with self.subTest(artifact=artifact):
                artifact.unlink()
                artifact.symlink_to(outside)
                self.assertEqual(self.report()["claude"]["status"], "PARTIAL")
                self.assertTrue(artifact.is_symlink())
                artifact.unlink()
                artifact.write_text("# regular artifact\n")
        for directory in (skill.parent, command.parent):
            with self.subTest(directory=directory):
                moved = Path(self.project) / ("external-" + directory.name)
                directory.rename(moved)
                directory.symlink_to(moved, target_is_directory=True)
                self.assertEqual(self.report()["claude"]["status"], "PARTIAL")
                self.assertTrue(directory.is_symlink())
                directory.unlink()
                moved.rename(directory)
        self.assertEqual(outside.read_text(), "# external artifact\n")
        self.assertEqual(self.report()["claude"]["status"], "INSTALLED")

    def test_claude_installer_artifacts_are_discovered(self):
        result = self.run_install("-a", "claude")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = self.report()
        self.assertEqual(report["claude"]["status"], "INSTALLED", report)
        self.assertEqual(report["claude_hook"]["status"], "AVAILABLE", report)

    def test_empty_artifacts_are_partial_not_installed(self):
        self.write_file(self.home, ".codex/skills/sadskill/SKILL.md", "")
        self.write_file(self.home, ".codex/prompts/sad-plan.md", "")
        self.write_file(self.project, ".cursor/skills/sadskill/SKILL.md", "")
        self.write_file(self.project, ".cursor/rules/sadskill.mdc", "")
        self.write_file(self.home, ".gemini/skills/sadskill/SKILL.md", "")
        report = self.report()
        for key in ("codex", "cursor", "antigravity_gemini"):
            with self.subTest(agent=key):
                self.assertEqual(report[key]["status"], "PARTIAL", report[key])

    def test_skill_directory_without_skill_file_is_partial(self):
        for part in (".codex/skills/sadskill", ".gemini/skills/sadskill"):
            (Path(self.home) / part).mkdir(parents=True)
        (Path(self.project) / ".cursor/skills/sadskill").mkdir(parents=True)
        self.write_file(self.project, ".cursor/rules/sadskill.mdc", "# Rule\n")
        for name in COMMANDS:
            self.write_file(self.home, f".codex/prompts/{name}.md", f"# {name}\n")
        report = self.report()
        for key in ("codex", "cursor", "antigravity_gemini"):
            self.assertEqual(report[key]["status"], "PARTIAL", report[key])

    def test_codex_missing_adapter_is_partial_and_complete_artifacts_are_installed(self):
        self.write_file(self.home, ".codex/skills/sadskill/SKILL.md", SKILL)
        for name in COMMANDS[:-1]:
            self.write_file(self.home, f".codex/prompts/{name}.md", f"# {name}\n")
        self.assertEqual(self.report()["codex"]["status"], "PARTIAL")
        self.write_file(self.home, f".codex/prompts/{COMMANDS[-1]}.md", "# adapter\n")
        self.write_file(self.project, ".cursor/skills/sadskill/SKILL.md", SKILL)
        self.write_file(self.project, ".cursor/rules/sadskill.mdc", "# Rule\n")
        self.write_file(self.home, ".gemini/skills/sadskill/SKILL.md", SKILL)
        report = self.report()
        for key in ("codex", "cursor", "antigravity_gemini"):
            self.assertEqual(report[key]["status"], "INSTALLED", report[key])

    def test_gemini_complete_install_is_found_after_partial_antigravity(self):
        (Path(self.home) / ".gemini/antigravity/skills/sadskill").mkdir(parents=True)
        path = self.write_file(self.home, ".gemini/skills/sadskill/SKILL.md", SKILL)
        result = self.report()["antigravity_gemini"]
        self.assertEqual(result["status"], "INSTALLED")
        self.assertIn(str(Path(path).parent), result["details"])


if __name__ == "__main__":
    unittest.main()
