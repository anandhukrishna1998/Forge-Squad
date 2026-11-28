"""T2.2: import_sources.py with a mocked gh."""
import pytest
import yaml

import import_sources as imp
from common import load_lock, sha256

AGENTS = {
    "module": {"code": "fsq"},
    "agents": [{"code": "fsq-agent-x", "expertise": {"sources": [
        {"repo": "acme/agents", "ref": "abc123", "path": "a/x.md", "role": "primary"},
        {"repo": "acme/agents", "ref": "abc123", "path": "a/y.md", "role": "secondary"},
    ]}}],
}


class FakeGh:
    def __init__(self, files, license_id="MIT"):
        self.files, self.license_id, self.calls = files, license_id, []

    def __call__(self, args):
        self.calls.append(args)
        if args[1].startswith("repos/") and "--jq" in args:
            return (self.license_id + "\n").encode()
        url = args[1]
        path = url.split("/contents/")[1].split("?")[0]
        ref = url.split("?ref=")[1] if "?ref=" in url else "HEAD"
        return self.files[(path, ref)]


@pytest.fixture
def root(tmp_path):
    (tmp_path / "agents.yaml").write_text(yaml.safe_dump(AGENTS))
    return tmp_path


def test_fetch_then_noop(root):
    gh = FakeGh({("a/x.md", "abc123"): b"x", ("a/y.md", "abc123"): b"y"})
    assert imp.import_all(root, gh, log=lambda m: None) == 2
    lock = load_lock(root)
    assert {f["path"]: f["sha256"] for f in lock["files"]} == {"a/x.md": sha256(b"x"), "a/y.md": sha256(b"y")}
    assert lock["licenses"] == {"acme/agents": "MIT"}
    assert (root / "vendor/acme/agents/a/x.md").read_bytes() == b"x"
    calls = len(gh.calls)
    assert imp.import_all(root, gh, log=lambda m: None) == 0  # second run is a no-op
    assert len(gh.calls) == calls


def test_sha_mismatch_detected(root):
    gh = FakeGh({("a/x.md", "abc123"): b"x", ("a/y.md", "abc123"): b"y"})
    imp.import_all(root, gh, log=lambda m: None)
    vendored = root / "vendor/acme/agents/a/x.md"
    vendored.chmod(0o644)
    vendored.write_bytes(b"tampered")
    with pytest.raises(imp.ImportError_, match="sha256 mismatch"):
        imp.import_all(root, gh, log=lambda m: None)


def test_refetch_mismatch_detected(root):
    gh = FakeGh({("a/x.md", "abc123"): b"x", ("a/y.md", "abc123"): b"y"})
    imp.import_all(root, gh, log=lambda m: None)
    (root / "vendor/acme/agents/a/x.md").chmod(0o644)
    (root / "vendor/acme/agents/a/x.md").unlink()
    gh.files[("a/x.md", "abc123")] = b"changed upstream"
    with pytest.raises(imp.ImportError_, match="sha256 mismatch"):
        imp.import_all(root, gh, log=lambda m: None)


def test_license_rejected(root):
    gh = FakeGh({("a/x.md", "abc123"): b"x"}, license_id="NOASSERTION")
    with pytest.raises(imp.ImportError_, match="not allowed"):
        imp.import_all(root, gh, log=lambda m: None)


def test_check_updates(root):
    gh = FakeGh({("a/x.md", "abc123"): b"x", ("a/y.md", "abc123"): b"y",
                 ("a/x.md", "HEAD"): b"x2", ("a/y.md", "HEAD"): b"y"})
    imp.import_all(root, gh, log=lambda m: None)
    assert imp.check_updates(root, gh, log=lambda m: None) == ["acme/agents:a/x.md"]
