// Bird controller (D26): no auto-forward. W/S forward/back, A/D strafe, mouse = steer, left button held = free look.
// Fly / walk state machine, collision response, spring-arm camera.
import * as THREE from 'three';
import { CFG } from './config.js';
import { RectBounds } from './bounds.js';

// Per-character numbers (sphere size, camera, speeds) come from CFG.chars[id] via setCharacter(); defaults = pigeon.
const { clamp } = THREE.MathUtils;
const easeOut = (t) => 1 - (1 - t) ** 3;
const wrapPI = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };

export class Player {
  constructor({ world, stage, pigeon, input }) {
    this.world = world; this.stage = stage; this.pigeon = pigeon; this.input = input;
    this.setCharacter('bocau');
    this.pos = new THREE.Vector3();
    this._okPos = new THREE.Vector3(); this._okYaw = 0; // last finite state (NaN guard in update)
    this.mode = 'fly';
    this.yaw = 0; this.roll = 0; this.pitchVis = 0;
    this.speed = 0; this.vy = 0;
    this.strafe = 0; this.bobT = 0; this.hovering = false; this.walkStrafe = 0;
    this.camYaw = 0; this.aimPitch = -0.12; // steering aim: bird heading follows camYaw
    this.camOffYaw = 0; this.camOffPitch = 0; // free-look offset of the camera from the aim
    this.freeLook = false; this._ret = -1; this._retY = 0; this._retP = 0;
    this.armLen = this.camDist;
    this.focus = new THREE.Vector3();
    this.cooldown = 0; this.landTimer = 0; this.flapHold = 0;
    this.contact = { normals: [], up: null, upY: 0 };
    this.walkSpeed = 0;
    this.bounds = null; this.edgePress = false; this.edgeDist = 1e9; this._pressVx = 0; this._pressVz = 0; // D27
    this.events = []; // 'land' | 'takeoff' (for tests)
    this._c = new THREE.Vector3();
    this._f = new THREE.Vector3();
    this._r = new THREE.Vector3();
    this._d = new THREE.Vector3();
    this._head = new THREE.Vector3();
    this._view = new THREE.Vector3();
    this._want = new THREE.Vector3();
    this._dir = new THREE.Vector3();
    this._up = new THREE.Vector3(0, 1, 0);
    this._rout = { normal: new THREE.Vector3() };
    stage.scene.add(pigeon.root);
  }

  // D19: pick the character's parameters (CFG.chars[id]); fly/walk = CFG.fly/CFG.walk overridden per character
  setCharacter(id) {
    const c = CFG.chars[id] || CFG.chars.bocau;
    this.charId = CFG.chars[id] ? id : 'bocau';
    this.P = { ...c, fly: { ...CFG.fly, ...c.fly }, walk: { ...CFG.walk, ...c.walk } };
    this.camDist = c.camDist;
    this.armLen = Math.min(this.armLen ?? c.camDist, c.camDist);
    this.sizeK = c.size || 1; // size relative to the pigeon (hover bob, camera lift)
  }

  spawn({ x, y, z, yaw = 0 }, mode = 'fly') {
    // a non-finite spawn (e.g. a "?y=undefined" URL, or a tool that had no ground to measure) would poison pos for good: use the default spawn instead
    const S = CFG.spawn;
    if (!Number.isFinite(x)) x = S.x;
    if (!Number.isFinite(y)) y = S.y;
    if (!Number.isFinite(z)) z = S.z;
    if (!Number.isFinite(yaw)) yaw = 0;
    this.pos.set(x, y, z);
    this._okPos.set(x, y, z); this._okYaw = yaw;
    this.yaw = this.camYaw = yaw;
    this.mode = mode;
    this.speed = 0; this.strafe = 0; this.walkStrafe = 0;
    this.camOffYaw = this.camOffPitch = 0; this._ret = -1; this.freeLook = false;
    this.vy = 0; this.roll = 0; this.pitchVis = 0; this.walkSpeed = 0;
    this.cooldown = 0.3;
    this.focus.copy(this.pos);
    this.pigeon.set(mode === 'fly' ? 'Flap' : 'Idle', 0);
    this._applyVisual();
  }

