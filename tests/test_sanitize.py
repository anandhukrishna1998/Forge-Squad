"""T2.3: one test per sanitization rule (spec §8.7), plus an end-to-end agent build."""
from pathlib import Path

import pytest
import yaml

import sanitize as s
from common import save_lock

FIX = Path(__file__).parent / "fixtures" / "upstream"


def read(name):
    return (FIX / name).read_text()


def test_s1_strips_frontmatter():
    out = s.s1_strip_frontmatter(read("voltagent-protocol.md"))
    assert not out.startswith("---") and "model: sonnet" not in out
    assert out.startswith("You are a demo developer.")


def test_s2_voltagent_protocol_removed():
    log = []
    out = s.s2_voltagent(s.s1_strip_frontmatter(read("voltagent-protocol.md")), log)
    assert "requesting_agent" not in out
    assert "Communication Protocol" not in out
    assert "Query context manager" not in out
    assert '"agent": "demo-dev"' not in out and "Progress tracking:" not in out
    assert "Delivery notification" not in out and "99.9% uptime" not in out
    assert "Review existing code" in out and "Safety mechanisms:" in out


def test_s3_memory_claims_removed_identity_kept():
    log = []
    out = s.s3_agency(s.s1_strip_frontmatter(read("agency-memory.md")), log)
    assert "Learning & Memory" not in out and "Pattern Recognition" not in out
    assert "**Memory**" not in out
    assert "persistent memory" not in out and "You remember" not in out
    assert "Your Identity" in out and "Identity & Memory" not in out
    assert "**Role**: Testing specialist" in out and "Your Success Metrics" in out


def test_s4_out_of_roster_agents_removed():
    log = []
    text = s.s2_voltagent(s.s1_strip_frontmatter(read("voltagent-protocol.md")), [])
    out = s.s4_roster(text, log)
    assert "api-designer" not in out and "devops-engineer" not in out
    assert "Integration with other agents" not in out
    md = "## Key Distinctions\n- vs database-architect: defers\n\n## Keep\n- defer to database-architect here\n- stays\n"
    out = s.s4_roster(md, [])
    assert "Key Distinctions" not in out and "database-architect" not in out and "- stays" in out


def test_s5_flags_install_and_injection_lines():
    rules = {r for r, _ in s.s5_flags(read("install-commands.md"))}
    assert {"curl", "url", "pip-install", "ignore-instructions"} <= rules


def test_s5_strip_status_removes_line():
    text = "keep\npip install demo-package\nkeep too"
    out = s.apply_approvals(text, {("pip-install", "pip install demo-package"): "strip"})
    assert out == "keep\nkeep too"


def test_s6_heading_emoji_removed_but_not_in_code():
    md = "## 🎯 Your Core Mission\n```\n## 🎯 inside code\n```\ntext 🎯 stays\n"
    out = s.s6_heading_emoji(md)
    assert "## Your Core Mission" in out and "## 🎯 inside code" in out and "text 🎯 stays" in out


def test_s7_header_lines():
    assert s.s7_header(["<!-- source: a@b:c · MIT · modified: sanitized (S1) -->"]).startswith("<!-- source: a@b:c")


def test_s9_secondary_include_and_label_and_level_shift():
    md = "# T\n## Capabilities\n### Keep Me\n- a\n#### Child\n- b\n### Drop Me\n- c\n\nSafety mechanisms:\n- x\n- y\n"
    src = {"path": "p", "role": "secondary", "include_sections": ["Capabilities > Keep Me", "label:Safety mechanisms"]}
    out = s.s9_select(md, src, [])
    assert "## Keep Me" in out and "### Child" in out and "Drop Me" not in out
    assert "## Safety mechanisms" in out and "- y" in out
    with pytest.raises(s.SanitizeError):
        s.s9_select(md, {**src, "include_sections": ["Missing"]}, [])


def test_s9_primary_exclude_requires_match():
    md = "# T\n## A\nx\n## B\ny\n"
    assert "## B" not in s.s9_select(md, {"path": "p", "role": "primary", "exclude_sections": ["B"]}, [])
    with pytest.raises(s.SanitizeError):
        s.s9_select(md, {"path": "p", "role": "primary", "exclude_sections": ["Nope"]}, [])


def test_s10_replace_and_line_delete():
    src = {"path": "p", "replace": [{"from": "old words", "to": "new words"}, {"from": "- drop me", "to": ""}]}
    out = s.s10_replace("keep old words\n- drop me\n- drop me too\n", src, [])
    assert out == "keep new words\n- drop me too\n"
    with pytest.raises(s.SanitizeError):
        s.s10_replace("x", {"path": "p", "replace": [{"from": "absent", "to": "y"}]}, [])


def _root(tmp_path, split):
    vend = tmp_path / "vendor/acme/agents"
    vend.mkdir(parents=True)
    (vend / "big.md").write_text(read("big-30kb.md"))
    agent = {"code": "fsq-agent-big", "name": "Big", "expertise": {
        "sources": [{"repo": "acme/agents", "ref": "abc", "path": "big.md", "role": "primary"}], **split}}
    cfg = {"module": {"code": "fsq"}, "defaults": {"expertise_budget_kb": 12}, "agents": [agent]}
    (tmp_path / "agents.yaml").write_text(yaml.safe_dump(cfg))
    (tmp_path / "docs").mkdir()
    save_lock({"files": [], "licenses": {"acme/agents": "MIT"}, "approvals": []}, tmp_path)
    return tmp_path


def test_s8_budget_enforced(tmp_path):
    with pytest.raises(s.SanitizeError, match="budget"):
        s.run(_root(tmp_path, {}))


def test_s8_split_produces_references_under_budget(tmp_path):
    root = _root(tmp_path, {"split": [
        {"file": "topics-a.md", "title": "Topics 1-3", "sections": ["Topic 1", "Topic 2", "Topic 3"]},
        {"file": "topics-b.md", "title": "Topics 4-5", "sections": ["Topic 4", "Topic 5"]}]})
    out = s.run(root)["fsq-agent-big"]
    assert set(out) == {"expertise.md", "topics-a.md", "topics-b.md"}
    exp = out["expertise.md"]
    assert len(exp.encode()) <= 12 * 1024
    assert exp.startswith("<!-- source: acme/agents@abc:big.md · MIT")
    assert "## Topic 6" in exp and "## Topic 1" not in exp and "`references/topics-a.md`" in exp
    assert out["topics-a.md"].startswith("<!-- source:") and "## Topic 2" in out["topics-a.md"]
    ref_dir = root / "src/skills/fsq-agent-big/references"
    assert sorted(p.name for p in ref_dir.iterdir()) == ["expertise.md", "topics-a.md", "topics-b.md"]


def test_real_tree_is_clean():
    """Generated output of the real agents.yaml: no protocol residue, budgets met, headers present."""
    skills = Path(__file__).resolve().parent.parent / "src" / "skills"
    exps = sorted(skills.glob("fsq-agent-*/references/expertise.md"))
    assert len(exps) >= 16
    for p in skills.glob("fsq-agent-*/references/*.md"):
        text = p.read_text()
        assert "requesting_agent" not in text, p
        assert text.startswith("<!-- "), p
    for p in exps:
        assert len(p.read_bytes()) <= 12 * 1024, p
