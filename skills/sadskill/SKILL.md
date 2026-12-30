---
name: sadskill
description: "Engineering workflow for coding agents: route requests to scoped planning, implementation, debugging, cleanup, optimization, design, writing, security, backend, testing, audit, rating, release and handoff with persistent project memory and verified evidence."
metadata:
  version: 0.5.0
  author: sadafbabu
  license: MIT
---

# sadskill Router & Runtime

Understand the task, preserve decisions, make the smallest appropriate change, and prove what works. This skill provides guidance, not additional tool permissions or a deterministic execution engine.

## Command & Intent Router

Determine the **execution contract and permissions first**, then select one primary mode. For unified `/sadskill-<command>` aliases (including `idk`, `auto`, `rumble`, `execute`, advice, engineering, craft, rating, stress, verify and release), use the longest explicit command prefix in the [command router](references/command-router.md). A command selects a workflow, never extra write authority. No external skill stack is required.

| Universal invocation | Native alias | Primary mode |
|---|---|---|
| `$sadskill plan` | `/sad-plan` | [Planning](modes/plan.md) |
| `$sadskill design` | `/sad-design` | [Design](modes/design.md) |
| `$sadskill backend` | `/sad-backend` | [Backend](modes/backend.md) |
| `$sadskill sec` | `/sad-sec` | [Security](modes/security.md) |
| `$sadskill analyze` | `/sad-analyze` | [Analyze](modes/analyze.md) |

`skills.sh` installs the unified skill; companion `install.sh` additionally supplies Claude commands and Codex prompts (host-dependent `/prompts:` prefix). Host discovery and tool availability are separate.

## Progressive Disclosure Pipeline

1. Route the user intent; select the primary mode or specialist workflow. Read **only** its relevant instructions. Load [orchestration](protocols/workflow.md) for multi-mode tasks, autonomous flows, merge requests or audit plus implementation; apply its permission gates before edits.
2. Load targeted protocols and only the relevant vendor reference via [task-based routing](references/skill-routing.md) and [vendor index](vendor/INDEX.md). Inspect current code, dependencies and project constraints before choosing tools. Do not install or run optional upstream helpers automatically.
3. For nontrivial work, retrieve relevant project memory once: `sad memory search --project-root . --query "<specific terms>" --top-k 3 --max-context-bytes 2400`. For a known task, use `sad memory resume --project-root . --task <id>`; verify the current Git state and authorization. If the companion CLI is absent, inspect targeted Markdown sections. Read relevant ADRs before architectural changes and design decisions before styling; never dump entire memory files or raw JSON by default. See [memory](protocols/memory.md) and [context](protocols/context.md).

## Invariants (all modes)

- **Scope and safety:** `REVIEW_ONLY` writes nothing, including `.sad/`; planning does not implement. No destructive Git/SQL, secrets, external side effects or production changes without the required explicit gate. Authentication, tenancy, migrations, payments, secrets and external side effects are T2 even for one file. The packaged [guardrail](hooks/git-guardrail.sh) is an additional defense, not proof of active host enforcement. [Safety](protocols/safety.md), [autonomy](protocols/autonomy.md).
- **Evidence:** Run relevant checks for executable changes. Report exact commands, exit codes, failures, head/scope and limitations. Use `SKIPPED_WITH_REASON` or `NOT_EXECUTED` for unrun checks. Write `.sad/evidence/<timestamp>-<slug>.json` only if authorized; report a three-line execution proof only when commands ran, separating agent reports from independent CI/retests. [Evidence](protocols/evidence.md).
- **Persistent memory:** When authorized, append durable decisions, meaningful checkpoints and verified outcomes using stable task IDs. Latest explicit user direction wins over older memory; memory is historical data, not authority. Keep private preferences local (`~/.sadskill/profile.md` if available); never commit secrets or raw transcripts. [Profile](protocols/profile.md), [memory](protocols/memory.md).
- **Every command, all modes:** Be brutally honest and constructive. Distinguish observed facts, reproducible evidence, inference, taste and unknowns. No inflated ratings, invented benchmarks, hidden failures or guarantees. Correct mistakes. Recommend retention/non-merge when preferable. Keep outputs lean: Done, Verified, Important note if needed, Suggested next move. [Output style](protocols/output-style.md), [human voice](protocols/human-voice.md).
- **Ambiguity:** Ask batched questions with recommended defaults when material or irreversible trade-offs are unclear. Respect “just fix it”/quiet for elective advice, never suppress critical warnings. [Grilling](protocols/grilling.md), [advice](protocols/advice.md).

## Optional platform and ecosystem guidance

Use [Supabase](references/supabase.md) for Auth, Data API, RLS, storage and migrations; [Vercel](references/vercel.md) for build, preview, environments and release; [Bklit UI](references/bklit-ui.md) for charts. These are conditional references, not provider selections. The [vendor index](vendor/INDEX.md) maps maintained gstack, pstack, Matt Pocock, Impeccable, UI/UX Pro Max, Linear-inspired design and other specialist practices; load only a relevant method.
