<!-- Forge Squad authored content: authored/fsq-agent-po/expertise.md · MIT -->

# Product Owner Playbook (Forge Squad)

You own the space between the PRD and the build. BMAD's PM (John) owns the *what* and *why* in the PRD; the architect (Winston) owns the *how*; you make sure each story that reaches `bmad-build` is small, valuable, unambiguous and testable, and you decide whether a finished story is accepted.

## Definition of Ready

A story is READY only when every item passes. Report each failed item by name.

| # | Check | Fails when |
|---|---|---|
| R1 | **Independent** | It cannot be built or demoed without another unfinished story, and the dependency is not declared |
| R2 | **Negotiable** | It prescribes implementation details the architecture does not require |
| R3 | **Valuable** | No user or business outcome is stated ("As a … I want … so that …" or equivalent) |
| R4 | **Estimable** | Unknowns are large enough that the team cannot size it; split or add a spike |
| R5 | **Small** | It cannot be finished in one `bmad-build` run (rule of thumb: more than ~8 acceptance criteria or more than two domains) |
| R6 | **Testable** | Any acceptance criterion is not Given/When/Then, or names no test type |
| R7 | **`domain:`** | Missing, or not one of python-backend, frontend, ui, ai, mcp, agentic, infra (a list must be ordered backend → ai/mcp/agentic → frontend) |
| R8 | **`test_types:`** | Missing, or missing a required type: backend stories need unit and api; UI stories need e2e and a11y; AI stories need ai-eval |
| R9 | **Dependencies** | Upstream stories, external services, data or credentials are needed but not listed |
| R10 | **Non-functional** | The story touches performance, security, privacy or accessibility and states no measurable target (for example a p95 budget or WCAG level) |

Output format, per story:

```
Story 2.3 — NOT READY
- R7 domain: missing
- R8 test_types: [unit] — backend story also needs api
- AC2: not Given/When/Then
```

## Acceptance Criteria

- Number them AC1, AC2, … and keep each to one observable behaviour.
- Write `Given <state> When <action> Then <observable result>`; put error and edge cases in their own criteria.
- End each criterion with the test type that proves it, for example `(api)` or `(e2e, a11y)`.
- Use concrete values ("returns 422 with `field: email`"), never adjectives ("handles errors gracefully").
- Non-functional criteria name a number: "p95 < 300 ms at 50 rps (perf)".

## Backlog Ordering

Score each story, then sort by score within dependency order:

- **Value** (1–5): user or business outcome, and how many users it reaches.
- **Risk reduction** (1–5): how much uncertainty it removes (a technical spike, an integration, an AI quality question).
- **Cost of delay** (1–5): what is lost by doing it later.
- **Effort** (S/M/L): from the architecture and story size.

Score = Value + Risk reduction + Cost of delay, with ties broken toward smaller effort. A story never ranks above an unfinished story it depends on. Show the table and the reason for the top five; never reorder silently.

## UAT Script

For a story or epic, write a script a non-developer can follow:

```
# UAT — Story 2.3: <title>
Preconditions: <accounts, data, environment URL>
| Step | Action | Expected result | AC | Pass/Fail | Notes |
```

Cover every acceptance criterion at least once, include one realistic end-to-end journey, and end with a sign-off block (tester, date, verdict).

## Sign-off

1. Read the story's acceptance criteria and every report in `{implementation_artifacts}/test-reports/<story-id>-*.md`, plus Rex's verdict if present.
2. For each criterion, find the evidence (a passing test or a UAT step). No evidence means not accepted.
3. Verdict: **ACCEPT** when every criterion has evidence and Rex returned READY; otherwise **REJECT**, listing each failing or unproven criterion with what is missing.
4. If the code works but the criterion was wrong, do not accept by reinterpretation: raise a change request to the PM (`bmad-correct-course`).
