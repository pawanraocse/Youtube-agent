"""Each deterministic check gets a known-bad fixture it must catch and a
known-good fixture it must pass. This is the highest-value suite in the repo."""

import subprocess
from pathlib import Path

import pytest

from studio.checks import (_loudnorm_measurement, check_cohort, check_licences,
                           check_picture, check_script)
from studio.core.config import Format

FMT = Format.load("data-explainer")
GOOD_PACKAGING = {"promise": "What Switzerland actually did", "thumbnail_concept": "host + number"}
GOOD_SOURCES = [{"id": "s0"}]


def test_script_good_passes():
    chunks = [{"text": "A claim.", "needs_citation": True, "source_id": "s0"}]
    assert check_script(chunks, GOOD_PACKAGING, GOOD_SOURCES) == []


def test_script_catches_uncited_claim():
    chunks = [{"text": "An unsupported claim.", "needs_citation": True, "source_id": None}]
    found = [f.check for f in check_script(chunks, GOOD_PACKAGING, GOOD_SOURCES)]
    assert "citations" in found


def test_script_catches_overlong_promise():
    bad = dict(GOOD_PACKAGING, promise="one two three four five six seven eight nine")
    assert "promise" in [f.check for f in check_script([{"text": "x"}], bad, GOOD_SOURCES)]


def test_picture_good_passes():
    shots = [{"idx": i, "start_ms": i * 3000, "end_ms": (i + 1) * 3000, "character_ids": ["host-01"]}
             for i in range(4)]
    assert check_picture(shots, {"host-01"}, FMT) == []


def test_picture_catches_unregistered_character():
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 3000, "character_ids": ["ghost"]}]
    assert "character" in [f.check for f in check_picture(shots, {"host-01"}, FMT)]


def test_picture_catches_slow_pacing():
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 9000, "character_ids": []}]
    assert "pacing" in [f.check for f in check_picture(shots, set(), FMT)]


def test_picture_catches_timeline_hole():
    shots = [{"idx": 0, "start_ms": 0, "end_ms": 3000, "character_ids": []},
             {"idx": 1, "start_ms": 3500, "end_ms": 6000, "character_ids": []}]
    assert "timeline" in [f.check for f in check_picture(shots, set(), FMT)]


def test_licence_audit_blocks_forbidden_weights():
    assert "licence" in [f.check for f in check_licences({"tts": "edge-tts"})]
    assert "licence" in [f.check for f in check_licences({"video": "hunyuanvideo"})]


def test_licence_audit_flags_unverified(monkeypatch):
    # Its own licence data: the real licenses.yaml changes when a person verifies a model.
    monkeypatch.setattr("studio.checks.licences",
                        lambda: {"allowed": {"flux-schnell": {"verified_on": None}}})
    findings = check_licences({"image": "flux-schnell"})
    assert findings and "unverified" in findings[0].detail


def test_licence_audit_reads_media_weights_not_voice_names(monkeypatch, capsys):
    """A narrator voice is a name inside the TTS model, not a weight with a licence."""
    import argparse

    from studio.__main__ import cmd_licence_audit
    fmt = Format.load("data-explainer")
    media = {k: v for k, v in fmt.providers.items() if k not in ("narrator_voice", "stock")}
    monkeypatch.setattr("studio.checks.licences", lambda: {"allowed": {
        v: {"verified_on": "2026-11-19"} for v in media.values()}})
    assert cmd_licence_audit(argparse.Namespace(format="data-explainer", json=True)) == 0, \
        capsys.readouterr().out


def test_cohort_verdicts():
    v = check_cohort([
        {"channel_id": "dead", "views": [120] * 20},
        {"channel_id": "spike", "views": [600] * 19 + [9000]},
        {"channel_id": "alive", "views": [4000] * 20},
        {"channel_id": "young", "views": [900] * 6},
    ])
    assert v["dead"][0] == "kill"
    assert v["spike"][0] == "extend"
    assert v["alive"][0] == "keep"
    assert v["young"][0] == "too_early"


def test_a_failed_loudnorm_probe_names_the_file_not_a_json_error():
    """DEBT-001: a failed encode must raise an error naming the master, not a
    JSONDecodeError on an empty stderr slice that looks like a broken check."""
    proc = subprocess.CompletedProcess(
        args=[], returncode=1, stdout="", stderr="master.mp4: Invalid data found")
    with pytest.raises(RuntimeError, match="broken.mp4"):
        _loudnorm_measurement(proc, Path("broken.mp4"))
