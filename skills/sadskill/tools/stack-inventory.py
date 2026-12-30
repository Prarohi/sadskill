#!/usr/bin/env python3
"""Read-only local stack and source-freshness inventory (no model or network).

Reports safe declared versions of recognized packages and markers only. It
does not resolve installed/latest versions, inspect secrets, run package
managers, connect to databases, or change a project.
"""
import argparse
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import sys

try:
    import tomllib
except ImportError:
    tomllib = None

SKILL = Path(__file__).resolve().parents[1]
MAX_BYTES = 1024 * 1024
KNOWN_JS = {
    "react", "react-dom", "next", "vite", "typescript", "vue", "nuxt",
    "svelte", "@sveltejs/kit", "astro", "@supabase/supabase-js", "wrangler",
    "@cloudflare/workers-types", "hono", "express", "pg", "drizzle-orm",
    "prisma", "@prisma/client", "tailwindcss", "motion", "framer-motion",
    "@playwright/test", "vitest", "eslint", "zod", "electron", "@tauri-apps/api",
}
KNOWN_RUST = {"tokio", "serde", "wasm-bindgen", "tauri", "axum", "sqlx",
              "reqwest", "actix-web", "winit", "egui", "wgpu", "clap"}
KNOWN_PY = {"django", "fastapi", "flask", "pydantic", "sqlalchemy", "psycopg", "pytest", "uvicorn"}
LOCKS = ("package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb",
         "Cargo.lock", "uv.lock", "poetry.lock", "Pipfile.lock")
MARKERS = ("wrangler.toml", "wrangler.json", "wrangler.jsonc", "supabase/config.toml",
           "supabase/config.jsonc", "supabase/migrations", "prisma/schema.prisma",
           "Dockerfile", "compose.yaml", "docker-compose.yml", "rust-toolchain.toml",
           "go.mod", "go.sum", "Gemfile", "pom.xml", "build.gradle",
           "requirements.txt", "Pipfile", "uv.toml", ".python-version", ".node-version")
DOCS = {
    "javascript": ["https://docs.npmjs.com/cli/commands/npm-ci/", "https://docs.npmjs.com/cli/commands/npm-outdated/"],
    "rust": ["https://doc.rust-lang.org/stable/cargo/commands/cargo-update.html"],
    "python": ["https://packaging.python.org/en/latest/"],
    "react": ["https://react.dev/versions", "https://react.dev/blog"],
    "next": ["https://nextjs.org/docs/app/guides/upgrading"],
    "supabase": ["https://supabase.com/docs/guides/local-development/database-migrations",
                 "https://supabase.com/docs/guides/deployment/managing-environments"],
    "cloudflare": ["https://developers.cloudflare.com/workers/configuration/compatibility-dates/"],
    "postgres": ["https://www.postgresql.org/docs/current/", "https://www.postgresql.org/support/versioning/"],
}

_SAFE_PRERELEASE_RE = re.compile(
    r"(?<=[0-9])(?:-(?:alpha|beta|rc|canary|next|dev|pre|nightly)(?:\.[0-9]+)*"
    r"|\.?[ab][0-9]+|\.?rc[0-9]+|\.(?:dev|post)[0-9]+)",
    re.IGNORECASE,
)
_PEP508_REQ_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9_.-]*)(?:\s*\[[^\]]*\])?\s*(.*)$")


def safe_spec(value):
    # Require version-comparator syntax. Never emit URLs, paths, tokens, arbitrary
    # metadata, custom registry strings or unknown package names.
    if isinstance(value, dict):
        if any(k in value for k in ("git", "path", "registry", "branch", "rev", "tag")):
            return "NON_REGISTRY_SPEC_REDACTED"
        if value.get("workspace") is True and "version" not in value:
            return "WORKSPACE_INHERITED"
        value = value.get("version")
    if not isinstance(value, str) or len(value) > 60:
        return "UNKNOWN_OR_REDACTED"
    cleaned = value.strip()
    if not cleaned:
        return "UNSPECIFIED"
    # + introduces unrestricted SemVer/PEP 440 build/local metadata,
    # including all-numeric identifiers that may be private.
    if "+" in cleaned:
        return "NONSTANDARD_SPEC_REDACTED"
    normalized = _SAFE_PRERELEASE_RE.sub("", cleaned)
    if re.fullmatch(r"[0-9xX*~^<>=!.,|+ -]+", normalized) and re.search(r"[0-9xX*]", normalized):
        return cleaned
    return "NONSTANDARD_SPEC_REDACTED"


