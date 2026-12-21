#!/bin/sh
# Eevee check images (Blender -t 2). Usage: sh pipeline/characters/preview.sh chimlac [hac co bocau]
BL="$(python "$(dirname "$0")/../../setup/blender_path.py")" || exit 1
exec "$BL" -b -t 2 --python "$(dirname "$0")/preview_char.py" -- "$@"
