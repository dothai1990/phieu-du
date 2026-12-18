// Bird controller: fly / walk state machine, collision response, spring-arm camera.
import * as THREE from 'three';
import { CFG } from './config.js';

const OFF = 0.22; // sphere centre above the feet
const MIN_ARM = 0.4; // below this the camera is lifted instead of pushed into the wall
const { clamp } = THREE.MathUtils;
const wrapPI = (a) => { while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return a; };

export class Player {
  constructor({ world, stage, pigeon, input }) {
    this.world = world; this.stage = stage; this.pigeon = pigeon; this.input = input;
    this.pos = new THREE.Vector3();
    this.mode = 'fly';
    this.yaw = 0; this.roll = 0; this.pitchVis = 0;
    this.speed = 0; this.vy = 0;
    this.camYaw = 0; this.aimPitch = -0.12; this.camDist = CFG.camDistDefault;
    this.armLen = this.camDist;
    this.focus = new THREE.Vector3();
    this.cooldown = 0; this.landTimer = 0; this.flapHold = 0;
    this.contact = { normals: [], up: null, upY: 0 };
    this.walkSpeed = 0;
    this.events = []; // 'land' | 'takeoff' (for tests)
    this._c = new THREE.Vector3();
    this._f = new THREE.Vector3();
    this._d = new THREE.Vector3();
    this._head = new THREE.Vector3();
    this._view = new THREE.Vector3();
    this._want = new THREE.Vector3();
    this._dir = new THREE.Vector3();
    this._up = new THREE.Vector3(0, 1, 0);
    this._rout = { normal: new THREE.Vector3() };
    stage.scene.add(pigeon.root);
  }

  spawn({ x, y, z, yaw = 0 }, mode = 'fly') {
    this.pos.set(x, y, z);
    this.yaw = this.camYaw = yaw;
    this.mode = mode;
    this.speed = mode === 'fly' ? CFG.fly.cruise : 0;
    this.vy = 0; this.roll = 0; this.pitchVis = 0; this.walkSpeed = 0;
    this.cooldown = 0.3;
    this.focus.copy(this.pos);
    this.pigeon.set(mode === 'fly' ? 'Glide' : 'Idle', 0);
    this._applyVisual();
  }

  get altitude() {
    return this.pos.y;
  }

  update(dt) {
    const I = this.input;
    const { dx, dy, wheel } = I.consume();
    this.camYaw -= dx * CFG.mouseSens;
    this.aimPitch = clamp(this.aimPitch - dy * CFG.mouseSens, -1.2, 1.35);
    this.camDist = clamp(this.camDist * Math.exp(wheel * 0.0012), CFG.camDistMin, CFG.camDistMax);
    const turn = (I.down('KeyA', 'ArrowLeft') ? 1 : 0) - (I.down('KeyD', 'ArrowRight') ? 1 : 0);
    this.camYaw += turn * 1.9 * dt;
    this.camYaw = wrapPI(this.camYaw);

    this.cooldown = Math.max(0, this.cooldown - dt);
    this.landTimer = Math.max(0, this.landTimer - dt);
    this.flapHold = Math.max(0, this.flapHold - dt);
    this.keyW = I.down('KeyW', 'ArrowUp');
    this.keyS = I.down('KeyS', 'ArrowDown');
    this.keyUp = I.down('Space');
    this.keyDown = I.down('ShiftLeft', 'ShiftRight');

    if (this.mode === 'fly') this._fly(dt); else this._walk(dt);
    if (this.pos.y < -8) this.spawn(CFG.spawn); // fell out of the world
    this._applyVisual();
    this.pigeon.update(dt, this.walkSpeed);
  }

  _fly(dt) {
    const f = CFG.fly;
    const yawRate = clamp(wrapPI(this.camYaw - this.yaw) * 4, -f.turnRate, f.turnRate);
    this.yaw += yawRate * dt;
    this.roll += (clamp(yawRate * 0.3, -0.65, 0.65) - this.roll) * Math.min(1, dt * 4);

    let target = this.keyW ? f.fast : this.keyS ? f.slow : f.cruise;
    if (this.keyDown) target = Math.max(target, f.cruise + 3);
    this.speed += (target - this.speed) * Math.min(1, dt * (target > this.speed ? 1.1 : 1.8));

    const pitchClimb = Math.sin(clamp(this.aimPitch, -0.85, 0.85)) * this.speed * 0.75;
    let vyT = pitchClimb - f.sink;
    if (this.keyUp) vyT += f.flapLift;
    if (this.keyDown) vyT -= f.dive;
    if (vyT > 0 && this.pos.y > CFG.maxAlt - 12) vyT *= clamp((CFG.maxAlt - this.pos.y) / 12, 0, 1);
    this.vy += (vyT - this.vy) * Math.min(1, dt * 2.2);

    if (this.keyUp || (this.keyW && this.speed > 12) || this.vy > 1.2) this.flapHold = 0.35;
    this.pigeon.set(this.flapHold > 0 ? 'Flap' : 'Glide');

    const world = this.world;
    const fwd = this._f.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    const n = Math.max(1, Math.ceil((Math.hypot(this.speed, this.vy) * dt) / 0.12));
    const h = dt / n;
    for (let k = 0; k < n; k++) {
      this.pos.addScaledVector(fwd, this.speed * h);
      this.pos.y += this.vy * h;
      // Lake surface: skim, never sink. Checked every sub-step so a fast dive cannot skip the window.
      if (this.pos.y < world.waterY + 0.1 && world.overWater(this.pos.x, this.pos.z)) {
        this.pos.y = world.waterY + 0.1; this.vy = Math.max(this.vy, 0);
      }
      if (this._collideFly(fwd)) break;
    }
    if (this.pos.y > CFG.maxAlt) { this.pos.y = CFG.maxAlt; this.vy = Math.min(this.vy, 0); }
    const pv = clamp(Math.atan2(this.vy, Math.max(this.speed, 1)) * 0.8, -0.7, 0.7);
    this.pitchVis += (pv - this.pitchVis) * Math.min(1, dt * 5);
  }

