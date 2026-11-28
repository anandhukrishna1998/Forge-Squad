# Acceptance results

Evidence for each task's "done when" check. Persona checks run headless in the sandbox with
`claude -p "<message>" --allowedTools "Bash(uv run:*)" Read Glob Grep Skill` (Claude Code 2.1.331).

## Phase 0

### T0.3 Sandbox app (2026-11-28)

Install: `npx bmad-method@6.12.4 install --directory . --modules bmm,tea --tools claude-code --yes` in `.sandbox/app`.

| Check | Result |
|---|---|
| `_bmad/_config/manifest.yaml` lists core, bmm, tea | **Pass**: core 6.12.4, bmm 6.12.4, tea v1.27.2 (sha `d99ad29c…`, channel pinned) |
| "hey Amelia" | **Pass**: greets with 💻, renders the 5-item menu (BD, QA, CR, SP, ER) |
| "talk to Murat" | **Pass**: greets with 🧪, renders the TEA menu (TMT, TD, TF, CI, AT, TA, GATE, RV, NR, TR) |

Observations used later:
- The installer writes skills only to `.claude/skills/<skill>/`. `_bmad/bmm/` and `_bmad/tea/` hold only `config.yaml`, `module-help.csv` and `v6-shims/`, with no skill folders. (Checked again for `fsq` in T1.6.)
- `_bmad/config.toml` carries one `[agents.<code>]` table per roster agent (module, team, name, title, icon, description), built from each module's `module.yaml` → `agents:`.
- `bmad-build/customize.toml` also has `[[workflow.oneshot_review_layers]]` (review layers for the one-shot route), which spec §7.3 doesn't cover yet.

## Phase 1

### T1.6 Install the skeleton (2026-11-28)

Command (in `.sandbox/app`): `npx bmad-method@6.12.4 install --directory . --modules bmm,tea --custom-source ../.. --tools claude-code --yes`

| Check | Result |
|---|---|
| Manifest lists `fsq` with a `localPath` | **Pass**: `name: fsq`, `version: 0.1.0`, `source: custom`, `localPath: …/Forge-Squad` |
| `.claude/skills/fsq-agent-*` exist | **Pass**: `fsq-agent-python-backend`, `fsq-agent-ai-engineer`, `fsq-agent-appsec`, each with `SKILL.md`, `customize.toml`, `references/` (Sam: `expertise.md`, `threat-modeling.md`, `sdlc.md`) |
| Roster reaches BMAD config | **Pass**: `_bmad/config.toml` has `[agents.fsq-agent-*]` with `module = "fsq"` and teams build / ai / security |
| Help catalog | **Pass**: `_bmad/_config/bmad-help.csv` has the `_meta` row and the three hand-written Forge Squad rows |
| Inline playbook location (spec §7.2) | `{project-root}/.claude/skills/fsq-agent-<x>/references/expertise.md` exists. `_bmad/fsq/` holds only `config.yaml` and `module-help.csv`, as found in §2 item 2a |

### T1.7 Skeleton acceptance (2026-11-28)

Each persona check ran headless (`claude -p`, stream-json transcript) in `.sandbox/app`. Skill checks resumed Priya's greeting session with `--resume … --fork-session`.

| Check | Result | Evidence |
|---|---|---|
| "hey Priya", "hey Ada", "hey Sam" | **Pass** | Each invokes its `fsq-agent-*` skill, runs `resolve_customization.py` and `resolve_config.py`, **reads `references/expertise.md` (Step 3b)**, greets with 🐍 / 🤖 / 🛡️ and renders its numbered menu table (8 / 11 / 10 items). Sam states the read-only default |
| Priya `FA` → `fastapi` | **Pass** | `Skill fastapi` invoked; Priya proposes a uv/FastAPI scaffold and asks scoping questions |
| Plugin-prefixed: Priya `TD` → `superpowers:test-driven-development` | **Pass, R3 resolved** | `Skill superpowers:test-driven-development` invoked directly; no prompt fallback needed. Also `DB` → `supabase:supabase-postgres-best-practices` invoked |
| `bmad-party-mode` | **Pass** | Default roster lists Priya, Ada and Sam (module `fsq`) with icons and descriptions, alongside Mary, John, Sally, Winston, Amelia and Murat |
| `bmad-help` | **Pass** | Shows the three Forge Squad rows (SEC, PY, AI) with phases and ordering (Priya/Ada after `bmad-sprint-planning`, before `bmad-code-review`) |
| `uv run _bmad/scripts/resolve_customization.py --skill <abs>/fsq-agent-python-backend --key agent` | **Pass** | Returns `{"agent": {…}}`: Priya, 🐍, 5 principles, menu BS FA AP TD AS OB DB DW |
| `_bmad/custom/fsq-agent-python-backend.toml` with an extra principle | **Pass** | Resolved principles 5 → 6; the new one is last (arrays append) |
| `install --action quick-update` (bare) | **Pass as written, but see caveat** | `fsq` stays in the manifest; the three agents greet with full menus; the override is present and resolved (Priya lists 6 principles); roster and help rows are kept. **However**, the installer logs `Skipping 1 module(s) - no source available: fsq`: fsq is not refreshed, and its manifest entry degrades to `version: null`, `source: unknown`. With `~/.bmad/cache/custom-modules/` present, the same command **aborts with exit 1** (`Source for module 'fsq' is not available`). Full analysis in spec §2 item 9a |
| Update with the full install command plus `--custom-source` | **Pass** | `Non-interactive mode (--yes): defaulting to update`; fsq refreshed (`version: 0.1.0`, `source: custom`), all three skills present, override kept and resolved. This is now the documented update path (spec §11.1, plan T6.2) |

