# Test Report — real-media studio (M1.5 + Phases 1–4) — 2026-11-16

## Command
`STUDIO_SLOW=1 .venv/bin/python -m pytest -q -rs -p no:warnings`. This is the whole suite, including the GPU tests and the opt-in slow Wan tests. It must run on the project venv, because system python3 lacks kokoro-onnx, faster-whisper, torch and diffusers.

`.venv/bin/python -m pytest -q -p no:warnings` is the default suite. Its slow Wan tests skip unless `STUDIO_SLOW=1` is set.

## Result
- Whole suite: `201 passed in 276.02s (0:04:36)`, the final run after parallax, ambience and chart shots and their review fixes. Earlier runs: `193 passed` after the gate 8 fixes, and `178 passed` first.
- Default suite: `199 passed, 2 skipped in 155.81s (0:02:35)`. The 2 skips are `test_wan_hero_clip_is_conformed_to_the_shot` and `test_flux_with_references_then_wan_in_one_process`, both opt-in.

## Failures
None.

## Coverage
Not measured: the project has no coverage tooling (`pytest-cov` is not installed), and this gate does not add one.

## Gaps closed this gate and the gate 6 cycle
Each of these is a regression test for a defect a real sample found. A unit test written beforehand would not have caught any of them.
- `test_whisper_aligns_real_speech_to_the_script_words`: real Kokoro speech aligned by real Whisper (PyAV 19 decoder crash).
- `test_flux_with_references_then_wan_in_one_process`: B6's real model order in one process (WSL allocator failure).
- `test_a_critique_counts_only_for_the_script_it_scored` and `test_a_critique_of_an_older_draft_is_rejected_at_ingest`: a stale critique must not open LOCK 1.
- `test_a_failing_critique_loops_to_the_writer_then_escalates_at_the_cap`, `test_the_critic_cannot_declare_itself_at_the_cap` and `test_malformed_critiques_do_not_use_up_iterations`: the B4 loop and its cap.
- `test_below_floor_blocks_and_says_who_can_commission_it`, `test_a_human_commission_records_a_below_floor_film`, `test_a_commission_never_overrules_rights` and `test_an_agent_score_alone_never_commissions`: the A1 commission.
- `test_brief_for_a_later_season_reads_that_season_folder`: seasons 2 and later.
- `test_a_real_publish_refuses_locks_opened_by_a_dev_run` and `test_a_dev_decision_never_satisfies_a_real_publish`: the gate 6 BLOCKER.
- `test_redo_reruns_from_a_stage_and_resets_only_later_locks`: `studio redo`.
- `test_prompt_never_carries_a_name_and_always_forbids_lettering`: text drawn into frames.
- `test_no_orphan_word_and_no_line_ends_on_a_weak_word`: caption cue splitting.
- `test_a_chart_shot_is_refused_until_b6_can_render_one`.
- Added during gate 8:
  - `test_b5_speaks_each_chunk_in_its_speakers_voice` (REQ-021; also covers REQ-017's chunk cache);
  - `test_audition_speaks_one_passage_per_voice` (REQ-019);
  - `test_cuts_inside_a_chunk_land_in_the_pause_after_a_clause` (REQ-025);
  - `test_years_before_1900_read_as_years_only_in_a_years_context` (REQ-018, found by the audition);
  - `test_the_cli_and_every_provider_import_no_media_library` (NFR-010).
- Added for the last three FAILs:
  - `test_near_things_travel_further_than_far_things` and `test_screens_are_never_depth_warped` (REQ-024);
  - `test_ambience_follows_the_shots_and_sits_far_under_the_voice`, `test_every_ambience_kind_renders` and `test_mix_carries_the_ambience_bed` (REQ-027);
  - `test_a_chart_shot_must_carry_a_spec_citing_known_sources` and `test_a_chart_is_never_split_and_ambience_is_inherited` (REQ-023);
  - `test_room_tone_without_music_mixes` and `test_clause_snap_never_breaks_a_cap_when_no_gap_fits` (review fixes).

## End-to-end evidence (manual, recorded)
- **Proof run after the REQ-023/024/027 work** (`smoke3`, product-story, real models):
  - LOCK 3 reached in 444.5 s: B5 78.9 s, B6 365.1 s, B8 17.2 s.
  - Every still has parallax with its own depth map; one plotted chart shot; wind and interior ambience beds at -34.1 LUFS.
  - Master at -14.8 LUFS and -1.4 dBTP.
  - Blocked only by the unverified licences, which now include `depth-anything-v2`.
- **Media chain, canned text, product-story:** every stage ran on the real models as far as LOCK 3 in 861 s. The master is 94.9 s at 1920x1080 and 30 fps, with 48 kHz AAC audio, -14.8 LUFS and -1.5 dBTP.
- **Fable film (ai-film, `fablelab-EP01`), every agent stage A1 to B4S through the CLI:**
  - The critic scored 71.3, then 77.8, then 79.3, and escalated at the cap.
  - Render: 22 Wan clips at 5:08–5:13 each, VRAM peak 7735 MiB.
  - Master: 67.3 s at 1920x1080 and 30 fps, -14.1 LUFS, -1.4 dBTP true peak.
  - Only the narrator's voice (`bm_george`) is rendered. 20 caption cues.
  - LOCK 3 is blocked only by the unverified licences, which is correct.
- **`studio redo --from B5`** rebuilt voice, alignment, captions and master in 88 s, reusing all 23 content-addressed clips.

## Gaps remaining
- **A real YouTube upload** is not automated; it needs the operator's OAuth client. `tests/test_publish.py` proves the protocol against a fake transport, and the first real upload is a manual acceptance step.
- **Character identity across shots** has no deterministic check (DEBT-005: the ArcFace weights are non-commercial). It was verified by eye on the fable contact sheet, and it is reviewed at LOCK 2.
- **Generation artefacts:** a merged mouse and lion face in the cold open, and a duplicate lion in the last shot. These have no automated detector; LOCK 2 exists for this.
- **The full 2-hour film render** is evidence, not a CI test: too slow to repeat per change.
- **The YouTube retry after a lost response** (DEBT-008) is untested because it is unimplemented.

---

# Test Report — story-to-video-creator — 2026-09-27

Gate 7 for the current build state: M1.5 unit T-8 (the spoken-form normaliser) is
implemented; the remaining M1.5 units are designed (LLD §2.2–2.9) but not yet built, so
their absence is scheduled work, not an untested regression.

## Command
`python3 -m pytest`
(configured in `pyproject.toml [tool.pytest.ini_options]`; the project's only test runner.)

## Result
`112 passed in 48.78s` — verbatim from the runner's summary line. Zero failures, zero
skips, zero xfails.

## Failures
None.

## Coverage
Not measured — the project has no coverage tooling (`pyproject.toml` declares only
`pytest>=8.0`; no `pytest-cov`/`coverage`). This gate does not add one as a side effect.

## Gaps closed this gate
- `test_empty_string_is_unchanged` — LLD §2.1 boundary: empty input returns `""`.
- `test_non_english_passes_through_untouched` — LLD §2.1 error path: `lang != "en"` is
  returned unmodified rather than run through English number rules.

(The two MINOR defects found at gate 6 — the ≥10¹⁵ `IndexError` and the comma-grouped
decimal — already carry regression tests added that gate.)

## Gaps remaining
Deliberately, not defects — these units are not built yet; each is closed by its own
`/agent-spec-implement` cycle with a G2 test-first:

- **REQ-012 KokoroTTS**, **REQ-025 WhisperAlign**, **REQ-039 YouTubePublish** — real
  providers (LLD §2.2, §2.3, §2.9). Only the mocks are tested today.
- **REQ-023 chart routing** in `b6_shots`, **REQ-028 caption renderer**, **REQ-049 /
  REQ-027 MusicProvider + mix**, **REQ-036 `check_disclosure`**, **REQ-020
  `check_durations`**, **REQ-015 chunk level-matching** (LLD §2.4–2.8).
- **PRD acceptance AC-001** (a real uploaded episode) and **AC-009/011/012** (no-GPU run,
  loud-failure, cost recording) cannot be exercised until the above land.

The already-built spine (research→script, gates, resume, checks) remains covered by
`test_briefs`, `test_gates`, `test_checks`, `test_state`, `test_agent_mode`,
`test_production_standard`, `test_charts`, `test_schemas`.

## Next gate
`/agent-spec-validation` — acceptance against the original requirements.
