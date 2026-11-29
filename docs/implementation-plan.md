# Forge Squad — Implementation Plan

Companion to [spec.md](spec.md); section numbers like §7.2 refer to the spec. Every task lists its outputs and a **done when** check. Tasks are sized for a single working session.

**Strategy: lean first, automate second.**
- Phase 1 hand-writes three agents to prove the BMAD integration works.
- Phase 2 only then builds the import, sanitize and build tooling, and generates all agents from `agents.yaml`.

This way no tooling gets written against an integration that hasn't been checked.

| Phase | Outcome | Effort |
|---|---|---|
| 0 | Toolchain + sandbox with BMAD and TEA working | ½ day |
| 1 | Walking skeleton: Priya, Ada and Sam installed as a module | 1 day |
| 2 | Tooling + all core agents generated from `agents.yaml` | 2 days |
| 3 | Workers + BMAD wiring (routing, review layers, definition of done) | 1 day |
| 4 | Pilot app end to end + tuning | 2–3 days |
| 4B | Google Antigravity support (inline mode, skill sync) | 1–2 days |
| 5 | Optional agents and extras | +1 day each |
| 6 | Release v0.1 + maintenance routine | ½ day, then monthly |

---

## Phase 0 — Prerequisites and sandbox

### T0.1 Toolchain check
- **Do:**
  - Run `node -v` (≥ 20.12), `uv --version`, `gh auth status`, `git --version` and `claude --version`.
  - Note the Claude Code version: R2 (subagent `skills:` support) depends on it.
- **Done when:** every command succeeds; versions are recorded in `docs/environment.md`.

