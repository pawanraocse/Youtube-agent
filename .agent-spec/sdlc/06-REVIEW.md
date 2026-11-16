# Review — real-media studio (M1.5 + Phases 1–4) — 2026-11-15

Gate 6 review of the uncommitted work on `feat/real-media-studio`, covering:
- the real providers: Kokoro, Whisper, FLUX.2 [klein] 4B, Wan 2.2 TI2V-5B, KenBurns, procedural music and YouTube;
- captions, the mix, shot planning, and the cast and storyboard checks;
- seasons with `expand`, the A1 commission and the B4 escalation.

Two passes:
1. An independent reviewer read the diff cold, without having written it.
2. One real case was traced end to end by running it. That case is the ai-film sample "The Lion and the Mouse" (channel `fablelab`), taken through every agent stage, A1 to B4S. A canned-text product-story episode was also taken through every media stage with the real models, as far as LOCK 3.

The samples found four defects that no unit test could reach: rows 2–5 below.

## Verdict
APPROVED after fixes. Every BLOCKER and MINOR in the table is fixed and has a regression test, except the three left as debt. 164 CPU tests and 5 publish tests passed after the fixes.

## Findings
| Severity | file:line | Failure scenario | Fixed |
|---|---|---|---|
| BLOCKER | studio/pipeline.py `_gate`, `b11_distribute`; studio/core/state.py `gate_is_open` | A `--providers local --auto-approve dev` run opens LOCK 3. A later `--providers youtube` run without the flag skips to B11 and uploads, because the guards only looked at the current invocation. | yes: auto decisions are stored as `auto:<name>`; a real publish requires `human_only` locks, and B11 re-checks every lock (`test_a_real_publish_refuses_locks_opened_by_a_dev_run`) |
| BLOCKER | studio/providers/whisper.py `align` | faster-whisper 1.2.1 calls `av.open(metadata_errors=...)`, which PyAV 19 removed, so every real B5 crashed. Found by the media sample. | yes: decode to 16 kHz float32 with ffmpeg and pass an array (`test_whisper_aligns_real_speech_to_the_script_words`) |
| BLOCKER | studio/pipeline.py `_critic_score` | A rejected first-draft critique left on disk (71.3, failing) let the rewritten script walk to LOCK 1 carrying the old score. Found by the fable sample. | yes: critiques are bound to `script_sha`; the brief hands out the hash, the critique must echo it, and a mismatch is a `stale` finding at ingest |
| BLOCKER | studio/__main__.py `_escalate` | Iterations scored 71.3, then 77.8, then 79.3, after which there was no path forward: ingest refused every below-threshold critique, so the "escalate to a human" design was unreachable. Found by the fable sample. | yes: at the rubric's `max_iterations` the critique is accepted as `escalated` with its trend, and LOCK 1 still needs a person |
| BLOCKER | studio/providers/gpu.py `WanI2V` | Quantising on load reads bf16 through host RAM: 11.8 GB peak for the encoder and 8.8 GB for the transformer. The kernel OOM-killed the render whenever the desktop held about 6 GB. Found by the fable render. | yes: NF4 is quantised once and saved under `data/models/nf4/`, then reloaded at 6.9 GB and 3.7 GB; prompt embeddings are cached on disk, so a resume never reloads the encoder |
| BLOCKER | studio/providers/gpu.py `PYTORCH_CUDA_ALLOC_CONF` | With `expandable_segments:True` on WSL, Wan failed to load after FLUX in the same process ("CUDA driver error: out of memory") although the card showed 208 MiB in use. Each model passed alone. Found by the fable render. | yes: the plain caching allocator is used (FLUX peak 6.7 GiB, Wan peak 6.0 GiB); `test_flux_with_references_then_wan_in_one_process` |
| BLOCKER | studio/providers/gpu.py `_evict`, `WanI2V.animate` | On WSL the Windows driver pages VRAM into shared system RAM instead of raising out-of-memory. After clip 3 the cached blocks crept past the card, and a clip went from 5 min to 84 min, with no error. Found by the fable render. | yes: the process is capped at 93% of VRAM so the allocator frees and retries, and the cache is emptied after each clip. Measured afterwards: 5:08–5:13 per clip, peak 7735 MiB |
| MINOR | studio/render/shotplan.py `compose` | FLUX.2 klein runs without CFG, so the storyboard negative is ignored. Frames carried garbled lettering, and a character's name ("THE NARRATER") was drawn into the picture. | yes: names are never sent, and an explicit no-text clause is added (`test_prompt_never_carries_a_name_and_always_forbids_lettering`); visually re-checked |
| MINOR | studio/__main__.py `_resolve` | `brief` and `ingest` for any season ≥ 2 resolved to the season-1 folder. | yes (`test_brief_for_a_later_season_reads_that_season_folder`) |
| MINOR | studio/core/briefs.py A1 | Every short film failed the ad-revenue floor, so mode 3 (AI films) could never start. | yes: an operator commission (`studio approve <ep> A1_COMMISSION`) overrules the floor only, never rights |
| MINOR | studio/__main__.py `_escalate` | The critic could set `iteration: 9` and escalate itself on its first pass. | yes: the store counts the attempts |
| MINOR | studio/__main__.py `_escalate` | Malformed critiques used up iterations. | yes: only well-formed scores are recorded |
| MINOR | studio/pipeline.py `run` | B11 completed under `local` satisfied a later `youtube` run, so nothing uploaded. | yes: a real publish has its own step hash |
| MINOR | studio/pipeline.py `b6_shots` | Clips were keyed by shot index, so a re-planned storyboard reused the wrong clip. A killed encode left a truncated clip that was skipped forever. | yes: clips are content-addressed, and KenBurns and Wan write to a temp file then rename |
| MINOR | studio/pipeline.py `_ensure_references` | A changed canon with an unchanged version kept the old face. | yes: references are named by their prompt hash |
| MINOR | studio/checks `check_storyboard` | `motion: chart` was accepted, then rendered as a generated picture of a chart. | yes: refused until B6 can render one |
| NIT | studio/providers/gpu.py Wan conform | 1280x704 scaled to 1920x1080 squashed the picture by 2%. | yes: fill, then crop |
| MINOR | studio/render/shotplan.py | Appearance prose in a free-text `prompt` is not machine-checked. | no: a name or canon match gives false positives ("the lion strains…" is action, not appearance). It stays a director rule, enforced by review at LOCK 2 |
| NIT | studio/providers/youtube.py | A timeout after a successful PUT records no id, so a retry duplicates the upload. | no: DEBT-008 (needs the resumable status query) |
| NIT | studio/render/shotplan.py:43 | The camera rotation steps by two for split pieces. | no: cosmetic |

