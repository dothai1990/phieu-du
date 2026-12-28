"""D29 makeregion: what is left of the workarounds around shared pipeline code (the 6 "hooks from main" are done in main, see README "Hook cần từ main").

Only two small helpers remain:
  HOME       the region the v1 code was written for (ha-noi); makeregion never publishes over it without a flag
  has_lake   cheap check on the base snapshot (same rule as osmdata.load_lake) for the summary note; the build itself skips the water by osmdata.load_lake
"""
import json, os, sys

PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PIPE)
if PIPE not in sys.path:
    sys.path.insert(0, PIPE)
import tiles as TL  # noqa: E402

HOME = TL.REGION_ID


def has_lake(rc):
    """Same rule as osmdata.load_lake: a natural=water relation tagged water=lake in the base snapshot."""
    p = os.path.join(rc.base_osm_dir(), "water.json")
    if not os.path.exists(p):
        return False
    for e in json.load(open(p, encoding="utf-8")).get("elements", []):
        if e.get("type") == "relation" and (e.get("tags") or {}).get("water") == "lake":
            return True
    return False
