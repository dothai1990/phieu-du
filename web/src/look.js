// D31 camera look: auto exposure (eye adaptation) measured on the HDR frame, and drifting cloud shadows patched into three's light chunk.
// Both are switched per quality (CFG.quality.*.autoExposure / .clouds); ?look=0 turns every D31 look change off (A/B), ?ae=0 only the auto exposure.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { CSMShader } from 'three/addons/csm/CSMShader.js';

// ---- cloud shadows -------------------------------------------------------------------------------------------------------------
// Shared by reference in every lit material's uniforms (three copies plain-object uniform values by reference, and uploads any
// {x,y,z,w} as a vec4): x,y = drift offset (cloud units), z = 1 / cloud size (m), w = strength (0 = off, the shader skips the noise).
export const cloudU = { x: 0, y: 0, z: 1 / 260, w: 0 };

// Called once before any material compiles (needs the fog patch of stage.js: the world position comes from vFogDir).
export function patchCloudShadows(sunDir) {
  const C = THREE.ShaderChunk;
  if (C.fog_pars_fragment.includes('cloudShade')) return;
  // project the point up the sun ray to a cloud layer 600 m above the lake (only xz matters)
  const k = 600 / Math.max(sunDir.y, 0.15), ox = (sunDir.x * k).toFixed(2), oz = (sunDir.z * k).toFixed(2);
  C.fog_pars_fragment += `
#ifdef USE_FOG
uniform vec4 cloudP;
float cloudN( vec2 p ) {
	vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f );
	float a = fract( sin( dot( i, vec2( 127.1, 311.7 ) ) ) * 43758.5453 ), b = fract( sin( dot( i + vec2( 1.0, 0.0 ), vec2( 127.1, 311.7 ) ) ) * 43758.5453 );
	float c = fract( sin( dot( i + vec2( 0.0, 1.0 ), vec2( 127.1, 311.7 ) ) ) * 43758.5453 ), d = fract( sin( dot( i + vec2( 1.0, 1.0 ), vec2( 127.1, 311.7 ) ) ) * 43758.5453 );
	return mix( mix( a, b, f.x ), mix( c, d, f.x ), f.y );
}
float cloudShade( vec3 wp ) {
	if ( cloudP.w <= 0.0 ) return 1.0;
	vec2 p = ( wp.xz + vec2( ${ox}, ${oz} ) ) * cloudP.z + cloudP.xy;
	float n = cloudN( p ) * 0.62 + cloudN( p * 2.7 + vec2( 5.2, 1.3 ) ) * 0.38;
	return 1.0 - cloudP.w * smoothstep( 0.5, 0.74, n );
}
#endif
`;
  const head = `
#if defined( USE_FOG )
	float cloudK = cloudShade( cameraPosition + vFogDir );
#else
	float cloudK = 1.0;
#endif
`;
  const tok = 'getDirectionalLightInfo( directionalLight, directLight );';
  const tok0 = 'getDirectionalLightInfo( directionalLights[0], directLight );';
  const fix = (s) => head + s.replaceAll(tok, tok + ' directLight.color *= cloudK;').replaceAll(tok0, tok0 + ' directLight.color *= cloudK;');
  C.lights_fragment_begin = fix(C.lights_fragment_begin);
  CSMShader.lights_fragment_begin = fix(CSMShader.lights_fragment_begin); // CSM (max) swaps this chunk in when it starts
  // every built-in lit material gets the shared uniform (ShaderLib uniforms were merged at import time, so add it there)
  for (const k2 of ['standard', 'physical', 'lambert', 'phong', 'toon']) if (THREE.ShaderLib[k2]) THREE.ShaderLib[k2].uniforms.cloudP = { value: cloudU };
  THREE.UniformsLib.fog.cloudP = { value: cloudU }; // ShaderMaterials merged later with fog: true
}

// cfg = CFG.quality.*.clouds ({strength, size, speed}) or falsy = off. Wind drifts the clouds roughly with the tree wind (east-north-east).
export function updateClouds(dt, cfg) {
  if (!cfg) { cloudU.w = 0; return; }
  cloudU.w = cfg.strength;
  cloudU.z = 1 / cfg.size;
  cloudU.x -= dt * cfg.speed * 0.94 / cfg.size;
  cloudU.y -= dt * cfg.speed * 0.34 / cfg.size;
}

// ---- auto exposure -------------------------------------------------------------------------------------------------------------
// The HDR frame (linear, before tone mapping) is reduced to a 32x18 grid of log2 luminance (16 taps per cell) in an 8-bit target;
// every few frames the grid is read back asynchronously (no GPU stall). The CPU takes a centre-weighted mean of the 8..92 % band
// (sky and deep shade do not swing it), and eases the exposure toward key / mean, clamped to a few stops around the base exposure.
const GW = 32, GH = 18, LMIN = -10, LRANGE = 16;

