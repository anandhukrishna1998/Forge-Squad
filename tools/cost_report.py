"""How much has this project cost? (spec §13)

Usage:
    uv run tools/cost_report.py --project <app-dir> [--by story|agent|kind|session] [--json] [--builds-only]

Reads the project's Claude Code transcripts (see tools/telemetry.py). Session totals are Claude Code's own
`totalCostUSD` (list prices, so on a subscription plan this is the API-equivalent value, not a bill);
per-agent figures are token-based estimates scaled to match those totals exactly.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import telemetry  # noqa: E402


def rows_by(data: dict, by: str, builds_only: bool = False) -> list[tuple[str, float, int, float]]:
    """(key, cost, count, minutes) sorted by cost."""
    acc: dict[str, list[float]] = defaultdict(lambda: [0.0, 0, 0.0])
    for s in data["sessions"]:
        if builds_only and s.kind != "build":
            continue
        dur = ((s.end or 0) - (s.start or 0)) / 60 if s.start and s.end else 0.0
        if by == "agent":
            acc["⚙️ Orchestrator (main thread)"][0] += s.main_cost
            acc["⚙️ Orchestrator (main thread)"][1] += 1
            for a in s.agents:
                k = f"{a.persona['icon']} {a.persona['name']} — {a.persona['title']}"
                acc[k][0] += a.cost
                acc[k][1] += 1
                acc[k][2] += ((a.end or 0) - (a.start or 0)) / 60 if a.start and a.end else 0.0
            continue
        key = {"story": s.story or s.label, "kind": s.kind, "session": f"{s.label} [{s.id[:8]}]"}[by]
        acc[key][0] += s.cost
        acc[key][1] += 1
        acc[key][2] += dur
    return sorted(((k, v[0], int(v[1]), v[2]) for k, v in acc.items()), key=lambda r: -r[1])


def render(data: dict, by: str, builds_only: bool) -> str:
    sessions = [s for s in data["sessions"] if not builds_only or s.kind == "build"]
    total = sum(s.cost for s in sessions)
    first = min((s.start for s in sessions if s.start), default=None)
    last = max((s.end for s in sessions if s.end), default=None)
    span = ""
    if first and last:
        span = f"{datetime.fromtimestamp(first):%Y-%m-%d %H:%M} → {datetime.fromtimestamp(last):%Y-%m-%d %H:%M}"
    lines = [f"Project: {data['project']}", f"Sessions: {len(sessions)}   {span}",
             f"Total: ${total:,.2f}  (Claude Code list-price cost; per-agent rows are scaled estimates)", "",
             f"{'By ' + by:<58} {'cost':>10} {'share':>6} {'n':>4} {'min':>7}"]
    for key, cost, n, minutes in rows_by(data, by, builds_only):
        share = (cost / total * 100) if total else 0
        lines.append(f"{key[:58]:<58} ${cost:>9,.2f} {share:>5.1f}% {n:>4} {minutes:>7.1f}")
    rates = data["rates"]
    lines += ["", "Fitted rates (USD per million tokens): " + ", ".join(f"{k} {v * 1e6:.2f}" for k, v in rates.items())]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", type=Path, default=Path.cwd())
    ap.add_argument("--transcripts", type=Path, help="override the transcripts folder")
    ap.add_argument("--by", choices=["story", "agent", "kind", "session"], default="story")
    ap.add_argument("--builds-only", action="store_true")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    data = telemetry.load_project(args.project, transcripts=args.transcripts)
    if not data["sessions"]:
        print(f"No Claude Code sessions found in {data['transcripts']}", file=sys.stderr)
        return 1
    if args.json:
        kept = [s for s in data["sessions"] if not args.builds_only or s.kind == "build"]
        print(json.dumps({"total": sum(s.cost for s in kept),
                          "rows": [dict(zip(["key", "cost", "count", "minutes"], r)) for r in rows_by(data, args.by, args.builds_only)]},
                         indent=2, ensure_ascii=False))
    else:
        print(render(data, args.by, args.builds_only))
    return 0


if __name__ == "__main__":
    sys.exit(main())
