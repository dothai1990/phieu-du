// Renderer, sky + HDRI light, sun, fog, post chain (AO, bloom, grade, AA), quality switch. No game logic.
// Debug URL params: tm=aces|agx|neutral (tone map), exp=<number> (exposure), post=0 (skip the composer), ao=0|1, cfg=key:value,...
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { GTAOPass } from 'three/addons/postprocessing/GTAOPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { FXAAPass } from 'three/addons/postprocessing/FXAAPass.js';
import { SMAAPass } from 'three/addons/postprocessing/SMAAPass.js';
import { CFG, wantedQuality } from './config.js';
import { GodRaysPass, DofPass, CascadedSun, setAnisotropy } from './maxfx.js';
import { loadGroundTextures, GROUND } from './groundmat.js';
import { windU } from './treemat.js';
import { ExposurePass, patchCloudShadows, updateClouds } from './look.js';
import { installNearFx } from './nearfx.js';

export function sunDirection() {
  const az = THREE.MathUtils.degToRad(CFG.sunAzimuthDeg);
  const el = THREE.MathUtils.degToRad(CFG.sunElevationDeg);
  // compass: north = -Z, east = +X
  return new THREE.Vector3(Math.sin(az) * Math.cos(el), Math.sin(el), -Math.cos(az) * Math.cos(el)).normalize();
}

// Fog that warms toward the sun, like real haze: patched into three's fog chunks once, constants baked in
// (no per-material uniforms needed). Must run before any material compiles.
// 2026-12-29 region edge: shared uniform by reference (like look.js cloudU): x,y = centre (m, world xz) of the data rectangle, z,w = half size; z <= 0 = off.
// The fog chunk reads it: a fragment near / beyond the rectangle edge gets fog up to `strength` (setRegionEdge below).
export const edgeU = { x: 0, y: 0, z: 0, w: 0 };
function patchFog(sunDir, warm, power, edge = null) {
  const v = (c) => `vec3(${c.r.toFixed(4)}, ${c.g.toFixed(4)}, ${c.b.toFixed(4)})`;
  const C = THREE.ShaderChunk;
  if (C.fog_fragment.includes('vFogDir')) return;
  const NL = '\n\t';
  C.fog_pars_vertex = C.fog_pars_vertex.replace('varying float vFogDepth;', 'varying float vFogDepth;' + NL + 'varying vec3 vFogDir;');
  C.fog_vertex = C.fog_vertex.replace('vFogDepth = - mvPosition.z;', 'vFogDepth = - mvPosition.z;' + NL + 'vFogDir = transpose( mat3( viewMatrix ) ) * mvPosition.xyz;');
  C.fog_pars_fragment = C.fog_pars_fragment.replace('varying float vFogDepth;', 'varying float vFogDepth;' + NL + 'varying vec3 vFogDir;');
  if (edge) {
    C.fog_pars_fragment += ['', '#ifdef USE_FOG', 'uniform vec4 edgeP;', '#endif', ''].join('\n');
    for (const k of ['basic', 'standard', 'physical', 'lambert', 'phong', 'toon']) if (THREE.ShaderLib[k]) THREE.ShaderLib[k].uniforms.edgeP = { value: edgeU };
    THREE.UniformsLib.fog.edgeP = { value: edgeU };
  }
  // D22 height fog: a negative fogDensity switches it on (low/high keep a positive one, so they fog exactly as before).
  // World height of the fragment = cameraPosition.y + vFogDir.y; the fog thickness along the ray is averaged analytically.
  const hf = CFG.quality.max.hfog;
  C.fog_fragment = C.fog_fragment.replace('float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );',
    `float fogD = vFogDepth;
		if ( fogDensity < 0.0 ) {
			float yc = max( cameraPosition.y - ( ${hf.y0.toFixed(2)} ), 0.0 ), dy = vFogDir.y, H = ${hf.scaleH.toFixed(2)};
			float avg = abs( dy ) > 0.01 ? H * ( exp( - yc / H ) - exp( - ( yc + dy ) / H ) ) / dy : exp( - yc / H );
			fogD *= 1.0 + ${hf.boost.toFixed(3)} * clamp( avg, 0.0, 1.0 );
		}
		float fogFactor = 1.0 - exp( - fogDensity * fogDensity * fogD * fogD );${edge ? `
		if ( edgeP.z > 0.0 ) { // region edge: extra fog by the fragment's distance to the data rectangle, not to the camera; near things stay crisp
			vec2 edq = abs( cameraPosition.xz + vFogDir.xz - edgeP.xy ) - edgeP.zw;
			fogFactor = max( fogFactor, ${edge.strength.toFixed(3)} * smoothstep( -${edge.width.toFixed(1)}, 40.0, max( edq.x, edq.y ) ) * smoothstep( 30.0, 150.0, fogD ) );
		}` : ''}`);
  // D24 aerial perspective: far things lose colour and lean blue-grey (the fog colour itself matches the HDRI horizon)
  C.fog_fragment = C.fog_fragment.replace('gl_FragColor.rgb = mix( gl_FragColor.rgb,',
    'gl_FragColor.rgb = mix( gl_FragColor.rgb, vec3( dot( gl_FragColor.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ) ) * vec3( 0.93, 0.985, 1.07 ), clamp( fogFactor * 0.62, 0.0, 1.0 ) );\n\t\tgl_FragColor.rgb = mix( gl_FragColor.rgb,');
  C.fog_fragment = C.fog_fragment.replace('fogColor, fogFactor',
    `mix( fogColor, ${v(warm)}, pow( max( dot( normalize( vFogDir ), vec3( ${sunDir.x.toFixed(4)}, ${sunDir.y.toFixed(4)}, ${sunDir.z.toFixed(4)} ) ), 0.0 ), ${power.toFixed(1)} ) ), fogFactor`);
}

