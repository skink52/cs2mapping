// ------------------------------------------------------------------ 33_tank: the tank in play (docs/SCRIPT_PLAN.md section 5.5, docs/SCRIPT_TANK.md)
// W A S D and the mouse drive and aim, MOUSE1 fires, Shift goes slowly, a tap of E gets out, E held changes the seat. The second man stands at the roof gun.
// One tick: keys -> solve and fit -> hull against hull -> hulls against men -> turret (drive); parts, crew and pushed men (apply); guns (shoot).
/** @type {any[]} */
const tkAll = [];
/** @type {any} */ let tkSpec = null;
/** @type {any[]} */ const tkMemo = [];                   // by slot: what the push remembers of a man
let tkNearMen = /** @type {any[]} */ ([]), tkActs = { acts: /** @type {any[]} */ ([]), now: 0, halts: 0, both: 0, all: /** @type {any} */ (null), vel: (slot) => tkVel(slot) };
const tkHeard = new Map();                                // slot -> warning level of the nearest enemy tank
const TK_NONE = { fwd: 0, turn: 0, slow: false, stop: true, k: 1 };
const tkMan = (v, i) => (v.seats[i].slot >= 0 ? players.get(v.seats[i].slot) : undefined);
const tkBusy = () => game.phase === "battle" && !game.over;
const tkPark = (id) => (LAYOUT.tanks || []).find((t) => t.id === id);

vehKind({
  kind: "tank", count: 2, reach: 265, leaveKey: false, pay: { event: "tank", assist: "tankassist" },
  make(team, n) {
    const C = CONFIG.TANK, id = sideOf(team) + n, park = tkPark(id), old = tkAll.findIndex((q) => q.id === id); if (old >= 0) tkAll.splice(old, 1);
    if (!park) return null;
    if (!grOk) { logOnce("tankgrid", "no tank grids in the layout: no tanks"); return null; }
    tkSpec = TC.SPEC(C, (LAYOUT.models || {})["tank_" + sideOf(team)]);
    const M = (LAYOUT.models || {})["tank_" + sideOf(team)] || {}, seat = (M.seats && M.seats.mg) || [-10, 18, 60], R = C.RING, stand = [seat[0] - R[0], seat[1], seat[2] - R[2]];
    const v = vehNew("tank", id, team, C.HP, [
      { key: "driver", exposed: false, cam: { mode: "chase", pivot: v3(0, 0, C.CAM.PIVOT), back: C.CAM.TOWN[0], lift: C.CAM.TOWN[1], ret: C.CAM.RET }, body: (q) => ({ pos: q.pose.pos, ang: { pitch: 0, yaw: q.pose.ang.yaw + (q.data.S.tyaw || 0), roll: 0 } }) },
      { key: "mg", exposed: true, knife: C.MG.KNIFE, cam: { mode: "eye", at: (q) => tkGunEye(q) }, body: (q) => { const t = TC.turretPose(q.data.V); return { pos: local(t.pos, t.B, stand), ang: { pitch: 0, yaw: t.ang.yaw, roll: 0 } }; } }]);
    v.data = { n: tkAll.length, S: TC.make(tkSpec, { x: park.at[0], y: park.at[1], z: PARK_Z, yaw: park.yaw || 0 }), V: null, ang: {}, still: 9, gunStill: 9, offT: 0, camZ: 0, sent: [0, 0, 0, 0], track: [{ at: 0, p: 0, skin: -1 }, { at: 0, p: 0, skin: -1 }],
      env: { clear: grClear, surf: grSurf, boxes: /** @type {any[]} */ ([]) }, envAt: -1, inp: TK_NONE, mg: { yaw: 0, pitch: 0, rest: false, st: gunFresh(), ai: {} }, reload: 0, clack: 0, stopTill: 0, limpTill: 0, guardTill: 0, guardWay: 0, aim: null, aimD: 3000, aimAt: -1,
      open: false, openAt: 0, press: 0, emptyAt: 0, tried: { f: 0, b: 0, t: 0, hit: 0, x: 0, y: 0, yaw: 0 }, use0: 0, use1: 0, freedAt: -99, fresh: null, padAt: 0, hogT: 0, idleT: 0, dust: false, hum: false, ai: null };
    v.data.str = tkStr(); v.data.overT = 0; v.data.sideT = 0; v.data.thudAt = -9; v.data.sink = 0; v.data.sinkA = null; tkClean(v.data); v.open = false; v.data.load = 0; v.data.up = null; tpNew(v);
    v.data.kick = null; v.data.fxAt = -9; v.data.fxTill = 0; v.data.offAt = -9; v.data.blown = null; v.data.hung = false; v.data.nap = false; v.data.pr = "tank" + v.id; v.data.eB = null; v.data.eP = 0; v.data.eY = 0; v.data.keys = [tkKeyNew(), tkKeyNew()]; v.data.mark = null; v.near = []; v.home0 = park; v.box0 = null;
    if (!taApply.bind(v)) return null;
    tbClear(v); taApply.park(v, false); tkAll.push(v);
    return v;
  },
  canEnter: (v, s, p) => (!tkBusy() ? "NO" : tkLost(v) ? "TANK STUCK" : s.key === "driver" && tkBarred(p) ? "WAIT " + mmss(p.tkBar - TNOW) : ""),
  // new on its pad: nobody shoots a tank that had no chance to move
  spared(v) { const D = v.data, F = D.fresh, P = CONFIG.TANK.PAD; if (!F) return false; if (dist2(v.pose.pos, F.pos) > F.r || (F.at && TNOW - F.at > F.s)) { D.fresh = null; return false; } return P.SAFE_S > 0; },
  clear: (v, h) => tkPadClear(v, h),
  onEnter(v, s, p) {
    const D = v.data; v.open = false; D.emptyAt = 0; tkKeysOff(D); D.hogT = D.idleT = 0; if (D.fresh && !D.fresh.at) D.fresh.at = TNOW; if (s.key === "driver") { D.tried.t = 0; D.aimAt = -1; D.ai = null; } else { D.mg.ai = {}; D.mg.yaw = D.S.yaw + D.S.tyaw; }
    if (!D.hum) { D.hum = true; sndLoop("tank_" + v.id, "engine", true); } if (s.key === "driver") { tuSeat(v, p); tpSeat(v, p); }
    if (p.bot) return; hintOnce(p, s.key === "driver" ? "tankseat" : "tankgun", "E (HOLD)  " + TK_SEAT[s.key === "driver" ? 1 : 0]); if (s.key === "driver") tkOwnGun(p, pawnOf(p.slot));
  },
  onLeave(v, s, p, why) { const D = v.data; tkKeysOff(D); if (s.key === "driver") D.up = null; tkHoldBar(p, 0, 0); if (D.wish && D.wish.slot === p.slot) D.wish = null; tkOwnGunOff(p); tkHands(p, true, s.knife && why !== "swap"); if (s.key === "driver" && why !== "swap") tkLeft(v, p, why); if (!vehCrew(v)) { D.emptyAt = TNOW; tkHum(v, false); } },
  boxes: (v) => tkBoxes(v),
  face: (h, b, dir) => TC.face({ axis: h.axis, sign: h.sign, B: b.B }, dir),
  exits: (v, s) => TC.exits(v.data.V, s, grHeight),
  hatch: (v) => vadd(v.pose.pos, v.pose.B.u, 100),
  home: (v) => ({ pos: v3(v.home0.at[0], v.home0.at[1], tkGround(v.home0.at)), ang: { pitch: 0, yaw: v.home0.yaw || 0, roll: 0 } }),
  onRespawn(v) {
    const D = v.data; taApply.reset(v, { x: v.pose.pos.x, y: v.pose.pos.y, z: v.pose.pos.z, yaw: v.pose.ang.yaw }); tkPose(v, 1);
    Object.assign(D, { reload: 0, clack: 0, stopTill: 0, limpTill: 0, guardTill: 0, press: 0, emptyAt: 0, aim: null, aimAt: -1, inp: TK_NONE, ai: null, envAt: -1, use0: 0, use1: 0, padAt: 0, hogT: 0, idleT: 0, str: tkStr(), overT: 0, sideT: 0, sink: 0, sinkA: null, load: 0, up: null }); tkClean(D); tbClear(v); v.open = false; D.mg.st = gunFresh(); D.S.ignore.length = 0; tpNew(v); tpShow(v);
    const safe = v.home0.safe || {}; D.fresh = { pos: v.pose.pos, r: safe.r || CONFIG.TANK.PAD.SAFE_R, s: safe.s || CONFIG.TANK.PAD.SAFE_S, at: 0 };
    prAdd({ id: "tank" + v.id, kind: "tank", pos: v.pose.pos, r: CONFIG.TANK.USE.R, prio: 80, z: 120, solid: CONFIG.TANK.USE.SOLID, can: (p) => (tkRepBy(v, p) ? "" : tkSeatFor(v, p, true)), use: (p, pawn) => { const i = tkSeatFor(v, p, false); if (i !== "") vehEnter(p, pawn, v, +i); } });
  },
  onDeath(v) {
    const D = v.data; prDrop("tank" + v.id); tkHum(v, false); tkDust(v, false); tkBlastOff(v); D.kick = null; D.clack = 0; D.press = 0; v.vel = v3(0, 0, 0); D.S.v = 0; D.S.w = 0; v.open = false; if (D.S.rig) { D.S.R.sv = 0; D.sinkA = null; if (!D.S.settled) { D.sink = TNOW + 8; D.sinkA = taAng(D.V); } }      // shot in the air or on a slope: what is left of it comes down
    const w = D.str.who >= 0 ? players.get(D.str.who) : undefined; if (w && !w.bot) w.tkBar = Math.max(w.tkBar || 0, TNOW + tkRules().RESPAWN + CONFIG.TANK.HOG.FAULT);      // it lay stuck for a while: he still waits for the one after it
    v.timers.spawnAt = TNOW + tkRules().RESPAWN; taApply.park(v, true); tkWreckBox(v); v.boxAt = -1;
    tbDeath(v);
    for (const q of tkAll) q.data.envAt = -1;
  },
});
function tkGround(at) { const g = grHeight(at[0], at[1]); return Number.isFinite(g) ? g : at[2] || 0; }
function tkBoxes(v) { return TC.boxes(v.data.V); }
function tkHum(v, on) { if (v.data.hum !== on) { v.data.hum = on; sndLoop("tank_" + v.id, "engine", on); } }
function tkDust(v, on) { if (v.data.dust !== on) { v.data.dust = on; fireEnt(v.ent.dust, on ? "Start" : "Stop"); } }
// which seat is there for him: the driver's first. text = the words of the prompt, else the number of the seat
function tkSeatFor(v, p, text) {
  if (!vehAlive(v) || v.team !== p.team || p.seat || !tkBusy() || tkLost(v)) return "";
  for (let i = 0; i < 2; i++) { const s = v.seats[i], q = s.slot >= 0 ? players.get(s.slot) : undefined; if (s.slot < 0 || (q && q.bot && !p.bot)) return text ? (i ? "GUN SEAT" : "TANK") : String(i); }
  return "";
}
// another man of his side repairs it and he stands at the same place: no seat there, his held E would put him in. He gets in from the side
function tkRepBy(v, p) { const q = v.rep, m = q && q.slot !== p.slot && TNOW - q.at < 0.3 ? players.get(q.slot) : undefined, r = rosterAt[p.slot]; return !!m && m.team === v.team && !!r && dist2(r.pos, enRepairPoint(v)) <= CONFIG.REPAIR.R; }
function tkGunEye(v) { const m = TC.mgPose(v.data.V, v.data.mg.yaw, v.data.mg.pitch); return local(m.pos, m.B, [-34, 0, 15]); }

