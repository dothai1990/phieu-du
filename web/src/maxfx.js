// Extras of quality "Tối đa" (SPEC D22): light shafts, depth of field, cascaded sun shadows, texture sharpness.
// Everything here is created only when the max level is used; low/high never construct any of it.
// All numbers come from CFG.quality.max (config.js).
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';
import { CSM } from 'three/addons/csm/CSM.js';
import { CFG } from './config.js';

const VERT = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }';

const COPY = new THREE.ShaderMaterial({
  uniforms: { t: { value: null } }, vertexShader: VERT,
  fragmentShader: 'uniform sampler2D t; varying vec2 vUv; void main() { gl_FragColor = texture2D( t, vUv ); }',
  depthTest: false, depthWrite: false,
});

// Screen-space light shafts: bright sky pixels (the scene depth says "nothing in front") are smeared toward the sun on screen.
// Trees and buildings in front of the sky block the smear, which leaves shafts between them. Runs on its own smaller target, then adds.
// Depth is only read while drawing into the pass's own target, never while the composer target holding it is bound (no feedback loop).
export class GodRaysPass extends Pass {
  constructor(depthTexture, o) {
    super();
    this.o = o;
    this.rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
    this.shaft = new THREE.ShaderMaterial({
      defines: { SAMPLES: o.samples },
      uniforms: {
        tColor: { value: null }, tDepth: { value: depthTexture }, uSun: { value: new THREE.Vector2(0.5, 0.5) },
        uDensity: { value: o.density }, uDecay: { value: o.decay }, uThresh: { value: o.threshold }, uClamp: { value: o.clamp },
      },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tColor; uniform sampler2D tDepth; uniform vec2 uSun; uniform float uDensity, uDecay, uThresh, uClamp;
        varying vec2 vUv;
        void main() {
          vec2 delta = ( uSun - vUv ) * uDensity / float( SAMPLES );
          float j = fract( sin( dot( gl_FragCoord.xy, vec2( 12.9898, 78.233 ) ) ) * 43758.5453 );
          vec2 uv = vUv + delta * j;
          float w = 1.0; vec3 acc = vec3( 0.0 );
          for ( int i = 0; i < SAMPLES; i ++ ) {
            uv += delta;
            if ( texture2D( tDepth, uv ).x >= 0.99999 ) {
              vec3 c = texture2D( tColor, uv ).rgb;
              float l = dot( c, vec3( 0.2126, 0.7152, 0.0722 ) );
              acc += c * ( min( max( l - uThresh, 0.0 ), uClamp ) / max( l, 1e-4 ) ) * w;
            }
            w *= uDecay;
          }
          gl_FragColor = vec4( acc / float( SAMPLES ), 1.0 );
        }`,
      depthTest: false, depthWrite: false,
    });
    this.add = new THREE.ShaderMaterial({
      uniforms: { tColor: { value: null }, tShaft: { value: this.rt.texture }, uK: { value: new THREE.Vector3() } },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tColor; uniform sampler2D tShaft; uniform vec3 uK; varying vec2 vUv;
        void main() { gl_FragColor = vec4( texture2D( tColor, vUv ).rgb + texture2D( tShaft, vUv ).rgb * uK, 1.0 ); }`,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(null);
    this.intensity = o.intensity;
    // shaft tint = CFG.sunColor as display components (0xffe2bc -> 1, 0.89, 0.74): warm white of the 39 deg morning sun.
    // Was a fixed (1, 0.86, 0.62) orange written for the 18 deg evening sun; now follows the sun colour if it changes again.
    const sc = CFG.sunColor;
    this.tint = new THREE.Color(((sc >> 16) & 255) / 255, ((sc >> 8) & 255) / 255, (sc & 255) / 255);
  }

  setSize(w, h) { this.rt.setSize(Math.max(8, Math.floor(w * this.o.scale)), Math.max(8, Math.floor(h * this.o.scale))); }

  // sunUv: sun position on screen (0..1); k = 0..1 how much the camera faces the sun
  setSun(sunUv, k) {
    this.shaft.uniforms.uSun.value.copy(sunUv);
    const s = this.intensity * k;
    this.add.uniforms.uK.value.set(this.tint.r * s, this.tint.g * s, this.tint.b * s);
    this.enabledNow = k > 0.02;
  }

  render(renderer, writeBuffer, readBuffer) {
    const q = this.quad;
    if (!this.enabledNow) { // sun behind the camera: pass the picture through untouched
      q.material = COPY; COPY.uniforms.t.value = readBuffer.texture;
      renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); q.render(renderer);
      return;
    }
    this.shaft.uniforms.tColor.value = readBuffer.texture;
    q.material = this.shaft; renderer.setRenderTarget(this.rt); q.render(renderer);
    this.add.uniforms.tColor.value = readBuffer.texture;
    q.material = this.add; renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); q.render(renderer);
  }

