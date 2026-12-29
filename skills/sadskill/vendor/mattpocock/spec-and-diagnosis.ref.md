# Contract-first specs, diagnosis and deep modules
Original Sadskill guidance, inspired by [Matt Pocock's engineering skills](https://github.com/mattpocock/skills/tree/558baad362af1352fb24c7998d758ba15ed8d581) (MIT upstream).

- Ask the one question that resolves material ambiguity; otherwise use a sensible reversible default and make it explicit.
- Specify behavior and domain vocabulary before solution. Include acceptance criteria, boundaries, what must not change, error states and testable examples. Split tickets by independently deliverable outcome, not layer-by-layer boilerplate.
- Prefer deep modules with stable narrow interfaces, domain types that prevent invalid states, and tests through realistic boundaries. Preserve caller behavior; distinguish implementation detail from public contract.
- Debug by establishing a failing reproduction and progressively narrowing inputs to the first incorrect invariant. Verify the fix then remove temporary instrumentation.
- Review against originating spec independently of style/architecture: did it solve the task, and did it preserve surrounding behavior? Missing evidence is a blocker, not a passing grade.
