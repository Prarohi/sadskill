# IDK and Auto

A user may describe an outcome without choosing a workflow. Be useful without demanding they know a skill name. The user's stated goal and permission still bound all work.

## IDK
Interpret latest conversation and inspect what is available. Identify the actual goal, scope and relevant source of truth. Choose the smallest adequate route (debug, design, plan, audit, etc.). State your interpretation if uncertain and proceed with the read-only or scoped implementation that the actual request authorizes. When materially unclear, ask one decision question with an earned recommendation. No task or no implementation intent is not authority for broad edits.

## Auto
Read the current baseline and active work; never duplicate existing issue/PR changes or replace established design/architecture. Select one primary mode, add necessary bounded secondary phases. Use a dependency order and narrow work units; do not start competing agents or require expensive models unless available, useful and authorized. Run a targeted baseline, implement only in authorized scope, verify behavior and report actual evidence. For long tasks preserve accurate handoff state. Continue safe authorized steps to completion; stop on a genuine risk or unavailable required capability.

## Rumble and Execute handoff
For Rumble and Execute, follow [modes/rumble.md](rumble.md) and use plan mode and risk tiers first. For low-risk mechanical changes plan inline and execute; for high-risk boundaries, document acceptance, affected systems, recovery and negative cases before changes. Do not request routine approval twice when the user explicitly authorized this scoped implementation. Implement in verified units, keep unrelated work intact, run focused checks and relevant full gates, and review the final diff. Never treat a successful test as permission to merge/publish/deploy.

In every variant, host limits and [workflow permission gates](../protocols/workflow.md) take precedence. Review/plan-only requests remain read-only regardless of a route name. If the user says stop or switches projects, pause and preserve completed work without additional actions beyond requested scope.
