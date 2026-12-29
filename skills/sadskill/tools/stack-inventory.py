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


def safe_spec(value):
    # Require version-comparator syntax. Never emit URLs, paths, tokens, arbitrary
    # metadata, custom registry strings or unknown package names.
    if isinstance(value, dict):
        if any(k in value for k in ("git", "path", "registry", "branch", "rev", "tag")):
            return "NON_REGISTRY_SPEC_REDACTED"
        value = value.get("version")
    if not isinstance(value, str) or len(value) > 60:
        return "UNKNOWN_OR_REDACTED"
    if re.fullmatch(r"[0-9xX*~^<>=!.,|+ -]+", value) and re.search(r"[0-9xX*]", value):
        return value.strip()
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


def dependencies(mapping, known):
    if not isinstance(mapping, dict):
        return {}, 0
    return ({k: safe_spec(v) for k, v in sorted(mapping.items()) if k in known},
            sum(k not in known for k in mapping))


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
                for field in ("dependencies", "dev-dependencies", "build-dependencies"):
                    values, count = dependencies(data.get(field), known)
                    found[field] = values
                    hidden += count
                runtime = safe_spec((data.get("package") or {}).get("rust-version")) if isinstance(data.get("package"), dict) else "UNKNOWN_OR_REDACTED"
            else:
                project = data.get("project") if isinstance(data.get("project"), dict) else {}
                vals = project.get("dependencies", [])
                found["dependencies"] = {}
                for v in vals if isinstance(vals, list) else []:
                    match = re.match(r"^([A-Za-z0-9_.-]+)\s*(.*)$", v) if isinstance(v, str) else None
                    if match and match.group(1).lower() in known:
                        found["dependencies"][match.group(1).lower()] = safe_spec(match.group(2))
                    else:
                        hidden += 1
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
    result["note"] = "Review each relevant official release/advisory and compatibility path; this inventory never upgrades anything."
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
