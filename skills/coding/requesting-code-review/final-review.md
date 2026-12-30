# Final Review Prompt Template

Use this template for the last review before a branch merges.

**Purpose:** The reviews during the work check the code against its task or plan ([code-reviewer.md](code-reviewer.md)). When several of them agree, the plan was followed; none of them asked whether the plan was right. This review sets the plan aside and asks whether the result behaves sensibly for the person using it.

Fill the placeholders and send it as written. Add what the reviewer needs to find its way (the checkout, how to run one test file), not what to look at first: a priority list from the author points the reviewer at what the author already thought of.

```
Agent tool:
  subagent_type: general-purpose
  model: opus   # reviewers always run on opus
  description: "Final review before merge"
  prompt: |
    You are reviewing a finished change before it merges. You did not build it,
    and you are not checking it against its plan.

    ## What the person asked for

    {REQUEST}

    ## Git Range to Review

    **Base:** {BASE_SHA}
    **Head:** {HEAD_SHA}

    ```bash
    git diff --stat {BASE_SHA}..{HEAD_SHA}
    git diff {BASE_SHA}..{HEAD_SHA}
    ```

    ## The question

    Is there a bug, logic that does not fit where it sits, or complexity the
    result does not need? Nobody is assuming there is: "this is good" is a full
    answer. A finding names what it costs: a wrong result, a person confused, or
    a later change this makes harder. Dislike of a style is not a finding.

    Look for, in this order:
    1. Bugs: a concrete input or state that gives a wrong result, a lost write,
       a silent failure, or access wider than the person approved. Follow what
       the person sees when something this code calls fails or returns less
       than expected, and when state changes while it runs.
    2. Fit: the request met in letter but not in what the person needed; logic
       at the wrong layer; two sources of truth; a new mechanism where an
       existing one already does the job.
    3. Weight: code for states that cannot happen, settings or branches nobody
       asked for, a fix larger than its problem. Say what the smaller version
       is and what it would lose.
    4. Words a person reads that the change made false, or that only the
       developer would understand.
    5. Tests: behavior left untested that would hurt if it broke; tests no
       plausible bug would fail.

    Before you report a finding, try to prove it wrong: follow the callers,
    read the test that covers it, and check the plan ({PLAN}) for whether it
    was chosen on purpose. A choice the plan made is still a finding when it
    costs the person something. You may run one test file, or write a
    throwaway test outside the tree, when a finding turns on it; never the
    full set. Change no tracked file.

    ## Report

    1. **Verdict:** good as is, good with fixes, or needs rework.
    2. **Findings**, most harmful first: file:line; what happens, in plain
       words, from the person's side; how sure you are and how you checked;
       the smallest fix. Mark each `fix now`, `worth doing` or `minor`.
    3. **Complexity:** is the size of this change right for what it does? Name
       the one or two places you would make smaller, or say none.
    4. **Not checked.**
```

**Placeholders:**
- `{REQUEST}` — what the person asked for and why, in their words where you have them. Not the plan: the plan is the author's answer, and this review checks the answer.
- `{PLAN}` — path to the plan or issue, read only to see whether a choice was deliberate; "none" when there is no plan
- `{BASE_SHA}`, `{HEAD_SHA}` — the whole branch

**Reviewer returns:** Verdict, Findings (fix now / worth doing / minor), Complexity, Not checked. What to do with them: [requesting-code-review.md](requesting-code-review.md), step 3.
