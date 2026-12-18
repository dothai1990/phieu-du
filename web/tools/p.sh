#!/bin/sh
# usage: sh tools/p.sh "<url>" [seconds]  -> avg/p95/max + spike times (at s: ms)
NODE="/d/Users/thaidv/AppData/Local/qwen-code/node/node.exe"
cd "$(dirname "$0")/.." || exit 1
"$NODE" tools/shot.mjs "$1" "" --measure=${2:-6} --frames=30 2>&1 | grep -E "^perf" | "$NODE" -e "
let s='';process.stdin.on('data',d=>s+=d).on('end',()=>{const d=JSON.parse(s.split('perf: ')[1]);const sp=d.spikes;delete d.spikes;console.log(JSON.stringify(d), sp.map(x=>x.at+'s:'+x.ms).join(' '));});"
