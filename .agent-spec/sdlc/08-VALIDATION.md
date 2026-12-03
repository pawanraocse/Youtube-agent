# Validation — story-to-video-creator, re-run after faceless shorts — 2026-11-30

This re-runs gate 8 on the tree as of 2026-11-30. Since the 2026-11-16 record below, that tree
gained the autonomous channels (validated in `08-VALIDATION-AUTONOMY.md`), the presenter
renderers (`docs/video-quality/`, Tasks 1–9.10), and the faceless-shorts format and series
(ROADMAP F1 and F2, built this session). The 2026-11-16 verdicts below still stand except where
this section changes them.

## Verdict
**SHIP to the operator, for this session's scope.** No requirement in scope is FAIL. The whole tree is green after a one-line fix to the prop-references work's `c["role"]` lookup (`studio/core/briefs.py:382`, now `c.get("role")`): `484 passed, 2 skipped in 963.76s (0:16:03)`. One roadmap criterion is not met, and it is recorded under open risks
rather than hidden: faceless F1's "no human step" needed three operator decisions on its first
real episode.

## Test evidence
| Run | Command | Result |
|---|---|---|
| Whole default suite, this tree | `.venv/bin/python -m pytest -q -p no:cacheprovider -p no:warnings -rs` | `1 failed, 483 passed, 2 skipped in 941.07s (0:15:41)`. The failure is `test_storyboard_ingest_refuses_a_style_that_recasts_a_signed_face`: `KeyError: 'role'` at `studio/core/briefs.py:382`, in the `props=` line the concurrent prop-references session added to this tree while it was still in progress. No test of this session's work fails. The 2 skips are the opt-in `STUDIO_SLOW` Wan tests |
| Whole default suite, after the `briefs.py:382` fix | same command | `484 passed, 2 skipped in 963.76s (0:16:03)` |
| Faceless tests | `.venv/bin/python -m pytest -q tests/test_faceless.py` | 12 passed, including the slow mock walk to B11 |

Before this session's fixes the default suite had 4 failures. 3 were `tests/test_text_gate.py`
fakes with no `fmt`, which this session introduced and then fixed by passing the master into
`_stills`. 1 was `test_the_a14b_weights_are_listed_but_unverified`: a stale expectation from
before the operator verified both A14B licences in `f56ceae`. It is now
`test_the_a14b_weights_are_listed_and_verified`.

