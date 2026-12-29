"""Unchanged verified prompts skip pointless rewrites, not ownership checks."""

import json
from pathlib import Path

from tests.helpers import SandboxCase, REPO_ROOT


class IncrementalCommandsTests(SandboxCase):
    def test_reinstall_skips_only_exact_owned_commands(self):
        initial = self.run_install("codex")
        self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
        home = Path(self.home)
        prompt_dir = home / ".codex/prompts"
        same = prompt_dir / "sadskill-rumble.md"
        edited = prompt_dir / "sadskill-execute.md"
        unowned = prompt_dir / "sadskill-rating.md"
        timestamp = same.stat().st_mtime_ns
        data = self.load_manifest()
        same_entry = next(e for e in data["entries"] if e["destination"] == str(same))
        edited.write_text("USER_MODIFIED_PROMPT", encoding="utf-8")
        data["entries"] = [e for e in data["entries"] if e["destination"] != str(unowned)]
        Path(self.manifest_path()).write_text(json.dumps(data))

        revised = self.run_install("codex")
        self.assertEqual(revised.returncode, 0, revised.stdout + revised.stderr)
        entries = {e["destination"]: e for e in self.load_manifest()["entries"]}
        self.assertIn(f"[UNCHANGED] Preserved verified prompt and ledger: {same}", revised.stdout)
        self.assertNotIn(f"[UNCHANGED] Preserved verified prompt and ledger: {edited}", revised.stdout)
        self.assertNotIn(f"[UNCHANGED] Preserved verified prompt and ledger: {unowned}", revised.stdout)
        self.assertEqual(timestamp, same.stat().st_mtime_ns)
        self.assertEqual(same_entry, entries[str(same)])
        self.assertEqual(edited.read_bytes(), (Path(REPO_ROOT)/"commands/codex/sadskill-execute.md").read_bytes())
        preserved = entries[str(edited)]["conflict_backups"]
        self.assertTrue(any(Path(e["path"]).read_text() == "USER_MODIFIED_PROMPT" for e in preserved))
        self.assertIn(str(unowned), entries)
