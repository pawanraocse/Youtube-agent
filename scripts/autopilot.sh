#!/usr/bin/env bash
# One autopilot tick for every channel whose channel.yaml says `lock_policy: auto`.
# Run by ops/systemd/studio-autopilot.timer, or by hand. A lock file stops two ticks
# overlapping: a render can outlast the timer's interval.
#
#   STUDIO_PROVIDERS=local   renders and drops files (the default: safe before setup)
#   STUDIO_PROVIDERS=live    publishes to every platform the channel names (after S-1..S-5)
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p data/autopilot
exec 9>data/autopilot/lock
flock -n 9 || { echo "autopilot: a tick is already running"; exit 0; }

export STUDIO_PROVIDERS="${STUDIO_PROVIDERS:-local}"
log="data/autopilot/$(date +%Y%m%d-%H%M%S).log"
for cfg in channels/*/channel.yaml; do
  [ -e "$cfg" ] || continue
  grep -Eq '^[[:space:]]*"?lock_policy"?[[:space:]]*:[[:space:]]*"?auto' "$cfg" || continue
  slug="$(basename "$(dirname "$cfg")")"
  # A series channel (channel.yaml `niche`) always runs: an empty backlog is refilled by the tick.
  [ "$(python -m studio --json backlog list --channel "$slug" | python -c \
        'import json,sys; d=json.load(sys.stdin); print(bool(d.get("niche")) or any(i["status"] in ("queued","running") for i in d["items"]))')" = "True" ] \
    || continue
  echo "== $slug $(date -Is)" | tee -a "$log"
  # [MEDIUM] tool names as of Claude Code 2026; check `claude --help` if a tool is refused.
  claude -p "/studio-autopilot $slug" \
    --permission-mode acceptEdits \
    --allowedTools "Read,Write,Edit,Glob,Grep,Agent,WebSearch,WebFetch,Bash(python -m studio:*)" \
    2>&1 | tee -a "$log" || echo "autopilot: $slug tick exited non-zero" | tee -a "$log"
done
python -m studio --json report >/dev/null
