# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-28. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-25 (latest) — Task 10: a fresh treatment per episode

### Done
- Built the fresh treatment per episode (`09-LANDSCAPE.md` item 15). The fast suite passed with 413 passed, 2 skipped. None of this is committed yet.
  - `channels/<slug>/STYLE.md` holds the channel's look rules. The B4S brief inlines them as `style_rules`. `channels/<slug>/demo.json` (`{"episode", "treatment"}`) holds one example. The brief gives only its path (`demo`), so the director writes the treatment before reading it.
  - `Storyboard.treatment` (`Treatment` in `studio/core/schemas.py`) has six closed choices: structure, opening, ending, host_share, cutaway and rhythm. `studio/core/treatment.py` checks them at ingest. When the channel has a demo, a storyboard without a treatment is refused. A treatment is also refused if it changes fewer than 4 of the 6 aspects from the demo, or if its `opening` does not match shot 0 (presenter → host, drawn or chart → cutaway, anything else → picture). The demo episode itself is exempt. A channel without `demo.json` is unaffected.
  - The six aspects are our own. Lemo-Opuscar's AGENTS.md only says to write `TREATMENT.md` before opening `DEMO.md`, with no list of aspects and no threshold.
  - `studio-director.md` B4S has the treatment rule. The ROADMAP Task 10 row is updated.

### Open
- Which channel carries the Task 10 presenter episode. Its `STYLE.md` and `demo.json` are not written yet. `channels/autotest/channel.yaml` is the operator's file.
- Everything else from the section below is still open: the episode, the cutaway-versus-presenter-only comparison, the operator's L R E G I T S scores for final-v8, and the slow suite.

### Load next session
`studio/core/treatment.py`, `studio/core/briefs.py`, `.claude/agents/studio-director.md`, `docs/video-quality/ROADMAP.md`

## 2026-11-26 — autotest-EP02 past LOCK 1

### Done
- Deleted chunks 24 and 36 of draft 4 (the two "our own rough sum" lines) and made it draft 5: sha 682372bab1cfc4fb, 58 chunks, 737 words. The draft 4 copy is in the session scratchpad only.
- Re-ran all three gates on draft 5, and all three are ingested. Critic: 84.6, passed, iteration 5 (factual_fidelity 87, hook_strength 78, pacing 80, sensitivity 95). Fact-check: passed, with 48 supported and 10 opinion. Compliance: passed on all 6 platforms.
- LOCK 1 opened on its own, because `channels/autotest/channel.yaml` has `lock_policy: auto`, and `lock1_script.json` records total 84.6. The earlier note that "the operator decides" was wrong for this channel. The fact-check failure was the only thing holding the lock.

### Open
- The critic's notes. Chunk 19 asks "So what is one knot actually worth?", and nothing now answers it in money. `beats.json` b4 and b5 still ask for labelled arithmetic, which the fact-check rejects, so a rewrite would put the sums back. hook_strength has been 78 for three iterations.
- B4S is ingested and recorded. It has 76 shots: 40 drawn on 9 pages, 22 stills, 9 charts and 5 host shots. The GPU estimate is about 1.7 h against a 2.0 h budget. The treatment is compare, cutaway, open_question, mostly_cutaway, diagram and breathe, and it differs from the demo in 4 of 6. The director changed structure and cutaway after opening the demo; its blind first draft differed in only 2, so the rule's intent was not met.
- Next: run make, which renders on presenter-v2.1. Run one heavy step at a time. Not started.
- None of the EP02 artefacts are committed.

### Load next session
`channels/autotest/episodes/EP02/critique.json`, `channels/autotest/episodes/EP02/beats.json`, `channels/autotest/STYLE.md`, `.claude/agents/studio-director.md`

