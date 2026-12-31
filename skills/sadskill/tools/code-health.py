#!/usr/bin/env python3
"""Read-only maintained Python/Bash source size guard for a Git checkout."""
import argparse
import ast
import json
import os
import re
import stat
import subprocess
import sys
from pathlib import Path, PurePosixPath

BASELINE_NAME = "code-health-baseline.json"
DEFAULT_MAX_LINES = 500
MAX_TEXT_BYTES = 8 * 1024 * 1024
LONG_FUNCTION_LINES = 100
MANY_BRANCH_NODES = 15
# Explicit repository-relative exclusions; do not infer arbitrary generated
# paths or hide a new first-party feature merely because its name is unusual.
EXCLUDED_ROOTS = (
    "tests", "fixtures", "vendor", "benchmarks/fixtures",
    "skills/sadskill/vendor", ".git", ".sad",
)
FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef)
BRANCH_NODES = (
    ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp,
    ast.ExceptHandler, ast.BoolOp, ast.match_case,
)


class GuardError(ValueError):
    """Invalid policy, unsafe path, unavailable inventory, or unreadable source."""


def normalized_path(value):
    """Require an unambiguous, relative POSIX path, not an alias or escape."""
    if not isinstance(value, str) or not value:
        raise GuardError("path must be a non-empty string")
    if (
        value.startswith("/") or "\\" in value or ":" in value
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
        or any(part in {"", ".", ".."} for part in value.split("/"))
        or PurePosixPath(value).as_posix() != value
    ):
        raise GuardError(f"unsafe or non-normalized relative path: {value!r}")
    return value


def is_maintained(path):
    """First-party Python/Bash scripts and files under the top-level bin/."""
    path = normalized_path(path)
    if any(path == prefix or path.startswith(prefix + "/") for prefix in EXCLUDED_ROOTS):
        return False
    return path.lower().endswith((".py", ".sh")) or path.startswith("bin/")