### Second pass — parallax, ambience and chart shots (2026-11-16)
This pass reviewed the code that closes REQ-023, REQ-024 and REQ-027. An independent reviewer read it cold and ran CPU-only proofs:
- every mix-graph combination on ffmpeg 4.4.2;
- `-c copy` concat across chart, parallax and kenburns clips, which decoded bit-identical;
- the warp margins for every move, all inside the overscan.

| Severity | file:line | Failure scenario | Fixed |
|---|---|---|---|
| MINOR | studio/render/assemble.py `_mix_chain` | Room tone with no music left the sidechain `[key]` unconnected, so FFmpeg refused the graph. This hits any real run whose music library returns no track. Pre-existing; surfaced by the ambience tests. | yes (`test_room_tone_without_music_mixes`) |
| MINOR | studio/render/shotplan.py `_snap_to_clauses` | When no word gap fit, the even-split fallback was not re-checked, which produced a 4.9 s piece over a 4 s cap. A chart was also capped at `max_ms`. | yes: the fallback is clamped to the feasible range, and a chart's own length is its cap (`test_clause_snap_never_breaks_a_cap_when_no_gap_fits`) |
| MINOR | studio/pipeline.py `clip_path` | The clip key ignored the renderer, so flat or mock clips were reused after a switch to parallax. The chart key ignored the frame geometry. | yes: the key carries the renderer name and `HybridVideo.VERSION`, and the chart key carries width, height and safe area |
| NIT | studio/providers/parallax.py `depth_map` | Split shots of one still each ran the depth model, because the cache was not re-checked under the lock. | yes |
| NIT | studio/providers/parallax.py `animate` | An early FFmpeg exit surfaced as a bare BrokenPipeError. | yes: FFmpeg's stderr is in the error |
| NIT | pipeline B6 | Per-clip frame rounding let cut times drift (about ±10 ms × √N). | yes: each clip gets whole frames between its absolute edges |
| NIT | studio/render/ambience.py | The level comment overstated the gap. | yes: about 14 LU under the voice |

