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
