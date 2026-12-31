// Materials for the tree library: MeshStandardMaterial patched with per-instance transform (position/scale/yaw/fade/tint attributes),
// wind in the vertex shader (attribute _wind = sway, flutter, phase, hang) and dithered LOD cross-fade. Keeps three's lights, shadows, fog, AO.
import * as THREE from 'three';
import { MIP } from './treeimp.js';

export const windU = {
  uTime: { value: 0 },
  uWindDir: { value: new THREE.Vector3(0.94, 0.34, 1.0) }, // xz direction, strength
  uTrans: { value: 0 }, // D22: leaf back-light strength (0 = off: low/high are unchanged)
  uSunDirW: { value: new THREE.Vector3(0.3, 0.3, -0.9) }, // world direction toward the sun (set by stage.js)
  // 2026-12-25 near-leaf look (all levels, ALU only): per-cluster colour, thin-leaf sun transmission, backlit leaf rims. ?tleaf=0 = old look.
  uLeafFx: { value: (() => { try { const v = new URLSearchParams(location.search).get('tleaf'); return v === null ? 1 : Number(v); } catch (e) { return 1; } })() },
  // 2026-12-25 b2: leaf colour a bit more saturated and warmer (b1 read pale/cyan next to the photos). ?tcol=0 = b1 colour values.
  uLeafCol: { value: (() => { try { const v = new URLSearchParams(location.search).get('tcol'); return v === null ? 1 : Number(v); } catch (e) { return 1; } })() },
};

const HEAD = `
attribute vec4 iA; attribute vec4 iB; attribute vec4 _wind;
uniform float uTime; uniform vec3 uWindDir; uniform float uLeafFx;
varying float vFade; varying float vTint; varying float vLeafR;
`;
// 2026-12-25: a leaf card is 4 consecutive vertices (treegen card(), treemid keeps the order); corners 1 and 3 are pushed along the crown
// normal (+-0.16..0.28 m) so the quad folds along its 0-2 diagonal: two leaf planes per cluster, no new vertices. Shadow pass folds too.
const LEAF_FOLD = `
{
  int cv = gl_VertexID % 4;
  float lr0 = fract( _wind.z * 7.13 );
  float fs = ( cv == 1 || cv == 3 ) ? ( lr0 < 0.5 ? -1.0 : 1.0 ) * ( 0.16 + 0.12 * fract( lr0 * 5.3 ) ) : 0.0;
  transformed += normal * fs * uLeafFx;
}
`;
const FHEAD = `
varying float vFade; varying float vTint; varying float vLeafR;
uniform float uTrans; uniform vec3 uSunDirW; uniform float uLeafFx; uniform float uLeafCol;
float treeNoise() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }
`;

// 2026-12-25: cards were one flat collage each (every leaf of a cluster in one plane, same green, lit by the smooth crown normal only),
// so up close they read as cut paper. vLeafR = the card's random wind phase -> colour/brightness/roughness per cluster.
const LEAF_COLOR = `
  if ( uLeafFx > 0.0 ) {
    float lr = vLeafR, ll = dot( diffuseColor.rgb, vec3( 0.299, 0.587, 0.114 ) );
    vec3 lc = mix( vec3( ll ), diffuseColor.rgb, mix( 0.86, 0.92, uLeafCol ) );   // less candy green
    lc *= mix( mix( vec3( 1.10, 1.03, 0.76 ), vec3( 1.26, 1.04, 0.60 ), uLeafCol ), mix( vec3( 0.90, 1.0, 1.05 ), vec3( 1.12, 1.0, 0.72 ), uLeafCol ), lr ); // olive-yellow .. blue-green per cluster
    lc *= 0.84 + 0.3 * fract( lr * 13.7 );                                         // brightness per cluster
    diffuseColor.rgb = mix( diffuseColor.rgb, lc * ( 1.0 + 0.3 * leafRim ), uLeafFx ); // thin leaf margin a bit lighter
  }`;
// true card plane (derivatives), turned toward the eye; mixed into the smoothed crown normal so each cluster catches light on its own tilt
const LEAF_NORMAL = `
  vec3 leafFN = normalize( cross( dFdx( vViewPosition ), dFdy( vViewPosition ) ) );
  leafFN *= dot( leafFN, vViewPosition ) < 0.0 ? -1.0 : 1.0;
  if ( uLeafFx > 0.0 ) normal = normalize( mix( normal, leafFN, 0.3 * uLeafFx ) );`;
