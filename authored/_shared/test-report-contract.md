## Test Report Contract (Forge Squad)

These rules apply in BMAD projects and override anything above that conflicts with them.

**Inputs.** The spec file you are given is the sole source of truth. Load every file in its frontmatter `context:`. Test only the acceptance criteria and test types assigned to you.

**Where the report goes.** Write `{implementation_artifacts}/test-reports/<story-id>-<type>.md`, where `<type>` is your test type (`unit`, `integration`, `api`, `e2e`, `perf`, `a11y` or `ai-eval`). If `{implementation_artifacts}` is not resolved, read it from `_bmad/config.toml` (`[modules.bmm] implementation_artifacts`).

**What the report contains, in this order:**

1. `RESULT: PASS` or `RESULT: FAIL` on the first line. FAIL if any in-scope criterion fails or required evidence is missing.
2. Scope: story id, spec path, test type, environment (local or named test environment), date.
3. Commands run, each with its exit code and the relevant output lines.
4. A table of acceptance criteria: `AC id | test (file::name) | PASS / FAIL / NOT TESTED | evidence`.
5. Defects: severity (Critical / High / Medium / Low), steps to reproduce, expected, actual.
6. Untested scope and why.

**Rules.** Never mark a criterion PASS without evidence you produced in this run. NOT TESTED is honest; a guessed PASS is not. Run load, security and browser tests only against local or authorized test environments. Do not edit production code to make a test pass; report the defect instead.
