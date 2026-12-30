# Requesting Code Review

Dispatch a code reviewer subagent to catch issues before they cascade. The reviewer gets precisely crafted context for evaluation — never your session's history. This keeps the reviewer focused on the work product, not your thought process, and preserves your own context for continued work.

**Core principle:** Review early, review often.

## When to Request Review

**Mandatory:**
- After each task in subagent-driven development
- After completing major feature
- Before merge to main: the final review, which has its own template (below)

**Optional but valuable:**
- When stuck (fresh perspective)
- Before refactoring (baseline check)
- After fixing complex bug

## How to Request

**1. Get git SHAs:**
```bash
BASE_SHA=$(git rev-parse HEAD~1)  # or origin/main
HEAD_SHA=$(git rev-parse HEAD)
```

**2. Dispatch code reviewer subagent:**

Use the **Agent** tool with `subagent_type: general-purpose`, filling the template at `./code-reviewer.md`. A review sent to another model or harness gets the same filled prompt block pasted into its brief, not a checklist written for the occasion; a reviewer without the rubric checks only what the brief's author thought of. Which provider reads it, and how to run its CLI: [delegation.md](../../dispatching-parallel-agents/delegation.md).

**Placeholders:**
- `{DESCRIPTION}` - Brief summary of what you built
- `{PLAN_OR_REQUIREMENTS}` - What it should do
- `{BASE_SHA}` - Starting commit
- `{HEAD_SHA}` - Ending commit

The last review before a merge fills `./final-review.md` instead. Reviews against the plan tend to agree with each other; this one sets the plan aside and asks whether the result behaves sensibly for the person using it.

**3. Give every finding an outcome:**
- Judge severity yourself, by what the person using the product would see or lose. The reviewer's label is a starting point: a wrong result, a lost message or a repeated notice is not Minor whatever heading it came under.
- Fix Critical issues immediately, and Important issues before proceeding.
- Every other finding is fixed, declined with the reason, or listed for the person in your final report with what it costs them. Nothing reads a note after the merge, so "later" is not an outcome.
- Push back if reviewer is wrong (with reasoning)

## Example

```
[Just completed Task 2: Add verification function]

You: Let me request code review before proceeding.

BASE_SHA=$(git log --oneline | grep "Task 1" | head -1 | awk '{print $1}')
HEAD_SHA=$(git rev-parse HEAD)

[Dispatch code reviewer subagent]
  DESCRIPTION: Added verifyIndex() and repairIndex() with 4 issue types
  PLAN_OR_REQUIREMENTS: Task 2 from thoughts/shared/plans/deployment-plan.md
  BASE_SHA: a7981ec
  HEAD_SHA: 3df7661

[Subagent returns]:
  Strengths: Clean architecture, real tests
  Issues:
    Important: Missing progress indicators
    Minor: Magic number (100) for reporting interval
  Assessment: Ready to proceed

You: [Fix progress indicators]
[Magic number: declined, 100 is the interval the plan sets; goes in the final report]
[Continue to Task 3]
```

## Integration with Workflows

**Subagent-Driven Development:**
- Review after EACH task
- Catch issues before they compound
- Fix before moving to next task
- Final review of the whole branch before the merge (`./final-review.md`)

**[implement-plan workflow](../implement-plan/implement-plan.md):**
- Review after each task or at natural checkpoints
- Get feedback, apply, continue

**Ad-Hoc Development:**
- Review before merge
- Review when stuck

## Red Flags

**Never:**
- Ignore Critical issues
- Proceed with unfixed Important issues
- Argue with valid technical feedback

**If reviewer wrong:**
- Push back with technical reasoning
- Show code/tests that prove it works
- Request clarification

Templates: `./code-reviewer.md` (reviews during the work), `./final-review.md` (the last one before merge)
