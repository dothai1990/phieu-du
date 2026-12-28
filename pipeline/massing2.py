"""D31 'phá khối hộp' round 2: street-level depth of far-city building shells, in the CITY mesh (reads from 2 m to ~300 m).

- city_balconies: cast balcony slabs (thickness, drip lip, soffit) + rail frame (iron / solid plaster / low wall + iron) on tube lots with the
  balcony variant (fvar > 0.7), same floors/runs as pipeline/neardetail.py slab_balcony. Writes lot["_cbal"] so the near pass draws only the
  balusters (hand-off; without the near change both draw a slab = z-fight, so neardetail must read _cbal).
- recessed ground floor: shop front set back 0.3-1.5 m with piers/columns on the facade line (tube / old / tập thể), arcade with segmental
  arches on French lots, colonnade podium on modern blocks. Writes lot["_rec"] (near units on the ground floor shift back by r).
- cantilevered upper floors (tầng lấn): deeper/more often (weights in bldg.gen_lot), down-stand edge beam + slab lines on the box (cant_trim).
- modern facades: vertical fins / pilaster grid / horizontal sunshades + spandrel bands on low blocks (modern_depth).

Own rng streams (seed*1000 + 3201/3301/3401) so older streams keep their draws. MASS2=0 (env) turns all of it off (the 'before' build).
No new material/attribute: everything is bfacade with kind K_TRIM (plain), except the recessed shop wall which keeps the edge ex (POI contract)."""
import math, os, random
import wlayout as WL
import modernfacade as MF   # [glass]

ON = os.environ.get("MASS2", "1") != "0"
K_FRONT, K_SIDE, K_TRIM, K_PARAPET = 0, 1, 2, 3
T_TUBE, T_OLD, T_FR, T_MOD, T_TT = 0, 1, 2, 3, 4
GH = {0: 3.9, 1: 3.2, 2: 4.5, 3: 4.4, 4: 3.4}        # = bldg.GHT / neardetail.GH (shader ground-floor heights)
FEAT_W = [46, 14, 26, 14]                            # tube lots fvar < 0.45: cant / step / encl / none (old: 30/18/34/18)
CANT_DEP = (0.6, 1.2)                                # tầng lấn depth (old 0.5-1.0); neardetail reads mod["dep"]
IRON = [(48, 46, 46), (44, 45, 48), (96, 70, 56), (66, 86, 72), (132, 132, 128), (86, 60, 52)]
FIN_COLS = [(206, 208, 210), (72, 68, 64), (226, 226, 220), (150, 154, 156)]


def _sh(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c[:3]) + (255,)


def _frame(a, t, nrm):
    return lambda u, w, z: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w, z)


def _box(S, P, t, nrm, u0, u1, w0, w1, z0, z1, col, ex, faces="flrtb"):
    """Axis box in the edge frame (u along, w out, z up); 2 triangles per listed face: f front(w1) k back(w0) l(u0) r(u1) t top b bottom."""
    if "f" in faces:
        S.quad("bfacade", P(u0, w1, z0), P(u1, w1, z0), P(u1, w1, z1), P(u0, w1, z1), (nrm[0], nrm[1], 0), [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], col, ex=ex)
    if "k" in faces:
        S.quad("bfacade", P(u0, w0, z0), P(u1, w0, z0), P(u1, w0, z1), P(u0, w0, z1), (-nrm[0], -nrm[1], 0), [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], col, ex=ex)
    for ch, u, sg in (("l", u0, -1), ("r", u1, 1)):
        if ch in faces:
            S.quad("bfacade", P(u, w0, z0), P(u, w1, z0), P(u, w1, z1), P(u, w0, z1), (t[0] * sg, t[1] * sg, 0), [(w0, z0), (w1, z0), (w1, z1), (w0, z1)], col, ex=ex)
    for ch, z, hz in (("t", z1, 1), ("b", z0, -1)):
        if ch in faces:
            S.quad("bfacade", P(u0, w0, z), P(u1, w0, z), P(u1, w1, z), P(u0, w1, z), (0, 0, hz), [(u0, w0), (u1, w0), (u1, w1), (u0, w1)], col, ex=ex)


