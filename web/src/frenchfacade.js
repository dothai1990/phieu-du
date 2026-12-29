// Style kits that read real (2026-12-24, "nhà quanh hồ đúng thật"): French colonial facade kit + modern Vietnamese shophouse kit,
// painted by the facade shader (buildingmat.js, hook lines marked [facades]). ALU only: no texture sampling, no new atlas site.
// Style codes in _BA.y (low 3 bits = typ): 6 = French kit from reference data, 7 = shophouse kit from reference data
// (pipeline/facadestyle.py shader_typ; geometry keeps typ 2 / 0). They are remapped in main to sty 2 / 0 so every other part
// (weathering, bump, walldetail, glass, interior, wlayout window positions) behaves exactly as for typ 2 / 0.
// ?fkit=0 off (old shader, all strings empty) | 1 data lots only | 2 (default) data lots + every French lot + a share of tube lots
// (?fkittube=0.4) so current assets show the kits before the rebuild.
// Window rectangles of the French kit stay where the old French branch put them (= pipeline/wlayout.py, near window units align):
// the kit only adds pilasters, string courses, surrounds, arched heads + keystones, balustrade and the ground floor.
const Q = new URLSearchParams(typeof location !== 'undefined' ? location.search : '');
const MODE = Q.has('fkit') ? Number(Q.get('fkit')) : 0; // main 2026-12-24: default OFF until the GLSL is verified in a browser (run web/_shots/facades/run.sh, then set back to 2)
export const FK_ON = MODE > 0;
export const fkU = { uFKit: { value: MODE }, uFKitTube: { value: Q.has('fkittube') ? Number(Q.get('fkittube')) : 0.4 } };

