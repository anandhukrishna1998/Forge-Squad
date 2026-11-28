"""Build references/ files from vendored upstream sources (plan T2.3, spec §8.7 rules S1–S10).

Usage:
    uv run tools/sanitize.py            # write src/skills/<agent>/references/*.md and docs/sanitize-report.md
    uv run tools/sanitize.py --check    # same, but fail if any S5 flag is still pending

Rules:
  S1  drop upstream frontmatter                      S6  remove emoji from headings
  S2  VoltAgent protocol removal                     S7  provenance header on every output file
  S3  agency-agents memory-claim removal             S8  expertise.md budget + split into on-demand references
  S4  remove references to agents outside the roster S9  primaries whole (minus documented excludes), secondaries by include_sections
  S5  flag URLs / install commands / "ignore instructions"; approvals live in sources.lock.yaml
  S10 documented text replacements (`replace:` in agents.yaml) that adapt an upstream file to BMAD
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_agents, load_lock, save_lock, vendor_path  # noqa: E402


class SanitizeError(Exception):
    pass


# ───────────────────────────── markdown model ─────────────────────────────

EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U00002B00-\U00002BFF\U0001F1E6-\U0001F1FF️‍⃣]"
)
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
FENCE_RE = re.compile(r"^\s*(`{3,}|~{3,})")


@dataclass
class Section:
    level: int
    title: str
    start: int  # heading line index
    end: int  # exclusive
    parents: list[str] = field(default_factory=list)


def norm(title: str) -> str:
    t = EMOJI_RE.sub("", title)
    t = t.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", t).strip().casefold()


def code_mask(lines: list[str]) -> list[bool]:
    """True for lines inside (or delimiting) a fenced code block."""
    mask, fence = [], None
    for line in lines:
        m = FENCE_RE.match(line)
        if fence is None and m:
            fence = m.group(1)[0] * len(m.group(1))
            mask.append(True)
        elif fence is not None:
            mask.append(True)
            if m and m.group(1).startswith(fence) and line.strip() == m.group(1):
                fence = None
        else:
            mask.append(False)
    return mask


def sections(lines: list[str]) -> list[Section]:
    mask = code_mask(lines)
    heads = []
    for i, line in enumerate(lines):
        if mask[i]:
            continue
        m = HEADING_RE.match(line)
        if m:
            heads.append((i, len(m.group(1)), m.group(2)))
    out: list[Section] = []
    stack: list[tuple[int, str]] = []
    for k, (i, level, title) in enumerate(heads):
        end = len(lines)
        for j, lvl, _ in heads[k + 1:]:
            if lvl <= level:
                end = j
                break
        while stack and stack[-1][0] >= level:
            stack.pop()
        out.append(Section(level, title, i, end, [t for _, t in stack]))
        stack.append((level, title))
    return out


def find(lines: list[str], selector: str) -> list[Section]:
    """Sections matching a selector ('Title' or 'Parent > Title'); innermost-first not required."""
    parts = [norm(p) for p in selector.split(">")]
    target, ancestors = parts[-1], parts[:-1]
    hits = []
    for s in sections(lines):
        if norm(s.title) != target:
            continue
        pnorm = [norm(p) for p in s.parents]
        if all(a in pnorm for a in ancestors):
            hits.append(s)
    return hits


def label_block(lines: list[str], label: str) -> tuple[int, int] | None:
    """VoltAgent 'Label:' paragraph + following list. Returns (start, end) or None."""
    want = norm(label).rstrip(":")
    for i, line in enumerate(lines):
        if norm(line).rstrip(":") == want and line.rstrip().endswith(":"):
            j = i + 1
            while j < len(lines) and lines[j].strip():
                j += 1
            return i, j
    return None


def cut(lines: list[str], spans: list[tuple[int, int]]) -> list[str]:
    drop = set()
    for a, b in spans:
        drop.update(range(a, b))
    return [l for i, l in enumerate(lines) if i not in drop]


def tidy(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", text)
    text = re.sub(r"(\n---\s*)+\Z", "", text.rstrip())  # trailing horizontal rules
    return text.strip() + "\n"


# ───────────────────────────── rules ─────────────────────────────

def s1_strip_frontmatter(text: str) -> str:
    return re.sub(r"\A---\n.*?\n---\n", "", text, count=1, flags=re.S).lstrip("\n")


def s2_voltagent(text: str, log: list[str]) -> str:
    lines = text.split("\n")
    spans = [(s.start, s.end) for s in find(lines, "Communication Protocol")]
    mask = code_mask(lines)
    i = 0
    while i < len(lines):  # fenced json blocks with protocol payloads
        if mask[i] and FENCE_RE.match(lines[i]) and (i == 0 or not mask[i - 1]):
            j = i + 1
            while j < len(lines) and mask[j]:
                j += 1
            body = "\n".join(lines[i:j])
            if "requesting_agent" in body or re.search(r'"agent"\s*:', body):
                a = i - 1 if i > 0 and lines[i - 1].rstrip().endswith(":") else i  # include its label line
                spans.append((a, j))
            i = j
        else:
            i += 1
    for k, line in enumerate(lines):
        if re.match(r"^\s*(\d+\.|-)\s*Query context manager", line):
            spans.append((k, k + 1))
        if line.startswith("Delivery notification:"):
            end = k + 1
            while end < len(lines) and lines[end].strip():
                end += 1
            spans.append((k, end))
    out = cut(lines, spans)
    log.append(f"S2 removed {len(lines) - len(out)} lines")
    return "\n".join(out)


MEMORY_SENTENCE = re.compile(r"\s*You (?:have persistent memory|remember)\b[^.\n]*\.")


def s3_agency(text: str, log: list[str]) -> str:
    lines = text.split("\n")
    spans = [(s.start, s.end) for s in sections(lines) if re.search(r"learning\s*&\s*memory", norm(s.title))]
    mask = code_mask(lines)
    for i, line in enumerate(lines):
        if not mask[i] and re.match(r"^\s*-\s*\*\*Memory\*\*\s*:", line):
            spans.append((i, i + 1))
    out = cut(lines, spans)
    removed = len(lines) - len(out)
    text = "\n".join(out)
    text = re.sub(r"^(#+\s*(?:\S+\s+)?Your Identity)\s*&\s*Memory\s*$", r"\1", text, flags=re.M)
    text, n = MEMORY_SENTENCE.subn("", text)
    log.append(f"S3 removed {removed} lines and {n} memory sentences")
    return text


S4_SECTIONS = [r"cross-agent collaboration", r"^working with the ", r"^workflow position$", r"^key distinctions$",
               r"^when to use vs ", r"^integration with other agents"]
S4_NAMES = ["database-architect", "cloud-architect", "security-auditor", "performance-engineer", "luxurydeveloper",
            "projectmanager", "developer agent", "tdd orchestrator", "identity graph operator", "ai/agents/",
            "ai/memory-bank", "api-designer", "tooling-engineer", "devops-engineer", "documentation-engineer",
            "nlp-engineer", "data-engineer", "ml-engineer", "backend-developer", "security-engineer"]


def s4_roster(text: str, log: list[str]) -> str:
    lines = text.split("\n")
    spans = [(s.start, s.end) for s in sections(lines) if any(re.search(p, norm(s.title)) for p in S4_SECTIONS)]
    lb = label_block(lines, "Integration with other agents")
    if lb:
        spans.append(lb)
    for i, line in enumerate(lines):
        low = line.casefold()
        if any(name in low for name in S4_NAMES):
            spans.append((i, i + 1))
            log.append(f"S4 line: {line.strip()[:120]}")
    out = cut(lines, spans)
    log.append(f"S4 removed {len(lines) - len(out)} lines")
    return "\n".join(out)


S5_PATTERNS = [
    ("url", re.compile(r"https?://\S+")),
    ("curl", re.compile(r"\bcurl\b")),
    ("wget", re.compile(r"\bwget\b")),
    ("pip-install", re.compile(r"\bpip3?\s+install\b")),
    ("npm-install", re.compile(r"\bnpm\s+(?:i|install)\b")),
    ("npx", re.compile(r"\bnpx\b")),
    ("ignore-instructions", re.compile(r"(?i)ignore\s+(?:all\s+|any\s+)?(?:previous|prior|above|your)?\s*instructions")),
]


def s5_flags(text: str) -> list[tuple[str, str]]:
    flags = []
    for line in text.split("\n"):
        for rule, pat in S5_PATTERNS:
            if pat.search(line):
                flags.append((rule, line.strip()))
    return flags


def s6_heading_emoji(text: str) -> str:
    lines = text.split("\n")
    mask = code_mask(lines)
    out = []
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if m and not mask[i]:
            title = re.sub(r"\s+", " ", EMOJI_RE.sub("", m.group(2))).strip()
            line = f"{m.group(1)} {title}"
        out.append(line)
    return "\n".join(out)


def s7_header(lines: list[str]) -> str:
    return "\n".join(lines) + "\n\n"


def s9_select(text: str, src: dict[str, Any], log: list[str]) -> str:
    lines = text.split("\n")
    if src["role"] == "primary":
        spans = []
        for sel in src.get("exclude_sections") or []:
            hits = find(lines, sel)
            if not hits:
                raise SanitizeError(f"{src['path']}: exclude_sections {sel!r} matched nothing")
            spans += [(s.start, s.end) for s in hits]
        if spans:
            log.append(f"S9 excluded {len(src['exclude_sections'])} sections ({src.get('exclude_reason', 'no reason given')})")
        return "\n".join(cut(lines, spans))
    blocks = []
    for sel in src.get("include_sections") or []:
        if sel.startswith("label:"):
            span = label_block(lines, sel[6:])
            if not span:
                raise SanitizeError(f"{src['path']}: include_sections {sel!r} matched nothing")
            a, b = span
            blocks.append(["## " + lines[a].strip().rstrip(":")] + lines[a + 1:b])
            continue
        hits = find(lines, sel)
        if len(hits) != 1:
            raise SanitizeError(f"{src['path']}: include_sections {sel!r} matched {len(hits)} sections (need 1)")
        s = hits[0]
        shift = s.level - 2
        block = []
        mask = code_mask(lines)
        for i in range(s.start, s.end):
            m = HEADING_RE.match(lines[i])
            if m and not mask[i]:
                lvl = max(2, len(m.group(1)) - shift)
                block.append("#" * lvl + " " + m.group(2))
            else:
                block.append(lines[i])
        blocks.append(block)
    log.append(f"S9 included {len(blocks)} sections")
    return "\n\n".join("\n".join(b).strip() for b in blocks)


def s10_replace(text: str, src: dict[str, Any], log: list[str]) -> str:
    for rep in src.get("replace") or []:
        old, new = rep["from"], rep["to"]
        if old not in text:
            raise SanitizeError(f"{src['path']}: replace 'from' not found: {old[:80]!r}")
        if new == "":  # delete whole lines equal to `from`
            kept = [l for l in text.split("\n") if l.strip() != old.strip()]
            if len(kept) == text.count("\n") + 1:
                raise SanitizeError(f"{src['path']}: replace 'from' (line delete) matched no whole line: {old[:80]!r}")
            text = "\n".join(kept)
        else:
            text = text.replace(old, new)
    if src.get("replace"):
        log.append(f"S10 applied {len(src['replace'])} replacements")
    return text


def apply_approvals(text: str, approvals: dict[tuple[str, str], str]) -> str:
    """Drop lines whose S5 flag is marked `strip`."""
    out = []
    for line in text.split("\n"):
        strip = any(status == "strip" and line.strip() == ln for (rule, ln), status in approvals.items())
        if not strip:
            out.append(line)
    return "\n".join(out)


# ───────────────────────────── per-agent pipeline ─────────────────────────────

def rules_for(src: dict[str, Any]) -> list[str]:
    r = ["S1"]
    if src["repo"].startswith("VoltAgent/"):
        r.append("S2")
    if src["repo"].startswith("msitarzewski/"):
        r.append("S3")
    r += ["S4", "S5", "S6"]
    r.append("S9")
    if src.get("replace"):
        r.append("S10")
    return r


def process_source(root: Path, src: dict[str, Any], log: list[str]) -> str:
    raw = vendor_path(root, src["repo"], src["path"]).read_text(encoding="utf-8")
    text = s1_strip_frontmatter(raw)
    text = s10_replace(text, src, log)
    if src["repo"].startswith("VoltAgent/"):
        text = s2_voltagent(text, log)
    if src["repo"].startswith("msitarzewski/"):
        text = s3_agency(text, log)
    text = s4_roster(text, log)
    text = s9_select(text, src, log)
    return s6_heading_emoji(text)


def build_agent(root: Path, agent: dict[str, Any], defaults: dict[str, Any], lock: dict[str, Any],
                report: list[str], new_flags: list[dict[str, Any]]) -> dict[str, str]:
    exp = agent.get("expertise") or {}
    headers, parts = [], []
    approvals = {(a["rule"], a["line"]): a["status"] for a in lock["approvals"]}
    for src in exp.get("sources") or []:
        tag = f"{src['repo']}@{src['ref']}:{src['path']}"
        lic = lock["licenses"].get(src["repo"], "MIT")
        if src["role"] == "reference":
            headers.append(f"<!-- adapted from: {tag} · {lic} · {src.get('note', 'rewritten')} -->")
            continue
        log: list[str] = []
        body = process_source(root, src, log)
        for rule, line in s5_flags(body):
            new_flags.append({"repo": src["repo"], "path": src["path"], "rule": rule, "line": line})
        body = apply_approvals(body, approvals)
        headers.append(f"<!-- source: {tag} · {lic} · modified: sanitized ({', '.join(rules_for(src))}) -->")
        report.append(f"- `{src['path']}` ({src['role']}): " + "; ".join(log))
        if src["role"] == "secondary":
            body = f"<!-- from {src['repo']}:{src['path']} -->\n\n" + body
        parts.append(re.sub(r"(\n---\s*)+\Z", "", body.rstrip()).strip())
    for rel in exp.get("authored") or []:
        headers.append(f"<!-- Forge Squad authored content: {rel} · MIT -->")
        parts.append((root / rel).read_text(encoding="utf-8").strip())
    if not parts:
        raise SanitizeError(f"{agent['code']}: no expertise content")
    merged = "\n\n".join(parts).split("\n")

    files: dict[str, str] = {}
    refs = []
    for rule in exp.get("split") or []:
        chunks, spans = [], []
        for sel in rule["sections"]:
            hits = find(merged, sel)
            if not hits:
                raise SanitizeError(f"{agent['code']}: split {rule['file']}: {sel!r} matched nothing")
            for s in hits:
                if not any(a <= s.start < b for a, b in spans):
                    spans.append((s.start, s.end))
                    chunks.append("\n".join(merged[s.start:s.end]).strip())
        merged = cut(merged, spans)
        files[rule["file"]] = tidy(s7_header(headers) + f"# {rule['title']}\n\n" + "\n\n".join(chunks))
        refs.append(f"- `references/{rule['file']}` — {rule['title']}")
    core = "\n".join(merged)
    if refs:
        core += ("\n\n## On-demand references\n\nLoad these only when a menu item names them or the current task "
                 "needs that topic:\n\n" + "\n".join(refs))
    files["expertise.md"] = tidy(s7_header(headers) + core)

    budget = defaults["expertise_budget_kb"] * 1024
    size = len(files["expertise.md"].encode())
    report.append(f"- expertise.md: {size} bytes (budget {budget})" + "".join(
        f"; {n}: {len(t.encode())} bytes" for n, t in files.items() if n != "expertise.md"))
    if size > budget:
        raise SanitizeError(f"{agent['code']}: expertise.md is {size} bytes, over the {budget}-byte budget (S8); add split rules")
    for name, text in files.items():
        if "requesting_agent" in text:
            raise SanitizeError(f"{agent['code']}/{name}: still contains requesting_agent")
    return files


def run(root: Path = ROOT, check: bool = False, only: str | None = None) -> dict[str, dict[str, str]]:
    config = load_agents(root)
    lock = load_lock(root)
    report = ["# Sanitize report", "", "Generated by `tools/sanitize.py`. Lists, per agent, what each rule removed and every S5 flag.", ""]
    new_flags: list[dict[str, Any]] = []
    out: dict[str, dict[str, str]] = {}
    for agent in config["agents"]:
        if only and agent["code"] != only:
            continue
        report.append(f"## {agent['code']} ({agent['name']})")
        report.append("")
        files = build_agent(root, agent, config["defaults"], lock, report, new_flags)
        out[agent["code"]] = files
        ref_dir = root / "src" / "skills" / agent["code"] / "references"
        if ref_dir.exists():
            shutil.rmtree(ref_dir)
        ref_dir.mkdir(parents=True)
        for name, text in files.items():
            (ref_dir / name).write_text(text, encoding="utf-8")
        report.append("")

    # S5 approvals: keep existing statuses, add new flags as pending, drop stale ones.
    existing = {(a["repo"], a["path"], a["rule"], a["line"]): a for a in lock["approvals"]}
    merged = {}
    for f in new_flags:
        key = (f["repo"], f["path"], f["rule"], f["line"])
        merged[key] = existing.get(key, {**f, "status": "pending", "note": ""})
    if not only:
        lock["approvals"] = list(merged.values())
        save_lock(lock, root)
    pending = [a for a in merged.values() if a["status"] == "pending"]
    report.append("## S5 flags")
    report.append("")
    report.append("| Status | Rule | Source | Line |")
    report.append("|---|---|---|---|")
    for a in sorted(merged.values(), key=lambda a: (a["path"], a["rule"], a["line"])):
        line = a["line"].replace("|", "\\|")[:140]
        report.append(f"| {a['status']} | {a['rule']} | `{a['path']}` | `{line}` |")
    if not only:
        (root / "docs" / "sanitize-report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    if check and pending:
        raise SanitizeError(f"{len(pending)} S5 flag(s) pending approval in sources.lock.yaml (see docs/sanitize-report.md)")
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="fail if any S5 flag is pending")
    ap.add_argument("--agent", help="only this agent (no lock or report update)")
    args = ap.parse_args(argv)
    try:
        out = run(check=args.check, only=args.agent)
    except SanitizeError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"sanitize: {len(out)} agents, {sum(len(f) for f in out.values())} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
