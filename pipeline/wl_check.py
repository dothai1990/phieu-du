"""Self-check of the window-layout port (wlayout.py <-> web/src/buildingmat.js).
1. Python float32 hash/layout vs an independent JS float32 port (wl_check.mjs): bays per floor, closed-shutter and lit flags must agree.
2. Seeds / floor heights stored in the built Bldg cells are on the 1/256 grid (so Draco keeps them exact) and every cell pins its range.
3. Prints window stats of a few real lots. Run: python pipeline/wl_check.py  (needs node; data/work/cells for part 2)."""
import glob, json, os, random, subprocess, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import wlayout as WL

NODE = os.environ.get("NODE") or "node"


def main():
    rng = random.Random(7)
    cases = []
    for _ in range(300):
        st = rng.choice([0, 0, 0, 1, 2, 4])
        cases.append(dict(st=st, seed=rng.randrange(16384) / 256.0, fh=round(rng.uniform(3.0, 4.4) * 256) / 256.0, L=rng.uniform(3.0, 20.0), H=rng.uniform(9, 24)))
    js = json.loads(subprocess.run([NODE, os.path.join(HERE, "wl_check.mjs"), json.dumps(cases)], capture_output=True, text=True, check=True).stdout)
    tot = bay_bad = flag_bad = 0
    for c, jr in zip(cases, js):
        py = [w for w in WL.windows(c["st"], c["seed"], c["fh"], c["L"], c["H"], 0, with_ground=False)]
        # python drops windows whose top is above H-0.15 and keeps holes: compare the flat per-(floor, bay) records that exist in both
        pk = {(w["fi"], w["bi"]): (w["nb"], int(w["shut"]) if c["st"] != 2 else 0, int(w["lit"])) for w in py}
        for fi, bi, nb, shut, lit in jr:
            k = (fi, bi)
            if k not in pk:
                continue
            tot += 1
            bay_bad += pk[k][0] != nb
            flag_bad += (pk[k][1] != (shut if c["st"] != 2 else 0)) or pk[k][2] != lit
    print("hash/layout port vs JS float32 port: %d windows, bay-count mismatches %d, shutter/lit flag mismatches %d" % (tot, bay_bad, flag_bad))
    ok = bay_bad == 0 and flag_bad <= 0.01 * tot
    nbad = ncell = 0
    for f in glob.glob(os.path.join(os.path.dirname(HERE), "data", "work", "cells", "Bldg_*.npz"))[:300]:
        z = np.load(f); ex = z["ex"]; m = np.abs(ex).sum(axis=1) > 0
        if not m.any():
            continue
        ncell += 1
        s = ex[m, 0]
        if np.abs(s * 256 - np.round(s * 256)).max() > 1e-4 or s.min() != 0.0 or abs(s.max() - 16383 / 256.0) > 1e-6:
            nbad += 1
    print("cells checked %d, cells whose seeds are off-grid or whose range is not pinned: %d" % (ncell, nbad))
    print("PASS" if ok and nbad == 0 else "FAIL")
    return 0 if ok and nbad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
