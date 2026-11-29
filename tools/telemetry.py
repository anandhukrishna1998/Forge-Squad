"""Read a project's Claude Code transcripts into sessions, agents, activity and cost (spec §13).

Claude Code stores every session of a project in ~/.claude/projects/<sanitized project path>/:
  <session>.jsonl                      main thread (messages with token usage, a `cost-state` record)
  <session>/subagents/agent-<id>.jsonl each subagent's messages
  <session>/subagents/agent-<id>.meta.json  {agentType, description, toolUseId, finished, …}

Per-session cost comes from Claude Code's own `cost-state.totalCostUSD`. Per-agent cost is estimated
from each agent's token usage with per-token rates fitted to the sessions' own model totals (least
squares over `modelUsage.costUSD`), then scaled so every session's agents and main thread add up to
its exact total. No prices are hard-coded.

This module only reads files. Prompts and file paths stay on this machine.
"""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
TOKEN_KINDS = ["input", "output", "cache_read", "cache_write_5m", "cache_write_1h"]

PLANNING = {
    "bmad-product-brief": "Product brief", "bmad-prfaq": "PRFAQ", "bmad-prd": "PRD", "bmad-ux": "UX design",
    "bmad-architecture": "Architecture", "bmad-create-epics-and-stories": "Epics & stories",
    "bmad-sprint-planning": "Sprint planning", "bmad-brainstorming": "Brainstorming",
}
BMAD_ROLES = {  # built-in BMAD layers launched as general-purpose subagents
    "blind hunter": ("Blind Hunter", "🕶️", "BMAD reviewer", "review"),
    "edge case": ("Edge Case Hunter", "🧭", "BMAD reviewer", "review"),
    "verification gap": ("Verification Gap", "🔎", "BMAD reviewer", "review"),
    "context": ("Context Compiler", "📚", "BMAD helper", "plan"),
}
PHASES = ["plan", "implement", "review", "done", "other"]


def project_transcripts(project: Path, home: Path | None = None) -> Path:
    """~/.claude/projects/<path with every '/' and '.' replaced by '-'>."""
    home = home or Path.home()
    return home / ".claude" / "projects" / re.sub(r"[/.]", "-", str(project.resolve()))


def _ts(value: str | None) -> float | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def _usage_tokens(u: dict[str, Any]) -> dict[str, int]:
    cc = u.get("cache_creation") or {}
    w5, w1 = cc.get("ephemeral_5m_input_tokens"), cc.get("ephemeral_1h_input_tokens")
    if w5 is None and w1 is None:
        w5, w1 = u.get("cache_creation_input_tokens", 0), 0
    return {"input": u.get("input_tokens", 0), "output": u.get("output_tokens", 0),
            "cache_read": u.get("cache_read_input_tokens", 0), "cache_write_5m": w5 or 0, "cache_write_1h": w1 or 0}


def _model_tokens(m: dict[str, Any]) -> dict[str, int]:
    w5 = m.get("cacheCreationEphemeral5mInputTokens")
    w1 = m.get("cacheCreationEphemeral1hInputTokens")
    if w5 is None and w1 is None:
        w5, w1 = m.get("cacheCreationInputTokens", 0), 0
    return {"input": m.get("inputTokens", 0), "output": m.get("outputTokens", 0),
            "cache_read": m.get("cacheReadInputTokens", 0), "cache_write_5m": w5 or 0, "cache_write_1h": w1 or 0}


def _add(a: dict[str, int], b: dict[str, int]) -> None:
    for k in TOKEN_KINDS:
        a[k] = a.get(k, 0) + b.get(k, 0)


def _short(text: str, n: int = 160) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[: n - 1] + "…"


def _tool_label(name: str, inp: dict[str, Any]) -> str:
    for key in ("description", "file_path", "skill", "pattern", "command", "prompt", "query", "url"):
        if inp.get(key):
            value = str(inp[key])
            if key == "file_path":
                value = "/".join(Path(value).parts[-3:])
            return _short(value, 110)
    return ""


@dataclass
class Activity:
    t: float
    kind: str  # tool | text
    name: str
    label: str


