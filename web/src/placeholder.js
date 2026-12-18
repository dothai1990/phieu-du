// Stand-in city used when assets/city.glb is missing: oval lake, ring road, box buildings, island, trees.
import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { CFG } from './config.js';

const LAKE_A = 100; // half width E-W
const LAKE_B = 350; // half length N-S
const BED_Y = -3;

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function canvasTex(w, h, draw, repeat = true) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  if (repeat) t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

// Strip between two ellipses (offsets o0 < o1 from the lake edge) at height y, facing up.
function ringStrip(o0, o1, y, seg = 180) {
  const pos = [], idx = [], uv = [];
  for (let i = 0; i <= seg; i++) {
    const t = (i / seg) * Math.PI * 2;
    const c = Math.cos(t), s = Math.sin(t);
    pos.push((LAKE_A + o0) * c, y, (LAKE_B + o0) * s, (LAKE_A + o1) * c, y, (LAKE_B + o1) * s);
    uv.push(i * 0.5, 0, i * 0.5, 1);
    if (i < seg) { const a = i * 2; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  g.computeVertexNormals();
  // make sure normals point up whatever the winding turned out to be
  if (g.attributes.normal.getY(0) < 0) {
    for (let i = 0; i < idx.length; i += 3) { const t = idx[i + 1]; idx[i + 1] = idx[i + 2]; idx[i + 2] = t; }
    g.setIndex(idx); g.computeVertexNormals();
  }
  return g;
}

// Vertical wall of the lake bank, from y=0 down to the bed, facing inward.
function bankWall(seg = 180) {
  const pos = [], idx = [];
  for (let i = 0; i <= seg; i++) {
    const t = (i / seg) * Math.PI * 2;
    const x = LAKE_A * Math.cos(t), z = LAKE_B * Math.sin(t);
    pos.push(x, 0, z, x, BED_Y, z);
    if (i < seg) { const a = i * 2; idx.push(a, a + 1, a + 2, a + 1, a + 3, a + 2); }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

function boxUV(geo, w, h, d) {
  // BoxGeometry face order: +x -x +y -y +z -z; scale wall UVs to one window per 3 m x 3.3 m
  const uv = geo.attributes.uv;
  const sizes = [[d, h], [d, h], null, null, [w, h], [w, h]];
  for (let f = 0; f < 6; f++) {
    for (let k = 0; k < 4; k++) {
      const i = f * 4 + k;
      if (!sizes[f]) uv.setXY(i, 0.04, 0.04); // roof/bottom: plain wall colour
      else uv.setXY(i, uv.getX(i) * Math.max(1, Math.round(sizes[f][0] / 3)), uv.getY(i) * Math.max(1, Math.round(sizes[f][1] / 3.3)));
    }
  }
}

export function buildPlaceholder() {
  const root = new THREE.Group();
  root.name = 'PlaceholderCity';
  const rand = rng(20261217);

  const grassTex = canvasTex(128, 128, (g, w, h) => {
    g.fillStyle = '#6b7c4f'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 900; i++) {
      g.fillStyle = `rgba(${70 + rand() * 40},${90 + rand() * 50},${50 + rand() * 30},0.5)`;
      g.fillRect(rand() * w, rand() * h, 2, 2);
    }
  });
  grassTex.repeat.set(1 / 8, 1 / 8);

  // Ground with an oval hole for the lake
  const shape = new THREE.Shape();
  shape.moveTo(-3600, -3600); shape.lineTo(3600, -3600); shape.lineTo(3600, 3600); shape.lineTo(-3600, 3600); shape.closePath();
  const hole = new THREE.Path();
  hole.absellipse(0, 0, LAKE_A, LAKE_B, 0, Math.PI * 2, true, 0);
  shape.holes.push(hole);
  const groundGeo = new THREE.ShapeGeometry(shape, 48);
  groundGeo.rotateX(-Math.PI / 2);
  const ground = new THREE.Mesh(groundGeo, new THREE.MeshStandardMaterial({ map: grassTex, roughness: 1 }));
  ground.name = 'Ground';
  ground.receiveShadow = true;
  root.add(ground);

  const bank = new THREE.Mesh(bankWall(), new THREE.MeshStandardMaterial({ color: 0x8a8576, roughness: 1, side: THREE.DoubleSide }));
  bank.name = 'Bank';
  bank.receiveShadow = true;
  root.add(bank);

  const bedGeo = new THREE.CircleGeometry(1, 96);
  bedGeo.rotateX(-Math.PI / 2);
  bedGeo.scale(LAKE_A, 1, LAKE_B);
  bedGeo.translate(0, BED_Y, 0);
  const bed = new THREE.Mesh(bedGeo, new THREE.MeshStandardMaterial({ color: 0x2c3a35, roughness: 1 }));
  bed.name = 'LakeBed';
  root.add(bed);

  // Pavement, road, outer pavement
  const roadTex = canvasTex(64, 64, (g, w, h) => {
    g.fillStyle = '#4a4a4c'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#d8d2b8'; g.fillRect(0, h / 2 - 1, w * 0.5, 2);
  });
  const mk = (name, o0, o1, y, mat) => {
    const m = new THREE.Mesh(ringStrip(o0, o1, y), mat);
    m.name = name; m.receiveShadow = true; root.add(m);
  };
  mk('Walkway', 0.0, 5, 0.08, new THREE.MeshStandardMaterial({ color: 0xb4ad9f, roughness: 0.95 }));
  mk('Road', 5, 15, 0.04, new THREE.MeshStandardMaterial({ map: roadTex, roughness: 0.9 }));
  mk('Pavement', 15, 20, 0.1, new THREE.MeshStandardMaterial({ color: 0xa39d92, roughness: 0.95 }));

  // Buildings on a ring around the lake, merged per 100 m cell
  const winTex = canvasTex(64, 64, (g, w, h) => {
    g.fillStyle = '#ffffff'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#3b4658'; g.fillRect(14, 10, 36, 38);
    g.fillStyle = '#6f7f94'; g.fillRect(14, 10, 36, 12);
    g.fillStyle = '#d7d2c4'; g.fillRect(10, 50, 44, 5);
  });
  const tints = [0xe9dcb6, 0xd9b99a, 0xe6c9c0, 0xcfd3c0, 0xe2d29a, 0xbfc7d1, 0xd8a98b];
  const cells = new Map();
  const addBuilding = (cx, cz, ang, w, d, h) => {
    const g = new THREE.BoxGeometry(w, h, d);
    boxUV(g, w, h, d);
    const col = new THREE.Color(tints[Math.floor(rand() * tints.length)]);
    const arr = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < arr.length; i += 3) { arr[i] = col.r; arr[i + 1] = col.g; arr[i + 2] = col.b; }
    g.setAttribute('color', new THREE.BufferAttribute(arr, 3));
    g.rotateY(ang);
    g.translate(cx, h / 2, cz);
    const key = `${Math.floor(cx / 100)}_${Math.floor(cz / 100)}`;
    if (!cells.has(key)) cells.set(key, []);
    cells.get(key).push(g);
  };
  for (const [off, hMin, hMax] of [[30, 10, 30], [62, 12, 38], [100, 14, 46]]) {
    let t = 0;
    while (t < Math.PI * 2) {
      const a = LAKE_A + off, b = LAKE_B + off;
      const x = a * Math.cos(t), z = b * Math.sin(t);
      // tangent angle -> building faces the lake
      const tx = -a * Math.sin(t), tz = b * Math.cos(t);
      const ang = Math.atan2(-tz, tx);
      const w = 12 + rand() * 12, d = 12 + rand() * 6, h = hMin + rand() * (hMax - hMin);
      addBuilding(x, z, ang, w, d, h);
      t += (w + 1.5 + rand() * 4) / Math.hypot(tx, tz);
    }
  }
  const bMat = new THREE.MeshStandardMaterial({ map: winTex, vertexColors: true, roughness: 0.9 });
  for (const [key, list] of cells) {
    const m = new THREE.Mesh(mergeGeometries(list), bMat);
    m.name = `Bldg_${key}`;
    m.castShadow = true; m.receiveShadow = true;
    root.add(m);
  }

  // Island with a tower stand-in (south part of the lake)
  const island = new THREE.Mesh(
    new THREE.CylinderGeometry(11, 14, 3.6, 24, 1),
    new THREE.MeshStandardMaterial({ map: grassTex, roughness: 1 }),
  );
  island.position.set(-21, -1.0, 122);
  island.name = 'Island';
  island.receiveShadow = true; island.castShadow = true;
  root.add(island);
  const tower = new THREE.Group();
  tower.name = 'ThapRua';
  const stone = new THREE.MeshStandardMaterial({ color: 0xcfc8b2, roughness: 0.95 });
  for (let i = 0; i < 3; i++) {
    const s = 6.4 - i * 0.9;
    const b = new THREE.Mesh(new THREE.BoxGeometry(s, 3.2, s), stone);
    b.position.set(0, 1.6 + i * 3.4, 0);
    b.castShadow = true; b.receiveShadow = true;
    tower.add(b);
  }
  const roof = new THREE.Mesh(new THREE.ConeGeometry(2.6, 2.4, 4), new THREE.MeshStandardMaterial({ color: 0x7a5c3d, roughness: 0.9 }));
  roof.rotation.y = Math.PI / 4; roof.position.y = 3.4 * 3 + 1.0;
  roof.castShadow = true;
  tower.add(roof);
  tower.position.set(-21, 0.8, 122);
  root.add(tower);

  // Second island + red bridge (railing tops are landing spots)
  const island2 = new THREE.Mesh(new THREE.CylinderGeometry(13, 15, 3.6, 24, 1), new THREE.MeshStandardMaterial({ map: grassTex, roughness: 1 }));
  island2.position.set(36, -1.0, -230);
  island2.name = 'Island2';
  island2.receiveShadow = true;
  root.add(island2);
  const temple = new THREE.Mesh(new THREE.BoxGeometry(9, 5, 7), new THREE.MeshStandardMaterial({ color: 0xa8402f, roughness: 0.9 }));
  temple.position.set(36, 3.3, -230); temple.name = 'DenNgocSon'; temple.castShadow = true; temple.receiveShadow = true;
  root.add(temple);
  const red = new THREE.MeshStandardMaterial({ color: 0xb03a2a, roughness: 0.8 });
  const bridgeLen = 26, bx = 62;
  const deck = new THREE.Mesh(new THREE.BoxGeometry(bridgeLen, 0.3, 3.2), red);
  deck.position.set(bx, 0.1, -230); deck.name = 'CauTheHuc'; deck.castShadow = true; deck.receiveShadow = true;
  root.add(deck);
  for (const dz of [-1.5, 1.5]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(bridgeLen, 0.12, 0.12), red);
    rail.position.set(bx, 1.1, -230 + dz); rail.name = 'BridgeRail'; rail.castShadow = true;
    root.add(rail);
    for (let i = 0; i <= 8; i++) {
      const post = new THREE.Mesh(new THREE.BoxGeometry(0.12, 1.0, 0.12), red);
      post.position.set(bx - bridgeLen / 2 + (i * bridgeLen) / 8, 0.65, -230 + dz);
      post.name = 'BridgePost'; root.add(post);
    }
  }

  // Trees along the walkway and on the islands
  const trees = [];
  for (let t = 0; t < Math.PI * 2; t += 11 / (Math.hypot(LAKE_A * Math.sin(t), LAKE_B * Math.cos(t)) + 1)) {
    const o = 2.6 + rand() * 1.0;
    trees.push({ x: (LAKE_A + o) * Math.cos(t), z: (LAKE_B + o) * Math.sin(t), h: 6 + rand() * 6, r: 2.2 + rand() * 1.6, y: 0.08 });
  }
  for (const [cx, cz] of [[-21, 122], [36, -230]]) {
    for (let i = 0; i < 5; i++) {
      const a = rand() * 6.283, r = 6 + rand() * 4;
      trees.push({ x: cx + Math.cos(a) * r, z: cz + Math.sin(a) * r, h: 5 + rand() * 4, r: 2 + rand() * 1.2, y: 0.8 });
    }
  }

  root.updateMatrixWorld(true);
  root.traverse((o) => { o.matrixAutoUpdate = false; });

  // Lake footprint in local XY (x, -z) so Lake can use it directly
  const lakeShape = new THREE.Shape();
  lakeShape.absellipse(0, 0, LAKE_A, LAKE_B, 0, Math.PI * 2, false, 0);
  const lakeGeo = new THREE.ShapeGeometry(lakeShape, 96);

  return { root, trees, lakeGeo, waterY: CFG.lakeY };
}
