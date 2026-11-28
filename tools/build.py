"""Generate the installable module from agents.yaml (plan T2.4, spec §6, §8).

Usage:
    uv run tools/build.py               # write src/skills/*, module files, marketplace.json, workers/
    uv run tools/build.py --check       # fail if any generated file is out of date (no writes)
    uv run tools/build.py --no-preload  # omit the worker `skills:` frontmatter field (R2)

Run tools/sanitize.py first: it produces src/skills/<agent>/references/.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path
from typing import Any

import jinja2

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_agents  # noqa: E402

TEAMS = {"product", "build", "ai", "quality", "security"}
KINDS = {"product", "builder", "tester", "security"}
REQUIRED = ["code", "name", "title", "icon", "team", "kind", "phase", "description", "overview", "trigger",
            "example", "role", "identity", "communication_style", "principles", "help", "menu"]
SKILLS_DIRS = "`.claude/skills`, `.agent/skills` or `.agents/skills`"


class BuildError(Exception):
    pass


# ───────────────────────────── TOML rendering ─────────────────────────────

def toml_str(value: str) -> str:
    if "\n" in value:
        body = value.strip("\n").replace("\\", "\\\\").replace('"""', '""\\"')
        return f'"""\n{body}\n"""'
    return json.dumps(value, ensure_ascii=False)


def toml_list(values: list[str]) -> str:
    if not values:
        return "[]"
    return "[\n" + "".join(f"  {toml_str(v)},\n" for v in values) + "]"


def env(root: Path) -> jinja2.Environment:
    e = jinja2.Environment(loader=jinja2.FileSystemLoader(root / "templates"), keep_trailing_newline=True,
                           undefined=jinja2.StrictUndefined, autoescape=False)
    e.filters["toml"] = toml_str
    e.filters["toml_list"] = toml_list
    return e


# ───────────────────────────── generated menu items ─────────────────────────────

def dw_item(agent: dict[str, Any]) -> dict[str, str]:
    w, code = agent["worker"], agent["code"]
    if agent["kind"] == "security":
        ask, what = "Ask for the diff file or spec path if it is not already known.", "that path"
        desc = f"Hand a diff or spec to {agent['name']}'s worker for review (fresh context)"
        task = w["dw_task"]
    else:
        ask, what = "Ask for the active spec path if it is not already known.", "the spec path"
        desc = f"Hand the active spec to {agent['name']}'s worker (fresh context)"
        if agent["kind"] == "tester":
            task = w.get("dw_task") or ("ask it to run its tests for the story and write the test report described in its playbook, "
                                         "then report the result, files changed, how it verified them, and incomplete or risky items")
        else:
            task = "ask it to implement its tasks and report files changed, how it verified them, and incomplete or risky items"
    prompt = (
        f"{ask}\n"
        f"FULL MODE — if a subagent named exactly `{w['name']}` is available (Claude Code: `.claude/agents/{w['name']}.md`), "
        f"launch it with no prior conversation context and {what}; {task}.\n"
        f"INLINE MODE — otherwise, launch a generic subagent with no prior context if the host has one (else continue in this session), "
        f"and prepend to its prompt: \"First read `{{project-root}}/{{skills_dir}}/{code}/references/expertise.md` completely and follow it as your playbook\", "
        f"where {{skills_dir}} is whichever of {SKILLS_DIRS} contains `{code}/`. Then give it the same task and report format."
    )
    return {"code": "DW", "description": desc, "prompt": prompt}


def tr_item(agent: dict[str, Any]) -> dict[str, str]:
    types = agent["test_types"]
    if types == ["done"]:
        return {"code": "TR", "description": "Run the release gate for a story and write the gate report",
                "prompt": "Ask for the story's spec if it is not known. Follow the Release Gate Contract in your playbook: read the spec, "
                          "the diff and every report in `{implementation_artifacts}/test-reports/<story-id>-*.md`, write "
                          "`{implementation_artifacts}/test-reports/<story-id>-gate.md`, and end with the verdict block."}
    t = ", ".join(types)
    return {"code": "TR", "description": f"Test a story and write the test report ({t})",
            "prompt": f"Ask for the story's spec if it is not known. Test it for {t} following your playbook, then write "
                      f"`{{implementation_artifacts}}/test-reports/<story-id>-<type>.md` for each type, exactly as the Test Report "
                      f"Contract in your playbook describes."}


