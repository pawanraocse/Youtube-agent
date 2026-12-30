---
name: "studio-make"
description: >-
  One idea to finished episodes: research, seasons and episodes, cast, script, storyboard,
  voice, picture, edit, mix, master and publish. Use when the operator gives a topic
  ("Ramayana"), a product feature ("the reconciliation screen in our billing app") or a film
  idea and wants the whole studio to run. Drives studio-plan, studio-write and the
  studio-director; stops at every human lock.
---

# studio-make

The single entry point. You orchestrate; the agents think; the CLI computes and enforces.
You never write an artefact yourself and never open a lock yourself.

## 1. Choose the shape from the request

| The operator gives | `--format` | `--pack` | Notes |
|---|---|---|---|
| An epic, myth, history or book ("Ramayana") | `character-narrative` | `mythology` | Seasons × episodes, narrator + cast |
| A feature of our own product ("invoice matching in our billing app") | `product-story` | `product` | Research reads the product repo; real screens as `asset` shots |
| A short film idea with characters | `ai-film` | the closest pack | Every shot is Wan 2.2 video; short; GPU-hours measured |
| A data/economics topic | `data-explainer` | `geography-economics` | Charts over narration |
| A topic in the look of reference videos the operator likes (`--kind motion --ref <link or file>`) | `motion` | `general` | Motion graphics on the CPU. Needs `studio refs measure`, `refs study`, `refs style`, `refs sample` and the operator's `studio approve <slug> LOCK0_STYLE --as <name>` before B6; B6 stops at LOCK0 until then. A channel not in English sets `voice:` in channel.yaml (the format's narrator is English). Shorts redraw each graphic at 9:16 |
| Any topic, explained by an AI host to camera | `presenter` | `general` | Lip-synced host shots (MuseTalk); `--kind talk` |

Pick a channel slug once (`--channel ramayana`) and keep it for the series.

## 1a. Audience and motion, from the same request

Read who it is for and how it should move from the operator's words, and pass them on the first
`make` of a new channel. They are written into `channels/<slug>/channel.yaml` once, before A1, so
every brief from the first one carries them (`channel.audience`, `channel.motion`):

| The operator says | Flags | What the studio then does |
|---|---|---|
| "for kids", "kids entertainment", "bedtime stories", "for children" | `--audience kids` (full motion by default) | Copies `templates/channel-kids.yaml`: made for kids on YouTube, a 3D-animated cast, every shot moving, dialogue voices, long video and Shorts. The writer, director, compliance and publisher follow their kids rules |
| "for the whole family", "all ages" | `--audience family` | General audience, written so children can watch; not made for kids |
| "full motion", "real video", "like the sample", "every shot moving" | `--motion full` | No stills: `aivideo` (Wan 2.2 A14B) for action, `presenter` (LongCat) for speaking shots |
| Nothing said | no flags | The format's mix of stills, parallax and hero clips |

```bash
python -m studio --json make "Mahabharata" --kind epic --channel mahabharata-kids --audience kids
```

An existing channel.yaml is the operator's: a flag that disagrees with it is refused with the line to
change, never written over. Two things to tell the operator before A1, because both are real:

