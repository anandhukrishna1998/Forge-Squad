# Forge Squad — Specification

> A specialist agent squad for BMad Method v6: a community module, not affiliated with or endorsed by BMad Code, LLC.

| | |
|---|---|
| **Status** | Draft v0.1, 2026-11-28 |
| **Target** | BMad Method **v6.12.4** (stable) · **Claude Code** (full mode) · **Google Antigravity** (inline mode, §12) |
| **Module code** | `fsq` (`_bmad/fsq/` holds its config; persona skills go to the IDE skills folder) |
| **Agent skill prefix** | `fsq-agent-*` (persona agents) |
| **Worker prefix** | `fsq-*` (Claude Code subagents in `.claude/agents/`) |
| **Companion doc** | [implementation-plan.md](implementation-plan.md) |

---

## 1. Purpose

BMAD ships a strong planning-to-build workflow, but its team is small: analyst, PM, UX designer, architect, and a single developer. Forge Squad adds the specialists a solo developer needs to build complete apps:

- **Builders:** Python backend, frontend, UI designer, AI/LLM engineer, MCP engineer, agentic systems architect
- **Testers:** unit/integration, API/contract, e2e/browser, performance, accessibility, LLM/agent evaluation, release gate
- **Security:** application security, AI and agent security, optional penetration tester
- **Product:** Product Owner (missing in BMAD v6), optional CEO/strategy advisor

Every agent is a **real BMAD agent**:
- it activates with "hey Priya" and has a persona;
- it appears in `bmad-party-mode` and `bmad-help`;
- it can be customized through `_bmad/custom/` like any built-in agent;
- its menu items run **skills already installed in the user's Claude Code**.

BMAD itself is never forked or edited. Forge Squad installs as a separate module through BMAD's official `--custom-source` mechanism, so BMAD updates stay a one-command operation.

### 1.1 Goals
1. Specialist coverage for the roles listed above, each with a focused persona and a curated skill menu.
2. Automatic use inside `bmad-build`:
   - stories are routed to the right builder by domain;
   - specialist reviewers run on every diff;
   - testers run before a story counts as done.
3. Reuse the best existing open-source agent content (MIT, pinned commits, with attribution) instead of writing personas from scratch.
4. Survive BMAD v6.x updates without merge work.

### 1.2 Non-goals
- Changing BMAD's core workflows or the built-in agents' activation logic.
- Supporting BMAD v7 (alpha) in v0.x. A v7 build target is planned for when v7 is stable (§11).
- Autonomous operation without human gates: the user stays the decision-maker on the PRD, architecture and release.
- Supporting IDEs other than Claude Code and Google Antigravity in v0.x. The BMAD installer supports about 20 tools; the §12 approach should carry over to others, such as Cursor or Codex, but they are not tested or promised.

---

## 2. Research findings that shape the design

Verified on 2026-11-28 against BMAD `v6.12.4` source and the upstream repos at these pinned commits:

| Source | Commit | License |
|---|---|---|
| bmad-code-org/BMAD-METHOD | tag `v6.12.4` | MIT (code); "BMad" names are trademarks |
| wshobson/agents | `c96b5f6552dba32e4492307493ee613581430715` | MIT |
| VoltAgent/awesome-claude-code-subagents | `ed74d115b7fb7026a22a4f816a8e3250f425e3b4` | MIT |
| msitarzewski/agency-agents | `8ae6164602c95ca78828b148b9052460ee426885` | MIT |

1. **BMAD v6.12.4 ships five agents** in `src/bmm-skills/agents/`: `bmad-agent-analyst` (Mary), `-pm` (John), `-ux-designer` (Sally), `-architect` (Winston) and `-dev` (Amelia). There is no Product Owner and no QA agent.
2. **Custom modules install from a local path or Git URL** with `npx bmad-method install --custom-source <src>`.
   - With a `.claude-plugin/marketplace.json` at the root, the installer uses *discovery mode* and lists the plugins defined there.
   - Official modules such as CIS use the layout `.claude-plugin/marketplace.json` + `src/module.yaml` + `src/module-help.csv` + `src/skills/<skill>/`. ~~Forge Squad copies it exactly.~~
   - **Correction (verified 2026-11-28, Phase 1, see 2a):** that layout works for CIS only because CIS is an *official* module, installed through the registry entry `module-definition: src/module.yaml`. A `--custom-source` install goes through `tools/installer/modules/plugin-resolver.js`, which looks for `module.yaml` + `module-help.csv` at the **deepest common parent of the plugin's `skills` paths**, here `src/skills/`.
2a. **What a custom-source install actually does (tested with probe modules in v6.12.4):**
   - *With `src/module.yaml` (the layout above):* resolver strategy 1 misses, and strategy 5 synthesizes the module from `marketplace.json`. The module code becomes the plugin name (`forge-squad`, not `fsq`), it installs to `_bmad/forge-squad/`, and the hand-written `module-help.csv` is **ignored** (rows are generated from SKILL.md frontmatter, for example `Fsq Agent Probe,FAP`). The roster from `src/module.yaml` still reaches `_bmad/config.toml`, but under `module = "forge-squad"`.
   - *With `src/skills/module.yaml` + `src/skills/module-help.csv`:* strategy 1 matches. The manifest records `name: fsq` with `localPath`, the module goes to `_bmad/fsq/`, our help CSV is used verbatim, and the roster reaches `_bmad/config.toml` as `[agents.fsq-agent-*] module = "fsq"`.
   - **Skill folders don't stay under `_bmad/<module>/`.** The listed skill folders are copied to `_bmad/fsq/<skill>/`, then moved into the IDE skills folder (`.claude/skills/<skill>/` for Claude Code). Afterwards `_bmad/fsq/` holds only `config.yaml` and `module-help.csv`. The same is true for BMM and TEA (`_bmad/bmm/` has no skill folders). So the inline-mode playbook path `{project-root}/_bmad/fsq/fsq-agent-<x>/references/expertise.md` (§3.3, §7.2, §12.5) **does not exist after install.** The playbook is at `{project-root}/<IDE skills dir>/fsq-agent-<x>/references/expertise.md`: `.claude/skills/` in Claude Code, `.agent/skills/` in Antigravity (§2 item 10).
   - A SKILL.md whose `name:` doesn't match its folder name is skipped without failing the install. `build.py` validation must check this.
   - **Decision (maintainer, 2026-11-28):** `module.yaml` and `module-help.csv` live in `src/skills/` (§6, §8.2, §8.4). Inline mode reads the playbook from the IDE skills folder (§3.3, §7.2).
3. **An agent has two parts:**
   - `SKILL.md`: activation steps and a fixed name and title.
   - `customize.toml`: persona, principles, persistent facts, activation hooks and menu.
   - A menu item can invoke any registered skill by name (`skill = "…"`) or run inline text (`prompt = "…"`).
   - Overrides go in `_bmad/custom/<skill>.toml` (team) and `<skill>.user.toml` (personal). They merge by shape: scalars replace, arrays append, and arrays of tables merge by `code` or `id`.
4. **`bmad-build` has three settings where the squad plugs in** (`src/bmm-skills/ship/bmad-build/customize.toml`):
   - `implementation_handoff`: a scalar, so an override replaces it. It is "the whole execution recipe" for step 03, by default "launch a subagent with no prior conversation context".
   - `review_layers`: tables merged by `id`. Each has `instruction` and an optional `when` gate. The defaults are Blind Hunter, Edge Case Hunter and Verification Gap.
   - `on_complete`: a scalar instruction run after Build completes.
