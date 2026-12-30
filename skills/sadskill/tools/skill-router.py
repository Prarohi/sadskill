#!/usr/bin/env python3
"""Read-only, offline command and optional upstream skill catalog lookup.

This tool parses explicit command prefixes; it does not infer consent, invoke
agents, execute upstream instructions, install plugins, or access the network.
"""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = {"derive", "review_only", "plan_only", "implement", "verify_only"}
MODES = {"plan", "design", "backend", "security", "analyze"}
WRITE_POLICY = {
    "derive": "INTERPRET_USER_INTENT_FIRST",
    "review_only": "NO_WRITES",
    "plan_only": "NO_IMPLEMENTATION; PLAN_ARTIFACT_ONLY_IF_AUTHORIZED",
    "implement": "SCOPED_IMPLEMENTATION_IF_TASK_AND_HOST_ALLOW",
    "verify_only": "NO_SOURCE_EDITS; APPROVED_TEST_ARTIFACTS_ONLY",
}


def load_data():
    base = ROOT / "references"
    return (
        json.loads((base / "commands.json").read_text(encoding="utf-8")),
        json.loads((base / "skill-stack-catalog.json").read_text(encoding="utf-8")),
    )


def safe_relative(path):
    if not isinstance(path, str) or not path or "\\" in path:
        return False
    p = PurePosixPath(path)
    return not p.is_absolute() and ".." not in p.parts and "." not in p.parts and str(p) == path


def validate(commands, catalog):
    if commands.get("schema_version") != 1 or catalog.get("schema_version") != 1:
        raise ValueError("Unsupported catalog schema")
    sources = {}
    for source in catalog["sources"]:
        sid = source["id"]
        if sid in sources or not re.fullmatch(r"[a-z0-9-]+", sid):
            raise ValueError("Invalid/duplicate source ID")
        if not re.fullmatch(r"[0-9a-f]{40}", source["sha"]) or source.get("truncated") is not False:
            raise ValueError(f"Unpinned or incomplete source: {sid}")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", source["repo"]):
            raise ValueError(f"Invalid repository: {sid}")
        if not source.get("license") and source.get("policy") != "link-only":
            raise ValueError(f"Unverified license must be link-only: {sid}")
        paths = source["skills"]
        if len(paths) != len(set(paths)) or any(not safe_relative(p) or not p.endswith("SKILL.md") for p in paths):
            raise ValueError(f"Invalid skill inventory: {sid}")
        sources[sid] = source
    routes = catalog["routes"]
    for name, route in routes.items():
        ref = route["reference"]
        candidate = ROOT / ref
        if not safe_relative(ref) or not ref.startswith("vendor/") or not ref.endswith(".ref.md"):
            raise ValueError(f"Invalid fallback for {name}")
        if not candidate.is_file() or candidate.is_symlink() or not candidate.resolve().is_relative_to(ROOT):
            raise ValueError(f"Missing/unsafe fallback for {name}")
        if route["mode"] not in MODES or not 1 <= len(route["upstream"]) <= 3:
            raise ValueError(f"Invalid route: {name}")
        for entry in route["upstream"]:
            if entry["source"] not in sources or entry["path"] not in sources[entry["source"]]["skills"]:
                raise ValueError(f"Unverified upstream entry in {name}")
    seen = set()
    native = set()
    for command in commands["commands"]:
        if command["contract"] not in CONTRACTS or command["route"] not in {*routes, "auto"}:
            raise ValueError(f"Invalid command contract: {command['command']}")
        expected = "sadskill-" + command["command"].replace(" ", "-")
        if command.get("native_command") != expected or expected in native or not re.fullmatch(r"sadskill-[a-z0-9-]+", expected):
            raise ValueError(f"Invalid native command: {expected}")
        native.add(expected)
        workflow = command.get("workflow")
        if workflow is not None:
            if not safe_relative(workflow) or not workflow.startswith("modes/") or not workflow.endswith(".md"):
                raise ValueError(f"Invalid workflow reference: {expected}")
            ref = ROOT / workflow
            if not ref.is_file() or ref.is_symlink() or not ref.resolve().is_relative_to(ROOT):
                raise ValueError(f"Unavailable workflow reference: {expected}")
        for alias in [command["command"], *command["aliases"]]:
            if alias in seen or alias.lower() != alias or not alias.strip() or alias != " ".join(alias.split()):
                raise ValueError(f"Duplicate/invalid command token: {alias}")
            seen.add(alias)
    if not {"idk", "auto", "advice", "advice design", "advice animation", "rumble", "execute"}.issubset(seen):
        raise ValueError("Missing required command")
    retired = commands.get("retired_native_aliases", {})
    if not isinstance(retired, dict) or any(name in native or not re.fullmatch(r"sadskill-[a-z0-9-]+", name) or
            target not in {c["command"] for c in commands["commands"]} for name, target in retired.items()):
        raise ValueError("Invalid retired native command mapping")
    return sources


