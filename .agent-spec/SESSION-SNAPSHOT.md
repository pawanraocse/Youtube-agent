## 2026-11-30 — presenter work merged to main by the operator; licences verified

### Done
- The operator merged feat/presenter-video-quality (50 commits) into main on the CLI and pushed it (merge commit 6414532).
- Restored the stashed work-in-progress onto a new branch, feat/presenter-v3, cut from main.
- Committed the presenter renderers v1.1, v2, v3, v3.1 and v3.2 with their tests and the video-quality docs as 0e9a09f; `pytest tests/test_presenter*.py` gave 59 passed in 9.13s.
- Committed the operator's licence verification (verified_on: 2026-11-30 on pp-ocrv6-det-small, wan-2.2-i2v-a14b and wan22-i2v-a14b-lightning-seko-v1) as f56ceae.
- The operator merged feat/presenter-v3 into main and pushed it (merge commit 2ea2f1b); origin/main and feat/presenter-v3 are level.

### Corrections
- The first stash popped (labelled "On main: wip-before-merge") held only regenerated graph caches; the real work was the stash labelled "On presenter-video-quality: wip-before-merge", which was then popped as well. Both are dropped now.
- The first pop failed because the SessionStart hook had rebuilt the five .agent-spec/graph files after the checkout; `git restore .agent-spec/graph/` cleared them, and they are generated, so nothing was lost.

### Open
- Gate 8 VALIDATION for story-to-video-creator is the only pipeline gate left: run /agent-spec-validation against 07-TEST-REPORT.md to write 08-VALIDATION.md.
- The harness changes under .agent-spec/bin, .agent-spec/memory and .cursor/ are still uncommitted; the operator has to decide whether to commit them as one harness-update commit or discard them.
- AGENTS.md (one agent-spec pointer comment) and the channels/autotest EP02 render outputs are also uncommitted and left for the operator.
- Two older stashes remain untouched: "WIP on main: 5ed9469" and "WIP on word-highlight-captions: 193a2eb".

### Load next session
`.agent-spec/sdlc/07-TEST-REPORT.md`, `licenses.yaml`, `renderers/presenter-v3.2.yaml`

## 2026-12-03 — faceless shorts shipped end to end: EP01 published as a local drop

### Done
- Faceless shorts (ROADMAP F1 and F2) are committed in `4f728fb` on feat/presenter-v3:
  - a `faceless` format with a 9:16 master, one-word caption styles and one Wan hook clip;
  - series channels (`niche`, `kind`, `voice`, `art_style`, `caption_style`, backlog refill);
  - prop references (cast role `prop`).
- faceless-stories-EP01 (1919 Molasses Flood) ran every stage A1–B11, committed in `bb6fbae`.
  It was published to 4 vertical platforms as a local folder drop
  (`channels/faceless-stories/episodes/EP01/drop/`), and backlog item 001 is done.
- `docs/HOW-TO-RUN.md` answers the UI question: there is no interactive UI. The surfaces are the
  Claude Code skills (`/studio-autopilot`, `/studio-make`), the `studio` CLI and the read-only
  `data/reports/<channel>.html`.
- Gate 8 was re-run (top section of `.agent-spec/sdlc/08-VALIDATION.md`) and recorded:
  pipeline complete, full suite 484 passed, 2 skipped.
- The operator made these decisions on EP01: A1_COMMISSION, Enzo's likeness attestation, LOCK2
  after three B7E rounds (70 → 85 → 100), and `veto_hours: 0` for faceless-stories.

### Corrections
- A `_stills` change read `ctx.fmt` and broke 3 text-gate tests whose fakes carry no `fmt`. The
  master is now passed in as an argument.
- `test_the_a14b_weights_are_listed_but_unverified` was stale after the licence verification in
  `f56ceae`. It is now `..._listed_and_verified`.
- The prop-references session left `c["role"]` at `studio/core/briefs.py:382`, which crashed on
  cast entries with no role. It is now `c.get("role")`.