@dataclass
class Agent:
    id: str
    type: str
    description: str
    persona: dict[str, str]
    phase: str
    status: str
    start: float | None = None
    end: float | None = None
    prompt: str = ""
    result: str = ""
    tokens: dict[str, int] = field(default_factory=dict)
    cost: float = 0.0
    tools: list[Activity] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    tool_use_id: str = ""
    after: str | None = None  # id of the agent whose report it received (sequential hand-off)


@dataclass
class Session:
    id: str
    label: str
    kind: str  # planning | build | persona | other
    story: str | None
    status: str
    start: float | None
    end: float | None
    cost: float
    cost_exact: bool
    prompt: str
    skills: list[str]
    main_tokens: dict[str, int]
    main_cost: float
    narrative: list[Activity]
    agents: list[Agent]
    models: dict[str, dict[str, Any]]
    lines_added: int = 0
    lines_removed: int = 0


def load_personas(root: Path = ROOT) -> dict[str, dict[str, str]]:
    """worker name / persona skill → {name, icon, title, team, code}."""
    out: dict[str, dict[str, str]] = {}
    cfg = yaml.safe_load((root / "agents.yaml").read_text(encoding="utf-8"))
    for a in cfg["agents"]:
        p = {"name": a["name"], "icon": a["icon"], "title": a["title"], "team": a["team"], "code": a["code"], "kind": a["kind"]}
        out[a["code"]] = p
        if a.get("worker"):
            out[a["worker"]["name"]] = p
    return out


def _persona_for(agent_type: str, description: str, personas: dict[str, dict[str, str]]) -> tuple[dict[str, str], str]:
    if agent_type in personas:
        p = personas[agent_type]
        d = description.lower()
        if p["kind"] == "builder":
            phase = "implement"
        elif "review" in d or p["kind"] == "security":
            phase = "review"
        else:
            phase = "done"
        return p, phase
    d = description.lower()
    for key, (name, icon, title, phase) in BMAD_ROLES.items():
        if key in d:
            return {"name": name, "icon": icon, "title": title, "team": "bmad", "code": "", "kind": "bmad"}, phase
    phase = "review" if "review" in d else "implement" if "implement" in d else "other"
    return {"name": agent_type.replace("-", " ").title(), "icon": "🤖", "title": "Subagent", "team": "other",
            "code": "", "kind": "other"}, phase


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows = []
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _messages(rows: list[dict[str, Any]]):
    """Yield (row, message) for assistant messages, one per message id (streamed blocks share an id)."""
    seen = set()
    for r in rows:
        if r.get("type") != "assistant":
            continue
        m = r.get("message") or {}
        mid = m.get("id") or r.get("uuid")
        if mid in seen:
            continue
        seen.add(mid)
        yield r, m


def _content_blocks(rows: list[dict[str, Any]]):
    for r in rows:
        if r.get("type") == "assistant":
            for b in (r.get("message") or {}).get("content") or []:
                yield r, b


def _first_user_text(rows: list[dict[str, Any]]) -> str:
    for r in rows:
        if r.get("type") == "user" and not r.get("isMeta"):
            c = (r.get("message") or {}).get("content")
            if isinstance(c, str):
                return c
            if isinstance(c, list):
                for b in c:
                    if b.get("type") == "text":
                        return b["text"]
    return ""


