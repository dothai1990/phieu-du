"""Shared Blender helpers for landmarks + pigeon: materials, mesh builder, glb export. Run inside Blender only."""
import math, os, random, sys, ctypes
import bpy, bmesh
from mathutils import Vector, Matrix, geometry

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "pipeline"))
import geo  # noqa: E402  (single shared projection)

TEX = os.path.join(ROOT, "data", "raw", "textures", "landmarks")
TINTED = os.path.join(TEX, "tinted")


def lower_priority():
    # BELOW_NORMAL so the PC stays usable during long builds
    try:
        k = ctypes.windll.kernel32
        k.SetPriorityClass(k.GetCurrentProcess(), 0x4000)
    except Exception:
        pass


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ---------------------------------------------------------------- materials
_TILE = {}      # material name -> metres per texture repeat (for box UVs)
_IMG = {}


def _load(path, srgb=True):
    if path in _IMG:
        return _IMG[path]
    img = bpy.data.images.load(path)
    img.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    _IMG[path] = img
    return img


def _prep(src, out, size, tint=None, quality=82, mono=False, chroma=False):
    """Resize (+ optional tint multiply) a texture into a cached jpg so the glb stays small.
    mono=True (2026-12-29): replace the texture hue by `tint` as the absolute colour (luminance pattern kept, mean 1.0, contrast 0.8)
    so grey slate / green shutters are not multiplied into the orange source texture (that gave near-black)."""
    import numpy as np
    if os.path.exists(out):
        return out
    final, out = out, out[:-4] + ".tmp.jpg"   # write beside, then os.replace: a crash never leaves a half jpg in the cache
    os.makedirs(TINTED, exist_ok=True)
    img = bpy.data.images.load(src)
    if max(img.size) > size:
        img.scale(size, size)
    w, h = img.size
    if tint:
        px = np.empty(w * h * 4, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        if mono:
            raw = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            lum = 1.0 + 0.8 * (raw / max(float(raw.mean()), 1e-4) - 1.0)
            ch = 0.5 * (px[:, :3] - raw[:, None]) if chroma else 0.0   # t1230: keep half the moss/lichen hue of RoofTilesVar
            px[:, :3] = np.clip(lum[:, None] * np.array(tint, np.float32)[None, :] + ch, 0, 1)
        else:
            px[:, :3] = np.clip(px[:, :3] * np.array(tint, np.float32), 0, 1)
        img.pixels.foreach_set(px.ravel())
    sc = bpy.context.scene
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = quality
    img.filepath_raw = out
    img.file_format = "JPEG"
    img.save()
    bpy.data.images.remove(img)
    os.replace(out, final)
    return final


def mat(name, tex=None, tint=None, color=(0.6, 0.6, 0.6), rough=0.85, metal=0.0, tile=2.0, normal=True, nstr=1.0, size=1024, nsize=512,
        mono=False):
    """PBR material (Principled + optional diffuse/normal images). tile = metres per texture repeat. mono: tint is the absolute
    colour (see _prep)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    if "glass" in name.lower():
        _KIND[name] = "glass"
    if tex == "Concrete034":
        _KIND[name] = "wall"
    if tex == "RoofingTiles006" and LM_TEX and os.path.exists(os.path.join(TEX, "RoofTilesVar_diff.jpg")):
        tex = "RoofTilesVar"                   # t1230: per-tile colour, warp, moss (data/work/t1230_lmtex/scripts/make_tex.py)
        _KIND[name] = "roof"
    if tex == "Plaster003" and LM_TEX and os.path.exists(os.path.join(TEX, "Stucco_lm_diff.jpg")):
        _stucco(m, nt, bsdf, tint, mono, nstr)
        _KIND[name] = "wall"
        _TILE[name] = tile
        return m
    if tex:
        tag = ("_m" if mono else "_") + "%02x%02x%02x" % tuple(min(255, int(c * 100)) for c in tint) if tint else ""
        p = _prep(os.path.join(TEX, tex + "_diff.jpg"), os.path.join(TINTED, "%s%s_%d.jpg" % (tex, tag, size)), size, tint, mono=mono,
                  chroma=tex == "RoofTilesVar")
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = _load(p)
        nt.links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
        if normal and os.path.exists(os.path.join(TEX, tex + "_nor.jpg")):
            nn = nt.nodes.new("ShaderNodeTexImage")
            nn.image = _load(_prep(os.path.join(TEX, tex + "_nor.jpg"), os.path.join(TINTED, "%s_nor_%d.jpg" % (tex, nsize)), nsize), srgb=False)
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nm.inputs["Strength"].default_value = nstr
            nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    _TILE[name] = tile
    return m


# ---------------------------------------------------------------- t1230 weathering (data/work/t1230_lmtex/README.md)
# LM_TEX=0 -> the 2026-12-29 materials (Plaster003 tinted per material, regular RoofingTiles006, no vertex colour).
LM_TEX = os.environ.get("LM_TEX", "1") != "0"
_KIND = {}      # material name -> 'wall' | 'roof' | 'glass': weather() writes COLOR_0 on meshes drawn with it
_SRC_MEAN = {}


def _s2l(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _src_mean(tex):
    """Mean sRGB colour of a source diffuse (the old tint multiplied it: keeps the photo-matched wall colours)."""
    import numpy as np
    if tex not in _SRC_MEAN:
        im = bpy.data.images.load(os.path.join(TEX, tex + "_diff.jpg"))
        im.scale(64, 64)
        px = np.empty(64 * 64 * 4, np.float32)
        im.pixels.foreach_get(px)
        _SRC_MEAN[tex] = px.reshape(-1, 4)[:, :3].mean(0).tolist()
        bpy.data.images.remove(im)
    return _SRC_MEAN[tex]


def _stucco(m, nt, bsdf, tint, mono, nstr):
    """Wall plaster: ONE shared neutral stucco set (Stucco_lm_diff/nor/rough, mean 0.90 sRGB) x a constant colour.
    The glTF exporter turns Mix(MULTIPLY, image, constant) into baseColorFactor, so every wall shares 3 images
    (was one tinted 256 px jpg per material). Colour = what the old tint gave: mono -> tint, else mean(Plaster003) x tint."""
    t = tint or (0.8, 0.8, 0.8)
    tgt = t if mono else [a * b for a, b in zip(_src_mean("Plaster003"), t)]
    f = [min(1.0, _s2l(min(1.0, c)) / _s2l(0.90)) for c in tgt]
    im = nt.nodes.new("ShaderNodeTexImage")
    im.image = _load(os.path.join(TEX, "Stucco_lm_diff.jpg"))
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[7].default_value = (*f, 1.0)
    nt.links.new(im.outputs["Color"], mix.inputs[6])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    nn = nt.nodes.new("ShaderNodeTexImage")
    nn.image = _load(os.path.join(TEX, "Stucco_lm_nor.jpg"), srgb=False)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.6 * nstr   # v3: Plaster006 trowel relief caught the sun as dark patches
    nt.links.new(nn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    rr = nt.nodes.new("ShaderNodeTexImage")
    rr.image = _load(os.path.join(TEX, "Stucco_lm_rough.jpg"), srgb=False)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(rr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])


def _smooth(e0, e1, x):
    t = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


_AO_DIRS = None


def weather(roots, seed=1230):
    """Per-corner colour COLOR_0 ('LMW', linear, multiplies the base colour in three.js) on wall / roof / glass meshes:
    walls: AO x black-green humid mould at the foot (0-1.6 m) x grime fading 0-1.5 m below every ledge (ray cast up),
    with horizontal cuts so the gradients have vertices; roofs: AO + darker/mossier towards the eaves; glass: per-pane tint.
    Call after enforce_budget, before make_lod. Returns {node: added triangles}."""
    global _AO_DIRS
    from mathutils.bvhtree import BVHTree
    if not LM_TEX:
        return {}
    up = Vector((0, 0, 1))
    if _AO_DIRS is None:
        _AO_DIRS = []
        for i in range(7):                       # fixed cosine-ish hemisphere set around +Z (rotated per normal)
            a, el = i * 2.39996, math.asin(math.sqrt((i + 0.5) / 7))
            _AO_DIRS.append(Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))))
    MOULD, GRIME = (0.30, 0.33, 0.27), (0.60, 0.58, 0.54)
    added = {}
    for root in roots:
        meshes = [o for o in root.children_recursive if o.type == "MESH" and "collider" not in o.name.lower()]
        kind = {o: _KIND.get(o.data.materials[0].name) for o in meshes if o.data.materials and o.data.materials[0]}
        tgt = [o for o in meshes if kind.get(o)]
        if not tgt:
            continue
        rng = random.Random("%s%d" % (root.name, seed))
        mstr, sstr = rng.uniform(0.6, 0.85), 0.0   # v3: ledge grime off — interpolated over window-hole triangles it read as blotches (v1/v2 shots)
        verts, polys = [], []
        for o in meshes:
            mw, off = o.matrix_world, len(verts)
            verts += [mw @ v.co for v in o.data.vertices]
            polys += [[off + i for i in p.vertices] for p in o.data.polygons]
        bvh = BVHTree.FromPolygons(verts, polys, epsilon=0.0)
        walls = [o for o in tgt if kind[o] == "wall"]
        z0 = min((min((o.matrix_world @ v.co).z for v in o.data.vertices) for o in walls if o.data.vertices), default=None)
        if z0 is None:
            z0 = min(v.z for v in verts) if verts else 0.0
        t_before = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in tgt)
        for o in tgt:
            k = kind[o]
            mw = o.matrix_world
            mwi, n3 = mw.inverted(), mw.to_3x3()
            b = bmesh.new()
            b.from_mesh(o.data)
            if k == "wall":
                # cut ONLY big vertical faces (>= 1.5 m2) at the levels that concern them: foot bands + 1.4 m under an overhang.
                # (cutting whole meshes also sliced balusters / reveals: +238k tris, glb 10.9 -> 19.3 MB on the first try)
                cuts = {}
                for f in b.faces:
                    nw = (n3 @ f.normal).normalized()
                    if abs(nw.z) > 0.35 or f.calc_area() < 1.5:
                        continue
                    zs = [(mw @ v.co).z for v in f.verts]
                    lo, hi = min(zs), max(zs)
                    lv = [z0 + d for d in (0.35, 1.0, 2.0)]
                    c = mw @ f.calc_center_median()
                    if hi - lo > 2.0 and bvh.ray_cast(Vector((c.x, c.y, hi - 0.05)) + nw * 0.05, up, 0.8)[0] is not None:
                        lv.append(hi - 1.4)
                    for z in lv:
                        if lo + 0.15 < z < hi - 0.15:
                            cuts.setdefault(round(z / 0.1) * 0.1, set()).add(f)
                order = sorted(cuts)
                for i, z in enumerate(order):
                    fs = [f for f in cuts[z] if f.is_valid and min((mw @ v.co).z for v in f.verts) < z - 0.05 < z + 0.05 < max((mw @ v.co).z for v in f.verts)]
                    if not fs:
                        continue
                    g = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
                    r = bmesh.ops.bisect_plane(b, geom=g, plane_co=mwi @ Vector((0, 0, z)), plane_no=(mwi.to_3x3() @ up).normalized(), dist=0.005)
                    new = [x for x in r["geom"] if isinstance(x, bmesh.types.BMFace)]
                    for z2 in order[i + 1:]:          # a split face's other half is a new face: keep it in the later levels
                        if cuts[z2] & set(fs):
                            cuts[z2].update(new)
            elif k == "roof":
                zs = [(mw @ v.co).z for v in b.verts] or [0.0]
                lo, hi = min(zs), max(zs) + 1e-3
            lay = b.loops.layers.float_color.new("LMW")
            cache = {}
            for f in b.faces:
                nw = (n3 @ f.normal).normalized()
                vert = abs(nw.z) < 0.35
                if k == "glass":
                    r1, r2 = rng.random(), rng.random()
                    s = round((0.72 + 0.56 * r1) * 12) / 12
                    col = (s * (1.0 - 0.06 * round(r2)), s, s * (1.0 + 0.10 * round(r2)))
                    for l in f.loops:
                        l[lay] = (*col, 1.0)
                    continue
                q = nw.to_track_quat("Z", "Y")
                big = f.calc_area() * (n3.median_scale ** 2) >= 0.5   # AO only on wall-size faces: noisy AO on trim cost ~6 B/vertex in Draco
                for l in f.loops:
                    key = (l.vert.index, round(nw.x, 2), round(nw.y, 2), round(nw.z, 2))
                    if key not in cache:
                        p = mw @ l.vert.co
                        o0 = p + nw * 0.03
                        occ = 0.0
                        for d in (_AO_DIRS if big else ()):
                            h = bvh.ray_cast(o0, q @ d, 2.5)
                            if h[0] is not None:
                                occ += 1.0 - h[3] / 2.5
                        ao = 1.0 - occ / len(_AO_DIRS)
                        a = 0.92 + 0.08 * ao   # v3: per-vertex AO on big triangulated walls also blotched
                        c = [a, a, a]
                        if k == "wall" and vert:
                            hh = p.z - z0
                            mm = mstr * (1.0 - _smooth(0.05, 1.3, hh))
                            hit = bvh.ray_cast(o0 + up * 0.02, up, 4.0)
                            ss = sstr * math.exp(-hit[3] / 1.1) if hit[0] is not None else 0.0
                            gg = 1.0 - 0.05 * (1.0 - _smooth(0.0, 3.0, hh))
                            c = [c[i] * (1 + (MOULD[i] - 1) * mm) * (1 + (GRIME[i] - 1) * ss) * gg for i in range(3)]
                        elif k == "roof":
                            e = 1.0 - (p.z - lo) / (hi - lo)
                            c = [c[0] * (1 - 0.14 * e * e), c[1] * (1 - 0.10 * e * e), c[2] * (1 - 0.16 * e * e)]
                        cache[key] = [min(1.0, round(x * 24) / 24) for x in c]   # few distinct values: Draco entropy-codes them small
                    l[lay] = (*cache[key], 1.0)
            b.to_mesh(o.data)
            b.free()
            ca = o.data.color_attributes
            ca.active_color = ca["LMW"]
            ca.render_color_index = ca.active_color_index
        added[root.name] = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in tgt) - t_before
    return added


def leaf_mat(name, tint, glow=0.0):
    """Alpha-cut leaf-cluster card (pipeline/build_city.py `tex` step draws data/work/tex/leaf.png); glb alphaMode is patched to MASK after export.
    glow > 0 (2026-12-30): single-sided variant lit with custom crown normals (card(nrm=...)) + the texture as weak emissive,
    standing in for the leaf transmission the game only gives city trees (plain cards read black)."""
    import numpy as np
    m = bpy.data.materials.get(name)
    if m:
        return m
    src = os.path.join(ROOT, "data", "work", "tex", "leaf.png")
    out = os.path.join(TINTED, ("leafcard" if name == "M_LeafCard" else name[2:].lower()) + ".png")
    if not os.path.exists(out):
        os.makedirs(TINTED, exist_ok=True)
        im = bpy.data.images.load(src)
        px = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(-1, 4)
        px[:, :3] = np.clip(px[:, :3] * np.array(tint, np.float32), 0, 1)
        im.pixels.foreach_set(px.ravel())
        im.filepath_raw = out + ".tmp.png"
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        os.replace(out + ".tmp.png", out)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.use_backface_culling = glow > 0
    m.blend_method = "CLIP"
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(out)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if glow > 0:
        nt.links.new(t.outputs["Color"], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = glow
    _TILE[name] = 1.0
    return m


def std_mats():
    """Materials shared by all landmarks."""
    d = {}
    d["roof"] = mat("M_RoofTile", "RoofingTiles006", tint=(0.62, 0.50, 0.46), rough=0.75, tile=1.6)
    # Tháp Rùa / gate: weathered yellowish-ochre-grey plaster (was green-grey and read as moss in game)
    d["plaster_moss"] = mat("M_PlasterAged", "Plaster003", tint=(0.74, 0.65, 0.48), rough=0.97, tile=2.5)
    d["plaster_ochre"] = mat("M_PlasterOchre", "Plaster003", tint=(0.88, 0.70, 0.40), rough=0.95, tile=2.5)
    d["plaster_white"] = mat("M_PlasterWhite", "Plaster003", tint=(0.86, 0.84, 0.78), rough=0.95, tile=2.5)
    d["red"] = mat("M_RedLacquer", "Planks012", tint=(1.7, 0.17, 0.12), rough=0.55, tile=1.5)
    d["wood_dark"] = mat("M_WoodDark", "Planks012", tint=(0.8, 0.7, 0.6), rough=0.8, tile=1.5)
    d["stone"] = mat("M_StoneLight", "Concrete034", tint=(0.86, 0.86, 0.80), rough=0.9, tile=2.0)
    d["stone_grey"] = mat("M_StoneGrey", "Concrete034", tint=(0.62, 0.64, 0.62), rough=0.9, tile=2.0)
    d["rock"] = mat("M_Rock", "Rock030", tint=(1.4, 1.35, 1.2), rough=0.95, tile=2.5)
    d["grass"] = mat("M_Grass", "Grass004", rough=1.0, tile=2.0, size=512, nsize=256)
    d["paving"] = mat("M_Paving", "PavingStones092", tint=(0.6, 0.6, 0.6), rough=0.9, tile=2.0, size=512, nsize=256)
    d["bark"] = mat("M_Bark", "Bark001", tint=(0.55, 0.5, 0.44), rough=1.0, tile=1.2, size=512, nsize=256)
    d["leaf"] = mat("M_Leaf", color=(0.05, 0.16, 0.04), rough=0.9)
    d["leaf2"] = mat("M_Leaf2", color=(0.10, 0.26, 0.05), rough=0.9)
    d["leafcard"] = leaf_mat("M_LeafCard", (0.62, 0.78, 0.55))
    d["dark"] = mat("M_Dark", color=(0.02, 0.018, 0.016), rough=1.0)
    d["gold"] = mat("M_Gold", color=(0.75, 0.52, 0.12), rough=0.4, metal=0.8)
    d["deck"] = mat("M_Deck", "Planks012", tint=(1.5, 0.75, 0.6), rough=0.8, tile=1.2)
    return d


# ---------------------------------------------------------------- builder
class Builder:
    """Accumulates faces per material in the landmark's local frame; finish() makes one object per material."""

    def __init__(self, name, origin, yaw=0.0):
        self.name, self.origin, self.yaw = name, Vector(origin), yaw
        self.bm = {}
        self.mats = {}
        self.raw_uv = set()     # materials whose faces carry their own UVs (leaf cards)

    def w2l(self, x, y):
        """Blender world (x, y) -> local frame (inverse of the root transform)."""
        v = Matrix.Rotation(-self.yaw, 3, "Z") @ Vector((x - self.origin.x, y - self.origin.y, 0))
        return v.x, v.y

    def _bm(self, m):
        if m.name not in self.bm:
            self.bm[m.name] = bmesh.new()
            self.mats[m.name] = m
        return self.bm[m.name]

    def face(self, m, pts, M=None):
        """Add one face (pts counter-clockwise seen from outside)."""
        b = self._bm(m)
        vs = [b.verts.new(M @ Vector(p) if M else Vector(p)) for p in pts]
        try:
            b.faces.new(vs)
        except ValueError:
            pass

    def oriented(self, m, pts, outward, M=None):
        """Add a face whose normal must point along `outward` (flip winding if needed)."""
        P = [Vector(p) for p in pts]
        n = Vector((0, 0, 0))
        for i in range(len(P)):
            n += P[i].cross(P[(i + 1) % len(P)])
        if n.dot(Vector(outward)) < 0:
            P.reverse()
        self.face(m, P, M)

    def box(self, m, c, s, M=None):
        """Axis-aligned box centre c, size s (local to M)."""
        x0, y0, z0 = c[0] - s[0] / 2, c[1] - s[1] / 2, c[2] - s[2] / 2
        x1, y1, z1 = c[0] + s[0] / 2, c[1] + s[1] / 2, c[2] + s[2] / 2
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for idx in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)):
            self.face(m, [v[i] for i in idx], M)

    def frustum(self, m, base, w0, d0, w1, d1, h, M=None, cap=True):
        """Tapered square prism from base (centre of bottom) up by h."""
        bx, by, bz = base
        def ring(w, d, z):
            return [(bx - w / 2, by - d / 2, z), (bx + w / 2, by - d / 2, z), (bx + w / 2, by + d / 2, z), (bx - w / 2, by + d / 2, z)]
        a, b = ring(w0, d0, bz), ring(w1, d1, bz + h)
        for i in range(4):
            j = (i + 1) % 4
            self.face(m, [a[i], a[j], b[j], b[i]], M)
        if cap:
            self.face(m, b, M)
            self.face(m, a[::-1], M)

    def cyl(self, m, base, r0, r1, h, seg=8, M=None, cap_top=True, cap_bot=True, rz=None):
        """Cone/cylinder along +Z from base; rz = (rx, ry) scale for elliptical sections."""
        bx, by, bz = base
        ex, ey = rz if rz else (1, 1)
        a = [(bx + math.cos(2 * math.pi * i / seg) * r0 * ex, by + math.sin(2 * math.pi * i / seg) * r0 * ey, bz) for i in range(seg)]
        b = [(bx + math.cos(2 * math.pi * i / seg) * r1 * ex, by + math.sin(2 * math.pi * i / seg) * r1 * ey, bz + h) for i in range(seg)]
        for i in range(seg):
            j = (i + 1) % seg
            if r1 < 1e-6:
                self.face(m, [a[i], a[j], b[0]], M)
            else:
                self.face(m, [a[i], a[j], b[j], b[i]], M)
        if cap_top and r1 > 1e-6:
            self.face(m, b, M)
        if cap_bot:
            self.face(m, a[::-1], M)

    def card(self, m, c, hw, hh, ang, tilt, M=None, nrm=None):
        """Two-sided leaf card centred c, half size hw x hh, facing direction `ang`, leaning by `tilt` (rad) from vertical.
        nrm: shading normal for both faces (only with a single-sided material, see leaf_mat glow)."""
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy * math.sin(tilt), ux * math.sin(tilt)
        vz = math.cos(tilt)
        P = [(c[0] - ux * hw - nx * hh, c[1] - uy * hw - ny * hh, c[2] - vz * hh), (c[0] + ux * hw - nx * hh, c[1] + uy * hw - ny * hh, c[2] - vz * hh),
             (c[0] + ux * hw + nx * hh, c[1] + uy * hw + ny * hh, c[2] + vz * hh), (c[0] - ux * hw + nx * hh, c[1] - uy * hw + ny * hh, c[2] + vz * hh)]
        b = self._bm(m)
        self.raw_uv.add(m.name)
        cn = (b.faces.layers.float_vector.get("cn") or b.faces.layers.float_vector.new("cn")) if nrm else None
        uvl = b.loops.layers.uv.verify()
        for pts, uvs in ((P, [(0, 0), (1, 0), (1, 1), (0, 1)]), (P[::-1], [(0, 1), (1, 1), (1, 0), (0, 0)])):
            try:
                f = b.faces.new([b.verts.new(M @ Vector(p) if M else Vector(p)) for p in pts])
            except ValueError:
                continue
            if cn:
                f[cn] = nrm
            for l, uv in zip(f.loops, uvs):
                l[uvl].uv = uv

    def blob(self, m, c, r, rng, seg=7, rings=4, jitter=0.18, squash=1.0, M=None):
        """Lumpy low-poly sphere (leaf clumps, rocks)."""
        grid = []
        for k in range(rings + 1):
            phi = math.pi * k / rings
            row = []
            for i in range(seg):
                th = 2 * math.pi * i / seg
                if k in (0, rings):
                    rr = r
                    j = 1.0
                else:
                    j = 1 + rng.uniform(-jitter, jitter)
                row.append((c[0] + r * j * math.sin(phi) * math.cos(th), c[1] + r * j * math.sin(phi) * math.sin(th),
                            c[2] + r * j * math.cos(phi) * squash))
            grid.append(row)
        for k in range(rings):
            for i in range(seg):
                j = (i + 1) % seg
                a, b, c2, d = grid[k][i], grid[k][j], grid[k + 1][j], grid[k + 1][i]
                if k == 0:
                    self.face(m, [a, d, c2], M)
                elif k == rings - 1:
                    self.face(m, [a, d, b], M)
                else:
                    self.face(m, [a, d, c2, b], M)

    def prism(self, m, pts, z0, z1, M=None, top=True, bottom=True, sides=True):
        """Extrude a 2D polygon (any outline, tessellated) between z0 and z1."""
        poly = [Vector((p[0], p[1], 0)) for p in pts]
        tris = geometry.tessellate_polygon([poly])
        if top:
            for t in tris:
                self.oriented(m, [(poly[i].x, poly[i].y, z1) for i in t], (0, 0, 1), M)
        if bottom:
            for t in tris:
                self.oriented(m, [(poly[i].x, poly[i].y, z0) for i in t], (0, 0, -1), M)
        if sides:
            # 2026-12-30: outward from the ring's winding, not from the centroid (notch / courtyard walls of concave
            # footprints faced inward and were backface-culled)
            area = sum(poly[i - 1].x * p.y - p.x * poly[i - 1].y for i, p in enumerate(poly))
            s = 1.0 if area > 0 else -1.0
            for i in range(len(poly)):
                a, b = poly[i], poly[(i + 1) % len(poly)]
                out = (s * (b.y - a.y), -s * (b.x - a.x), 0)
                self.oriented(m, [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z1), (a.x, a.y, z1)], out, M)

    def wall(self, m, width, height, holes, thick, z0=0.0, M=None, inner=None, gate=None):
        """Wall panel in the XZ plane (front faces -Y, thickness toward +Y), with polygon holes [(x, z), ...].
        gate = round_arch/pointed_arch outline whose base sits on z0: carved into the outline (a through passage)."""
        if gate:
            path = [gate[0]] + gate[:0:-1]
            outer = [(-width / 2, z0)] + path + [(width / 2, z0), (width / 2, z0 + height), (-width / 2, z0 + height)]
            gate_edges = set(range(1, len(path)))
            gref = (sum(p[0] for p in gate) / len(gate), sum(p[1] for p in gate) / len(gate))
        else:
            outer = [(-width / 2, z0), (width / 2, z0), (width / 2, z0 + height), (-width / 2, z0 + height)]
            gate_edges, gref = set(), None
        loops = [[Vector((x, 0, z)) for x, z in outer]] + [[Vector((x, 0, z)) for x, z in h] for h in holes]
        tris = geometry.tessellate_polygon(loops)
        flat = [v for lp in loops for v in lp]
        for t in tris:
            self.oriented(m, [flat[i] for i in t], (0, -1, 0), M)
            self.oriented(m, [flat[i] + Vector((0, thick, 0)) for i in t], (0, 1, 0), M)
        for k, lp in enumerate(loops):
            for i in range(len(lp)):
                a, b = lp[i], lp[(i + 1) % len(lp)]
                mx, mz = (a.x + b.x) / 2, (a.z + b.z) / 2
                if k == 0 and i in gate_edges:
                    d = (gref[0] - mx, 0, gref[1] - mz)
                elif k == 0:
                    d = (mx, 0, mz - (z0 + height / 2))
                else:
                    cx = sum(v.x for v in lp) / len(lp)
                    cz = sum(v.z for v in lp) / len(lp)
                    d = (cx - mx, 0, cz - mz)
                self.oriented(inner if (inner and k > 0) else m, [a, b, b + Vector((0, thick, 0)), a + Vector((0, thick, 0))], d, M)

    def roof(self, m, L, W, H, over=0.5, flare=0.3, curl=0.3, ridge=None, thick=0.12, M=None, nx=26, ny=18, z0=0.0, under=None):
        """Curved hip roof: ridge of half-length `ridge` (None = pyramid-ish), eaves flare up, corners curl (mái đao)."""
        Lh, Wh = L / 2 + over, W / 2 + over
        xr = max((L - W) / 2, 0.0) if ridge is None else ridge

        def zf(x, y):
            s = max(abs(y) / Wh, max(abs(x) - xr, 0) / Wh)
            s = min(s, 1.0)
            z = H * (1 - s) ** 1.45 + flare * s ** 7
            z += curl * (abs(x) / Lh) ** 5 * (abs(y) / Wh) ** 5
            return z0 + z

        xs = [-Lh + 2 * Lh * i / nx for i in range(nx + 1)]
        ys = [-Wh + 2 * Wh * j / ny for j in range(ny + 1)]
        top = [[(x, y, zf(x, y)) for y in ys] for x in xs]
        bot = [[(x, y, zf(x, y) - thick) for y in ys] for x in xs]
        for i in range(nx):
            for j in range(ny):
                self.face(m, [top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]], M)
                self.face(under or m, [bot[i][j], bot[i][j + 1], bot[i + 1][j + 1], bot[i + 1][j]], M)
        for i in range(nx):
            self.face(m, [top[i][0], bot[i][0], bot[i + 1][0], top[i + 1][0]], M)
            self.face(m, [top[i][ny], top[i + 1][ny], bot[i + 1][ny], bot[i][ny]], M)
        for j in range(ny):
            self.face(m, [top[0][j], top[0][j + 1], bot[0][j + 1], bot[0][j]], M)
            self.face(m, [top[nx][j], bot[nx][j], bot[nx][j + 1], top[nx][j + 1]], M)
        return zf

    def finish(self, collection=None):
        """Create the root empty + one mesh object per material (box UVs, parented to the root)."""
        root = bpy.data.objects.new(self.name, None)
        root.empty_display_type = "PLAIN_AXES"
        root.location = self.origin
        root.rotation_euler = (0, 0, self.yaw)
        (collection or bpy.context.scene.collection).objects.link(root)
        stats = {}
        for key, b in self.bm.items():
            m = self.mats[key]
            tile = _TILE.get(m.name, 2.0)
            uv = b.loops.layers.uv.verify()
            for f in (b.faces if key not in self.raw_uv else []):
                f.normal_update()
                n = f.normal
                ax = max(range(3), key=lambda a: abs(n[a]))
                for l in f.loops:
                    p = l.vert.co
                    if ax == 0:
                        u, v = p.y, p.z
                    elif ax == 1:
                        u, v = p.x, p.z
                    else:
                        u, v = p.x, p.y
                    l[uv].uv = (u / tile, v / tile)
            cn = b.faces.layers.float_vector.get("cn")
            normals = [Vector(f[cn]) for f in b.faces for _ in f.loops] if cn else None
            mesh = bpy.data.meshes.new(self.name + "_" + key)
            b.to_mesh(mesh)
            if normals:
                mesh.normals_split_custom_set(normals)
            b.free()
            ob = bpy.data.objects.new(self.name + "_" + key[2:], mesh)
            mesh.materials.append(m)
            (collection or bpy.context.scene.collection).objects.link(ob)
            ob.parent = root
            stats[key] = len(mesh.polygons)
        self.bm = {}
        return root, stats