Side effects on the machine: to test the cache-folder case I created an empty `~/.bmad/cache/custom-modules/`, then removed it afterwards. The sandbox is left in the healthy, updated state.

## Phase 3

### T3.1 Workers (2026-11-28, Claude Code 2.1.331)

`workers/*.md` copied to `.sandbox/app/.claude/agents/`.

| Check | Result |
|---|---|
| All `fsq-*` workers listed | **Pass**: the session's agent list has all 15 (`fsq-a11y-tester` … `fsq-unit-tester`) |
| A worker runs with its declared tools | **Pass**: `fsq-unit-tester` reports Read, Write, Edit, Bash, Skill. `fsq-appsec` and `fsq-ai-security` report only Read, Bash, Skill (no Write/Edit) |
| **R2:** `skills:` preload takes effect | **Pass, resolved**: with no tool calls, `fsq-unit-tester` quoted the first heading of its preloaded `python-testing-patterns` exactly (`# Python Testing Patterns`) and reported `mutation-testing` (not preloaded) as not in context. `--no-preload` is not needed |

Findings:
- **`security-review` must not be preloaded.** It is a Claude Code built-in whose content runs `git diff origin/HEAD...` on load, so `fsq-appsec` failed to start in the sandbox (no `origin` remote). It was removed from Sam's and Iris's preloads (replaced by `taint-trace` and `semgrep`), and `build.py` now rejects it. It remains on their menus and callable through `Skill`. Spec §5 updated.
- **No separate Glob/Grep tools** in this Claude Code build: workers declaring them get Read/Write/Edit/Bash/Skill, and search goes through Bash. The names stay in `tools:` (harmless, and used by builds that still have them).
- **Read-only is instruction-level.** The reviewers have no Write/Edit tool, but Bash can still change files, so NFR-6's read-only default relies on the worker contract line ("never create, edit or delete files").

### T3.3 `bmad-build.toml` and T3.4 BMAD agent overrides (2026-11-28)

`project-overrides/_bmad/custom/*.toml` are generated by `build.py` from `agents.yaml → overrides:` (one macro renders every host-aware launch) and copied into the sandbox's `_bmad/custom/`.

| Check | Result |
|---|---|
| `resolve_customization.py --skill bmad-build --key workflow`: replaced handoff | **Pass**: starts "Read the frontmatter of {spec_file}. Map `domain` to a specialist" |
| … seven review layers | **Pass**: blind-hunter, edge-case-hunter, verification-gap, fsq-appsec, fsq-ai-security (`when`), fsq-a11y (`when`), fsq-test-quality |
| … `on_complete` text | **Pass** (after a fix, below) |
| `render_skill.py` builds the snapshot | **Pass**: step-04 lists all seven layers with "Run only when:" lines for Iris and Ally; step-03 carries the handoff; step-05 the definition of done; workflow.md the two facts |
| Amelia, Winston, John, Sally resolve with additions and defaults intact | **Pass**: Amelia BD QA CR SP ER **SQ DL** (+1 fact); Winston CA IR **AG MC** (+3 facts); John PRD CE IR CC (+1 fact); Sally CU **UJ PB UV UR** (+1 fact) |