// ------------------------------------------------------------------ what other parts may call
/** the nearest crewed or moving tank that is an enemy of enemyOf (0 = any tank alive), or null */
function tkNear(pos, r, enemyOf) {
  let best = null, bd = r; for (const v of tkAll) { if (!vehAlive(v) || (enemyOf && v.team === enemyOf)) continue; const d = dist3(v.pose.pos, pos); if (d < bd) { bd = d; best = v; } }
  return best;
}
function tkRepair(v, amount) { if (!vehAlive(v) || v.hp >= v.hpMax || !(amount > 0)) return false; v.hp = Math.min(v.hpMax, v.hp + amount * tankUp(v, "repair")); if (v.hp >= v.hpMax && TNOW >= v.data.stopTill) v.data.limpTill = 0; return true; }
/** it stands for secs, then crawls for LIMP.SECS. The turret and the guns go on working */
function tkDisable(v, secs, why) {
  if (!v || v.kind !== "tank" || !vehAlive(v)) return; const D = v.data, k = tankUp(v, "stop"); D.stopTill = Math.max(D.stopTill, TNOW + (secs || CONFIG.TANK.LIMP.STOP) * k); D.limpTill = D.stopTill + CONFIG.TANK.LIMP.SECS * k; bump("tankTracks");
  const p = tkMan(v, 0); if (p && !p.bot) toast(p, "TRACK HIT", 2);
}
const tkLimp = (v) => TNOW < v.data.limpTill;
const tkReloadFrac = (v) => clampN(1 - (v.data.reload - TNOW) / (v.data.load || tkGun().RELOAD), 0, 1);
const TK_SRC = { rack: "rocket", class: "rocket", shell: "tankshell", mine: "mine", g105: "g105", g105near: "g105", g40: "g40", he: "he", fire: "fire" };
/** the table CONFIG.TANK.DMG[weapon][face]; by = slot. Returns the damage done */
function tkHurtBy(v, weapon, face, by) {
  const K = CONFIG.TANK.DMG[weapon], n = typeof K === "number" ? K : K ? K[face] || K.side : 0; if (!n) { logOnce("tkdmg" + weapon, "no tank damage for " + weapon); return 0; }
  const d = vehDamage(v, n * tankUp(v, typeof K === "number" ? "hit_" + weapon : "hit_" + weapon + "_" + face), by, TK_SRC[weapon] || weapon); if (d > 0 && weapon !== "fire") bump("tankHit_" + weapon + (face ? "_" + face : ""));
  return d;
}

// ------------------------------------------------------------------ when a tank comes, and when what is left of it goes
// the rules and the gun of this round: with few players CONFIG.SMALL has its own
const tkRules = () => (game.small ? Object.assign({}, CONFIG.TANK.RULE, CONFIG.SMALL.TANK) : CONFIG.TANK.RULE);
const tkGun = () => (game.small ? Object.assign({}, CONFIG.TANK.GUN, CONFIG.SMALL.GUN) : CONFIG.TANK.GUN);
// one man does not keep the tank: after two lost ones in a row, or when the seat was taken from him, others go first. Only while there are others
const tkBarred = (p) => !p.bot && (p.tkBar || 0) > TNOW && sideCount(p.team, (q) => !q.bot && q !== p && !q.afk) > 0;
function tkLeft(v, p, why) { if (!p) return; if ((why === "vehicle" || why === "death") && v.hp <= 0) { p.tkLost = (p.tkLost || 0) + 1; if (p.tkLost >= CONFIG.TANK.HOG.LOST) { p.tkLost = 0; p.tkBar = Math.max(p.tkBar || 0, TNOW + CONFIG.TANK.HOG.PAUSE); } } else if (why === "key") p.tkLost = 0; }
// he lost it by himself: over a cliff, onto its roof, into a hole it does not come out of. The next one goes to somebody else; longer each time, while others are there (tkBarred)
function tkFault(v, slot) {
  const p = slot >= 0 ? players.get(slot) : undefined, H = CONFIG.TANK.HOG, foe = v.last.slot >= 0 && TNOW - v.last.at <= 10 ? players.get(v.last.slot) : undefined; if (!p || p.bot || p.team !== v.team || (foe && foe.team !== v.team)) return false;
  p.tkFaults = TNOW - (p.tkFaultAt === undefined ? -1e9 : p.tkFaultAt) < H.FORGET ? (p.tkFaults || 0) + 1 : 1; p.tkFaultAt = TNOW; p.tkBar = Math.max(p.tkBar || 0, TNOW + Math.min(H.FAULT_MAX, (tkRules().RESPAWN + H.FAULT) * 2 ** (p.tkFaults - 1))); bump("tankFaults"); return true;
}
// 4 times a second: a driver who stands about at home in a whole tank, or does nothing at all, gives the seat up
function tkHog(v) {
  const D = v.data, H = CONFIG.TANK.HOG, p = tkMan(v, 0), r = p ? rosterAt[p.slot] : undefined; if (!p || p.bot || !r || !r.pawn) return;
  if (!sideCount(p.team, (q) => !q.bot && q !== p && !q.afk)) { D.hogT = D.idleT = 0; return; }      // nobody there to give it to
  D.hogT = v.hp >= v.hpMax && inBase(p, v.pose.pos) ? D.hogT + 0.25 : 0; D.idleT = TNOW - p.afkAt > 1 ? D.idleT + 0.25 : 0;
  if (D.hogT < H.BASE && D.idleT < H.IDLE) return; D.hogT = H.BASE - 2; D.idleT = Math.min(D.idleT, H.IDLE - 2); if (!vehLeave(p, r.pawn, "yield")) return;
  p.tkBar = TNOW + H.PAUSE; toast(p, "SEAT GIVEN UP", 3); bump("tankSeatFreed");
}
// two boxes on the ground, m apart
function tkOverlap(a, ya, b, yb, hl, hw, m) {
  const A = [Math.cos(ya * D2R), Math.sin(ya * D2R)], B = [Math.cos(yb * D2R), Math.sin(yb * D2R)], dx = b.x - a.x, dy = b.y - a.y;
  for (const [x, y] of [A, [-A[1], A[0]], B, [-B[1], B[0]]]) {
    const ext = (Q) => hl * Math.abs(Q[0] * x + Q[1] * y) + hw * Math.abs(-Q[1] * x + Q[0] * y); if (Math.abs(dx * x + dy * y) > ext(A) + ext(B) + m) return false;
  }
  return true;
}
// is its place free? Another tank on it is waited for, a wreck goes. Men near it are asked away for a moment, then set beside the hull: nobody keeps a tank from coming
function tkPadClear(v, h) {
  const D = v.data, P = CONFIG.TANK.PAD, C = CONFIG.TANK.BOX, hl = C.L / 2, hw = C.W / 2, yaw = h.ang.yaw, c = Math.cos(yaw * D2R), s = Math.sin(yaw * D2R);
  for (const q of tkAll) if (q !== v && q.state !== "none" && Math.abs(q.pose.pos.z - h.pos.z) < 300 && tkOverlap(h.pos, yaw, q.pose.pos, q.pose.ang.yaw, hl, hw, 10)) { if (q.state !== "wreck") return false; tkWreckGone(q); }
  /** @type {any[]} */ const men = [];
  for (const r of roster) { if (!r.alive || !r.pawn || !r.p.deployed || r.p.hidden || Math.abs(r.pos.z - h.pos.z) > 150) continue; const dx = r.pos.x - h.pos.x, dy = r.pos.y - h.pos.y, l = dx * c + dy * s, w = -dx * s + dy * c; if (Math.abs(l) < hl + P.ROOM && Math.abs(w) < hw + P.ROOM) men.push({ r, l, w }); }
  if (!men.length) { D.padAt = 0; return true; }
  if (!D.padAt) D.padAt = TNOW;
  if (TNOW - D.padAt < P.ASK) { for (const m of men) toast(m.r.p, "STAND CLEAR", 1); return false; }
  D.padAt = 0;
  for (const { r, l, w } of men) {
    if (Math.abs(l) > hl + 18 || Math.abs(w) > hw + 18) continue; const g = hw + 24, e = hl + 24, k = w >= 0 ? 1 : -1, L = clampN(l, -hl, hl);
    for (const [a, b] of [[L, k * g], [L, -k * g], [e, 0], [-e, 0], [L * 0.5, k * (g + 40)], [L * 0.5, -k * (g + 40)], [e + 40, 0], [-e - 40, 0]]) {
      const x = h.pos.x + a * c - b * s, y = h.pos.y + a * s + b * c, z = grHeight(x, y); if (!Number.isFinite(z) || takenAt(x, y, z, r.slot) || !tkFree(x, y, z + 1, r.slot)) continue;
      place(r.p, r.pawn, { pos: v3(x, y, z), ang: null }); bump("padCleared"); break;
    }
  }
  return true;                                   // who still stands in it is pushed out by the hull like every other man
}
function tkRule() {
  const R = tkRules(), t = TNOW - game.start;
  for (const v of tkAll) {
    const n = +v.id.slice(1), D = v.data;
    if (v.state === "wreck" && TNOW - v.timers.wreckAt >= R.WRECK) tkWreckGone(v);
    if (v.state === "none") { if (n <= CONFIG.LAB.TANKS && t >= R.FIRST && TNOW >= v.timers.spawnAt && (n === 1 || ownTickets(v.team) < R.SECOND) && vehRespawn(v)) sndAt("tankstart", v.pose.pos); continue; }
    if (!vehAlive(v)) continue;
    // left alone far from its park: it goes back there as it is, once nobody is near. Not out of a hole: there it is stuck, for all to see (tkStrand)
    if (vehCrew(v) || D.str.stuck || !D.emptyAt || TNOW - D.emptyAt < R.IDLE) continue; if (D.fall) { D.str.stuck = D.str.left = D.str.fault = true; bump("tankStuck"); continue; }      // down where it fell nobody carries it off either: given up, no one's fault
    if (!tkMenNear(v, 600)) {
      if (dist2(v.pose.pos, tkAt(v)) < 400) { D.emptyAt = TNOW; continue; }
      const hp = v.hp; if (vehRespawn(v)) { v.hp = hp; bump("tankFetched"); } else D.emptyAt = TNOW - R.IDLE + 5;
    }
  }
}
const tkAt = (v) => arr3(v.home0.at);
function tkMenNear(v, r) { for (const q of roster) if (q.alive && q.p.deployed && dist3(q.pos, v.pose.pos) < r) return true; return false; }
// what a wreck covers, seen from above: the hull as it stands, or the plan of it as it lies
function tkWreckBox(v) {
  const S = v.data.V; v.box0 = { id: "wreck" + v.id, x: S.x, y: S.y, c: S.c, s: S.s, hl: tkSpec.HL, hw: tkSpec.HW, r: 0 }; if (!v.data.S.rig) return; let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9;
  for (let k = 0; k < 8; k++) { const q = local(S, S.B, [k & 1 ? tkSpec.HL : -tkSpec.HL, k & 2 ? tkSpec.HW : -tkSpec.HW, k & 4 ? tkSpec.DECK + 20 : 0]), dx = q.x - S.x, dy = q.y - S.y, a = dx * S.c + dy * S.s, b = dy * S.c - dx * S.s; a0 = Math.min(a0, a); a1 = Math.max(a1, a); b0 = Math.min(b0, b); b1 = Math.max(b1, b); }
  const a = (a0 + a1) / 2, b = (b0 + b1) / 2; Object.assign(v.box0, { x: S.x + a * S.c - b * S.s, y: S.y + a * S.s + b * S.c, hl: (a1 - a0) / 2, hw: (b1 - b0) / 2 });
}
function tkWreckGone(v) { v.state = "none"; v.box0 = null; tbShow(v, 0); taApply.park(v, false); for (const q of tkAll) q.data.envAt = -1; bump("wrecksGone"); }
// wrecks near it, and the enemy's sanctuary
function tkEnv(v) {
  const D = v.data; if (D.envAt >= 0 && TICK - D.envAt < 8) return D.env; D.envAt = TICK; const L = D.env.boxes, at = v.pose.pos; L.length = 0;
  for (const q of tkAll) if (q.state === "wreck" && q.box0 && dist2(q.pose.pos, at) < 700 && Math.abs(q.pose.pos.z - at.z) < 110) L.push(q.box0);
  const s = safeSpot(otherTeam(v.team)); if (dist2(s.pos, at) < s.r + 600) L.push(D.no || (D.no = s.box ? { id: "home", x: s.pos.x, y: s.pos.y, c: 1, s: 0, hl: (s.box[2] - s.box[0]) / 2, hw: (s.box[3] - s.box[1]) / 2, r: 0 } : { id: "home", x: s.pos.x, y: s.pos.y, r: s.r }));
  return D.env;
}

