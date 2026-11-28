# Development environment

Recorded for T0.1 on 2026-11-28 (macOS 27.2.1, Apple Silicon).

| Tool | Version | Notes |
|---|---|---|
| Node.js | v26.13.1 | ≥ 20.12 required by `bmad-method` |
| npm / npx | 11.20.0 | |
| uv | 0.13.10 | Runs BMAD's `resolve_customization.py` / `resolve_config.py` and Forge Squad's `tools/` |
| gh | logged in (github.com, scopes `repo`, `workflow`, `read:org`, `gist`) | Used to fetch pinned upstream files (`gh api …?ref=<sha>`) |
| git | 2.54.0 (Apple Git-157) | |
| Claude Code | 2.1.331 | Relevant to R2 (subagent `skills:` frontmatter); checked in T3.1 |
| Python (system) | 3.9.6 | Not used directly; `uv` manages the project interpreter |
| GNU Make | 3.81 | |

Google Antigravity: not installed yet (recorded in T4B.1).
