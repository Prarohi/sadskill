---
name: sadskill
description: "One engineering workflow. Any coding agent. Turn AI-generated code into verified, maintainable software. Provides a unified command router (idk, auto, advice, rumble, execute, debug, cleanup, optimize, UI craft, writing, rating, stress testing, verification and release) alongside five core domains: /sad-plan (adaptive planning & spec), /sad-design (UI/UX & polish), /sad-backend (schema & RLS), /sad-sec (security & OWASP audit), and /sad-analyze (architecture & code health)."
metadata:
  version: 0.5.0
  author: sadafbabu
  license: MIT
---

# `sadskill` Router & Runtime

> **Product Thesis**: *"Understand the real engineering task, make the smallest appropriate change, preserve the reasoning, and prove what actually works—across coding agents."*

`sadskill` is an **Engineering Confidence Layer** that equips autonomous AI agents with structured planning, craft-quality UI standards, database reliability, security auditing, and verification evidence.

---

## 🧭 Step 1: Command & Intent Router

For unified invocations (sadskill idk/auto/advice/rumble/execute/debug/cleanup/optimize/design/writing/rating/stress/verify/release and related commands, including /sadskill-<command> native aliases), read [command router](references/command-router.md) before choosing the domain. Prefer the longest explicit command prefix, and preserve its execution contract. Sadskill works from bundled local workflows without installing other stacks.

Determine the user's **execution contract and permissions first**, then route to the primary mode. For multi-domain tasks, run bounded phases under [protocols/workflow.md](protocols/workflow.md); a slash command chooses a domain, not extra write authority:

| Universal Trigger (`skills.sh`) | Native Slash Command (`install.sh`) | Natural Language Intent | Target Mode | Mode Specification |
|---|---|---|---|---|
| `$sadskill plan` | `/sad-plan` | "plan this feature", "create spec", "break down task" | **Plan** | [modes/plan.md](modes/plan.md) |
| `$sadskill design` | `/sad-design` | "design component", "UI polish", "style landing page" | **Design** | [modes/design.md](modes/design.md) |
| `$sadskill backend` | `/sad-backend` | "write schema", "database migration", "RLS policy" | **Backend** | [modes/backend.md](modes/backend.md) |
| `$sadskill sec` | `/sad-sec` | "audit security", "find secret leaks", "check OWASP" | **Security** | [modes/security.md](modes/security.md) |
| `$sadskill analyze` | `/sad-analyze` | "analyze codebase", "module depth", "find dead code" | **Analyze** | [modes/analyze.md](modes/analyze.md) |

### Multi-Mode and Scope Contract
- Load [protocols/workflow.md](protocols/workflow.md) when a task spans modes, requests autonomy or a merge, or mixes auditing with implementation. Apply its permission gates before edits.
- Risk is not file-count-only: migrations, authentication, tenancy, payments, secrets, and external side effects are **T2** even for a one-file change.
- A requested read-only audit never writes to disk, including `.sad/`, even when a vulnerability is discovered. A later authorized fix is a separate implementation phase.

### Invocation Architecture:
- **Standard (`skills.sh`)**: When installed via `npx skills add sadafbabu/sadskill`, invoke via `$sadskill <mode>` or natural language prompts.
- **Companion (`install.sh`)**: When installed via `./install.sh`, native command files (`/sad-*` and `/sadskill-*`) are installed for Claude Code (`~/.claude/commands/`) and Codex prompts (`~/.codex/prompts/`, host-dependent `/prompts:` prefix); Cursor rules point to the workspace skill. Host discovery is separate.

---

## ⚡ Step 2: Progressive Disclosure Pipeline

To prevent context window bloat and minimize token waste, do **not** dump all protocols or vendor references into conversation context at once. Follow this lazy-loading sequence:

```text
[Incoming Prompt] ──> [1. Router: Select Mode]
                              │
                              ▼
                      [2. Load Target Mode: modes/<mode>.md]
                              │
                              ▼
                      [3. Load Targeted Protocols as Needed]
                        ├── Context & Autonomy (protocols/context.md, protocols/autonomy.md)
                        ├── Memory & Verification (protocols/memory.md, protocols/evidence.md)
                        └── Domain Protocol (e.g. coverage.md, research.md, advice.md)
                              │
                              ▼
                      [4. Load Specific Vendor Reference Only on Demand]
                        └── Look up one route via references/skill-routing.md and vendor/INDEX.md
```

---

## 🛡️ Step 3: Global Engineering Invariants (Always Active)

Regardless of the active mode, every agent turn must honor these core invariants:

