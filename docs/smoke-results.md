# Smoke results (T2.7)

2026-11-28 · Claude Code 2.1.331 · BMAD 6.12.4 + TEA v1.27.2 · sandbox reinstalled with the full install command (`--custom-source ../..`), 55 skills, 16 `fsq-agent-*`.
Each check ran headless (`claude -p`, stream-json transcripts). Skill items were sent by resuming (forking) the agent's greeting session.

| Agent | Greets with icon | Menu rows | Reads expertise.md (Step 3b) | Skill item | Skill loaded |
|---|---|---|---|---|---|
| Paula 🎯 | ✅ | 8 | ✅ first run; skipped on the rerun (see notes) | WS → `product-management:write-spec` | ✅ |
| Priya 🐍 | ✅ | 8 | ✅ | FA → `fastapi` | ✅ |
| Leo 🖥️ | ✅ | 10 | ✅ | SH → `shadcn` | ✅ |
| Uma 🎨 | ✅ | 11 | ✅ | WG → `web-design-guidelines` | ✅ |
| Ada 🤖 | ✅ | 11 | ✅ | PE → `prompt-engineering-patterns` | ✅ |
| Max 🔌 | ✅ | 11 | ✅ | TD → `tool-design` | ✅ |
| Nova 🕸️ | ✅ | 11 | ✅ | MP → `multi-agent-patterns` | ✅ |
| Tess 🧪 | ✅ | 8 | ✅ | PB → `property-based-testing` | ✅ |
| Abe 📡 | ✅ | 7 | ✅ | AP → `api-and-interface-design` | ✅ |
| Pia 🌐 | ✅ | 9 | ✅ | WT → `webapp-testing` | ✅ |
| Flash ⚡ | ✅ (after fix) | 7 | ✅ | PO → `performance-optimization` | ✅ |
| Ally ♿ | ✅ (after fix) | 10 | ✅ | WC → `wcag-audit-patterns` | ✅ |
| Eve 📏 | ✅ | 11 | ✅ | LE → `llm-evaluation` | ✅ |
| Rex 🔍 | ✅ | 6 | ✅ | VC → `superpowers:verification-before-completion` | ✅ |
| Sam 🛡️ | ✅ | 10 | ✅ | CV → `cvss-scoring` | ✅ |
| Iris 🧿 | ✅ | 9 | ✅ | GD → `guardrail-design` | ✅ |

| Roster check | Result |
|---|---|
| `bmad-party-mode` | ✅ lists all 16 Forge Squad agents (module `fsq`) with the BMAD and TEA agents |
| `bmad-help` | ✅ lists all 16 Forge Squad agents with menu codes |

## Notes

- **Fix made during T2.7:** on the first run "hey Flash" and "hey Ally" were not recognized ("I don't see an Ally persona"), although all 16 skills were registered (664 skills in the session). With that many skills the host appears to shorten descriptions, and ours put the persona name at the end. `build.py` now starts every description with the name (`Flash, the Performance & Load Tester (Forge Squad persona). Use when the user says "hey Flash", …`). After reinstalling, both activate. The Phase 1 SKILL.md goldens were updated for this one frontmatter change.
- **Flake:** on the rerun Paula greeted and showed her menu without reading `references/expertise.md`. Step 3b is plain instruction text, so a model can occasionally skip it; her menu prompts name the playbook sections, which makes her read it when an item runs. Watch for this in Phase 4.
- The first rerun of Flash and Ally was cut off by the account's usage limit and was repeated after it reset.
