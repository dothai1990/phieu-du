// The player's bird (D19: any character glb; class name kept from the pigeon days): model with clips Idle/Walk/Flap/Glide/Land, or a primitive stand-in.
// init() can be called again to swap the character. Local frame of `root`: forward = -Z, feet at y = 0.
import * as THREE from 'three';

const CLIPS = ['Idle', 'Walk', 'Flap', 'Glide', 'Land'];

function clipKey(name) {
  // "Armature|Flap", "Flap.001", "flap" -> "Flap"
  const base = name.split('|').pop().replace(/[._ -]?\d+$/, '').toLowerCase();
  return CLIPS.find((c) => c.toLowerCase() === base) || null;
}

export class Pigeon {
  constructor() {
    this.root = new THREE.Group();
    this.root.name = 'Pigeon';
    this.state = 'Idle';
    this.mixer = null;
    this.actions = {};
    this.t = 0;
    this.isPlaceholder = true;
    this.speedHint = 1;
    this.walkRef = 1.2; // ground speed (m/s) at which the Walk clip plays at 1x
    this.flapRate = 1; // Flap clip speed
    this.holder = null;
  }

  _clear() {
    if (this.holder) {
      this.root.remove(this.holder);
      // no dispose: the gltf is cached by Characters and may be shown again
    }
    if (this.mixer) this.mixer.stopAllAction();
    if (this.body) { this.root.remove(this.body); this.body = null; }
    this.holder = null; this.mixer = null; this.actions = {}; this.current = null; this.state = 'Idle';
  }

  // gltf: result of GLTFLoader (or null for the stand-in). forward: '-z' (contract: bird faces -Z, origin at the feet) or '+z'.
  // opts: { walkRef, flapRate } from CFG.chars[id]
  init(gltf, forward = '-z', opts = {}) {
    this._clear();
    this.walkRef = opts.walkRef ?? 1.2; this.flapRate = opts.flapRate ?? 1;
    if (!gltf) { this.isPlaceholder = true; this._buildPlaceholder(); return this; }
    this.isPlaceholder = false;
    const model = gltf.scene;
    const holder = this.holder = new THREE.Group();
    holder.add(model);
    if (forward === '+z') holder.rotation.y = Math.PI;
    model.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(model);
    const size = box.getSize(new THREE.Vector3());
    const longest = Math.max(size.x, size.y, size.z);
    // Tolerate wrong units (e.g. cm): bring absurd sizes back to ~0.4 m (the largest character is 2.2 m wide)
    if (longest > 4 || longest < 0.02) model.scale.multiplyScalar(0.4 / longest);
    model.updateMatrixWorld(true);
    const b2 = new THREE.Box3().setFromObject(model);
    model.position.y -= b2.min.y; // feet on the ground
    model.position.x -= (b2.min.x + b2.max.x) / 2;
    model.position.z -= (b2.min.z + b2.max.z) / 2;
    model.traverse((o) => {
      if (o.isMesh) { o.castShadow = true; o.receiveShadow = false; o.frustumCulled = false; }
    });
    this.root.add(holder);
    this.mixer = new THREE.AnimationMixer(model);
    for (const clip of gltf.animations || []) {
      const k = clipKey(clip.name);
      if (k && !this.actions[k]) this.actions[k] = this.mixer.clipAction(clip);
    }
    if (this.actions.Land) { this.actions.Land.setLoop(THREE.LoopOnce, 1); this.actions.Land.clampWhenFinished = true; }
    this.current = null;
    this.set('Idle', 0);
    return this;
  }

