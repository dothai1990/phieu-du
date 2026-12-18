"""Download a big file in HTTP Range chunks; resumable (the corporate proxy cuts long transfers)."""
import os, ssl, sys, urllib.request

url, dest = sys.argv[1], sys.argv[2]
CHUNK = 32 * 1024 * 1024
ctx = ssl.create_default_context()  # uses the Windows cert store on Windows

def req(headers):
    r = urllib.request.Request(url, headers={"User-Agent": "hoguom-fetch/1.0", **headers})
    return urllib.request.urlopen(r, context=ctx, timeout=120)

if os.path.exists(dest + ".done"):
    print("already done"); sys.exit(0)
total = int(req({"Range": "bytes=0-0"}).headers["Content-Range"].split("/")[1])
part = dest + ".part"
have = os.path.getsize(part) if os.path.exists(part) else 0
with open(part, "ab") as f:
    while have < total:
        end = min(have + CHUNK, total) - 1
        for attempt in range(5):
            try:
                r = req({"Range": f"bytes={have}-{end}"})
                # a proxy may answer 200 + full body: appending that would corrupt the file
                cr = r.headers.get("Content-Range", "")
                if r.status != 206 or not cr.startswith(f"bytes {have}-{end}/"):
                    raise IOError("bad range reply: %s %r" % (r.status, cr))
                data = r.read()
                if len(data) != end - have + 1:
                    raise IOError("short chunk: %d != %d" % (len(data), end - have + 1))
                break
            except Exception as e:
                print("retry", attempt, e)
        else:
            sys.exit("failed at %d" % have)
        f.write(data); f.flush(); have += len(data)
        print(f"{have/1e6:.0f}/{total/1e6:.0f} MB", flush=True)
if os.path.getsize(part) != total:
    sys.exit("size mismatch: %d != %d (delete %s and rerun)" % (os.path.getsize(part), total, part))
os.replace(part, dest)
open(dest + ".done", "w").close()
print("done", total)
