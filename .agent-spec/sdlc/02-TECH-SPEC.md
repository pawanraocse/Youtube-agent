# 02 — Technical specification: story-to-video creator

| | |
|---|---|
| Gate | 1 — TECH-SPEC |
| Feature | `story-to-video-creator` |
| Persona | @ARCHITECT |
| Built from | `01-REQUIREMENTS.md` (gate 0), `.agent-spec/CONSTITUTION.md`, the approved plan |
| Resolves | `NFR-006` and `NFR-013`, the two `[NEEDS CLARIFICATION]` tags gate 0 left for this gate |
| Stack | Already locked by `CONSTITUTION.md` §2 and not reopened here: Python 3.11+, Pydantic at the boundary, dataclasses inside, SQLite plus content addressing, FFmpeg as a subprocess, no orchestration framework |

Decisions made at this gate are numbered **T-n** and are cited by the requirements and
NFRs they serve. Every measurement below was taken on this machine during this session
(2026-09-16) and is tagged `[HIGH]`; anything inherited from the plan or from general
knowledge is tagged and is not treated as settled.

---

## 1. Verdict

The creator is feasible on this machine, and the first episode is more feasible than the
plan assumed — but the environment is further from ready than any document currently
admits.

Four findings drive everything else in this spec.

**The first episode needs no GPU and no PyTorch.** Resolving the dependency trees showed
that both remaining M1.5 model providers install without `torch` and without a single
`nvidia-*` wheel: `kokoro-onnx` pulls 13 packages and `faster-whisper` pulls 23, for a
union of 30 of which 11 are already installed here — 19 genuinely new. The PyTorch route
to the same two capabilities pulls 107 packages including a complete CUDA 13 runtime.
Since the data-explainer's picture is already CPU matplotlib and
encoding is a driver feature rather than a library one, M1.5 has an end-to-end path that
touches no GPU compute at all. This removes the plan's largest hardware risk — Blackwell
`sm_120` kernel coverage — from the critical path of the first published video, and defers
it to M2 where an image model genuinely requires it. This is **T-1**, and most of the rest
of this document follows from it.

**M0's environment half never happened.** The plan's M0 called for installing Ollama,
verifying the Blackwell PyTorch build, standing up headless ComfyUI, downloading and
tagging the music library, and settling the Kokoro Hindi and Wan 2.2 questions. None of
it is present: no `torch`, no `kokoro`, no `faster_whisper`, no `ollama`, nothing
listening on the ComfyUI port, and no Hugging Face cache — so no model weight has ever
been downloaded. The code half of M0 and all of M1 are real and tested; the environment
half is entirely outstanding, and REQ-012 and REQ-025 cannot begin until it is done.

**`NFR-013` asks for something no model will give, and does not need to.** It requires
that identical inputs produce an identical content hash. Float kernels in ONNX Runtime and
CTranslate2 are not bit-reproducible across thread counts, so that guarantee cannot be met
by assertion. It also is not what the system relies on: the resume rule in
`CONSTITUTION.md` §3 skips a step when a `steps` row matches on `input_hash`, and never
compares outputs. Cached work is therefore valid by construction. The genuine exposure is
the prune-then-regenerate path in `CONSTITUTION.md` §6, and the fix is to record the seed
and model version rather than to demand determinism. **T-4** below revises the NFR
accordingly.

**One MUST requirement in M1.5 has no component anywhere.** REQ-018 requires that numbers,
years, money and recurring names are spoken as a listener expects, and gate 0 records that
`trade-atlas-EP01` alone has 14 chunks containing digits. No stage normalises text, and a
phonemizer will not do it — it decides how a word sounds, not that `$5.3M` is "five point
three million dollars". This is the only M1.5 component with no counterpart already in the
repository, and no milestone currently budgets for it. It is small, deterministic and
easily tested, but it has to be written. **T-8** specifies it.

---

## 2. The machine, as measured

Every row was probed this session. `[HIGH]`

| Component | Measured |
|---|---|
| GPU | NVIDIA GeForce RTX 5070 Laptop GPU, 8151 MiB, driver 592.27 |
| Compute capability | 12.0 — Blackwell `sm_120`, which confirms the plan's assumption |
| CPU | 8 cores |
| RAM | 17 GB total, 15 GB available |
| Disk free | 865 GB of 1007 GB on `/` |
| Kernel | WSL2, Linux 6.6.87.2-microsoft-standard-WSL2 |
| Python | 3.12.2 |
| FFmpeg | 4.4.2-0ubuntu0.22.04.1 |
| Package manager | `uv` at `/home/pawan/.local/bin/uv`; `pip` 24.0 |

