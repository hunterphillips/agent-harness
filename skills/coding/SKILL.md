---
name: coding
description: Software and development work of any kind — designing, planning, implementing, debugging, testing, reviewing, or shipping code changes. ALWAYS invoke at the start of any dev-work request — building or modifying features, weighing an implementation approach, fixing bugs or regressions, writing tests, executing plans, reviewing code or architecture, writing PR descriptions, or converting work into PRDs/tickets. Routes to the right workflow; do not start development work without invoking this skill first. Not for non-dev tasks (prose, general research, session management).
---

# Coding

Router for all software-delivery work. Pick the workflow, load it, follow it.

## Protocol

1. **Match**: state in one line which routing row below fits the current request.
2. **Load**: Read that workflow file before any other action, including clarifying questions.
3. **Follow**: the loaded workflow is the shape of the work. Its gates, file locations, formats, and contracts with other systems (labels, marker files, report formats) are requirements. Its ordering and method are a strong default: depart from them when the task plainly calls for it, and say in one line what you changed and why. Consult its support files as it directs.

Loading the workflow is not optional when a row applies: the point of the router is that the delivery process runs even when the task looks easy enough to do from general knowledge. A small, fully specified edit has its own row for that reason. If the state changes mid-task (a bug surfaces during implementation, a plan turns out wrong), return here and re-route. When multiple rows apply, process comes first: design → plan → implement → review. If genuinely no row applies, say so in one line and proceed normally.

## Confirmation rule

One rule for every workflow below; where a workflow's wording differs, this wins. In an interactive session, confirm decisions that change scope or design; make routine calls yourself and say what you decided. When told to execute a plan, or in an unattended run (a factory job, `implement-issue`), do not stop to confirm: make the call the spec supports, record it in the report, and list the manual checks that need the person as pending. In both modes, stop for destructive actions (data loss, force pushes, anything outside the branch) and for decisions the spec does not settle. Workflows whose method is a dialogue (`brainstorming`, `grill-me`, `create-plan`, `iterate-plan`) are interactive by design; their check-ins are the work, not pauses to skip.

When a check needs an account, an inbox or a device, read `~/.config/harness/test-access.md` if the machine has one: it lists the test resources you can use. Using one of them is not an action outside the branch.

Match process weight to stakes: the delivery workflows exist for software that people depend on. Code whose whole audience is its author — one-off scripts or tooling — consider the scratch row. Judge by the code's lifespan and audience, not by which project directory you happen to be in (a research paper repo can contain a real maintained tool; an app repo can contain scratch).

## Routing table

| Conversation state                                                                                                      | Workflow                                                                                                                                                                                                                                         |
| ----------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Scratch code** — one-off scripts, data collection, throwaway UIs; only the author depends on it and its life is short | No workflow file. Write it directly: the bar is _works and is readable_, verified by running it. No tickets, tests, reviews, or formal docs unless asked or warranted. If it graduates into something maintained or user-facing, re-route below. |
| **Small, fully specified edit** to existing code — a few lines the request spells out, with no design choice left (a rename, a fix whose cause is known, a config value). Not a new feature, program, or refactor, even a well-specified one, and never an issue worked unattended: those take their rows below | No workflow file. Make the change, run the tests that cover it ([tdd/tdd.md](tdd/tdd.md), How Much to Run), and report in one line. If a design choice or an unexplained failure turns up, re-route below. |
| Fuzzy idea, no design yet — "I'm thinking about…", requirements unclear                                                 | [brainstorming/brainstorming.md](brainstorming/brainstorming.md)                                                                                                                                                                                 |
| Formed plan/design/decision the user wants challenged — "poke holes", "grill me", "does this make sense"                | [grill-me/grill-me.md](grill-me/grill-me.md)                                                                                                                                                                                                     |
| Design question a throwaway prototype could answer — "mock it up", "let me play with it"                                | [prototype/prototype.md](prototype/prototype.md)                                                                                                                                                                                                 |
| UI/visual design decisions — building or styling pages/components, choosing style/color/typography/layout, UX/accessibility review of real UI | [ui-design/ui-design.md](ui-design/ui-design.md)                                                                                                                                                                                 |
| "How does X work" / "where is Y handled" across multiple subsystems                                                     | [research-codebase/research-codebase.md](research-codebase/research-codebase.md) †                                                                                                                                                               |
| Clear requirements, nontrivial change — needs an implementation plan before code                                        | [create-plan/create-plan.md](create-plan/create-plan.md) †                                                                                                                                                                                       |
| Existing plan needs revision (feedback, changed requirements, reality diverged)                                         | [iterate-plan/iterate-plan.md](iterate-plan/iterate-plan.md) †                                                                                                                                                                                   |
| Capture requirements for async/parallel pickup — "write a PRD", "put it on the backlog"                                 | [to-prd/to-prd.md](to-prd/to-prd.md)                                                                                                                                                                                                             |
| Break a plan/spec/PRD into independently-grabbable tickets                                                              | [to-issues/to-issues.md](to-issues/to-issues.md)                                                                                                                                                                                                 |
| An issue or ticket needs classification before anyone works it — label it, decide if an agent may take it unattended | [triage/triage.md](triage/triage.md)                                                                                                                                                                                                         |
| One self-contained `ready-for-agent` issue to implement unattended (cloud job, or a local session told to work an issue end to end) | [implement-issue/implement-issue.md](implement-issue/implement-issue.md)                                                                                                                                                                       |
| Execute a plan in this session, subagent per task with two-stage review                                                 | [subagent-driven-development/subagent-driven-development.md](subagent-driven-development/subagent-driven-development.md)                                                                                                                         |
| Execute a plan directly (fresh/parallel session, phase-by-phase)                                                        | [implement-plan/implement-plan.md](implement-plan/implement-plan.md)                                                                                                                                                                             |
| Building behavior test-first — TDD, red-green-refactor, integration tests                                               | [tdd/tdd.md](tdd/tdd.md)                                                                                                                                                                                                                         |
| Something is broken/throwing/failing/flaky/slow — any bug or regression report. A bug whose cause is plain from the error and one read of the code gets fixed directly with a regression test; diagnose is for the rest | [diagnose/diagnose.md](diagnose/diagnose.md)                                                                                                                                                                                                     |
| Work wraps up / pre-merge — structured code review                                                                      | [requesting-code-review/requesting-code-review.md](requesting-code-review/requesting-code-review.md)                                                                                                                                             |
| Planned work claims "done" — verify against the plan's success criteria                                                 | [validate-plan/validate-plan.md](validate-plan/validate-plan.md)                                                                                                                                                                                 |
| Architecture health audit — **only on explicit user request**                                                           | [architecture-audit/architecture-audit.md](architecture-audit/architecture-audit.md)                                                                                                                                                             |
| Deepening refactors, module interfaces, consolidating coupled modules                                                   | [architecture-improvement/architecture-improvement.md](architecture-improvement/architecture-improvement.md)                                                                                                                                     |
| PR being opened/updated — write the description                                                                         | [describe-pr/describe-pr.md](describe-pr/describe-pr.md)                                                                                                                                                                                         |