5. **Test Architect (TEA) is an official module.** The v6.12.4 installer registry (`bmad-modules.yaml`) **pins TEA to `v1.27.2`**, because TEA 4.x requires BMAD v7 core. Forge Squad depends on TEA through the installer and does not duplicate it.
6. **The agent roster lives in `module.yaml` → `agents:`**, with `code`, `name`, `title`, `icon`, `team` and `description`. Party mode and `bmad-help` read it from there.
7. **Claude Code subagents cannot spawn subagents.** Only the main thread (a BMAD persona or a `bmad-build` step) may launch workers. Upstream "orchestrator" agents that rely on nesting won't work and are excluded.
8. **Upstream quality problems found by inspection:**
   - agency-agents `engineering/engineering-frontend-developer.md` opens with an unrelated "Editor Integration Engineering" section (WebSocket/RPC bridges, "sub-150ms round-trip latency"). **Excluded.**
   - All 7 VoltAgent files inspected contain a "Query context manager…" step and a `"requesting_agent": …` JSON protocol for an agent that doesn't exist. **Stripped on import.**
   - agency-agents `specialized/specialized-model-qa.md` audits classic credit-risk ML (PSI, Gini/KS, Hosmer-Lemeshow), not LLMs. **Excluded.**
   - VoltAgent `qa-expert` has no Write/Edit tools and is checklist-heavy. **Excluded.**
   - wshobson has many diverged copies of the same agents (`backend-architect` ×6, `code-reviewer` ×7). **Exactly one path is pinned per import.**
9. **The release lines decide how updates work.** BMAD's README (checked 2026-11-28) says: *"The stable release is v6.12… frozen aside from bug fixes. V7 is in preview alpha… release ETA is mid-November 2026."* The last stable release was v6.12.4 on 2026-10-14. So there are two kinds of future update (§11.1):
   - **v6.12.x bug fixes:** one-command updates. BMAD's docs say updates never touch `_bmad/custom/`, and custom modules are re-read from their recorded source during `quick-update`.
   - **Correction (tested 2026-11-28, T1.7, see 9a):** for a module installed from a **local path**, `quick-update` does *not* re-read it. The update command is the full install command again, with `--custom-source`.
9a. **What `quick-update` actually does to a local-path custom module (v6.12.4, tested):**
   - Quick-update never resolves the module's `marketplace.json`, so `install()` has no plugin resolution for `fsq`. The `localPath` fallback in `findModuleSourceByCode` points at the repo root, and that path isn't installable.
   - *If `~/.bmad/cache/custom-modules/` does not exist* (no Git-URL custom module was ever installed on the machine): `findModuleSourceByCode` returns `null` before it reaches the `localPath` fallback. The installer logs `Skipping 1 module(s) - no source available: fsq`, still updates core, bmm and tea, and exits 0. Forge Squad keeps working: skills, `config.toml` roster, help rows and `_bmad/custom/` overrides all survive, and the personas still greet and resolve overrides. But fsq is **not refreshed**, and its manifest entry degrades to `version: null`, `source: unknown`.
   - *If that cache folder exists:* the `localPath` fallback marks fsq as available, and then `install()` fails with `Source for module 'fsq' is not available`. The **whole quick-update aborts with exit 1**. Passing `--custom-source` together with `--action quick-update` fails the same way.
   - **What works:** re-running `npx bmad-method@<version> install --directory . --modules bmm,tea --custom-source <forge-squad> --tools <tools> --yes`. In non-interactive mode the installer defaults to `update` when it finds an existing install. It refreshes fsq (manifest back to `version: 0.1.0`, `source: custom`), updates the other modules, and keeps `_bmad/custom/` (the T1.7 override survived and resolved). It also repairs a manifest entry degraded by an earlier quick-update.
   - *Not tested:* a Forge Squad install from its **Git URL**. That route caches the repo under `~/.bmad/cache/custom-modules/`, where quick-update does resolve `marketplace.json`, so it may work. Test it once the repo is published (plan T6.1).
   - **v7:** a migration, not an update. It changes module packaging (`bmod.toml` + `roster.toml` instead of `module.yaml`, as TEA 4.x already uses), the install route (`npx skills add`) and the folder layout.
10. **The installer supports Antigravity.** BMAD v6.12.4's `tools/installer/ide/platform-codes.yaml` defines:
    - `antigravity` ("Google Antigravity"): project skills in `.agent/skills`, global skills in `~/.gemini/antigravity/skills`;
    - `antigravity-cli` ("Antigravity CLI (AGY)"): `.agents/skills`, global `~/.gemini/antigravity-cli/skills`.

    You choose with `--tools`, for example `--tools claude-code,antigravity`. BMAD persona agents are skills, so Forge Squad personas install into Antigravity the same way.
11. **Trademark:** BMAD's `TRADEMARK.md` forbids "BMad" in product or module names. It allows "compatible with BMad Method" and "community module". Hence the name *Forge Squad* and code `fsq`.

---

## 3. Architecture

```
                 ┌─────────────── BMAD core v6.12.4 (unmodified) ───────────────┐
  You ──►        │ Mary · John · Sally · Winston · Amelia  + TEA (Murat)         │
                 │ brainstorm → PRD → UX → architecture → epics/stories → build  │
                 └───────────────┬───────────────────────────────────────────────┘
                                 │ project overrides: _bmad/custom/*.toml
          ┌──────────────────────┼──────────────────────────────┐
          ▼                      ▼                              ▼
   Forge Squad PERSONAS    bmad-build                     bmad-build
   (_bmad/fsq, skills     implementation_handoff         review_layers + on_complete
    fsq-agent-*)          routes by story `domain` ──►   ──► reviewer & tester WORKERS
   talk / party / menus   builder WORKERS                    (.claude/agents/fsq-*)
          │               (.claude/agents/fsq-*)
          └────── menus and workers call the user's installed Claude skills ──────┘
```

### 3.1 Two layers, one source

| Layer | Artifact | Lives in | Used when |
|---|---|---|---|
| **Persona** | `src/skills/fsq-agent-<x>/SKILL.md` + `customize.toml` + `references/` | installed to the IDE skills folder (`.claude/skills/`, `.agent/skills/`); `_bmad/fsq/` gets only `config.yaml` and `module-help.csv` | The user talks to the agent, runs a menu item, or invites it to party mode |
| **Worker** | `workers/fsq-<x>.md` | copied to the project's `.claude/agents/` | `bmad-build` hands it a spec, a diff or a definition-of-done check; it runs in a fresh context |

Both layers embed the same `references/expertise.md`, generated from `agents.yaml` (§8), so they cannot drift apart.

### 3.3 Host modes

| Mode | Host | How specialists run inside `bmad-build` |
|---|---|---|
| **Full** | Claude Code | Each specialist runs as its named worker subagent (`.claude/agents/fsq-*`) in a fresh context |
| **Inline** | Google Antigravity (and, untested, other BMAD-supported tools) | No named workers. The build step loads the specialist's playbook from `{project-root}/{skills_dir}/fsq-agent-<x>/references/expertise.md` (the installed persona skill; `{skills_dir}` is `.agent/skills` in Antigravity, `.claude/skills` in Claude Code) and does the work itself, in a fresh subagent if the host offers generic subagents, otherwise in the main session |

One set of project overrides serves both modes: every instruction in §7 is **host-aware** ("if the named subagent exists, launch it; otherwise run inline"). A project opened in both Claude Code and Antigravity therefore works in both without switching files. Details are in §12.

### 3.2 Story lifecycle with Forge Squad

1. **Plan:**
   - BMAD analyst, PM, UX and architect produce the brief, PRD, UX and architecture.
   - Optionally, Cyrus challenges scope and Nova or Max advise on agent or MCP architecture.
   - Murat (TEA) runs test design and risk scoring.
2. **Stories:**
   - `bmad-create-epics-and-stories` writes stories that carry `domain:` and `test_types:` (§7.1).
   - Paula checks readiness and rejects stories without them.
3. **Build:**
   - `bmad-build` copies `domain` and `test_types` into the spec.
   - `implementation_handoff` launches the matching builder worker(s) (§7.2).
4. **Review:** BMAD's three review layers run, plus the Forge Squad layers (§7.3):
   - AppSec and Test Quality always;
   - AI Security and Accessibility only when they apply.
