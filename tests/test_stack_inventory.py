"""Offline stack inventory never reads secret config or claims latest versions."""
from datetime import date
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("stack_inventory", ROOT / "skills/sadskill/tools/stack-inventory.py")
inventory = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inventory)


class StackInventoryTests(unittest.TestCase):
    def test_multi_stack_and_secrets(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "package.json").write_text(json.dumps({"dependencies": {"react": "^19.0.0", "next": "16.0.0", "pg": "git+https://secret@example.com/project", "@private/customer": "secret"},
                                                       "engines": {"node": ">=22"}}))
            (p / "pnpm-lock.yaml").write_text("secret lockfile contents")
            (p / "Cargo.toml").write_text('[package]\nrust-version="1.82"\n[dependencies]\ntokio="1"\n')
            (p / "pyproject.toml").write_text('[project]\nrequires-python=">=3.11"\ndependencies=["fastapi>=0.1", "private-tool @ https://secret@example.com"]\n')
            (p / "wrangler.toml").write_text("secret configuration")
            (p / "supabase").mkdir()
            (p / "supabase/migrations").mkdir()
            (p / ".env").write_text("TOPSECRET=credential")
            before = {f.name: f.read_bytes() for f in p.iterdir() if f.is_file()}
            result = inventory.inventory(p)
            self.assertEqual(result["ecosystems"]["javascript"]["declared"]["dependencies"]["react"], "^19.0.0")
            self.assertEqual(result["ecosystems"]["javascript"]["declared"]["dependencies"]["pg"], "NONSTANDARD_SPEC_REDACTED")
            self.assertIn("supabase", result["official_doc_anchors"])
            self.assertIn("cloudflare", result["official_doc_anchors"])
            self.assertEqual(result["latest_versions"], "NOT_CHECKED")
            self.assertEqual(result["hosted_database"], "NOT_ACCESSED")
            self.assertNotIn("secret", json.dumps(result).lower())
            self.assertNotIn("customer", json.dumps(result))
            self.assertEqual(before, {f.name: f.read_bytes() for f in p.iterdir() if f.is_file()})

    def test_symlink_and_invalid_input(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "outside").write_text('{"dependencies":{"react":"19"}}')
            (p / "package.json").symlink_to(p / "outside")
            (p / "Cargo.toml").write_text("bad toml !!!")
            result = inventory.inventory(p)
            self.assertEqual(result["ecosystems"], {})
            self.assertEqual(len(result["unavailable"]), 2)

    def test_catalog_age_not_latest(self):
        result = inventory.freshness(date(2027, 3, 30))
        self.assertEqual(result["status"], "RESEARCH_NEEDED")
        self.assertEqual(result["upstream_versions"], "NOT_CHECKED")
