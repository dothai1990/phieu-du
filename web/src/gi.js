// D31 baked light ("Lumen look" without runtime GI): per-vertex `_gi` from pipeline/gi.py = one bounce of the default sun (units of the sun's
// irradiance, bouncing albedo included) + a wall-foot contact shadow from world height. Used by setupAO (buildingmat.js) inside the same
// shader wrap as `_ao`; costs 2 varyings and a few ALU, so it is on at every quality. Tiles without `_gi` read 0 = no bounce.
// ?gi=0 turns the bounce + contact off (before/after shots), ?gik=<gain> scales the bounce, ?gic=<0..1> the contact shadow.
import * as THREE from 'three';
import { CFG } from './config.js';

const Q = new URLSearchParams(location.search);
const qnum = (k, d) => (Q.has(k) && !Number.isNaN(parseFloat(Q.get(k))) ? parseFloat(Q.get(k)) : d);

// The sun the pipeline baked for (web/src/config.js defaults when the tiles were built). If CFG's sun moves away from it, the bounce fades out
// (its direction would be wrong) instead of lighting the wrong walls. Rebuild the tiles after changing the sun in config.js.
export const GI_BAKED_SUN = { az: 110, el: 39.3 }; // = config.js default sun (morning, 2026-12-24)
const dirOf = (az, el) => {
  const a = THREE.MathUtils.degToRad(az), e = THREE.MathUtils.degToRad(el);
  return new THREE.Vector3(Math.sin(a) * Math.cos(e), Math.sin(e), -Math.cos(a) * Math.cos(e));
};
const ang = THREE.MathUtils.radToDeg(dirOf(CFG.sunAzimuthDeg, CFG.sunElevationDeg).angleTo(dirOf(GI_BAKED_SUN.az, GI_BAKED_SUN.el)));
const valid = 1 - THREE.MathUtils.smoothstep(ang, 5, 20);

export const GI_ON = Q.get('gi') !== '0';
// warm tint: the bounce leaves lime-yellow walls and warm pavement
const TINT = new THREE.Color(1.0, 0.88, 0.72);
export const giU = {
  // rgb = sun colour * intensity * gain * tint (linear), a = unused
  uGIc: { value: new THREE.Vector4() },
  // x = gain, y = contact strength, z = contact height (m above kerb level), w = kerb level (m)
  uGI: { value: new THREE.Vector4(GI_ON ? qnum('gik', 1.0) * valid : 0, GI_ON ? qnum('gic', 0.35) : 0, 0.7, 0.13) },
};
export function updateGIColor() {
  const c = new THREE.Color(CFG.sunColor).multiply(TINT).multiplyScalar(CFG.sunIntensity * giU.uGI.value.x);
  giU.uGIc.value.set(c.r, c.g, c.b, 0);
}
updateGIColor();

export const GI_VERT_DECL = 'attribute float _gi; varying float vGIv; varying float vGIy;';
export const GI_VERT = ' vGIv = _gi; vGIy = (modelMatrix * vec4(transformed, 1.0)).y;';
export const GI_FRAG_DECL = 'varying float vGIv; varying float vGIy; uniform vec4 uGI; uniform vec4 uGIc;';
// after the AO block in lights_fragment_end: contact shadow on vertical faces near the ground, then the baked bounce as extra indirect light
export const GI_FRAG = `
{ vec3 upV = normalize((viewMatrix * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
  float vert = 1.0 - abs(dot(geometryNormal, upV));
  float ct = 1.0 - uGI.y * vert * (1.0 - smoothstep(uGI.w, uGI.w + uGI.z, vGIy));
  reflectedLight.indirectDiffuse *= ct; reflectedLight.directDiffuse *= mix(1.0, ct, 0.4);
  reflectedLight.indirectDiffuse += max(vGIv, 0.0) * uGIc.rgb * BRDF_Lambert(material.diffuseColor); }`;
