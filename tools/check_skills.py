"""Verify every skill Forge Squad references is installed on this machine (plan T2.5, spec §5, NFR-7).

Usage:
    uv run tools/check_skills.py [--project <app-dir>] [--home <dir>] [--ide claude-code]

Collects every `skill = "…"` from src/skills/fsq-agent-*/customize.toml and every worker `skills:` entry in
agents.yaml, then resolves each name:
  - unprefixed  → <home>/.claude/skills/<name>/SKILL.md, or <project>/.claude/skills/<name>/SKILL.md
                  (bmad-* names are BMAD's own skills: checked in --project when given, otherwise assumed present)
  - prefixed    → <plugin>:<name> in an installed plugin folder under <home>/.claude/plugins/{cache,synced}/
                  whose .claude-plugin/plugin.json has that name: skills/<name>/SKILL.md or commands/<name>.md
  - built-in    → Claude Code built-in skills (BUILTIN below), which have no folder on disk
Prints `MISSING <skill> ← <agent> <menu-code>` for each miss and exits 1.
"""
from __future__ import annotations

import argparse
import json
import sys
import tomllib
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_agents  # noqa: E402

BUILTIN = {"security-review", "claude-api"}  # Claude Code built-in skills (no SKILL.md on disk), checked against Claude Code 2.1.331


def references(root: Path = ROOT) -> dict[str, list[str]]:
    """skill name -> ['<agent> <menu-code>' | '<agent> worker', …]"""
    refs: dict[str, list[str]] = defaultdict(list)
    for toml_path in sorted((root / "src/skills").glob("fsq-agent-*/customize.toml")):
        agent = toml_path.parent.name
        for item in tomllib.loads(toml_path.read_text(encoding="utf-8"))["agent"].get("menu", []):
            if item.get("skill"):
                refs[item["skill"]].append(f"{agent} {item['code']}")
    for toml_path in sorted((root / "project-overrides/_bmad/custom").glob("*.toml")):
        for item in tomllib.loads(toml_path.read_text(encoding="utf-8")).get("agent", {}).get("menu", []):
            if item.get("skill"):
                refs[item["skill"]].append(f"{toml_path.stem} (override) {item['code']}")
    for a in load_agents(root)["agents"]:
        for s in (a.get("worker") or {}).get("skills") or []:
            refs[s].append(f"{a['code']} worker")
    return refs


def plugin_index(home: Path) -> dict[str, list[Path]]:
    """plugin name -> install folders."""
    index: dict[str, list[Path]] = defaultdict(list)
    base = home / ".claude" / "plugins"
    for manifest in list(base.glob("cache/*/*/*/.claude-plugin/plugin.json")) + list(base.glob("synced/*/*/.claude-plugin/plugin.json")):
        try:
            name = json.loads(manifest.read_text(encoding="utf-8")).get("name")
        except (OSError, json.JSONDecodeError):
            continue
        if name:
            index[name].append(manifest.parent.parent)
    return index


def resolve(name: str, home: Path, project: Path | None, plugins: dict[str, list[Path]]) -> str | None:
    """Return where the skill was found, or None."""
    if name in BUILTIN:
        return "built-in"
    if ":" in name:
        plugin, skill = name.split(":", 1)
        for folder in plugins.get(plugin, []):
            for cand in (folder / "skills" / skill / "SKILL.md", folder / "commands" / f"{skill}.md"):
                if cand.exists():
                    return str(cand)
        return None
    for base in [home / ".claude" / "skills"] + ([project / ".claude" / "skills"] if project else []):
        cand = base / name / "SKILL.md"
        if cand.exists():
            return str(cand)
    if name.startswith("bmad-") and project is None:
        return "BMAD (assumed; pass --project to verify)"
    return None


def check(root: Path = ROOT, home: Path = Path.home(), project: Path | None = None, out=print) -> int:
    refs = references(root)
    plugins = plugin_index(home)
    missing = 0
    for name in sorted(refs):
        if resolve(name, home, project, plugins) is None:
            for where in refs[name]:
                out(f"MISSING {name} ← {where}")
            missing += 1
    out(f"check_skills: {len(refs)} skills referenced, {missing} missing")
    return 1 if missing else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", type=Path, help="app directory whose .claude/skills also counts (and is required for bmad-*)")
    ap.add_argument("--home", type=Path, default=Path.home())
    ap.add_argument("--ide", choices=["claude-code"], default="claude-code", help="antigravity is added in T4B.4")
    args = ap.parse_args(argv)
    return check(home=args.home, project=args.project)


if __name__ == "__main__":
    sys.exit(main())