† High-reasoning workflow: use the most capable available model and effort for this work.

## Support files (loaded on demand by the workflows above)

- brainstorming/ — (none)
- grill-me/ — [CONTEXT-FORMAT.md](grill-me/CONTEXT-FORMAT.md), [ADR-FORMAT.md](grill-me/ADR-FORMAT.md)
- prototype/ — [LOGIC.md](prototype/LOGIC.md), [UI.md](prototype/UI.md)
- create-plan/ — [research-conventions.md](create-plan/research-conventions.md), [plan-template.md](create-plan/plan-template.md) (shared by iterate-plan, validate-plan, research-codebase)
- subagent-driven-development/ — [implementer-prompt.md](subagent-driven-development/implementer-prompt.md), [spec-reviewer-prompt.md](subagent-driven-development/spec-reviewer-prompt.md), [code-quality-reviewer-prompt.md](subagent-driven-development/code-quality-reviewer-prompt.md)
- tdd/ — (none)
- diagnose/ — [scripts/hitl-loop.template.sh](diagnose/scripts/hitl-loop.template.sh)
- requesting-code-review/ — [code-reviewer.md](requesting-code-review/code-reviewer.md) (also used by subagent-driven-development's quality stage), [final-review.md](requesting-code-review/final-review.md) (the last review before a merge)
- to-issues/ — [tracker-conventions.md](to-issues/tracker-conventions.md) (shared by to-prd)
- triage/ — (none; reads to-issues/tracker-conventions.md for the label vocabulary)
- implement-issue/ — (none; the controller reads ../tdd/tdd.md and ../requesting-code-review/code-reviewer.md itself)
- ui-design/ — [references/quick-reference.md](ui-design/references/quick-reference.md), [references/pro-rules.md](ui-design/references/pro-rules.md); `scripts/search.py` + `data/*.csv` queried via Bash, not read into context
- architecture-audit/ — `metrics.py`, run via Bash by its absolute path, not read into context
- architecture-improvement/ — [LANGUAGE.md](architecture-improvement/LANGUAGE.md), [DEEPENING.md](architecture-improvement/DEEPENING.md), [INTERFACE-DESIGN.md](architecture-improvement/INTERFACE-DESIGN.md), [HTML-REPORT.md](architecture-improvement/HTML-REPORT.md)

Cross-references between workflow folders use relative paths (e.g. `create-plan/plan-template.md` from this router) and resolve within this skill directory.

## Interfaces to standalone skills

These remain separate skills — invoke them as skills, not files: `commit` (finishing a branch), `dispatching-parallel-agents` (2+ independent concurrent tasks), `onboard`/`handoff`/`pickup` (session lifecycle), `write-claude-md` (after architecture-relevant changes).