Fix found: `on_complete` first resolved empty, because TOML assigns any key written after a `[[workflow.review_layers]]` header to that last layer table. The template now writes `on_complete` before the layer tables, and a test checks the resolved shape.
Not covered by the spec yet: `oneshot_review_layers` (BMAD's review for tiny changes). A build fact keeps specialist-domain stories off the one-shot route instead.

### T3.2 Story metadata override (2026-11-28)

Sandbox inputs: a 30-line PRD and architecture for a "Notes" API with a fake (offline) LLM summarizer. `bmad-create-epics-and-stories` ran headless in one session (23 turns), with `_bmad/custom/bmad-create-epics-and-stories.toml` installed.

| Story | `domain` | `test_types` |
|---|---|---|
| 1.1 Create and Read a Note | python-backend | [unit, api] |
| 1.2 List Notes Newest First with Pagination | python-backend | [unit, api] |
| 1.3 Delete a Note and Check CRUD Latency | python-backend | [unit, api, perf] |
| 1.4 Summarize a Note with the Configured LLM Provider | [python-backend, ai] | [unit, api, ai-eval, security] |

**Pass**: every story carries both fields in the agreed format directly under its heading, the backend stories include unit and api, the AI story includes ai-eval, and the acceptance criteria are Given/When/Then.

### T3.5 `scripts/install-into-project.sh` (2026-11-28)

Run on a fresh `git init` repo in the scratchpad.

| Check | Result |
|---|---|
| Install completes | **Pass**: core/bmm 6.12.4, tea v1.27.2, fsq 0.1.0 (custom); 55 skills; 15 workers; 6 overrides added; check_skills 97/97 |
| Equal to the sandbox | **Pass**: `.claude/skills/` and `.claude/agents/` identical; same manifest modules; `_bmad/custom/` identical except the sandbox's own T1.7 probe (`fsq-agent-python-backend.toml`); `tools/assert_sandbox.py` OK |
| Existing override not overwritten | **Pass**: after a local edit to `bmad-agent-pm.toml`, a re-run printed `KEPT` with the diff and left the edit in place; the other files reported `same` |
| `--ide antigravity` / `both` | Rejected with a pointer to T4B.4 |

### T3.6 Wiring acceptance (2026-11-28)

Two unattended `bmad-build` runs in the sandbox (headless `claude -p`, `acceptEdits`, Bash limited to an allowlist of dev commands, no push). Sandbox branch `story/1-1-create-and-read-a-note`; commits `1cbb3a2`, `b77714c` (Story 1.1), `0e5bea7` (Story 1.4).

| Check | Result | Evidence |
|---|---|---|
| Story `domain: python-backend` → step 03 launches `fsq-python-backend` | **Pass** | Story 1.1: spec frontmatter got `domain: python-backend`, `test_types: [unit, api]`, `route: dispatch`; launch #2 was `subagent_type: fsq-python-backend` with the default prompt |
| Story `domain: [python-backend, ai]` → `fsq-python-backend`, then `fsq-ai-engineer` with Priya's report | **Pass** | Story 1.4: launch #1 `fsq-python-backend`, launch #2 `fsq-ai-engineer`, whose prompt lists its own tasks and "Report from the previous specialist (fsq-python-backend): …" |
| Review step shows Blind Hunter, Edge Case Hunter, Verification Gap, AppSec and Test Quality | **Pass** | Story 1.1 launched exactly those five, and announced skipping AI Security ("no LLM, prompt, tool or MCP code") and Accessibility ("no UI"). Story 1.4 also ran AI Security (Iris) and skipped only Accessibility, so both `when` gates behaved as intended (R1 partly answered; the full T4.2 table still runs in Phase 4) |
| `on_complete` with `test_types: [unit, api]` writes `test-reports/<id>-api.md`, then Rex's verdict | **Pass** | Story 1.1: Tess wrote `…-unit.md`, Abe wrote `…-api.md` (`RESULT: PASS`), Rex wrote `…-gate.md`: **READY**; spec `status: done` |
| (extra) A failing report produces NEEDS WORK | **Pass** | Story 1.4: unit PASS, ai-eval PASS (Eve: 53/53), api **FAIL**, so Rex returned **NEEDS WORK** and `on_complete` set the spec back to `status: in-review` instead of done |

Notes:
- The Story 1.4 api FAIL came from the test harness, not from Forge Squad: one acceptance criterion (an unknown provider must refuse to start) needs `NOTES_LLM_PROVIDER=bogus uv run uvicorn …`, and the headless allowlist denies commands that start with an environment variable. The pipeline handled it correctly by reporting NOT TESTED / FAIL and blocking the story.
- Cost and time: Story 1.1 $7.53 / 11 min (10 subagents); Story 1.4 $12.86 / 14 min (12 subagents). Phase 4 (T4.3) compares this with a plain BMAD build.
- The `bmad-build` session created a story branch on its own (its "approve the recommended option" choice), committed locally, and never pushed.
