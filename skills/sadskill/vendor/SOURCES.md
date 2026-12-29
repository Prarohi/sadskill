# Vendor Sources & Upstream Attribution

All vendored reference documents in `skills/sadskill/vendor/` are curated adaptations of open-source engineering standards, design systems, and agent best practices.

| Vendor / Project | Upstream URL | Author / Organization | License | Vendored Reference File |
|---|---|---|---|---|
| **Matt Pocock Skills** | https://github.com/mattpocock/skills | Matt Pocock | MIT | `mattpocock/*.ref.md` |
| **Superpowers** | https://github.com/obra/superpowers | Jesse Vincent (@obra) | MIT | `superpowers/*.ref.md` |
| **Karpathy Skills** | https://github.com/multica-ai/andrej-karpathy-skills | multica-ai / Andrej Karpathy | MIT | `karpathy/guidelines.ref.md` |
| **Humanizer** | https://github.com/blader/humanizer | blader | MIT | `humanizer/humanizer-core.ref.md` |
| **Attention Span** | https://github.com/alexgreensh/attention-span | Alex Greenspan | MIT | `attention-span/attention-span.ref.md` |
| **Impeccable** | https://github.com/pbakaus/impeccable | Paul Bakaus | MIT | `impeccable/*.ref.md` |
| **Taste Skill** | https://github.com/Leonxlnx/taste-skill | Leonxlnx | MIT | `taste/taste-vocabulary.ref.md` |
| **shadcn/ui** | https://github.com/shadcn-ui/ui | shadcn | MIT | `shadcn/component-patterns.ref.md` |
| **Vercel Agent Skills** | https://github.com/vercel-labs/agent-skills | Vercel Labs | Apache-2.0 | `vercel/*.ref.md` |
| **Anthropic Skills** | https://github.com/anthropics/skills | Anthropic | Apache-2.0 | `anthropic/frontend-design.ref.md` |
| **Supabase Agent Skills** | https://github.com/supabase/agent-skills | Supabase | Apache-2.0 | `supabase/*.ref.md` |
| **OWASP Guides** | https://owasp.org | OWASP Foundation | CC-BY-SA 4.0 | `owasp/*.ref.md` |
| **ECC Skills** | https://github.com/everything-computer | ECC Community | MIT | `ecc/*.ref.md` |
| **Animation Skills** | Community motion guides | Animation Community | MIT | `animation/*.ref.md` |
| **Modern Web Guidance** | Web standards guides | Modern Web Community | MIT | `modern-web/*.ref.md` |
| **Marketing Skills** | https://github.com/coreyhaines31/marketingskills | Corey Haines | MIT | `marketing/landing-page-copy.ref.md` |
| **Cloudflare Skills** | https://github.com/cloudflare/skills | Cloudflare | MIT / Apache-2.0 | `cloudflare/edge-workers-d1.ref.md` |
| **Linear Skills** | OpenAI Skills catalog | OpenAI / Linear | MIT | `linear/linear-issue-workflow.ref.md` |
| **iOS Simulator Skill** | https://github.com/conorluddy/ios-simulator-skill | Conor Luddy | MIT | `ios/ios-simulator.ref.md` |
| **Waza** | https://github.com/tw93/Waza | tw93 | MIT | `waza/craftsmanship.ref.md` |
| **Claude-Octopus** | https://github.com/nyldn/claude-octopus | nyldn | MIT | `octopus/*.ref.md` |
| **Addy Osmani Skills** | https://github.com/addyosmani/agent-skills | Addy Osmani | Apache-2.0 | `addyosmani/*.ref.md` |
| **Integralist Skills** | https://github.com/Integralist/agent-skills | Integralist | Apache-2.0 | `integralist/*.ref.md` |
| **gstack** | https://github.com/garrytan/gstack | Garry Tan | MIT upstream; original Sadskill guidance | gstack/*.ref.md |
| **pstack** | https://github.com/backnotprop/pstack | Poteto | MIT upstream; original Sadskill guidance | pstack/*.ref.md |
| **UI/UX Pro Max** | https://github.com/nextlevelbuilder/ui-ux-pro-max-skill | Next Level Builder | MIT upstream; original Sadskill guidance | ui-ux-pro-max/*.ref.md |
| **Linear-inspired principles** | https://github.com/tylergibbs1/linearprincipals | Independent community | MIT upstream; original Sadskill guidance | linear/product-and-interface.ref.md |

## Pinned skill catalog (2026-12-29)

See [the source inventory](../references/skill-stack-catalog.json) for exact repository snapshots, observed paths and licenses. New local reference notes are independently authored under Sadskill's MIT license, not copied upstream source. The current Impeccable upstream snapshot is Apache-2.0; the older MIT entry describes an unpinned historical reference and is not a statement of the current license. The separate ui-layouts Linear skill and upstream sets without verified repo-level licenses are link-only; no code, assets or full skill text is redistributed from those sources. The catalog does not authorize installation or tool execution.

- **Strix**: https://github.com/usestrix/strix (Apache-2.0 upstream); **Trail of Bits**: https://github.com/trailofbits/skills (CC-BY-SA-4.0, link-only). The local strix note is original MIT-licensed defensive guidance, not a copy of external attack playbooks.

### Original Sadskill rating and stress guidance

The two local references under sadskill/ are MIT-licensed original guidance, informed by the linked official WCAG, Web Vitals, OWASP ASVS, Playwright and Grafana k6 documentation, not redistributed source files.

## Additional verified upstream research (2026-12-29)

The new original references under sadskill/ are informed by the pinned Superpowers, Vercel Agent Skills, Addy Osmani, OpenAI Skills, Cloudflare, Supabase, Sentry, Emil Kowalski, Agent Browser and Caveman inventories. Exact commit and repo-level license evidence are in the [catalog](../references/skill-stack-catalog.json). OpenAI Skills and Vercel Agent Skills have no verified repo-level license in the snapshot and are link-only. Addy Osmani current snapshot reports MIT; historical references may cite an older license. No external code, full prompt text, paid tool or sandbox-bypass instruction is bundled or executed.

- [Microsoft Playwright CLI](https://github.com/microsoft/playwright-cli), Apache-2.0 upstream, exact 030f1f2d2e9462631507ec8a4957d79d5f9ae5c5. Original local notes only; tool installation is optional and requires authorized scope.

- [Marketing Skills](https://github.com/coreyhaines31/marketingskills) and [Humanizer](https://github.com/blader/humanizer), MIT upstream, exact catalog snapshots. Original writing and microcopy guidance also informed by Matt Pocock grill-me, GOV.UK and Microsoft content design; no full upstream text redistributed.
