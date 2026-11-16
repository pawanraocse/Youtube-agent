# 05 — Low-level design: the `studio` CLI (M1.5 slice)

| | |
|---|---|
| Gate | 4 — LLD |
| Feature | `story-to-video-creator` |
| Persona | @ARCHITECT |
| Built from | `04-HLD.md` (gate 3), `03-PRD.md`, `02-TECH-SPEC.md`, the current source |
| Date | 2026-09-19 |

> **One service, one LLD.** The HLD defines a single deployable (§2), so this is the only
> LLD file. It designs the **M1.5 net-new units** and the edits to existing stages, at the
> class/function/signature level, each with its verifying oracle.
>
> **Parameter rule, adapted.** The skill requires parameters live in "the database, not
> hardcoded". This project's parameter store is its **config YAML** — `formats/*.yaml`,
> `packs/*.yaml`, `licenses.yaml`, `platforms/*.yaml` (CONSTITUTION §3: the stage list and
> tunables come from YAML, never code). Every timing band, level target, duck level and
> voice below is a YAML key, never a literal in Python. No new SQLite table is added
> (HLD §3), so there is no DDL/migration this gate — see §3.

---

## 1. Package layout and classes

Net-new modules marked `*`. Nothing exceeds the 400-line ceiling; each unit has one
responsibility (SRP), and every provider is a `Protocol` implementation chosen by config
(OCP/Strategy — no caller branches on the concrete type).

```
studio/
  text/
    __init__.py
    normalise.py        *  T-8: spoken-form normaliser (pure str -> str)
  providers/
    base.py                + add MusicProvider Protocol
    kokoro.py           *  KokoroTTS(TTSProvider)      — ONNX, no torch
    whisper.py          *  WhisperAlign(AlignProvider) — faster-whisper, CPU
    music_lib.py        *  LibraryMusic(MusicProvider) — free-library / local-gen
    youtube.py          *  YouTubePublish(PublishProvider) — Data API, unlisted
  render/
    charts.py              (exists) render_chart — wired into b6_shots
    captions.py         *  burn_captions — word-level, safe-area, ≥56px@1080
    assemble.py            + high-pass + room-tone in the music mix
  checks/__init__.py       + check_disclosure, check_durations
  pipeline.py              edit b5_voice (level match), b6_shots (chart routing),
                           b8_post (music mix), add the disclosure gate before LOCK 3
```

Provider selection is unchanged: `formats/data-explainer.yaml`'s `providers` map names
`tts: kokoro`, `align: whisper`, `music: library`, `publish: youtube`; a factory in
`providers/__init__.py` maps the string to the class; the mock stays the default for tests
(REQ-012, NFR-010).

## 2. Component design

Each unit: **signature · logic · parameters (YAML) · errors · oracle.**

### 2.1 T-8 spoken-form normaliser — `studio/text/normalise.py` (REQ-018, US-011)

```python
def to_spoken(text: str, *, lang: str = "en") -> str: ...
```

- **Logic:** a pure function, ordered rules — currency (`$3,000,000` → "three million
  dollars"), plain integers and decimals, years (`2025` → "twenty twenty-five", but ranges
  and IDs left intact), percentages, ordinals, and a pass that leaves proper names
  (`Gatun`) untouched. No model, no network.
- **Parameters:** the currency-word and large-number scale tables live in
  `studio/text/normalise.py` as module constants (they are language facts, not tunables) —
  the one allowed exception to the YAML rule, called out here so it is a decision, not an
  omission. Per-channel pronunciation overrides, if ever needed, would be a pack YAML key.
- **Errors:** never raises on ordinary text; unknown glyphs pass through unchanged
  (fail-open is correct here — a spoken sentence is better than a crash).
- **Oracle:** `tests/test_normalise.py` — a table of (raw, spoken) pairs including the 14
  digit-bearing chunks of `trade-atlas-EP01` and the token `Gatun`; independent check is
  reading the emitted `vo_en.wav` transcript back through alignment and confirming no digit
  glyph survives (belt-and-braces, run once at M1.5 acceptance).

