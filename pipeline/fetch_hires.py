"""Hi-res assets for quality "Tối đa" (SPEC D22). All CC0 from ambientCG, same materials/sky as the normal set so lighting stays consistent.
  data/raw/hires/<file>                originals taken from the ambientCG zips (cache; re-run is a no-op once present)
  web/assets/env/DaySkyHDRI063B_4K.exr 4K HDRI (same sky as the 2K one)
  web/assets/ground_hi/{grass_a,grass_b,grass_dry,dirt}.jpg + grass_a_nor.jpg   2K ground set (same names as web/assets/ground/)
Run: python pipeline/fetch_hires.py   (needs Pillow only to re-encode ground JPGs)"""
import io, os, shutil, ssl, time, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw", "hires")
WEB = os.path.join(ROOT, "web", "assets")
ctx = ssl.create_default_context()  # Windows cert store; never disable verification

HDRI = ("DaySkyHDRI063B", "DaySkyHDRI063B_4K.zip", "DaySkyHDRI063B_4K.exr")
GROUND = {"grass_a": "Grass004", "grass_b": "Grass001", "grass_dry": "Grass003", "dirt": "Ground037"}  # = web/assets/ground/ground.json "source"


def get(file):
    """Download https://ambientcg.com/get?file=<file> (zip) into memory; retries, verifies the zip. The proxy may cut long transfers."""
    for i in range(6):
        try:
            req = urllib.request.Request("https://ambientcg.com/get?file=" + file, headers={"User-Agent": "hoguom3d-pipeline/1.0"})
            data = urllib.request.urlopen(req, context=ctx, timeout=180).read()
            if not zipfile.is_zipfile(io.BytesIO(data)):
                raise IOError("not a zip (%d bytes)" % len(data))
            return zipfile.ZipFile(io.BytesIO(data))
        except Exception as e:
            print("  retry", i, file, str(e)[:80], flush=True)
            time.sleep(4 * (i + 1))
    raise SystemExit("failed " + file)


def cached(name, zipname, suffix):
    """Original file from the zip, kept in data/raw/hires/<name> (only the member we use, not the whole zip: the zips are ~38 MB each)."""
    os.makedirs(RAW, exist_ok=True)
    dest = os.path.join(RAW, name)
    if not os.path.exists(dest):
        z = get(zipname)
        src = [n for n in z.namelist() if n.endswith(suffix)]
        if not src:
            raise SystemExit("missing %s in %s: %s" % (suffix, zipname, z.namelist()))
        with open(dest + ".part", "wb") as f:
            f.write(z.read(src[0]))
        os.replace(dest + ".part", dest)
    return dest


def hdri():
    aid, zipname, out = HDRI
    out_path = os.path.join(WEB, "env", out)
    if os.path.exists(out_path):
        return
    src = cached(out, zipname, ".exr")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    shutil.copyfile(src, out_path)
    print("hdri ->", out_path, os.path.getsize(out_path) // 1024, "KB")


def ground():
    from PIL import Image
    dst = os.path.join(WEB, "ground_hi")
    os.makedirs(dst, exist_ok=True)
    for name, aid in GROUND.items():
        targets = [(name + ".jpg", "_Color.jpg")] + ([("grass_a_nor.jpg", "_NormalGL.jpg")] if name == "grass_a" else [])
        for t, suf in targets:
            if os.path.exists(os.path.join(dst, t)):
                continue
            src = cached(aid + suf, aid + "_2K-JPG.zip", suf)
            Image.open(src).convert("RGB").save(os.path.join(dst, t), quality=88)
            print("ground_hi", t, aid, os.path.getsize(os.path.join(dst, t)) // 1024, "KB")


if __name__ == "__main__":
    hdri()
    ground()
