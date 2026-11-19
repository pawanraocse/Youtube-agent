"""studio doctor (0.5). Static checks read files; live checks record each failure and keep going.
The channel read is a GET through a fake transport, so no test touches the network or a GPU."""

import json
import shutil
from pathlib import Path

import pytest

from studio.core.config import Format
from studio.doctor import _round_trip, live_checks, static_checks
from studio.providers.youtube import PublishError, YouTubePublish

FMT = "character-narrative"


def _creds(tmp_path: Path) -> tuple[Path, Path]:
    cs = tmp_path / "client_secret.json"
    cs.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"refresh_token": "rt"}))
    return cs, tok


class FakeChannel:
    def __init__(self, status: int = 200) -> None:
        self.status, self.calls = status, []

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, body))
        if "oauth2" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if self.status != 200:
            return self.status, {}, b'{"error": "forbidden"}'
        return 200, {}, json.dumps({"items": [{"snippet": {"title": "Test channel"}}]}).encode()


def test_static_checks_report_a_missing_token_and_the_licence_gate(tmp_path):
    checks = {c.name: c for c in static_checks(Format.load(FMT), tmp_path / "cs.json", tmp_path / "token.json")}
    assert not checks["oauth token"].ok and "youtube-auth" in checks["oauth token"].detail
    assert not checks["oauth client"].ok
    assert "licences" in checks


def test_channel_title_is_a_read_and_names_the_channel(tmp_path):
    cs, tok = _creds(tmp_path)
    fake = FakeChannel()
    assert YouTubePublish(cs, tok, transport=fake).channel_title() == "Test channel"
    method, url, body = fake.calls[-1]
    assert method == "GET" and "channels" in url and body is None


def test_channel_read_refused_names_the_cause(tmp_path):
    cs, tok = _creds(tmp_path)
    with pytest.raises(PublishError, match="403"):
        YouTubePublish(cs, tok, transport=FakeChannel(status=403)).channel_title()


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg is a hard dependency")
def test_round_trip_builds_and_decodes_a_three_second_mp4(tmp_path):
    out = tmp_path / "decode.mp4"
    assert "3.0 s" in _round_trip(out)
    assert out.exists() and out.stat().st_size > 0


class FakeTTS:
    def speak(self, text, out, *, voice, lang="en"):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"RIFF" + b"\x00" * 64)
        return out


class FakeAlign:
    def align(self, audio, text):
        return [{"word": "Readiness", "start": 0.0, "end": 0.5}]


class FailingImage:
    def generate(self, prompt, out, **kw):
        raise RuntimeError("CUDA out of memory")


class FakeVideo:
    def prepare(self, jobs):
        pass

    def animate(self, still, out, *, duration_ms, motion):
        out.write_bytes(b"clip")
        return out


class FakePublish:
    def channel_title(self):
        return "Test channel"


def test_a_failed_live_step_is_recorded_and_the_rest_still_run(tmp_path, monkeypatch):
    providers = {"tts": FakeTTS(), "align": FakeAlign(), "image": FailingImage(),
                 "video": FakeVideo(), "publish": FakePublish()}
    monkeypatch.setattr("studio.doctor.build", lambda *a, **k: providers)
    by = {c.name: c for c in live_checks(Format.load(FMT), tmp_path)}
    assert by["voice"].ok and by["captions"].ok and by["channel"].ok
    assert not by["image"].ok and "CUDA out of memory" in by["image"].detail
    assert by["ffmpeg round trip"].name in by
