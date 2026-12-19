// DOM overlay: start/pause screens, loading bar, key hints, credits, altitude. Texts are Vietnamese UI copy.
const $ = (id) => document.getElementById(id);

export class UI {
  constructor() {
    this.start = $('start'); this.pause = $('pause'); this.hud = $('hud');
    this.hints = $('hints'); this.credits = $('credits');
    this.alt = $('alt'); this.edge = $('edgehint'); this._edgeT = -1e9;
    this.qBtns = [...document.querySelectorAll('[data-quality] button')];
    this.onQuality = null;
    for (const b of this.qBtns) b.addEventListener('click', () => this.onQuality?.(b.dataset.q));
    for (const b of document.querySelectorAll('[data-open]')) b.addEventListener('click', () => this.panel(b.dataset.open, true));
    for (const b of document.querySelectorAll('[data-close]')) b.addEventListener('click', () => this.panel(b.dataset.close, false));
  }

  setProgress(p, text) {
    $('barfill').style.width = `${Math.round(p * 100)}%`;
    $('loadtxt').textContent = text ?? `Đang tải ${Math.round(p * 100)}%`;
  }

  ready(onStart) {
    $('loading').hidden = true;
    const b = $('btnStart');
    b.hidden = false;
    b.onclick = onStart;
  }

  showError(msg) {
    $('loading').hidden = true;
    const e = $('errtxt');
    e.textContent = msg; e.hidden = false;
  }

  // region line under the title; text comes from manifest.json `region` (string, or {name|title})
  setRegion(r) {
    const t = typeof r === 'string' ? r : r?.name ?? r?.title;
    if (t) $('region').textContent = t;
  }

  setQuality(q) { for (const b of this.qBtns) b.classList.toggle('on', b.dataset.q === q); }

  panel(id, show) { const el = $(id); el.hidden = show === undefined ? !el.hidden : !show; }
  panelOpen(id) { return !$(id).hidden; }

  setCredits(list) {
    const ul = $('creditlist');
    ul.textContent = '';
    for (const t of list) { const li = document.createElement('li'); li.textContent = t; ul.appendChild(li); }
  }

  mode(m) { // 'menu' | 'play' | 'pause'
    this.start.hidden = m !== 'menu';
    this.pause.hidden = m !== 'pause';
    this.hud.hidden = m !== 'play';
    if (m === 'play') { this.panel('credits', false); }
  }

  setAlt(m) {
    const v = Math.max(0, Math.round(m));
    if (v === this._alt) return; // touching the DOM every frame forces style work
    this._alt = v;
    this.alt.textContent = String(v);
  }

  // D27: one short line at the flight edge; on while pressing, fades `hold` s after leaving the edge
  setEdge(pressing, now, hold = 1.5) {
    if (pressing) this._edgeT = now;
    const on = now - this._edgeT < hold * 1000;
    if (on === this._edgeOn) return;
    this._edgeOn = on;
    this.edge.style.opacity = on ? '0.85' : '0';
  }
}
