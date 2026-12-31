// Lake surface. Low = standard material with sky reflection + scrolling ripples.
// High = three.js Water (planar reflection of the scene).
import * as THREE from 'three';
import { Water } from 'three/addons/objects/Water.js';
import { CFG } from './config.js';

// Tileable ripple normal map from a sum of integer-frequency sines (no image file needed).
// tilt = RMS slope of the stored normals: Hoan Kiem is a calm lake, so keep it small.
function makeRippleNormalMap(size = 256, tilt = 0.25) {
  const waves = [];
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  for (let i = 0; i < 14; i++) {
    const fx = Math.floor(rnd() * 13) - 6, fy = Math.floor(rnd() * 13) - 6;
    if (!fx && !fy) continue;
    waves.push({ fx, fy, ph: rnd() * 6.283, a: 1 / Math.hypot(fx, fy) });
  }
  const data = new Uint8Array(size * size * 4);
  const k = 6.283185 / size;
  const grad = new Float32Array(size * size * 2);
  let sq = 0;
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      let gx = 0, gy = 0;
      for (const w of waves) {
        const c = Math.cos((w.fx * x + w.fy * y) * k + w.ph) * w.a * k;
        gx += c * w.fx; gy += c * w.fy;
      }
      const j = (y * size + x) * 2;
      grad[j] = gx; grad[j + 1] = gy;
      sq += gx * gx + gy * gy;
    }
  }
  const s = tilt / Math.sqrt(sq / (size * size * 2) || 1);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const j = (y * size + x) * 2;
      const nx = -grad[j] * s, ny = -grad[j + 1] * s, nz = 1;
      const l = Math.hypot(nx, ny, nz);
      const i = (y * size + x) * 4;
      data[i] = (nx / l * 0.5 + 0.5) * 255;
      data[i + 1] = (ny / l * 0.5 + 0.5) * 255;
      data[i + 2] = (nz / l * 0.5 + 0.5) * 255;
      data[i + 3] = 255;
    }
  }
  const tex = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
  tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
  tex.magFilter = THREE.LinearFilter;
  tex.minFilter = THREE.LinearMipmapLinearFilter;
  tex.generateMipmaps = true;
  tex.anisotropy = 4;
  tex.needsUpdate = true;
  return tex;
}

// worldGeom: any geometry whose x/z positions outline the lake (y ignored).
// Result lies in the local XY plane so the mesh can be rotated -90 deg about X (Water.js needs that).
export function footprintToXY(worldGeom) {
  const pos = worldGeom.attributes.position;
  const n = pos.count;
  const p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { p[i * 3] = pos.getX(i); p[i * 3 + 1] = -pos.getZ(i); p[i * 3 + 2] = 0; }
  let idx;
  if (worldGeom.index) idx = Array.from(worldGeom.index.array);
  else { idx = []; for (let i = 0; i < n; i++) idx.push(i); }
  let area = 0;
  for (let i = 0; i < idx.length; i += 3) {
    const a = idx[i] * 3, b = idx[i + 1] * 3, c = idx[i + 2] * 3;
    area += (p[b] - p[a]) * (p[c + 1] - p[a + 1]) - (p[c] - p[a]) * (p[b + 1] - p[a + 1]);
  }
  if (area < 0) for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(p, 3));
  g.setIndex(idx);
  // flat +Z normals (lit materials render black without them)
  const nrm = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) nrm[i * 3 + 2] = 1;
  g.setAttribute('normal', new THREE.BufferAttribute(nrm, 3));
  g.computeBoundingBox();
  g.computeBoundingSphere();
  return g;
}

// 2026-12-28 review: lake read olive-brown (b/r 0.99 vs photo 1.07). New body colour 0x648682, bluer sky tint, neutral sun. ?lk=0 = the old look.
// Measured with light plan B: lakeN box rgb (163,170,161) -> (176,186,189), photo (164,178,176); data/work/quick_1228/lakestats.py.
const LK_NEW = (() => { try { return new URLSearchParams(location.search).get('lk') !== '0'; } catch (e) { return true; } })();

// 2026-12-30 perf: the mirror (110-370 draw calls) is re-rendered every `every` frames (cfg.water.every, Cao 2) and reused in between: textureMatrix maps the
// world points of the water plane, so a reused picture stays anchored. At once when the camera moved > 1.5 m, turned > 2.5 deg or changed lens. A little wider
// lens (MIRROR_PAD) keeps the screen edges covered while turning. ?mirror=1 = every frame, no padding (old path), ?mirror=<n> = every n-th frame.
const MIRROR_Q = (() => { try { return parseInt(new URLSearchParams(location.search).get('mirror'), 10); } catch (e) { return NaN; } })();
const MIRROR_PAD = 0.92, MIRROR_STEP = 1.5, MIRROR_COS = Math.cos(THREE.MathUtils.degToRad(2.5));
const _mp = new THREE.Vector3(), _md = new THREE.Vector3();

