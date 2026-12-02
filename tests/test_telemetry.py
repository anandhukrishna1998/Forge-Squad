"""Telemetry, cost report and viewer export (spec §13) on a synthetic Claude Code transcript folder."""
import json
import random

import cost_report
import telemetry as t
import trace_export

RATES = {"input": 4e-6, "output": 20e-6, "cache_read": 0.2e-6, "cache_write_5m": 5e-6, "cache_write_1h": 8e-6}


def usage(i, o, cr, w5, w1):
    return {"input_tokens": i, "output_tokens": o, "cache_read_input_tokens": cr,
            "cache_creation_input_tokens": w5 + w1,
            "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}


def msg(mid, ts, u, content):
    return {"type": "assistant", "timestamp": ts, "message": {"id": mid, "model": "claude-test", "usage": u, "content": content}}


def tokens_of(u):
    return {"input": u["input_tokens"], "output": u["output_tokens"], "cache_read": u["cache_read_input_tokens"],
            "cache_write_5m": u["cache_creation"]["ephemeral_5m_input_tokens"], "cache_write_1h": u["cache_creation"]["ephemeral_1h_input_tokens"]}


def write_session(tdir, sid, main_usages, agents, skill="bmad-build", spec="spec-1-1-notes.md"):
    rows = [{"type": "user", "timestamp": "2026-11-28T10:00:00Z", "message": {"role": "user", "content": "Run the build"}}]
    total = {k: 0 for k in t.TOKEN_KINDS}
    for n, u in enumerate(main_usages):
        content = [{"type": "text", "text": f"step {n}"}]
        if n == 0:
            content.append({"type": "tool_use", "name": "Skill", "input": {"skill": skill}})
            content.append({"type": "tool_use", "name": "Write", "input": {"file_path": f"/app/_bmad-output/implementation-artifacts/{spec}"}})
        rows.append(msg(f"{sid}-m{n}", f"2026-11-28T10:0{n}:00Z", u, content))
        rows.append(msg(f"{sid}-m{n}", f"2026-11-28T10:0{n}:00Z", u, []))  # streamed duplicate block, same id
        for k, v in tokens_of(u).items():
            total[k] += v
    sub = tdir / sid / "subagents"
    sub.mkdir(parents=True)
    for aid, (atype, desc, prompt, us) in agents.items():
        (sub / f"agent-{aid}.meta.json").write_text(json.dumps({"agentType": atype, "description": desc, "finished": True}))
        arows = [{"type": "user", "timestamp": "2026-11-28T10:01:00Z", "message": {"role": "user", "content": prompt}}]
        for n, u in enumerate(us):
            arows.append(msg(f"{aid}-{n}", f"2026-11-28T10:1{n}:00Z", u,
                             [{"type": "tool_use", "name": "Edit", "input": {"file_path": f"/app/src/{aid}.py"}}, {"type": "text", "text": "RESULT: PASS"}]))
            for k, v in tokens_of(u).items():
                total[k] += v
        (sub / f"agent-{aid}.jsonl").write_text("\n".join(json.dumps(r) for r in arows))
    cost = sum(total[k] * RATES[k] for k in t.TOKEN_KINDS)
    rows.append({"type": "cost-state", "totalCostUSD": cost, "modelUsage": {"claude-test": {
        "inputTokens": total["input"], "outputTokens": total["output"], "cacheReadInputTokens": total["cache_read"],
        "cacheCreationEphemeral5mInputTokens": total["cache_write_5m"], "cacheCreationEphemeral1hInputTokens": total["cache_write_1h"],
        "costUSD": cost}}})
    (tdir / f"{sid}.jsonl").write_text("\n".join(json.dumps(r) for r in rows))
    return cost


def rand_usage(rng):
    return usage(rng.randint(1, 500), rng.randint(100, 9000), rng.randint(10_000, 900_000), rng.randint(0, 40_000), rng.randint(0, 40_000))


def make_project(tmp_path):
    rng = random.Random(7)
    tdir = tmp_path / "transcripts"
    tdir.mkdir()
    costs = {}
    costs["s1"] = write_session(tdir, "s1", [rand_usage(rng) for _ in range(3)], {
        "a1": ("fsq-python-backend", "Implement backend", "Read the spec", [rand_usage(rng), rand_usage(rng)]),
        "a2": ("fsq-ai-engineer", "Implement AI", "Report from the previous specialist (fsq-python-backend): done", [rand_usage(rng)]),
        "a3": ("general-purpose", "Blind Hunter review", "Review the diff", [rand_usage(rng)]),
        "a4": ("fsq-appsec", "AppSec review (Sam)", "Review the diff", [rand_usage(rng)]),
        "a5": ("fsq-reality-checker", "Release gate", "Run the gate", [rand_usage(rng)]),
    })
    for i in range(2, 8):  # more sessions so the 5 rates are identifiable
        costs[f"s{i}"] = write_session(tdir, f"s{i}", [rand_usage(rng) for _ in range(2)], {}, skill="bmad-prd")
    return tdir, costs


def test_fit_rates_recovers_prices_and_costs_add_up(tmp_path):
    tdir, costs = make_project(tmp_path)
    data = t.load_project(tmp_path / "app", transcripts=tdir)
    for k, v in RATES.items():
        assert abs(data["rates"][k] - v) / v < 1e-6, k
    for s in data["sessions"]:
        assert abs(s.cost - costs[s.id]) < 1e-9
        assert abs(s.main_cost + sum(a.cost for a in s.agents) - s.cost) < 1e-9


def test_parse_build_session(tmp_path):
    tdir, _ = make_project(tmp_path)
    data = t.load_project(tmp_path / "app", transcripts=tdir)
    build = next(s for s in data["sessions"] if s.id == "s1")
    assert build.kind == "build" and build.story == "1-1-notes" and build.label == "Build: 1-1-notes"
    by = {a.id: a for a in build.agents}
    assert by["a1"].persona["name"] == "Priya" and by["a1"].phase == "implement"
    assert by["a2"].persona["name"] == "Ada" and by["a2"].after == "a1"  # sequential hand-off detected
    assert by["a3"].persona["name"] == "Blind Hunter" and by["a3"].phase == "review"
    assert by["a4"].persona["name"] == "Sam" and by["a4"].phase == "review"
    assert by["a5"].persona["name"] == "Rex" and by["a5"].phase == "done"
    assert by["a1"].files == ["/app/src/a1.py"] and by["a1"].result == "RESULT: PASS"
    plan = next(s for s in data["sessions"] if s.id == "s2")
    assert plan.kind == "planning" and plan.label == "Plan: PRD"


def test_cost_report_and_export(tmp_path, capsys):
    tdir, costs = make_project(tmp_path)
    assert cost_report.main(["--project", str(tmp_path / "app"), "--transcripts", str(tdir), "--by", "agent"]) == 0
    out = capsys.readouterr().out
    assert f"Total: ${sum(costs.values()):,.2f}" in out and "Priya" in out and "Rex" in out
    dest = tmp_path / "viewer" / "data" / "x.json"
    payload = trace_export.export(tmp_path / "app", dest, transcripts=tdir, kinds={"build"}, label="Demo")
    assert payload["totals"]["builds"] == 1 and len(payload["sessions"]) == 1
    assert json.loads(dest.read_text())["sessions"][0]["agents"][0]["persona"]["name"] == "Priya"
    assert json.loads((dest.parent / "index.json").read_text())["files"][0] == {"file": "data/x.json", "label": "Demo"}


def test_transcript_folder_name():
    from pathlib import Path
    assert t.project_transcripts(Path("/Users/me/projects/Forge-Squad/.sandbox/app"), home=Path("/h")) == \
        Path("/h/.claude/projects/-Users-me-projects-Forge-Squad--sandbox-app")


def test_cost_report_json_builds_only_total(tmp_path, capsys):
    tdir, costs = make_project(tmp_path)
    assert cost_report.main(["--project", str(tmp_path / "app"), "--transcripts", str(tdir), "--builds-only", "--json"]) == 0
    assert abs(json.loads(capsys.readouterr().out)["total"] - costs["s1"]) < 1e-9
