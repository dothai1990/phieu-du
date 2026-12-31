// Entry: builds the stage, loads assets (or placeholders), runs the loop.
// Debug URL params: autostart=1, cam=overview|fly|landed|thaprua|thehuc|street, q=low|high, x/y/z, yaw/pitch (degrees), selftest=1, fps=1,
// stream=0 (v1 whole-city files; default = tile streaming whenever the manifest has a region.json), region=<id>, spawn=<id>
import * as THREE from 'three';
import { CFG, DEFAULT_ATTRIBUTION, boundsFromManifest } from './config.js';
import { Stage } from './stage.js';
import { Lake, footprintToXY } from './water.js';
import { World } from './world.js';
import { Input } from './input.js';
import { Pigeon } from './pigeon.js';
import { Characters, wantedChar, saveChar } from './characters.js';
import { Player } from './player.js';
import { UI } from './ui.js';
import { buildPlaceholder } from './placeholder.js';
import { scanFlat, nodePos, pickStreet, underName } from './probe.js';
import { buildTrees, buildTreesFromModels, buildTreesFallbackStream, parseTrees } from './trees.js';
import { GrassSystem } from './grass.js';
import { loadGroundTextures, patchGroundMaterial, isGrassMaterial, patchPavementMaterial, isPavementMaterial, buildWetField } from './groundmat.js';
import { loadAssets, prepareStatic, mergeTiles, extractWater, attributionList, fetchManifest, loadRegion, loadRegionFeatures, createGltfLoader } from './assets.js';
import { TileStream } from './stream.js';
import { installLandmarkCull } from './landmarkcull.js';
import { TileMaskBounds } from './bounds.js';
import { MaterialStore } from './materials.js';
import { patchBuildingMaterials, patchRoads, setupAO, setNearDetail, setRoofProps, aoUniform } from './buildingmat.js';
import { giU, updateGIColor } from './gi.js';
import { NearDetail } from './neardetail.js';
import { initFacadeAtlas, useAtlasOnNear } from './facadeatlas.js';
import { RoofProps } from './props.js';
import { Bikes } from './bikes.js';
import { patchLandmarkGlass } from './glass.js'; // 2026-12-30 t1230: GLASS2 look on landmark M_IcoGlass (?lmglass=0 = old)
import { chooseStart, skipStart, wireWhereLink } from './startscreen.js'; // D29 start screen
import { Places } from './places.js'; import { Gallery } from './gallery.js'; import { LeaveGuard } from './leaveguard.js'; // D32

const params = new URLSearchParams(location.search);
if (params.has('selftest')) performance.setResourceTimingBufferSize(4000); // selftest lists the fetched files (the default buffer holds 250)
const ui = new UI();
const canvas = document.getElementById('c');
const app = { params, ui };
window.__app = app;
window.__errors = [];
window.addEventListener('error', (e) => window.__errors.push(String(e.message)));
window.addEventListener('unhandledrejection', (e) => window.__errors.push(String(e.reason)));

let stage;
try {
  stage = new Stage(canvas);
} catch (e) {
  ui.showError('Trình duyệt không hỗ trợ đồ họa 3D. Hãy dùng Chrome hoặc Edge bản mới.');
  throw e;
}
app.stage = stage;
{
  const gl = stage.renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  app.glRenderer = ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown';
}
// 2026-12-31 maxperf: ?prof=1 = per-pass GPU ms overlay + copy button (prof.js, loaded only then)
if (params.get('prof') === '1') import('./prof.js').then((m) => m.installProf(app)).catch((e) => console.warn('prof:', e?.message || e));

// perf A/B switches: refl=0 (no mirror pass), shadow=0, dpr=<n>
if (params.get('refl') === '0') for (const k in CFG.quality) CFG.quality[k].reflection = false;
if (params.has('dpr')) for (const k in CFG.quality) CFG.quality[k].pixelRatio = parseFloat(params.get('dpr'));
if (params.get('shadow') === '0') stage.sun.castShadow = false;
let quality = params.get('q') || localStorage.getItem('hoguom.quality') || 'low';
if (!CFG.quality[quality]) quality = 'low';
ui.setQuality(quality);
ui.onQuality = (q) => { quality = q; localStorage.setItem('hoguom.quality', q); ui.setQuality(q); stage.setQuality(q); };

const world = new World();
const input = new Input(canvas);
const places = new Places(), gallery = new Gallery(places); // D32: place names + photo gallery (gallery open = flight holds)
const guard = new LeaveGuard({ playing: () => state === 'play' || state === 'pause' }); // D32: Ctrl+W guard
app.places = places; app.gallery = gallery;
const pigeon = new Pigeon();
let characters = null, charId = null, charBusy = false;
let grassOn = false;
let player = null, lake = null, grass = null, near = null, roofProps = null, bikes = null, atlas = null, stream = null, treeLayer = null;
let regionList = [], regionInfo = null, spawnList = [], spawnId = null; // D18 S3: manifest regions, the loaded region, its start points
let state = 'loading'; // loading | menu | play | pause
let frozenCam = false;
app.world = world; app.input = input;

