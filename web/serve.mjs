// Tiny static server for local play. Usage: node serve.mjs [port]   (default 8765, or env PORT)
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';

const root = path.dirname(fileURLToPath(import.meta.url));
const port = Number(process.argv[2] || process.env.PORT || 8765);
const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8', '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json', '.wasm': 'application/wasm', '.ktx2': 'image/ktx2', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.map': 'application/json',
};

// D29 start screen API: every /api/* request goes to the shared Python helper (setup/regionapi.py: Host/Origin = this machine,
// one build job at a time, job state in data/work/jobs/). No shell; the request travels as JSON on stdin.
const PY = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
const API_HELPER = path.join(root, '..', 'setup', 'regionapi.py');
function api(req, res) {
  const chunks = [];
  let size = 0;
  req.on('data', (c) => { size += c.length; if (size <= 8193) chunks.push(c); });
  req.on('end', () => {
    const env = { method: req.method, path: req.url, port: server.address().port,
      headers: { host: req.headers.host || '', origin: req.headers.origin || '', 'content-type': req.headers['content-type'] || '' },
      body: Buffer.concat(chunks).toString('utf8') };
    const child = spawn(PY, [API_HELPER, 'api'], { cwd: path.join(root, '..'), windowsHide: true, env: { ...process.env, PYTHONIOENCODING: 'utf-8' } });
    const out = [];
    let done = false;
    const reply = (status, obj) => {
      if (done) return; done = true;
      const data = Buffer.from(JSON.stringify(obj));
      res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Content-Length': data.length, 'Cache-Control': 'no-store' }).end(data);
    };
    const timer = setTimeout(() => { child.kill(); reply(504, { error_vi: 'Chưa kết nối được, thử lại sau.' }); }, 320000); // delete may take a few minutes (rewrites the manifest)
    child.stdout.on('data', (c) => out.push(c));
    child.stderr.on('data', (c) => process.stderr.write(c));
    child.on('error', () => { clearTimeout(timer); reply(503, { error_vi: 'Chưa kết nối được, thử lại sau.' }); });
    child.on('close', () => {
      clearTimeout(timer);
      try { const r = JSON.parse(Buffer.concat(out).toString('utf8')); reply(r.status || 500, r.body || {}); }
      catch { reply(500, { error_vi: 'Chưa kết nối được, thử lại sau.' }); }
    });
    child.stdin.end(JSON.stringify(env));
  });
}

const server = http.createServer((req, res) => {
  if (req.url.startsWith('/api/')) { api(req, res); return; }
  let rel;
  try { rel = decodeURIComponent(new URL(req.url, 'http://x').pathname); } catch { res.writeHead(400).end(); return; }
  if (rel.endsWith('/')) rel += 'index.html';
  const file = path.normalize(path.join(root, rel));
  if (file !== root && !file.startsWith(root + path.sep)) { res.writeHead(403).end(); return; }
  fs.stat(file, (err, st) => {
    if (err || !st.isFile()) { res.writeHead(404, { 'Content-Type': 'text/plain' }).end('Not found'); return; }
    const headers = {
      'Content-Type': MIME[path.extname(file).toLowerCase()] || 'application/octet-stream',
      'Content-Length': st.size,
      'Cache-Control': 'no-cache',
    };
    res.writeHead(200, headers);
    if (req.method === 'HEAD') { res.end(); return; }
    const rs = fs.createReadStream(file);
    rs.on('error', () => res.destroy());
    rs.pipe(res);
  });
});

// Port busy -> try the next ones and print the address actually used.
function listen(p, left) {
  server.once('error', (e) => {
    if (e.code === 'EADDRINUSE' && left > 0) listen(p + 1, left - 1);
    else throw e;
  });
  server.listen(p, '127.0.0.1', () => { server.removeAllListeners('error'); console.log(`http://127.0.0.1:${p}/`); });
}
listen(port, 20);
