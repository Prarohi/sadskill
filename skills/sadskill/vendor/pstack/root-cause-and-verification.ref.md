# Root-cause engineering and verifiable work
Original Sadskill guidance, inspired by [pstack](https://github.com/backnotprop/pstack/tree/dc8edf6e5e0dcff3bfd5ab6e4390916df0ad0c44) (MIT upstream).

1. Understand: state symptom and expected behavior, reproduce with a concrete input, inspect call chain and boundary values. Trace where the wrong state first emerges, not merely where it becomes visible.
2. Discriminate: use a focused test, log, trace or controlled experiment to falsify each plausible cause. Avoid speculative patches; record an explicit blocker if reproduction cannot run.
3. Fix the cause at the strongest appropriate layer (contract, type, invariant, implementation, test). Avoid broad rewrites or masking errors. Preserve unrelated work and use non-overlapping scopes when parallel execution is appropriate and available.
4. Establish a regression test that failed for the right reason, then passes; run relevant compatibility, negative and integration cases. If a full gate is unavailable, state exactly what did not run.
5. Show the work: evidence from observed output and exact source state, not assertions about how an agent worked. Explain meaningful performance results with workload context.