  _buildPlaceholder() {
    const grey = new THREE.MeshStandardMaterial({ color: 0x8b909c, roughness: 0.9 });
    const dark = new THREE.MeshStandardMaterial({ color: 0x4d5260, roughness: 0.9 });
    const neck = new THREE.MeshStandardMaterial({ color: 0x3f6f6a, roughness: 0.6, metalness: 0.2 });
    const pink = new THREE.MeshStandardMaterial({ color: 0xc46e6e, roughness: 0.9 });
    const body = new THREE.Group();
    this.body = body;
    const torso = new THREE.Mesh(new THREE.SphereGeometry(0.1, 12, 8), grey);
    torso.scale.set(0.9, 0.85, 1.6); torso.position.set(0, 0.17, 0);
    const chest = new THREE.Mesh(new THREE.SphereGeometry(0.075, 10, 8), neck);
    chest.position.set(0, 0.2, -0.1);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.045, 10, 8), grey);
    head.position.set(0, 0.29, -0.17);
    const beak = new THREE.Mesh(new THREE.ConeGeometry(0.015, 0.05, 6), dark);
    beak.rotation.x = -Math.PI / 2; beak.position.set(0, 0.285, -0.225);
    const tail = new THREE.Mesh(new THREE.BoxGeometry(0.09, 0.012, 0.14), dark);
    tail.position.set(0, 0.17, 0.2); tail.rotation.x = -0.15;
    body.add(torso, chest, head, beak, tail);
    this.wings = [];
    for (const side of [-1, 1]) {
      const pivot = new THREE.Group();
      pivot.position.set(side * 0.06, 0.2, -0.03);
      const w = new THREE.Mesh(new THREE.BoxGeometry(0.2, 0.008, 0.13), dark);
      w.position.x = side * 0.1;
      pivot.add(w);
      pivot.userData.side = side;
      body.add(pivot);
      this.wings.push(pivot);
    }
    this.legs = [];
    for (const side of [-1, 1]) {
      const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.006, 0.006, 0.09, 5), pink);
      leg.position.set(side * 0.03, 0.045, 0.0);
      body.add(leg);
      this.legs.push(leg);
    }
    body.traverse((o) => { if (o.isMesh) o.castShadow = true; });
    this.root.add(body);
  }

  set(name, fade = 0.2) {
    if (this.state === name && this.current) return;
    this.state = name;
    if (this.isPlaceholder) return;
    const fallback = { Glide: 'Flap', Land: 'Idle', Walk: 'Idle', Flap: 'Glide' };
    let a = this.actions[name] || this.actions[fallback[name]] || this.actions.Idle || Object.values(this.actions)[0];
    if (!a || a === this.current) return;
    a.reset().fadeIn(fade).play();
    if (this.current) this.current.fadeOut(fade);
    this.current = a;
  }

  // speed hint scales walk/flap animation rate
  update(dt, speed = 0) {
    this.t += dt;
    if (this.mixer) {
      if (this.current && this.state === 'Walk') this.current.timeScale = THREE.MathUtils.clamp(speed / this.walkRef, 0.5, 2);
      else if (this.current) this.current.timeScale = this.state === 'Flap' ? this.flapRate : 1;
      this.mixer.update(dt);
      // Land finished -> go back to Idle
      if (this.state === 'Land' && this.current === this.actions.Land && this.current.time >= this.current.getClip().duration - 0.02) this.set('Idle', 0.15);
      return;
    }
    // Placeholder animation: theta > 0 lifts the wing tip; folded wings are short and low
    const t = this.t;
    let theta = 0, fold = 1, bob = 0, legs = 0;
    switch (this.state) {
      case 'Flap': theta = Math.sin(t * 22) * 0.9 + 0.1; fold = 0; break;
      case 'Glide': theta = 0.12; fold = 0; break;
      case 'Land': theta = Math.sin(t * 14) * 0.6 + 0.5; fold = 0.2; break;
      case 'Walk': theta = -0.15; bob = Math.abs(Math.sin(t * 9)) * 0.012; legs = Math.sin(t * 9); break;
      default: theta = -0.15;
    }
    for (const w of this.wings) {
      w.rotation.z = w.userData.side * theta;
      w.scale.x = 1 - fold * 0.55;
    }
    this.legs[0].rotation.x = legs * 0.6;
    this.legs[1].rotation.x = -legs * 0.6;
    this.body.position.y = bob;
  }
}
