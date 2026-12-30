# Host Integration Paths and Verification Limits

This page records paths written by Sadskill's installer and what its local doctor can inspect. It is not a claim that every listed host version has loaded the skill, command, or hook. Host discovery and lifecycle behavior must be verified in the host itself.

## Installer paths

| Integration target | Paths written by `install.sh` | Local evidence |
|---|---|---|
| Claude Code | `~/.claude/skills/sadskill`, `~/.claude/commands/`, `~/.claude/hooks/git-guardrail.sh` | Doctor reports `claude` for the companion skill and all packaged native commands, separately from `claude_hook` for the guardrail and `settings.json`. Skill/command artifacts must be nonempty regular files on non-symlinked installation paths. A benign local hook run is `LOCAL_TEST_PASSED`, not proof Claude Code loaded it. |
| OpenAI Codex | `~/.codex/skills/sadskill`, `~/.codex/prompts/` | Doctor requires a nonempty `SKILL.md` and the unified prompt, all five legacy prompts, and every packaged native adapter. This does not verify host discovery or instruction validity. |
| Cursor | `<target>/.cursor/skills/sadskill`, `<target>/.cursor/rules/sadskill.mdc` | Doctor requires a nonempty skill file and rule for the selected workspace. This does not verify Cursor loaded the rule. |
| Google Antigravity | `~/.gemini/antigravity/skills/sadskill` | Doctor checks for a nonempty `SKILL.md`. This does not verify host discovery. |
| Gemini CLI | `~/.gemini/skills/sadskill` | Doctor checks for a nonempty `SKILL.md`. This does not verify host discovery. |

Windsurf, Roo Code, Cline, web chat, and other environments are not installed or host-tested by this repository's current installer. Do not describe them as supported based only on prompt compatibility.

## Platform support matrix

The unified command and local route catalog are portable content; slash/prompt invocation depends on the host. No external skill installation is required. The Markdown skill instructions are portable content. That does not prove that an agent host discovers the skill, accepts every command, or enforces its safety guidance.

| Surface | Linux | macOS | Windows native | Windows with WSL |
|---|---|---|---|---|
| Markdown skill instructions | Portable content; host behavior is not certified by this repository. | Same limitation. | Same limitation. | Same limitation. |
| Companion installer, doctor, manifest, memory, and CLI | Ubuntu regression coverage; companion code uses Bash and POSIX `fcntl`. | Native macOS Codex installer/restore smoke and memory filesystem/search regressions run in CI; broader CLI/agent lifecycle remains unverified. | Unsupported for native Windows companion tooling. A native CI smoke verifies the project-memory CLI fails closed before creating `.sad/` when its required filesystem primitives are unavailable. | Not yet tested; do not infer support from Linux CI. |
| Bubblewrap sandbox | Linux only; requires `bwrap`. Missing `bwrap` fails closed. | Not supported; Bubblewrap needs Linux namespaces. | Not supported. | Not verified; requires a working Linux `bwrap` inside WSL. |
| Native PostgreSQL RLS fixture | CI runs on Ubuntu; this is fixture evidence only. | Not run. | Not run. | Not run. |

