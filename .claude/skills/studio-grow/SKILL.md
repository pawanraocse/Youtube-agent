---
name: "studio-grow"
description: >-
  Makes every video the studio publishes, on any channel, as findable and watchable as it can
  be, and makes the next one better from what viewers actually did: packaging (title,
  thumbnail and its variants), the opening seconds, chapters, tags, caption tracks, playlists,
  publish time, then the retention readback and the lessons loop. Use when the operator asks
  how to make videos go viral, get more views, or grow a channel, when packaging or a script
  is being written for a channel that publishes, and 48 hours and 7 days after each upload.
---

# studio-grow

No setting makes a video go viral. YouTube recommends a video to more people when the people
it was shown to **clicked it** and then **kept watching**. The title and the thumbnail earn the
click; the first seconds and the pacing keep the viewer. Both are learned, one video at a time,
from what the last videos did. This skill puts every lever the studio controls in place, and
then closes the loop.

| When | What | Where it lives |
|---|---|---|
| Packaging (B1) | Title, thumbnail text and concept, written knowing the last videos' lessons | `studio-writer`; B1 reads the viewer (`PERF`) lessons in `lessons.json` |
| Script (B3) | A hook in the first second, no greeting, a promise early, an open loop | `studio-writer`; `check_opening` (English and Hindi) |
| Thumbnails | One main and two variants for YouTube Studio's Test & Compare | `studio thumbnail --variant b` |
| Publish plan (B10P) | Title, caption, tags, chapters, playlist | `publish_plan.json` |
| Upload | Chapters, tags, category, language, schedule, captions, playlist | `/studio-publish` |
| 48 h and 7 days after | Retention curve, watch time; CTR read in Studio | `studio performance` |
| Lessons | 1 to 3 lessons per video, which the next briefs carry | `studio learn` |

## Rules that do not bend

- **Never mislead to get a click.** The title and thumbnail promise only what the video
  delivers in its first minute. YouTube's policies on misleading metadata and thumbnails apply,
  and viewers who feel tricked leave, which teaches YouTube to show the video to fewer people.
- **No engagement bait.** Never write "comment YES", "like if…", "tag a friend", fake urgency,
  or a question nobody needs to answer.
- The synthetic-media flag is always on (code adds it). The "Made with AI" description line is
  on unless the channel sets `ai_notice: false`.
- Never buy views, subscribers or comments, and never use anything that automates them.
- Channel rules still apply: whatever the channel's `channel.yaml` and `STYLE.md` forbid (for
  example prices, discounts, admin pages or real customer data) stays out of every field.

## 1. Packaging: earn the click (B1)

Packaging is written before the script, so the video is made to deliver it.

- **Title.** Lead with the viewer's problem or the surprising fact, in their words, using a
  specific detail (a number, a name, a deadline, a form). Keep the hook within the first 60
  characters, because search and phones cut there (`check_packaging` warns). One idea per
  title. Hype words are flagged.
- **Thumbnail.** One face with one readable emotion. At most three words (`thumbnail_text`),
  different from the title's words, so the two together say more. High contrast, legible at
  phone size, and no screen, form or small text. Render from a still, never from a model,
  which cannot be trusted to spell:

  ```bash
  .venv/bin/python -m studio --json thumbnail --episode <id> --image <still> --crop x,y,w,h
  .venv/bin/python -m studio --json thumbnail --episode <id> --image <other still> --crop … --variant b
  .venv/bin/python -m studio --json thumbnail --episode <id> --image <still> --text "<other words>" --variant c
  ```

  `thumbnail.jpg` is uploaded. After upload, the operator can run YouTube Studio's **Test &
  Compare** with `thumbnail-b.jpg` and `thumbnail-c.jpg`. The API cannot start that test.
- **Read the lessons first.** The B1 brief carries the channel's recent viewer lessons (`PERF`),
  the ones `studio learn` recorded from real viewers. Act on them.

## 2. The opening: keep the viewer (B3, B4S)

- **The first line is the hook, spoken within 1 s** (0.5 s on a Short). No logo, no title
  card, no music-only opening. `hook_findings` measures it from `vo_timeline.json`, and the
  dry run reports it.
- **No greeting** ("welcome back", "नमस्ते दोस्तों", "आज के वीडियो में"). `check_opening` blocks
  these at script ingest.
- **The promise is said within about 15 s** on a long video: what the viewer will know by the
  end.
