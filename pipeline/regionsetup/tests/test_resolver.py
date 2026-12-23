"""D29 resolver tests: replay recorded cassettes (data/raw/geocode_cache/) offline, so CI is deterministic.

  python -m unittest pipeline.regionsetup.tests.test_resolver            offline replay (default)
  python -m pipeline.regionsetup.tests.test_resolver --record             online: fill missing cassettes, print the table
  python -m pipeline.regionsetup.tests.test_resolver                       offline: print the table only
A case is correct when the candidate lies within `km` of the expected point (names vary by language, points do not).
"""
import os, sys, unittest

# Windows console defaults to cp1252: printing Vietnamese names would crash the test without PYTHONUTF8
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except (AttributeError, ValueError):
    pass

from pipeline.regionsetup import net
from pipeline.regionsetup.geocode import fold, haversine_km, resolve, variants
from pipeline.regionsetup.propose import propose

# (query, expected lat, lon, radius km, note) — first 18 = round 2 set (experiments/realdata/s17_geocode.py)
CASES = [
    ("Hồ Hoàn Kiếm", 21.0288, 105.8525, 1.5, "diacritics"),
    ("ho guom", 21.0288, 105.8525, 1.5, "nickname"),
    ("ho hoan kiem", 21.0288, 105.8525, 1.5, "no diacritics"),
    ("hoan kiem lak", 21.0288, 105.8525, 1.5, "typo + English"),
    ("hoan kiem lake", 21.0288, 105.8525, 1.5, "English"),
    ("hang chau tay ho", 30.2440, 120.1450, 5.0, "garbled: West Lake Hangzhou"),
    ("ho tay hanoi", 21.0560, 105.8200, 4.0, "West Lake Ha Noi"),
    ("pho co hoi an", 15.8780, 108.3300, 3.0, "no diacritics"),
    ("hoi an ancient town", 15.8780, 108.3300, 3.0, "English"),
    ("kyoto fushimi inri", 34.9671, 135.7727, 3.0, "typo Inari"),
    ("kyoto fushimi inari", 34.9671, 135.7727, 3.0, "correct"),
    ("sagrada familia barcelon", 41.4036, 2.1744, 1.0, "typo"),
    ("eifel towr", 48.8584, 2.2945, 1.0, "typo"),
    ("van mieu quoc tu giam", 21.0293, 105.8355, 1.0, "no diacritics"),
    ("chua mot cot", 21.0359, 105.8336, 1.0, "no diacritics"),
    ("nha tho lon ha noi", 21.0287, 105.8489, 1.0, "no diacritics"),
    ("dinh tien hoang ha noi", 21.0310, 105.8530, 1.5, "street"),
    ("shibuya crosing tokyo", 35.6595, 139.7005, 1.0, "typo"),
    # ---- new set (2026-12-23)
    ("hoi an", 15.8801, 108.3380, 6.0, "city, no diacritics"),
    ("kinh thanh hue", 16.4698, 107.5786, 2.0, "Hue citadel, no diacritics"),
    ("sapa", 22.3364, 103.8438, 10.0, "joined syllables"),
    ("fushimi inary taisha", 34.9671, 135.7727, 1.5, "typo"),
    ("tay ho hang chau", 30.2440, 120.1450, 5.0, "Sino-Vietnamese order"),
    ("wat arun bangkok", 13.7437, 100.4888, 1.0, "temple"),
    ("notre dame paris", 48.8530, 2.3499, 1.0, "cathedral"),
    ("ho hoam kiem", 21.0288, 105.8525, 1.5, "Vietnamese typo"),
    ("chua tran quoc", 21.0479, 105.8368, 1.0, "no diacritics"),
    ("nha tho duc ba sai gon", 10.7798, 106.6990, 1.0, "no diacritics + nickname city"),
    ("dalat", 11.9404, 108.4583, 8.0, "joined syllables"),
    ("pho co ha noi", 21.0340, 105.8500, 2.0, "Old Quarter"),
]


def hit_rank(res, lat, lon, km):
    for i, c in enumerate(res["candidates"]):
        if haversine_km((c["lat"], c["lon"]), (lat, lon)) <= km:
            return i + 1
    return None


def evaluate():
    rows, top1, top5 = [], 0, 0
    for q, lat, lon, km, note in CASES:
        r = resolve(q)
        k = hit_rank(r, lat, lon, km)
        top1 += k == 1
        top5 += k is not None
        c = r["candidates"][0] if r["candidates"] else None
        rows.append("%-28s rank=%-4s conf=%.2f %s %s" % (q, k or "-", r["confidence"], "AMBIG" if r["ambiguous"] else "     ",
                                                       (c["label"][:60] + " via " + c["route"]) if c else "(none)"))
    return rows, top1, top5


class TestResolver(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        net.set_offline(True)

    def test_fold(self):
        self.assertEqual(fold("Hồ Hoàn Kiếm, Đống Đa!"), "ho hoan kiem dong da")
        self.assertEqual(fold("  Phố   cổ  "), "pho co")

    def test_variants(self):
        qs = [r for _, r, _ in variants("ho guom")]
        self.assertIn("alias", qs)
        tr = [q for q, r, _ in variants("hang chau tay ho") if r == "translit"]
        self.assertEqual(tr, ["hangzhou west lake"])
        self.assertIn("eiffel tower", [q for q, r, _ in variants("eifel towr") if r == "spellfix"])

    def test_rates(self):
        rows, top1, top5 = evaluate()
        n = len(CASES)
        print("\n" + "\n".join(rows) + "\nTOP1 %d/%d  TOP5 %d/%d" % (top1, n, top5, n))
        self.assertGreaterEqual(top5, n - 1, "correct place must be in the picker list")
        self.assertGreaterEqual(top1, n - 4)

    def test_ambiguous_tay_ho(self):
        r = resolve("tây hồ")
        ccs = {c["country_code"] for c in r["candidates"]}
        self.assertTrue(r["ambiguous"] or len(ccs) > 1, r["candidates"])

    def test_proposal_schema(self):
        r = resolve("ho guom")
        p = propose(r["candidates"][0], query="ho guom")
        self.assertEqual(p["region"]["origin"], {"lat": 21.0288, "lon": 105.8525})   # = ha-noi region origin
        self.assertEqual(p["tiles"]["size_km"], [1.5, 1.5])
        self.assertIn("google_open_buildings_25d", p["coverage"]["sources"])
        self.assertEqual(p["coverage"]["sources"]["google_open_buildings_25d"], "yes")
        self.assertGreater(p["coverage"]["osm"].get("buildings", 0), 1000)


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    net.set_offline("--record" not in sys.argv)
    rows, t1, t5 = evaluate()
    print("\n".join(rows))
    print("TOP1 %d/%d  TOP5 %d/%d   (cache hits %d, misses %d, network %d)" % (t1, len(CASES), t5, len(CASES),
          net.stats["hit"], net.stats["miss"], net.stats["net"]))
    if "--record" in sys.argv:
        resolve("tây hồ")
        for q in ("ho guom", "tay ho hang chau", "kyoto fushimi inari", "wat arun bangkok", "notre dame paris"):
            r = resolve(q)
            propose(r["candidates"][0], query=q)
