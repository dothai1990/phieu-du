// Interior mapping ("fake rooms" behind window glass, like Spider-Man / the UE5 Matrix demo): a box room seen through the glass
// with correct perspective for the view angle. Pure maths, no texture: back / side walls, floor, ceiling, two furniture boxes,
// a picture frame or a door on the back wall, curtains or a blind at a random height, lights on/off, darker by day.
// Used by the far facades (buildingmat.js, photo windows) and by the glass of the near 3D window units (facadeatlas.js,
// interior swatch quads of M_facadeAtlas), so both draw the same kind of room. Cao / Tối đa only: at Thấp no GLSL is injected.
// ?int=0 / ?int=1 overrides the quality gate; ?intdim=<0..1> = day dimming of the rooms (A/B tuning).
import { wantedQuality } from './config.js';

const Q = new URLSearchParams(location.search);
const qnum = (k, d) => (Q.has(k) && Number.isFinite(parseFloat(Q.get(k))) ? parseFloat(Q.get(k)) : d);
// Decided once at page load: the code is compiled only when the start quality is Cao / Tối đa (Thấp and Android stay light).
// A later switch to Thấp turns it off through uInt; a switch from Thấp up needs a reload.
export const INT_ON = Q.has('int') ? Q.get('int') !== '0' : wantedQuality() !== 'low';

export const intU = {
  uInt: { value: 0 },                                   // 1 at Cao / Tối đa (setInteriorQuality)
  uIntDim: { value: qnum('intdim', 0.32) },             // daylight inside the room relative to the facade
  uIS0: { value: [0, 0, 0, 0] }, uIS1: { value: [0, 0, 0, 0] }, uIS2: { value: [0, 0, 0, 0] },   // atlas uv rects: interior_dark | _blind | _panes
};
export function setInteriorQuality(q) { intU.uInt.value = INT_ON && q && q !== 'low' ? 1 : 0; }
// Near units: the interior quad uses one of three swatches of the facade atlas (meta.json "swatches"); their uv rects tell
// the shader which fragments are window glass and where inside the opening they are.
export function setInteriorSwatches(meta) {
  const ids = ['interior_dark', 'interior_blind', 'interior_panes'];
  ids.forEach((id, i) => {
    const s = (meta?.swatches || []).find((w) => w.id === id);
    if (s) intU['uIS' + i].value = [s.u0, s.v0, s.u1, s.v1];
  });
}

