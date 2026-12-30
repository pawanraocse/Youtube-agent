# Video quality: what the studio renders with, and the bar it is held to

This is the one current document for picture quality. It records what each renderer is, why
it was chosen, the floors every presenter clip is scored against, the operator's publish bar,
and what was tried and ruled out. The plan and its status live in [ROADMAP.md](ROADMAP.md).

The full write-ups from November and December 2026 are in
[archive/video-quality/](archive/video-quality/): tasks 01–14 and the experiment log
(entries E1–E56). Code comments and renderer files still cite them by name, such as
"10-LIVELY.md §10" or "E56", and every cited file is kept there unchanged.

## 1. What renders what

| Shot | Renderer | Config | Chosen by |
|---|---|---|---|
| Photographic presenter, close / medium / wide | LongCat-Video-Avatar 1.6, 832x480 at 25 fps, then RIFE to 30 fps, a post camera and a lanczos resize to 1920x1080 | `renderers/presenter-v2.3.yaml` | 05-SELECTION §7 (LongCat over S2V on head yaw, identity and cost); 10-LIVELY §10 (three framing sizes on LongCat) |
| Photographic presenter, establishing / insert | Wan 2.2 S2V-14B Q4_K_M | the same file | 05-SELECTION §7, the fallback model |
| Presenter shot whose renderer is not installed | Ken Burns still plus a MuseTalk 1.5 mouth (`fallback: kenburns-musetalk`) | the same file | 06-PIPELINE |
| Cartoon cast speaking, 9:16 | LongCat 1.6 at 480x832, then RIFE, then Real-ESRGAN general-x4v3 to 1080x1920 | `renderers/cartoon-v2.yaml` | E55 (LongCat moves a cartoon mouth with the line), E56 (6.7x the sharpness of lanczos) |
| Cartoon cast speaking, 16:9 | The same, drawn at 832x480 for a 1920x1080 master | `renderers/cartoon-v2-wide.yaml` | The operator saw the cropped 9:16 clips as "too zoomed" (2026-12-07) |
| Hero shot (`aivideo`): a still that moves | Wan 2.2 I2V-A14B Q4_K_M with the Lightning LoRA, through ComfyUI | `hero_video: wan-2.2-i2v-a14b` (every format and channel) | TI2V-5B read as stills (operator, 2026-12-05) and was retired 2026-12-30 |
| Every other shot | A camera move over a FLUX.2 [klein] 4B still: Ken Burns, or parallax from Depth-Anything-V2 | format `providers.video` | The 8 GB card: AI video is kept to a few hero shots |
| Motion-graphics shots (F3) | Hyperframes (HTML to MP4 on the CPU), falling back to `render/drawn.py` | `formats/motion.yaml` | [video-quality/15-REFERENCE-STYLE.md](video-quality/15-REFERENCE-STYLE.md) |

A renderer file's sha256 is in every clip's cache key. Any change that alters pictures goes
in a new file, such as `cartoon-v3.yaml`, so the clips already made stay explained by the
file that made them. Editing a kept file, even only its comments, makes every clip render again.

## 2. The floors a presenter clip is scored against

`scripts/video_quality_score.py` measures these. The reference is a real presenter reel
(`data/reference/SampleVideo.mp4`), profiled shot by shot in 01-REFERENCE.