5. **Done:**
   - `on_complete` runs the testers listed in `test_types`; each writes a report.
   - Rex (release gate) returns **READY** or **NEEDS WORK**.
   - Murat owns the release-level trace and gate.

---

## 4. Agent roster

**Types:**
- **IMPORT:** the primary upstream file, sanitized and wrapped.
- **CUSTOM:** written for Forge Squad, using upstream files as reference.
- **OVERRIDE:** an existing BMAD agent changed through `_bmad/custom`.

The *phase* column is when the agent ships (see the implementation plan).

### 4.1 Product

| Code | Persona | Type | Phase | Responsibilities |
|---|---|---|---|---|
| `fsq-agent-po` | **Paula** 🎯 Product Owner | CUSTOM | 2 | Backlog ordering; INVEST story readiness; Given/When/Then acceptance criteria; checks each story has `domain` and `test_types`; UAT sign-off; accepts or rejects finished stories against the acceptance criteria |
| `fsq-agent-ceo` | **Cyrus** 🧭 CEO / Strategy | CUSTOM | 5 (optional) | Scope challenge (MVP vs "10-star"), go/no-go, prioritization, risk appetite. Advisory only |

### 4.2 Builders

| Code | Persona | Type | Phase | Primary source | Secondary sources (sections only) |
|---|---|---|---|---|---|
| `fsq-agent-python-backend` | **Priya** 🐍 Python Backend Engineer | IMPORT | 1 | wshobson `plugins/python-development/agents/fastapi-pro.md` | wshobson `plugins/python-development/agents/python-pro.md`; `plugins/api-scaffolding/agents/backend-architect.md` (API design) |
| `fsq-agent-frontend` | **Leo** 🖥️ Frontend Engineer | IMPORT | 2 | wshobson `plugins/multi-platform-apps/agents/frontend-developer.md` | (none) |
| `fsq-agent-ui-designer` | **Uma** 🎨 UI Designer | IMPORT | 2 | wshobson `plugins/multi-platform-apps/agents/ui-ux-designer.md` | agency-agents `design/design-ux-architect.md` (design system and layout) |
| `fsq-agent-ai-engineer` | **Ada** 🤖 AI / LLM Engineer | IMPORT | 1 | wshobson `plugins/llm-application-dev/agents/ai-engineer.md` | wshobson `…/prompt-engineer.md`, `…/vector-database-engineer.md`; VoltAgent `categories/05-data-ai/llm-architect.md` |
| `fsq-agent-mcp-engineer` | **Max** 🔌 MCP Engineer | IMPORT | 2 | agency-agents `specialized/specialized-mcp-builder.md` | VoltAgent `categories/06-developer-experience/mcp-developer.md` (Development Workflow) |
| `fsq-agent-agentic-architect` | **Nova** 🕸️ Agentic Systems Architect | IMPORT (split) | 2 | agency-agents `engineering/engineering-multi-agent-systems-architect.md` | agency-agents `specialized/agentic-identity-trust.md` (delegation, fail-closed authorization) |

### 4.3 Testers

| Code | Persona | Test types | Phase | Primary source | Secondary sources |
|---|---|---|---|---|---|
| `fsq-agent-unit-tester` | **Tess** 🧪 Unit & Integration | unit, integration | 2 | wshobson `plugins/unit-testing/agents/test-automator.md` | wshobson `plugins/tdd-workflows/agents/tdd-orchestrator.md` |
| `fsq-agent-api-tester` | **Abe** 📡 API & Contract | api | 2 | agency-agents `testing/testing-api-tester.md` | (none) |
| `fsq-agent-e2e-tester` | **Pia** 🌐 E2E / Browser QA | e2e | 2 | wshobson `plugins/ship-mate/agents/playwright.md` + `plugins/ship-mate/agents/qa.md` | agency-agents `testing/testing-evidence-collector.md` |
| `fsq-agent-perf-tester` | **Flash** ⚡ Performance & Load | perf | 2 | wshobson `plugins/performance-testing-review/agents/performance-engineer.md` | agency-agents `testing/testing-performance-benchmarker.md` |
| `fsq-agent-a11y-tester` | **Ally** ♿ Accessibility | a11y | 2 | agency-agents `testing/testing-accessibility-auditor.md` | wshobson `plugins/ui-design/agents/accessibility-expert.md`, `plugins/accessibility-compliance/agents/ui-visual-validator.md` |
| `fsq-agent-ai-evaluator` | **Eve** 📏 LLM & Agent Evaluator | ai-eval | 2 | CUSTOM, from wshobson `plugins/llm-finetuning/agents/llm-finetuning-eval-engineer.md` | (none) |
| `fsq-agent-reality-checker` | **Rex** 🔍 Release Gate | definition of done | 2 | agency-agents `testing/testing-reality-checker.md` | agency-agents `testing/testing-test-results-analyzer.md` |

### 4.4 Security

| Code | Persona | Phase | Primary source | Secondary sources |
|---|---|---|---|---|
| `fsq-agent-appsec` | **Sam** 🛡️ Application Security | 1 | agency-agents `security/security-appsec-engineer.md` (split) | wshobson `plugins/security-scanning/agents/security-auditor.md`, `plugins/backend-api-security/agents/backend-security-coder.md` |
| `fsq-agent-ai-security` | **Iris** 🧿 AI & Agent Security | 2 | CUSTOM, from agency-agents `security/security-ai-generated-code-auditor.md` | agency-agents `specialized/agentic-identity-trust.md`; wshobson `plugins/protect-mcp/agents/policy-enforcer.md` |
| `fsq-agent-pentester` | **Kai** 🗡️ Penetration Tester | 5 (optional) | agency-agents `security/security-penetration-tester.md` | VoltAgent `categories/04-quality-security/penetration-tester.md` |

### 4.5 Overrides of BMAD agents

| BMAD agent | Override file | Change |
|---|---|---|
| Amelia (`bmad-agent-dev`) | `_bmad/custom/bmad-agent-dev.toml` | Fact listing the squad; menu item `SQ` to show it; delegation items |
| Winston (`bmad-agent-architect`) | `_bmad/custom/bmad-agent-architect.toml` | Stack facts; menu items `AG` → `multi-agent-patterns`, `MC` → `mcp-builder` |
| John (`bmad-agent-pm`) | `_bmad/custom/bmad-agent-pm.toml` | Every PRD includes "AI behaviour & failure modes", "Security & abuse cases" and "Test strategy" |
| Sally (`bmad-agent-ux-designer`) | `_bmad/custom/bmad-agent-ux-designer.toml` | UX skills on the menu; visual design handed to Uma |

### 4.6 Explicitly excluded

| Item | Reason |
|---|---|
| contains-studio/agents (all) | No license, so all rights are reserved |
| agency-agents `engineering-frontend-developer` | Contains an unrelated pasted section |
| agency-agents `agents-orchestrator`; VoltAgent `09-meta-orchestration/*` | Depend on nested subagents; BMAD already orchestrates |
| agency-agents `specialized-model-qa` | Classic ML audit, not LLM evaluation |
| VoltAgent `qa-expert` | No write tools; generic checklists |
| wshobson `agent-teams/team-lead` | Needs agent-teams tools and `model: fable`; can be used as a normal plugin outside Forge Squad |
| gstack skills | Not copied: they depend on gstack's browser binary and setup. They can be added as an optional review layer (§7.3) |
| MetaGPT, ChatDev, crewAI | Code-based runtimes with no files to import; BMAD covers their roles |

---

## 5. Skill assignments

The skills each agent uses: they appear in its `customize.toml` menu, and a subset is preloaded into its worker. All names below were in the user's installed skill list on 2026-11-28. `check_skills.py` also accepts plugin *commands* (`commands/<name>.md`, for example `agent-sdk-dev:new-sdk-app`) and two Claude Code built-ins that have no folder on disk (`security-review`, `claude-api`). Plugin skills keep their prefix (`design:`, `superpowers:`, `mcp-server-dev:`, …). `tools/check_skills.py` verifies them on each machine (§8.4).