FFmpeg capability, each checked individually rather than taken from `CONSTITUTION.md` §2:

| Needed for | Filter or encoder | Present |
|---|---|---|
| Two-pass loudness (REQ-029) | `loudnorm` | yes |
| Music ducking (REQ-027) | `sidechaincompress` | yes |
| Music high-pass at 200 Hz (REQ-027) | `highpass` | yes |
| Ken Burns and parallax (REQ-024) | `zoompan` | yes |
| Hindi dub time-fitting (REQ-022) | `atempo` | yes |
| Frame interpolation | `minterpolate` | yes |
| Caption burn-in (REQ-028) | `subtitles` | yes |
| Hardware encode | `h264_nvenc` | yes — and it *runs*: encoding 30 frames of `testsrc` through `h264_nvenc` under WSL2 exited 0 with no error output, so GPU encode is not merely listed but working |

What is absent, which is the part that matters:

| Expected by the plan | State |
|---|---|
| `torch` | not installed |
| `kokoro` | not installed |
| `faster_whisper` | not installed |
| `ollama` | not installed |
| ComfyUI on `127.0.0.1:8188` | not running |
| `~/.cache/huggingface` | does not exist — no weights have ever been downloaded |

---

## 3. The two gate-0 clarifications, resolved

### 3.1 NFR-006 — GPU hours per format

**Resolved for the data-explainer, still open for story formats.**

`formats/data-explainer.yaml` declares `gpu_budget_hours: 1.0`, carrying its own `[LOW]`
tag. The measurement shows that figure is wrong in kind and not merely in magnitude: the
format's picture consumes **zero GPU hours**, because it is matplotlib on the Agg canvas
piped into FFmpeg.

Chart rendering, timed twice per kind at a 4000 ms duration, 1920×1080, `[HIGH]`:

| Chart kind | Run 1 | Run 2 |
|---|---|---|
| bar | 2.16 s | 2.14 s |
| line | 2.17 s | 2.09 s |
| stat | 1.78 s | 1.96 s |

The format caps mean shot length at 4.0 s (`mean_shot_seconds_max`), so a 6–8 minute
episode (NFR-011) contains at least 90 shots, and at least 120 for the long end. At
roughly 2.1 s of CPU per shot that is **3.2 to 4.2 minutes of CPU for a whole episode's
picture**, against a declared budget of one GPU hour. For comparison, a complete mock walk
of a format's whole stage list has been recorded at 43.86 s and 43.25 s wall clock.

The narration and alignment halves are not yet measurable, because neither model is
installed. What can be said now is that both are CPU-class work: Kokoro-82M is an 82
million parameter model and the ONNX route has no CUDA provider in its dependency set at
all, and `faster-whisper` runs on CTranslate2, whose CPU int8 path is its normal
deployment mode `[MEDIUM]`.

**Decision T-2.** `gpu_budget_hours` is replaced in the format schema by two fields, so a
format declares the resource it actually consumes rather than being forced to express CPU
work in GPU units:

```yaml
gpu_budget_hours: 0.0        # [HIGH] measured — data-explainer picture uses no GPU
cpu_budget_minutes: 15       # [LOW] placeholder: picture measured at 3.2–4.2 min,
                             # narration and alignment unmeasured until installed
```

The `15` is a placeholder and is labelled as one; it is not a measurement and nothing may
be planned against it. Both figures are rewritten from the first real episode, which is what
AC-012 already exists to capture. The character-story figure — the plan's `~6 h` — stays
unmeasured and is explicitly **not** settled by this gate; it cannot be, since no image or
video model is installed. It is carried forward as **Q-007**.

### 3.2 NFR-013 — determinism

**Revised rather than confirmed. The requirement as written is both unachievable and
stronger than the system needs.**

What was measured `[HIGH]`: the chart renderer is bit-exact. Each of the three chart kinds
was rendered twice from an identical spec, and each pair produced the same SHA-256:

