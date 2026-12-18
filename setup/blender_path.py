#!/usr/bin/env python3
"""Print the blender.exe path: env BLENDER, else setup/local_paths.json (written by install.py pipeline)."""
import json, os, sys

here = os.path.dirname(os.path.abspath(__file__))
p = os.environ.get("BLENDER")
if not p:
    try:
        with open(os.path.join(here, "local_paths.json"), encoding="utf-8") as f:
            p = json.load(f)["blender"]
    except (OSError, KeyError, ValueError):
        sys.exit("blender path unknown: run `python setup/install.py pipeline`")
print(p)
