// [glass] Modern facades (style 3, front walls) for buildingmat.js: curtain wall / ribbon windows / punched windows picked from the seed
// with the SAME formulas as pipeline/modernfacade.py (real mullions, transoms, sills, canopy, roof screen), tinted glass (blue-green,
// bronze, grey, blue, clear green), aluminium / dark / black / bronze frames, back-painted glass spandrels, blinds, dust at the sills,
// dirt streaks under the mullions, rooms behind the glass at Cao/Toi da (interior.js far slot, no extra intRoom call), per-pane normal
// tilt + reflected skyline across the street in GLASS_REFL, glassy far colour. Pure ALU: no texture fetch. ?glass=0 = old modern code.
import { INT_ON } from './interior.js';

const Q = new URLSearchParams(location.search);
export const GLASS_ON = Q.get('glass') !== '0';

// globals of the facade program (before facade0)
export const GLASS_DECL = GLASS_ON ? `
vec3 gTnt = vec3(1.0); float gTW = 0.0, gMG = 0.0, gFK = 0.0; vec3 gFG = vec3(1.0); vec2 gGN = vec2(0.0);   // [glass] tint, modern flag, far share, pane tilt` : '';

// body of "if (st > 2.5 && st < 3.5) {" in facade0 (locals: u v fy fi ground gh seed L e fh col; out gl). Ends with col set, before return.
const OLD = `
    float spandrel = fh * 0.34;
    float np = max(1.0, floor(L / 1.5 + 0.5)), pw = L / np;
    float pi = min(floor(u / pw), np - 1.0);
    float pfu = u - (pi + 0.5) * pw;
    float pr = bh2(vec2(pi + seed * 9.0, fi + ground * 5.0));
    vec3 tint = pickCol(fract(seed * 0.29), SRGB(70, 96, 112), SRGB(78, 100, 98), SRGB(88, 100, 116), SRGB(64, 84, 100));
    float refl = smoothstep(0.35, 0.9, bn(vec2(u * 0.09 + v * 0.05, v * 0.11 + seed)));
    vec3 glass = mix(tint, SRGB(176, 196, 208), refl * 0.55 + 0.1 * smoothstep(0.0, 1.0, (fy - spandrel) / max(fh - spandrel, 0.5)));
    glass *= 0.94 + 0.12 * pr;
    glass = mix(glass, SRGB(240, 212, 150), step(0.99, pr) * 0.35);
    float inb = bx(vec2(0.0, fy - (spandrel + fh - 0.18) * 0.5), vec2(1.0, (fh - 0.18 - spandrel) * 0.5), e);
    float mull = 1.0 - bx(vec2(pfu, 0.0), vec2(pw * 0.5 - 0.035, 1.0), e);
    float gband = inb * (1.0 - mull);
    if (ground > 0.5) { gband = bx(vec2(0.0, v - (gh - 0.5 + 0.5) * 0.5), vec2(1.0, (gh - 1.0) * 0.5), e) * (1.0 - (1.0 - bx(vec2(pfu * 0.5, 0.0), vec2(pw * 0.25 - 0.03, 1.0), e))); }
    col = mix(col, glass, gband);
    col = mix(col, SRGB(210, 212, 210) * 0.8, mull * inb * 0.8);
    col = mix(col, col * 0.86, (1.0 - inb) * 0.3 * (1.0 - ground) + (1.0 - ground) * step(spandrel, fy) * step(fy, spandrel + 0.1) * 0.25);
    gl = gband;`;

