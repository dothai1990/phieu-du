"""Download CC0 ambientCG bark materials (1K JPG Color + NormalGL) to data/raw/trees/bark/<id>/{diff,nor}.jpg (cached).
Used by treegen.py. ambientCG licence: CC0 1.0."""
import io, os, ssl, sys, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "raw", "trees", "bark")
IDS = sys.argv[1:] or ["Bark%03d" % i for i in range(1, 13)]
ctx = ssl.create_default_context()

def get(u):
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "hoguom3d-pipeline/1.0"}), context=ctx, timeout=120).read()
        except Exception as e:
            print("  retry", i, str(e)[:60]); time.sleep(3 * (i + 1))
    return None

for aid in IDS:
    d = os.path.join(OUT, aid)
    if os.path.exists(os.path.join(d, ".done")):
        continue
    os.makedirs(d, exist_ok=True)
    raw = get(f"https://ambientcg.com/get?file={aid}_1K-JPG.zip")
    if not raw:
        print("skip", aid); continue
    z = zipfile.ZipFile(io.BytesIO(raw))
    for n in z.namelist():
        for suf, out in (("_Color.jpg", "diff.jpg"), ("_NormalGL.jpg", "nor.jpg")):
            if n.endswith(suf):
                open(os.path.join(d, out), "wb").write(z.read(n))
    open(os.path.join(d, ".done"), "w").write(aid)
    print("ok", aid, os.listdir(d), flush=True)