// 2026-12-24 sky picture (light_1224): the hazy DaySkyHDRI067B x 2.6 went through ACES at ~0.9 and the grade's white balance (> 1) + warm
// highlights clipped it to a pinkish white near the horizon. Only the visible sky changes here (three's backgroundCube shader, constants baked
// once like patchFog): more saturation and a blue tint that cancels the grade's warm push. The env light (scene.environment) is untouched.
// The saturation boost fades out with the texel's own chroma (fade = [lo, hi] of (max-min)/max, linear): the pale horizon gets all of it,
// the already deep blue away from the sun none (a flat x1.35 turned that part an unreal deep blue, b/r 2.1 on lakeN).
// Haze (CFG.skyHaze, D31 photo-match 2026-12-25): real Hanoi skies are hazy, a grey-blue near-neutral band at the horizon (photos sRGB
// 200-235, b/r 1.03-1.12) while the clear HDRI blows out toward the sun (240-253) and is a deep saturated blue away from it (lakeN b/r 2.1).
// Blend toward one measured haze colour (linear, after backgroundIntensity), full near the horizon, gone by `top` degrees of elevation,
// a bit more in the anti-sun half (`anti`) where the HDRI is bluest. One target pulls both the blown and the too-deep parts to the photos.
function patchSky(sat, tint, fade = [0.3, 0.6], haze = null, sunDir = null, knee = null, horizon = null) {
  const L = THREE.ShaderLib.backgroundCube;
  if (L.fragmentShader.includes('skySat')) return;
  const f = (v) => Number(v).toFixed(4);
  // 2026-12-25 skyKnee: the aureole is L 1.2-3 (x1.8) from 4 to 30 deg off the sun, deep in the ACES shoulder: tone mapping + grade made it a flat
  // white (light_1225/skysun.mjs). Soft-compress the luminance above `knee` toward `cap` keeping the colour ratios, so it stays a pale blue;
  // the disc itself (< `disc` deg) keeps its full value for bloom / light shafts.
  const kn = knee && knee.cap > knee.knee && sunDir ? `
	{ vec3 kD = normalize( vWorldDirection );
	float kL = dot( texColor.rgb, vec3( 0.2126, 0.7152, 0.0722 ) );
	float kR = ${f(knee.cap - knee.knee)};
	float kC = kL > ${f(knee.knee)} ? ${f(knee.knee)} + kR * ( 1.0 - exp( - ( kL - ${f(knee.knee)} ) / kR ) ) : kL;
	float kW = 1.0 - smoothstep( ${f(Math.cos(THREE.MathUtils.degToRad(knee.disc)))}, ${f(Math.cos(THREE.MathUtils.degToRad(knee.disc * 0.5)))}, dot( kD, vec3( ${f(sunDir.x)}, ${f(sunDir.y)}, ${f(sunDir.z)} ) ) );
	texColor.rgb *= mix( 1.0, kC / max( kL, 1e-4 ), kW ); } // skyKnee` : '';
  const hz = haze && haze.amount > 0 && sunDir ? `
	vec3 skyD = normalize( vWorldDirection );
	float skyAnti = 0.5 - 0.5 * dot( normalize( skyD.xz + vec2( 1e-5 ) ), normalize( vec2( ${f(sunDir.x)}, ${f(sunDir.z)} ) ) );
	float skyH = ${f(haze.amount)} * ( 1.0 + ${f(haze.anti || 0)} * skyAnti ) * ( 1.0 - smoothstep( -0.02, sin( radians( ${f(haze.top)} ) ), skyD.y ) );
	texColor.rgb = mix( texColor.rgb, vec3( ${f(haze.r)}, ${f(haze.g)}, ${f(haze.b)} ), clamp( skyH, 0.0, 1.0 ) ); // skyHaze` : '';
  // 2026-12-30: the far ground fades to CFG.fogColor (warm toward the sun) but the sky above it was brighter: a hard line at the horizon. The visible
  // sky now takes the same colour at the horizon and leaves it by `top` degrees (CFG.skyHorizon, ?hz=0 = old).
  const col = (c) => `vec3( ${f(c.r)}, ${f(c.g)}, ${f(c.b)} )`;
  const hor = horizon && sunDir ? `
    { vec3 hD = normalize( vWorldDirection );
    float hW = ${f(horizon.amount)} * ( 1.0 - smoothstep( 0.0, sin( radians( ${f(horizon.top)} ) ), hD.y ) );
    vec3 hC = mix( ${col(horizon.fog)}, ${col(horizon.warm)}, pow( max( dot( hD, vec3( ${f(sunDir.x)}, ${f(sunDir.y)}, ${f(sunDir.z)} ) ), 0.0 ), ${f(horizon.power)} ) );
    texColor.rgb = mix( texColor.rgb, hC, hW ); }` : '';
  L.fragmentShader = L.fragmentShader.replace('texColor.rgb *= backgroundIntensity;',
    `texColor.rgb *= backgroundIntensity;${kn}
	float skyL = dot( texColor.rgb, vec3( 0.2126, 0.7152, 0.0722 ) ); // skySat
	float skyMx = max( max( texColor.r, texColor.g ), max( texColor.b, 1e-4 ) );
	float skyC = ( skyMx - min( min( texColor.r, texColor.g ), texColor.b ) ) / skyMx;
	float skyS = mix( ${sat.toFixed(3)}, 1.0, smoothstep( ${fade[0].toFixed(3)}, ${fade[1].toFixed(3)}, skyC ) );
	texColor.rgb = max( mix( vec3( skyL ), texColor.rgb, skyS ), 0.0 );${hz}
	texColor.rgb *= vec3( ${tint.map((t) => t.toFixed(3)).join(', ')} );${hor}`);
}

const TONE = { aces:THREE.ACESFilmicToneMapping, agx: THREE.AgXToneMapping, neutral: THREE.NeutralToneMapping };

// Display-space finish after tone mapping: warm highlights / neutral shadows, slight saturation,
// vignette, and a hair of noise so the sky gradient does not band in 8 bit.
const GRADE_UNIFORMS = 'uniform float uVignette; uniform float uWarm; uniform float uSat; uniform float uAspect; uniform float uGrain; uniform float uTime;\n' +
  'uniform float uLift; uniform float uContrast; uniform vec3 uWB; uniform float uGreen;\n';
