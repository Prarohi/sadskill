#!/usr/bin/env bash
# sadskill installer: multi-agent installation and companion script (v0.3.0)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SADSKILL_VERSION="$(<"${SCRIPT_DIR}/VERSION")"
TARGET_AGENT="auto"
TARGET_DIR="${PWD}"
TARGET_DIR_EXPLICIT="false"
NO_BACKUP="false"
DRY_RUN="false"
MANIFEST_FILE="${HOME}/.sadskill/install-manifest.json"
INSTALL_ARGUMENTS=("$@")

show_help() {
  local exit_code="${1:-0}"
  cat << 'EOF'
Usage: ./install.sh [options]

Options:
  -a, --agent <name>     Target agent: auto, codex, claude, cursor, antigravity, gemini, all (default: auto)
  -t, --target <dir>     Target project directory for Cursor installation (default: current working dir)
      --no-backup        Overwrite existing installations without creating .bak timestamp archives
      --dry-run          Preview proposed installation changes without writing files
  -h, --help             Show this help message and exit

Primary Recommended Installation (Universal):
  npx skills add sadafbabu/sadskill
EOF
  exit "$exit_code"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      show_help 0
      ;;
    -a|--agent)
      if [[ $# -lt 2 || "$2" =~ ^- ]]; then
        echo "Error: --agent requires a value." >&2
        show_help 2
      fi
      TARGET_AGENT="$2"
      shift 2
      ;;
    -t|--target)
      if [[ $# -lt 2 || "$2" =~ ^- ]]; then
        echo "Error: --target requires a value." >&2
        show_help 2
      fi
      TARGET_DIR="$2"
      TARGET_DIR_EXPLICIT="true"
      shift 2
      ;;
    --no-backup)
      NO_BACKUP="true"
      shift
      ;;
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    auto|codex|claude|cursor|antigravity|gemini|all)
      TARGET_AGENT="$1"
      shift
      ;;
    *)
      echo "Error: Unknown argument: $1" >&2
      show_help 2
      ;;
  esac
done

echo "=== Installing sadskill (v${SADSKILL_VERSION}) ==="

assert_no_symlink_chain() {
  local current="$1"
  local stop="$2"
  while [[ -n "$current" && "$current" != "/" && "$current" != "." ]]; do
    if [[ -L "$current" ]]; then
      echo "ERROR: refusing symlinked install target or ancestor: $current" >&2
      return 78
    fi
    if [[ "$current" == "$stop" ]]; then return 0; fi
    current="$(dirname -- "$current")"
  done
  echo "ERROR: installation destination outside expected root: $1" >&2
  return 78
}
assert_no_symlink_chain "${HOME}/.sadskill" "$HOME"

if [[ "$DRY_RUN" == "true" ]]; then
  echo "   [DRY-RUN MODE] No filesystem modifications will be made."
fi

if [[ "$DRY_RUN" == "true" ]]; then
  python3 "${SCRIPT_DIR}/scripts/manifest.py" validate --manifest "$MANIFEST_FILE" --target "$TARGET_DIR" --dry-run
elif [[ -z "${SADSKILL_INSTALL_LOCK_FD:-}" ]]; then
  # One lock spans file replacement and every ledger write in the child.
  exec python3 "${SCRIPT_DIR}/scripts/manifest.py" install --manifest "$MANIFEST_FILE" --target "$TARGET_DIR" -- "${INSTALL_ARGUMENTS[@]}"
else
  python3 "${SCRIPT_DIR}/scripts/manifest.py" validate --manifest "$MANIFEST_FILE" --target "$TARGET_DIR"
fi

# Generate collision-safe backup paths with PID and timestamp
make_backup_path() {
  local target="$1"
  local ts
  ts="$(date +%Y%m%d%H%M%S)_$$"
  local bak="${target}.bak.${ts}"
  while [[ -e "$bak" || -L "$bak" ]]; do
    bak="${target}.bak.${ts}_${RANDOM}"
  done
  echo "$bak"
}

# Manifest tracker using robust python helper
record_manifest_entry() {
  local agent="$1"
  local dest="$2"
  local backup_path="${3:-}"

  if [[ "$DRY_RUN" == "true" ]]; then
    echo "   [DRY-RUN MANIFEST] Would record: agent=${agent}, dest=${dest}, backup=${backup_path}"
    return 0
  fi

  if ! python3 "${SCRIPT_DIR}/scripts/manifest.py" record \
    --manifest "$MANIFEST_FILE" \
    --agent "$agent" \
    --destination "$dest" \
    --backup "$backup_path" \
    --target "$TARGET_DIR"; then
    echo "Error: Failed to record manifest entry for destination: $dest" >&2
    exit 1
  fi
}