def select_command(raw, commands):
    text = raw.strip()
    native = re.match(r"^/(?:prompts:)?(sadskill-[a-z0-9-]+)(?=\s|$)", text, flags=re.I)
    if native:
        native_name = native.group(1).lower()
        retired_target = commands.get("retired_native_aliases", {}).get(native_name)
        entry = next((c for c in commands["commands"] if c["native_command"] == native_name or c["command"] == retired_target), None)
        if entry is not None:
            task = text[native.end():].strip()
            return {**entry, "task": task, "explicit_match": True,
                    "needs_task": not bool(task), "write_policy": WRITE_POLICY[entry["contract"]],
                    "retired_native_alias": native_name if retired_target else None}
        # Unknown native names remain unknown even if followed by a valid word.
        entry = next(c for c in commands["commands"] if c["command"] == "idk")
        return {**entry, "task": text, "explicit_match": False,
                "needs_task": False, "write_policy": WRITE_POLICY[entry["contract"]]}
    text = re.sub(r"^\s*(?:/prompts:sadskill|/sadskill|\$sadskill)(?=\s|$)\s*", "", text, flags=re.I).strip()
    entries = []
    for entry in commands["commands"]:
        for alias in [entry["command"], *entry["aliases"]]:
            entries.append((alias, entry))
    # Longest explicit prefix wins; boundary prevents "advice" matching
    # "adviceful" and "planning" capturing "planning execute".
    for alias, entry in sorted(entries, key=lambda pair: len(pair[0]), reverse=True):
        # Normalize horizontal command separators only. A newline begins
        # the task body and must never silently elevate a read-only route.
        pattern = r"[ \t]+".join(re.escape(word) for word in alias.split(" "))
        m = re.match(r"^" + pattern + r"(?=\s|$)", text, flags=re.I)
        if m:
            task = text[m.end():].strip()
            return {**entry, "task": task, "explicit_match": True,
                    "needs_task": not bool(task), "write_policy": WRITE_POLICY[entry["contract"]]}
    entry = next(c for c in commands["commands"] if c["command"] == "idk")
    return {**entry, "task": text, "explicit_match": False,
            "needs_task": not bool(text), "write_policy": WRITE_POLICY[entry["contract"]]}


def get_route(name, catalog, sources):
    route = catalog["routes"][name]
    upstream = []
    for entry in route["upstream"]:
        source = sources[entry["source"]]
        upstream.append({"source": source["id"], "skill": entry["path"],
                         "source_sha": source["sha"], "license": source["license"],
                         "policy": source["policy"],
                         "url": f"https://github.com/{source['repo']}/blob/{source['sha']}/{entry['path']}",
                         "availability": "NOT_CHECKED_ON_HOST"})
    return {"route": name, "mode": route["mode"], "goal": route["goal"],
            "local_fallback": route["reference"], "optional_upstream": upstream,
            "requires_external_skill": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    query = parser.add_mutually_exclusive_group()
    query.add_argument("--invocation", help="Full Sadskill command with optional task text")
    query.add_argument("--route", help="Exact task route")
    query.add_argument("--source", help="Inspect a pinned upstream inventory")
    query.add_argument("--check", action="store_true")
    parser.add_argument("--compact", action="store_true", help="For invocation or route: emit only local execution metadata, omit optional upstream inventory")
    parser.add_argument("--omit-task", action="store_true", help="With --compact --invocation: omit the original task text from routing metadata")
    args = parser.parse_args()
    if args.omit_task and (not args.compact or args.invocation is None):
        parser.error("--omit-task requires --compact --invocation")
    try:
        commands, catalog = load_data()
        sources = validate(commands, catalog)
        if args.check:
            result = {"status": "VALID", "commands": len(commands["commands"]),
                      "routes": len(catalog["routes"]), "sources": len(sources),
                      "discovered_skill_paths": sum(len(s["skills"]) for s in sources.values()),
                      "note": "Structural/offline catalog verification only; no upstream execution."}
        elif args.source:
            result = sources[args.source]
        elif args.route:
            result = get_route(args.route, catalog, sources)
        elif args.invocation is not None:
            result = select_command(args.invocation, commands)
            if result["route"] != "auto":
                result["guidance"] = get_route(result["route"], catalog, sources)
        else:
            result = [{"command": c["command"], "contract": c["contract"], "description": c["description"]}
                      for c in commands["commands"]]
        if args.compact:
            if args.invocation is not None:
                result = {k: result[k] for k in ("command", "contract", "route", "task", "needs_task", "explicit_match", "write_policy", "workflow", "retired_native_alias") if k in result and result[k] is not None}
                if result["route"] != "auto":
                    r = catalog["routes"][result["route"]]
                    result.update(mode=r["mode"], local_fallback=r["reference"])
            elif args.route:
                result = {k: result[k] for k in ("route", "mode", "goal", "local_fallback", "requires_external_skill")}
            if args.omit_task:
                result.pop("task", None)
        print(json.dumps(result, ensure_ascii=False, separators=(",", ":")) if args.compact else json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        print(f"Skill router refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