### 2.2 KokoroTTS — `studio/providers/kokoro.py` (REQ-012, T-1)

```python
class KokoroTTS:  # implements TTSProvider
    def __init__(self, model_dir: Path, *, sample_rate: int = 48000) -> None: ...
    def speak(self, text: str, out: Path, *, voice: str, lang: str = "en") -> Path: ...
```

- Signature **matches `MockTTS.speak` exactly** so the pipeline calls neither differently.
- **Logic:** `kokoro-onnx` synthesises to `out` at 48 kHz mono (REQ-015). **Imports no
  `torch`** — enforced by a test that asserts `torch` is absent from `sys.modules` after
  import (T-1, NFR-016).
- **Parameters:** `voice`, `lang`, `speed` come from `characters.voice_id` / the format's
  `providers` config, never hardcoded (REQ-016).
- **Errors:** a missing weight raises `RuntimeError` naming the model and the expected path
  (NFR-014); no partial WAV is left (write to a temp path, atomic rename).
- **Oracle:** `tests/test_kokoro.py` (marked `needs_weights`, skipped in the default
  suite per NFR-010) — synthesises one chunk, asserts 48 kHz mono and a plausible duration;
  the determinism oracle is the tech-spec §3.2 run (same text → identical bytes) which
  **must pass before REQ-017's cache is trusted**.

### 2.3 WhisperAlign — `studio/providers/whisper.py` (REQ-025, Q-009)

```python
class WhisperAlign:  # implements AlignProvider
    def __init__(self, model_size: str, *, device: str = "cpu", compute_type: str = "int8") -> None: ...
    def align(self, audio: Path, text: str) -> list[dict]: ...   # [{"word","start","end"}] seconds
```

- Returns the **same shape as `MockAlign`**: `list[{"word": str, "start": float, "end":
  float}]` in seconds.
- **Parameters:** `model_size` and `compute_type` from `formats/data-explainer.yaml`
  (Q-009 chooses the values by measurement on 8 CPU cores); never hardcoded.
- **Errors:** empty text → `[]` (matches mock); a failed decode raises naming the audio
  file.
- **Oracle:** `tests/test_align_contract.py` on the mock (shape + monotonic timings);
  clause-cut quality is proven at M1.5 acceptance against `trade-atlas-EP01`, not by a unit
  test (the honest oracle is a human listening to the cuts land on clause boundaries).

### 2.4 Chunk level matching — edit `pipeline.b5_voice` (REQ-015)

- **Logic:** after synthesising all chunk WAVs, measure each chunk's integrated loudness
  (reuse `checks._loudness`) and apply per-chunk gain so adjacent chunks land within **±2
  LU** before the concat with authored pauses. The concat itself is unchanged
  (`_concat_with_silence`, pause ±10 ms REQ-013).
- **Parameters:** the ±2 LU tolerance and the target LUFS are `production.chunk_lu_tolerance`
  and `production.target_lufs` in the pack/format YAML.
- **Oracle:** `tests/test_production_standard.py` gains an assertion that builds two chunks
  at different levels and asserts post-match they are within tolerance — a real-file test,
  not a mock (CONSTITUTION §every check has a fixture).

### 2.5 Chart routing — edit `pipeline.b6_shots` + `charts.json` contract (REQ-023)

The renderer (`render_chart(spec, out, *, duration_ms, width, height)`) and the
`Shot.motion == "chart"` literal already exist; they are simply never wired. The missing
link is **how a chart shot carries its `ChartSpec`.**

- **Contract:** the writer produces, for the data-explainer format only, a
  **`charts.json`** artefact = `list[ChartSpec]`, one per data beat, in beat order. `Shot`
  gains no new field; instead `b6_shots` builds the shot list so that a shot whose beat has
  a chart gets `motion="chart"`, and pairs it to its spec **by beat order** into a parallel
  `chart_by_shot: dict[int, ChartSpec]` held for the render pass.
- **Render pass:** for `motion=="chart"` shots call `render_chart(spec, clip_path,
  duration_ms=shot.duration_ms)`; for every other motion, the existing image→video path.
  Both branches return a clip; `concat_clips` is unchanged.
