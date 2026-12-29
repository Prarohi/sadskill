# Sadskill Auto-Update & Version Lifecycle

> Opt-in discovery, transactional updates, compatible attested automatic updates, version pinning and recovery.

## Status and scope

This document describes the updater interface and safety contract. It does not by itself provide an updater. Only run a command below when `scripts/sadskill-update.py` exists in the checkout you are using; `install.sh --update`, `install.sh --restore`, `scripts/check-update.py`, and an assumed `skills update` subcommand are not Sadskill interfaces.

Update authorization must be explicit. A one-time opt-in scheduler command may authorize future compatible attested stable releases; a check or plan must not modify installed files. An updater must identify the owning installer, verify the release and archive, preserve each exact destination before replacement, and leave enough journal data to recover an interrupted update. It must refuse ambiguous ownership or untrusted artifacts.

## Ownership boundaries

| Surface | Owner | Safe boundary |
|---|---|---|
| Skill package and vendored sources | Sadskill repository and the installation method selected by the user | Keep version selection explicit. Do not assume a third-party package manager has a particular update command or semantics. |
| Companion commands, prompts, and hooks | Sadskill installer manifest | Update only destinations recorded as Sadskill-owned; refuse user-modified files unless the exact current contents are backed up first. |
| Claude Code hook registration | `scripts/doctor.py` | `--enable-hooks` registers the hook; `--disable-hooks` removes only Sadskill-owned entries. A local script simulation does not prove the host loaded or invoked it. |
| Project memory (`.sad/`) | Project Git repository | Never modify it as a side effect of updating installed skill files. |

## Updater workflow

The following commands are available only in a checkout that contains `scripts/sadskill-update.py`:

```bash
python3 scripts/sadskill-update.py check
python3 scripts/sadskill-update.py plan --json
python3 scripts/sadskill-update.py apply --json
python3 scripts/sadskill-update.py rollback --json
```

`check` reports release availability and the trust level of the downloaded metadata. `plan` describes exact source files and destinations and performs no filesystem writes. `apply` is an explicit mutation and must verify the archive, check destination ownership, back up exact paths, write a recovery journal before changes, and report whether artifact trust came only from HTTPS transport or also matched a published source checksum. A checksum published beside the archive is not an authenticated publisher signature.

On a user modification, the updater refuses by default. A force option is acceptable only when it preserves the exact current content before replacement and reports the conflict. A malformed release identity, checksum, archive, ownership record, or recovery journal must fail closed.

## Automatic updates: opt in once, fail closed

From a reviewed Sadskill checkout that includes the `auto` command, discovery is always available without modifying the installation:

```bash
python3 scripts/sadskill-update.py auto --dry-run --json
```

For an **installer-managed stable installation**, opt in by explicitly running or scheduling the following command with absolute, locally trusted executable and checkout paths (replace examples with your own):

```bash
/path/to/python3 /path/to/reviewed-sadskill/scripts/sadskill-update.py auto --gh-path /path/to/trusted/gh --json
```

Use your existing local scheduler, for example a daily job at a time when agent hosts are not in use. The installer does **not** silently register background tasks, install GitHub CLI, change your account, download executable verifiers or run a paid service. Remove the scheduled command to opt out. A user-managed `gh` supporting artifact attestation verification is required; older versions fail closed. The reviewed checkout/updater itself is not self-replaced. No real live attested release is claimed until the release process has generated and independently verified one.

`auto` automatically discovers latest stable, skips older/equal versions, and refuses unknown/mixed, prerelease, draft, pinned or beta installations, forced/adopted ownership, legacy archives without verified checksums, and breaking compatibility boundaries (minor changes under major 0; major changes thereafter). It verifies the exact named archive and `SOURCE_COMMIT.txt` using the current GitHub attestation API and the explicitly trusted local GitHub CLI, enforcing the canonical repository, release signer workflow, source `refs/heads/main`, exact source SHA and GitHub-hosted runner. The same verified archive bytes go into the existing journaled transaction; no downloaded code executes. An attestation authenticates build provenance, not independent source review or guaranteed safety.

A new command topology, removed installed skill file, cursor rule regeneration, modified installed file, unsafe path or open recovery journal requires a reviewed installer/manual workflow instead of a misleading partial automatic upgrade. New files inside an existing verified skill tree can be installed transactionally; native prompt additions or removals are not silently inferred. The local updater does not alter a project's dependencies, databases, `.sad/` memory, auth credentials or external-manager installations. For skill-only installations managed by another host/registry, use its explicitly approved update mechanism; this updater never takes over ownership.

A nonzero exit is a failure/refusal, not success. Inspect `status` or `history`; after an interrupted apply use `rollback`, don't force or endlessly retry. The existing manual apply path has its own verification policy; `auto` requires the stronger provenance gate regardless of whether a source checksum is present. No automatic release publication, tag creation, vendored-source refresh or PR merge is authorized.

## Version selection and CI

For repeatable environments, pin the repository to a reviewed commit or release tag using the installation method actually present in the project. Do not claim that CI checks evidence or a certified manifest unless the workflow at `.github/workflows/ci.yml` runs those checks. Workflow runs must be associated with the exact commit SHA under review; a successful run from an earlier head does not verify a later change. [GitHub documents that workflow runs use the workflow and commit associated with the triggering event.](https://docs.github.com/en/actions/concepts/workflows-and-actions/workflows)

## Recovery

Use the updater's `rollback` command only when its journal contains exact destination-to-backup mappings and each backup verifies. Recovery must restore the original manifest and install state from their saved copies. Before a forced rollback overwrites post-update edits, it must save and verify those current edits in a conflict backup. It must refuse older or ambiguous journals instead of guessing from filenames.

The updater does not run downloaded code. Host health checks are separate from the update transaction, and their reports must distinguish local tests from host-confirmed activation. For Claude Code hook lifecycle and configuration, follow the [official hooks reference](https://code.claude.com/docs/en/hooks).
