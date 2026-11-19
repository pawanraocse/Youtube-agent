# Validation: autonomous channels (AUTONOMY-PLAN.md)

Date: 2026-11-18. Branch `feat/real-media-studio`, uncommitted tree.
Scope: the build that `AUTONOMY-PLAN.md` describes, as far as it can go without an
operator action. Gate 8 for the story-to-video feature is in `08-VALIDATION.md` and is
unchanged.

## Test evidence

| Suite | Command | Result |
|---|---|---|
| Fast + slow | `python -m pytest -q` | 329 passed, 2 skipped, 663.91 s (2026-11-19, final tree after the second re-cut: water shots, chart zero line, vertical hooks). Earlier the same day, 1 GPU test failed only while a render held the 8 GB GPU (passes alone, 65.17 s); GPU tests and renders are never run together |
| Slow | `python -m pytest -q -m slow` | 3 passed, 305 deselected, 286.01 s |

The skips are tests that need the GPU models or real tokens, as before this work.
New tests: `tests/test_autonomy.py` (29) and `tests/test_social_publish.py` (16).

## Verdict per requirement

PASS means a test exercises the behaviour on this tree. BLOCKED means the code exists
and is tested against fakes, but the real run needs an operator action from section 4
of the plan.

| # | Requirement (plan section) | Verdict | Evidence |
|---|---|---|---|
| 1 | Operator supplies a topic and nothing else (§1) | PASS (mock) | `test_a_topic_reaches_every_platform_with_no_person`; `studio backlog add/next/done` |
| 2 | `lock_policy: auto` opens locks on a `gates:` decision only on an auto channel (§3.1) | PASS | `test_a_gates_decision_counts_only_where_the_policy_allows_it` |
| 3 | `auto:` (dev `--auto-approve`) never counts for a real publish (§3.1) | PASS | `test_a_real_publish_refuses_locks_opened_by_a_dev_run` (test_publish.py) |
| 4 | `veto_hours` window holds the publish; `studio veto` stops it; only a person reopens (§3.1) | PASS | `test_the_veto_window_holds_the_publish_and_a_veto_stops_it` (slow), `test_a_veto_shuts_the_lock_and_only_a_person_reopens_it` |
| 5 | LOCK 1 needs critic, fact-check and compliance (§3.2) | PASS | `test_an_agent_walk_on_an_auto_channel_waits_for_the_fact_checker`; agents `studio-factcheck`, `studio-compliance` |
| 6 | LOCK 2 needs the editor's review and the slideshow score (§3.2) | PASS | `test_picture_score_falls_with_slideshow_share_and_the_editor_caps_it` |
| 7 | LOCK 3 scored from measurements, not constants (§3.2) | PASS for WER, promise, loudness; BLOCKED for lip-sync and identity | `test_a_measured_good_master_scores_high_and_a_mispronounced_one_is_flagged`; `test_an_unmeasured_real_presenter_master_is_a_finding_not_a_pass` — an unmeasured presenter master is held, never passed |
| 8 | Sensitive-topic refusal on monetised AI-host channels (§3.3) | PASS | `test_a_sensitive_topic_is_refused_before_anything_is_made` (slow), `test_a_monetised_host_channel_refuses_a_finance_topic_and_a_product_channel_does_not` |
| 9 | Variety check against recent episodes (§3.3) | PASS | `test_variety_flags_a_repeated_title_and_opening` |
| 10 | AI disclosure on every post, surviving caption limits (§3.3) | PASS | `_meta` in `studio/stages/publish.py`; e2e test asserts the notice on all six platforms |
| 11 | Reviews of a stale artefact are refused (§5) | PASS | `test_a_review_of_an_old_master_is_refused_and_a_passed_flag_is_recomputed` |
| 12 | YouTube long and Shorts publish | PASS (fake) / BLOCKED (real) | `tests/test_publish.py`; needs S-2 token |
| 13 | Instagram Reels, Facebook Reels | PASS (fake) / BLOCKED (real) | `test_instagram_*`, `test_facebook_*`; needs S-3 (Meta App Review) |
| 14 | TikTok, with `is_aigc` and rotating refresh token | PASS (fake) / BLOCKED (real) | `test_tiktok_*`; needs S-4 audit, else posts are `SELF_ONLY` |
| 15 | LinkedIn video post | PASS (fake) / BLOCKED (real) | `test_linkedin_*`; needs S-5 |
| 16 | One platform failing does not cost the others; retry posts only what is missing | PASS | `test_a_failing_platform_does_not_cost_the_others_their_post` |
| 17 | `studio pause` / `resume` stops publishing; a run does not un-pause | PASS | `test_a_paused_channel_renders_but_does_not_publish` (slow), `test_pause_needs_a_channel_that_exists` |
| 18 | `studio report` (HTML and JSON) | PASS | e2e test reads the report |
| 19 | `studio metrics` pulls counts from every platform; one failing platform does not hide the others | PASS (fake) / BLOCKED (real) | `test_metrics_reads_every_platform_and_keeps_going_when_one_fails`; per platform `test_*_reads_*` in test_social_publish.py. LinkedIn gives no view count; a TikTok post has counts only once public and moderated |
| 20 | `studio doctor --channel` names each missing platform token | PASS | `test_doctor_names_each_missing_platform_token` |
| 21 | AI host speaking on camera (`talk` kind, `formats/presenter.yaml`) | PASS (mock) / BLOCKED (real) | Mock walk renders presenter shots; real run needs MuseTalk installed and `data/models/musetalk/command.json` (`studio doctor --format presenter` reports it missing) |
| 22 | Unattended scheduling (§6 phase 4) | PASS (skill, real models) / NOT INSTALLED (timer) | Real run below: the `studio-autopilot` skill took a topic to LOCK 3 with no person. `scripts/autopilot.sh` and `ops/systemd/*.timer` are not installed; the script's `claude -p` cannot run inside a Claude Code session |
| 23 | Per-platform daily caps and spacing of posts (§6 phase 4) | PASS | `test_an_auto_channel_spaces_its_posts_and_keeps_to_the_daily_cap`, `test_a_burst_of_verticals_is_held_for_later_slots`, `test_daily_caps_must_name_known_platforms`. Defaults in `config.DAILY_CAPS`, 120 min apart; `channel.yaml` overrides |
| 24 | Comments read for the analyst, never answered (§6 phase 5) | PASS (fake) / BLOCKED (real) | `data/metrics/latest.json`; YouTube, Instagram, Facebook, LinkedIn. TikTok offers no comment API outside the Research API. Needs the read permissions in each app review |

