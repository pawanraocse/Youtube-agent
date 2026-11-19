"""E-4 (NFR-013 as revised by T-4): everything the studio computes itself regenerates
bit for bit. Two full mock walks of the same topic, in two separate studio roots, must
write the same bytes for every artefact: JSON, voice, stills, clips, picture, mix,
master and verticals. Model output is out of scope (T-4 records seed and version for
it instead), so this runs on the mock providers, which stand in for the models with
content-derived output.

A difference here means some stage reads the clock, a random source, a dict order or
an absolute path, and its cached work would not match a re-render.
"""

import contextlib
import hashlib
import io
from pathlib import Path

import pytest

from studio import __main__ as cli


def _walk(root: Path, monkeypatch) -> dict[str, str]:
    monkeypatch.setattr(cli, "DB", root / "studio.db")
    monkeypatch.setattr(cli, "ROOT", root)
    with contextlib.redirect_stdout(io.StringIO()):
        code = cli.main(["--json", "run", "--topic", "t", "--channel", "mk", "--providers", "mock",
                         "--auto-approve", "test"])
    assert code == 0
    # The root differs between the two walks by construction; artefacts that name a
    # file carry it, so it is masked before hashing.
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes().replace(str(root).encode(), b"<ROOT>"))
            .hexdigest() for p in sorted((root / "channels").rglob("*")) if p.is_file()}


@pytest.mark.slow
def test_two_walks_of_the_same_topic_write_identical_bytes(tmp_path, monkeypatch):
    first = _walk(tmp_path / "a", monkeypatch)
    second = _walk(tmp_path / "b", monkeypatch)
    assert any(k.endswith("master.mp4") for k in first), "the walk made no master"
    differ = sorted(k for k in first.keys() | second.keys() if first.get(k) != second.get(k))
    assert differ == [], f"not reproducible: {differ}"