## Left for the user
- Licences: set `verified_on` in `licenses.yaml` after reading each model card. Until then LOCK 3 reports the licences unverified, as designed.
- The A1 commission stays open for later re-ingests of the same episode. This is intended: the decision is about the piece, not the numbers.

---

# Review — story-to-video-creator — 2026-09-27

Gate 6 review of the T-8 spoken-form normaliser (LLD §2.1, REQ-018 / US-011):
`studio/text/normalise.py` and `tests/test_normalise.py`. Reviewed as @REVIEWER,
edge cases executed rather than reasoned about. Blast radius: none — a leaf module
nothing imports yet.

## Verdict
APPROVED (two MINOR defects found and fixed during the review; re-verified).

## Findings
| Severity | file:line | Failure scenario | Fixed |
|---|---|---|---|
| MINOR | `studio/text/normalise.py` `_int_to_words` | A number ≥ 10¹⁵ (`to_spoken("9999999999999999 items")`) raised `IndexError` on `_SCALES[scale]`, contradicting the docstring's "Never raises" and able to abort a render on arbitrary script text. Now reads digit-by-digit above a trillion — no crash, no surviving glyph. | yes |
| MINOR | `studio/text/normalise.py` decimal pass | A comma-grouped bare decimal (`"1,234.5"`) produced `"onetwo hundred thirty-four point five"`: the decimal regex ignored the thousands comma, so the integer pass swallowed the `1,` fragment. Regex now consumes commas in the integer part → `"one thousand two hundred thirty-four point five"`. The `$1,234.50` currency path was already correct. | yes |
| NIT | `studio/text/normalise.py` integer pass | A leading minus is dropped: `"-5"` → `"-five"` (the sign is read literally by TTS, not spoken as "negative"). Left unfixed: no evidence negatives appear in this content, and adding sign handling now would be speculative (SIMPLICITY-FIRST rule 2). | no |
| NIT | `studio/text/normalise.py` `to_spoken` year pass | A 4-digit quantity in 1900–2099 (`"2025 tons"`) is read year-style (`"twenty twenty-five tons"`) rather than as a cardinal. Disambiguation is impossible without context; no glyph survives, so acceptance holds. Documented in the LLD as accepted. | no |

## Passes
- **Correctness:** traced money, percent, decimal, year, ordinal and plain-integer inputs
  end-to-end by execution. The two MINORs above were the only wrong outputs; both fixed and
  re-run. No silent fallback that invents a value — the fail-open cases (unknown glyphs,
  >trillion) are deliberate and leave no digit.
- **Hard rules (CLAUDE.md / CONSTITUTION):** pure, `from __future__ import annotations`, no
  `print`, no bare `except`, imports only stdlib (import-direction test enforces it). No
  duplicated calculation — `_int_to_words` is the single number-to-words implementation.
- **The change itself:** scope held to the pure function + tests; `b5_voice` wiring
  correctly deferred to LLD §2.4. No new abstraction beyond the one requirement-named
  function. Tests cover the boundary (zero, singular dollar, >trillion, comma decimal, ids,
  names, sentence-final period), not only the happy path.
- **Style:** naming and comment density match `checks/` and `core/`. No dead code, no orphans.

## Verification
`python3 -m pytest -q` → **110 passed** (T-8 suite: 21). Both fixes carry a regression test
(`test_absurdly_large_number_does_not_raise_and_leaves_no_glyph`, and the `1,234.5` row).

## Left for the user
Nothing. Both defects were code-owned and fixed; the two NITs are documented decisions, not
pending choices.

## Next gate
`/agent-spec-testing`.
