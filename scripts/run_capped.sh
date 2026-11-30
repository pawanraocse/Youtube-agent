#!/usr/bin/env bash
# Run one heavy command under the memory and GPU safeguards and record its peaks. Used by the
# presenter renderers (studio/providers/presenter.py) for every model and scorer subprocess;
# copied from the Task 5 bake-off guard (data/models/bakeoff/scripts/run_capped.sh).
# Usage: run_capped.sh <logdir> <name> <cmd...>
#  * the command runs in `systemd-run --user --scope -p MemoryMax=$MEM_MAX -p MemorySwapMax=$SWAP_MAX`
#    (defaults 17G and 1G; unit $UNIT_PREFIX-<name>-<pid>);
#  * every 1 s: MemAvailable; below KILL_MIB (default 2500) the scope is killed;
#  * every 5 s: nvidia-smi (VRAM, power, util), free -m, cgroup memory.current/anon/file/swap, disk read MB/s;
#    disk reads > 300 MB/s for > 120 s in a row kill the scope (per-step weight streaming);
#  * <logdir>/<name>.{log,gpu.csv,mem.log,watch.log,peaks.txt}.
#  * after the 12:30 crash (2026-11-22, bugcheck 0x154 + WHEA during LongCat line C, 74 s after line B's
#    22-min render ended): an idle cooldown of COOLDOWN seconds (default 300) runs first, logging GPU
#    temperature; temperature.gpu is logged during the run and its peak reported.
set -u
LOG=$1; NAME=$2; shift 2
KILL_MIB=${KILL_MIB:-2500}; IO_MBS=${IO_MBS:-300}; IO_SECS=${IO_SECS:-120}
mkdir -p "$LOG"
COOLDOWN=${COOLDOWN:-300}
T0=$(nvidia-smi --query-gpu=temperature.gpu,power.draw --format=csv,noheader)
sleep "$COOLDOWN"
T1=$(nvidia-smi --query-gpu=temperature.gpu,power.draw --format=csv,noheader)
echo "$(date -Is) cooldown ${COOLDOWN}s: before [$T0] after [$T1]" | tee "$LOG/$NAME.cooldown.txt"
MEM_MAX=${MEM_MAX:-17G}; SWAP_MAX=${SWAP_MAX:-1G}
UNIT=${UNIT_PREFIX:-bakeoff}-$NAME-$$
CG=/sys/fs/cgroup/user.slice/user-1000.slice/user@1000.service/app.slice/$UNIT.scope
DISK=$(basename "$(df --output=source "$LOG" | tail -1)")
rsect() { awk -v d="$DISK" '$3==d{print $6}' /proc/diskstats; }
nvidia-smi --query-gpu=timestamp,memory.used,power.draw,utilization.gpu,temperature.gpu --format=csv -l 5 > "$LOG/$NAME.gpu.csv" 2>&1 &
GPU=$!
( while true; do echo "=== $(date +%s)"; free -m; sleep 5; done ) > "$LOG/$NAME.mem.log" 2>&1 &
MEM=$!
START=$(date +%s)
systemd-run --user --scope -q --unit="$UNIT" -p MemoryMax="$MEM_MAX" -p MemorySwapMax="$SWAP_MAX" "$@" > "$LOG/$NAME.log" 2>&1 &
P=$!
KILLED=0; HOT=0; last=$(rsect); tick=0; mbs=0; cgcur=0; anon=0; file=0; swp=0
echo "# t memavail_mib disk_read_mb_s cg_current_mib cg_anon_mib cg_file_mib cg_swap_mib" > "$LOG/$NAME.watch.log"
while kill -0 $P 2>/dev/null; do
  avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
  tick=$((tick+1))
  if [ $((tick % 5)) -eq 0 ]; then
    now=$(rsect); mbs=$(( (now-last)*512/5/1000000 )); last=$now
    if [ "$mbs" -gt "$IO_MBS" ]; then HOT=$((HOT+5)); else HOT=0; fi
    if [ -r "$CG/memory.current" ]; then
      cgcur=$(( $(cat $CG/memory.current)/1048576 )); swp=$(( $(cat $CG/memory.swap.current)/1048576 ))
      anon=$(awk '$1=="anon"{print int($2/1048576)}' $CG/memory.stat); file=$(awk '$1=="file"{print int($2/1048576)}' $CG/memory.stat)
      cat $CG/memory.peak > "$LOG/$NAME.cgpeak" 2>/dev/null; cat $CG/memory.swap.peak > "$LOG/$NAME.cgswappeak" 2>/dev/null
    fi
  fi
  echo "$(date +%s) $avail $mbs $cgcur $anon $file $swp" >> "$LOG/$NAME.watch.log"
  if [ "$avail" -lt "$KILL_MIB" ]; then
    echo "$(date -Is) MemAvailable ${avail} MB < ${KILL_MIB}: killing $UNIT" | tee -a "$LOG/$NAME.log"
    systemctl --user kill -s KILL "$UNIT.scope"; KILLED=1; break
  fi
  if [ "$HOT" -gt "$IO_SECS" ]; then
    echo "$(date -Is) disk reads > ${IO_MBS} MB/s for ${HOT} s: killing $UNIT" | tee -a "$LOG/$NAME.log"
    systemctl --user kill -s KILL "$UNIT.scope"; KILLED=2; break
  fi
  sleep 1
