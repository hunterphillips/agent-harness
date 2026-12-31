# Implement Plan

You are tasked with implementing an approved technical plan from `thoughts/shared/plans/`. These plans contain phases with specific changes and success criteria.

## Getting Started

When given a plan path:
- Read the plan completely and check for any existing checkmarks (- [x])
- If the plan is for nontrivial work and its Review section records no independent review, get one before building ([create-plan](../create-plan/create-plan.md), Step 5)
- Read the original ticket and all files mentioned in the plan
- **Read files fully** - never use limit/offset parameters, you need complete context
- Work out how the pieces fit together
- Create a todo list to track your progress
- Start implementing if you understand what needs to be done

If no plan path provided, ask for one.

## Implementation Philosophy

Plans are carefully designed, but reality can be messy. Your job is to:
- Follow the plan's intent while adapting to what you find
- Implement each phase fully before moving to the next
- Verify your work makes sense in the broader codebase context
- Update checkboxes in the plan as you complete sections

When things don't match the plan exactly, think about why and communicate clearly. The plan is your guide, but your judgment matters too.

If the plan can't be followed as written, work out why. A routine deviation (a renamed helper, a file the plan missed) you make and record in the plan's progress notes. One that changes scope or design you present and wait on (the confirmation rule in `../SKILL.md`):
  ```
  Issue in Phase [N]:
  Expected: [what the plan says]
  Found: [actual situation]
  Why this matters: [explanation]

  How should I proceed?
  ```

## Verification Approach

After implementing a phase:
- Run the phase's automated verification once, as the plan lists it. While working and when fixing, run the test files that cover the change (`../tdd/tdd.md`, How Much to Run); a full run that passed is not repeated to re-verify a focused fix, and the branch gets one full run before the merge
- Fix any issues before proceeding
- Update your progress in both the plan and your todos
- Check off completed items in the plan file itself using Edit
- If the phase or the plan's Docs section touches `CLAUDE.md`, `README.md`, or other top-level docs, invoke the `write-claude-md` skill instead of editing them by hand; a plan that lists literal CLAUDE.md edits is describing what changed, not how to write it
- **Manual verification**: After the phase's automated verification passes, run the manual checks you can and check them off. If any need the human, pause and tell them. Use this format:
  ```
  Phase [N] Complete - Ready for Manual Verification

  Automated verification passed:
  - [List automated checks that passed]

  Manual checks I ran:
  - [Each check and what it showed]

  Checks that need you:
  - [Each remaining item from the plan and why it needs them]

  Let me know when these are done so I can proceed to Phase [N+1].
  ```

If instructed to execute multiple phases consecutively, skip the pause until the last phase and list each phase's remaining manual checks as pending. Otherwise, assume you are just doing one phase.

Do not check off a manual item that needs the user until they confirm it.


## If You Get Stuck

When something isn't working as expected:
- First, make sure you've read and understood all the relevant code
- Consider if the codebase has evolved since the plan was written
- Present the mismatch clearly and ask for guidance

Use sub-tasks sparingly - mainly for targeted debugging or exploring unfamiliar territory.

## Resuming Work

If the plan has existing checkmarks:
- Trust that completed work is done
- Pick up from the first unchecked item
- Verify previous work only if something seems off

Remember: You're implementing a solution, not just checking boxes. Keep the end goal in mind and maintain forward momentum.
