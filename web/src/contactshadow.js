// Screen-space contact shadows (Cao / Tối đa): a short ray march in the depth buffer toward the sun, so small things
// (AC units, signs, kerbs, the bird's feet) touch the surface they sit on. The sun shadow map is too coarse for the
// first centimetres; this covers only that gap (uDist metres) and fades out with distance where the map is enough.
// Two steps: the shadow factor is drawn into its own target from depth only (never sampling the depth of a bound target),
// then the frame colour is multiplied by it. Works in linear HDR, between GTAO and the light shafts.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const VERT = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }';

export class ContactShadowPass extends Pass {
  // o: { steps, dist (m), thick (m), strength 0..1, fade (m), scale (target size vs frame) }
  constructor(depthTexture, camera, sunDir, o) {
    super();
    this.camera = camera; this.sunDir = sunDir; this.o = o; this.frame = 0;
    this.rt = new THREE.WebGLRenderTarget(1, 1, { type: THREE.UnsignedByteType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
    this.mask = new THREE.ShaderMaterial({
      defines: { STEPS: o.steps | 0 },
      uniforms: {
        tDepth: { value: depthTexture }, uProj: { value: new THREE.Matrix4() }, uInvProj: { value: new THREE.Matrix4() },
        uL: { value: new THREE.Vector3() }, uNear: { value: 0.1 }, uFar: { value: 1000 }, uTexel: { value: new THREE.Vector2() },
        uDist: { value: o.dist }, uThick: { value: o.thick }, uStrength: { value: o.strength }, uFade: { value: o.fade }, uFrame: { value: 0 },
      },
      vertexShader: VERT,
      fragmentShader: `
        #include <packing>
        uniform sampler2D tDepth; uniform mat4 uProj, uInvProj; uniform vec3 uL; uniform vec2 uTexel;
        uniform float uNear, uFar, uDist, uThick, uStrength, uFade, uFrame;
        varying vec2 vUv;
        vec3 viewPos( vec2 uv, float d ) { vec4 p = uInvProj * vec4( vec3( uv, d ) * 2.0 - 1.0, 1.0 ); return p.xyz / p.w; }
        vec3 viewAt( vec2 uv ) { return viewPos( uv, texture2D( tDepth, uv ).x ); }
        void main() {
          float d0 = texture2D( tDepth, vUv ).x;
          gl_FragColor = vec4( 1.0 );
          if ( d0 >= 0.99999 ) return;                                   // sky
          vec3 P = viewPos( vUv, d0 );
          float dist = - P.z;
          float fade = 1.0 - smoothstep( uFade * 0.6, uFade, dist );
          if ( fade <= 0.0 ) return;
          // normal from depth: on each axis take the neighbour on the same surface (smaller depth step), so edges stay clean
          vec3 pr = viewAt( vUv + vec2( uTexel.x, 0.0 ) ), pl = viewAt( vUv - vec2( uTexel.x, 0.0 ) );
          vec3 pu = viewAt( vUv + vec2( 0.0, uTexel.y ) ), pd = viewAt( vUv - vec2( 0.0, uTexel.y ) );
          vec3 dx = abs( pr.z - P.z ) < abs( P.z - pl.z ) ? pr - P : P - pl;
          vec3 dy = abs( pu.z - P.z ) < abs( P.z - pd.z ) ? pu - P : P - pd;
          vec3 N = normalize( cross( dx, dy ) );
          float ndl = dot( N, uL );
          if ( ndl < 0.03 ) return;                                      // faces away from the sun: already in its own shade
          float jit = fract( 52.9829189 * fract( dot( gl_FragCoord.xy + uFrame * 5.588238, vec2( 0.06711056, 0.00583715 ) ) ) );
          float len = uDist * ( 1.0 + dist * 0.02 );                     // a bit longer far away: still a few pixels of ray
          vec3 start = P + N * ( 0.003 + dist * 0.0012 );
          float occ = 0.0;
          for ( int i = 0; i < STEPS; i ++ ) {
            float t = ( float( i ) + jit ) / float( STEPS );
            vec3 Q = start + uL * ( t * len );
            vec4 c = uProj * vec4( Q, 1.0 );
            vec2 uv = c.xy / c.w * 0.5 + 0.5;
            if ( uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0 ) break;
            float sz = perspectiveDepthToViewZ( texture2D( tDepth, uv ).x, uNear, uFar );
            float delta = sz - Q.z;                                       // > 0: a surface sits in front of the ray point
            float qd = - Q.z;
            if ( delta > 0.004 + qd * 0.0015 && delta < uThick * ( 1.0 + qd * 0.03 ) ) { occ = 1.0 - t * 0.55; break; } // nearer hit = darker, sharper
          }
          float f = occ * fade * smoothstep( 0.03, 0.25, ndl );
          gl_FragColor = vec4( vec3( 1.0 - uStrength * f ), 1.0 );
        }`,
      depthTest: false, depthWrite: false,
    });
    this.apply = new THREE.ShaderMaterial({
      uniforms: { tColor: { value: null }, tMask: { value: this.rt.texture } },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tColor; uniform sampler2D tMask; varying vec2 vUv;
        void main() { vec4 c = texture2D( tColor, vUv ); gl_FragColor = vec4( c.rgb * texture2D( tMask, vUv ).r, c.a ); }`,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.mask);
    this._L = new THREE.Vector3();
  }

  setOptions(o) {
    this.o = o;
    const u = this.mask.uniforms;
    u.uDist.value = o.dist; u.uThick.value = o.thick; u.uStrength.value = o.strength; u.uFade.value = o.fade;
    if ((o.steps | 0) !== this.mask.defines.STEPS) { this.mask.defines.STEPS = o.steps | 0; this.mask.needsUpdate = true; }
    if (this._w) this.setSize(this._w, this._h);
  }

  setSize(w, h) {
    this._w = w; this._h = h;
    const s = this.o.scale || 1, rw = Math.max(8, Math.floor(w * s)), rh = Math.max(8, Math.floor(h * s));
    this.rt.setSize(rw, rh);
    this.mask.uniforms.uTexel.value.set(1 / rw, 1 / rh);
  }

  render(renderer, writeBuffer, readBuffer) {
    const cam = this.camera, u = this.mask.uniforms;
    u.uProj.value.copy(cam.projectionMatrix); u.uInvProj.value.copy(cam.projectionMatrixInverse);
    u.uNear.value = cam.near; u.uFar.value = cam.far;
    u.uL.value.copy(this.sunDir).transformDirection(cam.matrixWorldInverse);
    u.uFrame.value = this.frame = (this.frame + 1) % 64;
    this.quad.material = this.mask; renderer.setRenderTarget(this.rt); this.quad.render(renderer);
    this.apply.uniforms.tColor.value = readBuffer.texture;
    this.quad.material = this.apply; renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); this.quad.render(renderer);
  }

  dispose() { this.rt.dispose(); this.mask.dispose(); this.apply.dispose(); this.quad.dispose(); }
}
