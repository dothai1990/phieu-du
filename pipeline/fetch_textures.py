"""Download CC0 ambientCG materials (1K JPG: Color + NormalGL) into data/raw/textures/<alias>/{diff,nor}.jpg (cached).
Poly Haven CDN (dl.polyhaven.org) returned 503 on 2026-12-17, so ambientCG is the source."""
import io, os, ssl, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "textures")
MAP = {"wall_a": "Plaster001", "wall_b": "Plaster004", "wall_c": "PaintedPlaster017", "wall_d": "Plaster007",
       "roof_flat": "Concrete034", "roof_tile": "RoofingTiles013A", "roof_tin": "CorrugatedSteel009",
       "asphalt": "Asphalt031", "pavement": "PavingStones130", "grass": "Grass001",
       "stone": "PavingStones136", "shutter": "CorrugatedSteel007A",
       # ground set for the web grass shader (2026-12-18): lush, dry, mossy dirt
       "grass_a": "Grass004", "grass_dry": "Grass003", "dirt": "Ground037"}
ctx = ssl.create_default_context()

def get(u):
    for i in range(6):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "hoguom3d-pipeline/1.0"}), context=ctx, timeout=120).read()
        except Exception as e:
            print("  retry", i, str(e)[:60]); time.sleep(4 * (i + 1))
    raise SystemExit("failed " + u)

for alias, aid in MAP.items():
    d = os.path.join(OUT, alias)
    if os.path.exists(os.path.join(d, ".done")):
        continue
    os.makedirs(d, exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(get(f"https://ambientcg.com/get?file={aid}_1K-JPG.zip")))
    for n in z.namelist():
        for suf, out in (("_Color.jpg", "diff.jpg"), ("_NormalGL.jpg", "nor.jpg")):
            if n.endswith(suf):
                with open(os.path.join(d, out), "wb") as f:
                    f.write(z.read(n))
    open(os.path.join(d, ".done"), "w").write(aid)
    print("ok", alias, aid, os.listdir(d), flush=True)

# --- web ground set: web/assets/ground/{grass_a,grass_b,grass_dry,dirt}.jpg + grass_a_nor.jpg + ground.json (mean linear colour per layer,
# so the shader can re-centre each layer when it mixes a close and a far copy). Re-run safe (overwrites).
def export_web_ground():
    import json
    import numpy as np
    from PIL import Image
    dst = os.path.join(ROOT, "web", "assets", "ground")
    os.makedirs(dst, exist_ok=True)
    srcs = {"grass_a": "grass_a", "grass_b": "grass", "grass_dry": "grass_dry", "dirt": "dirt"}
    mean = {}
    for name, alias in srcs.items():
        im = Image.open(os.path.join(OUT, alias, "diff.jpg")).convert("RGB")
        im.save(os.path.join(dst, name + ".jpg"), quality=88)
        a = np.asarray(im, dtype=np.float32) / 255.0
        lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
        mean[name] = [round(float(v), 4) for v in lin.reshape(-1, 3).mean(0)]
    Image.open(os.path.join(OUT, "grass_a", "nor.jpg")).convert("RGB").save(os.path.join(dst, "grass_a_nor.jpg"), quality=88)
    json.dump({"mean": mean, "source": {"grass_a": "ambientCG Grass004", "grass_b": "ambientCG Grass001", "grass_dry": "ambientCG Grass003", "dirt": "ambientCG Ground037"}},
              open(os.path.join(dst, "ground.json"), "w"), indent=1)
    print("web ground set ->", dst, mean)

export_web_ground()
