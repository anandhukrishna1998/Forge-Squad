"""Export a project's agent activity and cost for the Forge Squad viewer (spec §13).

Usage:
    uv run tools/trace_export.py --project <app-dir> [--out viewer/data/run.json] [--watch]

--watch re-exports every few seconds while builds run; the viewer page polls the file, so it updates live.
The export contains prompts, file paths and agent results from your transcripts: keep it local.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import telemetry  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def export(project: Path, out: Path, transcripts: Path | None = None, kinds: set[str] | None = None, label: str = "") -> dict:
    data = telemetry.load_project(project, transcripts=transcripts)
    if kinds:
        data["sessions"] = [s for s in data["sessions"] if s.kind in kinds]
    payload = telemetry.to_json(data)
    payload["personas"] = {p["code"]: p for p in telemetry.load_personas().values()}
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    tmp.replace(out)
    _update_index(out, project, label)
    return payload


def _update_index(out: Path, project: Path, label: str = "") -> None:
    """viewer/data/index.json lists the exports the viewer can open."""
    index_path = out.parent / "index.json"
    try:
        entries = json.loads(index_path.read_text(encoding="utf-8")).get("files", [])
    except (OSError, json.JSONDecodeError):
        entries = []
    rel = f"{out.parent.name}/{out.name}" if out.parent.name == "data" else str(out)
    entries = [e for e in entries if e.get("file") != rel]
    entries.insert(0, {"file": rel, "label": label or project.resolve().name})
    index_path.write_text(json.dumps({"files": entries}, indent=2), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--project", type=Path, default=Path.cwd())
    ap.add_argument("--transcripts", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "viewer" / "data" / "run.json")
    ap.add_argument("--kinds", default="", help="comma list of session kinds to keep: build,planning,persona,other")
    ap.add_argument("--label", default="", help="name shown in the viewer's project picker")
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--interval", type=float, default=3.0)
    args = ap.parse_args(argv)
    kinds = {k for k in args.kinds.split(",") if k} or None
    while True:
        p = export(args.project, args.out, args.transcripts, kinds, args.label)
        t = p["totals"]
        print(f"exported {t['sessions']} sessions, {t['agents']} agents, ${t['cost']:.2f} → {args.out}", flush=True)
        if not args.watch:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())