done
wait $P; RC=$?
END=$(date +%s)
kill $GPU $MEM 2>/dev/null
TOTAL=$(awk '/MemTotal/{print int($2/1024)}' /proc/meminfo)
W="$LOG/$NAME.watch.log"
MINAVAIL=$(awk '!/^#/{if(m==""||$2<m)m=$2}END{print m}' "$W")
PEAKIO=$(awk '!/^#/&&$3>m{m=$3}END{print m+0}' "$W")
IO300=$(awk '!/^#/&&$3>300{n++}END{print (n+0)}' "$W")
MEANIO=$(awk '!/^#/{s+=$3;n++}END{printf "%.0f", (n?s/n:0)}' "$W")
PEAKANON=$(awk '!/^#/&&$5>m{m=$5}END{print m+0}' "$W")
PEAKSWP=$(awk '!/^#/&&$7>m{m=$7}END{print m+0}' "$W")
CGPEAK=$(( $(cat "$LOG/$NAME.cgpeak" 2>/dev/null || echo 0)/1048576 ))
PEAKVRAM=$(awk -F', ' 'NR>1{v=$2+0; if(v>m)m=v}END{print m}' "$LOG/$NAME.gpu.csv")
PEAKPOW=$(awk -F', ' 'NR>1{v=$3+0; if(v>m)m=v}END{print m}' "$LOG/$NAME.gpu.csv")
PEAKTEMP=$(awk -F', ' 'NR>1{v=$5+0; if(v>m)m=v}END{print m+0}' "$LOG/$NAME.gpu.csv")
MEANUTIL=$(awk -F', ' 'NR>1{u=$4+0; if(u>0){s+=u;n++}}END{printf "%.0f", (n?s/n:0)}' "$LOG/$NAME.gpu.csv")
echo "name=$NAME exit=$RC killed=$KILLED wall_s=$((END-START)) peak_vram_mib=$PEAKVRAM peak_power_w=$PEAKPOW peak_gpu_temp_c=$PEAKTEMP mean_busy_util_pct=$MEANUTIL min_memavailable_mib=$MINAVAIL peak_sys_ram_used_mib=$((TOTAL-MINAVAIL)) cgroup_peak_mib=$CGPEAK cgroup_peak_anon_mib=$PEAKANON cgroup_peak_swap_mib=$PEAKSWP peak_disk_read_mb_s=$PEAKIO mean_disk_read_mb_s=$MEANIO samples_over_300=$IO300" | tee "$LOG/$NAME.peaks.txt"
exit $(( RC != 0 || KILLED != 0 ))
