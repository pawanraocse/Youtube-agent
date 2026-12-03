# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-29. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-28 (afternoon) — autotest-EP02 shots 14 and 82 fixed; the fourth cut passes B7E at 100

### Done
- The operator chose to fix shots 14 and 82 before going past B7E. The fourth cut passes B7E at 100/100 (pacing 8, continuity 8, line_match 9, variety 8; target_sha 5e01aee5aff39a56). The review is ingested. The pipeline is at state B6, awaiting nothing at B7E, and has not gone past LOCK2.
- Two prompt rewrites did not clear the figures. The first wording, "seen from the air … no people, no swimmers and no boats", gave a second boat in shot 14 and swimmers plus a small boat in shot 82. The second, with positive wording and a bridge-wing rail foreground for 82, gave about 15 tiny swimmer or buoy dots in the lower half of 14 and four passengers on the deck at the right edge of 82.
- The fix was a crop of the second stills. Shot 14 is c2cd2d7527532cfb.png cropped to (214,0,1067,480), and shot 82 is 8e32f64131575b34.png cropped to (0,45,1120,675), both resized to 1280x720. Each was written over its own content-addressed file in `stills/`. The uncropped stills and the two stale clips (aa6426c05766b691.mp4, b778e9855a3bdef3.mp4) were moved to the session scratchpad `orig/`, which a reboot clears.
- storyboard.json now holds the second prompts for shots 14 and 82, ingested as B4S.

### Corrections and gotchas
- B4S ingest refuses a prompt that names "lettering", so a "no signature, no lettering" clause cannot be used.
- A clip's cache key for a still in `stills/` is the still's file name, not its bytes (`studio/stages/media.py:310`). Replacing a still's bytes therefore needs its clip moved away before the re-render. The two cropped stills no longer match their hash. If `stills/` is ever cleared, the uncropped versions with figures come back.
- The `studio --json` flag goes before the subcommand. The `~/.claude/skills/studio-autopilot` symlink is broken.

### Open
- Whether to continue to B8. With `lock_policy: auto`, LOCK2 opens on the next `make`.
- The editor's remaining items (no points lost): shot 80's closing host is on screen 1.8 s and looks older; shot 14's `pan_left` makes the bow-left ship slide stern-first (`pan_right` fixes it with no new still); shots 27-28 run the same curve forward and back for 12.3 s. People appear in shots 33, 37 and 47.
- NO_FACES still needs its own code fix. None of the EP02 artefacts are committed.

### Load next session
`channels/autotest/episodes/EP02/edit_review.json`, `channels/autotest/episodes/EP02/storyboard.json`, `studio/stages/media.py`, `studio/render/shotplan.py`

### Later: shot 14's pan
- At the operator's request, shot 14 (storyboard index 14, chunk 11) changed from pan_left to pan_right on the same cropped still, because the ship slid stern-first. B4S was ingested, then redo from B6 and make. Only clip d6bc50462f207345.mp4 was rebuilt. The fifth cut passes B7E at 100/100 (pacing 8, continuity 8, line_match 9, variety 8; target_sha 024c984044ae54a0), and the ship now moves bow-first. B7E ingest prints `recorded: False` by design, because its stage spec sets records_step=False.
- The worst three are now: shot 80's closing host (1.8 s on screen, looks older); shots 27-28, where the same curve runs forward and back for 12.3 s; and shot 82's ships, which have no wake and look stopped. Nothing has gone past B7E.

### Later: B8
- The operator said to continue to B8. LOCK2 opened automatically (lock2_picture.json total 100.0, no findings). B8 produced master.mp4 (306.067 s, integrated loudness -14.1 LUFS, LRA 2.4 LU), master_clean.mp4, mix.wav, a procedural music bed, captions and disclosure.json. The run now stops at exit 4, awaiting B9Q (studio-qc) with B9 blocked.
- music.json's `cleared_for` lists youtube-long, youtube_shorts, facebook_reels, instagram_reels and tiktok, but not linkedin, which is one of autotest's platforms. This has not been checked against B10 or B11.

### Later: B9Q
- studio-qc passed the master at 90/100: promise 8, host 8, artefacts 9, voice 9 (target_sha 972004e0428febd0, which is the sha256 prefix of master.mp4). The review is in qc_review.json and was ingested with ok True. The worst three, also appended to channels/autotest/lessons.json:
  - Shot 80's host looks about ten years older and is on screen for 1.8 s.
  - Chunk 44 gives cargo owners, one of the two payers the promise names, only one hedged line with no figure.
  - Shots 27-28 replay the same curve for 12.3 s.
- QC also confirmed shots 14 and 82 are clean in the master, captions match the script on all 737 words, there are no black or frozen frames, and the lowest syncnet confidence is 0.80. The next `make` continues past B9Q. With STUDIO_PROVIDERS=local, nothing posts.

### Later: B9C and LOCK3
- studio-compliance passed B9C on all six platforms (category none, target_sha 972004e0428febd0), and the verdict is in compliance_master.json. Its notes, which do not block:
  - Title 2, "Slower Ships Burn 59% Less Fuel", over-generalises one calculated example. Prefer titles 1, 3 or 4 on LinkedIn.
  - Shot 43's generic desert strait sits under the Middle East line.
  - The music gap for LinkedIn comes from `ALL_PLATFORMS` in `studio/providers/music.py:25`, which omits linkedin, and `studio/checks/__init__.py:185` would flag it.
