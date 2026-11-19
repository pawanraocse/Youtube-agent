"""Instagram Reels and Facebook Page Reels through the Graph API, standard library only.

Both upload the file itself to `rupload.facebook.com` (no public URL is needed), then
publish. Endpoints as documented by Meta, read 2026-11-18:

- Instagram (developers.facebook.com/docs/instagram-platform/content-publishing):
  POST /{ig-user-id}/media (media_type=REELS, upload_type=resumable) -> container id;
  POST rupload .../ig-api-upload/{ver}/{container} with the bytes; poll
  GET /{container}?fields=status_code until FINISHED; POST /{ig-user-id}/media_publish.
- Facebook (developers.facebook.com/docs/video-api/guides/reels-publishing):
  POST /{page-id}/video_reels upload_phase=start -> video_id; POST rupload
  .../video-upload/{ver}/{video_id}; POST /{page-id}/video_reels upload_phase=finish,
  video_state=PUBLISHED.

Reading back (studio metrics), as documented 2026-11-18: Instagram
GET /{media-id}/insights?metric=views,likes,comments,shares,saved and
GET /{media-id}/comments?fields=id,text,timestamp; Facebook
GET /{video-id}/video_insights?metric=fb_reels_total_plays and
GET /{video-id}/comments?fields=message,created_time. Reading insights needs
instagram_manage_insights and read_insights in the app's permissions.

One-time setup (the operator): a Meta app with instagram_content_publish and
pages_manage_posts approved in App Review, and `data/meta/token.json` holding
{"page_id", "page_access_token", "ig_user_id", "graph_version"}. A Page token made
from a long-lived user token does not expire; a revoked one fails here with a 190.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from pathlib import Path

from studio.providers.youtube import PublishError, Transport, urllib_transport

GRAPH = "https://graph.facebook.com"
RUPLOAD = "https://rupload.facebook.com"


class _Graph:
    def __init__(self, token_store: Path, *, transport: Transport = urllib_transport,
                 poll_seconds: float = 5.0, poll_limit: int = 120) -> None:
        self.token_store, self.transport = Path(token_store), transport
        self.poll_seconds, self.poll_limit = poll_seconds, poll_limit

    def _cfg(self) -> dict:
        if not self.token_store.exists():
            raise PublishError(f"no Meta token at {self.token_store} — write page_id, page_access_token, "
                               "ig_user_id and graph_version there (AUTONOMY-PLAN S-3)")
        cfg = json.loads(self.token_store.read_text())
        cfg.setdefault("graph_version", "v27.0")
        return cfg

    def _call(self, method: str, url: str, params: dict | None = None, *, headers: dict | None = None,
              body=None, doing: str) -> dict:
        if params:
            url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
        status, _, raw = self.transport(method, url, headers or {}, body)
        try:
            data = json.loads(raw or b"{}")
        except ValueError:
            data = {}
        if status not in (200, 201) or "error" in data:
            err = data.get("error", {}) if isinstance(data, dict) else {}
            raise PublishError(f"Meta {status} while {doing}: {err.get('message') or raw[:200]!r}"
                               + (" — the token was revoked or expired" if err.get("code") == 190 else ""))
        return data

    def _upload(self, url: str, video: Path, token: str, doing: str) -> dict:
        size = video.stat().st_size
        with video.open("rb") as fh:
            return self._call("POST", url, headers={"Authorization": f"OAuth {token}", "offset": "0",
                                                   "file_size": str(size), "Content-Length": str(size)},
                              body=fh, doing=doing)


    def _metrics(self, path: str, metric: str) -> dict:
        cfg = self._cfg()
        data = self._call("GET", f"{GRAPH}/{cfg['graph_version']}/{path}",
                          {"metric": metric, "access_token": cfg["page_access_token"]},
                          doing=f"reading insights for {path}")
        return {m["name"]: (m.get("values") or [{}])[0].get("value") for m in data.get("data", [])}

    def _comments(self, obj: str, fields: str, text: str, at: str, limit: int) -> list[dict]:
        cfg = self._cfg()
        data = self._call("GET", f"{GRAPH}/{cfg['graph_version']}/{obj}/comments",
                          {"fields": fields, "limit": limit, "access_token": cfg["page_access_token"]},
                          doing=f"reading comments on {obj}")
        return [{"text": c.get(text, ""), "at": c.get(at)} for c in data.get("data", [])]


class InstagramReels(_Graph):
    def insights(self, ids: list[str]) -> dict[str, dict]:
        out = {}
        for i in ids:
            m = self._metrics(f"{i}/insights", "views,likes,comments,shares,saved")
            out[i] = {"views": m.get("views"), "likes": m.get("likes"), "comments": m.get("comments"),
                      "shares": m.get("shares"), "saved": m.get("saved")}
        return out

    def comments(self, post_id: str, limit: int = 50) -> list[dict]:
        return self._comments(post_id, "id,text,timestamp", "text", "timestamp", limit)

    def publish(self, video: Path, meta: dict) -> str:
        cfg, video = self._cfg(), Path(video)
        ver, token, ig = cfg["graph_version"], cfg["page_access_token"], cfg["ig_user_id"]
        container = self._call("POST", f"{GRAPH}/{ver}/{ig}/media",
                               {"media_type": "REELS", "upload_type": "resumable",
                                "caption": meta["caption"], "share_to_feed": "true", "access_token": token},
                               doing="creating the Reels container")["id"]
        self._upload(f"{RUPLOAD}/ig-api-upload/{ver}/{container}", video, token, "uploading the Reel")
        for _ in range(self.poll_limit):
            code = self._call("GET", f"{GRAPH}/{ver}/{container}",
                              {"fields": "status_code", "access_token": token},
                              doing="reading the container status").get("status_code")
            if code == "FINISHED":
                break
            if code in ("ERROR", "EXPIRED"):
                raise PublishError(f"Instagram processing ended {code} for container {container}")
            time.sleep(self.poll_seconds)
        else:
            raise PublishError(f"Instagram still processing container {container} — run publish again")
        return self._call("POST", f"{GRAPH}/{ver}/{ig}/media_publish",
                          {"creation_id": container, "access_token": token}, doing="publishing the Reel")["id"]


class FacebookReels(_Graph):
    def insights(self, ids: list[str]) -> dict[str, dict]:
        return {i: {"views": self._metrics(f"{i}/video_insights", "fb_reels_total_plays").get("fb_reels_total_plays")}
                for i in ids}

    def comments(self, post_id: str, limit: int = 50) -> list[dict]:
        return self._comments(post_id, "message,created_time", "message", "created_time", limit)

    def publish(self, video: Path, meta: dict) -> str:
        cfg, video = self._cfg(), Path(video)
        ver, token, page = cfg["graph_version"], cfg["page_access_token"], cfg["page_id"]
        vid = self._call("POST", f"{GRAPH}/{ver}/{page}/video_reels",
                         {"upload_phase": "start", "access_token": token},
                         doing="starting the Reel upload")["video_id"]
        self._upload(f"{RUPLOAD}/video-upload/{ver}/{vid}", video, token, "uploading the Reel")
        done = self._call("POST", f"{GRAPH}/{ver}/{page}/video_reels",
                          {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                           "description": meta["caption"], "access_token": token},
                          doing="publishing the Reel")
        if not done.get("success"):
            raise PublishError(f"Facebook did not confirm the Reel {vid}: {done}")
        return vid