// ------------------------------------------------------------------ the driver
const tkIn = { fwd: 0, turn: 0, slow: false, stop: false, k: 1, acc: 1 };
function tkKeys(v, p, pawn, dt) {
  const D = v.data, S = D.S; let i = tkIn; i.fwd = 0; i.turn = 0; i.slow = false; i.stop = false; i.k = tankUp(v, "speed"); i.acc = tankUp(v, "acc");
  if (!p || !pawn || !tkBusy()) i.stop = !tkBusy();
  else if (p.bot) i = tkAiDrive(v, p, dt) || i;
  else {
    i.fwd = (inHeld(p, IN.FORWARD) ? 1 : 0) - (inHeld(p, IN.BACK) ? 1 : 0); i.turn = (inHeld(p, IN.LEFT) ? 1 : 0) - (inHeld(p, IN.RIGHT) ? 1 : 0); i.slow = inHeld(p, IN.WALK);
    if (CONFIG.TANK.REV_STEER && S.v < -5) i.turn = -i.turn;
    if (tkSeatKey(v, p, pawn, 0)) { i.fwd = 0; i.turn = 0; }
  }
  if (TNOW < D.stopTill) { i.fwd = 0; i.turn = 0; i.stop = true; } else if (TNOW < D.limpTill) i.k = CONFIG.TANK.LIMP.K;
  if (TNOW < D.guardTill && i.fwd * D.guardWay > 0) i.fwd = 0;
  return i;
}
// E: a tap gets out, a hold changes to the other seat when that is free (CONFIG.TANK.KEY). True when he did not stay.
// The E he got in with, or changed seats with, does nothing until it was let go; a key that flickers for a tick is still held. use0, use1 = when the press began.
// A press that was held past TAP never ends in an exit, so a change of seats cannot either
const TK_SEAT = ["DRIVER", "ROOF GUN"], tkKeyNew = () => ({ ready: false, up: 0, down: 0 });
function tkKeysOff(D) { D.use0 = D.use1 = 0; for (const u of D.keys || []) { u.ready = false; u.up = 0; } }
function tkHoldBar(p, i, f) {
  if (f > 0) { p.tkHold = { text: TK_SEAT[1 - i], f: Math.min(1, f) }; if (((TICK + p.slot) & 1) === 0) drawHold(p, p.tkHold.text, p.tkHold.f); } else if (p.tkHold) { p.tkHold = null; drawHold(p, "", 0); }
}
function tkSeatKey(v, p, pawn, i) {
  const s = v.seats[i], D = v.data, K = CONFIG.TANK.KEY, k = i ? "use1" : "use0", u = D.keys[i], W = D.wish; if (TNOW <= s.since) { D[k] = 0; return false; }
  // the bot in the other seat was still looking for a way out when he had held E long enough: he gets the seat as soon as it is empty
  if (W && W.slot === p.slot) { if (v.seats[1 - i].slot < 0) { D.wish = null; return vehSwap(p, pawn, v, 1 - i); } if (TNOW > W.till) { D.wish = null; toast(p, "BLOCKED", 1.5); } }
  if (inHeld(p, IN.USE)) {
    u.up = 0; if (!u.ready) return false; if (!D[k]) D[k] = TNOW; u.down = TNOW; const t = TNOW - D[k];
    if (t < K.HOLD - 1e-6) { if (t >= K.SHOW) tkHoldBar(p, i, t / K.HOLD); return false; }
    D[k] = 0; u.ready = false; tkHoldBar(p, i, 0); const other = v.seats[1 - i], q = other.slot >= 0 ? players.get(other.slot) : undefined;
    if (other.slot >= 0 && !(q && q.bot)) { toast(p, "TAKEN", 1.5); return false; } if (i && tkBarred(p)) { toast(p, "WAIT " + mmss(p.tkBar - TNOW), 1.5); return false; } if (vehSwap(p, pawn, v, 1 - i)) return true; if (other.slot >= 0) D.wish = { slot: p.slot, till: TNOW + 0.5 }; return false;
  }
  if (!u.up) u.up = TNOW; if (TNOW - u.up < K.LETGO) return false;
  u.ready = true; if (!D[k]) return false; const t = u.down - D[k], gap = u.up - u.down; D[k] = 0; tkHoldBar(p, i, 0);
  return t > K.TAP || (gap > 0.1 && t + gap > K.TAP) ? false : vehLeave(p, pawn, "key");      // gap: the server stood still, nobody knows how long he held it
}
// ------------------------------------------------------------------ the driver's own crosshair: CS2 draws it for the weapon in his hands (CONFIG.TANK.OWN_XHAIR)
// An empty pistol, for show: nothing to fire or to load, its hits count for nothing (90_main.js seatGun), 45_launcher.js takes it out of the world when he drops it or dies with it
function tkOwnGun(p, pawn) {
  const C = CONFIG.TANK, c = C.XHAIR_GUN; if (p.bot || !isAlive(pawn)) return; if (!C.OWN_XHAIR || !c) { tkOwnGunOff(p); return; }
  try {
    let w = pawn.FindWeapon(c); const had = p.xhGun === c; if (!w && (!had || p.xhOk || TNOW - p.xhAt >= 1)) { if (had) bump("xhairRegive"); if (had && !p.xhOk) logOnce("xhgun", "no " + c + " for the driver: our own mark stands in for his crosshair"); p.xhGun = c; p.xhAt = TNOW; give(pawn, c, true); w = pawn.FindWeapon(c); }
    p.xhOk = !!w; if (!w) return;                        // it may come some ticks later: tkShoot looks again each tick, our own mark is there until then
    if (w.GetClipAmmo() > 0) w.SetClipAmmo(0); if (w.GetReserveAmmo() > 0) w.SetReserveAmmo(0); if (pawn.GetActiveWeapon() !== w) pawn.SwitchToWeapon(w);
  } catch (e) { logErr("driver's crosshair", e); }
}
function tkOwnGunOff(p) { const c = p.xhGun; if (!c) return; p.xhGun = ""; p.xhLast = TNOW; if (!tkGunTake(p, c)) tkGunLate.push({ p, c, till: TNOW + 0.3 }); p.xhOk = false; }
/** @type {{ p: any, c: string, till: number }[]} */ const tkGunLate = [];      // pistols that were given and had not come yet when he left the seat
function tkGunTake(p, c) { try { const w = pawnOf(p.slot), g = w && w.FindWeapon(c); if (g) w.DestroyWeapon(g); return !!g; } catch (e) { return false; } }
function tkGunLater() { for (let i = tkGunLate.length - 1; i >= 0; i--) { const q = tkGunLate[i]; if (q.p.xhGun || TNOW > q.till || tkGunTake(q.p, q.c)) tkGunLate.splice(i, 1); } }
// his own weapons are put away while he sits (stow), so what else he has there CS2 picked up for him: gone, or he would have it twice. all = he leaves the seat: every one; knife = but his own knife, which the man at the roof gun holds
function tkHands(p, all, knife) {
  const pawn = p.bot && !all ? undefined : pawnOf(p.slot); if (!pawn || !isAlive(pawn)) return;
  try { if (all || knife) { if (all || !/knife|bayonet/.test(classNameOf(pawn.GetActiveWeapon()))) bareHands(pawn, knife); return; } for (let i = 0; i < 4; i++) { const w = pawn.GetActiveWeapon(); if (!w || classNameOf(w) === p.xhGun) return; pawn.DestroyWeapon(w); } } catch (e) { logErr("weapons in a seat", e); }
}
/** a weapon fell: was it the pistol for show? Then it goes @param {any} p @param {any} weapon @param {string} c */
function tkOwnGunDrop(p, weapon, c) { if (c !== CONFIG.TANK.XHAIR_GUN || !(p.xhGun === c || TNOW - (p.xhLast || -99) < 2)) return false; try { if (weapon.GetClipAmmo() + weapon.GetReserveAmmo() > 0) return false; weapon.Remove(); } catch (e) {} return true; }
// something ahead that the baked ground does not know (a door, a prop): stop, and say once where
function tkGuard(v) {
  const D = v.data, S = D.S; if (S.rig || !CONFIG.LAB.GRID_WATCH || Math.abs(S.v) < 30 || ((TICK + D.n) & 1)) return;
  const w = S.v < 0 ? -1 : 1, from = local(S, S.B, [w * 80, 0, 58]), to = local(S, S.B, [w * (tkSpec.HL - 34 + Math.abs(S.v) * 0.05), 0, 58]);
  const tr = trace("guard", { start: from, end: to, radius: 38, ignoreEntity: ignoreFor(from, to, v.ent.hull), ignorePlayers: true }, "sphere"); if (!tr || !tr.didHit || tr.startedInSolid || (tr.normal && tr.normal.z > 0.6)) return;
  const at = vadd(tr.end, S.B.f, w * 40); if (grClear(at.x, at.y) < 40 || Math.max(grHeight(at.x, at.y), grHeight(tr.end.x, tr.end.y)) > tr.end.z - 30) return;      // the wall it knows, or the ground
  let name = ""; try { name = tr.hitEntity ? tr.hitEntity.GetEntityName() : ""; } catch (e) {} if (name.startsWith(CONFIG.PREFIX)) return;      // our own props never stop a tank
  D.guardTill = TNOW + 0.6; D.guardWay = w; S.v = 0; bump("tankGuard"); logOnce("guard" + Math.round(at.x / 128) + "_" + Math.round(at.y / 128), "not in the tank grid: something at " + Math.round(at.x) + " " + Math.round(at.y) + " " + Math.round(at.z) + (name ? " (" + name + ")" : ""));
}
// both ways tried, a wall in the way for most of it and not moved: set down at the nearest free place it can see, once in a while. No short cut for a man who only sways
function tkStuck(v, inp, dt) {
  const D = v.data, S = D.S, U = CONFIG.TANK.STUCK, q = D.tried;
  if (S.rig || (!inp.fwd && !inp.turn)) return; if (S.blocked === "man" || inp.stop || TNOW < D.guardTill) return;
  if (!q.t || Math.hypot(S.x - q.x, S.y - q.y) > U.MOVE || Math.abs(wrap180(S.yaw - q.yaw)) > 25) { q.f = 0; q.b = 0; q.hit = 0; q.t = 1e-6; q.x = S.x; q.y = S.y; q.yaw = S.yaw; return; }
  q.t += dt; if (S.blocked || S.wallT > 0) q.hit += dt; if (inp.fwd > 0) q.f += dt; else if (inp.fwd < 0) q.b += dt;
  if (q.t < U.SECS || q.f < 0.8 || q.b < 0.8) return; const wall = q.hit >= q.t * U.SHARE;
  q.t = 0; if (!wall || TNOW - D.freedAt < U.AGAIN) return; const g = tkFreeSpot(v); if (!g) return;
  D.freedAt = TNOW; bump("tankFreed"); const keep = v.data.S.tyaw; TC.put(S, { x: g.x, y: g.y, z: tkGround([g.x, g.y, S.z]), yaw: g.yaw }); S.tyaw = keep; for (let i = 0; i < 40 && !S.settled; i++) { S.moved = false; TC.fit(S, 0.05, grHeight); } S.moved = true;
  if (D.V !== S) { try { v.ent.hull.Teleport({ position: taPos(S), angles: taAng(S), velocity: v3(0, 0, 0) }); } catch (e) {} }
}
// no wall between: the ground on the way is wide enough for half a hull, but for the start, where it sticks
function tkSees(S, x, y) { const d = Math.hypot(x - S.x, y - S.y), n = Math.ceil(d / 24); for (let i = 1; i <= n; i++) { const f = i / n; if (d * f > 40 && grClear(S.x + (x - S.x) * f, S.y + (y - S.y) * f) < tkSpec.HW * 0.6) return false; } return true; }
function tkFreeSpot(v) {
  const S = v.data.S, room = tkSpec.HL + 6; for (let r = 24; r <= CONFIG.TANK.STUCK.R; r += 30) for (let k = 0; k < 12; k++) {
    const a = (S.yaw + 180 + (k & 1 ? -1 : 1) * Math.ceil(k / 2) * 30) * D2R, x = S.x + Math.cos(a) * r, y = S.y + Math.sin(a) * r;
    if (grSafe(x, y) < room || grSurf(x, y) >= 5 || Math.abs(grHeight(x, y) - S.z) > 90) continue; const at = v3(x, y, grHeight(x, y)); if (tkSees(S, x, y) && vehPlaceFree(at, 190, v) && !inSafe(otherTeam(v.team), at)) return { x, y, yaw: S.yaw };
  }
  return null;
}

