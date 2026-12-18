#!/bin/sh
# usage: sh tools/matrix.sh <port> [runs] [extra params] -> fps table for 4 views x low/high (settle 4 s + 5 s). Close other Chrome windows first.
NODE="/d/Users/thaidv/AppData/Local/qwen-code/node/node.exe"
cd "$(dirname "$0")/.." || exit 1
for cam in overview street thaprua thehuc; do for q in low high; do for i in $(seq 1 ${2:-2}); do
  printf '%s %s run%s: ' "$cam" "$q" "$i"
  "$NODE" tools/shot.mjs "http://127.0.0.1:$1/?autostart=1&q=$q&cam=$cam$3" "" --eval=@tools/m3.js 2>&1 | grep '^eval' | sed 's/eval: //'
done; done; done