// declarations: before facade0 (needs bx/bh2/bn/SRGB/pickCol, gPW/gPWw/gPF/gCB)
export const FR_DECL = !FK_ON ? '' : /* glsl */`
uniform float uFKit, uFKitTube;
float gKit = 0.0;   // 0 none, 1 French (data), 2 shophouse (data), 3 French (all French lots), 4 shophouse (share of tube lots)
vec3 frTone(vec3 wc, float seed) {   // Hanoi French render colours: cream / ochre yellow / pale yellow / warm white
  vec3 p = pickCol(fract(seed * 0.519 + 0.11), SRGB(234, 217, 168), SRGB(227, 190, 110), SRGB(240, 215, 140), SRGB(236, 228, 207));
  return mix(wc, p, 0.72);
}
// ground floor: rusticated render, stone plinth, cornice; arcade (arched bays, dark gallery) or tall shopfronts with transom
vec3 frGround(vec3 wall, float u, float v, float L, float gh, float seed, float e, float bwid, float bxl, float bi, float nb, float arc, out float gl) {
  gl = 0.0;
  vec3 c = wall * 1.05 + 0.02;
  float jy = abs(fract(v / 0.5) - 0.5) * 0.5;
  c *= 1.0 - 0.16 * (1.0 - smoothstep(0.01, 0.025 + e, jy));
  c = mix(c, SRGB(150, 146, 138), step(v, 0.45));
  float cb = step(gh - 0.34, v);
  c = mix(c, wall * 1.14 + 0.04, cb);
  c *= 1.0 - 0.25 * step(gh - 0.42, v) * (1.0 - cb);                  // shadow under the cornice
  float hw = bwid * (arc > 0.5 ? 0.36 : 0.31);
  float top = gh * (arc > 0.5 ? 0.86 : 0.8);
  float yc = top - (arc > 0.5 ? hw : 0.0);
  float rect = bx(vec2(bxl, v - yc * 0.5), vec2(hw, yc * 0.5), e);
  float rr = length(vec2(bxl, v - yc));
  float cap = arc > 0.5 ? (1.0 - smoothstep(hw - e, hw + e, rr)) * step(yc, v) : 0.0;
  float op = max(rect, cap);
  float ring = arc > 0.5 ? clamp((1.0 - smoothstep(hw + 0.16 - e, hw + 0.16 + e, rr)) * step(yc, v) - cap, 0.0, 1.0)
                         : bx(vec2(bxl, v - top - 0.13), vec2(hw + 0.16, 0.12), e);
  c = mix(c, wall * 1.16 + 0.05, ring);
  c = mix(c, wall * 1.2 + 0.06, bx(vec2(bxl, v - top - 0.1), vec2(0.1, 0.17), e) * arc);   // keystone
  vec3 inner;
  if (arc > 0.5) {                                   // arcade gallery: deep shade, shopfront glass at the back
    inner = SRGB(52, 46, 40) * (0.7 + 0.3 * smoothstep(0.0, 2.5, v));
    inner = mix(inner, SRGB(96, 104, 108), bx(vec2(bxl, v - 1.45), vec2(hw * 0.7, 1.0), e) * 0.6);
  } else {
    vec3 fc = fract(seed * 0.29) < 0.5 ? SRGB(48, 64, 52) : SRGB(74, 50, 36);
    inner = mix(SRGB(44, 56, 64), SRGB(118, 138, 150), smoothstep(0.3, top, v) * 0.6);
    float mu = step(abs(bxl), 0.03) + step(abs(v - (top - 0.62)), 0.03) + step(abs(abs(bxl) - hw + 0.04), 0.04) + step(v, 0.35);
    inner = mix(inner, fc, clamp(mu, 0.0, 1.0));
    float door = step(abs(bi - floor(nb * 0.5)), 0.5) * step(v, top - 0.66);
    inner = mix(inner, fc * 1.2 * (0.85 + 0.15 * step(0.5, fract(v * 1.6))), door * step(abs(bxl), hw - 0.08));
    gl = op * (1.0 - door) * (1.0 - clamp(mu, 0.0, 1.0)) * 0.8;
  }
  return mix(c, inner, op);
}
// upper floors, under the windows: string course + drop shadow, pilasters (ends + every 2nd bay line on long fronts)
vec3 frUpper(vec3 col, vec3 wall, float u, float fy, float fh, float L, float seed, float e, float bwid, float nb) {
  vec3 lt = wall * 1.1 + 0.03;
  col = mix(col, lt, step(fy, 0.2) * 0.85);
  col *= 1.0 - 0.2 * step(fh - 0.06, fy);
  float db = abs(fract(u / bwid + 0.5) - 0.5) * bwid;
  float even = step(0.5, 1.0 - mod(floor(u / bwid + 0.5), 2.0));
  float pil = max(step(u, 0.55), step(L - 0.55, u)) + step(3.5, nb) * even * step(db, 0.22) * step(0.6, u) * step(u, L - 0.6);
  pil = clamp(pil, 0.0, 1.0);
  col = mix(col, wall * 1.08 + 0.02, pil);
  float edge = max(step(abs(u - 0.55), 0.05), step(abs(db - 0.22), 0.04) * step(3.5, nb) * even);
  col *= 1.0 - 0.14 * edge;
  return col;
}
// around the (unchanged) window rectangle, painted BEFORE the window so the photo / procedural shutter leaves lie over the
// surround (as on the real walls): moulded surround, arched head + fanlight + keystone or flat hood, sill ledge, apron
float gFrGl = 0.0;
vec3 frPre(vec3 col, vec3 wall, float bxl, float fy, float fi, float ww, float wh, float sill, float seed, float e) {
  gFrGl = 0.0;
  vec3 lt = wall * 1.13 + 0.04;
  float hw = ww * 0.5, cy = sill + wh * 0.5, tp = sill + wh;
  vec2 q = vec2(bxl, fy - cy);
  float sur = clamp(bx(q, vec2(hw + 0.13, wh * 0.5 + 0.13), e) - bx(q, vec2(hw, wh * 0.5), e), 0.0, 1.0) * step(fy, tp);
  col = mix(col, lt, sur);
  float arched = step(fract(seed * 0.433), 0.45) + step(fi, 0.5) * step(fract(seed * 0.433), 0.7);
  float ry = 0.55 * hw;
  vec2 d = vec2(bxl / hw, (fy - tp) / ry);
  float cap = (1.0 - smoothstep(1.0 - e / hw, 1.0 + e / hw, length(d))) * step(tp, fy) * step(0.5, arched);
  float d2 = length(vec2(bxl / (hw + 0.13), (fy - tp) / (ry + 0.13)));
  float rng = clamp((1.0 - smoothstep(1.0 - e, 1.0 + e, d2)) * step(tp, fy) * step(0.5, arched) - cap, 0.0, 1.0);
  float bar = step(abs(fract(atan(fy - tp, bxl) / 0.5236 + 0.5) - 0.5), 0.07) + step(fy - tp, 0.04);
  col = mix(col, mix(SRGB(40, 46, 52), SRGB(226, 224, 214), clamp(bar, 0.0, 1.0)), cap);
  col = mix(col, lt, rng);
  float hood = bx(vec2(bxl, fy - tp - 0.24), vec2(hw + 0.26, 0.09), e) * (1.0 - step(0.5, arched));
  float key = bx(vec2(bxl, fy - tp - ry - 0.06), vec2(0.09, 0.15), e) * step(0.5, arched);
  col = mix(col, lt * 1.03, max(hood, key));
  col *= 1.0 - 0.22 * bx(vec2(bxl, fy - tp - 0.14), vec2(hw + 0.24, 0.02), e) * (1.0 - step(0.5, arched));   // hood drop shadow
  gFrGl = cap * 0.6;
  col = mix(col, lt, bx(vec2(bxl, fy - sill + 0.05), vec2(hw + 0.16, 0.05), e));
  col *= 1.0 - 0.2 * bx(vec2(bxl, fy - sill + 0.12), vec2(hw + 0.14, 0.02), e);
  float ap = clamp(bx(vec2(bxl, fy - sill * 0.5 + 0.06), vec2(hw - 0.05, sill * 0.5 - 0.22), e)
                 - bx(vec2(bxl, fy - sill * 0.5 + 0.06), vec2(hw - 0.11, sill * 0.5 - 0.28), e), 0.0, 1.0);
  return col * (1.0 - 0.12 * ap);
}
// AFTER the window: continuous stone balustrade in front of the first floor on half the lots (far cells; near cells get geometry)
vec3 frBal(vec3 col, vec3 wall, float bxl, float fy, float fi, float seed) {
  if (fi > 0.5 || fract(seed * 0.61) > 0.5 || fy > 1.05) return col;
  vec3 lt = wall * 1.13 + 0.04;
  float x = fract(bxl / 0.22 + 0.5) - 0.5;
  float yb = clamp((fy - 0.16) / 0.72, 0.0, 1.0);
  float w = 0.2 + 0.13 * sin(yb * 3.1416) * (0.6 + 0.4 * cos(yb * 9.4));
  float bus = step(abs(x), w) * step(0.16, fy) * step(fy, 0.88);
  vec3 bc = mix(SRGB(62, 58, 52), lt, bus);
  bc = mix(bc, lt * 1.04, step(0.88, fy) + step(fy, 0.16));
  bc *= 1.0 - 0.25 * step(fy, 0.04);
  return mix(col, bc, gPF);
}
// modern Vietnamese shophouse (1990s-2010s rebuilt tube house), upper floors: tiled / composite-panel / painted front, big aluminium
// sliding windows (tinted glass, some with stainless grilles), balcony floors with glass + steel rail, a big first-floor sign
// (non-readable text blocks, SPEC D25), sometimes a vertical sign. Bays = the tube layout (bwid/bxl), so near window units still fit.
vec3 shFacade(vec3 col, vec3 wall, float u, float fy, float fi, float fh, float L, float seed, float e, float bwid, float bxl, float bi, out float gl) {
  gl = 0.0;
  float cl = fract(seed * 0.377);
  vec3 c = col;
  if (cl < 0.4) {
    vec3 tc = pickCol(fract(seed * 0.91), SRGB(222, 214, 200), SRGB(196, 182, 166), SRGB(232, 230, 226), SRGB(176, 160, 140));
    c = mix(col, tc, 0.85);
    float gx = abs(fract(u / 0.3) - 0.5) * 0.3, gy = abs(fract(fy / 0.6) - 0.5) * 0.6;
    c *= 1.0 - 0.12 * (1.0 - smoothstep(0.004, 0.012 + e, min(gx, gy)));
  } else if (cl < 0.75) {
    vec3 pc = pickCol(fract(seed * 0.57), SRGB(200, 202, 204), SRGB(236, 236, 232), SRGB(190, 170, 140), SRGB(110, 124, 138));
    c = pc * (0.96 + 0.07 * bh2(vec2(floor(u / 1.22), fi + seed)));
    float jx = abs(fract(u / 1.22) - 0.5) * 1.22, jz = min(fy, abs(fy - fh * 0.5));
    c *= 1.0 - 0.35 * (1.0 - smoothstep(0.006, 0.016 + e, min(jx, jz)));
  } else {
    c = col * 1.04;
  }
  float balF = step(0.5, fract(seed * 0.61)) * step(0.45, bh2(vec2(fi * 1.7 + 2.0, seed))) * (1.0 - gCB);
  float sign1 = step(fi, 0.5) * step(fract(seed * 0.47), 0.45);
  float ww = max(bwid - 0.55, 0.8);
  float wh = balF > 0.5 ? fh - 0.5 : fh * (0.5 + 0.1 * fract(seed * 0.23));
  float sl = balF > 0.5 ? 0.06 : fh * 0.3;
  if (sign1 > 0.5) { sl = max(sl, 1.45); wh = min(wh, fh - sl - 0.25); }
  if (balF > 0.5) c = mix(c, c * 0.62, bx(vec2(u - L * 0.5, fy - fh * 0.5 + 0.05), vec2(L * 0.5 - 0.3, fh * 0.5 - 0.15), e));   // recessed loggia
  vec2 q = vec2(bxl, fy - sl - wh * 0.5);
  float win = bx(q, vec2(ww * 0.5, wh * 0.5), e) * gPWw;
  vec3 fc = pickCol(fract(seed * 0.83), SRGB(176, 178, 178), SRGB(70, 72, 74), SRGB(110, 86, 62), SRGB(228, 228, 224));
  vec3 gc = mix(SRGB(62, 86, 98), SRGB(132, 160, 170), smoothstep(-wh * 0.5, wh * 0.5, q.y) * 0.6 + 0.15 * bh2(vec2(bi, fi + seed)));
  gc = mix(gc, SRGB(40, 44, 46), step(0.8, bh2(vec2(bi * 2.0 + 1.0, fi + seed * 3.0))) * 0.6);   // some dark (curtain / room)
  float pw = ww / max(2.0, floor(ww / 0.75 + 0.5));
  float mul = step(abs(fract((bxl + ww * 0.5) / pw + 0.5) - 0.5) * pw, 0.03) + step(ww * 0.5 - 0.06, abs(bxl)) + step(wh * 0.5 - 0.06, abs(q.y))
            + step(abs(q.y - wh * 0.18), 0.025);
  mul = clamp(mul, 0.0, 1.0);
  float gri = step(fract(seed * 0.44), 0.3) * step(abs(fract(bxl / 0.12) - 0.5) * 0.12, 0.012) * (1.0 - balF);
  c = mix(c, mix(gc, fc, mul), win);
  c = mix(c, SRGB(196, 198, 196), gri * win);
  gl = win * (1.0 - mul) * (1.0 - gri) * 0.9;
  c = mix(c, c * 1.12 + 0.03, bx(vec2(bxl, fy - sl + 0.05), vec2(ww * 0.5 + 0.08, 0.04), e) * (1.0 - balF));   // sill
  if (balF > 0.5) {                                   // slab edge + glass/steel rail
    c = mix(c, SRGB(206, 204, 198), step(fy, 0.16));
    float rail = step(0.16, fy) * step(fy, 1.05);
    c = mix(c, mix(c, SRGB(150, 176, 182), 0.35), rail);
    float st = step(abs(fy - 1.03), 0.025) + step(abs(fract(u / 1.2) - 0.5) * 1.2, 0.02) * rail;
    c = mix(c, SRGB(190, 192, 192), clamp(st, 0.0, 1.0) * step(0.16, fy) * step(fy, 1.06));
    gl = max(gl, rail * 0.25);
  }
  if (sign1 > 0.5 && fy > 0.1 && fy < 1.35) {        // big first-floor board, non-readable text blocks
    float sp = fract(seed * 0.71);
    vec3 bc = sp < 0.2 ? SRGB(168, 42, 36) : sp < 0.4 ? SRGB(32, 72, 138) : sp < 0.55 ? SRGB(214, 176, 44) : sp < 0.75 ? SRGB(232, 230, 224) : SRGB(30, 108, 70);
    vec3 tx = sp > 0.55 && sp < 0.75 ? SRGB(160, 30, 30) : SRGB(240, 236, 220);
    vec2 cq = vec2(u / 0.26, (fy - 0.1) / 0.62);
    float ch = step(0.28, bh2(vec2(floor(cq.x), floor(cq.y) + seed * 7.0))) * step(abs(fract(cq.x) - 0.5), 0.36) * step(abs(fract(cq.y) - 0.5), 0.3)
             * step(0.5, u) * step(u, L - 0.5);
    vec3 b = mix(bc, tx, ch);
    c = mix(c, b * 0.92, bx(vec2(u - L * 0.5, fy - 0.72), vec2(L * 0.5 - 0.1, 0.6), e) * gPF);
  }
  if (fract(seed * 0.29) < 0.35 && fi < 2.5) {        // vertical sign on one edge
    float x0 = fract(seed * 0.83) < 0.5 ? 0.45 : L - 0.45;
    vec3 vc = fract(seed * 0.53) < 0.5 ? SRGB(176, 40, 40) : SRGB(232, 228, 214);
    float vt = step(0.3, bh2(vec2(floor((fy + fi * fh) / 0.42), seed))) * step(abs(u - x0), 0.16) * step(abs(fract((fy + fi * fh) / 0.42) - 0.5), 0.32);
    c = mix(c, mix(vc, fract(seed * 0.53) < 0.5 ? SRGB(244, 230, 170) : SRGB(150, 30, 30), vt), bx(vec2(u - x0, 0.0), vec2(0.32, 9.0), e) * gPF);
  }
  return c;
}
`;
// main, right after `sty` is decoded: data codes 6/7 -> kits, then remap to 2/0; heuristic kits on current assets.
// Kit off (?fkit=0): data codes 6/7 still map back to 2/0. Without that they hit `st > 4.5` in facade0 = the plain sparse
// side-wall look, so every reference French lot rendered as a bare block with dark holes (2026-12-25, views trangtien/lelai).
export const FR_MAIN = !FK_ON ? /* glsl */`
      if (sty > 5.5) sty = sty > 6.5 ? 0.0 : 2.0;` : /* glsl */`
      gKit = 0.0; if (sty > 5.5) { gKit = sty > 6.5 ? 2.0 : 1.0; sty = sty > 6.5 ? 0.0 : 2.0; }
      else if (uFKit > 1.5) { if (sty > 1.5 && sty < 2.5) gKit = 3.0; else if (sty < 0.5 && gCB < 0.5 && fract(vBA.x * 0.613 + 0.29) < uFKitTube) gKit = 4.0; }`;