export class ExposurePass extends Pass {
  constructor(renderer, opts) {
    super();
    this.needsSwap = false;
    this.renderer = renderer;
    this.opts = opts; // { base, key, strength, minEv, maxEv, up, down, every }
    this.rt = new THREE.WebGLRenderTarget(GW, GH, { type: THREE.UnsignedByteType, depthBuffer: false });
    this.rt.texture.generateMipmaps = false;
    this.buf = new Uint8Array(GW * GH * 4);
    this.quad = new FullScreenQuad(new THREE.ShaderMaterial({
      uniforms: { tDiffuse: { value: null } },
      vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4( position.xy, 0.0, 1.0 ); }',
      fragmentShader: `uniform sampler2D tDiffuse; varying vec2 vUv;
				void main() {
					vec2 cell = vec2( ${1 / GW}, ${1 / GH} );
					vec2 o = vUv - cell * 0.5;
					float s = 0.0;
					for ( int j = 0; j < 4; j ++ ) for ( int i = 0; i < 4; i ++ ) {
						vec3 c = texture2D( tDiffuse, o + cell * ( vec2( float( i ), float( j ) ) + 0.5 ) * 0.25 ).rgb;
						s += log2( max( dot( c, vec3( 0.2126, 0.7152, 0.0722 ) ), 1e-4 ) );
					}
					gl_FragColor = vec4( clamp( ( s / 16.0 - ( ${LMIN.toFixed(1)} ) ) / ${LRANGE.toFixed(1)}, 0.0, 1.0 ), 0.0, 0.0, 1.0 );
				}`,
      depthTest: false, depthWrite: false,
    }));
    this.ev = opts.base;      // current exposure
    this.snap = true;         // snap to the first reading
    this.lum = null;          // last measured mean log2 luminance
    this.frame = 0;
    this.pending = false;
    this.last = performance.now();
    this.camera = null;       // set by stage.js: rows above the horizon (sky) get opts.skyWeight (2026-12-25)
    this._dir = new THREE.Vector3();
    this.centre = new Float32Array(GW * GH);
    this.weights = new Float32Array(GW * GH);
    for (let j = 0; j < GH; j++) for (let i = 0; i < GW; i++) {
      const dx = (i + 0.5) / GW - 0.5, dy = (j + 0.5) / GH - 0.45;
      this.centre[j * GW + i] = 1 + 1.5 * Math.exp(-(dx * dx + dy * dy) / 0.06); // centre-weighted metering
    }
  }

  // Why: the sky is 5-20x brighter than the street and fills 0-60 % of the frame depending on pitch / view; metering it swung the exposure
  // 0.6..1.45 between views (street dark under open sky). A camera meters the subject: rows whose centre looks above the horizon count little.
  _rowWeights() {
    const o = this.opts, c = this.camera, sw = o.skyWeight ?? 1;
    let pit = 0, t = 0;
    if (c && sw !== 1) { c.getWorldDirection(this._dir); pit = Math.asin(THREE.MathUtils.clamp(this._dir.y, -1, 1)); t = Math.tan(THREE.MathUtils.degToRad(c.fov) * 0.5); }
    for (let j = 0; j < GH; j++) {
      const el = c && sw !== 1 ? THREE.MathUtils.radToDeg(pit + Math.atan(((j + 0.5) / GH * 2 - 1) * t)) : -90; // row 0 = bottom of the frame
      const k = 1 + (sw - 1) * THREE.MathUtils.smoothstep(el, -1, 4);
      for (let i = 0; i < GW; i++) this.weights[j * GW + i] = this.centre[j * GW + i] * k;
    }
  }

  reset(base) { this.opts.base = base; this.ev = base; this.lum = null; this.snap = true; }

  render(renderer, writeBuffer, readBuffer) {
    const o = this.opts;
    if ((this.frame++ % o.every) === 0 && !this.pending) {
      this.quad.material.uniforms.tDiffuse.value = readBuffer.texture;
      renderer.setRenderTarget(this.rt);
      this.quad.render(renderer);
      this.pending = true;
      renderer.readRenderTargetPixelsAsync(this.rt, 0, 0, GW, GH, this.buf).then(() => { this._measure(); }).catch(() => {}).finally(() => { this.pending = false; });
    }
    const now = performance.now(), dt = Math.min(0.25, (now - this.last) / 1000);
    this.last = now;
    if (this.lum !== null) {
      const want = THREE.MathUtils.clamp(o.base * Math.pow(2, (o.key - this.lum) * o.strength), o.base * Math.pow(2, o.minEv), o.base * Math.pow(2, o.maxEv));
      const tau = want > this.ev ? o.up : o.down; // seconds
      this.ev += (want - this.ev) * (1 - Math.exp(-dt / tau));
    }
    renderer.toneMappingExposure = this.ev;
  }

  _measure() {
    const n = GW * GH, v = new Array(n);
    this._rowWeights();
    for (let i = 0; i < n; i++) v[i] = [this.buf[i * 4] / 255 * LRANGE + LMIN, this.weights[i]];
    v.sort((a, b) => a[0] - b[0]);
    let s = 0, w = 0;
    for (let i = Math.floor(n * 0.08); i < Math.ceil(n * 0.92); i++) { s += v[i][0] * v[i][1]; w += v[i][1]; }
    const m = w ? s / w : 0;
    this.lum = m; // smoothing happens on the exposure itself
    if (this.snap) { // first reading after a reset: start adapted (no fade-in at load / level switch)
      const o = this.opts;
      this.ev = THREE.MathUtils.clamp(o.base * Math.pow(2, (o.key - m) * o.strength), o.base * Math.pow(2, o.minEv), o.base * Math.pow(2, o.maxEv));
      this.snap = false;
    }
  }

  setSize() {}
  dispose() { this.rt.dispose(); this.quad.dispose(); }
}