def full_menu(agent: dict[str, Any]) -> list[dict[str, str]]:
    menu = [dict(m) for m in agent["menu"]]
    codes = {m["code"] for m in menu}
    if agent["kind"] == "tester" and "TR" not in codes:
        menu.append(tr_item(agent))
    if agent.get("worker") and "DW" not in codes:
        menu.append(dw_item(agent))
    return menu


# ───────────────────────────── validation ─────────────────────────────

def validate(config: dict[str, Any], root: Path) -> list[str]:
    errs: list[str] = []
    seen_codes, seen_help, seen_workers = set(), set(), set()
    for a in config["agents"]:
        code = a.get("code", "?")
        for f in REQUIRED:
            if f not in a or a[f] in (None, "", []):
                errs.append(f"{code}: missing required field `{f}`")
        if not re.fullmatch(r"fsq-agent-[a-z0-9-]+", code):
            errs.append(f"{code}: code must match fsq-agent-<name>")
        if code in seen_codes:
            errs.append(f"{code}: duplicate agent code")
        seen_codes.add(code)
        if a.get("team") not in TEAMS:
            errs.append(f"{code}: team {a.get('team')!r} not in {sorted(TEAMS)}")
        if a.get("kind") not in KINDS:
            errs.append(f"{code}: kind {a.get('kind')!r} not in {sorted(KINDS)}")
        h = (a.get("help") or {}).get("code")
        if h in seen_help:
            errs.append(f"{code}: duplicate help menu-code {h}")
        seen_help.add(h)
        if a.get("kind") == "tester" and not a.get("test_types"):
            errs.append(f"{code}: testers need test_types")
        w = a.get("worker")
        if w:
            if w.get("name") != "fsq-" + code.removeprefix("fsq-agent-"):
                errs.append(f"{code}: worker must be named fsq-{code.removeprefix('fsq-agent-')} "
                            "(inline mode derives the playbook folder from it, spec §7.2)")
            if w.get("name") in seen_workers:
                errs.append(f"{code}: duplicate worker name {w.get('name')}")
            seen_workers.add(w.get("name"))
            if not w.get("description"):
                errs.append(f"{code}: worker needs a description")
            if "security-review" in (w.get("skills") or []):
                errs.append(f"{code}: worker must not preload security-review (it runs git diff origin/HEAD on load; spec §5)")
            if len(w.get("skills") or []) > 5:
                errs.append(f"{code}: worker preloads more than 5 skills (NFR-2)")
            if a.get("kind") == "security" and not w.get("dw_task"):
                errs.append(f"{code}: security workers need worker.dw_task")
        menu = full_menu(a) if not errs or "menu" in a else []
        mcodes = [m.get("code") for m in menu]
        for m in menu:
            mc = m.get("code", "")
            if not re.fullmatch(r"[A-Z]{2}", mc):
                errs.append(f"{code}: menu code {mc!r} must be two capital letters")
            if bool(m.get("skill")) == bool(m.get("prompt")):
                errs.append(f"{code}: menu {mc} needs exactly one of skill / prompt")
            if not m.get("description"):
                errs.append(f"{code}: menu {mc} needs a description")
        dupes = {c for c in mcodes if mcodes.count(c) > 1}
        if dupes:
            errs.append(f"{code}: duplicate menu codes {sorted(dupes)}")
        if w and "DW" not in mcodes:
            errs.append(f"{code}: has a worker but no DW item")
        if a.get("kind") == "tester" and "TR" not in mcodes:
            errs.append(f"{code}: tester without a TR item")
        if not 6 <= len(menu) <= 12:
            errs.append(f"{code}: {len(menu)} menu items (need 6–12)")
        if not (root / "src/skills" / code / "references/expertise.md").exists():
            errs.append(f"{code}: references/expertise.md missing (run tools/sanitize.py first)")
    return errs


# ───────────────────────────── rendering ─────────────────────────────

def skill_description(a: dict[str, Any]) -> str:
    # Name first: with hundreds of installed skills the host may shorten descriptions, and the persona
    # name must survive (T2.7 finding: "hey Flash" / "hey Ally" missed with the name at the end).
    return (f"{a['name']}, the {a['title']} (Forge Squad persona). Use when the user says \"hey {a['name']}\", "
            f"asks to talk to {a['name']}, or requests {a['trigger']} agent")


def render_skill_md(e: jinja2.Environment, a: dict[str, Any], expertise: bool = True) -> str:
    return e.get_template("SKILL.md.j2").render(
        code=a["code"], description=skill_description(a), name=a["name"], title=a["title"],
        overview=a["overview"], example=a["example"], dismiss="the persona", expertise=expertise)


