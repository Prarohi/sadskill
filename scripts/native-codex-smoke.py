#!/usr/bin/env python3
"""Optional native Codex skill-discovery smoke, with no model turns or credentials."""
import argparse
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
MAX_RESPONSE = 4 * 1024 * 1024


def wait_response(process, request_id, pending, timeout=20):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        while b"\n" in pending:
            line, rest = pending.split(b"\n", 1)
            pending[:] = rest
            try:
                result = json.loads(line)
            except ValueError:
                continue
            if result.get("id") == request_id:
                if "error" in result:
                    raise RuntimeError("Native RPC returned an error")
                return result
        if not select.select([process.stdout], [], [], min(1, max(0, deadline-time.monotonic())))[0]:
            continue
        chunk = os.read(process.stdout.fileno(), 65536)
        if not chunk:
            raise RuntimeError("App server exited before response")
        pending.extend(chunk)
        if len(pending) > MAX_RESPONSE:
            raise RuntimeError("Native response exceeded bound")
    raise RuntimeError("Native RPC timed out")


def smoke(binary):
    with tempfile.TemporaryDirectory(prefix="sadskill-native-codex-") as temp:
        root = Path(temp)
        home, project, tmp = root/"home", root/"project", root/"tmp"
        for p in (home, project, tmp):
            p.mkdir()
        env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home),
               "CODEX_HOME": str(home/".codex"), "TMPDIR": str(tmp)}
        version = subprocess.run([binary, "--version"], env=env, cwd=project,
                                 capture_output=True, text=True, timeout=15, check=True).stdout.strip()
        start = time.monotonic()
        subprocess.run(["bash", str(ROOT/"install.sh"), "--agent", "codex", "--target", str(project)],
                       env=env, cwd=project, capture_output=True, timeout=180, check=True)
        elapsed = time.monotonic()-start
        prompts = home/".codex/prompts"
        expected = {p.name for p in (ROOT/"commands/codex").glob("*.md")}
        actual = {p.name for p in prompts.glob("*.md")}
        if expected != actual:
            raise RuntimeError("Native prompt files differ from exact packaged set")
        with (root/"server.log").open("wb") as err:
            p = subprocess.Popen([binary, "app-server", "--listen", "stdio://"], cwd=project, env=env,
                                 stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, bufsize=0)
            pending = bytearray()
            def send(obj):
                p.stdin.write((json.dumps(obj)+"\n").encode())
                p.stdin.flush()
            try:
                send({"jsonrpc":"2.0","id":1,"method":"initialize","params":{"clientInfo":{"name":"sadskill-local-verifier","version":"1.0.0"},"capabilities":{"experimentalApi":False}}})
                wait_response(p, 1, pending)
                send({"jsonrpc":"2.0","method":"initialized"})
                send({"jsonrpc":"2.0","id":2,"method":"skills/list","params":{"cwds":[str(project)],"forceReload":True}})
                result = wait_response(p, 2, pending)
                matches = []
                def walk(obj):
                    if isinstance(obj, dict):
                        if obj.get("name") == "sadskill" and "path" in obj:
                            matches.append(obj)
                        for val in obj.values():
                            walk(val)
                    elif isinstance(obj, list):
                        for val in obj:
                            walk(val)
                walk(result.get("result"))
                expected_skill = home/".codex/skills/sadskill/SKILL.md"
                if len(matches) != 1 or matches[0].get("enabled") is not True or Path(matches[0]["path"]).resolve() != expected_skill.resolve():
                    raise RuntimeError("Expected one enabled Sadskill at its actual installed path")
            finally:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
        return {"status": "NATIVE_DISCOVERY_PASS", "version": version, "discovered_enabled_skills": 1,
                "prompt_files_installed": len(actual), "install_wall_seconds": round(elapsed, 3),
                "model_turns": 0, "native_prompt_invocation": "NOT_EXECUTED",
                "note": "Isolated host discovery and artifact installation only; no model or response-quality claim."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", default="codex")
    args = parser.parse_args()
    binary = shutil.which(args.codex)
    if not binary:
        print(json.dumps({"status": "NOT_EXECUTED_BINARY_UNAVAILABLE"}))
        return 77
    try:
        print(json.dumps(smoke(str(Path(binary).resolve())), indent=2))
    except (OSError, subprocess.SubprocessError, RuntimeError, ValueError, KeyError) as exc:
        print(json.dumps({"status": "FAILED_OR_UNAVAILABLE", "reason": str(exc)[:300]}))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