const NEW = `
    float sy = fract(seed * 0.53), cw = step(sy, 0.45), pun = step(0.8, sy);          // curtain wall / ribbon / punched (= modernfacade.system)
    float spandrel = fh * mix(0.40, 0.30, cw), hd = fh - mix(0.35, 0.18, cw);
    float np = max(1.0, floor(L / 1.6 + 0.5)), pw = L / np;                             // = wlayout.bay_width(3) -> real mullions line up
    float pi = floor(u / pw), pfu = u - (pi + 0.5) * pw, pe = pw * 0.5 - abs(pfu);     // pe: distance to the nearest mullion line
    float pr = bh2(vec2(pi + seed * 9.0, fi + ground * 5.0));
    float tv = fract(seed * 0.29), fq = fract(seed * 0.413);
    vec3 tint = tv < 0.22 ? SRGB(52, 84, 88) : tv < 0.4 ? SRGB(92, 74, 56) : tv < 0.6 ? SRGB(66, 70, 74) : tv < 0.8 ? SRGB(48, 68, 96) : SRGB(74, 102, 94);
    vec3 frc = fq < 0.45 ? SRGB(170, 174, 176) : fq < 0.75 ? SRGB(54, 56, 58) : fq < 0.9 ? SRGB(30, 30, 32) : SRGB(96, 80, 62);   // = modernfacade.FRAME_COLS
    float yy = ground > 0.5 ? v : fy;
    float gy0 = ground > 0.5 ? 0.5 : spandrel, gy1 = ground > 0.5 ? gh - 0.62 : hd;
    float mwh = ground > 0.5 ? 0.05 : 0.03, pn = pun * (1.0 - ground);
    float inb = bx(vec2(0.0, yy - 0.5 * (gy0 + gy1)), vec2(1.0, 0.5 * (gy1 - gy0)), e) * mix(1.0, smoothstep(0.28 - e, 0.28 + e, pe), pn);
    float mull = (1.0 - smoothstep(mwh - e, mwh + e, pe)) * (1.0 - pn);
    float gb = inb * (1.0 - mull);                                                       // glass share of the pixel
    float gyN = clamp((yy - gy0) / max(gy1 - gy0, 0.3), 0.0, 1.0);
    float spz = (1.0 - inb) * (1.0 - ground);
    vec3 spc = mix(col * (1.0 - 0.14 * step(fy, 0.14)), tint * 0.36 + 0.012, cw);       // curtain wall: back-painted glass spandrel; others: wall + slab shadow
    col = mix(col, spc, spz);
    col = mix(col, frc * 0.75, ground * (1.0 - smoothstep(0.5 - e, 0.5 + e, v)));        // shopfront kick plate
    // glass before the tint: dark room, blinds at random heights, inner shadow under the head + beside the mullions, dust on the sill
    vec3 gp = ground > 0.5 ? vec3(0.11, 0.10, 0.085) : vec3(0.055, 0.058, 0.06) * (0.8 + 0.4 * pr);
    float bc = step(0.5, fract(pr * 5.3)) * smoothstep(-0.01, 0.01, gyN - mix(0.15, 0.95, fract(pr * 7.3))) * (1.0 - ground);
    gp = mix(gp, vec3(0.40, 0.39, 0.36) * (1.0 - 0.12 * step(0.5, fract(yy * 14.0)) * (1.0 - smoothstep(0.01, 0.03, e))), bc * 0.9);
    float ish = (1.0 - smoothstep(0.0, 0.14, gy1 - yy)) * 0.45 + (1.0 - smoothstep(0.0, 0.09, pe - mwh - pn * 0.28)) * 0.3;
    gp *= 1.0 - ish;
    gp = mix(gp, vec3(0.20, 0.19, 0.17), (1.0 - smoothstep(0.0, 0.05, yy - gy0)) * 0.6);
    col = mix(col, gp, gb);
    // frames: transoms at sill + head (floor line too on curtain walls), mullions, punched window frames; one lit side = depth
    float tr = (1.0 - smoothstep(0.03 - e, 0.03 + e, min(abs(yy - gy0), abs(yy - gy1)))) * mix(1.0, step(0.24, pe), pn);
    tr = max(tr, cw * (1.0 - ground) * (1.0 - smoothstep(0.025 - e, 0.025 + e, abs(fy - 0.03))));
    tr = max(tr, pn * inb * (1.0 - smoothstep(0.035 - e, 0.035 + e, min(pe - 0.28, min(yy - gy0, gy1 - yy)))));
    float fr = max(mull * min(inb + cw * spz, 1.0), tr);
    col = mix(col, frc * mix(0.8, 1.2, step(0.0, pfu)), fr);
    // grime: streaks under the mullion feet / pane corners down the spandrel
    float dk = spz * (1.0 - smoothstep(0.0, 0.9 * gy0, gy0 - yy)) * ((1.0 - smoothstep(0.03, 0.18, pe)) * 0.7 + 0.3 * smoothstep(0.55, 0.85, bn(vec2(u * 4.0 + seed, yy * 0.6))));
    col *= 1.0 - 0.25 * min(uWx, 1.0) * dk;
    gl = gb + cw * spz * 0.8;
    gGlR = max(gGlR, gb * (0.8 + 0.4 * pr) + cw * spz * 0.75);
    gPY = gyN; gMG = 1.0;
    gGN = (vec2(pr, fract(pr * 17.0)) - 0.5) * 0.05 * gb;                                 // panes are never perfectly flat
    vec3 tn = tint / max(dot(tint, vec3(0.3333)), 0.02);
    gTnt = tn * 0.62; gTW = gb;
    gFK = cw > 0.5 ? 0.85 : pun > 0.5 ? 0.4 : 0.55; gFG = mix(vec3(1.0), tn * 0.1, gFK);   // far: average glass share`;