async function init() {
  ui.setProgress(0);
  const wantStream = params.get('stream') !== '0'; // D18 S3: streaming is the default; ?stream=0 = the v1 whole-city files
  if (params.has('selftest') && wantStream) await import('./streamtest.js'); // its geometry-upload tracker must see the first frame
  // HDRI sky light loads alongside the assets; if it fails the procedural sky stays
  const envJob = stage.loadEnvironment(new URL('../assets/' + CFG.hdri, import.meta.url).href)
    .catch((e) => console.warn('hdri not loaded, using procedural sky:', e?.message || e));
  // D18: the city comes as 200 m tiles from regions/<id>/region.json (stream.js); water + landmarks from the region features. No region.json: v1 path.
  // Region: ?region= > the saved choice (localStorage phieudu.region) > manifest.defaultRegion > the first one.
  if (wantStream) {
    let man = null;
    try { man = await fetchManifest(); } catch (e) { /* loadAssets reports a missing manifest */ }
    regionList = (man?.regions || []).filter((r) => r?.id).map((r) => ({ id: r.id, name: r.name || r.id }));
    const saved = readSaved(REGION_KEY);
    const pick = params.get('region') || (regionList.some((r) => r.id === saved) ? saved : null);
    regionInfo = man ? await loadRegion(man, { get: (k) => (k === 'region' && pick ? pick : params.get(k)) }) : null;
    if (!regionInfo) console.warn(params.get('stream') === '1' ? 'stream=1 but no region.json found: using the v1 city' : 'no region.json found: using the v1 city');
  }
  app.streamOn = !!regionInfo;
  const assets = await loadAssets(stage.renderer, (p) => ui.setProgress(p * 0.7),
    regionInfo ? { skip: ['city', 'colliders', 'trees', 'nearDetail', 'roofProps', ...(regionInfo.region.features?.landmarks ? ['landmarks'] : [])] } : {}); // W1b: near / trees / roof props come per tile
  await envJob;
  const groundOk = params.get('ground') === '0' ? false : await loadGroundTextures(new URL('../assets/', import.meta.url).href);
  app.assets = assets;
  ui.setRegion(regionInfo?.region.name ?? assets.manifest?.region);
  if (regionInfo) { // region picker (hidden with one region) + start points of the loaded region
    spawnList = (regionInfo.region.spawns || []).filter((s) => s?.id && Number.isFinite(s.x) && Number.isFinite(s.z));
    spawnId = spawnList.some((s) => s.id === params.get('spawn')) ? params.get('spawn') : spawnList[0]?.id || null;
    ui.setRegions(regionList, regionInfo.id);
    ui.setSpawns(spawnList.map((s) => ({ id: s.id, name: s.name || s.id })), spawnId);
    ui.onRegion = switchRegion;
    ui.onSpawn = (id) => {
      if (id === spawnId || !spawnList.some((s) => s.id === id)) return;
      spawnId = id; ui.setSpawn(id);
      if (state === 'menu' && player) { placePlayer(); for (let i = 0; i < 3; i++) player.updateCamera(1 / 60); } // tiles around it stream in while the menu is up; the bird waits for them (streamHeld)
    };
  }

  // --- scenery: real city or placeholder
  let waterInfo = null;
  let treeList = assets.trees;
  const scenery = new THREE.Group();
  scenery.name = 'Scenery';
  let feats = null;
  if (regionInfo) {
    feats = await loadRegionFeatures(regionInfo, stage.renderer);
    if (feats.water) { // Water_* (lake shape), Embankment_*, temporary Ground_Base: drawn + collided like v1 city meshes
      const ws = feats.water.scene;
      waterInfo = extractWater(ws);
      prepareStatic(ws);
      scenery.add(ws);
    }
    atlas = await initFacadeAtlas(stage, new URL('../assets/', import.meta.url).href, assets.manifest);
    app.tiles = [];
  } else if (assets.city) {
    const city = assets.city.scene;
    waterInfo = extractWater(city);
    prepareStatic(city);
    patchBuildingMaterials(city, stage); // procedural facades/roofs (buildingmat.js)
    atlas = await initFacadeAtlas(stage, new URL('../assets/', import.meta.url).href, assets.manifest); // D24 photo windows/doors/shops (null = drawn ones stay)
    app.tiles = params.get('tiles') === '0' ? [] : mergeTiles(city); // tiles=0: A/B against per-cell draws
    scenery.add(city);
  } else {
    const ph = buildPlaceholder();
    scenery.add(ph.root);
    waterInfo = { geometry: ph.lakeGeo, y: ph.waterY, xy: true };
    if (!treeList) treeList = ph.trees;
  }
  let landmarks = null;
  if (feats?.landmarks || assets.landmarks) {
    landmarks = (feats?.landmarks || assets.landmarks).scene;
    app.landmarkLods = landmarkLods(landmarks, +(params.get('lmlod') || 180)); // before prepareStatic (matrices freeze there)
    prepareStatic(landmarks, { castAll: true });
    patchLandmarkGlass(landmarks);
    quantizeVertexColors(landmarks); // baked weathering colours: Float32 RGBA -> Uint8 normalized (~4x less GPU memory)
    scenery.add(landmarks);
  }
  let treeGroup = null;
  if ((treeList?.length || regionInfo) && params.get('trees') !== '0') { // trees=0: A/B for perf
    // ?stream=1: empty library group; the trees of each tile arrive with the tile (addTrees / removeTrees, see stream.layerAttach below)
    const models = assets.treeModels ? buildTreesFromModels(regionInfo ? [] : treeList, assets.treeModels, { renderer: stage.renderer, stream: !!regionInfo }) : null;
    if (models?.userData.whenReady) await models.userData.whenReady; // textures + impostor bake (trees.js)
    treeGroup = models;
    const tg = models || (regionInfo ? buildTreesFallbackStream() : buildTrees(treeList));
    if (regionInfo) treeLayer = tg;
    scenery.add(tg);
  }
  stage.scene.add(scenery);
  let tileRoot = null, store = null;
  if (regionInfo) {
    tileRoot = new THREE.Group(); tileRoot.name = 'Tiles';
    stage.scene.add(tileRoot);
    store = new MaterialStore({ stage, ground: !!groundOk });
    { // textures + full materials of every tile glb live once in materials.glb (tile files carry no images)
      const L = createGltfLoader(stage.renderer);
      try { await store.loadLibrary(new URL('../assets/' + (assets.manifest?.shared?.materials?.file || 'materials.glb'), import.meta.url).href, L.loader); }
      catch (e) { console.warn('materials.glb not loaded (tile materials stay untextured):', e?.message || e); }
      L.dispose();
    }
    if (feats?.water) store.adopt(feats.water.scene); // Embankment / Ground_Base: shared (textured, patched) materials
    if (params.has('batch')) CFG.stream.batch = Math.max(1, parseInt(params.get('batch'), 10) || 1); // A/B: ?batch=1 = one merged mesh per tile, ?batch=2 = 400 m groups
    stream = new TileStream({ renderer: stage.renderer, parent: tileRoot, world, store, regionInfo, quality,
      layers: { near: params.get('near') !== '0', props: params.get('props') !== '0' && !!assets.props, trees: !!treeLayer, bikes: params.get('bikes') !== '0' && !!assets.bikes } });
    app.stream = stream; app.store = store; app.region = regionInfo.region; app.treeLayer = treeLayer;
    stage.onQuality((q) => stream.setQuality(q));
  }

  // --- lake
  if (waterInfo) {
    const geo = waterInfo.xy ? waterInfo.geometry : footprintToXY(waterInfo.geometry);
    lake = new Lake(stage, geo, waterInfo.y);
    world.setWater(lake.rayMesh);
    if (groundOk && !waterInfo.xy) buildWetField(waterInfo.geometry); // damp band along the shore
    // reflection pass: skip ground tiles (back faces from below) and tiles far from the lake
    lake.reflectionHide = (app.tiles || []).filter((m) => {
      if (m.name.startsWith('GroundTile')) return true;
      m.geometry.computeBoundingSphere();
      const s = m.geometry.boundingSphere;
      return Math.hypot(s.center.x, s.center.z) - s.radius > 450;
    });
    // ...and fine detail that is invisible in a mirror: *_NoCol meshes and small props outside the landmarks
    const refl = lake.reflectionHide, seen = new Set(refl), lmSet = new Set();
    landmarks?.traverse((o) => lmSet.add(o));
    scenery.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || !o.visible || seen.has(o) || !o.geometry?.attributes?.position) return;
      if (lmSet.has(o)) return;
      if (/^(Tree|water|Lake)/i.test(o.name)) return;
      if (!isNoCol(o)) { o.geometry.computeBoundingSphere(); if (o.geometry.boundingSphere.radius > 4) return; }
      refl.push(o);
    });
    if (treeGroup?.userData.reflection) lake.reflectionHooks.push(treeGroup.userData.reflection);
  }

  // --- colliders: colliders.glb if present, else the scenery meshes
  ui.setProgress(0.72, 'Đang tải');
  let list;
  if (assets.colliders) {
    const cr = assets.colliders.scene;
    cr.updateMatrixWorld(true);
    list = world.collect(cr, (m) => !isNoCol(m));
  } else {
    // *_NoCol = small detail meshes (wires, AC units, signs, plants): drawn, never collided
    // instanced templates (tree impostors 'lieu_v0_bark', grass) sit at the origin: as colliders they made invisible walls in the lake (flybot 12-31)
    list = world.collect(scenery, (m) => !m.userData.renderOnly && !isNoCol(m) && !m.geometry?.isInstancedBufferGeometry && !/^water/i.test(m.name) && !/^Tree/.test(m.name) && !/^Lake/.test(m.name));
  }
  await world.register(list, (p) => ui.setProgress(0.72 + p * 0.25));

  // --- D18: tiles around the spawn (city + collision) before anything else looks at the ground
  if (stream) {
    const small = (o) => { o.geometry.computeBoundingSphere(); return o.geometry.boundingSphere.radius <= 4; };
    // W1b: near detail + roof props are built empty here and get their tiles from stream.layerAttach (same switches / look as v1)
    if (params.get('near') !== '0') {
      near = new NearDetail(null, { cellRange: regionInfo.region.cellRange });
      stage.scene.add(near.root);
      stage.onQuality((q) => near.setQuality(q));
      setNearDetail(true, near.tex, near.grid);
      lake?.reflectionHide.push(near.root);
    }
    if (assets.props && params.get('props') !== '0') {
      roofProps = new RoofProps(assets.props, null);
      stage.scene.add(roofProps.root);
      stage.onQuality((q) => { roofProps.setQuality(q); if (CFG.quality[q]?.propsFar && params.get('propfar') !== '0') roofProps.far = CFG.quality[q].propsFar; setRoofProps(true, ...roofProps.paintRange()); });
      setRoofProps(true, ...roofProps.paintRange());
      lake?.reflectionHide.push(roofProps.root);
    }
    if (assets.bikes && params.get('bikes') !== '0') {   // parked motorbikes: shared bikes.glb, positions per tile (bikes.json)
      bikes = new Bikes(assets.bikes);
      stage.scene.add(bikes.root);
      bikes.setQuality(quality);
      stage.onQuality((q) => bikes.setQuality(q));
      lake?.reflectionHide.push(bikes.root);
    }
    stream.layerAttach = function* (tl) {
      const ex = tl.extra || {};
      tl.counts = { near: 0, props: 0, trees: 0, bikes: 0 };
      if (near && ex.near) { tl.counts.near = near.addTile(tl.key, ex.near, (r) => { store.adopt(r); store.finishTile(r); if (atlas) useAtlasOnNear(r); }); ex.near = null; yield; } // shared materials (+ `_ao` = 1 where a material is AO-wrapped); the atlas attaches once per material
      if (roofProps && ex.props) { tl.counts.props = roofProps.addTile(tl.key, ex.props); yield; }
      if (treeLayer?.userData.addTrees && ex.trees) { tl.counts.trees = treeLayer.userData.addTrees(tl.key, parseTrees(ex.trees)); yield; }
      if (bikes && ex.bikes) { tl.counts.bikes = bikes.addTile(tl.key, ex.bikes); yield; }
      grassTile(tl);
    };
    // lake mirror: skip ground tiles, tiles far from the water (aabb distance) and fine detail (same rules as the v1 city)
    // tile draw meshes are shared by the tiles of a 2x2 group (batch.js) and grow / shrink as tiles come and go: the rule is re-run for the group meshes a tile touched
    const mirrorRule = (m) => {
      const s = m.geometry.boundingSphere, r = lake.reflectionHide, i = r.indexOf(m);
      const hide = m.name.startsWith('GroundTile') || (s && lake.distToWater(s.center.x, s.center.z) - s.radius > MIRROR_TILE_R);
      if (hide && i < 0) r.push(m); else if (!hide && i >= 0) r.splice(i, 1);
    };
    stream.onAttach = (tl) => {
      if (!lake) return;
      for (const m of tl.draw) mirrorRule(m);
      // base ground of a tile (staged pipeline: node Ground_Base_<tx>_<tz> in the tile city.glb; today it is Ground_Base in features/water.glb) is a single mesh, not merged into GroundTile_*: hide it in the mirror like them
      for (const o of tl.other) if (isNoCol(o) || small(o) || /^Ground_Base/.test(o.name)) lake.reflectionHide.push(o);
    };
    stream.onDetach = (tl) => {
      near?.removeTile(tl.key); roofProps?.removeTile(tl.key); bikes?.removeTile(tl.key); treeLayer?.userData.removeTrees?.(tl.key); grass?.removeTile(tl.key);
      if (!lake) return;
      const dead = new Set([...(tl.gone?.dead || []), ...tl.other]), r = lake.reflectionHide;
      for (let i = r.length - 1; i >= 0; i--) if (dead.has(r[i])) r.splice(i, 1);
      for (const m of tl.gone?.alive || []) mirrorRule(m);
    };
    if (params.get('lmcull') !== '0') app.lmCull = installLandmarkCull(landmarks, stream); // landmarks only where their tile is attached (after the hooks above; before prime)
    const sp = spawnXZ();
    ui.setProgress(0.8, 'Đang tải khu phố');
    await stream.prime(sp.x, sp.z, CFG.stream.spawnR, stage.camera, (p) => ui.setProgress(0.8 + p * 0.15, 'Đang tải khu phố'));
  }

  // --- grass: ground shader on every grass material + instanced blades on the grass surfaces
  grass = new GrassSystem(stage);
  if (groundOk) {
    scenery.traverse((o) => {
      if (!o.isMesh) return;
      for (const mt of Array.isArray(o.material) ? o.material : [o.material]) { if (isGrassMaterial(mt)) patchGroundMaterial(mt); else if (isPavementMaterial(mt)) patchPavementMaterial(mt); }
    });
    const blades = [], cover = [];
    scenery.traverse(grassGather(blades, cover));
    grass.setSurfaces(blades, cover, !!stream); // v1: the whole city; ?stream=1: landmarks + region features (islets, embankment)
    grassOn = true;
    if (stream) for (const tl of stream.tiles.values()) if (tl.state === 'attached') grassTile(tl); // tiles attached before the grass system existed
    grass.enabled = params.get('grass') !== '0';
    stage.onQuality((q) => grass.setQuality(q));
    if (lake) lake.reflectionHide.push(grass.root);
  }
  app.grass = grass;
  patchRoads(scenery);
  app.setupAOCount = setupAO(scenery); // baked _AO (pipeline) -> ambient occlusion in every material that carries it; after all other patches
  app.ao = aoUniform;                  // live tuning: app.ao.set(strength, directShare, gamma, floor)
  app.gi = giU.uGI.value; app.giColor = updateGIColor; // D31 baked bounce: app.gi.set(gain, contact, contactH, kerb); app.giColor() after gain

  // --- real near-camera detail + rooftop props: own groups (not `scenery`), so never collided; out of the lake mirror
  if (assets.nearDetail && params.get('near') !== '0') {
    near = new NearDetail(assets.nearDetail);
    if (atlas) useAtlasOnNear(near.root);
    stage.scene.add(near.root);
    stage.onQuality((q) => near.setQuality(q));
    setNearDetail(true, near.tex, near.grid);
    lake?.reflectionHide.push(near.root);
  }
  if (assets.props && assets.roofProps && params.get('props') !== '0') {
    roofProps = new RoofProps(assets.props, assets.roofProps);
    stage.scene.add(roofProps.root);
    stage.onQuality((q) => { roofProps.setQuality(q); setRoofProps(true, ...roofProps.paintRange()); });
    setRoofProps(true, ...roofProps.paintRange());
    lake?.reflectionHide.push(roofProps.root);
  }
  app.near = near; app.roofProps = roofProps; app.bikes = bikes;

  // --- bird
  // D19: character (URL ?char=, else saved, else Chim Lạc); the others load on demand when picked on the start screen
  characters = new Characters(assets);
  charId = wantedChar();
  const fwd = assets.manifest?.pigeon_forward || params.get('pigeonFwd') || '-z';
  pigeon.init(await characters.get(charId), fwd, CFG.chars[charId]);
  player = new Player({ world, stage, pigeon, input });
  player.setCharacter(charId);
  ui.setChars(CFG.charOrder.map((id) => ({ id, name: CFG.chars[id].name, note: CFG.chars[id].note })), charId);
  ui.onChar = async (id) => {
    if (id === charId || charBusy || state !== 'menu') return;
    charBusy = true;
    try {
      const g = await characters.get(id);
      if (state !== 'menu') return; // game started while loading: keep the current bird
      charId = id; saveChar(id);
      pigeon.init(g, fwd, CFG.chars[id]);
      player.setCharacter(id);
      ui.setChar(id);
      placePlayer();
      for (let i = 0; i < 3; i++) player.updateCamera(1 / 60);
    } finally { charBusy = false; }
  };
  { // flight boundary. D18: the built tiles of the region (bounds.js, nearest unbuilt tile minus the inset); v1: manifest bbox inset, else the scenery box
    const rg = regionInfo?.region; // the tile grid sticks out past the data at the rim: also stay `inset` inside the region bbox (see bounds.js)
    const clip = rg?.bbox ? boundsFromManifest({ bbox: rg.bbox, coordinates: { origin: rg.origin } }, 0) : null;
    let b = rg ? new TileMaskBounds(rg.tiles, rg.tile || 200, CFG.bounds.inset, clip) : boundsFromManifest(assets.manifest);
    if (!b) { const bb = new THREE.Box3().setFromObject(scenery), i = CFG.bounds.inset; if (!bb.isEmpty()) b = { x0: bb.min.x + i, x1: bb.max.x - i, z0: bb.min.z + i, z1: bb.max.z - i }; }
    player.setBounds(b);
    if (clip) stage.setRegionEdge(clip); // 2026-12-29: fog toward the data rim + fog-coloured ground skirt (stage.js; ?edge=0 off)
  }
  app.player = player; app.lake = lake;
  places.load(regionInfo?.id || params.get('region') || 'ha-noi'); // D32 (silent when the region has no places.json)

  stage.setQuality(quality);

  const credits = attributionList(assets.manifest);
  const base = credits.length ? credits : DEFAULT_ATTRIBUTION;
  for (const t of regionInfo?.region.attribution || []) if (typeof t === 'string' && !base.includes(t)) base.push(t);
  if (!base.some((t) => /openstreetmap/i.test(t))) base.unshift(DEFAULT_ATTRIBUTION[0]);
  if (atlas?.credits?.length && !base.some((t) => /cửa|atlas|facade/i.test(t))) base.push(...atlas.credits);
  ui.setCredits(base);

  placePlayer();
  if (store) store.addPrimers(tileRoot); // one hidden mesh per shared tile material: every shader exists before a tile streams in
  if (params.get('warm') !== '0') await warmUp(scenery, treeGroup, tileRoot);
  if (store) { store.hidePrimers(); store.freeze(); }
  ui.setProgress(1);
  return assets;
}

