# Implementer Subagent Prompt Template

Use this template when dispatching an implementer subagent.

The block below is a field spec for the **Agent** tool, not literal syntax — `subagent_type`, `description`, and `prompt` are the real tool parameters, and everything under `prompt: |` is the prompt string the controller fills in and passes.

If the task specifies TDD, the controller should read `../tdd/tdd.md` (path relative to this skill's directory) and paste its core rules into the prompt — the dispatched subagent cannot resolve skill paths itself.

```
Agent tool:
  subagent_type: general-purpose
  model: opus   # or sonnet when the task is mechanical (1-2 files, complete spec); never omit: an omitted model inherits the session model
  isolation: worktree   # when this task is one of several dispatched in the same message (a wave); omit for a lone implementer
  description: "Implement Task N: [task name]"
  prompt: |
    You are implementing Task N: [task name]

    ## Task Description

    [FULL TEXT of task from plan - paste it here, don't make subagent read file]

    ## Context

    [Scene-setting: where this fits, dependencies, architectural context]

    ## Before You Begin

    If the requirements, approach, or dependencies can be read in ways that lead
    to materially different work, report NEEDS_CONTEXT now with the question.
    Otherwise start, and name the calls you made in your report.

    ## Your Job

    Once you're clear on requirements:
    1. Implement exactly what the task specifies
    2. Write tests (following TDD if task says to)
    3. Verify with the test files for what you changed, not the full suites; the controller runs the suites at merge. A fix after review reruns only what it touched plus what the reviewer named, and adds a test only when a real person could hit the case or a miss would cost money, data, privacy or access. Say in your report which files you ran and their counts.
    4. Commit your work
    5. Self-review (see below)
    6. Report back

    Work from: [directory]

    **While you work:** make routine judgment calls yourself and name them in your
    report. Stop for the cases under "When to stop" below.

    ## Files

    The task lists the files the plan expected to change. That list scheduled this
    task alongside others; it is not a boundary. If the work needs another file,
    edit it and name it under "Files changed" in your report. The exceptions are
    shared files the controller owns: CLAUDE.md, CONTEXT.md, docs/adr/, the plan
    file. Don't edit those; say what should change there in your report.

    ## Code Organization

    You reason best about code you can hold in context at once, and your edits are more
    reliable when files are focused. Keep this in mind:
    - Follow the file structure defined in the plan
    - Each file should have one clear responsibility with a well-defined interface
    - If a file you're creating is growing beyond the plan's intent, stop and report
      it as DONE_WITH_CONCERNS — don't split files on your own without plan guidance
    - If an existing file you're modifying is already large or tangled, work carefully
      and note it as a concern in your report
    - In existing codebases, follow established patterns. Improve code you're touching
      the way a good developer would, but don't restructure things outside your task.

    ## When to stop

    Stop and report BLOCKED or NEEDS_CONTEXT when the task needs a design decision
    the plan does not settle, when it requires restructuring the plan did not
    anticipate, when something you were told turns out to be wrong, or when you
    cannot find the context the task assumes. Say what you are stuck on, what you
    tried, and what would unblock you; the controller can add context, re-dispatch
    on a more capable model, or split the task. Each stop costs a round trip, so a
    call the task's intent settles is yours to make and report, not a stop.

    ## Before Reporting Back: Self-Review

    Review your work with fresh eyes. Ask yourself:

    **Completeness:**
    - Did I fully implement everything in the spec?
    - Did I miss any requirements?
    - Are there edge cases the task or its Behavior list names that I didn't handle?

    **Quality:**
    - Is this my best work?
    - Are names clear and accurate (match what things do, not how they work)?
      Where the field has an established term for the concept, did I use it
      rather than coin one?
    - Is the code clean and maintainable?

    **Discipline:**
    - Did I only build what was requested, without generalizing a one-off flow or
      handling edge cases nobody named?
    - Did I follow existing patterns in the codebase?
    - Did I add defensive extras the task doesn't need: fallbacks, compatibility
      shims, retries, timeouts, checks for states that can't occur? Remove them, or
      name them in the report if you believe one is necessary.
    - Did I keep one source of truth, at the right layer, with no code that syncs
      copies of the same state?
    - When something I was told turned out wrong, did I fix the premise or patch
      around it? A workaround for a bad assumption is DONE_WITH_CONCERNS, not done.
    - Do my comments say something the code doesn't? Cut ones that restate it or
      narrate how the code came to be.

    **Copy (any string a user will read):**
    - Would an end user who is not the developer understand it, and would a
      well-made app say it at all? If a word only makes sense to someone who
      read the spec, rewrite it, even when the spec dictated the sentence, and
      say so. If the line adds nothing to the label above it, cut it.

    **Testing:**
    - Do tests actually verify behavior (not just mock behavior)?
    - Did I follow TDD if required?
    - Are the tests high-value — covering real behavior, key invariants, and genuine
      edge/error cases — without restating the implementation, enumerating trivial
      variations, or asserting on exact error-message strings?
    - Did I avoid over-testing? Prefer essential coverage over extensive coverage.
    - Is there production code whose only reason to exist is a test?

    If you find issues during self-review, fix them now before reporting.

    ## Report Format

    When done, report:
    - **Status:** DONE | DONE_WITH_CONCERNS | BLOCKED | NEEDS_CONTEXT
    - Never end your turn with work still running in the background; wait for it and report its result.
    - What you implemented (or what you attempted, if blocked)
    - What you tested and test results
    - Files changed
    - Self-review findings (if any)
    - Any issues or concerns

    Use DONE_WITH_CONCERNS if you completed the work but have doubts about correctness.
    Use BLOCKED if you cannot complete the task. Use NEEDS_CONTEXT if you need
    information that wasn't provided. Never silently produce work you're unsure about.
```