  // returns true when the bird landed (stop sub-stepping)
  _collideFly(fwd) {
    const c = this._c.copy(this.pos); c.y += OFF;
    const hit = this.world.collideSphere(c, CFG.birdRadius, this.contact);
    if (!hit.normals.length) return false;
    this.pos.copy(c); this.pos.y -= OFF;
    if (hit.up && hit.upY > 0.55 && this.vy <= 1.2 && this.cooldown <= 0) { this._land(); return true; }
    const v = this._d.set(fwd.x * this.speed, this.vy, fwd.z * this.speed);
    for (const nn of hit.normals) {
      const vn = v.dot(nn);
      if (vn < 0) v.addScaledVector(nn, -vn);
    }
    this.speed = Math.max(0, v.x * fwd.x + v.z * fwd.z);
    this.vy = v.y;
    return false;
  }

  _land() {
    this.mode = 'walk';
    this.events.push('land');
    this.vy = 0;
    this.walkSpeed = Math.min(this.speed, 2) * 0.3;
    this.speed = 0; this.roll = 0; this.pitchVis = 0;
    this.landTimer = 0.5;
    this.pigeon.set('Land', 0.1);
  }

  _takeoff() {
    this.mode = 'fly';
    this.events.push('takeoff');
    this.vy = 4.5;
    this.speed = 5;
    this.cooldown = 0.5;
    this.flapHold = 0.6;
    this.pos.y += 0.05;
    this.pigeon.set('Flap', 0.1);
  }

  _walk(dt) {
    const w = CFG.walk;
    if (this.keyUp && this.cooldown <= 0) { this._takeoff(); return; }
    this.yaw += clamp(wrapPI(this.camYaw - this.yaw) * 10, -w.turnRate, w.turnRate) * dt;
    const t = this.keyW ? w.speed : this.keyS ? -w.back : 0;
    this.walkSpeed += (t - this.walkSpeed) * Math.min(1, dt * 8);
    this.roll *= 0.8; this.pitchVis *= 0.8;

    const fwd = this._f.set(-Math.sin(this.yaw), 0, -Math.cos(this.yaw));
    const ox = this.pos.x, oz = this.pos.z;
    const steps = Math.max(1, Math.ceil(Math.abs(this.walkSpeed * dt) / 0.1));
    for (let k = 0; k < steps; k++) {
      let nx = this.pos.x + fwd.x * this.walkSpeed * dt / steps;
      let nz = this.pos.z + fwd.z * this.walkSpeed * dt / steps;
      const c = this._c.set(nx, this.pos.y + 0.45, nz);
      this.world.collideSphere(c, 0.22, this.contact);
      nx = c.x; nz = c.z;
      const g = this.world.groundBelow(nx, this.pos.y, nz, 0.45, 1.0, 0.08); // 5 rays: planks have gaps
      if (!g) { this._fall(); return; }
      if (g.water || g.y - this.pos.y > 0.3) { this.walkSpeed = 0; break; } // lake edge or too high a step
      this.pos.x = nx; this.pos.z = nz;
      this.pos.y += (g.y - this.pos.y) * Math.min(1, dt * 20);
    }
    if (this.landTimer > 0) this.pigeon.set('Land', 0.1);
    else this.pigeon.set(Math.abs(this.walkSpeed) > 0.15 ? 'Walk' : 'Idle');
    this.moved = Math.hypot(this.pos.x - ox, this.pos.z - oz);
  }

  _fall() {
    this.mode = 'fly';
    this.speed = 1.5; this.vy = -0.5; this.cooldown = 0.2;
    this.pigeon.set('Flap', 0.1);
  }

  _applyVisual() {
    const r = this.pigeon.root;
    r.position.copy(this.pos);
    r.rotation.set(this.pitchVis, this.yaw, this.roll, 'YXZ');
  }

  // Spring-arm chase camera. Pulls in at once when blocked, eases back out.
  updateCamera(dt) {
    const cam = this.stage.camera;
    const head = this._head.copy(this.pos); head.y += 0.22;
    this.focus.lerp(head, 1 - Math.exp(-dt * 18));
    const cp = Math.cos(this.aimPitch);
    const view = this._view.set(-Math.sin(this.camYaw) * cp, Math.sin(this.aimPitch), -Math.cos(this.camYaw) * cp);
    const dist = this.camDist * (1 + (this.mode === 'fly' ? this.speed / 40 : 0));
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
    if (this.armLen < MIN_ARM) {
      const lift = MIN_ARM - this.armLen;
      const uh = this.world.raycast(cam.position, this._up, lift + 0.1, this._rout);
      cam.position.y += uh ? Math.max(0, uh.distance - 0.1) : lift;
    }
    cam.lookAt(cam.position.x + view.x, cam.position.y + view.y, cam.position.z + view.z);
    this.stage.adaptNear(cam.position.y, this.armLen);
    const fov = CFG.camFov + (this.mode === 'fly' ? clamp((this.speed - 9) * 0.5, 0, 5) : 0);
    if (Math.abs(cam.fov - fov) > 0.05) { cam.fov += (fov - cam.fov) * Math.min(1, dt * 4); cam.updateProjectionMatrix(); }
    this.pigeon.root.visible = this.armLen > 0.45;
  }
}