// main, after Lw: French colour tone for heuristic French lots (data lots keep their reference colour)
export const FR_TONE = !FK_ON ? '' : /* glsl */`
      if (gKit > 2.5 && gKit < 3.5) wc = frTone(wc, vBA.x);`;
// [frenchdepth] 2026-12-28: contact shadows of the REAL relief that pipeline/frenchdepth.py builds on every French lot (string
// courses at each floor line, pilasters at the ends + every 2nd bay line, ground cornice). Runs in every MODE (also kit off),
// ALU only, French branch only. ?fdepth=0 = old look (assets built before frenchdepth have no relief: keep 0 for them).
const FD_ON = !(Q.has('fdepth') && Q.get('fdepth') === '0');
const FR_DEPTH = !FD_ON ? '' : /* glsl */`
    if (ground < 0.5) {
      col *= 1.0 - 0.16 * smoothstep(fh - 0.34, fh - 0.04, fy);              // under the next string course (12 cm ledge)
      col *= 1.0 - 0.08 * (1.0 - smoothstep(0.16, 0.36, fy));               // just above this floor's course
      float fdDb = abs(fract(u / bwid + 0.5) - 0.5) * bwid;
      float fdEv = step(0.5, 1.0 - mod(floor(u / bwid + 0.5), 2.0)) * step(3.5, nb) * step(0.6, u) * step(u, L - 0.6);
      float fdP = max(1.0 - smoothstep(0.6, 0.9, min(u, L - u)), fdEv * (1.0 - smoothstep(0.2, 0.45, fdDb)));
      col *= 1.0 - 0.13 * fdP;                                               // ambient occlusion beside the pilasters
    } else {
      col *= 1.0 - 0.2 * smoothstep(gh - 1.0, gh - 0.4, fy);                 // under the 24 cm ground cornice
    }`;
