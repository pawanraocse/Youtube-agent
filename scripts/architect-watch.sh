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
claude -p "/studio-architect watch" \
  --permission-mode acceptEdits \
  --allowedTools "Read,Write,Edit,Glob,Grep,Agent,WebSearch,WebFetch,Bash(python -m studio:*),Bash(python scripts/hf_sweep.py)" \
  2>&1 | tee -a "$log"