- **Rationale (SIMPLICITY-FIRST):** a sidecar `charts.json` keyed by beat order beats
  adding a `ChartSpec` field to `Shot` — it keeps `Shot` a timing object and lets the
  existing `cmd_render_chart` CLI keep rendering one spec in isolation.
- **Errors:** a `motion=="chart"` shot with no paired spec raises before render, naming the
  beat (NFR-014) — a data episode with a chart hole must fail loudly, not render a blank.
- **Oracle:** `tests/test_chart_routing.py` — a data-explainer walk with a two-beat
  `charts.json` asserts each chart beat produced a clip via `render_chart` (patched to
  record calls) and non-chart beats did not; plus the existing `check_picture` timeline
  check catches any gap.

### 2.6 Caption burn-in — `studio/render/captions.py` (REQ-028)

```python
def burn_captions(video: Path, words: list[dict], out: Path, *, spec: PlatformSpec) -> Path: ...
```

- **Logic:** from the word timings, group into ≤2-line cues inside the platform safe area,
  render an FFmpeg `subtitles`/`drawtext` burn at **≥56 px at 1080 width** (scaled by
  `spec.width/1080`). Reuses the geometry already encoded in `check_captions`.
- **Parameters:** min size, max lines and the safe area come from the `PlatformSpec` YAML
  (`platforms/*.yaml`) — the same source `check_captions` reads, so the renderer and its
  check cannot drift.
- **Errors:** FFmpeg non-zero raises naming the file (DEBT-001 pattern).
- **Oracle:** `tests/test_checks.py::check_captions` already asserts the numeric floor on a
  known-bad cue; a new render test builds a captioned clip and re-runs `check_captions` on
  the *rendered* output — the check is the independent oracle for the renderer.

### 2.7 MusicProvider — `providers/base.py` + `providers/music_lib.py` (REQ-049, REQ-027)

```python
@runtime_checkable
class MusicProvider(Protocol):
    def score(self, mood: str, duration_ms: int, out: Path) -> dict | None: ...
    # returns a track manifest {file, id, source, licence, credit, cleared_for:[...]} or None
```

- **Justification for a net-new Protocol:** none of the eight existing protocols fits music
  (it is neither `Stock` video nor `TTS`); it is an M1.5 Must. It joins the same Strategy
  pattern; a `MockMusic` returns `None` (silence) for the default suite.
- **`LibraryMusic`:** selects a free-library track (Incompetech/Pixabay) or a locally
  generated one (ACE-Step 1.5, MIT), and returns its manifest with `source`, `licence`, any
  required `credit`, and `cleared_for` per platform. Alteration only when the licence allows
  (REQ-049). The manifest is what `check_master`'s music-clearance check already consumes.
- **Wiring:** `b8_post` calls `provider.score(mood, duration_ms, out)` to obtain the track
  and its manifest, replacing the current static read of `music/manifest.json`
  (`pipeline._music_meta`/`_pick_music`). The manifest the provider returns is what
  `_music_meta` used to load, so `check_master`'s music-clearance check is unchanged.
- **Mix (REQ-027):** `assemble.mix_audio` already ducks (`duck_db=12.0`). Extend it to
  high-pass the music at **200 Hz** and lay a low room-tone bed. Signature becomes
  `mix_audio(vo, music, out, *, duck_db=12.0, hp_hz=200, room_tone=None)`; `duck_db`,
  `hp_hz` come from `production.*` YAML.
- **Errors:** a track missing a licence field is rejected by `check_master` before LOCK 3;
  a required credit not written to the description is a finding.
- **Oracle:** `tests/test_music.py` — a manifest missing `cleared_for` for a target
  platform must produce a `check_master` finding (the existing clearance check is the
  oracle); a mix test asserts the 200 Hz high-pass is present in the filtergraph.

### 2.8 Disclosure and duration checks — `checks/__init__.py` (REQ-036, REQ-020)

