"""Download CC0 ambientCG 1K-JPG materials -> data/raw/textures/landmarks/<id>_{diff,nor}.jpg (cached, resumable).
Poly Haven's file CDN (dl.polyhaven.org) returned 503 from this network, so ambientCG is the source."""
import io, os, ssl, sys, time, urllib.request, zipfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DEST = os.path.join(ROOT, "data", "raw", "textures", "landmarks")
IDS = ["RoofingTiles006", "Plaster003", "Planks012", "Rock030", "Grass004", "PavingStones092", "Bark001",
       "Concrete034", "Tiles101"]
ctx = ssl.create_default_context()

def get(u):
    for a in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 hoguom"}), context=ctx, timeout=120).read()
        except Exception as e:
            print("retry", a, u, e); time.sleep(4 * (a + 1))
    return None

os.makedirs(DEST, exist_ok=True)
for i in IDS:
    if os.path.exists(os.path.join(DEST, i + ".done")): continue
    data = get(f"https://ambientcg.com/get?file={i}_1K-JPG.zip")
    if not data or data[:2] != b"PK":
        print("FAILED", i); continue
    z = zipfile.ZipFile(io.BytesIO(data))
    for n in z.namelist():
        for key, suf in (("_Color.jpg", "diff"), ("_NormalGL.jpg", "nor")):
            if n.endswith(key):
                out = os.path.join(DEST, f"{i}_{suf}.jpg")
                open(out + ".tmp", "wb").write(z.read(n)); os.replace(out + ".tmp", out)
    open(os.path.join(DEST, i + ".done"), "w").close()
    print("ok", i)
