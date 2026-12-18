#!/bin/sh
# usage: sh tools/ab.sh <port> <q> <cam> "<extra params>"  -> one perf line
NODE="/d/Users/thaidv/AppData/Local/qwen-code/node/node.exe"
cd "$(dirname "$0")/.." || exit 1
printf '%s %s %s | ' "$2" "$3" "$4"
"$NODE" tools/shot.mjs "http://127.0.0.1:$1/?autostart=1&q=$2&cam=$3$4" "" --measure=5 --frames=30 2>&1 | grep -E "^perf" | sed 's/perf: //'
