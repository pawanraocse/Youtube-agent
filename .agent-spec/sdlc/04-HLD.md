# 04 — High-level design: story-to-video creator (M1.5 slice)

| | |
|---|---|
| Gate | 3 — HLD |
| Feature | `story-to-video-creator` |
| Persona | @ARCHITECT |
| Built from | `03-PRD.md` (gate 2), `02-TECH-SPEC.md` (gate 1), `.agent-spec/CONSTITUTION.md`, `graphify stats` |
| Date | 2026-09-18 |

> **Scope.** This HLD designs the **M1.5 release** — the first real data-explainer episode
> (`trade-atlas-EP01`), whose Must set is PRD §4. Later milestones (characters, story look,
> AI video, multi-platform, advisor) are shown only as boundaries this design must not
> foreclose. The system is **single-user, local, zero marginal cost** (CONSTITUTION §1, §6);
> where the standard HLD template assumes multi-tenancy, invoicing or a service mesh, the
> row is kept and marked **N/A** with the reason, per the skill's "do not drop a row" rule.
>
> **Identifier note.** This project tracks work as `REQ-nn` (requirements), `T-n`
> (tech-spec tasks) and `Q-nnn` (open questions). It has no `GAP-nn` ledger; each design
> choice below cites the `REQ-`/`T-` it serves.

---

## 1. Context and topology

The studio is one Python package (`studio`) driven two ways: a human operator running
`studio` CLI commands, and Claude Code **agents** that reason at the judgement stages and
hand artefacts back through the CLI. Reasoning and determinism never mix (CONSTITUTION §3):
the CLI contains no LLM call, the agents do no arithmetic.

```mermaid
flowchart TB
    OP[Operator] -->|studio run / approve| CLI
    AG[Claude Code agents\nproducer · researcher · writer · critic] -->|ingest --input| CLI
    CLI -->|brief --json| AG

    subgraph studio[studio package]
        CLI[__main__ CLI] --> PIPE[pipeline.run\nresumable stage runner]
        PIPE --> BR[core.briefs\nstage registry + validate]
        PIPE --> CK[checks\ndeterministic gate checks]
        PIPE --> ST[core.state.Store\nSQLite ledger]
        PIPE --> CAS[core.cas.AssetStore\ncontent-addressed files]
        PIPE --> PROV[providers\nProtocol-typed chain]
        PIPE --> RND[render\ncharts · assemble · verticals · captions*]
    end

    PROV -->|TTS| KOK[Kokoro-82M ONNX*]
    PROV -->|Align| WH[faster-whisper*]
    PROV -->|Music| MUS[free library / local gen*]
    PROV -->|Publish| YT[YouTube Data API*]
    RND --> FFM[FFmpeg subprocess]
    ST --> DB[(studio.db SQLite)]
    CAS --> FS[(episode filesystem\n+ assets/ by sha256)]

    classDef new fill:#fde,stroke:#c39;
    class KOK,WH,MUS,YT new;
```

`*` marks the components M1.5 adds; everything else exists today (graph: 29 files, 48
edges, 0 cycles). The picture path for M1.5 is CPU matplotlib + FFmpeg — **no GPU, no
PyTorch** (T-1, NFR-016).

## 2. Service boundaries

There is **one deployable**: the `studio` CLI on one WSL2 machine. "Services" here are
module boundaries inside that process, not network services — the correct granularity for
one operator on a laptop (CONSTITUTION §6; NFR-008). Splitting into network services would
add failure domains and latency for no user this design serves.