const GLSL = /* glsl */`
// ---------------- interior mapping (interior.js)
uniform float uInt, uIntDim; uniform vec4 uIS0, uIS1, uIS2;
float gIntW = 0.0; vec3 gIntEm = vec3(0.0);                       // interior weight of this pixel (glass reflection) + lamp light
vec2 gIQ = vec2(0.0), gIH = vec2(1.0); float gIS = 0.0, gIF = 1.0, gIA = 0.0; vec3 gIV = vec3(0.0, 0.0, 1.0);   // far facade slot
float ih(float s, float k) { return fract(sin(s * 91.3458 + k * 47.853) * 43758.5453); }
// ray / box (slab test) from p0 with inverse direction id: (t enter, t exit), ax = axis of the entry face (0 x, 1 y, 2 z)
vec2 iBox(vec3 p0, vec3 id, vec3 bl, vec3 bh, out float ax) {
  vec3 a = (bl - p0) * id, b = (bh - p0) * id, mn = min(a, b), mx = max(a, b);
  float t0 = max(max(mn.x, mn.y), mn.z);
  ax = mn.x >= t0 ? 0.0 : mn.y >= t0 ? 1.0 : 2.0;
  return vec2(t0, min(min(mx.x, mx.y), mx.z));
}
// q = point on the glass from the opening centre (m, x along the wall, y up), hs = half size of the opening (m),
// d = view ray in the window frame (z into the room), s = window seed 0..1, e = metres per pixel (fades fine patterns),
// lit0 > 0.5: lights likely on (near unit lit swatch), blind0 > 0.5: a blind. Returns the room albedo (dimmed); em = lamp light.
vec3 intRoom(vec2 q, vec2 hs, vec3 d, float s, float e, float lit0, float blind0, out vec3 em) {
  em = vec3(0.0);
  d.z = max(d.z, 0.08); d = normalize(d);
  float fk = 1.0 - smoothstep(0.015, 0.05, e);
  float r1 = ih(s, 1.0), r2 = ih(s, 2.0), r3 = ih(s, 3.0), r4 = ih(s, 4.0), r5 = ih(s, 5.0), r6 = ih(s, 6.0), r7 = ih(s, 7.0), r8 = ih(s, 8.0);
  float Wr = max(2.0 * hs.x + 0.8, mix(2.6, 4.2, r1));
  float xo = (r2 - 0.5) * (Wr - 2.0 * hs.x - 0.4);
  vec3 lo = vec3(xo - 0.5 * Wr, -hs.y - clamp(2.6 - 2.0 * hs.y, 0.05, 1.0), 0.0);
  vec3 hi = vec3(xo + 0.5 * Wr, hs.y + mix(0.25, 0.6, r3), mix(2.8, 5.0, r4));
  vec3 p0 = vec3(q, 0.0);
  vec3 ds = mix(vec3(-1.0), vec3(1.0), step(0.0, d)) * max(abs(d), vec3(1e-4));
  vec3 id = 1.0 / ds;
  vec3 tf = (mix(lo, hi, step(0.0, ds)) - p0) * id;               // exit distance through each pair of faces
  float t = min(min(tf.x, tf.y), tf.z);
  float face = tf.x <= t ? 0.0 : tf.y <= t ? 1.0 : 2.0;           // 0 side wall, 1 floor / ceiling, 2 back wall
  vec3 wallC = r5 < 0.3 ? vec3(0.56, 0.50, 0.40) : r5 < 0.5 ? vec3(0.40, 0.47, 0.38) : r5 < 0.65 ? vec3(0.38, 0.44, 0.50) : r5 < 0.8 ? vec3(0.55, 0.42, 0.37) : vec3(0.62, 0.61, 0.58);
  vec3 h = p0 + d * t;
  vec3 c;
  if (face < 0.5) c = wallC * 0.8;
  else if (face < 1.5) {
    if (d.y < 0.0) {                                               // floor: wood planks, ceramic tiles or terrazzo
      if (r6 < 0.45) { float pk = floor(h.x / 0.14); c = vec3(0.22, 0.12, 0.06) * (1.0 + (0.3 * ih(pk + s * 7.0, 9.0) - 0.15) * fk);
        c *= 1.0 - 0.35 * fk * (1.0 - smoothstep(0.0, 0.08, abs(fract(h.x / 0.14) - 0.5) * 2.0 - 0.9)); }
      else { vec2 g = abs(fract(h.xz / 0.4) - 0.5); c = (r6 < 0.75 ? vec3(0.42, 0.38, 0.33) : vec3(0.30, 0.29, 0.28)) * (1.0 + (0.16 * ih(dot(floor(h.xz / 0.4), vec2(1.0, 57.0)) + s, 3.0) - 0.08) * fk);
        c *= 1.0 - 0.3 * fk * smoothstep(0.46, 0.5, max(g.x, g.y)); }
    } else c = vec3(0.62, 0.61, 0.58) * 0.72;                      // ceiling (lit from below only)
  } else {
    c = wallC * 0.92;                                              // back wall: a picture frame (no text) or an inner door
    if (r7 < 0.5) {
      vec2 pc = vec2(mix(lo.x + 0.6, hi.x - 0.6, r8), lo.y + 1.55), ps = vec2(mix(0.2, 0.32, r3), mix(0.15, 0.24, r1));
      vec2 dq = abs(h.xy - pc) - ps;
      vec3 art = mix(vec3(0.30, 0.22, 0.14), vec3(0.16, 0.24, 0.28), r4) * (0.8 + 0.4 * ih(floor(h.x * 6.0) + floor(h.y * 5.0) * 7.0, s));
      c = max(dq.x, dq.y) < 0.0 ? (max(dq.x, dq.y) > -0.035 ? vec3(0.10, 0.07, 0.05) : art) : c;
    } else if (r7 > 0.72) {
      float dx = mix(lo.x + 0.55, hi.x - 0.55, r8);
      c = (abs(h.x - dx) < 0.43 && h.y < lo.y + 2.05) ? (abs(h.x - dx) > 0.37 || h.y > lo.y + 1.99 ? vec3(0.5, 0.48, 0.44) : vec3(0.17, 0.10, 0.06)) : c;
    }
  }
  vec3 dm = min(h - lo, hi - h);                                   // soft corners where two room faces meet
  float m = face < 0.5 ? min(dm.y, dm.z) : face < 1.5 ? min(dm.x, dm.z) : min(dm.x, dm.y);
  c *= 0.55 + 0.45 * smoothstep(0.0, 0.6, m);
  // furniture: a low box (sofa, table, bed, desk) and a tall one (wardrobe, shelf, fridge) against a side wall
  float ax;
  if (r8 < 0.8) {
    vec3 sa = vec3(mix(1.1, 2.0, ih(s, 11.0)), mix(0.42, 0.85, ih(s, 12.0)), mix(0.55, 0.9, ih(s, 13.0)));
    vec3 ba = vec3(mix(lo.x, hi.x - sa.x, ih(s, 14.0)), lo.y, ih(s, 15.0) < 0.6 ? hi.z - sa.z : mix(1.0, max(hi.z - sa.z - 0.3, 1.0), ih(s, 16.0)));
    vec2 tb = iBox(p0, id, ba, ba + sa, ax);
    if (tb.x < tb.y && tb.x > 0.0 && tb.x < t) {
      t = tb.x; h = p0 + d * t;
      c = (ih(s, 17.0) < 0.5 ? vec3(0.16, 0.10, 0.06) : vec3(0.20, 0.18, 0.17) * (0.6 + 0.8 * ih(s, 18.0))) * (ax < 0.5 ? 0.7 : ax < 1.5 ? 1.15 : 0.9);
      c *= 0.65 + 0.35 * smoothstep(0.0, 0.25, h.y - lo.y);
    }
  }
  if (ih(s, 19.0) < 0.55) {
    vec3 sb = vec3(mix(0.55, 1.0, ih(s, 20.0)), mix(1.6, 2.1, ih(s, 21.0)), mix(0.45, 0.6, ih(s, 22.0)));
    vec3 bb = vec3(ih(s, 23.0) < 0.5 ? lo.x : hi.x - sb.x, lo.y, mix(0.8, max(hi.z - 0.6, 0.8), ih(s, 24.0)));
    vec2 tb = iBox(p0, id, bb, bb + sb, ax);
    if (tb.x < tb.y && tb.x > 0.0 && tb.x < t) {
      t = tb.x; h = p0 + d * t;
      c = (ih(s, 25.0) < 0.6 ? vec3(0.20, 0.12, 0.07) : vec3(0.48, 0.47, 0.44)) * (ax < 0.5 ? 0.7 : ax < 1.5 ? 1.1 : 0.9);
      c *= 1.0 - 0.25 * fk * step(abs(h.x - (bb.x + 0.5 * sb.x)), 0.008) * step(1.5, ax);   // wardrobe door gap (front face)
    }
  }
  // daylight from the window falls off with depth; lamp light when someone is home
  c *= mix(1.0, 0.4, clamp(h.z / hi.z, 0.0, 1.0)) * uIntDim;
  float lit = step(ih(s, 26.0), lit0 > 0.5 ? 0.75 : 0.16);
  vec3 lamp = vec3(xo, hi.y - 0.05, hi.z * 0.5);
  vec3 lc = vec3(1.0, 0.8, 0.55);
  if (lit > 0.5) {
    vec3 dl = h - lamp;
    em = c / max(uIntDim, 0.05) * lc * (0.7 / (1.0 + dot(dl, dl) * 0.5)) * 0.5;
    if (face > 0.5 && face < 1.5 && d.y > 0.0 && t >= tf.y - 1e-3) em += vec3(1.0, 0.9, 0.75) * 1.4 * (1.0 - smoothstep(0.1, 0.16, length(h.xz - lamp.xz)));
  }
  // curtains (drapes partly open) or a blind lowered to a random height, right behind the glass
  float ct = blind0 > 0.5 ? 0.9 : ih(s, 27.0);
  if (ct > 0.66) {
    float yb = mix(-hs.y * 0.7, hs.y, ih(s, 28.0));
    float cov = smoothstep(yb - 0.01, yb + 0.01, q.y);
    vec3 bc = mix(vec3(0.62, 0.58, 0.50), vec3(0.50, 0.52, 0.52), ih(s, 29.0)) * (1.0 - 0.28 * fk * smoothstep(0.7, 0.95, fract(q.y / 0.035)));
    bc *= uIntDim * 1.7;
    c = mix(c, bc, cov); em = mix(em, bc * lc * lit * 0.9, cov);
  } else if (ct > 0.32) {
    float op = ih(s, 30.0) * 0.95, cx = (ih(s, 31.0) - 0.5) * hs.x * 0.3;
    float cov = smoothstep(op * hs.x - 0.02, op * hs.x + 0.02, abs(q.x - cx)) * 0.92;
    float r9 = ih(s, 32.0);
    vec3 cc = r9 < 0.35 ? vec3(0.60, 0.54, 0.42) : r9 < 0.55 ? vec3(0.45, 0.20, 0.17) : r9 < 0.75 ? vec3(0.30, 0.38, 0.46) : vec3(0.66, 0.64, 0.58);
    cc *= (0.78 + 0.22 * mix(1.0, sin(q.x * 38.0 + s * 20.0), fk)) * uIntDim * 1.7;
    c = mix(c, cc, cov); em = mix(em, cc * lc * lit * 1.1, cov);
  }
  return c;
}
// View ray in the wall frame for the far facades: wall coords (u along the wall, v up, metres) with screen derivatives dX / dY.
// Must run in uniform control flow (main body).
vec3 intDirWall(vec3 vp, vec2 dX, vec2 dY) {
  vec3 P = -vp, pX = dFdx(P), pY = dFdy(P);
  vec3 N = normalize(cross(pX, pY)); N *= sign(dot(N, vp) + 1e-9);
  vec3 B = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
  vec3 T = normalize(cross(B, N));
  T *= sign(dot(T, pX) * dX.x + dot(T, pY) * dY.x + 1e-12);        // T points along +u
  vec3 D = normalize(P);
  return vec3(dot(D, T), dot(D, B), -dot(D, N));
}
`;