// Before the menu: compile every program and draw the whole scene once with culling off (plus the grass around the spawn),
// so first-use uploads of geometry/textures/programs do not land as 100-300 ms stalls during play.
async function warmUp(scenery, treeGroup, extra = null) {
  const r = stage.renderer, cam = stage.camera;
  ui.setProgress(0.97, 'Đang chuẩn bị cảnh');
  await new Promise((res) => setTimeout(res, 30)); // let the bar paint
  const off = [];
  for (const root of extra ? [scenery, extra] : [scenery]) root.traverse((o) => { if (o.isMesh && o.frustumCulled) { o.frustumCulled = false; off.push(o); } });
  const wt = treeGroup?.userData.warm;
  near?.warm(true); roofProps?.warm(true); bikes?.warm(true);
  try {
    for (let i = 0; i < 3; i++) player.updateCamera(1 / 60); // camera at the spawn, so the grass/trees primed are the ones seen first
    grass?.prime(cam);
    wt?.(true);
    const dbg = params.has('glsldebug'), t0 = performance.now();
    r.getContext().canvas.addEventListener('webglcontextlost', () => console.warn('GLSLDBG context lost at ' + Math.round(performance.now() - t0) + ' ms'));
    const sp = dbg ? shaderProbe(r, t0) : null;
    // post-process pass materials are not in the scene: compile them in parallel too (?warmfx=0 = old behaviour, A/B)
    const fx = params.get('warmfx') !== '0' ? passScene(stage.composer) : null;
    try { await Promise.all([r.compileAsync(stage.scene, cam), fx && r.compileAsync(fx, cam)]); } catch (e) { console.warn('compileAsync:', e?.message || e); }
    if (dbg) console.warn('GLSLDBG compileAsync done ' + Math.round(performance.now() - t0) + ' ms');
    sp?.mark('compile');
    for (let i = 0; i < 2; i++) { stage.render(); r.getContext().finish(); if (dbg) console.warn('GLSLDBG render ' + i + ' done ' + Math.round(performance.now() - t0) + ' ms'); sp?.mark('render' + i); }
    sp?.done(stage.scene);
  } finally {
    wt?.(false);
    near?.warm(false); roofProps?.warm(false); bikes?.warm(false);
    for (const o of off) o.frustumCulled = true;
  }
}

