"""Policy helpers for explicitly scheduled attested, compatible updates.

The local GitHub CLI executable is a user-selected trust dependency, not
installed or obtained from the release. No downloaded code is executed.
"""
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

import sadskill_core as core


def _refuse(message):
    raise core.IntegrityError(message)


def check_compatibility(current, target, release):
    if not current or release.get("draft") is not False or release.get("prerelease") is not False:
        _refuse("automatic updates require a known installed version and published stable release")
    old, new = core.parse_version(current), core.parse_version(target)
    if not old[3] or not new[3] or new <= old:
        _refuse("automatic updates require a strictly newer stable version")
    # Pre-1.0 minor releases are potentially breaking. The automation is
    # deliberately limited to compatible versions; a layout change is also refused.
    if old[0] != new[0] or (old[0] == 0 and old[1] != new[1]):
        _refuse("automatic update crosses a compatibility boundary; review and reinstall manually")


def verify_provenance(archive, source_record, gh_path, repo):
    if not gh_path or not Path(gh_path).is_absolute():
        _refuse("automatic update requires an explicitly configured absolute trusted gh executable")
    try:
        gh = Path(gh_path).resolve(strict=True)
        info = gh.stat()
        if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022 or not os.access(gh, os.X_OK):
            _refuse("trusted gh path must be an executable regular file not group/world writable")
        if hasattr(os, "getuid") and info.st_uid not in (0, os.getuid()):
            _refuse("trusted gh executable owner is not root or the current user")
    except OSError as exc:
        raise core.IntegrityError("trusted gh executable unavailable") from exc
    if not re.fullmatch(rb"[0-9a-f]{40}\n?", source_record):
        _refuse("release SOURCE_COMMIT.txt is not a full canonical commit SHA")
    sha = source_record.decode("ascii").strip()
    # Verify the exact in-memory payload that will be staged, not a second download.
    # No external bundle or release-supplied command can alter the trust policy.
    env = {**os.environ, "GH_HOST": "github.com", "GH_PROMPT_DISABLED": "1",
           "GH_NO_UPDATE_NOTIFIER": "1", "GH_NO_EXTENSION_UPDATE_NOTIFIER": "1"}
    try:
        with tempfile.TemporaryDirectory(prefix="sadskill-attested-") as directory:
            for filename, payload in (("source.tar.gz", archive), ("SOURCE_COMMIT.txt", source_record)):
                path = Path(directory) / filename
                path.write_bytes(payload)
                result = subprocess.run(
                    [str(gh), "attestation", "verify", str(path), "--repo", repo,
                     "--signer-workflow", repo + "/.github/workflows/release.yml",
                     "--source-ref", "refs/heads/main", "--source-digest", sha,
                     "--deny-self-hosted-runners"], cwd=directory, env=env,
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL, timeout=90, check=False,
                )
                if result.returncode != 0:
                    _refuse("publisher attestation verification failed; no automatic update")
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise core.IntegrityError("publisher attestation verifier unavailable or timed out") from exc
    return sha


def check_layout(stage, rel_files, by_agent, target_version, skill_agents):
    """Reject any transition the existing per-destination transaction cannot replace fully."""
    root = stage / "skills/sadskill"
    version_file = stage / "VERSION"
    skill_file = root / "SKILL.md"
    try:
        if version_file.read_text(encoding="utf-8").strip() != target_version:
            _refuse("archive VERSION does not match the stable release tag")
        front = skill_file.read_text(encoding="utf-8").split("---", 2)
        if len(front) != 3 or front[0] != "" or re.search(
            r"(?m)^\s*version:\s*[\"']?" + re.escape(target_version) + r"[\"']?\s*$", front[1]
        ) is None:
            _refuse("archive skill metadata does not match the stable release tag")
    except (OSError, UnicodeError) as exc:
        raise core.IntegrityError("archive is missing matching version metadata") from exc
    if by_agent.get("cursor"):
        _refuse("Cursor rules need installer regeneration; automatic partial updates are refused")
    staged_skill = {p.removeprefix("skills/sadskill/") for p in rel_files if p.startswith("skills/sadskill/")}
    for agent in skill_agents:
        for entry in by_agent.get(agent, []):
            destination = Path(entry["destination"])
            if not destination.is_dir() or destination.is_symlink():
                _refuse("installed skill layout is unavailable or unsafe")
            existing = set()
            for path in destination.rglob("*"):
                if path.is_symlink() or not (path.is_dir() or path.is_file()):
                    _refuse("installed skill contains an unsafe path")
                if path.is_file():
                    existing.add(path.relative_to(destination).as_posix())
            if not existing.issubset(staged_skill):
                _refuse("release removes installed skill files; use reviewed installer instead")
    for agent, prefix in (("claude_command", "commands/claude/"), ("codex_prompt", "commands/codex/")):
        owned = by_agent.get(agent, [])
        if not owned:
            continue
        expected = {p.removeprefix(prefix) for p in rel_files if p.startswith(prefix)}
        current = {Path(entry["destination"]).name for entry in owned}
        if current != expected:
            _refuse("native command layout changed; reviewed installer needed to add or retire commands")
    if by_agent.get("claude_hook") and "skills/sadskill/hooks/git-guardrail.sh" not in rel_files:
        _refuse("release removes installed hook; reviewed installer needed")
