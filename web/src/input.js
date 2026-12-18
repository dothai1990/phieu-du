// Keyboard, mouse look (pointer lock, or drag when lock is unavailable), wheel.
const PREVENT = new Set(['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'ShiftLeft', 'Tab']);

export class Input {
  constructor(canvas) {
    this.canvas = canvas;
    this.keys = new Set();
    this.dx = 0; this.dy = 0; this.wheel = 0;
    this.enabled = false; // game running and not paused
    this.locked = false;
    this.wasLocked = false;
    this.dragging = false;
    this.onKeyPress = null; // (code) => void, fired once per press
    this.onLockLost = null;

    window.addEventListener('keydown', (e) => {
      if (e.repeat) return;
      if (PREVENT.has(e.code) && this.enabled) e.preventDefault();
      this.keys.add(e.code);
      this.onKeyPress?.(e.code);
    });
    window.addEventListener('keyup', (e) => this.keys.delete(e.code));
    window.addEventListener('blur', () => this.keys.clear());
    window.addEventListener('mousemove', (e) => {
      if (!this.enabled || !(this.locked || this.dragging)) return;
      this.dx += e.movementX; this.dy += e.movementY;
    });
    // Click on the canvas while playing but unlocked (e.g. after Esc): take the pointer again
    canvas.addEventListener('mousedown', () => { if (this.enabled && !this.locked) { this.dragging = true; this.lock(); } });
    document.addEventListener('pointerlockerror', () => {});
    window.addEventListener('mouseup', () => { this.dragging = false; });
    window.addEventListener('wheel', (e) => { if (this.enabled) { this.wheel += e.deltaY; e.preventDefault(); } }, { passive: false });
    document.addEventListener('pointerlockchange', () => {
      this.locked = document.pointerLockElement === canvas;
      if (this.locked) this.wasLocked = true;
      else if (this.wasLocked) { this.wasLocked = false; this.onLockLost?.(); }
    });
  }

  // Chrome refuses a new lock for ~1 s after Esc: retry once, quietly. Drag-to-look is the fallback.
  lock(retry = true) {
    try {
      const p = this.canvas.requestPointerLock?.();
      p?.catch?.(() => {
        if (retry) setTimeout(() => { if (this.enabled && !this.locked) this.lock(false); }, 1100);
      });
    } catch { /* drag-to-look fallback */ }
  }

  unlock() { if (document.pointerLockElement) document.exitPointerLock(); }

  down(...codes) { for (const c of codes) if (this.keys.has(c)) return true; return false; }

  consume() {
    const r = { dx: this.dx, dy: this.dy, wheel: this.wheel };
    this.dx = this.dy = this.wheel = 0;
    return r;
  }
}
