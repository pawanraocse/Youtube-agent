"""Instagram, Facebook, TikTok and LinkedIn publishers against fake transports.

Each fake answers the documented calls in order and records what was sent, so a test
can assert the request shapes the platform's docs require (AUTONOMY-PLAN §2)."""

import json
import time

import pytest

from studio.providers.linkedin import LinkedInPublish
from studio.providers.meta import FacebookReels, InstagramReels
from studio.providers.tiktok import TikTokPublish
from studio.providers.youtube import PublishError


def _video(tmp_path):
    p = tmp_path / "v.mp4"
    p.write_bytes(b"\x00" * 1000)
    return p


class Fake:
    """Routes (method, url substring) to a canned (status, headers, body)."""

    def __init__(self, routes):
        self.routes, self.calls = routes, []

    def __call__(self, method, url, headers, body):
        if hasattr(body, "read"):
            body = body.read()
        self.calls.append((method, url, headers, body))
        for (m, part), reply in self.routes.items():
            if m == method and part in url:
                r = reply() if callable(reply) else reply
                return r[0], r[1], json.dumps(r[2]).encode() if not isinstance(r[2], bytes) else r[2]
        raise AssertionError(f"unexpected {method} {url}")


META = {"page_id": "P1", "page_access_token": "PT", "ig_user_id": "IG1", "graph_version": "v27.0"}


@pytest.fixture
def meta_token(tmp_path):
    p = tmp_path / "meta.json"
    p.write_text(json.dumps(META))
    return p


def test_instagram_uploads_the_file_and_publishes_the_container(tmp_path, meta_token):
    fake = Fake({("POST", "/IG1/media_publish"): (200, {}, {"id": "IGPOST"}),
                 ("POST", "/IG1/media"): (200, {}, {"id": "C1"}),
                 ("POST", "rupload.facebook.com/ig-api-upload/v27.0/C1"): (200, {}, {"success": True}),
                 ("GET", "/C1"): (200, {}, {"status_code": "FINISHED"})})
    got = InstagramReels(meta_token, transport=fake, poll_seconds=0).publish(_video(tmp_path), {"caption": "Hi"})
    assert got == "IGPOST"
    create = fake.calls[0][1]
    assert "media_type=REELS" in create and "upload_type=resumable" in create and "caption=Hi" in create
    up = fake.calls[1]
    assert up[2]["Authorization"] == "OAuth PT" and up[2]["offset"] == "0" and up[2]["file_size"] == "1000"
    assert up[3] == b"\x00" * 1000


def test_instagram_stops_on_a_processing_error(tmp_path, meta_token):
    fake = Fake({("POST", "/IG1/media"): (200, {}, {"id": "C1"}),
                 ("POST", "ig-api-upload"): (200, {}, {"success": True}),
                 ("GET", "/C1"): (200, {}, {"status_code": "ERROR"})})
    with pytest.raises(PublishError, match="ERROR"):
        InstagramReels(meta_token, transport=fake, poll_seconds=0).publish(_video(tmp_path), {"caption": "c"})


def test_facebook_reel_runs_start_upload_finish(tmp_path, meta_token):
    def phase():
        n = sum(1 for c in fake.calls if "/P1/video_reels" in c[1])
        return (200, {}, {"video_id": "V9"}) if n == 1 else (200, {}, {"success": True})
    fake = Fake({("POST", "/P1/video_reels"): phase,
                 ("POST", "rupload.facebook.com/video-upload/v27.0/V9"): (200, {}, {"success": True})})
    assert FacebookReels(meta_token, transport=fake).publish(_video(tmp_path), {"caption": "c"}) == "V9"
    finish = fake.calls[2][1]
    assert "upload_phase=finish" in finish and "video_state=PUBLISHED" in finish and "video_id=V9" in finish


def test_a_revoked_meta_token_says_so(tmp_path, meta_token):
    fake = Fake({("POST", "/P1/video_reels"): (400, {}, {"error": {"message": "bad", "code": 190}})})
    with pytest.raises(PublishError, match="revoked or expired"):
        FacebookReels(meta_token, transport=fake).publish(_video(tmp_path), {"caption": "c"})


def test_missing_meta_token_names_the_file(tmp_path):
    with pytest.raises(PublishError, match="no Meta token"):
        InstagramReels(tmp_path / "none.json").publish(_video(tmp_path), {"caption": "c"})


def _tiktok_token(tmp_path, *, fresh=True):
    p = tmp_path / "tt.json"
    p.write_text(json.dumps({"client_key": "K", "client_secret": "S", "access_token": "A", "refresh_token": "R1",
                             "expires_at": time.time() + (3600 if fresh else -10)}))
    return p