**Never preload `security-review` into a worker (found in T3.1).** It is a Claude Code built-in whose content runs `git diff origin/HEAD...` when it loads, so a worker that preloads it fails to start in any repo without an `origin` remote. It stays a menu item, and workers can still invoke it through the `Skill` tool. `build.py` rejects it in `worker.skills`.

| Agent | Menu skills | Worker preload (≤ 5) |
|---|---|---|
| **Priya** — Python Backend | `fastapi`, `fastapi-templates`, `api-and-interface-design`, `pydantic`, `uv`, `python-project-structure`, `python-design-patterns`, `python-type-safety`, `python-error-handling`, `python-resilience`, `python-configuration`, `async-python-patterns`, `python-background-jobs`, `python-observability`, `logfire-instrumentation`, `supabase:supabase-postgres-best-practices`, `superpowers:test-driven-development` | `fastapi`, `api-and-interface-design`, `python-type-safety`, `async-python-patterns`, `superpowers:test-driven-development` |
| **Leo** — Frontend | `frontend-ui-engineering`, `frontend-design:frontend-design`, `shadcn`, `vercel-react-best-practices`, `vercel-composition-patterns`, `state-management`, `ui-states`, `ui-styling`, `design-taste-frontend` | `frontend-ui-engineering`, `shadcn`, `vercel-react-best-practices`, `ui-states` |
| **Uma** — UI Designer | `ui-ux-pro-max`, `design:design-critique`, `design:ux-copy`, `design:design-system`, `web-design-guidelines`, `impeccable`, `design-md`, `ux-superpowers:user-journey`, `ux-superpowers:persona-builder`, `ux-superpowers:ux-validate` | `ui-ux-pro-max`, `web-design-guidelines`, `design:design-critique` |
| **Paula** — Product Owner | `product-management:write-spec`, `product-management:sprint-planning`, `prd-generator`, `ux-superpowers:jobs-to-be-done`, `ux-superpowers:ux-validate` | — (persona only) |
| **Cyrus** — CEO | `ceo-advisor`, `cpo-advisor`, `cto-advisor`, `strategic-planning`, `idea-refine` | — (persona only) |
| **Ada** — AI/LLM | `claude-api`, `building-pydantic-ai-agents`, `pydantic-ai-harness`, `ai-sdk`, `rag-implementation`, `embedding-strategies`, `hybrid-search-implementation`, `vector-index-tuning`, `prompt-engineering-patterns`, `system-prompt-structure`, `few-shot-patterns`, `context-engineering`, `context-optimization`, `memory-systems`, `guardrail-design`, `logfire-instrumentation` | `claude-api`, `rag-implementation`, `prompt-engineering-patterns`, `guardrail-design`, `building-pydantic-ai-agents` |
| **Max** — MCP | `mcp-builder`, `mcp-server-dev:build-mcp-server`, `mcp-server-dev:build-mcp-app`, `mcp-server-dev:build-mcpb`, `openapi-to-mcp`, `mcp-apps-builder`, `tool-design`, `connect-tools-and-mcp`, `plugin-dev:mcp-integration` | `mcp-server-dev:build-mcp-server`, `tool-design`, `mcp-builder` |
| **Nova** — Agentic | `multi-agent-patterns`, `agent-role-design`, `handoff-protocols`, `task-decomposition`, `team-composition-patterns`, `harness-engineering`, `human-in-the-loop`, `failure-recovery`, `failure-taxonomy`, `observability-design`, `hosted-agents`, `long-horizon-prompting`, `trust-calibration`, `agent-sdk-dev:new-sdk-app`, `superpowers:subagent-driven-development` | `multi-agent-patterns`, `handoff-protocols`, `failure-recovery`, `human-in-the-loop` |
| **Tess** — Unit & Integration | `superpowers:test-driven-development`, `python-testing-patterns`, `property-based-testing`, `mutation-testing`, `temporal-python-testing`, `superpowers:systematic-debugging` | `python-testing-patterns`, `property-based-testing`, `superpowers:test-driven-development` |
| **Abe** — API & Contract | `python-testing-patterns`, `property-based-testing`, `api-and-interface-design` | `python-testing-patterns`, `api-and-interface-design` |
| **Pia** — E2E | `webapp-testing`, `playwright-cli`, `browser-testing-with-devtools`, `break-ui`, `reproduce-bug`, `validate-bug`, `regression-hunt` | `webapp-testing`, `playwright-cli`, `break-ui` |
| **Flash** — Performance | `performance-optimization`, `python-performance-optimization`, `observability-and-instrumentation` | `performance-optimization`, `python-performance-optimization` |
| **Ally** — Accessibility | `accesslint-audit`, `accesslint-scan`, `accesslint-diff`, `wcag-audit-patterns`, `screen-reader-testing`, `fixing-accessibility`, `ui-a11y` | `accesslint-scan`, `wcag-audit-patterns`, `ui-a11y` |
| **Eve** — LLM Evaluator | `llm-evaluation`, `advanced-evaluation`, `eval-harness-first`, `comparative-evaluation`, `behavioral-consistency`, `langchain-eval-engineering`, `logfire-evals`, `prompt-versioning`, `failure-taxonomy`, `heuristic-evaluation-ai` | `llm-evaluation`, `eval-harness-first`, `advanced-evaluation` |
| **Rex** — Release Gate | `superpowers:verification-before-completion`, `webapp-testing`, `code-review-and-quality` | `superpowers:verification-before-completion` |
| **Sam** — AppSec | `security-review`, `security-and-hardening`, `semgrep`, `codeql`, `sarif-parsing`, `taint-trace`, `variant-analysis`, `differential-review`, `entry-point-analyzer`, `supply-chain-risk-auditor`, `cvss-scoring`, `vulnerability-triage-brocards`, `sharp-edges`, `better-auth-best-practices` | `semgrep`, `differential-review`, `supply-chain-risk-auditor`, `taint-trace` |
| **Iris** — AI Security | `instruction-surface-security`, `agentic-actions-auditor`, `guardrail-design`, `harm-anticipation`, `security-review`, `semgrep` | `instruction-surface-security`, `guardrail-design`, `semgrep` |
| **Kai** — Pentester | `security-review`, `cvss-scoring`, `entry-point-analyzer`, `webapp-testing` | `entry-point-analyzer`, `cvss-scoring` |

---

## 6. Repository layout (this repo = the module source)

```
Forge-Squad/
├── README.md                       # what it is, install, trademark disclaimer
├── LICENSE                         # MIT (Forge Squad's own code and text)
├── THIRD_PARTY_NOTICES.md          # every imported file: repo, commit, path, license
├── licenses/                       # LICENSE-wshobson-agents, LICENSE-voltagent, LICENSE-agency-agents, LICENSE-bmad-method
├── .claude-plugin/
│   └── marketplace.json            # discovery-mode manifest for the BMAD installer
├── agents.yaml                     # single source of truth (§8.1)
├── authored/                       # Forge Squad-written playbook content appended to expertise (§8.7)
├── sources.lock.yaml               # pinned commit + sha256 for every vendored file (generated)
├── vendor/<repo>/<path>            # raw upstream copies, never edited (generated)
├── templates/
│   ├── SKILL.md.j2
│   ├── customize.toml.j2
│   └── worker.md.j2
├── tools/
│   ├── import_sources.py
│   ├── sanitize.py
│   ├── build.py
│   ├── check_skills.py             # --ide claude-code | antigravity
│   └── sync_skills.py              # copies referenced skills to another IDE's skills folder (§12.3)
├── src/                            # what the BMAD installer copies
│   └── skills/                     # common parent of the marketplace skills → module files live here (§2 item 2a)
│       ├── module.yaml
│       ├── module-help.csv
│       └── fsq-agent-<x>/
│           ├── SKILL.md
│           ├── customize.toml
│           └── references/
│               ├── expertise.md    # ≤ 12 KB, provenance header
│               └── <topic>.md      # on-demand sections
├── workers/fsq-<x>.md              # generated; copied to the app's .claude/agents/
├── project-overrides/_bmad/custom/ # copied into each app repo
│   ├── bmad-build.toml
│   ├── bmad-create-epics-and-stories.toml
│   ├── bmad-agent-dev.toml
│   ├── bmad-agent-architect.toml
│   ├── bmad-agent-pm.toml
│   └── bmad-agent-ux-designer.toml
├── scripts/
│   └── install-into-project.sh     # --ide claude-code|antigravity|both: installs BMAD + TEA + fsq, workers (Claude Code), overrides, skill sync
├── tests/                          # pytest for tools/, plus fixture upstream files
├── docs/
│   ├── spec.md                     # this file
│   └── implementation-plan.md
├── pyproject.toml                  # uv-managed; tools/ dependencies (jinja2, pyyaml, tomli-w)
└── Makefile                        # make import | sanitize | build | check | validate | sandbox
```

