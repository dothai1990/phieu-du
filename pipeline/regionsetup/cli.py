"""D29 CLI: place name -> ranked candidates -> region proposal (D18 config + tiles + coverage hints).

  python -m pipeline.regionsetup "ho guom"                      candidates + proposal for #1 (text)
  python -m pipeline.regionsetup "tay ho" --pick 2 --json       proposal for candidate 2 as JSON
  options: --country vn (bias) --limit 5 --offline (cache only) --no-coverage (skip Overpass) --out <file.json>
Exit code: 0 ok, 2 nothing found, 3 ambiguous and no --pick given (proposal for #1 is still printed).
"""
import argparse, json, os, sys

from . import net
from .geocode import resolve
from .propose import propose


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    ap = argparse.ArgumentParser(prog="python -m pipeline.regionsetup", description=__doc__.splitlines()[0])
    ap.add_argument("name", help="place name as typed (typos / no diacritics are fine)")
    ap.add_argument("--country", help="ISO-2 country code to prefer, e.g. vn, jp")
    ap.add_argument("--limit", type=int, default=5)
    ap.add_argument("--pick", type=int, help="1-based candidate to propose (default 1)")
    ap.add_argument("--offline", action="store_true", help="use the cache only (no network)")
    ap.add_argument("--no-coverage", action="store_true", help="skip the Overpass building count")
    ap.add_argument("--json", action="store_true", help="print the full proposal JSON")
    ap.add_argument("--out", help="also write the proposal JSON here (e.g. data/work/regionsetup/<id>.json)")
    a = ap.parse_args(argv)
    if a.offline:
        net.set_offline(True)
    r = resolve(a.name, country=a.country, limit=a.limit)
    cands = r["candidates"]
    if not cands:
        print("no place found for %r (routes tried: %s)" % (a.name, ", ".join(x["route"] for x in r["routes"])))
        return 2
    i = (a.pick or 1) - 1
    if not 0 <= i < len(cands):
        print("--pick must be 1..%d" % len(cands)); return 2
    p = propose(cands[i], query=a.name, with_coverage=not a.no_coverage, alternatives=[c["label"] for c in cands])
    p["ambiguous"], p["confidence"] = r["ambiguous"], r["confidence"]
    if a.out:
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
        json.dump(p, open(a.out, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    if a.json:
        print(json.dumps(p, ensure_ascii=False, indent=1))
    else:
        print("query %r  confidence %.2f%s" % (a.name, r["confidence"], "  AMBIGUOUS (%s)" % r["ambiguous_reason"] if r["ambiguous"] else ""))
        for k, c in enumerate(cands, 1):
            print("  %s%d. %s  [%s/%s, %s]  %.5f,%.5f  score %.2f via %s" % ("*" if k - 1 == i else " ", k, c["label"],
                  c["category"], c["type"], c["kind"], c["lat"], c["lon"], c["score"], c["route"]))
        reg, cov = p["region"], p["coverage"]
        print("proposal: id=%s name=%r origin=%s,%s box=%sx%s km tiles=%d style=%s" % (
            reg["id"], reg["name"], reg["origin"]["lat"], reg["origin"]["lon"], *p["tiles"]["size_km"], p["tiles"]["count"], reg["style"]))
        print("coverage:", json.dumps(cov["osm"], ensure_ascii=False))
        print("  sources:", ", ".join("%s=%s" % (k, v.split(" ")[0]) for k, v in cov["sources"].items()))
        print("  heights:", " > ".join(cov["height_order"]))
        for f in cov["flags"] + p["notes"]:
            print("  !", f)
    print("(cache hits %d, network requests %d)" % (net.stats["hit"], net.stats["net"]), file=sys.stderr)
    return 3 if r["ambiguous"] and a.pick is None else 0


if __name__ == "__main__":
    sys.exit(main())
