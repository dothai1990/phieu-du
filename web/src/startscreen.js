// D29 "Bạn muốn đến đâu?" start screen: shown before the world loads. Built regions (manifest) load at once; with the local server
// (web/serve.mjs or setup/play.py -> setup/regionapi.py) a search box resolves any place name, asks a few questions and starts a
// real build (python -m pipeline.makeregion), whose progress survives a page reload (GET /api/build reattaches). "Các vùng đã dựng"
// (?manage=1, also from the in-game menu) lists, rebuilds and deletes regions. Views: builder.js.
// Static host / PWA: no /api -> only the built regions show. ?fakebuild=1 = canned resolve/estimate + a simulated job.
import { el, btn, nf, fmtTime, drawProgress, drawManage } from './builder.js';

const ASSETS = new URL('../assets/', import.meta.url);
const API = new URL('../api/', import.meta.url);
const SEEN_KEY = 'phieudu.jobSeen';
const SIZES = [{ km: 0.4, label: 'Nhỏ' }, { km: 0.8, label: 'Vừa' }, { km: 1.2, label: 'Lớn' }]; // tile grid 2x2 / 4x4 / 6x6 (200 m tiles)
const SOURCES = { osm: 'bản đồ', google_heights: 'chiều cao nhà', gba: 'khối nhà', overture: 'địa điểm' };
const ERR = 'Chưa kết nối được, thử lại sau.';
const POLL_MS = 1500;

