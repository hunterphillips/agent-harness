# Implementation Plan Template

Write plans to `thoughts/shared/plans/YYYY-MM-DD-ENG-XXXX-description.md`:

- `YYYY-MM-DD` — today's date
- `ENG-XXXX` — ticket number (omit if no ticket)
- `description` — brief kebab-case description

Examples: `2025-01-08-ENG-1478-parent-child-tracking.md`, `2025-01-08-improve-error-handling.md`

## Template

````markdown
# [Feature/Task Name] Implementation Plan

## Overview

[Brief description of what we're implementing and why]

## Review

[Who reviewed this plan independently and what changed, or why the review was skipped]

## Current State Analysis

[What exists now, what's missing, key constraints discovered]

## Desired End State

[A specification of the desired end state after this plan is complete, and how to verify it]

### Key Discoveries:

- [Important finding with file:line reference]
- [Pattern to follow]
- [Constraint to work within]

## What We're NOT Doing

[Explicitly list out-of-scope items to prevent scope creep]

## Implementation Approach

[High-level strategy and reasoning]

## Phase 1: [Descriptive Name]

### Overview

[What this phase accomplishes]

### Changes Required:

#### 1. [Component/File Group]

**Files**: `path/to/file.ext`, `path/to/other.ext` (every file this group creates or modifies, as far as research shows)
**Depends on**: none | 1.2, Phase 1 (groups or phases whose output this one consumes, including a type, message format, or API another group defines, even when the files are different)
**Changes**: [Summary of changes]

```[language]
// Specific code to add/modify
```

### Success Criteria:

#### Automated Verification:

- [ ] B1, B2: empty and error states covered: `make test-component`
- [ ] Migration applies cleanly: `make migrate`
- [ ] Unit tests pass: `make test-component`
- [ ] Type checking passes: `npm run typecheck`
- [ ] Linting passes: `make lint`
- [ ] Integration tests pass: `make test-integration`
- [ ] Stated cost holds: one read per request at 50 items, counted not timed: `make test-component`

#### Manual Verification:

- [ ] B3: loading state visible on a slow connection
- [ ] Feature works as expected when tested via UI
- [ ] Edge case handling verified manually
- [ ] No regressions in related features

`Files` and `Depends on` let the executor see which groups can run at the same time (`subagent-driven-development` groups ready, non-overlapping tasks into waves). List what research found; a shared file nobody thought of surfaces as a merge conflict at execution, not as a bug, so a best-effort list is enough. The list schedules work; it is not a fence around the implementer.

Cite the behavior invariants (`B<n>`) from the design doc or PRD on the criteria that prove them; every invariant the plan touches should appear on at least one criterion. Plans for trivial fixes have no invariants to cite.

**Implementation Note**: After the automated verification passes, run the manual checks you can, then hand the human the ones that need them before starting the next phase. An executor told to run the plan through, or running unattended, lists those as pending instead (confirmation rule in `coding/SKILL.md`).

---

## Phase 2: [Descriptive Name]

[Similar structure with both automated and manual success criteria...]

---

## Testing Strategy

### Unit Tests:

- [What to test]
- [Key edge cases]

### Integration Tests:

- [End-to-end scenarios]

### Manual Testing Steps:

1. [Specific step to verify feature]
2. [Another verification step]
3. [Edge case to test manually]

## Performance Considerations

[None when nothing here runs repeatedly or grows with data. Otherwise, numbers at production size: for scheduled or per-event work, runs per day and what one run consumes; for a request or loop that reads stored data, reads or calls per request. Each number the plan commits to is also an automated success criterion: a test that counts it on a fixture large enough to tell linear growth from quadratic, not a measurement period.]

## Migration and Stored References

[If applicable: how existing data and systems move to the new shape. When the plan stores a reference to another record (an id, a name, a path): what happens to this record when that one is deleted, renamed, or recreated under a new id, and what this record leaves behind when it is deleted. An answer that needs code is a change in a phase, with a criterion.]

## Docs

[What a reader of `CLAUDE.md`, `README.md`, or `docs/` needs to know after this plan: the new or moved component, the changed command, the dropped convention. List what changed, never the edits; the implementer refreshes those files with `/write-claude-md`, which keeps them short and cuts what is stale.]

## References

- Original ticket: `#42` or `thoughts/shared/tickets/<file>.md` (the tracker conventions in `../to-issues/tracker-conventions.md` set the layout)
- Related research: `thoughts/shared/research/[relevant].md`
- Similar implementation: `[file:line]`
````