backup_and_install_skill() {
  local agent="$1"
  local dest="$2"
  local backup_dest=""
  assert_no_symlink_chain "$dest" "${3:-$HOME}"

  if [[ -d "$dest" ]]; then
    if [[ "$NO_BACKUP" == "true" ]]; then
      if [[ "$DRY_RUN" != "true" ]]; then
        rm -rf "$dest"
      else
        echo "   [DRY-RUN] Would remove existing: ${dest}"
      fi
    else
      local backup
      backup="$(make_backup_path "$dest")"
      echo "   [INFO] Preserving existing installation at ${backup}"
      if [[ "$DRY_RUN" != "true" ]]; then
        mv "$dest" "$backup"
      fi
      backup_dest="$backup"
    fi
  fi

  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "$(dirname "$dest")"
    cp -r "${SCRIPT_DIR}/skills/sadskill" "$dest"
  else
    echo "   [DRY-RUN] Would copy skill to ${dest}"
  fi
  record_manifest_entry "$agent" "$dest" "$backup_dest"
}

install_codex() {
  local codex_dir="${HOME}/.codex"
  local skills_dir="${codex_dir}/skills"
  local prompts_dir="${codex_dir}/prompts"

  echo "-> Configuring for OpenAI Codex / ChatGPT Desktop..."
  assert_no_symlink_chain "${skills_dir}" "$HOME"
  assert_no_symlink_chain "${prompts_dir}" "$HOME"
  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "${skills_dir}" "${prompts_dir}"
  fi

  backup_and_install_skill "codex" "${skills_dir}/sadskill"

  local unchanged=""
  if [[ "$DRY_RUN" != "true" ]]; then
    unchanged="$(python3 "${SCRIPT_DIR}/scripts/manifest.py" unchanged-commands --manifest "$MANIFEST_FILE" --agent codex_prompt --target "$TARGET_DIR")"
  fi

  for cmd in "${SCRIPT_DIR}/commands/codex/"*.md; do
    if [[ -f "$cmd" ]]; then
      local command_name
      command_name="$(basename "$cmd")"
      local target_cmd="${prompts_dir}/$command_name"
      local cmd_backup=""
      assert_no_symlink_chain "$target_cmd" "$HOME"
      if [[ "$DRY_RUN" != "true" && $'\n'"${unchanged}"$'\n' == *$'\n'"$command_name"$'\n'* ]] && cmp -s "$cmd" "$target_cmd"; then
        echo "   [UNCHANGED] Preserved verified prompt and ledger: $target_cmd"
        continue
      fi
      if [[ -f "$target_cmd" && "$NO_BACKUP" != "true" ]] && ! cmp -s "$cmd" "$target_cmd"; then
        cmd_backup="$(make_backup_path "$target_cmd")"
        if [[ "$DRY_RUN" != "true" ]]; then
          mv "$target_cmd" "$cmd_backup"
        fi
      fi
      if [[ "$DRY_RUN" != "true" ]]; then
        cp "$cmd" "$target_cmd"
      else
        echo "   [DRY-RUN] Would install prompt to ${target_cmd}"
      fi
      record_manifest_entry "codex_prompt" "$target_cmd" "$cmd_backup"
    fi
  done
  echo "   [OK] Installed skill to ${skills_dir}/sadskill and prompts to ${prompts_dir}"
}