// thin-leaf transmission: sun on the far side of the card (true plane) -> the leaf glows yellow-green; uses the sun after its shadow
// (directLight = last directional light of three's loop = the sun), so leaves inside the crown shade stay dark.
const LEAF_TRANS = `
#if NUM_DIR_LIGHTS > 0
  if ( uLeafFx > 0.0 ) {
    float thr = max( - dot( leafFN, directLight.direction ), 0.0 );
    float fwd = pow( max( dot( - normalize( vViewPosition ), directLight.direction ), 0.0 ), 4.0 );
    vec3 tcol = diffuseColor.rgb * vec3( 1.0, 1.0, 0.5 ) * ( 1.0 + 2.0 * leafRim );
    reflectedLight.directDiffuse += directLight.color * tcol * ( 0.7 * thr + 0.6 * fwd * thr + 0.3 * fwd ) * RECIPROCAL_PI * uLeafFx;
  }
#endif`;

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
vFade = iB.y; vTint = iB.z; vLeafR = fract( _wind.z * 7.13 + iB.w * 3.7 );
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

// Mid-distance foliage (2026-12-30, default off; ?tfol=1 on, ?tfol=<0..1.5> = clump strength). Impostors only: ~0.6 m / 0.27 m leaf clumps in card
// metres (ragged silhouette + gaps, light/dark clumps, broken-up normals), faded out before a clump gets smaller than ~3 px so it cannot sparkle.
export const FOL = (() => { try { const q = new URLSearchParams(location.search).get('tfol'); if (q === null) return 0; const v = parseFloat(q); return v > 0 ? v : 0; } catch (e) { return 0; } })();

// ?treeshcut=0.12 (debug, 2026-12-24): leaf shadow pass cuts plainly at that atlas alpha instead of the colour-pass rule, to check whether
// gaps between leaflets thin the tree shadows. Measured on Đinh Tiên Hoàng: no change (the crown already covers the shadow map fully).
const SHADOW_CUT = (() => { try { const v = parseFloat(new URLSearchParams(location.search).get('treeshcut')); return v > 0 ? v : 0; } catch (e) { return 0; } })();

function patch(mat, { leaf, depth = false, key, mid = false, atlasPx = null, normalMapped = false }) {
  mat.onBeforeCompile = (sh) => {
    sh.uniforms.uTime = windU.uTime; sh.uniforms.uWindDir = windU.uWindDir; sh.uniforms.uTrans = windU.uTrans; sh.uniforms.uSunDirW = windU.uSunDirW; sh.uniforms.uLeafFx = windU.uLeafFx; sh.uniforms.uLeafCol = windU.uLeafCol;
    sh.vertexShader = HEAD + sh.vertexShader
      .replace('#include <beginnormal_vertex>', BEGIN_NORMAL)
      .replace('#include <begin_vertex>', leaf ? BEGIN_VERTEX.replace('vec3 transformed = vec3( position );', 'vec3 transformed = vec3( position );' + LEAF_FOLD) : BEGIN_VERTEX);
    // LOD cross-fade dither only in the colour pass: the shadow pass draws both LODs whole (a dithered shadow map = speckled shadows on buildings).
    // Leaf alpha is sharpened with its screen-space slope (the mipmapped atlas otherwise blurs the card edge and the canopy turns into a sieve
    // at distance); the cut then sits at 0.5 of the sharpened value = 0.4 of the texture.
    const fade = depth ? '' : mid ? '\n  ' + MID_DISCARD : '\n  if ( treeNoise() > vFade ) discard;'; // mid LOD: vFade is t in 0..2 (MID_DISCARD)
    // 2026-12-24: alpha boost by mip level first (like treeImp8m): the box-filtered mips lose coverage, so far crowns thinned out.
    const mipA = leaf && atlasPx ? `
  { vec2 tp = vMapUv * vec2( ${atlasPx[0].toFixed(1)}, ${atlasPx[1].toFixed(1)} );
    float mipL = max( 0.0, 0.5 * log2( max( dot( dFdx( tp ), dFdx( tp ) ), dot( dFdy( tp ), dFdy( tp ) ) ) ) );
    diffuseColor.a *= 1.0 + 0.3 * min( mipL, 4.0 ); }` : '';
    // leafRim (2026-12-25, colour pass): raw atlas alpha below ~0.95 = the leaf margin; only up close (small alpha slope on screen)
    const rim = leaf && !depth ? '\n  float leafRim = ( 1.0 - smoothstep( 0.45, 0.95, diffuseColor.a ) ) * ( 1.0 - smoothstep( 0.08, 0.4, fwidth( diffuseColor.a ) ) );' : '';
    const sharp = !leaf ? '' : depth && SHADOW_CUT ? mipA + `\n  diffuseColor.a = step( ${SHADOW_CUT.toFixed(3)}, diffuseColor.a );`
      : mipA + rim + '\n  diffuseColor.a = clamp( ( diffuseColor.a - 0.4 ) / max( fwidth( diffuseColor.a ), 0.0001 ) * 0.6 + 0.5, 0.0, 1.0 );';
    let f = sh.fragmentShader.replace('#include <map_fragment>', '#include <map_fragment>' + sharp + fade);
    if (!depth) {
      f = f.replace('#include <color_fragment>', '#include <color_fragment>\n  diffuseColor.rgb *= ' + (leaf ? '1.275 * vTint' : '1.275') + ';' + (leaf ? LEAF_COLOR : ''));
      if (leaf) {
        f = f.replace('#include <normal_fragment_begin>', NORMAL_NOFLIP + LEAF_NORMAL)
          .replace('#include <lights_fragment_begin>', '#include <lights_fragment_begin>' + LEAF_TRANS)
          .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * 0.07;\n  if ( uLeafFx <= 0.0 ) {' + TRANS + '\n  }');
        // waxy cuticle: some clusters glossier (only with the leaf normal map: smooth crown normals would give blob highlights)
        if (normalMapped) f = f.replace('#include <roughnessmap_fragment>', '#include <roughnessmap_fragment>\n  if ( uLeafFx > 0.0 ) roughnessFactor = mix( roughnessFactor, mix( 0.6, 0.85, fract( vLeafR * 7.3 ) ), uLeafFx );');
      }
    }
    sh.fragmentShader = FHEAD + f;
  };
  mat.customProgramCacheKey = () => key;
  return mat;
}

