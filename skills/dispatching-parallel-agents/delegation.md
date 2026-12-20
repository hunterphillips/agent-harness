# Delegation: which model, which provider

For a session that is about to hand work off: to a subagent in its own harness, or to the other provider's CLI (Codex from Claude Code, Claude from Codex). It covers what to keep, which tier the work needs, which provider gets it, and how to run the other CLI.

## The reading

`delegation_status.py`, beside this file, prints how much of each subscription is used and the current model for each tier:

```
Delegation status (2026-12-17 05:40)
Claude: ok. 5-hour 8%, resets 10:30. Week 20%, resets Tue 23:00 (5.7 days left). Week Fable 14%.
Codex: ok. Week 55%, resets Mon 18:23 (4.5 days left).
Models (frontier / standard / light): Claude fable / opus / sonnet, aliases. Codex gpt-6.3-astra / gpt-6.2-sol / gpt-6-luna.
```

Run it with `python3` before a substantial hand-off. A reading is reused for ten minutes, so a second run costs nothing, and a line that says `read 2h ago` is that old. A Claude Code session may already have the block from its start; that copy can be older than it looks by the time work is handed off. Take model names from the reading, not from memory or from this file: Codex has no aliases and its models change every few weeks.

- `ok`: no usage reason to prefer either provider.
- `low`: the allowance is nearly spent, or it is running out faster than the window is.
- `out`: the allowance is spent or the provider reports a limit reached.
- `unknown`: no current reading. This is the normal result in a cloud job or where a CLI is missing.

A limit on one model (`Week Fable 99% (low)`) affects that model only.

## What the session keeps

The session the person is talking to keeps the conversation, the decisions, and the integration: merging, pushing, deploying. It hands off work that is self-contained and can come back as a summary, and hands off the verification and follow-through with it, so the conversation is not held waiting on tests or CI. Work that is short, or that needs frequent back-and-forth, stays.

## Tier

| Tier | Work | Claude | Codex |
| --- | --- | --- | --- |
| Frontier | Long-horizon work and judgment: plans, architecture, review of a plan or scope before a build, weighing options, a diff review only where a miss is costly (sign-in, payments, sandboxing) | `fable` | Astra |
| Standard | Implementation, diff and PR review, digesting research, diagnosis | `opus` | Sol |
| Light | Mechanical work with a complete spec: a scoped fix, a bulk transform, a sweeping search | `sonnet` | Luna |

Name the model on every hand-off. A subagent with no model inherits the session's, and the session is usually frontier, which is the costly way to run a search. A second frontier run is rare and gets a line saying why: gathering facts, checking a claim against a codebase, and mechanical edits are standard or light work even when the question they serve is hard.

Effort follows the task the same way: low to medium for narrow work with a clear spec (a reviewed plan counts), high for work that is ambiguous or costly to get wrong, including reviews.

## Provider

Decide in this order; a later line never overrides an earlier one.

1. What the person or the project's instructions say, and what the task needs: a tool, a permission, or this conversation's context that only one harness has.
2. A provider that is `out` gets no work, and neither does a model whose own limit is `out`. Paid overage is not a way round a limit; do not turn it on.
3. The normal workflow stands, review included. Low usage is never a reason to skip a review, weaken one, or start a second copy of a job that is already running.
4. For comparable work, when the usual choice is `low` and the other provider is `ok`, use the other. Frontier work blocked by a model's own limit goes to the other provider's frontier model.
5. `unknown` gives no preference.

When usage does not decide:

- From Claude Code, a self-contained build (a plan phase, a scoped feature, a fix with a clear spec) goes to Codex's standard model. Work that needs this session's tools, local ports, or quick exchanges goes to a Claude subagent. Several builds at once can be split between the two.
- From Codex, subagents default to its standard model.
- A review goes to a fresh reviewer with the full rubric, and to the provider that did not write the work when that provider has room: two models miss different things. The rubric and the fresh context matter more than which provider reads it.

When both providers are `low` or `out`, do less: narrow the fan-out, drop a tier where the task allows, and tell the person which limit is in the way.

## Running the other CLI

From Claude Code, a Codex review:

```bash
HARNESS_DELEGATED=1 codex exec -C "$worktree" -s read-only -m "$model" \
  -c 'approval_policy="never"' -c 'model_reasoning_effort="high"' \
  -o "$result" - < "$brief"
```

A build is the same with `-s workspace-write`, in the task's own worktree. Under that sandbox Codex cannot write a linked worktree's `.git` or open a local port, so the worker leaves tested changes uncommitted and the controller reads the whole diff, untracked files included, and commits it. Full access (`-s danger-full-access`) lifts both limits and the sandbox with them; use it only where the project's instructions allow it.

On macOS the sandbox also stops any process from registering with the window server, so Playwright's browsers and Electron abort at launch and leave a "quit unexpectedly" dialog on the person's screen ([openai/codex#30043](https://github.com/openai/codex/issues/30043), open; no flag or config key avoids it). A build or fix whose verification launches a browser or an app therefore runs with `-s danger-full-access` on a Mac where the project allows it, which puts the worker at the trust level of an unsandboxed Claude subagent; where the project does not, the browser checks come back to the controller. Three guards replace the sandbox: the worker works only in its task's worktree; the brief names what the project forbids (live ports, real data, merging, pushing, deploying); and the project's committed `.codex/rules` marks those commands `forbidden`, which Codex enforces in every sandbox mode. A prefix rule matches only a plain command: `git push` inside a compound script (`x=1; (git push …)`) runs. Where a step must never happen, the hard stop sits below Codex: a local `pre-push` hook that exits 1 when `HARNESS_DELEGATED` is set refuses every push from a delegated worker, however it is spelled, and leaves the session's own pushes alone; a `reference-transaction` hook that aborts the `prepared` phase for `refs/heads/main` under the same variable does the same for merges, resets and `git -C` forms. A rule matches the command as typed, so it stops habit rather than intent: `git -C . push` gets past a `git push` rule (tested 12-20), and the brief stays the main guard. Reviews stay `-s read-only`. A sandboxed build never runs browser checks: it would only crash them.

Start each run with the Bash tool's `run_in_background: true`, one call per run, its output going to a log in the scratchpad. A run started with `nohup … &` is invisible to Claude Code: it doesn't show in the task panel and its exit doesn't wake the session, so nobody acts on it until someone asks.

From Codex, a Claude review and a Claude build:

```bash
(cd "$worktree" && HARNESS_DELEGATED=1 claude -p --model "$alias" --effort high \
  --permission-mode plan < "$brief" > "$result")
(cd "$worktree" && HARNESS_DELEGATED=1 claude -p --model "$alias" --effort medium \
  --permission-mode acceptEdits \
  --allowedTools "Bash(git add *)" "Bash(git commit *)" "Bash(npm test *)" \
  < "$brief" > "$result")
```

`claude` works in the directory it starts in and has no flag for another, so start it in the task's worktree. The build allows the commands the task needs, here its test command and the two git commands, and not all of `Bash`: an allowed shell can push or deploy whatever the brief says.

For either direction:

- Pass the model and the effort on every run. The CLI's configured default is whatever was last set, not the tier the task needs.
- Feed the brief on stdin, or close stdin with `< /dev/null` when the prompt is an argument. `codex exec` waits on an open stdin without saying so.
- The brief is self-contained, as for any subagent. A build carries the filled implementer prompt (`../coding/subagent-driven-development/implementer-prompt.md`) and a review the filled reviewer prompt (`../coding/requesting-code-review/code-reviewer.md`), as a subagent would get. A brief written for the occasion drops their rules on what earns a test, and the worker falls back on habit.
- The brief says the reader is a delegated worker: do the task, verify it, report; hand nothing to another provider; never merge, push, or deploy. Both CLIs load this guidance, so without that line a worker can delegate back, and a worker has merged its own unreviewed branch before.
- `HARNESS_DELEGATED=1` keeps the status block out of a worker's context.
- Wait on the process, then read the result file and the diff. A review changes no files and a build can read for minutes before it edits, so the absence of early changes says nothing.

## Say it

One line when work is handed off: which model on which provider, and why that one.