export class Lake {
  constructor(stage, geomXY, y = CFG.lakeY) {
    this.stage = stage;
    this.normals = makeRippleNormalMap();
    this.group = new THREE.Group();
    this.group.rotation.x = -Math.PI / 2;
    this.group.position.y = y;
    this.group.updateMatrixWorld(true);

    // UV from world position so any source geometry works
    const uv = new Float32Array(geomXY.attributes.position.count * 2);
    const pos = geomXY.attributes.position;
    for (let i = 0; i < pos.count; i++) { uv[i * 2] = pos.getX(i) * 0.2; uv[i * 2 + 1] = pos.getY(i) * 0.2; } // 5 m tile: fine ripples
    geomXY.setAttribute('uv', new THREE.BufferAttribute(uv, 2));

    const nm = this.normals.clone();
    nm.needsUpdate = true;
    nm.repeat.set(1, 1);
    this.lowTex = nm;
    this.low = new THREE.Mesh(geomXY, new THREE.MeshStandardMaterial({
      color: 0x5d6e4e, roughness: 0.03, metalness: 0.5, normalMap: nm,
      normalScale: new THREE.Vector2(0.17, 0.17), envMapIntensity: 1.25, side: THREE.DoubleSide,
    }));
    this.low.name = 'LakeSurface';
    this.low.receiveShadow = true;
    this.group.add(this.low);
    this.high = null;
    this.reflectionHide = []; // meshes main.js wants out of the mirror pass
    this.reflectionHooks = []; // {before(camera), after()}: swap content for the mirror pass (trees -> impostors)
    this.geom = geomXY;
    { // xz box of the water (world metres): the mirror pass skips what is far from it (distToWater)
      let x0 = 1e9, z0 = 1e9, x1 = -1e9, z1 = -1e9;
      for (let i = 0; i < pos.count; i++) { const x = pos.getX(i), z = -pos.getY(i); x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); }
      this.box = x0 > x1 ? [0, 0, 0, 0] : [x0, z0, x1, z1];
    }
    this.t = 0;
    stage.scene.add(this.group);
    this.group.updateMatrixWorld(true);
    stage.onQuality((q, cfg) => this.setQuality(cfg));
  }

  setQuality(cfg) {
    const wx = cfg.water; // D22 (max) / D31 (high): blurred mirror, extra ripple detail (max: trees/grass drawn in it)
    const look = CFG.lookOn !== false; // D31 murky lake (?look=0 = before)
    const key = cfg.waterRes + (wx ? 'x' + (wx.taps || 12) : '') + (look ? 'L' : '');
    if (this.high && this.highKey !== key) { this.group.remove(this.high); this.high.material.dispose(); this.high = null; } // mirror size / shader changed
    for (const t of [this.normals, this.lowTex]) t.anisotropy = cfg.anisotropy || 4;
    if (cfg.reflection && !this.high) {
      const w = new Water(this.geom, {
        textureWidth: cfg.waterRes, textureHeight: cfg.waterRes,
        waterNormals: this.normals, sunDirection: this.stage.sunDir.clone(), sunColor: LK_NEW ? 0xfff4ea : 0xffe2b8,
        waterColor: look ? (LK_NEW ? 0x648682 : 0x6a7a68) : 0x3a5030, distortionScale: look ? 0.06 : 0.25, // 2026-12-24 photo-match: was 0x3b4d33 / 0.11 (too dark, choppy) fog: true, alpha: 0.96,
      });
      w.material.uniforms.size.value = 20; // normal map tile ~5 m: 2026-12-25 small ripples like the photos (12 on 2026-12-24 gave long wavy ones)
      // stronger mirror at steep angles (stock rf0 = 0.02 reads as dark open water)
      // and tint the mirrored sky slightly green-brown
      w.material.fragmentShader = w.material.fragmentShader
        .replace('float rf0 = 0.02;', 'float rf0 = 0.14;')
        .replace('reflectionSample + specularLight', 'reflectionSample * vec3( 0.72, 0.84, 0.62 ) + specularLight');
      if (look) this._patchLook(w);
      if (wx) this._patchMax(w, wx);
      this.highKey = key;
      const orig = w.onBeforeRender;
      this._mF = undefined; // new target: render at once
      w.onBeforeRender = (renderer, scene, camera) => {
        const every = MIRROR_Q >= 1 ? MIRROR_Q : (CFG.active?.water?.every || 1);
        if (every > 1 && !this._mirrorDue(camera, every)) return; // keep the last picture and its matrix
        // reflection pass without ground tiles / far tiles (they cannot show up in it)
        const keepGrass = CFG.active?.water?.grass ? this.stage.grassRoot : null; // max: grass stays in the mirror
        const hide = this.reflectionHide.filter((m) => m !== keepGrass);
        const prev = hide.map((m) => m.visible); // grass may already be switched off (enabled=false)
        for (const m of hide) m.visible = false;
        for (const h of this.reflectionHooks) h.before(camera);
        const am = scene.matrixWorldAutoUpdate, e = camera.projectionMatrix.elements, e0 = e[0], e5 = e[5];
        if (every > 1) { scene.matrixWorldAutoUpdate = false; e[0] *= MIRROR_PAD; e[5] *= MIRROR_PAD; } // matrices are current: the outer render just updated them
        orig.call(w, renderer, scene, camera);
        scene.matrixWorldAutoUpdate = am; e[0] = e0; e[5] = e5;
        for (const h of this.reflectionHooks) h.after();
        hide.forEach((m, i) => { m.visible = prev[i]; });
      };
      // 2026-12-24: the mirror lake (Cao/Tối đa) takes tree/building sun shadows. The stock shader scaled body + sun diffuse by the
      // shadow mask (black water); now: sun diffuse + sun glint go, sky-lit body keeps uShAmb, reflection dims a little. ?lakeshadow=0 = old.
      const lakeShadow = new URLSearchParams(location.search).get('lakeshadow') !== '0';
      if (lakeShadow) this._patchShadow(w);
      w.receiveShadow = lakeShadow;
      this.high = w;
      this.group.add(w);
    }
    if (this.high) this.high.visible = cfg.reflection;
    this.low.visible = !cfg.reflection;
  }

  // true = draw the mirror this frame (cadence on stage.frameNo, even frames; the shadow map takes the odd ones)
  _mirrorDue(camera, every) {
    const f = this.stage.frameNo || 0, e0 = camera.projectionMatrix.elements[0];
    _mp.setFromMatrixPosition(camera.matrixWorld); camera.getWorldDirection(_md);
    const due = this._mF === undefined || f % every === 0 || f - this._mF > every || Math.abs(e0 - this._mE) > 1e-3
      || _mp.distanceToSquared(this._mP) > MIRROR_STEP * MIRROR_STEP || _md.dot(this._mD) < MIRROR_COS;
    if (!due) return false;
    this._mF = f; this._mE = e0; (this._mP ||= new THREE.Vector3()).copy(_mp); (this._mD ||= new THREE.Vector3()).copy(_md);
    return true;
  }

  // D31 (high + max): Hoan Kiem is opaque jade/olive-green water. Body colour lit by the sky instead of the stock view-dependent scatter,
  // lower Fresnel floor (looking down shows the murky body, grazing angles mirror the city), reflections dimmed by the murk (brown-green, not
  // lime), and the ripple strength varies over ~250 m patches (calm glassy areas next to wind-ruffled ones) so the normal map tiling breaks up.
  _patchLook(w) {
    const u = w.material.uniforms;
    // 2026-12-24 photo-match (light_1224): the lake read dark and mirror-like next to the photos (real: pale opaque jade, soft reflections).
    // uBody 0.6 -> 0.95 with a lighter waterColor; uRefMax caps the Fresnel mirror at grazing angles so the body always shows through.
    u.uBody = { value: LK_NEW ? 1.05 : 1.1 }; // 2026-12-25 tune l2 (was 0.95): // body brightness (linear gain on waterColor: the HDR scene is lit with sun 3.4 + sky)
    u.uRefMax = { value: LK_NEW ? 0.5 : 0.45 }; // main 2026-12-25 (l2 0.35 read olive/dark vs the pale photo; was 0.6): opaque grey-green body, soft shore mirror, clouds barely
    u.uTint = { value: LK_NEW ? new THREE.Vector3(0.78, 0.86, 0.88) : new THREE.Vector3(0.62, 0.76, 0.72) }; // main 2026-12-25: more blue, l2 (0.66, 0.76, 0.6) read khaki (was 0.8, 0.86, 0.7)
    w.material.fragmentShader = w.material.fragmentShader
      .replace('uniform float time;', 'uniform float time; uniform float uBody; uniform vec3 uTint; uniform float uRefMax;')
      .replace('vec3 surfaceNormal = normalize( noise.xzy * vec3( 1.5, 1.0, 1.5 ) );', `float calm = texture2D( normalSampler, worldPosition.xz * 0.0041 + vec2( time * 0.011, time * 0.007 ) ).r;
					float rip = mix( 0.22, 0.75, smoothstep( 0.38, 0.66, calm ) ); // was 0.28..1.05
					vec3 surfaceNormal = normalize( noise.xzy * vec3( 1.5 * rip, 1.0, 1.5 * rip ) );`)
      .replace('float rf0 = 0.14;', 'float rf0 = 0.06;')
      .replace('float reflectance = rf0 + ( 1.0 - rf0 ) * pow( ( 1.0 - theta ), 5.0 );', 'float reflectance = min( rf0 + ( 1.0 - rf0 ) * pow( ( 1.0 - theta ), 5.0 ), uRefMax );')
      .replace('vec3 scatter = max( 0.0, dot( surfaceNormal, eyeDirection ) ) * waterColor;', 'vec3 scatter = waterColor * uBody * ( 0.75 + 0.25 * eyeDirection.y );')
      .replace('reflectionSample * vec3( 0.72, 0.84, 0.62 ) + specularLight', 'reflectionSample * uTint + specularLight * 0.6');
  }

  _patchShadow(w) {
    w.material.uniforms.uShAmb = { value: 0.42 }; // body brightness left in full shadow (sky light only)
    const fs = w.material.fragmentShader;
    const at = 'vec3 albedo = mix( ( sunColor * diffuseLight * 0.3 + scatter ) * getShadowMask(),';
    if (!fs.includes(at)) { console.warn('water: shadow patch skipped (shader changed)'); return; }
    w.material.fragmentShader = fs
      .replace('uniform float time;', 'uniform float time; uniform float uShAmb;')
      .replace(at, `float shM = getShadowMask();
					specularLight *= shM; reflectionSample *= mix( 0.85, 1.0, shM );
					vec3 albedo = mix( sunColor * diffuseLight * 0.3 * shM + scatter * mix( uShAmb, 1.0, shM ),`);
  }

  // Shader additions for cfg.water (max, and high since D31): roughness blur of the mirror (taps, wider with distance) and a finer ripple layer.
  _patchMax(w, wx) {
    const taps = wx.taps || 12;
    const u = w.material.uniforms;
    u.uBlur = { value: new THREE.Vector2(wx.blur / w.material.uniforms.mirrorSampler.value.image.width, wx.blur / w.material.uniforms.mirrorSampler.value.image.height) };
    u.uDetail = { value: wx.detail };
    w.material.fragmentShader = w.material.fragmentShader
      .replace('uniform float time;', 'uniform float time; uniform vec2 uBlur; uniform float uDetail;')
      .replace('return noise * 0.5 - 1.0;', `noise += ( texture2D( normalSampler, uv / vec2( 29.0, 31.0 ) + vec2( time / 23.0, - time / 27.0 ) ) - 0.5 ) * 2.0 * uDetail;
					return noise * 0.5 - 1.0;`)
      .replace('vec3 reflectionSample = vec3( texture2D( mirrorSampler, mirrorCoord.xy / mirrorCoord.w + distortion ) );', `vec2 muv = mirrorCoord.xy / mirrorCoord.w + distortion;
					vec3 reflectionSample = vec3( texture2D( mirrorSampler, muv ) );
					{
						vec2 br = uBlur * ( 0.45 + 0.55 * smoothstep( 8.0, 160.0, distance ) );
						for ( int i = 0; i < ${taps}; i ++ ) {
							float a = float( i ) * 2.39996, r = sqrt( ( float( i ) + 0.5 ) / ${taps.toFixed(1)} );
							reflectionSample += texture2D( mirrorSampler, muv + vec2( cos( a ), sin( a ) ) * r * br ).rgb;
						}
						reflectionSample /= ${(taps + 1).toFixed(1)};
					}`);
  }

  update(dt) {
    this.t += dt;
    this.lowTex.offset.set(this.t * 0.004, this.t * 0.0025);
    if (this.high) this.high.material.uniforms.time.value += dt * 0.12; // slow drift
  }

  // Distance (m, xz) from a point to the water's bounding box (0 inside): D18 mirror culling of tiles / meshes far from the water.
  distToWater(x, z) {
    const b = this.box;
    return Math.hypot(Math.max(b[0] - x, 0, x - b[2]), Math.max(b[1] - z, 0, z - b[3]));
  }

  // Meshes usable for raycasts (surface height test)
  get rayMesh() { return this.low; }
}
