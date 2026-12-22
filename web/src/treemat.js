// Materials for the tree library: MeshStandardMaterial patched with per-instance transform (position/scale/yaw/fade/tint attributes),
// wind in the vertex shader (attribute _wind = sway, flutter, phase, hang) and dithered LOD cross-fade. Keeps three's lights, shadows, fog, AO.
import * as THREE from 'three';

export const windU = {
  uTime: { value: 0 },
  uWindDir: { value: new THREE.Vector3(0.94, 0.34, 1.0) }, // xz direction, strength
  uTrans: { value: 0 }, // D22: leaf back-light strength (0 = off: low/high are unchanged)
  uSunDirW: { value: new THREE.Vector3(0.3, 0.3, -0.9) }, // world direction toward the sun (set by stage.js)
};

const HEAD = `
attribute vec4 iA; attribute vec4 iB; attribute vec4 _wind;
uniform float uTime; uniform vec3 uWindDir;
varying float vFade; varying float vTint;
`;
const FHEAD = `
varying float vFade; varying float vTint;
uniform float uTrans; uniform vec3 uSunDirW;
float treeNoise() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }
`;

const BEGIN_VERTEX = `
vec3 transformed = vec3( position );
{
  float sw = _wind.x, fl = _wind.y, ph = _wind.z * 6.2831853, hg = _wind.w;
  float t = uTime, K = uWindDir.z;
  float gust = 0.55 + 0.45 * sin( t * 0.37 + iA.x * 0.021 + iA.z * 0.017 );
  float s = sin( t * 1.25 + iB.w * 6.2831853 + iA.x * 0.07 );
  float amp = sw * ( 0.14 + 0.34 * gust ) * K;
  transformed.xz += uWindDir.xy * ( s * amp + amp * 0.6 + sin( t * 2.3 + ph ) * sw * 0.07 * gust * K );
  transformed += vec3( sin( t * 7.0 + ph ), sin( t * 6.1 + ph * 1.7 ) * 0.5, cos( t * 6.6 + ph * 1.3 ) ) * fl * 0.04 * ( 0.4 + gust ) * K;
  transformed.xz += uWindDir.xy * hg * sin( t * 1.6 + ph ) * ( 0.12 + 0.22 * gust ) * K;
}
{
  float yc = cos( iB.x ), ys = sin( iB.x );
  transformed = vec3( yc * transformed.x + ys * transformed.z, transformed.y, -ys * transformed.x + yc * transformed.z ) * iA.w + iA.xyz;
}
vFade = iB.y; vTint = iB.z;
`;
const BEGIN_NORMAL = `
float ycn = cos( iB.x ), ysn = sin( iB.x );
vec3 objectNormal = vec3( ycn * normal.x + ysn * normal.z, normal.y, -ysn * normal.x + ycn * normal.z );
`;

// leaf: card normals are smoothed radial, so both faces use the same normal (no flip) + a little back-light
const NORMAL_NOFLIP = THREE.ShaderChunk.normal_fragment_begin.replace('gl_FrontFacing ? 1.0 : - 1.0', '1.0');

// Dither rule of the middle LOD: vFade = t in 0..2. t<1 fades in from LOD0 (keeps the pixels LOD0 drops), t>1 fades out to the impostor.
const MID_DISCARD = 'if ( vFade < 1.0 ? treeNoise() <= 1.0 - vFade : treeNoise() > 2.0 - vFade ) discard;';

// Leaf translucency (max): sunlight through the leaf when the sun is behind it as seen from the eye; warm green-yellow, no shadow term.
const TRANS = `
  if ( uTrans > 0.0 ) {
    vec3 sv = normalize( ( viewMatrix * vec4( uSunDirW, 0.0 ) ).xyz );
    float back = pow( max( dot( normalize( -vViewPosition ), sv ), 0.0 ), 3.0 );
    float wrap = 0.5 + 0.5 * abs( dot( normal, sv ) );
    totalEmissiveRadiance += diffuseColor.rgb * vec3( 1.0, 0.95, 0.45 ) * ( uTrans * 2.2 * back * wrap );
  }`;