```python
def check_disclosure(disclosure: dict | None, platforms: list[str]) -> list[Finding]: ...
def check_durations(alignment: list[dict], script: list[dict], *, wpm_band: tuple[float, float]) -> list[Finding]: ...
```

- **`check_disclosure` (REQ-036):** a master cannot pass LOCK 3 unless a `disclosure.json`
  artefact exists recording, per episode, the AI models and voices used and the disclosure
  flag for each platform that requires it. Missing flag or missing provenance → a blocking
  `Finding`. Wired into `b9_master_qc` alongside `check_master`.
- **`disclosure.json` shape:** `{"ai_generated": true, "models": [...], "voices": [...],
  "platform_flags": {"youtube-long": true, ...}}` — a file artefact, no DB column (HLD §3).
- **`check_durations` (REQ-020, Should):** flags any chunk whose spoken duration (from
  alignment) implies a words-per-minute outside the configured band — advisory to LOCK 1,
  not a render blocker.
- **Parameters:** `wpm_band` and the list of platforms that *require* disclosure live in
  YAML (`production.wpm_band`, `platforms/*.yaml`'s `requires_ai_disclosure`).
- **Oracle:** `tests/test_checks.py` gains a known-bad (master with no disclosure → LOCK 3
  fails; a 400-wpm chunk → a `check_durations` finding) and a known-good for each.

### 2.9 YouTubePublish — `studio/providers/youtube.py` (REQ-039)

```python
class YouTubePublish:  # implements PublishProvider
    def __init__(self, client_secrets: Path, token_store: Path, *, privacy: str = "unlisted") -> None: ...
    def publish(self, video: Path, meta: dict) -> str: ...   # returns the YouTube video id
```

- Signature **matches `MockPublish.publish`** (`(video, meta) -> str`).
- **DTO — `meta`:** `{"title": str, "description": str, "tags": [str], "promise": str,
  "privacy": "unlisted"}`. Response: the YouTube `videoId` string, written to
  `posts.external_id`.
- **Idempotency (the skill's non-negotiable, adapted — no webhooks here):** before upload,
  query `posts` for a row `(episode_id, platform="youtube-long", asset_sha)`; **if
  `external_id` is already set, skip the upload and return it.** The `posts` PK
  `(episode_id, platform, asset_sha)` is the idempotency key, so a resumed or repeated run
  never double-publishes (REQ-046). Status handling: 200 → id; 401/403 → raise (auth/quota,
  named); 5xx → raise, run resumes later and the idempotency check prevents a duplicate.
- **Errors:** OAuth failure or quota exceeded raises naming the cause; the `posts` row is
  written only on a confirmed id.
- **Oracle:** `tests/test_publish_idempotency.py` — a mock transport; a second `publish`
  for the same `(episode, platform, asset_sha)` performs no upload and returns the stored
  id. Real upload is proven once at M1.5 acceptance (AC-001, unlisted).

## 3. Schema, access policy, migration

- **No new table, no DDL, no migration this gate.** M1.5 facts fit the existing ten tables
  (HLD §3): narrator voice → `characters.voice_id`; disclosure + charts → file artefacts;
  publish → `posts`. **Migration version unchanged.**
- **Row-level access policy — explicit statement, not omission:** every table is
  **single-user, local, no RLS (exempt)**. There is one operator and one unauthenticated
  local `studio.db` (CONSTITUTION §6). This applies to all ten tables: `cohorts, channels,
  series, episodes, steps, gates, assets, characters, shots, posts`. Adding `tenant_id`/RLS
  would be speculative abstraction the constitution forbids.
- **Columns M1.5 writes:** `steps.wall_seconds` (cost), `gates.decided_by/decided_at`
  (locks), `posts.external_id/views/...` (publish + metrics), `characters.voice_id`
  (audition result). All exist.

## 4. Interfaces / contracts

- **Agent contract:** unchanged from HLD §4.1 — M1.5 adds no agent stage. `brief --json` /
  `ingest --input` via the `SPECS` registry.
- **New internal artefacts (files, schema-validated where a model exists):** `charts.json`
  (`list[ChartSpec]`), `disclosure.json` (dict above), plus the existing `script.json`,
  `beats.json`, etc.
- **`studio render-chart` CLI:** already exists (`ChartSpec` → MP4); unchanged, still used
  to preview one chart.
- **Outbound:** YouTube Data API only (§2.9).

## 5. Critical sequence — the M1.5 render-to-publish flow

```mermaid
sequenceDiagram
    participant P as pipeline.run
    participant N as to_spoken (T-8)
    participant TTS as KokoroTTS
    participant AL as WhisperAlign
    participant CH as render_chart
    participant MX as mix_audio
    participant QC as check_master + check_disclosure
    participant H as human LOCK 3
    participant YT as YouTubePublish
    P->>N: b5_voice: normalise each chunk
    N->>TTS: spoken text
    TTS->>P: chunk WAVs (level-matched, ±2 LU)
    P->>AL: b5_voice: align vo_en.wav
    AL->>P: word timings (clause cuts)
    P->>CH: b6_shots: chart shots -> clips
    P->>MX: b8_post: VO + ducked, HP music
    P->>QC: b9_master_qc
    QC-->>P: findings? -> block ; clean -> score
    P->>H: LOCK 3 (decided_by != NULL/agent)
    H->>YT: b11: publish unlisted (idempotent on posts PK)
    YT->>P: videoId -> posts.external_id
```

## 6. State machine — episode lifecycle

The code does **not** use named lifecycle states: `state.py:196` sets `episodes.state` to
the **last completed stage's enum value** (`stage.value`, e.g. `b5_voice`), with `'NEW'` as
the `create_episode` default. So the lifecycle is the format's stage list itself, walked in
order:

```
NEW → a1_validate → a2_research → a3_series → b1_package → b2_beats → b3_script
    → [LOCK 1] → b5_voice → b6_shots → [LOCK 2] → b8_post → b9_master_qc
    → [LOCK 3] → b10_multiply → b11_distribute
```

- A **lock** is not a state — it is a `gates` row that must have `decided_by` set to a real
  name (not NULL, not `'agent'`) before the walk passes it. M1.5 keeps LOCK 3 as the
  disclosure/master gate (§2.8).
- A **check failure** does not advance `episodes.state`; the stage is left un-recorded and
  re-asked (cap 3), so the resume rule re-runs it.
- A **crash** leaves `episodes.state` at the last `steps`-recorded stage and resumes there
  (REQ-046).
- **No episode state is ever deleted or closed.** A-13's never-close rule is a *channel*
  policy (`channels.status`), not an episode transition. This LLD adds no new state value —
  it reuses `stage.value`.

## 7. Error modes

| Failure | Behaviour |
|---|---|
| Missing model weight (Kokoro/Whisper) | Raise naming model + path; no partial artefact (NFR-014) |
| FFmpeg non-zero (mix, captions, chart) | Raise naming the file (DEBT-001 pattern) |
| Chart shot with no spec | Raise naming the beat before render |
| Music track missing licence/clearance | `check_master` finding → LOCK 3 blocked |
| No disclosure set | `check_disclosure` finding → LOCK 3 blocked |
| YouTube 401/403/5xx | Raise naming cause; `posts` unwritten; resume + idempotency prevents duplicate |
| Repeat run | Resume rule skips `status='ok'` steps; publish idempotent on `posts` PK |

## 8. Test plan — the oracle per behaviour

| Behaviour | Test | Independent oracle |
|---|---|---|
| REQ-018 spoken form | `test_normalise.py` (raw→spoken table) | transcript of `vo_en.wav` has no digit glyph |
| T-1 no torch | `test_kokoro.py::test_no_torch_imported` | `torch not in sys.modules` |
| REQ-012 TTS 48k mono | `test_kokoro.py` (needs_weights) | `ffprobe` sample rate/channels |
| REQ-017 cache validity | tech-spec §3.2 determinism run | identical bytes for identical inputs |
| REQ-025 clause cuts | `test_align_contract.py` | human listen at M1.5 acceptance |
| REQ-015 level match | `test_production_standard.py` (real files) | measured ±2 LU post-match |
| REQ-023 chart routing | `test_chart_routing.py` | `check_picture` timeline has no gap |
| REQ-028 captions | render test + `check_captions` on output | the check on the rendered frame |
| REQ-049 music clearance | `test_music.py` | `check_master` clearance finding |
| REQ-027 mix | `test_music.py` (filtergraph has 200 Hz HP) | `check_master` loudness/LRA |
| REQ-036 disclosure | `test_checks.py` (no disclosure → LOCK 3 fails) | the gate blocks |
| REQ-020 duration | `test_checks.py` (400-wpm chunk → finding) | the finding is advisory to LOCK 1 |
| REQ-039 publish idempotent | `test_publish_idempotency.py` | no second upload for same PK |

Test-first: each behaviour's test is written RED before its implementation and kept as the
regression lock (skill non-negotiable).

## Next gate

`/agent-spec-implement` — the 6-gate coding pipeline, one LLD section at a time, starting
with §2.1 (the T-8 normaliser: the smallest net-new unit, pure, and a dependency of the
voice path).

---

## Addendum 2026-11-15 — real media and Phases 2–4

Built in one cycle on branch `feat/real-media-studio` against the operator's goal:
topic to seasons and episodes, product stories, and fully AI-animated films.

| Unit | Module | Contract | Oracle |
|---|---|---|---|
| Provider sets `mock` / `agent` / `local` / `youtube` | `providers/__init__.py` | `build(set, fmt, drop_dir) -> dict`; names in `formats/*.yaml` are `licenses.yaml` keys | `check_licences` on the format; `--auto-approve` refused with `youtube` |
| KokoroTTS | `providers/kokoro.py` | §2.2 unchanged; voice from `characters.voice_id`, language from the voice prefix | `test_voice_providers.py` (48 kHz mono, byte-identical repeat, no torch) |
| WhisperAlign | `providers/whisper.py` | §2.3; script words re-timed onto heard spans (`retime_to_script`) | monotonic, script words only |
| FLUX.2 [klein] 4B stills | `providers/gpu.py` | NF4 transformer + encoder, VAE tiling, 1280x720, ≤768 px references | measured 4.85 GiB resident, 6.51 GiB peak, 8 s warm |
| Wan 2.2 TI2V-5B hero clips | `providers/gpu.py` | two phases (`prepare` embeds prompts, then transformer); 49 frames, conformed to the shot | measured 311 s per 2 s clip, 6.18 GiB peak |
| Ken Burns camera | `providers/kenburns.py` | seven eased moves chosen by the storyboard | 1080p30 frame count per move |
| Music | `providers/music.py` | `MusicProvider.score(mood, ms, out) -> manifest`; procedural pad cleared everywhere | `check_master` clearance; mix loudness |
| Captions | `render/captions.py` | `burn_captions(video, words, out, spec) -> (path, cues)` | `check_captions` on the cues burned |
| Mix | `render/assemble.py` | 200 Hz high-pass, room tone, explicit stereo/fltp negotiation | `_mix_chain`; -14 LUFS, ≤ -1 dBTP |
| Level match | `render/assemble.match_levels` | chunks gained to -20 LUFS | adjacent within 2 LU |
| Disclosure, durations | `checks/__init__.py` | §2.8 | known-bad and known-good fixtures |
| Cast (A4) and storyboard (B4S) | `briefs.py`, `checks.check_cast`, `checks.check_storyboard` | agent `studio-director`; new stage `B4S` | coverage, registry, hero budget, order |
| Shot plan, prompt | `render/shotplan.py` | storyboard timed to the VO; appearance only from the registry | no gaps, cap per shot, hero never split |
| Seasons, `studio expand` | `schemas.SeriesEpisode.season`, `__main__.cmd_expand` | episode ids `slug-EPnn` (season 1), `slug-SnnEPnn` after | series steps recorded per episode |
| YouTube | `providers/youtube.py`, `studio youtube-auth` | stdlib resumable upload, unlisted, `containsSyntheticMedia`; idempotent on `posts` | fake transport; `Store.posted_id` |

New formats: `product-story`, `ai-film`. New pack: `product`. New rubric: `story-v1`.
Open debt: DEBT-005 (identity check), DEBT-006 (pipeline size), DEBT-007 (product screens).

### Added after the samples, 2026-11-16

| Unit | Module | Contract | Oracle |
|---|---|---|---|
| A1 commission | `__main__._commission` | A below-floor revenue score blocks until `studio approve <ep> A1_COMMISSION`; a rights finding is never overruled | `test_cli_lanes.py` commission tests |
| B4 escalation | `__main__._escalate` | Each well-formed critique is recorded; at the rubric's `max_iterations` (counted by the store) a failing score is accepted as `escalated` with its trend; LOCK 1 still needs a person | `test_a_failing_critique_loops_to_the_writer_then_escalates_at_the_cap` |
| Critique binding | `briefs.script_sha` | The B4 brief carries the script hash, and the critique must echo it, or ingest returns `stale` | `test_a_critique_of_an_older_draft_is_rejected_at_ingest` |
| Redo | `studio redo`, `Store.supersede` | Steps from a stage on become `superseded`; later locks' decisions are prefixed `superseded:`; nothing is deleted | `test_redo_reruns_from_a_stage_and_resets_only_later_locks` |
| Audition | `studio audition` | One passage in N voices, written as files; no decision recorded | `test_audition_speaks_one_passage_per_voice` |
| Dev decisions | `Store.gate_is_open(human_only=)` | `--auto-approve` decisions are stored as `auto:<name>`; a real publish accepts only human ones | `test_a_real_publish_refuses_locks_opened_by_a_dev_run` |
| Voice cache | `pipeline.b5_voice` | Chunk WAVs are keyed by (spoken text, voice, language, model, speed) | `test_b5_speaks_each_chunk_in_its_speakers_voice` |
| Per-chunk alignment | `pipeline.b5_voice` | Each chunk is aligned alone and offset by its exact start | caption cues on the fable: 20 cues, no orphans |
| Clause cuts | `shotplan._snap_to_clauses` | Cuts inside a chunk go to a word gap, after a clause where one is feasible; caps and a 600 ms minimum are held | `test_cuts_inside_a_chunk_land_in_the_pause_after_a_clause` |
| Content-addressed clips | `pipeline.b6_shots` | A clip is named by (still, motion, duration); temp file, then rename | gate 6 finding; `redo` reused 23 clips |
| NF4 saved once | `gpu._nf4_once` | Quantise on first load, `save_pretrained`, then load the 4-bit copy (host RAM peak 11.8 → 6.9 GB for the encoder, 8.8 → 3.7 GB for the transformer) | measured; `test_flux_with_references_then_wan_in_one_process` |
| VRAM cap | `gpu._evict` | `set_per_process_memory_fraction(0.93)`; no `expandable_segments` on WSL | measured: 5.1 min per clip, steady, peak 7735 MiB |
| Parallax | `providers/parallax.py` | Depth-Anything-V2-Small (CPU, cached `<still>.depth.png`); a backward warp where pan and dolly scale with nearness, overscan 1.10, streamed to FFmpeg. Supplied images route `flat` (KenBurns), never warped. | `test_near_things_travel_further_than_far_things`, `test_screens_are_never_depth_warped` |
| Scene ambience | `render/ambience.py` | 8 procedural beds at -34 LUFS; runs of shots sharing a bed merge; mixed un-ducked under voice and music | `test_ambience_follows_the_shots_and_sits_far_under_the_voice`, `test_every_ambience_kind_renders`, `test_mix_carries_the_ambience_bed` |
| Chart shots | `pipeline.b6_shots`, `StoryboardShot.chart` | A `motion: chart` shot carries a ChartSpec whose `source_ids` must be in sources.json; it is drawn by `render_chart` and never split | `test_a_chart_shot_must_carry_a_spec_citing_known_sources`, `test_a_chart_is_never_split_and_ambience_is_inherited` |