# ---------------------------------------------------------------- geometry helpers
def pointed_arch(w, h_rect, z0=0.0, n=6, x=0.0):
    """Gothic pointed-arch outline (x, z): base width w, straight part h_rect, apex ~0.87 w above it."""
    R = w
    zs = z0 + h_rect
    cx = x + w / 2 - R                       # right arc is centred on the left springing side
    a_end = math.acos((x - cx) / R)
    right = [(cx + R * math.cos(a_end * i / n), zs + R * math.sin(a_end * i / n)) for i in range(1, n)]
    apex = [(x, zs + R * math.sin(a_end))]
    left = [(2 * x - px, pz) for px, pz in right[::-1]]
    return [(x - w / 2, z0), (x + w / 2, z0), (x + w / 2, zs)] + right + apex + left + [(x - w / 2, zs)]


def round_arch(w, h_rect, z0=0.0, n=8, x=0.0):
    pts = [(x - w / 2, z0), (x + w / 2, z0), (x + w / 2, z0 + h_rect)]
    for i in range(1, n):
        a = math.pi * i / n
        pts.append((x + w / 2 * math.cos(a), z0 + h_rect + w / 2 * math.sin(a)))
    pts.append((x - w / 2, z0 + h_rect))
    return pts


def circle(r, c=(0, 0), n=14):
    return [(c[0] + r * math.cos(2 * math.pi * i / n), c[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)][::-1]


def offset_ring(pts, d):
    """Offset a closed polygon outward by d (miter-less, fine for gentle islet outlines)."""
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    sgn = 1 if area > 0 else -1  # ccw -> outward normal is to the right of edge
    out = []
    for i in range(n):
        p0, p1, p2 = pts[i - 1], pts[i], pts[(i + 1) % n]
        def nrm(a, b):
            dx, dy = b[0] - a[0], b[1] - a[1]
            l = math.hypot(dx, dy) or 1
            return (dy / l * sgn, -dx / l * sgn)
        n1, n2 = nrm(p0, p1), nrm(p1, p2)
        nx, ny = n1[0] + n2[0], n1[1] + n2[1]
        l = math.hypot(nx, ny) or 1
        k = max(0.6, nx / l * n1[0] + ny / l * n1[1])
        out.append((p1[0] + nx / l * d / k, p1[1] + ny / l * d / k))
    return out


def densify(pts, step):
    out = []
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1]) / step))
        for k in range(n):
            t = k / n
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def ccw(pts):
    n = len(pts)
    area = sum(pts[i][0] * pts[(i + 1) % n][1] - pts[(i + 1) % n][0] * pts[i][1] for i in range(n))
    return pts if area > 0 else pts[::-1]


