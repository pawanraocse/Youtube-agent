"""REQ-049 / D-6: ACE-Step 1.5 music beds as a channel opt-in (architect proposal P-002, E52).

The model itself is never run here: the guarded subprocess is replaced by one that writes a tone,
so these tests check the wiring, the request, the trim and the fallback, not the music."""

import subprocess
from pathlib import Path

import pytest

from studio.checks import check_licences
from studio.core.config import FFMPEG, ChannelPolicy, Format
from studio.providers import _music
from studio.providers import music as music_mod
from studio.providers.music import MOODS, AceStepMusic


def _seconds(wav: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(wav)],
                         capture_output=True, text=True, check=True).stdout
    return float(out)


@pytest.fixture
def fake_run(monkeypatch, tmp_path):
    """Stand in for the guarded ACE-Step subprocess: record its request and write a 3 s longer tone."""
    calls = []

    def run(self, request: dict, out: Path) -> dict:
        calls.append(request)
        subprocess.run(FFMPEG + ["-f", "lavfi", "-i", f"sine=f=220:d={request['seconds'] + 3}",
                                 "-ar", "48000", "-ac", "2", str(out)], check=True, capture_output=True)
        return {"peak_vram_mib": 1}

    venv = tmp_path / "venv" / "bin"
    venv.mkdir(parents=True)
    (venv / "python").write_text("")
    monkeypatch.setattr(AceStepMusic, "_run", run)
    return calls, tmp_path


def test_a_channel_opts_in_and_the_format_default_is_kept(tmp_path):
    fmt = Format.load("product-story")
    assert fmt.providers["music"] == "procedural"
    (tmp_path / "channel.yaml").write_text("music: ace-step-1.5\n")
    assert ChannelPolicy.load(tmp_path).apply(fmt).providers["music"] == "ace-step-1.5"
    (tmp_path / "channel.yaml").write_text("lock_policy: manual\n")
    assert ChannelPolicy.load(tmp_path).apply(fmt).providers["music"] == "procedural"


def test_an_unknown_music_provider_in_a_channel_is_refused(tmp_path):
    (tmp_path / "channel.yaml").write_text("music: musicgen\n")
    with pytest.raises(ValueError, match="music must be one of"):
        ChannelPolicy.load(tmp_path)


def test_the_provider_is_wired_by_its_licence_key():
    assert isinstance(_music("ace-step-1.5"), AceStepMusic)


def test_its_licence_gates_a_real_master_until_a_human_verifies_it(monkeypatch):
    rows = {"allowed": {"ace-step-1.5": {"licence": "MIT", "commercial": True, "verified_on": None}}, "forbidden": {}}
    monkeypatch.setattr("studio.checks.licences", lambda: rows)
    assert [f.detail for f in check_licences({"music": "ace-step-1.5"})] == [
        "music=ace-step-1.5 licence is unverified — read the model card"]
    rows["allowed"]["ace-step-1.5"]["verified_on"] = "2026-12-04"
    assert check_licences({"music": "ace-step-1.5"}) == []


def test_a_bed_is_asked_for_by_mood_and_trimmed_to_the_episode(fake_run):
    calls, root = fake_run
    out = root / "ep" / "music_bed.wav"
    track = AceStepMusic(venv=root / "venv").score("tense", 21_500, out, key="EP01")
    assert calls[0]["seconds"] == 22 and calls[0]["instrumental"] is True and calls[0]["seed"] > 0
    assert "suspense" in calls[0]["caption"] and "no vocals" in calls[0]["caption"]
    assert abs(_seconds(out) - 21.5) < 0.05
    assert track["file"] == str(out) and track["id"].startswith("ace-step-1.5-tense-")
    assert track["licence"] == "MIT" and set(track["cleared_for"]) == set(music_mod.ALL_PLATFORMS)
    assert "fallback" not in track


def test_the_seed_follows_the_episode_so_a_redo_hears_the_same_bed(fake_run):
    calls, root = fake_run
    p = AceStepMusic(venv=root / "venv")
    p.score("calm", 12_000, root / "a.wav", key="EP01")
    p.score("calm", 12_000, root / "b.wav", key="EP01")
    p.score("calm", 12_000, root / "c.wav", key="EP02")
    assert calls[0]["seed"] == calls[1]["seed"] != calls[2]["seed"]


def test_every_mood_has_a_caption():
    assert set(music_mod.ACE_MOODS) == set(MOODS)


def test_a_short_episode_asks_for_the_model_minimum(fake_run):
    calls, root = fake_run
    AceStepMusic(venv=root / "venv").score("calm", 4_000, root / "short.wav", key="EP01")
    assert calls[0]["seconds"] == 10
    assert abs(_seconds(root / "short.wav") - 4.0) < 0.05


@pytest.mark.parametrize("why, setup", [
    ("no ACE-Step venv", lambda root, mp: None),
    ("over the model's 600 s", lambda root, mp: None),
    ("the run failed", lambda root, mp: mp.setattr(AceStepMusic, "_run",
                                                   lambda self, r, o: (_ for _ in ()).throw(RuntimeError("boom")))),
])
def test_it_falls_back_to_the_procedural_bed_and_says_why(why, setup, fake_run, monkeypatch):
    _, root = fake_run
    setup(root, monkeypatch)
    venv = root / "missing" if why == "no ACE-Step venv" else root / "venv"
    ms = 601_000 if why == "over the model's 600 s" else 8_000
    track = AceStepMusic(venv=venv).score("epic", ms, root / "bed.wav", key="EP01")
    assert track["id"].startswith("procedural-epic-")
    assert track["fallback"]["from"] == "ace-step-1.5" and track["fallback"]["reason"]


def test_paths_handed_to_the_guard_are_absolute(monkeypatch, tmp_path):
    """The guard runs from ACE-Step's src/ checkout, so a relative path from B8 would point nowhere."""
    seen = {}

    def guarded(argv, *, cwd, log_dir, name, guard, cooldown_s):
        seen.update(argv=argv, log_dir=log_dir)
        raise RuntimeError("stop after recording")

    monkeypatch.setattr("studio.providers.presenter.guarded", guarded)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "venv" / "bin").mkdir(parents=True)
    (tmp_path / "venv" / "bin" / "python").write_text("")
    AceStepMusic(venv=tmp_path / "venv").score("calm", 12_000, Path("ep") / "bed.wav", key="EP01")
    assert all(Path(a).is_absolute() for a in seen["argv"][-2:]) and Path(seen["log_dir"]).is_absolute()
