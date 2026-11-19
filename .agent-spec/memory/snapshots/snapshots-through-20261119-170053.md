# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-19. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

# Session Snapshot — 2026-11-19 17:05 (real run to publish: autotest-EP01)
## Session Summary
The real run of "How the Panama Canal drought reshaped world shipping" (channel `autotest`, real local models) went from a held master to published. All three locks opened on their gates: LOCK 1 85.1, LOCK 2 editor 100, LOCK 3 QC 91 with compliance passing on all six platforms. B10P wrote posts for six platforms. B11 published 12 posts to the local drop (`STUDIO_PROVIDERS=local`, so nothing reached a real platform), and the rest wait on the daily caps and spacing for the next run. The final tree's full suite (`python -m pytest -q`): 319 passed, 2 skipped, 639.21 s.

Fixes this session, each proven on the real run (details in `.agent-spec/sdlc/08-VALIDATION-AUTONOMY.md`):
- Stranger faces in uncast shots: `SCENE_FRAMING` and `NO_FACES` in `compose()`.
- Watermarks, collage panels and lettering: insert framing reworded, `CLEAN_FRAME`, and the `LETTERING` check at B4S. Proven by A/B.
- Likeness sign-off: the new `studio cast-attest` CLI and `studio/core/likeness.py`. B6 writes the episode's `likeness.json`, and B9C needs it. The operator signed `ref-v1-3bd216cdee2a.png`.
- Series look lock: `check_series_look` refuses, at B4S, a `style` that differs from the one a signed portrait was drawn with. The portrait's style is recorded in a sidecar by `record_style`. Bumping the character's `version` is the deliberate way out.
- Wall map behind the host: canon `setting` is left out of shots (`appearance()`). Shots are conditioned on a clean plate (`plate_path`, `PLATE_PROMPT`): the signed portrait with its background painted out. Proven by A/B.
- A redrawn portrait at the same version is conditioned on the signed one.
- Ambience noise is seeded, so two walks of the same topic write identical bytes again.
- New director rules: keep a real lens term for presenter explainers; never change `style` in a revision; no proper nouns on surfaces; keep hull name areas out of frame; host shots face the camera.

Corrections to my own work this session:
- I first left `setting` out of the portrait prompt too. That drew a new, illustrated face (`ref-v1-26ab56349522.png`) and lost the photographic finish, so I reverted it. The portrait prompt stays byte-identical, pinned by a test.
- The first series lock compared portrait file names. Once the prompt changed, it wrongly refused an unchanged style, so I switched it to recorded styles.

## Current Pipeline Gate
Gate 8: VALIDATION — feature: story-to-video-creator (autonomy validation updated)

## Last Task Completed
B11 local publish of autotest-EP01, and the outcome recorded in 08-VALIDATION-AUTONOMY.md.

## Files Changed
- studio/core/likeness.py: new. Holds attest, status, portrait_prompt and portrait_path, record_style and style_of, signed_names, and PLATE_PROMPT and plate_path.
- studio/render/shotplan.py: SCENE_FRAMING, NO_FACES, CLEAN_FRAME and appearance(); insert framing reworded.
- studio/stages/media.py: portrait via likeness, conditioned on the signed portrait; _plates(); shots use plates; likeness.json written at B6.
- studio/checks/__init__.py: LETTERING and check_series_look.
- studio/core/briefs.py: B4S runs check_series_look; B9C needs likeness.json.
- studio/__main__.py: the cast-attest command.
- studio/render/ambience.py: anoisesrc seeded.
- tests/test_likeness.py (new, 9 tests) and tests/test_story_units.py.
- .claude/agents/studio-director.md, studio-compliance.md; .claude/skills/studio-autopilot/SKILL.md.
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md.
- Nothing is committed.

## Open Items
- The master runs 5:47, under the format's 6–8 minutes.
- 36 of 75 chunks run above 185 wpm; the cold open and end hook run at 245–254.
- The YouTube description says sources are "all listed in the description" but lists none. The publisher brief has no script or sources list.
- `cast.json` still shows `likeness_checked_at: null` beside the real sign-off, which is bookkeeping drift.
- Shot 81's globe geography is garbled (QC −6).
- Unused drawn portraits in `channels/autotest/characters/host-01/`: `ref-v1-6cf71c1865d3.png`, and `ref-v1-26ab56349522.png` with its .json. Delete only with the operator's confirmation.
- The remaining scheduled posts go out on the next `make` or autopilot tick, from 2026-11-20 16:59.
- Reviewer variance: one review per lock can swing it (90 against 60 seen).

## Next Session: Load These Files
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
- studio/core/likeness.py, studio/stages/media.py (_ensure_references, _plates)
- .claude/agents/studio-director.md, studio-publisher.md

## Open Decisions Requiring Developer Input
- Platform tokens and app reviews (S-2 to S-5) are needed to post for real.
- Whether to commit this branch's work, and how.
- Whether to delete the two unused portraits.

# Session Snapshot — 2026-11-18 22:10 (first real autonomous run)

