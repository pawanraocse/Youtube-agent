# How to run the studio

There is no interactive UI. The studio has three surfaces:

| Surface | What it is | Use it for |
|---|---|---|
| **Claude Code skills** | `/studio-make` and `/studio-autopilot`, run inside Claude Code in this repo | Making a video. The skills dispatch the agents (producer, writer, critic, director and the rest) and drive the CLI between them |
| **`studio` CLI** | `.venv/bin/python -m studio …` (or `studio …` once installed) | Deterministic work: rendering, checks, locks, approvals, the backlog, publishing. It never thinks; agents do |
| **HTML report** | `data/reports/<channel>.html`, written by `studio report` | Read-only view of every episode's locks and posts, opened in a browser |

The CLI alone cannot make a real video. Every judgement stage (topic, research, script,
storyboard, reviews) stops with exit 4 and names the agent that owes it, and a skill or a
person has to answer it. `--providers mock` is the one exception: it stands in for every
agent and model, for tests.

## Setup (once)

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[media]'
.venv/bin/python -m studio doctor          # is this machine ready to render and publish
.venv/bin/python -m studio licence-audit   # every weight cleared for commercial use
```

Before any real render, close large memory users (for example IDE debug sessions): WSL is
capped at 20 GB and the renders need several GB free. Run one heavy job at a time.

## Make one video by hand (manual channel)

In Claude Code:

```
/studio-make "Ramayana"            # or any idea; the skill picks the kind
```

or from a shell, as far as determinism goes:

```bash
.venv/bin/python -m studio --json make "<idea>" --kind talk --providers local
```

| `--kind` | Format | Output |
|---|---|---|
| `talk` | presenter | an AI host to camera, 4–8 min, 16:9, plus verticals cut from it |
| `data` | data-explainer | charts over narration |
| `epic` | character-narrative | myth, history or a book |
| `film` | ai-film | a short film with characters |
| `product` | product-story | a feature of our own product |
| `faceless` | faceless | a one-minute 9:16 story short (below) |

Each lock (LOCK1 script, LOCK2 picture, LOCK3 master) waits for you:

```bash
.venv/bin/python -m studio --json status
.venv/bin/python -m studio approve <episode> LOCK1_SCRIPT --as <your name>
```

Files land in `channels/<channel>/episodes/EP<nn>/`: `master.mp4`, `verticals/`, and with
`--providers local` a `drop/` folder holding what would have been posted.

## Faceless shorts (ROADMAP F1 and F2)

A FacelessReels-style series: a ~150-word story, 10–14 AI stills in one art style with
one recurring character, a slow camera move on each, one animated hook clip (Wan 2.2) on
the first shot, one-word captions in the middle of the frame, music under the voice, and
a 1080x1920 master. The master is posted as is to every vertical platform.

### 1. Choose the series once

Copy `channels/faceless-stories/channel.yaml` to `channels/<your-slug>/channel.yaml` and
edit it. Each field is one wizard step:

| Field | Choices |
|---|---|
| `niche` | free text: what the series is about |
| `kind` | `faceless` |
| `voice` | a Kokoro voice (`am_adam`, `am_onyx`, `af_heart` and others); `studio audition` plays several |
| `art_style` | `realism`, `polaroid`, `toy-bricks`, `animated-3d`, `anime`, `watercolour`, `oil-painting`, `comic` (`styles/art.yaml`) |
| `caption_style` | `bold-stroke`, `red-highlight`, `sleek` |
| `music` | `procedural` (the format default), `library`, or `ace-step-1.5`: a bed generated for each episode (E52). ACE-Step needs its `licenses.yaml` row verified before a real master opens, and falls back to procedural when it cannot run |
| `platforms` | any of `youtube_shorts`, `instagram_reels`, `facebook_reels`, `tiktok` |
| `daily_caps`, `min_gap_minutes`, `veto_hours` | how often it posts, and how long a finished video waits for your veto |
| `lock_policy` | `auto` makes and posts without you, within the caps |

### 2. Run it

One tick, in Claude Code:

```
/studio-autopilot faceless-stories
```

With an empty backlog, the tick asks studio-producer for three topics in the niche and
queues them. It then makes the next one through every agent stage, and the CLI renders,
checks and publishes it. On a timer:

```bash
STUDIO_PROVIDERS=local scripts/autopilot.sh     # renders and drops files; posts nothing
STUDIO_PROVIDERS=live  scripts/autopilot.sh     # posts, after the platform tokens are set up
```

`ops/systemd/studio-autopilot.timer` runs that script on a schedule.

### 3. Steer it

```bash
.venv/bin/python -m studio --json backlog add "<a topic you want>" --channel faceless-stories
.venv/bin/python -m studio --json backlog list --channel faceless-stories
.venv/bin/python -m studio pause faceless-stories          # stop posting; renders continue
.venv/bin/python -m studio veto <episode> --as <your name> # stop one video in its veto window
.venv/bin/python -m studio --json report --channel faceless-stories   # then open data/reports/faceless-stories.html
```

### Money gate (A1)

Every topic is scored at A1 against the pack's floor, which is `general`'s $5 per GPU hour.
Shorts pay about $0.10–0.40 per 1,000 views, so a faceless topic usually scores under it
and stops for you:

```bash
.venv/bin/python -m studio approve <episode> A1_COMMISSION --as <your name>
```

On an `auto` channel this means each new topic waits for that decision until the floor or
the format's measured GPU time changes.

## A kids series with full motion (2026-12-25)

Give the topic and say it is for kids. In Claude Code: `/studio-make Mahabharata, kids entertainment`.
By hand, the first command sets the channel up from `templates/channel-kids.yaml` (made for kids on
YouTube, a 3D-animated cast, every shot moving, voices per character, long video and Shorts):

```bash
.venv/bin/python -m studio --json make "Mahabharata" --kind epic --channel mahabharata-kids --audience kids
```

Each exit 4 names the agent the brief is for; each exit 2 names a lock, or `A1_COMMISSION` (a kids
series scores under the revenue floor, because made-for-kids videos carry no personalised ads).
After A3 and A4, `studio expand --episode mahabharata-kids-EP01` makes every episode, and
`studio bible --channel mahabharata-kids` writes the whole series to `channels/mahabharata-kids/BIBLE.md`.
Full motion takes about 16 GPU hours for a 4-minute episode, so the kids template sets
`length_minutes: [3, 5]` in place of the format's 7–10 minutes. Publishing is `/studio-publish`;
titles, tags, chapters and the lessons loop are `/studio-grow`.