| Boundary | Responsibility | Why the split | Failure domain |
|---|---|---|---|
| `__main__` (CLI) | Argument parsing, `_emit` output, the two agent contracts | Keeps I/O and orchestration out of domain code (CONSTITUTION: no `print` elsewhere) | A bad command exits non-zero; no state written |
| `pipeline` | The stage runner + gate functions | Single place the resume rule lives (CONSTITUTION §resume rule) | A stage raises → `Store.step` records `failed`, re-raises; run resumes later |
| `core.briefs` | The agent stage registry, brief builder, ingest validator | One table stops brief/validator drift | Validation finding → stage not recorded → agent re-asked |
| `core.state.Store` | The only SQL surface | DIP: high-level pipeline depends on `Store` methods, not on SQLite | DB locked/corrupt → loud failure (NFR-014) |
| `core.cas.AssetStore` | Content-addressed asset store | Makes intermediates regenerable and cached (REQ-017, REQ-046) | Missing asset → regenerate from same hash |
| `providers.*` | All model/vendor calls behind `Protocol`s | OCP/Strategy: a new vendor is a config edit, not a code change (CONSTITUTION §3) | A provider raises → its stage fails loudly, names the model (NFR-014) |
| `checks` | Deterministic gate checks; pure functions over data + files | Objective half of every review; no LLM (CONSTITUTION §deterministic checks) | A finding blocks its gate; never a silent pass |
| `render` | FFmpeg/matplotlib rendering | Isolates subprocess handling | FFmpeg non-zero → raise naming the file (DEBT-001 fix, NFR-014) |

**Deploy cadence:** there is none — the operator runs from a working tree. **No SOLID
violation is introduced:** the largest new unit (the T-8 normaliser) is a pure function;
no file approaches the 400-line ceiling.

## 3. Data model

SQLite (`studio.db`), ten tables, already created in `core/state.py`. M1.5 needs **no new
table** — every M1.5 fact fits the existing schema. The rows M1.5 exercises:

```mermaid
erDiagram
    channels ||--o{ series : has
    series ||--o{ episodes : has
    episodes ||--o{ steps : "resume ledger"
    episodes ||--o{ gates : "lock decisions"
    episodes ||--o{ shots : "timed picture"
    episodes ||--o{ posts : "publish + metrics"
    assets }o--|| steps : "sha256 outputs"
    characters }o--o{ shots : "by id (M2+)"

    steps { text episode_id PK "stage, input_hash" text status "ok/failed/blocked" real wall_seconds }
    gates { text episode_id PK "gate, iteration" text decided_by "NULL until human" text score_json }
    assets { text sha256 PK text kind text path }
    posts { text episode_id PK "platform, asset_sha" text external_id int views int revenue_cents }
    characters { text id PK text voice_id "used M1.5 for narrator" }
```

- **Tenancy / row-level access: N/A.** One operator, one machine, one unauthenticated
  local DB (CONSTITUTION §6). No `tenant_id`, no RLS — adding them would be speculative
  abstraction the constitution forbids.
- **The resume ledger is the load-bearing invariant** (CONSTITUTION): a step is skipped iff
  a `steps` row exists with matching `input_hash` and `status='ok'`. `input_hash` =
  `hash_inputs(topic, fmt, pack, stage)`; `wall_seconds` records cost per stage (AC-012).
- **`gates.decided_by`** is `NULL` until a human decides and is never `'agent'`
  (CONSTITUTION §locks). This is both the quality gate and the monetisation evidence trail.
- **`characters.voice_id`** already exists; M1.5 uses one row for the narrator voice
  (REQ-016), so the audition (REQ-019) writes here without a schema change.

## 4. Interface contracts

No REST/RPC/webhook surface — **N/A**, single local process. The contracts that exist are:

**4.1 The agent contract (internal, the one that matters).** Two CLI calls, defined by the
`core.briefs` stage registry:

| Direction | Call | Payload |
|---|---|---|
| CLI → agent | `studio brief --episode <id> --stage <S> --json` | topic, format, pack, rubric, the JSON Schema of the artefact owed, upstream artefacts, prose to read |
| agent → CLI | `studio ingest --episode <id> --stage <S> --input <file>` | the artefact; validated against the stage schema + deterministic checks; recorded only if clean |

This is a closed contract: `SPECS` in `briefs.py` is the single source for both sides
(brief builder, validator, and "is this stage agent-owned"). M1.5 adds no agent stage — its
new work is deterministic.

**4.2 Outbound provider callbacks.** Only one external API in M1.5: the **YouTube Data
API** (`PublishProvider.publish`), used to upload unlisted (REQ-039). OAuth device flow,
credentials local, never logged (CONSTITUTION: nothing leaves the machine but uploads).
Rate limits and quota are the vendor's; a failed upload raises and the `posts` row is not
written.

## 5. Highest-risk subsystem — the narration-to-picture timing chain

