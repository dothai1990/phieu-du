// Region builder views for the start screen (startscreen.js owns the flow): the live progress of a build job (steps, bar + ETA,
// tile map, short status, "Chi tiết" log box, summary when done) and the "Các vùng đã dựng" page (list, rebuild old parts, delete).
// Data: GET /api/build -> job.progress (CLI contract in pipeline/makeregion/README.md), GET /api/manage -> regions + job.

export function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
export function btn(text, cls, on) { const b = el('button', cls, text); b.type = 'button'; b.addEventListener('click', on); return b; }
export const nf = (v, d = 0) => Number(v).toLocaleString('vi-VN', { maximumFractionDigits: d });

export function fmtTime(s) {
  if (!Number.isFinite(s) || s < 0) return '—';
  if (s < 60) return 'dưới 1 phút';
  const m = Math.round(s / 60);
  return m < 60 ? `${m} phút` : `${Math.floor(m / 60)} giờ${m % 60 ? ` ${m % 60} phút` : ''}`;
}
const fmtSec = (s) => (!Number.isFinite(s) ? '' : s < 60 ? `${Math.max(1, Math.round(s))} giây` : fmtTime(s));
function startedMs(v) {
  if (typeof v === 'number') return v < 1e12 ? v * 1000 : v;
  const t = Date.parse(v);
  return Number.isFinite(t) ? t : null;
}
function fmtDate(iso) {
  const t = Date.parse(iso);
  return Number.isFinite(t) ? new Date(t).toLocaleDateString('vi-VN') : '—';
}

const TILE_VI = { wait: 'Chờ', download: 'Đang tải', build: 'Đang dựng', check: 'Đang kiểm tra', done: 'Xong', fail: 'Lỗi', shared: 'Dùng chung' };
let detailsOpen = false;

// Small grid of the region's tiles ("x_y" keys), coloured by state, with a legend of the states present.
function tileMap(tiles) {
  const pts = (tiles || []).map((t) => { const [x, y] = String(t.k).split('_').map(Number); return { x, y, s: t.s }; })
    .filter((t) => Number.isFinite(t.x) && Number.isFinite(t.y));
  if (!pts.length) return null;
  const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y);
  const x0 = Math.min(...xs), y0 = Math.min(...ys), w = Math.max(...xs) - x0 + 1, h = Math.max(...ys) - y0 + 1;
  const box = el('div', 'btiles');
  const grid = el('div', 'bgrid');
  const cell = Math.max(10, Math.min(30, Math.floor(200 / Math.max(w, h))));
  grid.style.gridTemplateColumns = `repeat(${w}, ${cell}px)`;
  grid.style.gridAutoRows = `${cell}px`;
  for (const p of pts) {
    const c = el('i', 't-' + (TILE_VI[p.s] ? p.s : 'wait'));
    c.style.gridColumn = String(p.x - x0 + 1); c.style.gridRow = String(p.y - y0 + 1);
    c.title = TILE_VI[p.s] || '';
    grid.append(c);
  }
  const leg = el('div', 'blegend');
  for (const s of Object.keys(TILE_VI)) {
    const n = pts.filter((p) => p.s === s).length;
    if (!n) continue;
    const it = el('span'); it.append(el('i', 't-' + s), document.createTextNode(`${TILE_VI[s]} ${n}`)); leg.append(it);
  }
  box.append(grid, leg);
  return box;
}

function stepList(p) {
  const ol = el('ol', 'wsteps');
  (p.steps || []).forEach((s, i) => {
    const st = s.state || (i < (p.stepIndex ?? 0) ? 'done' : i === p.stepIndex ? 'running' : 'pending');
    const li = el('li', 's-' + st + (st === 'running' && p.waiting ? ' s-wait' : ''));
    li.append(el('span', null, s.title_vi || '—'));
    if (st === 'done' && Number.isFinite(s.sec) && s.sec >= 1) li.append(el('span', 'bsec', fmtSec(s.sec)));
    ol.append(li);
  });
  return ol;
}

function logBox(p) {
  const lines = [...(p.logLines || [])];
  for (const l of p.logTail || []) if (l && !lines.some((x) => x.endsWith(l))) lines.push(l);
  if (!lines.length) return null;
  const d = el('details', 'blog');
  d.open = detailsOpen;
  d.addEventListener('toggle', () => { detailsOpen = d.open; });
  d.append(el('summary', null, 'Chi tiết'), el('pre', null, lines.slice(-20).join('\n')));
  return d;
}

function summaryBox(sum) {
  if (!sum) return null;
  const dl = el('dl', 'bsum');
  const row = (k, v) => { if (v == null || v === '' || (Array.isArray(v) && !v.length)) return; dl.append(el('dt', null, k));
    const dd = el('dd'); if (Array.isArray(v)) v.forEach((x) => dd.append(el('span', null, x))); else dd.textContent = v; dl.append(dd); };
  row('Thời gian', fmtTime(sum.sec));
  row('Dung lượng', Number.isFinite(sum.mb) ? `${nf(sum.mb, 1)} MB` : null);
  row('Số ô', Number.isFinite(sum.tiles) ? nf(sum.tiles) + (sum.shared ? ` · ${nf(sum.shared)} ô dùng chung` : '') : null);
  row('Nguồn', sum.credits);
  row('Còn thiếu', sum.missing_vi);
  return dl;
}

// Inline "are you sure" (no browser dialog): replaces `holder` content until the user answers.
export function askInline(holder, question, yes, onYes, restore) {
  holder.replaceChildren(el('span', 'bask', question), btn(yes, 'primary small', onYes), btn('Thôi', 'link', restore));
}