### T0.2 Repo scaffolding
- **Do:**
  - Add `LICENSE` (MIT, Forge Squad's own content), `pyproject.toml` (uv project; deps `jinja2`, `pyyaml`, `tomli-w`; dev dep `pytest`) and an empty `Makefile` with targets `import sanitize build check validate sandbox`.
  - Create the empty directories from spec §6.
  - Add `.sandbox/` to `.gitignore`.
- **Done when:** `uv sync` succeeds and `make` lists the targets.

### T0.3 Sandbox app
- **Do:**
  - `mkdir -p .sandbox/app && cd .sandbox/app && git init`
  - `npx bmad-method@6.12.4 install --directory . --modules bmm,tea --tools claude-code --yes`
- **Done when:**
  - `_bmad/_config/manifest.yaml` lists `core`, `bmm` and `tea` (tea at v1.27.2);
  - in Claude Code opened on `.sandbox/app`, "hey Amelia" shows her menu and "talk to Murat" activates TEA.

### T0.4 Record BMAD reference files
- **Do:** copy these from the installed sandbox into `tests/fixtures/bmad-6.12.4/` as read-only references for templating and regression:
  - `bmad-agent-dev/SKILL.md` and `customize.toml`;
  - `bmad-build/customize.toml`;
  - `_bmad/config.toml`.
- **Done when:** the fixtures are committed with a note of the BMAD version.

---

## Phase 1 — Walking skeleton (3 agents, by hand)

### T1.1 Module manifest files
- **Do:** hand-write these from spec §8.2–§8.4, containing only Priya, Ada and Sam:
  - `.claude-plugin/marketplace.json`
  - `src/skills/module.yaml`
  - `src/skills/module-help.csv` (both at the common parent of the skills; spec §2 item 2a)
- **Done when:** the JSON and YAML parse, and the CSV has 13 columns per row.

### T1.2 Priya (`fsq-agent-python-backend`)
- **Do:**
  - `SKILL.md`: copy the fixture `bmad-agent-dev/SKILL.md`, replace the identity and overview, and add Step 3b (§8.5).
  - `customize.toml`: from spec §8.1 (Priya), with the menu items from §5.
  - `references/expertise.md`: hand-sanitize wshobson `fastapi-pro.md` at the pinned commit (rules S1, S6, S7).
- **Done when:** the files exist and `expertise.md` is ≤ 12 KB with a provenance header.

### T1.3 Ada (`fsq-agent-ai-engineer`)
- **Do:** the same, from wshobson `llm-application-dev/agents/ai-engineer.md`, with Ada's menu from §5.

### T1.4 Sam (`fsq-agent-appsec`)
- **Do:**
  - The same, from agency-agents `security/security-appsec-engineer.md`.
  - It is 535 lines, so apply S8 by hand: core rules go in `expertise.md`; "threat modeling" and "secure SDLC" sections go in `references/threat-modeling.md` and `references/sdlc.md`, loaded by menu items `TM` and `SD`.
  - Apply S3: remove the memory claims.

### T1.5 Licensing
- **Do:** add `licenses/LICENSE-wshobson-agents`, `LICENSE-agency-agents` and `LICENSE-bmad-method` (verbatim), and start `THIRD_PARTY_NOTICES.md`.
- **Done when:** every imported file is listed with repo, commit, path and license.

### T1.6 Install the skeleton into the sandbox
- **Do:** `cd .sandbox/app && npx bmad-method@6.12.4 install --directory . --modules bmm,tea --custom-source ../.. --tools claude-code --yes`
- **Done when:**
  - `_bmad/_config/manifest.yaml` lists `fsq` with a `localPath`;
  - `.claude/skills/fsq-agent-*` exist.

### T1.7 Skeleton acceptance (resolves R3)

| Check | Pass |
|---|---|
| "hey Priya", "hey Ada", "hey Sam" | Each greets with its icon and renders its menu table |
| Choose `FA` (skill `fastapi`) on Priya | The `fastapi` skill loads |
| Choose a **plugin-prefixed** skill (Priya `TD` → `superpowers:test-driven-development`) | The skill loads. **If not:** switch prefixed items to a `prompt = "Invoke the superpowers:test-driven-development skill"` fallback and record it in the spec |
| `bmad-party-mode` | Lists Priya, Ada and Sam with their descriptions |
| `bmad-help` | Shows the three Forge Squad rows |
| `uv run _bmad/scripts/resolve_customization.py --skill <abs path to fsq-agent-python-backend> --key agent` | Returns the merged agent JSON |
| Add `_bmad/custom/fsq-agent-python-backend.toml` with an extra principle | The principle appears in the resolved JSON; the override mechanism works |
| `npx bmad-method@6.12.4 install --directory . --action quick-update` (spec §11.1) | `fsq` is still in the manifest, the three agents still greet, and the `_bmad/custom/` override is still present and resolved |
| Update with the full install command (`install --directory . --modules bmm,tea --custom-source ../.. --tools claude-code --yes` on an existing install; spec §2 item 9a) | fsq is refreshed (manifest `version`/`source` restored), agents greet, and the override is still present and resolved |

**Exit gate:** all rows pass. Commit as `feat: walking skeleton with Priya, Ada, Sam`.

---

## Phase 2 — Tooling and all core agents

### T2.1 `agents.yaml`
- **Do:**
  - Write entries for every phase-1 and phase-2 agent in spec §4: Paula, Priya, Leo, Uma, Ada, Max, Nova, Tess, Abe, Pia, Flash, Ally, Eve, Rex, Sam and Iris.
  - Fill in sources from §4, menus from §5, personas, principles, worker settings, and `split:` rules for Nova, Sam and Uma.
- **Done when:** the schema validation added in T2.4 passes.

### T2.2 `tools/import_sources.py`
- **Do:**
  - For every source, fetch `gh api repos/<repo>/contents/<path>?ref=<sha>` with the raw header into `vendor/<repo>/<path>`.
  - Write `sources.lock.yaml` with `{repo, ref, path, sha256, license}`. Read the license from `gh api repos/<repo> --jq .license.spdx_id` and allow only `MIT` or `Apache-2.0`.
  - `--check-updates` compares each file at the repo's HEAD with the pinned version and prints the changed paths.
- **Tests:** a fixture fetch through a mocked `gh`; sha mismatch detection; license rejection.
- **Done when:** `make import` vendors all sources and the second run is a no-op.

### T2.3 `tools/sanitize.py`
- **Do:**
  - Implement S1–S9 (spec §8.7) as separate, unit-tested functions.
  - Output goes to `src/skills/<code>/references/expertise.md` plus split files.
  - S5 flags are written to `sources.lock.yaml → approvals:` as `pending`, and the build fails until each is set to `approved`.
- **Tests:** one fixture per rule:
  - a VoltAgent file with the protocol (S2);
  - an agency-agents file with memory claims (S3);
  - a file with a `curl` line (S5);
  - a 30 KB file that must split (S8).
- **Done when:**
  - `make sanitize` produces all expertise files;
  - `grep -r requesting_agent src/` is empty;
  - every file is ≤ 12 KB.

### T2.4 `tools/build.py`
- **Do:**
  - Validate `agents.yaml`: required fields; every SKILL.md `name:` equals its folder name (the installer silently skips mismatches, spec §2 item 2a); unique, 2-letter menu codes; `DW` present when there is a worker; `TR` present for testers.
  - Render `templates/SKILL.md.j2` (from the T0.4 fixture with Step 3b), `customize.toml.j2` and `worker.md.j2`.
  - Regenerate `src/skills/module.yaml` (keeping the hand-written header fields), `src/skills/module-help.csv` and the `.claude-plugin/marketplace.json` skills list.
  - `--no-preload` omits the worker `skills:` field (R2).
- **Tests:**
  - golden-file tests against the Phase 1 hand-written agents;
  - after `make build`, `git diff src/skills/fsq-agent-python-backend` is empty, or only differs in documented ways.
- **Done when:** `make build` is deterministic (two runs produce no diff).

### T2.5 `tools/check_skills.py`
- **Do:**
  - Collect every `skill =` from the generated `customize.toml` files and every worker `skills:` entry.
  - Resolve each name against `~/.claude/skills/*/SKILL.md`, project `.claude/skills/`, and the skills folders of enabled plugins. Plugin skills are `<plugin>:<skill>`; find the plugin install folders under `~/.claude/plugins/`.
  - Print `MISSING <skill> ← <agent> <menu-code>` for each miss and exit 1.
- **Done when:** it passes on your machine and fails correctly when a fake skill name is added.

### T2.6 Author the custom agents
- **Do:** write the persona text and principles in `agents.yaml` for the three CUSTOM agents:
  - **Paula (PO):**
    - definition-of-ready checklist (INVEST, Given/When/Then, `domain`, `test_types`, dependencies, non-functional requirements);
    - backlog ordering by value, risk and dependencies;
    - UAT script generation;
    - accept or reject a story against its acceptance criteria.
    - Menu: `RD` readiness check, `AC` write acceptance criteria, `BO` order the backlog, `UA` UAT script, `SO` sign-off, `WS` → `product-management:write-spec`.
  - **Eve (LLM evaluator):** primary source wshobson `llm-finetuning-eval-engineer.md`, reworked from fine-tuning gating to **app-level LLM evaluation**:
    - golden sets of ≥ 20 cases per feature, with graders (exact, rubric, LLM judge);
    - judge calibration against hand labels;
    - regression thresholds, red-team cases from Iris, and cost and latency budgets.
  - **Iris (AI security):** primary source agency-agents `security-ai-generated-code-auditor.md`. Extend it with:
    - a prompt-injection threat model (direct and indirect, through tool output, retrieved docs and MCP);
    - tool and MCP least-privilege review;
    - output-handling (XSS/SQL from model output);
    - agent loop and budget limits, human-approval gates, secrets exposure, and Cedar-style tool policies (secondary source: wshobson `policy-enforcer.md`).
- **Done when:** a peer read-through (you) confirms each persona is specific and not generic, and each has 6–12 menu items.

### T2.7 Generate, install and smoke-test all agents
- **Do:** `make import sanitize build check`, then reinstall into the sandbox (T1.6 command).
- **Done when:** every agent passes the T1.7 checks (greeting, menu, one skill item, party mode, help). Record results in `docs/smoke-results.md`.

### T2.8 `make validate`
- **Do:** chain `import → sanitize → build → check → pytest → sandbox reinstall → manifest assertion` (fsq present, all `fsq-agent-*` skill folders installed).
- **Done when:** it passes from a clean clone. Commit as `feat: generate all core agents from agents.yaml`.

---

## Phase 3 — Workers and BMAD wiring

### T3.1 Workers
- **Do:**
  - `make build` emits `workers/fsq-*.md` for: Priya, Leo, Uma, Ada, Max, Nova, Tess, Abe, Pia, Flash, Ally, Eve, Rex, Sam and Iris. Paula and Cyrus are persona-only.
  - Copy them to `.sandbox/app/.claude/agents/`.
- **Done when:** in the sandbox, `/agents` lists every `fsq-*` worker. Calling one directly ("use the fsq-python-backend subagent to …") runs it with the declared tools.
- **R2 check:** confirm that the preloaded `skills:` take effect. If the field is unsupported, rebuild with `--no-preload` and record it in the spec.

### T3.2 Story metadata override
- **Do:** write `project-overrides/_bmad/custom/bmad-create-epics-and-stories.toml` (spec §7.1).
- **Done when:** generated stories in the sandbox contain `domain:` and `test_types:`.

### T3.3 `bmad-build.toml`
- **Do:** write `project-overrides/_bmad/custom/bmad-build.toml` with the persistent fact (§7.2), `implementation_handoff` (§7.2), the four review layers (§7.3) and `on_complete` (§7.4).
- **Done when:** `uv run _bmad/scripts/resolve_customization.py --skill <bmad-build path> --key workflow` shows:
  - the replaced handoff;
  - **seven** review layers (three BMAD + four Forge Squad);
  - the `on_complete` text.

### T3.4 BMAD agent overrides
- **Do:** write `bmad-agent-dev.toml`, `bmad-agent-architect.toml`, `bmad-agent-pm.toml` and `bmad-agent-ux-designer.toml` (spec §4.5), each sparse.
- **Done when:** each resolves with the added facts and menu items, and the BMAD defaults are still present.

### T3.5 `scripts/install-into-project.sh <app-dir> [--ide claude-code|antigravity|both]`
- **Do:** with the default `--ide claude-code`:
  1. Run the BMAD install with `--modules bmm,tea --custom-source <forge-squad> --tools claude-code --yes`.
  2. Copy `workers/*.md` to `<app>/.claude/agents/`.
  3. Copy `project-overrides/_bmad/custom/*` to `<app>/_bmad/custom/`, without overwriting existing files; print a diff instead.
  4. Run `check_skills.py`.
- The `antigravity` and `both` options are added in T4B.4.
- Write the §7 instructions host-aware from the start (spec §3.3), so the overrides need no rework in Phase 4B.
- **Done when:** running it on a fresh empty repo produces a working setup equal to the sandbox.

### T3.6 Wiring acceptance

| Check | Pass |
|---|---|
| Story `domain: python-backend` → `bmad-build` | Step 03 launches the `fsq-python-backend` subagent |
| Story `domain: [python-backend, ai]` | `fsq-python-backend` runs, then `fsq-ai-engineer`, which receives Priya's report |
| Review step | Shows Blind Hunter, Edge Case Hunter, Verification Gap, AppSec and Test Quality |
| `on_complete` with `test_types: [unit, api]` | Writes `test-reports/<id>-api.md`, then Rex's verdict |

**Exit gate:** all rows pass. Commit as `feat: worker routing, review layers and definition of done`.

---

## Phase 4 — Pilot app and tuning

### T4.1 Pilot scope
- **Do:** in a new repo (not the sandbox), run `install-into-project.sh`, then build **"DocDesk"**, a small knowledge-base app:
  - FastAPI backend with auth and document CRUD (Priya);
  - React UI (Leo, Uma);
  - RAG Q&A over the documents (Ada);
  - an MCP server exposing a `search_docs` tool (Max);
  - an agentic "summarize and file" workflow with a human-approval step (Nova).
- **Done when:** the full BMAD flow (brief → PRD → UX → architecture → stories → build ×N) is completed for at least 6 stories covering every domain.

### T4.2 Behaviour checks (resolve R1)

| Check | Pass |
|---|---|
| Paula given a story with no `test_types` | Rejects it and names the missing field |
| CSS-only diff | Iris's layer is skipped; Ally's layer runs |
| Prompt-template diff | Iris's layer runs; Ally's layer is skipped |
| RAG story | Eve builds a golden set (≥ 20 cases), calibrates the judge, and reports a pass threshold |
| MCP story | Max's server passes an MCP Inspector session; Iris reviews tool permissions |
| Planted bug: an e2e assertion fails | Rex returns NEEDS WORK and the story is not marked done |
| Planted vuln: SQL built with f-string | Sam flags it with a CWE id |

If the `when` gates misbehave, rewrite the conditions or move them inside the instructions (R1 fallback), then re-run the table.

### T4.3 Cost and context tuning
- **Do:** for each story, record tokens and wall time (Claude Code `/cost` or the app's usage panel) in `docs/pilot-metrics.md`. If a story costs more than 2× a plain BMAD build:
  - tighten the S8 budgets;
  - move menu-only content into on-demand references;
  - cut worker preloads to 3 skills;
  - gate the Test Quality layer on non-trivial diffs.
- **Done when:** metrics are recorded and any tuning is committed.

### T4.4 Fix-ups
- **Do:** fold every pilot finding back into `agents.yaml`, templates or overrides; regenerate; re-run `make validate`.
- **Exit gate:** spec acceptance criteria 1–6 and 8 pass on the pilot repo.

---

## Phase 4B — Google Antigravity support

See spec §3.3 and §12. Prerequisite: Phase 4 has passed in Claude Code, so any failure here is an Antigravity issue and not a general bug.

### T4B.1 Antigravity sandbox
- **Do:**
  - Install Google Antigravity and open `.sandbox/app` in it.
  - Reinstall with `--tools claude-code,antigravity`.
  - Record the Antigravity version in `docs/environment.md`.
- **Done when:** `.agent/skills/` contains the BMAD, TEA and `fsq-agent-*` skills, and "hey Amelia" works in Antigravity.

### T4B.2 Probe the unknowns (resolves R10, R11)

| Probe | Record |
|---|---|
| "hey Priya" in Antigravity | Greets with icon and menu? |
| Priya menu item `FA` (skill `fastapi`, unprefixed) after copying it to `.agent/skills/` by hand | Does a menu `skill =` item invoke a skill by name? |
| Ask Antigravity to "run a fresh subagent that reads X and reports" | Are generic subagents available? Is the context really fresh? |
| Read `{project-root}/.agent/skills/fsq-agent-python-backend/references/expertise.md` | Is the path present after install? (Claude Code equivalent confirmed in T1.6; if Antigravity differs, adjust the playbook path in spec §7.2) |

- **Done when:** results are written to `docs/antigravity-probe.md`, and spec §12.5 is updated from "unverified" to the real outcome.

### T4B.3 `tools/sync_skills.py`
- **Do:** implement spec §12.3: global and project scope, marker files, no overwrite of unmarked folders, `--dry-run`, `--prune`, and failure on name collisions.
- **Tests:** a fixture home folder with `~/.claude/skills` and a fake plugin, covering:
  - a plain copy;
  - an identical skip;
  - refusing to overwrite an unmarked folder;
  - prune;
  - a collision.
- **Done when:** `uv run tools/sync_skills.py --ide antigravity --dry-run` lists every referenced skill, and the real run copies them.

### T4B.4 Build and install flags
- **Do:**
  - Add `build.py --ide antigravity|both` (spec §12.4) and `check_skills.py --ide antigravity`, which warns on Claude Code-only tool mentions (R12).
  - Mark the affected menu items `hosts: [claude-code]` in `agents.yaml`.
  - Extend `install-into-project.sh --ide antigravity|both`: pass `--tools` to match, skip workers for Antigravity-only installs, and run `sync_skills.py`.
- **Done when:** `make validate` also runs `build --ide both` and a `check --ide antigravity` pass.

### T4B.5 Inline-mode acceptance (spec criterion 9)

| Check | Pass |
|---|---|
| Every persona in Antigravity | Greets, renders its menu and runs one skill item |
| Story `domain: python-backend` → `bmad-build` | Implementation reads Priya's playbook (visible in the transcript) and passes the story's tests |
| Review step | AppSec and Test Quality findings appear; Iris and Ally follow their `when` gates |
| `on_complete` | Test reports are written; Rex returns READY or NEEDS WORK |
| Same repo reopened in Claude Code | Still runs in full mode with named workers (NFR-8) |
| Context check | Record tokens per story vs Claude Code in `docs/pilot-metrics.md`. If inline mode is over 2× Claude Code, trim the playbooks (R10) |

**Exit gate:** all rows pass. Commit as `feat: Google Antigravity support (inline mode)`.

---

## Phase 5 — Optional extras (pick as needed)

| Task | What | Done when |
|---|---|---|
| T5.1 Kai (pentester) | Import per spec §4.4. Add a `persistent_facts` entry listing allowed hosts (`localhost`, your staging host). Read-only by default; active scans only on hosts in that list | Refuses an unlisted host; finds a planted issue on localhost |
| T5.2 Cyrus (CEO) | Persona-only agent with menu items for `ceo-advisor`, `cpo-advisor`, `cto-advisor`, `strategic-planning` and `idea-refine` | Produces a scope challenge on the pilot PRD |
| T5.3 gstack review layer | If gstack is installed (use a separate browser profile), add the `fsq-gstack-review` and `fsq-gstack-qa` layers | They run on the pilot without breaking the other layers |
| T5.4 DevOps agent | Import wshobson `cicd-automation/agents/deployment-engineer.md` as Dex 🚀 | Writes a CI workflow for the pilot |
| T5.5 Plain-plugin build | `build.py --target plugin` writes a Claude Code plugin containing only the workers, for non-BMAD use (spec Q1) | Installs with `claude plugin install` and the workers work standalone |
| T5.6 Activity viewer and cost tracking (spec §13) | `tools/telemetry.py`, `tools/cost_report.py`, `tools/trace_export.py`, `viewer/index.html`, `make viewer` / `make cost`. Requested by the maintainer during Phase 4 | Cost report matches Claude Code's session totals; the viewer replays the Phase 3 builds with every agent, its activity and cost; works in light, dark and at phone width |

---

## Phase 6 — Release and maintenance

### T6.1 README and release
- **Do:**
  - Rewrite `README.md`: what it is; the roster table; prerequisites; one-line install with `install-into-project.sh` (Claude Code, Antigravity or both, with the full vs inline mode difference); how to customize through `_bmad/custom/fsq-agent-*.toml`; the trademark disclaimer ("community module, compatible with BMad Method v6, not affiliated with BMad Code, LLC"); credits.
  - Tag `v0.1.0`.
- **Done when:** a fresh clone, plus the README steps, gives a working install on a second machine or a clean user account (this checks R8 and `check_skills.py`).

### T6.2 BMAD update checklist (each BMAD v6.x release)
1. In the sandbox, update with the full install command plus `--custom-source` (spec §11.1). Don't use bare `--action quick-update`: for local-path installs it skips or aborts fsq (spec §2 item 9a).
2. Diff the new `bmad-agent-dev/SKILL.md` and `bmad-build/customize.toml` against `tests/fixtures/bmad-6.12.4/`. If the activation steps or setting names changed, update the templates and overrides.
3. Re-run the T1.7, T3.6 and T4.2 tables.
4. Bump the `Target` field in the spec and update the fixtures.

### T6.3 Upstream refresh (monthly)
1. `uv run tools/import_sources.py --check-updates`.
2. For each changed source, read the upstream diff and decide whether to take it. Never auto-update.
3. Bump `ref` in `agents.yaml`, run `make validate`, then repeat the smoke tests for the affected agents.

### T6.4 BMAD v7 readiness (when v7 is stable)
- Add `build.py --target v7`, emitting `bmod.toml` and `roster.toml` in TEA 4.x's shape instead of `module.yaml`.
- Re-validate the persona activation, which copies v7's `SKILL.md`.
- Switch TEA to 4.x.

---

## Task checklist

- [x] T0.1 Toolchain check
- [x] T0.2 Repo scaffolding
- [x] T0.3 Sandbox app with BMAD + TEA
- [x] T0.4 BMAD reference fixtures
- [x] T1.1 Module manifest files
- [x] T1.2 Priya
- [x] T1.3 Ada
- [x] T1.4 Sam
- [x] T1.5 Licensing
- [x] T1.6 Install skeleton
- [x] T1.7 Skeleton acceptance (R3)
- [x] T2.1 agents.yaml
- [x] T2.2 import_sources.py
- [x] T2.3 sanitize.py
- [x] T2.4 build.py
- [x] T2.5 check_skills.py
- [x] T2.6 Custom agents: Paula, Eve, Iris
- [x] T2.7 Generate + smoke-test all agents
- [x] T2.8 make validate
- [x] T3.1 Workers (R2)
- [x] T3.2 Story metadata override
- [x] T3.3 bmad-build.toml
- [x] T3.4 BMAD agent overrides
- [x] T3.5 install-into-project.sh
- [x] T3.6 Wiring acceptance
- [ ] T4.1 Pilot "DocDesk"
- [ ] T4.2 Behaviour checks (R1)
- [ ] T4.3 Cost tuning
- [ ] T4.4 Fix-ups
- [ ] T4B.1 Antigravity sandbox
- [ ] T4B.2 Probe unknowns (R10, R11)
- [ ] T4B.3 sync_skills.py
- [ ] T4B.4 Build and install flags
- [ ] T4B.5 Inline-mode acceptance
- [x] T5.6 Activity viewer and cost tracking
- [ ] T6.1 README + v0.1.0