const GRADE_BODY = `
  vec3 c = gl_FragColor.rgb;
  c = max((c - uLift) / (1.0 - uLift), 0.0);             // D31 black point (the haze lifted shadows above real photos)
  c = mix(c, c * c * (3.0 - 2.0 * c), uContrast) * uWB;   // gentle display S-curve + white balance toward warm-grey Hanoi daylight
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(c, vec3(l) * vec3(1.0, 1.0, 0.92), clamp((c.g - max(c.r, c.b)) * 3.0, 0.0, 1.0) * uGreen); // lime greens -> olive
  c += vec3(0.030, 0.012, -0.028) * uWarm * smoothstep(0.35, 0.95, l);
  c = mix(vec3(l), c, uSat);
  vec2 d = (vUv - 0.5) * vec2(uAspect, 1.0);
  c *= 1.0 - uVignette * smoothstep(0.30, 0.95, length(d) * 1.25);
  float n = fract(sin(dot(gl_FragCoord.xy, vec2(12.9898, 78.233))) * 43758.5453);
  float g = fract(sin(dot(gl_FragCoord.xy + fract(uTime * 0.37) * 211.0, vec2(12.9898, 78.233))) * 43758.5453) - 0.5;   // film grain: changes every frame, strongest in the mid-tones
  gl_FragColor.rgb = c + (n - 0.5) / 255.0 + g * uGrain * (1.0 - 0.6 * abs(l * 2.0 - 1.0));
`;

// 2026-12-31 maxperf: GPU time of a whole frame (EXT_disjoint_timer_query_webgl2), read a few frames late; ms = last result, null if none.
// Only one timer query may run at a time: prof.js (?prof=1) pauses this one and fills `ms` itself.
class GpuFrameTimer {
  constructor(renderer) {
    this.gl = renderer.getContext(); this.ext = this.gl.getExtension('EXT_disjoint_timer_query_webgl2');
    this.q = []; this.free = []; this.ms = null; this.paused = false; this.on = false;
  }
  begin() {
    if (!this.ext || this.paused || this.on) return;
    this.poll();
    if (this.q.length > 5) return;
    this.cur = this.free.pop() || this.gl.createQuery(); this.gl.beginQuery(this.ext.TIME_ELAPSED_EXT, this.cur); this.on = true;
  }
  end() { if (!this.on) return; this.gl.endQuery(this.ext.TIME_ELAPSED_EXT); this.q.push(this.cur); this.on = false; }
  poll() {
    const gl = this.gl, dis = gl.getParameter(this.ext.GPU_DISJOINT_EXT);
    while (this.q.length && gl.getQueryParameter(this.q[0], gl.QUERY_RESULT_AVAILABLE)) {
      const q = this.q.shift(), ns = gl.getQueryParameter(q, gl.QUERY_RESULT);
      if (!dis) this.ms = ns / 1e6;
      this.free.push(q);
    }
  }
}