export const GLASS_MODERN = GLASS_ON ? NEW : OLD;

// rooms behind the glass (Cao/Toi da): fill interior.js far slot; INT_FAR_APPLY in atFinish draws it (no second intRoom call)
export const GLASS_ROOM = GLASS_ON && INT_ON ? `
    if (uInt > 0.5 && gb > 0.01) { float rw = pw * (pn > 0.5 ? 1.0 : 2.0), ri = floor(u / rw);
      gIntW = gb; gIQ = vec2(u - (ri + 0.5) * rw, yy - 0.5 * (gy0 + gy1)); gIH = vec2(0.5 * rw - pn * 0.28, 0.5 * (gy1 - gy0));
      gIS = fract(bh2(vec2(ri + seed * 3.0, fi + ground * 7.0)) * 7.13); gIF = 1.0 - 0.4 * ish; gAe = e; }` : '';

// facade(): after atFinish -> the room and the painted glass are seen through the tint
export const GLASS_TINT = GLASS_ON ? `\n  col = mix(col, col * gTnt, gTW);` : '';
// patch body: far colour multiplier (inside the mix with facadeFar) and far reflection weight
export const GLASS_FAR = GLASS_ON ? ' * gFG' : '';
export const GLASS_FARGL = GLASS_ON ? ' gGlR = max(gGlR, 0.6 * gFK * fade);' : '';
// GLASS_REFL: per-pane tilt of the normal, then a skyline of facades across the street in the reflection (modern glass only)
export const GLASS_NRM = GLASS_ON ? `
  if (gMG > 0.5) { vec3 upG = (viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz; vec3 tG = normalize(cross(upG, nG) + 1e-5); nG = normalize(nG + gGN.x * tG + gGN.y * cross(nG, tG)); }` : '';
export const GLASS_STREET = GLASS_ON ? `
  if (gMG > 0.5) {
    float azG = atan(rwG.z, rwG.x);
    float skG = 0.05 + 0.3 * bn(vec2(azG * 7.0, 3.7));
    float bG = (1.0 - smoothstep(skG - 0.015, skG + 0.015, ryG)) * smoothstep(-0.2, -0.05, ryG);
    vec3 fG = radG * mix(0.35, 0.6, bn(vec2(azG * 23.0, 1.0))) * (0.75 + 0.5 * step(0.5, fract(ryG * 26.0 + bn(vec2(azG * 23.0, 2.0)))));
    radG = mix(radG, fG, bG * 0.85);
  }` : '';

// ---- 2026-12-30 "windows not fake", both default OFF. ALU only, no new textures.
// ?winsoft=1  painted photo windows: rounded, slightly wobbly and tilted openings, contact shadow where the casing meets the plaster,
//             joint + reveal shade round the pane, dirt runs under the sill ends. Real (near) window units are geometry: there the edge is
//             broken up by uneven paint, dirt runs and a small normal wobble.
// ?glass2=1   glass: pane-to-pane tone / tilt, more sky in the upper pane, facades across the street in every reflection, and the flat
//             vertex-colour M_glass (shop glazing, transoms, cantilever windows) gets thin frames, curtains / a dim room behind, reflection.
export const WINSOFT_ON = Q.get('winsoft') === '1';
export const GLASS2_ON = Q.get('glass2') !== '0'; // 2026-12-30 main: on by default after A/B (shopfront glass clearly better, no fps cost); ?glass2=0 = old

// before atRun (buildingmat.js)
export const WS_DECL = !WINSOFT_ON ? '' : `
float wsSd(vec2 q, vec2 hs, float r){ vec2 d = abs(q) - hs + r; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - r; }
float wsCov(vec2 q, vec2 hs, float r, float e){ e = max(e, 0.005); return 1.0 - smoothstep(-e, e, wsSd(q, hs, r)); }`;
// atRun, before atWin: nothing on a real wall is set dead square
export const WS_PRE = !WINSOFT_ON ? '' : `
  q += vec2(-q.y, q.x) * ((fract(pr * 71.3 + pick * 3.7) - 0.5) * 0.024);
  q += (vec2(bn(q * 6.0 + pick * 40.0), bn(q * 6.0 + pick * 91.0)) - 0.5) * 0.022;`;
