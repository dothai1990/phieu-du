// D18 shared material store for streamed tiles (stream.js). Every tile glb brings its own copies of M_bfacade, M_grass...; this swaps them for
// ONE patched instance per (name + GLTFLoader variant flags), so a new tile never creates a material or compiles a shader program.
// Contract (pipeline/README.md "Hợp đồng D18 tile"): tile glb carry NO images; the full materials (textures, MASK alpha) live once in web/assets/materials.glb
// (node Mat_<name>); loadLibrary() reads it, shared() clones the library material per variant (vertexColors / flatShading / side come from the tile's own copy).
// A material missing from the library falls back to adopting the first copy seen. Patches run in the order main.js uses for the v1 city:
// tame -> building shader -> ground shader -> road -> (per tile) AO. Ground overlay layers (grass/pavement/asphalt) get a polygonOffset clone for the merged draw meshes.
import * as THREE from 'three';
import { tameMaterial } from './assets.js';
import { patchBuildingMaterials, isBuildingMaterial, patchRoads, setupAO, wrapAO, atlasUniforms } from './buildingmat.js';
import { patchGroundMaterial, isGrassMaterial, patchPavementMaterial, isPavementMaterial, patchAsphaltMaterial } from './groundmat.js';
import { isWallTexMaterial, patchWallTex } from './wallwear.js';
const GWRAP = new URLSearchParams(location.search).get('gwrap') !== '0' && new URLSearchParams(location.search).get('bao') !== '0'; // ground wrap switch (A/B)
const BWRAP = new URLSearchParams(location.search).get('bwrap') !== '0'; // building group wrap switch (A/B)

const GROUND_OFFSET = { M_grass: 2, M_pavement: 3, M_asphalt: 4 }; // same numbers as assets.js mergeTiles (v1)
const TEX_KEYS = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'aoMap', 'emissiveMap', 'alphaMap', 'bumpMap'];
const rootOf = (m) => ({ traverse: (f) => f({ isMesh: true, material: m }) }); // lets the root-based patchers (buildingmat.js) see one material

export class MaterialStore {
  // ground: patch grass materials with the ground shader (v1: only when the ground textures loaded)
  constructor({ stage, ground = true } = {}) {
    this.ground = ground;
    this.lib = new Map();      // material name -> full material (textures) from materials.glb; never patched or drawn itself
    this.map = new Map();      // key -> shared material
    this.samples = new Map();  // key -> { attrs: [[name, itemSize]], cast, name } of the first mesh using it (for the warm-up primer)
    this.tex = new Set();      // textures held by shared materials (never disposed with a duplicate)
    this.aoMats = new Set();   // shared materials wrapped by setupAO (meshes of later tiles must carry _ao)
    this.stats = { adopted: 0, reused: 0, disposed: 0 };
    this.lateKeys = [];        // keys first seen after freeze() (their shader compiles when first drawn: a hitch the warm-up could not avoid)
    this.frozen = false;
    // quality uniform of the building shader: buildingmat.js registers it per call, so do it once here
    stage?.onQuality?.((q) => { atlasUniforms.uBQ.value = q === 'max' ? 2 : q === 'high' ? 1 : 0; });
  }

