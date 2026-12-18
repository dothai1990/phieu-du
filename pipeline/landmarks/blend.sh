#!/bin/sh
# Run a Blender script headless with 4 threads (the script itself drops to BELOW_NORMAL priority). Usage: blend.sh <script.py> [args]
# Blender path comes from env BLENDER or setup/local_paths.json (python setup/install.py pipeline).
BL="$(python "$(dirname "$0")/../../setup/blender_path.py")" || exit 1
S="$1"; shift
exec "$BL" -b -t 4 --python "$S" -- "$@"