  dispose() { this.rt.dispose(); this.shaft.dispose(); this.add.dispose(); this.quad.dispose(); }
}

// Depth of field (off by default): 16-tap gather, blur radius from the distance to the focus plane. Draws to its own target first.
export class DofPass extends Pass {
  constructor(depthTexture, camera, o) {
    super();
    this.camera = camera; this.o = o;
    this.rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthBuffer: false });
    this.mat = new THREE.ShaderMaterial({
      uniforms: {
        tColor: { value: null }, tDepth: { value: depthTexture }, uNear: { value: 0.1 }, uFar: { value: 1000 },
        uFocus: { value: o.focus }, uRange: { value: o.range }, uMax: { value: o.strength }, uTexel: { value: new THREE.Vector2() },
      },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tColor; uniform sampler2D tDepth; uniform float uNear, uFar, uFocus, uRange, uMax; uniform vec2 uTexel;
        varying vec2 vUv;
        float lin( float d ) { float z = d * 2.0 - 1.0; return 2.0 * uNear * uFar / ( uFar + uNear - z * ( uFar - uNear ) ); }
        float coc( vec2 uv ) {
          float z = lin( texture2D( tDepth, uv ).x );
          return uMax * clamp( ( abs( z - uFocus ) - uRange ) / ( uFocus + uRange + 12.0 ), 0.0, 1.0 );
        }
        void main() {
          float c0 = coc( vUv );
          vec3 acc = texture2D( tColor, vUv ).rgb; float wsum = 1.0;
          if ( c0 > 0.5 ) {
            for ( int i = 1; i <= 16; i ++ ) {
              float r = sqrt( float( i ) / 16.0 ) * c0, a = float( i ) * 2.39996;
              vec2 uv = vUv + vec2( cos( a ), sin( a ) ) * r * uTexel;
              float ci = coc( uv ); float w = ci >= r * 0.6 ? 1.0 : 0.0; // do not smear a sharp foreground over the blur
              acc += texture2D( tColor, uv ).rgb * w; wsum += w;
            }
          }
          gl_FragColor = vec4( acc / wsum, 1.0 );
        }`,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.mat);
  }

  setSize(w, h) { this.rt.setSize(w, h); this.mat.uniforms.uTexel.value.set(1 / w, 1 / h); }

  render(renderer, writeBuffer, readBuffer) {
    const u = this.mat.uniforms;
    u.tColor.value = readBuffer.texture; u.uNear.value = this.camera.near; u.uFar.value = this.camera.far;
    u.uFocus.value = this.o.focus; u.uRange.value = this.o.range; u.uMax.value = this.o.strength;
    this.quad.material = this.mat; renderer.setRenderTarget(this.rt); this.quad.render(renderer);
    this.quad.material = COPY; COPY.uniforms.t.value = this.rt.texture;
    renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); this.quad.render(renderer);
    this.quad.material = this.mat;
  }

  dispose() { this.rt.dispose(); this.mat.dispose(); this.quad.dispose(); }
}

// Cascaded sun shadows (three's CSM addon). The single follow-the-bird sun light is switched off while this is on.
// The addon replaces each material's onBeforeCompile, so ours is chained: the original runs first, then CSM's.
// 2026-12-23 "nhìn gần": 4 cascades with a tight first one (CSM_NEAR.splits x maxFar: 28 / 105 / 392 / 1400 m) so shadows near the camera
// are sharp; per-cascade PCF radius (sharp near, softer far: a cheap stand-in for PCSS, which three's hardware-compare shadow sampler
// cannot do) and per-cascade bias in METRES. The addon's single lightFar = 2000 m made bias -0.0002 a 0.4 m depth offset (shadows lifted
// off kerbs and props = peter-panning); each cascade now gets far = margin + its own diameter. ?csmx=0 = the old 3 practical cascades.
export const CSM_NEAR = {
  splits: [0.02, 0.075, 0.28, 1],      // fraction of maxFar where each cascade ends
  radii: [1.0, 1.8, 2.8, 3.8],         // PCF radius (texels) per cascade
  biasM: [0.012, 0.035, 0.1, 0.3],     // depth bias per cascade (m along the light)
  normalBiasM: [0.01, 0.025, 0.08, 0.22], // normal offset per cascade (m)
};

const _lo = new THREE.Matrix4(), _loi = new THREE.Matrix4(), _o0 = new THREE.Vector3(), _up0 = new THREE.Vector3(0, 1, 0), _p0 = new THREE.Vector3(); // = CSM.js light orientation
const CAD_PHASE = [0, 1, 0, 3], CAD_DRIFT = 0.03; // every 2: cascade 1 odd / 2 even frames; every 4: cascade 3 on f % 4 == 1

export class CascadedSun {
  constructor(stage) { this.stage = stage; this.csm = null; this.mats = new Map(); }

  enable(c0, shadowSize) {
    const st = this.stage;
    this.every = Array.isArray(c0.every) ? c0.every : null; // 2026-12-31 maxperf cadence per cascade (?csmcad=0 -> null = all every frame)
    const near = st.params?.get('csmx') !== '0' ? { ...CSM_NEAR, ...(c0.near || {}) } : null;
    const c = near ? { ...c0, cascades: near.splits.length, mode: 'custom' } : c0;
    if (this.csm && (this.csm.cascades !== c.cascades || this.csm.maxFar !== c.maxFar || this._size !== shadowSize)) this.disable();
    if (!this.csm) {
      this._size = shadowSize; this.near = near; this.margin = c.margin;
      this.csm = new CSM({
        camera: st.camera, parent: st.scene, cascades: c.cascades, maxFar: c.maxFar, mode: c.mode, shadowMapSize: shadowSize,
        shadowBias: c.bias, lightDirection: st.sunDir.clone().negate(), lightIntensity: CFG.sunIntensity, lightMargin: c.margin,
        customSplitsCallback: near ? (n, cn, far, target) => { for (const f of near.splits) target.push(f); } : undefined,
      });
      this.csm.fade = !!c.fade;
      this.csm.lights.forEach((l, i) => {
        l.color.set(CFG.sunColor);
        l.shadow.normalBias = near ? near.normalBiasM[i] : c.normalBias; l.shadow.radius = near ? near.radii[i] : c.radius;
        l.castShadow = st.sunCastWanted;
      });
      this.frustums();
    }
    // 2026-12-31 maxperf: own map size per cascade (c0.sizes, ?csmsz=0 = all shadowSize). The near cascade spans ~40 m, so 4096 there is
    // ~1 cm texels and its alpha-tested leaves fill 16 M texels; update() re-snaps such a cascade to its own texel grid (no shimmer).
    this._resnap = false;
    this.csm.lights.forEach((l, i) => {
      const want = (Array.isArray(c0.sizes) && c0.sizes[i]) || shadowSize;
      if (want !== this.csm.shadowMapSize) this._resnap = true;
      if (l.shadow.mapSize.x !== want) { l.shadow.mapSize.set(want, want); if (l.shadow.map) { l.shadow.map.dispose(); l.shadow.map = null; } }
    });
    this.setupMaterials();
  }

  // Call again after anything new is added to the scene (water, late materials).
  setupMaterials() {
    const csm = this.csm;
    if (!csm) return;
    this.stage.scene.traverse((o) => {
      if (!o.isMesh || !o.receiveShadow) return;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (!m || m.isShaderMaterial || this.mats.has(m)) continue;
        const prev = m.onBeforeCompile;
        csm.setupMaterial(m);
        const own = m.onBeforeCompile;
        m.onBeforeCompile = function (shader, renderer) { prev?.call(this, shader, renderer); own.call(this, shader, renderer); };
        this.mats.set(m, prev);
        m.needsUpdate = true;
      }
    });
  }

  update() {
    if (!this.csm) return;
    this.stage.camera.updateMatrixWorld();
    this.csm.update();
    if (this._resnap) this._snap();
    this._cadence();
  }

  // CSM.update snapped every cascade to a shadowMapSize texel grid; a cascade with a smaller map needs its coarser grid (a multiple of
  // the fine one, so flooring the already-snapped centre again is exact).
  _snap() {
    const csm = this.csm, d = csm.lightDirection;
    _lo.lookAt(_o0, d, _up0); _loi.copy(_lo).invert();
    for (const l of csm.lights) {
      const n = l.shadow.mapSize.x;
      if (n === csm.shadowMapSize) continue;
      const sc = l.shadow.camera, tw = (sc.right - sc.left) / n, th = (sc.top - sc.bottom) / n;
      const p = _p0.copy(l.position).applyMatrix4(_loi);
      p.x = Math.floor(p.x / tw) * tw; p.y = Math.floor(p.y / th) * th;
      p.applyMatrix4(_lo);
      l.position.copy(p); l.target.position.copy(p).add(d);
    }
  }

  // 2026-12-31 maxperf: far cascades are redrawn less often (every[i] frames, phases spread over even/odd frames so the cost stays flat;
  // the lake mirror takes even frames). A skipped cascade keeps its old map AND its old matrix (three updates shadow.matrix only when it
  // renders), so its shadows stay anchored to the world: no swimming, only moving casters lag. Redrawn at once when the box CSM wants now
  // has drifted > CAD_DRIFT of its width from the drawn one (fast turn / flight), or the sun moved.
  _cadence() {
    const ls = this.csm.lights, ev = this.every;
    if (!ev) {
      if (this._cadOn) { for (const l of ls) { l.shadow.autoUpdate = true; } this._cadOn = false; }
      return;
    }
    this._cadOn = true;
    const f = (this.stage.frameNo || 0) + 1, dir = this.csm.lightDirection; // render() bumps frameNo after this call
    const sunMoved = !this._dir || this._dir.distanceToSquared(dir) > 1e-8;
    if (sunMoved) (this._dir ||= dir.clone()).copy(dir);
    ls.forEach((l, i) => {
      const sh = l.shadow, e = ev[i] || 1, box = sh.camera.right - sh.camera.left;
      sh.autoUpdate = false;
      const due = e <= 1 || sunMoved || !sh.map || !l.userData.shAt || (f + CAD_PHASE[i % 4]) % e === 0
        || l.userData.shAt.distanceTo(l.position) > box * CAD_DRIFT;
      if (due) { sh.needsUpdate = true; (l.userData.shAt ||= l.position.clone()).copy(l.position); }
    });
  }

  // Shadow depth range per cascade = margin + its diameter, and the bias converted from metres for that range.
  frustums() {
    const csm = this.csm;
    if (!csm) return;
    csm.updateFrustums();
    if (!this.near) return;
    csm.lights.forEach((l, i) => {
      const sc = l.shadow.camera, far = this.margin + (sc.right - sc.left) + 20;
      if (Math.abs(sc.far - far) > 1) { sc.far = far; sc.updateProjectionMatrix(); }
      l.shadow.bias = -this.near.biasM[i] / (far - sc.near);
    });
  }

  disable() {
    if (!this.csm) return;
    for (const [m, prev] of this.mats) {
      m.onBeforeCompile = prev || (() => {});
      if (m.defines) { delete m.defines.USE_CSM; delete m.defines.CSM_CASCADES; delete m.defines.CSM_FADE; }
      m.needsUpdate = true;
    }
    this.mats.clear();
    this.csm.remove();
    for (const l of this.csm.lights) l.dispose?.();
    this.csm.shaders.clear();
    this.csm = null;
  }
}

// Texture sharpness: anisotropy of every texture on scene materials; level null puts the original values back.
const aniso0 = new WeakMap();
export function setAnisotropy(scene, level) {
  scene.traverse((o) => {
    if (!o.isMesh && !o.isPoints) return;
    for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
      if (!m) continue;
      for (const k in m) {
        const t = m[k];
        if (!t || !t.isTexture) continue;
        if (!aniso0.has(t)) aniso0.set(t, t.anisotropy);
        const a = level == null ? aniso0.get(t) : Math.max(aniso0.get(t), level);
        if (a !== t.anisotropy) { t.anisotropy = a; if (t.image && !t.isRenderTargetTexture) t.needsUpdate = true; } // sampler state is applied on upload
      }
    }
  });
}