- **Open a loop** the video closes late: a question asked early and answered near the end.
- **A visual change every few seconds** (the format's `mean_shot_seconds_max`), and a cut on
  every new idea.
- **Shorts.** The first frame already shows the subject, with the caption on screen. Cut every
  line that does not move the story. The last line leads back into the first, so a replay
  feels natural.

## 3. Publish: be found (B10P, B11)

The publisher (`studio-publisher`, or the operator) writes `publish_plan.json`:

| Field | Long video | Short |
|---|---|---|
| `title` | The packaging title | Shorter and blunter |
| `caption` | Two or three sentences: what the viewer learns | One line |
| `hashtags` | 3 to 5 | 2 to 3 (`#Shorts` is added) |
| `tags` | 10 to 15 search terms: the topic, its synonyms, the problem in the viewer's words, in the video's language and in the terms people type | 5 to 8 |
| `chapters` | Beat id → a 2-to-5-word title naming what the viewer gets there | none |
| `playlist` | The series title | e.g. "<Channel> Shorts" |

Then, in `channel.yaml`, once the channel is ready to be found:

```yaml
visibility: public        # unlisted and private videos are never recommended
publish_time: "19:00"     # when the channel's viewers are on; uploads go up private until then
timezone: Asia/Kolkata
language: hi              # defaultLanguage + defaultAudioLanguage, and the caption track's language
category_id: "27"
```

`/studio-publish` uploads. After processing, `youtube-check` adds the thumbnail, the caption
track (searchable and auto-translatable) and the playlist. The dry run's `advice` lists
whatever is still missing.

After a Short is live, the operator can link it to the long video in YouTube Studio ("Related
video"). The API cannot set that link.

## 4. After: learn from viewers (48 h and 7 days)

```bash
.venv/bin/python -m studio --json youtube-check --episode <id>   # still processing? captions and playlist set?
.venv/bin/python -m studio --json performance --episode <id>     # writes performance.json
```

`performance.json` holds, for each post:

- `totals`: views, watch minutes, average view duration and percentage, subscribers gained,
  likes and shares;
- `retention.kept_at_hook`: the share still watching at 30 s (long) or 3 s (Short);
- `retention.kept_at_end`: the share still watching at the end;
- `retention.drops`: the three steepest falls, each with the time and the words on screen.

**Click-through rate and impressions are not in the API.** Ask the operator to read
"Impressions click-through rate" from YouTube Studio → the video → Analytics → Reach, and give
it to you.

Then dispatch `studio-analyst` with `performance.json`, the CTR the operator gave, the script
and the packaging. It writes 1 to 3 lessons in this shape:

```json
{"worst": [{"where": "0:31", "problem": "15% left in 2 s while the section number was read out",
            "fix": "Say the rule in plain words first; put the section number on screen, not in the voice"}]}
```

```bash
.venv/bin/python -m studio --json learn --episode <id> --input <lessons.json>
```

How to read the numbers. Compare each video with the channel's own earlier videos, not with
other channels:

| Signal | Likely cause | Lesson goes to |
|---|---|---|
| Low CTR, good retention | Packaging: the video is good, and the title or thumbnail does not sell it | B1: title and thumbnail |
| Good CTR, low `kept_at_hook` | The opening does not deliver what the packaging promised | B3: the first lines; B1: the promise |
| A sharp drop at one line | That moment: jargon, a slow explanation, a static shot | B3 and B4S: that kind of moment |
| Low `kept_at_end`, no single drop | Too long for what it says | B3: cut, or change the format's length |
| A Short with `kept_at_hook` under about 0.7 | The first frame or first words do not stop the swipe | B3 (Short), and the short's chunk choice |

A lesson must name a change the next video can make. "Make it more engaging" is not a lesson.

## 5. Kids channels (`audience: kids`)

A kids series grows by the same two numbers, clicks and watching, under stricter rules. YouTube
raises "made for kids" videos that follow its quality principles for kids and family content in
recommendations and uses the same principles for YouTube Kids and for monetisation; a channel that
focuses on low-quality kids content can be suspended from the Partner Program
(support.google.com/youtube/answer/10774223 and /1311392, read 2026-12-25).

- **What earns reach:** a complete story (a beginning, a middle and an end), a clear takeaway or
  lesson, positive role models, curiosity and imagination. Write the B1 promise as the lesson.
- **What loses it:** sensational or misleading titles and thumbnails, keyword stuffing, content
  that is hard to follow, encouraging dangerous or unkind behaviour, and anything heavily
  promotional. `check_kids_post` refuses the word-level ones at B10P and again at B11.
- **No comments, no bell, no end screens** on a made-for-kids video, so never write a call to them.
  The parent is the searcher: write tags as parents type them ("mahabharata stories for kids",
  "bhima story in hindi").
- **Shorts carry the series.** A kids Short is posted made-for-kids too. Instagram, Facebook and
  TikTok are for users 13 and over and have no made-for-kids setting: post there only for parents
  (the dry run's advice says so), or leave them out of `platforms`.