def render_customize(e: jinja2.Environment, a: dict[str, Any]) -> str:
    return e.get_template("customize.toml.j2").render(
        code=a["code"], name=a["name"], title=a["title"], icon=a["icon"],
        persistent_facts=a.get("persistent_facts") or [], role=a["role"], identity=a["identity"],
        communication_style=a["communication_style"], principles=a["principles"], menu=full_menu(a))


def render_worker(e: jinja2.Environment, a: dict[str, Any], defaults: dict[str, Any], root: Path, preload: bool) -> str:
    w = dict(a["worker"])
    w.setdefault("tools", defaults["reviewer_tools"] if w.get("review") else defaults["builder_tools"])
    w.setdefault("model", defaults["worker_model"])
    ref_dir = root / "src/skills" / a["code"] / "references"
    expertise = (ref_dir / "expertise.md").read_text(encoding="utf-8").rstrip()
    refs = sorted(p.name for p in ref_dir.glob("*.md") if p.name != "expertise.md")
    return e.get_template("worker.md.j2").render(worker=w, expertise=expertise, preload=preload,
                                                 references=refs, code=a["code"])


def csv_field(v: str) -> str:
    return '"' + v.replace('"', '""') + '"' if v else ""


def render_module_yaml(config: dict[str, Any]) -> str:
    m = config["module"]
    out = [
        "# Forge Squad module definition (spec §8.2), generated by tools/build.py from agents.yaml.",
        "# Lives in src/skills/ because the BMAD v6.12.4 custom-source resolver looks for module.yaml at the",
        "# common parent of the marketplace skills (spec §2 item 2a).",
        f"code: {m['code']}",
        f"name: {json.dumps(m['name'], ensure_ascii=False)}",
        f"header: {json.dumps(m['header'], ensure_ascii=False)}",
        f"subheader: {json.dumps(m['subheader'], ensure_ascii=False)}",
        f"description: {json.dumps(m['description'], ensure_ascii=False)}",
        f"default_selected: {'true' if m['default_selected'] else 'false'}",
        "",
        "agents:",
    ]
    for a in config["agents"]:
        out += [f"  - code: {a['code']}", f"    name: {a['name']}", f"    title: {a['title']}",
                f"    icon: {json.dumps(a['icon'], ensure_ascii=False)}", f"    team: {a['team']}",
                f"    description: {json.dumps(a['description'], ensure_ascii=False)}"]
    return "\n".join(out) + "\n"


def render_help_csv(config: dict[str, Any]) -> str:
    m = config["module"]
    rows = ["module,skill,display-name,menu-code,description,action,args,phase,preceded-by,followed-by,required,output-location,outputs",
            f"{m['name']},_meta,,,,,,,,,false,{m['homepage']},"]
    for a in config["agents"]:
        h = a["help"]
        rows.append(",".join([m["name"], a["code"], f"{a['title']} ({a['name']})", h["code"], csv_field(h["description"]),
                              "", "", h["phase"], h.get("preceded_by", ""), h.get("followed_by", ""), "false", "", ""]))
    return "\n".join(rows) + "\n"