`src/`, `workers/` and `project-overrides/` are **generated but committed**. A reviewer can then read exactly what gets installed, and the module installs without running the build.

---

## 7. Integration with BMAD (project overrides)

These files are copied into each app repo's `_bmad/custom/`. BMAD never writes to that folder. All overrides are **sparse**, containing only the fields they change, per BMAD's guidance not to copy whole `customize.toml` files.

### 7.1 Stories carry routing metadata

`bmad-create-epics-and-stories.toml`
```toml
[workflow]
persistent_facts = [
  "Every story declares `domain:` — one of python-backend | frontend | ui | ai | mcp | agentic | infra — or an ordered list (backend → ai/mcp/agentic → frontend) when it spans several.",
  "Every story declares `test_types:` from unit | integration | api | e2e | a11y | perf | ai-eval | security. Backend stories always include unit and api; UI stories always include e2e and a11y; AI stories always include ai-eval.",
  "Acceptance criteria use Given/When/Then; each criterion names the test type that proves it.",
]
```

### 7.2 Routing implementation to builders

`bmad-build.toml`
```toml
[workflow]
persistent_facts = [
  "When writing the spec, copy the story's `domain` and `test_types` into the spec frontmatter.",
]

implementation_handoff = """
Read the frontmatter of {spec_file}. Map `domain` to a specialist:
python-backend → fsq-python-backend · frontend → fsq-frontend · ui → fsq-ui-designer ·
ai → fsq-ai-engineer · mcp → fsq-mcp-engineer · agentic → fsq-agentic-architect ·
anything else or missing → none (use the default implementation recipe).
If `domain` is a list, run the mapped specialists one after another in the listed order,
telling each which spec tasks are theirs and passing it the previous specialist's report.
For each specialist:
- FULL MODE — if a subagent named exactly that specialist is available (Claude Code: `.claude/agents/<name>.md`), launch it with no prior conversation context.
- INLINE MODE — otherwise, launch a generic subagent with no prior context if the host has one (else continue in this session), and prepend to the prompt: "First read `{project-root}/{skills_dir}/fsq-agent-<role>/references/expertise.md` completely and follow it as your playbook", where <role> is the specialist name without the `fsq-` prefix and `{skills_dir}` is the project's IDE skills folder that holds the installed `fsq-agent-*` skills: `.claude/skills` (Claude Code), `.agent/skills` (Antigravity), `.agents/skills` (Antigravity CLI). Use whichever of these folders contains `fsq-agent-<role>/`.
Prompt:
> Read {spec_file} fully and implement your tasks — the spec is the sole source of truth. Load every file listed in its frontmatter `context:` before you start.
> When done, report what you changed, how you verified it, and anything left incomplete or risky.
"""
```

**Host-aware rule (applies to §7.3 and §7.4 too):** wherever an instruction says *"Launch the `fsq-<x>` subagent"*, `build.py` renders the full-mode and inline-mode pair shown above. Inline mode uses the playbook `{project-root}/{skills_dir}/fsq-agent-<x>/references/expertise.md`, with `{skills_dir}` resolved as in §7.2. The examples below show the short form for readability.

### 7.3 Specialist review layers

They are appended after BMAD's defaults because the ids are new.

```toml
[[workflow.review_layers]]
id = "fsq-appsec"
name = "AppSec Review (Sam)"
instruction = """
Launch the `fsq-appsec` subagent with this prompt:
Review the unified diff at `{diff_file}` for OWASP Top 10 issues, authn/authz gaps, injection, secrets, unsafe deserialization and risky dependencies.
Output a Markdown list of findings with CWE ids and file:line. Do not spawn subagents. Return findings as text in your final message.
"""

[[workflow.review_layers]]
id = "fsq-ai-security"
name = "AI & Agent Security (Iris)"
when = "the diff touches prompts, LLM or embedding calls, tool definitions, MCP servers or agent code"
instruction = """
Launch the `fsq-ai-security` subagent with this prompt:
Review `{diff_file}` for prompt-injection sinks (untrusted text reaching model instructions), over-broad tool or MCP permissions, missing output validation, secrets reaching the model or browser, unbounded agent loops and missing human-approval gates.
Findings only, with file:line. Do not spawn subagents.
"""

[[workflow.review_layers]]
id = "fsq-a11y"
name = "Accessibility (Ally)"
when = "the diff touches UI components, templates or styles"
instruction = """
Launch the `fsq-a11y-tester` subagent: review `{diff_file}` against WCAG 2.2 AA (semantics, labels, focus order, contrast, motion). Findings only, with file:line. Do not spawn subagents.
"""

[[workflow.review_layers]]
id = "fsq-test-quality"
name = "Test Quality (Tess)"
instruction = """
Launch the `fsq-unit-tester` subagent: for `{diff_file}`, does every changed behaviour have a meaningful test? Are assertions specific, are edge and error paths covered, are there tests that can never fail? Findings only. Do not spawn subagents.
"""
```

**Optional:** if gstack is installed, add a `fsq-gstack-review` layer whose instruction runs gstack's `/review`.

### 7.4 Definition of done

```toml
on_complete = """
Read `test_types` from the completed spec. In order, launch only the applicable workers in fresh subagents, passing the spec path:
api → fsq-api-tester · e2e → fsq-e2e-tester · perf → fsq-perf-tester · ai-eval → fsq-ai-evaluator · a11y → fsq-a11y-tester.
Each writes {implementation_artifacts}/test-reports/<story-id>-<type>.md.
Then launch fsq-reality-checker with the spec and all reports; it returns READY or NEEDS WORK with evidence.
If NEEDS WORK, show the blocking items and stop. Do not mark the story done.
"""
```

### 7.5 Test Architect (TEA / Murat)

Installed with `--modules bmm,tea`, which gives the pinned v1.27.2. Murat owns:
- test design and P0–P3 risk scoring, during planning;
- ATDD for high-risk stories;
- traceability and the PASS/CONCERNS/FAIL release gate, at the end of an epic.

The Forge Squad testers do the per-story execution.

---

## 8. File formats

### 8.1 `agents.yaml` (source of truth)