// A throwaway scene holding one quad per post-process material (passes keep them in fields, FullScreenQuads, or arrays like the
// bloom blur list), so compileAsync can build those programs in the background with the scene's.
function passScene(composer) {
  const s = new THREE.Scene(), g = new THREE.PlaneGeometry(1, 1), seen = new Set();
  const add = (m) => { if (m?.isMaterial && !seen.has(m)) { seen.add(m); const o = new THREE.Mesh(g, m); o.frustumCulled = false; s.add(o); } };
  const scan = (v, d) => {
    if (!v || typeof v !== 'object' || d > 1) return;
    if (v.isMaterial) add(v); else if (Array.isArray(v)) v.forEach((x) => scan(x, d + 1)); else if (v.material?.isMaterial) add(v.material);
  };
  for (const p of composer?.passes || []) if (p.enabled !== false) for (const k of Object.keys(p)) scan(p[k], 0);
  return seen.size ? s : null;
}

// ?glsldebug=1: which programs the warm-up builds, in which phase (compile / render0 / render1); ?glsldebug=2 also blocks after
// every link so each program's own compile+link time is measured (serial, slower total). Result: window.__shaderStats (shadercost harness).
function shaderProbe(r, t0) {
  const gl = r.getContext(), lp = gl.linkProgram, recs = new Map(), serial = params.getAll('glsldebug').includes('2');
  const marks = {}; let phase = 'compile';
  gl.linkProgram = function (p) {
    const t = performance.now(); lp.call(gl, p);
    if (serial) gl.getProgramParameter(p, gl.LINK_STATUS);
    recs.set(p, { phase, at: Math.round(t - t0), ms: serial ? Math.round(performance.now() - t) : null });
  };
  return {
    mark(name) { marks[name] = Math.round(performance.now() - t0); phase = name === 'compile' ? 'render0' : name === 'render0' ? 'render1' : 'late'; },
    done(scene) {
      gl.linkProgram = lp;
      const label = new Map();
      scene.traverse((o) => {
        for (const m of o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : []) {
          const p = r.properties.get(m).currentProgram; if (!p) continue;
          const e = label.get(p) || { mats: new Set(), key: m.customProgramCacheKey?.() || '' }; e.mats.add(m.name || m.type); label.set(p, e);
        }
      });
      const progs = r.info.programs.map((p) => {
        const rec = recs.get(p.program) || {}, l = label.get(p), sh = gl.getAttachedShaders(p.program) || [];
        const len = sh.map((s) => (gl.getShaderSource(s) || '').length);
        return { name: p.name, key: l?.key || '', mats: l ? [...l.mats].slice(0, 4).join(',') : '', phase: rec.phase || 'before', at: rec.at, ms: rec.ms, vs: len[0], fs: len[1] };
      });
      window.__shaderStats = { q: stage.quality, startMs: Math.round(t0), marks, programs: progs.length, list: progs };
      console.warn('GLSLDBG programs ' + progs.length + ' marks ' + JSON.stringify(marks));
    },
  };
}

