# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-30. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-29 (afternoon) — EP02's B7E faults fixed; B7E passes at 90 with every dimension at 8

### Done
- B7E passes at 90/100: pacing 8, continuity 8, line_match 8, variety 8 (target_sha 2d07b0e890c6a2bd). The review is ingested. The pipeline stops at B7E, has not gone past it, and nothing is committed. The operator chose to stop here.
- Code, uncommitted:
  - `studio/render/shotplan.py`: `_snap_to_clauses` takes a clause gap only within half a piece length of the even-split target. This fixed shot 44's 0.66 s flash cut, which is now 2.14 s. `plan_shots` now copies a storyboard `take` onto the shot when it is non-zero.
  - `studio/core/schemas.py`: `StoryboardShot` gains `take: int = 0` (ge 0). It gives a presenter shot a new seed.
  - `tests/test_story_units.py`: two new tests. That file passes (33); the full suite has not been run.
- EP02 storyboard (B4S, ingested):
  - shot 27: framing medium, take 1.
  - shots 48 and 50: new inserts.
  - The studio-director re-planned 14 cutaways for variety: 5, 11, 18, 21, 22, 41, 42, 46, 48, 50, 68, 71, 77, 80. Presenter, chart and drawn shots and the shot count per chunk are unchanged.
- Hand crops that are not reproducible from their inputs. Each file was written over its content-addressed name. The originals are in the session scratchpad, which a reboot clears.
  - Shot 27's clip `clips/331eb0b2c3d5e054.mp4` is cropped to its top-left 72%, because LongCat burned a fake two-line caption into it on two seeds and two framings. Original: `scratchpad/orig_clip27/`.
  - Shot 42's still `stills/e5b4af5404ed4fef.png` is cropped to (640,250,640x360) and scaled to 1280x720, which drops the container glyphs. Original still and old clip: `scratchpad/orig42/`.

### Corrections
- In my first pass I changed shot 27's framing, expecting that to change its seed. The seed depends only on the shot's start_ms, end_ms and take (`shot_seed` in `_present`). The storyboard had no way to set `take` until this session's schema change.
- An interrupted B6 left a 0-byte still that the next run would have reused. That is now a memory fact.

### Open
- **The −10 at B7E is now shot 63** (container aisle, about 3:25): a white placard with garbled characters on the nearest container. It is not fixed; a crop like shot 42's would clear it.
- **No OCR check rejects stills or clips that carry text.** Every B7E round finds pseudo-text in a shot nobody had examined: 27, 77, 42, then 63. A code gate is the real fix. LongCat runs at cfg 1.0, so a negative prompt does nothing.
- The editor's no-point items:
  - A dark smudge beside the host's hair in shots 3, 8, 27 and 81 (the depth-blur matte).
  - Shot 65's spray reads as smoke.
  - Near-repeats: 17/18 and 41/80.
  - Five aerial shots of a lone ship.
- If `stills/`, `clips/` or the presenter work cache is cleared, the crops of shots 27 and 42 are lost and their text returns.

### Load next session
`channels/autotest/episodes/EP02/edit_review.json`, `channels/autotest/episodes/EP02/storyboard.json`, `studio/render/shotplan.py`, `studio/stages/media.py`, `studio/providers/presenter.py`

## 2026-11-29 (evening) — EP02 through LOCK 3; B6 text gate built