def _tiktok_routes(options):
    return {("POST", "/oauth/token/"): (200, {}, {"access_token": "A2", "expires_in": 86400,
                                                 "refresh_token": "R2"}),
            ("POST", "/creator_info/query/"): (200, {}, {"data": {"privacy_level_options": options},
                                                        "error": {"code": "ok"}}),
            ("POST", "/video/init/"): (200, {}, {"data": {"publish_id": "PUB1", "upload_url": "https://up/x"},
                                                "error": {"code": "ok"}}),
            ("PUT", "https://up/x"): (201, {}, b""),
            ("POST", "/status/fetch/"): (200, {}, {"data": {"status": "PUBLISH_COMPLETE"},
                                                  "error": {"code": "ok"}})}


def test_tiktok_declares_ai_content_and_posts_publicly_when_allowed(tmp_path):
    fake = Fake(_tiktok_routes(["PUBLIC_TO_EVERYONE", "SELF_ONLY"]))
    pid = TikTokPublish(_tiktok_token(tmp_path), transport=fake, poll_seconds=0).publish(
        _video(tmp_path), {"caption": "c"})
    assert pid == "PUB1"
    init = json.loads(next(c for c in fake.calls if "/video/init/" in c[1])[3])
    assert init["post_info"]["is_aigc"] is True and init["post_info"]["privacy_level"] == "PUBLIC_TO_EVERYONE"
    assert init["source_info"] == {"source": "FILE_UPLOAD", "video_size": 1000, "chunk_size": 1000,
                                   "total_chunk_count": 1}
    put = next(c for c in fake.calls if c[0] == "PUT")
    assert put[2]["Content-Range"] == "bytes 0-999/1000"


def test_an_unaudited_tiktok_app_posts_privately_instead_of_failing(tmp_path):
    fake = Fake(_tiktok_routes(["SELF_ONLY"]))
    TikTokPublish(_tiktok_token(tmp_path), transport=fake, poll_seconds=0).publish(_video(tmp_path), {"caption": "c"})
    init = json.loads(next(c for c in fake.calls if "/video/init/" in c[1])[3])
    assert init["post_info"]["privacy_level"] == "SELF_ONLY"


def test_tiktok_refresh_keeps_the_rotated_refresh_token(tmp_path):
    tok = _tiktok_token(tmp_path, fresh=False)
    fake = Fake(_tiktok_routes(["PUBLIC_TO_EVERYONE"]))
    TikTokPublish(tok, transport=fake, poll_seconds=0).publish(_video(tmp_path), {"caption": "c"})
    saved = json.loads(tok.read_text())
    assert saved["access_token"] == "A2" and saved["refresh_token"] == "R2"
    assert "grant_type=refresh_token" in fake.calls[0][3].decode()


def test_tiktok_failed_post_names_the_reason(tmp_path):
    routes = _tiktok_routes(["SELF_ONLY"])
    routes[("POST", "/status/fetch/")] = (200, {}, {"data": {"status": "FAILED", "fail_reason": "spam_risk"},
                                                    "error": {"code": "ok"}})
    with pytest.raises(PublishError, match="spam_risk"):
        TikTokPublish(_tiktok_token(tmp_path), transport=Fake(routes), poll_seconds=0).publish(
            _video(tmp_path), {"caption": "c"})


def _li_token(tmp_path, expires_in=3600):
    p = tmp_path / "li.json"
    p.write_text(json.dumps({"access_token": "L", "expires_at": time.time() + expires_in,
                             "author": "urn:li:organization:5", "version": "202510"}))
    return p


def test_linkedin_uploads_parts_finalises_and_posts(tmp_path):
    fake = Fake({("POST", "action=initializeUpload"): (200, {}, {"value": {
                    "video": "urn:li:video:V1", "uploadToken": "",
                    "uploadInstructions": [{"uploadUrl": "https://li/up1", "firstByte": 0, "lastByte": 599},
                                           {"uploadUrl": "https://li/up2", "firstByte": 600, "lastByte": 999}]}}),
                 ("PUT", "https://li/up1"): (200, {"ETag": "e1"}, b""),
                 ("PUT", "https://li/up2"): (200, {"ETag": "e2"}, b""),
                 ("POST", "action=finalizeUpload"): (200, {}, b""),
                 ("GET", "/videos/urn"): (200, {}, {"status": "AVAILABLE"}),
                 ("POST", "/rest/posts"): (201, {"x-restli-id": "urn:li:share:9"}, b"")})
    got = LinkedInPublish(_li_token(tmp_path), transport=fake, poll_seconds=0).publish(
        _video(tmp_path), {"caption": "c", "title": "T"})
    assert got == "urn:li:share:9"
    assert [len(c[3]) for c in fake.calls if c[0] == "PUT"] == [600, 400]
    fin = json.loads(next(c for c in fake.calls if "finalizeUpload" in c[1])[3])
    assert fin["finalizeUploadRequest"]["uploadedPartIds"] == ["e1", "e2"]
    post = json.loads(fake.calls[-1][3])
    assert post["content"]["media"]["id"] == "urn:li:video:V1" and post["lifecycleState"] == "PUBLISHED"
    assert fake.calls[0][2]["X-Restli-Protocol-Version"] == "2.0.0"


