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


def _prep(src, out, size, tint=None, quality=82):
    """Resize (+ optional tint multiply) a texture into a cached jpg so the glb stays small."""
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


def mat(name, tex=None, tint=None, color=(0.6, 0.6, 0.6), rough=0.85, metal=0.0, tile=2.0, normal=True, nstr=1.0, size=1024, nsize=512):
    """PBR material (Principled + optional diffuse/normal images). tile = metres per texture repeat."""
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
    if tex:
        tag = "_%02x%02x%02x" % tuple(min(255, int(c * 100)) for c in tint) if tint else ""
        p = _prep(os.path.join(TEX, tex + "_diff.jpg"), os.path.join(TINTED, "%s%s_%d.jpg" % (tex, tag, size)), size, tint)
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


def leaf_mat(name, tint):
    """Alpha-cut leaf-cluster card (pipeline/build_city.py `tex` step draws data/work/tex/leaf.png); glb alphaMode is patched to MASK after export."""
    import numpy as np
    m = bpy.data.materials.get(name)
    if m:
        return m
    src = os.path.join(ROOT, "data", "work", "tex", "leaf.png")
    out = os.path.join(TINTED, "leafcard.png")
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
    m.use_backface_culling = False
    m.blend_method = "CLIP"
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = bpy.data.images.load(out)
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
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

    def card(self, m, c, hw, hh, ang, tilt, M=None):
        """Two-sided leaf card centred c, half size hw x hh, facing direction `ang`, leaning by `tilt` (rad) from vertical."""
        ux, uy = math.cos(ang), math.sin(ang)
        nx, ny = -uy * math.sin(tilt), ux * math.sin(tilt)
        vz = math.cos(tilt)
        P = [(c[0] - ux * hw - nx * hh, c[1] - uy * hw - ny * hh, c[2] - vz * hh), (c[0] + ux * hw - nx * hh, c[1] + uy * hw - ny * hh, c[2] - vz * hh),
             (c[0] + ux * hw + nx * hh, c[1] + uy * hw + ny * hh, c[2] + vz * hh), (c[0] - ux * hw + nx * hh, c[1] - uy * hw + ny * hh, c[2] + vz * hh)]
        b = self._bm(m)
        self.raw_uv.add(m.name)
        uvl = b.loops.layers.uv.verify()
        for pts, uvs in ((P, [(0, 0), (1, 0), (1, 1), (0, 1)]), (P[::-1], [(0, 1), (1, 1), (1, 0), (0, 0)])):
            try:
                f = b.faces.new([b.verts.new(M @ Vector(p) if M else Vector(p)) for p in pts])
            except ValueError:
                continue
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
            cx = sum(p.x for p in poly) / len(poly)
            cy = sum(p.y for p in poly) / len(poly)
            for i in range(len(poly)):
                a, b = poly[i], poly[(i + 1) % len(poly)]
                mid = ((a.x + b.x) / 2 - cx, (a.y + b.y) / 2 - cy, 0)
                self.oriented(m, [(a.x, a.y, z0), (b.x, b.y, z0), (b.x, b.y, z1), (a.x, a.y, z1)], mid, M)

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
            mesh = bpy.data.meshes.new(self.name + "_" + key)
            b.to_mesh(mesh)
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


def export_glb(path, draco=True, animations=False, objs=None):
    """Atomic glb export (+Y up). Draco only for static meshes."""
    tmp = path[:-4] + ".tmp.glb"
    kw = dict(filepath=tmp, export_format="GLB", export_yup=True, export_apply=True, export_cameras=False, export_lights=False,
              export_materials="EXPORT", export_image_format="AUTO", export_jpeg_quality=85,
              export_animations=animations, export_skins=animations)
    if draco:
        kw.update(export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=7,
                  export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
    if objs:
        bpy.ops.object.select_all(action="DESELECT")
        for o in objs:
            o.select_set(True)
        kw["use_selection"] = True
    bpy.ops.export_scene.gltf(**kw)
    os.replace(tmp, path)