def git_read(root, *args):
    # Do not accidentally inspect an index/worktree selected by a caller's
    # unrelated Git operation.
    env = os.environ.copy()
    for key in (
        "GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
        "GIT_PREFIX", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    ):
        env.pop(key, None)
    try:
        result = subprocess.run(
            ["git", "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
             "-C", str(root), *args], check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env, timeout=30,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise GuardError(f"Git inventory unavailable ({type(exc).__name__})") from exc
    return result.stdout


def repository_root(project_root):
    try:
        root = Path(project_root).resolve(strict=True)
        if not root.is_dir():
            raise GuardError("project root is not a directory")
        git_root = Path(os.fsdecode(git_read(root, "rev-parse", "--show-toplevel").rstrip(b"\r\n"))).resolve(strict=True)
    except (OSError, RuntimeError, UnicodeError) as exc:
        raise GuardError("project root cannot be resolved") from exc
    if git_root != root:
        raise GuardError("--project-root must be the Git worktree root")
    return root


def maintained_paths(root):
    # Include tracked files even if now ignored, plus non-ignored untracked
    # files so agents see a violation before staging. NUL separators preserve names.
    raw = git_read(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    try:
        paths = {normalized_path(name.decode("utf-8")) for name in raw.split(b"\0") if name}
    except UnicodeError as exc:
        raise GuardError("Git inventory contains a non-UTF-8 path") from exc
    return sorted(path for path in paths if is_maintained(path))


def read_regular_text(root, relative):
    """Reject symlinks, multi-link and non-regular files before reading UTF-8."""
    parts = normalized_path(relative).split("/")
    fd = None
    try:
        if os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"):
            # On POSIX, walk using directory descriptors, not a string path
            # that could follow a symlink inserted in an ancestor.
            directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                for part in parts[:-1]:
                    child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
                    os.close(directory)
                    directory = child
                fd = os.open(
                    parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0),
                    dir_fd=directory,
                )
            finally:
                os.close(directory)
        else:
            # Portable fallback rejects symlinks and special files at each
            # component. It is not an adversarial concurrent-mutation sandbox.
            current = root
            for index, part in enumerate(parts):
                current = current / part
                mode = current.lstat().st_mode
                expected = stat.S_ISREG if index == len(parts) - 1 else stat.S_ISDIR
                if stat.S_ISLNK(mode) or not expected(mode):
                    raise GuardError(f"unsafe file or directory: {relative}")
            fd = os.open(current, os.O_RDONLY | getattr(os, "O_BINARY", 0))
        opened = os.fstat(fd)
        if not stat.S_ISREG(opened.st_mode):
            raise GuardError(f"not a regular file: {relative}")
        if opened.st_nlink != 1:
            raise GuardError(f"multi-link regular file refused: {relative}")
        with os.fdopen(fd, "rb") as stream:
            fd = None
            data = stream.read(MAX_TEXT_BYTES + 1)
        if len(data) > MAX_TEXT_BYTES:
            raise GuardError(f"source exceeds inspection byte budget: {relative}")
        return data.decode("utf-8")
    except (OSError, UnicodeError) as exc:
        raise GuardError(f"cannot safely read UTF-8 file {relative}: {type(exc).__name__}") from exc
    finally:
        if fd is not None:
            os.close(fd)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise GuardError(f"duplicate JSON policy key: {key!r}")
        result[key] = value
    return result


def load_baseline(root):
    try:
        policy = json.loads(read_regular_text(root, BASELINE_NAME), object_pairs_hook=unique_object)
    except json.JSONDecodeError as exc:
        raise GuardError(f"malformed baseline JSON: {exc.msg}") from exc
    required = {"schema_version", "baseline_commit", "default_max_lines", "oversized_files"}
    if not isinstance(policy, dict) or set(policy) != required:
        raise GuardError("baseline must contain exactly the documented schema keys")
    if type(policy["schema_version"]) is not int or policy["schema_version"] != 1:
        raise GuardError("unsupported baseline schema_version")
    if type(policy["default_max_lines"]) is not int or policy["default_max_lines"] != DEFAULT_MAX_LINES:
        raise GuardError(f"default_max_lines must equal {DEFAULT_MAX_LINES}")
    commit = policy["baseline_commit"]
    if not isinstance(commit, str) or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise GuardError("baseline_commit must be a full lowercase Git SHA")
    caps = policy["oversized_files"]
    if not isinstance(caps, dict):
        raise GuardError("oversized_files must be a path-to-cap object")
    for path, cap in caps.items():
        if not is_maintained(path):
            raise GuardError(f"out-of-scope legacy cap: {path!r}")
        if type(cap) is not int or cap <= DEFAULT_MAX_LINES:
            raise GuardError(f"legacy cap must be an integer above {DEFAULT_MAX_LINES}: {path}")
    return policy


def branch_node_count(function):
    """Informational structural proxy, not a cyclomatic-complexity score."""
    pending = list(ast.iter_child_nodes(function))
    count = 0
    while pending:
        node = pending.pop()
        if isinstance(node, (*FUNCTION_NODES, ast.ClassDef, ast.Lambda)):
            continue
        if isinstance(node, BRANCH_NODES):
            count += 1
        pending.extend(ast.iter_child_nodes(node))
    return count


def python_advisories(source, path):
    try:
        tree = ast.parse(source, filename=path)
    except SyntaxError as exc:
        raise GuardError(f"{path}:{exc.lineno or 1}: Python syntax is invalid ({exc.msg})") from exc
    findings = []
    for node in ast.walk(tree):
        if not isinstance(node, FUNCTION_NODES):
            continue
        span = node.end_lineno - node.lineno + 1
        branches = branch_node_count(node)
        if span > LONG_FUNCTION_LINES or branches > MANY_BRANCH_NODES:
            findings.append({
                "path": path, "line": node.lineno, "function": node.name,
                "physical_span": span, "branch_nodes": branches,
            })
    return sorted(findings, key=lambda finding: (finding["line"], finding["function"]))


def check_repo(project_root):
    root = repository_root(project_root)
    policy = load_baseline(root)
    paths = maintained_paths(root)
    caps = policy["oversized_files"]
    report = {
        "baseline_commit": policy["baseline_commit"],
        "default_max_lines": DEFAULT_MAX_LINES,
        "files": [],
        "violations": [],
        "advisories": [],
    }
    for path in sorted(set(caps) - set(paths)):
        report["violations"].append(f"stale legacy cap (remove with reviewed change): {path}")
    for path in paths:
        try:
            source = read_regular_text(root, path)
            count = len(source.splitlines())
            cap = caps.get(path, DEFAULT_MAX_LINES)
            report["files"].append({"path": path, "physical_lines": count, "max_lines": cap})
            if count > cap:
                report["violations"].append(f"{path}: {count} physical lines exceeds cap {cap}")
            if path.lower().endswith(".py"):
                report["advisories"].extend(python_advisories(source, path))
        except GuardError as exc:
            report["violations"].append(str(exc))
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, help="Git worktree root containing the reviewed baseline")
    parser.add_argument("--json", action="store_true", help="Output exact inventory, violations, and advisory records")
    args = parser.parse_args(argv)
    try:
        report = check_repo(args.project_root)
    except GuardError as exc:
        report = {"files": [], "violations": [str(exc)], "advisories": []}
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Code health: {len(report['files'])} inspected source files, "
              f"{len(report['violations'])} violations, {len(report['advisories'])} advisory functions.")
        for finding in report["advisories"]:
            print(f"ADVISORY {finding['path']}:{finding['line']} {finding['function']}: "
                  f"{finding['physical_span']} physical lines, {finding['branch_nodes']} branch nodes")
        for violation in report["violations"]:
            print(f"FAIL {violation}", file=sys.stderr)
    return 1 if report["violations"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
