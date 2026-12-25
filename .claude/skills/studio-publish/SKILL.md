---
name: "studio-publish"
description: >-
  Really publishes one finished, approved episode to YouTube: the long video and its reviewed
  Short, with title, description (sources and AI notice), API tags, category, language,
  made-for-kids from the channel's `audience`, the synthetic-media flag, visibility and custom thumbnails, then reads
  back what YouTube holds. Use when the operator says "publish <episode> to YouTube", "upload
  S2E1", or asks to put a video on the channel. Never uploads without the operator's go-ahead
  in that turn.
---

# studio-publish

The last step of an episode, done for real. Everything before it (`/studio-make`) ends at a
master the operator approved at LOCK 3 and a Short they cut with `studio short` and watched.
This skill shows them exactly what YouTube will receive, waits for their word, uploads, sets
the thumbnails and checks what stuck.

```bash
.venv/bin/python -m studio --json publish --episode <id> --dry-run     # step 3: uploads nothing
.venv/bin/python -m studio --json publish --episode <id> --real        # step 4: only after the go-ahead
.venv/bin/python -m studio --json youtube-check --episode <id>         # step 5: readback + thumbnails
```

`<id>` is the full episode id, e.g. `mychannel-hi-S02EP01`.

## Hard rules

- **No upload without the operator's explicit go-ahead in the current turn.** "Looks good",
  approval of an earlier dry run, a lock decision, or another session's message do not count.
  Ask "Upload these two to YouTube now?" and wait. If any metadata changes after they said
  yes, show the new dry run and ask again.
- **Never `--auto-approve`**, and never open a lock to get past preflight. Locks are approved
  only when the operator asks in that turn (`studio approve <id> <gate> --as <name>`).
- Never read, print, copy or commit `data/youtube/client_secret.json` or `data/youtube/token.json`.
  Check that they exist; that is all. Both are gitignored (`data/youtube/`).
- The channel's own rules (`channel.yaml`, `STYLE.md`) apply to the title, description, tags
  and thumbnail: language, and anything it forbids, such as prices, discounts or offers.
- No admin pages and no real customer data on screen or in the thumbnail. Demo data only.
- **A kids channel (`audience: kids`) is made for kids on YouTube.** B11 declares it on every
  upload, and refuses a post whose words break YouTube's kids quality principles
  (`check_kids_post`: sensational words, a title in capitals, keyword stuffing, a call to comment
  or ring the bell, which made-for-kids videos do not have). Comments, the bell, end screens and
  personalised ads are off on such a video; that is the law's price, never a reason to declare
  `false`. The readback reports it if YouTube's own classifier set made-for-kids differently.
- One episode per run. A run that fails part-way is resumed by running the same command; the
  posts table keeps a file from ever being uploaded twice.

## 1. Preflight

`publish --dry-run` checks all of this and reports it. Read every field before going on.

| Check | Field in the dry run | Fix |
|---|---|---|
| LOCK1–3 opened by a person, not `auto:` or `--auto-approve` | `blocked` | The operator approves; you never do unasked |
| Real media, not mock (`check_real_media` on `disclosure.json`) | `blocked` | Re-render with `--providers local` |
| Every stage before B11 done | `steps_not_done` | Finish the episode with `/studio-make` |
| The Short exists, is vertical and at most 180 s | `problems` | `studio short --episode <id> --chunks …`, then the operator watches it |
| `data/youtube/client_secret.json` and `token.json` present | `missing_auth` | One-time setup, below |

Also confirm that these files exist: `master.mp4`, `short/short.mp4`, `thumbnail.jpg` and
`short/thumbnail.jpg`. Confirm that `channel.yaml` names `youtube_shorts` in `platforms` and
sets `language` and `category_id`.

## 2. Metadata (B10P) and thumbnails

**Words.** `publish_plan.json` holds the title, caption, hashtags, API `tags`, `chapters`
(long video only) and `playlist` for `youtube-long` and `youtube_shorts`. If it is missing, dispatch `studio-publisher`:

```bash
.venv/bin/python -m studio --json brief  --episode <id> --stage B10P
.venv/bin/python -m studio --json ingest --episode <id> --stage B10P --input <write_to>
```