## Session Summary
Ran the first real, unattended episode on a new test channel `channels/autotest`
(`lock_policy: auto`, `STUDIO_PROVIDERS=local`), driven by the `studio-autopilot` skill.
The topic went from the backlog to a 1080p master of 347 s rendered with FLUX.2-klein,
kokoro-82m and faster-whisper. LOCK 1 opened on its third iteration (critic 85.1) and
LOCK 2 on its second (editor 90). LOCK 3 held the master, for unverified licences, a QC
score of 75 and a compliance failure on an uncast face. The backlog item is marked
`failed` with those reasons. The full trace is in `08-VALIDATION-AUTONOMY.md`.

## Current Pipeline Gate
Gate 8: VALIDATION (autonomy), with real-run evidence recorded

## Last Task Completed
Real end-to-end run, and fixes for the two defects it found

## Files Changed
- formats/data-explainer.yaml — added B4S. Without it there was no director's shot plan, no charts, and every still was prompted with its spoken line
- .claude/skills/studio-autopilot/SKILL.md — a parked LOCK 1 loops the writer up to the rubric's max_iterations instead of failing at once
- channels/autotest/ — new test channel, its backlog and episode EP01 (real media; master.mp4 is 120 MB)
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md — real-run section; row 22 updated
- Fast suite after the change: 303 passed, 2 skipped, 3 deselected

## Open Items
- QC marks still host bumpers down as "mouth closed" in formats with no lip-sync model; exempt them in the QC rubric
- scripts/autopilot.sh cannot be run from inside a Claude Code session (nested `claude -p` is refused); run it from a plain shell or the systemd timer
- Nothing is committed

## Next Session: Load These Files
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
- channels/autotest/episodes/EP01/qc_review.json, compliance_master.json

## Open Decisions Requiring Developer Input
- Read the licences and set verified_on for flux2-klein-4b, kokoro-82m and faster-whisper in licenses.yaml (human only)
- Platform tokens and app reviews (S-2..S-5) before STUDIO_PROVIDERS=live
- Choose a licensed face-identity model for the likeness check

# Session Snapshot — 2026-11-18 (autonomous channels: topic in, result out)

## Session Summary
Wrote `AUTONOMY-PLAN.md` and built everything in it that needs no operator action:
`lock_policy: auto` channels whose locks open on the gates' recorded decision, a veto
window and `studio veto`, `studio pause`/`resume`, sensitive-topic and variety refusals,
measured LOCK 2/LOCK 3 scores, publishers for Instagram, Facebook, TikTok and LinkedIn
(against fakes), the `live` provider set, per-platform captions (B10P), a `talk` kind with
`formats/presenter.yaml`, `studio backlog`, `studio report`, `studio metrics`, six new
agents, the `studio-autopilot` skill, `scripts/autopilot.sh` and systemd timers.
Then, on the Stop hook: per-platform daily caps and spacing (`daily_caps`,
`min_gap_minutes`, `Store.next_post_slot`), and `studio metrics` reading counts and
comments from every platform into `data/metrics/latest.json` for studio-analyst.
Fast suite 299 passed, 6 skipped; slow suite 3 passed.

## Current Pipeline Gate
Gate 8: VALIDATION — `08-VALIDATION-AUTONOMY.md`: every requirement built and tested
against fakes; real runs wait on the operator's setup (section 4 of the plan).

## Last Task Completed
Validation report, CONSTITUTION amendment (auto-channel locks, second broad `except`,
"never auto-publish from a dev shortcut"), status sections of both plans.

## Files Changed
- studio/stages/publish.py — rewritten: preflight, per-platform plan and captions, partial failure
- studio/autopilot.py — new: backlog, pause/resume, veto, report, metrics
- studio/providers/meta.py, tiktok.py, linkedin.py — new publishers
- studio/providers/__init__.py — `live` set, `social_publishers`, lipsync and identity slots
- studio/providers/youtube.py — `statistics()`
- studio/checks/policy.py, quality.py — sensitive, variety, promise, WER, picture and master scores
- studio/core/config.py, state.py — ChannelPolicy (`visibility`), `gates:`/`veto:` decisions
- studio/__main__.py — channel status kept across runs, `talk` kind, doctor `--channel`
- studio/doctor.py — platform token and MuseTalk checks
- formats/presenter.yaml, packs/general.yaml, licenses.yaml (musetalk, unverified), platforms/vertical.yaml
- .claude/agents/studio-{factcheck,compliance,editor,qc,publisher,analyst}.md — new
- .claude/skills/studio-autopilot/SKILL.md — new; studio-make updated
- scripts/autopilot.sh, ops/systemd/* — new, not installed
- tests/test_autonomy.py, tests/test_social_publish.py — new (45 tests)
- studio/providers/{meta,tiktok,linkedin,youtube}.py — `insights()` and `comments()` for studio metrics

## Open Items
- LinkedIn video views are not read (only likes and comments); TikTok has no comment API.
- A backlog item stays running until its last capped post, so the next topic waits for it.
- Real presenter masters are held at LOCK 3 until MuseTalk is installed and a licensed identity model exists.
- Nothing committed.

## Next Session: Load These Files
- .agent-spec/AUTONOMY-PLAN.md (§4, §6a)
- .agent-spec/sdlc/08-VALIDATION-AUTONOMY.md
- studio/stages/publish.py, studio/autopilot.py

## Open Decisions Requiring Developer Input
- AUTONOMY-PLAN §7: cloud spend, aggregator vs direct APIs, X, public video hosting (S-7), operator country (TikTok), `veto_hours` per channel.
- Whether the default daily caps in `config.DAILY_CAPS` suit each channel.

---