| Priority | Criterion | Scorer key | Pass floor | Target |
|---|---|---|---|---|
| Critical | Lip-sync | `lipsync.confidence`, `offset_ms` | ≥ 0.60 and \|offset\| ≤ 80 ms | ≥ 0.90 and \|offset\| ≤ 40 ms |
| Critical | Face size on close shots | `face_height_px` at a 1080 short side | ≥ 300 px | ≥ 400 px |
| Critical | Mouth interior (teeth and tongue, not an "empty" blob) | `mouth_detail.mean` / `.p10` | mean ≥ 6.5, p10 ≥ 5.0 | mean ≥ 7.0, p10 ≥ 5.6 |
| Critical | Head motion per 4–5 s shot | `head_motion.yaw_range_deg` / `pitch_range_deg` | ≥ 20° / ≥ 10° | ≥ 35° / ≥ 12° |
| Critical | Mouth activity while speaking | `mouth_activity` | ≥ 0.015 | 0.018–0.035 |
| Critical | Blinks | `blinks_per_min` | ≥ 1 in any clip of 5 s or more | 10–40 a minute on clips of 10 s or more |
| Critical | Gestures | `body_motion.p95_px_s` | ≥ 25 | ≥ 40 |
| Critical | Identity against the portrait | `identity.cosine_mean` / `cosine_min` (SFace) | mean ≥ 0.70, min ≥ 0.50 | mean ≥ 0.80, min ≥ 0.65 |
| Critical | Grade | `luma_mean`, `contrast` | luma 50–120, contrast 35–70 | within ±20% of the reference |
| Critical | Cadence | shot length | every shot ≤ 6 s | 2–4.5 s, a new angle at each cut |
| High | Body movement | `body_motion.mean_px_s` | ≥ 8 | ≥ 15 |
| High | Camera movement | `camera_motion.speed_px_s` | ≥ 2 | 3–17 |
| High | Temporal stability | `flicker` | ≤ 0.6 | ≤ 0.45 |
| High | Face sharpness | `face_sharpness` | ≥ 80 | ≥ 100 |
| High | Frame sharpness | `frame_sharpness` | ≥ 40 | ≥ 60 |
| High | Grain | `noise_sigma` | ≤ 1.0 | ≤ 0.6 |
| High | Delivery | `resolution`, `fps` | ≥ 720 short side, ≥ 24 fps | 1080 short side, 25 or 30 fps |
| Secondary | Render cost | wall seconds per output second, VRAM, RAM | finishes; VRAM ≤ 8,151 MiB with no spill; RAM ≤ 20 GB | ≤ 600 s per output second |

The cadence and camera rows are judged on the edit, not on the model. Why each floor sits
where it does is in 01-REFERENCE §7.

## 3. The human rubric and the publish bar

The operator scores seven criteria from 1 to 5 against the reference frames: **L** lip-sync,
**R** facial realism, **E** expressions, **G** gestures and body, **I** identity, **T** temporal
stability, **S** similarity to the reference. Each level is described in 01-REFERENCE §8.

**Publish bar (operator decision, 2026-11-25).** A master is published only when L, R, I and
T are each at least 4, E, G and S are each at least 3, and every automatic floor in §2 holds.
Raising E, G or S to 4 is reconsidered once acted scenes (Task 11) exist.

| Master | Date | L | R | E | G | I | T | S | Meets the bar |
|---|---|---|---|---|---|---|---|---|---|
| autotest-EP02 | 2026-11-28 | 4 | 3 | 3 | 2 | 3 | 4 | 1 | No |
| autotest-EP02 round 3 (voice at 1.1, photographic cutaways, presenter-v2.3 stills, retimed storyboard) | 2026-11-28 | 4 | 4 | 3 | 3 | 4 | 4 | 3 | Yes, at the minimum on E, G and S |

EP02 had passed every lock and scored 90 at B9Q, yet the operator saw it as AI. The automatic
gates and the agent reviewers both missed what a person saw, so every task ends with a clip
the operator watches.

## 4. Ruled out, and why

