#!/bin/sh
# usage: sh tools/q.sh <port> <q> <cam> "<extra params>" [seconds]  -> one short perf line (no spike list); waits 3 s after ready
NODE="/d/Users/thaidv/AppData/Local/qwen-code/node/node.exe"
cd "$(dirname "$0")/.." || exit 1
printf '%s %s %s | ' "$2" "$3" "$4"
"$NODE" tools/shot.mjs "http://127.0.0.1:$1/?autostart=1&q=$2&cam=$3$4" "" --measure=${5:-5} --frames=30 2>&1 | grep -E "^perf|errors: \[.+\]" | sed -E 's/perf: //; s/,"spikes":.*//'
