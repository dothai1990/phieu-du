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