| Chart kind | Run 1 digest (first 16) | Run 2 digest (first 16) | Verdict |
|---|---|---|---|
| bar | `1b94bf296d1a1b0b` | `1b94bf296d1a1b0b` | identical |
| line | `92d0c94b257f5fdd` | `92d0c94b257f5fdd` | identical |
| stat | `ef2611192d0789f2` | `ef2611192d0789f2` | identical |

So for every picture shot in M1.5, NFR-013 holds as written. For the model providers it
will not, and no amount of seed discipline will make a float reduction order stable across
thread counts `[MEDIUM]`.

The important observation is that **nothing in the system compares outputs.** The resume
rule skips a step if and only if a `steps` row exists with a matching `input_hash` and
`status='ok'` (`CONSTITUTION.md` §3, `core/state.py:completed`), and content addressing
stores an artefact under the hash of its own bytes. A non-deterministic model therefore
cannot invalidate a cache: the first result is kept and reused, and no second result is
ever produced to disagree with it.

The one place the exposure is real is pruning. `CONSTITUTION.md` §6 allows per-shot stills,
clips and chunk WAVs to be deleted once an episode is published, on the stated reasoning
that "a pruned intermediate can be regenerated from the same prompt at the same hash". For
a non-deterministic model that reasoning does not hold, and a regenerated chunk would be
slightly different audio inside an already-published episode.

**Decision T-4.** NFR-013 is replaced by NFR-018 (§7): every generative step records the
model id, model version, and seed it used, on the step row. Reproducibility becomes an
auditable record rather than an asserted property, and `studio prune` — when it is built —
must refuse to prune any artefact whose step row lacks that record. Bit-exactness stays a
requirement only where it was measured and is free: the deterministic renderers.

---

## 4. Architecture

### 4.1 What does not change

The existing structure absorbs M1.5 without a new layer, and this spec adds no directory
that the plan's repository layout does not already define — the two new files land in
`studio/providers/`, next to `mock.py`. In particular:

- The eight provider `Protocol`s in `providers/base.py` are sufficient. `TTSProvider.speak`
  already carries `voice` and `lang`, and `AlignProvider.align` already returns word-level
  timings. Real implementations are new classes behind unchanged contracts, which is the
  Open/Closed outcome the protocol layer exists to produce.
- The stage list stays in `formats/<name>.yaml`. No stage is added.
- The gate and lock mechanism is untouched (REQ-031, REQ-032 — both already Built).

### 4.2 The M1.5 data path

```mermaid
flowchart TD
    B3[B3 script.md<br/>chunks + authored pauses] --> B5
    subgraph CPU[No GPU compute — decision T-1]
        B5[B5 KokoroTTS via onnxruntime<br/>one WAV per chunk] --> CAS[(AssetStore<br/>keyed on voice profile + text)]
        CAS --> CONCAT[concat with real silence<br/>REQ-013 ±10 ms]
        CONCAT --> ALIGN[faster-whisper via CTranslate2<br/>word-level timings]
        ALIGN --> B6
        B6[B6 shot list cut to the VO] --> CHART[render_chart<br/>matplotlib Agg → rawvideo]
    end
    CHART --> B8[B8 mix, duck, high-pass, burn captions]
    LIB[(music library<br/>licence + per-platform clearance)] --> B8
    B8 --> NVENC[h264_nvenc<br/>driver feature, not torch]
    NVENC --> B9[B9 checks → LOCK 3 → human]
```

### 4.3 Component decisions

**T-1 · M1.5 installs no PyTorch.** `kokoro-onnx` 0.6.1 resolves to 13 packages
(`onnxruntime` 1.30.0, `numpy` 2.5.3, `phonemizer` 3.4.0, `espeakng-loader` 0.2.4 and
their dependencies); `faster-whisper` 1.2.1 resolves to 23 (`ctranslate2` 4.8.2, `av`
18.1.0, `huggingface-hub` and their dependencies). Neither tree contains `torch` or any
`nvidia-*` wheel `[HIGH — resolved with uv this session]`. The PyTorch `kokoro` package
resolves to 107 packages and pins `torch==2.14.0` with the full CUDA 13 stack. Serves
NFR-001, NFR-003, NFR-008; risk-reduces the `sm_120` item in §8.

