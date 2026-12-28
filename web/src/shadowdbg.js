// ?shadowmapdbg=1 (or =4 to zoom 4x on the map centre): draws every sun shadow map (Cao: 1 map, Tối đa: one per CSM cascade)
// in a strip at the bottom-left of the screen, so you can see which objects reach the shadow pass and where.
// Depth is drawn as 6 m grey bands with orange edges at depth jumps; purple = nothing drawn (far plane).
import * as THREE from 'three';

const P = new URLSearchParams(location.search).get('shadowmapdbg');

export function installShadowMapDebug(renderer) {
  if (!P || !renderer || renderer.__shadowMapDbg) return;
  renderer.__shadowMapDbg = true;
  const zoom = Math.max(1, Number(P) || 1);
  const mat = new THREE.ShaderMaterial({
    uniforms: { tD: { value: null }, uNear: { value: 1 }, uFar: { value: 900 }, uZoom: { value: zoom }, uRamp: { value: new THREE.Vector2(...(new URLSearchParams(location.search).get('smramp') || '0,0').split(',').map(Number)) } },
    vertexShader: 'varying vec2 vUv; void main() { vUv = uv; gl_Position = vec4( position.xy * 2.0, 0.0, 1.0 ); }',
    fragmentShader: `
uniform sampler2D tD; uniform float uNear, uFar, uZoom; uniform vec2 uRamp; varying vec2 vUv;
void main() {
  vec2 uv = ( vUv - 0.5 ) / uZoom + 0.5;
  float d = texture2D( tD, uv ).r;
  float lin = uNear + d * ( uFar - uNear );
  float e = clamp( fwidth( lin ) * 0.6 - 0.2, 0.0, 1.0 );
  vec3 c = d > 0.99999 ? vec3( 0.25, 0.0, 0.35 ) : vec3( 0.3 + 0.45 * fract( lin / 6.0 ) );
  if ( uRamp.y > uRamp.x && d < 0.99999 ) { float t = clamp( ( lin - uRamp.x ) / ( uRamp.y - uRamp.x ), 0.0, 1.0 ); c = clamp( vec3( 1.5 - abs( 4.0 * t - 3.0 ), 1.5 - abs( 4.0 * t - 2.0 ), 1.5 - abs( 4.0 * t - 1.0 ) ), 0.0, 1.0 ); e = 0.0; } // &smramp=lo,hi: blue (near light) -> red (far), metres
  gl_FragColor = vec4( mix( c, vec3( 1.0, 0.45, 0.1 ), e ), 1.0 );
}`,
    depthTest: false, depthWrite: false,
  });
  const quad = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), mat);
  quad.frustumCulled = false;
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  const gl = renderer.getContext();
  // &smbox=x,z[,h]: a red test post (0.6 m wide) as a plain shadow caster, to tell a receiver problem from a caster problem.
  const bp = new URLSearchParams(location.search).get('smbox')?.split(',').map(Number);
  const box = bp ? new THREE.Mesh(new THREE.BoxGeometry(0.6, bp[2] || 12, 0.6), new THREE.MeshStandardMaterial({ color: 0xff2020 })) : null;
  if (box) { box.position.set(bp[0], (bp[2] || 12) / 2, bp[1]); box.castShadow = true; box.receiveShadow = true; box.name = 'ShadowTestPost'; }
  let lights = [], busy = false;
  const setCompare = (tex, on) => {
    const t = renderer.properties.get(tex).__webglTexture;
    if (!t) return false;
    renderer.state.bindTexture(gl.TEXTURE_2D, t);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, on ? gl.COMPARE_REF_TO_TEXTURE : gl.NONE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, on ? gl.LINEAR : gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, on ? gl.LINEAR : gl.NEAREST);
    return true;
  };
  // Sequence of shadow-map renders in the last frames: which scene render triggered it and how many tree instances it drew.
  const seq = [];
  const sm = renderer.shadowMap, smOrig = sm.render.bind(sm);
  let cur = null;
  sm.render = (ls, scene, camera) => {
    if (sm.enabled && (sm.autoUpdate || sm.needsUpdate) && ls.length && cur) {
      let n = 0, m = 0;
      cur.traverseVisible((o) => {
        const k = o.castShadow && o.customDepthMaterial?.customProgramCacheKey?.();
        if (k && /^tree/.test(k)) { m++; n += o.geometry.instanceCount ?? 0; }
      });
      seq.push({ ov: !!cur.overrideMaterial, cam: camera.type[0] + Math.round(camera.position.y), meshes: m, inst: n });
      if (seq.length > 8) seq.shift();
    }
    return smOrig(ls, scene, camera);
  };
  // &smov=0: the override (GTAO normal) render keeps the shadow map of the main render, so the strip shows what the ground sampled.
  const keepOv = new URLSearchParams(location.search).get('smov') === '0';
  const orig = (scene, camera) => {
    const c0 = cur, au = sm.autoUpdate; cur = scene.isScene ? scene : null;
    if (keepOv && scene.overrideMaterial) sm.autoUpdate = false;
    try { renderer.__smdbgRender(scene, camera); } finally { cur = c0; sm.autoUpdate = au; }
  };
  renderer.__smdbgRender = renderer.render.bind(renderer);
  renderer.render = (scene, camera) => {
    if (busy) return orig(scene, camera);
    if (scene.isScene && camera.isPerspectiveCamera && camera.position.y > -0.5) {
      if (box && !box.parent) scene.add(box);
      lights = [];
      scene.traverseVisible((o) => { if (o.isDirectionalLight && o.castShadow) lights.push(o); });
    }
    orig(scene, camera);
    if (renderer.getRenderTarget() !== null || !lights.length) return;
    busy = true;
    const vp = renderer.getViewport(new THREE.Vector4()), ac = renderer.autoClear;
    renderer.autoClear = false;
    const s = Math.min(Math.floor(renderer.domElement.clientWidth / Math.max(lights.length, 2)) - 4, 360);
    lights.forEach((l, i) => {
      const tex = l.shadow.map?.depthTexture;
      if (!tex || !setCompare(tex, false)) return;
      mat.uniforms.tD.value = tex; mat.uniforms.uNear.value = l.shadow.camera.near; mat.uniforms.uFar.value = l.shadow.camera.far;
      renderer.setViewport(4 + i * (s + 4), 4, s, s);
      orig(quad, cam);
      setCompare(tex, true);
    });
    renderer.setViewport(vp); renderer.autoClear = ac;
    busy = false;
    window.__shadowMapDbg = { seq: seq.slice(), lights: null };
    window.__shadowMapDbg.lights = lights.map((l) => ({ ext: l.shadow.camera.right, near: l.shadow.camera.near, far: l.shadow.camera.far, size: l.shadow.mapSize.x,
      pos: l.position.toArray().map((v) => +v.toFixed(1)), tgt: l.target.position.toArray().map((v) => +v.toFixed(1)), bias: l.shadow.bias, nb: l.shadow.normalBias,
      mw: new THREE.Vector3().setFromMatrixPosition(l.matrixWorld).toArray().map((v) => +v.toFixed(1)), tmw: new THREE.Vector3().setFromMatrixPosition(l.target.matrixWorld).toArray().map((v) => +v.toFixed(1)),
      camDir: l.shadow.camera.getWorldDirection(new THREE.Vector3()).toArray().map((v) => +v.toFixed(3)), parent: l.parent?.type }));
  };
}