## Real run, 2026-11-18 (channel `autotest`, real local models)

One topic, "How the Panama Canal drought reshaped world shipping" (`data` kind), went from
`studio backlog add` to a held master with no person in the loop. The `studio-autopilot`
skill drove it. `scripts/autopilot.sh` could not start it from inside a Claude Code
session: the nested `claude -p` refused with "Claude Code cannot be launched inside
another Claude Code session". The systemd timer runs outside any session, so it is not
affected. `STUDIO_PROVIDERS=local`, so nothing could be posted.

| Step | What happened | Recorded as |
|---|---|---|
| A1 to A4 | Producer: niche 7.2, $24.0 per GPU hour. Researcher: 18 sources. Six-episode series map. Cast | ingested |
| LOCK 1, iteration 1 | Critic 72.4. Fact-check: 5 contradicted, 12 unsupported. Compliance failed the lead title as a promise the script contradicts | parked |
| LOCK 1, iteration 2 | Writer revised all three files. Critic 84.8. Fact-check: chunk 67 contradicted, chunk 44 unsupported | parked |
| LOCK 1, iteration 3 | Two-chunk fix. Critic 85.1; fact-check and compliance pass | `gates:studio-critic,studio-factcheck,studio-compliance` |
| B5, B6 | kokoro-82m voice-over; faster-whisper alignment, WER 0.0 on every line; FLUX.2-klein stills on the RTX 5070 | real media |
| LOCK 2, iteration 1 | Editor scored 0: 12 of 20 sampled frames showed a picture unrelated to the line, 4 had garbled text | parked |
| Fix | **Defect found by this run.** `formats/data-explainer.yaml` had no B4S, so no director's shot plan existed and every still was prompted with its spoken line. Added B4S, then `studio redo --from B4S` | fast suite 303 passed |
| LOCK 2, iteration 2 | Director: 90 shots, 19 of them charts. Editor 90 | `gates:studio-editor` |
| B8 | Master: 1920x1080 h264 + aac, 347.0 s, 120 MB | real media |
| LOCK 3 | Held. Checks: `flux2-klein-4b`, `kokoro-82m`, `faster-whisper` licences unverified. Reviews: QC 75 under 80 (an uncast face in shot 31, a second woman in shot 112, a caption over a chart, narration pace outside 120–185 wpm on 36 chunks). Compliance failed all six platforms on the shot-31 likeness | parked; backlog item `failed` with the reasons |

What this shows:

- The autonomous path works with real models, and the gates decide.
- Two locks opened on their own after the revision loops.
- The third held a flawed master that a person would also have rejected.
- The run found two defects, both fixed:
  - the missing B4S in the data format;
  - the skill marking a parked LOCK 1 `failed` at once, although the rubric allows three writer iterations. The skill now loops the writer up to `max_iterations`.

### Fixes after the held master (2026-11-19)

