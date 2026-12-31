// Place notice + photo gallery (D32). The notice is a small tap target at the top; P or a tap opens the gallery.
// While open: the game holds (main.js checks `open`), Esc / Đóng closes, arrows / swipe move. Images load only when shown (lazy).
// Text rules (skill tu-ngu-giao-dien): short words, no extra notes.
const KEY_HINT = 'P';
// 2026-12-29: ?galesc=0 = old behaviour (Esc in the gallery also leaves fullscreen; every key is swallowed).
const GAL_FIX = (() => { try { return new URLSearchParams(location.search).get('galesc') !== '0'; } catch (e) { return true; } })();

export class Gallery {
  constructor(places) {
    this.places = places;
    this.open = false;
    this.place = null;
    this.i = 0;
    this.onOpen = null; this.onClose = null; // (void) => void, main.js: release / retake the pointer
    this._build();
    window.addEventListener('keydown', (e) => this._key(e), true); // capture: runs before input.js while open
  }

  _el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

  _build() {
    this.hint = this._el('button', 'plhint');
    this.hint.type = 'button';
    this.hint.hidden = true;
    this.hintName = this._el('b'); this.hintKey = this._el('span', null, `Xem ảnh (${KEY_HINT})`);
    this.hint.append(this.hintName, this.hintKey);
    this.hint.addEventListener('click', () => this.show());
    document.body.appendChild(this.hint);

    const g = this.root = this._el('div', 'gal');
    g.hidden = true;
    this.img = this._el('img', 'galimg'); this.img.alt = ''; this.img.draggable = false;
    this.title = this._el('div', 'galtitle');
    this.count = this._el('div', 'galcount');
    this.credit = this._el('div', 'galcredit');
    this.btnClose = this._el('button', 'galclose', 'Đóng'); this.btnClose.type = 'button';
    this.btnPrev = this._el('button', 'galnav prev', '‹'); this.btnPrev.type = 'button'; this.btnPrev.setAttribute('aria-label', 'Trước');
    this.btnNext = this._el('button', 'galnav next', '›'); this.btnNext.type = 'button'; this.btnNext.setAttribute('aria-label', 'Sau');
    g.append(this.img, this.title, this.count, this.credit, this.btnClose, this.btnPrev, this.btnNext);
    document.body.appendChild(g);
    this.btnClose.addEventListener('click', () => this.close());
    this.btnPrev.addEventListener('click', () => this.go(-1));
    this.btnNext.addEventListener('click', () => this.go(1));
    g.addEventListener('click', (e) => { if (e.target === g) this.close(); });
    let sx = null;
    g.addEventListener('pointerdown', (e) => { sx = e.clientX; });
    g.addEventListener('pointerup', (e) => {
      if (sx != null && Math.abs(e.clientX - sx) > 50) this.go(e.clientX < sx ? 1 : -1);
      sx = null;
    });
  }

  // the notice: name of the place the bird is at, or hidden
  setNear(place) {
    this.hint.hidden = !place || this.open;
    if (place) { this.hintName.textContent = place.name; this.hintKey.hidden = !place.photos?.length; }
    this._near = place;
  }

  show(place = this._near) {
    if (this.open || !place?.photos?.length) return false;
    this.open = true; this.place = place; this.i = 0;
    this.root.hidden = false; this.hint.hidden = true;
    this.title.textContent = place.name;
    this._render();
    this._escLock(true);
    this.onOpen?.();
    return true;
  }

  close() {
    if (!this.open) return;
    this.open = false;
    this.root.hidden = true;
    this.img.removeAttribute('src');
    this.hint.hidden = !this._near;
    this._escLock(false);
    this.onClose?.();
  }

  // In fullscreen (Chromium) hand Esc to the page while the gallery is open: a short Esc closes the gallery and the browser stays fullscreen
  // (holding Esc still leaves it). leaveguard.js keeps KeyW locked the rest of the time, so close() puts that lock back.
  _escLock(on) {
    const kb = navigator.keyboard;
    if (!GAL_FIX || !kb?.lock || !document.fullscreenElement) return;
    kb.lock(on ? ['KeyW', 'Escape'] : ['KeyW']).catch(() => {});
  }

  go(d) {
    const n = this.place.photos.length;
    if (n < 2) return;
    this.i = (this.i + d + n) % n;
    this._render();
  }

  _render() {
    const ph = this.place.photos[this.i], n = this.place.photos.length;
    this.img.src = this.places.photoUrl(this.place, ph); // only the shown photo loads
    this.count.textContent = `${this.i + 1}/${n}`;
    this.count.hidden = n < 2;
    this.btnPrev.hidden = this.btnNext.hidden = n < 2;
    this.credit.textContent = '';
    const a = this._el('a', null, `Ảnh: ${ph.author} · ${ph.licence}`);
    a.href = ph.sourceUrl || '#'; a.target = '_blank'; a.rel = 'noopener noreferrer';
    this.credit.appendChild(a);
    if (n > 1) { const nx = new Image(); nx.src = this.places.photoUrl(this.place, this.place.photos[(this.i + 1) % n]); } // warm the next one
  }

  _key(e) {
    if (!this.open) return;
    if (GAL_FIX) {
      if (e.ctrlKey || e.metaKey || e.altKey || /^F\d+$/.test(e.code)) return; // browser keys (F5, F12, Ctrl+R ...) are not ours
      if (e.repeat) { e.preventDefault(); e.stopPropagation(); return; }       // holding P must not close what it just opened
    }
    if (e.code === 'Escape' || e.code === 'KeyP') this.close();
    else if (e.code === 'ArrowRight' || e.code === 'KeyD') this.go(1);
    else if (e.code === 'ArrowLeft' || e.code === 'KeyA') this.go(-1);
    e.preventDefault(); e.stopPropagation(); // no flight input while open
  }
}
