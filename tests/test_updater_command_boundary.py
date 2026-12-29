"""Updater and installer must authorize exactly the same command artifacts."""
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from scripts import manifest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("sadskill_updater_boundary", ROOT / "scripts/sadskill-update.py")
updater = importlib.util.module_from_spec(spec)
spec.loader.exec_module(updater)


class UpdaterCommandBoundaryTests(unittest.TestCase):
    def test_nested_and_unknown_prompt_destinations_are_refused(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("pathlib.Path.home", return_value=Path(tmp).resolve()):
            home = Path(tmp).resolve()
            for agent, directory in (("codex_prompt", ".codex/prompts"), ("claude_command", ".claude/commands")):
                for name in ("nested/sadskill-rating.md", "user-notes.md", "sadskill-not-owned.md"):
                    path = home / directory / name
                    with self.subTest(agent=agent, name=name):
                        with self.assertRaises(updater.core.IntegrityError):
                            updater._validate_owned_destination(path, {"agent": agent, "destination": str(path)})

    def test_exact_installer_names_remain_updatable(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("pathlib.Path.home", return_value=Path(tmp).resolve()):
            home = Path(tmp).resolve()
            for agent, directory in (("codex_prompt", ".codex/prompts"), ("claude_command", ".claude/commands")):
                for name in manifest.core.OWNED_COMMAND_NAMES:
                    path = home / directory / name
                    with self.subTest(agent=agent, name=name):
                        entry = {"agent": agent, "destination": str(path)}
                        manifest.validate_owned_destinations({"entries": [entry]})
                        self.assertEqual(updater._validate_owned_destination(path, entry), path)

    def test_invalid_owned_command_refused_at_discovery_before_update(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("pathlib.Path.home", return_value=Path(tmp).resolve()):
            root = Path(tmp).resolve()
            p = root / ".codex/prompts/nested/sadskill-rating.md"
            entry = {"agent": "codex_prompt", "destination": str(p)}
            with mock.patch.object(updater.core, "load_manifest_data", return_value={"entries": [entry]}):
                with self.assertRaises(updater.core.IntegrityError):
                    updater.detect_hosts()