// Landmark LOD (pipeline/landmarks build_landmarks.make_lod): each node has <Node>_LOD0 + <Node>_LOD1 children -> one THREE.LOD
// (LOD1 from `dist` m). LOD1 meshes are render-only (never collided, no grass blades); LOD0 stays the collision mesh even when
// hidden. Colliders / grass ground stay outside the pair. Old glb without _LOD names: nothing changes. Returns the LOD count.
function landmarkLods(root, dist) {
  const pairs = [];
  root.traverse((o) => {
    const m = /^(.+)_LOD0$/.exec(o.name);
    const l1 = m && o.parent?.children.find((c) => c.name === m[1] + '_LOD1');
    if (l1) pairs.push([o, l1, m[1]]);
  });
  for (const [l0, l1, base] of pairs) {
    const lod = new THREE.LOD();
    lod.name = base + '_LOD';
    l0.parent.add(lod); // identity under the node root: the switch distance is measured from the node origin
    lod.addLevel(l0, 0);
    lod.addLevel(l1, dist, 0.05);
    l1.traverse((o) => { if (o.isMesh) o.userData.renderOnly = true; });
  }
  return pairs.length;
}

// Lake mirror: tile meshes farther than this from the water's bounding box are left out of the reflection (v1: 450 m from the lake centre).
const MIRROR_TILE_R = 350;

