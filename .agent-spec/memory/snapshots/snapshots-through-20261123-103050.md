# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-23. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-23 02:50 (video-quality project, tasks 1–7)
## Session Summary
The seven-task video-quality project ran end to end, each task in its own sub-agent and each validated before the next began.

1. The reference `SampleVideo.mp4` was measured.
2. The studio was audited.
3. LongCat-Video-Avatar 1.6 and LTX-2.5 were evaluated. LongCat was adopted for close-ups; LTX was rejected (lip-sync 0.348).
4. A shot-routed presenter pipeline was built: `close` framings go to LongCat with an 80 ms video delay, and every other framing goes to Wan2.2-S2V Q4_K_M with a 40 ms delay.
   - The post chain is the delay, then `hqdn3d`, RIFE 4.25 to 30 fps, a lanczos upscale to 1080 and the spec encode.
   - The pipeline is opt-in per channel through `presenter_render: presenter-v1`. It is enabled on no channel yet.
5. A 21.13 s, six-shot final video was rendered and validated per metric. Lip-sync and identity pass on all six shots. Head yaw, cut identity on LongCat→S2V cuts, luma, face size, camera movement and angle variety miss. The details are in `docs/video-quality/07-VALIDATION.md`.

The host crashed four times this session (bugcheck 0x154 + WHEA, a suspected hardware fault). Every heavy step now runs under `scripts/run_capped.sh` with a GPU temperature watchdog.
## Current Pipeline Gate
Gate 8: VALIDATION. The work is committed on branch `feat/presenter-video-quality`; it is not merged, pushed or opened as a pull request.
## Last Task Completed
Task 7: the final video, the comparison with the reference, and three commits: `085c466` (scorer), `c221abc` (pipeline and tests) and `12736ab` (docs).
## Files Changed
- `studio/providers/presenter.py` and `studio/render/presenter_post.py`: new; the presenter router and the post chain.
- `studio/stages/media.py`, `studio/core/config.py`, `studio/providers/__init__.py`, `studio/pipeline.py`, `studio/__main__.py`: the `_present` pass and the `presenter_render` config field.
- `scripts/run_capped.sh`, `comfy_run.py`, `comfy_nodes/cond_file.py`, `rife_run.py`, `presenter_validate.py`, `video_quality_score.py`: new.
- `tests/test_presenter.py` (19 tests) and `tests/test_video_quality_score.py`. The fast suite is 362 passed, 2 skipped.
- `renderers/presenter-v1.yaml`: new.
- `licenses.yaml`: 9 rows, all with `verified_on: null`.
- `.gitignore`: added `data/reference/`.
- `docs/video-quality/01`–`07`, `EXPERIMENT-LOG.md` (E1–E23), `PENDING.md`.
- `.agent-spec/TECH-DEBT-REGISTER.md`: DEBT-010, the MuseTalk 25/30 fps mismatch on the legacy path.
## Open Items
- `channels/autotest/channel.yaml` (`require_identity_check: false`) and the agent-spec harness changes are still uncommitted; they are not part of this project.
- Gaps: per-shot framing variety and camera drift; a low-key portrait that keeps identity (a post grade broke identity, E23); sub-frame lip-sync correction; S2V costs 723 s per output second, over the 600 s budget.
- The 210 MB partial download in `data/models/comfyui/dl/unet/.cache/huggingface/download/` has not been deleted; the operator has not answered.
## Next Session: Load These Files
- `docs/video-quality/07-VALIDATION.md`, `06-PIPELINE.md`, `PENDING.md`
- `renderers/presenter-v1.yaml`, `studio/providers/presenter.py`
## Open Decisions Requiring Developer Input
- Score the rubric on `data/reference/compare-final.mp4`.
- Choose how shots get different framings: per-shot approved stills, or a presenter-v2 with a close-up crop and a camera drift.
- Whether to make a low-key portrait version, which means a new face and a new attestation.
- Verify the licence rows; whether to enable `presenter_render` on a channel; whether to push the branch and open a pull request.
- Run hardware diagnostics: memory, the SSD and GPU thermals.

