# Engineering review, QA, delivery and handoff
Original Sadskill guidance, inspired by [gstack](https://github.com/garrytan/gstack/tree/9bceba9f04e897dfdb61251ef4aa19e97024be86) (MIT upstream). This is a self-contained reference, not a copy or a replacement installer.

- Before implementation: locate the current branch, goal, acceptance criteria, active changes and relevant checks. For high-impact changes, review architecture, data flow, failure/recovery and test plan.
- Review the actual diff against its base and requirement. Prioritize correctness, authorization/data loss, regression, maintainability and UX. Report an exact reproduction and confidence; distinguish a verified defect from a suggestion. Review-only never mutates.
- QA the real entry point and representative workflow: normal, empty/loading, error, boundary, recovery and permission states. For UI, record rendered views at narrow, tablet and desktop widths; test keyboard and touch/pointer separately. If browser or device isn't available, label the limitation.
- Before delivery: reconcile exact head, checks and release environment; rerun gates after material changes, inspect flakiness without weakening assertions, record artifact identity and rollback. A PR passing CI is not authority to merge, publish or deploy.
- Handoff: outcome, baseline/head, exact changed scope, commands/results, excluded tests, unresolved risks, issue/PR links, decisions and next action. Keep it concise and durable if writing is authorized.
- Optional installed gstack helpers may be used if discovered and compatible. Names change: do not fabricate old qa/design-review entrypoints or execute installation/ship/deploy scripts merely because a reference mentions them. Local QA and review work without gstack.
