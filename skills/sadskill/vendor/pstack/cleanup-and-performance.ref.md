# Codebase cleanup and optimization
Original Sadskill guidance, inspired by [pstack principles and benchmark guidance](https://github.com/backnotprop/pstack/tree/dc8edf6e5e0dcff3bfd5ab6e4390916df0ad0c44).

## Cleanup and refactor
- Establish the boundary: tracked source, generated files, framework entrypoints, public exports, dynamic imports, CSS selectors, routes, config, assets and tests. Search actual consumers before labeling code dead.
- Choose simplification that reduces reader load and maintenance risk. Remove proven duplication/dead code; prefer a small deep abstraction only after multiple genuine consumers require it.
- Preserve public contracts. Migrate callers in verifiable batches, run tests, then remove the old path; avoid deleting user data, shared artifacts, history, backups or untracked work. Never apply broad destructive commands as cleanup.
- Record before/after size or complexity only where meaningful. A smaller line count is not a success metric when behavior or accessibility regresses.

## Optimize
- Define the user-visible problem, workload, baseline, measurement method and validity limits. Use representative inputs, warm/cold distinctions, device constraints, repeated runs, variance and comparable environment.
- Profile the bottleneck: network, DB plan/query count, serialization, CPU/rendering, memory, cache or build. Improve one measured limiter at a time. Keep correctness, durability, privacy and accessibility constraints.
- Report absolute before/after values, sample count, uncertainty, tradeoffs and end-to-end effect; do not claim speedup from an isolated ideal microbenchmark or a changed test workload. No measurement means a hypothesis, not a verified performance win.
