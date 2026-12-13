"""The guard's idle cooldown (scripts/gpu_cooldown.sh). A fixed sleep was 420 s of every 688 s A14B
clip (2026-12-06), so a caller may instead wait until the card has cooled to a temperature, with the
old wait as the cap. Run against a fake nvidia-smi, so no GPU is touched."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "gpu_cooldown.sh"


def _run(tmp_path: Path, temps: list[int], **env: str) -> str:
    """Each nvidia-smi call reads the next temperature; the last one repeats."""
    (tmp_path / "temps").write_text("\n".join(map(str, temps)) + "\n")
    fake = tmp_path / "bin" / "nvidia-smi"
    fake.parent.mkdir()
    fake.write_text(f"""#!/usr/bin/env bash
t=$(head -1 {tmp_path}/temps)
[ "$(wc -l < {tmp_path}/temps)" -gt 1 ] && sed -i 1d {tmp_path}/temps
echo "$t, 10.00 W"
""")
    fake.chmod(0o755)
    log = tmp_path / "x.cooldown.txt"
    subprocess.run(["bash", str(SCRIPT), str(log)], check=True, capture_output=True, text=True,
                   env={**os.environ, "PATH": f"{fake.parent}:{os.environ['PATH']}", "POLL_S": "0", **env})
    return log.read_text()


def test_without_a_target_it_is_the_fixed_sleep_it_was(tmp_path):
    out = _run(tmp_path, [62, 40], COOLDOWN="0")
    assert "cooldown 0s: before [62, 10.00 W] after [40, 10.00 W]" in out


def test_it_stops_once_the_card_is_cool_enough(tmp_path):
    out = _run(tmp_path, [62, 58, 54, 50, 47, 45], COOLDOWN="300", COOL_TO_C="50", COOLDOWN_MIN="0")
    assert "to <= 50 C" in out and "reached" in out
    assert "after [50, 10.00 W]" in out


def test_a_card_that_never_cools_is_still_capped_at_the_old_wait(tmp_path):
    out = _run(tmp_path, [70], COOLDOWN="0", COOL_TO_C="50", COOLDOWN_MIN="0")
    assert "cap" in out and "after [70, 10.00 W]" in out


def test_the_guard_passes_a_cooling_target_only_when_it_has_one(monkeypatch, tmp_path):
    from studio.providers import presenter
    seen = []
    monkeypatch.setattr(presenter.subprocess, "run", lambda argv, **kw: seen.append(kw["env"]))
    monkeypatch.setattr(presenter, "_peaks", lambda path: {})
    base = {"memory_max": "17G", "swap_max": "1G", "kill_below_mib": 2500}
    presenter.guarded(["true"], cwd=tmp_path, log_dir=tmp_path, name="a", guard=base, cooldown_s=300)
    presenter.guarded(["true"], cwd=tmp_path, log_dir=tmp_path, name="b",
                      guard={**base, "cool_to_c": 50, "cooldown_min_s": 20}, cooldown_s=300)
    assert "COOL_TO_C" not in seen[0] and seen[0]["COOLDOWN"] == "300"
    assert (seen[1]["COOL_TO_C"], seen[1]["COOLDOWN_MIN"], seen[1]["COOLDOWN"]) == ("50", "20", "300")


def test_a_card_whose_idle_is_above_the_target_stops_once_it_stops_cooling(tmp_path):
    """Measured 2026-12-06: after a dozen clips the idle card sat at 52-53 C, so a 50 C target
    ran every wait to its cap. A card that has not cooled over the plateau window is at idle."""
    out = _run(tmp_path, [62, 58, 56, 54, 53, 53, 53, 53, 53], COOLDOWN="3", COOL_TO_C="50",
               COOLDOWN_MIN="0", PLATEAU_S="2", POLL_S="0")
    assert "settled" in out and "after [53, 10.00 W]" in out