  // materials.glb: every mesh under a Mat_* node carries one full material. loader = a GLTFLoader (assets.createGltfLoader).
  async loadLibrary(url, loader) {
    const g = await loader.loadAsync(url);
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) if (m?.name && !this.lib.has(m.name)) { this.lib.set(m.name, m); for (const k of TEX_KEYS) if (m[k]) this.tex.add(m[k]); }
      o.geometry.dispose();
    });
    return this.lib.size;
  }

  _key(m, offset) {
    return `${m.name || m.type}|vc${m.vertexColors ? 1 : 0}|fl${m.flatShading ? 1 : 0}|${m.side}${offset ? '|off' : ''}`;
  }

  _patch(m) {
    tameMaterial(m);
    for (const k of TEX_KEYS) if (m[k]) m[k].anisotropy = 4;
    if (isBuildingMaterial(m)) patchBuildingMaterials(rootOf(m), null);
    if (isWallTexMaterial(m)) patchWallTex(m); // [wallx] anti-repeat on textured wall / roof tiles
    if (this.ground && isGrassMaterial(m)) patchGroundMaterial(m);
    if (this.ground && isPavementMaterial(m)) patchPavementMaterial(m);
    if (m.name === 'M_asphalt' && !(this.ground && patchAsphaltMaterial(m))) patchRoads(rootOf(m)); // D31 street shader (groundmat.js); v2 look without ground
    for (const k of TEX_KEYS) if (m[k]) this.tex.add(m[k]);
  }

  // Shared replacement for material `m` (offset = ground overlay layer, drawn pulled toward the camera). Returns m itself when it is already the shared one.
  shared(m, offset = false, sampleMesh = null) {
    if (!m) return m;
    offset = !!offset && !!GROUND_OFFSET[m.name];
    const key = this._key(m, offset);
    let s = this.map.get(key);
    if (s) {
      if (s !== m) { this._disposeDup(m); this.stats.reused++; }
      return s;
    }
    if (offset) {
      s = this.shared(m, false, null).clone(); // clone shares the textures; clone() does not copy onBeforeCompile, so patch again
      s.polygonOffset = true; s.polygonOffsetFactor = -1; s.polygonOffsetUnits = -GROUND_OFFSET[m.name];
      s.userData = { ...s.userData, groundPatched: false, aoWrapped: false };
      s.name = m.name;
    } else {
      const full = this.lib.get(m.name);
      if (full && full !== m) { // tile copy has no textures: use the library material with this variant's flags
        s = full.clone(); s.vertexColors = m.vertexColors; s.flatShading = m.flatShading; s.side = m.side;
        this._disposeDup(m);
      } else s = m;
    }
    this._patch(s);
    // 2026-12-25: batched Ground_* meshes draw this ground-offset clone, which no tile root holds, so setupAO never wrapped it (shaded streets lost the
    // baked _ao/_gi). Wrap it here; batch.js gives every Ground_* mesh `_ao` = 1 / `_gi` = 0 when the tile has none. ?bao=0 / ?gwrap=0 = old look.
    // Bldg_* group meshes (M_wallwin_*, M_wallbay, M_broof ...) are in the same case: wrap when the sample mesh carries `_ao` (?bwrap=0 = off).
    if (GWRAP && ((offset && this.ground && (s.name === 'M_asphalt' || isPavementMaterial(s) || isGrassMaterial(s))) || (BWRAP && !offset && sampleMesh?.geometry?.attributes?._ao))) wrapAO(s);
    this.map.set(key, s);
    this.stats.adopted++;
    if (this.frozen) { this.lateKeys.push(key); console.warn('stream: material first seen after warm-up (shader compiles on first draw):', key); }
    if (sampleMesh && !this.samples.has(key)) {
      this.samples.set(key, { attrs: Object.entries(sampleMesh.geometry.attributes).map(([n, a]) => [n, a.itemSize]), cast: !!sampleMesh.castShadow, name: m.name, index: !!sampleMesh.geometry.index });
    }
    return s;
  }

  _disposeDup(m) {
    for (const k of TEX_KEYS) {
      const t = m[k];
      if (!t || this.tex.has(t)) continue;
      t.dispose();
      t.image?.close?.(); // ImageBitmap of a duplicate texture (decoded per tile file)
    }
    m.dispose();
    this.stats.disposed++;
  }

  // Swap every mesh material under `root` for the shared one (meshes that are drawn: offset false). Returns the number swapped.
  adopt(root) {
    let n = 0;
    root.traverse((o) => {
      if (!o.isMesh) return;
      const was = o.material;
      if (Array.isArray(was)) o.material = was.map((m) => this.shared(m, false, o));
      else o.material = this.shared(was, false, o);
      if (o.material !== was) n++;
    });
    return n;
  }

  // After a tile's meshes carry their final shared materials: bake-AO wrapper for materials that have `_ao`, and `_ao` = 1 for the meshes of
  // wrapped materials that lack it (a missing attribute reads 0 = fully occluded).
  finishTile(root) {
    setupAO(root);
    root.traverse((o) => {
      if (!o.isMesh || !o.geometry?.attributes?.position) return;
      for (const m of Array.isArray(o.material) ? o.material : [o.material]) {
        if (m?.userData?.aoWrapped) {
          this.aoMats.add(m);
          if (!o.geometry.attributes._ao && !o.userData.collisionOnly) {
            o.geometry.setAttribute('_ao', new THREE.BufferAttribute(new Float32Array(o.geometry.attributes.position.count).fill(1), 1));
          }
        }
      }
    });
  }

  // One tiny hidden-by-position mesh per shared material (same vertex attributes as the first real mesh), kept in `parent` while the scene is
  // compiled/warmed, so every shader program (colour + shadow) exists before the first tile that needs it streams in. Call hidePrimers() afterwards.
  addPrimers(parent) {
    this.primers = this.primers || [];
    for (const [key, smp] of this.samples) {
      if (this.primers.some((p) => p.userData.key === key)) continue;
      const mat = this.map.get(key);
      if (!mat) continue;
      const g = new THREE.BufferGeometry();
      for (const [n, size] of smp.attrs) g.setAttribute(n, new THREE.BufferAttribute(new Float32Array(size * 3), size));
      const p = g.attributes.position.array; p.set([0, -900, 0, 0.001, -900, 0, 0, -900, 0.001]);
      if (smp.index) g.setIndex([0, 1, 2]);
      const mesh = new THREE.Mesh(g, mat);
      mesh.name = 'Primer_' + smp.name;
      mesh.userData.key = key; mesh.userData.primer = true;
      mesh.castShadow = smp.cast; mesh.receiveShadow = true; mesh.matrixAutoUpdate = false;
      parent.add(mesh);
      this.primers.push(mesh);
    }
  }

  hidePrimers() { for (const p of this.primers || []) p.visible = false; }
  showPrimers() { for (const p of this.primers || []) p.visible = true; }

  // After the warm-up: later unseen materials are reported in lateKeys.
  freeze() { this.frozen = true; }
}
