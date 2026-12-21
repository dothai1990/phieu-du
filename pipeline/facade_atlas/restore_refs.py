"""Re-download the local-only Commons photos listed in data/raw/facade_refs/refs.json (photos are git-ignored; only refs.json is tracked).
For each ref whose file is missing: download r["url"] (2000 px thumb), >= 2.2 s between requests, backoff on 429/5xx, atomic write (tmp + replace).
Resumable: re-run to fetch only what is still missing.  python -I pipeline/facade_atlas/restore_refs.py"""
import json, os, ssl, sys, time, urllib.request, urllib.error
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "data", "raw", "facade_refs")
CTX = ssl.create_default_context()
UA = "hoguom3d-facade-atlas/1.1 (non-commercial game research; Commons reader)"
GAP = 2.2


def fetch(u):
    for i in range(7):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=CTX, timeout=90).read()
        except urllib.error.HTTPError as e:
            w = 30 * (2 ** i) if e.code in (429, 503) else 10 * (i + 1)
            print("  http", e.code, "wait", w, flush=True); time.sleep(w)
        except Exception as e:
            print("  retry", i, str(e)[:60], flush=True); time.sleep(15 * (i + 1))
    return None


def main():
    refs = json.load(open(os.path.join(OUT, "refs.json"), encoding="utf8"))
    miss = [r for r in refs if not os.path.exists(os.path.join(OUT, r["file"]))]
    print("refs", len(refs), "missing", len(miss), flush=True)
    bad = 0
    for k, r in enumerate(miss):
        if not r.get("url"):
            print("no url", r["file"]); bad += 1; continue
        data = fetch(r["url"])
        if not data or len(data) < 30000:
            print("FAILED", r["file"]); bad += 1
        else:
            dst = os.path.join(OUT, r["file"]); tmp = dst + ".tmp"
            open(tmp, "wb").write(data); os.replace(tmp, dst)
            print(k + 1, "/", len(miss), r["file"], len(data) // 1024, "KB", flush=True)
        time.sleep(GAP)
    print("done, still missing", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