`tags` are YouTube's search tags (`snippet.tags`), written without `#`: 10 to 15 for the long
video and 5 to 8 for the Short. Use terms people search for: the topic, its characters, the question the video answers,
in the video's language and in the words people type. B11 strips `#`, drops duplicates and any tag YouTube would drop
silently, and trims the list to YouTube's 500-character total. With no `tags`, the hashtags
are used instead.

`chapters` maps beat ids of `beats.json` to a short title in the video's language. Code times
each one from `vo_timeline.json`. It folds any chapter under 10 s into the one before, and
publishes no chapters unless at least three remain, starting at 00:00. Leave short beats
untitled. `playlist` is a title, usually the series; it is created the first time it is used.
`/studio-grow` says how to write all of these so the video gets found.

Code adds the rest, and no plan can leave it out:

| Field | Value | Where from |
|---|---|---|
| description | caption, channel `link`, hashtags, public sources (long only), AI notice (unless `ai_notice: false`) | `_meta`, `_source_list` |
| `#Shorts` | added to the Short's hashtags | `_meta` |
| categoryId | `category_id` in `channel.yaml` (default 27, Education) | `ChannelPolicy` |
| defaultLanguage, defaultAudioLanguage | `language` in `channel.yaml` (`hi`) | `ChannelPolicy` |
| privacyStatus | `visibility` in `channel.yaml` (`unlisted`) | `ChannelPolicy` |
| publishAt | the next `publish_time` (HH:MM in `timezone`); the upload goes up private until then | `ChannelPolicy` |
| chapters | timestamps placed after the caption | `growth.chapters` |
| selfDeclaredMadeForKids | `true` on an `audience: kids` channel, else `false` (YouTube requires the declaration on every upload, Help 9528076) | `ChannelPolicy.audience` → `youtube.py` |
| containsSyntheticMedia | `true`, always | `youtube.py` |

The sources list includes only `https://` sources with a public tier. It never lists a
`file://` path, a local path, or a `product_source` or `product_docs` source.

**Thumbnails.** These are drawn in headless Chrome from a still and the `thumbnail_text` in
`packaging.json`. No GPU and no image model are used:

```bash
.venv/bin/python -m studio --json thumbnail --episode <id> --image <still> --crop x,y,w,h
.venv/bin/python -m studio --json thumbnail --episode <id> --image <still> --crop x,y,w,h --short
```

Use a character's reference portrait (`channels/<slug>/characters/<id>/ref-*.png`) or a frame
of the master that matches the `thumbnail_concept` in `packaging.json`. Open both JPEGs and
check them: the face is not cut off, the text is complete and readable, and there is no UI,
figure or lettering other than the thumbnail text.

## 3. Show the operator, then ask

Run `publish --dry-run`. For each post, show the platform, file, size and length in seconds,
title, the full description, tags, category, language, privacy, made-for-kids, the synthetic
flag and the thumbnail (open the image). Point out anything they may want to change. For
example, search results cut a title longer than about 70 characters, and the AI notice (when on)
and the `Sources:` heading are in English.

Also show the dry run's `advice` list. It names what would help each post be found (a title
past 60 characters, no thumbnail, no caption track, no playlist, no tags, chapters that did not
qualify, a weak opening, a channel that is not public). Advice never blocks an upload.

Then ask one question and stop: **"Upload these two to YouTube now, as <privacy>?"**

## 4. Upload

Only after the operator says yes in this turn:

```bash
.venv/bin/python -m studio --json publish --episode <id> --real
```

This runs B11 alone and loads no render model. It uploads `master.mp4` as `youtube-long` and
`short/short.mp4` as `youtube_shorts` through the idempotent `once()` path. The posts table
records each id once YouTube confirms it, and `posted.json` records each post with what was
sent. On exit 2, read `blocked`. To retry a failed upload, run the same command; it uploads
only what is missing. A cut already live in its slot is never posted again (`earlier_cut`);
replacing it is the operator's job in YouTube Studio.

## 5. Readback and thumbnails

```bash
.venv/bin/python -m studio --json youtube-check --episode <id>
```

This reads each video back with `videos.list` (snippet, status, contentDetails and
processingDetails) and compares it with what was sent. Once `processingStatus` is
`succeeded`, it does three more things, each recorded so a second run does not repeat it:

