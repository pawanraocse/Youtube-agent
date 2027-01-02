# Cleanup record (2026-12-30 to 2027-01-02)

The studio keeps only generic video generation: formats, packs, stages, checks and providers
that any channel can use. Channel content, media and channel-specific tooling live under
`channels/` and `data/`, which are never committed.

## Done

- **Git.** `channels/` and `.agent-spec/` were removed from all history with git-filter-repo,
  which took `.git` from 115 MB to 1.5 MB. Channel media is ignored.
- **Disk.** Unused weights and intermediates were deleted: the TI2V-5B and S2V-14B weights,
  old bake-off models, reference clips nothing reads, and finished presenter intermediates.
  Test and dead channels were removed.
- **Renderers.** Only `cartoon-v2` and `cartoon-v2-wide` (LongCat-Video-Avatar 1.6) remain.
- **The photographic presenter (2027-01-02).** Removed: per-framing start stills, the post
  camera that framed the face (`FaceLocator`, `scripts/face_box.py`), the Ken Burns + MuseTalk
  fallback, the MuseTalk lip-sync provider, `scripts/presenter_takes.py`, and the `presenter`
  format with its `--kind talk`. A renderer that still sets `fallback`, `stills` or
  `post.camera` is now refused at load. Kept: the LongCat graph, the RIFE and Real-ESRGAN post
  chain, the SyncNet `Scorer`, `take` seeds and the text gate.
- **Dead code (2027-01-02).** Removed: `briefs.is_agent_owned`, `AssetStore.put_file` and
  `put_bytes`, `state.StepResult` and `gate_for`, `bible.LOCKS`, `mock.REGISTRY` and
  `schemas.Shot`. `providers/base.py` stays: it is the provider-protocol record the
  constitution cites.
- **Docs.** The video-quality write-ups and old watch reports were moved to `docs/archive/`.
  Only the newest watch and sweep reports stay in `docs/architect/`.
- **Studio DB.** The rows of deleted channels were pruned. A backup is at
  `data/studio.db.bak-20270102-pre-prune`.

## Kept on purpose

- The `data-explainer`, `ai-film` and `motion` formats, and the `geography-economics` pack,
  are generic genres even though no live channel uses them today.
- The MuseTalk venv hosts RIFE and Real-ESRGAN. `scripts/musetalk_run.py` and
  `scripts/syncnet_score.py` stay because the SyncNet scorer uses them. The MuseTalk rows in
  `licenses.yaml` are the record for those helper weights.

## Still open

- The upgrade watch's agent half needs `claude setup-token` in the service environment.
- Optional: a GitHub Support purge of cached views of the pre-rewrite commits.