- The next `make` exited 2: LOCK3_MASTER is blocked by 9 licence checks (`studio/checks/__init__.py:227`). Every presenter model in licenses.yaml has `card_read` set but `verified_on: null`: longcat-video-avatar-1.6, longcat-whisper-large-v3, wan-umt5-xxl-fp8, wan-2.1-vae, wan2.2-s2v-14b-q4km, wan-wav2vec2-large-english and rife-4.25 (umt5 and vae are each counted twice). Setting verified_on is the operator's sign-off, so no agent sets it. The CLI prints only the first 4 findings (`studio/pipeline.py:178`); all 9 are in data/studio.db, in the gates table under LOCK3_MASTER.

### Later: LOCK3, B10P and B11
- The operator set verified_on 2026-11-28 in licenses.yaml for the seven presenter models, and also for opencv-sface, opencv-yunet and seedvr2-3b. The change is not committed. LOCK3 then opened, decided by gates:studio-qc,studio-compliance with total 90.0 and no findings. The LinkedIn music-clearance check did not block it; I had predicted it would, and I was wrong.
- studio-publisher wrote publish_plan.json, and it was ingested with ok True. The titles are:
  - youtube-long: "Fuel Nearly Doubled, So the World's Container Ships Slowed Down"
  - linkedin: "Why Ships Slow Down Every Time Fuel Gets Expensive"
  - the four short-form platforms: short titles the publisher wrote itself
  Candidate title 2's "59% less fuel" framing is in no title. The youtube-long caption says "presented by an AI host", and B11 adds its own AI notice too.
- B11 ran with STUDIO_PROVIDERS=local, so nothing was posted. It dropped 12 posts (master.mp4 and verticals v00-v02, each with a caption file) to EP02/drop/ and wrote posted.json. The other posts wait for the daily cap and spacing, with the next slot at 2026-11-29T16:26:19.
- Defect found: `b10_multiply` (`studio/stages/media.py:409-427`) makes one vertical per clippable vo_timeline *chunk*, not per clippable *beat*. The eight verticals run 4.367, 1.867, 0.967, 8.2, 3.6, 1.967, 6.034 and 1.6 s. The clippable beats run 18.9, 56.3, 52.9 and 98.5 s, across 48 chunks. A 1-second vertical is not a post. This code dates from commit 684da27, so EP01 is likely affected too. Not fixed.

### Later: the vertical fix
- Fixed at the operator's request. A new pure function, `_clip_spans` in studio/stages/media.py, joins each run of a clippable beat's consecutive chunks into one span. A run that would exceed the cap ends on the last chunk that fits, and a single chunk longer than the cap is cut at the cap. `b10_multiply` now uses it, still taking at most 8 spans.
- Tests: two new tests in tests/test_story_units.py. In tests/test_agent_mode.py:93 the mock walk now expects 4 verticals instead of 8; the 8 was the old per-chunk count. The full suite reports `420 passed, 2 skipped, 15 warnings in 940.65s`. Not committed.
- EP02 was re-cut with redo --from B10 and then make. The verticals now run 21.1 s (b1_cold_open), 60.667 s (b3), 58.367 s (b4) and 85.6 s (b5_payoff). The stale v04-v07 and the old verticals.json, posted.json and publish_plan.json are in the session scratchpad `old_verticals/`.
- Still open: posted.json keys each post by (platform, file name). The new v00-v02 are therefore treated as already posted, and drop/ still holds the old 4.4, 1.9 and 1.0 s clips. On a real channel, a vertical that is re-cut under the same name would never be posted again. publish_plan.json was not regenerated; B10P was not superseded by the redo.
- Correction: B11's ledger is the `posts` table in data/studio.db, keyed by (episode, platform, slot = file name), not posted.json. Skipping a re-cut under the same name is deliberate (`studio/stages/publish.py:53-58`): replacing a live cut is the operator's decision. It is not a bug.
- With the operator's explicit yes, I deleted EP02's 11 vertical rows from `posts`, all of which had mock:// ids. The youtube-long master row is kept. The database was backed up first to the scratchpad `studio.db.bak`, and the old drop/v00-v02 files were moved to the scratchpad `old_drop/`. The re-run dropped 12 posts: the master (306.067 s) plus v00 (21.1 s), v01 (60.667 s) and v02 (58.367 s) across the vertical platforms. v03 (85.6 s) and the rest wait for the next slot at 2026-11-29T16:48:53, when a later `make` drops them.

### Later: commit and status
- Committed `759e295` on feat/presenter-video-quality: the per-beat vertical fix (studio/stages/media.py, tests/test_story_units.py, tests/test_agent_mode.py), the licenses.yaml sign-off, and EP02's non-media outputs plus channels/autotest/lessons.json. The two test files passed first (37 passed). The agent-spec/.cursor harness changes, AGENTS.md, likeness.json, tests/test_presenter.py, tests/test_presenter_v2.py, renderers/presenter-v1.1, v2, v3, v3.1 and v3.2 yaml files and tests/test_presenter_v3*.py were left uncommitted because they are not part of this work.
- Task 10 still needs: the operator's rubric scores (L R E G I T S) of the EP02 master against the publish bar, the cutaway-versus-presenter-only comparison on one segment, the operator's approval, and the ROADMAP row update. Task 11 (acted scenes) has not started, and the operator decided to finish through Task 11 before publishing.