- A `git stash push` with an untracked pathspec failed silently, and the follow-up `stash pop`
  tried an unrelated old stash and aborted. Nothing was lost, but never chain stash push and pop
  without checking the push.

### Open
- Faceless topics score about $3.4 per GPU hour against `general`'s $5 floor, so every new topic
  stops for an A1_COMMISSION. The operator should decide on a shorts pack floor, or on a
  measured `gpu_budget_hours` (B5+B6 took 10 min 57 s, against the 0.25 h declared).
- Real uploads need `STUDIO_PROVIDERS=live` plus the platform tokens. faceless-stories now has
  no veto hold.
- Prop references are built but not yet exercised on a real episode. The next faceless episode
  should register its main prop at A4.
- Procedural music's `ALL_PLATFORMS` lacks linkedin, so a faceless channel posting there fails
  B9 clearance.
- The harness changes under `.agent-spec/bin`, `.cursor/` and the deleted dashboard assets are
  still uncommitted. The operator decides.

### Load next session
`docs/HOW-TO-RUN.md`, `formats/faceless.yaml`, `channels/faceless-stories/channel.yaml`, `.agent-spec/sdlc/08-VALIDATION.md`

## Archived sections
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261121-193351.md`. Nothing is deleted.
- **2026-11-20 (closing the agent-doable gaps)** — The operator asked for every gap the agent could close to be fixed. Done: DEBT-002 (no raw SQL outside `studio
- **2026-11-21 (MuseTalk licences and the H-2 spike)** — The operator read and confirmed licence verdicts for every MuseTalk helper weight. All are allowed except face
- **2026-11-21 (later: SyncNet lip-sync score)** — The previous work was committed on the feature branch as 27133e4. The operator asked for it on main, which was
- **2026-11-21 (session end: merged to main, single branch)** — The lip-sync work was committed on the feature branch as 5ed9469, after 27133e4. The operator asked twice for 
- **2026-11-21 (autotest-EP01 shot 123 re-render)** — Shot 123 of autotest-EP01 had a QC -1: the "LPG tanker" still came out as a lone sphere in a box. `studio redo
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261123-103050.md`. Nothing is deleted.
- **2026-11-23 02:50 (video-quality project, tasks 1–7)** — The seven-task video-quality project ran end to end, each task in its own sub-agent and each validated before 
- **2026-11-21 (word-highlighted captions)** — Five Instagram posts the operator shared were read; only their captions were reachable, not the video. They po
- **2026-11-21 (identity check off, presenter model spike)** — - Set `require_identity_check: false` in `channels/autotest/channel.yaml`, with a comment pointing at DEBT-005
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261124-214638.md`. Nothing is deleted.
- **2026-11-21 — Presenter-model bake-off: EchoMimicV3-Flash rejected, Wan2.2-S2V leads** — EchoMimicV3-Flash spike in `data/models/echomimicv3/` (gitignored): code at antgroup/echomimic_v3 7e89489, wei
- **2026-11-23 — Video quality: operator review of the Task 7 master, the strategy, Task 8 and the research** — The operator watched the Task 7 master on branch `feat/presenter-video-quality` (commits 085c466, c221abc, 127
- **2026-11-23 — Video quality: Tasks 8 and 9 done, v2.1 adopted as the baseline, Task 9.5 running** — Task 8 (`82a16ae`) added a `mouth_detail` metric, which separates mouths with teeth from "empty" ones at AUC 0
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261125-175208.md`. Nothing is deleted.
- **2026-11-24 — Video quality: Task 9.5 done; the stills await sign-off** — `d6d9112` adopts presenter-v2.1 as the baseline. No channel is opted in.
- **2026-11-24 (evening) — Video quality: v3.2 not adopted, final-v7 is the v2.1 baseline, shot 5 takes running** — Task 9.7 phase 2 (E47, `2e67e60`): presenter-v3.2 rendered six shots with no crash, and was not adopted. Every
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261126-095948.md`. Nothing is deleted.
- **2026-11-25 — Video quality: shot 5 fixed by a head-turn prompt, final-v8 adopted as the v2.1 baseline** — Task 9.9 (E49, `10fb4cc`): two more seeds of shot 5 under presenter-v2.1 gave a delivered yaw of 18.11° and 16
- **2026-11-25 (later) — Task 10 started: publish bar set; re-voicing, drawn cutaways and the critique loop built** — Publish bar adopted by the operator and written into `docs/video-quality/01-REFERENCE.md` §8 ("Publish bar") a
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261128-140040.md`. Nothing is deleted.
- **2026-11-25 (latest) — Task 10: a fresh treatment per episode** — Built the fresh treatment per episode (`09-LANDSCAPE.md` item 15). The fast suite passed with 413 passed, 2 sk
- **2026-11-26 — autotest-EP02 past LOCK 1** — Deleted chunks 24 and 36 of draft 4 (the two "our own rough sum" lines) and made it draft 5: sha 682372bab1cfc
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261128-231609.md`. Nothing is deleted.
- **2026-11-25 (night) — Task 10 episode autotest-EP02 at LOCK 1** — autotest has STYLE.md and demo.json (EP01) (`a4c213c`). channel.yaml now has `presenter_render: presenter-v2.1
- **2026-11-28 — autotest-EP02 picture passes B7E on the third cut** — Rendered B6 on presenter-v2.1, then made two revision rounds from the editor's reviews. The B7E scores were 65
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261129-115310.md`. Nothing is deleted.
- **2026-11-28 (afternoon) — autotest-EP02 shots 14 and 82 fixed; the fourth cut passes B7E at 100** — The operator chose to fix shots 14 and 82 before going past B7E. The fourth cut passes B7E at 100/100 (pacing 
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261129-150357.md`. Nothing is deleted.
- **2026-11-28 (night) — autotest-EP02 meets the publish bar on round 3; B7E still fails at 80** — Committed `ae3a170` on feat/presenter-video-quality (not pushed). It contains:
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261129-221455.md`. Nothing is deleted.
- **2026-11-29 — EP02 B7E fixes for shots 27, 44, 48, 50 and 77 applied; the re-render was interrupted** — Shot 44's 0.66 s flash cut has a code fix in `_snap_to_clauses` in `studio/render/shotplan.py`. Before, a clau
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261130-193507.md`. Nothing is deleted.
- **2026-11-29 (afternoon) — EP02's B7E faults fixed; B7E passes at 90 with every dimension at 8** — B7E passes at 90/100: pacing 8, continuity 8, line_match 8, variety 8 (target_sha 2d07b0e890c6a2bd). The revie
- **2026-11-29 (evening) — EP02 through LOCK 3; B6 text gate built** — 2c37ed7: shot-plan clause snaps stay near the even split, a storyboard shot can ask for a new take, and EP02 B
- **2026-11-30 (morning) — Wan2.2-I2V-A14B spike: adopt for motion cutaways, with a stricter text check** — Rendered EP02 shots 0 (ship under way), 34 (engine room) and 63 (container aerial) three ways: the current Ken
- **2026-11-30 (later) — A14B integrated as an opt-in provider; EP02 publish plan refreshed** — `abc963a`: Wan2.2-I2V-A14B is an opt-in video provider. A channel opts in with `hero_video: wan-2.2-i2v-a14b` 
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261130-194601.md`. Nothing is deleted.
- **2026-11-30 (late) — stale-stage and WanI2V out-of-memory fixes merged** — Both fixes from the parallel sessions are merged into this branch with no conflicts. The A14B provider and the
> Moved to `.agent-spec/memory/snapshots/snapshots-through-20261203-083247.md`. Nothing is deleted.
- **2026-11-30 (evening) — faceless shorts built (F1, F2), first real episode, gate 8 re-run** — Built the faceless-shorts side product from `docs/video-quality/14-FACELESS.md` (ROADMAP F1
- **2026-11-30 (close) — merge follow-ups closed; everything left is the operator's** — `7e62373`: `cmd_ingest` now resets later stages and locks only when the ingested artefact differs from the fil
