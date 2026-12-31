// Accidental Ctrl+W (D32): (a) the browser asks "Leave site?" while a flight is in progress; (b) in fullscreen the Keyboard Lock API
// hands Ctrl+W to the page, which ignores it. F toggles fullscreen. Only KeyW is locked, so Esc keeps its normal job.
export class LeaveGuard {
  constructor({ playing }) {
    this.playing = playing; // () => bool: flight started (not the start menu)
    window.addEventListener('beforeunload', (e) => {
      if (!this.playing()) return;
      e.preventDefault();
      e.returnValue = ''; // Chrome shows its own text
    });
    document.addEventListener('fullscreenchange', () => this._sync());
    window.addEventListener('keydown', (e) => {
      if (this.locked && e.ctrlKey && e.code === 'KeyW') { e.preventDefault(); e.stopImmediatePropagation(); }
    }, true);
    this.locked = false;
  }

  toggleFullscreen() {
    try {
      if (document.fullscreenElement) document.exitFullscreen?.();
      else document.documentElement.requestFullscreen?.()?.catch?.(() => {});
    } catch { /* no fullscreen here */ }
  }

  _sync() {
    const kb = navigator.keyboard;
    if (!kb?.lock) return; // Chromium only
    if (document.fullscreenElement) kb.lock(['KeyW']).then(() => { this.locked = true; }).catch(() => {});
    else { kb.unlock?.(); this.locked = false; }
  }
}