install_claude() {
  local claude_dir="${HOME}/.claude"
  local skills_dir="${claude_dir}/skills"
  local commands_dir="${claude_dir}/commands"
  local hooks_dir="${claude_dir}/hooks"

  echo "-> Configuring for Claude Code..."
  assert_no_symlink_chain "${skills_dir}" "$HOME"
  assert_no_symlink_chain "${commands_dir}" "$HOME"
  assert_no_symlink_chain "${hooks_dir}" "$HOME"
  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "${skills_dir}" "${commands_dir}" "${hooks_dir}"
  fi

  backup_and_install_skill "claude" "${skills_dir}/sadskill"

  local unchanged=""
  if [[ "$DRY_RUN" != "true" ]]; then
    unchanged="$(python3 "${SCRIPT_DIR}/scripts/manifest.py" unchanged-commands --manifest "$MANIFEST_FILE" --agent claude_command --target "$TARGET_DIR")"
  fi

  for cmd in "${SCRIPT_DIR}/commands/claude/"*.md; do
    if [[ -f "$cmd" ]]; then
      local command_name
      command_name="$(basename "$cmd")"
      local target_cmd="${commands_dir}/$command_name"
      local cmd_backup=""
      assert_no_symlink_chain "$target_cmd" "$HOME"
      if [[ "$DRY_RUN" != "true" && $'\n'"${unchanged}"$'\n' == *$'\n'"$command_name"$'\n'* ]] && cmp -s "$cmd" "$target_cmd"; then
        echo "   [UNCHANGED] Preserved verified prompt and ledger: $target_cmd"
        continue
      fi
      if [[ -f "$target_cmd" && "$NO_BACKUP" != "true" ]] && ! cmp -s "$cmd" "$target_cmd"; then
        cmd_backup="$(make_backup_path "$target_cmd")"
        if [[ "$DRY_RUN" != "true" ]]; then
          mv "$target_cmd" "$cmd_backup"
        fi
      fi
      if [[ "$DRY_RUN" != "true" ]]; then
        cp "$cmd" "$target_cmd"
      else
        echo "   [DRY-RUN] Would install command to ${target_cmd}"
      fi
      record_manifest_entry "claude_command" "$target_cmd" "$cmd_backup"
    fi
  done

  # Safe guardrail hook installation with backup
  local guardrail_target="${hooks_dir}/git-guardrail.sh"
  local hook_backup=""
  assert_no_symlink_chain "$guardrail_target" "$HOME"
  if [[ -f "$guardrail_target" && "$NO_BACKUP" != "true" ]] && ! cmp -s "${SCRIPT_DIR}/skills/sadskill/hooks/git-guardrail.sh" "$guardrail_target"; then
    hook_backup="$(make_backup_path "$guardrail_target")"
    echo "   [INFO] Preserving existing Claude hook at ${hook_backup}"
    if [[ "$DRY_RUN" != "true" ]]; then
      mv "$guardrail_target" "$hook_backup"
    fi
  fi
  if [[ "$DRY_RUN" != "true" ]]; then
    cp "${SCRIPT_DIR}/skills/sadskill/hooks/git-guardrail.sh" "$guardrail_target"
    chmod +x "$guardrail_target"
  else
    echo "   [DRY-RUN] Would install guardrail hook to ${guardrail_target}"
  fi
  record_manifest_entry "claude_hook" "$guardrail_target" "$hook_backup"

  echo "   [OK] Installed skill, commands, and guardrail hook to ${claude_dir}"
  echo "   [HOOK STATUS: AVAILABLE] File placed at ${guardrail_target}."
  echo "   [NOTE] To activate hook in Claude Code, add PreToolUse configuration to ~/.claude/settings.json."
}

install_cursor() {
  local target_path="$TARGET_DIR"

  # Safety check: if target is sadskill source repo itself and not explicitly overridden
  if [[ "$target_path" == "$SCRIPT_DIR" && "$TARGET_DIR_EXPLICIT" != "true" ]]; then
    echo "-> Skipping Cursor workspace installation (inside sadskill source repo; specify --target <dir>)"
    return 0
  fi

  local rules_dir="${target_path}/.cursor/rules"
  local target_skill_dir="${target_path}/.cursor/skills/sadskill"
  echo "-> Configuring for Cursor in: ${target_path}..."
  assert_no_symlink_chain "$rules_dir" "$target_path"
  assert_no_symlink_chain "$target_skill_dir" "$target_path"

  local skill_backup=""
  if [[ -d "$target_skill_dir" && "$NO_BACKUP" != "true" ]]; then
    skill_backup="$(make_backup_path "$target_skill_dir")"
    echo "   [INFO] Preserving existing Cursor skill directory at ${skill_backup}"
    if [[ "$DRY_RUN" != "true" ]]; then
      mv "$target_skill_dir" "$skill_backup"
    fi
  elif [[ -d "$target_skill_dir" && "$NO_BACKUP" == "true" ]]; then
    if [[ "$DRY_RUN" != "true" ]]; then
      rm -rf "$target_skill_dir"
    fi
  fi

  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "${rules_dir}" "${target_skill_dir}"
    cp -r "${SCRIPT_DIR}/skills/sadskill/." "${target_skill_dir}/"
  else
    echo "   [DRY-RUN] Would create ${rules_dir} and ${target_skill_dir}"
  fi
  record_manifest_entry "cursor_skill" "$target_skill_dir" "$skill_backup"

  local rule_file="${rules_dir}/sadskill.mdc"
  local rule_backup=""
  assert_no_symlink_chain "$rule_file" "$target_path"
  if [[ -f "$rule_file" && "$NO_BACKUP" != "true" ]]; then
    rule_backup="$(make_backup_path "$rule_file")"
    if [[ "$DRY_RUN" != "true" ]]; then
      mv "$rule_file" "$rule_backup"
    fi
  fi

  if [[ "$DRY_RUN" != "true" ]]; then
    cat << 'EOF' > "${rule_file}"
---
description: "sadskill: Unified autonomous engineering workflow (plan, design, backend, sec, analyze)"
globs: "*"
alwaysApply: false
---

# sadskill: Unified Engineering Workflow

> *"One engineering workflow. Any coding agent. Turn AI-generated code into verified, maintainable software."*
> *"Don't just generate code. Engineer it, verify it, and remember why."*

## Workflow
Read the installed workspace skill at .cursor/skills/sadskill/SKILL.md and its references/command-router.md for the unified command (idk, auto, advice, rumble, execute, debug, cleanup, optimize, design, animation, verify, release and more). The five legacy sad-* commands remain supported as intent labels where the host permits. Resolve resources relative to that installed skill. Use its bundled guidance; optional external skills are not required.

Current user intent, host permissions and project decisions control scope. Advice/review/audit are read-only; rumble stops after a clarified plan; execute implements only what was authorized. Never convert a review into a fix or merge/deploy without permission. Record verification and update memory only when writes are authorized. Report unavailable tests honestly.
EOF
  else
    echo "   [DRY-RUN] Would write Cursor rule to ${rule_file}"
  fi

  record_manifest_entry "cursor_rule" "$rule_file" "$rule_backup"
  echo "   [OK] Generated self-contained Cursor rule at ${rule_file}"
}

