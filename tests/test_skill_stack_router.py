"""Regression tests for offline routes and exact native command ownership."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from scripts import manifest
from tests.helpers import REPO_ROOT

ROOT = Path(REPO_ROOT)
SKILL = ROOT / "skills/sadskill"
spec = importlib.util.spec_from_file_location("skill_router", SKILL / "tools/skill-router.py")
router = importlib.util.module_from_spec(spec)
spec.loader.exec_module(router)


class RouterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.commands, cls.catalog = router.load_data()
        cls.sources = router.validate(cls.commands, cls.catalog)

    def test_all_commands_and_native_adapters(self):
        expected = {"sad-plan.md", "sad-design.md", "sad-backend.md", "sad-sec.md", "sad-analyze.md", "sadskill.md"}
        for c in self.commands["commands"]:
            native = c["native_command"]
            expected.add(native + ".md")
            for invocation in (c["command"], "$sadskill " + c["command"], "/sadskill " + c["command"], "/" + native, "/prompts:" + native):
                with self.subTest(invocation=invocation):
                    result = router.select_command(invocation + " sample task", self.commands)
                    self.assertEqual(result["command"], c["command"])
                    self.assertEqual(result["task"], "sample task")
                    self.assertTrue(result["explicit_match"])
            for host in ("codex", "claude"):
                text = (ROOT / "commands" / host / (native + ".md")).read_text()
                self.assertIn("/" + native + ";", text)
                self.assertIn("$ARGUMENTS", text)
                self.assertIn("never hide failures", text)
        self.assertEqual(expected, manifest.COMMAND_NAMES)
        self.assertNotIn("sadskill-planning.md", expected)
        self.assertNotIn("sadskill-planning-execute.md", expected)
        self.assertIn("sadskill-planning.md", manifest.core.OWNED_COMMAND_NAMES)
        manifest.validate_command_sources()

    def test_longest_match_and_explicit_contract(self):
        for raw, command, policy in [
            ("/sadskill advice design fix button", "advice design", "NO_WRITES"),
            ("/sadskill advice animation improve", "advice animation", "NO_WRITES"),
            ("/sadskill-execute fix", "execute", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
            ("/sadskill-rumble fix", "rumble", "NO_IMPLEMENTATION; PLAN_ARTIFACT_ONLY_IF_AUTHORIZED"),
            ("/sadskill planning fix", "rumble", "NO_IMPLEMENTATION; PLAN_ARTIFACT_ONLY_IF_AUTHORIZED"),
            ("/sadskill planning execute fix", "execute", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
            ("/sadskill-planning-execute fix", "execute", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
            ("/sadskill-security fix it", "security", "NO_WRITES"),
            ("/sadskill security fix access control", "security fix", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
            ("/sadskill-rating website", "rating", "NO_WRITES"),
            ("/sadskill stress local", "stress", "NO_SOURCE_EDITS; APPROVED_TEST_ARTIFACTS_ONLY"),
            ("/sadskill-compare old and new", "compare", "NO_WRITES"),
            ("/sadskill-observe application", "observe", "NO_WRITES"),
            ("/sadskill-skill-eval local fixtures", "skill eval", "NO_SOURCE_EDITS; APPROVED_TEST_ARTIFACTS_ONLY"),
            ("/sadskill migrate database", "migrate", "INTERPRET_USER_INTENT_FIRST"),
            ("/sadskill-playwright local browser", "playwright", "NO_SOURCE_EDITS; APPROVED_TEST_ARTIFACTS_ONLY"),
            ("/sadskill-writing audit website copy", "writing", "INTERPRET_USER_INTENT_FIRST"),
            ("/sadskill ux writing Bengali labels", "writing", "INTERPRET_USER_INTENT_FIRST"),
            ("/sadskill microcopy fix button", "writing", "INTERPRET_USER_INTENT_FIRST"),
            ("/sadskill playwright cli visual", "playwright", "NO_SOURCE_EDITS; APPROVED_TEST_ARTIFACTS_ONLY"),
            ("/sadskill-update stack", "update", "NO_WRITES"),
            ("/sadskill update execute scoped upgrade", "update execute", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
        ]:
            result = router.select_command(raw, self.commands)
            self.assertEqual((result["command"], result["write_policy"]), (command, policy))

    def test_rumble_execute_are_distinct_and_use_interview_workflow(self):
        rumble = router.select_command("/sadskill-rumble I want something different; fix all now", self.commands)
        execute = router.select_command("/sadskill-execute use agreed plan", self.commands)
        self.assertEqual(rumble["contract"], "plan_only")
        self.assertEqual(execute["contract"], "implement")
        self.assertEqual(rumble["workflow"], "modes/rumble.md")
        self.assertEqual(execute["workflow"], "modes/rumble.md")
        mode = (SKILL / "modes/rumble.md").read_text()
        for requirement in ("small batch of one to three", "Stop after the plan", "agreed Rumble plan", "If no task or usable plan is present"):
            self.assertIn(requirement, mode)
        old = router.select_command("/sadskill-planning-execute fix", self.commands)
        self.assertEqual(old["retired_native_alias"], "sadskill-planning-execute")

    def test_horizontal_command_spacing_and_multiline_task_boundaries(self):
        for raw, command, task, policy in (
            ("/sadskill advice\t  design audit dashboard", "advice design", "audit dashboard", "NO_WRITES"),
            ("/sadskill update   execute scoped  upgrade", "update execute", "scoped  upgrade", "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW"),
            ("/sadskill ux\t writing improve text", "writing", "improve text", "INTERPRET_USER_INTENT_FIRST"),
            ("/sadskill security\nfix access control", "security", "fix access control", "NO_WRITES"),
            ("/sadskill update\nexecute upgrade", "update", "execute upgrade", "NO_WRITES"),
        ):
            with self.subTest(raw=raw):
                result = router.select_command(raw, self.commands)
                self.assertEqual((result["command"], result["task"], result["write_policy"]), (command, task, policy))

    def test_compact_deprecated_native_alias_preserves_warning(self):
        proc = subprocess.run([sys.executable, str(SKILL / "tools/skill-router.py"), "--compact", "--invocation", "/sadskill-planning-execute scoped plan"], capture_output=True, text=True, check=True)
        result = json.loads(proc.stdout)
        self.assertEqual(result["retired_native_alias"], "sadskill-planning-execute")
        self.assertEqual(result["command"], "execute")
        self.assertEqual(result["task"], "scoped plan")

    def test_writing_route_preserves_voice_and_authorization_contract(self):
        result = router.select_command("/sadskill-writing", self.commands)
        self.assertEqual(result["contract"], "derive")
        self.assertTrue(result["needs_task"])
        route = router.get_route("writing", self.catalog, self.sources)
        self.assertFalse(route["requires_external_skill"])
        guide = (SKILL / route["local_fallback"]).read_text()
        for requirement in (
            "one to three questions", "compact voice card", "pause before broad edits",
            "No invented testimonials", "interpolation placeholders", "localized strings",
            "return a compact voice card", "without editing", "Never publish or deploy",
        ):
            self.assertIn(requirement, guide)
        self.assertTrue(any("grill-me" in i["path"] for i in self.catalog["routes"]["writing"]["upstream"]))

    def test_unknown_or_missing_task(self):
        for raw in ("adviceful", "/sadskill-nope advice design", "/sadskill-securityish", "/sadskill-advice-design-unknown"):
            result = router.select_command(raw, self.commands)
            self.assertEqual(result["command"], "idk")
            self.assertFalse(result["explicit_match"])
        self.assertTrue(router.select_command("/sadskill-rating", self.commands)["needs_task"])

    def test_routes_offline_with_local_fallback(self):
        for name in self.catalog["routes"]:
            route = router.get_route(name, self.catalog, self.sources)
            self.assertFalse(route["requires_external_skill"])
            self.assertTrue((SKILL / route["local_fallback"]).is_file())
            for item in route["optional_upstream"]:
                self.assertEqual(item["availability"], "NOT_CHECKED_ON_HOST")
        with tempfile.TemporaryDirectory() as temp:
            proc = subprocess.run([sys.executable, str(SKILL / "tools/skill-router.py"), "--invocation", "/sadskill-stress local"], cwd=temp, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            compact = subprocess.run([sys.executable, str(SKILL / "tools/skill-router.py"), "--compact", "--invocation", "/sadskill-stress local"], cwd=temp, capture_output=True, text=True)
            self.assertEqual(compact.returncode, 0, compact.stderr)
            result = json.loads(compact.stdout)
            self.assertEqual(result["local_fallback"], "vendor/sadskill/synthetic-user-stress.ref.md")
            self.assertNotIn("optional_upstream", result)
            self.assertLess(len(compact.stdout), len(proc.stdout))
            self.assertEqual(list(Path(temp).iterdir()), [])

    def test_unrecognized_artifact_refused(self):
        path = Path.home().resolve() / ".codex/prompts/sadskill-not-owned.md"
        with self.assertRaises(manifest.ManifestError):
            manifest.validate_owned_destinations({"entries":[{"agent":"codex_prompt","destination":str(path)}]})

    def test_unexpected_packaged_command_refused_before_mutation(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            clone = base / "repo"
            shutil.copytree(ROOT / "commands", clone / "commands")
            shutil.copytree(ROOT / "scripts", clone / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copyfile(ROOT / "install.sh", clone / "install.sh")
            shutil.copyfile(ROOT / "uninstall.sh", clone / "uninstall.sh")
            shutil.copyfile(ROOT / "VERSION", clone / "VERSION")
            (clone / "commands/codex/sadskill-not-owned.md").write_text("not owned")
            home = base / "home"
            home.mkdir()
            proc = subprocess.run(["bash", str(clone / "install.sh"), "--agent", "codex"], env={**os.environ, "HOME": str(home)}, capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertFalse((home / ".codex").exists(), proc.stdout + proc.stderr)
            user_prompt = home / ".codex/prompts/sadskill-not-owned.md"
            user_prompt.parent.mkdir(parents=True)
            user_prompt.write_text("not owned")
            removal = subprocess.run(["bash", str(clone / "uninstall.sh")], env={**os.environ, "HOME": str(home)}, capture_output=True, text=True)
            self.assertNotEqual(removal.returncode, 0)
            self.assertEqual(user_prompt.read_text(), "not owned")