export const WS_PANEL = !WINSOFT_ON ? '' : `\n    ph.a *= wsCov(q, hs, 0.04, e);`;
// atRun window branch, after cs / k: replaces the sharp outer box
export const WS_OUTER = WINSOFT_ON ? 'wsCov(q, hs + cs, 0.07, e) * k' : 'bx(q, hs + cs, e) * k';
// atRun window branch, after the sill highlight
export const WS_WIN = !WINSOFT_ON ? '' : `
  float wsO = wsSd(q, hs + cs, 0.07), wsI = wsSd(q, hs, 0.05);
  col *= 1.0 - 0.34 * (1.0 - smoothstep(0.0, 0.1, wsO)) * smoothstep(-e, e, wsO) * k * dq;          // contact shadow / dust line round the casing
  col *= 1.0 - 0.4 * (1.0 - smoothstep(0.004, 0.022 + e, abs(wsI - 0.014))) * k * dq;               // joint between frame and plaster
  float wsRun = (1.0 - smoothstep(0.015, 0.07, abs(abs(q.x) - hs.x - cs + 0.02))) * step(0.0, below) * (1.0 - smoothstep(0.05, 0.35 + 0.8 * fract(pr * 29.0), below));
  col *= 1.0 - 0.26 * wsRun * (0.4 + 0.6 * bn(vec2(q.x * 30.0, q.y * 3.0))) * k * dq;
  ph.a = wsCov(q, hs, 0.05, e);
  pc *= 1.0 - 0.3 * (1.0 - smoothstep(0.0, 0.06, -wsI));                                            // the pane sits back in its reveal`;
// atRun window branch, before the photo is mixed in
export const G2_WIN = !GLASS2_ON ? '' : `
  float g2h = bh2(vec2(floor(q.x / max(hs.x, 0.1) + 1.0) + pr * 311.0, pick * 57.0));                // per leaf
  pc *= mix(1.0, 0.55 + 0.95 * g2h, gm);
  pc = mix(pc, mix(vec3(0.05, 0.06, 0.07), vec3(0.34, 0.45, 0.58), smoothstep(0.1, 1.0, cy - 0.3 * bn(q * 2.1 + pr * 9.0))), gm * 0.3 * (0.4 + g2h));
  gmk *= 0.6 + 0.9 * g2h;`;

// shared by the reflection chunks: n = view-space normal, wp = world position -> tilted normal, per-pane weight g2w
const G2_TILT = `
  vec3 g2W = inverseTransformDirection(nG, viewMatrix);
  vec3 g2T = normalize(vec3(-g2W.z, 0.0, g2W.x) + 1e-5);
  vec2 g2c = vec2(floor((g2P.x + g2P.z * 0.618) / 0.66), floor(g2P.y / 1.1));
  vec2 g2r = vec2(bh2(g2c), bh2(g2c + 17.3));
  vec2 g2t = (g2r - 0.5) * 0.11 + (vec2(bn(g2P.xy * 2.3 + g2P.z), bn(g2P.zy * 2.7 + 9.0)) - 0.5) * 0.035;   // old panes are wavy
  nG = normalize(nG + (viewMatrix * vec4(g2T * g2t.x + vec3(0.0, g2t.y, 0.0), 0.0)).xyz);
  float g2w = 0.55 + 0.95 * g2r.y;`;
// what the reflected ray meets: sky above an uneven roof line, facades with floor lines below, street at the bottom
const G2_SKYLINE = `
  { vec3 rw = inverseTransformDirection(reflect(-geometryViewDir, nG), viewMatrix);
    float az = atan(rw.z, rw.x), sk = 0.08 + 0.34 * bn(vec2(az * 7.0, 3.7));
    float b = (1.0 - smoothstep(sk - 0.02, sk + 0.02, rw.y)) * smoothstep(-0.2, -0.05, rw.y);
    vec3 f = radG * mix(0.3, 0.65, bn(vec2(az * 23.0, 1.0))) * (0.65 + 0.7 * step(0.5, fract(rw.y * 19.0 + bn(vec2(az * 23.0, 2.0)))));
    radG = mix(radG, f, b * 0.85);
    radG = mix(radG, radG * vec3(0.24, 0.23, 0.22) + 0.01, smoothstep(0.1, -0.25, rw.y) * 0.85); }`;