// grass.js input from a scene: grass meshes (blades grow on them) and the other meshes (their upward faces hide grass)
function grassGather(blades, cover) {
  return (o) => {
    if (!o.isMesh || o.isInstancedMesh || o.userData.renderOnly || !o.geometry?.attributes?.position || isNoCol(o) || /^(Tree|water|Lake)/i.test(o.name)) return;
    if (isGrassMaterial(o.material)) blades.push({ mesh: o, islet: /^(ThapRua|DenNgocSon)_/.test(o.name) });
    else cover.push(o);
  };
}
// W1b: one streamed tile's surfaces go to the grass system (indexed a few ms per frame there); dropped again by grass.removeTile on detach
function grassTile(tl) {
  if (!grass || !grassOn || !tl.root) return;
  const blades = [], cover = [];
  tl.root.traverse(grassGather(blades, cover));
  grass.queueTile(tl.key, blades, cover, tl.rect);
}

// Mesh (or a parent node) named *_NoCol: render-only detail, kept out of the collision BVH.
function isNoCol(m) {
  for (let n = m; n; n = n.parent) if (n.name.includes('_NoCol')) return true;
  return false;
}

function groundAt(x, z) {
  const g = world.groundBelow(x, 400, z, 0, 800);
  return g && !g.water ? g.y : 0;
}

// D18 S3: the chosen start point of the region (x, y, z, yaw), else the built-in CFG.spawn (v1 / region without spawns)
function curSpawn() {
  const s = spawnList.find((q) => q.id === spawnId);
  return s ? { x: s.x, y: Number.isFinite(s.y) ? s.y : CFG.spawn.y, z: s.z, yaw: s.yaw || 0 } : CFG.spawn;
}
app.curSpawn = curSpawn;

const REGION_KEY = 'phieudu.region';
function readSaved(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
function writeSaved(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* storage blocked */ } }
// Picking another region: remember it and start over with it (the page reload drops every tile, feature, material and system of the old region, so
// nothing of it can leak into the new one). The menu comes back with the new region loaded.
function switchRegion(id) {
  if (!id || id === regionInfo?.id) return;
  writeSaved(REGION_KEY, id);
  const u = new URL(location.href);
  u.searchParams.set('region', id); u.searchParams.delete('spawn'); u.searchParams.delete('regionUrl');
  location.href = u.href;
}
app.switchRegion = switchRegion;

// Where placePlayer() will put the bird, without needing any ground yet (stream.prime loads the tiles around it first).
function spawnXZ() {
  const p = (k, d) => (params.has(k) ? parseFloat(params.get(k)) : d);
  const cam = params.get('cam'), sp = curSpawn();
  if (cam === 'landed') return { x: p('x', 108), z: p('z', 120) };
  if (cam === 'fly') return { x: p('x', -122), z: p('z', 40) };
  if (cam === 'thaprua' || cam === 'thehuc') {
    const c = nodePos(stage.scene, cam === 'thaprua' ? 'ThapRua' : 'CauTheHuc');
    if (c) return { x: c.x, z: c.z };
  }
  if (cam === 'street') return { x: 94, z: -294 };            // = the spot pickStreet finds with the whole city collidable (v1); stream only collides near the spawn, so it must load there
  return { x: p('x', sp.x), z: p('z', sp.z) };
}

