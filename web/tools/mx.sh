#!/bin/sh
# usage: sh tools/mx.sh <port> <extra params> -> 8 views (4 cams x low/high), m3x.js stats (fps + draw calls/frame + tiles)
NODE="${NODE:-node}"
cd "$(dirname "$0")/.." || exit 1
for cam in overview street thaprua thehuc; do for q in low high; do
  printf '%s %s: ' "$cam" "$q"
  "$NODE" tools/shot.mjs "http://127.0.0.1:$1/?autostart=1&q=$q&cam=$cam$2" "" --eval=@tools/m3x.js 2>&1 | grep '^eval' | sed 's/eval: //'
done; done