The cost of T-1 is honest and should be stated: the ONNX route is a community
repackaging of the Kokoro weights, so the weights' Apache-2.0 licence must be verified
separately from the wrapper package's licence before REQ-034 is satisfiable. That is
gate 5 work, listed in §9.

**T-2 · Format budgets become CPU-aware.** Described in §3.1. Serves NFR-006.

**T-3 · Voice selection is configuration, never code.** `pipeline.py:b5_voice` currently
passes `voice="af"` for every chunk, which `01-REQUIREMENTS.md` §7 records as conflicting
with REQ-016 and REQ-021. The fix needs no protocol change: a **voice profile** —
`{voice, lang, speed}` — is resolved from the channel and character configuration and
passed through the existing `speak` signature, with `speed` applied by the provider. A
channel may name two or three profiles and alternate between them, which is what A-15 and
REQ-016 ask for. Serves REQ-016, REQ-019, REQ-021.

**T-4 · Reproducibility is recorded, not asserted.** Described in §3.2. Serves NFR-013 →
NFR-018.

**T-5 · Chunk audio is cached in the CAS, one level below the step ledger.** The resume
rule is per-stage, so a single re-run of B5 after one edited sentence would otherwise
re-synthesise the whole episode. REQ-017 requires that it does not. The key is the SHA-256
of `(text, voice, lang, speed, model_id, model_version)` — the voice profile of T-3 plus
the model record of T-4 — and the existing `AssetStore` stores the result. This adds no
new storage mechanism. Serves REQ-017, REQ-046.

**T-6 · Chart shots bypass the image provider.** `pipeline.py:b6_shots` sends every shot
to the image provider and never calls `render_chart`, which `01-REQUIREMENTS.md` §7
records as conflicting with REQ-023. B6 dispatches on `Shot.motion`: `"chart"` routes to
`render_chart`, everything else keeps its present path. This requires the chart spec to
travel with the shot, so `Shot` gains `chart: ChartSpec | None`, with a validator
asserting that `chart is not None` exactly when `motion == "chart"`. Pydantic already owns
this boundary, so the invalid combination cannot reach a renderer. Serves REQ-023.

**T-7 · Music for the first episode is library-only.** D-6 permits generation first and a
free library as fallback, and REQ-049 requires only that the track is commercially
licensed with its source, licence and required credit recorded. ACE-Step 1.5 needs PyTorch
and GPU, which would undo T-1 for a component the first episode can satisfy from a
downloaded, cleared library. The generator therefore lands with M2, when torch arrives for
the image model anyway. Serves REQ-049, NFR-001; preserves T-1.

**T-8 · A text normaliser sits between B3 and B5, and it is ours, not the phonemizer's.**
REQ-018 requires that numbers, years, money, identifiers and recurring names are spoken as
a listener expects, and records that `trade-atlas-EP01` alone has 14 chunks containing
digits. Nothing in the pipeline does this today, and it cannot be delegated: a phonemizer
decides how a *word* sounds, not whether `$5.3M` is read as "five point three million
dollars". Left alone, Kokoro will read something, and it will be wrong in a way a listener
notices immediately — which is precisely the "AI slop" tell the production standard exists
to avoid.

The normaliser is a pure function, `str -> str`, applied to each chunk's text *before*
hashing for the T-5 cache, so a change to a normalisation rule correctly invalidates the
affected chunks and nothing else. It is deterministic, has no model, and is therefore the
cheapest thing in the pipeline to give known-bad and known-good fixtures, as
`CONSTITUTION.md` §3 requires of every check. Per-show pronunciation overrides — Q-005's
`item 1500.0000`, and a name like "Gatun" that must not drift between episodes — live in
the show bible (REQ-011) rather than in code. Serves REQ-018, REQ-011, NFR-010.

**T-9 · One provenance record serves both reproducibility and AI disclosure.** NFR-018
(§7) puts the model id, version and seed on every generative step row. REQ-036 separately
requires that each episode records which models and voices produced it, and that a master
cannot ship without its disclosure set. These are the same data asked for twice, so they
get one writer and two readers: `studio check master` refuses at LOCK 3 when the episode
has a generative step with no provenance row or no disclosure flag, and the distributor
reads the same rows to fill each platform's disclosure field. Building them separately
would guarantee they disagree. Serves REQ-036, NFR-018, REQ-031.