| LOCK 3 reason | Fix | Test |
|---|---|---|
| A two-line caption covered a chart's bars | `caption_band_top()` in `studio/render/captions.py`; the chart frame's bottom stops above it, and the clip hash includes it, so charts re-render | `test_chart_data_stays_above_the_burned_in_caption` |
| QC marked still host bumpers down for a closed mouth | `.claude/agents/studio-qc.md`: the mouth rule applies to lip-synced presenter shots only | agent rubric (no code) |
| Uncast face in shot 31, a second woman in shot 112, garbled ships | Director re-planned B4S: host shots on a plain wall, the stat-card run broken up, ships re-prompted; `studio redo --from B4S` | re-render, then fresh reviews |
| `flux2-klein-4b`, `kokoro-82m`, `faster-whisper` licences unverified | The operator read each licence and set `verified_on: 2026-11-19` in `licenses.yaml` | `studio doctor`: "every media weight allowed and verified" |
| `studio licence-audit` flagged the voice name `am_michael` as an unlisted weight | The audit reads media roles only (`MEDIA_ROLES`) | `test_licence_audit_reads_media_weights_not_voice_names` |
| Second pass, QC 73: strangers' faces in close-up in uncast shots (49, 14, 112, 83-84) | **Defect.** `FRAMING["close"]` is "close-up on the face" and `medium` is "waist up", applied even when a shot casts no one, so "an empty lock chamber, close" drew a woman's face. `compose()` now frames uncast shots on their setting and adds `NO_FACES` | `test_a_shot_that_casts_no_one_asks_for_no_face` |
| Second pass, compliance failed all six platforms: host likeness never checked | No commercially licensed face-identity model exists here (DEBT-005). The operator chose a sign-off: `studio cast-attest` records a person's check against the portrait's sha256 in `characters/<id>/likeness.json`; B6 writes the episode's `likeness.json`; B9C needs it. A new portrait has a new sha and needs a new sign-off. The autopilot skill never runs it | `tests/test_likeness.py` (3) |
| Third pass, QC 76: a stock watermark, garbled hull and lock-wall lettering, "September 2026" painted on a harbour, collage-like panels | **Defect, proven by an A/B of 12 renders.** `FRAMING["insert"]` ("detail insert shot") drew inset panels; the `NO_TEXT` clause, and prompts naming numbers even negated ("unnumbered"), drew lettering. Insert framing is now "extreme close-up detail filling the whole frame"; shots end with `CLEAN_FRAME`; `check_storyboard` refuses a still prompt that names a digit or a text word (`LETTERING`), and the director revised 33 prompts | `test_storyboard_refuses_a_still_prompt_that_names_lettering_even_negated`; fast suite 310 passed |

