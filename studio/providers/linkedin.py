"""LinkedIn video posts through the Videos and Posts APIs, standard library only.

Endpoints as documented by LinkedIn, read 2026-11-18
(learn.microsoft.com/linkedin/marketing/community-management/shares/videos-api and
posts-api): initializeUpload -> upload parts, each returning an ETag; finalizeUpload;
GET the video until AVAILABLE; POST /rest/posts, whose id comes back in `x-restli-id`.

Reading back (studio metrics): GET /rest/socialActions/{urn} gives likesSummary and
commentsSummary; GET /rest/socialActions/{urn}/comments gives the comments. Video view
counts are not read here.

One-time setup (the operator): `data/linkedin/token.json` holding access_token,
expires_at (epoch seconds), author (urn:li:person:... or urn:li:organization:...) and
optionally version (YYYYMM). Programmatic refresh is for approved partners only, so an
expired token fails here with a message to re-consent; it lasts sixty days.
"""

from __future__ import annotations

import json
import time
import urllib.parse
from pathlib import Path

from studio.providers.youtube import PublishError, Transport, urllib_transport

API = "https://api.linkedin.com/rest"


class LinkedInPublish:
    def __init__(self, token_store: Path, *, transport: Transport = urllib_transport,
                 poll_seconds: float = 5.0, poll_limit: int = 120) -> None:
        self.token_store, self.transport = Path(token_store), transport
        self.poll_seconds, self.poll_limit = poll_seconds, poll_limit

    def _cfg(self) -> dict:
        if not self.token_store.exists():
            raise PublishError(f"no LinkedIn token at {self.token_store} (AUTONOMY-PLAN S-5)")
        cfg = json.loads(self.token_store.read_text())
        if cfg.get("expires_at", 0) < time.time() + 60:
            raise PublishError("the LinkedIn token has expired — re-consent and rewrite "
                               f"{self.token_store} (tokens last 60 days)")
        return cfg

    def _call(self, method: str, url: str, cfg: dict, payload: dict | None, doing: str) -> tuple[dict, dict]:
        headers = {"Authorization": f"Bearer {cfg['access_token']}",
                   "Linkedin-Version": str(cfg.get("version", "202510")),
                   "X-Restli-Protocol-Version": "2.0.0", "Content-Type": "application/json"}
        status, hdrs, raw = self.transport(method, url, headers,
                                           json.dumps(payload).encode() if payload is not None else None)
        if status not in (200, 201):
            raise PublishError(f"LinkedIn {status} while {doing}: {raw[:200]!r}")
        return (json.loads(raw) if raw else {}), {k.lower(): v for k, v in hdrs.items()}

    def publish(self, video: Path, meta: dict) -> str:
        cfg, video = self._cfg(), Path(video)
        size = video.stat().st_size
        init, _ = self._call("POST", f"{API}/videos?action=initializeUpload", cfg,
                             {"initializeUploadRequest": {"owner": cfg["author"], "fileSizeBytes": size,
                                                          "uploadCaptions": False, "uploadThumbnail": False}},
                             "opening the upload")
        value = init["value"]
        etags = []
        with video.open("rb") as fh:
            for part in value["uploadInstructions"]:
                fh.seek(part["firstByte"])
                chunk = fh.read(part["lastByte"] - part["firstByte"] + 1)
                status, hdrs, raw = self.transport("PUT", part["uploadUrl"],
                                                   {"Content-Type": "application/octet-stream"}, chunk)
                etag = {k.lower(): v for k, v in hdrs.items()}.get("etag")
                if status not in (200, 201) or not etag:
                    raise PublishError(f"LinkedIn {status} uploading bytes {part['firstByte']}-: {raw[:200]!r}")
                etags.append(etag)
        urn = value["video"]
        self._call("POST", f"{API}/videos?action=finalizeUpload", cfg,
                   {"finalizeUploadRequest": {"video": urn, "uploadToken": value.get("uploadToken", ""),
                                              "uploadedPartIds": etags}}, "finalising the upload")
        for _ in range(self.poll_limit):
            got, _ = self._call("GET", f"{API}/videos/{urllib.parse.quote(urn, safe='')}", cfg, None,
                                "reading the video status")
            if got.get("status") == "AVAILABLE":
                break
            if got.get("status") == "PROCESSING_FAILED":
                raise PublishError(f"LinkedIn could not process {urn}")
            time.sleep(self.poll_seconds)
        else:
            raise PublishError(f"LinkedIn still processing {urn}")
        _, hdrs = self._call("POST", f"{API}/posts", cfg, {
            "author": cfg["author"], "commentary": meta["caption"][:3000], "visibility": "PUBLIC",
            "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [],
                             "thirdPartyDistributionChannels": []},
            "content": {"media": {"id": urn, "title": meta["title"][:200]}},
            "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False}, "creating the post")
        post = hdrs.get("x-restli-id")
        if not post:
            raise PublishError("LinkedIn created no post id (no x-restli-id header)")
        return post

    def insights(self, ids: list[str]) -> dict[str, dict]:
        cfg, out = self._cfg(), {}
        for urn in ids:
            data, _ = self._call("GET", f"{API}/socialActions/{urllib.parse.quote(urn, safe='')}", cfg, None,
                                 f"reading activity on {urn}")
            out[urn] = {"views": None, "likes": (data.get("likesSummary") or {}).get("totalLikes"),
                        "comments": (data.get("commentsSummary") or {}).get("totalFirstLevelComments")}
        return out

    def comments(self, post_id: str, limit: int = 50) -> list[dict]:
        data, _ = self._call("GET", f"{API}/socialActions/{urllib.parse.quote(post_id, safe='')}/comments"
                                    f"?count={limit}", self._cfg(), None, f"reading comments on {post_id}")
        return [{"text": (c.get("message") or {}).get("text", ""), "at": (c.get("created") or {}).get("time")}
                for c in data.get("elements", [])]
