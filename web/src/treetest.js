// Dev page: lines up every species/variant (LOD by distance) on a lawn. URL: treetest.html?cx=&cy=&cz=&tx=&ty=&tz=&lod=0|1&sp=<species>&post=0
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { buildTreesFromModels } from './trees.js';

const q = new URLSearchParams(location.search);
const num = (k, d) => (q.has(k) ? Number(q.get(k)) : d);
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true });
renderer.setSize(innerWidth, innerHeight, false);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.9;
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9fb8d0); scene.fog = new THREE.FogExp2(0xa9b6be, 0.0012);
scene.add(new THREE.HemisphereLight(0xcfe2ff, 0x4a4a30, 0.9));
const sun = new THREE.DirectionalLight(0xffd2a0, 3.0);
sun.position.set(-60, 40, 30); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -80, right: 80, top: 80, bottom: -80, near: 1, far: 300 });
sun.shadow.bias = -0.0003; sun.shadow.normalBias = 0.035; scene.add(sun, sun.target);
const ground = new THREE.Mesh(new THREE.PlaneGeometry(2000, 2000).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x55703a, roughness: 1 }));
ground.receiveShadow = true; scene.add(ground);
const camera = new THREE.PerspectiveCamera(62, innerWidth / innerHeight, 0.06, 3800);
camera.position.set(num('cx', 0), num('cy', 3), num('cz', 40));
camera.lookAt(num('tx', 0), num('ty', 6), num('tz', 0));
scene.add(camera);

const gltf = await new GLTFLoader().loadAsync('assets/trees_models.glb');
const lib = await (await fetch('assets/trees/lib.json')).json();
const list = [];
const only = q.get('sp');
let idx = 0;
const from = num('from', 0), to = num('to', 999), gap = num('gap', 24);
for (const sp of lib.species) {
  if (only && only !== sp.id) continue;
  sp.variants.forEach((v, i) => {
    if (idx >= from && idx < to) list.push({ x: (idx - from) * gap, z: 0, y: 0, h: num('h', 0) || v.H, s: sp.id, v: i, yaw: num('yaw', 0) });
    idx++;
  });
}
const group = buildTreesFromModels(list, gltf, { shadows: true, renderer });
scene.add(group);
const app = window.__app = { ready: false, frames: 0, glRenderer: '', perfReset() { this.t = []; }, perfRead() { const a = this.t || []; return { frames: a.length, avgMs: a.reduce((s, x) => s + x, 0) / Math.max(1, a.length) }; }, stats: group.userData.stats, t: [] };
app.glRenderer = renderer.getContext().getParameter(renderer.getContext().RENDERER);
let tp = performance.now();
renderer.setAnimationLoop(() => {
  const now = performance.now(); app.t.push(now - tp); tp = now;
  renderer.render(scene, camera);
  app.frames++;
  if (!app.ready && group.userData.stats.ready && group.userData.stats.baked) app.ready = true;
});