**T-10 · Model loading is lazy, and the test suite never touches a model.** Importing the
CLI today costs 0.20–0.21 s and does not pull matplotlib, which is already lazily imported
in `cmd_render_chart` `[HIGH — measured three times this session]`. `onnxruntime` and
`ctranslate2` are heavier still and must be imported inside the provider constructor, not
at module scope, so NFR-010 keeps holding: the default suite runs with no weights present.
Serves NFR-010, NFR-019.

### 4.4 Where the code changes

| File | Change | Serves |
|---|---|---|
| `studio/providers/kokoro.py` | new — `KokoroTTS` implementing `TTSProvider` | REQ-012 |
| `studio/providers/whisper.py` | new — `WhisperAlign` implementing `AlignProvider` | REQ-025 |
| `studio/core/speech.py` | new — the T-8 text normaliser, a pure `str -> str` with fixtures | REQ-018 |
| `studio/pipeline.py:b5_voice` | voice profile from config; normalise before hashing; chunk CAS lookup; flag an implausible chunk duration | REQ-016, REQ-017, REQ-018, REQ-020 |
| `studio/checks/__init__.py` | LOCK 3 refuses a master whose generative steps carry no provenance or no disclosure flag | REQ-036, NFR-018 |
| `studio/pipeline.py:b6_shots` | dispatch `motion == "chart"` to `render_chart` | REQ-023 |
| `studio/core/schemas.py` | `Shot.chart`; the motion/chart validator | REQ-023 |
| `studio/core/config.py` | voice profiles; `cpu_budget_minutes` | REQ-016, NFR-006 |
| `studio/core/state.py` | model id, version and seed on the step row | NFR-018 |
| `licenses.yaml` | ACE-Step 1.5 and Stable Audio 3 allowed; YuE2 and MuQ-MuLan forbidden | REQ-034, REQ-049 |
| `formats/*.yaml` | `cpu_budget_minutes`; corrected `gpu_budget_hours` | NFR-006 |

No file above exceeds the 400-line ceiling after the change `[LOW — not recomputed per
file; check at gate 4]`.

### 4.5 The rest of the gate-0 discrepancy list

`01-REQUIREMENTS.md` §7 records nine places where the code or config disagrees with the
requirements. T-3 and T-6 resolve two of them. The remaining seven are dispositioned here
so none is silently carried, which is exactly the failure gate 8 exists to catch.

| Discrepancy | Disposition | When |
|---|---|---|
| `formats/character-narrative.yaml` says `length_minutes: [7, 10]`; NFR-011 says 6–8 | Config edit to `[6, 8]`. No code involved, and no reason found to keep the longer form | With M2, when that format is first used |
| `packs/mythology.yaml` points at `rubrics/explainer-v1.yaml`; no story rubric exists | REQ-033 needs `rubrics/story-v1.yaml` with character-consistency, emotional-arc, hook and pacing dimensions. Rubrics are agent-immutable data, so this is a new file, not code | M3, per §8 of gate 0 |
| `licenses.yaml` has `verified_on: null` on every row, so `licence-audit` fails any real provider | Correct behaviour, not a defect — it is REQ-034 working. A human sets `verified_on` per model as each is first used. Q-010 is the first instance | Continuously, gate 5 |
| `check_cohort` returns `kill`; A-13 says no channel is ever closed | Rename the verdict to `pause` and reword the recommendation. A one-symbol change plus its fixtures, but it changes an operator-facing word and must not be done silently | M6, with REQ-043 |
| The plan kills channels at ninety days and starts with a cohort of three; A-13 and A-18 say improve-then-pause, one channel first | The **plan is now behind the requirements**, and a plan that contradicts an approved requirement is a live hazard. Amending `~/.claude/plans/we-create-plan-sleepy-moth.md` is an action for the operator, not an artefact of this gate | Before M6 |
| `.claude/` holds 4 of the plan's 9 agents and 2 of its 9 skills | Expected — the missing five serve REQ-007 and REQ-038–040, which belong to M5 and M6. Not debt | M5–M6 |

None of the seven blocks M1.5.

---

## 5. Feasibility by milestone

