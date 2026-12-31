#!/bin/sh
# One command for the flybot auditor: sh web/tools/flybot.sh [--quick] [--q=high] [--tiles=0_0,...] ... (--help). Doc: _docs/flybot.sh.md
# Takes the shared GPU lock per batch and releases it in between, so other GPU jobs can slip in. Re-running resumes.
cd "$(dirname "$0")/../.." || exit 1
. web/tools/gpulock.sh
NODE=${NODE:-D:/Users/thaidv/AppData/Local/qwen-code/node/node.exe}
[ -x "$NODE" ] || NODE=node
export PYTHONIOENCODING=utf-8
export FLYBOT_SESSION="$(date +%s)-$$" # a tile that failed twice gets one more try per run of this script
for a in "$@"; do case $a in --report|--help) exec "$NODE" web/tools/flybot.mjs "$@";; esac; done
trap 'gpu_unlock' EXIT
trap 'exit 130' INT TERM
fails=0
while :; do
  gpu_lock web/_shots/.gpu.lock 20 say || exit 1
  "$NODE" web/tools/flybot.mjs "$@"; rc=$?
  gpu_unlock
  case $rc in
    0) break ;;
    3) fails=0; set -- "$@"; for a in "$@"; do shift; [ "$a" = --fresh ] || set -- "$@" "$a"; done; sleep 5 ;;
    *) fails=$((fails + 1)); [ $fails -ge 3 ] && exit $rc
       set -- "$@"; for a in "$@"; do shift; [ "$a" = --fresh ] || set -- "$@" "$a"; done; sleep 15 ;;
  esac
done