function patch(mat, { leaf, depth = false, key, mid = false }) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = windU.uTime; sh.uniforms.uWindDir = windU.uWindDir; sh.uniforms.uTrans = windU.uTrans; sh.uniforms.uSunDirW = windU.uSunDirW;
    sh.vertexShader = HEAD + sh.vertexShader
      .replace('#include <beginnormal_vertex>', BEGIN_NORMAL)
      .replace('#include <begin_vertex>', BEGIN_VERTEX);
    // LOD cross-fade dither only in the colour pass: the shadow pass draws both LODs whole (a dithered shadow map = speckled shadows on buildings).
    // Leaf alpha is sharpened with its screen-space slope (the mipmapped atlas otherwise blurs the card edge and the canopy turns into a sieve
    // at distance); the cut then sits at 0.5 of the sharpened value = 0.4 of the texture.
    const fade = depth ? '' : mid ? '\n  ' + MID_DISCARD : '\n  if ( treeNoise() > vFade ) discard;'; // mid LOD: vFade is t in 0..2 (MID_DISCARD)
    const sharp = leaf ? '\n  diffuseColor.a = clamp( ( diffuseColor.a - 0.4 ) / max( fwidth( diffuseColor.a ), 0.0001 ) * 0.6 + 0.5, 0.0, 1.0 );' : '';
    let f = sh.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>' + sharp + fade);
    if (!depth) {
      f = f.replace('#include <color_fragment>', '#include <color_fragment>\n  diffuseColor.rgb *= ' + (leaf ? '1.275 * vTint' : '1.275') + ';');
      if (leaf) {
        f = f.replace('#include <normal_fragment_begin>', NORMAL_NOFLIP)
          .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * 0.07;' + TRANS);
      }
    }
    sh.fragmentShader = FHEAD + f;
  };
  mat.customProgramCacheKey = () => key;
  return mat;
}

export function leafMaterial(atlas, mid = false) {
  const sfx = mid ? 'Mid' : '';
  const m = new THREE.MeshStandardMaterial({ map: atlas, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.82, metalness: 0, vertexColors: true });
  m.envMapIntensity = 0.9;
  const d = patch(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: atlas, alphaTest: 0.5, side: THREE.DoubleSide }), { leaf: true, depth: true, mid, key: 'treeLeafDepth' + sfx });
  return { mat: patch(m, { leaf: true, mid, key: 'treeLeaf' + sfx }), depth: d };
}

export function barkMaterial(map, nmap, tint, mid = false) {
  const sfx = mid ? 'Mid' : '';
  const m = new THREE.MeshStandardMaterial({ map, normalMap: nmap, color: new THREE.Color(...tint), roughness: 0.93, metalness: 0, vertexColors: true });
  m.normalScale.set(1.3, 1.3);
  const d = patch(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking }), { leaf: false, depth: true, mid, key: 'treeBarkDepth' + sfx });
  return { mat: patch(m, { leaf: false, mid, key: 'treeBark' + sfx }), depth: d };
}

