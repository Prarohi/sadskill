"""Automatic update policy. Cryptographic verification is mocked only in unit tests.

Integration uses a local synthetic release and a harmless explicit fake CLI;
this proves transaction placement and refusal, not real publisher verification.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest import mock

from scripts import sadskill_core as core
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import sadskill_auto as auto_policy
from tests.updater.fixtures import UpdaterSandboxCase
from tests.updater.stub import GitHubStub

STABLE = {"draft": False, "prerelease": False}
SHA = "ab" * 20


class AutoPolicyTests(unittest.TestCase):
    def test_compatible_patch_and_minor_for_stable_major_only(self):
        auto_policy.check_compatibility("0.5.0", "0.5.1", STABLE)
        auto_policy.check_compatibility("1.2.0", "1.3.0", STABLE)
        for old, new, release in (("0.5.0", "0.6.0", STABLE), ("1.2.0", "2.0.0", STABLE),
                                  ("1.2.0", "1.2.0", STABLE), ("1.2.0", "1.1.0", STABLE),
                                  ("1.2.0", "1.2.1-rc.1", STABLE), (None, "1.2.1", STABLE),
                                  ("1.2.0", "1.2.1", {"draft": True, "prerelease": False})):
            with self.subTest(old=old, new=new, release=release), self.assertRaises(auto_policy.core.IntegrityError):
                auto_policy.check_compatibility(old, new, release)

    def test_attestation_invocation_has_exact_bytes_and_trust_filters(self):
        observed = []
        def fake_run(argv, **kwargs):
            observed.append((argv, Path(argv[3]).read_bytes(), kwargs))
            return subprocess.CompletedProcess(argv, 0)
        with tempfile.TemporaryDirectory() as d:
            gh = Path(d) / "trusted-gh"
            gh.write_text("not executed by mock")
            gh.chmod(0o700)
            with mock.patch.object(auto_policy.subprocess, "run", side_effect=fake_run):
                self.assertEqual(auto_policy.verify_provenance(b"archive", (SHA+"\n").encode(), str(gh), "sadafbabu/sadskill"), SHA)
            self.assertEqual([x[1] for x in observed], [b"archive", (SHA+"\n").encode()])
            for argv, _, kwargs in observed:
                self.assertEqual(argv[1:3], ["attestation", "verify"])
                self.assertIn("sadafbabu/sadskill/.github/workflows/release.yml", argv)
                self.assertIn("refs/heads/main", argv)
                self.assertIn(SHA, argv)
                self.assertIn("--deny-self-hosted-runners", argv)
                self.assertEqual(kwargs["timeout"], 90)
                self.assertFalse(kwargs.get("shell", False))
            self.assertFalse(Path(observed[0][0][3]).exists())
            with mock.patch.object(auto_policy.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)):
                with self.assertRaises(auto_policy.core.IntegrityError):
                    auto_policy.verify_provenance(b"x", SHA.encode(), str(gh), "sadafbabu/sadskill")
            gh.chmod(0o777)
            with self.assertRaises(auto_policy.core.IntegrityError):
                auto_policy.verify_provenance(b"x", SHA.encode(), str(gh), "sadafbabu/sadskill")

    def test_layout_rejects_removed_files_or_added_native_command(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d); stage = p / "stage"; root = stage / "skills/sadskill"; root.mkdir(parents=True)
            (root / "SKILL.md").write_text("---\nname: sadskill\nversion: 0.3.1\n---\n")
            (stage / "VERSION").write_text("0.3.1\n")
            dest = p / "installed"; dest.mkdir(); (dest / "SKILL.md").write_text("old")
            paths = ["skills/sadskill/SKILL.md", "commands/codex/sadskill.md", "VERSION"]
            agents = {"codex": [{"destination": str(dest)}], "codex_prompt": [{"destination": str(p / "sadskill.md")}]}
            auto_policy.check_layout(stage, paths, agents, "0.3.1", ("codex",))
            with self.assertRaises(auto_policy.core.IntegrityError):
                auto_policy.check_layout(stage, paths+["commands/codex/sadskill-new.md"], agents,"0.3.1",("codex",))
            (dest / "gone.md").write_text("old file")
            with self.assertRaises(auto_policy.core.IntegrityError):
                auto_policy.check_layout(stage, paths, agents,"0.3.1",("codex",))


class AutoUpdateTransactionTests(UpdaterSandboxCase):
    def setUp(self):
        super().setUp()
        result = self.run_install("-a", "codex")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.skill = Path(self.home) / ".codex/skills/sadskill"
        self.original = (self.skill / "SKILL.md").read_bytes()
        self.gh = Path(self.base) / "fake-gh"
        self.marker = Path(self.base) / "verifier-invoked"
        # Harmless local synthetic verifier; not a real cryptographic verifier.
        self.gh.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\" >> '" + str(self.marker) + "'\nexit 0\n")
        self.gh.chmod(0o700)
        self.stub = GitHubStub()
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as tar:
            files = {"VERSION": b"0.3.1\n"}
            for p in self.skill.rglob("*"):
                if p.is_file():
                    name = "skills/sadskill/" + p.relative_to(self.skill).as_posix()
                    files[name] = p.read_bytes()
            files["skills/sadskill/SKILL.md"] = self.original.replace(b"version: 0.3.0", b"version: 0.3.1", 1)
            for p in (Path(self.home)/".codex/prompts").glob("*.md"):
                files["commands/codex/"+p.name] = p.read_bytes()
            for name, payload in sorted(files.items()):
                info = tarfile.TarInfo("sadskill-0.3.1/"+name); info.size=len(payload); tar.addfile(info, io.BytesIO(payload))
        self.archive = archive.getvalue()
        name = "sadskill-0.3.1.tar.gz"
        self.stub.serve_release("v0.3.1", self.archive, sums_bytes=(hashlib.sha256(self.archive).hexdigest()+"  "+name+"\n").encode())
        self.stub._routes["/dl/"+name]=(200,self.archive)
        self.stub._routes["/dl/SOURCE_COMMIT.txt"]=(200,(SHA+"\n").encode())
        self.stub._release["assets"].extend([{"name": n, "browser_download_url": "http://127.0.0.1:__PORT__/dl/"+n} for n in (name,"SOURCE_COMMIT.txt")])
        self.env["SADSKILL_UPDATE_API_BASE"] = self.stub.start()
        self.addCleanup(self.stub.stop)
        self.write_file(self.home,"untouched.txt","KEEP")

    def test_automatic_attested_transaction_and_rollback(self):
        result=self.run_update("auto","--gh-path",str(self.gh),"--json")
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        data=json.loads(result.stdout)
        self.assertEqual(data["command"],"auto")
        self.assertTrue(data["applied"] and data["publisher_authenticated"])
        self.assertEqual(data["source_commit"],SHA)
        self.assertIn(b"version: 0.3.1", (self.skill/"SKILL.md").read_bytes())
        self.assertEqual(self.marker.read_text().count("--deny-self-hosted-runners"),2)
        self.assertEqual((Path(self.home)/"untouched.txt").read_text(),"KEEP")
        result=self.run_update("rollback","--json")
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
        self.assertEqual((self.skill/"SKILL.md").read_bytes(), self.original)

    def test_refusal_on_untrusted_or_forced_auto_no_file_mutation(self):
        before = self.home_snapshot()
        original_manifest = Path(self.manifest_path()).read_bytes()
        discovery = self.run_update("auto", "--dry-run", "--json")
        self.assertEqual(discovery.returncode, 0, discovery.stdout + discovery.stderr)
        self.assertFalse(json.loads(discovery.stdout)["applied"])
        self.assertFalse(self.marker.exists())
        self.assertEqual(before, self.home_snapshot())
        self.gh.write_text("#!/bin/sh\nexit 1\n"); self.gh.chmod(0o700)
        for flags in (("--gh-path",str(self.gh)), ("--gh-path",str(self.gh),"--force"), ("--gh-path",str(self.gh),"--channel","beta")):
            out = self.run_update("auto", *flags, "--json")
            self.assertNotEqual(out.returncode,0,out.stdout+out.stderr)
            self.assertEqual(before,self.home_snapshot())
        self.assertFalse((Path(self.home)/".sadskill/update-journal.json").exists())
        self.assertEqual((self.skill / "SKILL.md").read_bytes(), self.original)
        self.assertEqual(Path(self.manifest_path()).read_bytes(), original_manifest)
        state = Path(self.home)/".sadskill/install-state.json"
        state.write_text(json.dumps({"channel":"pinned","version":"0.3.0"}))
        out = self.run_update("auto", "--gh-path", str(self.gh), "--json")
        self.assertNotEqual(out.returncode, 0)
        self.assertEqual(json.loads(state.read_text())["channel"], "pinned")