function placePlayer() {
  const p = (k, d) => (params.has(k) ? parseFloat(params.get(k)) : d);
  const deg = (k, d) => THREE.MathUtils.degToRad(p(k, d)); // yaw/pitch URL params are degrees
  const cam = params.get('cam');
  const sp = curSpawn();
  if (cam === 'landed') {
    const x = p('x', 108), z = p('z', 120);
    player.spawn({ x, y: groundAt(x, z), z, yaw: deg('yaw', 90) }, 'walk');
    if (params.has('pitch')) player.aimPitch = deg('pitch', 0);
    if (params.has('dist')) player.camDist = p('dist', 2.4);
  } else if (cam === 'fly') {
    player.spawn({ x: p('x', -122), y: p('y', 12), z: p('z', 40), yaw: deg('yaw', 0) });
    player.aimPitch = deg('pitch', -7);
  } else if (cam === 'thaprua') {
    // side view of the tower, ~10 m away, flying past
    const c = nodePos(stage.scene, 'ThapRua') || new THREE.Vector3(-21, 0, 122);
    // bird 10 m east of the tower (a bit south), heading west so the tower sits ahead and slightly left
    player.spawn({ x: c.x + p('dx', 10), y: p('y', 4), z: c.z + p('dz', 3), yaw: deg('yaw', 90) });
    player.aimPitch = deg('pitch', 2); player.camDist = p('dist', 3);
  } else if (cam === 'thehuc') {
    const c = nodePos(stage.scene, 'CauTheHuc') || new THREE.Vector3(30, 0, -218);
    const deck = scanFlat(world, (h) => underName(h.mesh, 'CauTheHuc'), { x0: c.x - 25, x1: c.x + 25, z0: c.z - 8, z1: c.z + 8, step: 1, flatR: 1.0, flatTol: 0.2, minNy: 0.9 })
      .sort((a, b) => Math.hypot(a.x - c.x, a.z - c.z) - Math.hypot(b.x - c.x, b.z - c.z))[0];
    const at = deck || { x: c.x, y: 0.5, z: c.z };
    player.spawn({ x: at.x, y: at.y, z: at.z, yaw: deg('yaw', 90) }, 'walk');
    player.aimPitch = deg('pitch', -8); player.camDist = p('dist', 2.6);
  } else if (cam === 'street') {
    const s = pickStreet(world, p('wall', 6)) || { x: -122, y: 0, z: 40, yaw: 0 };
    player.spawn({ x: s.x, y: s.y + 2, z: s.z, yaw: s.yaw });
    player.aimPitch = deg('pitch', -4); player.camDist = p('dist', 2.6);
    app.street = s;
  } else {
    player.spawn({ ...sp, x: p('x', sp.x), y: p('y', sp.y), z: p('z', sp.z), yaw: deg('yaw', THREE.MathUtils.radToDeg(sp.yaw)) });
    if (params.has('pitch')) player.aimPitch = deg('pitch', 0);
  }
}

const ZERO = new THREE.Vector3();
// Slow orbit behind the menu
const orbit = { a: 0.6 };
function attractCamera(dt) {
  orbit.a += dt * 0.035;
  const r = 460, h = 150;
  stage.camera.position.set(Math.sin(orbit.a) * r * 0.55, h, Math.cos(orbit.a) * r);
  stage.camera.lookAt(0, 6, 0);
  stage.adaptNear(h);
  stage.updateShadow(ZERO, 120);
}

function overviewCamera() {
  stage.camera.position.set(p3('ox', -250), p3('oy', 150), p3('oz', 440));
  stage.camera.lookAt(p3('lx', 0), p3('ly', 0), p3('lz', -40));
  stage.adaptNear(stage.camera.position.y);
  stage.updateShadow(ZERO, 120);
}
function p3(k, d) { return params.has(k) ? parseFloat(params.get(k)) : d; }

function start() {
  if (state === 'play') return;
  const first = state === 'menu';
  state = 'play';
  ui.mode('play');
  input.enabled = true;
  if (!params.has('autostart')) input.lock();
  if (first && !params.has('autostart')) ui.panel('hints', true);
}

function pause() {
  if (state !== 'play') return;
  state = 'pause';
  gallery.close(); places.reset();
  input.enabled = false;
  input.keys.clear();
  ui.mode('pause');
}

places.onChange = (p) => gallery.setNear(p);
gallery.onOpen = () => { input.keys.clear(); input.consume(); input.unlock(); };
gallery.onClose = () => { input.keys.clear(); input.consume(); if (state === 'play') input.lock(); };
input.onLockLost = () => { if (!gallery.open) pause(); };
document.getElementById('btnResume').addEventListener('click', start);
input.onKeyPress = (code) => {
  if (code === 'KeyH') ui.panel('hints');
  else if (code === 'KeyP' && state === 'play') gallery.show();
  else if (code === 'KeyF') guard.toggleFullscreen();
  else if (code === 'KeyR' && state === 'play') placePlayerDefault();
  else if (code === 'Escape' && state === 'play' && !input.locked) pause();
};
function placePlayerDefault() { player.spawn({ ...curSpawn() }); }