  // Back to the last frame with a finite state (speeds zeroed): a NaN from any source must not stick (NaN < -8 is false, so nothing else resets it).
  _recover() {
    this.pos.copy(this._okPos); this.yaw = this.camYaw = this._okYaw;
    this.speed = this.strafe = this.walkSpeed = this.walkStrafe = this.vy = 0;
    this.roll = this.pitchVis = 0;
    if (!Number.isFinite(this.aimPitch)) this.aimPitch = 0;
    this.nanResets = (this.nanResets | 0) + 1;
    console.warn('player: non-finite state, reset to the last valid one');
  }

  // D27: area the bird may not leave (null = unlimited): a plain rectangle {x0,x1,z0,z1} (v1) or a bounds object (bounds.js; D18: the built tiles)
  setBounds(b) { this.bounds = b ? (b.sides ? b : new RectBounds(b)) : null; }

  // Nearest edge distance (m, negative outside) of a point.
  edgeDistOf(x, z) {
    const b = this.bounds;
    return b ? b.dist(x, z) : 1e9;
  }

  // Soft boundary on a horizontal velocity (vx, vz): inside the band the outward part is capped at maxOut * dist/band
  // (reaches 0 at the edge, so the bird eases in and never crosses) and a gentle inward push grows toward the edge.
  // Also sets this.edgePress. Result is left in this._bv.
  _bound(vx, vz, maxOut, dt, intentX, intentZ) {
    const b = this.bounds, B = CFG.bounds, bv = this._bv || (this._bv = { x: 0, z: 0 });
    bv.x = vx; bv.z = vz;
    if (!b) { this.edgePress = false; return bv; }
    let press = false;
    const side = (dist, nx, nz) => { // outward normal (nx, nz)
      if (dist >= B.band) return;
      const s = Math.min(1, Math.max(0, 1 - dist / B.band)), d = Math.max(0, dist);
      const vo = bv.x * nx + bv.z * nz;
      const cap = maxOut * (d / B.band);
      if (vo > cap) { bv.x -= (vo - cap) * nx; bv.z -= (vo - cap) * nz; }
      const a = B.push * s * s * (maxOut / 14) * dt; // push (m/s^2 at the edge) scales with the speed class so walking is not flung back
      bv.x -= nx * a; bv.z -= nz * a;
      if (dist < B.press && intentX * nx + intentZ * nz > 0.15 * maxOut) press = true;
    };
    b.sides(this.pos.x, this.pos.z, side); // the shape reports the edge(s) near the bird
    this.edgePress = press;
    return bv;
  }

  _clampPos() {
    if (this.bounds) this.bounds.clamp(this.pos);
  }

  get altitude() {
    return this.pos.y;
  }

  update(dt) {
    const I = this.input;
    const { dx, dy, wheel, look } = I.consume();
    const sens = CFG.mouseSens;
    if (look) {
      // free look: orbit the camera, the bird keeps heading and movement
      this.camOffYaw = wrapPI(this.camOffYaw - dx * sens);
      this.camOffPitch = clamp(this.camOffPitch - dy * sens, -1.2 - this.aimPitch, 1.35 - this.aimPitch);
      this._ret = -1;
    } else {
      this.camYaw = wrapPI(this.camYaw - dx * sens);
      this.aimPitch = clamp(this.aimPitch - dy * sens, -1.2, 1.35);
      if (this.freeLook) { this._ret = 0; this._retY = this.camOffYaw; this._retP = this.camOffPitch; }
      if (this._ret >= 0) { // ease-out back behind the bird, no snap
        this._ret += dt;
        const k = easeOut(Math.min(1, this._ret / CFG.lookReturn));
        this.camOffYaw = this._retY * (1 - k); this.camOffPitch = this._retP * (1 - k);
        if (this._ret >= CFG.lookReturn) { this._ret = -1; this.camOffYaw = this.camOffPitch = 0; }
      }
    }
    this.freeLook = look;
    this.camDist = clamp(this.camDist * Math.exp(wheel * 0.0012), this.P.camMin, this.P.camMax);

    this.cooldown = Math.max(0, this.cooldown - dt);
    this.landTimer = Math.max(0, this.landTimer - dt);
    this.flapHold = Math.max(0, this.flapHold - dt);
    this.keyW = I.down('KeyW', 'ArrowUp');
    this.keyS = I.down('KeyS', 'ArrowDown');
    this.keyA = I.down('KeyA', 'ArrowLeft');
    this.keyD = I.down('KeyD', 'ArrowRight');
    this.keyUp = I.down('Space');
    this.keyDown = I.down('ShiftLeft', 'ShiftRight', 'KeyX');
    // normalised move input: fi forward(+)/back(-), ri right(+)/left(-)
    const fi = (this.keyW ? 1 : 0) - (this.keyS ? 1 : 0), ri = (this.keyD ? 1 : 0) - (this.keyA ? 1 : 0);
    const m = Math.hypot(fi, ri) || 1;
    this.inF = fi / m; this.inR = ri / m;

    if (this.mode === 'fly') this._fly(dt); else this._walk(dt);
    if (!Number.isFinite(this.pos.x + this.pos.y + this.pos.z + this.yaw + this.vy + this.speed + this.strafe + this.walkSpeed + this.walkStrafe)) this._recover(); // NaN never reaches the camera
    else { this._okPos.copy(this.pos); this._okYaw = this.yaw; }
    if (this.pos.y < -8) this.spawn(CFG.spawn); // fell out of the world
    this._applyVisual(dt);
    this.pigeon.update(dt, Math.hypot(this.walkSpeed, this.walkStrafe));
  }

