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

    def test_pep508_extras_markers_optional_and_dependency_groups(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "pyproject.toml").write_text(
                '[project]\n'
                'name = "demo"\n'
                'requires-python = ">=3.11"\n'
                'dependencies = [\n'
                '  "fastapi[standard]>=0.115.0",\n'
                '  "uvicorn[standard]>=0.30.0",\n'
                '  "psycopg[binary]>=3.2.0",\n'
                '  "pydantic>=2.0.0a1,<3.0; python_version >= \'3.10\'",\n'
                '  "SQLAlchemy",\n'
                '  "django[argon2] @ https://token@private.example/django.whl",\n'
                ']\n'
                '[project.optional-dependencies]\n'
                'dev = ["pytest>=8.0", "internal-secret-helper>=1.0"]\n'
                '[dependency-groups]\n'
                'test = [{include-group = "dev"}, "pytest>=8.3"]\n',
                encoding="utf-8",
            )
            result = inventory.inventory(p)
            py = result["ecosystems"]["python"]
            deps = py["declared"]["dependencies"]
            self.assertEqual(deps["fastapi"], ">=0.115.0")
            self.assertEqual(deps["uvicorn"], ">=0.30.0")
            self.assertEqual(deps["psycopg"], ">=3.2.0")
            self.assertEqual(deps["pydantic"], ">=2.0.0a1,<3.0")
            self.assertEqual(deps["sqlalchemy"], "UNSPECIFIED")
            self.assertEqual(deps["django"], "NON_REGISTRY_SPEC_REDACTED")
            self.assertEqual(py["declared"]["optional-dependencies"]["pytest"], ">=8.0")
            self.assertEqual(py["declared"]["dependency-groups"]["pytest"], ">=8.3")
            self.assertEqual(py["other_dependency_count"], 1)
            self.assertIn("postgres", result["official_doc_anchors"])
            serialized = json.dumps(result).lower()
            self.assertNotIn("token", serialized)
            self.assertNotIn("private.example", serialized)
            self.assertNotIn("internal-secret-helper", serialized)

    def test_cargo_workspace_dependencies_and_inheritance(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "Cargo.toml").write_text(
                '[workspace]\n'
                'members = ["crates/api"]\n'
                '[workspace.package]\n'
                'rust-version = "1.82"\n'
                '[workspace.dependencies]\n'
                'tokio = { version = "1.40", features = ["full"] }\n'
                'sqlx = "0.8"\n'
                'reqwest = { git = "https://secret@example.com/reqwest.git" }\n'
                '[dependencies]\n'
                'tokio = { workspace = true }\n'
                'axum = { workspace = true }\n'
                'reqwest = { workspace = true }\n',
                encoding="utf-8",
            )
            result = inventory.inventory(p)
            rust = result["ecosystems"]["rust"]
            self.assertEqual(rust["runtime_constraint"], "1.82")
            self.assertEqual(rust["declared"]["dependencies"]["tokio"], "1.40")
            self.assertEqual(rust["declared"]["dependencies"]["axum"], "WORKSPACE_INHERITED")
            self.assertEqual(rust["declared"]["dependencies"]["reqwest"], "NON_REGISTRY_SPEC_REDACTED")
            self.assertEqual(rust["declared"]["workspace.dependencies"]["sqlx"], "0.8")
            self.assertIn("postgres", result["official_doc_anchors"])
            self.assertNotIn("secret", json.dumps(result).lower())

    def test_semver_prereleases_allowed_but_arbitrary_tags_redacted(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "package.json").write_text(json.dumps({
                "dependencies": {
                    "react": "^19.0.0-rc.1",
                    "next": "15.2.0-canary.10",
                    "tailwindcss": "^4.0.0-beta.5",
                    "vite": "6.0.0-secret-token",
                    "hono": "4.0.0+internalbuild",
                }
            }), encoding="utf-8")
            result = inventory.inventory(p)
            deps = result["ecosystems"]["javascript"]["declared"]["dependencies"]
            self.assertEqual(deps["react"], "^19.0.0-rc.1")
            self.assertEqual(deps["next"], "15.2.0-canary.10")
            self.assertEqual(deps["tailwindcss"], "^4.0.0-beta.5")
            self.assertEqual(deps["vite"], "NONSTANDARD_SPEC_REDACTED")
            self.assertEqual(deps["hono"], "NONSTANDARD_SPEC_REDACTED")
            serialized = json.dumps(result).lower()
            self.assertNotIn("secret-token", serialized)
            self.assertNotIn("internalbuild", serialized)

    def test_python_constraint_collisions_remain_explicit_without_private_group_names(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "pyproject.toml").write_text(
                '[project]\ndependencies=["pytest>=7","pytest<9; python_version < \'3.12\'","uvicorn>=1","uvicorn>=1"]\n'
                '[project.optional-dependencies]\nprivate_test=["pytest>=8"]\nprivate_dev=["pytest @ https://private.example/token"]\n'
                '[dependency-groups]\nfirst=["pytest>=9"]\nsecond=["pytest>=9"]\n',
                encoding="utf-8")
            result = inventory.inventory(p)
            declared = result["ecosystems"]["python"]["declared"]
            self.assertEqual(declared["dependencies"]["pytest"], "MULTIPLE_DECLARED_CONSTRAINTS")
            self.assertEqual(declared["dependencies"]["uvicorn"], ">=1")
            self.assertEqual(declared["optional-dependencies"]["pytest"], "MULTIPLE_DECLARED_CONSTRAINTS")
            self.assertEqual(declared["dependency-groups"]["pytest"], ">=9")
            serialized = json.dumps(result)
            self.assertNotIn("private_test", serialized)
            self.assertNotIn("private_dev", serialized)
            self.assertNotIn("private.example", serialized)

    def test_numeric_build_metadata_is_not_emitted(self):
        self.assertEqual(inventory.safe_spec("4.0.0+1234567890123456"), "NONSTANDARD_SPEC_REDACTED")
        self.assertEqual(inventory.safe_spec("1.2.3rc1+123"), "NONSTANDARD_SPEC_REDACTED")

    def test_explicit_cargo_rust_version_inheritance(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "Cargo.toml").write_text(
                '[package]\nname="demo"\nrust-version.workspace=true\n'
                '[workspace.package]\nrust-version="1.82"\n', encoding="utf-8")
            result = inventory.inventory(p)
            self.assertEqual(result["ecosystems"]["rust"]["runtime_constraint"], "1.82")
            (p / "Cargo.toml").write_text(
                '[package]\nname="demo"\nrust-version.workspace=true\n', encoding="utf-8")
            self.assertEqual(inventory.inventory(p)["ecosystems"]["rust"]["runtime_constraint"], "WORKSPACE_INHERITED")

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
