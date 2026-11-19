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
        body = body.read() if hasattr(body, "read") else body  # the upload is a streamed file
        self.calls.append((method, url, headers, body))
        if "oauth2" in url:
            return 200, {}, json.dumps({"access_token": "at", "expires_in": 3600}).encode()
        if method == "POST":
            return 200, {"Location": "https://upload.example/session"}, b""
        return self.upload_status, {}, json.dumps({"id": "vid123"}).encode()


class LossyYouTube(FakeYouTube):
    """The first PUT of the file reaches YouTube, then its response is lost. A status query
    (`bytes */size`) answers `status_query`; a 308 reports `received` bytes."""

    def __init__(self, status_query: int, received: int = 0) -> None:
        super().__init__()
        self.status_query, self.received, self.lost = status_query, received, False

    def __call__(self, method, url, headers, body):
        if method == "PUT" and headers.get("Content-Range", "").startswith("bytes */"):
            self.calls.append((method, url, headers, body))
            if self.status_query in (200, 201):
                return self.status_query, {}, json.dumps({"id": "vid123"}).encode()
            hdrs = {"Range": f"bytes=0-{self.received - 1}"} if self.received else {}
            return self.status_query, hdrs, b""
        if method == "PUT" and not self.lost:
            self.calls.append((method, url, headers, body.read()))
            self.lost = True
            raise ConnectionResetError("response lost after the bytes were sent")
        return super().__call__(method, url, headers, body)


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


def _sessions(calls) -> int:
    return sum(1 for c in calls if c[0] == "POST" and "upload" in c[1])


def test_lost_response_resolves_to_the_completed_session(tmp_path, creds):
    """DEBT-008: the bytes landed, the response was lost. The retry asks the open session
    (bytes */size) and takes its id; it does not open a second, unlisted copy."""
    fake = LossyYouTube(status_query=200)
    yt, v = YouTubePublish(*creds, transport=fake), _video(tmp_path)
    with pytest.raises(ConnectionResetError):
        yt.publish(v, {"title": "T"})
    assert (tmp_path / "m.mp4.yt-session.json").exists()
    assert yt.publish(v, {"title": "T"}) == "vid123"
    assert _sessions(fake.calls) == 1
    assert any(c[2].get("Content-Range") == "bytes */64" for c in fake.calls)
    assert not (tmp_path / "m.mp4.yt-session.json").exists()


def test_incomplete_session_sends_only_the_missing_bytes(tmp_path, creds):
    """A 308 with `Range: bytes=0-39` means 40 bytes landed: the retry stays on the same
    session and sends bytes 40-63, streamed from the file."""
    fake = LossyYouTube(status_query=308, received=40)
    yt, v = YouTubePublish(*creds, transport=fake), _video(tmp_path)
    with pytest.raises(ConnectionResetError):
        yt.publish(v, {"title": "T"})
    assert yt.publish(v, {"title": "T"}) == "vid123"
    assert _sessions(fake.calls) == 1
    resumed = fake.calls[-1]
    assert resumed[2]["Content-Range"] == "bytes 40-63/64" and resumed[2]["Content-Length"] == "24"
    assert len(resumed[3]) == 24


@pytest.mark.parametrize("status", [404, 410])
def test_an_expired_session_stops_for_a_person(tmp_path, creds, status):
    """Whether an expired session finished cannot be asked, so no second upload starts."""
    fake = LossyYouTube(status_query=status)
    yt, v = YouTubePublish(*creds, transport=fake), _video(tmp_path)
    with pytest.raises(ConnectionResetError):
        yt.publish(v, {"title": "Ep 1"})
    with pytest.raises(PublishError, match="has expired.*'Ep 1'"):
        yt.publish(v, {"title": "Ep 1"})
    assert _sessions(fake.calls) == 1
    assert (tmp_path / "m.mp4.yt-session.json").exists()


def test_a_server_error_on_the_status_query_keeps_the_session(tmp_path, creds):
    fake = LossyYouTube(status_query=503)
    yt, v = YouTubePublish(*creds, transport=fake), _video(tmp_path)
    with pytest.raises(ConnectionResetError):
        yt.publish(v, {"title": "T"})
    with pytest.raises(PublishError, match="503"):
        yt.publish(v, {"title": "T"})
    assert _sessions(fake.calls) == 1
    assert (tmp_path / "m.mp4.yt-session.json").exists()


def test_the_upload_streams_the_file(tmp_path, creds):
    seen = []

    def transport(method, url, headers, body):
        if method == "PUT":
            seen.append(body)
        return FakeYouTube()(method, url, headers, body)

    YouTubePublish(*creds, transport=transport).publish(_video(tmp_path), {"title": "T"})
    assert len(seen) == 1 and hasattr(seen[0], "read")


def test_a_changed_file_never_resumes_the_old_session(tmp_path, creds):
    fake = LossyYouTube(status_query=200)
    yt, v = YouTubePublish(*creds, transport=fake), _video(tmp_path)
    with pytest.raises(ConnectionResetError):
        yt.publish(v, {"title": "T"})
    v.write_bytes(b"\x00" * 128)
    assert yt.publish(v, {"title": "T"}) == "vid123"
    assert _sessions(fake.calls) == 2
    assert not any(c[2].get("Content-Range") for c in fake.calls)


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


def test_real_media_check_flags_placeholders_only():
    from studio.checks import check_real_media
    assert check_real_media({"models": ["flux2-klein-4b", "wan"], "voices": ["kokoro-82m:am_michael"]}) == []
    flagged = check_real_media({"models": ["mock"], "voices": ["mock:mock"]})
    assert len(flagged) == 1 and "placeholder media ['mock', 'mock:mock']" in str(flagged[0])
    assert "no disclosure.json" in str(check_real_media(None)[0])


def test_a_human_lock_on_a_mock_master_cannot_publish(tmp_path):
    """F-4: the locks were opened by a person, but what rendered the master was the mock
    provider set. A real publish must refuse it before any upload."""
    import json as _json
    from studio.core.config import Format, Pack
    from studio.core.state import Store
    from studio.pipeline import Context, GateBlocked, b11_distribute
    st = Store(tmp_path / "s.db")
    fmt = Format.load("character-narrative")
    for gate in ("LOCK1_SCRIPT", "LOCK2_PICTURE", "LOCK3_MASTER"):
        st.record_gate("ep", gate, 1, {"total": 90}, decided_by="operator")
    (tmp_path / "disclosure.json").write_text(_json.dumps({"models": ["mock"], "voices": ["mock:mock"]}))

    class Boom:
        def publish(self, *a, **k):
            raise AssertionError("must not upload")

    ctx = Context(episode_id="ep", topic="t", root=tmp_path, store=st, cas=None, fmt=fmt,
                  pack=Pack.load("mythology"), providers={"publish": Boom(), "_publish_real": True})
    with pytest.raises(GateBlocked, match="placeholder media"):
        b11_distribute(ctx)
    st.close()