# Session Snapshot — 2026-11-21 (word-highlighted captions)
## Session Summary
Five Instagram posts the operator shared were read; only their captions were reachable, not the video. They pointed to four ideas: word-highlighted captions, Buffer as a single publisher, a style profile measured from a reference reel, and HyperFrames (Apache-2.0) for title cards. The first was built. Burned-in captions now draw the word being spoken in gold (#FFD700). Each cue is written as one ASS event per word, carrying the whole cue text, so the line break and cue geometry never change and `check_captions` reads the same cues as before. A cue whose words do not rebuild its lines exactly falls back to the old static event. `write_ass(..., highlight=None)` restores the old output.
## Current Pipeline Gate
Gate 8: VALIDATION (SHIP)
## Last Task Completed
Word-highlighted captions, applied to both the long-form master and the verticals.
## Files Changed
- studio/render/captions.py — cues carry their words; `HIGHLIGHT` and `_events()`; `write_ass` takes `highlight`
- tests/test_m15_media.py — three tests: one event per word with exactly one highlight, a two-line cue keeps its break, `highlight=None` is static
## Verification
Fast suite: 330 passed, 2 skipped. Slow suite: 5 passed. An 8 s sample burned on autotest-EP01's picture shows the gold word following the voice with no reflow.
## Open Items
- autotest-EP01 was re-burned with `redo --from B8`. QC scored 100 and compliance passed on all six platforms, so LOCK 3 opened at 100. The master is now sha 8898acb6442588ce, and the verticals were re-cut with the highlight. QC noted that 8 of 889 highlights last under 2 frames (the shortest is 50 ms), so those words flash too fast to see. A minimum hold is a possible refinement.
- captions.json now also stores each cue's words and start times.
- Buffer conflicts with the zero-marginal-cost rule in CONSTITUTION §1 (about $5 per channel per month), and its TikTok path needs a verified hosting domain. It needs an explicit operator decision before any work.
## Open Decisions Requiring Developer Input
- Whether to keep the highlight on the long-form master or only on the verticals.
- Identity check (DEBT-005), platform credentials, and MuseTalk skin softening (unchanged).

# Session Snapshot — 2026-11-21 (identity check off, presenter model spike)
## Session Summary
- Set `require_identity_check: false` in `channels/autotest/channel.yaml`, with a comment pointing at DEBT-005. autotest is the only channel with a `channel.yaml` and a real presenter (host-01). `ChannelPolicy.load` returns False, and `tests/test_autonomy.py` passed (30 passed in 323.08s). On this channel LOCK 3 no longer checks for face drift.
- The operator reviewed the MuseTalk spike. Skin texture is fine. They called the lip-sync "out" and the presenter static and unreal. Cause: `data/models/musetalk/spike-out.mp4` (08:48) was rendered before the 3-frame lead fix (commit 5ed9469, 10:06). The stillness is a MuseTalk limit: it only redraws the mouth on whatever frames it is given.
- Pending-work estimate from `08-VALIDATION.md`, 66 requirements: 35 PASS (53%), 7 NOT-TESTED (11%), 24 DEFERRED (36%). That is 83% of the current scope proven and 47% of the full roadmap open. The checkboxes in `TODO.md` are stale and were not counted.
- WSL memory: `C:\Users\pawan\.wslconfig` went from `memory=18GB` to 28GB. Windows then bugchecked at about 15:02 (0x154 UNEXPECTED_STORE_EXCEPTION, plus a WHEA-Logger fatal hardware error) while two HF downloads and a torch install ran at once. The same WHEA fatal error was logged on 2026-10-25, so the RAM or the SK hynix SSD is suspect. The cap is now 24GB (23 GB visible). The backup is `.wslconfig.bak-2026-11-21`. The SSD reliability counters need an admin PowerShell and have not been read.
- Presenter model research (tight.studio comparison, August 2026, plus HF API checks): LongCat-Video-Avatar 1.6 (MIT, 2026-11-13) is the most expressive. EchoMimicV3-Flash (Apache-2.0, 1.3B) is the best quality for the hardware it needs. LiveAvatar peaks at 61 GB. SoulX-FlashHead is head-only.
- Wan2.2-S2V-14B spike: ComfyUI (GPL-3.0, run as a separate tool, no code copied) and ComfyUI-GGUF (Apache-2.0) are in `data/models/comfyui/`, with their own `.venv` (torch 2.11.0+cu128). Weights: QuantStack Q4_K_M GGUF (13.86 GB, apache-2.0), plus Comfy-Org umt5_xxl_fp8, wav2vec2_large_english_fp16 and wan_2.1_vae (all apache-2.0). The result is `data/models/comfyui/spike/s2v-host01.mp4`: 4.8 s, 832x480, 16 fps. SyncNet confidence is 0.913 with a 40 ms offset. It shows real head turns, a smile and a hand gesture. It took more than 35 minutes, which fails the 30-minute kill rule. Peak use was 7006 MiB GPU and 16 GB RAM, with no crash.
- Claude Code's auto-mode permission check refused to start the ComfyUI server, and then refused the re-run of the in-process runner `data/models/comfyui/run_workflow.py`. The operator ran the render in their own terminal.
## Current Pipeline Gate
Gate 8: VALIDATION (story-to-video-creator). Unchanged.
## Last Task Completed
Wan2.2-S2V spike rendered and scored. I wrote a self-contained prompt for the operator to continue the bake-off (EchoMimicV3-Flash next, LongCat 1.6 after approval) in a separate session.
## Corrections to earlier work
- I raised WSL to 28GB (90% of the host), and Windows crashed under load. I lowered it to 24GB. The lesson: leave Windows at least 7 GB, and run one heavy step at a time.
- My first runner run failed with `ModuleNotFoundError: No module named 'main'`: `sys.path[0]` is the script's directory, not the working directory. Fixed with `sys.path.insert(0, os.getcwd())`.
## Files Changed
- channels/autotest/channel.yaml: `require_identity_check: false` plus a comment
- data/models/comfyui/ (gitignored): ComfyUI clone, GGUF node, .venv, weights in dl/, run_workflow.py, spike/s2v-host01.mp4
- C:\Users\pawan\.wslconfig (outside the repo): memory=24GB
- ~/.claude memory: wsl-ram-28gb.md (the RAM budget and the crash)
## Open Items
- Bake-off: EchoMimicV3-Flash, then LongCat-Video-Avatar 1.6 (no LongCat Avatar nodes in the ComfyUI cloned today; probably needs the Windows host for RAM).
- S2V output is 480p at 16 fps. Using it would need upscaling and frame interpolation to reach the 1080p/30 fps masters.
- The SSD and RAM health check on Windows (admin) is outstanding.
- The identity check is off only for autotest. DEBT-005 is still open.
## Next Session: Load These Files
- data/models/comfyui/run_workflow.py, scripts/syncnet_score.py, scripts/musetalk_run.py
- channels/autotest/characters/host-01/ref-v1-3bd216cdee2a.png, channels/autotest/episodes/EP01/vo_en.wav
## Open Decisions Requiring Developer Input
- Which presenter model to wire into the studio after the bake-off. S2V passes on quality but fails on speed.
- Whether to permit the ComfyUI runner in the Claude Code permission settings.

