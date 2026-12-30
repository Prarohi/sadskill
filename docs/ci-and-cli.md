# Sadskill CI and CLI: developer reference

## CI versus CLI

**Continuous Integration (CI)** runs automated checks on pushes and pull
requests. Sadskill's GitHub Actions workflow is
[.github/workflows/ci.yml](../.github/workflows/ci.yml).
CI passing indicates these **specific checks at the checked commit** passed,
not that a model agent is better or that production behavior is guaranteed.

**Command-Line Interface (CLI)** is the local `bin/sad` executable.
It offers `sad doctor`, `sad verify`, `sad guard`, `sad memory`,
`sad bench`, `sad init` and `sad sandbox`.

## Required checks on protected main and main-preview

- `Verify sadskill (Node 20)`: Python regression tests (including CLI, workflow
  and safety checks), separately discovered skill-contract tests, evidence /
  installer verification, and offline benchmark fixture contracts.
- `Verify sadskill (Node 22)`: same checks with a second Node version,
  including `skills` package single-skill discovery.
- `Native PostgreSQL RLS`: real PostgreSQL policy tests and negative control
  proving disabled RLS fails.
- `Native Linux Bubblewrap containment`: actual Linux filesystem, credential
  and network isolation negative controls.
- `CodeQL`: required Python security analysis; green upload is not a guarantee
  that all findings are resolved.

The owner also requires relevant native macOS install/memory, Windows
compatibility and CLI initialization checks to pass on the exact integration
head; unavailable runners or skipped tests are not evidence of a pass.

The workflow grants only `contents: read`, pins GitHub Actions to immutable
commits, bounds the main verification job to 30 minutes and the RLS job to 10
minutes, and cancels superseded runs for **the same** PR/branch. It does not
cancel another PR's independent checks.

Run the closest verification locally before pushing:

```bash
python3 -m unittest discover -s tests -v
python3 -m unittest discover -s tests/skill-contract -p 'test_*.py' -v
python3 scripts/verify.py
python3 benchmarks/runner.py
```

The `tests/skill-contract` directory is intentionally discovered separately:
the standard `unittest discover -s tests` scan does not reliably descend into
a hyphenated, non-package directory.

## Using the CLI safely

```bash
./bin/sad --help
./bin/sad doctor
./bin/sad verify --all
./bin/sad memory search --project-root . --query "auth rotation" --top-k 3 --max-context-bytes 2400
./bin/sad memory resume --project-root . --task ISSUE-123
./bin/sad guard 'git reset --hard HEAD~1'
./bin/sad bench --provider mock --condition sadskill --task C1-01
./bin/sad bench --provider codex --condition sadskill --task C1-01
```

**Memory context:** Search uses local Unicode-aware lexical matching, defaults to a bounded 2,400-byte Markdown excerpt, and does not write files. Exact-task resume reads the latest saved checkpoint, even after compaction. Full JSON is opt-in diagnostic output, not a prompt budget. The byte cap is not a model-token measurement. See the [memory protocol](../skills/sadskill/protocols/memory.md).

**Critical benchmark limitation:** `--provider mock` deliberately creates
simulated fixture solutions. They are **not actual model tests** and carry no
measured agent token savings. `--provider codex/claude/gemini` currently fails
closed without a working real-agent adapter. CI green, mock fixture passing,
and static contract passing are distinct from empirical superiority.

**Critical security limitation:** `sad guard` is a defense-in-depth lexical
filter, not a complete shell or SQL security boundary. Always rely on host
permissions, sandboxing and explicit consent for potentially destructive
operations.

## Updater artifact integrity

`sadskill-update.py check` reports whether the selected release has a
`SHA256SUMS.txt` asset. `plan` and `apply` fail closed when the checksum is
missing, malformed, or does not contain the exact archive name. For a legacy
release without a checksum, obtain its exact archive SHA-256 from an
independent trusted source and pass it as `--expected-sha256` to that one
`plan` or `apply` invocation. The updater verifies the fetched archive against
it and labels the result `EXTERNAL_CHECKSUM_MATCHED`; the digest is not saved.
A malformed or mismatched published checksum still refuses the operation. A
checksum match is integrity evidence, not independent publisher
authentication.

## How to merge responsibly

Use a stable base and correct stacked order. Integrate through protected
`main-preview`, verify its merge result, then promote reviewed scope to
protected `main` through a separate PR. Require current-head CI, documented
diff review, resolved conversations and intact branch protection. Under the
owner policy effective 2026-12-29 independent GitHub approval is recommended,
not mandatory in this repository. Do not bypass branch protection or claim
an unrun check or absent approval passed.

If your GitHub connector cannot update the ruleset, do not alter the branch
through an alternate destructive ref operation. Explain the permissions
blocker and keep the PR reviewable.

## Pinned web installer: intentionally breaking security change

The former scripts/web-install.sh fetched a mutable main branch archive and
executed it without integrity checking. That behavior is now refused.
Both the exact 40-character commit SHA and a trusted, independently verified
archive SHA-256 digest are mandatory before any download or execution.

Run the script from an inspected checkout, or verify the bootstrap script
separately before using it. The following command requires real values:

```bash
bash scripts/web-install.sh --commit YOUR_40_HEX_COMMIT --sha256 YOUR_64_HEX_ARCHIVE_DIGEST -- --agent codex
```

The archive is fetched via HTTPS from the pinned codeload commit. The script
checks SHA-256 before unpacking, rejects traversal, duplicate paths, links,
special files, excessive size/count/depth, and executes the installer only
after these checks. Its code is not a substitute for a *trusted digest
distribution channel*. Do NOT calculate the checksum from the same untrusted
download and claim that this independently authenticates the release.

Tests: tests/test_web_install_security.py runs offline with a fake downloader.
Until signed/published release digests and comprehensive platform checks are
complete, issue #10 remains open. Independent security review remains
recommended; do not conflate code review with authenticated artifacts.

## Release CI/CD and version automation

Every protected Node 20/22 CI run verifies version consistency using
`python3 scripts/release_gate.py check`: `VERSION`, skill frontmatter,
README, `plugin.json`, CLI banner and CHANGELOG must agree. CodeQL also runs
weekly; Dependabot proposes GitHub Actions updates for review.

The manually dispatched [draft-release workflow](../.github/workflows/release.yml)
checks every protected-main status (including CodeQL and Bubblewrap) plus the
native macOS/Windows and CodeQL analysis jobs at the exact tag commit. It then
requires an existing matching tag and dated changelog, builds reproducible
archives and SHA256SUMS, verifies publisher attestations for the exact reviewed source, and creates a **draft only**. A maintainer must publish
any release manually.

See [Release Process](release-process.md) for the promotion sequence, current
published-versus-source version distinction, and existing v0.4.0 draft warning.