def _parse_agent(meta_path: Path, personas: dict[str, dict[str, str]]) -> Agent:
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    agent_id = meta_path.name.removesuffix(".meta.json").removeprefix("agent-")
    rows_path = meta_path.with_name(f"agent-{agent_id}.jsonl")
    rows = _read_jsonl(rows_path) if rows_path.exists() else []
    persona, phase = _persona_for(meta.get("agentType", "general-purpose"), meta.get("description", ""), personas)
    a = Agent(id=agent_id, type=meta.get("agentType", "general-purpose"), description=meta.get("description", ""),
              persona=persona, phase=phase, status="done" if meta.get("finished") else "running",
              tool_use_id=meta.get("toolUseId", ""))
    times = [t for t in (_ts(r.get("timestamp")) for r in rows) if t]
    if times:
        a.start, a.end = min(times), max(times)
    a.prompt = _first_user_text(rows)
    tokens: dict[str, int] = {}
    for _, m in _messages(rows):
        _add(tokens, _usage_tokens(m.get("usage") or {}))
    a.tokens = tokens
    last_text = ""
    files: list[str] = []
    for r, b in _content_blocks(rows):
        t = _ts(r.get("timestamp")) or 0
        if b.get("type") == "tool_use":
            inp = b.get("input") or {}
            a.tools.append(Activity(t, "tool", b.get("name", ""), _tool_label(b.get("name", ""), inp)))
            if b.get("name") in ("Write", "Edit", "NotebookEdit") and inp.get("file_path") and inp["file_path"] not in files:
                files.append(inp["file_path"])
        elif b.get("type") == "text" and b.get("text", "").strip():
            last_text = b["text"]
    a.files = files
    a.result = last_text.strip()
    if "previous specialist" in a.prompt.lower():
        a.after = "previous"
    return a


def _label(skills: list[str], story: str | None, prompt: str, personas: dict[str, dict[str, str]]) -> tuple[str, str]:
    if "bmad-build" in skills:
        return "build", f"Build: {story}" if story else "Build"
    for s in skills:
        if s in PLANNING:
            return "planning", f"Plan: {PLANNING[s]}"
    for s in skills:
        if s in personas:
            p = personas[s]
            return "persona", f"Chat with {p['name']}"
    return "other", _short(prompt, 60) or "Session"


def parse_session(path: Path, personas: dict[str, dict[str, str]]) -> Session | None:
    rows = _read_jsonl(path)
    if not any(r.get("type") == "assistant" for r in rows):
        return None
    sid = path.stem
    cost_state = next((r for r in reversed(rows) if r.get("type") == "cost-state"), None)
    skills, narrative, story = [], [], None
    main_tokens: dict[str, int] = {}
    for _, m in _messages(rows):
        if not m.get("model") or m.get("model") == "<synthetic>":
            continue
        _add(main_tokens, _usage_tokens(m.get("usage") or {}))
    for r, b in _content_blocks(rows):
        t = _ts(r.get("timestamp")) or 0
        if b.get("type") == "tool_use":
            inp = b.get("input") or {}
            if b.get("name") == "Skill" and inp.get("skill"):
                skills.append(inp["skill"])
            fp = str(inp.get("file_path", ""))
            m = re.search(r"implementation-artifacts/spec-([^/]+)\.md$", fp)
            if m and b.get("name") in ("Write", "Edit") and not story:
                story = m.group(1)
        elif b.get("type") == "text" and b.get("text", "").strip():
            narrative.append(Activity(t, "text", "orchestrator", _short(b["text"], 400)))
    agents = []
    sub = path.with_suffix("") / "subagents"
    if sub.is_dir():
        agents = [_parse_agent(p, personas) for p in sorted(sub.glob("agent-*.meta.json"))]
        agents.sort(key=lambda a: a.start or 0)
        for i, a in enumerate(agents):  # resolve sequential hand-offs to the previous builder
            if a.after == "previous":
                prev = [b for b in agents[:i] if b.phase == "implement"]
                a.after = prev[-1].id if prev else None
            else:
                a.after = None
            if not story:
                m = re.search(r"spec-([a-z0-9-]+)\.md", a.prompt)
                if m:
                    story = m.group(1)
    times = [t for t in (_ts(r.get("timestamp")) for r in rows) if t] + [t for a in agents for t in (a.start, a.end) if t]
    kind, label = _label(skills, story, _first_user_text(rows), personas)
    models = (cost_state or {}).get("modelUsage") or {}
    running = cost_state is None or any(a.status == "running" for a in agents)
    return Session(id=sid, label=label, kind=kind, story=story, status="running" if running else "done",
                   start=min(times) if times else None, end=max(times) if times else None,
                   cost=float((cost_state or {}).get("totalCostUSD") or 0.0), cost_exact=cost_state is not None,
                   prompt=_first_user_text(rows), skills=skills, main_tokens=main_tokens, main_cost=0.0,
                   narrative=narrative, agents=agents, models=models,
                   lines_added=(cost_state or {}).get("totalLinesAdded", 0), lines_removed=(cost_state or {}).get("totalLinesRemoved", 0))