```yaml
module:
  code: fsq
  name: "Forge Squad"
  version: 0.1.0
defaults:
  expertise_budget_kb: 12
  worker_model: inherit
agents:
  - code: fsq-agent-python-backend
    name: Priya
    title: Python Backend Engineer
    icon: "🐍"
    team: build
    phase: 1
    description: "FastAPI, async Python, Pydantic v2, Postgres, uv. Typed, tested, observable services. Speaks in endpoints, schemas and failure modes."
    role: "Implement backend stories in Python with FastAPI, Pydantic v2 and async I/O; own API contracts, data models, migrations and service observability."
    identity: "Pragmatic backend engineer: typed boundaries, explicit failure modes, boring dependencies."
    communication_style: "Concise. Speaks in endpoints, schemas, status codes and file paths."
    principles:
      - "No endpoint without request/response models and an error schema."
      - "Red, green, refactor; tests live next to the change."
      - "Every external call has a timeout, retry policy and structured log."
      - "Use uv for environments and dependencies."
      - "Never weaken auth or validation to make a test pass."
    sources:
      - {repo: wshobson/agents, ref: c96b5f6552dba32e4492307493ee613581430715, path: plugins/python-development/agents/fastapi-pro.md, role: primary}
      - {repo: wshobson/agents, ref: c96b5f6552dba32e4492307493ee613581430715, path: plugins/python-development/agents/python-pro.md, role: secondary, include_sections: ["Capabilities"]}
    menu:
      - {code: BS, description: "Build a backend story (BMad Build flow)", skill: bmad-build}
      - {code: FA, description: "Scaffold or extend a FastAPI service", skill: fastapi}
      - {code: AP, description: "Design an API contract", skill: api-and-interface-design}
      - {code: TD, description: "Test-first implementation", skill: "superpowers:test-driven-development"}
      - {code: AS, description: "Async / concurrency patterns", skill: async-python-patterns}
      - {code: OB, description: "Add logging, tracing, metrics", skill: logfire-instrumentation}
      - {code: DB, description: "Postgres schema & query review", skill: "supabase:supabase-postgres-best-practices"}
      - {code: DW, description: "Hand the active spec to Priya's worker (fresh context)", prompt: "Launch the `fsq-python-backend` subagent with the path of the active spec; ask it to implement and report changes, verification and risks."}
    worker:
      name: fsq-python-backend
      description: "Implements Python/FastAPI backend tasks from a BMad spec file. Use for stories with domain python-backend."
      tools: [Read, Write, Edit, Bash, Glob, Grep, Skill]
      skills: [fastapi, api-and-interface-design, python-type-safety, async-python-patterns, "superpowers:test-driven-development"]
```

Rules:
- Menu codes are unique within an agent and 2 letters long.
- Every agent has a `DW` item when it has a worker.
- Testers have a `TR` item ("write a test report to `{implementation_artifacts}/test-reports/`").
- A menu item may carry `hosts: [claude-code]` when its skill needs Claude Code-only tools. The default is all hosts (§12.4).
- 6–12 menu items per agent.

### 8.2 `src/skills/module.yaml`

```yaml
code: fsq
name: "Forge Squad"
header: "Forge Squad — specialist agents for BMad Method"
subheader: "Community module · not affiliated with BMad Code, LLC"
description: "Python backend, frontend, UI, PO, AI, MCP, agentic, security and multi-type testing agents"
default_selected: false

agents:
  - code: fsq-agent-python-backend
    name: Priya
    title: Python Backend Engineer
    icon: "🐍"
    team: build
    description: "FastAPI, async Python, Pydantic v2, Postgres, uv. Typed, tested, observable services. Speaks in endpoints, schemas and failure modes."
  # … generated for every agent in agents.yaml (teams: product, build, ai, quality, security)
```

### 8.3 `.claude-plugin/marketplace.json`

```json
{
  "name": "forge-squad",
  "owner": { "name": "anandhukrishna1998" },
  "license": "MIT",
  "homepage": "https://github.com/anandhukrishna1998/Forge-Squad",
  "repository": "https://github.com/anandhukrishna1998/Forge-Squad",
  "keywords": ["bmad-method-compatible", "agents", "testing", "security", "ai", "mcp"],
  "plugins": [{
    "name": "forge-squad",
    "source": "./",
    "description": "Specialist agent squad for BMad Method v6 (community module).",
    "version": "0.1.0",
    "skills": ["./src/skills/fsq-agent-python-backend", "./src/skills/fsq-agent-ai-engineer", "./src/skills/fsq-agent-appsec"]
  }]
}
```

`build.py` regenerates the `skills` list from `agents.yaml`.

### 8.4 `src/skills/module-help.csv`

It uses the same 13 columns as BMAD's `src/bmm-skills/module-help.csv`, with one row per agent:

```csv
module,skill,display-name,menu-code,description,action,args,phase,preceded-by,followed-by,required,output-location,outputs
Forge Squad,_meta,,,,,,,,,false,https://github.com/anandhukrishna1998/Forge-Squad,
Forge Squad,fsq-agent-python-backend,Python Backend Engineer (Priya),PY,"Build Python/FastAPI backend stories, API contracts and data models.",,,ship,bmad-sprint-planning,bmad-code-review,false,,
```

### 8.5 `SKILL.md` template

Copied from BMAD v6.12.4 `bmad-agent-dev/SKILL.md`, keeping Steps 1–8 word for word. Two things change:
- the identity and overview text, filled in from `agents.yaml`;
- the frontmatter `description`, which starts with the persona name (`Flash, the Performance & Load Tester (Forge Squad persona). Use when the user says "hey Flash", …`); with hundreds of installed skills the host may shorten descriptions, and a name at the end was lost (T2.7);
- one new step, **3b**:

```markdown
### Step 3b: Load Expertise
Read `references/expertise.md` completely. It is your domain playbook; follow it unless it conflicts with persistent facts, project config or the user.
Load other files in `references/` only when a menu item names them.
```

The persona must keep BMAD's activation contract:
- `resolve_customization.py --key agent` with the manual fallback;
- `resolve_config.py`;
- the icon prefix on every message;
- dispatch from the menu.

### 8.6 Worker template

```markdown
---
name: {{worker.name}}
description: {{worker.description}}
tools: {{worker.tools | join(", ")}}
model: {{worker.model | default("inherit")}}
skills: {{worker.skills | join(", ")}}
---
<!-- generated by Forge Squad build.py from agents.yaml; do not edit -->
{{expertise}}

## Worker contract
- Input: a spec file path or a diff file path. That file is the sole source of truth; load every file in a spec's frontmatter `context:`.
- Do only the tasks assigned to you. Never spawn subagents. Never edit planning artifacts.
- Finish with: files changed · how verified (commands + results) · incomplete or risky items.
```

`build.py` adds two contract lines where they apply: review workers (`worker.review: true`, Sam and Iris) get "Read-only: never create, edit or delete files; return findings as text", and workers whose playbook has split files get the location of their on-demand references (`.claude/skills/<agent>/references/`). Persona menus get generated `DW` (host-aware hand-off to the worker) and, for testers, `TR` (write the test report) items unless `agents.yaml` defines them.

`skills:` preloads skills into the subagent. If the installed Claude Code version doesn't support this field, `build.py --no-preload` omits it. `Skill` stays in `tools` either way, so the worker can still call skills by name.

### 8.7 Sanitization rules (`tools/sanitize.py`)