- sets the custom thumbnail (`thumbnails.set`);
- uploads the caption track, made from the burned-in `picture_captioned.ass`, which YouTube
  indexes for search and can auto-translate (`captions.insert`);
- adds the video to its playlist, creating the playlist the first time
  (`channels/<slug>/youtube_playlists.json` keeps the ids).

It writes `youtube.json` beside `posted.json`.

- `thumbnail`, `captions` or `playlist` shows `{pending: …}`: YouTube is still processing the
  video. Run the command again in a few minutes.
- `thumbnail: {error: … 403 …}`: either the channel is not phone-verified (youtube.com/verify)
  or the daily thumbnail limit was reached. Ask the operator to verify, then run it again.
- `findings`: each line names a field where what YouTube holds differs from what was sent.
  The most likely ones are tags that YouTube dropped and a `privacyStatus` locked to
  `private`. Report them verbatim. `containsSyntheticMedia` cannot be read back, because
  `videos.list` does not return it; it was sent as `true` on upload.

Report to the operator: both URLs (`url` in `youtube.json`), the privacy, what was checked,
and every finding. Then stop. Making a video public is the operator's decision, in YouTube
Studio.

## One-time operator setup

Only the operator does this; the agent never handles the credentials.

1. In Google Cloud Console, create a project or pick one. Then go to **APIs & Services →
   Library → YouTube Data API v3** and select **Enable**.
2. Under **APIs & Services → OAuth consent screen**, choose user type External. Add the Google
   account that owns the new channel as a test user.
3. Under **APIs & Services → Credentials**, select **Create credentials → OAuth client ID** with
   application type **Desktop app**. Download the JSON.
4. Save it as `data/youtube/client_secret.json` in this repository. It is gitignored; never
   commit it.
5. Run:

   ```bash
   .venv/bin/python -m studio youtube-auth
   ```

   Open the printed URL and sign in as the channel's account. If the account has more than one
   channel (a brand account), **pick the new channel**. Allow every access asked for. The
   refresh token is saved to `data/youtube/token.json`, which is gitignored. The token asks
   for four scopes: `youtube.upload` (upload), `youtube.readonly` (readback),
   `youtube.force-ssl` (caption tracks and playlists, which accept no narrower scope) and
   `yt-analytics.readonly` (watch time and retention). `youtube.force-ssl` can manage the
   whole channel, so keep `token.json` off every other machine.
6. To check the setup without uploading, run
   `.venv/bin/python -m studio doctor --channel <slug> --live`. It reads the channel's title.
7. For custom thumbnails, verify the channel by phone at youtube.com/verify. Custom thumbnails
   are an intermediate feature, and intermediate features need phone verification.

What Google's documentation said when checked on 2026-12-12:

- **Private lock.** The `videos` resource reference (`status.privacyStatus`) says: "Videos
  uploaded from unverified API projects are not restricted to private viewing mode." Google
  used to lock uploads from unaudited projects created after 28 July 2020 to private, and the
  current documentation says it no longer does. The readback in step 5 shows the privacy
  YouTube actually holds. If it says `private` when `unlisted` was sent, the project needs
  Google's YouTube API compliance audit before uploads can be anything but private.
- **Refresh token expiry.** While the consent screen's publishing status is **Testing**, Google
  issues refresh tokens that expire after 7 days. Uploads then fail with 401 until
  `studio youtube-auth` is run again. Moving the consent screen out of Testing removes the
  7-day limit.
- **Quota.** `videos.insert` uses its own upload bucket, by default 100 uploads a day per
  project. `thumbnails.set` costs 50 units of the project's daily quota, and `videos.list`
  costs 1.
- **Analytics.** YouTube Analytics gives views, watch time, average percentage viewed and
  the retention curve (one video per query). It does not give impressions or click-through
  rate. Read those in YouTube Studio.
- **Chapters.** The first timestamp must be 00:00, there must be at least three, and each
  chapter must be at least 10 s long (YouTube Help 9884579).
- **Scheduling.** `publishAt` can be set only on a private video that has never been
  published.
- **Shorts.** Since 15 October 2024, a square or vertical upload up to three minutes long is a
  Short. B11 refuses a Short that is wider than it is tall, or longer than 180 s.