// ------------------------------------------------------------------ holes, falls, roof down (docs/SCRIPT_TANK.md "Holes and drops")
// v.data.str: x, y = where it was when it last got on; t = s the driver has worked the keys there; stuck; empty, sit = s stuck without and with a crew; said = when the driver was told; given = its crew was put out; left = abandoned in a hole;
// low = it lies on ground no tank comes home from (grCut), way = where it was there; free = the last trial (1 it can drive off, -1 not, 0 none), made at fx fy fz fyaw, at = when
const tkStr = () => ({ x: 1e9, y: 1e9, t: 0, stuck: false, empty: 0, sit: 0, said: -99, fault: false, who: -1, given: false, left: false, low: false, way: /** @type {number[][]} */ ([]), free: 0, fx: 1e9, fy: 0, fz: 0, fyaw: 0, at: -99 });
// v.data: by = who drove it off its tracks (-1 nobody of its side, or an enemy's push); keyBy, keyAt = who last worked its keys; shove = the last push { by, at } of another tank's driver; ok = when and where it last stood on ground that leads home;
// fall = where it came down more than 40 u and has not come up again: { x, y, z: the height it fell from }
function tkClean(D) { D.by = -1; D.keyBy = -1; D.keyAt = -99; D.rigOn = false; D.rigAt = -99; D.shove = null; D.ok = null; D.fall = null; }
/** given up: nobody gets in any more, it waits for its end */
const tkLost = (v) => v.open || v.data.str.given;
// it has just left its tracks: whose doing? A push of an enemy counts as his hit (v.last: his kill, nobody's fault), one of its own side as that driver's fault, else it was who worked the keys
function tkFell(v) {
  const D = v.data, h = D.shove, q = h && TNOW - h.at <= CONFIG.TANK.FALL.SHOVE ? players.get(h.by) : undefined;
  if (q && q.team !== v.team) { D.by = -1; v.last = { slot: h.by, src: "run", at: TNOW }; } else D.by = q ? h.by : TNOW - D.keyAt <= 3 ? D.keyBy : v.seats[0].slot;
}
function tkShoved(v, w) { const q = tkMan(w, 0); if (q && (w.data.fwd || Math.abs(w.data.S.v) > 20)) v.data.shove = { by: q.slot, at: TNOW }; }
// each tick for a hull that is no longer on its tracks: a hard landing, on its roof, on its side. True when that was its end
function tkOver(v, dt) {
  const D = v.data, S = D.S, L = CONFIG.TANK.FALL, R = S.R; if (!S.rig) { D.overT = D.sideT = 0; return false; }
  if (R.hit > L.HURT[0] && !S.settled && TNOW - D.thudAt > 0.4) { bump("tankFallHurt"); vehDamage(v, (R.hit - L.HURT[0]) * L.HURT[1], -1, "fall"); if (!vehAlive(v)) return true; }
  const a = TC.tilt(S); D.overT = a > L.ROOF && !R.air ? D.overT + dt : 0; D.sideT = a > L.SIDE && !R.air && R.vx * R.vx + R.vy * R.vy + R.vz * R.vz < 400 ? D.sideT + dt : 0; if (D.overT < L.ROOF_S && D.sideT < L.SIDE_S) return false;
  tkFault(v, D.by); bump("tankOver"); vehKill(v, -1, "overturn"); return true;
}
// what was shot while it fell goes on falling, as a wreck
function tkSink(v, dt) {
  const D = v.data, S = D.S; if (S.settled || TNOW > D.sink) { D.sink = 0; tkWreckBox(v); for (const q of tkAll) q.data.envAt = -1; return; }
  TC.step(S, TK_NONE, dt, tkEnv(v), grHeight, grFlat, grRough); if (D.V !== S) { const V = D.V; V.x = S.x; V.y = S.y; V.z = S.z; V.yaw = S.yaw; V.pitch = S.pitch; V.roll = S.roll; TC.rebase(V); }
  v.pose = { pos: taPos(S), ang: taAng(S), B: S.B }; v.boxAt = -1; tkWreckBox(v); const e = v.ent.wreck; if (e) { const a = D.sinkA ? anglesNear(taAng(S), D.sinkA) : taAng(S); D.sinkA = a; try { e.Move({ position: taPos(S), angles: a }); } catch (err) {} }
}
// down on ground that no tank comes home from: a basin, a river between quays, a wide pit
const tkLow = (S) => S.z < grHeight(S.x, S.y) + 30 && grCut(S.x, S.y);
// Can it drive off? Its own physics answers, on a copy of the hull: keys worked in nine ways, TRIAL[0] s each, TRIAL[1] ticks a tick, one tank at a time. 1 = one of them brought it onto its tracks on good ground or MOVE u away, -1 = none did, 0 = not known yet
const TK_WAYS = [[-1, 0, 0], [1, 0, 0], [1, 1, 0], [1, -1, 0], [-1, 1, 0], [-1, -1, 0], [1, 0, 1], [1, 1, 1], [1, -1, 1]], TK_TRY = { fwd: 0, turn: 0, slow: false, stop: false, k: 1, acc: 1 };      // forwards or back, turn, rocking
/** @type {any} */ let tkTrial = null;
function tkGhost(S) {
  const G = TC.make(tkSpec, S); for (const k of ["x", "y", "z", "yaw", "pitch", "roll", "v", "w", "rig", "wallT", "wnx", "wny"]) G[k] = S[k];
  G.R = S.R ? { ...S.R, l: S.R.l.slice() } : null; G.ignore = S.ignore.slice(); G.settled = false; TC.rebase(G); return G;
}
function tkJudge(v) {
  const S = v.data.S, q = v.data.str; if (q.free && ((v.seats[0].slot >= 0 && TNOW - q.at < 1) || (Math.hypot(S.x - q.fx, S.y - q.fy, S.z - q.fz) < 10 && Math.abs(wrap180(S.yaw - q.fyaw)) < 6))) return q.free;
  if (!tkTrial) { q.free = 0; q.fx = S.x; q.fy = S.y; q.fz = S.z; q.fyaw = S.yaw; tkTrial = { v, q, from: tkGhost(S), S: null, n: 0, k: 0, top: v.data.fall ? v.data.fall.z - 30 : -1e9 }; bump("tankTrials"); } return 0;
}
function tkTrialRun() {
  const T = tkTrial, [SECS, N, ROCK] = CONFIG.TANK.FALL.TRIAL, v = T.v, q = T.q; if (!vehAlive(v) || v.data.str !== q) { tkTrial = null; return; }
  const end = (free) => { q.free = free; q.at = TNOW; tkTrial = null; }, w = TK_WAYS[T.n], i = TK_TRY; if (!T.S) T.S = tkGhost(T.from);
  for (let n = 0; n < N; n++) {
    const G = T.S; i.fwd = w[2] && Math.floor(T.k / 64 / ROCK) & 1 ? -w[0] : w[0]; i.turn = w[1]; TC.step(G, i, 1 / 64, tkEnv(v), grHeight, grFlat, grRough); T.k++;
    const a = TC.tilt(G); if (((!G.rig && a < CONFIG.TANK.FALL.TILT && !(G.z < T.top)) || (Math.hypot(G.x - T.from.x, G.y - T.from.y) > CONFIG.TANK.FALL.MOVE && a < CONFIG.TANK.FALL.SIDE)) && !tkLow(G)) { end(1); return; }
    if (T.k >= SECS * 64) { T.S = null; T.k = 0; if (++T.n >= TK_WAYS.length) end(-1); return; }
  }
}
// 4 times a second. Stuck = it lies where no tank comes home from (tkLow) and its driver has worked the keys there for TRY s or nobody drives it; or it is off its tracks (in a hole, over an edge, leaning), the driver has
// pushed on for TRY s without coming MOVE u away or nobody drives it, it is still, and the trial says it cannot drive off. The same where it stands level on the floor of a hole it fell into (D.fall): it may have no room to turn there. Then: the driver is told to get out; empty for OPEN s its own side may destroy it
// (v.open, vehFoe: full damage, nothing for it) and nobody gets in again; after BOOM s empty it goes up by itself. It is never carried home (tkRule)
function tkStrand(v) {
  const D = v.data, S = D.S, L = CONFIG.TANK.FALL, p = tkMan(v, 0), crew = vehCrew(v), a = TC.tilt(S), low = tkLow(S), flat = !S.rig && a < L.TILT, here = { at: TNOW, x: S.x, y: S.y, z: S.z }; let q = D.str;
  if (flat && !D.fall && D.ok && D.ok.z - S.z > 40 && D.rigAt > D.ok.at) D.fall = { x: S.x, y: S.y, z: D.ok.z }; else if (D.fall && ((flat && S.z > D.fall.z - 30) || Math.hypot(S.x - D.fall.x, S.y - D.fall.y) > 1000)) D.fall = null;
  const anew = () => { if (q.stuck) bump("tankUnstuck"); q = D.str = tkStr(); q.x = S.x; q.y = S.y; v.open = false; };
  if (low && !q.low) {
    if (flat && D.ok && D.rigAt < D.ok.at && Math.hypot(S.x - D.ok.x, S.y - D.ok.y) < 200) { grGotOut([[S.x, S.y]]); D.ok = here; return; }      // it rolled in on its tracks: so it rolls out again, the map of the ground was wrong
    anew(); q.low = true;
  }
  if (q.low) {
    const w = q.way, e = w[w.length - 1]; if (low && w.length < 400 && (!e || Math.hypot(e[0] - S.x, e[1] - S.y) > 40)) w.push([S.x, S.y]);
    if (!low && flat) { if (!D.shove || TNOW - D.shove.at > 5) grGotOut(w); anew(); D.ok = here; return; }                                         // out of it by itself: good ground from now on
  } else { if (flat) D.ok = here; if ((flat && !D.fall) || Math.hypot(S.x - q.x, S.y - q.y) > L.MOVE) { anew(); return; } }
  if (p && (p.bot || D.fwd || (q.low && D.keyed))) q.t += 0.25;
  if (!q.stuck) {
    if (p ? q.t < L.TRY : S.v || vlen(v.vel) >= 5) return; const j = q.low ? -1 : tkJudge(v); if (j > 0) q.t = 0; if (j >= 0) return; q.stuck = true; bump("tankStuck");
  }
  if (crew) {
    v.open = false; q.sit += 0.25; if (p && !p.bot && TNOW - q.said > 12) { q.said = TNOW; toast(p, "TANK STUCK  E  GET OUT", 4); }
    if (q.sit < L.STAY) return; q.sit = L.STAY - 10;                         // he keeps his side from a new one
    for (const s of v.seats) { const m = s.slot >= 0 ? players.get(s.slot) : undefined, r = m ? rosterAt[m.slot] : undefined; if (m && r && r.pawn && (m.bot || sideCount(m.team, (o) => !o.bot && o !== m && !o.afk) > 0) && vehLeave(m, r.pawn, "yield")) { q.given = true; if (!m.bot) toast(m, "SEAT GIVEN UP", 3); bump("tankSeatFreed"); } }
    return;
  }
  q.empty += 0.25; const j = q.low || q.left || v.open ? -1 : tkJudge(v); if (j > 0) { q.stuck = q.given = false; q.t = q.empty = 0; return; }      // as it lies now, not as it lay when the driver gave up
  if (!v.open && q.empty >= L.OPEN && j < 0) {
    v.open = true; if (!q.fault) { q.fault = true; q.who = tkFault(v, D.by) ? D.by : -1; } bump("tankOpen"); for (const m of players.values()) if (!m.bot && m.team === v.team && m.deployed && !m.seat) toast(m, "TANK STUCK  DESTROY IT", 4);
  }
  if (q.empty >= L.BOOM) { bump("tankBoom"); vehKill(v, -1, "stuck"); }
}