# ───────────────────────────── cost model ─────────────────────────────

def _solve(a: list[list[float]], b: list[float]) -> list[float] | None:
    """Gaussian elimination with partial pivoting; None if singular."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: abs(m[r][col]))
        if abs(m[piv][col]) < 1e-18:
            return None
        m[col], m[piv] = m[piv], m[col]
        for r in range(n):
            if r != col:
                f = m[r][col] / m[col][col]
                for c in range(col, n + 1):
                    m[r][c] -= f * m[col][c]
    return [m[i][n] / m[i][i] for i in range(n)]


def fit_rates(sessions: list[Session]) -> dict[str, float]:
    """USD per token for each token kind, fitted to Claude Code's own per-model costUSD (non-negative LS)."""
    rows = []
    for s in sessions:
        for usage in s.models.values():
            if usage.get("costUSD"):
                tok = _model_tokens(usage)
                rows.append(([float(tok[k]) for k in TOKEN_KINDS], float(usage["costUSD"])))
    active = [i for i in range(len(TOKEN_KINDS)) if any(r[0][i] for r in rows)]
    rates = {k: 0.0 for k in TOKEN_KINDS}
    while active and rows:
        ata = [[sum(r[0][i] * r[0][j] for r in rows) for j in active] for i in active]
        atb = [sum(r[0][i] * r[1] for r in rows) for i in active]
        # scale for conditioning
        scale = [max(1.0, ata[k][k]) ** 0.5 for k in range(len(active))]
        ata_s = [[ata[i][j] / (scale[i] * scale[j]) for j in range(len(active))] for i in range(len(active))]
        sol = _solve(ata_s, [atb[i] / scale[i] for i in range(len(active))])
        if sol is None:
            active = active[:-1]
            continue
        sol = [sol[i] / scale[i] for i in range(len(active))]
        neg = [active[i] for i, v in enumerate(sol) if v < 0]
        if neg:
            active = [i for i in active if i not in neg]
            continue
        rates = {k: 0.0 for k in TOKEN_KINDS}
        for i, v in zip(active, sol):
            rates[TOKEN_KINDS[i]] = v
        break
    return rates


def price(tokens: dict[str, int], rates: dict[str, float]) -> float:
    return sum(tokens.get(k, 0) * rates.get(k, 0.0) for k in TOKEN_KINDS)


def apply_costs(sessions: list[Session], rates: dict[str, float]) -> None:
    for s in sessions:
        est_main = price(s.main_tokens, rates)
        est_agents = [price(a.tokens, rates) for a in s.agents]
        est_total = est_main + sum(est_agents)
        if not s.cost_exact:
            s.cost = est_total
        factor = (s.cost / est_total) if est_total else 0.0
        s.main_cost = est_main * factor
        for a, e in zip(s.agents, est_agents):
            a.cost = e * factor


def load_project(project: Path, root: Path = ROOT, transcripts: Path | None = None) -> dict[str, Any]:
    tdir = transcripts or project_transcripts(project)
    personas = load_personas(root)
    sessions = [s for s in (parse_session(p, personas) for p in sorted(tdir.glob("*.jsonl"))) if s]
    sessions.sort(key=lambda s: s.start or 0)
    rates = fit_rates(sessions)
    apply_costs(sessions, rates)
    return {"project": str(project), "transcripts": str(tdir), "rates": rates, "sessions": sessions,
            "generated_at": datetime.now(timezone.utc).isoformat()}


def to_json(data: dict[str, Any]) -> dict[str, Any]:
    out = dict(data)
    out["sessions"] = [asdict(s) for s in data["sessions"]]
    total = sum(s.cost for s in data["sessions"])
    out["totals"] = {"cost": total, "sessions": len(data["sessions"]),
                     "agents": sum(len(s.agents) for s in data["sessions"]),
                     "builds": sum(1 for s in data["sessions"] if s.kind == "build")}
    return out