export const INT_DECL = INT_ON ? GLSL : '';
// buildingmat.js hooks (each empty when the interior code is off)
export const INT_FAR_VIEW = INT_ON ? ' gIV = intDirWall(vViewPosition, gDPX, gDPY);' : '';
// in atWin after cy: glass share of this pixel = inside the cell's glass rect (or the dark-glass guess) and dark in the photo
export const INT_FAR_ATWIN = INT_ON ? `
  { vec2 gI = vec2(cl.x, 1.0 - cl.y); gIA = (r2.y > 0.5 ? step(r1.y, gI.x) * step(gI.x, r1.w) * step(r1.z, gI.y) * step(gI.y, r2.x) : gm) * (1.0 - smoothstep(0.12, 0.32, lum)); }` : '';
// in atRun (window mode) after the photo is mixed in: keep what the room needs
export const INT_FAR_STORE = INT_ON ? `
  gIntW = ph.a * k * gIA; gIQ = q; gIH = hs; gIS = fract(pr * 13.7 + gAs * 0.37 + 0.5); gIF = 1.0 - 0.5 * (1.0 - smoothstep(0.0, 0.16, topD)) - 0.28 * (1.0 - smoothstep(0.0, 0.1, sideD));` : '';
// in atFinish after slot A: draw the room over the glass, fade to the photo with distance (e = metres per pixel)
export const INT_FAR_APPLY = INT_ON ? `
  if (uInt > 0.5 && gIntW > 0.003) {
    float wI = gIntW * (1.0 - smoothstep(0.035, 0.11, gAe));
    if (wI > 0.003) { vec3 emI; vec3 rcI = intRoom(gIQ, gIH, gIV, gIS, gAe, 0.0, 0.0, emI); col = mix(col, rcI * gIF, wI); gEm += emI * wI * gIF; }
    gIntW = wI;
  } else gIntW = 0.0;` : '';

