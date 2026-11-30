## 2026-11-30 (late) — stale-stage and WanI2V out-of-memory fixes merged

Both fixes from the parallel sessions are merged into this branch with no conflicts. The A14B provider and the WanI2V change both survive in `studio/providers/gpu.py`.

- Stale stages after a re-ingest (branch claude/sleepy-newton-8fdc2f, commit df4b984). Re-ingesting a changed B4S storyboard let `make` go straight to B9 on the old picture, because a step's identity hashes no artefact, so B5 to B8 and LOCK 2 still read as done. `cmd_ingest` now supersedes every later stage of the format and its locks after recording a step, as `redo --from` does, and reports `superseded_steps`. A new test also pins that a B7E review whose `target_sha` names another picture does not satisfy LOCK 2. Open: any re-ingest, even of an unchanged artefact, now resets later locks; telling them apart needs an artefact hash on the step row (a schema change). The defective run's step history was lost to the operator's redo.
- WanI2V.prepare out of VRAM (branch claude/xenodochial-elion-fe43b3, commit 6bc3443). Reloading the saved NF4 umT5 put its unquantised 1.96 GiB bf16 embedding table on the card last, past the 7.40 GiB cap. The saved-copy loader now keeps the table on the CPU and `prepare` feeds the encoder `inputs_embeds`. Verified by a mocked test and by a real encode of a new prompt in that session: 11 s, peak 3996 MiB allocated and 4086 MiB reserved (was about 5.9 GiB), with the negative prompt's embed identical to its cached copy. Open: the quantise-on-load path (no saved copy, a fresh box) still runs out of VRAM the same way; the `WanI2V` docstring still quotes the old 5.86 GiB peak; in a worktree `gpu.NF4_DIR` points at the worktree's absent `data/`.
- In both worktrees the fast suite had the same two failures in tests/test_presenter_start_stills.py, only because the git-ignored `channels/**/*.png` stills are not in a worktree.

## 2026-11-30 (close) — merge follow-ups closed; everything left is the operator's

### Done
- `7e62373`: `cmd_ingest` now resets later stages and locks only when the ingested artefact differs from the file the ledger recorded for that stage; an identical re-ingest keeps B5–B8 and LOCK2/LOCK3.
- `9b73c1d`: WanI2V builds its NF4 umT5 encoder with the same device map as the reload (embedding table on the CPU, shared constant `WanI2V.ENCODER_DEVICES`), and the docstring now gives the measured encode peak of 3996 MiB allocated / 4086 MiB reserved, 11 s. The build path is unit-tested only; no real build was run.
- Fast suite on feat/presenter-video-quality: 458 passed, 2 skipped, 5 deselected. Nothing is pushed.
- Opting a channel into Wan2.2-I2V-A14B: `hero_video: wan-2.2-i2v-a14b` in channel.yaml, optionally `hero_shot_budget: N`; about 69 frames at 832x480 is this box's ceiling, and longer shots fall back to Ken Burns.

### Corrections
- I first described EP02's cutaways as Wan 5B clips; the channel's video provider is `kenburns`, so every EP02 cutaway is a Ken Burns move.
- I first treated the OCR gate's miss on A14B shot 0 as a gap; by eye the hull marking is an illegible smudge about 12 px tall, under the B7E rule that illegible marks of 20 px or less cost nothing.

### Open
- Three licenses.yaml rows need a human to read the source and set `verified_on`: pp-ocrv6-det-small, the A14B Q4_K_M experts and the Lightning LoRA. B9 fails any master made with A14B until its two rows are set.
- feat/presenter-video-quality is 41+ commits ahead of main and unpushed, waiting on the operator's approval. The operator cleared the session goal without deciding.
- The real EP02 upload needs the operator with the `youtube` or `live` providers; the B10P publish plan (`8ce9746`) is current for the final master.
- Declined: a fallback so git worktrees find the main checkout's `data/`. About 20 places build `ROOT / "data"` directly and a fallback would point worktree runs at the live `studio.db`.
- The main working tree still holds about 150 uncommitted changes from before this session (tests/test_presenter*.py, three untracked test_presenter_v3* files, renderers/*.yaml, AGENTS.md, .cursor/); none were touched.

### Load next session
`licenses.yaml`, `studio/providers/gpu.py`, `studio/checks/text_gate.py`, `studio/__main__.py`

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
