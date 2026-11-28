# Third-party notices

Forge Squad's own code and text are MIT-licensed (see `LICENSE`). It also contains
material adapted from the projects below. Each imported file keeps an
`<!-- source: … -->` provenance header naming the upstream repo, commit and path.
The full upstream license texts are in `licenses/`.

"BMad", "BMad Method" and "BMad Core" are trademarks of BMad Code, LLC. Forge Squad
is a community module compatible with BMad Method v6 and is not affiliated with or
endorsed by BMad Code, LLC.

## Imported files

Sanitization rule ids refer to spec §8.7. `sha256` is the hash of the upstream file at the pinned commit.

| Upstream file | Repo @ commit | License | sha256 | Used in | Changes |
|---|---|---|---|---|---|
| `plugins/python-development/agents/fastapi-pro.md` | wshobson/agents @ `c96b5f6552dba32e4492307493ee613581430715` | MIT (`licenses/LICENSE-wshobson-agents`) | `8bfe30788186844526259259bd6383f9b7e2bfb6970ae1033857b8ba4908f0eb` | `src/skills/fsq-agent-python-backend/references/expertise.md` | S1 frontmatter dropped, S7 header |
| `plugins/llm-application-dev/agents/ai-engineer.md` | wshobson/agents @ `c96b5f6552dba32e4492307493ee613581430715` | MIT (`licenses/LICENSE-wshobson-agents`) | `3e337acbc20749df4cad66a968960f3aaec4c437b17d6ef2b2ea17cd63cd004c` | `src/skills/fsq-agent-ai-engineer/references/expertise.md` | S1 frontmatter dropped, S7 header |
| `security/security-appsec-engineer.md` | msitarzewski/agency-agents @ `8ae6164602c95ca78828b148b9052460ee426885` | MIT (`licenses/LICENSE-agency-agents`) | `a19f0bda46f4adca5737365dbc3c7ed93e9d93b71349536d92ff055dcf4e3b83` | `src/skills/fsq-agent-appsec/references/expertise.md`, `threat-modeling.md`, `sdlc.md` | S1 frontmatter dropped; S3 "Memory" identity bullet and "Learning & Memory" section removed; S5 two documentation links (pip-audit, npm audit) replaced with plain text; S6 heading emoji removed; S8 split into core, threat-modeling and secure-SDLC files; S7 headers |
| `src/bmm-skills/agents/bmad-agent-dev/SKILL.md` (as installed) | bmad-code-org/BMAD-METHOD @ `v6.12.4` | MIT (`licenses/LICENSE-bmad-method`) | — | `src/skills/fsq-agent-*/SKILL.md`, `tests/fixtures/bmad-6.12.4/` | Activation Steps 1–8 kept; identity and overview replaced; Step 3b added (spec §8.5) |
| `bmad-agent-dev/customize.toml`, `bmad-build/customize.toml`, `_bmad/config.toml` (as installed) | bmad-code-org/BMAD-METHOD @ `v6.12.4` | MIT (`licenses/LICENSE-bmad-method`) | — | `tests/fixtures/bmad-6.12.4/` (verbatim reference copies); structure of `src/skills/fsq-agent-*/customize.toml` | Fixtures unchanged |

## License summary

| Project | Copyright | License file |
|---|---|---|
| wshobson/agents | Copyright (c) 2024 Seth Hobson | `licenses/LICENSE-wshobson-agents` |
| msitarzewski/agency-agents | Copyright (c) 2025 AgentLand Contributors | `licenses/LICENSE-agency-agents` |
| bmad-code-org/BMAD-METHOD | Copyright (c) 2025 BMad Code, LLC | `licenses/LICENSE-bmad-method` |