// ------------------------------------------------------------------ hulls against men
// the men who may be touched: looked up at 16 Hz, their place read every tick only when they are close to the plates
// v.near = those of them who can have a part in this hull's push, in the same order (TC.push says how far that is). His speed is read when a hull touches him (TC.man)
const TK_FAR = 460, TK_R = 300, TK_X = new Float64Array(16), TK_Y = new Float64Array(16), TK_L = new Float64Array(16), TK_W = new Float64Array(16);
const tkVel = (slot) => { const r = rosterAt[slot]; let w; try { w = r && r.pawn && r.pawn.GetAbsVelocity(); } catch (e) {} return finiteV(w) ? w : r ? r.vel : v3(0, 0, 0); };
/** @type {any[]} */ const tkMen = [], tkUp = [];
function tkMenList() {
  const V = tkUp, out = tkMen; V.length = 0; out.length = 0; for (let i = 0; i < tkAll.length; i++) { const v = tkAll[i]; if (vehAlive(v) || (v.data.sink && v.state === "wreck")) { V.push(v); v.near.length = 0; } } const nv = V.length;
  if ((TICK & 3) === 1) {
    tkNearMen.length = 0; for (let k = 0; k < nv; k++) { const c = V[k].pose.pos; TK_X[k] = c.x; TK_Y[k] = c.y; }
    for (let i = 0, n = roster.length; i < n; i++) {
      const r = roster[i], q = r.pos, x = q.x, y = q.y;
      for (let k = 0; k < nv; k++) {
        const dx = x - TK_X[k]; if (dx >= 420 || dx <= -420) continue; const dy = y - TK_Y[k]; if (dy >= 420 || dy <= -420 || Math.abs(q.z - V[k].pose.pos.z) >= 260) continue;
        if (r.alive && r.pawn && r.team >= T && r.p.deployed && !r.p.seat) tkNearMen.push(r); break;
      }
    }
  }
  if (!tkNearMen.length) return out;
  for (let k = 0; k < nv; k++) { const S = V[k].data.S, m = 34 + (Math.abs(S.v) + 260) * 0.05; TK_X[k] = S.x; TK_Y[k] = S.y; TK_L[k] = tkSpec.HL + m; TK_W[k] = tkSpec.HW + m; }
  for (let i = 0; i < tkNearMen.length; i++) {
    const r = tkNearMen[i]; if (!r.alive || !r.pawn || r.p.seat || !r.p.deployed) continue; const x = r.pos.x, y = r.pos.y; let close = false, bits = 0;
    for (let k = 0; k < nv; k++) {
      const dx = x - TK_X[k]; if (dx > TK_FAR || dx < -TK_FAR) continue; const dy = y - TK_Y[k]; if (dy > TK_FAR || dy < -TK_FAR) continue; bits |= 1 << k; if (close || dx > TK_R || dx < -TK_R || dy > TK_R || dy < -TK_R) continue;
      const S = V[k].data.S, c = S.c, s = S.s; if (Math.abs(dx * c + dy * s) < TK_L[k] && Math.abs(dy * c - dx * s) < TK_W[k]) close = true;
    }
    if (!close) continue; let o = r.pos; if (r.posAt !== TNOW) { try { o = r.pawn.GetAbsOrigin(); } catch (e) { continue; } if (!finiteV(o)) continue; }      // the roster has read half of them in this tick
    const slot = r.slot, m = TC.man(tkMemo[slot] || (tkMemo[slot] = {}), slot, o.x, o.y, o.z, NaN, NaN, NaN, safeCovered(r.p) ? 0 : r.team, TNOW);      // under deploy cover: pushed like a friend
    m.friend = m.team === 0; out.push(m); for (let k = 0; k < nv; k++) if (bits & (1 << k)) V[k].near.push(m);
  }
  return out;
}
// may this man stand here? Open tank ground needs no trace; elsewhere a box of his size is tried (TracePlayer would stop at the others in the crowd). Other hulls and wrecks are asked by the solver's own box
const MAN_LO = v3(-16, -16, 0), MAN_HI = v3(16, 16, 72), ROOM_LO = v3(-28, -28, -4), ROOM_HI = v3(28, 28, 76);
/** @type {any[]} */ const tkRoom = [];                   // by slot: where a box 12 u wider than a man was free last, for the men on the decks
let tkPushing = null;
function tkFree(x, y, z, slot) {
  for (let i = 0; i < tkAll.length; i++) { const q = tkAll[i]; if (q === tkPushing) continue; const c = q.pose.pos, dx = c.x - x; if (dx < 200 && dx > -200 && Math.abs(c.y - y) < 200 && (vehAlive(q) || q.state === "wreck") && TC.inHull(q.data.S, x, y, z, 0)) return false; }
  if (grClear(x, y) > 30 && Math.abs(z - grHeight(x, y)) < 14 && (!grFine || grEven(x, y, 18))) return true;
  const r = rosterAt[slot]; if (!r || !r.pawn) return false; const deck = grClear(x, y) > 44, k = tkRoom[slot];
  if (deck && k && TICK - k.t < 16 && TICK >= k.t && Math.abs(x - k.x) <= 12 && Math.abs(y - k.y) <= 12 && Math.abs(z - k.z) <= 4) return true;      // inside the room found free a moment ago
  const a = v3(x, y, z + 2), b = v3(x, y, z + 3);
  if (deck && !(k && k.x > 1e8 && TICK - k.t < 8 && TICK >= k.t)) { const big = trace("guard", { start: a, end: b, mins: ROOM_LO, maxs: ROOM_HI, ignoreEntity: ignoreFor(a, b), ignorePlayers: true }, "box"); if (big && !big.startedInSolid && !big.didHit) { tkRoom[slot] = { x, y, z, t: TICK }; return true; } tkRoom[slot] = { x: 1e9, y, z, t: TICK }; }
  const tr = trace("guard", { start: a, end: b, mins: MAN_LO, maxs: MAN_HI, ignoreEntity: ignoreFor(a, b), ignorePlayers: true }, "box"); return !!tr && !tr.startedInSolid && !tr.didHit;
}
/** @type {any[]} */ const tkHulls = [];
const tkRoomFor = (x, y, z, slot) => !takenAt(x, y, z, slot) && tkFree(x, y, z, slot);      // a falling hull sets men down further off, where others stand who are not in its list
function tkPush() {
  const O = tkActs; O.acts.length = 0; O.now = TNOW; O.halts = 0; O.both = 0; const men = tkMenList(); if (!men.length) return;
  const S = tkHulls; S.length = 0; O.all = men;
  for (let k = 0; k < tkUp.length; k++) {
    const v = tkUp[k], L = v.near; S.push(v.data.S); if (!L.length) continue; tkPushing = v; const n = O.acts.length;
    if (v.data.S.rig) TC.fall(v.data.S, L, v.team, tkRoomFor, O, grHeight); else TC.push(v.data.S.old, v.data.S, L, v.team, tkFree, O); for (let i = n; i < O.acts.length; i++) O.acts[i].v = v;
  }
  tkPushing = null; TC.settle(S, men, O);
  if (O.halts) bump("tankHalts", O.halts); if (O.both) bump("tankBoth", O.both);
}
const TK_COUNT = { move: "tankPush_move", glide: "tankPush_glide", deck: "tankPush_deck" };
function tkMoveMen() {
  const L = tkActs.acts; for (let i = 0; i < L.length; i++) {
    const a = L[i], r = rosterAt[a.slot]; if (!r || !r.pawn || !r.alive || r.putAt === TICK) continue;      // set down elsewhere in this tick: the push was meant for where he stood
    if (a.kind === "hurt" || a.kind === "kill") {
      const p = tkMan(a.v, 0), by = p ? creditOf(p.slot, p.team) : undefined; bump(a.kind === "kill" ? "runOver" : "runHurt");
      if (a.kind === "kill") scriptKill(r.pawn, by, "run"); else hurt(r.pawn, a.dmg, by, CSDamageTypes.VEHICLE, "run"); continue;
    }
    const vel = v3(a.vx, a.vy, a.vz); bump(TK_COUNT[a.kind]); if (a.kind === "glide") { r.shoveAt = TICK; try { r.pawn.Move({ velocity: vel }); } catch (e) {} continue; }
    const to = v3(a.x, a.y, a.z), o = { position: to, velocity: vel };      // as measured in the lab: Move, a Teleport only for a step of 8 u or more
    try { if (dist3(to, r.pos) >= 8) r.pawn.Teleport(o); else r.pawn.Move(o); } catch (e) { continue; }
    r.pos = to; r.vel = vel; r.posAt = TNOW; r.shoveAt = TICK;
  }
  tkActs.acts.length = 0;
}

// ------------------------------------------------------------------ one tick
function tkPose(v, dt) {
  const D = v.data, S = taApply.read(v), o = D.S.old; if (!D.S.moved && D.still > 1) { if (v.vel.x || v.vel.y || v.vel.z) v.vel = v3(0, 0, 0); return; }
  v.pose = { pos: v3(S.x, S.y, S.z), ang: { pitch: S.pitch, yaw: S.yaw, roll: S.roll }, B: S.B }; v.vel = v3((D.S.x - o.x) / dt, (D.S.y - o.y) / dt, (D.S.z - o.z) / dt); v.w = D.S.w; prMove(D.pr, v.pose.pos);
}
// a tank with nobody in it that stands settled on ground it knows sleeps: it is not solved, posed, aimed or sent. The men who touch it are still pushed out.
// Awake in the same tick when somebody takes a seat, a hull or the push moves it, it is set anew, or a wreck comes or goes (envAt = -1)
function tkNap(v) {
  const D = v.data, S = D.S; if (!S.settled || S.moved || S.v || S.w || D.envAt < 0 || (S.rig && TC.tilt(S) > CONFIG.TANK.FALL.SIDE) || v.seats[0].slot >= 0 || v.seats[1].slot >= 0) return (D.nap = false);
  if (D.nap) return true; const u = v.vel;
  return (D.nap = D.V === S && S.wallT <= 0 && !S.gun && !D.press && !D.dust && !u.x && !u.y && !u.z && D.still > TA_QUIET && D.still > 1.1 && D.gunStill > TA_QUIET && Math.abs(D.camZ - (D.camT === undefined ? S.z : D.camT)) <= 0.05);
}
function tkDrive(dt) {
  if (!tkAll.length) return;
  if ((TICK & 15) === 9 && tkBusy()) tkRule();
  let n = 0;
  for (let k = 0; k < tkAll.length; k++) {
    const v = tkAll[k]; if (!vehAlive(v)) { if (v.data.sink && v.state === "wreck") { tkSink(v, dt); n++; } continue; } n++; if (tkNap(v)) continue; const D = v.data, p = tkMan(v, 0), r = p ? rosterAt[p.slot] : undefined, i = tkKeys(v, p, r && r.alive ? r.pawn : undefined, dt);
    taApply.drive(v, i, dt, tkEnv(v)); D.fwd = i.fwd; D.keyed = !!(i.fwd || i.turn); if (p && D.keyed) { D.keyBy = p.slot; D.keyAt = TNOW; }
    if (D.S.rig) { D.rigAt = TNOW; if (!D.rigOn) tkFell(v); else if (p && i.fwd && Math.abs(D.S.v) > 60 && !D.str.stuck && !(D.shove && TNOW - D.shove.at <= CONFIG.TANK.FALL.SHOVE)) D.by = p.slot; } D.rigOn = D.S.rig;
    if ((D.S.rig || D.overT || D.sideT) && tkOver(v, dt)) continue; tkGuard(v); if (p) tkStuck(v, i, dt);
    if (D.S.impact > 60 && (!D.S.rig || TNOW - D.thudAt > 0.25)) { D.thudAt = TNOW; sndAt("tankbump", v.pose.pos); bump("tankBumps"); }
    if (D.S.hitBox && i.fwd && D.S.wallT > 0) { D.press += dt; if (D.press >= CONFIG.TANK.RULE.WRECK_PRESS) { D.press = 0; const w = tkAll.find((q) => q.box0 && q.box0.id === D.S.hitBox); if (w) { fxBoom(w.pose.pos); sndAt("wreckbreak", w.pose.pos); tkWreckGone(w); } } } else D.press = Math.max(0, D.press - dt * 0.5);
  }
  if (!n) return;
  for (let a = 0; a < tkAll.length; a++) for (let b = a + 1; b < tkAll.length; b++) {
    const A = tkAll[a], B = tkAll[b]; if ((A.data.nap && B.data.nap) || !vehAlive(A) || !vehAlive(B) || Math.abs(A.data.S.x - B.data.S.x) > 340 || Math.abs(A.data.S.y - B.data.S.y) > 340) continue;
    const k = CONFIG.TANK.PAIR.PARKED, rel = TC.pair(A.data.S, B.data.S, A.data.env, vehCrew(A) ? 1 : k, vehCrew(B) ? 1 : k); if (rel > 80) sndAt("tankbump", A.pose.pos); if (rel > 0) { tkShoved(A, B); tkShoved(B, A); }
  }
  tkPush();
  for (let k = 0; k < tkAll.length; k++) { const v = tkAll[k]; if (!vehAlive(v) || (v.data.nap && tkNap(v))) continue; tkPose(v, dt); tkAim(v, dt); tkMgRest(v, dt); v.boxAt = -1; }
}
function tkApply(dt) {
  for (let k = 0; k < tkAll.length; k++) {
    const v = tkAll[k], D = v.data; if (!vehAlive(v) || D.nap) continue; taApply.apply(v, dt); if (vehCrew(v)) { vehBody(v); if (v.seats[0].slot >= 0) tkZoom(v, dt); }
    const F = CONFIG.TANK.FX.DUST, sp = Math.abs(D.S.v); if (D.dust ? sp < F * 0.7 : sp > F) tkDust(v, !D.dust);
  }
  tkMoveMen();
}

