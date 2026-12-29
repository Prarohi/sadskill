# sadskill — unified command router

Requested invocation and scope: $ARGUMENTS

Locate the actual installed or project-vendored skill (./skills/sadskill/SKILL.md, ~/.claude/skills/sadskill/SKILL.md, or the host's configured skill directory). Read SKILL.md and references/command-router.md relative to that skill. Select the longest matching command prefix; if unspecified or unknown use IDK and derive the safe route from actual user intent. Read one relevant local route; don't auto-install external skill packs. The canonical skill and current user/host permissions control execution; advice/review/audit are read-only, planning stops before edits, and planning execute implements only the authorized task. Never infer release authorization.

Report evidence and meaningful gaps candidly; never hide failures, inflate ratings, or claim unrun tests.
