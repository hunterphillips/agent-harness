# Test-Driven Development

## Philosophy

**Core principle**: Tests should verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't. A test that breaks when you rename an internal function, with behavior unchanged, was testing implementation. Mock at system boundaries only (external APIs, time, randomness), never your own modules.

A fix for a review finding gets a test only when a real person could hit the case, or a miss would cost money, data, privacy or access. Otherwise fix it and say so in the report; a test that has to inject a failure or force a race to reach the line guards nothing a user will meet.

## Anti-Pattern: Horizontal Slices

Write one test at a time, not all tests first and then all implementation. Tests written in bulk test imagined behavior and the shape of things (data structures, signatures) rather than what callers see, and they pass when behavior breaks. Work in vertical slices: one test, the code that passes it, then the next test, informed by what the last cycle taught you.

## Workflow

### 1. Planning

When exploring the codebase, use the project's domain glossary so that test names and interface vocabulary match the project's language, and respect ADRs in the area you're touching.

In an interactive session, when the request leaves the public interface or the behaviors to test open, agree on them with the user before writing code. An unattended run or a plan execution takes them from the issue or plan and records its choices in the report. Look for [deep modules](../architecture-improvement/LANGUAGE.md) (a lot of behaviour behind a small interface), and list behaviors to test, not implementation steps. You can't test everything: put the effort into critical paths and complex logic.

### 2. Red-green loop

Start with one tracer-bullet test that proves the path works end to end. Then, for each remaining behavior:

```
RED:   write the next test → it fails
GREEN: write only enough code to pass it → it passes
```

Don't anticipate future tests.

### 3. Refactor

After all tests pass, remove duplication, deepen modules, and fix what the new code reveals about the existing code. Run the tests for what you refactored after each step. Never refactor while RED.

## How Much to Run

Tests scale to the change. The full set proves a branch, not an edit.

- After each change, run the test files that cover what changed, and say in one line which and why.
- A fix round reruns only what it touched, plus anything the review or the failure named.
- The full set runs once per branch, before the merge, by whoever merges; never by an implementer or a fix round. A full run that already passed is not rerun to re-verify a focused fix.
- After a full run fails, scope the rerun by what the fix changed, not by what failed. A fix confined to test files reruns the tests that read those files, because no product code changed and another full run cannot find a side effect. A fix that touches product code, or a failure not yet explained, gets the full set again. Say in the report which you did.
- A project that ships a test selector (named in its CLAUDE.md, such as a `test:changed` script) is run through it instead of choosing files by hand. Either way, choosing by import misses a test that repeats a literal: after changing shown text, a constant, or a field name, search the tests for the old value and run the files that match.
- Unsure of a change's reach? Widen to the suite for that layer, not to everything.
- Main moved under you before the merge? Rebase, rerun the touched tests, and merge. A rebase does not restart the full set.
- CI's full run on push is part of the net; count it when deciding whether a local full run adds anything.
