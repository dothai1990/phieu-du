// Shared constants. Units: metres, +X east, +Y up, -Z north (see docs/SPEC.md "Hợp đồng").
export const CFG = {
  lakeY: -0.6,
  maxAlt: 150,
  // Sun for a Hanoi late afternoon: west-south-west, low in the sky.
  sunAzimuthDeg: 250, // compass angle, 0 = north, 90 = east
  sunElevationDeg: 18, // matches the sun in assets/env/DaySkyHDRI063B_2K.exr (about 18-19 deg)
  sunColor: 0xffd2a0,
  sunIntensity: 3.4,
  exposure: 0.9,
  toneMapping: 4, // THREE.ACESFilmicToneMapping; tm=agx|neutral in the URL to compare
  envIntensity: 2.0,
  hemiIntensity: 0.25,
  skyBackgroundIntensity: 2.6,
  hdri: 'env/DaySkyHDRI063B_2K.exr', // under assets/, CC0 ambientCG
  hdriYawOffset: 0,
  // Slightly hazy, warm Hanoi air
  fogColor: 0xa9b6be, // = HDRI horizon away from the sun x skyBackgroundIntensity, so far buildings meet the sky
  fogSunColor: 0xe6cfa6, // haze toward the sun
  fogSunPower: 3,
  fogDensity: 0.0010,
  shadowNear: 34, // shadow box half-size at ground level (m); grows with altitude
  ao: { radius: 0.55, intensity: 1.0 },
  bloom: { strength: 0.12, radius: 0.5, threshold: 1.8 },
  grade: { vignette: 0.22, warm: 1.0, saturation: 1.1 },
  camFov: 62,
  camNear: 0.06,
  camNearMax: 0.8, // near plane at altitude; far stuff needs the depth precision
  camFar: 3800,
  // Bird
  birdRadius: 0.26,
  // D26: no auto-forward. fwd/back/strafe = top speeds for W / S / A,D; levelPitch = aim pitch that flies level; bob = hover bob (visual only)
  fly: { fwd: 14, back: 4, strafe: 6, levelPitch: -0.12, flapLift: 5.5, dive: 6.5, turnRate: 2.6, bob: 0.05 },
  walk: { speed: 1.7, back: 1.0, strafe: 1.3, turnRate: 9 },
  // D27 flight boundary: manifest bbox inset by `inset`; inside `band` the bird is pushed back and outward speed shrinks to 0 at the edge;
  // fog thickens within `fogBand` of the edge (camera distance), up to (1 + fogBoost) x density; hint shows when pressing within `press` m.
  bounds: { inset: 60, band: 40, push: 6, fogBand: 130, fogBoost: 5, press: 12, hintHold: 1.5 },
  lookReturn: 0.8, // seconds: camera eases back behind the bird after free look (D26)
  // Camera arm
  camDistDefault: 2.4,
  camDistMin: 0.8,
  camDistMax: 14,
  mouseSens: 0.0022,
  // Where the bird starts: south end of the lake, looking north.
  spawn: { x: 0, y: 28, z: 330, yaw: 0 },
  quality: {
    low: { pixelRatio: 1, shadowSize: 1024, reflection: false, waterRes: 256, ao: { on: true, scale: 0.5, samples: 8 }, bloom: false, aa: 'fxaa', grain: 0.02 },
    high: { pixelRatio: 1.25, shadowSize: 2048, reflection: true, waterRes: 512, ao: { on: true, scale: 0.6, samples: 8 }, bloom: true, aa: 'smaa', grain: 0.032 },
    // D22 "Tối đa" (strong PCs). Every heavy feature has its own knob here; URL ?cfg= cannot reach nested keys, edit this block to tune.
    // Target ~60 fps at 1440p on an RTX 3070-class GPU; on an iGPU it only has to run.
    max: {
      pixelRatio: 2, // = device pixel ratio, capped here
      shadowSize: 4096,
      reflection: true, waterRes: 1536,
      ao: { on: true, scale: 1, samples: 16, radius: 0.45, intensity: 1.25, pdRings: 3 }, // radius/intensity = contact-shadow strength
      bloom: true, bloomStrength: 0.09, aa: 'smaa', grain: 0.045, // TAA left out: three's TAA only accumulates while the camera is still (ghosting while flying)
      anisotropy: 16,
      hires: true, // 4K HDRI + 2K ground set (pipeline/fetch_hires.py); falls back silently to the normal files
      csm: { on: true, cascades: 3, maxFar: 1400, mode: 'practical', margin: 300, bias: -0.0002, normalBias: 0.03, radius: 3, fade: true },
      godrays: { on: true, scale: 0.5, samples: 40, intensity: 0.55, density: 0.9, decay: 0.965, threshold: 0.9, clamp: 5 },
      dof: { on: false, focus: 6, range: 5, strength: 5 }, // depth of field: off by default; focus/range in metres, strength = max blur radius (px)
      hfog: { on: true, base: 0.78, boost: 1.9, scaleH: 38, y0: -0.6 }, // height fog: density x base everywhere, plus boost x exp(-(y-y0)/scaleH) near the ground
      water: { blur: 3.2, detail: 0.5, trees: true, grass: true }, // mirror blur (px), extra ripple detail, trees at LOD0 / grass in the mirror
      grass: { density: 2, range: 1.5 },
      trees: { lod0: 1.5, far: 1.35, translucency: 0.55, impostorShadow: true },
    },
  },
};

// Quality asked for at start (URL q=, else the saved choice); 'low' if unknown. Used by loaders that run before Stage.setQuality.
export function wantedQuality() {
  let q = null;
  try { q = new URLSearchParams(location.search).get('q') || localStorage.getItem('hoguom.quality'); } catch (e) { /* storage blocked */ }
  return CFG.quality[q] ? q : 'low';
}

export const DEFAULT_ATTRIBUTION = [
  '© OpenStreetMap contributors',
  'Esri World Imagery',
  'Poly Haven, ambientCG',
];

// D27: manifest bbox (south/west/north/east lat-lon) -> scene rectangle {x0,x1,z0,z1}, inset by `inset` m.
// Same local tangent formula as pipeline/geo.py (WGS84 radii at the origin). Null if the manifest has no bbox.
export function boundsFromManifest(m, inset = CFG.bounds.inset) {
  const b = m?.bbox, o = m?.coordinates?.origin || { lat: 21.0288, lon: 105.8525 };
  if (!b) return null;
  const A = 6378137.0, E2 = 6.69437999014e-3, phi = o.lat * Math.PI / 180, s = 1 - E2 * Math.sin(phi) ** 2;
  const mLat = (Math.PI / 180) * A * (1 - E2) / s ** 1.5, mLon = (Math.PI / 180) * A * Math.cos(phi) / s ** 0.5;
  return {
    x0: (b.west - o.lon) * mLon + inset, x1: (b.east - o.lon) * mLon - inset,
    z0: -(b.north - o.lat) * mLat + inset, z1: -(b.south - o.lat) * mLat - inset,
  };
}