// ------------------------------------------------------------------ camera and aim
// farther back on open ground, nearer in the streets; eased, and only after a second on the new ground
function tkZoom(v, dt) {
  const D = v.data, C = CONFIG.TANK.CAM, c = v.seats[0].cam, p = tkMan(v, 0); if (!p || p.bot || !p.cam || p.camMode !== "chase") return; const s = grSurf(D.S.x, D.S.y), open = s === 0 || s === 2;
  if (open === D.open) D.openAt = TNOW; else if (TNOW - D.openAt > 1) { D.open = open; D.openAt = TNOW; }
  const to = D.open ? C.OPEN : C.TOWN, step = Math.abs(C.OPEN[0] - C.TOWN[0]) / C.EASE * dt; if (Math.abs(c.back - to[0]) < 0.5) return;
  c.back += clampN(to[0] - c.back, -step, step); c.lift = C.TOWN[1] + (C.OPEN[1] - C.TOWN[1]) * (c.back - C.TOWN[0]) / ((C.OPEN[0] - C.TOWN[0]) || 1);
  try { p.cam.SetFollowConfig({ followEntity: vehAnchor(v), followOffset: c.pivot, cameraOffset: v3(-c.back, 0, c.lift), clipCameraOffset: true, cameraOffsetReturnStrength: c.ret }); } catch (e) {}
}
// the share of the camera's way back that is free: CS2 pulls it in at a wall behind the tank (clipCameraOffset) at once and lets it out again at the seat's `ret` a tick
function tkClip(v, c, B) {
  const D = v.data; if (!CONFIG.TANK.CAM.CLIP) return 1; if (D.clip === undefined) D.clip = D.clipTo = 1;
  if (((TICK + D.n) & 3) === 0) { const from = v3(D.camX, D.camY, D.camZ + c.pivot.z), end = vadd(vadd(from, B.f, -c.back), B.u, c.lift), tr = trace("cam", { start: from, end, ignoreEntity: ignoreFor(from, end, v.ent.hull), ignorePlayers: true }); D.clipTo = tr && tr.didHit && !tr.startedInSolid ? Math.max(0.05, tr.fraction) : 1; }
  D.clip = D.clipTo < D.clip ? D.clipTo : D.clip + (D.clipTo - D.clip) * c.ret; if (D.clip > 0.999) D.clip = 1; return D.clip;
}
// what lies under the crosshair: one line every 2nd tick, from beside the turret on, so nothing behind the tank counts
function tkAim(v, dt) {
  const D = v.data, S = D.S, V = D.V, p = tkMan(v, 0), r = p ? rosterAt[p.slot] : undefined; let aim = null;
  if (p && r && r.pawn && tkBusy()) {
    if (p.bot) aim = D.ai && D.ai.aim; else {
      const e = eyeOf(r.pawn), c = v.seats[0].cam; if (!D.eB || e.pitch !== D.eP || e.yaw !== D.eY) { D.eP = e.pitch; D.eY = e.yaw; D.eB = angleBasis({ pitch: e.pitch, yaw: e.yaw, roll: 0 }); }
      const B = D.eB, dir = B.f, u = B.u, q = tkClip(v, c, B), back = c.back * q, lift = c.lift * q, cam = v3(D.camX - dir.x * back + u.x * lift, D.camY - dir.y * back + u.y * lift, D.camZ + c.pivot.z - dir.z * back + u.z * lift), from = vadd(cam, dir, back); D.eye = e; D.cam = cam; afkLook(p, e);
      if (D.aimAt < 0 || ((TICK + D.n) & 1) === 0) { D.aimAt = TICK; const end = vadd(from, dir, 7000), tr = glTrace("gun", { start: from, end, ignoreEntity: ignoreFor(from, end, v.ent.hull), ignorePlayers: true }); let d = tr && tr.didHit ? tr.fraction * 7000 : 7000; const h = vehHit(from, vadd(from, dir, d), { team: 0, skip: v, r: 0 }); if (h) d *= h.t; D.aimD = d; }
      aim = vadd(from, dir, D.aimD);
    }
  }
  if (V !== S) { V.tyaw = S.tyaw; V.gpitch = S.gpitch; V.gun = S.gun; V.moved = true; TC.turret(V, dt * tankUp(v, "turret"), aim); S.tyaw = V.tyaw; S.gpitch = V.gpitch; S.gun = V.gun; S.onAim = V.onAim; } else TC.turret(S, dt * tankUp(v, "turret"), aim);
  D.aim = aim;
}
// how far a round falls on d u. TC.turret lays the gun that much higher, so on aim the round lands under his crosshair
function tkDrop(d) { const G = CONFIG.TANK.GUN, t = d / G.V; return 0.5 * G.G * t * t; }
// the red crosshair: where a round fired now would end, no farther than what he looks at once the gun is on it, as far as it flies while the turret still turns. Along its fall, wall and hull on the way included: the gun sits lower than the camera and does not see over everything it sees over
function tkMark(v) {
  const D = v.data, m = TC.muzzle(D.V), d = clampN(!D.aim ? 2000 : D.S.onAim ? dist3(m.pos, D.aim) : 7000, 400, 7000), n = SHED < 4 ? Math.min(4, Math.ceil(d / 1600)) : 0, at = (x) => { const q = vadd(m.pos, m.dir, x); q.z -= tkDrop(x); return q; };
  let a = m.trunnion; for (let k = 0; k <= n && n; k++) {
    const b = k ? at(d * k / n) : m.pos, tr = glTrace("gun", { start: a, end: b, ignoreEntity: ignoreFor(a, b, v.ent.hull), ignorePlayers: true }), h = vehHit(a, b, { team: 0, skip: v, r: 0 }), t = Math.min(tr && tr.didHit ? tr.fraction : 2, h ? h.t : 2);
    if (t <= 1) return vadd(a, vsub(b, a), t); a = b;
  }
  return at(d);
}

