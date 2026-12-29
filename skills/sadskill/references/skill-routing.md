# Self-contained skill stack routing

Sadskill's root, modes and neutralized local references are sufficient for the engineering workflows; external stacks are not dependencies and need not be installed. Their catalog supplies provenance and optional specialist entrypoints, not instructions to execute them.

## Picking a method

| Work | Primary local guidance | Optional upstream inspiration |
|---|---|---|
| Unfamiliar code, debugging | [Root cause and verification](../vendor/pstack/root-cause-and-verification.ref.md) | pstack how/why, Matt Pocock diagnosing-bugs |
| Spec, architecture, implementation | [Spec and deep modules](../vendor/mattpocock/spec-and-diagnosis.ref.md), [TDD](../vendor/mattpocock/tdd.ref.md) | Matt Pocock to-spec, implement, tdd; gstack plan-eng-review; pstack architect |
| Cleanup, refactor, optimize | [Cleanup & performance](../vendor/pstack/cleanup-and-performance.ref.md) | pstack unslop/benchmark-checklist, gstack complexity-killer |
| Review, QA, docs, handoff, release | [Review & delivery](../vendor/gstack/engineering-review-and-delivery.ref.md) | gstack review/browse/build-check; Matt Pocock code-review/handoff |
| Design, visual hierarchy, polish | [Design-system decisions](../vendor/ui-ux-pro-max/design-system-and-selection.ref.md), [Craft floor](../vendor/impeccable/craft-floor.ref.md) | Impeccable, UI/UX Pro Max, Taste, Anthropic frontend-design |
| Motion, responsive, interactions | [Interaction and motion](../vendor/impeccable/interaction-and-motion.ref.md) | gstack design-motion, Impeccable |
| Calm developer tools or dense product UI | [Linear product and interface](../vendor/linear/product-and-interface.ref.md) | Linear-inspired references, not mandatory skin |
| Accessibility | [Accessibility debugging](../vendor/modern-web/a11y-debugging.ref.md) | WCAG 2.2 and installed Impeccable if relevant |
| Security/backend | [Defensive assessment](../vendor/strix/security-assessment.ref.md), [API security](../vendor/owasp/api-security.ref.md), [RLS and migrations](../vendor/supabase/rls-and-migrations.ref.md) | Strix and Trail of Bits as optional authorized sources, OWASP ASVS, provider docs and real-role tests |
| Current docs or dependency/Sadskill update | [Safe stack update](../vendor/sadskill/current-stack-update.ref.md) | Official release docs and advisories; verify latest compatibility and test |
| Compare versions or quality | [Matched comparison](../vendor/sadskill/baseline-comparison.ref.md) | Same workload and rubric, regression gates |
| Observe/diagnose telemetry | [Observability](../vendor/sadskill/observability-and-diagnosis.ref.md) | Addy Osmani, Sentry, OpenTelemetry |
| Safe migration/deprecation | [Migration](../vendor/sadskill/migration-and-deprecation.ref.md) | Expand, verify, contract, rollback |
| Skill behavior evaluation | [Skill evaluation](../vendor/sadskill/skill-evaluation.ref.md) | Superpowers, OpenAI/Sentry skill creation, existing benchmark harness |
| React/Next.js optimize or refactor | [React performance](../vendor/sadskill/react-perf-composition.ref.md) | Vercel, version-aware and measured |
| Postgres/Supabase optimize or backend | [Postgres diagnostics](../vendor/sadskill/postgres-diagnostics.ref.md) | Supabase official guidance, real-role verification |
| Cloudflare/edge runtime | [Edge performance](../vendor/sadskill/edge-runtime-performance.ref.md) | Cloudflare official guidance and actual runtime quotas |
| Website writing, brand voice, localized microcopy | [Writing and microcopy](../vendor/sadskill/writing-and-microcopy.ref.md) | Matt Pocock grill-me, Marketing Skills and Humanizer; official content design guidance |
| Playwright CLI or runner | [Playwright CLI QA](../vendor/sadskill/playwright-cli-qa.ref.md) | Microsoft Playwright CLI, existing runner, scoped sessions |
| Browser QA / responsive | [Browser QA evidence](../vendor/sadskill/browser-qa-evidence.ref.md) | Playwright and semantic snapshots, no sandbox bypass |
| Animation/polish | [Motion craft](../vendor/sadskill/motion-craft-and-interruption.ref.md) | Emil Kowalski and Vercel, intentional and interruptible motion |
| Whole-site rating /100 | [Rating rubric](../vendor/sadskill/website-rating.ref.md) | WCAG, Web Vitals, ASVS; evidence and confidence |
| Stress, synthetic users and resilience | [Bounded stress workflow](../vendor/sadskill/synthetic-user-stress.ref.md) | Playwright and local k6; explicit load boundaries |
| Issues, acceptance & milestones | [Linear issue workflow](../vendor/linear/linear-issue-workflow.ref.md) | Existing GitHub/Linear/local tracker, never assume a subscription |

When a broad command (optimize, backend, refactor, design, animation, QA, responsive) encounters a verified stack or symptom, select the matching specialist route above instead of blindly loading generic and specialist references together. The helper accepts --route react-performance, postgres-performance, edge-runtime, browser-verification or motion-review. Read one relevant reference initially; add a second only if a specific gap requires it. No hard dependency on another skill. Preserve previously approved branding, stack and tool choices. For narrow tasks skip the catalog. For cross-domain phases pass only outcome, paths, tests, constraints and remaining risk.

## Research and maintenance

- Source inventory: [skill-stack-catalog.json](skill-stack-catalog.json) records observed upstream repository paths, exact commit, verified repo license metadata and selected routes. All discovered paths across the pinned source catalog are inventory, not installed or independently tested skills. Some are fixtures, mirrored host adapters or experimental entries; only pinned paths selected in a route are candidates.
- Resolve installed names in the actual host; if a path or capability has changed, use the self-contained local guidance. A pinned snapshot does not prove a newer installation compatible. A missing license is link-only, not permission to redistribute.
- Refresh intentionally: review upstream changes/versions and license separately; pin the reviewed commit, compare old/new route names, update original guidance only where it improves an observable result, update manifest hashes and run tests. Do not download or execute upstream scripts automatically or transfer private project memory to third-party services. Avoid bulk copying and prompt conflicts.
- Compare real quality with same-task/baseline evidence; no token-saving or performance guarantees from this catalog. Keep the root skill small and leave full inventories off the default prompt.

### Current first-party reference anchors (verified 2026-12-29)
- [WCAG 2.2](https://www.w3.org/TR/WCAG22/) — exact conformance requirements; 24px minimum target with exceptions, 44px preferred primary touch targets, focus not obscured, reduced-motion considerations.
- [Core Web Vitals](https://web.dev/articles/vitals) — LCP, INP and CLS; field and lab evidence are different.
- [OWASP Top 10](https://owasp.org/projects/top-ten/) — current web risk categories, not complete security coverage; add threat modeling and API/role tests. [OWASP ASVS](https://asvs.owasp.org/) supplies testable control requirements.
- [OpenTelemetry](https://opentelemetry.io/docs/) — trace/metric/log based profiling and diagnostics; instrument existing stack with scoped data.
- [Agent Skills specification](https://agentskills.io/specification) — portable single SKILL.md, progressive disclosure, validate host capabilities.