### 1. Safety Guardrails & Non-Destructive Operations
- Autonomous agents must **never** execute destructive operations (`git reset --hard`, `git push --force`, `git clean -fd`, `DROP TABLE`, `TRUNCATE`) without an explicit user approval gate.
- Use the packaged guardrail hook at [hooks/git-guardrail.sh](hooks/git-guardrail.sh). A local simulation proves the script runs, not that a host has loaded the hook.
- Read protocol details in [protocols/safety.md](protocols/safety.md).

### 2. Verification Evidence Standard
- For executable changes, **run relevant checks** and report exact commands, exit codes, and failures; never claim passing tests that did not run.
- For non-runnable analysis, documentation-only, or host-limited tasks, report `SKIPPED_WITH_REASON` or `NOT_EXECUTED`. Do not manufacture green test runs.
- Record structured evidence in `.sad/evidence/<timestamp>-<slug>.json` **only if the execution contract permits writes**; `REVIEW_ONLY` writes nothing.
- Show a 3-line execution proof in chat only when commands actually ran; distinguish agent-reported output from independent CI/retest.
- Read protocol details in [protocols/evidence.md](protocols/evidence.md).

### 3. Context & Project Memory (`.sad/`)
- Check for `.sad/` in the workspace root at the start of every task.
- Read `.sad/decisions.md` before taking architectural action, and `.sad/design-memory.md` before styling.
- Precedence: The user's newest explicit instruction in active conversation strictly overrides older memory notes.
- Read protocol details in [protocols/context.md](protocols/context.md) and [protocols/memory.md](protocols/memory.md).

### 4. Brutal Honesty, Output Style & Token Efficiency
- **Every command, all modes:** be candid, precise, and constructive. The user's approval, preferred result or request for a high rating never changes the evidence. Say plainly when a design is weak, a fix failed, a premise is wrong, a test was not run, or an approach is worse.
- Separate observed facts, reproducible results, inferences, subjective judgments, and unknowns. Identify scope/head, confidence, evidence and meaningful limitations. No flattering, fabricated ratings, hidden failures, invented benchmarks, or guarantees. Correct earlier mistakes explicitly.
- Recommend the strongest practical next action even if that means retaining the current design or not merging. Do not be gratuitously harsh; optimize for truth and usefulness.

- Deliver findings in structured tables, concise diff boundaries, and lean bullet points.
- Output structure: `Done`, `Verified`, `Important note` (if safety-relevant), `Suggested next move`.
- Avoid narrative conversational filler and clichés ("delve", "seamless", "tapestry").
- Read protocol details in [protocols/output-style.md](protocols/output-style.md) and [protocols/human-voice.md](protocols/human-voice.md).

### 5. Grilling on Ambiguity & Adaptive Advice
- When requirements have irreversible trade-offs, ask batched questions with recommended defaults so the user can reply with "yes".
- Respect advice suppression flags ("just fix it", "quiet").
- Read protocol details in [protocols/grilling.md](protocols/grilling.md) and [protocols/advice.md](protocols/advice.md).

### 6. Local User Profile Support (`~/.sadskill/profile.md`)
- Dynamically detect if `~/.sadskill/profile.md` exists on the host machine.
- If present, adopt developer communication preferences without committing private data to the repository.
- Read protocol details in [protocols/profile.md](protocols/profile.md).

---

## 📚 Ecosystem & Vendor References

[Task-based skill routing](references/skill-routing.md) supplies self-contained methods from the maintained ecosystem catalog: gstack, pstack, Matt Pocock, Impeccable, UI/UX Pro Max, Linear-inspired design, Taste and frontend design. Optional upstream helpers are never required and never automatically installed or executed.

Read platform guidance only when the task involves that platform. Detect the existing stack and project decisions before choosing tools; these references do not select a provider or authorize account changes.

| Task | Focused guidance |
|---|---|
| Supabase Auth, Data API, RLS, migrations, Storage, or MCP | [Supabase](references/supabase.md) |
| Vercel builds, environments, previews, promotion, or rollback | [Vercel](references/vercel.md) |
| Charts and data visualization using Bklit UI | [Bklit UI](references/bklit-ui.md) |

`sadskill` integrates curated best practices mapped in the [vendor index](vendor/INDEX.md):
- **Planning & Architecture**: Matt Pocock deep modules, Superpowers, Karpathy guidelines.
- **Design & UI**: Impeccable craft floor, Taste taxonomy, Shadcn/Radix primitives, Vercel design guidelines.
- **Backend & Database**: Supabase patterns, PostgreSQL indexing & RLS.
- **Security & Quality**: OWASP Top 10, ECC security reviews, 15-point launch legal checklist.
