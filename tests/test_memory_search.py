"""Unit tests for sadskill BM25 Memory Search and Compaction (scripts/sad_memory.py).
"""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import sad_memory


class MemorySearchTests(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp(prefix="sad_test_mem_"))
        self.sad_dir = self.test_dir / ".sad"
        self.sad_dir.mkdir(parents=True)

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_bm25_search_ranking(self):
        # Insert 3 ADR events with distinct topics
        sad_memory.append_event(
            self.test_dir,
            "adr",
            {
                "title": "Database Connection Pooling",
                "context": "High concurrency spikes exhaust PostgreSQL connections.",
                "decision": "Implement PgBouncer with transaction-level pooling.",
                "consequences": "Max 50 active DB connections maintained.",
            },
            task_id="DB-01",
        )

        sad_memory.append_event(
            self.test_dir,
            "adr",
            {
                "title": "Frontend State Management",
                "context": "Complex prop drilling across dashboard widgets.",
                "decision": "Adopt Zustand with persist middleware.",
                "consequences": "Single store slice per domain entity.",
            },
            task_id="UI-01",
        )

        sad_memory.append_event(
            self.test_dir,
            "milestone",
            {
                "title": "Auth Service Hardening",
                "summary": "Added advisory file locking to prevent race conditions during refresh token rotation.",
            },
            task_id="AUTH-01",
        )

        # Query 1: Search for database pooling
        results_db = sad_memory.search_memory(self.test_dir, "postgres connection pooling", top_k=2)
        self.assertTrue(len(results_db) >= 1)
        self.assertEqual(results_db[0]["task_id"], "DB-01")
        self.assertIn("Database Connection Pooling", results_db[0]["title"])

        # Query 2: Search for zustand state management
        results_ui = sad_memory.search_memory(self.test_dir, "zustand store middleware", top_k=2)
        self.assertTrue(len(results_ui) >= 1)
        self.assertEqual(results_ui[0]["task_id"], "UI-01")

        # Query 3: Search for token rotation advisory locking
        results_auth = sad_memory.search_memory(self.test_dir, "advisory locking refresh token", top_k=2)
        self.assertTrue(len(results_auth) >= 1)
        self.assertEqual(results_auth[0]["task_id"], "AUTH-01")

        # Formatter test
        ctx = sad_memory.format_memory_context(results_auth)
        self.assertIn("Relevant Project Memory", ctx)
        self.assertIn("Auth Service Hardening", ctx)

    def test_bengali_queries_and_design_tokens_are_searchable(self):
        sad_memory.append_event(self.test_dir, "adr", {
            "title": "বাংলা শেখা", "decision": "অধ্যয়ন পরিকল্পনা রাখতে হবে",
        }, task_id="BN-01")
        sad_memory.append_event(self.test_dir, "design_token", {
            "token": "accent-sage", "value": "#6EA291", "note": "approved highlight",
        }, task_id="UI-02")
        self.assertEqual(sad_memory.tokenize("বাংলা ভাষা"), ["বাংলা", "ভাষা"])
        self.assertEqual(sad_memory.search_memory(self.test_dir, "অধ্যয়ন")[0]["task_id"], "BN-01")
        result = sad_memory.search_memory(self.test_dir, "accent sage")[0]
        self.assertEqual(result["task_id"], "UI-02")
        self.assertIn("#6EA291", result["summary"])
        self.assertEqual(sad_memory.search_memory(self.test_dir, "#6EA291")[0]["task_id"], "UI-02")

    def test_mirrored_adr_deduplicated_but_distinct_and_legacy_decisions_preserved(self):
        first = {"title": "Cache policy", "context": "Pool pressure", "decision": "Use Redis", "consequences": "Bound memory"}
        second = {**first, "decision": "Use local cache"}
        sad_memory.append_event(self.test_dir, "adr", first, task_id="A")
        sad_memory.append_event(self.test_dir, "adr", second, task_id="B")
        with (self.sad_dir / "decisions.md").open("a", encoding="utf-8") as log:
            log.write("\n## ADR-007: Cache invalidation\n- **Decision**: Cache invalidation on mutation\n")
        results = sad_memory.search_memory(self.test_dir, "cache", top_k=10)
        self.assertEqual(len(results), 3)
        self.assertEqual({r["task_id"] for r in results}, {"A", "B", "manual-record"})
        self.assertIn("Cache invalidation", {r["title"] for r in results})

    def test_context_byte_budget_and_multiple_results(self):
        for i in range(3):
            sad_memory.append_event(self.test_dir, "checkpoint", {
                "title": f"Checkpoint {i}", "next_step": f"Verify step {i}",
                "summary": "checkpoint " + "বাংলা তথ্য " * 4000,
            }, task_id=f"TASK-{i}")
        results = sad_memory.search_memory(self.test_dir, "checkpoint")
        ctx = sad_memory.format_memory_context(results)
        self.assertLessEqual(len(ctx.encode("utf-8")), sad_memory.DEFAULT_CONTEXT_BYTES)
        self.assertEqual(len(ctx.splitlines()), 4)
        for i in range(3):
            self.assertIn(f"Checkpoint {i}", ctx)
            self.assertIn(f"Verify step {i}", ctx)
        self.assertIn("historical data", ctx)
        self.assertIn("…", ctx)
        tight = sad_memory.format_memory_context(results * 20, max_bytes=256)
        self.assertLessEqual(len(tight.encode("utf-8")), 256)
        self.assertIn("more matches", tight)
        self.assertGreaterEqual(len(tight.splitlines()), 3)
        with self.assertRaises(ValueError):
            sad_memory.format_memory_context(results, max_bytes=10)
        with self.assertRaises(ValueError):
            sad_memory.search_memory(self.test_dir, "checkpoint", top_k=-1)

    def test_resume_exact_task_from_archived_checkpoint_and_no_mutation(self):
        sad_memory.append_event(self.test_dir, "checkpoint", {"title": "first", "next_step": "old"}, task_id="A")
        sad_memory.append_event(self.test_dir, "checkpoint", {"title": "resume me", "next_step": "review current head"}, task_id="A")
        sad_memory.append_event(self.test_dir, "checkpoint", {"title": "other task", "next_step": "ignore"}, task_id="B")
        sad_memory.compact_memory(self.test_dir, keep_latest=1)
        before = {p.relative_to(self.test_dir): p.read_bytes() for p in self.sad_dir.rglob("*") if p.is_file()}
        matches = sad_memory.resume_memory(self.test_dir, "A")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["title"], "resume me")
        self.assertIn("review current head", matches[0]["summary"])
        self.assertEqual(sad_memory.resume_memory(self.test_dir, "missing"), [])
        self.assertEqual([m["task_id"] for m in sad_memory.search_memory(self.test_dir, "task", task_id="B")], ["B"])
        after = {p.relative_to(self.test_dir): p.read_bytes() for p in self.sad_dir.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_cli_explicit_root_isolation_and_read_only_resume(self):
        sad_memory.append_event(self.test_dir, "checkpoint", {"title": "parent needle", "next_step": "parent only"}, task_id="PARENT")
        child = self.test_dir / "child"
        child.mkdir()
        program = ROOT / "scripts" / "sad_memory.py"
        output = subprocess.run([sys.executable, str(program), "resume", "--task", "PARENT", "--project-root", str(child)], capture_output=True, text=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertNotIn("parent only", output.stdout)
        self.assertFalse((child / ".sad").exists())
        output = subprocess.run([str(ROOT / "bin" / "sad"), "memory", "resume", "--task", "PARENT", "--project-root", str(self.test_dir), "--max-context-bytes", "512"], capture_output=True, text=True)
        self.assertEqual(output.returncode, 0, output.stderr)
        self.assertIn("parent only", output.stdout)
        self.assertLessEqual(len(output.stdout.rstrip("\n").encode("utf-8")), 512)

    def test_manual_memory_and_malformed_event_search(self):
        (self.sad_dir / "history.md").write_text("# History\n## Release notes\n- Upgrade compiler.\n", encoding="utf-8")
        (self.sad_dir / "design-memory.md").write_text("# Design\n## Motion\n- Prefer subtle animation.\n", encoding="utf-8")
        path = sad_memory.append_event(self.test_dir, "custom", {"title": "corrupt payload"})
        record = json.loads(path.read_text())
        record["payload"] = ["invalid"]
        path.write_text(json.dumps(record))
        self.assertEqual(sad_memory.search_memory(self.test_dir, "compiler")[0]["source"], ".sad/history.md")
        self.assertEqual(sad_memory.search_memory(self.test_dir, "animation")[0]["source"], ".sad/design-memory.md")
        self.assertEqual(sad_memory.search_memory(self.test_dir, "corrupt"), [])

    def test_legacy_manual_memory_redacts_known_credentials_on_read(self):
        from hashlib import sha256
        fake = "ghp_" + "x" * 35
        path = self.sad_dir / "decisions.md"
        path.write_text(f"# Decisions\n## ADR-009: Credentials\n- **Decision**: Do not persist password={fake}\n", encoding="utf-8")
        before = sha256(path.read_bytes()).digest()
        results = sad_memory.search_memory(self.test_dir, "Credentials")
        self.assertTrue(results)
        self.assertNotIn(fake, sad_memory.format_memory_context(results))
        self.assertNotIn(fake, json.dumps(results))
        self.assertEqual(sha256(path.read_bytes()).digest(), before)

    def test_forged_redaction_marker_cannot_bypass_export_filter(self):
        fake = "ghp_" + "y" * 35
        path = sad_memory.append_event(self.test_dir, "checkpoint", {"title": "Safe checkpoint"}, task_id="SEC")
        record = json.loads(path.read_text())
        record["_redacted"] = True
        record["payload"]["summary"] = f"auth review password={fake}"
        record["payload"]["api_key"] = "fake-opaque-value"
        path.write_text(json.dumps(record))
        for results in (sad_memory.search_memory(self.test_dir, "auth review"), sad_memory.resume_memory(self.test_dir, "SEC")):
            self.assertTrue(results)
            self.assertNotIn(fake, json.dumps(results))
            self.assertNotIn("fake-opaque-value", json.dumps(results))
            self.assertIn("[REDACTED_SECRET]", json.dumps(results))
        self.assertIn(fake, path.read_text(), "read-only search must not mutate the event")

    def test_unpaired_surrogate_in_json_record_cannot_break_utf8_context(self):
        sad_memory.append_event(self.test_dir, "custom", {"title": "Malformed text", "summary": "checkpoint " + chr(0xD800)}, task_id="OLD")
        matches = sad_memory.search_memory(self.test_dir, "checkpoint")
        output = sad_memory.format_memory_context(matches)
        self.assertIn("checkpoint", output)
        self.assertLessEqual(len(output.encode("utf-8")), sad_memory.DEFAULT_CONTEXT_BYTES)

    def test_memory_compaction(self):
        # Generate 15 events
        for i in range(15):
            sad_memory.append_event(
                self.test_dir,
                "checkpoint",
                {"title": f"Checkpoint {i}", "summary": f"Progress update step {i}"},
                task_id=f"TASK-{i}",
            )

        events_before = len(list((self.sad_dir / "events").glob("*.json")))
        self.assertEqual(events_before, 15)

        # Compact keeping latest 5
        archived_count = sad_memory.compact_memory(self.test_dir, keep_latest=5)
        self.assertEqual(archived_count, 10)

        events_after = len(list((self.sad_dir / "events").glob("*.json")))
        self.assertEqual(events_after, 5)

        # Archive file should exist and contain 10 lines
        archive_dir = self.sad_dir / "events" / "archive"
        self.assertTrue(archive_dir.exists())
        archive_files = list(archive_dir.glob("*.jsonl"))
        self.assertEqual(len(archive_files), 1)

        lines = archive_files[0].read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(lines), 10)


if __name__ == "__main__":
    unittest.main()
