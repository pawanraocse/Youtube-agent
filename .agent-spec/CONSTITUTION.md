# CONSTITUTION

Rules that hold across this project. Every line points at a file that was read.

## 1. Project context

A multi-channel AI video studio built to earn money at zero marginal cost. Reasoning
runs on a Claude Code subscription with Gemini free tier and Ollama as fallbacks; media
generation runs locally on an RTX 5070 with 8151 MiB VRAM.

Three constraints shape every decision, and all three are load-bearing:

- **Zero marginal cost.** No API bill at any stage. Any change that introduces a
  recurring per-unit cost needs an explicit decision, not a default.
- **8 GB VRAM.** Full AI video cannot be the primary renderer. The default path is
  stills plus 2.5D parallax; AI video is reserved for a few hero shots.
- **Commercial monetisability.** Every model weight must permit commercial use and
  every music track must be cleared on every platform it is posted to. `licenses.yaml`
  is the record and `studio licence-audit` is the enforcement.

Commit subjects are sentence-case prose describing the change and its reasoning, with a
body explaining why (`git log`, 2 commits).

## 2. Hard dependencies

The real list from `pyproject.toml`, not what is conventional for the stack:

- `pydantic>=2.7` — validation at the skill/CLI boundary only
- `pyyaml>=6.0` — config trees
- `matplotlib>=3.8` — animated charts for data-explainer shots. Added 2026-09-15 for
  M1.5: that format's picture is charts, and the alternative — asking an image model
  to draw them — spends GPU on something a deterministic plotter does exactly, for
  free, and with numbers that are actually the cited numbers. Object API and the Agg
  canvas only, never `pyplot`, whose global state is unsafe under B6's thread pool.
- `pytest>=8.0` — dev only

The `media` extra (added 2026-11-15, the real-media studio). Every one runs on this
machine with no network call after the one-time weight download (NFR-001, NFR-002):

- `kokoro-onnx` + `soundfile` — Kokoro-82M narration on the CPU through ONNX, so voice
  never competes with the image models for the 8 GB card and never imports torch.
- `faster-whisper` — word timings for captions and cuts (CTranslate2, CPU int8). Its own
  PyAV decoder is bypassed: audio is decoded with FFmpeg (`providers/whisper.py`).
- `torch`, `diffusers`, `transformers`, `accelerate` — FLUX.2 [klein] 4B stills and
  Wan 2.2 TI2V-5B hero clips. There is no smaller way to run these models locally.
- `bitsandbytes` — NF4 quantisation, the only reason both models fit 8,151 MiB.
- `pillow`, `numpy` — image and array handoffs between the above.

Without the extra, `--providers mock` and the default test suite still run: the real
providers import their libraries lazily, inside the call.

That is everything. There is no LangChain, no LangGraph, no Temporal, no ORM, no
logging framework and no HTTP client. **Adding a runtime dependency is a decision to
justify, not a convenience.** Temporal was considered and rejected in the plan: SQLite
plus content addressing is ~250 lines and is the right size for one person on a laptop.

FFmpeg is a hard external dependency, invoked as a subprocess. Verified present:
`loudnorm`, `sidechaincompress`, `zoompan`, `atempo`, `minterpolate`, `subtitles`, and
`h264_nvenc` for hardware encoding.

## 3. Custom project rules

**Judgement and determinism never mix.** Agents reason; the `studio` CLI does not. The
CLI contains no LLM calls, and agents do not compute. The contract between them is
`studio <cmd> --json` in, `studio ... --input <file>` out. Nothing else crosses.
(`studio/__main__.py`, plan §Architecture.)

**`from __future__ import annotations` at the top of every module.** Present in all 11
non-empty source files.

**Pydantic is the boundary layer, dataclasses are internal.** `BaseModel` appears only
in `core/schemas.py` (6 models) — the artefacts agents produce. Internal structures use
`@dataclass`, frozen where they are config (`core/config.py`, `core/state.py`,
`core/context.py`, `checks/__init__.py`).

**Provider interfaces are `Protocol`, and callers never branch on the implementation.**
8 protocols in `providers/base.py`. The active chain is chosen by config, so swapping a
vendor touches YAML and no Python.

**The stage list comes from `formats/<name>.yaml`, never from code.** `pipeline.run()`
iterates `ctx.fmt.stages`. A listicle that skips casting and a music video that composes
before picture are both config changes. (`studio/pipeline.py:run`.)

**The resume rule is the one invariant everything rests on:** a step is skipped if and
only if a `steps` row exists with a matching `input_hash` and `status='ok'`.
(`core/state.py:completed`.) Any new stage goes through `Store.step` or it is not
resumable.

**Locks open on a recorded human decision and on nothing else.** `gate_is_open()`
rejects `NULL` and rejects `'agent'` explicitly. A critic score, however high, is not a
decision. This is both the quality mechanism and the evidence trail that keeps channels
monetisable. (`core/state.py:gate_is_open`.)

*Amended 2026-11-18 by the operator's decision (topic in, result out; `AUTONOMY-PLAN.md`
§1).* On a channel whose `channels/<slug>/channel.yaml` says `lock_policy: auto`, a lock
also opens on a `gates:<owners>` decision, recorded only when every check and review in
`AUTONOMY-PLAN.md` §3.2 passes (`allow_gates=True`). That is still a recorded decision
with its owners named, never a bare score. `veto:` never opens and stops the gates from
reopening; only a person's `studio approve` does. A channel without `channel.yaml` is
manual, and the rule above applies to it unchanged. The refusals in §3.3 of the plan
apply under every policy.