def _ex(lot, k, L):
    return (lot["seed"], lot["typ"] + 8 * k, lot["floorH"], min(L, 63.0))


def _runs(e):
    """= neardetail.runs_of (merged exposed runs of an edge)."""
    L = e["L"]; out = []
    for f0, f1, v0 in e["segs"]:
        if out and abs(out[-1][2] - v0) < 0.01 and abs(out[-1][1] - f0 * L) < 0.05:
            out[-1] = (out[-1][0], f1 * L, v0)
        else:
            out.append((f0 * L, f1 * L, v0))
    return out


# ------------------------------------------------------------------ balconies (tube, fvar > 0.7)
CB_BIT = 32       # added to _BA.y (style + 8*kind < 32) of front walls that carry real balconies: the shader skips the painted slab/rail there


def plan_balconies(lot, BG):
    """Decide (before the walls are drawn) whether this lot gets city balconies -> lot['_cbal'] (dict or None)."""
    lot["_cbal"] = None
    if not ON or lot["typ"] != T_TUBE or lot.get("whole") or BG.fvar_of(lot["seed"]) <= 0.7:
        return None
    rr = random.Random(int(lot["seed"] * 1000) + 3301)
    d = rr.uniform(0.6, 1.0)
    kind = rr.choices(("iron", "solid", "mixed"), (50, 30, 20))[0]
    rail = rr.uniform(0.95, 1.05)
    up = {"iron": 0.0, "solid": rail, "mixed": rr.uniform(0.35, 0.55)}[kind]
    ironc = IRON[rr.randrange(len(IRON))]
    lot["_cbal"] = {"d": d, "kind": kind, "bars": kind != "solid", "z0": 0.1 + up, "top": 0.1 + rail, "iron": ironc, "up": up, "rail": rail}
    return lot["_cbal"]


def cb_bit(lot, kind, L):
    """_BA.y extra for a wall edge: CB_BIT on front edges that get balconies (same edge test as city_balconies)."""
    return CB_BIT if lot.get("_cbal") and kind == K_FRONT and 2.2 <= L <= 63 else 0


def city_balconies(S, lot, BG):
    cb = lot.get("_cbal")
    if not cb:
        return
    H = lot["H"]
    d, kind, rail, up, ironc = cb["d"], cb["kind"], cb["rail"], cb["up"], cb["iron"]
    fh = max(lot["floorH"], 2.5); gh = GH[T_TUBE]
    floors = []; fi = 0
    while gh + fi * fh + 0.8 * fh <= H + 0.05 and fi < 8:            # = neardetail.floors_of
        floors.append(gh + fi * fh); fi += 1
    col = lot["col"]; sc = _sh(col, 0.84); sd = _sh(col, 0.58); pc = _sh(col, 0.95); ic = ironc + (255,)
    for e in lot["edges"]:
        if e["kind"] != K_FRONT or not (2.2 <= e["L"] <= 63) or not e["segs"]:
            continue
        L = e["L"]; t, nrm = e["t"], e["nrm"]; P = _frame(e["a"], t, nrm); ex = _ex(lot, K_TRIM, L)
        for base in floors:
            for ua, ub, v0 in _runs(e):
                u0, u1 = max(ua, 0.15), min(ub, L - 0.15)
                if not (u1 - u0 > 1.0 and v0 <= base - 0.1):
                    continue
                zt, zb, zl = base + 0.1, base - 0.06, base - 0.13
                _box(S, P, t, nrm, u0, u1, 0.0, d, zb, zt, sc, ex, "flrt")             # slab
                _box(S, P, t, nrm, u0, u1, 0.0, d - 0.05, zb, zb, sd, ex, "b")          # soffit (shade)
                _box(S, P, t, nrm, u0, u1, d - 0.05, d, zl, zb, sc, ex, "fk")           # drip lip
                top = base + 0.1 + rail
                if up > 0:
                    _box(S, P, t, nrm, u0, u1, d - 0.1, d, zt, zt + up, pc, ex, "ft")    # plaster upstand
                    _box(S, P, t, nrm, u0, u1, 0.0, d, zt, zt + up, pc, ex, "lr")
                if kind == "solid":
                    continue
                _box(S, P, t, nrm, u0, u1, d - 0.06, d - 0.01, top - 0.05, top, ic, ex, "ft")     # top rail
                np_ = max(1, int((u1 - u0) / 1.8))
                for k in range(np_ + 1):
                    u = u0 + 0.04 + (u1 - u0 - 0.08) * k / np_
                    _box(S, P, t, nrm, u - 0.025, u + 0.025, d - 0.05, d - 0.02, zt + up, top - 0.05, ic, ex, "f")
                for uu in (u0, u1 - 0.04):                                                 # side return rails
                    _box(S, P, t, nrm, uu, uu + 0.04, 0.0, d - 0.06, top - 0.05, top, ic, ex, "t")