const $ = (id) => document.getElementById(id);
function readSaved(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function writeSaved(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const has = (v) => v === true || v === 'yes'; // CLI sends "yes"/"no" strings

// URL switches that go straight into the game (tests, a region picked in the menu, the v1 city).
export function skipStart(params) {
  return ['autostart', 'selftest', 'region', 'regionUrl'].some((k) => params.has(k)) || params.get('stream') === '0';
}

function backToStart(extra) {
  const u = new URL(location.href);
  for (const k of ['region', 'spawn', 'regionUrl', 'autostart', 'manage']) u.searchParams.delete(k);
  if (extra) u.searchParams.set(extra, '1');
  location.href = u.href;
}

// Menu links: "Đi nơi khác" -> this screen, "Các vùng đã dựng" -> the management page (only with the local server).
export function wireWhereLink() {
  $('btnWhere')?.addEventListener('click', () => backToStart());
  const links = document.querySelectorAll('button[data-regions]'); // buttons only: the region picker <div class="seg" data-regions> shares the attribute; a click on its buttons must not leave the page (it broke the stream selftest)
  links.forEach((b) => b.addEventListener('click', () => backToStart('manage')));
  if (links.length) getJson(new URL('regions', API)).then((r) => { if (r.ok) links.forEach((b) => { b.hidden = false; }); }).catch(() => {});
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
  const fakeFail = params.has('fakefail');
  let { list, canBuild } = await loadRegions();
  if (!list.length && !canBuild) return null;
  const root = $('where'), start = $('start');
  const panes = { pick: $('wPick'), ask: $('wAsk'), build: $('wBuild'), manage: $('wManage') };
  const title = root.querySelector('h1');
  start.hidden = true; root.hidden = false;

  return new Promise((resolve) => {
    let pollOn = false;
    const go = (id) => { pollOn = false; writeSaved('phieudu.region', id); root.hidden = true; start.hidden = false; resolve(id); };
    const show = (name, heading = 'Bạn muốn đến đâu?') => { for (const k in panes) panes[k].hidden = k !== name; title.textContent = heading; };
    const msg = (text, err) => { const m = $('wMsg'); m.textContent = text || ''; m.hidden = !text; m.classList.toggle('err', !!err); };
    const toPick = async () => { pollOn = false; ({ list } = await loadRegions()); renderList(); msg(''); show('pick'); };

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
    $('wManageLink').hidden = !canBuild;
    $('wManageLink').onclick = () => manage();
    $('wSearch').onsubmit = async (ev) => {
      ev.preventDefault();
      const q = $('wQ').value.trim();
      if (!q) { $('wQ').focus(); return; }
      msg('Đang tìm…');
      let r;
      try { r = await post('resolve', { q, fake }); } catch (e) { msg(ERR, true); return; }
      if (!r.ok) { msg(r.body?.error_vi || ERR, true); return; }
      const cands = (r.body?.candidates || []).filter((c) => Number.isFinite(c.lat) && Number.isFinite(c.lon));
      if (!cands.length) { msg('Không tìm thấy nơi này, thử gõ tên khác.', true); return; }
      msg('');
      ask(cands);
    };

    // ---- confirm questions for a search result: which place, how big, what it costs
    function ask(cands) {
      const box = panes.ask;
      let pick = 0, size = SIZES[0].km, estSeq = 0;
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
            else if (o.resume_region_id) b.append(el('span', 'wtag', 'Dựng dở'));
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
          const resume = c.resume_region_id;
          if (!resume) {
            box.append(el('p', 'wq', 'Bạn muốn dựng rộng chừng nào?'));
            const seg = el('div', 'seg');
            for (const s of SIZES) seg.append(btn(`${s.label} · ${nf(s.km, 1)} km`, s.km === size ? 'on' : '', () => { if (size !== s.km) { size = s.km; draw(); } }));
            box.append(seg);
          }
          const est = el('div', 'west', 'Đang tính…');
          box.append(est);
          const req = { lat: c.lat, lon: c.lon, name: c.label, sizeKm: resume ? null : size, id: resume || null, fake, fakeFail };
          const build = btn(resume ? 'Dựng tiếp' : 'Dựng', 'primary', () => startBuild(req));
          build.disabled = true;
          acts.append(build);
          const seq = ++estSeq;
          post('estimate', req).then((r) => {
            if (seq !== estSeq) return;
            est.replaceChildren();
            if (!r.ok || !r.body) { est.append(el('p', 'wline err', r.body?.error_vi || ERR)); return; }
            const e = r.body;
            const todo = Number.isFinite(e.tilesToBuild) && e.tilesToBuild < e.tiles ? ` · còn ${nf(e.tilesToBuild)} ô` : '';
            est.append(el('p', 'wline', `${nf(e.tiles)} ô${todo} · khoảng ${fmtTime((e.estMinutes || 0) * 60)} · ${nf(e.estMB)} MB`));
            if (e.joinsRegion?.name) est.append(el('p', 'wline dim', `Nối liền với ${e.joinsRegion.name}` + (e.sharedTiles ? `, dùng chung ${nf(e.sharedTiles)} ô` : '')));
            const got = Object.keys(SOURCES).filter((k) => has(e.sources?.[k])).map((k) => SOURCES[k]);
            if (got.length) est.append(el('p', 'wline dim', 'Có ' + got.join(', ') + '.'));
            est.append(el('p', 'wline dim', 'Chưa có công trình nổi bật.'));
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
    async function startBuild(req, path = 'build') {
      let r;
      try { r = await post(path, req); } catch (e) { r = { ok: false }; }
      if (!r.ok && r.status !== 409) { show('pick'); msg(r.body?.error_vi || ERR, true); return; }
      watch(); // 409 = a job already runs: show that one
    }

    function drawJob(job) {
      show('build', job.name || 'Đang dựng');
      const seen = () => writeSaved(SEEN_KEY, job.jobId);
      return drawProgress(panes.build, job, {
        onCancel: async () => { try { await post('build/cancel', {}); } catch (e) { /* the next poll shows the state */ } },
        onRetry: () => { seen(); startBuild(job.request); },
        onPlay: async () => {
          seen();
          const id = job.progress?.regionId;
          ({ list } = await loadRegions()); // the CLI rewrote the manifest: the new region is in it now
          if (id && list.some((r) => r.id === id)) go(id); else toPick();
        },
        onBack: () => { seen(); toPick(); },
      });
    }

    async function watch() {
      if (pollOn) return;
      pollOn = true;
      while (pollOn) {
        let r = null;
        try { r = await getJson(new URL('build', API)); } catch (e) { /* server gone for a moment */ }
        if (!pollOn) return;
        const job = r?.ok ? r.body?.job : null;
        if (!job) { pollOn = false; show('pick'); if (r && !r.ok) msg(ERR, true); return; }
        if (drawJob(job) !== 'running') { pollOn = false; return; }
        await sleep(POLL_MS);
      }
    }

    // ---- "Các vùng đã dựng"
    async function manage() {
      pollOn = false;
      show('manage', 'Các vùng đã dựng');
      const box = panes.manage;
      if (!box.childNodes.length) box.replaceChildren(el('p', 'wline dim', 'Đang tải…'));
      let r;
      try { r = await getJson(new URL('manage', API)); } catch (e) { r = { ok: false }; }
      if (!r.ok) { box.replaceChildren(el('p', 'wline err', r.body?.error_vi || ERR), btn('Quay lại', 'link', toPick)); return; }
      const fail = (res) => { const m = el('p', 'wline err', res.body?.error_vi || ERR); box.prepend(m); };
      drawManage(box, r.body, {
        onPlay: (id) => go(id),
        onWatch: () => watch(),
        onBack: () => { box.replaceChildren(); toPick(); },
        onRebuild: async (row, confirmHome) => {
          let res; try { res = await post('rebuild', { id: row.id, confirmHome, fake }); } catch (e) { res = { ok: false }; }
          if (!res.ok && res.status !== 409) fail(res); else watch();
        },
        onDelete: async (row, confirmHome) => {
          let res; try { res = await post('delete', { id: row.id, confirmHome, fake }); } catch (e) { res = { ok: false }; }
          if (!res.ok) fail(res); else manage();
        },
      });
    }

    show('pick');
    if (canBuild && params.has('manage')) manage();
    else if (canBuild) { // reattach: a job still running, or one that ended while nobody watched
      getJson(new URL('build', API)).then((r) => {
        const job = r.ok ? r.body?.job : null;
        if (job && (job.running || job.jobId !== readSaved(SEEN_KEY))) watch();
      }).catch(() => {});
    }
  });
}