## Traceability: changes since 2026-11-16
| Requirement | Verdict | Evidence |
|---|---|---|
| REQ-028 (word-level captions, ≥56 px, ≤2 lines, safe area) | PASS, extended | `test_word_cues_are_one_uppercase_word_held_to_the_next_unless_a_pause_ends_it` (one-word cues pass `check_captions` on the vertical spec), `test_the_phrase_style_line_is_unchanged_and_word_styles_set_their_own`, `test_an_unknown_caption_style_is_refused`. Live: EP01's 152 cues at 90 px, y 0.5 |
| REQ-029 (master meets numeric targets) | PASS, extended to a 9:16 master | `check_master` now also fails a vertical master over `max_seconds`. Live: EP01 is 1080x1920, 30 fps, 52.1 s, −14.4 LUFS, −1.5 dBTP (QC review). `test_a_mock_faceless_walk_posts_the_vertical_master_whole` |
| REQ-038 (verticals) | PASS for the faceless format | Its master is the vertical and B10 lists it whole: `test_a_mock_faceless_walk_posts_the_vertical_master_whole`. Long-form verticals are unchanged (autonomy record) |
| REQ-024 (hero budget) | PASS, extended | `test_the_storyboard_must_open_on_the_hook_motion` (opening motion plus the budget of 1) |
| REQ-016 (voices in config) | PASS, extended | `test_a_series_channel_sets_voice_art_and_captions_once` (channel `voice` overrides the format's narrator) |
| REQ-035 (music cleared where it posts) | PASS | B9 now checks a vertical master's clearance against the channel's vertical platforms, not `youtube-long` (`studio/pipeline.py` b9) |
| NFR-006 (per-format GPU hours) | NOT-TESTED, now measured for faceless | EP01: B5+B6 took 10 min 57 s; a four-still revision took 2 min 21 s. The format still declares the unmeasured 0.25 h |

## Roadmap items built this session (not gate-0 requirements)
| Item | Verdict | Evidence |
|---|---|---|
| F1 faceless format | Built; pass criteria partly met | Mock: `tests/test_faceless.py`. Real: faceless-stories-EP01 reached LOCK 3 on the gates' decision (QC 86, compliance passed on 4 platforms). Renders in minutes, and no lettering survived the text gate. **Not met:** "no human step" (see open risks) |
| F2 series and autopilot | Built and exercised | `test_an_empty_series_backlog_asks_the_producer_for_topics`, `test_a_channel_without_a_niche_gets_no_refill`, `test_a_series_channel_rejects_an_unknown_preset`. Live: refill → 3 producer topics → EP01 through every agent stage |

## Mechanical trace
`agent-spec-gate.py trace` lists REQ-010, 026, 030, 047, 048 and 050 as DROPPED. They are not
dropped: PRD §5 homes each in a milestone row, written as ranges and short numbers (`REQ-008–011`,
`026, 030`, `048`, `047`, `050`) that the trace's literal match misses. They stay DEFERRED,
decided in the PRD.

## Design conformance
- `graphify-cli.py services` reports one service, matching HLD §2's single deployable.
- The format stays the only place the stage list and the shape of a video are decided. The
  faceless master size, caption style and opening motion are format fields (`studio/core/config.py`
  `Format`), and a channel's series choices are `ChannelPolicy` fields applied through
  `ChannelPolicy.apply`. No pipeline code branches on the format's name.
- Providers are still chosen by config: `providers.build` sizes the camera and the hero from the
  master's `PlatformSpec`, and the pipeline cannot tell a portrait render from a landscape one.

## Open risks
- **F1 "no human step" is not met.** On EP01 the operator decided A1_COMMISSION, attested the
  invented character's portrait, and opened LOCK2 after three B7E rounds (70 → 85 → 100, held
  only by the per-dimension floor). The causes:
  - Shorts RPM puts every faceless topic under the `general` floor of $5 per GPU hour (about $3.4).
  - A new character always needs a person to attest it.
  - Recurring props have no reference image, so the tank drifted between shots. A separate
    session is adding prop references (task "Add prop references for faceless continuity").
    Until it lands, a story with a strong prop will keep needing LOCK2 from a person.
- **EP01 is published only as a local drop.** On 2026-12-03, after the operator set
  `veto_hours: 0`, B11 dropped the master for youtube_shorts, instagram_reels, facebook_reels
  and tiktok (`posted.json`). A real upload needs `STUDIO_PROVIDERS=live` and the platform tokens.
- **Procedural music is not cleared for LinkedIn** (`providers/music.py` `ALL_PLATFORMS`). A
  faceless channel that adds `linkedin` would fail B9 on clearance. The template channel does
  not post there.
- The 2026-11-16 NOT-TESTED items (REQ-009, 013, 014, 039, NFR-004, 006, 013) are unchanged.

---

# Validation — real-media studio (M1.5 + Phases 1–4) — 2026-11-16

## Verdict
**SHIP to the operator.** No requirement in scope is FAIL. The last three — REQ-023 (charts from a storyboard), REQ-024 (depth parallax) and REQ-027 (ambience under every scene) — were built, independently reviewed, and proven on a real-model run. AC-001's public step, a real YouTube upload, is NOT-TESTED, and only the operator can take it:
1. Set `verified_on` for each licence (now five, including `depth-anything-v2`).
2. Create the OAuth client and run `studio youtube-auth`.
3. Open the three locks with `studio approve`.

The studio blocks the upload until all three are done, by design.

## Traceability