CI retains comprehensive Ubuntu checks and adds native macOS **Codex-only install/restore smoke** and memory filesystem/search regressions, plus Windows **skill-content smoke** and a project-memory CLI fail-closed check. These checks do not establish full installer or host-agent compatibility. End-to-end native agent-host behavior, WSL and broader macOS lifecycle coverage remain open in [issue #12](https://github.com/sadafbabu/sadskill/issues/12).

## Portable evidence helper

The complete skill folder includes `tools/verify-evidence.py`, both when distributed as a skill folder and when copied by the companion installer. Resolve its location relative to the `SKILL.md` loaded by the host; for example, a Codex companion installation places it at `~/.codex/skills/sadskill/tools/verify-evidence.py`. Skill-manager installations may use a different directory.

Invoke the helper with Python and explicitly select the consumer checkout, even if the current directory is elsewhere:

```bash
python3 "$HOME/.codex/skills/sadskill/tools/verify-evidence.py" --project-root "/absolute/path/to/consumer-project" --print-context
```

Replace the example checkout and helper path with their discovered locations. The consumer project needs no Sadskill `scripts/` directory. Python, Git and a readable Git checkout are required for context capture; an unavailable helper or checkout snapshot must be reported as unavailable. Prompt-only hosts can relay these steps but cannot claim execution or verified evidence. See the [evidence protocol](../skills/sadskill/protocols/evidence.md) for recording and retest boundaries.

## Capability boundaries

- **Agent guidance:** Prompt rules can ask an agent to pause or explain a risky command. They cannot technically block the host from running it.
- **Executable hook:** Enforcement exists only when the host supports the hook lifecycle, the hook is registered using that host's accepted schema, and the host actually invokes it. Claude Code's current hook configuration nests command handlers under a matcher group's `hooks` array; see the [official Claude Code hooks reference](https://code.claude.com/docs/en/hooks). A standalone script simulation does not establish host activation.
- **Matcher inspection:** The local doctor accepts only exact `Bash` names/lists for the command guardrail. It normalizes missing, catch-all, multi-tool, and regex matchers to an executable exact `Bash` handler without evaluating host JavaScript regexes in Python. It preserves command arguments through legacy and nested schema migration, retains unrelated matchers/handlers, and removes handler-level `if` filters from the Sadskill guardrail so they cannot narrow its coverage. Any differing owned command text/options, including shell quoting, causes a safe refusal instead of a guessed rewrite.
- **No browser preview:** Source inspection can identify CSS and markup risks but cannot prove rendered layout or visual behavior. Report that evidence as code-level only.
- **No live database:** SQL inspection or a deterministic fixture is not a live migration or production RLS test. Say exactly which one ran.
- **No network:** Local inspection can continue, but dependency advisories and external documentation checks are skipped. Do not call that a complete dependency audit.
- **Sandbox environment:** With Bubblewrap active, `sad sandbox` clears inherited environment variables, sets a temporary `HOME`/`TMPDIR`, hides the host home directory, and leaves only the chosen project writable. Git metadata is read-only by default; linked-worktree metadata is mounted only after its pointers validate. `--allow-git` enables repository metadata writes, while `--allow-unsandboxed` explicitly bypasses sandbox protections. System files remain visible read-only; use `--offline` for network namespace isolation. This is supplemental process isolation, not a complete defense against hostile code.
- **No persistent workspace:** Conversation memory is not durable project storage. Export or save a requested artifact before ending the session.

## Doctor status labels

`python3 scripts/doctor.py --json` reports local path and configuration evidence. The `claude` key describes the companion skill and packaged native commands: `INSTALLED` means all expected local artifacts are present and nonempty, `PARTIAL` means some are missing, empty or unsafe, `NOT_INSTALLED` means none of those artifacts are present, and `UNKNOWN` means local inspection could not complete safely. These statuses do not certify content hashes, a specific installed version, host discovery or activation. User-owned unrelated command files are not counted.

The independent `claude_hook` key uses:

- `NOT_INSTALLED`: the hook script is absent.
- `AVAILABLE`: the hook script exists but is not registered in settings.
- `REGISTERED`: settings reference the hook, but its benign local simulation did not pass or the installed script is missing.
- `LOCAL_TEST_PASSED`: the registered script passed a benign local simulation. This does not show that a host has loaded it.
- `HOST_VERIFIED_ACTIVE`: the local simulation passed and an operator explicitly confirmed activity in the host using `--confirm-active`; the doctor did not observe host events itself. Confirmation cannot override a missing or failing hook.
- `UNKNOWN`: settings could not be parsed safely.

Use `--enable-hooks` and `--disable-hooks` for opt-in registration and ownership-aware removal. Check the host's own hook view or debug log to verify that it loaded the configuration. The Claude Code documentation describes the hook lifecycle and its debug log behavior in the [hooks reference](https://code.claude.com/docs/en/hooks).

## Preview-first contribution and promotion

Start focused task branches from current `main-preview`. Open PRs into `main-preview`; preserve required CI, review-thread resolution, and existing main protection. The CI, CodeQL and native Linux containment workflows run against both preview and main. Verify the actual PR head and then the merged preview commit; passing checks on a different commit do not count. Promote through a separate `main-preview → main` PR only with owner authorization and green gates, unchanged scope, and no unresolved release blocker. Never force-push or bypass a required check. Tagging or publishing a release is separate from a branch promotion. Keep version and release provenance accurate.

## Native Codex discovery smoke (optional, no model call)

Run `python3 scripts/native-codex-smoke.py` with an existing Codex CLI. It installs
only into an isolated temporary HOME/CODEX_HOME, uses the native app-server
`skills/list` RPC, and verifies exactly one enabled Sadskill and the exact
companion prompt file set. No user credentials or model turns are passed.
A missing binary is NOT_EXECUTED; an RPC error is unavailable/failed, not a
successful activation. Actual slash invocation and agent output behavior require
a separate authorized model/host test and are not demonstrated by listing.

Observed 2026-12-29: Codex CLI 0.172.0-alpha.2 (local Linux), one enabled skill,
46 prompt files, Rumble and Execute files present, retired planning files absent.
The no-model smoke passed; debug prompt-input was unavailable (broken pipe),
so actual prompt injection and model behavior remain NOT_EXECUTED.