def test_an_expired_linkedin_token_asks_for_consent(tmp_path):
    with pytest.raises(PublishError, match="expired"):
        LinkedInPublish(_li_token(tmp_path, expires_in=-5), transport=Fake({})).publish(
            _video(tmp_path), {"caption": "c", "title": "T"})


# -- reading back: counts and comments (studio metrics) ------------------------

def test_instagram_reads_reel_counts_and_comments(meta_token):
    fake = Fake({("GET", "/IG9/insights"): (200, {}, {"data": [{"name": "views", "values": [{"value": 120}]},
                                                               {"name": "likes", "values": [{"value": 9}]}]}),
                 ("GET", "/IG9/comments"): (200, {}, {"data": [{"id": "1", "text": "nice", "timestamp": "t"}]})})
    ig = InstagramReels(meta_token, transport=fake)
    assert ig.insights(["IG9"])["IG9"]["views"] == 120
    assert "metric=views%2Clikes%2Ccomments%2Cshares%2Csaved" in fake.calls[0][1]
    assert ig.comments("IG9") == [{"text": "nice", "at": "t"}]


def test_facebook_reads_reel_plays_and_comments(meta_token):
    fake = Fake({("GET", "/V9/video_insights"): (200, {}, {"data": [{"name": "fb_reels_total_plays",
                                                                     "values": [{"value": 55}]}]}),
                 ("GET", "/V9/comments"): (200, {}, {"data": [{"message": "hi", "created_time": "t"}]})})
    fb = FacebookReels(meta_token, transport=fake)
    assert fb.insights(["V9"]) == {"V9": {"views": 55}}
    assert fb.comments("V9") == [{"text": "hi", "at": "t"}]


def test_tiktok_counts_only_posts_that_are_public(tmp_path):
    def status():
        pid = json.loads(fake.calls[-1][3])["publish_id"]
        ids = [7001] if pid == "PUB1" else []
        return 200, {}, {"data": {"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": ids},
                         "error": {"code": "ok"}}
    fake = Fake({("POST", "/status/fetch/"): status,
                 ("POST", "/video/query/"): (200, {}, {"data": {"videos": [{"id": 7001, "view_count": 300,
                                                                            "like_count": 4}]},
                                                       "error": {"code": "ok"}})})
    got = TikTokPublish(_tiktok_token(tmp_path), transport=fake).insights(["PUB1", "PUB2"])
    assert got == {"PUB1": {"views": 300, "likes": 4, "comments": None, "shares": None}}
    query = next(c for c in fake.calls if "/video/query/" in c[1])
    assert "fields=id,view_count" in query[1] and json.loads(query[3]) == {"filters": {"video_ids": ["7001"]}}


def test_linkedin_reads_activity_and_comments(tmp_path):
    fake = Fake({("GET", "/comments"): (200, {}, {"elements": [{"message": {"text": "useful"},
                                                                "created": {"time": 1}}]}),
                 ("GET", "/socialActions/urn%3Ali%3Ashare%3A9"): (200, {}, {
                     "likesSummary": {"totalLikes": 3}, "commentsSummary": {"totalFirstLevelComments": 1}})})
    li = LinkedInPublish(_li_token(tmp_path), transport=fake)
    assert li.insights(["urn:li:share:9"]) == {"urn:li:share:9": {"views": None, "likes": 3, "comments": 1}}
    assert li.comments("urn:li:share:9") == [{"text": "useful", "at": 1}]


def test_youtube_reads_counts_and_comments(tmp_path):
    from studio.providers.youtube import YouTubePublish
    tok = tmp_path / "yt.json"
    tok.write_text(json.dumps({"access_token": "Y", "expires_at": time.time() + 3600, "refresh_token": "r"}))
    fake = Fake({("GET", "/videos?part=statistics"): (200, {}, {"items": [{"id": "V", "statistics": {
                    "viewCount": "10", "likeCount": "2", "commentCount": "1"}}]}),
                 ("GET", "/commentThreads"): (200, {}, {"items": [{"snippet": {"topLevelComment": {"snippet": {
                    "textOriginal": "more please", "publishedAt": "t"}}}}]})})
    yt = YouTubePublish(tmp_path / "secret.json", tok, transport=fake)
    assert yt.insights(["V"]) == {"V": {"views": 10, "likes": 2, "comments": 1}}
    assert yt.comments("V") == [{"text": "more please", "at": "t"}]
    assert "videoId=V" in fake.calls[-1][1] and "textFormat=plainText" in fake.calls[-1][1]
