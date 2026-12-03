# Archived session snapshots

> Rotated out of SESSION-SNAPSHOT.md on 2026-11-30. Nothing here is deleted;
> it is moved so the live file stays small enough to load in full.

## 2026-11-30 (late) — stale-stage and WanI2V out-of-memory fixes merged

Both fixes from the parallel sessions are merged into this branch with no conflicts. The A14B provider and the WanI2V change both survive in `studio/providers/gpu.py`.

- Stale stages after a re-ingest (branch claude/sleepy-newton-8fdc2f, commit df4b984). Re-ingesting a changed B4S storyboard let `make` go straight to B9 on the old picture, because a step's identity hashes no artefact, so B5 to B8 and LOCK 2 still read as done. `cmd_ingest` now supersedes every later stage of the format and its locks after recording a step, as `redo --from` does, and reports `superseded_steps`. A new test also pins that a B7E review whose `target_sha` names another picture does not satisfy LOCK 2. Open: any re-ingest, even of an unchanged artefact, now resets later locks; telling them apart needs an artefact hash on the step row (a schema change). The defective run's step history was lost to the operator's redo.
- WanI2V.prepare out of VRAM (branch claude/xenodochial-elion-fe43b3, commit 6bc3443). Reloading the saved NF4 umT5 put its unquantised 1.96 GiB bf16 embedding table on the card last, past the 7.40 GiB cap. The saved-copy loader now keeps the table on the CPU and `prepare` feeds the encoder `inputs_embeds`. Verified by a mocked test and by a real encode of a new prompt in that session: 11 s, peak 3996 MiB allocated and 4086 MiB reserved (was about 5.9 GiB), with the negative prompt's embed identical to its cached copy. Open: the quantise-on-load path (no saved copy, a fresh box) still runs out of VRAM the same way; the `WanI2V` docstring still quotes the old 5.86 GiB peak; in a worktree `gpu.NF4_DIR` points at the worktree's absent `data/`.
- In both worktrees the fast suite had the same two failures in tests/test_presenter_start_stills.py, only because the git-ignored `channels/**/*.png` stills are not in a worktree.

