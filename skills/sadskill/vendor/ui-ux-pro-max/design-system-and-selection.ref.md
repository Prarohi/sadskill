# Task-led design system and implementation decisions
Original Sadskill guidance, inspired by [UI/UX Pro Max](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill/tree/c5bf3c9af7498dd38ffc0cf74b3c244208d42ea6) (MIT upstream). No external dataset or generated design tokens are bundled.

- Establish audience, user goal, platform, current design system, information density and most important action. Choose layout, hierarchy, patterns and states from those needs, not a generic template.
- Existing approved colors, type, branding, semantics and interaction rules win. For a new product propose the smallest coherent system: semantic tokens, type scale, spacing, radius, elevation, component roles and responsive behavior. Avoid copying another brand.
- For a complex tool use progressive disclosure, calm secondary navigation, meaningful empty/loading/error states, predictable primary actions and touch-safe controls. For dashboards label metric scopes, units, missing data and next action. Avoid fake data.
- Evaluate mobile, tablet, desktop and actual breakpoint edges; test long labels, multilingual text, keyboard, reduced motion and contrast. Optimize assets and render performance only after profiling.
- If optional installed UI/UX Pro Max search tools exist, use them to generate candidates, not overwrite approved tokens or install packages. Sadskill's local design mode, craft floor and this reference work without them.