### PASS: implemented, and a test proves it
| Requirements | Evidence (07-TEST-REPORT.md) |
|---|---|
| REQ-001, 003–006 (lane A and B text stages) | `test_agent_mode.py`, `test_briefs.py`, `test_checks.py`. Real agents ran A1–B4S for the fable; A1–A4 also ran for gstbuddy and Ramayana. |
| REQ-008 (characters by id, registry) | `test_storyboard_catches_an_uncovered_chunk_and_unregistered_face`, `test_prompt_takes_appearance_from_the_registry_only`, `test_prompt_never_carries_a_name_and_always_forbids_lettering` |
| REQ-012 (local TTS, Kokoro-82M) | `test_kokoro_writes_48k_mono_of_plausible_length`, `test_importing_kokoro_provider_does_not_import_torch` |
| REQ-015 (48 kHz mono, chunks level-matched) | `test_m15_media.py` level-match test; B5 `match_levels` |
| REQ-016 (voices in config) | `test_cast_catches_missing_look_unknown_voice_and_missing_host`. Voices come from `cast.json` and `formats/*.yaml` `narrator_voice`, never from code. |
| REQ-017 (an unchanged chunk is never re-synthesised) | `test_b5_speaks_each_chunk_in_its_speakers_voice`: a second pass synthesises nothing, and an edit re-voices only the edited line |
| REQ-018 (spoken forms) | `test_normalise.py`, including `test_years_before_1900_read_as_years_only_in_a_years_context` ("In the year 1499" had been read as a count; found by `studio audition`) |
| REQ-019 (voice audition) | `test_audition_speaks_one_passage_per_voice`; run live as `studio audition --voices am_onyx,bm_george` |
| REQ-025 (cuts on clause boundaries) | `test_cuts_inside_a_chunk_land_in_the_pause_after_a_clause`. Chunk edges are sentence ends, and cuts inside a chunk go to the pause after a clause. |
| REQ-020 (implausible duration flagged) | `test_m15_checks.py` duration tests. Live: the fable's `voice_report.json` flagged chunk 0 at 220 wpm. |
| REQ-021 (each character in its own voice) | `test_b5_speaks_each_chunk_in_its_speakers_voice` |
| REQ-023 (data shots as charts, crediting sources) | `test_a_chart_shot_must_carry_a_spec_citing_known_sources`, `test_a_chart_is_never_split_and_ambience_is_inherited`. Live: the `smoke3` chart shot was drawn by `render_chart` with its source label. |
| REQ-024 (stills with 2.5D parallax; hero budget) | `test_near_things_travel_further_than_far_things`, `test_screens_are_never_depth_warped`, `test_storyboard_catches_hero_budget_overrun`. Live: every `smoke3` still has a depth map. |
| REQ-027 (music ducked and high-passed; room tone and ambience under every scene) | `test_mix_highpasses_the_music_at_200hz`, `test_ambience_follows_the_shots_and_sits_far_under_the_voice`, `test_every_ambience_kind_renders`, `test_mix_carries_the_ambience_bed`. Spot foley synced to on-screen action is not generated; the scene bed is what sits "beneath every scene" (see `render/ambience.py`). |
| REQ-028 (word-level captions, ≥56 px, ≤2 lines, safe area) | `test_cues_pass_check_captions_on_both_geometries`, `test_no_orphan_word_and_no_line_ends_on_a_weak_word`, `test_burn_captions_renders_a_file` |
| REQ-029 (master meets numeric targets) | `test_production_standard.py`. Live: the fable master is 1920x1080, 30 fps, -14.1 LUFS, -1.4 dBTP, and passed `check_master`. |
| REQ-031 (locks open on human decisions only) | `test_gates.py`, `test_a_real_publish_refuses_locks_opened_by_a_dev_run`, `test_a_dev_decision_never_satisfies_a_real_publish`, `test_redo_reruns_from_a_stage_and_resets_only_later_locks` |
| REQ-032 (checks before critic, writer ≠ critic, 3-round cap) | `test_a_failing_critique_loops_to_the_writer_then_escalates_at_the_cap`, `test_the_critic_cannot_declare_itself_at_the_cap`, `test_malformed_critiques_do_not_use_up_iterations`, `test_a_critique_of_an_older_draft_is_rejected_at_ingest`. Live: the fable went 71.3, 77.8, 79.3, then escalated. |
| REQ-033 (story rubric) | `rubrics/story-v1.yaml`; its dimensions are enforced by `_check_critique` (the `test_cli_lanes.py` B4 tests use them) |
| REQ-034 (weights commercially licensed and human-verified) | `check_licences` tests in `test_checks.py`. Live: LOCK 3 blocks on the four unverified weights. |
| REQ-035, REQ-049 (music cleared; own-work procedural score) | `test_procedural_music_is_cleared_everywhere_and_the_right_length`, `test_loop_frequencies_are_periodic_in_the_loop` |
| REQ-036 (AI disclosure) | `test_m15_checks.py` disclosure tests, `test_upload_is_unlisted_and_declares_synthetic_media` |
| REQ-046 (resume without redoing work) | `test_state.py`, `test_agent_mode.py`. Live: three render crashes resumed with stills kept, and `redo --from B5` reused all 23 clips. |
| NFR-001, 002, 003 (free, local, fits the machine) | Measured on the fable render: no paid API, no network after the weights, and a VRAM peak of 7735 MiB against 8151 (`test_flux_with_references_then_wan_in_one_process`) |
| NFR-008 (simple; dependencies justified) | No framework. The `media` extra is declared in `pyproject.toml` and justified in CONSTITUTION §2 (fixed at this gate: it was missing). |
| NFR-009 (no reference code) | The gate 6 independent review found none |
| NFR-010 (suite runs without weights) | `test_the_cli_and_every_provider_import_no_media_library`. Every weight-dependent test carries a `needs_*` skip marker. |
| NFR-014 (loud failure, nothing misleading) | `test_missing_weight_names_the_path`. Every producing writer now writes to a temp file and renames, fixing gate 6 finding "clips". |

