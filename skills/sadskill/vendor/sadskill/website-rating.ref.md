# Evidence-based product rating (0–100)

Original Sadskill guidance; standards anchors: [WCAG 2.2](https://www.w3.org/TR/WCAG22/), [Core Web Vitals](https://web.dev/articles/vitals), [OWASP ASVS](https://asvs.owasp.org/). Read-only; no code changes, deployment, load testing or account creation. Inspect only authorized environments. Identify exact commit, live URL/build, date, role, device, browser, and actual scope first. Assess public, authenticated, admin and settings flows where available. Separate shipped behavior from repository promises.

## Fixed default weights (sum = 100)

| Category | Weight | Evidence to collect |
|---|---:|---|
| Product value, feature completeness, task success | 12 | Real critical journeys and acceptance criteria; honest empty states |
| UI visual craft, consistency, hierarchy | 10 | Representative screenshots, typography, spacing, design tokens, states |
| UX, information architecture, navigation, copy | 10 | Role-based journeys, error recovery, effort, discoverability |
| Mobile/tablet/desktop responsiveness | 8 | Real viewport/browser checks, orientation, touch, overflow, zoom |
| Motion and interaction | 5 | State transitions, interrupted gestures, latency, reduced motion |
| Accessibility and localization | 8 | Keyboard, contrast, focus, names, screen reader, language and math |
| Performance and efficiency | 10 | Lab measurements vs field metrics, request/bundle budgets, resource use |
| Correctness, reliability, offline/recovery | 10 | Unit/integration/E2E results, failure scenarios, data consistency |
| Security and privacy | 10 | Auth/roles, data access, secret handling, dependencies, scoped negative tests |
| Backend, data and algorithms | 7 | Contracts, transactions, realistic edge cases, measured complexity |
| Architecture, code quality, maintainability | 5 | Boundaries, typing, duplication, dependencies, maintainable tests/docs |
| Operations, QA and release readiness | 5 | Exact-head gates, monitoring, rollback and deployment evidence |

For each category, define applicable checks before rating; use the same criteria before/after. Score each observed check 0 (broken/absent), 25 (major flaws), 50 (functional but material problems), 75 (solid with gaps), or 100 (meets every stated criterion with evidence). Mark blocked or untested checks UNKNOWN; N/A requires reason and is excluded from category weight. Never score an unknown as pass or fail. Category score = mean of verified checks, rounded to one decimal; include verified/total coverage and confidence (high reproducible representative evidence, medium partial, low indirect). No verified checks = UNKNOWN. With full coverage, weighted score = sum(score × weight) / applicable weight; otherwise report observed-only score labeled PROVISIONAL, verified weight/coverage, and missing evidence. For partial categories scale known effective weight by coverage, and report lower/upper bounds treating unseen weight as 0/100 respectively; do not imply a measured exact overall score. Show severity and release blockers independently; critical security, data loss, or core journey failure means NOT RELEASE READY regardless of numeric average. 100 requires complete evidence with no known shortcomings in the scoped rubric, not a subjective perfection claim.

Deliver one table of category /100, weights, coverage, concrete evidence, findings and next step. Rank P0–P3 fixes by actual user impact, effort, risk, and measurable outcome. Include comparison against a verified earlier baseline only when comparable; otherwise explain why not. Never inflate ratings to please the owner or equate automated checks to real user research. Synthetic personas are simulations, not actual human feedback.

For deterministic arithmetic, optionally run `python3 tools/rating-score.py < ledger.json` from the skill directory. Supply a JSON object with scope, blockers (list), and categories keyed by product, visual, ux, responsive, motion, accessibility, performance, reliability, security, backend, architecture, operations. Each category is a nonempty array of planned checks with unique id and score (0/25/50/75/100 + evidence and confidence high/medium/low; UNKNOWN or N/A + reason). Use the same check list across comparable revisions. The helper never independently checks evidence, calls a model, writes, or claims release readiness. The score is only as trustworthy as the evidence; missing categories cannot silently vanish.
