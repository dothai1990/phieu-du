// ?selftest=1 : headless checks of collision, landing, walking, takeoff, altitude cap, camera arm, lake, D26 controls (hover, strafe, steer, free look).
// Works on real assets (Bldg_*, Ground_*, ThapRua, CauTheHuc) and on the placeholder.
// Result goes to window.__selftest, document.title ("selftest:PASS|FAIL") and <pre id="selftest-out">.
import * as THREE from 'three';
import { CFG } from './config.js';
import { scanFlat, underName, nodePos } from './probe.js';
import { streamPrepare, streamChecks } from './streamtest.js';

const DT = 1 / 60;

export async function runSelfTest(app) {
  // game load time (navigation start -> app.ready, before any check). shot.mjs --selftest prints 'ready after' only when the WHOLE selftest is done (90-240 s), not the load.
  const loadMs = Math.round(performance.now()), t0Test = performance.now();
  const { world, player, input, stage } = app;
  const results = [];
  const check = (name, ok, info = '') => results.push({ name, ok: !!ok, info: String(info) });
  const run = (sec, until) => {
    const n = Math.round(sec / DT);
    for (let i = 0; i < n; i++) { player.update(DT); player.updateCamera(DT); if (until?.()) return i * DT; }
    return sec;
  };
  const keys = (...c) => { input.keys.clear(); c.forEach((k) => input.keys.add(k)); };
  const P = player.P; // D19: per-character numbers; every size/speed threshold below scales with them (pigeon values = the originals)
  const fk = P.fly.fwd / 14, sk = P.fly.strafe / 6, wk = P.walk.speed / 1.7;
  const lift = new THREE.Vector3(0, P.headH, 0);

  // Drop the bird straight down onto spot s; true when it ends up walking on it.
  const landAt = (s) => {
    player.spawn({ x: s.x, y: s.y + 3, z: s.z, yaw: 0 });
    player.cooldown = 0; player.events.length = 0;
    keys('ShiftLeft');
    let t = 0;
    for (let i = 0; i < 300 && player.mode !== 'walk'; i++) { player.speed = 0.3; player.update(DT); t += DT; }
    keys();
    const ok = player.mode === 'walk' && Math.abs(player.pos.y - s.y) < 0.4 && player.events.includes('land');
    return { ok, info: `${s.mesh?.name || '?'} at ${s.x.toFixed(0)},${s.z.toFixed(0)} top y=${s.y.toFixed(2)}, bird y=${player.pos.y.toFixed(2)} mode=${player.mode} t=${t.toFixed(1)}s` };
  };
  const notFound = (name, what) => check(name, false, `no ${what} found`);

  try {
    if (app.stream) await streamPrepare(app); // D18: load collision around the spawn so the checks below see a v1-like world
    check('character', !player.pigeon.isPlaceholder && ['Idle', 'Walk', 'Flap', 'Glide', 'Land'].every((k) => player.pigeon.actions[k]) && player.charId === (new URLSearchParams(location.search).get('char') || player.charId),
      `${player.charId} (${P.name}): model + 5 clips${player.pigeon.isPlaceholder ? ' MISSING (stand-in)' : ''}`);
    check('scene', world.items.length > 0, `${world.items.length} meshes, ${Math.round(world.stats.triangles)} triangles`);

    // 1. roof of a real building
    const roof = scanFlat(world, (h) => /^Bldg_/.test(h.mesh.name) && h.point.y > 5, { step: 12, flatR: 2.5, max: 1 })[0];
    if (roof) { const r = landAt(roof); check('lands-on-roof', r.ok, r.info); } else notFound('lands-on-roof', 'flat roof');

    // 2. walking on ground
    const gr = scanFlat(world, (h) => /^Ground_/.test(h.mesh.name) && h.point.y < 3, { step: 12, flatR: 5, max: 1 })[0] || null;
    let base = new THREE.Vector3(0, 20, 300);
    if (gr) {
      const r = landAt(gr);
      check('lands-on-ground', r.ok, r.info);
      keys('KeyW');
      const p0 = player.pos.clone();
      run(2);
      const g = world.groundBelow(player.pos.x, player.pos.y + 1, player.pos.z, 0, 3);
      check('walks-on-ground', player.mode === 'walk' && player.pos.distanceTo(p0) > 1.5 * wk && g && Math.abs(g.y - player.pos.y) < 0.5,
        `moved ${player.pos.distanceTo(p0).toFixed(2)} m, y=${player.pos.y.toFixed(2)} ground=${g ? g.y.toFixed(2) : 'none'}`);
      keys('Space');
      run(0.3);
      keys();
      const y0 = player.pos.y;
      let ymax = y0;
      for (let i = 0; i < 120; i++) { player.update(DT); ymax = Math.max(ymax, player.pos.y); }
      check('takes-off', player.mode === 'fly' && ymax > y0 + 0.5, `mode=${player.mode} peak +${(ymax - y0).toFixed(1)} m`);
      base = new THREE.Vector3(gr.x, gr.y + 2, gr.z);
    } else notFound('lands-on-ground', 'flat ground');

    // 3. wall of a building: bird flies at it, must stop; camera arm must pull in
    {
      let best = null;
      for (let a = 0; a < 72; a++) {
        const d = new THREE.Vector3(Math.sin(a * 0.0873), 0, -Math.cos(a * 0.0873));
        const h = world.raycast(base, d, 200);
        if (h && /^Bldg_/.test(h.mesh.name) && Math.abs(h.normal.y) < 0.3 && h.distance > 5 && (!best || h.distance < best.h.distance)) best = { h, d };
      }
      if (best) {
        const { h: wall, d } = best;
        const yaw = Math.atan2(-d.x, -d.z);
        player.spawn({ x: base.x, y: base.y, z: base.z, yaw }, 'fly');
        player.cooldown = 99;
        keys('KeyW');
        let crossed = 0, prev = player.pos.clone().add(lift);
        for (let i = 0; i < 60 * 12; i++) {
          player.update(DT);
          const cur = player.pos.clone().add(lift);
          if (world.segmentBlocked(prev, cur)) crossed++;
          prev = cur;
        }
        const travelled = player.pos.clone().sub(base).dot(d);
        check('wall-blocks-bird', crossed === 0 && travelled < wall.distance + 0.5,
          `${wall.mesh.name}: wall ${wall.distance.toFixed(1)} m, travelled ${travelled.toFixed(1)} m, crossings ${crossed}`);

        const stand = wall.point.clone().addScaledVector(d, -1.0);
        player.spawn({ x: stand.x, y: stand.y, z: stand.z, yaw: yaw + Math.PI }, 'fly');
        player.cooldown = 99; player.camYaw = yaw + Math.PI; player.aimPitch = 0; player.camDist = 6;
        keys();
        for (let i = 0; i < 40; i++) player.updateCamera(DT);
        const head = player.pos.clone().add(lift);
        const dist = stage.camera.position.distanceTo(head);
        check('camera-arm-pulls-in', dist < 3.5, `arm ${dist.toFixed(2)} m of 6 m`);
        check('camera-not-in-wall', !world.segmentBlocked(head, stage.camera.position), '');
        // back flat against the wall (bird 1.35 radii off it), looking level / down / up: camera must stay in free space
        const probeOut = { normals: [], up: null, upY: 0 };
        const bad = [];
        for (const pitch of [0, -0.6, 0.6, 1.2]) {
          const s2 = wall.point.clone().addScaledVector(d, -P.radius * 1.35);
          player.spawn({ x: s2.x, y: s2.y, z: s2.z, yaw: yaw + Math.PI }, 'fly');
          player.cooldown = 99; player.camYaw = yaw + Math.PI; player.aimPitch = pitch; player.camDist = 6;
          for (let i = 0; i < 40; i++) player.updateCamera(DT);
          const hd = player.pos.clone().add(lift);
          const cp = stage.camera.position.clone();
          const buried = world.collideSphere(cp.clone(), 0.04, probeOut).normals.length > 0;
          if (world.segmentBlocked(hd, cp) || buried) bad.push(`pitch ${pitch}: arm ${cp.distanceTo(hd).toFixed(2)}${buried ? ' buried' : ' crossed'}`);
        }
        check('camera-back-to-wall-free', bad.length === 0, bad.join('; ') || 'free at 4 pitches');
        player.aimPitch = -0.12;
        player.camDist = P.camDist;
      } else notFound('wall-blocks-bird', 'Bldg_ wall');
    }

    // 4. landmarks: islet of the tower, deck of the bridge
    {
      const c = nodePos(stage.scene, 'ThapRua');
      const spots = c ? scanFlat(world, (h) => underName(h.mesh, 'ThapRua'), { x0: c.x - 35, x1: c.x + 35, z0: c.z - 35, z1: c.z + 35, step: 1.5, flatR: 0.5, minNy: 0.9 }) : [];
      spots.sort((a, b) => a.y - b.y);
      if (spots[0]) { const r = landAt(spots[0]); check('lands-on-ThapRua-islet', r.ok, r.info); } else notFound('lands-on-ThapRua-islet', 'flat spot on ThapRua');
    }
    {
      const c = nodePos(stage.scene, 'CauTheHuc');
      const spots = c ? scanFlat(world, (h) => underName(h.mesh, 'CauTheHuc'), { x0: c.x - 30, x1: c.x + 30, z0: c.z - 12, z1: c.z + 12, step: 1, flatR: 1.0, flatTol: 0.2, minNy: 0.9 }) : [];
      spots.sort((a, b) => Math.hypot(a.x - c.x, a.z - c.z) - Math.hypot(b.x - c.x, b.z - c.z));
      if (spots[0]) {
        const r = landAt(spots[0]); check('lands-on-CauTheHuc-deck', r.ok, r.info);
        // walk 5 m along the planks (either direction): no falling, no stutter
        const s = spots[0];
        const tries = [Math.PI / 2, -Math.PI / 2].map((yaw) => {
          player.spawn({ x: s.x, y: s.y, z: s.z, yaw }, 'walk');
          player.cooldown = 0; keys('KeyW');
          let maxJump = 0, py = player.pos.y, minY = py, moved = 0;
          for (let i = 0; i < 60 * 6 && player.mode === 'walk' && moved < 5; i++) {
            player.update(DT); player.updateCamera(DT);
            maxJump = Math.max(maxJump, Math.abs(player.pos.y - py)); py = player.pos.y; minY = Math.min(minY, py);
            moved = Math.hypot(player.pos.x - s.x, player.pos.z - s.z);
          }
          keys();
          return { ok: player.mode === 'walk' && moved >= 5 && minY > s.y - 0.4 && maxJump < 0.15, info: `yaw ${(yaw * 57.3).toFixed(0)}: moved ${moved.toFixed(1)} m, mode=${player.mode}, min y ${minY.toFixed(2)} (deck ${s.y.toFixed(2)}), max step ${maxJump.toFixed(3)}` };
        });
        check('walks-5m-on-CauTheHuc-deck', tries.some((t) => t.ok), tries.map((t) => t.info).join(' | '));
      } else notFound('lands-on-CauTheHuc-deck', 'flat spot on CauTheHuc');
    }

    // 5. altitude cap along the lake axis
    player.spawn({ x: 0, y: 140, z: 250, yaw: 0 }, 'fly');
    player.cooldown = 99;
    keys('Space');
    run(25);
    keys();
    check('altitude-cap', player.pos.y <= CFG.maxAlt + 0.01 && player.pos.y > 100, `y=${player.pos.y.toFixed(1)}`);

    // 5b. grass blades: grow near a lawn, and sit on the surface the bird would stand on (none buried under a path / plinth)
    if (app.grass?.enabled) {
      const g = app.grass, cam = stage.camera;
      cam.position.set(105, 2, -40); g.setQuality(stage.quality); g.prime(cam);
      const iPos = []; for (const L of g.layers) for (const c of L.chunks.values()) if (c.mesh) iPos.push(c.mesh.geometry.attributes.iPos);
      const total = iPos.reduce((n, a) => n + a.count, 0);
      let bad = 0, n = 0;
      for (let k = 0; k < 600 && total; k++) {
        const a = iPos[k % iPos.length], i = Math.floor(((k * 2654435761) % 4294967296) / 4294967296 * a.count);
        const x = a.getX(i), y = a.getY(i), z = a.getZ(i);
        const h = world.groundBelow(x, y + 1.5, z, 0, 4);
        if (!h || h.water) continue;
        n++;
        if (h.y > y + 0.05) bad++; // something walkable above the blade foot: it would poke through a path or plinth
      }
      check('grass-on-lawn', total > 500 && n > 50 && bad / Math.max(1, n) < 0.02, `${total} blades near the lawn, ${bad}/${n} sampled under a path`);
      cam.position.set(0, 60, 330);
    }

    // 6. the bird never sinks below the lake
    if (world.water) {
      player.spawn({ x: 0, y: 2, z: 0, yaw: 0 }, 'fly');
      player.cooldown = 99; player.speed = 3.5;
      keys('KeyS', 'ShiftLeft');
      run(4);
      keys();
      check('lake-surface-holds', player.pos.y >= CFG.lakeY - 0.01 && player.mode === 'fly', `y=${player.pos.y.toFixed(2)} mode=${player.mode}`);
    }
    // 7. fast dive into the lake (vy about -17 m/s, long 50 ms frames) at both qualities: stays on the surface
    if (world.water) {
      const q0 = stage.quality;
      for (const q of ['low', 'high']) {
        stage.setQuality(q);
        player.spawn({ x: 0, y: 60, z: 20, yaw: 0 }, 'fly');
        player.cooldown = 99; player.speed = 17; player.aimPitch = -0.85;
        keys('KeyW', 'ShiftLeft');
        let minY = Infinity, maxVy = 0, reset = false;
        for (let i = 0; i < 20 * 6; i++) {
          player.update(0.05);
          minY = Math.min(minY, player.pos.y); maxVy = Math.min(maxVy, player.vy);
          if (Math.abs(player.pos.z - CFG.spawn.z) < 5 && Math.abs(player.pos.y - CFG.spawn.y) < 5) reset = true;
        }
        keys();
        check(`lake-dive-${q}`, minY >= world.waterY + 0.09 && player.mode === 'fly' && !reset && maxVy < -12 * fk,
          `min y ${minY.toFixed(2)} (water ${world.waterY.toFixed(2)}), peak descent ${maxVy.toFixed(1)} m/s, mode=${player.mode}, reset=${reset}`);
      }
      stage.setQuality(q0);
      player.aimPitch = -0.12;
    }
    // 8. D26 controls: no input = hover in place; A/D strafe without turning; mouse steers; left button = free look
    {
      const open = { x: 0, y: 45, z: 60 }; // over the lake: nothing to hit
      const hz = (a, b) => Math.hypot(a.x - b.x, a.z - b.z);
      // 8a. hover holds position (also from a standing start with no keys)
      player.spawn({ ...open, yaw: 0.7 }, 'fly'); player.cooldown = 99; keys();
      const p0 = player.pos.clone();
      run(3);
      check('hover-holds-position', player.mode === 'fly' && player.pos.distanceTo(p0) < 0.2 && player.pigeon.state === 'Flap' && player.speed === 0,
        `drift ${player.pos.distanceTo(p0).toFixed(3)} m in 3 s, anim ${player.pigeon.state}`);
      // 8b. flying at speed then releasing the keys: gentle stop, altitude held
      player.speed = 12; player.strafe = 4; const y1 = player.pos.y;
      const d0 = player.pos.clone();
      run(1); const mid = Math.hypot(player.speed, player.strafe);
      run(5);
      check('decelerates-to-hover', mid > 2 && Math.hypot(player.speed, player.strafe) < 0.3 && Math.abs(player.pos.y - y1) < 0.3 && player.pos.distanceTo(d0) > 3,
        `after 1 s ${mid.toFixed(1)} m/s, after 6 s ${Math.hypot(player.speed, player.strafe).toFixed(2)} m/s, dy ${(player.pos.y - y1).toFixed(2)}`);
      // 8c. W forward, S backward (slower)
      const fw = (yaw) => new THREE.Vector3(-Math.sin(yaw), 0, -Math.cos(yaw));
      player.spawn({ ...open, yaw: 0.7 }, 'fly'); player.cooldown = 99; keys('KeyW'); run(2);
      const dW = player.pos.clone().sub(new THREE.Vector3(open.x, open.y, open.z)).dot(fw(0.7));
      player.spawn({ ...open, yaw: 0.7 }, 'fly'); player.cooldown = 99; keys('KeyS'); run(2);
      const dS = player.pos.clone().sub(new THREE.Vector3(open.x, open.y, open.z)).dot(fw(0.7));
      keys();
      check('w-forward-s-backward', dW > 5 * fk && dS < -0.5 && -dS < dW, `W ${dW.toFixed(1)} m, S ${dS.toFixed(1)} m in 2 s`);
      // 8d. A / D strafe sideways, heading unchanged, bank a little
      const sides = ['KeyD', 'KeyA'].map((k) => {
        player.spawn({ ...open, yaw: 0.7 }, 'fly'); player.cooldown = 99; keys(k);
        let maxRoll = 0;
        for (let i = 0; i < 120; i++) { player.update(DT); maxRoll = Math.max(maxRoll, Math.abs(player.roll)); }
        const d = player.pos.clone().sub(new THREE.Vector3(open.x, open.y, open.z));
        const rt = new THREE.Vector3(Math.cos(0.7), 0, -Math.sin(0.7));
        return { side: d.dot(rt), fwd: d.dot(fw(0.7)), yaw: player.yaw, roll: maxRoll };
      });
      keys();
      check('strafe-sideways-no-turn', sides[0].side > 3 * sk && sides[1].side < -3 * sk && sides.every((q) => Math.abs(q.fwd) < 0.3 && Math.abs(q.yaw - 0.7) < 0.01 && q.roll > 0.03),
        sides.map((q) => `side ${q.side.toFixed(1)} fwd ${q.fwd.toFixed(2)} yaw ${q.yaw.toFixed(3)} roll ${q.roll.toFixed(2)}`).join(' | '));
      // 8e. diagonal is not faster than straight
      player.spawn({ ...open, yaw: 0 }, 'fly'); player.cooldown = 99; keys('KeyW', 'KeyD'); run(6);
      const sp = Math.hypot(player.speed, player.strafe); keys();
      check('diagonal-normalised', sp <= P.fly.fwd + 0.1 && sp > 5 * fk, `speed ${sp.toFixed(1)} (straight max ${P.fly.fwd})`);
      // 8f. walking strafes too
      if (gr) {
        player.spawn({ x: gr.x, y: gr.y, z: gr.z, yaw: 0.7 }, 'walk'); player.cooldown = 0; keys('KeyD'); run(1.5); keys();
        const d = player.pos.clone().sub(new THREE.Vector3(gr.x, player.pos.y, gr.z));
        const side = d.x * Math.cos(0.7) - d.z * Math.sin(0.7);
        check('walk-strafes', player.mode === 'walk' && side > 0.8 * wk && Math.abs(player.yaw - 0.7) < 0.01, `side ${side.toFixed(2)} m, mode=${player.mode}, yaw ${player.yaw.toFixed(3)}`);
      }
      // 8g. mouse without button steers: aim and bird heading follow, no free-look offset
      player.spawn({ ...open, yaw: 0 }, 'fly'); player.cooldown = 99; keys();
      input.lookHeld = false; input.dx += -400; run(1.5);
      check('mouse-steers-bird', Math.abs(player.camYaw - 0.88) < 0.01 && Math.abs(player.yaw - player.camYaw) < 0.05 && player.camOffYaw === 0,
        `aim ${player.camYaw.toFixed(2)} heading ${player.yaw.toFixed(2)} offset ${player.camOffYaw}`);
      // 8h. left button held = free look: camera orbits, bird keeps heading + position; release eases back (no snap)
      player.spawn({ ...open, yaw: 0 }, 'fly'); player.cooldown = 99; keys();
      for (let i = 0; i < 40; i++) player.updateCamera(DT);
      input.lookHeld = true;
      for (let i = 0; i < 30; i++) { input.dx += 30; player.update(DT); player.updateCamera(DT); }
      const camDir = () => { const q = stage.camera.position; return Math.atan2(q.x - player.pos.x, q.z - player.pos.z); };
      const angOff = () => { let a = camDir() - Math.atan2(-Math.sin(player.yaw), -Math.cos(player.yaw)) - Math.PI; while (a > Math.PI) a -= 2 * Math.PI; while (a < -Math.PI) a += 2 * Math.PI; return Math.abs(a); };
      const looked = angOff(), offL = Math.abs(player.camOffYaw);
      check('free-look-orbits', looked > 0.8 && Math.abs(player.yaw) < 0.01 && player.pos.distanceTo(new THREE.Vector3(open.x, open.y, open.z)) < 0.2 && player.freeLook,
        `camera ${looked.toFixed(2)} rad off behind, bird yaw ${player.yaw.toFixed(3)}`);
      input.lookHeld = false;
      player.update(DT); player.updateCamera(DT);
      const first = Math.abs(player.camOffYaw);
      run(0.3); const mid2 = Math.abs(player.camOffYaw);
      run(0.8); const end = Math.abs(player.camOffYaw);
      for (let i = 0; i < 30; i++) player.updateCamera(DT);
      check('free-look-release-returns-behind', first > offL * 0.9 && mid2 > 0.05 * offL && mid2 < offL * 0.8 && end < 0.005 && angOff() < 0.1,
        `offset ${offL.toFixed(2)} -> ${first.toFixed(2)} (1 frame) -> ${mid2.toFixed(2)} (0.3 s) -> ${end.toFixed(3)} (1.1 s), camera ${angOff().toFixed(3)} rad off behind`);
      input.lookHeld = false;
    }
    // 9. D27 flight boundary: fly/strafe/walk toward the edge never cross it, no jitter, hint flag
    {
      const B = player.bounds;
      if (!B) notFound('edge-fly-outward-stays-inside', 'bounds');
      else {
        const eps = 1e-6, inside = () => player.pos.x <= B.x1 + eps && player.pos.x >= B.x0 - eps && player.pos.z <= B.z1 + eps && player.pos.z >= B.z0 - eps;
        // 9a. full speed outward, each of the four edges, 10 s
        const dirs = [['E', -Math.PI / 2, B.x1 - 30, 0], ['W', Math.PI / 2, B.x0 + 30, 0], ['N', 0, 0, B.z0 + 30], ['S', Math.PI, 0, B.z1 - 30]];
        const outs = [];
        for (const [nm, yaw, x, z] of dirs) {
          player.spawn({ x: nm === 'E' || nm === 'W' ? x : -100, y: 110, z: nm === 'N' || nm === 'S' ? z : -100, yaw }, 'fly'); player.cooldown = 99;
          keys('KeyW');
          let bad = false, pressed = false;
          for (let i = 0; i < 600; i++) { player.update(DT); player.updateCamera(DT); if (!inside()) bad = true; if (player.edgePress) pressed = true; }
          outs.push({ nm, bad, pressed, d: player.edgeDistOf(player.pos.x, player.pos.z) });
        }
        keys();
        check('edge-fly-outward-stays-inside', outs.every((o) => !o.bad && o.d >= 0 && o.d < 15 && o.pressed), outs.map((o) => `${o.nm} edge dist ${o.d.toFixed(2)} m pressed=${o.pressed}`).join(' | '));
        // 9b. along the edge (W north) while pressing outward (D east) and with S+A: smooth, no jitter
        player.spawn({ x: B.x1 - 4, y: 110, z: 200, yaw: 0 }, 'fly'); player.cooldown = 99;
        keys('KeyW', 'KeyD');
        run(4);
        const xs = [], z0 = player.pos.z;
        for (let i = 0; i < 180; i++) { player.update(DT); player.updateCamera(DT); xs.push(player.pos.x); }
        let d2 = 0; for (let i = 2; i < xs.length; i++) d2 = Math.max(d2, Math.abs(xs[i] - 2 * xs[i - 1] + xs[i - 2]));
        const rng = Math.max(...xs) - Math.min(...xs);
        check('edge-strafe-no-jitter', inside() && d2 < 0.02 && rng < 1 && z0 - player.pos.z > 10, `x range ${rng.toFixed(3)} m, max 2nd diff ${d2.toFixed(4)} m, advanced ${(z0 - player.pos.z).toFixed(1)} m along the edge`);
        keys();
        // 9c. hint flag off in the middle, fog factor grows toward the edge
        player.spawn({ x: 0, y: 110, z: 0, yaw: 0 }, 'fly'); keys(); run(1);
        check('edge-no-hint-inside', !player.edgePress && player.edgeDistOf(0, 0) > 100, `edge dist ${player.edgeDistOf(0, 0).toFixed(0)} m`);
        // 9d. walk outward stops at the edge
        let g = null;
        for (let z = B.z0 + 40; z < B.z1 - 40 && !g; z += 20) {
          const h = world.groundBelow(B.x1 - 8, 60, z, 0.45, 80, 0.08);
          if (h && !h.water && h.y < 3 && h.y > -0.3) g = { x: B.x1 - 8, y: h.y, z };
        }
        if (!g) notFound('edge-walk-outward-stops', 'ground near the east edge');
        else {
          player.spawn({ x: g.x, y: g.y, z: g.z, yaw: -Math.PI / 2 }, 'walk'); player.cooldown = 99;
          keys('KeyW');
          let bad = false; run(0.2);
          for (let i = 0; i < 900; i++) { player.update(DT); if (!inside()) bad = true; }
          keys();
          check('edge-walk-outward-stops', !bad && inside() && player.mode === 'walk' && player.edgeDistOf(player.pos.x, player.pos.z) < 6 / wk, `edge dist ${player.edgeDistOf(player.pos.x, player.pos.z).toFixed(2)} m mode=${player.mode} pressed=${player.edgePress}`);
        }
      }
    }
    // 10. NaN guard: a non-finite spawn height (lake / bridge spot with no ground to measure) or a poisoned state must not reach the camera
    {
      player.spawn({ x: 48, y: NaN, z: -221, yaw: 0 }, 'fly'); player.cooldown = 99; keys(); run(0.5);
      const okSpawn = [player.pos.x, player.pos.y, player.pos.z].every(Number.isFinite);
      player.spawn({ x: -21, y: 15, z: 165, yaw: 0 }, 'fly'); player.cooldown = 99; run(0.2);
      const keep = player.pos.clone(); player.pos.y = NaN; player.vy = NaN; run(0.2);
      const okRecover = [player.pos.x, player.pos.y, player.pos.z, stage.camera.position.y].every(Number.isFinite) && Math.abs(player.pos.x - keep.x) < 5 && Math.abs(player.pos.z - keep.z) < 5;
      check('nan-guard-keeps-finite', okSpawn && okRecover, `spawn y=NaN -> ${okSpawn ? 'default' : 'NaN'}, poisoned pos -> ${okRecover ? 'last valid' : 'still NaN'}`);
    }
    player.spawn(CFG.spawn);
    if (app.stream) await streamChecks(app, check); // D18: tile load / unload / teleport checks
  } catch (e) {
    check('exception', false, e?.stack || e);
  }
  keys();

  if ((window.__errors || []).length) results.push({ name: 'page-errors', ok: false, info: window.__errors.join(' | ') });
  const pass = results.every((r) => r.ok);
  window.__selftest = { pass, loadMs, testMs: Math.round(performance.now() - t0Test), results };
  const pre = document.createElement('pre');
  pre.id = 'selftest-out';
  pre.hidden = true;
  pre.textContent = JSON.stringify({ pass, results }, null, 1);
  document.body.appendChild(pre);
  document.title = `selftest:${pass ? 'PASS' : 'FAIL'}`;
  return window.__selftest;
}
