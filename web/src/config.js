// Shared constants. Units: metres, +X east, +Y up, -Z north (see docs/SPEC.md "Hợp đồng").
export const CFG = {
  lakeY: -0.6,
  maxAlt: 150,
  // Sun for a Hanoi morning, 9-10 o'clock (anh chốt 2026-12-24): east-south-east, ~40 deg (equinox 9:00 = az 110, el 41).
  sunAzimuthDeg: 110, // compass angle, 0 = north, 90 = east; the HDRI is turned so its sun faces this (stage.js)
  sunElevationDeg: 39.3, // = the sun measured in assets/env/DaySkyHDRI067B_2K.exr (39.34 deg, data/work/rebuild_1224/exr_sun.mjs); pipeline/gi.py bakes for this
  sunColor: 0xffe2bc, // morning sun at ~40 deg: warm white (was 0xffd2a0 orange for 18 deg)
  sunIntensity: 4.1, // 2026-12-28 street light: was 3.4 (x1.2, plan B of data/work/quick_1228; also scales gi.js bounce and the max-quality CSM light)
  shadowIntensity: 0.85, // 2026-12-28: 1 = shadow takes all the sun (ink-black shade); 0.85 leaves 15 % (stage.js ?shi=)
  shadowRadius: 3.5, // was 2.5 (PCF blur, texels); ?shr=
  exposure: 0.9,
  toneMapping: 4, // THREE.ACESFilmicToneMapping; tm=agx|neutral in the URL to compare
  envIntensity: 1.43, // 2026-12-28: was 1.1 (x1.3). // sky light vs sun: shade ~2.5x darker than sunlit ground like the photo refs (was 2.0 + hemi 0.25 at 18 deg: shade only 25 % darker)
  hemiIntensity: 0.12,
  // 2026-12-25 light_1225: warm bounce from sunlit facades into street ground in sun shadow (groundmat.js STREET_BOUNCE): share of the sun's
  // irradiance (gain), kept x open where the ground is sunlit, warm tint like gi.js. ?sb=0 = off.
  streetBounce: { gain: 0.25, open: 0.25, tint: [1.0, 0.88, 0.72] }, // 0.25 chosen 2026-12-25 (light_1225 rawd: hangbai shaded road 53/1.10 vs photo 59/1.21; 0.15 + AO wrap = 46/1.28)
  // 2026-12-24 light_1224: was 2.6 = sky at ~0.9 after ACES, then the grade wb (> 1) + warm clipped it to a pinkish white near the horizon.
  // Lower + more saturated + a blue tint against the grade's warm push (stage.js patchSky; ?skyfix=0 = old sky). Env light unchanged.
  skyBackgroundIntensity: 1.8,
  skySaturation: 1.35,
  skyTint: [0.94, 1.0, 1.07],
  skySatFade: [0.3, 0.6], // saturation boost fades out over this texel chroma ((max-min)/max, linear): pale horizon only, deep blue untouched
  // 2026-12-25 haze (stage.js patchSky, ?haze=0 = off): blend the visible sky toward one grey-blue colour (linear, after the intensity, before
  // skyTint), `amount` at the horizon, gone by `top` degrees, x(1 + anti) in the anti-sun half. Photos: horizon sRGB 200-235, b/r 1.03-1.12.
  skyHaze: { amount: 0.85, top: 25, anti: 0.2, r: 0.76, g: 0.79, b: 0.82 }, // main 2026-12-25: between tune sets hb (colour 0.8: lakeN b/r 1.29, photo 1.07) and hc (amount 0.9: hides the bright clouds)
  // 2026-12-25 light_1225: aureole soft knee (linear sky after skyBackgroundIntensity; stage.js patchSky, ?knee=0 = off). The sky 4-30 deg off the sun is
  // L 1.2-3 (light_1225/skysun.mjs) = flat white after ACES + grade; compressed above `knee` toward `cap`, colour ratios kept; disc (< `disc` deg) untouched.
  skyKnee: { knee: 0.7, cap: 1.1, disc: 2.5 },
  skySunClip: 16, // cap of the HDRI sky texels (the sun disc is far brighter): keeps the disc, stops bloom / shafts washing out the frame
  hdri: 'env/DaySkyHDRI067B_2K.exr', // under assets/, CC0 ambientCG; sun at u = 0.5 (du 0.01 deg) so no yaw offset
  hdriYawOffset: 0,
  // Slightly hazy, warm Hanoi air
  fogColor: 0xa3b1bd, // = HDRI horizon away from the sun x skyBackgroundIntensity, so far buildings meet the sky (067B horizon is bluer/darker than 063B: old 0xa9b6be x ratio)
  fogSunColor: 0xe6cfa6, // haze toward the sun
  fogSunPower: 3,
  fogDensity: 0.0008, // 2026-12-24 photo-match: was 0.0010 (far lake shore washed out next to the photos)
  shadowNear: 34, // shadow box half-size at ground level (m); grows with altitude
  ao: { radius: 0.55, intensity: 1.0 },
  bloom: { strength: 0.1, radius: 0.45, threshold: 6 }, // threshold 6 (was 1.8): only the sun disc and its halo bloom; lit walls and clouds no longer spill a veil over the frame
  grade: { vignette: 0.22, warm: 1.0, saturation: 1.1 },
  // D31 look (2026-12-23; ?look=0 = the values above). Calibrated with web/tools/grade_refs.py against 14 Wikimedia daytime photos of Hoan Kiem / Hanoi streets
  // (data/raw/grade_refs, local): the game was darker (luma 0.31 vs 0.38), its blacks lifted (p2 0.105 vs 0.05) and greener (R/G 0.94 vs 1.05).
  // grade (display space, after tone mapping): lift = black point, contrast = S-curve mix, wb = RGB gain, green = lime vegetation pulled toward olive.
  look: {
    // 2026-12-24 photo-match (web/tools/photomatch*, docs/research/photomatch.md, 7 photos at the exact GPS spots): was exposure 1.05, lift 0.035, contrast 0.2,
    // wb [1.03, 1, 0.97], warm 1, saturation 1 = blacks lifted (p2 32 vs 11), whites short (p98 217 vs 244), too yellow-green (B/G 0.91 vs 0.96).
    // wb above 1 = white point (lets highlights reach white); its R > B > G split takes the green-yellow cast out.
    exposure: 1.3, // 2026-12-28 street light: was 0.97 (plan B: with the new auto exposure, streets matched the photo luma better)
    grade: { vignette: 0.2, warm: 0.65, saturation: 0.95, lift: 0.09, contrast: 0.45, wb: [1.11, 1.06, 1.085], green: 0.3 },
  },
  // D31 eye adaptation defaults (per level: quality.*.autoExposure). key = log2 HDR luminance that keeps the base exposure; strength = share of the
  // difference corrected (1 = full); minEv/maxEv = stops around the base; up/down = time constants (s) when brightening / darkening; every = frames per reading.
  // skyWeight = metering weight of rows above the horizon (look.js _rowWeights; 1 = old centre-weighted metering incl. sky).
  // 2026-12-25 light_1225: was strength 0.5, minEv -0.7, maxEv 0.6, up 0.8, down 1.6, sky metered fully -> ev 0.6..1.45 between views.
  // 2026-12-28 street light: was key -2.5, strength 0.5, minEv -0.7, maxEv 0.6, up 0.8, down 1.6 (sat on the +0.6 clamp in dark streets).
  autoExposure: { key: -3.3, strength: 0.35, minEv: -0.35, maxEv: 0.35, up: 2.5, down: 1.5, every: 6, skyWeight: 0.15 },
  camFov: 62,
  camNear: 0.06,
  camNearMax: 0.8, // near plane at altitude; far stuff needs the depth precision
  camFar: 3800,
  // Bird
  birdRadius: 0.26,
  // D26: no auto-forward. fwd/back/strafe = top speeds for W / S / A,D; levelPitch = aim pitch that flies level; bob = hover bob (visual only)
  fly: { fwd: 14, back: 4, strafe: 6, levelPitch: -0.12, flapLift: 5.5, dive: 6.5, turnRate: 2.6, bob: 0.05, acc: 1.1, dec: 1.4, glideAt: 9, glideSink: 0 },
  walk: { speed: 1.7, back: 1.0, strafe: 1.3, turnRate: 9 },
  // D19 characters (ids = URL ?char=). Pigeon = the base values above. Per character: radius/off = flight sphere and its height above the feet,
  // walkR/walkY/step = walking sphere (radius, centre height) and highest step, headH = camera focus above the feet, camDist/camMin/camMax/armMin = chase camera,
  // fly/walk override CFG.fly/CFG.walk (acc/dec = inertia rates; glideAt = speed where Flap turns to Glide; glideSink = m/s lost while gliding on W),
  // walkRef = ground speed at which the Walk clip plays 1x, flapRate = Flap clip speed. Sizes: see pipeline/characters/species.py.
  defaultChar: 'chimlac',
  charOrder: ['chimlac', 'hac', 'co', 'bocau'],
  chars: {
    chimlac: { name: 'Chim Lạc', note: 'Chim trống đồng, bay vừa tầm', file: 'characters/chimlac.glb', size: 2.0,
      radius: 0.40, off: 0.36, walkR: 0.34, walkY: 0.7, step: 0.45, headH: 0.6, camDist: 4.2, camMin: 1.5, camMax: 20, armMin: 0.8, hide: 0.9,
      fly: { fwd: 12, back: 3.5, strafe: 5, flapLift: 5, dive: 6, turnRate: 2.2, acc: 0.95, dec: 1.25, glideAt: 8, glideSink: 0.5, bob: 0.08 },
      walk: { speed: 1.5, back: 0.9, strafe: 1.1, turnRate: 7 }, walkRef: 1.3, flapRate: 1 },
    hac: { name: 'Hạc', note: 'Lớn, bay chậm và êm', file: 'characters/hac.glb', size: 3.2,
      radius: 0.62, off: 0.58, walkR: 0.5, walkY: 1.1, step: 0.6, headH: 1.0, camDist: 6.5, camMin: 2.2, camMax: 28, armMin: 1.2, hide: 1.4,
      fly: { fwd: 10, back: 3, strafe: 4, flapLift: 4, dive: 5, turnRate: 1.7, acc: 0.7, dec: 0.95, glideAt: 6.5, glideSink: 0.35, bob: 0.12 },
      walk: { speed: 1.3, back: 0.8, strafe: 0.9, turnRate: 5 }, walkRef: 1.2, flapRate: 1 },
    co: { name: 'Cò trắng', note: 'Nhẹ, lượn êm', file: 'characters/co.glb', size: 2.1,
      radius: 0.42, off: 0.38, walkR: 0.36, walkY: 0.8, step: 0.45, headH: 0.7, camDist: 4.5, camMin: 1.5, camMax: 20, armMin: 0.85, hide: 0.95,
      fly: { fwd: 11, back: 3.2, strafe: 4.5, flapLift: 4.5, dive: 5.5, turnRate: 2.0, acc: 0.8, dec: 1.05, glideAt: 7, glideSink: 0.25, bob: 0.1 },
      walk: { speed: 1.3, back: 0.8, strafe: 1.0, turnRate: 6 }, walkRef: 1.1, flapRate: 1 },
    bocau: { name: 'Bồ câu', note: 'Nhỏ, nhanh, len được phố hẹp', file: 'pigeon.glb', size: 1.0,
      radius: 0.26, off: 0.22, walkR: 0.22, walkY: 0.45, step: 0.3, headH: 0.22, camDist: 2.4, camMin: 0.8, camMax: 14, armMin: 0.4, hide: 0.45,
      fly: { acc: 1.1, dec: 1.4, glideAt: 9, glideSink: 0 }, walk: {}, walkRef: 1.2, flapRate: 1 },
  },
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
  // D18 tile streaming (?stream=1, stream.js). range = tile visible distance (m, to the tile box) by quality; unloaded beyond range x hysteresis after unloadDelay s;
  // concurrent = parallel tile fetches; attachMs / bvhMs = per-frame time budget for merging a tile / building collision BVHs; collideR (+collideHyst) = tiles within it
  // around the BIRD carry collision; budgetMB = estimated GPU bytes of tiles kept (region.json `gpu`); lookAhead (s) x velocity = point loaded toward; viewBias = priority gain
  // for tiles in the view direction; spawnR = tiles loaded before the menu; planMs = how often priorities are recomputed.
  stream: {
    range: { phone: 450, low: 700, high: 1000, max: 1400 }, hysteresis: 1.25, unloadDelay: 4, concurrent: 3, attachMs: 4, bvhMs: 3,
    batch: 2, // tiles per group side that share one merged mesh per material (batch.js): 2 = 400 m groups; 1 = one mesh per tile (URL: ?batch=N)
    // budgetMB (D18 S3): GPU bytes (region.json `gpu`: city + near of the tile) the loaded tiles may add up to. Measured on ha-noi: all 72 tiles = 341 MB (was 278 before the
    // 2026-12-22 'bỏ hoàn hảo' rebuild, x1,23), the worst ring of tiles inside the visible range = ~308 MB (low, 700 m; was 251) / 341 MB (high, 1000 m). Low = 1.2 x its ring; phone is for the Android build (D21) and
    // is smaller than the low ring on purpose (it then shortens the range). Over budget: the least recently needed tile outside the needed ring goes first.
    collideR: 250, collideHyst: 60, budgetMB: { phone: 245, low: 370, high: 520, max: 740 }, lookAhead: 3, viewBias: 0.35, spawnR: 300, planMs: 120,
  },
  quality: {
    low: { pixelRatio: 1, shadowSize: 1024, reflection: false, waterRes: 256, ao: { on: true, scale: 0.5, samples: 8 }, bloom: false, aa: 'fxaa', grain: 0.02 },
    high: { pixelRatio: 1.25, shadowSize: 2048, reflection: true, waterRes: 512, ao: { on: true, scale: 0.6, samples: 8 }, bloom: true, aa: 'smaa', grain: 0.032,
      // D31: eye adaptation, cloud shadows (strength = light taken by a cloud, size m, drift m/s), bloom on sunlit highlights, height fog, cheap mirror blur
      autoExposure: true, clouds: { strength: 0.32, size: 300, speed: 3.5 }, bloomThreshold: 3.2, bloomStrength: 0.07,
      hfog: { on: true, base: 0.78 }, water: { blur: 4, detail: 0.12, taps: 6, trees: false, grass: false } }, // 2026-12-24 lake photo-match: was blur 2.2, detail 0.3
    // D22 "Tối đa" (strong PCs). Every heavy feature has its own knob here; URL ?cfg= cannot reach nested keys, edit this block to tune.
    // Target ~60 fps at 1440p on an RTX 3070-class GPU; on an iGPU it only has to run.
    max: {
      pixelRatio: 2, // = device pixel ratio, capped here
      shadowSize: 4096,
      reflection: true, waterRes: 1536,
      ao: { on: true, scale: 1, samples: 16, radius: 0.45, intensity: 1.25, pdRings: 3 }, // radius/intensity = contact-shadow strength
      bloom: true, bloomStrength: 0.09, aa: 'smaa', grain: 0.045, // aa = fallback with ?taa=0; TAA + contact shadows: nearfx.js NEAR_DEFAULTS (override here with taa:{...} / contactShadows:{...})
      anisotropy: 16,
      hires: true, // 4K HDRI + 2K ground set (pipeline/fetch_hires.py); falls back silently to the normal files
      csm: { on: true, cascades: 3, maxFar: 1400, mode: 'practical', margin: 300, bias: -0.0002, normalBias: 0.03, radius: 3, fade: true },
      godrays: { on: true, scale: 0.5, samples: 40, intensity: 0.42, density: 0.9, decay: 0.965, threshold: 0.9, clamp: 5 },
      dof: { on: false, focus: 6, range: 5, strength: 5 }, // depth of field: off by default; focus/range in metres, strength = max blur radius (px)
      hfog: { on: true, base: 0.78, boost: 1.9, scaleH: 38, y0: -0.6 }, // height fog: density x base everywhere, plus boost x exp(-(y-y0)/scaleH) near the ground
      water: { blur: 8, detail: 0.2, taps: 12, trees: true, grass: true }, // 2026-12-24: was blur 3.2, detail 0.5 (sharp cloud mirror, choppy); // mirror blur (px), extra ripple detail, blur taps, trees at LOD0 / grass in the mirror
      autoExposure: true, clouds: { strength: 0.35, size: 300, speed: 3.5 }, bloomThreshold: 2.6, // D31 (see high)
      grade: { vignette: 0.26 }, // D31: a touch more vignette with the film grain at max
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