# ------------------------------------------------------------------ recessed ground floor / arcade / colonnade
REC = {T_TUBE: (0.45, 0.3, 1.2, 0.2, 0.3, 0.25), T_OLD: (0.35, 0.3, 0.8, 0.22, 0.3, 0.2), T_TT: (0.25, 0.6, 1.5, 0.3, 0.4, 0.3),
       T_FR: (0.40, 1.8, 2.8, 0.45, 0.6, 0.4), T_MOD: (0.50, 1.0, 2.5, 0.4, 0.6, 0.45)}   # p, r lo/hi, pier lo/hi, beam


def pick_recess(lot, info, grid):
    """Choose the (longest, fully exposed) front edge whose ground floor is set back -> lot['_rec'] or None."""
    lot["_rec"] = None
    typ = lot["typ"]
    if not ON or lot.get("whole") or typ not in REC:
        return None
    rr = random.Random(int(lot["seed"] * 1000) + 3201)
    p, rlo, rhi, plo, phi, beam = REC[typ]
    if rr.random() > p:
        return None
    best = None
    for i, e in enumerate(info):
        if e is None or e["kind"] != K_FRONT or e["L"] < (2.6 if typ in (T_TUBE, T_OLD) else 6.0) or e["L"] > 63:
            continue
        a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
        if any(grid.at((a[0] + t[0] * L * f + nrm[0] * 0.15, a[1] + t[1] * L * f + nrm[1] * 0.15), lot) is not None for f in (0.1, 0.3, 0.5, 0.7, 0.9)):
            continue
        if best is None or L > info[best]["L"]:
            best = i
    if best is None:
        return None
    L = info[best]["L"]
    r, pw = rr.uniform(rlo, rhi), rr.uniform(plo, phi)
    gh = GH[typ]
    u0, u1 = pw + 0.08, L - pw - 0.08
    if u1 - u0 < 1.2 or lot["H"] < gh + 1.0:
        return None
    bw0 = WL.bay_width(typ, min(L, 63.0)); nb = max(1, int(math.floor(L / bw0 + 0.5))); bw = L / nb
    step = max(1, int(round((5.5 if typ == T_MOD else 2.4) / bw)))
    cols = [k * bw for k in range(step, nb, step) if u0 + 0.5 < k * bw < u1 - 0.5]
    lot["_rec"] = {"i": best, "r": r, "pw": pw, "hr": gh - beam, "u0": u0, "u1": u1, "cols": cols, "arch": typ == T_FR}
    return lot["_rec"]