// replaces buildingmat GLASS_REFL (painted facade glass); vBP / vWXZ / gPY are the facade program's
export const G2_FAR_REFL = `
#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
if (gGlR > 0.003) {
  vec3 nG = geometryNormal;
  vec3 g2P = vec3(vWXZ.x, vBP.y, vWXZ.y);
${G2_TILT}
  float frG = 0.07 + 0.93 * pow(1.0 - saturate(dot(nG, geometryViewDir)), 4.0);
  vec3 radG = getIBLRadiance(geometryViewDir, nG, 0.08) * vec3(0.92, 1.0, 1.1);
${G2_SKYLINE}
  radG *= mix(0.55, 1.0, smoothstep(0.0, 0.5, gPY));
  reflectedLight.indirectSpecular += radG * (0.1 + 1.25 * frG) * gGlR * g2w;
}
#endif
`;

// ---- near meshes (geometry): world position for M_facadeAtlas / M_glass. From mvPosition, so batching / instancing are included.
const NV_HEAD = 'varying vec3 g2P;\n';
const NV = '#include <project_vertex>\n g2P = transpose(mat3(viewMatrix)) * (mvPosition.xyz - viewMatrix[3].xyz);';
const NF_HEAD = `
varying vec3 g2P;
float bh2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float bn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f*f*(3.0-2.0*f);
  return mix(mix(bh2(i), bh2(i+vec2(1,0)), f.x), mix(bh2(i+vec2(0,1)), bh2(i+vec2(1,1)), f.x), f.y); }
`;
export const nearVertex = (src) => src.replace('#include <common>', NV_HEAD + '#include <common>').replace('#include <project_vertex>', NV);
export const NEAR_HEAD = NF_HEAD;

// M_facadeAtlas, winsoft: uneven paint and dirt runs after map_fragment, a small normal wobble so arrises catch the light unevenly
export const WS_NEAR_MAP = !WINSOFT_ON ? '' : `
{ vec2 a = vec2(g2P.x + g2P.z, g2P.y);
  diffuseColor.rgb *= 0.8 + 0.4 * (bn(a * 2.4) * 0.65 + bn(a * 11.0) * 0.35);
  diffuseColor.rgb *= 1.0 - 0.3 * smoothstep(0.55, 0.85, bn(vec2(a.x * 13.0, a.y * 1.1))); }`;
export const WS_NEAR_NRM = !WINSOFT_ON ? '' : `
{ float fade = 1.0 - smoothstep(25.0, 60.0, length(vViewPosition));
  vec3 n = vec3(bn(g2P.xy * 9.0), bn(g2P.yz * 9.0 + 4.0), bn(g2P.zx * 9.0 + 8.0)) - 0.5;
  normal = normalize(normal + (viewMatrix * vec4(n * 0.34 * fade, 0.0)).xyz); }`;
// M_facadeAtlas glass reflection (replaces facadeatlas.js NEAR_GLASS); gmA = glass share from the atlas colour
export const G2_NEAR_REFL = (intOn) => `
#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
{ float lumA = dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722));
  float gmA = (1.0 - smoothstep(0.05, 0.24, lumA)) * smoothstep(-0.015, 0.02, diffuseColor.b - diffuseColor.r + 0.012);${intOn ? ' gmA = max(gmA, gIntW * 0.85);' : ''}
  vec3 nG = geometryNormal;
${G2_TILT}
  float frG = 0.07 + 0.93 * pow(1.0 - saturate(dot(nG, geometryViewDir)), 4.0);
  vec3 radG = getIBLRadiance(geometryViewDir, nG, 0.08) * vec3(0.92, 1.0, 1.1);
${G2_SKYLINE}
  reflectedLight.indirectSpecular += radG * (0.1 + 1.25 * frG) * gmA * g2w; }
#endif
`;