// Frame loop
let last = performance.now();
let fpsAcc = 0, fpsN = 0;
// Frame intervals are kept (ring buffer) only after an explicit perfReset() or with ?fps=1
const PERF_RING = 4096;
const perf = { n: 0, sum: 0, max: 0, t0: 0, list: new Float32Array(PERF_RING), keep: params.has('fps') };
app.perfReset = () => { perf.n = 0; perf.sum = 0; perf.max = 0; perf.spikes.length = 0; perf.keep = true; perf.t0 = performance.now(); };
// frame interval stats since perfReset (ms); fps = frames / elapsed seconds
app.perfRead = () => {
  const el = (performance.now() - perf.t0) / 1000;
  const l = Array.from(perf.list.subarray(0, Math.min(perf.n, PERF_RING))).sort((a, b) => a - b);
  return { frames: perf.n, seconds: +el.toFixed(2), fps: +(perf.n / el).toFixed(1), avgMs: +(perf.sum / Math.max(1, perf.n)).toFixed(1), p95Ms: +(l[Math.floor(l.length * 0.95)] || 0).toFixed(1), maxMs: +perf.max.toFixed(1), spikes: perf.spikes };
};
perf.t0 = performance.now();
// frames > 50 ms are logged with the CPU split of the frame that caused them (stutter hunting: app.perfRead().spikes)
perf.spikes = [];
let cpu = { upd: 0, grass: 0, render: 0, progs: 0 };
function tick(now) {
  const raw = now - last;
  const dt = Math.min(0.05, raw / 1000);
  last = now;
  if (player && raw < 2000) {
    if (perf.keep) perf.list[perf.n % PERF_RING] = raw;
    perf.n++; perf.sum += raw; perf.max = Math.max(perf.max, raw);
    if (perf.keep && raw > 50 && perf.spikes.length < 40) perf.spikes.push({ at: +((now - perf.t0) / 1000).toFixed(2), ms: +raw.toFixed(0), cpuUpd: +cpu.upd.toFixed(1), cpuGrass: +cpu.grass.toFixed(1), cpuRender: +cpu.render.toFixed(1), progs: cpu.progs, tex: cpu.tex, geo: cpu.geo, calls: cpu.calls });
  }
  if (!player) { return; }
  if (state === 'play' && raw < 2000) stage.adaptDpr(raw, now);
  const c0 = performance.now();
  // D18: never let the bird run on ground that is not there yet: hold it (hover, frozen) until the tile below has its collision
  const held = !!stream && state === 'play' && !stream.isReady(player.pos.x, player.pos.z);
  app.streamHeld = held;
  if (state === 'play' && !frozenCam) {
    if (!held && !gallery.open) { player.update(dt); places.update(player.pos.x, player.pos.z); }
    player.updateCamera(dt);
    stage.updateShadow(player.pos, player.pos.y);
    ui.setAlt(player.altitude);
    ui.setEdge(player.edgePress, now, CFG.bounds.hintHold);
  } else if (!frozenCam) {
    attractCamera(dt);
    pigeon.root.visible = false;
  }
  lake?.update(dt);
  stream?.update(stage.camera, player.pos, dt);
  const c1 = performance.now();
  grass?.update(stage.camera, dt);
  near?.update(stage.camera); roofProps?.update(stage.camera); bikes?.update(stage.camera);
  const c2 = performance.now();
  stage.render();
  const c3 = performance.now();
  cpu = { upd: c1 - c0, grass: c2 - c1, render: c3 - c2, progs: stage.renderer.info.programs?.length || 0, tex: stage.renderer.info.memory.textures, geo: stage.renderer.info.memory.geometries, calls: stage.renderer.info.render.calls };
  app.frames = (app.frames || 0) + 1;
  if (params.has('fps')) {
    fpsAcc += dt; fpsN++;
    if (fpsAcc > 1) { document.title = `fps ${Math.round(fpsN / fpsAcc)}`; fpsAcc = 0; fpsN = 0; }
  }
}

app.start = start;
app.step = (dt) => { player.update(dt); player.updateCamera(dt); lake?.update(dt); };

// D29: the "Đi đâu?" screen picks the region before anything loads (startscreen.js); ?autostart / ?selftest / ?region= / ?stream=0 skip it.
wireWhereLink();
if (!skipStart(params)) {
  const pick = await chooseStart(params).catch((e) => { console.warn('start screen failed:', e?.message || e); return null; });
  if (pick) { params.set('region', pick); writeSaved(REGION_KEY, pick); }
}
init().then(async () => {
  state = 'menu';
  ui.mode('menu');
  stage.renderer.setAnimationLoop(tick);
  ui.ready(start);
  const cam = params.get('cam');
  if (cam === 'overview') {
    frozenCam = true; pigeon.root.visible = false;
    ui.mode('play'); ui.hud.hidden = true; overviewCamera();
    state = 'play';
  }
  if (params.has('autostart') && cam !== 'overview') {
    state = 'menu';
    start();
    for (let i = 0; i < 3; i++) { player.update(1 / 60); player.updateCamera(1 / 60); }
  }
  if (params.has('autostart') && cam === 'overview') ui.panel('hints', false);
  grass?.prime(stage.camera);
  app.ready = true;
  if (params.has('selftest')) {
    const { runSelfTest } = await import('./selftest.js');
    await runSelfTest(app);
  }
}).catch((e) => {
  console.error(e);
  window.__errors.push(String(e?.stack || e));
  ui.showError('Không tải được. Tải lại trang để thử lại.');
});

// 2026-12-30 t1230: the landmark glb bakes weathering into COLOR_0; the loader decodes it as Float32 (16 B/vertex for RGBA).
// 8-bit normalized is plenty for dirt/mould tints and cuts ~15 MB of GPU memory to ~4 MB. ?vcq=0 keeps Float32.
function quantizeVertexColors(root) {
  if (new URLSearchParams(location.search).get('vcq') === '0') return;
  const seen = new Set();
  root.traverse((o) => {
    const g = o.isMesh && o.geometry, a = g && g.attributes.color;
    if (!a || seen.has(a) || !(a.array instanceof Float32Array) || a.isInterleavedBufferAttribute) return;
    seen.add(a);
    const src = a.array, dst = new Uint8Array(src.length);
    for (let i = 0; i < src.length; i++) dst[i] = Math.round(Math.min(1, Math.max(0, src[i])) * 255);
    g.setAttribute('color', new THREE.BufferAttribute(dst, a.itemSize, true));
  });
}