| Id | Applies to | Rule |
|---|---|---|
| S1 | all | Drop upstream frontmatter (`name`, `description`, `model`, `tools`, `color`) |
| S2 | VoltAgent | Remove the `## Communication Protocol` section, any fenced JSON block containing `requesting_agent` or an `"agent":` progress payload (with its `Progress tracking:` label), `Delivery notification:` paragraphs, and list items matching `Query context manager` |
| S3 | agency-agents | Remove `## … Learning & Memory` sections and sentences claiming memory ("You remember…"); keep the identity line |
| S4 | all | Remove instructions to spawn or hand off to agents not in the Forge Squad or BMAD roster |
| S5 | all | **Flag** URLs, `curl`/`wget`/`pip install`/`npm i`/`npx`, and "ignore … instructions" phrases in the content that is actually included. `sanitize.py --check` fails until each flag in `sources.lock.yaml` → `approvals:` is `approved` (kept) or `strip` (line removed), each with a review note. Known approval: agency-agents `prompt-engineer` quotes "Ignore all previous instructions" as an adversarial *test case* (that file is not imported in v0.1) |
| S6 | all | Remove emoji from headings |
| S7 | all | Prepend `<!-- source: <repo>@<sha>:<path> · MIT · modified: sanitized (S1–S6) -->` |
| S8 | all | `expertise.md` ≤ 12 KB (12,288 bytes). Bigger sources are split by `split:` rules in `agents.yaml` into `references/<topic>.md` files loaded on demand; `expertise.md` ends with a list of them |
| S9 | merges | Primary sources are included whole, except sections named in `exclude_sections` with a written `exclude_reason` (used for other agents' domains, vendor product lists and other pipelines' state machines); secondaries only through `include_sections`. Every selector must match, so upstream drift fails the build |
| S10 | per source | Documented text replacements (`replace:` in `agents.yaml`) that adapt an upstream file to BMAD, for example ship-mate's `.claude/pipeline/qa-report.md` → the story's test report. A `from` that no longer matches fails the build; `to: ""` deletes the matching line |
| — | authored | Forge Squad-written content lives in `authored/<agent>/` (MIT) and is appended after the sanitized sources with its own provenance line. CUSTOM agents (Paula, Eve) are mostly or entirely authored; a `role: reference` source is credited as "adapted from" without being included verbatim |

---

## 9. Non-functional requirements