| Candidate | Why it was dropped | Where |
|---|---|---|
| LTX-2.5 audio-to-video | Lip-sync 0.043–0.522 with no constant lead; identity under 0.70; face sharpness 47–52 | 04-LTX, 05-SELECTION |
| MuseTalk over generated motion | Identity under 0.70; it softens the face | 05-SELECTION E8 |
| MuseTalk on the cartoon cast | Its face detector fails on the cast | E54 |
| EchoMimicV3 | Rejected on 2026-11-21 | E3 |
| Wan 2.2 TI2V-5B for hero shots | Its 49 frames stretched over a shot read as stills | 2026-12-05; retired 2026-12-30 |
| SeedVR2 3B restoration | Identity drifted (0.803 to 0.777) and noise rose | E43 |
| CodeFormer, GPEN, GFPGAN, RestoreFormer++ | Their licences forbid commercial use | 08-MOUTH, E28 |
| Real-ESRGAN on the photographic presenter | It oversharpens the face; it is kept for the cartoon cast only | 06-PIPELINE, E13 |
| presenter-v3 to v3.2 (a different start still per framing) | Cuts passed, but the wide shot lost identity (0.642) and the close shots fell under the sharpness floor: LongCat's 832x480 frame is too small for both | 12-STILLS-RENDER, 13-V32 |
| ZONOS3-Mini Hindi voice | No clearer than Kokoro's Hindi voices and about 20 times slower | E51 |
| MiniMax H3 | Its licence excludes the EU, UK, Korea and the US | 09-LANDSCAPE |
| Free cloud GPUs, and the free tiers of Kling and Hailuo | Card required, automation or deepfake bans, too little time; or watermarked and non-commercial | 09-LANDSCAPE |

The model watch keeps its own list (`ops/model-watch.yaml` › `ruled_out`), so the scout never
proposes these again without new evidence.

## 5. Lessons that still steer the work

- **A metric pass is not a quality pass.** The "empty mouth" passed every metric until
  `mouth_detail` was added (08-MOUTH). Watch the clip as well as reading the numbers.
- **LongCat runs at cfg 1.0, so only its positive prompt steers it.** Its negative prompt,
  "subtitles" included, does nothing. The text gate (`checks/text_gate.py`) draws a clip again
  when lettering appears in it.
- **Timed acting direction in the prompt lifts head and body motion.** Write a sequence of
  visible actions with end points, keep gestures at chest height, and use no quoted words
  (10-LIVELY, E31–E39).
- **Seeds move a shot's yaw by about 2°.** A shot that misses its yaw floor needs a new
  prompt, not more takes (E49, E50).
- **Approved start stills hold identity better than stills drawn per episode** (SFace
  0.62–0.72 per episode against 0.77–0.83 approved). A painted episode style must never paint
  the host (`host_style`).
- **Run one heavy GPU job at a time, under `scripts/run_capped.sh`.** The host has crashed with
  bugcheck 0x154 during long renders.

## 6. Where the full write-ups are

| File in `archive/video-quality/` | What it holds |
|---|---|
| 01-REFERENCE.md | The reference reel profiled shot by shot; the benchmark table with how each floor was set; the rubric levels; the operator's scores |
| 02-AUDIT.md | Audit of the first presenter implementation and its spikes |
| 03-LONGCAT.md, 04-LTX.md | LongCat 1.6 and LTX-2.5 evaluated as presenter models |
| 05-SELECTION.md | The bake-off on three lines and the choice of LongCat with S2V as fallback |
| 06-PIPELINE.md, 07-VALIDATION.md | The presenter pipeline in the studio, and one full video validated against the reference |
| 08-MOUTH.md | The empty-mouth metric, its cause and the medium-shot route fix |
| 09-LANDSCAPE.md | What other projects do and what can be borrowed for free |
| 10-LIVELY.md | Acting direction, the post camera, and presenter-v2 and v2.1 |
| 11-STILLS-SEEDS-RESTORE.md, 12-STILLS-RENDER.md, 13-V32.md | Per-framing stills, best-of-N seeds, SeedVR2, and presenter-v3 to v3.2 (not adopted) |
| 14-FACELESS.md | How a faceless-shorts product makes its videos (the F1 and F2 research) |
| EXPERIMENT-LOG.md | Every render, E1–E56, with its settings and scores |
