"""Deterministic rating arithmetic and honest unknown/invalid-data handling."""
import copy
import importlib.util
from pathlib import Path
import unittest
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("rating_score", ROOT / "skills/sadskill/tools/rating-score.py")
rating = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rating)


def full_ledger():
    return {"scope": "example isolated fixture, commit abc", "blockers": [],
            "categories": {key: [{"id": "check", "score": 100, "confidence": "high", "evidence": "fixture observation"}]
                           for key in rating.WEIGHTS}}


class RatingScoreTests(unittest.TestCase):
    def test_hundred_requires_all_applicable_checks(self):
        self.assertEqual(sum(rating.WEIGHTS.values()), 100)
        result = rating.score(full_ledger())
        self.assertEqual(result["overall_score"], 100)
        self.assertEqual(result["coverage_pct"], 100)
        self.assertEqual(result["release_status"], "NOT_INDEPENDENTLY_DETERMINED")

    def test_unknown_is_neither_pass_nor_fail(self):
        ledger = full_ledger()
        ledger["categories"]["product"].append({"id": "unknown", "score": "UNKNOWN", "reason": "No fixture"})
        result = rating.score(ledger)
        self.assertIsNone(result["overall_score"])
        self.assertEqual(result["observed_score"], 100)
        self.assertEqual(result["coverage_pct"], 94)
        self.assertEqual(result["lower_bound"], 94)
        self.assertEqual(result["upper_bound"], 100)
        self.assertEqual(result["status"], "PROVISIONAL")

    def test_known_failure_and_blocker(self):
        ledger = full_ledger()
        ledger["categories"]["security"][0]["score"] = 0
        ledger["blockers"] = ["Cross-tenant access in fixture"]
        result = rating.score(ledger)
        self.assertEqual(result["overall_score"], 90)
        self.assertEqual(result["release_status"], "NOT_RELEASE_READY")

    def test_na_excluded_with_reason(self):
        ledger = full_ledger()
        ledger["categories"]["motion"] = [{"id": "motion", "score": "N/A", "reason": "Nonvisual tool"}]
        self.assertEqual(rating.score(ledger)["overall_score"], 100)

    def test_all_unknown_has_no_observed_score(self):
        ledger = full_ledger()
        for key in rating.WEIGHTS:
            ledger["categories"][key] = [{"id": "unknown", "score": "UNKNOWN", "reason": "Not run"}]
        result = rating.score(ledger)
        self.assertIsNone(result["overall_score"])
        self.assertIsNone(result["observed_score"])
        self.assertEqual((result["lower_bound"], result["upper_bound"]), (0, 100))

    def test_cli_refuses_duplicate_json_keys(self):
        result = subprocess.run([sys.executable, str(ROOT / "skills/sadskill/tools/rating-score.py")], input='{"scope":"a","scope":"b"}', capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("Duplicate JSON key", result.stderr)

    def test_reject_missing_evidence_bool_duplicate_or_category(self):
        for variant in ("evidence", "bool", "duplicate", "category", "na_reason", "confidence"):
            ledger = full_ledger()
            target = ledger["categories"]["product"][0]
            if variant == "evidence":
                del target["evidence"]
            elif variant == "bool":
                target["score"] = True
            elif variant == "duplicate":
                ledger["categories"]["product"].append(copy.deepcopy(target))
            elif variant == "category":
                del ledger["categories"]["product"]
            elif variant == "na_reason":
                target["score"] = "N/A"
            elif variant == "confidence":
                del target["confidence"]
            with self.subTest(variant=variant), self.assertRaises(ValueError):
                rating.score(ledger)
