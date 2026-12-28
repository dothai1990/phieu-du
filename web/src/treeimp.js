// Impostor baking (LOD1): renders a tree model from NV azimuths into two atlases (albedo, model-space normal) at load time.
// Done in the browser from the same meshes as LOD0, so colours/AO/leaf layout match exactly and no extra files ship.
import * as THREE from 'three';

export const NV = 8;          // azimuth views
export const TS = 160;        // tile size in px
export const EL = 25 * Math.PI / 180; // camera elevation of the baked views
export const MIP = new URLSearchParams(location.search).get('impmip') !== '0';

const VS = `
varying vec2 vUv; varying vec3 vN; varying vec4 vCol;
void main() { vUv = uv; vN = normal; vCol = color; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }`;
const FS_ALB = `
uniform sampler2D map; uniform vec3 tint; uniform float useMap; uniform float cut;
varying vec2 vUv; varying vec3 vN; varying vec4 vCol;
void main() {
  vec4 c = useMap > 0.5 ? texture2D( map, vUv ) : vec4( 1.0 );
  if ( c.a < cut ) discard;
  gl_FragColor = vec4( c.rgb * vCol.rgb * 1.275 * tint, 1.0 );
}`;
const FS_NOR = `
uniform sampler2D map; uniform float useMap; uniform float cut;
varying vec2 vUv; varying vec3 vN; varying vec4 vCol;
void main() {
  if ( useMap > 0.5 && texture2D( map, vUv ).a < cut ) discard;
  gl_FragColor = vec4( normalize( vN ) * 0.5 + 0.5, 1.0 );
}`;

function bakeMat(fs, map, tint, leaf) {
  return new THREE.ShaderMaterial({
    vertexShader: VS, fragmentShader: fs, vertexColors: true, side: THREE.DoubleSide,
    uniforms: { map: { value: map }, tint: { value: new THREE.Vector3(...tint) }, useMap: { value: 1 }, cut: { value: leaf ? 0.45 : 0.5 } },
  });
}

// parts: [{geometry, map, tint:[r,g,b], leaf:boolean}]. Returns textures + the quad size to draw them with.
export function bakeImpostor(renderer, parts) {
  // exact extents of the model over all azimuths (orthographic camera looks at the trunk axis from EL)
  let rr = 0, vmax = -1e9, vmin = 1e9;
  const cs = Math.cos(EL), sn = Math.sin(EL);
  for (const p of parts) {
    const a = p.geometry.attributes.position;
    for (let i = 0; i < a.count; i++) {
      const x = a.getX(i), y = a.getY(i), z = a.getZ(i), r = Math.hypot(x, z);
      if (r > rr) rr = r;
      vmax = Math.max(vmax, cs * y + sn * r); vmin = Math.min(vmin, cs * y - sn * r);
    }
  }
  const hw = rr * 1.03, pad = (vmax - vmin) * 0.02;
  vmax += pad; vmin -= pad;
  // 2026-12-24: mipmapped. Without mips a far impostor (4x minified at 250 m) samples random texels and the alpha cut sparkles
  // every frame under TAA jitter / camera motion ("trees flicker at a distance"). ?impmip=0 = old (A/B).
  const mk = (srgb) => {
    const rt = new THREE.WebGLRenderTarget(NV * TS, TS, { depthBuffer: true, generateMipmaps: MIP, minFilter: MIP ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter, magFilter: THREE.LinearFilter });
    rt.texture.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    return rt;
  };
  const rtA = mk(true), rtN = mk(false);
  const cam = new THREE.OrthographicCamera(-hw, hw, vmax, vmin, 0.1, 2 * (rr + vmax + 50));
  const D = rr + vmax + 25;
  const scene = new THREE.Scene();
  const dummyMats = [];
  const keep = {
    target: renderer.getRenderTarget(), cc: renderer.getClearColor(new THREE.Color()), ca: renderer.getClearAlpha(), ac: renderer.autoClear,
    shadow: renderer.shadowMap.autoUpdate,
  };
  renderer.shadowMap.autoUpdate = false;
  renderer.autoClear = false;
  for (const [rt, fs, bg] of [[rtA, FS_ALB, [0.2, 0.28, 0.12]], [rtN, FS_NOR, [0.5, 0.75, 0.5]]]) {
    scene.clear();
    for (const p of parts) {
      const m = bakeMat(fs, p.map, p.tint, p.leaf);
      dummyMats.push(m);
      if (!p.map) m.uniforms.useMap.value = 0;
      scene.add(new THREE.Mesh(p.geometry, m));
    }
    rt.scissorTest = true;
    renderer.setClearColor(new THREE.Color(...bg), 0);
    rt.viewport.set(0, 0, NV * TS, TS); rt.scissor.set(0, 0, NV * TS, TS);
    renderer.setRenderTarget(rt);
    renderer.clear(true, true, false);
    for (let k = 0; k < NV; k++) {
      const az = (k / NV) * Math.PI * 2;
      cam.position.set(Math.sin(az) * Math.cos(EL) * D, Math.sin(EL) * D, Math.cos(az) * Math.cos(EL) * D);
      cam.up.set(0, 1, 0); cam.lookAt(0, 0, 0); cam.updateMatrixWorld(true);
      // per-tile viewport on the target itself (renderer.setViewport would be scaled by the pixel ratio)
      rt.viewport.set(k * TS, 0, TS, TS); rt.scissor.set(k * TS, 0, TS, TS);
      renderer.setRenderTarget(rt);
      renderer.clear(false, true, false);
      renderer.render(scene, cam);
    }
  }
  scene.clear();
  for (const m of dummyMats) m.dispose();
  renderer.setRenderTarget(keep.target);
  renderer.setClearColor(keep.cc, keep.ca); renderer.autoClear = keep.ac; renderer.shadowMap.autoUpdate = keep.shadow;
  return { alb: rtA.texture, nor: rtN.texture, rts: [rtA, rtN], quad: new THREE.Vector3(2 * hw, (vmax - vmin) / cs, ((vmax + vmin) / 2) / cs) };
}
