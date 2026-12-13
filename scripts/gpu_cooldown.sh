#!/usr/bin/env bash
# The guard's idle cooldown before a heavy step (run_capped.sh calls it). Usage: gpu_cooldown.sh <logfile>
#  * COOLDOWN seconds (default 300): without COOL_TO_C, a fixed sleep of that long, as it always was;
#  * COOL_TO_C: wait COOLDOWN_MIN seconds (default 30), then poll every POLL_S (default 5) until the card
#    is at or below COOL_TO_C degrees, never longer than COOLDOWN in all. The fixed sleep was 420 s of
#    every 688 s Wan A14B clip (2026-12-06); the cap keeps the old wait as the worst case;
#  * PLATEAU_S (default 30): it also ends once the card has not cooled at all over that long, because it is
#    then at its idle temperature. After a dozen clips the idle card sat at 52-53 C, and a 50 C target alone
#    ran every wait to its cap (2026-12-06).
# Writes "<date> cooldown <N>s ...: before [temp, power] after [temp, power]" to the log.
set -u
OUT=$1
COOLDOWN=${COOLDOWN:-300}; POLL_S=${POLL_S:-5}; PLATEAU_S=${PLATEAU_S:-30}
probe() { nvidia-smi --query-gpu=temperature.gpu,power.draw --format=csv,noheader; }
T0=$(probe)
if [ -z "${COOL_TO_C:-}" ]; then
  sleep "$COOLDOWN"
  T1=$(probe)
  echo "$(date -Is) cooldown ${COOLDOWN}s: before [$T0] after [$T1]" | tee "$OUT"
  exit 0
fi
MIN=${COOLDOWN_MIN:-30}; [ "$MIN" -gt "$COOLDOWN" ] && MIN=$COOLDOWN
START=$SECONDS
STEPS=$(( PLATEAU_S / (POLL_S > 0 ? POLL_S : 1) )); SEEN=()
sleep "$MIN"
while :; do
  T1=$(probe); NOW=${T1%%,*}; SEEN+=("$NOW")
  if [ "$NOW" -le "$COOL_TO_C" ]; then HOW=reached; break; fi
  if [ "${#SEEN[@]}" -gt "$STEPS" ] && [ "$NOW" -ge "${SEEN[$(( ${#SEEN[@]} - 1 - STEPS ))]}" ]; then
    HOW="settled at ${NOW} C"; break
  fi
  if [ $((SECONDS - START)) -ge "$COOLDOWN" ]; then HOW="cap ${COOLDOWN}s"; break; fi
  sleep "$POLL_S"
done
echo "$(date -Is) cooldown $((SECONDS - START))s to <= ${COOL_TO_C} C, ${HOW}: before [$T0] after [$T1]" | tee "$OUT"
