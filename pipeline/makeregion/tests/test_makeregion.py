"""Offline tests for pipeline/makeregion (geocode cache only, temp dirs for markers/publish).

  python -m pipeline.makeregion.tests.test_makeregion
"""
import hashlib, json, os, shutil, struct, sys, tempfile, types, unittest

from ...regionsetup import net
from ...regionsetup.geocode import resolve
from .. import core, hooks, publish as PUB, regioncfg as RC, steps as S

import region as R  # noqa: E402

net.set_offline(True)


class Resolve(unittest.TestCase):
    def test_ho_guom_is_ha_noi(self):
        for q in ("Hồ Gươm", "ho guom", "hoan kiem lak"):
            c = resolve(q)["candidates"]
            self.assertTrue(c, "no cached candidate for %r (run the CLI once online)" % q)
            m = RC.match_existing(c[0]["lat"], c[0]["lon"])
            self.assertIsNotNone(m, q)
            self.assertEqual(m[0].id, "ha-noi", q)
            self.assertLess(m[1], 100, q)

    def test_far_point_is_new(self):
        hn = [R.load("ha-noi")]
        self.assertIsNone(RC.match_existing(15.8770, 108.3260, regions=hn))          # Hoi An
        self.assertIsNone(RC.match_existing(21.0288, 105.8360, regions=hn))          # Van Mieu: 1.7 km west, outside the ha-noi bbox
        self.assertEqual(RC.nearest_frame(21.0288, 105.8360, regions=hn)[0], "ha-noi")   # ... but inside its 30 km frame
        self.assertIsNone(RC.nearest_frame(15.8770, 108.3260, regions=hn))

    def test_inside_bbox_matches(self):
        m = RC.match_existing(21.0345, 105.8460, regions=[R.load("ha-noi")])   # NW corner of the ha-noi core bbox, > 500 m from the origin
        self.assertEqual(m[0].id, "ha-noi")
        self.assertEqual(m[2], "inside area bbox")


class Config(unittest.TestCase):
    cand = {"name": "Test Place", "label": "Test Place — Hà Nội, Việt Nam", "context": "Hà Nội, Việt Nam", "lat": 21.0288, "lon": 105.836,
            "kind": "landmark", "category": "historic", "type": "monument", "country_code": "vn", "bbox": None, "score": 0.8, "route": "t"}

    def test_size_04_is_2x2(self):
        cfg, prop, notes = RC.make_config(self.cand, query="test", size_km=0.4, rid="mr-test", with_coverage=False, today="2026-12-23", regions=[])
        rc = R.RegionConfig(cfg, "<t>")
        self.assertEqual(sorted(rc.area_tiles()), [(-1, -1), (-1, 0), (0, -1), (0, 0)])
        self.assertEqual(cfg["style"], "hanoi")
        self.assertEqual(list(cfg["osm"]["snapshots"]), ["base"])
        self.assertEqual(cfg["heightsSidecar"], "data/raw/heights/mr-test.json")
        self.assertEqual(cfg["detailZones"][0]["kit"], "facade-edges")
        for t in rc.area_tiles():                                     # snapshot covers every area tile
            self.assertEqual(rc.base_snapshot(t), "base")

    def test_frame_join_and_shared(self):
        hn = R.load("ha-noi")
        cfg, _, _ = RC.make_config(self.cand, query="t", size_km=0.4, rid="mr-test", with_coverage=False, today="2026-12-23", regions=[hn])
        self.assertEqual((cfg["frame"], cfg["origin"]), ("ha-noi", hn.raw["origin"]))
        rc = R.RegionConfig(cfg, "<t>")
        self.assertEqual(sorted(rc.area_tiles()), [(-10, -1), (-10, 0), (-9, -1), (-9, 0)])
        self.assertNotIn("sharedTiles", cfg)
        near = dict(self.cand, lat=21.0288, lon=105.8525)                       # on the ha-noi origin: every tile shared
        cfg2, _, notes = RC.make_config(near, query="t", size_km=0.6, rid="mr-test2", with_coverage=False, today="2026-12-23", regions=[hn])
        self.assertEqual(cfg2["areas"], [])
        self.assertEqual(len(cfg2["sharedTiles"]["ha-noi"]), 9)
        edge = dict(self.cand, lat=21.0288, lon=105.8455 - 0.0003)              # west edge of ha-noi: some tiles shared, rest own
        cfg3, _, _ = RC.make_config(edge, query="t", size_km=0.8, rid="mr-test3", with_coverage=False, today="2026-12-23", regions=[hn])
        own = set(R.RegionConfig(cfg3, "<t3>").area_tiles())
        self.assertTrue(own and cfg3["sharedTiles"]["ha-noi"])
        self.assertFalse(own & set(hn.area_tiles()))

    def test_style_fallback(self):
        s, note = RC.pick_style("jp")
        self.assertEqual(s, RC.FALLBACK_STYLE)
        self.assertTrue(note)
        self.assertEqual(RC.pick_style("vn"), ("hanoi", None))


