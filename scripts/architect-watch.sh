#!/usr/bin/env bash
# Upgrade watch (Mon and Thu): the studio-architect dispatches studio-scout, which writes
# docs/architect/watch-<date>.md and proposals. Run by ops/systemd/studio-architect-watch.timer
# or by hand. Read-only on the web; it never downloads weights or starts a GPU job.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/architect docs/architect
exec 9>data/architect/lock
flock -n 9 || { echo "architect-watch: already running"; exit 0; }

log="data/architect/$(date +%Y%m%d-%H%M%S).log"
# The half that needs no sign-in runs first: the Hugging Face sweep and a dated digest of what is new
# (docs/architect/sweep-<date>.md). From 2026-12-17 every `claude -p` below failed to sign in and the
# watch left nothing; now each run leaves at least the sweep. A failed sweep (no network) does not stop
# the agent run, which reads the same sweep when it can.
PY=.venv/bin/python; [ -x "$PY" ] || PY=python
{ "$PY" scripts/hf_sweep.py && "$PY" scripts/sweep_digest.py; } 2>&1 | tee -a "$log" || true
claude -p "/studio-architect watch" \
  --permission-mode acceptEdits \
  --allowedTools "Read,Write,Edit,Glob,Grep,Agent,WebSearch,WebFetch,Bash(python -m studio:*),Bash(python scripts/hf_sweep.py)" \
  2>&1 | tee -a "$log"
# Keep only the newest watch report beside PROPOSALS.md; older ones go to docs/archive/architect.
"$PY" scripts/sweep_digest.py --archive-watch 2>&1 | tee -a "$log" || true
