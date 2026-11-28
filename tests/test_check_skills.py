"""T2.5: check_skills.py resolves user skills, plugin skills/commands and built-ins, and reports misses."""
import json

import yaml

import check_skills as cs


def make(tmp_path, menu_skills, worker_skills=()):
    root, home = tmp_path / "repo", tmp_path / "home"
    d = root / "src/skills/fsq-agent-a"
    d.mkdir(parents=True)
    items = "".join(f'[[agent.menu]]\ncode = "M{i}"\ndescription = "d"\nskill = "{s}"\n\n' for i, s in enumerate(menu_skills))
    (d / "customize.toml").write_text('[agent]\nname = "A"\n\n' + items)
    (root / "agents.yaml").write_text(yaml.safe_dump({"agents": [
        {"code": "fsq-agent-a", "worker": {"name": "fsq-a", "skills": list(worker_skills)}}]}))
    (home / ".claude/skills/real-skill").mkdir(parents=True)
    (home / ".claude/skills/real-skill/SKILL.md").write_text("---\nname: real-skill\n---\n")
    plug = home / ".claude/plugins/cache/market/plug/1.0.0"
    (plug / ".claude-plugin").mkdir(parents=True)
    (plug / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "plug"}))
    (plug / "skills/x").mkdir(parents=True)
    (plug / "skills/x/SKILL.md").write_text("x")
    (plug / "commands").mkdir()
    (plug / "commands/y.md").write_text("y")
    return root, home


def test_all_resolve(tmp_path):
    root, home = make(tmp_path, ["real-skill", "plug:x", "plug:y", "security-review", "bmad-build"], ["real-skill"])
    lines = []
    assert cs.check(root, home, None, lines.append) == 0
    assert lines[-1] == "check_skills: 5 skills referenced, 0 missing"


def test_fake_skill_fails_with_location(tmp_path):
    root, home = make(tmp_path, ["real-skill", "no-such-skill", "plug:nope", "other:x"], ["also-fake"])
    lines = []
    assert cs.check(root, home, None, lines.append) == 1
    assert "MISSING no-such-skill ← fsq-agent-a M1" in lines
    assert "MISSING plug:nope ← fsq-agent-a M2" in lines
    assert "MISSING other:x ← fsq-agent-a M3" in lines
    assert "MISSING also-fake ← fsq-agent-a worker" in lines


def test_bmad_skills_checked_when_project_given(tmp_path):
    root, home = make(tmp_path, ["bmad-build"])
    project = tmp_path / "app"
    (project / ".claude/skills").mkdir(parents=True)
    lines = []
    assert cs.check(root, home, project, lines.append) == 1
    (project / ".claude/skills/bmad-build").mkdir()
    (project / ".claude/skills/bmad-build/SKILL.md").write_text("b")
    assert cs.check(root, home, project, lines.append) == 0