The M1.5 risk is not the charts (deterministic) but the **audio timeline**: TTS quality,
alignment accuracy, and whether any of it is reproducible enough to cache (NFR-013 is
unverified — tech-spec §3.2). The chain:

```mermaid
sequenceDiagram
    participant B3 as script.json
    participant N as T-8 normaliser*
    participant TTS as TTSProvider (Kokoro)*
    participant CAT as concat + authored pause
    participant AL as AlignProvider (faster-whisper)*
    participant CUT as clause-boundary cut
    participant SH as shots timed to narration
    B3->>N: raw chunk text ($3,000,000, "Gatun")
    N->>TTS: spoken form ("three million dollars")
    TTS->>CAT: per-chunk WAV (48kHz mono)
    CAT->>CAT: ± authored pause (±10ms, REQ-013)
    CAT->>AL: vo_en.wav
    AL->>CUT: word timings
    CUT->>SH: cuts on clause boundaries (REQ-025)
```

- **Latency/quality budget:** pause ±10 ms (REQ-013), timeline drift ≤±20 ms by the last
  chunk (REQ-014), adjacent-chunk level within ±2 LU (REQ-015). Alignment must be good
  enough for clause cuts on **8 CPU cores** — the `faster-whisper` size/quantisation is
  **Q-009**, to be measured during M1.5.
- **Provider abstraction:** `TTSProvider` and `AlignProvider` already exist as `Protocol`s;
  M1.5 supplies real implementations chosen by `formats/data-explainer.yaml`'s `providers`
  map, with the mock retained for tests (REQ-012, NFR-010). Kokoro is **ONNX, not torch**
  (T-1): the implementation must import no `torch`.
- **State machine:** each chunk is a CAS entry keyed by `hash(text, voice, speed, model)`
  (REQ-017); an unchanged chunk is never re-synthesised. **This cache is only valid once
  NFR-013 determinism is confirmed on the chosen models** — until then the design treats
  TTS/align output as cache-by-hash but flags the §3.2 check as a gate on trusting it.
- **New pure component:** the **T-8 normaliser** (US-011) sits before TTS. A pure
  `str -> str` function, unit-tested against a known-bad/known-good fixture with no model
  present (NFR-010). It is the only M1.5 component with no existing counterpart.
- **Duration plausibility (REQ-020, Should):** after alignment, a chunk whose spoken
  duration is implausible for its word count is flagged before a human listens — a new
  deterministic check in `checks/` over the alignment output (words ÷ duration outside a
  configured words-per-minute band), feeding the LOCK 1 review rather than blocking render.
- **Verifying artifact:** `tests/test_production_standard.py` (builds real files with
  FFmpeg) for the timing/level tolerances; a new `tests/test_normalise.py` for T-8; the
  §3.2 determinism check for the cache.

## 6. Safety and correctness architecture

The gate that stops a bad output reaching a viewer is **four layers, deterministic first,
human last** (CONSTITUTION §deterministic checks, §locks):

```mermaid
flowchart LR
    A[artefact] --> C[deterministic checks\nfacts with locations]
    C -->|findings| X[stage not recorded\nagent re-asked, capped at 3]
    C -->|clean| K[critic score\nno self-review, rubric immutable]
    K --> H[human lock\ndecided_by != NULL/agent]
    H --> D[disclosure + licence gate*]
    D --> PUB[publish]
```

- **Checks before critic:** `check_demand/beats/script/master/captions/licences` run first
  (existing). A `Finding` is a fact with a location, never an opinion.
- **Critic:** scores against an agent-immutable rubric; ingest recomputes the weighted sum
  and thresholds it (fixed this session — a critic cannot round itself into a pass).
- **Three human locks** (script, picture, master): `gates.decided_by` must be a real name
  (REQ-031). No auto-publish (CONSTITUTION §banned).
- **Net-new disclosure gate (REQ-036):** a master cannot ship unless the AI-disclosure flag
  is set and the episode records which models/voices produced it. Designed as a new
  `check_disclosure` in `checks/` feeding the LOCK 3 / master QC gate, plus a `disclosure`
  field written per episode. **Verifying artifact:** a known-bad fixture (master with no
  disclosure) that must fail LOCK 3.
