#!/usr/bin/env python3
"""Serve web/ on 127.0.0.1 and open the browser. No Node needed. Usage: python setup/play.py [--port N] [--no-open]"""
import argparse, mimetypes, os, sys, threading, webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.realpath(os.path.join(ROOT, "web"))
MIME = {".glb": "model/gltf-binary", ".gltf": "model/gltf+json", ".wasm": "application/wasm",
        ".js": "text/javascript", ".mjs": "text/javascript", ".json": "application/json",
        ".hdr": "application/octet-stream", ".exr": "application/octet-stream",
        ".ktx2": "image/ktx2", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".html": "text/html; charset=utf-8", ".css": "text/css", ".svg": "image/svg+xml"}


class Handler(SimpleHTTPRequestHandler):
    def translate_path(self, path):
        # resolve then require root + sep, so ../ and symlinks cannot leave web/
        rel = unquote(urlsplit(path).path).lstrip("/")
        full = os.path.realpath(os.path.join(WEB, *[p for p in rel.replace("\\", "/").split("/") if p]))
        if full != WEB and not full.startswith(WEB + os.sep):
            return os.path.join(WEB, "__forbidden__")
        return full

    def guess_type(self, path):
        return MIME.get(os.path.splitext(path)[1].lower()) or mimetypes.guess_type(path)[0] or "application/octet-stream"

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    def log_message(self, fmt, *a):
        pass


def make_server(start=8765, tries=50):
    for port in range(start, start + tries):
        try:
            return ThreadingHTTPServer(("127.0.0.1", port), Handler)
        except OSError:
            continue
    raise SystemExit("no free port found")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(os.path.join(WEB, "index.html")):
        raise SystemExit("web/index.html not found")
    srv = make_server(a.port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/"
    print("Game at " + url + "  (Ctrl+C to stop)", flush=True)
    if not a.no_open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
