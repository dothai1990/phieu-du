// D29 "Đi đâu?" start screen: shown before the world loads. Built regions (manifest) load at once; with the local server
// (web/serve.mjs or setup/play.py -> setup/regionapi.py) a search box resolves any place name, asks a few questions and starts a build,
// whose progress survives a page reload (GET /api/build reattaches). Static host / PWA: no /api -> only the built regions show.
// ?fakebuild=1 = canned resolve/estimate + a simulated job on the server (tests the UI without the real CLI).
const ASSETS = new URL('../assets/', import.meta.url);
const API = new URL('../api/', import.meta.url);
const SEEN_KEY = 'phieudu.jobSeen';
const SIZES = [{ km: 1, label: 'Nhỏ' }, { km: 2, label: 'Vừa' }, { km: 3, label: 'Lớn' }];
const SOURCES = { osm: 'bản đồ', google_heights: 'chiều cao nhà', gba: 'khối nhà', overture: 'địa điểm' };
const ERR = 'Chưa kết nối được. Bạn thử lại sau nhé.';
const POLL_MS = 1500;

const $ = (id) => document.getElementById(id);
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
function btn(text, cls, on) { const b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', on); return b; }
function readSaved(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function writeSaved(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const nf = (v, d = 0) => Number(v).toLocaleString('vi-VN', { maximumFractionDigits: d });

function fmtTime(s) {
  if (!Number.isFinite(s) || s < 0) return '—';
  if (s < 60) return 'dưới 1 phút';
  const m = Math.round(s / 60);
  return m < 60 ? `${m} phút` : `${Math.floor(m / 60)} giờ${m % 60 ? ` ${m % 60} phút` : ''}`;
}
function startedMs(v) {
  if (typeof v === 'number') return v < 1e12 ? v * 1000 : v;
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
}

// URL switches that go straight into the game (tests, a region picked in the menu, the v1 city).
export function skipStart(params) {
  return ['autostart', 'selftest', 'region', 'regionUrl'].some((k) => params.has(k)) || params.get('stream') === '0';
}

// "Đi nơi khác" in the menu: back to this screen (the region is only kept in the URL after a menu switch).
export function wireWhereLink() {
  const b = $('btnWhere');
  if (!b) return;
  b.addEventListener('click', () => {
    const u = new URL(location.href);
    for (const k of ['region', 'spawn', 'regionUrl', 'autostart']) u.searchParams.delete(k);
    location.href = u.href;
  });
}

async function getJson(url, opt) {
  const r = await fetch(url, { cache: 'no-store', ...opt });
  let body = null;
  try { body = await r.json(); } catch (e) { /* not json */ }
  return { ok: r.ok, status: r.status, body };
}
const post = (p, data) => getJson(new URL(p, API), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data) });

async function loadRegions() {
  try { // local server first (knows which thumbs exist); else the manifest (static host, PWA)
    const r = await getJson(new URL('regions', API));
    if (r.ok && Array.isArray(r.body?.regions)) return { list: r.body.regions, canBuild: !!r.body.canBuild };
  } catch (e) { /* no server */ }
  try {
    const m = (await getJson(new URL('manifest.json', ASSETS))).body;
    const list = (m?.regions || []).filter((r) => r?.id).map((r) => ({ id: r.id, name: r.name || r.id, tiles: r.tiles, bytes: r.regionBytes, thumb: r.thumb || null }));
    return { list, canBuild: false };
  } catch (e) { return { list: [], canBuild: false }; }
}

// Resolves with the region id to load, or null (no regions at all: the caller keeps its old path).
export async function chooseStart(params) {
  const fake = params.has('fakebuild');
  let { list, canBuild } = await loadRegions();
  if (!list.length && !canBuild) return null;
  const root = $('where'), start = $('start');
  const panes = { pick: $('wPick'), ask: $('wAsk'), build: $('wBuild') };
  const title = root.querySelector('h1');
  start.hidden = true; root.hidden = false;

  return new Promise((resolve) => {
    let pollOn = false;
    const go = (id) => { pollOn = false; writeSaved('phieudu.region', id); root.hidden = true; start.hidden = false; resolve(id); };
    const show = (name, heading = 'Bạn muốn đến đâu?') => { for (const k in panes) panes[k].hidden = k !== name; title.textContent = heading; };
    const msg = (text, err) => { const m = $('wMsg'); m.textContent = text || ''; m.hidden = !text; m.classList.toggle('err', !!err); };

    // ---- built regions + search
    function renderList() {
      // Regions of one city share a coordinate frame (fly from one into the next later), so they sit together under the city name.
      // Group key: server `frame` (region.json origin) > manifest `city` > the name part before " · ".
      const box = $('wList');
      box.replaceChildren();
      const saved = readSaved('phieudu.region');
      const groups = new Map();
      for (const r of list) {
        const city = r.city || (String(r.name).includes(' · ') ? String(r.name).split(' · ')[0] : '');
        const key = r.frame || city || r.id;
        if (!groups.has(key)) groups.set(key, { city, items: [] });
        groups.get(key).items.push(r);
      }
      const sorted = [...groups.values()].sort((a, b) => b.items.some((r) => r.id === saved) - a.items.some((r) => r.id === saved));
      for (const g of sorted) {
        const sec = el('div', 'wgroup');
        if (g.city) sec.append(el('p', 'wcity', g.city));
        const grid = el('div', 'wcards');
        for (const r of g.items) grid.append(card(r, g.city));
        sec.append(grid);
        box.append(sec);
      }
      box.hidden = !list.length;
    }
    function card(r, city) {
        const c = btn('', 'wcard', () => go(r.id));
        const th = el('span', 'wthumb');
        if (r.thumb) th.style.backgroundImage = `url("${new URL(r.thumb, ASSETS).href}")`;
        else th.textContent = (r.name || r.id).trim().charAt(0).toUpperCase();
        const meta = [];
        if (r.tiles) meta.push(`${nf(r.tiles * 0.04, 1)} km²`);
        if (r.bytes) meta.push(`${nf(r.bytes / 1e6)} MB`);
        const name = city && String(r.name).startsWith(city + ' · ') ? String(r.name).slice(city.length + 3) : r.name;
        c.append(th, el('span', 'wname', name), el('span', 'wsub', meta.join(' · ') || '—'));
        return c;
    }
    renderList();
    $('wSearch').hidden = !canBuild;
    $('wSearch').onsubmit = async (ev) => {
      ev.preventDefault();
      const q = $('wQ').value.trim();
      if (!q) { $('wQ').focus(); return; }
      msg('Đang tìm…');
      let r;
      try { r = await post('resolve', { q, fake }); } catch (e) { msg(ERR, true); return; }
      if (!r.ok) { msg(r.body?.error_vi || ERR, true); return; }
      const cands = (r.body?.candidates || []).filter((c) => Number.isFinite(c.lat) && Number.isFinite(c.lon));
      if (!cands.length) { msg('Chưa tìm thấy nơi này. Bạn thử gõ tên khác nhé.', true); return; }
      msg('');
      ask(cands);
    };

    // ---- confirm questions for a search result
    function ask(cands) {
      const box = panes.ask;
      let pick = 0, size = SIZES[1].km, estSeq = 0;
      const draw = () => {
        box.replaceChildren();
        const c = cands[pick];
        if (cands.length > 1) {
          box.append(el('p', 'wq', 'Bạn muốn đến nơi nào?'));
          const ul = el('div', 'wopts');
          cands.forEach((o, i) => {
            const b = btn('', 'wopt' + (i === pick ? ' on' : ''), () => { if (pick !== i) { pick = i; draw(); } });
            b.append(el('span', null, o.label));
            if (o.existing_region_id) b.append(el('span', 'wtag', 'Đã dựng'));
            ul.append(b);
          });
          box.append(ul);
        } else {
          box.append(el('p', 'wplace', c.label));
        }
        const acts = el('div', 'wacts');
        if (c.existing_region_id) {
          if (cands.length === 1) box.append(el('p', 'wline', 'Nơi này đã có sẵn.'));
          acts.append(btn('Vào', 'primary', () => go(c.existing_region_id)));
        } else {
          box.append(el('p', 'wq', 'Bạn muốn dựng rộng chừng nào?'));
          const seg = el('div', 'seg');
          for (const s of SIZES) seg.append(btn(`${s.label} · ${s.km} km`, s.km === size ? 'on' : '', () => { if (size !== s.km) { size = s.km; draw(); } }));
          box.append(seg);
          const est = el('div', 'west', 'Đang tính…');
          box.append(est);
          const build = btn('Dựng', 'primary', () => startBuild({ lat: c.lat, lon: c.lon, name: c.label, sizeKm: size, fake }));
          build.disabled = true;
          acts.append(build);
          const seq = ++estSeq;
          post('estimate', { lat: c.lat, lon: c.lon, name: c.label, sizeKm: size, fake }).then((r) => {
            if (seq !== estSeq) return;
            est.replaceChildren();
            if (!r.ok || !r.body) { est.append(el('p', 'wline err', r.body?.error_vi || ERR)); return; }
            const e = r.body;
            est.append(el('p', 'wline', `${nf(e.tiles)} ô · khoảng ${fmtTime((e.estMinutes || 0) * 60)} · ${nf(e.estMB)} MB`));
            const have = Object.keys(SOURCES).filter((k) => e.sources?.[k]).map((k) => SOURCES[k]);
            if (have.length) est.append(el('p', 'wline dim', 'Có ' + have.join(', ') + '.'));
            est.append(el('p', 'wline dim', 'Công trình nổi tiếng sẽ chưa có.'));
            build.disabled = false;
          }).catch(() => { if (seq === estSeq) est.replaceChildren(el('p', 'wline err', ERR)); });
        }
        acts.append(btn('Quay lại', 'link', () => { estSeq++; show('pick'); }));
        box.append(acts);
      };
      draw();
      show('ask');
    }

    // ---- build + progress
    async function startBuild(req) {
      let r;
      try { r = await post('build', req); } catch (e) { r = { ok: false }; }
      if (!r.ok && r.status !== 409) { show('pick'); msg(r.body?.error_vi || ERR, true); return; }
      watch(); // 409 = a job already runs: show that one
    }

    function drawJob(job) {
      const p = job.progress || {};
      const box = panes.build;
      box.replaceChildren();
      show('build', job.name || 'Đang dựng');
      const state = p.state || 'running';
      const line = state === 'done' ? 'Đã dựng xong' : state === 'cancelled' ? 'Đã hủy'
        : state === 'error' ? (p.error_vi || 'Chưa dựng xong. Bạn bấm Thử lại nhé.') : (p.msg_vi || 'Đang dựng…');
      box.append(el('p', 'wline' + (state === 'error' ? ' err' : ''), line));
      const pct = Math.max(0, Math.min(100, Number(p.pct) || (state === 'done' ? 100 : 0)));
      const bar = el('div', 'bar wbar'); const fill = el('i'); fill.style.width = pct + '%'; bar.append(fill);
      box.append(bar);
      if (state === 'running') {
        const t0 = startedMs(p.startedAt ?? job.startedAt);
        const parts = [];
        if (t0) parts.push('Đã chạy ' + fmtTime((Date.now() - t0) / 1000));
        if (Number.isFinite(p.etaS)) parts.push('còn khoảng ' + fmtTime(p.etaS));
        box.append(el('p', 'wline dim', parts.join(' · ') || '—'));
      }
      if (Array.isArray(p.steps) && p.steps.length) {
        const ol = el('ol', 'wsteps');
        p.steps.forEach((s, i) => {
          const st = s.state || (i < (p.stepIndex ?? 0) ? 'done' : i === p.stepIndex ? 'running' : 'pending');
          ol.append(el('li', 's-' + st, s.title_vi || s.id || '—'));
        });
        box.append(ol);
      }
      const acts = el('div', 'wacts');
      const seen = () => writeSaved(SEEN_KEY, job.jobId);
      if (state === 'running') {
        acts.append(btn('Hủy', 'link', async () => {
          if (!confirm('Bạn muốn hủy dựng nơi này?')) return;
          try { await post('build/cancel', {}); } catch (e) { /* the next poll shows the state */ }
        }));
      } else if (state === 'done') {
        acts.append(btn('Vào chơi', 'primary', async () => {
          seen();
          const id = p.regionId;
          ({ list } = await loadRegions()); // the CLI rewrote the manifest: the new region is in it now
          if (id) go(id); else { renderList(); show('pick'); }
        }));
      } else {
        if (state === 'error' && job.request) acts.append(btn('Thử lại', 'primary', () => { seen(); startBuild(job.request); }));
        acts.append(btn('Quay lại', 'link', async () => { seen(); ({ list } = await loadRegions()); renderList(); show('pick'); }));
      }
      box.append(acts);
      return state;
    }

    async function watch() {
      if (pollOn) return;
      pollOn = true;
      while (pollOn) {
        let r = null;
        try { r = await getJson(new URL('build', API)); } catch (e) { /* server gone for a moment */ }
        const job = r?.ok ? r.body?.job : null;
        if (!job) { pollOn = false; show('pick'); if (r && !r.ok) msg(ERR, true); return; }
        if (drawJob(job) !== 'running') { pollOn = false; return; }
        await sleep(POLL_MS);
      }
    }

    show('pick');
    if (canBuild) { // reattach: a job still running, or one that ended while nobody watched
      getJson(new URL('build', API)).then((r) => {
        const job = r.ok ? r.body?.job : null;
        if (job && (job.running || job.jobId !== readSaved(SEEN_KEY))) watch();
      }).catch(() => {});
    }
  });
}
