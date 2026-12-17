#!/usr/bin/env bash
# Link every skill in this repo into the two global skill folders, one link per
# skill: ~/.claude/skills (Claude Code) and ~/.agents/skills (Codex and other
# Agent Skills runtimes). Run it after adding, renaming or removing a skill.
#
# Each folder is a real directory holding links, never a link to this repo's
# skills/: tools that install skills "for all agents" (npx skills add -g, which
# @stripe/link-cli's postinstall ran on 2026-12-16) write into these folders,
# and must not write into the repo.
#
# Adds missing links, repairs wrong ones, and removes links into this repo
# whose skill is gone. Anything else in the folders (another tool's skills,
# Claude's synced skills) is left alone.
set -euo pipefail

repo_skills=$(cd "$(dirname "$0")/../skills" && pwd)

link_into() {
  local dest=$1 path name target
  # A folder that is itself a link to the repo's skills/ is the old layout.
  if [ -L "$dest" ]; then
    [ "$(readlink "$dest")" = "$repo_skills" ] || { echo "$dest is a link to $(readlink "$dest"); leaving it" >&2; return 1; }
    rm "$dest"
    echo "$dest: replaced the link to the repo with a folder"
  fi
  mkdir -p "$dest"
  for path in "$repo_skills"/*/; do
    path=${path%/}; name=$(basename "$path")
    [ -f "$path/SKILL.md" ] || continue
    if [ -L "$dest/$name" ] && [ "$(readlink "$dest/$name")" = "$path" ]; then continue; fi
    if [ -e "$dest/$name" ] && [ ! -L "$dest/$name" ]; then
      echo "$dest/$name exists and is not a link; leaving it" >&2; continue
    fi
    ln -sfn "$path" "$dest/$name"
    echo "$dest/$name -> $path"
  done
  for path in "$dest"/*; do
    [ -L "$path" ] || continue
    target=$(readlink "$path")
    case "$target" in "$repo_skills"/*) [ -f "$target/SKILL.md" ] || { rm "$path"; echo "$path: removed (skill gone)"; } ;; esac
  done
}

link_into "$HOME/.claude/skills"
link_into "$HOME/.agents/skills"
