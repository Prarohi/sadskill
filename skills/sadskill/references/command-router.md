# Sadskill command families (one portable skill)

The first command is the user's intent, not an independent permission grant. Every command inherits the root's evidence-first brutal-honesty rule: no flattery, hidden failures, inflated ratings or invented results; state actual scope and uncertainty. Use the longest matching command prefix. Spaces/tabs between command words are accepted; a newline after a command starts its task and cannot silently elevate a read-only route. The remaining text is the task; if there is none, use the active conversation and ask only if a consequential decision truly remains. Hosts that do not support slash commands can use the same words in natural language or with the Sadskill skill invocation.

| Invocation after sadskill | Purpose | Execution contract |
|---|---|---|
| idk | User does not know which workflow to choose; inspect intent and choose the least invasive route, making uncertainty explicit | DERIVE; use actual request, no implicit writes |
| auto | Route a clear task across bounded phases and continue authorized work | DERIVE; use actual request, honor existing approvals |
| advice | Explain options, tradeoffs, recommendations and next steps | REVIEW_ONLY |
| advice design | Critique UI structure, hierarchy, design systems, responsive behavior and accessibility | REVIEW_ONLY |
| advice animation | Critique motion purpose, timings, interaction latency and reduced motion | REVIEW_ONLY |
| rumble | Brainstorm freely; synthesize, grill consequential uncertainties, then provide a proportional plan with acceptance checks | PLAN_ONLY; write a plan artifact only if requested |
| execute | Implement the agreed Rumble plan or explicit bounded task after revalidating current context | IMPLEMENT; risky external effects still need approval |
| debug / cleanup / refactor / optimize / test | Engineering: root cause, proven dead weight, boundaries, measurements, regression protection | DERIVE; use intent and scope |
| review / audit / security | Evidence-led diff review, broad assessment, or security audit | REVIEW_ONLY; any requested fix runs in a subsequent authorized phase |
| backend | Data/API/model/schema integrity | DERIVE; migration, payments, secrets and production boundaries gated |
| design / animation / polish / responsive / accessibility | Actual product interface, motion and device/keyboard experience | DERIVE; preserve approved identity and platform behavior |
| update | Research current official docs, dependency/stack and Sadskill freshness; safe plan | REVIEW_ONLY |
| update execute | Implement scoped compatible updates and test under explicit authorization | IMPLEMENT; remote, destructive, production and paid work separately gated |
| compare | Matched comparison of before/after, versions, metrics and tradeoffs | REVIEW_ONLY |
| observe | Investigate scoped existing telemetry; diagnose concrete symptoms | REVIEW_ONLY |
| migrate | Compatibility, data integrity, rollout, backup and rollback | DERIVE; separate approval for risky writes |
| skill eval | Matched behavioral and token evaluation, honest missing metrics | VERIFY_ONLY; no paid or unauthorized model runs |
| rating | Whole product/website, weighted score out of 100 with coverage and confidence | REVIEW_ONLY |
| stress | Bounded synthetic users, real UI/API checks, concurrency and recovery in isolated targets | VERIFY_ONLY; remote load requires explicit scoped approval |
| security fix / security backend | Explicit scoped remediation / read-only backend security assessment | IMPLEMENT / REVIEW_ONLY |
| writing | Voice/style interview, website copy and microcopy audit or scoped rewrite | DERIVE; clarify unresolved style, write only authorized copy; no publication |
| playwright | Real browser CLI, rendered UI/user-flow and regression checks | VERIFY_ONLY; authorized isolated tests and artifacts |
| qa / verify | Independently run explicitly requested checks; no source edits by default | VERIFY_ONLY; temporary test artifacts only where authorized |
| docs / handoff / tracker | Accurate documents, continuation record and atomic issue tracking | DERIVE; external tracker writes only if authorized |
| release | Prepare or verify exact-head release scope and rollback | DERIVE; explicit separate approval for consequential merge/publication/deployment |
| plan / analyze / sec | Legacy planning, read-only analysis and security review routes | DERIVE / REVIEW_ONLY / REVIEW_ONLY; plan, analyze, sec respectively |

Native adapters include `/sadskill-security`, `/sadskill-rating`, `/sadskill-stress`, `/sadskill-advice-design`, `/sadskill-rumble`, and `/sadskill-execute`. All 42 command names have adapters for supported hosts (Codex prompt syntax may be `/prompts:sadskill-security`). Portable `$sadskill rating` and `/sadskill rating` remain equivalent. Legacy plan, analyze, sec and the five sad-* commands retain their original semantics. Use rumble for a brainstorming-to-plan hard stop, execute for the agreed scope. Old preview planning/planning execute spellings are deprecated input aliases only; their native adapters are no longer shipped. The longer phrase advice design must not collapse into design (which can be authorized to write).

## Routing
1. Apply [workflow](../protocols/workflow.md) and [context](../protocols/context.md). Read the current issue/branch, actual baseline, pending work, project instructions, and relevant memory. Don't duplicate verified changes or overwrite uncommitted work.
2. Choose one domain mode and one relevant route from [skill routing](skill-routing.md), loading only the local reference that adds useful detail. For a simple fix, the root workflow is normally enough. For T2, verify risk boundaries and use compact phases, not all skills simultaneously.
3. Advice: use [modes/advice.md](../modes/advice.md). IDK and auto: use [modes/orchestrate.md](../modes/orchestrate.md). Rumble and execute: use [modes/rumble.md](../modes/rumble.md). All other commands follow their existing domain mode with the specific route's method.
4. The bundled read-only helper [tools/skill-router.py](../tools/skill-router.py) returns deterministic command metadata and local reference paths. Example from the containing skill directory: python3 tools/skill-router.py --invocation "/sadskill advice animation checkout". Use --compact with --invocation or --route for minimal local execution metadata. When the original task is already in the current conversation, add --omit-task to avoid echoing the task; prefer passing only a non-sensitive command prefix. The compact result preserves the route, contract, needs-task status, and its local guidance path. Do not load the full inventory into model context. It executes no workflow or external code. Use --route motion or --check for catalog lookup/validation. If Python is unavailable, use this document instead; Sadskill does not depend on it.
5. A missing upstream skill or browser, external account, model, CLI, API or paid service does not block the self-contained local reference. Never silently install, upgrade, spend, claim an external skill ran or override an explicit user constraint.


## Context budget for every command

- Default lean: inspect project instructions and only the nearest relevant symbols, routes, or screenshots; use the compact router and one local reference. Reuse exact-head evidence if still valid. Do not reread unchanged files, duplicate large logs, or request irrelevant upstream skills.
- Escalate from targeted to broader checks based on concrete risk, changed boundaries, failed assertions, missing coverage, or an explicitly exhaustive request. Hard stop for uncertain permissions; never skip a required safety gate or verification just to save tokens.
- Use concise machine summaries (counts, failing test names, path:line and short relevant excerpts), not complete logs by default. Preserve original evidence in authorized artifacts, cite it, and disclose omissions. Report actual observed token or runtime metrics only when measured with the same model, workload and environment.
- For broad rating, audit and stress tasks, use a coverage ledger and compact per-category/scenario results; retain failures and unknowns. Context economy is not permission to reduce promised scope. Use a narrow follow-up for each unresolved item rather than rereading the entire project.