- **Cost.** Full motion takes about 3.5–4 GPU hours per finished minute on this machine (Wan A14B ~12
  minutes a clip, LongCat ~15 minutes a talking shot), so a 4-minute episode is ~16 GPU hours. The kids
  template keeps episodes to 3–5 minutes (`length_minutes: [3, 5]`, which the beat sheet and script
  checks hold the writer to, in place of the format's 7–10); say how many hours a season is before
  rendering it.
- **The revenue floor.** Made-for-kids videos carry no personalised ads, so a kids series scores under
  the pack's revenue floor at A1. That is advice, not a refusal: the operator makes it anyway with
  `python -m studio approve <slug>-EP01 A1_COMMISSION --as <their name>`. Rights findings are never
  overruled.

## 2. Lane A, once per series (studio-plan)

```bash
python -m studio --json run --topic "<topic>" --channel <slug> --format <f> --pack <p> --providers local
```

`python -m studio --json make "<topic>" --kind epic|product|film|data|talk` is the same call with
the table above applied (and the channel slug taken from the topic unless `--channel` is given).

Exit 4 names the stage and agent. For each: `brief` → dispatch the named agent with the brief
verbatim → `ingest` → re-run. Agents: A1/A3 `studio-producer`, A2 `studio-researcher`,
A4 `studio-director`.

- **Seasons.** The producer's A3 `series.json` gives every episode a `season` and a `number`
  that restarts at 1 per season. Ask the producer for the season and episode counts the
  operator named; otherwise let it size the series to the source.
- **Product mode.** Tell the researcher the repository path. Product sources are files in that
  repo (tier `product_source`), its docs (`product_docs`), and the regulation the feature
  implements (`official_regulation`). A capability the code does not have is never claimed.
  Capture real screenshots into `channels/<slug>/assets/` for the director's `asset` shots,
  or tell the operator which screens to capture; never draw a fake UI.

Then create every episode from the map:

```bash
python -m studio --json expand --episode <slug>-EP01
```

Then write the whole series as one document and show it to the operator before any script:

```bash
python -m studio --json bible --channel <slug>
```

`channels/<slug>/BIBLE.md` holds the angle and rights verdict, the research and its sources, every
season and episode with its promise and cliffhanger, the cast with their looks, voices and portrait
sign-off, the look (`STYLE.md`), every script line by speaker once written, and the GPU hours the
storyboarded episodes will take. It reads the artefacts and never invents; re-run it after any
stage. Voices are chosen by ear: `python -m studio audition --voices <a,b,c>` plays one passage in
each candidate before the director's cast is locked in.

## 3. Lane B, per episode (studio-write, then the director)

For each episode id `expand` printed, in order:

1. B1, B2, B3 by `studio-writer`; B4 by `studio-critic` (never the writer). Character
   dialogue sets `speaker` to a cast id so it is spoken in that character's voice.
2. **LOCK 1 — script.** Stop. Show the operator the script and the critic's score. Only
   `python -m studio approve <episode> LOCK1_SCRIPT --as <their name>` opens it, and only
   they run it.
3. B4S by `studio-director`: the storyboard. Show it to the operator before rendering —
   this is the last point where a change costs no GPU time.
4. `studio run ... --providers local` renders B5 voice, B6 picture (stills, then 2.5D
   parallax moves, plotted charts and Wan hero clips), and stops at **LOCK 2 — picture**
   with `picture.mp4`. B8 adds the scene ambience the storyboard names under every shot.
   To change something after a lock, `studio redo --episode <id> --from <stage>`; unchanged
   stills, clips and voice lines are reused. `studio audition --voices a,b,c` (or `--all`, with an index page) plays one
   passage in candidate voices before casting.
5. After LOCK 2 is approved, the run makes B8 (captions, music, mix, master, disclosure) and
   stops at **LOCK 3 — master** with `master.mp4` and the QC findings.
6. Publishing: re-run with `--providers youtube` after LOCK 3. Uploads are `unlisted`, flagged
   as synthetic media, and never repeated for the same file. `/studio-publish` runs the upload
   (dry run first, then the operator's yes in that turn), and `/studio-grow` writes the title,
   thumbnails, tags, chapters and playlist that get it found, then learns from the 48-hour and
   7-day numbers. A kids channel's uploads are declared made for kids.

## 3a. An `auto` channel

A channel whose `channels/<slug>/channel.yaml` says `lock_policy: auto` does not stop at the
locks for a person. Each lock opens on the gates' own decision (`gates:<agents>`), and only when
every check behind it passed. The review stages that decide it are:

| Lock | Stages |
|---|---|
| LOCK 1 | B4F `studio-factcheck` and B4C `studio-compliance` |
| LOCK 2 | B7E `studio-editor` |
| LOCK 3 | B9Q `studio-qc` and B9C `studio-compliance` |
| Before B11 | B10P `studio-publisher` |

Dispatch each one the same way: `brief`, then the agent, then `ingest`.

Such a channel is run by `/studio-autopilot <slug>` from its backlog, not by this skill. If the
operator asks you to make an episode on one, it is the same loop. A lock that does not open is
still theirs (`studio approve`), and `studio veto <episode> --as <name>` stops a master during
its `veto_hours`.

## 4. What only the operator can do

Say these plainly; never work around them.

- Open any lock (`studio approve`). `--auto-approve` is for dev runs with `--providers local`
  and is refused with `--providers youtube`.
- Read each model card and set `verified_on` in `licenses.yaml`. Until then LOCK 3 reports
  the licence as unverified and stays shut on a real master.
- Create the Google OAuth client and run `studio youtube-auth` once.

## 5. Report

After each episode: the master path, total wall seconds from `studio status`, the B6 share of
it, any advisory findings in `voice_report.json`, and which lock is waiting on whom.
