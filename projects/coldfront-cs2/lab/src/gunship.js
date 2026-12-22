// gunship.js: the orbiting gunship probe G1-G7 (CONTRACT.md section 4.6). The hull's place is a function of game time: nothing can stick.
// Gunner camera (CONTROLLED_POSITION, un-parented, moved each tick) from cs2mapping projects/monsoon-cs2/src/30_heli.js (639067b9).
// AI-generated (Claude) for skink52. Simulated only: nothing here has been seen in CS2.
const Gunship = (() => {
  const G = YARD.gunship, D2R = Math.PI / 180, BANK = 8, CAM_DOWN = 80, POOL = 8;
  // full damage inside r0, `min` at r1. delay = seconds from trigger to burst, promised to the player
  const GUNS = [
    { name: "25mm", rate: 0.125, burst: 1, gap: 0, delay: 0.5, r0: 40, r1: 90, max: 45, min: 0 },
    { name: "40mm", rate: 4, burst: 4, gap: 0.6, delay: 1.4, r0: 80, r1: 200, max: 90, min: 0 },
    { name: "105mm", rate: 10, burst: 1, gap: 0, delay: 1.9, r0: 160, r1: 380, max: 130, min: 0 },
  ];
  let alt = false, t0 = 0, pose = null, camEye = null, gun = 0, shellI = 0, sent;
  const flying = [], queue = [], log = [];
  const P = () => (alt ? G.alt : G);

  function at(t) {
    const g = P(), a = (g.speed / g.radius) * t, x = G.center[0] + g.radius * Math.cos(a), y = G.center[1] + g.radius * Math.sin(a);
    // counter-clockwise: the nose points 90 deg left of the radius and the left wing is down (Source roll + = right side down)
    return { pos: labV(x, y, g.height), yaw: labWrap(a / D2R + 90), roll: -BANK };
  }
  function tick(now) {
    const p = at(now - t0), hull = labFind("gs_hull"), cam = labFind("gs_cam"), dolly = labFind("gs_dolly");
    pose = p; camEye = labV(p.pos.x, p.pos.y, p.pos.z - CAM_DOWN);
    const a = ApplyA.nearAngles({ pitch: 0, yaw: p.yaw, roll: p.roll }, sent); sent = a;
    if (hull) hull.Move({ position: p.pos, angles: a });
    if (cam) cam.Move({ position: camEye });
    if (dolly) dolly.Move({ position: camEye });
    for (let i = queue.length - 1; i >= 0; i--) if (now >= queue[i].at) { const q = queue.splice(i, 1)[0]; launch(q.gun, q.from ? q.from() : q.end, q.by, now, q.end); }
    for (let i = flying.length - 1; i >= 0; i--) {
      const s = flying[i], k = (now - s.at) / s.delay, live = labAlive(s.prop), is = live ? s.prop.GetAbsOrigin() : null;
      // the ball as the engine has it against the last places it was sent to: it may be a tick behind, not off the line
      if (is && s.sent.length > 2) s.gap = Math.max(s.gap, Math.min(...s.sent.slice(-3).map((q) => labDist(is, q))));
      if (k >= 1 - 1e-6) {
        flying.splice(i, 1);
        const hits = Seats.boom(s.to, s.g.r0, s.g.r1, s.g.max, s.g.min, s.by);
        log.push({ gun: s.g.name, to: s.to, due: s.at + s.delay, now, hits, seen: is, gap: s.gap, step: labDist(s.from, s.to) / s.delay * labDt(), wait: waitAt(s.n) }); if (log.length > 40) log.shift();
        if (live) { try { s.prop.Teleport({ position: waitAt(s.n) }); } catch (e) {} }
      } else if (live) { const q = labLerp(s.from, s.to, k); s.sent.push(q); if (s.sent.length > 4) s.sent.shift(); try { s.prop.Move({ position: q }); } catch (e) {} }
    }
  }
  /** one shell: the point it lands on is fixed now, the damage is worked out when it ARRIVES */
  function launch(gi, dirOrPoint, by, now, end) {
    const g = GUNS[gi], from = camEye, target = end || dirOrPoint;
    const tr = labLine(from, target, []), to = tr && tr.didHit ? tr.end : target;
    const n = 24 - (shellI++ % POOL), prop = labFind("shell_" + n);          // the last 8 of the pool; the tank gun counts from 1
    if (prop) { try { prop.Teleport({ position: from }); } catch (e) {} }
    const s = { g, n, prop, from, to, at: now, delay: g.delay, by, sent: [], gap: 0 };
    flying.push(s); return s;
  }
  function fire(gi, aim, by, now) {
    const g = GUNS[gi];
    launch(gi, aim, by, now);
    for (let i = 1; i < g.burst; i++) queue.push({ gun: gi, at: now + i * g.gap, end: aim, by });
  }
  let nextAt = [0, 0, 0];
  function keys(r, pawn, now) {
    let eye; try { eye = pawn.GetEyeAngles(); } catch (e) { return; }
    const f = TankCore.basis({ pitch: eye.pitch, yaw: eye.yaw, roll: 0 }).f, far = labAdd(camEye || labV(0, 0, 0), f, 12000);
    r.dir = f;
    const tr = labLine(camEye, far, []); r.aim = tr && tr.didHit ? tr.end : far;
    if (pawn.WasInputJustPressed(CSInputs.LOOK_AT_WEAPON)) { gun = (gun + 1) % GUNS.length; labSay("gun " + GUNS[gun].name); }
    if (pawn.IsInputPressed(CSInputs.ATTACK) && now >= nextAt[gun]) { nextAt[gun] = now + GUNS[gun].rate; fire(gun, r.aim, pawn, now); }
    try { Instance.DebugSphere({ center: r.aim, radius: GUNS[gun].r0, duration: 0.05, color: { r: 255, g: 255, b: 255 } }); } catch (e) {}
  }
  /** where a ball of the pool waits when it is not flying */
  const waitAt = (n) => labV(3600 + 16 * n, 2600, 8);
  const boothPos = (name) => { const b = YARD.points[name]; return labV(b[0], b[1], b[2] + 2); };

  // ---------------------------------------------------------------- the probes G1..G7. slot = who asked (undefined from the console)
  function movePawn(slot, pos) { const p = labPlayer(slot); if (p && Seats.isCrew(slot)) { p.pawn.Teleport({ position: pos, velocity: labV(0, 0, 0) }); return true; } return false; }
  function board(slot) {
    if (slot === undefined || !labPlayer(slot)) { labSay("this probe needs a player: type it in chat"); return false; }
    const r = Seats.rec(slot); if (r && r.gs) return true;
    return !!Seats.enter(slot, null, "gunship");
  }
  function look(slot, name) {
    if (!board(slot)) return false;
    movePawn(slot, boothPos(name === "thermal" ? "booth_thermal" : "booth_plain")); return true;
  }
  function glow(yes) { let n = 0; for (const p of labPlayers()) { try { if (yes) p.pawn.Glow({ r: 255, g: 255, b: 255 }); else p.pawn.Unglow(); n++; } catch (e) {} } return n; }
  function probe(n, args, slot) {
    const a = args[0] || "";
    if (n === 1) { setAlt(a === "alt"); if (board(slot)) labResult("G1", "view", { alt: alt ? 1 : 0, height: P().height, radius: P().radius }, "HUMAN"); return; }
    if (n === 2) {
      labCrowd("crowd_look", 20);
      if (!board(slot)) return;
      const c = YARD.points.home, where = a === "home" ? labV(c[0], c[1], 2) : a === "below" ? labV(YARD.points.crowd_look[0] - 200, YARD.points.crowd_look[1], 2) : boothPos("booth_plain");
      movePawn(slot, where);
      labResult("G2", "crowd", { pawn: a === "home" || a === "below" ? a : "booth", bots: labPlayers().filter((p) => p.bot).length, look: "2560,2816" }, "HUMAN"); return;
    }
    if (n === 3) { if (look(slot, a)) labResult("G3", "look", { look: a === "thermal" ? "thermal" : "plain" }, "HUMAN"); return; }
    if (n === 4) {
      if (!board(slot)) return;
      const f = labFind(a === "main" ? "fog_main" : "fog_gun"), p = labPlayer(slot);
      if (f && p) p.pawn.FireInput({ input: "SetFogController", value: f.GetEntityName(), activator: f, caller: f });
      labResult("G4", "fog", { fog: f ? f.GetEntityName() : "none" }, "HUMAN"); return;
    }
    if (n === 5) {
      if (!board(slot)) return;
      const r = Seats.rec(slot), x = Number(a) || 2600, d = labFind("gs_dolly");
      if (!r || !r.cam || !d) { labSay("no camera"); return; }
      if (a === "off") { Seats.setCamera(r, labPlayer(slot).pawn); labResult("G5", "dolly", { x: 0 }, "HUMAN"); return; }
      r.cam.SetFollowConfig({ followEntity: d, followOffset: labV(0, 0, 0), cameraOffset: labV(x, 0, 0), clipCameraOffset: false });
      r.cam.SetMode(CustomCameraMode.FOLLOW_POSITION); r.own = false;
      labResult("G5", "dolly", { x }, "HUMAN"); return;
    }
    if (n === 7) { const k = glow(a !== "off"); labResult("G7", "glow", { on: a !== "off" ? 1 : 0, bodies: k }, "HUMAN"); }
  }
  function setAlt(v) { alt = !!v; t0 = labNow(); sent = undefined; }
  return {
    GUNS, at, tick, fire, keys, probe, log, setAlt, glow,
    camPos: () => camEye || labV(G.center[0] + G.radius, G.center[1], G.height - CAM_DOWN), waitPos: () => boothPos("booth_plain"),
    lookYaw: () => labWrap((pose ? pose.yaw : 90) + 90), pose: () => pose, inAir: () => flying.length + queue.length,
    left(slot, pawn) { const f = labFind("fog_main"); if (f && labAlive(pawn)) { try { pawn.FireInput({ input: "SetFogController", value: "fog_main", activator: f, caller: f }); } catch (e) {} } },
    clear() { flying.length = 0; queue.length = 0; glow(false); },
  };
})();