def recess_wall(S, BG, a, t, nrm, ua, ub, L, col, ex, rec):
    """Ground part (0..hr) of one wall piece ua..ub: piers on the facade line at the ends, shop wall set back r between them."""
    p = lambda u, w: (a[0] + t[0] * u + nrm[0] * w, a[1] + t[1] * u + nrm[1] * w)
    ext = (ex[0], ex[1] % 8 + 8 * K_TRIM, ex[2] % 8, ex[3])
    hr, r = rec["hr"], rec["r"]
    for s0, s1, w, e_, rows in ((ua, min(ub, rec["u0"]), 0.0, ext, False), (max(ua, rec["u0"]), min(ub, rec["u1"]), -r, ex, True),
                                (max(ua, rec["u1"]), ub, 0.0, ext, False)):
        if s1 - s0 < 0.01:
            continue
        if rows:
            BG.wall_rows(S, p(s0, w), p(s1, w), 0.0, hr, s0, L, col, e_)
        else:
            BG.wall_quad(S, p(s0, w), p(s1, w), 0.0, hr, s0, L, _sh(col, 0.96), e_)


def recess_extras(S, lot, e, rec, col):
    """Recess ceiling, paving, cheek returns, columns (arcade: segmental arches between the supports)."""
    a, t, nrm, L = e["a"], e["t"], e["nrm"], e["L"]
    P = _frame(a, t, nrm); ex = _ex(lot, K_TRIM, L)
    u0, u1, r, hr, pw = rec["u0"], rec["u1"], rec["r"], rec["hr"], rec["pw"]
    sof, pav, chk = _sh(col, 0.62), (132, 128, 120, 255), _sh(col, 0.86)
    rise = 0.0
    if rec["arch"]:
        rise = min(0.7, (u1 - u0) / max(1, len(rec["cols"]) + 1) * 0.22)
    zc = hr - rise
    _box(S, P, t, nrm, u0, u1, -r, 0.0, hr, hr, sof, ex, "b")                       # ceiling
    _box(S, P, t, nrm, u0, u1, -r, 0.0, 0.16, 0.16, pav, ex, "t")                   # paving (level with the raised pavement apron)
    S.quad("bfacade", P(u0, -r, 0), P(u0, 0, 0), P(u0, 0, hr), P(u0, -r, hr), (t[0], t[1], 0), [(0, 0), (r, 0), (r, hr), (0, hr)], chk, ex=ex)
    S.quad("bfacade", P(u1, -r, 0), P(u1, 0, 0), P(u1, 0, hr), P(u1, -r, hr), (-t[0], -t[1], 0), [(0, 0), (r, 0), (r, hr), (0, hr)], chk, ex=ex)
    cc = _sh(col, 1.02)
    for u in rec["cols"]:
        _box(S, P, t, nrm, u - pw / 2, u + pw / 2, -pw, 0.0, 0.0, hr, cc, ex, "flrk")
    if not rec["arch"]:
        return
    sup = [u0] + [u for u in rec["cols"]] + [u1]
    for j in range(len(sup) - 1):
        ul = sup[j] + (0 if j == 0 else pw / 2); ur = sup[j + 1] - (0 if j == len(sup) - 2 else pw / 2)
        if ur - ul < 0.8:
            continue
        n = 6
        zs = [zc + rise * math.sin(math.pi * k / n) for k in range(n + 1)]
        us = [ul + (ur - ul) * k / n for k in range(n + 1)]
        for k in range(n):
            S.quad("bfacade", P(us[k], 0.0, zs[k]), P(us[k + 1], 0.0, zs[k + 1]), P(us[k + 1], 0.0, hr), P(us[k], 0.0, hr), (nrm[0], nrm[1], 0),
                   [(us[k], zs[k]), (us[k + 1], zs[k + 1]), (us[k + 1], hr), (us[k], hr)], cc, ex=ex)
            S.quad("bfacade", P(us[k], 0.0, zs[k]), P(us[k + 1], 0.0, zs[k + 1]), P(us[k + 1], -pw, zs[k + 1]), P(us[k], -pw, zs[k]), (0, 0, -1),
                   [(us[k], 0), (us[k + 1], 0), (us[k + 1], pw), (us[k], pw)], sof, ex=ex)


