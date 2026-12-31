#!/usr/bin/env python3
"""Codex SessionStart hook: give a Codex session the project's Claude Code memory.

Claude Code keeps one memory folder per project and loads its index, MEMORY.md,
into every session. Codex has no memory both tools can share, so a correction
made in one never reaches the other. This prints the same index into a Codex
session, with the rule for saving to it, so there is one memory to keep.

    ~/.claude/projects/<project>/memory/MEMORY.md  ->  Codex developer context

Registered in $CODEX_HOME/hooks.json for SessionStart (startup, clear, compact).
Codex passes the session's JSON on stdin and adds stdout to the session's
context. A project with no memory yet gets the saving rule alone. Prints
nothing for a delegated worker (HARNESS_DELEGATED) and for a `codex exec` run:
a worker gets its brief.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

# Claude Code loads this much of the index and no more.
MAX_LINES = 200
MAX_BYTES = 25_000

RULES = """\
# Project memory, shared with Claude Code

Folder: {folder}

{index}

Saving is the exception. Save only a correction or preference the person
confirms should guide later sessions in this project; when they have not said
whether it applies beyond this task, ask before saving. Save nothing for
project facts, task status or your own conclusions: those belong in the repo
and its handoff. When a file already covers the point, update it and add to its
Evidence line. A new memory is one markdown file in that folder: frontmatter
with `name`, `description` and `metadata: type: feedback`, then the fact and
`**Why:**`, `**How to apply:**` and `**Evidence:**` lines. It gets one line in
MEMORY.md, which you create if the folder has none. Say in your reply which
file you wrote."""

HAS_INDEX = """\
The index below lists what earlier sessions, in Claude Code and in Codex, were
told about working on this project. Each line names a file in that folder.
Before you act, read the files whose line bears on the task.

{text}"""

NO_INDEX = "No memories are saved for this project yet."


def project_root(cwd):
    """The main checkout of the repo that holds cwd; cwd itself outside git.

    Claude Code keys a project's memory to the repository, so a linked worktree
    shares the memory of its main checkout.
    """
    try:
        out = subprocess.run(
            ["git", "-C", cwd, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return cwd
    common = out.stdout.strip()
    if out.returncode == 0 and os.path.basename(common) == ".git":
        return os.path.dirname(common)
    return cwd


def memory_dir(root, claude_home):
    """Claude Code names a project's folder after its path, every character that
    is not a letter or digit replaced by a dash."""
    return Path(claude_home) / "projects" / re.sub(r"[^A-Za-z0-9]", "-", root) / "memory"


def started_by_exec(transcript_path):
    """True when the session log says `codex exec` started it. The log's format
    is not a stable interface; when it can't be read, the answer is no."""
    try:
        with open(transcript_path) as fh:
            meta = json.loads(fh.readline()).get("payload", {})
    except (OSError, TypeError, ValueError, AttributeError):
        return False
    return meta.get("source") == "exec" or meta.get("originator") == "codex_exec"


def context(event, env):
    """The text to add to the session, or "" for nothing."""
    if env.get("HARNESS_DELEGATED") or started_by_exec(event.get("transcript_path")):
        return ""
    cwd = event.get("cwd") or os.getcwd()
    claude_home = env.get("CLAUDE_CONFIG_DIR") or os.path.join(env.get("HOME", str(Path.home())), ".claude")
    folder = memory_dir(os.path.realpath(project_root(cwd)), claude_home)
    try:
        index = (folder / "MEMORY.md").read_text()
    except OSError:
        index = ""
    if not index.strip():
        return RULES.format(folder=folder, index=NO_INDEX)
    lines = index.splitlines()
    kept = lines[:MAX_LINES]
    while kept and len("\n".join(kept).encode()) > MAX_BYTES:
        kept.pop()
    text = "\n".join(kept)
    if len(kept) < len(lines):
        text += f"\n\n({len(lines) - len(kept)} more lines in {folder / 'MEMORY.md'})"
    return RULES.format(folder=folder, index=HAS_INDEX.format(text=text))


def main():
    try:
        event = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        event = {}
    if not isinstance(event, dict):
        event = {}
    text = context(event, os.environ)
    if text:
        print(text)


if __name__ == "__main__":
    try:
        main()
    except Exception as err:  # a broken hook must never block a session
        print(f"codex-memory: {err!r}", file=sys.stderr)