### FAIL: in scope, not implemented
None.

### NOT-TESTED: implemented, and nothing proves it
| Requirement | Why |
|---|---|
| REQ-009 (a character is recognisable across scenes) | No deterministic identity check (DEBT-005: the ArcFace weights are non-commercial). By eye, the lion and the mouse hold across all 22 fable shots. |
| REQ-013, REQ-014 (pause ±10 ms; timeline ±20 ms) | `_concat_with_silence` builds both, but no test measures the tolerances. |
| REQ-039 (YouTube upload) | The protocol is proven against a fake transport. A real upload needs the operator's OAuth client. |
| NFR-004 (production quality) | The numeric targets are met; the operator's LOCK 3 sign-off has not happened. |
| NFR-006 (per-format GPU hours) | Measured for ai-film: 2.0 h for a 67 s film. character-narrative and data-explainer are still unmeasured. |
| NFR-013 (identical inputs give identical outputs) | Seeds come from content hashes, and reuse is proven by `redo`. Bit-identical regeneration has not been tested. |

### DEFERRED: consciously out of scope, recorded in the PRD §5 roadmap
Unchanged from the 2026-09-27 record:
- REQ-002, 007, 010, 011, 022, 026, 030, 037, 038, 040–045, 047, 048, 050, 051
- NFR-005, 007, 011, 012, 015

The mechanical trace's "DROPPED" list (REQ-009, 010, 026, 030, 047, 048, 050) is that same roadmap, not an oversight. REQ-009 is NOT-TESTED above, because the casting work this cycle partly built it.

