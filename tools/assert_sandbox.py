"""Assert a sandbox install contains Forge Squad (plan T2.8): manifest entry + every fsq-agent-* skill folder."""
from __future__ import annotations

import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_agents  # noqa: E402


def main(argv: list[str]) -> int:
    app = Path(argv[1]) if len(argv) > 1 else ROOT / ".sandbox/app"
    manifest = yaml.safe_load((app / "_bmad/_config/manifest.yaml").read_text())
    mods = {m["name"]: m for m in manifest["modules"]}
    errs = []
    for need in ("core", "bmm", "tea", "fsq"):
        if need not in mods:
            errs.append(f"manifest is missing module {need}")
    fsq = mods.get("fsq", {})
    version = load_agents()["module"]["version"]
    if fsq and (fsq.get("source") != "custom" or str(fsq.get("version")) != version or not fsq.get("localPath")):
        errs.append(f"fsq manifest entry is degraded: {fsq}")
    for a in load_agents()["agents"]:
        src = ROOT / "src/skills" / a["code"]
        dst = app / ".claude/skills" / a["code"]
        for f in src.rglob("*"):
            if f.is_file():
                g = dst / f.relative_to(src)
                if not g.exists() or g.read_bytes() != f.read_bytes():
                    errs.append(f"{g.relative_to(app)} missing or differs from src")
    for e in errs:
        print(f"FAIL {e}")
    print(f"assert_sandbox: {'OK' if not errs else str(len(errs)) + ' problem(s)'} ({app})")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