def safe_marker(root, rel):
    current = root
    for part in Path(rel).parts:
        current = current / part
        if current.is_symlink():
            return False
    return current.exists()


def safe_read(root, name):
    path = root / name
    if not safe_marker(root, name):
        return None
    try:
        fd = os.open(path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as f:
            mode = os.fstat(f.fileno())
            if not stat.S_ISREG(mode.st_mode) or mode.st_nlink != 1 or mode.st_size > MAX_BYTES:
                raise ValueError("not a bounded independent regular file")
            data = f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError("manifest exceeds limit")
        return data.decode("utf-8")
    except OSError as exc:
        raise ValueError("manifest unavailable or unsafe") from exc


def dependencies(mapping, known, workspace_deps=None):
    if not isinstance(mapping, dict):
        return {}, 0
    workspace_deps = workspace_deps if isinstance(workspace_deps, dict) else {}
    resolved = {}
    hidden = 0
    for k, v in sorted(mapping.items()):
        if k not in known:
            hidden += 1
            continue
        if isinstance(v, dict) and v.get("workspace") is True and "version" not in v and k in workspace_deps:
            resolved[k] = safe_spec(workspace_deps[k])
        else:
            resolved[k] = safe_spec(v)
    return resolved, hidden


def _record_constraint(found, pkg, value):
    """Keep a stable string schema without silently choosing among distinct specs."""
    if pkg in found and found[pkg] != value:
        found[pkg] = "MULTIPLE_DECLARED_CONSTRAINTS"
    else:
        found[pkg] = value


def _parse_pep508_list(items, known):
    found = {}
    hidden = 0
    if not isinstance(items, list):
        return found, hidden
    for raw_item in items:
        if not isinstance(raw_item, str):
            continue
        no_marker = raw_item.split(";", 1)[0].strip()
        if not no_marker:
            continue
        if "@" in no_marker:
            head = no_marker.split("@", 1)[0].strip()
            match = _PEP508_REQ_RE.match(head)
            if match:
                pkg = re.sub(r"[-_.]+", "-", match.group(1)).lower()
                if pkg in known:
                    _record_constraint(found, pkg, "NON_REGISTRY_SPEC_REDACTED")
                    continue
            hidden += 1
            continue
        match = _PEP508_REQ_RE.match(no_marker)
        if match:
            pkg = re.sub(r"[-_.]+", "-", match.group(1)).lower()
            if pkg in known:
                _record_constraint(found, pkg, safe_spec(match.group(2)))
                continue
        hidden += 1
    return found, hidden


def inventory(root):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project root must be an existing directory")
    result = {"project": str(root), "mode": "OFFLINE_DECLARATIONS_ONLY",
              "ecosystems": {}, "lockfile_markers": [p for p in LOCKS if safe_marker(root, p)],
              "config_markers": [p for p in MARKERS if safe_marker(root, p)],
              "unavailable": [], "latest_versions": "NOT_CHECKED",
              "installed_versions": "NOT_CHECKED", "hosted_database": "NOT_ACCESSED"}
    stack = set()
    for name, key, known in (("package.json", "javascript", KNOWN_JS),
                              ("Cargo.toml", "rust", KNOWN_RUST),
                              ("pyproject.toml", "python", KNOWN_PY)):
        if not safe_marker(root, name):
            if (root / name).is_symlink():
                result["unavailable"].append(name + ": symlink refused")
            continue
        try:
            raw = safe_read(root, name)
            if name.endswith(".toml") and tomllib is None:
                raise ValueError("TOML parser unavailable")
            data = json.loads(raw) if name.endswith(".json") else tomllib.loads(raw)
            if not isinstance(data, dict):
                raise ValueError("not an object")
            found, hidden = {}, 0
            if key == "javascript":
                for field in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                    values, count = dependencies(data.get(field), known)
                    found[field] = values
                    hidden += count
                runtime = safe_spec((data.get("engines") or {}).get("node")) if isinstance(data.get("engines"), dict) else "UNKNOWN_OR_REDACTED"
            elif key == "rust":
                workspace = data.get("workspace") if isinstance(data.get("workspace"), dict) else {}
                ws_deps = workspace.get("dependencies") if isinstance(workspace.get("dependencies"), dict) else {}
                for field in ("dependencies", "dev-dependencies", "build-dependencies"):
                    values, count = dependencies(data.get(field), known, workspace_deps=ws_deps)
                    found[field] = values
                    hidden += count
                if ws_deps:
                    values, count = dependencies(ws_deps, known)
                    found["workspace.dependencies"] = values
                    hidden += count
                pkg_section = data.get("package") if isinstance(data.get("package"), dict) else {}
                ws_pkg = workspace.get("package") if isinstance(workspace.get("package"), dict) else {}
                rust_ver = pkg_section.get("rust-version")
                if rust_ver is None or (isinstance(rust_ver, dict) and rust_ver.get("workspace") is True):
                    rust_ver = ws_pkg.get("rust-version", rust_ver)
                runtime = safe_spec(rust_ver)
            else:
                project = data.get("project") if isinstance(data.get("project"), dict) else {}
                deps, count = _parse_pep508_list(project.get("dependencies", []), known)
                found["dependencies"] = deps
                hidden += count
                opt_deps = project.get("optional-dependencies")
                if isinstance(opt_deps, dict):
                    opt_found = {}
                    for group_items in opt_deps.values():
                        g_deps, g_hidden = _parse_pep508_list(group_items, known)
                        for pkg, value in g_deps.items():
                            _record_constraint(opt_found, pkg, value)
                        hidden += g_hidden
                    if opt_found:
                        found["optional-dependencies"] = dict(sorted(opt_found.items()))
                dep_groups = data.get("dependency-groups")
                if isinstance(dep_groups, dict):
                    grp_found = {}
                    for group_items in dep_groups.values():
                        g_deps, g_hidden = _parse_pep508_list(group_items, known)
                        for pkg, value in g_deps.items():
                            _record_constraint(grp_found, pkg, value)
                        hidden += g_hidden
                    if grp_found:
                        found["dependency-groups"] = dict(sorted(grp_found.items()))
                runtime = safe_spec(project.get("requires-python"))
            result["ecosystems"][key] = {"manifest": name, "declared": found,
                                         "other_dependency_count": hidden, "runtime_constraint": runtime}
            stack.add(key)
            for group in found.values():
                if "react" in group: stack.add("react")
                if "next" in group: stack.add("next")
                if "@supabase/supabase-js" in group: stack.add("supabase")
                if "pg" in group or "psycopg" in group or "sqlx" in group: stack.add("postgres")
                if "wrangler" in group: stack.add("cloudflare")
        except (OSError, ValueError, TypeError, UnicodeError, AttributeError):
            result["unavailable"].append(name + ": unreadable or invalid")
    if any(p.startswith("wrangler.") for p in result["config_markers"]):
        stack.add("cloudflare")
    if any(p.startswith("supabase/") for p in result["config_markers"]):
        stack.update(("supabase", "postgres"))
    result["official_doc_anchors"] = {k: DOCS[k] for k in sorted(stack)}
    result["note"] = "Review each relevant official release/advisory and compatibility path; MULTIPLE_DECLARED_CONSTRAINTS signals distinct declarations to inspect locally; this inventory never upgrades anything."
    return result


def freshness(today=None):
    today = today or datetime.now(timezone.utc).date()
    data = json.loads((SKILL / "references/skill-stack-catalog.json").read_text())
    snapshot = date.fromisoformat(data["snapshot_date"])
    age = (today-snapshot).days
    return {"snapshot_date": snapshot.isoformat(), "age_days": age,
            "sources": len(data["sources"]), "status": "RESEARCH_NEEDED" if age < 0 or age > 30 else "SNAPSHOT_ONLY",
            "upstream_versions": "NOT_CHECKED", "note": "Even a recent snapshot does not prove current upstream state."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default=".")
    parser.add_argument("--freshness", action="store_true", help="Check bundled source snapshot age, not live upstream")
    args = parser.parse_args()
    try:
        print(json.dumps(freshness() if args.freshness else inventory(args.project), indent=2))
    except (OSError, ValueError, TypeError) as exc:
        print("Inventory refused: invalid project or snapshot", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