def shrink_images(cache_dir, cap_for):
    """Downscale every file-backed image larger than cap_for(name) px (None = keep) to a cached JPEG and repoint the
    image at it, so the glb embeds the small copy. Returns {name: [old_px, new_px]}."""
    os.makedirs(cache_dir, exist_ok=True)
    done = {}
    for im in list(bpy.data.images):
        cap = cap_for(im.name)
        w, h = im.size
        if not cap or not im.filepath or max(w, h) <= cap:
            continue
        f = cap / max(w, h)
        nw, nh = max(1, round(w * f)), max(1, round(h * f))
        out = os.path.join(cache_dir, "%s_%d.jpg" % (bpy.path.clean_name(im.name), cap))
        if not os.path.exists(out):
            c = im.copy()
            c.scale(nw, nh)
            c.filepath_raw = out[:-4] + ".tmp.jpg"
            c.file_format = "JPEG"
            c.save()
            bpy.data.images.remove(c)
            os.replace(out[:-4] + ".tmp.jpg", out)
        im.filepath = out
        im.reload()
        done[im.name] = [max(w, h), max(im.size)]
    return done


def export_glb(path, draco=True, animations=False, objs=None, vcol=False):
    """Atomic glb export (+Y up). Draco only for static meshes. vcol: export the active colour attribute as COLOR_0 (t1230 weather())."""
    tmp = path[:-4] + ".tmp.glb"
    kw = dict(filepath=tmp, export_format="GLB", export_yup=True, export_apply=True, export_cameras=False, export_lights=False,
              export_materials="EXPORT", export_image_format="AUTO", export_jpeg_quality=85,
              export_animations=animations, export_skins=animations)
    if vcol:
        kw.update(export_vertex_color="ACTIVE")
    if draco:
        kw.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                  export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12,
                  export_draco_color_quantization=8)
    if objs:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        kw["use_selection"] = True
    bpy.ops.export_scene.gltf(**kw)
    os.replace(tmp, path)
