"""T2.4: build.py golden files, validation and determinism."""
import copy
import csv
import io
import json
import tomllib
from pathlib import Path

import pytest

import build
from common import ROOT, load_agents

FIX = Path(__file__).parent / "fixtures"
PHASE1 = ["fsq-agent-python-backend", "fsq-agent-ai-engineer", "fsq-agent-appsec"]


def test_template_reproduces_bmad_fixture_exactly():
    """With Amelia's values and no Step 3b, the template is the BMAD 6.12.4 SKILL.md byte for byte."""
    e = build.env(ROOT)
    out = e.get_template("SKILL.md.j2").render(
        code="bmad-agent-dev",
        description="Senior software engineer who implements stories and code changes. Use when the user asks to talk to Amelia or requests the developer agent",
        name="Amelia", title="Senior Software Engineer",
        overview="You are Amelia, the Senior Software Engineer. You execute approved stories with test-first discipline — red, green, refactor — shipping verified code that meets every acceptance criterion. File paths and AC IDs are your vocabulary.",
        example="hey Amelia, let's implement the next story", dismiss="her", expertise=False)
    assert out == (FIX / "bmad-6.12.4/bmad-agent-dev/SKILL.md").read_text()


@pytest.fixture(scope="module")
def rendered():
    return build.render_all(ROOT)


@pytest.mark.parametrize("code", PHASE1)
def test_phase1_skill_md_golden(rendered, code):
    assert rendered[ROOT / "src/skills" / code / "SKILL.md"] == (FIX / "phase1-skeleton" / code / "SKILL.md").read_text()


@pytest.mark.parametrize("code", PHASE1)
def test_phase1_customize_semantically_equal(rendered, code):
    """Documented difference: only the generated-file header comment changes."""
    new = tomllib.loads(rendered[ROOT / "src/skills" / code / "customize.toml"])
    old = tomllib.loads((FIX / "phase1-skeleton" / code / "customize.toml").read_text())
    assert new == old


def test_every_customize_parses_and_has_valid_menu(rendered):
    for path, text in rendered.items():
        if path.name != "customize.toml":
            continue
        agent = tomllib.loads(text)["agent"]
        codes = [m["code"] for m in agent["menu"]]
        assert 6 <= len(codes) <= 12, path
        assert len(set(codes)) == len(codes), path
        for m in agent["menu"]:
            assert ("skill" in m) != ("prompt" in m), (path, m["code"])


def test_testers_have_tr_and_workers_have_dw(rendered):
    cfg = load_agents()
    for a in cfg["agents"]:
        menu = tomllib.loads(rendered[ROOT / "src/skills" / a["code"] / "customize.toml"])["agent"]["menu"]
        codes = {m["code"] for m in menu}
        if a.get("worker"):
            assert "DW" in codes, a["code"]
            dw = next(m for m in menu if m["code"] == "DW")["prompt"]
            assert f"`{a['worker']['name']}`" in dw and "INLINE MODE" in dw and f"{a['code']}/references/expertise.md" in dw
        if a["kind"] == "tester":
            assert "TR" in codes, a["code"]


def test_module_files(rendered):
    cfg = load_agents()
    rows = list(csv.reader(io.StringIO(rendered[ROOT / "src/skills/module-help.csv"])))
    assert {len(r) for r in rows} == {13}
    assert [r[1] for r in rows[2:]] == [a["code"] for a in cfg["agents"]]
    market = json.loads(rendered[ROOT / ".claude-plugin/marketplace.json"])
    assert market["plugins"][0]["skills"] == [f"./src/skills/{a['code']}" for a in cfg["agents"]]
    import yaml
    mod = yaml.safe_load(rendered[ROOT / "src/skills/module.yaml"])
    assert mod["code"] == "fsq" and [a["code"] for a in mod["agents"]] == [a["code"] for a in cfg["agents"]]


def test_workers(rendered):
    workers = {p.name: t for p, t in rendered.items() if p.parent.name == "workers"}
    assert len(workers) == 15  # every agent except Paula (persona only)
    sam = workers["fsq-appsec.md"]
    assert sam.startswith("---\nname: fsq-appsec\n") and "\ntools: Read, Glob, Grep, Bash, Skill\n" in sam
    assert "Read-only: never create" in sam and "skills: semgrep, differential-review" in sam and "security-review" not in sam.split("---", 2)[1]
    assert "Never spawn subagents" in sam and "requesting_agent" not in sam


def test_no_preload_omits_skills_field():
    files = build.render_all(ROOT, preload=False)
    for p, t in files.items():
        if p.parent.name == "workers":
            assert "\nskills:" not in t.split("---", 2)[1], p


def test_build_is_deterministic():
    assert build.render_all(ROOT) == build.render_all(ROOT)


def _cfg():
    return copy.deepcopy(load_agents())


def test_validation_catches_errors():
    cfg = _cfg()
    a = cfg["agents"][1]
    a["menu"].append({"code": "XYZ", "description": "bad", "skill": "x"})
    a["menu"].append({"code": "FA", "description": "dupe", "skill": "x"})
    del cfg["agents"][2]["role"]
    cfg["agents"][3]["menu"] = cfg["agents"][3]["menu"][:2]
    cfg["agents"][4]["menu"][0]["prompt"] = "both set"
    errs = "\n".join(build.validate(cfg, ROOT))
    assert "'XYZ' must be two capital letters" in errs
    assert "duplicate menu codes ['FA']" in errs
    assert "missing required field `role`" in errs
    assert "menu items (need 6–12)" in errs
    assert "exactly one of skill / prompt" in errs


def test_validation_requires_dw_for_workers_when_overridden():
    cfg = _cfg()
    a = cfg["agents"][1]
    a["menu"].append({"code": "DW", "description": "custom", "prompt": "x"})  # explicit DW is respected
    assert not [e for e in build.validate(cfg, ROOT) if "DW" in e]


def test_project_overrides_resolve_shape(rendered):
    """bmad-build.toml: handoff, on_complete and facts must sit in [workflow], not inside a review layer."""
    w = tomllib.loads(rendered[ROOT / "project-overrides/_bmad/custom/bmad-build.toml"])["workflow"]
    assert w["implementation_handoff"].startswith("Read the frontmatter of {spec_file}")
    assert w["on_complete"].strip().startswith("Forge Squad definition of done")
    assert [l["id"] for l in w["review_layers"]] == ["fsq-appsec", "fsq-ai-security", "fsq-a11y", "fsq-test-quality"]
    assert all(set(l) <= {"id", "name", "when", "instruction"} for l in w["review_layers"])
    assert {l["id"] for l in w["review_layers"] if "when" in l} == {"fsq-ai-security", "fsq-a11y"}
    for l in w["review_layers"]:
        assert "FULL MODE" in l["instruction"] and "INLINE MODE" in l["instruction"] and "{diff_file}" in l["instruction"]
    e = tomllib.loads(rendered[ROOT / "project-overrides/_bmad/custom/bmad-create-epics-and-stories.toml"])["workflow"]
    assert any("`domain:`" in f for f in e["persistent_facts"]) and any("`test_types:`" in f for f in e["persistent_facts"])