// ------------------------------------------------------------------ the guns
PJ.kind.shell = {
  move: "ballistic", v0: CONFIG.TANK.GUN.V, g: CONFIG.TANK.GUN.G, ents: "cf_shell_", life: CONFIG.TANK.GUN.LIFE, r: 0, air: false, trail: CONFIG.TANK.FX.TRAIL > 0, late: CONFIG.TANK.FX.TRAIL,
  onHit(pj, h) {
    const G = tkGun(), q = pj.tag || { from: h.pos, base: false }, d = dist3(q.from, h.pos), n = h.normal || v3(0, 0, 1); fxBoom(h.pos); sndAt("boomat", h.pos); bump("tankShells_" + h.kind);
    if (q.base && d > G.BASE_MAX) return;                            // out of its own base it reaches no farther
    if (h.kind === "veh" && h.v.kind === "tank" && vehFoe(h.v, pj.team) && !safeFrom(h.v.pose.pos, "tankshell", pj.team)) { tkHurtBy(h.v, "shell", h.face, pj.by); const p = pj.by >= 0 ? players.get(pj.by) : undefined; if (p && !p.bot && h.v.team !== pj.team && h.v.state !== "wreck") bump("tankTankHits"); }
    const k = 1 + (G.FAR[2] - 1) * clampN((d - G.FAR[0]) / (G.FAR[1] - G.FAR[0]), 0, 1); blast({ pos: h.pos, r0: G.R0, r1: G.R1, dmg: G.DMG * k, edge: G.EDGE * k, by: pj.by, team: pj.team, src: "tankshell", normal: n });
  },
};
function tkFire(v, p) {
  const G = tkGun(), D = v.data, m = TC.muzzle(D.V), B = [m.trunnion, m.pos]; let from = m.pos;
  // the barrel is long: with its end inside a wall or another hull the round goes off there
  const tr = glTrace("gun", { start: B[0], end: B[1], ignoreEntity: ignoreFor(B[0], B[1], v.ent.hull), ignorePlayers: true }, true); if ((tr && tr.didHit) || vehHit(B[0], B[1], { team: 0, skip: v, r: 0 })) from = m.trunnion;
  const inB = inBase(p, v.pose.pos), pj = pjFire({ kind: "shell", pos: from, dir: m.dir, by: p.slot, team: v.team, owner: v, show: m.pos, tag: { from: v.pose.pos, base: inB } }); if (!pj) return false;
  D.load = G.RELOAD * tankUp(v, "reload"); D.reload = TNOW + D.load; D.clack = D.reload - 1; p.safe.until = -1; p.fightAt = TNOW; bump("tankShots");
  if (CONFIG.TANK.FX.KICK > 0 && SHED < 4) D.kick = { at: TNOW, dir: m.dir, lean: !tkMenBy(v) };
  if (from === m.pos) tkBlast(v, m); sndAt("tankfire", m.pos); return true;      // a muzzle in a wall: the burst is all that is seen, no fire on the wall's other side
}
// ------------------------------------------------------------------ what a shot looks like: CONFIG.TANK.FX
// cf_fx_shot_<side>_<n> hangs on the barrel (taHang) and plays the whole shot, cf_fx_shotdust_<k> (field) or cf_fx_shotpave_<k> (street, road, yard, ford) the dust it blows off the ground. An effect that was started stays
// started until it is stopped, and a second Start does nothing: so each is stopped STOP s later, or right before the next shot. A Stop and a Start in one tick cancel out: then the Start waits a tick (offAt). On a map without them: the stock flash
function tkBlast(v, m) {
  const D = v.data, F = CONFIG.TANK.FX, e = F.SHOT ? live(v.ent.shot) : undefined; if (!e) { fxMuzzle(m.pos, angOf(m.dir)); return; }
  const a = angOf(m.dir); if (D.fxTill) tkBlastOff(v); if (!D.hung) { try { e.Teleport({ position: m.pos, angles: a }); } catch (err) {} }
  fireEnt(e, "Start", undefined, D.offAt === TNOW || !D.hung ? 0.02 : 0); D.fxAt = TNOW; D.fxTill = TNOW + F.STOP; bump("tankBlasts");
  const g = SHED < 4 ? tkBlown(m, a) : null, d = g ? (grSurf(g.x, g.y) ? live(v.ent.shotpave) : undefined) || live(v.ent.shotdust) : undefined; if (!d) return;
  try { d.Teleport({ position: g, angles: { pitch: 0, yaw: a.yaw, roll: 0 } }); } catch (err) { return; }
  D.blown = d; fireEnt(d, "Start", undefined, 0.02); bump("tankDust");
}
function tkBlastOff(v) {
  const D = v.data; if (!D.fxTill) return; const L = [v.ent.shot, D.blown], late = TNOW - D.fxAt < 0.04; D.fxTill = 0; D.offAt = TNOW; D.blown = null;
  for (const e of L) { fireEnt(e, "Stop"); if (late) fireEnt(e, "Stop", undefined, 0.04); }      // lost in the tick of its shot: a Start is still on its way
}
// where the blast meets the ground: a little ahead of the muzzle, else right under it, by the tanks' own ground; null = too high, too steep, or ground it does not know
function tkBlown(m, a) {
  const F = CONFIG.TANK.FX; if (!F.GROUND || -a.pitch > F.UP) return null; const c = Math.cos(a.yaw * D2R), s = Math.sin(a.yaw * D2R);
  for (const d of [F.AHEAD, 0]) { const x = m.pos.x + c * d, y = m.pos.y + s * d, z = grHeight(x, y), h = m.pos.z - z; if (!(h > 8) || grSurf(x, y) >= 5) continue; return h > F.TOP ? null : v3(x, y, z); }
  return null;
}
// a man close enough to touch the hull before the kick is over: then it does not lean, for he may stand on it
function tkMenBy(v) {
  const S = v.data.V, M = CONFIG.TANK.FX.MEN, L = tkNearMen; for (let i = 0; i < L.length; i++) { const r = L[i], dx = r.pos.x - S.x, dy = r.pos.y - S.y; if (r.alive && !r.p.seat && Math.abs(dx * S.c + dy * S.s) < tkSpec.HL + M && Math.abs(dy * S.c - dx * S.s) < tkSpec.HW + M) return true; }
  return false;
}
// nobody at the roof gun: it swings to the turret's front and then turns, tips and leans with it (it kept its direction in the world: skink52, 23 Dec)
function tkMgRest(v, dt) {
  const D = v.data, g = D.mg; if (v.seats[1].slot >= 0) { g.rest = false; return; }
  const to = wrap180(D.S.yaw + D.S.tyaw), st = CONFIG.TANK.TURRET.REST * dt; if (g.rest) { g.yaw = to; g.pitch = 0; return; }
  const d = wrap180(to - g.yaw); g.yaw = wrap180(g.yaw + clampN(d, -st, st)); g.pitch -= clampN(g.pitch, -st, st); g.rest = Math.abs(d) <= st && !g.pitch;
}
// the roof gun's yaw held inside its arc on the turret
function tkMgArc(D, yaw) { const t = D.S.yaw + D.S.tyaw, Y = CONFIG.TANK.MG.YAW; return wrap180(t + clampN(wrap180(yaw - t), -Y, Y)); }
function tkMg(v, dt) {
  const D = v.data, G = CONFIG.TANK.MG, g = D.mg, p = tkMan(v, 1), r = p ? rosterAt[p.slot] : undefined; if (!p || !r || !r.alive || !r.pawn) { if (g.st.heat > 0) gunTick(g.st, G, false, dt); return; }
  let firing = false, out = false;
  if (p.bot) { const o = aiGunner(g.ai, vadd(TC.mgPos(D.V), v3(0, 0, 1), 12), D.S.yaw + D.S.tyaw, G.YAW, G.UP, G.DOWN, p.team), a = angOf(o.dir), st = 160 * dt; g.yaw = tkMgArc(D, g.yaw + clampN(wrap180(a.yaw - g.yaw), -st, st)); g.pitch += clampN(clampN(a.pitch, -G.UP, G.DOWN) - g.pitch, -st, st); firing = o.fire && Math.abs(wrap180(a.yaw - g.yaw)) < 4; }
  else {
    if (tkSeatKey(v, p, r.pawn, 1)) return;
    const e = eyeOf(r.pawn), pi = wrap180(e.pitch); g.yaw = tkMgArc(D, e.yaw); g.pitch = clampN(pi, -G.UP, G.DOWN); out = pi !== g.pitch || Math.abs(wrap180(e.yaw - g.yaw)) > 0.1; afkLook(p, e); firing = tkBusy() && inHeld(p, IN.ATTACK) && !out;
    if (((TICK + p.slot) & 7) === 0) drawSight(p, { cam: null, xhair: g.st.locked ? "hot" : out ? "limit" : "show", heat: g.st.heat });
  }
  if (!gunTick(g.st, G, firing, dt)) return;
  const m = TC.mgPose(D.V, g.yaw, g.pitch), eye = local(m.pos, m.B, [-34, 0, 15]), dir = spreadDir(m.B.f, G.CONE); p.safe.until = -1; p.fightAt = TNOW; bump("mgRounds");
  const far = hitscan({ pos: eye, dir, range: G.RANGE, by: p.slot, team: p.team, dmg: G.DMG, src: "roofmg", ignore: r.pawn, veh: 0, air: G.DMG * G.GUNSHIP, skip: v });
  if (g.st.shots & 1) { const mz = local(m.pos, m.B, [52, 0, 4]); fxMuzzle(mz, m.ang); tracer(mz, dir, far); } sndAt("mgfire", m.pos);
}
function tkShoot(dt) {
  for (let k = 0; k < tkAll.length; k++) {
    const v = tkAll[k]; if (!vehAlive(v)) continue; const D = v.data; if (D.fxTill && TNOW >= D.fxTill) tkBlastOff(v); if (D.nap && !D.clack && !(D.mg.st.heat > 0)) continue; const p = tkMan(v, 0);
    if (D.clack && TNOW >= D.clack) { D.clack = 0; sndWarn("tankreload", { pos: v.pose.pos, r: CONFIG.TANK.NEARBY.RELOAD, team: otherTeam(v.team), id: v.id }); }
    if (p && tkBusy()) {
      const want = p.bot ? !!D.ai && D.ai.fire : inHeld(p, IN.ATTACK); if (want && TNOW >= D.reload) tkFire(v, p);
      const own = !p.bot && (p.xhGun || CONFIG.TANK.OWN_XHAIR); if (own && (((TICK + p.slot) & 15) === 0 || !p.xhOk)) { tkHands(p); tkOwnGun(p, pawnOf(p.slot)); }      // G drops it, CS2 may put it away
      // his own crosshair is where he aims, the red one is where the round lands. Every 4 ticks, every 2 while he turns fast or the turret still follows
      if (!p.bot && D.cam && (((TICK + p.slot) & 3) === 0 || (((TICK + p.slot) & 1) === 0 && (!D.S.onAim || !D.seen || Math.abs(wrap180(D.eye.yaw - D.seen.yaw)) + Math.abs(wrap180(D.eye.pitch - D.seen.pitch)) > 1)))) {
        D.seen = D.eye; D.mark = tkMark(v); drawSight(p, { cam: { pos: D.cam, ang: D.eye, focal: CONFIG.HUD.SIGHT.FOCAL }, xhair: p.xhOk ? "off" : "plain", mark: TNOW < D.reload ? "load" : "ready", pips: { gun: D.mark } });
      }
    }
    const g = tkMan(v, 1); if (g && !g.bot && ((TICK + g.slot) & 15) === 0) tkHands(g, false, v.seats[1].knife); tkMg(v, dt);
  }
  if (tkGunLate.length) tkGunLater();
}

// ------------------------------------------------------------------ warnings, bay
// each man hears the nearest crewed enemy tank, at three distances; the nearest one also shows where it is
/** @type {number[][]} */ let tkTurn = [];                 // for each tick of the round of `span`: the slots that are asked then
function tkWarn() {
  const N = CONFIG.TANK.NEARBY, span = Math.max(1, Math.round(N.EVERY * 64)); let some = false; for (let i = 0; i < tkAll.length && !some; i++) some = vehAlive(tkAll[i]) && vehCrew(tkAll[i]) > 0; if (!some) return;
  if (span !== tkTurn.length) { tkTurn = []; for (let i = 0; i < span; i++) tkTurn.push([]); for (let i = 0; i < 64; i++) tkTurn[(span - (i * 7) % span) % span].push(i); } const due = tkTurn[TICK % span];
  for (let i = 0; i < due.length; i++) {
    const r = rosterAt[due[i]]; if (!r || r.p.bot || !r.alive || !r.p.deployed || r.team < T) continue; let best = null, bd = N.R[2] + N.KEEP;
    for (const v of tkAll) if (vehAlive(v) && v.team !== r.team && vehCrew(v)) { const d = dist3(v.pose.pos, r.pos); if (d < bd) { bd = d; best = v; } }
    const was = tkHeard.has(r.slot) ? tkHeard.get(r.slot) : 9; let lv = 9; for (let i = 2; i >= 0; i--) if (bd < N.R[i] + (was <= i ? N.KEEP : 0)) lv = i;
    if (!best || lv > 2) { tkHeard.delete(r.slot); continue; }
    tkHeard.set(r.slot, lv); sndWarn("tanknear", { pos: best.pose.pos, p: r.p, r: N.R[lv], level: lv, team: r.team, id: best.id }); if (lv === 0 && !r.p.seat) edgeArcAt(r.p, best.pose.pos, "tank", N.EVERY + 0.1); bump("tankNear" + lv);
  }
}
function tkBays() {      // 4 Hz: a tank that stands in a bay of its side or a neutral one, not under fire
  for (const v of tkAll) { if (!vehAlive(v) || v.hp >= v.hpMax || TNOW - v.hitAt < 4 || Math.abs(v.data.S.v) > 60) continue; for (const b of LAYOUT.bays || []) if ((!teamOfSide(b.side) || teamOfSide(b.side) === v.team) && Math.hypot(b.at[0] - v.pose.pos.x, b.at[1] - v.pose.pos.y) < Math.max(b.r || 0, CONFIG.TANK.BAY.R)) { tkRepair(v, v.hpMax * CONFIG.TANK.BAY.RATE / 4); break; } }
}