// Progress of one job. h: {onCancel, onRetry, onPlay, onBack}. Returns the job state.
export function drawProgress(box, job, h) {
  const p = job.progress || {};
  const state = p.state || 'running';
  box.replaceChildren();
  const line = state === 'done' ? 'Đã dựng xong' : state === 'cancelled' ? 'Đã dừng'
    : state === 'error' ? (p.error_vi || 'Chưa dựng xong, bấm Thử lại để dựng tiếp.') : (p.msg_vi || 'Đang dựng…');
  box.append(el('p', 'wline bstatus' + (state === 'error' ? ' err' : ''), line));
  if (state !== 'done') {
    const pct = Math.max(0, Math.min(100, Number(p.pct) || 0));
    const bar = el('div', 'bar wbar' + (p.waiting ? ' bwait' : '')); const fill = el('i'); fill.style.width = pct + '%'; bar.append(fill);
    box.append(bar);
  }
  if (state === 'running') {
    const t0 = startedMs(p.startedAt ?? job.startedAt);
    const parts = [`${Math.round(Number(p.pct) || 0)}%`];
    if (t0) parts.push('đã chạy ' + fmtTime((Date.now() - t0) / 1000));
    if (Number.isFinite(p.etaS) && !p.waiting) parts.push('còn khoảng ' + fmtTime(p.etaS));
    box.append(el('p', 'wline dim', parts.join(' · ')));
  }
  const body = el('div', 'bbody');
  if (state === 'done') { const s = summaryBox(p.summary); if (s) body.append(s); }
  else if (Array.isArray(p.steps) && p.steps.length) body.append(stepList(p));
  const tm = tileMap(p.tiles);
  if (tm) body.append(tm);
  if (body.childNodes.length) box.append(body);
  const lb = logBox(p);
  if (lb) box.append(lb);
  const acts = el('div', 'wacts');
  if (state === 'running') {
    const stop = () => askInline(acts, 'Dừng dựng?', 'Dừng', h.onCancel, () => { acts.replaceChildren(btn('Dừng', 'link', stop), btn('Quay lại', 'link', h.onBack)); });
    acts.append(btn('Dừng', 'link', stop), btn('Quay lại', 'link', h.onBack));
  } else if (state === 'done') {
    acts.append(btn('Vào chơi', 'primary', h.onPlay), btn('Quay lại', 'link', h.onBack));
  } else {
    if (job.request) acts.append(btn(state === 'cancelled' ? 'Dựng tiếp' : 'Thử lại', 'primary', h.onRetry));
    acts.append(btn('Quay lại', 'link', h.onBack));
  }
  box.append(acts);
  return state;
}

// "Các vùng đã dựng". data = GET /api/manage. h: {onPlay(id), onWatch(), onRebuild(row, confirmHome), onDelete(row, confirmHome), onBack}
export function drawManage(box, data, h) {
  box.replaceChildren();
  const job = data.job;
  if (job) {
    const p = job.progress || {};
    const st = p.state || 'running';
    const card = el('div', 'bjob');
    const txt = st === 'done' ? 'Đã dựng xong' : st === 'cancelled' ? 'Đã dừng' : st === 'error' ? (p.error_vi || 'Có lỗi') : (p.msg_vi || 'Đang dựng…');
    const head = el('div', 'bjobhead');
    head.append(el('span', 'wname', job.name || '—'), btn('Xem', 'link', h.onWatch));
    card.append(head, el('p', 'wline dim' + (st === 'error' ? ' err' : ''), txt));
    if (st === 'running') { const bar = el('div', 'bar wbar'); const f = el('i'); f.style.width = (Number(p.pct) || 0) + '%'; bar.append(f); card.append(bar); }
    box.append(card);
  }
  const list = el('div', 'bregions');
  const busy = !!job?.running;
  for (const r of data.regions || []) {
    const row = el('div', 'bregion');
    const info = el('div', 'binfo');
    info.append(el('span', 'wname', r.name || r.id));
    const meta = [`${nf(r.tiles)} ô`];
    if (r.bytes) meta.push(`${nf(r.bytes / 1e6)} MB`);
    if (r.builtAt) meta.push('dựng ngày ' + fmtDate(r.builtAt));
    info.append(el('span', 'wsub', meta.join(' · ')));
    const stale = (r.stale || []).length > 0;
    if (!r.live) info.append(el('span', 'wtag', 'Dựng dở'));
    else if (stale) info.append(el('span', 'wtag', 'Có phần cũ'));
    const acts = el('div', 'bacts');
    const reset = () => {
      acts.replaceChildren();
      if (r.playable) acts.append(btn('Vào', 'primary small', () => h.onPlay(r.id)));
      if (stale) {
        const b = btn(r.live ? 'Dựng lại phần cũ' : 'Dựng tiếp', 'link', () => {
          if (r.home) askInline(acts, `Vùng này lớn, dựng lại mất vài giờ. Vẫn dựng?`, 'Dựng', () => h.onRebuild(r, true), reset);
          else h.onRebuild(r, false);
        });
        b.disabled = busy;
        acts.append(b);
      }
      const del = btn('Xóa', 'link', () => askInline(acts, `Xóa vùng ${r.name || r.id}?`, 'Xóa', () => {
        if (r.home) askInline(acts, 'Đây là vùng chính. Xóa thật?', 'Xóa hẳn', () => h.onDelete(r, true), reset);
        else h.onDelete(r, false);
      }, reset));
      del.disabled = busy;
      acts.append(del);
    };
    reset();
    row.append(info, acts);
    list.append(row);
  }
  if (!(data.regions || []).length) list.append(el('p', 'wline dim', '—'));
  box.append(list);
  const back = el('div', 'wacts');
  back.append(btn('Quay lại', 'link', h.onBack));
  box.append(back);
}