export class Stage {
  constructor(canvas) {
    const params = new URLSearchParams(location.search);
    // tuning aid: ?cfg=sunIntensity:3.4,envIntensity:1.2 overrides numeric CFG keys (one level: grade.warm:0.5)
    for (const kv of (params.get('cfg') || '').split(',').filter(Boolean)) {
      const [k, v] = kv.split(':'), path = k.split('.');
      const o = path.length > 1 ? CFG[path[0]] : CFG;
      if (o && Number.isFinite(parseFloat(v))) o[path[path.length - 1]] = parseFloat(v);
    }
    // MSAA off: the composer renders to its own targets; FXAA/SMAA run as the last pass.
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
    // ?glsldebug=1: log the compile error lines of every failing program (console truncates the default message)
    if (params.has('glsldebug')) renderer.debug.onShaderError = (gl, prog, vs, fs) => {
      const lines = (gl.getProgramInfoLog(prog) || '').split('\n').slice(0, 6).join(' | ');
      const bad = (sh, n) => (gl.getShaderInfoLog(sh) || '').split('\n').slice(0, 4).join(' | ');
      console.error('GLSLDBG prog=' + lines + ' VS=' + bad(vs) + ' FS=' + bad(fs));
    };
    renderer.toneMapping = TONE[params.get('tm')] ?? CFG.toneMapping;
    renderer.toneMappingExposure = params.has('exp') ? parseFloat(params.get('exp')) : CFG.exposure;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFShadowMap; // PCFSoft was removed in r18x; PCF + shadow.radius is the soft one
    this.renderer = renderer;
    this.params = params;

    this.scene = new THREE.Scene();
    this.scene.fog = new THREE.FogExp2(CFG.fogColor, CFG.fogDensity);
    this.camera = new THREE.PerspectiveCamera(CFG.camFov, 1, CFG.camNear, CFG.camFar);
    this.sunDir = sunDirection();
    const edgeQ = params.has('edge') ? parseFloat(params.get('edge')) : 1;           // ?edge=0 = no region-edge fog / skirt (old look)
    this._edgeOn = edgeQ > 0;
    patchFog(this.sunDir, new THREE.Color(CFG.fogSunColor), CFG.fogSunPower, this._edgeOn ? { strength: CFG.regionEdge.strength * Math.min(edgeQ, 1), width: CFG.regionEdge.width } : null);
    this._shfix = params.get('shfix') !== '0';                                       // ?shfix=0 = shadow intensity 0.85, hemi 0.12 (before 2026-12-29)
    if (params.get('skyfix') !== '0') patchSky(CFG.skySaturation, CFG.skyTint, CFG.skySatFade, params.get('haze') === '0' ? null : params.get('skyhz') === '0' ? CFG.skyHazeOld : CFG.skyHaze, this.sunDir, params.get('knee') === '0' ? null : CFG.skyKnee,
      params.get('hz') === '0' ? null : { ...CFG.skyHorizon, fog: new THREE.Color(CFG.fogColor), warm: new THREE.Color(CFG.fogSunColor), power: CFG.fogSunPower }); // ?haze=0 = no haze; ?skyfix=0 = the sky before 2026-12-24 (A/B)
    else CFG.skyBackgroundIntensity = 2.6;
    this.look =params.get('look') !== '0'; // D31 look (exposure, grade, clouds, lake); ?look=0 = the look before 2026-12-23 for A/B
    CFG.lookOn = this.look;
    patchCloudShadows(this.sunDir);
    windU.uSunDirW.value.copy(this.sunDir);
    this.csmSun = new CascadedSun(this);

    // Procedural sky: the visible sky and light source until the HDRI arrives (and if it never does).
    const sky = new Sky();
    sky.scale.setScalar(450000);
    const u = sky.material.uniforms;
    u.turbidity.value = 7;
    u.rayleigh.value = 1.6;
    u.mieCoefficient.value = 0.006;
    u.mieDirectionalG.value = 0.82;
    u.sunPosition.value.copy(this.sunDir);
    this.scene.add(sky);
    this.sky = sky;

    const pmrem = new THREE.PMREMGenerator(renderer);
    this.pmrem = pmrem;
    const envScene = new THREE.Scene();
    envScene.add(sky.clone());
    const envRT = pmrem.fromScene(envScene);
    this.scene.environment = envRT.texture;
    this.scene.environmentIntensity = CFG.envIntensity;
    this.envTexture = envRT.texture;

    // Lights
    this.sun = new THREE.DirectionalLight(CFG.sunColor, CFG.sunIntensity);
    this.sun.castShadow = true;
    this.sun.shadow.bias = -0.0003;
    this.sun.shadow.normalBias = 0.035;
    this.sun.shadow.radius = 2.5;
    // 2026-12-28 review: shadows were ink black (no direct light at all, shade only had the HDRI). shadow.intensity < 1 leaves a share of the sun
    // in shadow = sky/bounce fill + softer canopy shadows. ?shi=1 / ?shr=2.5 = old.
    this.sun.shadow.intensity = params.has('shi') ? parseFloat(params.get('shi')) : (this._shfix ? (CFG.shadowIntensity ?? 1) : 0.85);
    if (params.has('shr')) this.sun.shadow.radius = parseFloat(params.get('shr')); else if (CFG.shadowRadius) this.sun.shadow.radius = CFG.shadowRadius;
    this.sun.shadow.camera.near = 1;
    this.sun.shadow.camera.far = 900;
    this.scene.add(this.sun, this.sun.target);
    // small sky/ground fill; the HDRI already supplies most of the ambient light
    this.hemi = new THREE.HemisphereLight(0xa8c4ee, 0x6d5d48, this._shfix ? CFG.hemiIntensity : 0.12);
    this.scene.add(this.hemi);

    this.quality = 'low';
    this.frameNo = 0; this._shEvery = 1; // 2026-12-30 perf cadences (water.js mirror: even frames, shadow map: odd frames)
    this._shfit = params.get('shfit') !== '0'; // ?shfit=0 = shadow box centred on the bird, fixed blur/bias (old)
    this._fwd = new THREE.Vector3(); this._fit = new THREE.Vector3();
    this.shadowExtent = 60;
    this._tmp = new THREE.Vector3();
    this._uv = new THREE.Vector2();
    this._up = new THREE.Vector3();
    this._pos = new THREE.Vector3();
    this.listeners = [];
    this._dprLevel = 0; this._dprAcc = 0; this._dprN = 0; this._dprLock = 0; this._dprDrops = 0; this._dprUp = 0;
    this.adaptiveDpr = params.get('adapt') !== '0' && !params.has('dpr');
    this._buildComposer(params);
    window.addEventListener('resize', () => this.resize());
    this.resize();
  }