## The operator's request, mode by mode
| Mode | State | Evidence |
|---|---|---|
| 1. A topic becomes research, seasons and episodes, then a finished video ("Ramayana") | Built. Seasons restart numbering, and `expand` creates every season's episodes. | `test_seasons_restart_numbering_and_must_be_contiguous`, `test_expand_creates_every_season_with_series_steps_recorded`, `test_brief_for_a_later_season_reads_that_season_folder`. Ramayana A1–A2 ran with real agents; the operator stopped the content run, since that example was illustrative. |
| 2. A product feature becomes an engaging video (gst-buddy) | Built: `product-story` format and `product` pack. gstbuddy A1–A4 ran with real agents. | Real screens must be captured for `asset` shots (DEBT-007); the studio never draws a fake UI. |
| 3. A full AI film with AI characters | Built and proven end to end | `fablelab-EP01`: 22 Wan 2.2 shots with locked characters, narrator voice, captions, score and mix, master at LOCK 3 |

## Design conformance
- One service, the `studio` CLI. Agents and skills call it over `--json`, as HLD §1 designs, and `graphify-cli.py services` reports one service.
- Provider Protocols hold. `HybridVideo` routes `aivideo` shots to Wan and everything else to camera moves, and the pipeline cannot tell which ran.
- **New since the LLD:**
  - B4S storyboard stage;
  - A1 commission;
  - B4 escalation at the cap;
  - `studio redo`;
  - `studio expand`;
  - `--season`;
  - NF4 weights saved once.
  Each is recorded in 06-REVIEW.md. The LLD addendum (2026-11-15) predates the last four and should gain them.
- DEBT-006: `pipeline.py` is over the 400-line ceiling.

## Open risks
- **Licences unverified.** If a model card's terms differ from what `licenses.yaml` records, every master made so far would need re-rendering on a replacement model. LOCK 3 blocks until a person checks.
- **No automated identity or artefact check.** A merged face or a duplicated animal reaches LOCK 2, and only the operator's eye catches it. This happened twice in the fable.
- **A YouTube retry can duplicate an upload** (DEBT-008). Low risk while uploads are manual and unlisted.
- **WSL memory is shared with the desktop.** The VRAM cap and saved NF4 weights fixed the measured failures. A heavy IDE session during a render still slows it, but no longer kills or stalls it.

---

# Validation — story-to-video-creator — 2026-09-27

## Verdict
**DO NOT SHIP** — the feature is one unit into M1.5. Only T-8 (REQ-018) of the M1.5 build
units is implemented; every other M1.5 MUST is unbuilt or mock-only, so no episode can be
produced or uploaded (AC-001 unmet). This is the expected state mid-build, not a defect.

**The one thing this gate exists to catch — a silently dropped requirement — did not
happen.** The mechanical trace flagged 13 with no downstream mention; on inspection every
one is either the already-built M1 spine or a conscious PRD §5 deferral (see below). Zero
requirements are dropped-unnoticed.

## Traceability

Verdicts grouped; every REQ/NFR/US/AC appears once. Evidence is a test name
(`07-TEST-REPORT.md`), a `file:line`, or the decision record for a deferral.

### PASS — implemented and a test proves it
| Requirements | Evidence |
|---|---|
| REQ-018 (spoken-form normalisation, T-8) | `test_normalise.py` — the (written, spoken) table plus the no-glyph, empty-input, non-English-passthrough and large-number oracles |
| REQ-001 (topic → demand/sources/series) | `test_agent_mode.py`, `test_briefs.py` |
| REQ-003 (rights refusal) | `test_checks.py` (check_demand rights) |
| REQ-004 (packaging), REQ-005 (beats), REQ-006 (script/citations) | `test_briefs.py`, `test_checks.py` |
| REQ-031 (human locks), REQ-032 (checks-before-critic, rubric-immutable, 3-round cap) | `test_gates.py`, `test_briefs.py` |
| REQ-046 (resumable run) | `test_state.py`, `test_agent_mode.py` |
| REQ-029 / REQ-035 (production-standard + music-clearance **checks**) | `test_production_standard.py`, `test_checks.py` — logic proven; end-to-end on a real master is NOT-TESTED (AC-001) |
| NFR-010 (suite runs with no weights) | full suite green, 112 passed |
| NFR-014 (loud failure, no misleading output) | `test_checks.py::test_a_failed_loudnorm_probe_names_the_file...` |
| NFR-008 (no framework) | `graphify services` = 1 service, 0 deps beyond `pyproject.toml` |

