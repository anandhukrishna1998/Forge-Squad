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