// atlasN (2026-12-24, Cao/Tối đa only: trees.js loads it there): tangent-space leaf normals (veins, leaf curl) on top of the smoothed crown normal.
export function leafMaterial(atlas, mid = false, atlasN = null) {
  const sfx = (mid ? 'Mid' : '') + (atlasN ? 'N' : '');
  const px = atlas.image?.width ? [atlas.image.width, atlas.image.height] : null;
  const m = new THREE.MeshStandardMaterial({ map: atlas, alphaTest: 0.5, side: THREE.DoubleSide, roughness: 0.82, metalness: 0, vertexColors: true });
  if (atlasN) { m.normalMap = atlasN; m.normalScale.set(0.7, 0.7); }
  m.envMapIntensity = 0.9;
  const d = patch(new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: atlas, alphaTest: 0.5, side: THREE.DoubleSide }), { leaf: true, depth: true, mid, key: 'treeLeafDepth2' + (mid ? 'Mid' : ''), atlasPx: px });
  return { mat: patch(m, { leaf: true, mid, key: 'treeLeaf2' + sfx, atlasPx: px, normalMapped: !!atlasN }), depth: d };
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
    sh.uniforms.tAlb = { value: alb }; sh.uniforms.tNor = { value: nor }; sh.uniforms.uQuad = { value: quad }; sh.uniforms.uLeafFx = windU.uLeafFx; sh.uniforms.uLeafCol = windU.uLeafCol;
    sh.vertexShader = `
attribute vec4 iA; attribute vec4 iB;
uniform float uTime; uniform vec3 uWindDir; uniform vec3 uQuad;
varying float vFade; varying float vTint; varying vec2 vQ; varying float vF0; varying float vT; varying float vYaw;${FOL ? '\nvarying vec2 vM;' : ''}
` + sh.vertexShader.replace('#include <begin_vertex>', `
vec3 centre = iA.xyz + vec3( 0.0, uQuad.z * iA.w, 0.0 );
vec3 toCam = cameraPosition - centre;
vec2 h = normalize( toCam.xz + vec2( 1e-5 ) );
vec3 rightV = vec3( h.y, 0.0, -h.x );
vec3 transformed = centre + rightV * position.x * uQuad.x * iA.w + vec3( 0.0, 1.0, 0.0 ) * position.y * uQuad.y * iA.w;
float sw = clamp( position.y + 0.5, 0.0, 1.0 );
transformed.xz += uWindDir.xy * sw * sw * ( 0.18 + 0.3 * sin( uTime * 1.25 + iB.w * 6.2831853 ) ) * uWindDir.z * iA.w * 0.5;
float fr = mod( ( atan( h.x, h.y ) - iB.x ) / 6.2831853 * ${nViews}.0, ${nViews}.0 );
vF0 = floor( fr ); vT = fract( fr ); vQ = position.xy + 0.5; vYaw = iB.x; vFade = iB.y; vTint = iB.z;${FOL ? '\nvM = position.xy * uQuad.xy * iA.w + iB.w * vec2( 37.0, 19.0 );   // metres on the card, offset per tree' : ''}
`);
    sh.fragmentShader = `
uniform sampler2D tAlb; uniform sampler2D tNor; uniform float uLeafFx; uniform float uLeafCol;
varying float vFade; varying float vTint; varying vec2 vQ; varying float vF0; varying float vT; varying float vYaw;
float treeNoise() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }${FOL ? `
varying vec2 vM;
float folH( vec2 p ) { vec3 q = fract( vec3( p.xyx ) * 0.1031 ); q += dot( q, q.yzx + 33.33 ); return fract( ( q.x + q.y ) * q.z ); }
float folN( vec2 p ) { vec2 i = floor( p ), f = fract( p ); f = f * f * ( 3.0 - 2.0 * f ); return mix( mix( folH( i ), folH( i + vec2( 1.0, 0.0 ) ), f.x ), mix( folH( i + vec2( 0.0, 1.0 ) ), folH( i + vec2( 1.0, 1.0 ) ), f.x ), f.y ) - 0.5; }` : ''}
` + sh.fragmentShader
      .replace('#include <map_fragment>', `
  if ( treeNoise() <= vFade ) discard;
  vec2 q = vec2( clamp( vQ.x, 0.012, 0.988 ), vQ.y );
  vec2 uA = vec2( ( vF0 + q.x ) / ${nViews}.0, q.y );
  vec2 uB = vec2( ( mod( vF0 + 1.0, ${nViews}.0 ) + q.x ) / ${nViews}.0, q.y );
  vec4 alb = mix( texture2D( tAlb, uA ), texture2D( tAlb, uB ), vT );
  diffuseColor.rgb *= alb.rgb * vTint; diffuseColor.a *= alb.a;
  // 2026-12-25: same mean colour shift as the near leaves (LEAF_COLOR averaged over clusters) so LOD switches keep the hue
  if ( uLeafFx > 0.0 ) diffuseColor.rgb = mix( diffuseColor.rgb, mix( vec3( dot( diffuseColor.rgb, vec3( 0.299, 0.587, 0.114 ) ) ), diffuseColor.rgb, mix( 0.86, 0.92, uLeafCol ) ) * mix( vec3( 1.0, 1.015, 0.905 ), vec3( 1.19, 1.02, 0.66 ), uLeafCol ), uLeafFx );${MIP ? `
  { vec2 tp = uA * vec2( ${(alb.image?.width || nViews * 160).toFixed(1)}, ${(alb.image?.height || 160).toFixed(1)} );
    float mipL = max( 0.0, 0.5 * log2( max( dot( dFdx( tp ), dFdx( tp ) ), dot( dFdy( tp ), dFdy( tp ) ) ) ) );
    diffuseColor.a *= 1.0 + 0.35 * mipL; }` : ''}${FOL ? `
  float folW = 0.0; vec2 folP = vM * 1.7;
  { float mpp = max( fwidth( vM.x ), fwidth( vM.y ) );              // metres per pixel
    folW = ( 1.0 - smoothstep( 0.18, 0.4, mpp ) ) * ${FOL.toFixed(2)};
    float fine = 1.0 - smoothstep( 0.07, 0.15, mpp );
    float n = folN( folP ) * 0.75 + folN( vM * 3.9 + 11.3 ) * 0.55 * fine;
    diffuseColor.a += n * 0.85 * folW;                             // ragged outline, small gaps
    diffuseColor.rgb *= max( 0.0, 1.0 + n * 0.8 * folW ) * mix( 1.0, mix( 0.8, 1.08, smoothstep( 0.3, 0.85, vQ.y ) ), min( folW, 1.0 ) ); }   // clumps + darker underside` : ''}
`)
      .replace('#include <normal_fragment_begin>', `
  vec3 nB = mix( texture2D( tNor, uA ).xyz, texture2D( tNor, uB ).xyz, vT ) * 2.0 - 1.0;${FOL ? `
  nB = normalize( nB + vec3( folN( folP + 5.2 ), folN( folP + 9.7 ), folN( folP + 13.1 ) ) * 1.7 * folW );   // each clump catches the light on its own side` : ''}
  float yc = cos( vYaw ), ys = sin( vYaw );
  vec3 nW = vec3( yc * nB.x + ys * nB.z, nB.y, -ys * nB.x + yc * nB.z );
  vec3 normal = normalize( ( viewMatrix * vec4( nW, 0.0 ) ).xyz );
  vec3 nonPerturbedNormal = normal;
`)
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * 0.07;');
  };
  m.customProgramCacheKey = () => 'treeImp2_' + nViews + (MIP ? 'm' : '') + (FOL ? 'f' + FOL : '');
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
