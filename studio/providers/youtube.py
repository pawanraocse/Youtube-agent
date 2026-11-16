"""YouTubePublish (REQ-039, LLD §2.9). YouTube Data API v3, standard library only.

The constitution forbids an HTTP client dependency, and the API needs only three
calls: refresh an OAuth token, open a resumable upload session, and PUT the file.
Every upload is `unlisted` unless the caller says otherwise and always declares
synthetic media (REQ-036), because every frame and every voice here is generated.

Idempotency is not this class's job: `pipeline.b11_distribute` checks the `posts`
table on `(episode, platform, asset_sha)` before calling `publish`, and records
the id only after this method returns one.

One-time setup (the operator, not the agent): create an OAuth client of type
"Desktop app" in Google Cloud, save it as `data/youtube/client_secret.json`, then
run `studio youtube-auth`, which opens the consent page and stores the refresh
token in `data/youtube/token.json`.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Callable

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
UPLOAD_URL = ("https://www.googleapis.com/upload/youtube/v3/videos"
              "?uploadType=resumable&part=snippet,status")
SCOPE = "https://www.googleapis.com/auth/youtube.upload"

#: (method, url, headers, body) -> (status, headers, body). Injected in tests.
Transport = Callable[[str, str, dict, bytes | None], tuple[int, dict, bytes]]


class PublishError(RuntimeError):
    pass


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None) -> tuple[int, dict, bytes]:
    req = urllib.request.Request(url, data=body, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), e.read()


class YouTubePublish:
    def __init__(self, client_secrets: Path, token_store: Path, *, privacy: str = "unlisted",
                 transport: Transport = urllib_transport) -> None:
        self.client_secrets, self.token_store = Path(client_secrets), Path(token_store)
        self.privacy, self.transport = privacy, transport

    # -- auth ---------------------------------------------------------------
    def _client(self) -> dict:
        if not self.client_secrets.exists():
            raise PublishError(f"no OAuth client at {self.client_secrets} — create a Desktop-app "
                               "client in Google Cloud and save its JSON there")
        d = json.loads(self.client_secrets.read_text())
        return d.get("installed") or d.get("web") or d

    def _access_token(self) -> str:
        if not self.token_store.exists():
            raise PublishError(f"no refresh token at {self.token_store} — run `studio youtube-auth`")
        tok = json.loads(self.token_store.read_text())
        if tok.get("access_token") and tok.get("expires_at", 0) > time.time() + 60:
            return tok["access_token"]
        c = self._client()
        body = urllib.parse.urlencode({"client_id": c["client_id"], "client_secret": c["client_secret"],
                                       "refresh_token": tok["refresh_token"],
                                       "grant_type": "refresh_token"}).encode()
        status, _, raw = self.transport("POST", TOKEN_URL,
                                        {"Content-Type": "application/x-www-form-urlencoded"}, body)
        if status != 200:
            raise PublishError(f"token refresh failed ({status}): {raw[:200]!r}")
        fresh = json.loads(raw)
        tok.update(access_token=fresh["access_token"], expires_at=time.time() + fresh.get("expires_in", 3600))
        self.token_store.write_text(json.dumps(tok))
        return tok["access_token"]

    # -- upload -------------------------------------------------------------
    def publish(self, video: Path, meta: dict) -> str:
        if not Path(video).exists():
            raise PublishError(f"nothing to upload: {video} is missing")
        token = self._access_token()
        resource = {
            "snippet": {"title": meta["title"][:100], "description": meta.get("description", "")[:5000],
                        "tags": meta.get("tags", [])[:30], "categoryId": meta.get("category_id", "27")},
            "status": {"privacyStatus": meta.get("privacy", self.privacy),
                       "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(meta.get("synthetic", True))},
        }
        size = Path(video).stat().st_size
        status, headers, raw = self.transport(
            "POST", UPLOAD_URL,
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
             "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
            json.dumps(resource).encode())
        self._raise_for(status, raw, "opening the upload session")
        location = {k.lower(): v for k, v in headers.items()}.get("location")
        if not location:
            raise PublishError("YouTube opened no upload session (no Location header)")
        status, _, raw = self.transport("PUT", location, {"Content-Type": "video/mp4",
                                                          "Content-Length": str(size)},
                                        Path(video).read_bytes())
        self._raise_for(status, raw, "uploading the file")
        vid = json.loads(raw).get("id")
        if not vid:
            raise PublishError(f"upload returned no video id: {raw[:200]!r}")
        return vid

    @staticmethod
    def _raise_for(status: int, raw: bytes, doing: str) -> None:
        if status in (200, 201):
            return
        cause = {401: "auth expired or revoked", 403: "quota exceeded or channel not permitted"}.get(
            status, "server error — resume later; the posts table prevents a duplicate")
        raise PublishError(f"YouTube {status} while {doing}: {cause}. {raw[:200]!r}")


def consent_url(client: dict, redirect_uri: str) -> str:
    return AUTH_URL + "?" + urllib.parse.urlencode({
        "client_id": client["client_id"], "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent"})


def exchange_code(client: dict, code: str, redirect_uri: str,
                  transport: Transport = urllib_transport) -> dict:
    body = urllib.parse.urlencode({"code": code, "client_id": client["client_id"],
                                   "client_secret": client["client_secret"],
                                   "redirect_uri": redirect_uri, "grant_type": "authorization_code"}).encode()
    status, _, raw = transport("POST", TOKEN_URL, {"Content-Type": "application/x-www-form-urlencoded"}, body)
    if status != 200:
        raise PublishError(f"code exchange failed ({status}): {raw[:200]!r}")
    tok = json.loads(raw)
    if "refresh_token" not in tok:
        raise PublishError("Google returned no refresh token — revoke the app's access and retry")
    return {"refresh_token": tok["refresh_token"], "access_token": tok["access_token"],
            "expires_at": time.time() + tok.get("expires_in", 3600)}
