# Security review and protected merge checklist

## Current policy (owner decision, 2026-12-29)

Independent human review is recommended when available, especially for security and release changes, but is not a mandatory code-merge gate in this owner-maintained repository. An AI review, CodeQL analysis or self-review is not independent human GitHub approval; report actual evidence and limitations. This policy does not change permissions or review rules for projects using Sadskill.

1. Review the scoped diff and reproduce relevant failure/negative controls. Preserve contributor history.
2. Integrate into protected `main-preview` through the normal PR path after all required exact-head checks and resolved conversations. Verify the merge result; resolve security and release blockers before promotion.
3. Promote only through a separate protected PR from `main-preview` to `main` and recheck the actual resulting head.
4. Do not directly push protected branches, bypass or disable rules, or fabricate reviews. Release publication is a separate decision; trusted artifact signature/digest and provenance verification remain required for automatic updates.

- For any separately authorized release preparation, verify the exact protected-main tag, trusted artifact provenance, and [draft release process](release-process.md); do not publish automatically.

## Security review topics

- Installer symlink and parent traversal checks, backups and user-file preservation
- Force restore, clean backups, uninstall purge and failed/partial rollback
- Manifest destination ownership, Cursor workspace path containment and hashes
- Git guardrail wrapper/subshell/alias bypasses and false positives
- SQL guard edge cases and native PostgreSQL RLS negative control
- Evidence retest path/recipe restrictions and honest benchmark metrics
- Vendored reference integrity, attribution and upstream license checks
- Native macOS smoke, Windows support limits and exact-head CI
- CodeQL findings (triage alerts: passing upload alone is not a clean security verdict)

## Historical context

The 2026-10-29 audit recorded missing eligible reviewer approval on PR #4/#9 under the then-current policy. The owner subsequently changed the code-review policy on 2026-12-29. Historical audit evidence and unverified tests remain historical; this change does not retroactively create approvals.