# ------------------------------------------------------------------ tầng lấn trim
def cant_trim(S, lot, a, t, nrm, u0, u1, vb, vt, dep, col):
    """Down-stand edge beam under the front of a cantilevered box + thin slab lines at the floor levels on its face."""
    if not ON:
        return
    P = _frame(a, t, nrm); ex = _ex(lot, K_TRIM, u1 - u0)
    bc = _sh(col, 0.9)
    _box(S, P, t, nrm, u0, u1, dep - 0.12, dep, vb - 0.15, vb, bc, ex, "fkb")
    fh = max(lot["floorH"], 2.5); z = vb + fh
    while z < vt - 0.6:
        _box(S, P, t, nrm, u0, u1, dep, dep + 0.05, z - 0.02, z + 0.12, bc, ex, "ftb")
        z += fh


# ------------------------------------------------------------------ modern facade depth
def modern_depth(S, lot, edges, zlo, zhi):
    """Vertical fins / pilaster grid / horizontal sunshades on the fronts of a modern block (from the first floor up), spandrel bands on
    low blocks (bldg.tower_bands only does >= 5 floors)."""
    if not ON or lot["typ"] != T_MOD or lot.get("whole") or lot["floors"] < 3:
        if ON and lot["typ"] == T_MOD and not lot.get("whole"):
            MF.facade(S, lot, edges, zlo, zhi)            # [glass] low modern blocks: shopfront frames, sills, canopy
        return
    seed, fh = lot["seed"], lot["floorH"]
    rr = random.Random(int(seed * 1000) + 3401)
    var = rr.choices(("fins", "grid", "louvre", "none"), (34, 26, 22, 18))[0]
    gh = GH[T_MOD]
    fc = FIN_COLS[rr.randrange(len(FIN_COLS))] + (255,)
    if rr.random() < 0.3:
        fc = _sh(lot["col"], 1.1)
    every = rr.choice((1, 2, 2)) if var == "fins" else rr.choice((2, 3))
    MF.facade(S, lot, edges, zlo, zhi, skip_every=every if var in ("fins", "grid") else 0)   # [glass] mullions/transoms/canopy/roof screen (own rng)
    fw, fd = (rr.uniform(0.07, 0.14), rr.uniform(0.25, 0.5)) if var == "fins" else (rr.uniform(0.3, 0.45), rr.uniform(0.3, 0.5))
    ld = rr.uniform(0.5, 0.85)
    bh, bd = rr.uniform(0.45, 0.75), rr.uniform(0.05, 0.1)
    z0, z1 = max(zlo, gh), zhi - 0.15
    if z1 - z0 < 2.0:
        return
    for e in edges:
        if e["kind"] != K_FRONT or e["L"] < 4.0 or not e["segs"]:
            continue
        L = e["L"]; t, nrm = e["t"], e["nrm"]; P = _frame(e["a"], t, nrm); ex = _ex(lot, K_TRIM, L)
        if lot["floors"] < 5:                                          # spandrel bands (tall blocks have tower_bands)
            z = gh
            while z < z1 - 0.5:
                for f0, f1, v0 in e["segs"]:
                    if v0 <= z - bh:
                        _box(S, P, t, nrm, f0 * L, f1 * L, 0.0, bd, z - bh, z + 0.06, _sh(lot["col"], 0.8), ex, "ft")
                z += fh
        if var == "none":
            continue
        if var in ("fins", "grid"):
            bw0 = WL.bay_width(3, min(L, 63.0)); nb = max(1, int(math.floor(L / bw0 + 0.5))); bw = L / nb
            for k in range(every, nb, every):
                u = k * bw
                sg = next((s for s in e["segs"] if s[0] * L <= u - fw <= u + fw <= s[1] * L), None)
                if sg is None or sg[2] > z1 - 2.0:
                    continue
                _box(S, P, t, nrm, u - fw / 2, u + fw / 2, 0.0, fd, max(z0, sg[2]), z1, fc, ex, "flr")
        else:
            z = gh + fh * 0.82
            while z < z1:
                for f0, f1, v0 in e["segs"]:
                    if v0 <= z - 0.3 and (f1 - f0) * L > 1.0:
                        _box(S, P, t, nrm, f0 * L + 0.05, f1 * L - 0.05, 0.0, ld, z - 0.06, z, fc, ex, "ftb")
                z += fh