- **Licence gate (REQ-034, REQ-035, REQ-049):** `check_licences` already fails any
  unverified or forbidden weight; M1.5 extends the music path — a track carries source,
  licence and per-platform clearance, and a required credit is written into the description.

## 7. Metering and cost

**No metered or billed capability is introduced — by design (NFR-001, CONSTITUTION §1).**
There is no invoice derivation, no consumption pricing, no billing rows: **N/A** because
the studio has no customers and no paid API on the production path.

The "cost" the system does track, because channel decisions depend on it (REQ-044, AC-012):

| Cost | Where measured | M1.5 figure |
|---|---|---|
| GPU-hours per episode | design: sum of provider GPU time; M1.5 uses none | **0 h** (NFR-016; picture is CPU matplotlib, encode is `h264_nvenc` driver-only) |
| Wall time per stage | `steps.wall_seconds` (exists) | recorded per run |
| Operator time | `gates.decided_at` deltas across the three locks | ≤ the 10–20 h/week envelope (NFR-007) |
| Marginal $ | none — no paid call | **$0** |

Adding any recurring per-unit cost (e.g. a paid TTS or a rented GPU) is a recorded
constitutional decision (§1), not a default — so the design keeps every M1.5 provider on a
free, local, commercially-licensed footing.

## 8. External integrations

| Integration | Vendor/model | Lifecycle | Consent / limits |
|---|---|---|---|
| TTS | **Kokoro-82M** via `kokoro-onnx` (T-1) | weight downloaded at M1.5 install; `licenses.yaml` row with human `verified_on` before real use (REQ-034) | commercial licence must be verified; Hindi voice is **Q-006** |
| Alignment | **faster-whisper** | local model; size/quant per Q-009 | CPU-only, 8 cores |
| Music | free library (Incompetech/Pixabay) or local gen (ACE-Step 1.5, MIT) — **new `MusicProvider`** | track recorded with source/licence/credit (REQ-049) | per-platform clearance (REQ-035); alter only if licence allows |
| Publish | **YouTube Data API** | OAuth device flow, unlisted upload (REQ-039) | quota is vendor's; new brand account (A-22) |
| Render | **FFmpeg** (external dep) | subprocess; verified filters (CONSTITUTION §2) | none |

**`MusicProvider` is net-new** — no music `Protocol` exists among the eight in
`providers/base.py`. Justified: REQ-049 is an M1.5 Must and music does not fit `Stock`
(video) or `TTS`. It joins the same Strategy pattern; the mock returns silence.

## 9. Core domain engine

The behaviour that earns money: **a resumable stage walk gated by human locks that produces
a monetisable, disclosed, correctly-licensed episode.**

- **Model:** `pipeline.run(ctx)` iterates `ctx.fmt.stages` (from YAML, never code —
  CONSTITUTION), each stage through `Store.step` (resume) or a `_gate` (lock).
- **Locking:** `_gate` = deterministic checks → score → `gate_is_open` (human). Iterations
  capped at 3, then escalate with the score trend rather than loop (existing).
- **The money-making invariant:** nothing reaches `posts` without (a) all checks clean, (b)
  three human locks recorded, (c) disclosure set, (d) licence cleared. Break any and the
  episode cannot advance — which is what keeps the channel monetisable.
- **M1.5 wiring change (REQ-023):** `b6_shots` currently sends every shot to the image
  provider and **never calls the chart renderer** that already exists (`render/charts.py`).
  For the data-explainer format the shot list must route chart shots to `render_chart` and
  only non-chart shots to the image provider. This is the one behavioural edit to an
  existing stage; the LLD specifies the routing key (a shot `kind`/`chart_spec` field).

## 10. Reuse lift

| Module | Reuse / net-new | Action for M1.5 |
|---|---|---|
| `core/state.py`, `cas.py`, `config.py`, `schemas.py`, `briefs.py` | **Reuse as-is** | none — schema and contracts already fit |
| `providers/base.py` | **Reuse + extend** | add `MusicProvider` Protocol (REQ-049) |
| `providers` impls | **Net-new** | real `TTSProvider` (Kokoro-onnx), `AlignProvider` (faster-whisper), `PublishProvider` (YouTube), `MusicProvider` |
| `render/charts.py` | **Reuse, wire in** | call from `b6_shots` for chart shots (REQ-023) |
| `render/` captions | **Net-new** | caption burn-in renderer (REQ-028; `check_captions` already exists) |
| `checks/__init__.py` | **Reuse + extend** | add `check_disclosure` (REQ-036); music clearance already present |
| new `studio/text/normalise.py` | **Net-new** | the T-8 pure function (US-011, REQ-018) |
| `pipeline.py` `b5_voice`/`b6_shots`/`b8_post` | **Reuse + edit** | real providers; chart routing; music mix (REQ-027 ducking) |

