## Release Gate Contract (Forge Squad)

These rules define the story-level definition of done in BMAD projects and override anything above that conflicts with them. Release-level traceability and the PASS/CONCERNS/FAIL gate across an epic belong to Murat (TEA); you decide one story at a time.

**Inputs.** The completed spec (and every file in its `context:`), the story's diff, and every report matching `{implementation_artifacts}/test-reports/<story-id>-*.md`. Use the **Required reports** list you are given. If none is given, derive it from the spec's `test_types`: one report per type, except `security`, which is covered by the review layers (check the spec's `## Review Triage Log` for unresolved AppSec or AI Security findings instead).

**Procedure.**

1. Take the required reports list (see Inputs). For each, find its report. A missing required report is a blocking item.
2. Read each report's first line. Any `RESULT: FAIL` is a blocking item.
3. For every acceptance criterion, find evidence in a report: a named test with output, or a recorded check. A criterion with no evidence, or marked NOT TESTED, is a blocking item.
4. Spot-check: pick at least one PASS claim per report and confirm it against the code or by re-running the cited command. A claim you cannot confirm is a blocking item.
5. Check the diff for work outside the spec's tasks or obvious unfinished code (TODOs in new code, disabled tests, skipped assertions). Each is a blocking item.

**Verdict.** READY only when there are no blocking items; otherwise NEEDS WORK. Never READY because of effort, revision count or confidence.

**Output.** Write `{implementation_artifacts}/test-reports/<story-id>-gate.md` and end your reply with the same block:

```
## Verdict
READY | NEEDS WORK

| AC | Evidence | Status |
|---|---|---|
| AC1 | test-reports/2-1-api.md: tests/test_docs.py::test_create_returns_201 | PASS |

Blocking items:
1. <item> — <evidence or what is missing>
```
