"""Download CC0 ambientCG source photos for the tree library (cached, .done markers).
- bark: Bark001..012, 1K JPG Color + NormalGL -> data/raw/trees/bark/<id>/{diff,nor}.jpg
- leaves (`--leaves`): LeafSet001..030, 2K JPG Color + Opacity + NormalGL -> data/raw/trees/leaves/<id>/{diff,opa,nor}.jpg
Used by treegen.py (bark) and treegen_tex.py (leaves). ambientCG licence: CC0 1.0 (https://docs.ambientcg.com/license/)."""
import io, os, ssl, sys, time, urllib.request, zipfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BARK = os.path.join(ROOT, "data", "raw", "trees", "bark")
LEAVES = os.path.join(ROOT, "data", "raw", "trees", "leaves")
ctx = ssl.create_default_context()


def get(u):
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), context=ctx, timeout=180).read()
        except Exception as e:
            if "404" in str(e):
                return None
            print("  retry", i, str(e)[:60]); time.sleep(3 * (i + 1))
    return None


def fetch(aid, out_root, res, maps):
    d = os.path.join(out_root, aid)
    if os.path.exists(os.path.join(d, ".done")):
        return True
    raw = get(f"https://ambientcg.com/get?file={aid}_{res}-JPG.zip")
    if not raw:
        print("skip", aid); return False
    os.makedirs(d, exist_ok=True)
    z = zipfile.ZipFile(io.BytesIO(raw))
    for n in z.namelist():
        for suf, out in maps:
            if n.endswith(suf):
                tmp = os.path.join(d, out + ".tmp")
                open(tmp, "wb").write(z.read(n))
                os.replace(tmp, os.path.join(d, out))
    open(os.path.join(d, ".done"), "w").write(aid)
    print("ok", aid, sorted(os.listdir(d)), flush=True)
    time.sleep(1.0)  # polite
    return True


def main(argv):
    if argv and argv[0] == "--leaves":
        ids = argv[1:] or ["LeafSet%03d" % i for i in range(1, 31)]
        for aid in ids:
            fetch(aid, LEAVES, "2K", (("_Color.jpg", "diff.jpg"), ("_Opacity.jpg", "opa.jpg"), ("_NormalGL.jpg", "nor.jpg")))
        return
    for aid in argv or ["Bark%03d" % i for i in range(1, 13)]:
        fetch(aid, BARK, "1K", (("_Color.jpg", "diff.jpg"), ("_NormalGL.jpg", "nor.jpg")))


if __name__ == "__main__":
    main(sys.argv[1:])