  _fly(dt) {
    const f = this.P.fly;
    const yawRate = clamp(wrapPI(this.camYaw - this.yaw) * 4, -f.turnRate, f.turnRate);
    this.yaw += yawRate * dt;
    this.roll += (clamp(yawRate * 0.3 - this.strafe * 0.04, -0.65, 0.65) - this.roll) * Math.min(1, dt * 4);

    // inertia: speed builds slowly, bleeds off gently; no input = hover in place
    const tS = this.inF > 0 ? this.inF * f.fwd : this.inF * f.back, tR = this.inR * f.strafe;
    this.speed += (tS - this.speed) * Math.min(1, dt * (Math.abs(tS) > Math.abs(this.speed) ? f.acc : f.dec));
    this.strafe += (tR - this.strafe) * Math.min(1, dt * (Math.abs(tR) > Math.abs(this.strafe) ? f.acc * 1.45 : f.dec * 1.3));

    const fwdSpeed = Math.max(this.speed, 0);
    const pitchClimb = Math.sin(clamp(this.aimPitch - f.levelPitch, -0.85, 0.85)) * fwdSpeed * 0.75;
    let vyT = pitchClimb; // holds altitude when idle
    if (this.keyUp) vyT += f.flapLift;
    if (this.keyDown) vyT -= f.dive;
    const hspeed = Math.hypot(this.speed, this.strafe);
    if (this.keyUp || this.vy > 1.2) this.flapHold = 0.35;
    const glide = this.flapHold <= 0 && hspeed >= f.glideAt;
    if (glide && this.inF > 0 && f.glideSink) vyT -= f.glideSink * clamp((hspeed - f.glideAt) / 2, 0, 1); // gliding on W loses a little height (bigger birds float down slowly)
    if (vyT > 0 && this.pos.y > CFG.maxAlt - 12) vyT *= clamp((CFG.maxAlt - this.pos.y) / 12, 0, 1);
    this.vy += (vyT - this.vy) * Math.min(1, dt * 2.2);

    this.hovering = hspeed < 2.5 && !this.inF && !this.inR;
    this.pigeon.set(glide ? 'Glide' : 'Flap');

    const world = this.world;
    const fwd = this._f.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    const right = this._r.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    if (this.bounds) { // D27: soft edge, applied to the state speeds so the inertia carries no outward motion
      const bv = this._bound(fwd.x * this.speed + right.x * this.strafe, fwd.z * this.speed + right.z * this.strafe, f.fwd, dt,
        fwd.x * tS + right.x * tR, fwd.z * tS + right.z * tR);
      this.speed = bv.x * fwd.x + bv.z * fwd.z; this.strafe = bv.x * right.x + bv.z * right.z;
    } else this.edgePress = false;
    const n = Math.max(1, Math.ceil((Math.hypot(hspeed, this.vy) * dt) / 0.12));
    const h = dt / n;
    for (let k = 0; k < n; k++) {
      this.pos.addScaledVector(fwd, this.speed * h).addScaledVector(right, this.strafe * h);
      this.pos.y += this.vy * h;
      // Lake surface: skim, never sink. Checked every sub-step so a fast dive cannot skip the window.
      if (this.pos.y < world.waterY + 0.1 && world.overWater(this.pos.x, this.pos.z)) {
        this.pos.y = world.waterY + 0.1; this.vy = Math.max(this.vy, 0);
      }
      if (this._collideFly(fwd, right)) break;
    }
    this._clampPos();
    if (this.pos.y > CFG.maxAlt) { this.pos.y = CFG.maxAlt; this.vy = Math.min(this.vy, 0); }
    const pv = clamp(Math.atan2(this.vy, Math.max(fwdSpeed, 1)) * 0.8, -0.7, 0.7) * clamp(fwdSpeed / 6, 0, 1);
    this.pitchVis += (pv - this.pitchVis) * Math.min(1, dt * 5);
  }