install_antigravity() {
  local agy_dir="${HOME}/.gemini/antigravity"
  local skills_dir="${agy_dir}/skills"

  echo "-> Configuring for Google Antigravity..."
  assert_no_symlink_chain "${skills_dir}" "$HOME"
  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "${skills_dir}"
  fi

  backup_and_install_skill "antigravity" "${skills_dir}/sadskill"
  echo "   [OK] Installed skill to ${skills_dir}/sadskill"
}

install_gemini() {
  local gemini_dir="${HOME}/.gemini"
  local skills_dir="${gemini_dir}/skills"

  echo "-> Configuring for Gemini CLI..."
  assert_no_symlink_chain "${skills_dir}" "$HOME"
  if [[ "$DRY_RUN" != "true" ]]; then
    mkdir -p "${skills_dir}"
  fi

  backup_and_install_skill "gemini" "${skills_dir}/sadskill"
  echo "   [OK] Installed skill to ${skills_dir}/sadskill"
}

# Ensure workstation profile template is discoverable
if [[ "$DRY_RUN" != "true" ]]; then
  mkdir -p "${HOME}/.sadskill"
fi
if [[ ! -f "${HOME}/.sadskill/profile.md" && -f "${SCRIPT_DIR}/skills/sadskill/templates/profile.template.md" ]]; then
  echo "-> Tip: You can customize your local workstation profile by editing ~/.sadskill/profile.md"
fi

case "$TARGET_AGENT" in
  codex)
    install_codex
    ;;
  claude)
    install_claude
    ;;
  cursor)
    install_cursor
    ;;
  antigravity)
    install_antigravity
    ;;
  gemini)
    install_gemini
    ;;
  all)
    install_codex
    install_claude
    install_cursor
    install_antigravity
    install_gemini
    ;;
  auto)
    installed_count=0
    if [[ -d "${HOME}/.codex" ]]; then
      install_codex
      installed_count=$((installed_count + 1))
    fi
    if [[ -d "${HOME}/.claude" ]]; then
      install_claude
      installed_count=$((installed_count + 1))
    fi
    if [[ -d "${HOME}/.gemini/antigravity" ]]; then
      install_antigravity
      installed_count=$((installed_count + 1))
    fi
    if [[ -d "${HOME}/.gemini/skills" || (-d "${HOME}/.gemini" && ! -d "${HOME}/.gemini/antigravity") ]]; then
      install_gemini
      installed_count=$((installed_count + 1))
    fi
    if [[ -d "${TARGET_DIR}/.cursor" || -d "${HOME}/.cursor" ]]; then
      install_cursor
      installed_count=$((installed_count + 1))
    fi
    if [[ $installed_count -eq 0 ]]; then
      echo "No existing agent directory found. Installing to standard Codex, Claude, Gemini CLI, and Antigravity locations..."
      install_codex
      install_claude
      install_gemini
      install_antigravity
    fi
    ;;
  *)
    echo "Error: Unknown agent: $TARGET_AGENT (valid options: auto, codex, claude, cursor, antigravity, gemini, all)" >&2
    exit 2
    ;;
esac

echo "=== sadskill installation complete! ==="
