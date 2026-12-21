#!/bin/sh
# Build character glbs with Blender (-t 2; the script drops to BELOW_NORMAL). Usage: sh pipeline/characters/build.sh [--force] [chimlac hac co]
BL="$(python "$(dirname "$0")/../../setup/blender_path.py")" || exit 1
exec "$BL" -b -t 2 --python "$(dirname "$0")/build_characters.py" -- "$@"