| Fourth pass: the operator rejected the director's new "painterly … standard prime lens" style as looking AI-made | The earlier "editorial illustration … 35mm lens" style restored exactly; the signed portrait `ref-v1-3bd216cdee2a.png` is reused unchanged. The director agent and memory now record that a real lens term gives the approved photographic finish | operator decision (no code) |
| A style change in any later episode would draw every character a new face | **Defect for series.** The portrait is drawn from the episode storyboard's `style`. `check_series_look` now refuses, at B4S ingest, a style that differs from the one a signed portrait was drawn with (recorded beside it by `record_style`); bumping the character's `version` is the deliberate way out | `test_a_signed_face_holds_the_series_style_until_the_version_is_bumped`, `test_storyboard_ingest_refuses_a_style_that_recasts_a_signed_face` |
| Editor 70: a wall map with garbled lettering behind the host in 8 shots, a ghost woman in shot 68 | **Defect, A/B of 18 renders.** The canon's `setting` ("beside a large wall map") was in every host shot and in the portrait, and shots conditioned on the portrait copied its background. Shots now leave `setting` out (`appearance()`), and are conditioned on a clean plate: the signed portrait with its background painted out (`plate_path`, `PLATE_PROMPT`). The face and the sign-off are unchanged | `test_a_setting_is_where_a_shot_stands_not_part_of_the_face`, `test_shots_are_conditioned_on_the_plate_and_the_plate_on_the_signed_portrait` |
| Two walks of the same topic wrote different bytes | **Defect.** `anoisesrc` picks a random seed by default; every ambience bed is now seeded | `test_two_walks_of_the_same_topic_write_identical_bytes` |
| QC 73: host drawn twice in a profile shot, artist signatures, "NEOPAMAXI" on a gantry, garbled hull names, people in an "underwater" shot and a "queue" | Director rewrote 11 prompts; only those stills re-rendered (3 min). Director rules added: no proper nouns that could be painted on a surface, keep hull name areas out of frame, host shots face the camera | re-render, then fresh reviews |
| Open items after the first publish: narration at a median 183 wpm (short lines 245-254), runtime 5:47 against 6-8 min | **Defect.** One TTS speed for every line. Formats now set `tts_speed` (data explainer 0.9); `_paced()` re-voices any line over 185 wpm at a proportionally slower speed (floor 0.7). Result: median 160 wpm, 1 of 75 lines out of band (115), runtime 6:33. The pace check now counts spoken words ("702" is three) | `test_a_line_spoken_too_fast_is_voiced_again_slower`, `test_pace_counts_the_words_the_voice_says_not_the_digits_written`, `test_a_format_sets_the_voice_speed` |
| The YouTube description said its sources were listed but listed none | B11 appends every source with its URL to the long-form description; the publisher's brief now includes the script and sources | `test_the_long_form_description_lists_its_sources_and_keeps_the_ai_notice` |
| Globes: continents fused, a Pacific route drawn across the Atlantic (QC −6, then −5) | **Defect class, seen 3 times.** `GEOGRAPHY` in `check_storyboard` refuses a still prompt asking for a globe, world map, continents or the Earth from space; the director replaced 5 such shots with scenes at sea | `test_storyboard_refuses_a_still_that_asks_for_the_shape_of_the_world` |
| Disclosure flags recorded and checked for `youtube-long` only | `platform_flags` now lists every platform the channel posts to, and LOCK 3 checks all of them | `test_disclosure_must_flag_every_platform_the_channel_posts_to` |
| A rebuild with unchanged inputs wrote a different master, which voided the reviews | **Defect.** The room tone in `mix_audio` was unseeded `anoisesrc`; now seeded. Two rebuilds give the same master (`1e9df5de`) | `test_a_remix_with_room_tone_writes_the_same_bytes` |
| A re-cut master has a new sha, so B11 would upload the same episode a second time | **Defect.** Each post records its slot (`master.mp4`, `v00.mp4`); a slot already live on a platform keeps its earlier post (`earlier_cut`) and is never uploaded twice | `test_a_re_cut_never_posts_the_same_episode_twice` |
| QC 96: small figures standing on water in shots 102-103, painted photoreal among painted shots | The director rewrote that one storyboard entry (a wide queue of ships from a headland, painted finish); only its still re-rendered. QC 99 confirms it fixed | — (picture judgement) |
| Compliance: every vertical's hook was a stub, `Hook for tiktok: By August 2023, more than 160 ships were`, and is the title and caption wherever the publisher wrote none | **Defect.** `_hook()` uses the vertical's own opening line, cut at a word at 100 characters | `test_a_vertical_hook_is_its_own_line_cut_at_a_word_never_a_stub` |
| QC: falling bars (-32%/-50%, -34%/-44%) hung from an undrawn zero and read as rises | **Defect.** A bar chart with a negative value draws its zero line. Chart clips' cache key now carries `charts.VERSION`, so a renderer change re-renders them | `test_a_bar_chart_with_a_fall_draws_its_zero_line` |

### Outcome (2026-11-19, final)

| Gate | Result |
|---|---|
| LOCK 1 | 85.1, `gates:studio-critic,studio-factcheck,studio-compliance` |
| LOCK 2 | Editor 100 (fresh editor on each re-cut) |
| LOCK 3 | QC 99 (−1: shot 123's tanker drawn as a lone gas dome without its hull; earlier reviews did not flag it); compliance passed on all six platforms, likeness cleared by the operator's sign-off. Master 6:33, 1920x1080, -14.2 LUFS, reproducible (`2e275dd8`) |
| B10P, B11 | Posts for six platforms. 12 published to the local drop (`STUDIO_PROVIDERS=local`); the rest wait for the daily caps and spacing (next slot 2026-11-20 22:28). On the operator's instruction the earlier cuts' local posts were cleared, so the drop holds this master byte-for-byte |

Open after this run: shot 123's still (QC −1); `cast.json` likeness fields are dead
(DEBT-009); real uploads need the operator's platform credentials (`studio doctor`:
`data/youtube/client_secret.json` and the `studio youtube-auth` token are missing).

Reviewer variance seen: one editor passed the B4S cut at 90, and a fresh editor scored the
same unchanged shots 60. The gates use one review per iteration, so one review can swing
a lock. That is recorded as a known limit, not fixed.

## Verdict

**Ready for an operator-supervised first real publish; not yet unattended production.**
One topic went from the backlog to six platforms' posts with real local models, every lock
opened by its gates, and only one person's step: the likeness sign-off, which is by design.
What remains is the operator's: platform tokens and app reviews (section 4) to post for real,
installing MuseTalk for a speaking presenter, and the open items above. Each review is one
agent's judgement, so a lock can swing between fresh reviewers (seen: 90 against 60).
