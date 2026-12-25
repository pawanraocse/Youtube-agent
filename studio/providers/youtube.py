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
token in `data/youtube/token.json`. The full checklist is in
`.claude/skills/studio-publish/SKILL.md`.

A thumbnail is not part of the upload: YouTube takes one only once the video has finished
processing, so `studio youtube-check` sets it, and reads back what YouTube holds.
"""

from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import BinaryIO, Callable

TOKEN_URL = "https://oauth2.googleapis.com/token"
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
UPLOAD_URL = ("https://www.googleapis.com/upload/youtube/v3/videos"
              "?uploadType=resumable&part=snippet,status")
#: upload to publish; readonly so `studio doctor --live` can read the channel (channels.list
#: refuses an upload-only token); force-ssl for the caption track and the series playlist, which
#: accept no narrower scope; yt-analytics.readonly for watch time and the retention curve. A
#: token made before a scope was added must be re-consented (`studio youtube-auth`).
SCOPE = ("https://www.googleapis.com/auth/youtube.upload "
         "https://www.googleapis.com/auth/youtube.readonly "
         "https://www.googleapis.com/auth/youtube.force-ssl "
         "https://www.googleapis.com/auth/yt-analytics.readonly")
CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true"
STATS_URL = "https://www.googleapis.com/youtube/v3/videos?part=statistics&id="
#: The readback: what YouTube holds for an uploaded video. processingDetails is owner-only.
READBACK_URL = ("https://www.googleapis.com/youtube/v3/videos"
                "?part=snippet,status,contentDetails,processingDetails&id=")
#: thumbnails.set, a media upload; youtube.upload is one of the scopes it accepts.
THUMBNAIL_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set?uploadType=media&videoId="
CAPTIONS_URL = "https://www.googleapis.com/upload/youtube/v3/captions?uploadType=multipart&part=snippet"
PLAYLISTS_URL = "https://www.googleapis.com/youtube/v3/playlists"
PLAYLIST_ITEMS_URL = "https://www.googleapis.com/youtube/v3/playlistItems?part=snippet"
ANALYTICS_URL = "https://youtubeanalytics.googleapis.com/v2/reports"
#: Per-video totals from YouTube Analytics. Impressions and click-through rate are not in the
#: API; they are read in YouTube Studio.
ANALYTICS_METRICS = ("views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                     "subscribersGained,likes,shares")
#: Kept under the 2 MiB YouTube allows for the Movies category, the strictest one.
THUMBNAIL_MAX_BYTES = 2 * 1024 * 1024
COMMENTS_URL = ("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&order=time"
                "&textFormat=plainText")

#: (method, url, headers, body) -> (status, headers, body). Injected in tests.
#: The body is bytes, or an open binary file for the upload, which urllib streams by Content-Length.
Transport = Callable[[str, str, dict, bytes | BinaryIO | None], tuple[int, dict, bytes]]


class PublishError(RuntimeError):
    pass


def urllib_transport(method: str, url: str, headers: dict, body: bytes | BinaryIO | None) -> tuple[int, dict, bytes]:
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

    # -- read (0.5: the live readiness check; a GET, never an upload) --------
    def channel_title(self) -> str:
        token = self._access_token()
        status, _, raw = self.transport("GET", CHANNELS_URL, {"Authorization": f"Bearer {token}"}, None)
        if status == 403:
            raise PublishError(f"YouTube 403 while reading the channel: the token lacks the read scope — "
                               f"run `studio youtube-auth` again to grant it. {raw[:200]!r}")
        self._raise_for(status, raw, "reading the channel")
        items = json.loads(raw).get("items", [])
        if not items:
            raise PublishError("the token reads no channel — sign in with the Google account that owns it")
        return items[0]["snippet"]["title"]

    def statistics(self, video_ids: list[str]) -> dict[str, dict]:
        """videos.list statistics for up to 50 ids: {id: {viewCount, likeCount, ...}}."""
        if not video_ids:
            return {}
        token = self._access_token()
        url = STATS_URL + urllib.parse.quote(",".join(video_ids[:50]))
        status, _, raw = self.transport("GET", url, {"Authorization": f"Bearer {token}"}, None)
        self._raise_for(status, raw, "reading video statistics")
        return {i["id"]: i.get("statistics", {}) for i in json.loads(raw).get("items", [])}

    def insights(self, video_ids: list[str]) -> dict[str, dict]:
        """The same shape every publisher returns for `studio metrics`."""
        out = {}
        for i in range(0, len(video_ids), 50):
            for vid, s in self.statistics(video_ids[i:i + 50]).items():
                out[vid] = {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)),
                            "comments": int(s.get("commentCount", 0))}
        return out

    def comments(self, video_id: str, limit: int = 50) -> list[dict]:
        """Newest top-level comments, for the analyst to read. Never answered automatically."""
        token = self._access_token()
        url = f"{COMMENTS_URL}&maxResults={min(limit, 100)}&videoId={urllib.parse.quote(video_id)}"
        status, _, raw = self.transport("GET", url, {"Authorization": f"Bearer {token}"}, None)
        self._raise_for(status, raw, "reading comments")
        return [{"text": s.get("textOriginal", ""), "at": s.get("publishedAt")}
                for s in (i["snippet"]["topLevelComment"]["snippet"] for i in json.loads(raw).get("items", []))]

    def readback(self, video_ids: list[str]) -> dict[str, dict]:
        """What YouTube holds for each video: {id: the videos.list item}. An id YouTube does not
        return (deleted, or another channel's) is missing from the result."""
        if not video_ids:
            return {}
        token = self._access_token()
        url = READBACK_URL + urllib.parse.quote(",".join(video_ids[:50]))
        status, _, raw = self.transport("GET", url, {"Authorization": f"Bearer {token}"}, None)
        self._raise_for(status, raw, "reading the uploaded videos back")
        return {i["id"]: i for i in json.loads(raw).get("items", [])}

    def set_thumbnail(self, video_id: str, image: Path) -> dict:
        """thumbnails.set. Call only once processingDetails.processingStatus is `succeeded`.
        A channel without phone verification is refused custom thumbnails (403)."""
        image = Path(image)
        size = image.stat().st_size
        if size > THUMBNAIL_MAX_BYTES:
            raise PublishError(f"{image} is {size} bytes; keep a thumbnail under {THUMBNAIL_MAX_BYTES}")
        kind = "image/png" if image.suffix.lower() == ".png" else "image/jpeg"
        token = self._access_token()
        status, _, raw = self.transport(
            "POST", THUMBNAIL_URL + urllib.parse.quote(video_id),
            {"Authorization": f"Bearer {token}", "Content-Type": kind, "Content-Length": str(size)},
            image.read_bytes())
        if status == 403:
            raise PublishError("YouTube 403 while setting the thumbnail: custom thumbnails need a channel "
                               "verified by phone (youtube.com/verify), or the daily thumbnail limit was "
                               f"reached. {raw[:200]!r}")
        self._raise_for(status, raw, "setting the thumbnail")
        return json.loads(raw or b"{}")

    def _call(self, method: str, url: str, body: dict | None, doing: str) -> dict:
        token = self._access_token()
        headers = {"Authorization": f"Bearer {token}"}
        if body is not None:
            headers["Content-Type"] = "application/json; charset=UTF-8"
        status, _, raw = self.transport(method, url, headers, json.dumps(body).encode() if body is not None else None)
        if status == 403:
            raise PublishError(f"YouTube 403 while {doing}: the token lacks the scope, or quota is spent — "
                               f"run `studio youtube-auth` again to grant every scope. {raw[:200]!r}")
        self._raise_for(status, raw, doing)
        return json.loads(raw or b"{}")

    def add_captions(self, video_id: str, srt: str, language: str, name: str) -> str:
        """captions.insert: a caption track YouTube indexes for search and can auto-translate.
        Returns the track id."""
        token = self._access_token()
        boundary = "studio-caption-boundary"
        meta = {"snippet": {"videoId": video_id, "language": language, "name": name[:150], "isDraft": False}}
        body = (f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n{json.dumps(meta)}\r\n"
                f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n{srt}\r\n--{boundary}--\r\n").encode()
        status, _, raw = self.transport("POST", CAPTIONS_URL,
                                        {"Authorization": f"Bearer {token}",
                                         "Content-Type": f"multipart/related; boundary={boundary}",
                                         "Content-Length": str(len(body))}, body)
        if status == 403:
            raise PublishError("YouTube 403 while adding captions: the token lacks youtube.force-ssl — run "
                               f"`studio youtube-auth` again. {raw[:200]!r}")
        self._raise_for(status, raw, "adding the caption track")
        return json.loads(raw).get("id", "")

    def playlist(self, title: str, privacy: str, known: dict[str, str]) -> str:
        """The id of the playlist titled `title`: from `known` (the channel's record), else created."""
        if title in known:
            return known[title]
        made = self._call("POST", PLAYLISTS_URL + "?part=snippet,status",
                          {"snippet": {"title": title[:150]}, "status": {"privacyStatus": privacy}},
                          "creating a playlist")
        return made["id"]

    def add_to_playlist(self, playlist_id: str, video_id: str) -> str:
        made = self._call("POST", PLAYLIST_ITEMS_URL,
                          {"snippet": {"playlistId": playlist_id,
                                       "resourceId": {"kind": "youtube#video", "videoId": video_id}}},
                          "adding the video to its playlist")
        return made.get("id", "")

    def _report(self, params: dict) -> list[dict]:
        rows = self._call("GET", ANALYTICS_URL + "?" + urllib.parse.urlencode({"ids": "channel==MINE", **params}),
                          None, "reading YouTube Analytics")
        names = [h["name"] for h in rows.get("columnHeaders", [])]
        return [dict(zip(names, r)) for r in rows.get("rows", [])]

    def analytics(self, video_ids: list[str], start: str, end: str) -> dict[str, dict]:
        """Per-video totals between two dates (YYYY-MM-DD): {id: {views, averageViewPercentage, ...}}."""
        if not video_ids:
            return {}
        rows = self._report({"startDate": start, "endDate": end, "metrics": ANALYTICS_METRICS,
                             "dimensions": "video", "filters": "video==" + ",".join(video_ids[:200])})
        return {r.pop("video"): r for r in rows}

    def retention(self, video_id: str, start: str, end: str) -> list[tuple[float, float]]:
        """The audience-retention curve of one video (the API takes one per query):
        [(elapsedVideoTimeRatio, audienceWatchRatio)]."""
        rows = self._report({"startDate": start, "endDate": end, "dimensions": "elapsedVideoTimeRatio",
                             "metrics": "audienceWatchRatio,relativeRetentionPerformance",
                             "filters": f"video=={video_id}"})
        return [(float(r["elapsedVideoTimeRatio"]), float(r["audienceWatchRatio"])) for r in rows]

    # -- upload -------------------------------------------------------------
    def publish(self, video: Path, meta: dict) -> str:
        """Upload `video` through one resumable session and return its video id.

        DEBT-008: the session URI is written to `<video>.yt-session.json` before any byte is
        sent. A retry asks that session how far it got (`bytes */size`) and either takes the
        finished video's id or sends only the missing bytes, so a lost response never makes a
        second copy. The file is streamed from disk, never read into memory."""
        video = Path(video)
        if not video.exists():
            raise PublishError(f"nothing to upload: {video} is missing")
        token = self._access_token()
        size = video.stat().st_size
        sidecar = video.with_name(video.name + ".yt-session.json")
        location, offset = None, 0
        if sidecar.exists():
            saved = json.loads(sidecar.read_text())
            if saved.get("size") == size:
                location = saved["location"]
                vid, offset = self._query(location, size, token, sidecar)
                if vid:
                    sidecar.unlink(missing_ok=True)
                    return vid
            else:  # the master was re-rendered: the old session holds a different file
                sidecar.unlink(missing_ok=True)
        if location is None:
            location = self._open_session(token, size, meta)
            sidecar.write_text(json.dumps({"location": location, "size": size, "title": meta["title"],
                                           "opened_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}))
        headers = {"Authorization": f"Bearer {token}", "Content-Type": "video/mp4",
                   "Content-Length": str(size - offset)}
        if offset:
            headers["Content-Range"] = f"bytes {offset}-{size - 1}/{size}"
        with video.open("rb") as fh:
            fh.seek(offset)
            status, _, raw = self.transport("PUT", location, headers, fh)
        if status == 308:
            raise PublishError("YouTube kept the upload open (308) — run publish again to send the rest")
        self._raise_for(status, raw, "uploading the file")
        vid = json.loads(raw).get("id")
        if not vid:
            raise PublishError(f"upload returned no video id: {raw[:200]!r}")
        sidecar.unlink(missing_ok=True)
        return vid

    def _open_session(self, token: str, size: int, meta: dict) -> str:
        resource = {
            "snippet": {"title": meta["title"][:100], "description": meta.get("description", "")[:5000],
                        "tags": meta.get("tags", []), "categoryId": meta.get("category_id", "27")},
            "status": {"privacyStatus": meta.get("privacy", self.privacy),
                       # The channel's declaration (`audience: kids`); YouTube requires one on every upload.
                       "selfDeclaredMadeForKids": bool(meta.get("made_for_kids", False)),
                       "containsSyntheticMedia": bool(meta.get("synthetic", True))},
        }
        if meta.get("publish_at"):   # YouTube publishes it then; until then it must be private
            resource["status"].update(privacyStatus="private", publishAt=meta["publish_at"])
        if meta.get("language"):   # the title and description's language, and the spoken one
            resource["snippet"]["defaultLanguage"] = resource["snippet"]["defaultAudioLanguage"] = meta["language"]
        status, headers, raw = self.transport(
            "POST", UPLOAD_URL,
            {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8",
             "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
            json.dumps(resource).encode())
        self._raise_for(status, raw, "opening the upload session")
        location = {k.lower(): v for k, v in headers.items()}.get("location")
        if not location:
            raise PublishError("YouTube opened no upload session (no Location header)")
        return location

    def _query(self, location: str, size: int, token: str, sidecar: Path) -> tuple[str | None, int]:
        """Ask an open session how far it got. Returns (video id, 0) when it finished, or
        (None, next byte) when it is still open. Anything else raises and keeps the sidecar,
        because only a definite answer may lead to another upload."""
        status, headers, raw = self.transport(
            "PUT", location, {"Authorization": f"Bearer {token}", "Content-Range": f"bytes */{size}",
                              "Content-Length": "0"}, b"")
        if status in (200, 201):
            vid = json.loads(raw).get("id")
            if vid:
                return vid, 0
            raise PublishError(f"the earlier session finished but named no video id: {raw[:200]!r}")
        if status == 308:
            rng = {k.lower(): v for k, v in headers.items()}.get("range", "")
            return None, (int(rng.rsplit("-", 1)[1]) + 1 if rng.startswith("bytes=") else 0)
        if status in (404, 410):
            # The session expired (Google keeps one for about a week). Whether its upload
            # completed first cannot be asked any more, so a person decides.
            saved = json.loads(sidecar.read_text())
            raise PublishError(
                f"the upload session opened {saved.get('opened_at', '?')} has expired, and whether it "
                f"finished is unknown. Look in YouTube Studio for a video titled {saved.get('title')!r}; "
                f"if there is none, delete {sidecar} and publish again")
        self._raise_for(status, raw, "asking the earlier upload session how far it got")
        raise PublishError(f"unexpected {status} from the upload session")  # _raise_for returns on 2xx only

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