  // returns true when the bird landed (stop sub-stepping)
  _collideFly(fwd, right) {
    const c = this._c.copy(this.pos); c.y += this.P.off;
    const hit = this.world.collideSphere(c, this.P.radius, this.contact);
    if (!hit.normals.length) return false;
    this.pos.copy(c); this.pos.y -= this.P.off;
    if (hit.up && hit.upY > 0.55 && this.vy <= 1.2 && this.cooldown <= 0) { this._land(); return true; }
    const v = this._d.set(fwd.x * this.speed + right.x * this.strafe, this.vy, fwd.z * this.speed + right.z * this.strafe);
    for (const nn of hit.normals) {
      const vn = v.dot(nn);
      if (vn < 0) v.addScaledVector(nn, -vn);
    }
    this.speed = v.x * fwd.x + v.z * fwd.z;
    this.strafe = v.x * right.x + v.z * right.z;
    this.vy = v.y;
    return false;
  }

  _land() {
    this.mode = 'walk';
    this.events.push('land');
    this.vy = 0;
    this.walkSpeed = clamp(this.speed, 0, 2) * 0.3; this.walkStrafe = 0;
    this.speed = 0; this.strafe = 0; this.roll = 0; this.pitchVis = 0;
    this.landTimer = 0.5;
    this.pigeon.set('Land', 0.1);
  }

  _takeoff() {
    this.mode = 'fly';
    this.events.push('takeoff');
    this.vy = 4.5;
    this.speed = 0; this.strafe = 0;
    this.cooldown = 0.5;
    this.flapHold = 0.6;
    this.pos.y += 0.05;
    this.pigeon.set('Flap', 0.1);
  }

  _walk(dt) {
    const w = this.P.walk, P = this.P;
    if (this.keyUp && this.cooldown <= 0) { this._takeoff(); return; }
    this.yaw += clamp(wrapPI(this.camYaw - this.yaw) * 10, -w.turnRate, w.turnRate) * dt;
    const tF = this.inF > 0 ? this.inF * w.speed : this.inF * w.back, tR = this.inR * w.strafe;
    this.walkSpeed += (tF - this.walkSpeed) * Math.min(1, dt * 8);
    this.walkStrafe += (tR - this.walkStrafe) * Math.min(1, dt * 8);
    this.roll *= 0.8; this.pitchVis *= 0.8;

    const fwd = this._f.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    const right = this._r.set(Math.cos(this.yaw), 0, -Math.sin(this.yaw));
    const ox = this.pos.x, oz = this.pos.z;
    let vx = fwd.x * this.walkSpeed + right.x * this.walkStrafe, vz = fwd.z * this.walkSpeed + right.z * this.walkStrafe;
    if (this.bounds) { // D27
      const bv = this._bound(vx, vz, w.speed, dt, fwd.x * tF + right.x * tR, fwd.z * tF + right.z * tR);
      vx = bv.x; vz = bv.z;
    } else this.edgePress = false;
    const steps = Math.max(1, Math.ceil(Math.hypot(vx, vz) * dt / 0.1));
    for (let k = 0; k < steps; k++) {
      let nx = this.pos.x + vx * dt / steps;
      let nz = this.pos.z + vz * dt / steps;
      const c = this._c.set(nx, this.pos.y + P.walkY, nz);
      this.world.collideSphere(c, P.walkR, this.contact);
      nx = c.x; nz = c.z;
      const g = this.world.groundBelow(nx, this.pos.y, nz, P.walkY, 1.0 * this.sizeK, 0.08 * this.sizeK); // 5 rays: planks have gaps
      if (!g) { this._fall(); return; }
      if (g.water || g.y - this.pos.y > P.step) { this.walkSpeed = 0; this.walkStrafe = 0; break; } // lake edge or too high a step
      this.pos.x = nx; this.pos.z = nz;
      this.pos.y += (g.y - this.pos.y) * Math.min(1, dt * 20);
    }
    this._clampPos();
    if (this.landTimer > 0) this.pigeon.set('Land', 0.1);
    else this.pigeon.set(Math.hypot(this.walkSpeed, this.walkStrafe) > 0.15 ? 'Walk' : 'Idle');
    this.moved = Math.hypot(this.pos.x - ox, this.pos.z - oz);
  }

