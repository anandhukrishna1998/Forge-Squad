"""Vendor every upstream source in agents.yaml at its pinned commit (plan T2.2, spec §8.7).

Usage:
    uv run tools/import_sources.py                  # fetch missing files, verify the rest
    uv run tools/import_sources.py --check-updates  # compare each pinned file with the repo's default branch

Files are fetched read-only with `gh api repos/<repo>/contents/<path>?ref=<sha>` (raw media type)
into vendor/<repo>/<path>. Nothing upstream is cloned or executed. sources.lock.yaml records
{repo, ref, path, sha256, license}; only MIT and Apache-2.0 repos are accepted.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, load_agents, load_lock, lock_entry, save_lock, sha256, unique_sources, vendor_path  # noqa: E402

ALLOWED_LICENSES = {"MIT", "Apache-2.0"}
Gh = Callable[[list[str]], bytes]


class ImportError_(Exception):
    pass


def run_gh(args: list[str]) -> bytes:
    proc = subprocess.run(["gh", *args], capture_output=True)
    if proc.returncode != 0:
        raise ImportError_(f"gh {' '.join(args)} failed: {proc.stderr.decode(errors='replace').strip()}")
    return proc.stdout


def fetch_file(gh: Gh, repo: str, path: str, ref: str | None) -> bytes:
    query = f"?ref={ref}" if ref else ""
    return gh(["api", f"repos/{repo}/contents/{path}{query}", "-H", "Accept: application/vnd.github.raw"])


def repo_license(gh: Gh, repo: str) -> str:
    return gh(["api", f"repos/{repo}", "--jq", ".license.spdx_id"]).decode().strip()


def import_all(root: Path = ROOT, gh: Gh = run_gh, log: Callable[[str], None] = print) -> int:
    """Fetch or verify every source. Returns the number of files fetched."""
    config = load_agents(root)
    lock = load_lock(root)
    fetched = 0
    for src in unique_sources(config):
        repo, ref, path = src["repo"], src["ref"], src["path"]
        license_id = lock["licenses"].get(repo)
        if license_id is None:
            license_id = repo_license(gh, repo)
            lock["licenses"][repo] = license_id
        if license_id not in ALLOWED_LICENSES:
            raise ImportError_(f"{repo}: license {license_id!r} is not allowed (MIT or Apache-2.0 only)")

        entry = lock_entry(lock, repo, ref, path)
        out = vendor_path(root, repo, path)
        if out.exists():
            digest = sha256(out.read_bytes())
            if entry is None:
                lock["files"].append({"repo": repo, "ref": ref, "path": path, "sha256": digest, "license": license_id})
                log(f"locked  {repo}:{path}")
            elif entry["sha256"] != digest:
                raise ImportError_(f"sha256 mismatch for vendor/{repo}/{path}: lock {entry['sha256']}, file {digest}")
            continue

        data = fetch_file(gh, repo, path, ref)
        digest = sha256(data)
        if entry is not None and entry["sha256"] != digest:
            raise ImportError_(f"sha256 mismatch for {repo}@{ref}:{path}: lock {entry['sha256']}, fetched {digest}")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(data)
        out.chmod(0o444)
        if entry is None:
            lock["files"].append({"repo": repo, "ref": ref, "path": path, "sha256": digest, "license": license_id})
        fetched += 1
        log(f"fetched {repo}@{ref[:10]}:{path} ({len(data)} bytes)")

    # Drop lock entries no longer referenced by agents.yaml.
    wanted = {(s["repo"], s["ref"], s["path"]) for s in unique_sources(config)}
    lock["files"] = [f for f in lock["files"] if (f["repo"], f["ref"], f["path"]) in wanted]
    save_lock(lock, root)
    return fetched


def check_updates(root: Path = ROOT, gh: Gh = run_gh, log: Callable[[str], None] = print) -> list[str]:
    """Return 'repo:path' for every source whose default-branch content differs from the pin."""
    lock = load_lock(root)
    changed = []
    for entry in lock["files"]:
        head = fetch_file(gh, entry["repo"], entry["path"], None)
        if sha256(head) != entry["sha256"]:
            changed.append(f"{entry['repo']}:{entry['path']}")
            log(f"CHANGED {entry['repo']}:{entry['path']}")
    if not changed:
        log("All pinned sources match their default branch.")
    return changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check-updates", action="store_true")
    args = ap.parse_args(argv)
    try:
        if args.check_updates:
            check_updates()
        else:
            n = import_all()
            print(f"import: {n} fetched, lock up to date")
    except ImportError_ as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