// ------------------------------------------------------------------ the driver that is a bot: along the tank roads to the flag that needs it, stops to shoot. CONFIG.TANK.AI.ON
/** @type {any} */ let tkRoads = null;
function tkRoadNet() {
  if (tkRoads) return tkRoads; const R = LAYOUT.roads || { nodes: [], edges: [] }, N = R.nodes.map((q) => ({ x: q[0], y: q[1], to: /** @type {number[]} */ ([]) })), lost = [];
  const join = (a, b) => { N[a].to.push(b); N[b].to.push(a); };
  for (const [a, b, w] of R.edges) {
    if (!N[a] || !N[b] || (w && w < 250)) continue; const via = tkRoadVia(N[a], N[b]); if (!via) { lost.push(a + "-" + b); continue; }
    let from = a; for (const q of via) { N.push({ x: q[0], y: q[1], to: [] }); join(from, N.length - 1); from = N.length - 1; } join(from, b);
  }
  if (lost.length) logOnce("tankroads", "tank roads with no way through: " + lost.join(" ")); return (tkRoads = N);
}
// the drivable line along a road, clear of drops as well (grSafe): straight, or round what stands on it, up to 240 u to either side. [] = straight, null = no way
function tkRoadVia(a, b) {
  const l = Math.hypot(b.x - a.x, b.y - a.y), n = Math.max(2, Math.ceil(l / 60)), ux = (b.x - a.x) / l, uy = (b.y - a.y) / l, W = 13, M = 6, need = 76, at = (i, k) => [a.x + ux * l * i / n - uy * (k - M) * 40, a.y + uy * l * i / n + ux * (k - M) * 40];
  /** @type {number[][]} */ const P = []; let C = new Array(W).fill(1e9); C[M] = 0;
  for (let i = 1; i <= n; i++) {
    const D = new Array(W).fill(1e9), from = new Array(W).fill(-1);
    for (let k = 0; k < W; k++) { const q = at(i, k), c = grSafe(q[0], q[1]); if (c < need && i < n) continue; for (let j = Math.max(0, k - 1); j <= Math.min(W - 1, k + 1); j++) { const d = C[j] + Math.abs(k - M) * 0.2 + Math.abs(k - j) + Math.max(0, 120 - c) * 0.05; if (C[j] < 1e9 && d < D[k]) { D[k] = d; from[k] = j; } } }
    C = D; P.push(from);
  }
  if (C[M] >= 1e9) return null; const K = [M]; for (let i = n - 1, k = M; i >= 0; i--) K.unshift(k = P[i][k]);
  /** @type {number[][]} */ const out = []; for (let i = 1; i < n; i++) if (K[i + 1] - K[i] !== K[i] - K[i - 1]) out.push(at(i, K[i])); return out;
}
function tkNodeNear(x, y) { const N = tkRoadNet(); let b = -1, bd = 1e9; for (let i = 0; i < N.length; i++) { const d = Math.hypot(N[i].x - x, N[i].y - y); if (N[i].to.length && d < bd) { bd = d; b = i; } } return b; }
// 0 for every node that hangs together with node a
function tkReach(a) { const N = tkRoadNet(), D = N.map(() => 1e9), Q = [a]; D[a] = 0; while (Q.length) for (const w of N[/** @type {number} */ (Q.pop())].to) if (D[w]) { D[w] = 0; Q.push(w); } return D; }
// shortest way from node to node; ban = an edge that did not work out
function tkWay(a, b, ban) {
  const N = tkRoadNet(), D = N.map(() => 1e9), P = N.map(() => -1), done = N.map(() => false); D[a] = 0;
  for (;;) { let u = -1; for (let i = 0; i < N.length; i++) if (!done[i] && D[i] < 1e9 && (u < 0 || D[i] < D[u])) u = i; if (u < 0 || u === b) break; done[u] = true; for (const w of N[u].to) { const d = D[u] + Math.hypot(N[u].x - N[w].x, N[u].y - N[w].y) + (ban && ban.includes(u * 1000 + w) ? 6000 : 0); if (d < D[w]) { D[w] = d; P[w] = u; } } }
  if (D[b] >= 1e9) return []; const out = [b]; for (let u = b; P[u] >= 0; u = P[u]) out.unshift(P[u]); return out;
}
function tkAiPlan(v, A) {
  const S = v.data.S, w = planFor(v.team).w; const from = tkNodeNear(S.x, S.y); let best = null, bs = -1; if (from < 0) return; for (const f of flags) { if (!f.active || f.id === A.last) continue; const n = tkNodeNear(f.pos.x, f.pos.y), s = ((w[f.id] || 0) + 0.02) / (1 + dist2(f.pos, v.pose.pos) / 4000); if (n >= 0 && s > bs && tkReach(from)[n] < 1e9) { bs = s; best = f; } }
  if (!best) return; A.goal = best.id; A.way = tkWay(from, tkNodeNear(best.pos.x, best.pos.y), A.ban); A.i = 0; const N = tkRoadNet();
  if (A.way.length > 1) { const a = N[A.way[0]], b = N[A.way[1]], l = Math.hypot(b.x - a.x, b.y - a.y) || 1, t = ((S.x - a.x) * (b.x - a.x) + (S.y - a.y) * (b.y - a.y)) / l; if (t > 0) A.i = 1; }      // already past the first node
}
function tkAiDrive(v, p, dt) {
  const D = v.data, S = D.S, K = CONFIG.TANK.AI, A = D.ai || (D.ai = { way: [], i: 0, ban: [], goal: "", last: "", stay: 0, back: 0, turn: 0, still: 0, aim: null, fire: false, tgt: null, since: 0, look: 0 }), i = tkIn, N = tkRoadNet(); tkAiShoot(v, p, A);
  if (A.back > 0) { A.back -= dt; i.fwd = -1; i.turn = A.back > 0.4 ? A.turn : 0; return i; }
  if (A.tgt && A.tgt.v && TNOW - A.since < 12) return i;                                            // stands and fights a tank
  if (!A.way.length) { if (TNOW >= A.stay) { tkAiPlan(v, A); if (!A.way.length) A.stay = TNOW + 3; } return i; }
  const n = N[A.way[A.i]], pre = A.i > 0 ? N[A.way[A.i - 1]] : null, dn = Math.hypot(n.x - S.x, n.y - S.y), end = A.i >= A.way.length - 1;
  if (dn < (end ? 300 : K.REACH) || (pre && !end && (S.x - n.x) * (n.x - pre.x) + (S.y - n.y) * (n.y - pre.y) > 0)) { if (end) { A.way = []; A.last = A.goal; A.stay = TNOW + K.STAY; } else A.i++; return i; }
  // a point ahead on the line between the nodes, so it comes back to the middle of the street
  let tx = n.x, ty = n.y; const look = clampN(Math.abs(S.v) * 0.8, 180, 320);
  if (pre) { const l = Math.hypot(n.x - pre.x, n.y - pre.y) || 1, t = ((S.x - pre.x) * (n.x - pre.x) + (S.y - pre.y) * (n.y - pre.y)) / l; let u = t + look; if (u < l) { tx = pre.x + (n.x - pre.x) * u / l; ty = pre.y + (n.y - pre.y) * u / l; } else if (!end) { const q = N[A.way[A.i + 1]], m = Math.hypot(q.x - n.x, q.y - n.y) || 1; u = Math.min(u - l, m); tx = n.x + (q.x - n.x) * u / m; ty = n.y + (q.y - n.y) * u / m; } }
  const err = wrap180(Math.atan2(ty - S.y, tx - S.x) * R2D - S.yaw), q = !end && N[A.way[A.i + 1]], bend = q && dn < K.SLOW_R ? Math.abs(wrap180((Math.atan2(q.y - n.y, q.x - n.x) - Math.atan2(n.y - S.y, n.x - S.x)) * R2D)) : 0;
  i.turn = clampN(err / 10, -1, 1); i.fwd = Math.abs(err) > 40 ? 0 : bend > 40 ? 0.5 : bend > 15 ? 0.75 : 1; if (!i.fwd && Math.abs(S.v) > 30) i.stop = true;
  A.still = Math.abs(S.v) < 15 && Math.abs(S.w) < 5 ? A.still + dt : 0;
  if (A.still > K.STUCK) { A.still = 0; if (S.blocked !== "man") { A.back = 1.6; A.turn = Math.random() < 0.5 ? 1 : -1; if (pre) A.ban = A.ban.slice(-3).concat(A.way[A.i - 1] * 1000 + A.way[A.i]); A.way = []; A.stay = 0; bump("tankAiStuck"); } }
  return i;
}
function tkAiShoot(v, p, A) {
  const D = v.data, K = CONFIG.TANK.AI; A.fire = false;
  if (TNOW >= A.look) {
    A.look = TNOW + 0.5; const from = vadd(TC.turretPose(D.V).pos, v3(0, 0, 1), 40); let t = null, bd = K.RANGE;
    for (const q of tkAll) if (vehAlive(q) && q.team !== v.team && vehCrew(q)) { const d = dist3(q.pose.pos, v.pose.pos); if (d < bd) { const c = vadd(q.pose.pos, v3(0, 0, 1), 50), tr = glTrace("ai", { start: from, end: c, ignoreEntity: ignoreFor(from, c, v.ent.hull), ignorePlayers: true }); if (tr && (!tr.didHit || tr.fraction > 0.97)) { bd = d; t = { v: q }; } } }
    if (!t) { const r = aiPickTarget(from, D.S.yaw + D.S.tyaw, 180, CONFIG.TANK.TURRET.UP, CONFIG.TANK.TURRET.DOWN, v.team, K.RANGE); if (r && dist2(r.pos, v.pose.pos) > 320) t = { r }; }
    if (!t !== !A.tgt || (t && A.tgt && (t.v !== A.tgt.v || t.r !== A.tgt.r))) A.since = TNOW; A.tgt = t;
  }
  const t = A.tgt; if (!t || (t.v && !vehAlive(t.v)) || (t.r && !t.r.alive)) { A.tgt = null; A.aim = local(taPos(D.V), D.V.B, [3000, 0, 70]); return; }
  const at = t.v ? vadd(t.v.pose.pos, v3(0, 0, 1), 45) : v3(t.r.pos.x, t.r.pos.y, t.r.pos.z + 20), fly = dist3(at, v.pose.pos) / CONFIG.TANK.GUN.V, w = t.v ? t.v.vel : t.r.vel; A.aim = vadd(at, w, fly);
  A.fire = D.S.onAim && TNOW - A.since > K.REACT && TNOW >= D.reload;
}

mod({
  name: "tank", order: 6, drive: tkDrive, apply: tkApply, shoot: tkShoot,
  load() { tkRoads = null; tkTrial = null; if (CONFIG.TANK.AI.ON && grOk) tkRoadNet(); if (grOk) for (const t of LAYOUT.tanks || []) grHomeSeed(t.at[0], t.at[1]); tkHeard.clear(); tkNearMen = []; tkRoom.length = 0; },
  tick() { if (grOk) grHomeRun(40); if (tkTrial) tkTrialRun(); tkWarn(); if ((TICK & 15) === 3) tkBays(); if ((TICK & 15) === 11) for (const v of tkAll) if (vehAlive(v)) tkHog(v); if ((TICK & 15) === 7 && tkBusy()) for (const v of tkAll) if (vehAlive(v)) tkStrand(v); },
  hud(p) {
    const S = p.seat, v = S && S.v; if (!v || v.kind !== "tank") return; const D = v.data, mate = tkMan(v, 1 - S.i);
    drawVehicle(p, { hp: v.hp / v.hpMax, reload: S.i ? undefined : tkReloadFrac(v), heat: S.i ? D.mg.st.heat : undefined, limp: tkLimp(v), turret: wrap180(D.S.tyaw), ammo: CONFIG.TANK.GUN.AMMO, seats: [S.i, mate ? mate.name || 1 : 0] });
  },
  reset() { for (const v of tkAll) { prDrop("tank" + v.id); tkHum(v, false); tkDust(v, false); tkBlastOff(v); v.state = "none"; v.box0 = null; v.timers.spawnAt = 0; } tkAll.length = 0; tkMemo.length = 0; tkActs.acts.length = 0; tkHeard.clear(); },
  leave(p) { tkMemo[p.slot] = undefined; tkHeard.delete(p.slot); },
  aiRoles(team) {
    if (!CONFIG.TANK.AI.ON) return []; /** @type {any[]} */ const L = [];
    for (const v of tkAll) { if (v.team !== team || !vehAlive(v)) continue; const q = tkMan(v, 0), key = "tank" + v.id; L.push({ key, need: !q || q.aiRole === key ? 1 : 0, near: v.pose.pos, take: (p, pawn) => vehEnter(p, pawn, v, 0), release: (p) => { if (p.seat && p.seat.v === v) vehLeave(p, pawnOf(p.slot), "key"); } }); }
    return L;
  },
  save() { return tkAll.map((v) => ({ id: v.id, st: v.state, x: v.data.S.x, y: v.data.S.y, yaw: v.data.S.yaw, hp: v.hp, wait: Math.max(0, v.timers.spawnAt - TNOW), pt: tpSave(v) })); },
  restore(L) { for (const o of L || []) { const v = tkAll.find((q) => q.id === o.id); if (!v) continue; v.timers.spawnAt = TNOW + (+o.wait || 0); if ((o.st === "ready" || o.st === "live") && vehRespawn(v, true)) { v.data.fresh = null; v.hp = clampN(+o.hp || v.hpMax, 1, v.hpMax); if (grClear(o.x, o.y) > tkSpec.HW) { v.pose.pos = v3(o.x, o.y, tkGround([o.x, o.y, 0])); taApply.reset(v, { x: o.x, y: o.y, z: v.pose.pos.z, yaw: +o.yaw || 0 }); tkPose(v, 1); } tpRestore(v, o.pt); } } },
  counts() { return { tanks: tkAll.filter(vehAlive).length, crew: tkAll.reduce((n, v) => n + vehCrew(v), 0) }; },
});