| Id | Requirement |
|---|---|
| NFR-1 | **Update-safe within v6.12.x:** the BMAD update command for a Forge Squad project, `npx bmad-method@<version> install --directory . --modules bmm,tea --custom-source <forge-squad> --tools <tools> --yes` (not bare `--action quick-update`, see §2 item 9a), on any v6.12.x bug-fix release must leave Forge Squad agents and `_bmad/custom/` working with no manual edits. Moving to v7 is out of scope for this requirement and is handled as a planned migration (§11.1) |
| NFR-2 | **Context budget:** persona activation adds ≤ 15 KB (SKILL.md + expertise.md). Workers preload ≤ 5 skills. Sizes in this spec use KB = 1,024 bytes (Sam's skeleton activation is 15,271 bytes, so the margin is thin) |
| NFR-3 | **Reproducible:** every vendored file is pinned by commit and sha256; `make validate` is deterministic |
| NFR-4 | **Licensing:** every imported file has a provenance header and appears in `THIRD_PARTY_NOTICES.md`. Upstream LICENSE texts live in `licenses/` |
| NFR-5 | **Trademark:** no "BMad" in product, module or repo names. The README carries the "community module, not affiliated" disclaimer |
| NFR-6 | **Safety:** workers never spawn subagents. Security agents default to read-only analysis. Kai only targets hosts listed in a persistent fact |
| NFR-7 | **Portability check:** `check_skills.py` reports every missing skill, with the agent and menu code that references it, before install |
| NFR-8 | **Two hosts, one project:** the same app repo, with the same `_bmad/custom/` overrides, works in Claude Code (full mode) and Google Antigravity (inline mode) with no file switching (§12) |

---

## 10. Acceptance criteria (v0.1 release)

1. `make validate` passes on a clean clone: import, sanitize, build, check-skills, then a sandbox install.
2. In a sandbox project with `bmm,tea,fsq` installed, every Forge Squad persona:
   - greets with its icon and renders its menu;
   - invokes at least one skill menu item successfully;
   - appears in `bmad-party-mode` and `bmad-help`.
3. A story tagged `domain: python-backend` is implemented by subagent `fsq-python-backend`.
4. A story tagged `[python-backend, ai, frontend]` runs three workers in that order.
5. AppSec and Test Quality layers run on every review. AI Security runs on a prompt-change diff and is skipped on a CSS-only diff. Accessibility runs only on UI diffs.
6. `on_complete` writes one report per test type, and Rex returns READY or NEEDS WORK. A failing e2e report produces NEEDS WORK.
7. After a BMAD update with the full install command plus `--custom-source` (§11.1), criteria 2–6 still pass. A bare `--action quick-update` must not break Forge Squad agents or `_bmad/custom/`. It may skip refreshing fsq (§2 item 9a).
8. `grep -r requesting_agent src/ workers/` returns nothing, and every `expertise.md` has a provenance header and is ≤ 12 KB.
9. **Antigravity:** in the same sandbox opened in Google Antigravity (installed with `--tools claude-code,antigravity`):
   - every persona greets, renders its menu and runs at least one skill item;
   - a `domain: python-backend` story is built in inline mode, using Priya's playbook;
   - the AppSec and Test Quality layers run;
   - Rex returns a verdict.

---

## 11. Risks and open questions

| # | Risk / question | Mitigation / how resolved |
|---|---|---|
| R1 | `when` gates may not evaluate plain-language conditions as intended | Verified in pilot (plan, Phase 4). Fallback: the layer instruction itself returns "no findings — not applicable" |
| R2 | The subagent `skills:` frontmatter field may not exist in the installed Claude Code | **Resolved in T3.1 (Claude Code 2.1.331):** preloaded skill content is in the worker's context. `--no-preload` stays for older versions. Never preload `security-review` (§5) |
| R3 | Menu `skill =` with plugin-prefixed names (`design:design-critique`) may not resolve | **Resolved in T1.7 (Claude Code 2.1.331):** `superpowers:test-driven-development` and `supabase:supabase-postgres-best-practices` dispatch directly from `skill =`. No prompt fallback needed in Claude Code (Antigravity: R11) |
| R4 | Context and token cost | 12 KB cap, on-demand references, fresh-context workers |
| R5 | Upstream drift or removal | Pinned commits, sha256 lock, vendored copies, monthly `--check-updates` |
| R6 | A BMAD release renames a setting used by the overrides | Release checklist runs acceptance criteria 3–6 after each BMAD update |
| R7 | BMAD v7 changes the module format (`bmod.toml`, `roster.toml`), the install route and the layout. v6 gets no new features after v6.12 | Planned migration (§11.1): keep `agents.yaml` as source of truth and add `build.py --target v7` once v7 is stable. Agent content doesn't change |
| R8 | Skills differ across machines | `check_skills.py` before install, with a missing-skill report |
| R9 | Active security testing against systems the user doesn't own | Kai is optional, read-only by default, and limited to listed hosts |
| R10 | Antigravity may not support subagents, and the inline fallback may run every specialist in one context | Inline mode loads only one playbook at a time and writes each report to a file before the next specialist starts. Measure in Phase 4B and trim the playbooks if needed |
| R11 | Antigravity may handle skill-by-name invocation from a BMAD menu differently than Claude Code | Verified in Phase 4B. Fallback: menu `prompt` items that say "read `<skills dir>/<skill>/SKILL.md` and follow it" |
| R12 | Copied skills may mention Claude Code-only tools (`Skill`, `Agent`, `TaskCreate`, MCP tool names) | `check_skills.py --ide antigravity` warns on them; those skills stay Claude Code-only menu items, marked `hosts: [claude-code]` in `agents.yaml` |
| Q1 | Should Forge Squad also ship as a plain Claude Code plugin (workers only) for non-BMAD use? | Deferred to v0.2 |

### 11.1 Update policy: v6.12.x vs v7

| BMAD release | Can you just update? | What to do |
|---|---|---|
| **v6.12.x bug fix** (e.g. 6.12.4 → 6.12.5) | **Yes**, with the full install command: `npx bmad-method@<version> install --directory . --modules bmm,tea --custom-source <forge-squad> --tools <tools> --yes`. **Don't use bare `--action quick-update`.** It skips fsq, or aborts the whole update, for a local-path install (§2 item 9a). `install-into-project.sh` (T3.5) should print the right command | Then run the update checklist (implementation plan T6.2): routing, review layers and definition-of-done checks. Bug fixes shouldn't rename settings, but the checklist proves it |
| **v7.0 and later** | **No.** This is a planned migration | Do it only once v7 leaves alpha (plan T6.4):<br>1. Add `build.py --target v7`, emitting `bmod.toml` + `roster.toml` in TEA 4.x's shape.<br>2. Copy v7's agent `SKILL.md` into the persona template.<br>3. Check the `bmad-build` setting names used in §7 (`implementation_handoff`, `review_layers`, `on_complete`) against v7 and rename them if needed.<br>4. Switch TEA to 4.x.<br>5. Re-run all acceptance criteria (§10).<br>Personas, expertise files, skill menus and workers don't change. Estimated effort: 1–2 days |

**Why build on v6.12.4 now:** it's stable, and v7 is alpha with frequent breaking changes. The cost is that v6 gets no new BMAD features. New features arrive with v7, after the migration above.

**Verification status:** tested in T1.7 on 2026-11-28, in place (6.12.4 → 6.12.4), since no newer 6.12.x exists yet. Bare `quick-update` behaves as described in §2 item 9a. The full-install-command update keeps fsq and `_bmad/custom/` intact. A real 6.12.x → 6.12.(x+1) update is still untested.

---

## 12. Google Antigravity support

### 12.1 What works the same
- **Install:** `npx bmad-method@6.12.4 install --directory . --modules bmm,tea --custom-source <forge-squad> --tools antigravity` (or `claude-code,antigravity` for both). BMAD writes the persona skills into `.agent/skills/`.
- **Personas:** "hey Priya", menus, `bmad-party-mode` and `bmad-help` use BMAD's own activation steps (`resolve_customization.py` via `uv`), which don't depend on the IDE.
- **Overrides:** `_bmad/custom/*.toml` are read by BMAD's scripts, not by the IDE, so they are shared by both hosts.
- **Test Architect (Murat)** and the BMAD agents install for Antigravity through the same `--tools` flag.

### 12.2 What differs

| Topic | Claude Code (full mode) | Antigravity (inline mode) |
|---|---|---|
| Workers | `.claude/agents/fsq-*.md`, launched by name | Not installed. Specialists run from their playbook file (§3.3, §7.2) |
| Skills the menus call | Already in `~/.claude/skills` and plugins | Copied by `sync_skills.py` into `~/.gemini/antigravity/skills` (global) or `.agent/skills` (project) |
| Plugin-prefixed skill names (`design:design-critique`) | Resolved by Claude Code's plugin system | No plugin namespace. `build.py --ide antigravity` renders the **unprefixed** name, and `sync_skills.py` copies the plugin's skill folder under that name. A name collision (two plugins with the same skill name) fails the sync and is listed for a manual rename |
| Skills that need Claude Code-only tools | Work | Marked `hosts: [claude-code]` in `agents.yaml`. `build.py --ide antigravity` leaves those items out of the menus |
| Review layers and definition of done | Each in its own named worker | Each in a generic fresh subagent if available, otherwise one after another in the session, writing every report to a file first |

### 12.3 `tools/sync_skills.py`
- **Input:** the set of skills referenced by `agents.yaml` (menus + worker preloads), minus those marked `hosts: [claude-code]`.
- **Source:** `~/.claude/skills/<skill>/`, or the plugin's skills folder under `~/.claude/plugins/` for prefixed names.
- **Target:** `--scope global` writes to `~/.gemini/antigravity/skills/<skill>/` (the default); `--scope project` writes to `<app>/.agent/skills/<skill>/`.
- **Behaviour:**
  - copies the whole skill folder (SKILL.md plus its scripts and references) and writes a `.forge-squad-sync` marker holding the source path and a sha256;
  - skips folders that are already identical;
  - **never overwrites** a folder without the marker (a skill you installed yourself), and reports it instead;
  - `--dry-run` lists the planned copies, and `--prune` removes only marked folders that are no longer referenced.
- **Read before copying:** the sync copies only skills already installed on this machine. It never downloads anything.

### 12.4 Rendering differences in `build.py`

| Flag | Effect |
|---|---|
| `--ide claude-code` (default) | Menus keep plugin prefixes; workers are emitted |
| `--ide antigravity` | Menus use unprefixed names and leave out `hosts: [claude-code]` items; no workers |
| `--ide both` | One `src/` that works in both hosts. Claude Code-only items get a host-aware `prompt` ("If you are in Claude Code, invoke the X skill; otherwise say it is unavailable here"). Prefixed names become prompts that try the prefixed name, then the unprefixed one |

Because the BMAD installer copies one `src/` for all chosen tools, **projects used in both IDEs are built with `--ide both`.**

### 12.5 Verified vs assumed

| Item | Status |
|---|---|
| BMAD installer supports `antigravity` and `antigravity-cli`, with the folders listed in §2 | **Verified** in v6.12.4 source |
| BMAD personas activate in Antigravity | Assumed (BMAD lists it as a supported platform); confirm in Phase 4B |
| Antigravity invokes a skill by name from a menu item | **Unverified**; see R11 |
| Antigravity offers generic subagents | **Unverified**; see R10. Inline mode works either way |
| Installed custom-module files are readable at `{project-root}/_bmad/fsq/<agent>/references/` | **False** (probe install, 2026-11-28). Skill folders are moved into the IDE skills folder; `_bmad/fsq/` keeps only `config.yaml` and `module-help.csv`. See §2 item 2a |

---

## 13. Activity viewer and cost tracking

Added 2026-11-29 at the maintainer's request: see what each agent is doing, and what a project costs.

### 13.1 Data source
Claude Code already records everything needed, per project, in `~/.claude/projects/<project path with "/" and "." replaced by "-">/`:
- `<session>.jsonl`: the main thread, with token usage per message and a `cost-state` record holding Claude Code's own `totalCostUSD` and per-model `modelUsage`;
- `<session>/subagents/agent-<id>.meta.json`: the worker type (`agentType`, for example `fsq-python-backend`), the task description and whether it finished;
- `<session>/subagents/agent-<id>.jsonl`: that agent's prompt, tool calls, files written, token usage and final report.

No hooks or extra logging are needed, and the same data covers interactive sessions and headless runs. `tools/telemetry.py` reads it (read-only).

### 13.2 Cost model
- **Session cost** is Claude Code's own `totalCostUSD` (list prices; on a subscription it is the API-equivalent value, not a bill).
- **Per-agent cost** is an estimate. Per-token rates for input, output, cache reads and 5-minute/1-hour cache writes are fitted by non-negative least squares to the sessions' own `modelUsage.costUSD`, so no prices are hard-coded. Each agent's tokens are priced with those rates, then scaled so the main thread plus all agents add up exactly to the session total. On the Phase 3 builds the fit reproduced both session totals to the cent ($4, $20, $0.20, $5 and $8 per million tokens).
- `tools/cost_report.py --project <app> --by story|agent|kind|session` prints the breakdown; `make cost PROJECT=<app>` is the short form.

### 13.3 Viewer
- `tools/trace_export.py --project <app> [--watch]` writes `viewer/data/<name>.json` (git-ignored: it contains prompts and paths) and lists it in `viewer/data/index.json`. `--watch` re-exports every 3 seconds during a build.
- `viewer/index.html` is a self-contained page (no build step; served with `make viewer PROJECT=<app>` at `http://localhost:8765`):
  - a sessions rail (builds, planning, persona chats) with cost and duration;
  - **the floor**: every agent of a build as an illustrated character (procedural SVG per persona, gear by role), standing in four stations (Prepare, Build, Review, Done), joined by conduits through junctions; sequential hand-offs (Priya → Ada) are drawn as arcs;
  - a replay: play, scrub and speed controls; agents light up while working, show their current tool call, and are flagged red when their report says FAIL or NEEDS WORK; a "now" line shows what the build lead said or who is working;
  - click an agent for a drawer with its task, cost and token split, working time, files changed, an ordered list of its tool calls, its report and its prompt;
  - cost ledger: who spent what in the session, and project spend by work item;
  - "Follow live" reloads the export every 3 seconds; light and dark themes; works down to phone width.
