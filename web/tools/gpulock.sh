# gpulock.sh: shared GPU lock for shot / photomatch / flickrun scripts (Git Bash sh). Doc: web/tools/_docs/gpulock.sh.md
# Source it (any cwd), then:
#   gpu_lock   [dir] [poll_s] [say]   wait for the lock, reclaim a stale one, write dir/owner; sets GPU_LOCK_GOT=1
#   gpu_unlock                        drop the lock this shell took (GPU_LOCK_DIR, absolute); logs if rmdir fails
# dir defaults to <repo>/web/_shots/.gpu.lock; a relative dir is made absolute at lock time, so a later `cd` cannot
# send the unlock to the wrong path. say=say prints "gpu lock busy HH:MM" on every wait.
# Stale = owner pid (Windows pid of the locking shell) is gone, OR no owner file (old mkdir-only script)
#         AND older than GPU_LOCK_STALE_MIN minutes (default 10) AND no shot/photomatch/serve/headless process runs.
# A lock whose owner is alive is never taken. Old scripts (plain mkdir/rmdir) still work side by side.
GPU_LOCK_STALE_MIN=${GPU_LOCK_STALE_MIN:-10}
GPU_LOCK_GOT=${GPU_LOCK_GOT:-0}
GPU_LOCK_REPO=$(cd "$(dirname "${BASH_SOURCE:-$0}")/../.." 2>/dev/null && pwd)
GPU_LOCK_DIR=${GPU_LOCK_DIR:-$GPU_LOCK_REPO/web/_shots/.gpu.lock}

# Windows pid of the top-level script shell ($$ in MSYS is not the Windows pid).
_gpu_winpid() { cat /proc/$$/winpid 2>/dev/null || echo $$; }

# Image name of a Windows pid ("" when gone). tasklist missing -> "?" so callers treat the owner as alive.
_gpu_image() {
  local out
  out=$(tasklist //FI "PID eq $1" //NH //FO CSV 2>/dev/null) || { echo "?"; return; }
  printf '%s\n' "$out" | grep "\"$1\"" | head -1 | cut -d, -f1 | tr -d '"'
}

# 0 when the owner still runs: its MSYS pid answers kill -0 (survives `sh -c` exec of the last command), or its
# Windows pid runs with the image name written at lock time. Unknown -> alive (never steal on doubt).
_gpu_alive() {
  local pid=$1 img=$2 mpid=$3 cur
  [ -n "$mpid" ] && kill -0 "$mpid" 2>/dev/null && return 0
  [ -n "$pid" ] || return 0
  cur=$(_gpu_image "$pid")
  [ -z "$cur" ] && return 1
  [ "$cur" = "?" ] || [ -z "$img" ] || [ "$cur" = "$img" ]
}

# 0 when any shot-like process runs (or the process list cannot be read).
_gpu_shot_running() {
  local out
  out=$(powershell.exe -NoProfile -NonInteractive -Command "Get-CimInstance Win32_Process | ForEach-Object { \"\$(\$_.ProcessId) \$(\$_.CommandLine)\" }" 2>/dev/null) || return 0
  [ -n "$out" ] || return 0
  printf '%s\n' "$out" | grep -v 'Get-CimInstance' | grep -qiE 'shot\.mjs|photomatch|flickrun|serve|hg-shot-|hg-pm-|--headless'
}

# Prints the reason and returns 0 when the lock dir $1 is stale.
_gpu_stale() {
  local L=$1 pid img mpid age
  [ -d "$L" ] || return 1
  if [ -f "$L/owner" ]; then
    pid=$(sed -n 's/^pid=//p' "$L/owner" | head -1)
    img=$(sed -n 's/^image=//p' "$L/owner" | head -1)
    mpid=$(sed -n 's/^msyspid=//p' "$L/owner" | head -1)
    if [ -n "$pid" ]; then
      _gpu_alive "$pid" "$img" "$mpid" && return 1
      echo "owner pid $pid ($img) is gone; $(sed -n 's/^cmd=//p' "$L/owner" | head -1)"
      return 0
    fi
  fi
  age=$(( ($(date +%s) - $(stat -c %Y "$L" 2>/dev/null || date +%s)) / 60 ))
  [ "$age" -ge "$GPU_LOCK_STALE_MIN" ] || return 1
  _gpu_shot_running && return 1
  echo "no owner, ${age} min old, no shot/Chrome/serve process"
  return 0
}

# Atomic reclaim: rename, check it is still the lock we judged stale, then delete (else put it back).
_gpu_reclaim() {
  local L=$1 T before after
  T="$L.stale.$(_gpu_winpid)"
  before="$(stat -c %Y "$L" 2>/dev/null) $(cat "$L/owner" 2>/dev/null)"
  mv -T "$L" "$T" 2>/dev/null || return 1
  after="$(stat -c %Y "$T" 2>/dev/null) $(cat "$T/owner" 2>/dev/null)"
  if [ "$before" != "$after" ]; then mv -T "$T" "$L" 2>/dev/null; return 1; fi
  rm -rf "$T"
  echo "gpu lock: reclaimed stale $L ($2) $(date +%T)" >&2
  return 0
}

gpu_lock() {
  local L=${1:-$GPU_LOCK_REPO/web/_shots/.gpu.lock} P=${2:-30} SAY=$3 why wp
  case $L in /*|?:*) ;; *) L=$(pwd)/$L ;; esac
  [ -d "$(dirname "$L")" ] || { echo "gpu_lock: parent of $L missing (wrong cwd?)" >&2; return 1; }
  while ! mkdir "$L" 2>/dev/null; do
    [ -d "$L" ] || { sleep 1; continue; }
    if why=$(_gpu_stale "$L"); then _gpu_reclaim "$L" "$why" && continue; fi
    [ "$SAY" = say ] && echo "gpu lock busy $(date +%H:%M)"
    sleep "$P"
  done
  wp=$(_gpu_winpid)
  printf 'pid=%s\nmsyspid=%s\nimage=%s\nstart=%s\nhost=%s\ncmd=%s\n' "$wp" "$$" "$(_gpu_image "$wp")" "$(date '+%F %T')" "$(hostname)" "$0" > "$L/owner.tmp" && mv -f "$L/owner.tmp" "$L/owner"
  GPU_LOCK_DIR=$L
  GPU_LOCK_GOT=1
}

gpu_unlock() {
  local L=${1:-$GPU_LOCK_DIR}
  [ "$GPU_LOCK_GOT" = 1 ] || [ -n "$1" ] || return 0
  case $L in /*|?:*) ;; *) L=$(pwd)/$L ;; esac
  [ -d "$L" ] || { echo "gpu_unlock: $L already gone" >&2; GPU_LOCK_GOT=0; return 0; }
  if [ -f "$L/owner" ] && ! grep -qx "pid=$(_gpu_winpid)" "$L/owner"; then
    echo "gpu_unlock: $L belongs to another process, kept" >&2
    return 1
  fi
  rm -f "$L/owner" "$L/owner.tmp"
  if rmdir "$L" 2>/dev/null; then GPU_LOCK_GOT=0; return 0; fi
  echo "gpu_unlock: rmdir $L FAILED ($(ls -A "$L" 2>/dev/null | tr '\n' ' ')) - lock left behind" >&2
  return 1
}