**No agent reviews its own output, and rubrics are agent-immutable.** Writer ≠ critic,
visual-director ≠ reviewer, producer ≠ compliance. (plan §Nine agents; `rubrics/`.)

**Deterministic checks run before any critic.** There is no point paying a model to read
a script whose citations are missing. A `Finding` is a fact with a location, never an
opinion. (`checks/__init__.py`.)

**Every check has a known-bad fixture it must catch and a known-good it must pass.**
`tests/test_checks.py` and `tests/test_production_standard.py` — the latter builds
non-conforming files with FFmpeg rather than asserting against mocks.

**Every `subprocess.run` passes `capture_output=True`, and every *producing* call also
passes `check=True`.** A failing FFmpeg must raise rather than leave a silent empty file
behind. The 3 analysis probes in `checks/__init__.py` (`_loudness`, `_mono_loudness`,
`_freeze_spans`) parse stderr instead of using `check=True`, because loudnorm exits 0 and
writes its measurement to stderr — but they raise a clear error naming the file when the
encode fails, rather than swallowing it (DEBT-001, resolved 2026-09-16).

**Errors propagate.** Four broad `except`s exist. `core/state.py:step` records the
failure to the step ledger and re-raises. `stages/publish.py:b11_distribute` catches one
platform's upload error so the other platforms still post, collects it, and raises
`GateBlocked` naming every failure once the loop ends. `autopilot.py:cmd_metrics` does
the same for one platform's counts and comments: it names each failure in `errors` and
exits 1. There is no swallowing anywhere.

**Output goes through the CLI, not through `print`.** Zero `print()` calls outside
`__main__.py`. `_emit()` is the single output surface and honours `--json`.

## 4. Banned practices

- **No non-commercial model weights.** `licenses.yaml` names five that are forbidden by
  reason: FLUX.1-dev, XTTS-v2, MusicGen, HunyuanVideo, Edge TTS. Also Wav2Lip, whose
  weights are research-only. `check_licences` fails on any of them, and fails on a
  weight that is merely unverified.
- **Generate music only with a model verified for commercial use; otherwise use a free
  library whose licence allows it.** Decided 2026-09-15 (D-6 in
  `.agent-spec/sdlc/01-REQUIREMENTS.md`), replacing "never generate music" once a free,
  commercially licensed local model was found. ACE-Step 1.5 (MIT) is the first choice and
  Stable Audio 3 (Stability AI Community License, free under $1M a year) the second;
  MusicGen, YuE2 and the MuQ-MuLan encoder are non-commercial. A model is usable only once
  `licenses.yaml` records it with a human `verified_on`. Library tracks must permit
  commercial use, and carry per-platform clearance — YouTube Audio Library terms do not
  carry to Facebook, Instagram or TikTok. Altering or remixing a track never changes who
  owns it.
- **Never copy code from the reference repositories.** They are read for design lessons
  only; one of the five has no licence file at all. (plan §Reference repositories.)
- **No `print()` in library code**, no bare `except`, no swallowed exceptions.
- **No orchestration framework.** SQLite and content addressing, deliberately.
- **Never let appearance prose reach a renderer.** Shot lists carry `character_ids`;
  rendering resolves canon from the registry. A shot naming an unregistered character
  fails validation and the episode cannot advance. (`checks.check_picture`.)
- **Never auto-publish from a dev shortcut.** `--auto-approve` exists for mock and dev
  runs only and records the operator name; it must never be wired into a real publish
  path, and B11 refuses a real publish on such a run. (`pipeline.Context.auto_approve_as`.)
  Unattended publishing exists only on a `lock_policy: auto` channel, through locks the
  gates opened (§3 amendment of 2026-11-18), with `studio pause` and `studio veto` as the
  operator's stops.

## 5. Known debt

- **SQL leaks outside `core/`.** `__main__.py` (1 site) calls `store.conn.execute`
  directly rather than going through a `Store` method. `pipeline.py` and `studio/stages/`
  have none (checked 2026-11-16). The boundary is otherwise clean; that one should become a
  named method.
- **No logging at all.** Zero `import logging`. Acceptable while the CLI is the only
  surface, but long unattended renders will eventually need it. [INFERRED]
- `comfy/`, `characters/` and `shows/` are empty directories the plan names but M0 did
  not populate.

## 6. Resolved by the developer (2026-09-12)

**Local only.** Nothing leaves this machine except finished uploads through the platform
APIs. There is no cloud render path, and adding one would break the zero-marginal-cost
constraint in §1 — treat a proposal to burst to a rented GPU as a change to the project's
premise, not an optimisation.

**Own tooling, not a product.** No multi-tenancy, no auth, no billing, no API stability
obligation. Optimise for speed of change: refactor the CLI surface freely, and do not add
abstraction whose only justification is a hypothetical second user. The plan notes that
operating this for others is the highest-probability revenue in the document; that
remains a business option and is explicitly *not* a design constraint today.

**Assets: keep masters, prune intermediates.** Once an episode reaches `PUBLISHED`, the
per-shot stills, clips and chunk WAVs are deletable; masters, verticals, thumbnails and
every database row are kept. Content addressing means a pruned intermediate can be
regenerated from the same prompt at the same hash, so pruning costs GPU time and nothing
else. Not yet implemented — no `studio prune` exists, and the store currently grows
without bound.