class Markers(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._work = core.WORK
        core.WORK = self.tmp

    def tearDown(self):
        core.WORK = self._work
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_marker_roundtrip(self):
        self.assertFalse(core.marker_ok("x", "osm", "abc"))
        core.write_marker("x", "osm", "abc", 1.5, {"n": 1})
        self.assertTrue(core.marker_ok("x", "osm", "abc"))
        self.assertFalse(core.marker_ok("x", "osm", "abd"))
        self.assertFalse(os.path.exists(core.marker_path("x", "osm") + ".tmp"))

    def test_fp_files_changes(self):
        p = os.path.join(self.tmp, "a.txt")
        open(p, "w").write("1")
        a = core.fp_files([p])
        open(p, "w").write("22")
        self.assertNotEqual(a, core.fp_files([p]))
        self.assertNotEqual(core.fp_files([p + ".missing"]), a)

    def test_progress_and_cancel(self):
        pp = os.path.join(self.tmp, "p.json")
        P = core.Progress(S.STEPS, path=pp, rid="x")
        P.set(step="osm", state="running", msg_vi="Tải bản đồ 1/6", sub=0.5)
        d = json.load(open(pp, encoding="utf-8"))
        self.assertEqual((d["state"], d["step"], d["stepIndex"], d["msg_vi"]), ("running", "osm", 3, "Tải bản đồ 1/6"))
        self.assertEqual(set(d), {"state", "step", "stepIndex", "steps", "pct", "msg_vi", "etaS", "startedAt", "regionId", "error_vi", "logTail",
                                  "waiting", "tiles", "summary"})
        P.set_tiles(["0_0", "1_0"], "build")
        P.set_tiles(["0_0"], "done")
        self.assertEqual(json.load(open(pp, encoding="utf-8"))["tiles"], [{"k": "0_0", "s": "done"}, {"k": "1_0", "s": "build"}])
        self.assertFalse(P.cancelled())
        open(pp + ".cancel", "w").close()
        self.assertRaises(core.Cancelled, P.check_cancel)
        P.finish("cancelled")
        self.assertEqual(json.load(open(pp, encoding="utf-8"))["state"], "cancelled")


class Plan(unittest.TestCase):
    def test_cascade(self):
        rc = R.load("ha-noi")
        ctx = S.Ctx(rc, core.Progress(S.STEPS, quiet=True), True)
        fake = {"config": "done", "osm": "done", "heights": "stale", "poi": "done", "build": "done", "checks": "done", "publish": "done",
                "manifest": "done"}
        orig = S.status
        S.status = lambda c, s: ("always", "") if s in S.ALWAYS else (fake[s], "")
        try:
            pl = {p["id"]: p for p in S.plan(ctx)}
        finally:
            S.status = orig
        self.assertEqual(pl["osm"]["status"], "done")
        self.assertEqual(pl["heights"]["status"], "stale")
        for s in ("poi", "build", "checks", "publish", "manifest"):
            self.assertEqual((pl[s]["status"], pl[s]["why"]), ("stale", "after heights"))

    def test_ha_noi_osm_done_and_no_writes(self):
        rc = R.load("ha-noi")
        ctx = S.Ctx(rc, core.Progress(S.STEPS, quiet=True), True, opts={"dry": True})
        before = os.path.exists(core.state_dir("ha-noi"))
        pl = {p["id"]: p["status"] for p in S.plan(ctx)}
        self.assertEqual(pl["config"], "done")
        self.assertEqual(pl["osm"], "done")
        self.assertEqual(os.path.exists(core.state_dir("ha-noi")), before)


class Publish(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(dir=os.path.join(core.ROOT, "data", "work"))      # same drive as a real publish
        self.live, self.work = os.path.join(self.tmp, "live"), os.path.join(self.tmp, "work")
        self._p = (PUB.LIVE, PUB.WORK)
        PUB.LIVE, PUB.WORK = self.live, self.work
        self.stage = os.path.join(self.tmp, "stage")

    def tearDown(self):
        PUB.LIVE, PUB.WORK = self._p
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _stage(self, body):
        rdir = os.path.join(self.stage, "regions", "mr-test")
        os.makedirs(os.path.join(rdir, "tiles", "0_0"), exist_ok=True)
        open(os.path.join(rdir, "tiles", "0_0", "city.glb"), "wb").write(body)
        open(os.path.join(rdir, "tiles", "0_0", "tile.json"), "w").write("{}")
        reg = {"tiles": [{"t": [0, 0], "files": {"city": {"file": "tiles/0_0/city.glb", "bytes": len(body), "sha256": hashlib.sha256(body).hexdigest()}}}],
               "features": {}}
        core.write_json_atomic(os.path.join(rdir, "region.json"), reg)
        return core.fp_bytes(os.path.join(rdir, "region.json"))

    def test_publish_swap_and_guard(self):
        fp = self._stage(b"one")
        self.assertRaises(core.StepError, PUB.publish, "mr-test", self.stage, "wrong-fp", log=lambda *a: None)
        self.assertFalse(os.path.exists(os.path.join(self.live, "mr-test")))
        PUB.publish("mr-test", self.stage, fp, log=lambda *a: None)
        self.assertEqual(open(os.path.join(self.live, "mr-test", "tiles", "0_0", "city.glb"), "rb").read(), b"one")
        fp2 = self._stage(b"two")
        PUB.publish("mr-test", self.stage, fp2, log=lambda *a: None)
        self.assertEqual(open(os.path.join(self.live, "mr-test", "tiles", "0_0", "city.glb"), "rb").read(), b"two")
        self.assertEqual(open(os.path.join(self.work, "mr-test", "publish", "prev", "tiles", "0_0", "city.glb"), "rb").read(), b"one")
        self.assertRaises(core.StepError, PUB.publish, "ha-noi", self.stage, fp2, log=lambda *a: None)

    def test_bad_stage_never_touches_live(self):
        fp = self._stage(b"one")
        PUB.publish("mr-test", self.stage, fp, log=lambda *a: None)
        rdir = os.path.join(self.stage, "regions", "mr-test")
        open(os.path.join(rdir, "tiles", "0_0", "city.glb"), "wb").write(b"corrupt")       # sha no longer matches region.json
        self.assertRaises(core.StepError, PUB.publish, "mr-test", self.stage, fp, log=lambda *a: None)
        self.assertEqual(open(os.path.join(self.live, "mr-test", "tiles", "0_0", "city.glb"), "rb").read(), b"one")


class Hooks(unittest.TestCase):
    def test_has_lake(self):
        d = tempfile.mkdtemp()
        rc = types.SimpleNamespace(base_osm_dir=lambda: d)
        self.assertFalse(hooks.has_lake(rc))
        json.dump({"elements": [{"type": "relation", "tags": {"water": "lake"}}]}, open(os.path.join(d, "water.json"), "w"))
        self.assertTrue(hooks.has_lake(rc))

    def test_gen_files_parsed(self):
        g = S.gen_files()
        self.assertTrue(any(p.endswith("bldg.py") for p in g))


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    unittest.main(verbosity=1)