  _buildComposer(params) {
    this.usePost = params.get('post') !== '0';
    if (!this.usePost) return;
    const r = this.renderer;
    // half-float scene target with a depth texture: GTAO reads it, so the scene is rendered once only
    const depth = new THREE.DepthTexture(1, 1);
    depth.format = THREE.DepthStencilFormat;
    depth.type = THREE.UnsignedInt248Type;
    const rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.HalfFloatType, depthTexture: depth });
    const composer = new EffectComposer(r, rt);
    this.composer = composer;
    composer.addPass(new RenderPass(this.scene, this.camera));

    this.gtao = new GTAOPass(this.scene, this.camera, 1, 1, { depthTexture: composer.renderTarget2.depthTexture });
    this.gtao.updateGtaoMaterial({ radius: CFG.ao.radius, distanceExponent: 1.5, thickness: 1.2, scale: 1.0, samples: 12, distanceFallOff: 1.0, screenSpaceRadius: false });
    this.gtao.updatePdMaterial({ lumaPhi: 10, depthPhi: 2, normalPhi: 3, radius: 5, rings: 2, samples: 12 });
    this.gtao.blendIntensity = CFG.ao.intensity;
    composer.addPass(this.gtao);
    // the AO normal pass draws the scene with MeshNormalMaterial, which cannot draw instanced grass: hide it there
    const ov = this.gtao._overrideVisibility.bind(this.gtao);
    this.gtao._overrideVisibility = () => {
      ov();
      const g = this.grassRoot;
      if (g && g.visible) { g.visible = false; this.gtao._visibilityCache.push(g); }
    };

    // D22 (max only; created disabled, switched on by setQuality)
    const mx = CFG.quality.max;
    this.godrays = new GodRaysPass(composer.renderTarget2.depthTexture, mx.godrays);
    this.godrays.enabled = false;
    composer.addPass(this.godrays);
    this.dof = new DofPass(composer.renderTarget2.depthTexture, this.camera, mx.dof);
    this.dof.enabled = false;
    composer.addPass(this.dof);

    this.bloom = new UnrealBloomPass(new THREE.Vector2(256, 256), CFG.bloom.strength, CFG.bloom.radius, CFG.bloom.threshold);
    composer.addPass(this.bloom);

    // D31 eye adaptation: measures the HDR frame right before tone mapping (enabled per quality in setQuality)
    this.exposure = new ExposurePass(r, { base: CFG.exposure, ...CFG.autoExposure });
    this.exposure.enabled = false;
    this.exposure.camera = this.camera; // horizon-aware metering (look.js _rowWeights)
    composer.addPass(this.exposure);

    this.output = new OutputPass();
    const m = this.output.material;
    m.fragmentShader = m.fragmentShader
      .replace('uniform sampler2D tDiffuse;', 'uniform sampler2D tDiffuse;\n' + GRADE_UNIFORMS)
      .replace(/\}\s*$/, GRADE_BODY + '}');
    Object.assign(this.output.uniforms, {
      uVignette: { value: CFG.grade.vignette }, uWarm: { value: CFG.grade.warm },
      uSat: { value: CFG.grade.saturation }, uAspect: { value: 1.6 }, uGrain: { value: 0.012 }, uTime: { value: 0 },
      uLift: { value: 0 }, uContrast: { value: 0 }, uWB: { value: new THREE.Vector3(1, 1, 1) }, uGreen: { value: 0 },
    });
    composer.addPass(this.output);

    this.fxaa = new FXAAPass();
    this.smaa = new SMAAPass();
    composer.addPass(this.fxaa);
    composer.addPass(this.smaa);
    installNearFx(this); // contact shadows + TAA at Cao/Tối đa (nearfx.js; ?cs=0 ?taa=0)
  }

  // Loads the HDRI (EXR, equirect): background, image-based light, and a sun-clipped copy for the light probe.
  // The sun disc stays in the background (bloom) but is clipped in the probe so it does not double the real sun.
  async loadEnvironment(url, hi = wantedQuality() === 'max' && !!CFG.quality.max.hires) {
    const { EXRLoader } = await import('three/addons/loaders/EXRLoader.js');
    const loader = new EXRLoader().setDataType(THREE.HalfFloatType);
    this._envUrl = url; this._envWant = hi;
    let tex = null;
    if (hi) tex = await loader.loadAsync(url.replace('_2K.', '_4K.')).catch(() => null); // D22: 4K sky for max; missing file -> 2K
    if (!tex) tex = await loader.loadAsync(url);
    const old = this.hdri, oldRT = this._envRT;
    tex.mapping = THREE.EquirectangularReflectionMapping;
    tex.minFilter = tex.magFilter = THREE.LinearFilter;
    tex.generateMipmaps = false;
    const src = tex.image.data;
    const clipped = new Uint16Array(src); // half-float bits: for positive values the bit pattern orders like the value
    const MAXH = 0x4900; // 10.0
    for (let i = 0; i < clipped.length; i++) if ((clipped[i] & 0x7fff) > MAXH) clipped[i] = (clipped[i] & 0x8000) | MAXH;
    // Sky picture itself: the sun disc is thousands of times brighter than the sky and bloom / light shafts smear that energy over half the frame.
    // Cap the sky texels (CFG.skySunClip, linear before skyBackgroundIntensity): the disc stays the brightest thing on screen but its halo is soft.
    const MAXB = Math.max(MAXH, THREE.DataUtils.toHalfFloat(CFG.skySunClip));
    for (let i = 0; i < src.length; i++) if ((src[i] & 0x7fff) > MAXB) src[i] = (src[i] & 0x8000) | MAXB;
    const probe = tex.clone();
    probe.image = { data: clipped, width: tex.image.width, height: tex.image.height };
    probe.needsUpdate = true;
    const rt = this.pmrem.fromEquirectangular(probe);
    probe.dispose();
    this.envTexture = rt.texture; this._envRT = rt;
    this.scene.environment = rt.texture;
    this.scene.background = tex;
    if (old) old.dispose();
    if (oldRT) oldRT.dispose();
    this.scene.backgroundIntensity = CFG.skyBackgroundIntensity;
    // HDRI sun sits at +X (u = 0.5); turn it to the game's sun azimuth
    const yaw = Math.atan2(this.sunDir.z, this.sunDir.x); // rotation maps world -> texture, so this puts +X onto the sun
    this.scene.environmentRotation.y = this.scene.backgroundRotation.y = yaw + CFG.hdriYawOffset;
    this.sky.visible = false;
    this.hdri = tex;
    for (const fn of this.envListeners || []) fn(rt.texture);
  }

  // 2026-12-29: the data rectangle { x0, x1, z0, z1 } (m, world): fog toward its rim (edgeU, read by the fog chunk) + a ground skirt: a ring of fog colour
  // just under the ground, from the rim outwards (CFG.regionEdge.skirt m), so the straight cut of the ground and the void beyond it are not seen.
  // Two draws' worth of cost (8 triangles, basic material); no-op with ?edge=0.
  setRegionEdge(r) {
    if (!this._edgeOn || !r || !(r.x1 > r.x0) || !(r.z1 > r.z0)) return;
    edgeU.x = (r.x0 + r.x1) / 2; edgeU.y = (r.z0 + r.z1) / 2; edgeU.z = (r.x1 - r.x0) / 2; edgeU.w = (r.z1 - r.z0) / 2;
    if (this.edgeSkirt) { this.scene.remove(this.edgeSkirt); this.edgeSkirt.geometry.dispose(); }
    // three concentric rectangles: 3 m under the rim, rim + solid m (opaque), rim + skirt m (transparent): the sky haze shows through toward the
    // horizon, so there is no hard line between the flat fog colour and the (brighter) sky.
    const y = -0.06, rings = [[-3, 1], [CFG.regionEdge.solid, 1], [CFG.regionEdge.skirt, 0]], pos = [], col = [], idx = [];
    for (const [o, a] of rings) {
      for (const [x, z] of [[r.x0 - o, r.z0 - o], [r.x1 + o, r.z0 - o], [r.x1 + o, r.z1 + o], [r.x0 - o, r.z1 + o]]) { pos.push(x, y, z); col.push(1, 1, 1, a); }
    }
    for (let k = 0; k < rings.length - 1; k++) for (let c = 0; c < 4; c++) {
      const a = k * 4 + c, b = k * 4 + (c + 1) % 4;
      idx.push(a, b, b + 4, a, b + 4, a + 4);
    }
    const g = new THREE.BufferGeometry(); g.setIndex(idx);
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('color', new THREE.Float32BufferAttribute(col, 4));
    const m = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ color: CFG.fogColor, fog: true, side: THREE.DoubleSide, vertexColors: true, transparent: true, depthWrite: false }));
    m.name = 'EdgeSkirt'; m.frustumCulled = false; m.castShadow = false; m.receiveShadow = false;
    this.edgeSkirt = m; this.scene.add(m);
  }

  // D27: 0..1 = how close the camera is to the flight edge; thickens the fog (uniform only, no recompile)
  setEdgeFog(k) {
    if (Math.abs(k - (this._edgeFog || 0)) < 1e-3 || !this._fogBase) return;
    this._edgeFog = k;
    this.scene.fog.density = this._fogBase * (1 + k * CFG.bounds.fogBoost);
  }

  setQuality(q) {
    const cfg = CFG.quality[q] || CFG.quality.low;
    this.quality = CFG.quality[q] ? q : 'low';
    this.cfg = cfg;
    CFG.active = cfg; // trees.js / water.js read the per-quality knobs from here
    if (this.sunCastWanted === undefined) this.sunCastWanted = this.sun.castShadow;
    const P = this.params;
    this._dprLevels = [cfg.pixelRatio, 1, 0.85].filter((v, i) => i === 0 || v < cfg.pixelRatio);
    this._dprLevel = 0; this._dprAcc = 0; this._dprN = 0;
    this._dynReset();
    this._applyDpr();
    const dpr = this.renderer.getPixelRatio();
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    // sun shadows: cascades (max) or the single map that follows the bird
    const cs = cfg.csm;
    if (cs?.on && P.get('csm') !== '0') {
      this.sun.visible = false;
      this.csmSun.enable(cs, cfg.shadowSize);
    } else {
      if (this.csmSun.csm) { this.csmSun.disable(); this.sun.visible = true; }
      const sh = this.sun.shadow;
      if (sh.mapSize.x !== cfg.shadowSize) {
        sh.mapSize.set(cfg.shadowSize, cfg.shadowSize);
        if (sh.map) { sh.map.dispose(); sh.map = null; }
      }
    }
    // shadow map every n-th frame (cfg.shadowEvery): the old map keeps its own matrix, so only moving casters lag one frame. ?shcad=1 = every frame (old)
    this._shEvery = P.has('shcad') ? Math.max(1, parseInt(P.get('shcad'), 10) || 1) : (cfg.shadowEvery || 1);
    this.renderer.shadowMap.needsUpdate = true;
    // height fog is on while fogDensity < 0 (see patchFog)
    const hf = cfg.hfog && (this.look || this.quality === 'max') ? cfg.hfog : null; // D31: Cao gets the height fog too
    this._fogBase = hf?.on && P.get('hfog') !== '0' ? -CFG.fogDensity * hf.base : CFG.fogDensity;
    this.scene.fog.density = this._fogBase * (1 + (this._edgeFog || 0) * CFG.bounds.fogBoost);
    if (this.composer) {
      const aoOn = P.has('ao') ? P.get('ao') !== '0' : cfg.ao.on;
      this.gtao.enabled = aoOn;
      this.gtao.blendIntensity = cfg.ao.intensity ?? CFG.ao.intensity;
      this.output.uniforms.uGrain.value = cfg.grain ?? 0.012;
      this.bloom.enabled = cfg.bloom;
      this.bloom.strength = cfg.bloomStrength ?? CFG.bloom.strength;
      this.bloom.threshold = (this.look && cfg.bloomThreshold) || CFG.bloom.threshold;
      // D31 grade (all levels, costs nothing) + exposure: base per look, eye adaptation where the level asks for it
      const g = this.look ? { ...CFG.grade, ...CFG.look.grade, ...(cfg.grade || {}) } : { ...CFG.grade, lift: 0, contrast: 0, wb: [1, 1, 1], green: 0 };
      const u = this.output.uniforms;
      u.uVignette.value = g.vignette; u.uWarm.value = g.warm; u.uSat.value = g.saturation;
      u.uLift.value = g.lift; u.uContrast.value = g.contrast; u.uWB.value.fromArray(g.wb); u.uGreen.value = g.green;
      const base = P.has('exp') ? parseFloat(P.get('exp')) : this.look ? CFG.look.exposure : CFG.exposure;
      const ae = this.look && !!cfg.autoExposure && !P.has('exp') && P.get('ae') !== '0';
      Object.assign(this.exposure.opts, CFG.autoExposure, cfg.autoExposure === true ? {} : cfg.autoExposure || {});
      if (ae !== this.exposure.enabled || this.exposure.opts.base !== base) this.exposure.reset(base);
      this.exposure.enabled = ae;
      this.renderer.toneMappingExposure = base;
      this.fxaa.enabled = cfg.aa === 'fxaa';
      this.smaa.enabled = cfg.aa === 'smaa';
      this.godrays.enabled = !!cfg.godrays?.on && P.get('godrays') !== '0';
      this.dof.enabled = P.has('dof') ? P.get('dof') === '1' : !!cfg.dof?.on;
      this._aoScale = cfg.ao.scale;
      // fewer taps + reduced size: GTAO at full size and 12+12 samples cost ~20 ms on the iGPU
      const sm = cfg.ao.samples || 12;
      this.gtao.updateGtaoMaterial({ samples: sm, radius: cfg.ao.radius ?? CFG.ao.radius });
      this.gtao.updatePdMaterial({ samples: sm, rings: cfg.ao.pdRings ?? 2 });
    }
    if (cfg.anisotropy || this._anisoOn) { setAnisotropy(this.scene, cfg.anisotropy ?? null); this._anisoOn = !!cfg.anisotropy; }
    this.resize();
    for (const fn of this.listeners) fn(this.quality, cfg);
    if (this.csmSun.csm) this.csmSun.setupMaterials(); // after the listeners: they may have created the lake mesh
    this._syncHires(!!cfg.hires);
  }

  // D22: 4K sky and 2K ground set follow the level (loaded at start when q=max; here when the player switches in the menu).
  _syncHires(want) {
    if (this._envUrl && this._envWant !== want) this.loadEnvironment(this._envUrl, want).catch((e) => console.warn('hdri switch:', e?.message || e));
    if (GROUND.tex && GROUND.wantHi !== want) loadGroundTextures(new URL('../assets/', import.meta.url).href, want);
  }

  // 2026-12-31 maxperf: pixel ratio = min(DPR, level) x pixel cap (cfg.maxPixels: a 4K / 150 % screen at max is 2-4x the pixels of 1440p) x dynamic scale
  _wantPr() {
    let pr = Math.min(window.devicePixelRatio || 1, this._dprLevels?.[this._dprLevel] ?? 1);
    const mp = this.cfg?.maxPixels, a = Math.max(1, window.innerWidth * window.innerHeight);
    if (mp) pr = Math.min(pr, Math.sqrt(mp / a));
    return Math.max(0.25, pr * (this._dyn ? this._dynS : 1));
  }

  _applyDpr() {
    const dpr = this._wantPr();
    if (this.renderer.getPixelRatio() === dpr && this._dprApplied) return;
    this._dprApplied = true;
    this.renderer.setPixelRatio(dpr);
    this.renderer.setSize(window.innerWidth, window.innerHeight, false);
    if (this.composer) this.resize();
  }

  // Adaptive resolution (call once per frame while playing, ms = frame interval): one step down when the average is
  // above ~33 ms for 2 s, one step up when it stays under ~22 ms for 5 s (and not shortly after a drop). Only levels <= quality DPR.
  adaptDpr(ms, now) {
    if (this._dyn) { this._dynStep(ms, now); return; }
    if (!this.adaptiveDpr || this._dprLevels.length < 2) return;
    this._dprAcc += Math.min(ms, 100); this._dprN++;
    if (!this._dprT0) this._dprT0 = now;
    const span = now - this._dprT0;
    if (span < 2000) return;
    const avg = this._dprAcc / this._dprN;
    if (avg > 33 && this._dprLevel < this._dprLevels.length - 1) {
      this._dprLevel++; this._dprDrops++; this._dprLock = now + 15000 * this._dprDrops; this._dprUp = 0; this._applyDpr();
    } else if (avg < 22 && this._dprLevel > 0 && now > this._dprLock) {
      if (++this._dprUp >= 3) { this._dprLevel--; this._dprUp = 0; this._applyDpr(); }
    } else this._dprUp = 0;
    this._dprAcc = 0; this._dprN = 0; this._dprT0 = now;
  }

  // 2026-12-31 maxperf dynamic resolution (cfg.dynres, max only; ?dynres=0 off): every ~1 s the average frame cost L (GPU ms from a timer
  // query when the browser has one, else the frame interval) moves the scale one step: down when L > down (2 steps when far over; not when
  // the GPU is idle = CPU-bound), up after 2 (GPU) / 4 (interval) calm windows under `up`. Without a GPU timer a 60 Hz vsync hides the
  // headroom, so going up is a probe: a probe that drops straight back locks going up for 8 s, doubling to 60 s. TAA keeps its history.
  _dynStep(ms, now) {
    const D = this.cfg.dynres;
    if (now < this._dynT0) return;
    this._dynAcc += Math.min(ms, 100); this._dynN++;
    const t = this._gpuT;
    if (t?.ms != null) { this._dynG += t.ms; this._dynGN++; t.ms = null; }
    if (!this._dynW0) this._dynW0 = now;
    if (now - this._dynW0 < 1000 || this._dynN < 10) return;
    const fi = this._dynAcc / this._dynN, g = this._dynGN >= this._dynN / 2 ? this._dynG / this._dynGN : null;
    this._dynAcc = 0; this._dynN = 0; this._dynG = 0; this._dynGN = 0; this._dynW0 = now;
    const L = g ?? fi, s0 = this._dynS, cpuBound = g != null && g < fi * 0.7;
    this.dynInfo = { fi: +fi.toFixed(1), gpu: g == null ? null : +g.toFixed(1), s: s0 };
    let s = s0;
    if (L > D.down && !cpuBound && s0 > D.min) {
      s = s0 - D.step * (L > D.target * 1.35 ? 2 : 1); this._dynGood = 0;
      if (g == null && now - this._dynProbe < 3500) { this._dynLock = now + this._dynBack; this._dynBack = Math.min(60000, this._dynBack * 2); }
    } else if ((g != null ? g < D.up : fi < D.target + 0.9) && s0 < 1) {
      if (++this._dynGood >= (g != null ? 2 : 4) && now > this._dynLock) { s = s0 + D.step; this._dynGood = 0; this._dynProbe = now; }
    } else this._dynGood = 0;
    s = Math.min(1, Math.max(D.min, Math.round(s / D.step) * D.step));
    if (s !== s0) { this._dynS = s; this._applyDpr(); this._dynT0 = now + 400; this._dynW0 = 0; } // skip the realloc hitch
  }

  _dynReset() {
    this._dyn = !!this.cfg?.dynres && this.adaptiveDpr && !!this.composer;
    this._dynS = 1; this._dynAcc = 0; this._dynN = 0; this._dynG = 0; this._dynGN = 0; this._dynW0 = 0; this._dynT0 = 0;
    this._dynGood = 0; this._dynLock = 0; this._dynBack = 8000; this._dynProbe = -1e9; this.dynInfo = null;
    if (this._dyn && !this._gpuT) this._gpuT = new GpuFrameTimer(this.renderer);
  }

  onQuality(fn) { this.listeners.push(fn); fn(this.quality, this.cfg || CFG.quality.low); }
  onEnvironment(fn) { (this.envListeners ||= []).push(fn); }

  resize() {
    const w = window.innerWidth, h = window.innerHeight;
    if (this._dprApplied) { const pr = this._wantPr(); if (this.renderer.getPixelRatio() !== pr) this.renderer.setPixelRatio(pr); } // pixel cap follows the window size
    this.renderer.setSize(w, h, false);
    this.camera.aspect = w / h;
    this.camera.updateProjectionMatrix();
    this.csmSun.frustums();
    if (this.composer) {
      // whole-pixel targets: a fractional size (e.g. 1366 x 0.7) makes color/depth attachments round differently -> incomplete framebuffer
      const pr = this.renderer.getPixelRatio();
      const bw = Math.max(1, Math.floor(w * pr)), bh = Math.max(1, Math.floor(h * pr));
      this.composer.setPixelRatio(1);
      this.composer.setSize(bw, bh);
      // keep the shared depth textures at the new size now: GTAO/godrays/DOF may sample them before three re-sizes them on the next attach
      for (const t of [this.composer.renderTarget1, this.composer.renderTarget2]) {
        const d = t.depthTexture;
        if (d && (d.image.width !== bw || d.image.height !== bh)) { d.image.width = bw; d.image.height = bh; d.dispose(); }
      }
      // AO at reduced resolution (low quality): the pass reads the full-size depth, it only writes smaller
      const s = this._aoScale || 1;
      if (s !== 1) this.gtao.setSize(Math.floor(bw * s), Math.floor(bh * s));
      this.output.uniforms.uAspect.value = w / h;
    }
  }

  // Keep the single shadow map fitted around the player; snap to texels to avoid shimmer.
  updateShadow(center, altitude) {
    if (this.csmSun.csm) return; // cascades follow the camera on their own (CascadedSun.update in render)
    let ext = THREE.MathUtils.clamp(CFG.shadowNear + Math.max(0, altitude) * 0.9, CFG.shadowNear, 150);
    const sh = this.sun.shadow, cam = sh.camera;
    if (this._shfit) { // 2026-12-30: high up, the box follows what the camera sees (pushed forward along the view), is larger (in steps, less shimmer),
      const A = CFG.shadowFit, a = Math.max(0, altitude); // and its blur / normal bias stay about constant in metres instead of in texels
      ext = Math.min(A.maxExt, CFG.shadowNear + Math.ceil(a * A.grow / A.step) * A.step);
      this.camera.getWorldDirection(this._fwd).setY(0);
      if (this._fwd.lengthSq() > 1e-4) center = this._fit.copy(center).addScaledVector(this._fwd.normalize(), ext * A.shift * THREE.MathUtils.smoothstep(a, A.from, A.full));
      this._shR0 ??= sh.radius; this._shN0 ??= sh.normalBias;
      sh.radius = Math.max(Math.min(A.minRadius, this._shR0), this._shR0 * CFG.shadowNear / ext);
      sh.normalBias = this._shN0 * Math.max(1, ext / 60);
    }
    if (Math.abs(cam.right - ext) > 0.5) {
      cam.left = -ext; cam.right = ext; cam.top = ext; cam.bottom = -ext;
      cam.updateProjectionMatrix();
    }
    const texel = (ext * 2) / this.sun.shadow.mapSize.x;
    // snap in light space
    const d = this.sunDir;
    const right = this._tmp.set(0, 1, 0).cross(d).normalize();
    const up = this._up.copy(d).cross(right).normalize();
    const px = Math.round(center.dot(right) / texel) * texel;
    const py = Math.round(center.dot(up) / texel) * texel;
    const pz = center.dot(d);
    const pos = this._pos.copy(right).multiplyScalar(px).addScaledVector(up, py).addScaledVector(d, pz);
    this.sun.target.position.copy(pos);
    this.sun.position.copy(pos).addScaledVector(d, 420);
    this.sun.target.updateMatrixWorld();
  }

  // Sun position on screen for the light-shaft pass; k fades the effect out as the camera turns away from the sun.
  _aimGodRays() {
    const cam = this.camera, d = this._tmp;
    cam.updateMatrixWorld();
    cam.getWorldDirection(d);
    const f = d.dot(this.sunDir), k = THREE.MathUtils.smoothstep(f, 0.0, 0.6);
    const p = this._pos.copy(cam.position).addScaledVector(this.sunDir, 1000).project(cam);
    this.godrays.setSun(this._uv.set(p.x * 0.5 + 0.5, p.y * 0.5 + 0.5), k);
  }

  // Near plane grows with camera height (depth precision for far roads/grass), but stays under the arm length.
  adaptNear(camY, arm = Infinity) {
    const want = Math.min(CFG.camNear + 0.012 * Math.max(0, camY - 3), CFG.camNearMax, Math.max(0.03, arm * 0.25));
    const cam = this.camera;
    if (Math.abs(cam.near - want) > cam.near * 0.08) { cam.near = want; cam.updateProjectionMatrix(); this.csmSun.frustums(); }
  }

  render() {
    const now = performance.now(), dt = Math.min(0.1, (now - (this._tPrev || now)) / 1000);
    this._tPrev = now;
    updateClouds(dt, this.look && this.cfg?.clouds && this.params.get('clouds') !== '0' ? this.cfg.clouds : null);
    this.csmSun.update();
    if (this.godrays?.enabled) this._aimGodRays();
    const sm = this.renderer.shadowMap, cad = this._shEvery > 1 && !this.csmSun.csm;
    this.frameNo++;
    if (cad) { sm.autoUpdate = false; if (this.frameNo % this._shEvery === 1 || !this.sun.shadow.map) sm.needsUpdate = true; }
    if (this.composer) {
      const gt = this._dyn ? this._gpuT : null; // dynres: GPU time of the frame (?dynres=0 / other levels: no query)
      this.output.uniforms.uTime.value = performance.now() * 0.001; gt?.begin(); this.composer.render(); gt?.end();
      // GTAO / god rays / DOF read the depth texture of renderTarget2 only; the scene must land in renderTarget2 EVERY frame. An odd number of
      // swapping passes (AO + output + AA = 3) otherwise sends it to renderTarget1 on every other frame and the AO flips each frame (whole-screen flicker).
      if (this.composer.readBuffer !== this.composer.renderTarget2 && this.params.get('parity') !== '0') this.composer.swapBuffers(); // ?parity=0: old behaviour (A/B)
    }
    else this.renderer.render(this.scene, this.camera);
    if (cad) sm.autoUpdate = true; // renders outside this loop (warm-up, impostor bake) keep their own rule
  }
}