### FAIL — in M1.5 scope, not yet implemented (scheduled, not broken)
Per the gate's rule "not at all = FAIL". These are the M1.5 units LLD §2.2–2.8 has designed
but no `/agent-spec-implement` cycle has built; several have mock-only coverage
(no partial credit):

REQ-012 (real TTS), REQ-013/014 (real pause/timeline — mock only), REQ-015 (chunk level
match), REQ-016 (config voices), REQ-017 (chunk cache), REQ-019 (voice audition), REQ-020
(duration check), REQ-023 (chart routing — renderer built, unwired), REQ-025 (real align),
REQ-027 (music mix), REQ-028 (caption burn-in — check built, render missing), REQ-034 (a
verified weight), REQ-036 (disclosure gate), REQ-039 (real YouTube publish — mock only),
REQ-049 (music source). NFR-004 (DramaBox quality on a real master).

### NOT-TESTED — no measurement taken yet
NFR-001/002 (free/local — provable only by a real run, AC-009), NFR-003/016 (VRAM / no-GPU
— unmeasured), NFR-006 (per-format GPU hours — unmeasured), NFR-009 (no reference code —
checked at each review gate, no automated oracle), NFR-013 (determinism — §3.2 run
outstanding), NFR-017 (dependency count — not asserted).

### DEFERRED — consciously out of M1.5, homed in PRD §5 milestone roadmap
| Milestone | Requirements |
|---|---|
| M2 | REQ-008, 009, 010, 011, 026, 030 |
| M3 | REQ-021, 024, 033, 048 |
| M4 | REQ-037 |
| M5 | REQ-022, 038, 040, 050; NFR-012 |
| M6 | REQ-007, 043, 044, 045, 047 |
| M7–M8 | REQ-002, 041, 042 (infra built), 051 |
| Post-launch measurement | NFR-005 (month 12/18 goals), NFR-007, NFR-011, NFR-015 |

### User stories & acceptance criteria
- **PASS:** AC-008 (`test_...no weights`), and the process check AC-010 is verified by the
  gate-6 review (no framework / no copied code) — recorded, not automated.
- **FAIL (M1.5, unbuilt end-to-end):** US-001 (topic→episode — research/script done, voice/
  picture/upload not), US-004/005/006 partial; AC-001 (real unlisted upload), AC-009/011/012
  (no-GPU run, loud-failure end-to-end, cost recording) — cannot run until the M1.5 units land.
- **DEFERRED:** US-002/003/007/008/009 and AC-002–007, AC-013–015 — later milestones per PRD §5.

## Design conformance
- **Service map:** HLD §2 specifies one deployable; `graphify services` reports exactly
  **1 service, 0 integration edges, 0 endpoints**. Conforms.
- **No new table:** HLD §3 / LLD §3 said M1.5 adds no DDL; the schema is unchanged (10
  tables). Conforms.
- **Leaf placement:** T-8 (`studio/text/normalise.py`) imports only stdlib — the import
  direction the LLD required, enforced by `test_pure_no_studio_imports`.

## Open risks
- **The whole M1.5 picture/voice/publish path is unproven** — 16 MUST items FAIL as unbuilt.
  Cost if wrong: the determinism assumption (NFR-013) behind the REQ-017 cache, and the
  8 GB/no-torch assumption (NFR-016), are both untested; if either breaks at build time the
  M1.5 effort estimate moves. Both are cheap to check early (the §3.2 run; a torch-free install).
- **Kokoro Hindi (Q-006) and whisper size (Q-009)** remain measurements, not decisions.
- No genuinely dropped requirement, so no hidden scope loss to recover.

## Note
Verdict DO-NOT-SHIP reflects an interim M1.5 build, not a broken feature. The pipeline
returns to gate 5 (`/agent-spec-implement`) for the next unit — LLD §2.2, KokoroTTS.
