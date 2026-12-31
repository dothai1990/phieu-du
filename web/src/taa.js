// Temporal anti-aliasing (Cao / Tối đa): the camera is shifted by a sub-pixel amount every frame (Halton 2,3), and each frame is blended
// with the previous result, found again by reprojection (depth + last frame's camera; no velocity buffer, so moving things rely on the clamp).
// The history is clamped to the colour range of the 3x3 neighbourhood (variance clip in YCoCg) so moving objects and disocclusions do not
// ghost; the blend gets more of the new frame when the camera moves fast. Works in linear HDR, compressed by c / (1 + max(c)) so a bright
// sun glint cannot dominate. A light sharpen on output gives back the softness of the bilinear history fetch.
// Removes the shimmer of thin lines (wires, railings, window bars) and specular sparkle, and resolves the noise of PCF / contact shadows.
import * as THREE from 'three';
import { Pass, FullScreenQuad } from 'three/addons/postprocessing/Pass.js';

const VERT = 'varying vec2 vUv; void main() { vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4( position, 1.0 ); }';

function halton(i, b) { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; }
const JIT = Array.from({ length: 8 }, (_, i) => [halton(i + 1, 2) - 0.5, halton(i + 1, 3) - 0.5]);

export class TAAPass extends Pass {
  // o: { alpha (history weight when still), alphaMove (when moving fast), moveRef (px/frame for "fast"), sharpen, jitter (px) }
  constructor(depthTexture, camera, o) {
    super();
    this.camera = camera; this.o = o;
    const ro = { type: THREE.HalfFloatType, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter };
    this.hist = [new THREE.WebGLRenderTarget(1, 1, ro), new THREE.WebGLRenderTarget(1, 1, ro)];
    this.cur = 0; this.idx = 0; this.reset = true;
    this.P = new THREE.Matrix4(); this.PI = new THREE.Matrix4(); this.prevVP = new THREE.Matrix4(); this.invVP = new THREE.Matrix4();
    this._m = new THREE.Matrix4(); this._pos = new THREE.Vector3(); this._prevPos = new THREE.Vector3(); this.jittered = false;
    this.resolve = new THREE.ShaderMaterial({
      uniforms: {
        tColor: { value: null }, tHist: { value: null }, tDepth: { value: depthTexture }, uInvVP: { value: this.invVP }, uPrevVP: { value: this.prevVP },
        uTexel: { value: new THREE.Vector2() }, uAlpha: { value: o.alpha }, uAlphaMove: { value: o.alphaMove }, uMoveRef: { value: o.moveRef }, uReset: { value: 1 },
      },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tColor; uniform sampler2D tHist; uniform sampler2D tDepth; uniform mat4 uInvVP, uPrevVP; uniform vec2 uTexel;
        uniform float uAlpha, uAlphaMove, uMoveRef, uReset;
        varying vec2 vUv;
        vec3 tm( vec3 c ) { return c / ( 1.0 + max( c.r, max( c.g, c.b ) ) ); }
        vec3 toY( vec3 c ) { return vec3( 0.25 * c.r + 0.5 * c.g + 0.25 * c.b, 0.5 * c.r - 0.5 * c.b, - 0.25 * c.r + 0.5 * c.g - 0.25 * c.b ); }
        vec3 fromY( vec3 c ) { return vec3( c.x + c.y - c.z, c.x + c.z, c.x - c.y - c.z ); }
        void main() {
          vec3 m1 = vec3( 0.0 ), m2 = vec3( 0.0 ), mn = vec3( 1e4 ), mx = vec3( - 1e4 ), cur = vec3( 0.0 );
          float dmin = 1.0; vec2 duv = vUv;
          for ( int y = - 1; y <= 1; y ++ ) for ( int x = - 1; x <= 1; x ++ ) {
            vec2 uv = vUv + vec2( float( x ), float( y ) ) * uTexel;
            vec3 c = toY( tm( max( texture2D( tColor, uv ).rgb, 0.0 ) ) );
            if ( x == 0 && y == 0 ) cur = c;
            m1 += c; m2 += c * c; mn = min( mn, c ); mx = max( mx, c );
            float d = texture2D( tDepth, uv ).x;
            if ( d < dmin ) { dmin = d; duv = uv; }   // nearest depth of the 3x3: edges of near objects carry their own motion
          }
          vec4 wp = uInvVP * vec4( vec3( vUv, min( dmin, 0.99999 ) ) * 2.0 - 1.0, 1.0 ); wp /= wp.w;
          vec4 pc = uPrevVP * wp;
          vec2 puv = pc.xy / pc.w * 0.5 + 0.5;
          float velPx = length( ( vUv - puv ) / uTexel );
          bool off = pc.w <= 0.0 || puv.x < 0.0 || puv.y < 0.0 || puv.x > 1.0 || puv.y > 1.0;
          float mv = clamp( velPx / uMoveRef, 0.0, 1.0 );
          vec3 mu = m1 / 9.0, sg = sqrt( max( m2 / 9.0 - mu * mu, 0.0 ) );
          float g = mix( 1.25, 0.8, mv );
          vec3 lo = max( mu - g * sg, mn ), hi = min( mu + g * sg, mx );
          vec3 h = clamp( toY( texture2D( tHist, puv ).rgb ), lo, hi );
          float a = ( off || uReset > 0.5 ) ? 0.0 : mix( uAlpha, uAlphaMove, mv );
          gl_FragColor = vec4( fromY( mix( cur, h, a ) ), 1.0 );
        }`,
      depthTest: false, depthWrite: false,
    });
    this.out = new THREE.ShaderMaterial({
      uniforms: { tHist: { value: null }, uTexel: { value: new THREE.Vector2() }, uSharpen: { value: o.sharpen } },
      vertexShader: VERT,
      fragmentShader: `
        uniform sampler2D tHist; uniform vec2 uTexel; uniform float uSharpen; varying vec2 vUv;
        void main() {
          vec3 c = texture2D( tHist, vUv ).rgb;
          vec3 n = texture2D( tHist, vUv + vec2( uTexel.x, 0.0 ) ).rgb + texture2D( tHist, vUv - vec2( uTexel.x, 0.0 ) ).rgb
                 + texture2D( tHist, vUv + vec2( 0.0, uTexel.y ) ).rgb + texture2D( tHist, vUv - vec2( 0.0, uTexel.y ) ).rgb;
          c = clamp( c + ( c - n * 0.25 ) * uSharpen, 0.0, 0.999 );
          gl_FragColor = vec4( c / ( 1.0 - max( c.r, max( c.g, c.b ) ) ), 1.0 );   // back to linear HDR
        }`,
      depthTest: false, depthWrite: false,
    });
    this.quad = new FullScreenQuad(this.resolve);
  }

  setOptions(o) {
    this.o = o; const u = this.resolve.uniforms;
    u.uAlpha.value = o.alpha; u.uAlphaMove.value = o.alphaMove; u.uMoveRef.value = o.moveRef; this.out.uniforms.uSharpen.value = o.sharpen;
  }

  setSize(w, h) {
    // 2026-12-31 maxperf: dynamic resolution resizes often. The history is read by UV, so the old-size picture stays usable: only the target
    // written next is resized now, the other one in render() once it becomes the target (?taakeep=0 = both now + reset, old path).
    const keep = this.w > 8 && this.keepOnResize !== false;
    this.w = w; this.h = h;
    if (keep) this.hist[1 - this.cur].setSize(w, h);
    else { for (const t of this.hist) t.setSize(w, h); this.reset = true; }
    this.resolve.uniforms.uTexel.value.set(1 / w, 1 / h); this.out.uniforms.uTexel.value.set(1 / w, 1 / h);
  }

  // Before the scene is drawn: shift the projection by a sub-pixel offset (undone in endFrame).
  beginFrame() {
    if (!this.enabled || !this.w) return;
    const cam = this.camera;
    cam.updateMatrixWorld();
    this.P.copy(cam.projectionMatrix); this.PI.copy(cam.projectionMatrixInverse);
    const j = JIT[this.idx = (this.idx + 1) % JIT.length], s = this.o.jitter ?? 1;
    const e = cam.projectionMatrix.elements;
    e[8] += (j[0] * s * 2) / this.w; e[9] += (j[1] * s * 2) / this.h;
    cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();
    this.jittered = true;
    // a teleport (respawn, flight to another spot) must not reuse the old picture
    cam.getWorldPosition(this._pos);
    if (this._pos.distanceToSquared(this._prevPos) > 25) this.reset = true;
  }

  endFrame() {
    if (!this.jittered) return;
    const cam = this.camera;
    cam.projectionMatrix.copy(this.P); cam.projectionMatrixInverse.copy(this.PI);
    this.prevVP.multiplyMatrices(this.P, cam.matrixWorldInverse); // unjittered: history lives in the steady image
    this._prevPos.copy(this._pos);
    this.jittered = false; this.reset = false;
  }

  render(renderer, writeBuffer, readBuffer) {
    const cam = this.camera, u = this.resolve.uniforms;
    if (!this.jittered) this.reset = true; // drawn without beginFrame (e.g. a probe render): no valid history
    this.invVP.multiplyMatrices(this.jittered ? this.P : cam.projectionMatrix, cam.matrixWorldInverse).invert(); // unjittered reprojection: history read at the pixel centre (jittered invVP made every edge wobble each frame)
    const src = this.hist[this.cur], dst = this.hist[1 - this.cur];
    if (dst.width !== this.w || dst.height !== this.h) dst.setSize(this.w, this.h); // second half of a kept resize (see setSize)
    u.tColor.value = readBuffer.texture; u.tHist.value = src.texture; u.uReset.value = this.reset ? 1 : 0;
    this.quad.material = this.resolve; renderer.setRenderTarget(dst); this.quad.render(renderer);
    this.out.uniforms.tHist.value = dst.texture;
    this.quad.material = this.out; renderer.setRenderTarget(this.renderToScreen ? null : writeBuffer); this.quad.render(renderer);
    this.cur = 1 - this.cur;
  }

  dispose() { for (const t of this.hist) t.dispose(); this.resolve.dispose(); this.out.dispose(); this.quad.dispose(); }
}