// facadeatlas.js hook after map_fragment of M_facadeAtlas: interior swatch quads of the near window units become rooms.
// The quad's window frame comes from screen derivatives of its uv (exact for a flat affine quad): T / B = metres across / up.
export const INT_NEAR = INT_ON ? `
#ifdef USE_MAP
{ vec2 uvI = vMapUv; vec2 dUx = dFdx(uvI), dUy = dFdy(uvI); vec3 pXI = dFdx(-vViewPosition), pYI = dFdy(-vViewPosition);
  vec4 rI = vec4(0.0); float kI = -1.0;
  if (uInt > 0.5) {
    if (all(greaterThanEqual(uvI, uIS0.xy)) && all(lessThanEqual(uvI, uIS0.zw))) { rI = uIS0; kI = 0.0; }
    else if (all(greaterThanEqual(uvI, uIS1.xy)) && all(lessThanEqual(uvI, uIS1.zw))) { rI = uIS1; kI = 1.0; }
    else if (all(greaterThanEqual(uvI, uIS2.xy)) && all(lessThanEqual(uvI, uIS2.zw))) { rI = uIS2; kI = 2.0; }
  }
  if (kI >= 0.0) {
    vec2 sz = rI.zw - rI.xy;
    vec2 l = vec2((uvI.x - rI.x) / sz.x, (rI.w - uvI.y) / sz.y);
    vec2 dLx = vec2(dUx.x / sz.x, -dUx.y / sz.y), dLy = vec2(dUy.x / sz.x, -dUy.y / sz.y);
    float det = dLx.x * dLy.y - dLx.y * dLy.x;
    float eI = max(length(pXI), length(pYI));
    float wI = (1.0 - smoothstep(0.05, 0.14, eI)) * step(1e-14, abs(det));
    if (wI > 0.0) {
      vec3 T = (pXI * dLy.y - pYI * dLx.y) / det, Bv = (pYI * dLx.x - pXI * dLy.x) / det;
      vec2 sI = vec2(length(T), length(Bv));
      vec3 Tn = T / sI.x, Bn = Bv / sI.y, Nn = normalize(cross(Tn, Bn)); Nn *= sign(dot(Nn, vViewPosition) + 1e-9);
      vec3 D = normalize(-vViewPosition);
      vec3 C = -vViewPosition - T * (l.x - 0.5) - Bv * (l.y - 0.5);
      vec3 Cw = (vec4(C, 0.0) * viewMatrix).xyz + cameraPosition;   // opening centre in world space -> one seed per window
      float sN = fract(sin(dot(floor(Cw * 2.0 + 0.37), vec3(12.9898, 78.233, 37.719))) * 43758.5453);
      vec3 emI;
      vec3 rcI = intRoom((l - 0.5) * sI, 0.5 * sI, vec3(dot(D, Tn), dot(D, Bn), -dot(D, Nn)), sN, eI, kI > 1.5 ? 1.0 : 0.0, kI > 0.5 && kI < 1.5 ? 1.0 : 0.0, emI);
      diffuseColor.rgb = mix(diffuseColor.rgb, rcI, wI);
      gIntW = wI; gIntEm = emI * wI;
    }
  }
}
#endif` : '';