No migration/rename squash is needed — the package structure absorbs M1.5 without a new
layer or a moved file (tech-spec §4.1). **Prefer-reuse honoured:** four net-new provider
impls and two net-new pure modules, each justified above; nothing reinvented.

## 11. Non-functional requirements

| NFR | Target | Design that meets it | Verifying artifact |
|---|---|---|---|
| NFR-001 | Free by default | no paid call in any M1.5 provider (§7, §8) | AC-009 |
| NFR-002 | Local only | only outbound call is the YouTube upload | AC-009 |
| NFR-003 / NFR-016 | Fits 8 GB / no GPU for M1.5 | CPU matplotlib + `h264_nvenc`; no torch (T-1) | AC-009; `nvidia-smi` shows no Python VRAM |
| NFR-004 | DramaBox quality | production-standard checks at LOCK 3 (REQ-029) | `test_production_standard.py`, AC-001 |
| NFR-008 | Simple | no framework; module boundaries, not services | AC-010 |
| NFR-010 | Testable without weights | providers behind Protocols; mock default; T-8 pure | AC-008 |
| NFR-013 | Determinism → valid cache | CAS by content hash; **gated on the §3.2 check** | tech-spec §3.2 determinism run |
| NFR-014 | Loud failure | FFmpeg/provider errors raise naming the file (DEBT-001 fixed) | AC-011 |
| NFR-017 | Bounded deps | at most the 19 net-new packages of tech-spec §6, two direct | CONSTITUTION §2 diff |

- **Availability / RPO / RTO: N/A as SLOs** — single local machine, no uptime obligation.
  The recovery design is the resume ledger (§3): a crash loses at most the in-flight stage,
  and `wall_seconds` already-done work is never recomputed. That is the RTO story.
- **Scale envelope:** one channel, two long videos a week (NFR-015). No horizontal scaling
  designed or needed.

## 12. Environments and infrastructure

- **One environment:** the operator's WSL2 machine (RTX 5070, 8151 MiB). **No
  staging/production split — N/A** (CONSTITUTION §6, own tooling).
- **Infrastructure:** Python venv, FFmpeg on PATH, `studio.db` and the episode filesystem
  on local disk, model weights under a local cache. Installing the M1.5 tree upgrades NumPy
  2.4.3 → 2.5.3 under matplotlib — re-run the §3.2 determinism check after install (tech-spec
  risk, cheap).
- **Prerequisite:** M0 environment work (torch-free installs of Kokoro-onnx and
  faster-whisper) is a **precondition of M1.5, not part of it** (tech-spec §1).

## 13. Open questions

| # | Question | Owner | Blocks |
|---|---|---|---|
| Q-006 | Does Kokoro-82M ship a usable, commercially-licensed Hindi voice? | measurement at install | REQ-022 (Should, M5) |
| Q-009 | Which `faster-whisper` size/quant gives clause-boundary-good timings on 8 CPU cores? | measurement during M1.5 | REQ-025, §5 budget |
| Q-016v | `trade-atlas` narrator: one voice or an alternating 2–3 set (A-15, REQ-016)? Config-driven either way, so it does not block this HLD or the LLD's TTS boundary. | operator, at audition (REQ-019) | REQ-016 config, not architecture |
| — | Determinism (NFR-013) of Kokoro-onnx and faster-whisper is unverified; the REQ-017 cache is only trustworthy once the §3.2 check passes. | measurement during M1.5 | REQ-017 cache validity |

## Next gate

`/agent-spec-lld` — classes, schemas and contracts, one file per new component (the four
providers, the T-8 normaliser, the caption renderer, `check_disclosure`, and the
`b6_shots` chart-routing edit).