// M_glass (flat vertex colour). wn from derivatives: map_fragment runs before the normal chunks.
const MG_MAP = `
#include <color_fragment>
{ // no normal attribute (flat shading): from view-space derivatives (camera-relative = precise)
  vec3 wn = inverseTransformDirection(normalize(cross(dFdx(-vViewPosition), dFdy(-vViewPosition))), viewMatrix);
  if (abs(wn.y) < 0.5) {
    vec3 tg = abs(wn.x) > abs(wn.z) ? vec3(0.0, 0.0, 1.0) : vec3(1.0, 0.0, 0.0);   // dominant axis: a derivative tangent x 600 m of position was grain
    float u = dot(g2P, tg), v = g2P.y, fw = max(fwidth(u), fwidth(v));
    vec3 V = normalize(g2P - cameraPosition);
    vec2 pv = vec2(u, v) + vec2(dot(V, tg), V.y) / max(abs(dot(V, wn)), 0.25) * 0.4;     // 40 cm behind the pane: moves with the eye
    float lit = smoothstep(0.25, 0.45, dot(diffuseColor.rgb, vec3(0.333)));
    vec2 cell = vec2(floor(u / 0.66), floor(v / 1.1));
    float h = bh2(cell + 5.0);
    float cur = step(0.66, bh2(vec2(floor(pv.x / 0.55), floor(v / 2.2)) + 31.0));
    vec3 room = vec3(0.012, 0.012, 0.014) + 0.05 * smoothstep(0.55, 0.9, bn(pv * vec2(2.2, 3.1)));
    vec3 cloth = mix(vec3(0.3, 0.26, 0.19), vec3(0.14, 0.17, 0.2), step(0.5, bh2(vec2(floor(v / 2.2), floor(u / 2.0))))) * (0.62 + 0.38 * sin(pv.x * 46.0 + 3.0 * bn(vec2(pv.x * 5.0, 1.0))));
    room = mix(room, cloth, cur);
    vec3 c = mix(diffuseColor.rgb * (0.45 + 0.8 * h), room, 0.6 * (1.0 - lit));
    float du = (0.5 - abs(fract(u / 0.66) - 0.5)) * 0.66, dv = (0.5 - abs(fract(v / 1.1) - 0.5)) * 1.1;
    float frm = max(1.0 - smoothstep(0.018 - fw, 0.018 + fw, du), 1.0 - smoothstep(0.016 - fw, 0.016 + fw, dv));
    frm *= 1.0 - smoothstep(0.03, 0.12, fw);
    c = mix(c, vec3(0.33, 0.34, 0.35), frm);
    c *= 1.0 - 0.35 * (1.0 - smoothstep(0.0, 0.07, abs(du - 0.05))) * step(fract(u / 0.66), 0.5);        // shade beside one mullion
    diffuseColor.rgb = c;
    g2G = (1.0 - frm) * (1.0 - 0.6 * lit);
  } }`;
const MG_REFL = `
#include <lights_fragment_end>
#if defined( USE_ENVMAP ) && defined( ENVMAP_TYPE_CUBE_UV )
if (g2G > 0.01) {
  vec3 nG = geometryNormal;
${G2_TILT}
  float frG = 0.07 + 0.93 * pow(1.0 - saturate(dot(nG, geometryViewDir)), 4.0);
  vec3 radG = getIBLRadiance(geometryViewDir, nG, 0.08) * vec3(0.92, 1.0, 1.1);
${G2_SKYLINE}
  reflectedLight.indirectSpecular += radG * (0.09 + 1.2 * frG) * g2G * g2w;
}
#endif`;
// Call on every near root (facadeatlas.js useAtlasOnNear). Chains any earlier patch (setupAO), so call order does not matter.
export function patchNearGlass(root, isGlass = (nm) => nm === 'M_glass') {
  if (!GLASS2_ON) return 0;
  let n = 0;
  root.traverse((o) => {
    if (!o.isMesh) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m || !isGlass(m.name) || m.userData.glass2 === m.uuid) continue;
      m.userData.glass2 = m.uuid; n++;
      const prev = m.onBeforeCompile, key = m.customProgramCacheKey.bind(m), base = key();
      m.onBeforeCompile = function (sh, r) {
        prev?.call(this, sh, r);
        sh.vertexShader = nearVertex(sh.vertexShader);
        sh.fragmentShader = sh.fragmentShader
          .replace('#include <common>', '#include <common>\n' + NF_HEAD + 'float g2G = 0.0;\n')
          .replace('#include <color_fragment>', MG_MAP)
          .replace('#include <lights_fragment_end>', MG_REFL);
      };
      m.customProgramCacheKey = () => base + '+glass2';
      m.needsUpdate = true;
    }
  });
  return n;
}

// 2026-12-30 t1230: landmark glass (pipeline/landmarks M_IcoGlass, flat navy) gets the same panes / room / curtains / reflection.
// The glb also carries a per-pane COLOR_0 tint (bl_common.weather), so panes differ even with ?glass2=0. Call once on the
// landmarks root (main.js, after prepareStatic, before setupAO). ?lmglass=0 = old.
export function patchLandmarkGlass(root) {
  if (Q.get('lmglass') === '0') return 0;
  return patchNearGlass(root, (nm) => /^M_IcoGlass/.test(nm));
}
