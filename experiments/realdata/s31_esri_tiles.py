"""Round 3 / step 2: download Esri World Imagery z19 tiles over the game bbox (Vantor Legion LG04, 2025-06-01, 0.34 m)
and stitch one mosaic + georef. Resumable (one file per tile; .jpg written atomically). ~3 req/s, single thread.
Out: cache/esri_z19/{y}_{x}.jpg, cache/esri_z19_mosaic.png, cache/esri_z19_mosaic.json (z, x0, y0, w, h)."""
import json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *

Z = 19
LAT0, LAT1, LON0, LON1 = 21.0200, 21.0360, 105.8447, 105.8594
TD = os.path.join(CACHE, "esri_z19")
URL = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"


def tile_xy(lat, lon, z=Z):
    n = 2 ** z
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def px_of(lat, lon, meta):
    """global tile coords -> mosaic pixel (float)."""
    x, y = tile_xy(lat, lon, meta["z"])
    return (x - meta["x0"]) * 256, (y - meta["y0"]) * 256


def mpp(lat, z=Z):
    return 156543.03392 * math.cos(math.radians(lat)) / 2 ** z


def main():
    os.makedirs(TD, exist_ok=True)
    xa, ya = tile_xy(LAT1, LON0); xb, yb = tile_xy(LAT0, LON1)
    xs = range(int(xa), int(xb) + 1); ys = range(int(ya), int(yb) + 1)
    print("tiles", len(xs), "x", len(ys), "=", len(xs) * len(ys), "mpp", round(mpp(21.028), 3))
    got = 0
    for y in ys:
        for x in xs:
            p = os.path.join(TD, f"{y}_{x}.jpg")
            if os.path.exists(p):
                continue
            st, b = http(URL.format(z=Z, y=y, x=x))
            if st != 200 or len(b) < 500:
                print("fail", y, x, st); continue
            open(p + ".tmp", "wb").write(b); os.replace(p + ".tmp", p); got += 1
            time.sleep(0.3)
    print("downloaded", got)
    from PIL import Image
    W, H = len(xs) * 256, len(ys) * 256
    im = Image.new("RGB", (W, H))
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            p = os.path.join(TD, f"{y}_{x}.jpg")
            if os.path.exists(p):
                im.paste(Image.open(p).convert("RGB"), (i * 256, j * 256))
    im.save(os.path.join(CACHE, "esri_z19_mosaic.png"))
    json.dump({"z": Z, "x0": xs[0], "y0": ys[0], "w": W, "h": H, "date": "2025-06-01", "src": "Esri World Imagery (Vantor Vivid Advanced LG04, 0.34 m)"},
              open(os.path.join(CACHE, "esri_z19_mosaic.json"), "w"))
    print("mosaic", W, H)


if __name__ == "__main__":
    main()
