---
name: dispatching-parallel-agents
description: Use when facing 2+ independent tasks that can be worked on without shared state or sequential dependencies, or before launching/fanning out multiple subagents in parallel for any reason
---

# Dispatching Parallel Agents

## Overview

Delegate independent tasks to subagents with isolated context. Start each one with a fresh context window, never a fork of this conversation (a fork inherits the session's context and the session model, and the model policy keeps session models out of fan-outs), and construct exactly what it needs — which keeps them focused and preserves your own context for coordination.

**What a subagent costs.** Each one is a brief you write, a wait, and a report you can't see behind: the context you hand it is all it knows, and a mistake comes back in the same register as a finding. Several at once spend tokens in a burst. Delegate when the work is parallel, when it would flood your context with file dumps, or when it needs an unanchored read; do a handful of tool calls yourself.

**Core principle:** One agent per independent problem domain. Dispatch them concurrently.

## When to Use

```dot
digraph when_to_use {
    "Multiple tasks/failures?" [shape=diamond];
    "Independent?" [shape=diamond];
    "Shared state?" [shape=diamond];
    "Single agent handles all" [shape=box];
    "Sequential agents" [shape=box];
    "Parallel dispatch" [shape=box];

    "Multiple tasks/failures?" -> "Independent?" [label="yes"];
    "Independent?" -> "Single agent handles all" [label="no - related"];
    "Independent?" -> "Shared state?" [label="yes"];
    "Shared state?" -> "Sequential agents" [label="yes"];
    "Shared state?" -> "Parallel dispatch" [label="no"];
}
```

**Use when:**
- Two or more test files failing with different root causes
- Multiple subsystems broken independently
- Each problem is understandable without context from the others
- No shared state between investigations

**Don't use when:**
- Failures are related (one fix may resolve others) — investigate together first
- Understanding requires full system state
- You don't yet know what's broken (exploratory)
- Agents would edit the same files / contend for the same resources
- The work is *plan tasks* needing per-task review (spec + quality) — use the coding router's [subagent-driven-development workflow](../coding/subagent-driven-development/subagent-driven-development.md) instead (it runs plan tasks in waves by dependency and file ownership, with review per task)

## How to Dispatch (this environment)

Parallelism = multiple `Agent` calls **in a single message**. Calls in the same message run concurrently; calls in separate messages run sequentially.

- **`subagent_type`** — pick the right agent: `general-purpose` for fix/implement tasks; `Explore` or `codebase-analyzer` for read-only investigation.
- **`model`** — with N agents, the per-agent tier is an N× cost decision; choose it deliberately rather than inheriting the session model by default. Default to `opus`; use `sonnet` for mechanical work (reformatting, bulk transforms, sweeping greps). Extraction/note-taking/digestion is **not** mechanical — its quality caps everything built on it downstream. The tiers on both providers, how much of each subscription is left, and when a task goes to the other provider's CLI instead of a subagent: [delegation.md](delegation.md).
- **`isolation: "worktree"`** — give each *editing* agent its own git worktree so concurrent writes can't clobber each other. Use whenever agents touch overlapping paths.
- **`run_in_background: true`** — for a long agent while you continue other work; it notifies you when it finishes, so don't poll it.
- **`SendMessage`** continues an agent you already spawned with its context intact (a re-review, a follow-up question); a new `Agent` call starts from nothing.

```
# One message → three concurrent agents:
Agent(subagent_type="general-purpose", description="Fix abort tests",
      prompt="<focused prompt>", isolation="worktree")
Agent(subagent_type="general-purpose", description="Fix batch tests",
      prompt="<focused prompt>", isolation="worktree")
Agent(subagent_type="general-purpose", description="Fix race tests",
      prompt="<focused prompt>", isolation="worktree")
```

## Agent Prompt Structure

Each prompt must be:
1. **Focused** — one problem domain (one test file / subsystem)
2. **Self-contained** — paste the actual errors, test names, file paths; the agent has none of your context
3. **Constrained** — e.g. "fix tests only, don't touch production code"
4. **Explicit about output** — "return root cause + a summary of what you changed"

```markdown
Fix the 3 failing tests in src/agents/agent-tool-abort.test.ts:
1. "should abort tool with partial output capture" — expects 'interrupted at' in message
2. "should handle mixed completed and aborted tools" — fast tool aborted instead of completed
3. "should properly track pendingToolCount" — expects 3 results, gets 0

Find the root cause before changing anything: a real abort bug and a test that
races the abort look the same from the failure. Fix tests only, don't touch
production code; if the cause is in production code, say so and stop.
Increasing timeouts is not a fix.
Return: root cause + exact changes made.
```

## Common Mistakes

| ❌ | ✅ |
|---|---|
| "Fix all the tests" (too broad) | "Fix agent-tool-abort.test.ts" (one domain) |
| "Fix the race condition" (no context) | Paste error messages + test names |
| No constraints (agent refactors everything) | "Fix tests only, don't touch prod code" |
| "Fix it" (vague output) | "Return root cause + summary of changes" |
| 7 readers silently inherit the session model | Tier chosen per fan-out: `opus` default, `sonnet` for mechanical |

## Verification (after agents return)

1. **Read each summary** — understand what changed
2. **Check for conflicts** — did any agents edit the same files? (`worktree` isolation prevents this)
3. **Run the full suite** — verify fixes work together, not just individually
4. **Spot-check** — agents can make systematic errors

Then integrate changes / merge worktrees.