def render_marketplace(config: dict[str, Any]) -> str:
    m = config["module"]
    data = {
        "name": "forge-squad",
        "owner": {"name": m["owner"]},
        "license": "MIT",
        "homepage": m["homepage"],
        "repository": m["homepage"],
        "keywords": ["bmad-method-compatible", "agents", "testing", "security", "ai", "mcp"],
        "plugins": [{
            "name": "forge-squad",
            "source": "./",
            "description": m["marketplace_description"],
            "version": m["version"],
            "skills": [f"./src/skills/{a['code']}" for a in config["agents"]],
        }],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"


def render_overrides(config: dict[str, Any], e: jinja2.Environment, root: Path) -> dict[Path, str]:
    """project-overrides/_bmad/custom/*.toml (spec §7, §4.5)."""
    o = config["overrides"]
    by_code = {a["code"]: a for a in config["agents"]}

    def worker(code: str) -> dict[str, str]:
        a = by_code[code]
        if not a.get("worker"):
            raise BuildError(f"overrides reference {code}, which has no worker")
        return {"name": a["worker"]["name"], "code": code}

    out_dir = root / "project-overrides/_bmad/custom"
    files: dict[Path, str] = {}
    files[out_dir / "bmad-create-epics-and-stories.toml"] = e.get_template(
        "overrides/bmad-create-epics-and-stories.toml.j2").render(facts=o["epics_facts"])
    layers = [{**l, "worker": worker(l["agent"]), "when": l.get("when")} for l in o["review_layers"]]
    files[out_dir / "bmad-build.toml"] = e.get_template("overrides/bmad-build.toml.j2").render(
        facts=o["build_facts"], domains=[(d, worker(c)) for d, c in o["domains"].items()],
        layers=layers, testers=[(t, worker(c)) for t, c in o["testers"].items()], gate=worker(o["gate"]))
    squad = "\n".join(f"| {a['icon']} {a['name']} | {a['title']} | `{a['code']}` | "
                       f"{('`' + a['worker']['name'] + '`') if a.get('worker') else 'persona only'} |" for a in config["agents"])
    squad_prompt = ("Show this table, then explain in two sentences how bmad-build uses the squad (routing by `domain`, "
                    "review layers, testers and Rex's release gate):\n\n| Agent | Role | Persona skill | Worker |\n|---|---|---|---|\n" + squad)
    domain_map = ", ".join(f"{d} → `{worker(c)['name']}`" for d, c in o["domains"].items())
    delegate_prompt = (f"Ask for the active spec if it is not known and read its frontmatter `domain`. Map it: {domain_map}. "
                       "Hand the spec to that specialist exactly as the `implementation_handoff` in `_bmad/custom/bmad-build.toml` "
                       "describes (full mode with the named worker, inline mode with its playbook), then review its report against the spec.")
    files[out_dir / "bmad-agent-dev.toml"] = e.get_template("overrides/agent-dev.toml.j2").render(
        facts=o["dev_facts"], squad_prompt=squad_prompt, delegate_prompt=delegate_prompt)
    files[out_dir / "bmad-agent-architect.toml"] = e.get_template("overrides/agent-architect.toml.j2").render(facts=o["architect_facts"])
    files[out_dir / "bmad-agent-pm.toml"] = e.get_template("overrides/agent-pm.toml.j2").render(facts=o["pm_facts"])
    files[out_dir / "bmad-agent-ux-designer.toml"] = e.get_template("overrides/agent-ux-designer.toml.j2").render(
        facts=o["ux_facts"], menu=o["ux_menu"])
    for path, text in files.items():
        try:
            tomllib.loads(text)
        except tomllib.TOMLDecodeError as exc:
            raise BuildError(f"{path.name}: generated TOML does not parse: {exc}") from exc
    return files


def render_all(root: Path = ROOT, preload: bool = True) -> dict[Path, str]:
    config = load_agents(root)
    errs = validate(config, root)
    if errs:
        raise BuildError("agents.yaml validation failed:\n  " + "\n  ".join(errs))
    e = env(root)
    out: dict[Path, str] = {}
    budget = config["defaults"]["activation_budget_kb"] * 1024
    for a in config["agents"]:
        d = root / "src/skills" / a["code"]
        skill = render_skill_md(e, a)
        name = re.search(r"^name: (.+)$", skill, re.M).group(1)
        if name != a["code"]:
            raise BuildError(f"{a['code']}: SKILL.md name {name!r} does not match its folder (installer would skip it)")
        act = len(skill.encode()) + len((d / "references/expertise.md").read_bytes())
        if act > budget:
            raise BuildError(f"{a['code']}: activation is {act} bytes (SKILL.md + expertise.md), over {budget} (NFR-2)")
        out[d / "SKILL.md"] = skill
        out[d / "customize.toml"] = render_customize(e, a)
        if a.get("worker"):
            out[root / "workers" / f"{a['worker']['name']}.md"] = render_worker(e, a, config["defaults"], root, preload)
    out[root / "src/skills/module.yaml"] = render_module_yaml(config)
    out[root / "src/skills/module-help.csv"] = render_help_csv(config)
    out[root / ".claude-plugin/marketplace.json"] = render_marketplace(config)
    out.update(render_overrides(config, e, root))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if generated files are out of date")
    ap.add_argument("--no-preload", action="store_true", help="omit worker skills: frontmatter (R2)")
    args = ap.parse_args(argv)
    try:
        files = render_all(preload=not args.no_preload)
    except BuildError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    stale = [p for p, t in files.items() if not p.exists() or p.read_text(encoding="utf-8") != t]
    if args.check:
        for p in stale:
            print(f"STALE {p.relative_to(ROOT)}", file=sys.stderr)
        return 1 if stale else 0
    for p, t in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
    workers = ROOT / "workers"
    expected = {p for p in files if p.parent == workers}
    for p in workers.glob("fsq-*.md"):
        if p not in expected:
            p.unlink()
    print(f"build: {len(files)} files ({len(stale)} changed)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