  _fall() {
    this.mode = 'fly';
    this.speed = 0; this.strafe = 0; this.vy = -0.5; this.cooldown = 0.2;
    this.pigeon.set('Flap', 0.1);
  }

  _applyVisual(dt = 0) {
    const r = this.pigeon.root;
    r.position.copy(this.pos);
    if (this.mode === 'fly' && this.P.fly.bob) { // hover bob: visual only, the position never drifts
      this.bobT += dt;
      const still = clamp(1 - Math.hypot(this.speed, this.strafe) / 5, 0, 1);
      r.position.y += Math.sin(this.bobT * 5.2) * this.P.fly.bob * still;
    }
    r.rotation.set(this.pitchVis, this.yaw, this.roll, 'YXZ');
  }

  // Spring-arm chase camera. Pulls in at once when blocked, eases back out.
  updateCamera(dt) {
    const cam = this.stage.camera;
    const head = this._head.copy(this.pos); head.y += this.P.headH;
    this.focus.lerp(head, 1 - Math.exp(-dt * 18));
    const vy = this.camYaw + this.camOffYaw, vp = clamp(this.aimPitch + this.camOffPitch, -1.2, 1.35);
    const cp = Math.cos(vp);
    const view = this._view.set(-Math.sin(vy) * cp, Math.sin(vp), -Math.cos(vy) * cp);
    const dist = this.camDist * (1 + (this.mode === 'fly' ? Math.max(this.speed, 0) / 40 : 0));
    const want = this._want.copy(this.focus).addScaledVector(view, -dist);
    want.y += 0.1 * dist;
    const dir = this._dir.copy(want).sub(head);
    const len = dir.length();
    dir.divideScalar(len);
    const hit = this.world.raycast(head, dir, len + 0.1, this._rout);
    // stop 0.1 m short of the wall, never beyond the hit
    const arm = hit ? Math.min(len, Math.max(0.02, hit.distance - 0.1)) : len;
    if (arm < this.armLen) this.armLen = arm; else this.armLen += (arm - this.armLen) * Math.min(1, dt * 5);
    cam.position.copy(head).addScaledVector(dir, this.armLen);
    // Arm nearly gone (back against a wall): lift the camera over the bird so it is not buried in the wall
    if (this.armLen < this.P.armMin) {
      const lift = this.P.armMin - this.armLen;
      const uh = this.world.raycast(cam.position, this._up, lift + 0.1, this._rout);
      cam.position.y += uh ? Math.max(0, uh.distance - 0.1) : lift;
    }
    cam.lookAt(cam.position.x + view.x, cam.position.y + view.y, cam.position.z + view.z);
    this.stage.adaptNear(cam.position.y, this.armLen);
    if (this.bounds) { // D27: haze thickens toward the edge (smoothstep of the camera's distance to it)
      const t = clamp(1 - this.edgeDistOf(cam.position.x, cam.position.z) / CFG.bounds.fogBand, 0, 1);
      this.stage.setEdgeFog(t * t * (3 - 2 * t));
    }
    const fov = CFG.camFov + (this.mode === 'fly' ? clamp((this.speed - 9) * 0.6, 0, 5) : 0);
    if (Math.abs(cam.fov - fov) > 0.05) { cam.fov += (fov - cam.fov) * Math.min(1, dt * 4); cam.updateProjectionMatrix(); }
    this.pigeon.root.visible = this.armLen > this.P.hide;
  }
}
