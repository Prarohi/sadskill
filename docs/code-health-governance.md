# Maintained code-health guard

The code-health guard is a deterministic, read-only repository check. It turns
the [analysis mode](../skills/sadskill/modes/analyze.md) length heuristic into a
bounded gate **for Sadskill's maintained source**, without pretending a line
count proves architecture quality.

From the repository root, with Git and Python 3.11+:

```bash
python3 skills/sadskill/tools/code-health.py --project-root .
python3 skills/sadskill/tools/code-health.py --project-root . --json
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -p 'test_code_health_guard.py' -v
```

The full existing unittest discovery also discovers this test. No dependency,
install, hook, protected CI configuration, or release workflow is changed by
this guard.

## Enforced rules

- Inventory the explicit Git worktree root: tracked paths, including tracked but
  ignored files, plus non-ignored untracked paths. Scope is first-party
  `.py`, `.sh` (case-insensitive suffixes) and files under top-level `bin/`, including packaged tool/hook
  copies. Exclusions are explicit paths in the tool: tests, fixtures, vendored
  references, and private runtime `.sad/`. It does not traverse submodules.
- Maximum **500 physical lines** by default, counted with Python's
  `str.splitlines()` (including blank and comment lines). The tracked
  [baseline](../code-health-baseline.json) freezes seven existing oversized
  paths at their measured source sizes at commit `32617b7e`. A legacy path may
  shrink but cannot exceed its frozen cap. A new or renamed path cannot inherit
  a legacy cap. Delete a stale cap only in an explicitly reviewed change.
  Stage tracked-file deletions/renames before the local check so the Git
  inventory is consistent. Git fsmonitor and untracked-cache features are
  disabled for the read-only inventory commands.
- Malformed, duplicate-key or unsafe baseline paths, out-of-scope exceptions,
  symlinks, hard-linked files (the opened regular file must have link count 1),
  missing/unreadable/non-regular source files, over-budget text reads,
  invalid UTF-8 and invalid Python syntax fail closed. POSIX reads use
  directory descriptors and no-follow flags where available. Both source and
  baseline reads verify regular-file type and link count on the opened file
  descriptor before reading; the portable fallback is not an adversarial
  concurrent-filesystem sandbox.
- Functions over 100 physical lines or 15 AST branch-node proxies are **advisory**.
  These counts are intentionally not cyclomatic complexity, lint, dependency
  analysis or quality scores. They identify candidates for human review, not
  proof of God files or justification for superficial splitting.

## Feature seams and regressions

When a feature adds genuinely distinct responsibilities, put each cohesive
responsibility behind an explicit interface rather than sharing internals
through a sprawling central file. Prefer deep modules with small interfaces,
and keep coherent internals together. Do not split a file mechanically to pass
the size limit, move first-party runtime code into excluded paths, reset the
baseline, or replace tested behavior with shortcuts.

Measure the actual failure first; add a focused negative regression and a
positive control, preserve public interfaces and existing safety tests, and
verify the affected entry point. Split security/installer/updater/memory
modules only in coordinated, separately verified changes. For import cycles
or layer violations, first inventory real static and dynamic dependency edges;
then enforce declared boundaries and flag newly introduced cycles. Do not
claim that this initial size guard performs import-graph or native lint checks.

The baseline is an explicit checked-in debt ceiling, not proof of prior
correctness. There is no automatic rebaseline. Raising it requires an owner-
reviewed reason, scope and evidence. **A same-PR deliberate edit of both the
baseline and its test can still evade the present check**, and a previously
oversized path may regrow to its existing cap. A later coordinated base-aware
CI rule must compare the proposal with the trusted base, prevent unapproved cap
changes or regression after shrinkage, and run appropriate pinned native lints
without modifying protected workflows incidentally. See [tracker #17](https://github.com/sadafbabu/sadskill/issues/17).

This check does not make every downstream project adopt Sadskill's file limits.
For an authorized project, inventory its own stack, generated/test/vendor
scope, existing lints and architecture boundaries first; agree a repo-tracked
policy and actual CI/test gate before enforcing it. Never automatically
install dependencies, edit another project's workflow, or assume a passing
Sadskill check is a passing project check.