### Done
- 2c37ed7: shot-plan clause snaps stay near the even split, a storyboard shot can ask for a new take, and EP02 B7E reached 90.
- 6f90391: B6 text gate rejects generated cutaways and Wan clips that carry lettering, using RapidOCR in detection-only mode.
- 0fa2397: the gate scores rendered Ken Burns/parallax clip frames, adds a rotated pass for upright lettering, and sets CLIP_MIN_FRAMES=2.
- 610a3d6: SyncNet treats presenter shots under 1280 ms as unmeasurable instead of blocking LOCK 3.
- c076c36: EP02 episode artefacts (storyboard with shot 63 re-prompted to an aerial of container roofs, shots, edit/QC/compliance reviews, lipsync with shot 2 measurable:false, text_gate, lock3_master, posted, presenter, captions, picture and master sheets).
- B7E 100 (pacing, continuity, line_match, variety 8). B9Q 95 (promise 9, host 8, artefacts 8, voice 8). B9C pass on youtube-long, youtube_shorts, instagram_reels, facebook_reels, tiktok and linkedin. LOCK 3 total 95.
- Master: −14.1 LUFS, true peak −1.5 dBFS, 270.7 s.
- B11 ran with --providers local: 19 mock:// drops in EP02/drop/, none uploaded. State is B10, "waiting for the daily cap or spacing — linkedin 2 post(s), next slot 2026-11-30T22:03:37".
- Text gate: rapidocr 3.10.0 (Apache-2.0) added to the media extra, with thresholds set in studio/checks/text_gate.py. Calibration on EP02 flagged shot 63 (true), 34 (probably true), and 30 and 59 (false positives on portholes and windows). Retakes used: 30, 34, 55, 59, 63. The gate still misses ~30 px stencil marks on painted steel (shot 63's container doors); that was solved by re-prompting, not by changing thresholds.

### Corrections
- After a B4S re-ingest, `make` skipped B6 and B7E and built a master from the old pictures using the stale B7E review. Always run `studio redo --episode <ep> --from B6` after a storyboard change; a background task was started to fix this in code.
- `recorded: False` on B7E/B9Q/B9C ingest is by design (records_step=False in studio/core/briefs.py:166), not a bug.

### Open
- licenses.yaml row for the PP-OCR detection weights has verified_on: null. The operator must read the wheel's MODEL_LICENSES.md and set it.
- publish_plan.json (B10P) is dated 2026-11-28, before the new master, and compliance says to avoid title 2 ("59% Less Fuel") on LinkedIn. Re-run B10P before any real upload.
- A real upload needs the operator (providers youtube/live).
- Editor's no-point items: hair halo on shots 3/8/27/81, shot 65 spray reads as smoke, near-repeats 17/18 and 41/80, five lone-ship aerials.
- Hand crops of shots 27 and 42 are still not reproducible.
- The per-clip `*.text.json` gate caches under EP02/clips/ and EP02/stills/ (87 files) are untracked and not gitignored; decide whether to ignore them.
- Queued next: spike Wan2.2-I2V-A14B GGUF (Apache-2.0) on 3 EP02 cutaway prompts against the current Wan2.2-TI2V-5B clips, logging peak RAM and time per clip. Only if the gain is small, try LTX-2.5 NVFP4 on the Windows host via ComfyUI.
- Research notes: MiniMax H3 and LTX-2.x exceed the 20 GB WSL cap. GPU is an RTX 5070 Laptop (Blackwell, compute 12.0, 8151 MiB); host RAM 31.4 GB. Wan 2.7/3.0 are hosted-only. The HunyuanVideo licence excludes the EU, UK and KR.

### Load next session
`studio/providers/gpu.py`, `studio/checks/text_gate.py`, `studio/stages/media.py`, `channels/autotest/episodes/EP02/shots.json`

## 2026-11-30 (morning) — Wan2.2-I2V-A14B spike: adopt for motion cutaways, with a stricter text check

### Done
- Rendered EP02 shots 0 (ship under way), 34 (engine room) and 63 (container aerial) three ways: the current Ken Burns clip, Wan2.2-TI2V-5B and Wan2.2-I2V-A14B. EP02 never used the 5B (its video provider is `kenburns`), so the 5B column is a fresh baseline. Nothing in `studio/` was changed.
- A14B setup: the existing ComfyUI checkout in `data/models/comfyui` (f99de88) with ComfyUI-GGUF (6ea2651), the umt5 fp8 encoder and the Wan 2.1 VAE. New files in `data/models/comfyui/dl/`: QuantStack high- and low-noise Q4_K_M experts (9651728896 bytes each) and the lightx2v Seko-V1 4-step Lightning LoRAs (1226977424 bytes each), all Apache-2.0. Encode, high-noise and low-noise each ran as a separate guarded process at 832x480, 16 fps, 4 steps, VRAM fraction 0.93.
- Results (A14B vs 5B): shot 0 319 s vs 313 s, 5518 vs 7420 MiB VRAM, a real push-in and moving wake against a near-static 5B ship, but small hull lettering appears near the end. Shot 34 204 s vs 320 s, about equal and slightly softer. Shot 63 198 s vs 293 s, better: the camera moves forward and figures walk. Worst memory case was shot 0's 69 frames: cgroup peak 16313 MiB of the 17 GB cap, 390 MiB swap, minimum MemAvailable 7103 MiB, so about 69 frames at 832x480 is the practical ceiling on this box.
- Comparisons are in the session scratchpad (`wan14b_spike/shot*/side_by_side_*.mp4` and `grid_*.jpg`); a reboot clears them.

### Corrections
- The studio's own `WanI2V.prepare` runs out of VRAM reloading its saved NF4 umT5 encoder under the 0.93 cap ("Tried to allocate 1.96 GiB … 7.40 GiB allowed"). Any 5B run whose prompt is not already in `data/cache/wan-embeds` will fail the same way.
- A download left running overnight stalled with its connection dead. Long curl downloads need `--speed-limit 102400 --speed-time 60 --retry 10 --retry-all-errors`.

### Open
- Decision for the operator: integrate A14B as a ComfyUI subprocess provider for photo cutaways that need motion. The work is to replace `WanI2V.prepare`, `_pipe` and `animate` in `studio/providers/gpu.py`, reuse `guarded` and the graph pattern from `studio/providers/presenter.py`, and register a provider name in `_video()` in `studio/providers/__init__.py`. Cap clips at 69 frames. Before adopting, the text gate must sample more frames on generated (not Ken Burns) clips, because it passed shot 0's hull lettering.
- Q5_K_M is worth one trial, since A14B peaked below 6.3 GB of VRAM.

### Load next session
`studio/providers/gpu.py`, `studio/providers/__init__.py`, `studio/providers/presenter.py`, `studio/checks/text_gate.py`

## 2026-11-30 (later) — A14B integrated as an opt-in provider; EP02 publish plan refreshed

### Done
- `abc963a`: Wan2.2-I2V-A14B is an opt-in video provider. A channel opts in with `hero_video: wan-2.2-i2v-a14b` in channel.yaml, and optionally `hero_shot_budget: N` (the presenter format allows 0 `aivideo` shots by default). autotest and every format default are unchanged. Shots longer than the frame cap fall back to Ken Burns with a logged reason. Generated clips get a denser text check: a frame every 0.5 s plus 0.98, with text needed in 2 sampled frames (1 frame flagged a roof stain on shot 63). Fast suite: 453 passed, 2 skipped.
- Real run through the studio code on EP02 shot 63 (output in the scratchpad only): encode 15 s, high 75 s, low 77 s, plus 430 s of guard cooldowns; peak VRAM 6262 MiB, minimum MemAvailable 10246 MiB, cgroup peak 14351 MiB.
- `8ce9746`: EP02's B10P publish plan was rewritten for the final master. LinkedIn uses packaging title 4 instead of the 59% title, and captions now match the final script. `recorded: False` on B10P ingest is by design (records_step=False, studio/core/briefs.py:196).

### Open
- The OCR detector does not flag the hull marking A14B drew on shot 0. Checked by eye on 2026-11-30: it is an illegible white smudge about 12 px tall in the 1080p frame, under the B7E standard (illegible marks of 20 px or less cost nothing), so this is not a defect. Larger lettering on generated clips is still caught only if the detector sees it; the B7E editor review remains the backstop.
- Three licenses.yaml rows need a human to read the source and set `verified_on`: pp-ocrv6-det-small (the wheel's MODEL_LICENSES.md says Baidu/PaddleOCR weights under Apache-2.0), the A14B Q4_K_M experts and the Lightning LoRA. Until the A14B rows are verified, B9 fails any master made with them.
- `studio licence-audit` reads only the format, so it does not see a channel's `hero_video` opt-in.
- A shot that falls back to Ken Burns still goes through hero retakes, which can re-render the same move up to three times (CPU only).
- Running in other sessions: the stale-stage fix after a B4S re-ingest, and the WanI2V umT5 out-of-memory fix. Both touch code near this work (`studio/providers/gpu.py`), so expect merge conflicts.
- Nothing is pushed. A real upload of EP02 needs the operator, with the `youtube` or `live` providers.

