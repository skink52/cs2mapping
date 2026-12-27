// Humans at the vehicles for the match tests, the bench and the balance sim: who walks to a tank, a rack or an anti-air gun, and what his keys and
// eyes do there. They use the script only through keys, eyes and places (the way through the streets is asked from the tank bots' own road net).
//   const s = await makeSim({ ...; onTick: crews.tick }); crews.bind(s)
// skill: 1 = as below; the errors are divided by it. Their aim is an assumption, not a measurement. AI-generated (Claude) for skink52. "Simulated".
import { KEY } from "./engine.mjs";
const DEG = 180 / Math.PI, T = 2, wrap = (a) => ((a + 540) % 360 + 360) % 360 - 180;
export function makeCrews(o = {}) {
  /** @type {any} */ let s = null, D = null; const skill = o.skill || 1, err = new Map(), jobs = new Map(), n = { drivers: 0, tubes: 0, aa: 0 }, rnd = () => Math.random(), g = () => (rnd() + rnd() + rnd() - 1.5) * 1.15;
  const alive = (c) => c && !c.gone && !c.bot && !c.ctrl && c.pawn.valid && c.pawn.hp > 0 && D.P(c.slot) && D.P(c.slot).deployed && !s.inLobby(c.slot);
  const d2 = (a, b) => Math.hypot(a.x - b.x, a.y - b.y), look = (p, from, to, off) => { const dx = to.x - from.x, dy = to.y - from.y; p.eye = { pitch: Math.max(-89, Math.min(89, -Math.atan2(to.z - from.z, Math.hypot(dx, dy)) * DEG + off.p)), yaw: wrap(Math.atan2(dy, dx) * DEG + off.y), roll: 0 }; };
  // a miss in degrees that wanders, a new one about every `every` s
  function miss(slot, deg, every) { let e = err.get(slot); if (!e) err.set(slot, e = { y: 0, p: 0, ty: 0, tp: 0, at: 0 }); if (s.time > e.at) { e.at = s.time + every * (0.6 + rnd() * 0.8); e.ty = g() * deg / skill; e.tp = g() * deg / skill; } e.y += (e.ty - e.y) * 0.05; e.p += (e.tp - e.p) * 0.05; return e; }
  const foes = (team) => s.ctls.filter((q) => q && !q.gone && q.team !== team && q.pawn.valid && q.pawn.hp > 0 && q.pawn.scale > 0.5 && !s.inLobby(q.slot) && q.pawn.mt !== 0);
  const near = (list, at, max) => { let b = null, bd = max; for (const q of list) { const d = d2(q.pawn.pos, at); if (d < bd) { bd = d; b = q; } } return b; };
  const every = (c, k) => (s.tick + c.slot * 5) % k === 0;
  function driver(c, p, v) {
    const i = D.tkAiDrive(v, D.P(c.slot), 1 / 64), A = v.data.ai || {}; p.keys = (i.fwd > 0.3 && (i.fwd > 0.8 || s.tick % 4 < 3) ? KEY.FORWARD : i.fwd < -0.3 ? KEY.BACK : 0) | (Math.abs(i.turn) > 0.95 || (Math.abs(i.turn) > 0.08 && s.tick % 8 < Math.abs(i.turn) * 8) ? i.turn > 0 ? KEY.LEFT : KEY.RIGHT : 0);
    const q = v.pose.pos, a = A.aim; if (a) { const yaw = Math.atan2(a.y - q.y, a.x - q.x), cam = { x: q.x - Math.cos(yaw) * 420, y: q.y - Math.sin(yaw) * 420, z: q.z + 230 }; look(p, cam, a, miss(c.slot, 0.8, 2)); } if (A.fire && s.time - (A.since || 0) > 1.2) p.keys |= KEY.ATTACK;
  }
  function gunner(c, p, v) { const q = v.pose.pos; if (every(c, 24)) { const f = near(foes(c.team), q, 1800); c.tgt = f && s.see(q, f.pawn.pos) ? f : null; } const f = c.tgt; if (f && !f.gone && f.pawn.valid && f.pawn.hp > 0) { look(p, { x: q.x, y: q.y, z: q.z + 130 }, { x: f.pawn.pos.x, y: f.pawn.pos.y, z: f.pawn.pos.z + 40 }, miss(c.slot, 1.6, 0.8)); if (s.tick % 128 < 80) p.keys |= KEY.ATTACK; } else p.eye.yaw = wrap(p.eye.yaw + 0.4); }
  function aagun(c, p, m) {
    const L = D.gsNow && D.gsNow.team !== c.team ? D.aaLead(m.pivot) : null; if (!L) { if (every(c, 64) && !(D.gsNow && D.gsNow.team !== c.team)) p.keys |= KEY.USE; return; }
    look(p, m.pivot, L.at, miss(c.slot, 4, 1)); if (s.tick % 160 < 110) p.keys |= KEY.ATTACK;
  }
  // the man in the gunship: the thickest group in his sector, the gun that suits it, flares when something comes
  function airman(c, p, v) {
    const e = p.cam.pos || v.pose.pos; if (every(c, 48)) { const F = foes(c.team).filter((f) => s.sky(f.pawn.pos)), aa = D.mounts.map((m) => m.slot >= 0 ? s.ctls[m.slot] : null).find((q) => q && q.team !== c.team && q.pawn.hp > 0); let b = null, bn = 0; for (const f of F.slice(0, 24)) { const k = F.filter((q) => d2(q.pawn.pos, f.pawn.pos) < 250).length + rnd() * 0.5; if (k > bn) { bn = k; b = f; } } if (aa && rnd() < 0.7) { b = aa; bn = rnd() * 4; } c.tgt = b;      // the guns that shoot at him come first, most of the time
      const G = D.GS, want = !G ? 0 : bn >= 3 && s.time >= G.ready105 ? 2 : bn >= 2 && G.clip > 0 && s.time >= G.load40 ? 1 : 0; if (G && G.gun !== want) p.keys |= [KEY.LEFT, KEY.BACK, KEY.RIGHT][want]; }
    const f = c.tgt; if (f && !f.gone && f.pawn.valid && f.pawn.hp > 0) { const t = [0.45, 1.25, 1.75][D.GS ? D.GS.gun : 0], w = f.pawn.vel; look(p, e, { x: f.pawn.pos.x + w.x * t, y: f.pawn.pos.y + w.y * t, z: f.pawn.pos.z }, miss(c.slot, 0.8, 0.9)); if (s.tick % 192 < 120) p.keys |= KEY.ATTACK; }
    if (D.PJ.list.some((q) => q.kind === "missile" && q.team !== c.team) && every(c, 32) && rnd() < 0.5) p.keys |= KEY.JUMP;
  }
  function seat(c, p) { const S = D.P(c.slot).seat; if (!S || (S.v && S.v.kind === "bike")) return; if (S.mount) aagun(c, p, S.mount); else if (S.v.kind === "gunship") airman(c, p, S.v); else if (S.i === 0) driver(c, p, S.v); else gunner(c, p, S.v); }
  // walk to a place and press E there
  function send(c, at, what, ok) { if (!c) return; jobs.set(c.slot, { at, what, ok, end: s.time + 40 }); n[what]++; }
  function pick(team, at, max, ok) { let b = null, bd = max; for (const c of s.ctls) if (alive(c) && c.team === team && !jobs.has(c.slot) && !D.P(c.slot).seat && !D.P(c.slot).held && (!ok || ok(c))) { const d = d2(c.pawn.pos, at); if (d < bd) { bd = d; b = c; } } return b; }
  function plan() {
    const busy = (what, at) => [...jobs.values()].some((j) => j.what === what && d2(j.at, at) < 10), G = D.gsNow;
    for (const v of D.tkAll) if (D.vehs.includes(v) && (v.state === "ready" || v.state === "live")) for (let k = 0; k < 2; k++) if (v.seats[k].slot < 0 && !busy("drivers", v.pose.pos) && (k === 0 || v.seats[0].slot >= 0) && Math.abs(v.data.S.v) < 30) send(pick(v.team, v.pose.pos, k ? 900 : 2600), v.pose.pos, "drivers", () => v.seats[k].slot < 0 && v.state !== "wreck");
    for (const team of [T, 5 - T]) {
      const air = G && G.team !== team; if (air) for (const m of D.mounts) if (m.slot < 0 && !busy("aa", m.pos)) send(pick(team, m.pos, 1600), m.pos, "aa", () => m.slot < 0 && D.gsNow);
      const tank = D.tkAll.some((v) => v.team !== team && v.state === "live"), men = s.ctls.filter((c) => c && !c.gone && c.team === team).length, few = Math.min(3, Math.ceil(men / 5)), want = (air ? few : 0) + (tank ? few : 0); let have = 0; for (const c of s.ctls) if (c && c.team === team && !c.gone && (D.P(c.slot).held || (jobs.get(c.slot) || {}).what === "tubes")) have++;
      if (have < want) for (const r of s.L.racks || []) if ((r.kind === "aa" ? air : tank) && (!r.side || r.side === (team === T ? "e" : "w")) && have < want && !busy("tubes", { x: r.at[0], y: r.at[1] })) { const f = r.flag && D.flags.find((q) => q.id === r.flag); if (f && f.owner !== team) continue; const c = pick(team, { x: r.at[0], y: r.at[1] }, 1200); if (c) { send(c, { x: r.at[0], y: r.at[1], z: r.at[2] }, "tubes", () => true); have++; } }
    }
  }
  // a man with a tube: at the gunship until it has a lock, at the nearest tank in reach
  function tube(c, p, h) {
    const e = { x: p.pos.x, y: p.pos.y, z: p.pos.z + 64 }, P = D.P(c.slot);
    if (h.kind === "aa") { const G = D.gsNow; if (!G || G.team === c.team) return; look(p, e, D.gsPose(s.time).pos, miss(c.slot, 2, 1)); if (P.ms && P.ms.state === "lock" && every(c, 16)) p.keys |= KEY.ATTACK; return; }
    let b = null, bd = 1500; for (const v of D.tkAll) if (v.team !== c.team && v.state === "live") { const d = d2(v.pose.pos, p.pos); if (d < bd) { bd = d; b = v; } }
    if (!b && c.slot % 3 && ++c.idleTube > 640) { c.idleTube = 0; const w = p.weapons.find((q) => q.n === h.cls || q === h.weapon) || p.active; if (w) { p.weapons = p.weapons.filter((q) => q !== w); if (p.active === w) p.active = p.weapons[0] || null; if (s.hooks.OnWeaponDrop) s.hooks.OnWeaponDrop({ weapon: w, dropper: p }); } return; }      // two of three put it away after 10 s without a tank: the rifle is worth more
    if (b) c.idleTube = 0;
    if (!b) { if (c.slot % 3) return; const f = c.drv.foe; if (f && !f.gone && f.pawn.valid && f.pawn.hp > 0) { look(p, e, { x: f.pawn.pos.x, y: f.pawn.pos.y, z: f.pawn.pos.z + 20 }, miss(c.slot, 6, 0.8)); if (every(c, 160)) p.keys |= KEY.ATTACK; } return; }      // no tank: some spend it on a man
    const t = bd / 2200, v = b.vel, to = { x: b.pose.pos.x + v.x * t, y: b.pose.pos.y + v.y * t, z: b.pose.pos.z + 50 + 30 * t * t }; if (every(c, 16)) c.sees = s.see(p.pos, b.pose.pos); look(p, e, to, miss(c.slot, 1.3, 1)); if (c.sees && every(c, 40)) p.keys |= KEY.ATTACK;
  }
  // every fourth man with nobody in sight shoots his rifle at the gunship
  function rifle(c, p) { const G = D.gsNow, w = p.active, d = c.drv; if (!G || G.team === c.team || c.slot % 4 !== 1 || d.foe || !w || !p.weapons.includes(w) || /knife|grenade|health|ump45|mp9|xm1014|sg556/.test(w.n)) return; look(p, { x: p.pos.x, y: p.pos.y, z: p.pos.z + 64 }, D.gsPose(s.time + 0.25).pos, miss(c.slot, 1.6, 1)); if (s.time > (d.shotAt || 0)) { d.shotAt = s.time + 0.12; if (w.clip <= 0) { if (w.reserve > 0) { const k = Math.min(30, w.reserve); w.reserve -= k; w.clip = k; d.shotAt = s.time + 2.5; } } else { w.clip--; if (s.hooks.OnGunFire) s.hooks.OnGunFire({ weapon: w }); } } }
  function tick() {
    if (!D || o.off) return; if (s.tick % 64 === 9) plan();
    for (const c of s.ctls) {
      if (!alive(c)) { if (c) jobs.delete(c.slot); continue; } const p = c.pawn, P = D.P(c.slot); if (!c.seatDrive) c.seatDrive = seat; if (!P.held) c.idleTube = 0; if (P.seat) { jobs.delete(c.slot); continue; }
      const j = jobs.get(c.slot);
      if (j) { if (s.time > j.end || !j.ok() || P.held) { jobs.delete(c.slot); c.drv.goalAt = 0; } else { c.drv.goal = { x: j.at.x, y: j.at.y }; c.drv.goalAt = s.time + 5; if (d2(p.pos, j.at) < (j.what === "drivers" ? 165 : 80)) { p.vel.x = 0; p.vel.y = 0; p.keys = s.tick % 16 < 3 ? KEY.USE : 0; } } }
      if (P.held) tube(c, p, P.held); else rifle(c, p);
    }
  }
  return { tick, seat, n, jobs, bind(sim) { s = sim; D = sim.D; s.sky = s.sky || ((q) => !s.sweep({ start: { x: q.x, y: q.y, z: q.z + 70 }, end: { x: q.x, y: q.y, z: q.z + 1500 }, ignorePlayers: true }, 0, 0).didHit); return this; } };
}
