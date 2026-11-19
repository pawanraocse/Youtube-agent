"""TikTok Content Posting API, direct post, standard library only.

Endpoints as documented by TikTok, read 2026-11-18
(developers.tiktok.com/doc/content-posting-api-reference-direct-post):
creator_info/query -> the privacy levels this creator may use; video/init with
FILE_UPLOAD -> publish_id and upload_url; PUT the bytes; status/fetch until
PUBLISH_COMPLETE. `is_aigc` is always true: every frame here is generated.

An app that has not passed TikTok's audit may post only SELF_ONLY. The privacy level
is therefore chosen from what creator_info allows: PUBLIC_TO_EVERYONE when offered,
else the first option, so an unaudited app posts privately instead of failing.

Reading back (studio metrics): status/fetch gives `publicaly_available_post_id` once
the post is public and moderated; POST video/query/?fields=id,view_count,like_count,
comment_count,share_count with {"filters": {"video_ids": [...]}} (at most 20, scope
video.list) gives the counts. TikTok offers no API to read comments on one's own videos
outside the Research API, so `comments` returns none.

One-time setup (the operator): `data/tiktok/token.json` holding client_key,
client_secret, access_token, refresh_token and expires_at. Refresh tokens rotate
(oauth-refresh-a-user-access-token): each refresh writes the new one back.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from pathlib import Path

from studio.providers.youtube import PublishError, Transport, urllib_transport

API = "https://open.tiktokapis.com/v2"
#: The documented single-chunk ceiling; a vertical of 90 s at 1080x1920 is far below it.
MAX_SINGLE = 64 * 1024 * 1024


class TikTokPublish:
    def __init__(self, token_store: Path, *, transport: Transport = urllib_transport,
                 poll_seconds: float = 5.0, poll_limit: int = 120) -> None:
        self.token_store, self.transport = Path(token_store), transport
        self.poll_seconds, self.poll_limit = poll_seconds, poll_limit

    def _token(self) -> str:
        if not self.token_store.exists():
            raise PublishError(f"no TikTok token at {self.token_store} (AUTONOMY-PLAN S-4)")
        tok = json.loads(self.token_store.read_text())
        if tok.get("access_token") and tok.get("expires_at", 0) > time.time() + 60:
            return tok["access_token"]
        body = urllib.parse.urlencode({"client_key": tok["client_key"], "client_secret": tok["client_secret"],
                                       "grant_type": "refresh_token",
                                       "refresh_token": tok["refresh_token"]}).encode()
        status, _, raw = self.transport("POST", f"{API}/oauth/token/",
                                        {"Content-Type": "application/x-www-form-urlencoded"}, body)
        data = json.loads(raw or b"{}")
        if status != 200 or "access_token" not in data:
            raise PublishError(f"TikTok {status} refreshing the token: {data.get('error_description', raw[:200])}")
        tok.update(access_token=data["access_token"], expires_at=time.time() + int(data.get("expires_in", 0)),
                   refresh_token=data.get("refresh_token", tok["refresh_token"]))
        self.token_store.write_text(json.dumps(tok, indent=2))
        return tok["access_token"]

    def _post(self, path: str, token: str, payload: dict, doing: str) -> dict:
        status, _, raw = self.transport("POST", f"{API}{path}",
                                        {"Authorization": f"Bearer {token}",
                                         "Content-Type": "application/json; charset=UTF-8"},
                                        json.dumps(payload).encode())
        data = json.loads(raw or b"{}")
        code = (data.get("error") or {}).get("code", "ok")
        if status != 200 or code != "ok":
            raise PublishError(f"TikTok {status} {code} while {doing}: {(data.get('error') or {}).get('message', '')}")
        return data.get("data", {})

    def publish(self, video: Path, meta: dict) -> str:
        video, token = Path(video), self._token()
        size = video.stat().st_size
        if size > MAX_SINGLE:
            raise PublishError(f"{video.name} is {size} bytes, over the {MAX_SINGLE}-byte single upload")
        info = self._post("/post/publish/creator_info/query/", token, {}, "reading the creator's options")
        options = info.get("privacy_level_options") or ["SELF_ONLY"]
        privacy = "PUBLIC_TO_EVERYONE" if "PUBLIC_TO_EVERYONE" in options else options[0]
        init = self._post("/post/publish/video/init/", token, {
            "post_info": {"title": meta["caption"][:2200], "privacy_level": privacy,
                          "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                          "video_cover_timestamp_ms": 1000, "is_aigc": True},
            "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size,
                            "total_chunk_count": 1}}, "opening the upload")
        with video.open("rb") as fh:
            status, _, raw = self.transport("PUT", init["upload_url"],
                                            {"Content-Type": "video/mp4", "Content-Length": str(size),
                                             "Content-Range": f"bytes 0-{size - 1}/{size}"}, fh)
        if status not in (200, 201):
            raise PublishError(f"TikTok {status} uploading {video.name}: {raw[:200]!r}")
        pid = init["publish_id"]
        for _ in range(self.poll_limit):
            st = self._post("/post/publish/status/fetch/", token, {"publish_id": pid}, "reading the post status")
            if st.get("status") == "PUBLISH_COMPLETE":
                return pid
            if st.get("status") == "FAILED":
                raise PublishError(f"TikTok failed post {pid}: {st.get('fail_reason', 'no reason given')}")
            time.sleep(self.poll_seconds)
        raise PublishError(f"TikTok still processing post {pid}")

    def insights(self, ids: list[str]) -> dict[str, dict]:
        """Counts per publish id. A post that is private or still in moderation has no
        public id yet and is left out."""
        token = self._token()
        public = {}
        for pid in ids:
            st = self._post("/post/publish/status/fetch/", token, {"publish_id": pid}, "reading the post status")
            if st.get("publicaly_available_post_id"):
                public[str(st["publicaly_available_post_id"][0])] = pid
        out, keys = {}, list(public)
        for i in range(0, len(keys), 20):
            got = self._post("/video/query/?fields=id,view_count,like_count,comment_count,share_count", token,
                             {"filters": {"video_ids": keys[i:i + 20]}}, "reading video counts")
            for v in got.get("videos", []):
                out[public[str(v["id"])]] = {"views": v.get("view_count"), "likes": v.get("like_count"),
                                             "comments": v.get("comment_count"), "shares": v.get("share_count")}
        return out

    def comments(self, post_id: str, limit: int = 50) -> list[dict]:
        return []