// French branch, after `vec2 q`: ground floor kit (not in near cells: wlayout units there), wall structure under the windows
export const FR_KIT = FR_DEPTH + (!FK_ON ? '' : /* glsl */`
    float frK = ((gKit > 0.5 && gKit < 1.5) || (gKit > 2.5 && gKit < 3.5)) ? 1.0 : 0.0;
    if (frK > 0.5 && ground > 0.5 && gPW > 0.5) return frGround(wall, u, v, L, gh, seed, e, bwid, bxl, bi, nb, step(fract(seed * 0.731), 0.4) * step(14.0, L), gl);
    if (frK > 0.5 && ground < 0.5) col = frPre(frUpper(col, wall, u, fy, fh, L, seed, e, bwid, nb), wall, bxl, fy, fi, ww, wh, sill, seed, e);`);
// French branch, after the window (one site for photo and procedural windows): fanlight glass + balustrade, then done
export const FR_AFTER = !FK_ON ? '' : /* glsl */`
    if (frK > 0.5 && ground < 0.5) { gl = max(gl, gFrGl); return frBal(col, wall, bxl, fy, fi, seed); }`;
// before the tube / old / tập thể part: shophouse kit (upper floors; the ground shop band is above it and unchanged)
export const SH_KIT = !FK_ON ? '' : /* glsl */`
  if (ground < 0.5 && ((gKit > 1.5 && gKit < 2.5) || gKit > 3.5)) return shFacade(col, wall, u, fy, fi, fh, L, seed, e, bwid, bxl, bi, gl);`;
