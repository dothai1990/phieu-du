// Issue classes shared by flybot_page.js (at detection, before the per-tile merge) and flybot.mjs (report, so older tile
// results are re-classed by --report without flying again). Doc: _docs/flybot_kinds.mjs.md

// *_NoCol meshes (facade detail, clutter) never collide by design: flying into them is not a collision bug.
export const noCollider = (mesh) => /_NoCol/.test(mesh || '');

// Re-classes one issue in place (idempotent).
export function classify(i) {
  const mesh = i.mesh || '';
  if ((i.kind === 'pass-through' || i.kind === 'roof-fall-through') && noCollider(mesh)) { i.kind = 'no-collider-by-design'; i.severity = 10; }
  else if (i.kind === 'object-in-road' && /^Bldg_/.test(mesh)) { i.kind = 'road-under-building'; i.severity = Math.round(i.severity * 0.5); } // road width vs footprint
  else if (i.kind === 'object-in-road' && /^(Near|Detail)_/.test(mesh)) { i.kind = 'facade-in-road'; i.severity = Math.round(i.severity * 0.4); } // parts of those buildings
  return i;
}
