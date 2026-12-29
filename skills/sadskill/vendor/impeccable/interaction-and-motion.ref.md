# Interaction, animation and responsive craft
Original Sadskill guidance informed by [Impeccable](https://github.com/pbakaus/impeccable/tree/98b3a9d307d5e2477bac5fba66b557c8728bf3ad) (current upstream Apache-2.0; local guidance independently authored).

- Refine existing design unless redesign was requested. Make controls clearer and better placed, not just rounder or more decorative. Each task state needs an unmistakable primary action, subordinate alternatives and discoverable features.
- Define the motion job: feedback, continuity, hierarchy, orientation or deliberate transition. Remove ornamental bounce, repeated entry effects and interactions delayed for animation. Preserve intentional instant actions.
- Reuse duration/easing tokens; for new controls use short purpose-driven transitions as a starting point, not universal mandates. Prefer performant properties; no layout shifts, blocking input, stale animation races or unwanted smooth-scrolling conflicts. Rapid repeat/reversal must settle in the latest correct state.
- Treat pointer focus, selected, pressed and hover states separately from accessible keyboard focus. Remove accidental double halos only; keep visible focus-visible, forced-colors behavior and focus return. Test mouse, touch, keyboard and reduced motion.
- Responsive: mobile-first task placement, tablet-specific useful layouts, desktop readable density; check safe areas, orientation, zoom, keyboard, long labels and actual viewport overflow. Allow accessible scroll fallback instead of hiding controls.
- Evidence: capture before/after rendered states and timings where measured. Distinguish source inspection, emulation and physical hardware.