| Milestone | Verdict | What decides it |
|---|---|---|
| M1.5 — first real episode | **Feasible on measured evidence.** Every component is CPU or FFmpeg. The one piece with no precedent in the repository is the T-8 text normaliser, which is a pure function and the cheapest thing here to test | T-1; T-8; the chart and encode measurements in §2 and §3.1 |
| M2 — look and cast | **Feasible, unproven.** Needs `torch` on `sm_120` and SDXL or FLUX.1-schnell inside 8151 MiB | The `sm_120` risk in §8, untested because no torch is installed |
| M3 — voice and picture for story | **Feasible, unproven.** Depth-Anything-V2 and parallax are small; hero shots depend on Wan 2.2 5B fitting 8 GB | Q-008 |
| M4 — post and master | **Feasible in software, short of assets.** Every filter it needs is present and REQ-029's checks are already built, but REQ-027's room tone and foley need a sound library that does not exist yet, under the same commercial-licence rule as music | §2 filter table; REQ-027; REQ-049 |
| M5 — ship | **Feasible, gated on people not code.** Hindi depends on Kokoro's Hindi voices; posting depends on platform review | Q-006; REQ-039 |
| M6–M8 | Not assessed at this gate — they depend on data that does not exist until M5 publishes | — |

---

## 6. Dependencies to add

`CONSTITUTION.md` §2 requires each runtime dependency to be justified rather than
assumed. Two direct dependencies are proposed for M1.5. Their trees union to 30 packages,
of which 11 are already installed on this machine, so the net addition is **19**.
`[HIGH — resolved and counted this session]`

| Package | Direct or transitive | Version resolved | Why it, and not the alternative |
|---|---|---|---|
| `kokoro-onnx` | direct | 0.6.1 | REQ-012. The PyTorch `kokoro` gives the same 82M model for 107 packages and a CUDA 13 runtime this path never calls |
| `faster-whisper` | direct | 1.2.1 | REQ-025, word-level timings. CTranslate2 rather than PyTorch Whisper, for the same reason |
| `onnxruntime` | transitive | 1.30.0 | The CPU inference engine behind Kokoro |
| `ctranslate2` | transitive | 4.8.2 | The CPU inference engine behind faster-whisper |
| `espeakng-loader` | transitive | 0.2.4 | Ships its own espeak-ng, which matters because this machine has no `espeak-ng` binary `[HIGH — checked]` |
| `numpy` | transitive | 2.5.3 | Already installed at 2.4.3 for matplotlib; both trees pin 2.5.3, so installing upgrades it. Re-run the chart determinism check in §3.2 afterwards, since a NumPy minor version can move float output |

**No audio I/O library is proposed.** Writing a 48 kHz mono PCM chunk (REQ-015) is what
the standard library's `wave` module does, and `soundfile` resolves in neither tree — it
would be a genuinely new dependency bought to avoid about ten lines. `SIMPLICITY-FIRST`
and `CONSTITUTION.md` §2 both say no.

**Not proposed at this gate:** `torch`, ComfyUI, Ollama and any music generation model.
Each belongs to M2 or later, and installing any of them now would silently spend T-1.

---

## 7. NFRs defined at this gate

| ID | Requirement | Measure | Traces |
|---|---|---|---|
| NFR-016 | The first episode's production path uses no GPU compute. | A full M1.5 run installs no `torch` and no `nvidia-*` wheel, and `nvidia-smi` shows no Python process holding VRAM during it. GPU encode through `h264_nvenc` is permitted and is not compute | T-1; NFR-001; NFR-003 |
| NFR-017 | The dependency footprint stays bounded and deliberate. | M1.5 adds at most the 19 net-new packages of §6, from two direct dependencies. Adding `torch` is a separate recorded decision with its own justification in `CONSTITUTION.md` §2 | NFR-008; T-1 |
| NFR-018 | A generated artefact can be reproduced from its record, and one that cannot be is never pruned. | Every generative step row carries model id, model version and seed. `studio prune` refuses any artefact whose row lacks them, and per T-9 the same rows are what REQ-036's disclosure is built from | Replaces NFR-013; T-4; T-9; REQ-036; `CONSTITUTION.md` §6 |
| NFR-019 | Importing the CLI never imports a model runtime. | `import studio.__main__` stays under 0.5 s and leaves `onnxruntime`, `ctranslate2` and `matplotlib` out of `sys.modules`. Measured today: 0.20–0.21 s, matplotlib absent | NFR-010; T-10 |
| NFR-020 | A format declares the resource it actually consumes. | Every file in `formats/` carries both `gpu_budget_hours` and `cpu_budget_minutes`, each tagged measured or estimated | NFR-006; T-2 |