// Impostor (LOD1): camera-facing quad, 8 baked views (albedo + model-space normal), lit by the scene lights.
export function impostorMaterial(alb, nor, quad, nViews) {
  const m = new THREE.MeshStandardMaterial({ alphaTest: 0.5, roughness: 0.85, metalness: 0 });
  m.envMapIntensity = 0.9;
  m.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = windU.uTime; sh.uniforms.uWindDir = windU.uWindDir;
    sh.uniforms.tAlb = { value: alb }; sh.uniforms.tNor = { value: nor }; sh.uniforms.uQuad = { value: quad };
    sh.vertexShader = `
attribute vec4 iA; attribute vec4 iB;
uniform float uTime; uniform vec3 uWindDir; uniform vec3 uQuad;
varying float vFade; varying float vTint; varying vec2 vQ; varying float vF0; varying float vT; varying float vYaw;
` + sh.vertexShader.replace('#include <begin_vertex>', `
vec3 centre = iA.xyz + vec3( 0.0, uQuad.z * iA.w, 0.0 );
vec3 toCam = cameraPosition - centre;
vec2 h = normalize( toCam.xz + vec2( 1e-5 ) );
vec3 rightV = vec3( h.y, 0.0, -h.x );
vec3 transformed = centre + rightV * position.x * uQuad.x * iA.w + vec3( 0.0, 1.0, 0.0 ) * position.y * uQuad.y * iA.w;
float sw = clamp( position.y + 0.5, 0.0, 1.0 );
transformed.xz += uWindDir.xy * sw * sw * ( 0.18 + 0.3 * sin( uTime * 1.25 + iB.w * 6.2831853 ) ) * uWindDir.z * iA.w * 0.5;
float fr = mod( ( atan( h.x, h.y ) - iB.x ) / 6.2831853 * ${nViews}.0, ${nViews}.0 );
vF0 = floor( fr ); vT = fract( fr ); vQ = position.xy + 0.5; vYaw = iB.x; vFade = iB.y; vTint = iB.z;
`);
    sh.fragmentShader = `
uniform sampler2D tAlb; uniform sampler2D tNor;
varying float vFade; varying float vTint; varying vec2 vQ; varying float vF0; varying float vT; varying float vYaw;
float treeNoise() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }
` + sh.fragmentShader
      .replace('#include <map_fragment>', `
  if ( treeNoise() <= vFade ) discard;
  vec2 q = vec2( clamp( vQ.x, 0.012, 0.988 ), vQ.y );
  vec2 uA = vec2( ( vF0 + q.x ) / ${nViews}.0, q.y );
  vec2 uB = vec2( ( mod( vF0 + 1.0, ${nViews}.0 ) + q.x ) / ${nViews}.0, q.y );
  vec4 alb = mix( texture2D( tAlb, uA ), texture2D( tAlb, uB ), vT );
  diffuseColor.rgb *= alb.rgb * vTint; diffuseColor.a *= alb.a;
`)
      .replace('#include <normal_fragment_begin>', `
  vec3 nB = mix( texture2D( tNor, uA ).xyz, texture2D( tNor, uB ).xyz, vT ) * 2.0 - 1.0;
  float yc = cos( vYaw ), ys = sin( vYaw );
  vec3 nW = vec3( yc * nB.x + ys * nB.z, nB.y, -ys * nB.x + yc * nB.z );
  vec3 normal = normalize( ( viewMatrix * vec4( nW, 0.0 ) ).xyz );
  vec3 nonPerturbedNormal = normal;
`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * 0.07;');
  };
  m.customProgramCacheKey = () => 'treeImp' + nViews;
  return m;
}

// Shadow of an impostor (max): same camera-facing card and baked silhouette as impostorMaterial, drawn from the light's point of view.
export function impostorDepthMaterial(alb, quad, nViews) {
  const m = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
  m.onBeforeCompile = (sh) => {
    sh.uniforms.tAlb = { value: alb }; sh.uniforms.uQuad = { value: quad };
    sh.vertexShader = `
attribute vec4 iA; attribute vec4 iB; uniform vec3 uQuad;
varying float vFade; varying vec2 vQ; varying float vF0; varying float vT;
` + sh.vertexShader.replace('#include <begin_vertex>', `
vec3 centre = iA.xyz + vec3( 0.0, uQuad.z * iA.w, 0.0 );
vec3 toCam = cameraPosition - centre;
vec2 h = normalize( toCam.xz + vec2( 1e-5 ) );
vec3 rightV = vec3( h.y, 0.0, -h.x );
vec3 transformed = centre + rightV * position.x * uQuad.x * iA.w + vec3( 0.0, 1.0, 0.0 ) * position.y * uQuad.y * iA.w;
float fr = mod( ( atan( h.x, h.y ) - iB.x ) / 6.2831853 * ${nViews}.0, ${nViews}.0 );
vF0 = floor( fr ); vT = fract( fr ); vQ = position.xy + 0.5; vFade = iB.y;
`);
    sh.fragmentShader = `
uniform sampler2D tAlb; varying float vFade; varying vec2 vQ; varying float vF0; varying float vT;
float treeNoise() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }
` + sh.fragmentShader.replace('void main() {', `void main() {
  vec2 q = vec2( clamp( vQ.x, 0.012, 0.988 ), vQ.y );
  float a0 = texture2D( tAlb, vec2( ( vF0 + q.x ) / ${nViews}.0, q.y ) ).a;
  float a1 = texture2D( tAlb, vec2( ( mod( vF0 + 1.0, ${nViews}.0 ) + q.x ) / ${nViews}.0, q.y ) ).a;
  if ( mix( a0, a1, vT ) < 0.5 ) discard;
`);
  };
  m.customProgramCacheKey = () => 'treeImpDepth' + nViews;
  return m;
}
