"""YouTubePublish against a fake transport (LLD §2.9). The real upload is proven once,
by hand, at acceptance; this suite proves the protocol, the errors and the flags."""

import json
from pathlib import Path

import pytest

from studio.providers.youtube import PublishError, YouTubePublish


class FakeYouTube:
    def __init__(self, upload_status: int = 200) -> None:
        self.calls: list[tuple[str, str, dict, bytes | None]] = []
        self.upload_status = upload_status

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        if "oauth2" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if method == "POST":
            return 200, {"Location": "https://upload.example/session"}, b""
        return self.upload_status, {}, json.dumps({"id": "vid123"}).encode()


@pytest.fixture
def creds(tmp_path: Path) -> tuple[Path, Path]:
    cs = tmp_path / "client_secret.json"
    cs.write_text(json.dumps({"installed": {"client_id": "id", "client_secret": "s"}}))
    tok = tmp_path / "token.json"
    tok.write_text(json.dumps({"refresh_token": "rt"}))
    return cs, tok


def _video(tmp_path: Path) -> Path:
    v = tmp_path / "m.mp4"
    v.write_bytes(b"\x00" * 64)
    return v


def test_upload_is_unlisted_and_declares_synthetic_media(tmp_path, creds):
    fake = FakeYouTube()
    vid = YouTubePublish(*creds, transport=fake).publish(_video(tmp_path), {"title": "T"})
    assert vid == "vid123"
    session = next(c for c in fake.calls if c[0] == "POST" and "upload" in c[1])
    status = json.loads(session[3])["status"]
    assert status["privacyStatus"] == "unlisted" and status["containsSyntheticMedia"] is True


def test_quota_error_names_the_cause(tmp_path, creds):
    with pytest.raises(PublishError, match="quota"):
        YouTubePublish(*creds, transport=FakeYouTube(upload_status=403)).publish(_video(tmp_path), {"title": "T"})


def test_missing_token_says_how_to_fix(tmp_path, creds):
    cs, tok = creds
    tok.unlink()
    with pytest.raises(PublishError, match="youtube-auth"):
        YouTubePublish(cs, tok, transport=FakeYouTube()).publish(_video(tmp_path), {"title": "T"})


def test_store_idempotency_key(tmp_path):
    from studio.core.state import Store
    s = Store(tmp_path / "s.db")
    assert s.posted_id("ep", "youtube-long", "sha") is None
    s.record_post("ep", "youtube-long", "sha", "vid123")
    assert s.posted_id("ep", "youtube-long", "sha") == "vid123"
    assert s.posted_id("ep", "youtube-long", "other-sha") is None
    s.close()


def test_a_real_publish_refuses_locks_opened_by_a_dev_run(tmp_path):
    """Review BLOCKER: a local --auto-approve run opened LOCK 3, then a youtube run
    without the flag skipped to B11 and would have uploaded."""
    from studio.core.config import Format, Pack
    from studio.core.state import Store
    from studio.pipeline import Context, GateBlocked, b11_distribute
    st = Store(tmp_path / "s.db")
    fmt = Format.load("character-narrative")
    for gate in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", gate, 1, {"total": 90}, decided_by="auto:dev")

    class Boom:
        def publish(self, *a, **k):
            raise AssertionError("must not upload")

    ctx = Context(episode_id="ep", topic="t", root=tmp_path, store=st, cas=None, fmt=fmt,
                  pack=Pack.load("mythology"), providers={"publish": Boom(), "_publish_real": True})
    with pytest.raises(GateBlocked, match="auto-approve"):
        b11_distribute(ctx)
    st.close()
