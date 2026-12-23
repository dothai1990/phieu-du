"""Read a window of the Google 2.5D Temporal tile via HTTP Range using urllib (system trust store, TLS verified) wrapped as a file object."""
import io, json, os, ssl, sys, urllib.request, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
import rasterio
from rasterio.windows import from_bounds
t = json.load(open(os.path.join(CACHE, "gt_tile.json")))
URL = "https://storage.googleapis.com/open-buildings-temporal-data/v1/geotiffs/31" + t["cand"][0][1]
CTX = ssl.create_default_context()
NREQ = [0]
class RangeFile(io.RawIOBase):
    def __init__(self, url):
        self.url, self.pos = url, 0
        r = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-0"})
        with urllib.request.urlopen(r, context=CTX, timeout=60) as resp:
            self.size = int(resp.headers["Content-Range"].split("/")[1])
    def readable(self): return True
    def seekable(self): return True
    def tell(self): return self.pos
    def seek(self, off, whence=0):
        self.pos = off if whence == 0 else self.pos + off if whence == 1 else self.size + off
        return self.pos
    def read(self, n=-1):
        if n < 0 or self.pos + n > self.size: n = self.size - self.pos
        if n <= 0: return b""
        r = urllib.request.Request(self.url, headers={"User-Agent": UA, "Range": f"bytes={self.pos}-{self.pos + n - 1}"})
        for k in range(3):
            try:
                with urllib.request.urlopen(r, context=CTX, timeout=120) as resp: b = resp.read()
                break
            except Exception as e:
                if k == 2: raise
        NREQ[0] += 1; self.pos += len(b); return b
    def readinto(self, buf):
        b = self.read(len(buf)); buf[:len(b)] = b; return len(b)
f = io.BufferedReader(RangeFile(URL), buffer_size=1 << 20)
print("size", f.raw.size)
with rasterio.open(f) as ds:
    print(ds.crs, ds.count, ds.dtypes, ds.shape, ds.block_shapes[:1], ds.compression if hasattr(ds, "compression") else "")
    win = from_bounds(588535, 2325150, 589050, 2325984, ds.transform)
    arr = ds.read(window=win)
    tr = ds.window_transform(win)
print("requests", NREQ[0], arr.shape, [float(arr[i].min()) for i in range(arr.shape[0])], [float(arr[i].max()) for i in range(arr.shape[0])])
np.save(os.path.join(CACHE, "gt_window.npy"), arr)
json.dump({"transform": list(tr)[:6], "shape": arr.shape}, open(os.path.join(CACHE, "gt_window.json"), "w"))