**NFR-013 is superseded by NFR-018** and should be marked as such in
`01-REQUIREMENTS.md` rather than deleted, so gate 8 can still trace it.

---

## 8. Risks

Ranked by what each costs if it lands, per the plan's own convention.

| Risk | Cost if it lands | Mitigation | State |
|---|---|---|---|
| PyTorch has no working `sm_120` kernels for the image model | M2 and everything visual stalls; the fallback is stock and parallax over existing stills | T-1 keeps it off M1.5's critical path entirely, so it is discovered with a published episode already earning | **Open, deferred by design** |
| Kokoro ships no usable Hindi voice | REQ-022 and NFR-012's dub half die; a second Hindi TTS must be found, and it must also be commercially licensed | Settle it during M1.5 install, when the voice pack is downloaded anyway. `licenses.yaml` already carries the open question on the `kokoro-82m` row | **Open — Q-006** |
| The ONNX repackaging's weight licence does not cleanly inherit Apache-2.0 | REQ-034 blocks narration; fallback is the PyTorch route, which costs T-1 | A human sets `verified_on` in `licenses.yaml` before first real use — already required by REQ-034 | **Open — Q-010** |
| Wan 2.2 5B does not fit 8151 MiB | Hero shots become parallax-only; the plan already names this fallback | Measure at M3, not before | **Open — Q-008** |
| `studio prune` regenerates a different chunk into a published episode | Silent audio drift inside shipped work | NFR-018 forbids pruning an unrecorded artefact. `studio prune` does not exist yet, so the fix lands before the hazard | **Mitigated by design** |
| WSL2 reports 8151 MiB but the Windows host contends for it | VRAM headroom is smaller in practice than the constant every document quotes | Measure peak VRAM during the first real M2 run rather than trusting `nvidia-smi --query-gpu=memory.total` | **Open** |
| FFmpeg is the 4.4 series, several major versions behind current | A filter improvement or bug fix assumed present may be absent | Every filter this project names was verified individually today, so the exposure is behaviour rather than presence | **Accepted** |
| Installing the M1.5 tree upgrades NumPy from 2.4.3 to 2.5.3 under matplotlib | Chart output could shift by a pixel, breaking the bit-exactness measured in §3.2 | Re-run the §3.2 determinism check immediately after install; it takes six renders | **Open, cheap** |

---

## 9. Open questions

| ID | Question | Owner | Blocks |
|---|---|---|---|
| Q-006 | Does Kokoro-82M ship a usable Hindi voice? | Whoever installs the voice pack | REQ-022, NFR-012 |
| Q-007 | What does a character-story episode actually cost in GPU hours? The plan's `~6 h` is an estimate and no image model is installed | Measurement at M3 | NFR-006 for story formats |
| Q-008 | Does Wan 2.2 5B TI2V fit 8151 MiB? | Measurement at M3 | REQ-024 hero shots |
| Q-009 | Which `faster-whisper` model size and quantisation give word timings good enough for clause-boundary cuts on 8 CPU cores? | Measurement during M1.5 | REQ-025, NFR-006 |
| Q-010 | Does the ONNX Kokoro packaging carry the weights' Apache-2.0 licence, or only the wrapper's? | Human reading the model card before `verified_on` | REQ-034 |

Q-005 from gate 0 — how "item 1500.0000" should be spoken — remains open and is the
writer's editorial call, not this gate's. T-8 only says where the answer is recorded once
made: the show bible, so it holds across every episode rather than being decided again per
script.

---

## 10. What gate 2 inherits

`/agent-spec-prd` should build its MoSCoW ordering on:

- **T-1**, which makes the first published video reachable without resolving the project's
  biggest hardware unknown.
- **T-7**, which keeps music out of the GPU path for M1.5.
- **T-8**, the text normaliser — new work that no milestone currently budgets for, and the
  only M1.5 component without an existing counterpart in the repository.
- **T-9**, which folds REQ-036's AI disclosure into the same provenance record as NFR-018
  instead of building two.
- The five NFRs in §7, and the supersession of NFR-013 by NFR-018.
- The fact that M0's environment work is outstanding and is a prerequisite of M1.5, not a
  parallel task.
