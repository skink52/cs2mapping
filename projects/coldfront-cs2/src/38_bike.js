// ------------------------------------------------------------------ 38_bike: the motorbikes in play (docs/SCRIPT_BIKE.md; CONFIG.BIKE)
// W S A D drive, E on or off; the passenger aims with the mouse and fires his own class weapon (MOUSE1, R loads). The men themselves are hidden like a tank's driver; everybody sees two figures:
// an invisible carrier (rig_d, rig_p) holds the riding pose, a figure bonemerged on it wears the man's own model (seen in CS2 in the lab map, way a). No part is solid to men; the script pushes them.
// Bullets are judged by the script's own boxes on the way from the shooter's eye to where CS2 says the bullet struck, so it does not matter which prop CS2 names.
const BK_PARTS = ["body", "fork", "wheel_f", "wheel_r", "rig_d", "rig_p", "fig_d", "fig_p", "hit", "stand", "cam", "smoke", "snd"], BK_MUST = ["body", "fork", "wheel_f", "wheel_r", "rig_d", "rig_p", "fig_d", "fig_p"], BK_BIKE = BK_MUST.slice(0, 4);
/** @type {any[]} */ const bkAll = [];
/** @type {{ e: any, by: number, team: number, pos: V, at: number }[]} */ const bkFrags = [];
/** @type {number[]} */ const bkRan = [];                  // by slot: when a bike hit him last
/** @type {number[]} */ const bkShotAt = [], bkImpactAt = [];
const BK_NONE = { fwd: 0, turn: 0, slow: false }, bkIn = { fwd: 0, turn: 0, slow: false }, BK_LEVEL = { pitch: 0, yaw: 0, roll: 0 };
const bkMan = (v, i) => (v.seats[i].slot >= 0 ? players.get(v.seats[i].slot) : undefined);
const bkStands = (v) => vehAlive(v) && !vehCrew(v) && !v.data.S.v && !v.data.S.air;      // parked, nobody on it: on its side stand
const bkSpeed = (v) => Math.abs(v.data.S.v);
const bkBusy = () => game.phase === "battle" && !game.over;

vehKind({
  kind: "bike", count: CONFIG.BIKE.COUNT, reach: 80, leaveKey: false, pay: { event: "bike", assist: "bikeassist" },
  make(team, n) {
    const C = CONFIG.BIKE, id = sideOf(team) + n, old = bkAll.findIndex((q) => q.id === "b" + id); if (old >= 0) bkAll.splice(old, 1);
    if (!C.ON) return null; const park = (LAYOUT.bikes || []).find((b) => b.id === id); if (!park || !grOk) { logOnce("bikes", "no parking places for motorbikes in the layout: none come"); return null; }
    const M = Object.assign({}, C.MODEL, (LAYOUT.models || {})["bike_" + sideOf(team)]), tag = "cf_bike_" + sideOf(team) + "_" + n;
    const v = vehNew("bike", "b" + id, team, C.HP, [["driver", C.CAM.D], ["pillion", C.CAM.P]].map(([key, c]) => ({ key, exposed: false, cam: { mode: "chase", ent: tag + "_hit", pivot: v3(0, 0, c[0]), back: c[1], lift: c[2], ret: C.CAM.RET }, body: (q) => ({ pos: q.pose.pos, ang: { pitch: 0, yaw: q.data.S.yaw, roll: 0 } }) })));
    for (const k of BK_PARTS) { const e = ent(tag + "_" + k); if (e) v.ent[k] = e; }
    for (const k of BK_MUST) if (!v.ent[k]) { logOnce("bikes", "no " + tag + "_" + k + " on this map: a motorbike that is not whole stays away"); return null; }
    v.ent.hull = v.ent.body; hitIgnore.push({ ent: v.ent.body, v }); if (v.ent.hit) hitIgnore.push({ ent: v.ent.hit, v });
    v.home0 = park; v.data = { n, tag, M, S: BC.make(C, M, { x: park.at[0], y: park.at[1], z: PARK_Z, yaw: park.yaw || 0 }), env: { clear: grClear, height: grHeight, surf: grSurf, boxes: /** @type {any[]} */ ([]), no: (x, y) => inSafe(otherTeam(team), v3(x, y, 0)) },
      ang: {}, clip: ["", ""], bod: ["S", "S"], still: 9, emptyAt: 0, padAt: 0, dry: /** @type {V[]} */ ([]), fig: ["", ""], hum: false, smoke: false, stand: false, gun: null, saidE: -9, bumpAt: -9, near: /** @type {any[]} */ ([]) };
    fireEnt(v.ent.snd, "StopSound"); fireEnt(v.ent.smoke, "Stop"); bkPark(v); bkAll.push(v); return v;
  },
  canEnter: () => (bkBusy() ? "" : "NO"),
  onEnter(v, s, p, pawn) {
    const D = v.data, i = v.seats.indexOf(s); D.emptyAt = 0; D.still = 0; if (i) D.gun = bkGunOf(p); else bkHum(v, true);
    bkFigure(v, i, pawn); bump("bikeSeats"); if (!p.bot) hintOnce(p, "bike" + i, i ? "MOUSE1  FIRE" : "E  GET OFF");
  },
  onLeave(v, s, p) {
    const D = v.data, i = v.seats.indexOf(s); if (i) { if (D.gun && D.gun.till && TNOW >= D.gun.till) bkLoaded(D.gun); D.gun = null; } else bkHum(v, false);
    bkFigureOff(v, i); if (!vehCrew(v)) D.emptyAt = TNOW; D.still = 0;
  },
  boxes: (v) => bkBoxes(v), face: () => "side", exits: (v, s) => bkBeside(v, s),
  home: (v) => ({ pos: v3(v.home0.at[0], v.home0.at[1], bkGround(v.home0.at)), ang: { pitch: 0, yaw: v.home0.yaw || 0, roll: 0 } }),
  clear(v, h) {
    const D = v.data; for (const q of vehs) if (q !== v && q.state !== "none" && q.kind !== "gunship" && dist2(q.pose.pos, h.pos) < (q.kind === "bike" ? 60 : 190) && Math.abs(q.pose.pos.z - h.pos.z) < 200) return false;
    let man = null; for (const r of roster) if (r.alive && r.p.deployed && !r.p.hidden && dist3(r.pos, h.pos) < 44) man = r.p; if (!man) { D.padAt = 0; return true; }
    if (!D.padAt) D.padAt = TNOW; toast(man, "STAND CLEAR", 1); return TNOW - D.padAt > 3;      // it is not solid to him: nobody keeps it from coming
  },
  onRespawn(v) {
    const D = v.data, P = v.pose; BC.put(D.S, { x: P.pos.x, y: P.pos.y, z: P.pos.z, yaw: P.ang.yaw }); Object.assign(D, { still: 0, emptyAt: 0, padAt: 0, fig: ["", ""], clip: ["", ""], ang: {} }); D.dry.length = 0; bkSmoke(v, false); for (const k of BK_BIKE) fireEnt(v.ent[k], "Skin", 0);
    bkPose(v, 1); bkDraw(v, true); for (const [k, at] of [["smoke", D.M.smoke], ["snd", [0, 0, 20]]]) { const e = v.ent[k]; if (!e) continue; try { e.SetParent(undefined); e.Teleport({ position: local(v.pose.pos, v.pose.B, at), angles: v.pose.ang }); e.SetParent(v.ent.body); } catch (err) {} }
    prAdd({ id: v.id, kind: "bike", pos: v.pose.pos, r: CONFIG.BIKE.USE.R, prio: 70, z: 90, solid: 60, eyeZ: 30, can: (p) => ["BIKE", "BACK SEAT", ""][bkSeatFor(v, p)], use: (p, pawn) => { const i = bkSeatFor(v, p); if (i < 2) vehEnter(p, pawn, v, i); } });
  },
  // the riders of a bike are thrown, not killed with it: called by vehKill before it empties the seats
  eject(v, by, src) { bkThrow(v, v.data.S.wet ? 0 : CONFIG.BIKE.THROW.DMG, by, src); },
  onDeath(v) {
    const D = v.data, S = D.S; prDrop(v.id); bkHum(v, false); bkSmoke(v, !S.wet); D.gun = null; for (const k of BK_BIKE) fireEnt(v.ent[k], "Skin", D.M.burnt); if (!S.wet) { fxBoom(vadd(v.pose.pos, v3(0, 0, 1), 20)); sndAt("boom", v.pose.pos); }
    S.v = S.w = S.steer = 0; S.air = false; S.z = bkGround([S.x, S.y, S.z]); bkPose(v, 1, 82); bkDraw(v, true); v.timers.spawnAt = TNOW + CONFIG.BIKE.RULE.RESPAWN;
  },
  // a round of the script's guns, a blast: called by 10_util.js hitscan and 42_blast.js
  shot(h, o) { if (o.team !== h.v.team) bkShot(h.v, h.part, h.point, o.dmg, o.by, o.src, undefined); },
  blast: (v, o, hits) => bkBlast(v, o, hits),
});
function bkGround(at) { const g = grHeight(at[0], at[1]); return Number.isFinite(g) ? g : at[2] || 0; }
function bkHum(v, on) { if (v.data.hum !== on) { v.data.hum = on; sndLoop(v.data.tag.slice(3), "engine", on); } }
function bkSmoke(v, on) { if (v.data.smoke !== on) { v.data.smoke = on; fireEnt(v.ent.smoke, on ? "Start" : "Stop"); } }
// 0 = the driver's seat is his, 1 = the back seat, 2 = none
function bkSeatFor(v, p) { return !vehAlive(v) || v.team !== p.team || p.seat || p.bot || !bkBusy() || bkSpeed(v) > 60 ? 2 : v.seats[0].slot < 0 ? 0 : v.seats[1].slot < 0 ? 1 : 2; }

// ------------------------------------------------------------------ the pose, the parts, the figures
// lie = degrees it lies over, for the wreck. On its stand it leans to the left (roll is + to the right); without the stand's prop it stands upright
function bkPose(v, dt, lie) {
  const D = v.data, S = D.S, a = { pitch: S.pitch, yaw: S.yaw, roll: lie ? -lie : !bkStands(v) ? -S.lean : v.ent.stand ? -D.M.stand_lean : 0 };
  v.pose = { pos: v3(S.x, S.y, lie ? S.z + 7 : S.z), ang: a, B: angleBasis(a) }; v.vel = lie ? v3(0, 0, 0) : v3((S.x - S.ox) / dt, (S.y - S.oy) / dt, (S.z - S.oz) / dt); v.w = S.w; v.boxAt = -1; prMove(v.id, v.pose.pos);
}
function bkSpin(x, k, deg) { const c = Math.cos(deg * D2R), s = Math.sin(deg * D2R), d = vdot(x, k) * (1 - c); return v3(x.x * c + (k.y * x.z - k.z * x.y) * s + k.x * d, x.y * c + (k.z * x.x - k.x * x.z) * s + k.y * d, x.z * c + (k.x * x.y - k.y * x.x) * s + k.z * d); }
function bkTurned(B, k, deg) { return deg ? { f: bkSpin(B.f, k, deg), l: bkSpin(B.l, k, deg), u: bkSpin(B.u, k, deg) } : B; }
function bkSend(v, k, pos, ang, snap) {
  const e = v.ent[k], A = v.data.ang; if (!e) return; const a = anglesNear(ang, A[k]); A[k] = a; try { if (snap) e.Teleport({ position: pos, angles: a }); else e.Move({ position: pos, angles: a }); } catch (err) {}
}
// the riding poses (models/bikes/rider, ride_clips.json): a clip for every 2 degrees of steer and 13 steps of lean, one set for each body our uniforms have. The bar is drawn at the angle of the clip, so it lies in his hands.
// Without LAYOUT.models.bike_ride (a map with the old carrier) there are no clips and pose_shift moves the one riding pose to this machine
const bkRide = () => (LAYOUT.models || {}).bike_ride, BK_LEAN = 38 / 6, bk2 = (n) => (n < 10 ? "0" : "") + n;
function bkBody(v, m) { const R = bkRide(); if (!R) return "S"; const k = R.body[m.split("/").pop().replace(/\.vmdl$/, "")]; return k && R.rides[sideOf(v.team)].includes(k) ? k : "S"; }
function bkPlay(v, i, clip) { const D = v.data; if (D.clip[i] === clip) return; D.clip[i] = clip; fireEnt(v.ent[i ? "rig_p" : "rig_d"], "SetAnimationLooping", clip); bump("bikeClips"); }
// plays what fits; answers the angle the bar is drawn at
function bkPoseMen(v) {
  const D = v.data, S = D.S; if (!bkRide()) return S.steer; const n = Math.round(clampN(S.steer, -40, 40) / 2), a = Math.abs(n * 2), l = Math.round(S.lean / BK_LEAN), m = a <= 14 ? 6 : a <= 24 ? 4 : 2;
  if (v.seats[1].slot >= 0) bkPlay(v, 1, "p" + D.bod[1] + "_l" + bk2(clampN(l, -6, 6) + 6)); if (v.seats[0].slot < 0) return S.steer; bkPlay(v, 0, "d" + D.bod[0] + "_s" + bk2(n + 20) + "_l" + bk2(clampN(l, -m, m) + 6)); return n * 2;
}
function bkSeatAt(v) { return bkRide() ? v.pose.pos : local(v.pose.pos, v.pose.B, v.data.M.pose_shift); }
function bkDraw(v, snap) {
  const D = v.data, S = D.S, M = D.M, st0 = bkPoseMen(v), P = v.pose, B = P.B, H = M.steer_pivot, W = M.hub_front, F = bkTurned(B, local(v3(0, 0, 0), B, M.steer_dir), st0), at = local(P.pos, B, H), ang = (Q) => anglesFromBasis(Q.f, Q.l, Q.u);
  bkSend(v, "body", P.pos, P.ang, snap); bkSend(v, "fork", at, ang(F), snap); bkSend(v, "wheel_f", local(at, F, [W[0] - H[0], W[1] - H[1], W[2] - H[2]]), ang(bkTurned(F, F.l, S.spin)), snap); bkSend(v, "wheel_r", local(P.pos, B, M.hub_rear), ang(bkTurned(B, B.l, S.spin)), snap);
  const st = !!v.ent.stand && bkStands(v); if (st) bkSend(v, "stand", P.pos, P.ang, snap || !D.stand); else if (D.stand) parkEnt(v.ent.stand, bkSpot(v, 7)); D.stand = st;
  const crew = vehCrew(v) > 0; for (let i = 0; i < 2; i++) if (v.seats[i].slot >= 0) bkSend(v, i ? "rig_p" : "rig_d", bkSeatAt(v), P.ang, snap);
  if (crew) bkSend(v, "hit", P.pos, P.ang, snap); if (crew || snap) bkSend(v, "cam", v3(S.x, S.y, S.z), BK_LEVEL, snap);
}
// the figure takes the model he wears now, then the carrier comes to the seat
function bkFigure(v, i, pawn) {
  v.data.clip[i] = ""; bkLook(v, i, pawn); bkPoseMen(v); bkSend(v, i ? "rig_p" : "rig_d", bkSeatAt(v), v.pose.ang, true); bkSend(v, "hit", v.pose.pos, v.pose.ang, true);
}
function bkLook(v, i, pawn) {
  let m = ""; try { m = pawn.GetModelName(); } catch (e) {} if (!m || m === v.data.fig[i]) return; v.data.fig[i] = m; v.data.bod[i] = bkBody(v, m); setLook(v.data.tag + (i ? "_fig_p" : "_fig_d"), m); bump("bikeLooks");
}
const bkSpot = (v, k) => 70 + (v.team === T ? 24 : 0) + v.data.n * 10 + k;
function bkFigureOff(v, i) { parkEnt(v.ent[i ? "rig_p" : "rig_d"], bkSpot(v, i)); if (!vehCrew(v)) parkEnt(v.ent.hit, bkSpot(v, 2)); }
function bkPark(v) { v.data.stand = false; ["rig_d", "rig_p", "hit", ...BK_BIKE, "stand"].forEach((n, k) => parkEnt(v.ent[n], bkSpot(v, k))); }
// the boxes that bullets and rockets are judged by, a little larger than the solid prop `hit`
function bkBoxes(v) {
  const P = v.pose, B = P.B, M = v.data.M, out = [{ key: "body", o: local(P.pos, B, [0, 0, 21]), B, h: [42, 10, 21] }]; if (v.state === "wreck") return out;
  for (let i = 0; i < 2; i++) if (v.seats[i].slot >= 0) { const s = i ? M.seat_passenger : M.seat_driver; out.push({ key: "man" + i, o: local(P.pos, B, [s[0] + 3, 0, s[2] + 10]), B, h: [9, 11, 14] }, { key: "head" + i, o: local(P.pos, B, [s[0] + 5, 0, s[2] + 31]), B, h: [6, 6, 7] }); }
  return out;
}

// ------------------------------------------------------------------ getting off, thrown off
// places round it: the left first (the stand's side), then the right, behind and before; two wider rings for when men stand all round
const BK_BESIDE = [[0, 42], [0, -42], [-30, 44], [-30, -44], [34, 46], [34, -46], [-74, 0], [84, 0], [0, 76], [0, -76]]; for (const r of [108, 142]) for (let k = 0; k < 8; k++) BK_BESIDE.push([r * Math.cos((k + 2) * 45 * D2R), r * Math.sin((k + 2) * 45 * D2R)]);
function bkBeside(v, s) {
  const S = v.data.S, c = Math.cos(S.yaw * D2R), n = Math.sin(S.yaw * D2R), x0 = s && s.key === "pillion" ? -22 : -4, out = [];
  for (const [a0, b] of BK_BESIDE) { const a = a0 + x0, x = S.x + c * a - n * b, y = S.y + n * a + c * b, z = grHeight(x, y); if (Number.isFinite(z) && Math.abs(z - S.z) < 40 && grClear(x, y) > 17 && grSurf(x, y) < 5) out.push(v3(x, y, z)); }
  return out;
}
// off at once: a free place beside it, else one on the way it came, else the briefing room. Never into a wall or a man. True = he stands beside it
function bkOff(v, p, pawn, why) {
  const S = v.data.S; if (!pawn || !isAlive(pawn)) { seatClear(p, pawn, why); return false; }
  const L = (S.wet ? [] : bkBeside(v, v.seats[p.seat.i])).concat(v.data.dry.slice().reverse());
  for (const q of L) { if (takenAt(q.x, q.y, q.z, p.slot) || !tkFree(q.x, q.y, q.z + 1, p.slot)) continue; seatClear(p, pawn, why); place(p, pawn, { pos: q, ang: { pitch: 0, yaw: S.yaw, roll: 0 } }); bump("bikeOff"); return true; }
  vehLeave(p, pawn, "deploy"); toLobby(p, pawn); lobbyIn(p, false); bump("bikeHome"); return false;
}
function bkThrow(v, dmg, by, src) {
  for (let i = 0; i < 2; i++) { const p = bkMan(v, i), pawn = p ? pawnOf(p.slot) : undefined; if (!p) { v.seats[i].slot = -1; continue; } if (!bkOff(v, p, pawn, "thrown")) continue; bump("bikeThrown"); bkHurtFall(p, pawn, dmg, by, src); }
}
// a fall hurts and never kills
function bkHurtFall(p, pawn, dmg, by, src) { let hp = 0; try { hp = pawn.GetHealth(); } catch (e) {} const d = Math.min(dmg, hp - CONFIG.BIKE.THROW.KEEP); if (d >= 1) bkTake(p, pawn, d, by, src, undefined, CSDamageTypes.FALL, false); }
function bkTake(p, pawn, dmg, by, src, weapon, type, kill) {
  const q = by >= 0 ? players.get(by) : undefined, a = q && q.team !== p.team ? creditOf(by, q.team) : undefined, was = dmgSrc; dmgSrc = weapon ? "" : src || "script"; scriptHurting++; p.scripted = true;
  try { pawn.TakeDamage(Object.assign({ damage: kill ? 1000 : dmg, damageTypes: type, damageFlags: kill ? CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR : CSDamageFlags.IGNORE_ARMOR, attacker: a, inflictor: a }, weapon ? { weapon } : {})); } catch (e) { logErr("rider hurt", e); }
  p.scripted = false; scriptHurting--; dmgSrc = was;
}

// ------------------------------------------------------------------ hits
// what would kill a rider takes him off the bike first, so that he falls beside it as himself
function bkHurtMan(v, i, dmg, by, src, weapon, type) {
  const p = bkMan(v, i), pawn = p ? pawnOf(p.slot) : undefined, q = by >= 0 ? players.get(by) : undefined; if (!p || !pawn || !isAlive(pawn) || safeCovered(p) || (q && q.team === p.team) || safeFrom(v.pose.pos, src, otherTeam(v.team))) return;
  const r = askHook("onDamage", { p, att: q, enemy: !!q, weapon, damage: dmg, src: weapon ? "" : src, types: type, inflictor: undefined, raw: null }); if (r && r.abort) return; if (r && r.damage !== undefined) dmg = r.damage; if (!(dmg >= 1)) return;
  let hp = 1; try { hp = pawn.GetHealth(); } catch (e) {} bump("riderHits"); if (dmg < hp) { bkTake(p, pawn, dmg, by, src, weapon, type, false); return; }
  bump("ridersShot"); const S = v.data.S; seatClear(p, pawn, "shot"); try { pawn.Teleport({ position: v3(S.x, S.y, S.z + 6), angles: { pitch: 0, yaw: S.yaw, roll: 0 }, velocity: vscale(v.vel, 0.6) }); } catch (e) {} bkTake(p, pawn, dmg, by, src, weapon, type, true);
}
function bkShot(v, part, at, dmg, by, src, weapon) {
  const G = CONFIG.BIKE.GUN, i = +part.slice(-1); if (part === "body") { if (!safeFrom(v.pose.pos, src, otherTeam(v.team))) vehDamage(v, dmg, by, src, at); } else bkHurtMan(v, i, dmg * (part[0] === "h" ? G.HEAD : G.ARMOR), by, src, weapon, CSDamageTypes.BULLET);
}
// a real gun's bullet (OnBulletImpact), at most one hit a man and tick
function bkBullet(ev) {
  const p = ev.p, r = rosterAt[p.slot], G = CONFIG.BIKE.GUN; if (!bkAll.length || p.seat || !p.deployed || !r || !r.pawn || bkShotAt[p.slot] === TICK) return; const wall = bkImpactAt[p.slot] === TICK; bkImpactAt[p.slot] = TICK;
  let from = v3(r.pos.x, r.pos.y, r.pos.z + 64), known = false, best = null;
  for (const v of bkAll) {
    if (!vehAlive(v) || v.team === p.team) continue; const c = v.pose.pos, dx = ev.pos.x - from.x, dy = ev.pos.y - from.y, t = clampN(((c.x - from.x) * dx + (c.y - from.y) * dy) / (dx * dx + dy * dy || 1), 0, 1); if (Math.hypot(from.x + dx * t - c.x, from.y + dy * t - c.y) > 70) continue;
    if (!known) { known = true; try { const e = r.pawn.GetEyePosition(); if (finiteV(e)) from = e; } catch (e) {} } const end = vadd(ev.pos, vnorm(vsub(ev.pos, from)), 14), L = vehBoxes(v); for (const b of L) { const h = vehSegBox(from, end, b, 1); if (h && (!best || h.t < best.t)) best = { v, t: h.t, key: b.key, at: vadd(from, vsub(end, from), h.t) }; }
  }
  if (!best) return; bkShotAt[p.slot] = TICK; let dmg = 0; try { const W = ev.weapon.GetData(); dmg = W.GetDamage() * W.GetRangeModifier() ** (dist3(from, best.at) / 500); } catch (e) {} if (!(dmg > 0)) dmg = G.FALLBACK; if (wall) dmg *= G.WALL;
  bkShot(best.v, best.key, best.at, dmg, p.slot, "gun", ev.weapon);
}
function bkBlast(v, o, hits) {
  if (v.team === o.team) return; const K = CONFIG.BIKE.BLAST, r0 = o.r0 || 0, r1 = Math.max(r0 + 1, (o.r1 || 0) * K.R); if (dist3(v.pose.pos, o.pos) > r1 + 60) return; let d = 1e9; for (const b of vehBoxes(v)) d = Math.min(d, boxDist(b, o.pos)); if (d >= r1 || safeFrom(v.pose.pos, o.src, o.team)) return;
  const from = vadd(o.pos, o.normal || v3(0, 0, 1), CONFIG.BLAST.LIFT), to = vadd(v.pose.pos, v3(0, 0, 1), 34), tr = d > 24 ? glTrace("cover", { start: from, end: to, ignoreEntity: ignoreFor(from, to, v.ent.body), ignorePlayers: true }) : null;
  let dmg = d <= r0 ? o.dmg : o.dmg + ((o.edge || 0) - o.dmg) * (d - r0) / (r1 - r0); if (tr && tr.didHit && tr.fraction < 0.9) dmg *= CONFIG.BLAST.COVER; if (dmg < 1) return;
  for (let i = 0; i < 2; i++) bkHurtMan(v, i, dmg * K.MAN, o.by, o.src, undefined, CSDamageTypes.BLAST); hits.push({ v, done: vehDamage(v, dmg * K.BIKE, o.by, o.src, o.pos) });      // the men first: a bike that is destroyed throws them off
}
// CS2's own grenades: seen when thrown, followed; where one is gone it has exploded
function bkFragTick() {
  const F = CONFIG.BIKE.FRAG; for (let i = bkFrags.length - 1; i >= 0; i--) {
    const g = bkFrags[i]; let up = false; try { up = g.e.IsValid(); if (up) { const q = g.e.GetAbsOrigin(); if (finiteV(q)) g.pos = q; } } catch (e) { up = false; } if (up && TNOW - g.at <= 8) continue; bkFrags.splice(i, 1); if (up) continue;
    bump("fragsSeen"); for (const v of bkAll) if (vehAlive(v)) bkBlast(v, { pos: g.pos, r0: F.R0, r1: F.R1, dmg: F.DMG, edge: F.EDGE, by: g.by, team: g.team, src: "he" }, []);
  }
}
if (CONFIG.BIKE.ON && typeof Instance.OnGrenadeThrow === "function") Instance.OnGrenadeThrow(({ weapon, projectile }) => {
  try { if (!bkAll.length || bkFrags.length > 23 || !projectile || classNameOf(weapon) !== "weapon_hegrenade") return; const w = toPawn(weapon.GetOwner()), s = w ? slotOfPawn(w) : -1, p = players.get(s); if (p) bkFrags.push({ e: projectile, by: s, team: p.team, pos: projectile.GetAbsOrigin(), at: now() }); } catch (e) { logErr("grenade", e); }
});

// ------------------------------------------------------------------ the passenger's gun: his own main weapon as it was put away (p.stowed), its rounds, rate and bite; the script fires it like the tank's roof gun
// the main weapon; an empty one leaves him his pistol
function bkGunOf(p) { const L = (p.stowed || []).filter((q) => q.clip !== undefined), k = L.find((q) => q.clip + q.res > 0) || L[0]; if (!k) return null; const G = CONFIG.BIKE.GUNS[k.c] || CONFIG.BIKE.GUNS.OTHER; return { k, dmg: G[0], rps: G[1], mag: Math.max(G[2], k.clip), load: G[3], snd: G[4], next: 0, till: 0 }; }
function bkLoaded(g) { const n = clampN(g.mag - g.k.clip, 0, g.k.res); g.k.clip += n; g.k.res -= n; g.till = 0; }
function bkFire(v) {
  const D = v.data, S = D.S, g = D.gun, C = CONFIG.BIKE, p = bkMan(v, 1), r = p ? rosterAt[p.slot] : undefined; if (!p || p.bot || !r || !r.alive || !r.pawn) return; const e = eyeOf(r.pawn); afkLook(p, e);
  if (((TICK + p.slot) & 7) === 0) drawSight(p, { cam: null, xhair: g && !g.till && g.k.clip > 0 ? "show" : "limit", heat: 0 }); if (!g) return;
  if (g.till) { if (TNOW < g.till) return; bkLoaded(g); } if ((g.k.clip <= 0 || (inPressed(p, IN.RELOAD) && g.k.clip < g.mag)) && g.k.res > 0) { g.till = TNOW + g.load; return; }
  if (!(g.k.clip > 0) || TNOW < g.next || !inHeld(p, IN.ATTACK) || !bkBusy()) return; g.next = Math.max(TNOW - 0.02, g.next) + 1 / g.rps; g.k.clip--; p.safe.until = -1; p.fightAt = TNOW; bump("bikeRounds");
  // at what lies under the crosshair of his camera, from his shoulder. The camera hangs BACK behind him: what is behind him does not count
  const c = v.seats[1].cam, B = angleBasis({ pitch: e.pitch, yaw: e.yaw, roll: 0 }), s = D.M.seat_passenger, eye = vadd(v3(S.x, S.y, S.z + c.pivot.z), B.u, c.lift), end = vadd(eye, B.f, C.RANGE), tr = glTrace("gun", { start: eye, end, ignoreEntity: ignoreFor(eye, end, v.ent.hit || r.pawn) }), h = vehHit(eye, end, { team: 0, skip: v, r: 0 });
  const aim = vadd(eye, B.f, Math.max(60, C.RANGE * Math.min(tr && tr.didHit ? tr.fraction : 1, h ? h.t : 1))), from = local(v.pose.pos, v.pose.B, [s[0], 0, s[2] + 26]), dir = spreadDir(vnorm(vsub(aim, from)), C.CONE[0] + C.CONE[1] * clampN(bkSpeed(v) / C.TOP.ROAD, 0, 1));
  const far = hitscan({ pos: from, dir, range: C.RANGE, by: p.slot, team: p.team, dmg: Math.min(C.MAX_ONE, g.dmg), src: "gun", ignore: v.ent.hit || r.pawn, veh: 0, air: 0, skip: v }), m = vadd(from, dir, 24); fxMuzzle(m, angOf(dir)); if ((g.k.clip & 1) || g.rps < 6) tracer(m, dir, Math.max(1, far - 24)); sndAt(g.snd, m);
}

// ------------------------------------------------------------------ one tick
// tanks, wrecks and other bikes near it
function bkEnv(v) {
  const D = v.data, E = D.env, S = D.S; E.boxes.length = 0;
  for (const q of vehs) {
    if (q === v || q.state === "none" || q.kind === "gunship") continue; const c = q.pose.pos; if (Math.abs(c.x - S.x) > 260 || Math.abs(c.y - S.y) > 260 || Math.abs(c.z - S.z) > 110) continue;
    if (q.kind === "bike") { if (dist2(c, S) < 90) E.boxes.push({ id: "bike", x: c.x, y: c.y, r: q.state === "wreck" ? 16 : 20, vx: q.vel.x, vy: q.vel.y }); }
    else if (q.box0) E.boxes.push({ ...q.box0, id: "wreck" }); else if (vehAlive(q)) { const y = q.pose.ang.yaw * D2R; E.boxes.push({ id: "tank", x: c.x, y: c.y, c: Math.cos(y), s: Math.sin(y), hl: tkSpec.HL, hw: tkSpec.HW, vx: q.vel.x, vy: q.vel.y }); }
  }
  return E;
}
// a hull that rolls onto it, or presses it against something. The driver of an enemy tank gets it
function bkCrushed(v) {
  const S = v.data.S; for (const q of vehs) {
    if (q.kind !== "tank" || !vehAlive(q) || dist2(q.pose.pos, S) > 260 || (Math.hypot(q.vel.x, q.vel.y) < 40 && !S.deep) || !TC.inHull(q.data.S, S.x, S.y, S.z + 10, S.deep ? 24 : vehCrew(v) ? 0 : 14)) continue;
    const d = q.seats[0].slot, p = d >= 0 ? players.get(d) : undefined; bump("bikeCrushed"); vehKill(v, p && p.team !== v.team ? d : -1, "run"); return true;
  }
  return false;
}
function bkRule() {
  const R = CONFIG.BIKE.RULE, t = TNOW - game.start; for (const v of bkAll) {
    const D = v.data; if (v.state === "wreck" && TNOW - v.timers.wreckAt >= R.WRECK) { v.state = "none"; bkSmoke(v, false); bkPark(v); } if (v.state === "none") { if (t >= R.FIRST && TNOW >= v.timers.spawnAt) vehRespawn(v); continue; }
    if (!vehAlive(v) || vehCrew(v) || !D.emptyAt || TNOW - D.emptyAt < R.IDLE) continue; const h = v.home0.at; if (Math.hypot(D.S.x - h[0], D.S.y - h[1]) < R.HOME) { D.emptyAt = TNOW; continue; }
    if (roster.some((r) => r.alive && r.p.deployed && dist3(r.pos, v.pose.pos) < R.NEAR)) continue; const hp = v.hp; if (vehRespawn(v)) { v.hp = hp; bump("bikeFetched"); }
  }
}
// E: off, but not at speed
function bkKeyE(v, k) {
  const p = bkMan(v, k), D = v.data; if (!p || p.bot || !inPressed(p, IN.USE) || TNOW - v.seats[k].since <= 0.3) return;
  if (bkSpeed(v) <= CONFIG.BIKE.USE.FAST) vehLeave(p, pawnOf(p.slot), "key"); else if (TNOW - D.saidE > 1) { D.saidE = TNOW; toast(p, "TOO FAST", 1.5); }
}
function bkDrive(dt) {
  if (!bkAll.length) return; const C = CONFIG.BIKE; if ((TICK & 15) === 13 && bkBusy()) bkRule();
  for (const v of bkAll) {
    if (!vehAlive(v)) continue; const D = v.data, S = D.S; let i = BK_NONE; if (v.seats[0].slot >= 0) bkKeyE(v, 0); if (v.seats[1].slot >= 0) bkKeyE(v, 1); const p = bkMan(v, 0), crew = vehCrew(v) > 0;
    if (p && !p.bot && bkBusy()) { i = bkIn; i.fwd = (inHeld(p, IN.FORWARD) ? 1 : 0) - (inHeld(p, IN.BACK) ? 1 : 0); i.turn = (inHeld(p, IN.LEFT) ? 1 : 0) - (inHeld(p, IN.RIGHT) ? 1 : 0); i.slow = inHeld(p, IN.WALK); }
    if (!crew && !S.v && !S.air && D.still > 1 && ((TICK + D.n) & 3)) continue;      // parked: looked at 16 times a second
    if (bkCrushed(v)) continue; BC.step(S, i, dt, bkEnv(v)); if (S.deep && bkCrushed(v)) continue; D.still = S.moved ? 0 : D.still + dt; if (D.still < 0.2) bkPose(v, dt);
    if (S.wet) { bump("bikeDrowned"); vehKill(v, -1, "drown"); continue; }
    if (crew && !S.air && grClear(S.x, S.y) > 20 && (!D.dry.length || dist2(D.dry[D.dry.length - 1], S) > 60)) { D.dry.push(v3(S.x, S.y, S.z)); if (D.dry.length > 8) D.dry.shift(); }
    if (S.hit > 90 && TNOW - D.bumpAt > 0.4) { D.bumpAt = TNOW; sndAt("tankbump", v.pose.pos); bump("bikeBumps"); }
    if (S.hit > C.CRASH.V) { bump("bikeCrashes"); vehDamage(v, (S.hit - C.CRASH.V) * 0.5, -1, "crash"); if (vehAlive(v)) bkThrow(v, Math.min(C.CRASH.MAX, C.CRASH.DMG + (S.hit - C.CRASH.V) * C.CRASH.PER), -1, "crash"); }
    else if (S.land > C.FALL.HURT) { const d = 10 + (S.land - C.FALL.HURT) * C.FALL.PER; if (S.land > C.FALL.OFF) bkThrow(v, d, -1, "crash"); else for (let k = 0; k < 2; k++) { const q = bkMan(v, k), w = q && pawnOf(q.slot); if (q && w) bkHurtFall(q, w, d, -1, "crash"); } }
  }
}
// men in its way: a friend and a slow bike push, a fast one hurts an enemy. Speeds only, never a place: so nobody is put into a wall
function bkMen(v) {
  const D = v.data, S = D.S, U = CONFIG.BIKE.RUN, sp = Math.abs(S.v); if (sp < 20) return; if (((TICK + D.n) & 7) === 0) { D.near.length = 0; for (const r of roster) if (r.alive && r.pawn && r.p.deployed && !r.p.seat && Math.abs(r.pos.x - S.x) < 260 && Math.abs(r.pos.y - S.y) < 260) D.near.push(r); }
  const c = Math.cos(S.yaw * D2R), s = Math.sin(S.yaw * D2R), g = Math.sign(S.v), d = bkMan(v, 0);
  for (const r of D.near) {
    if (!r.alive || !r.pawn || r.p.seat || !r.p.deployed || r.putAt === TICK || r.shoveAt === TICK) continue; const dx = r.pos.x - S.x, dy = r.pos.y - S.y, a = dx * c + dy * s, b = dy * c - dx * s, z = r.pos.z - S.z; if (Math.abs(a) > 58 || Math.abs(b) > U.R || z > 50 || z < -60 || a * g < -30) continue;
    if (r.team !== v.team && sp > U.V && !safeCovered(r.p) && !(TNOW - (bkRan[r.slot] || -99) < U.AGAIN) && !safeFrom(r.pos, "run", v.team)) {
      bkRan[r.slot] = TNOW; hurt(r.pawn, U.DMG[0] + (U.DMG[1] - U.DMG[0]) * clampN((sp - U.V) / (CONFIG.BIKE.TOP.ROAD - U.V), 0, 1), d ? creditOf(d.slot, d.team) : undefined, CSDamageTypes.VEHICLE, "run"); S.v *= U.SLOW; bump("bikeRan"); if (!isAlive(r.pawn)) continue;
    }
    const k = (b >= 0 ? 1 : -1) * Math.max(U.SHOVE, sp * 0.6); r.shoveAt = TICK; bump("bikePush"); try { r.pawn.Move({ velocity: v3(-s * k + c * S.v * 0.3, c * k + s * S.v * 0.3, 0) }); } catch (e) {}
  }
}
function bkApply() {
  for (const v of bkAll) {
    if (!vehAlive(v)) continue; const D = v.data; if (D.still < 0.2) bkDraw(v, false); bkMen(v); bkSmoke(v, v.hp <= v.hpMax * CONFIG.BIKE.HP_SMOKE); if (!vehCrew(v)) continue; vehBody(v);
    if (((TICK + D.n) & 15) === 0) for (let i = 0; i < 2; i++) { const r = v.seats[i].slot >= 0 ? rosterAt[v.seats[i].slot] : undefined; if (r && r.alive && r.pawn) bkLook(v, i, r.pawn); }      // a shop skin that came while he rides
  }
  if (bkFrags.length) bkFragTick();
}
mod({
  name: "bike", order: 7, drive: bkDrive, apply: bkApply, shoot() { for (const v of bkAll) if (v.seats[1].slot >= 0 && vehAlive(v)) bkFire(v); }, onBulletImpact: bkBullet,
  hud(p) { const s = p.seat, v = s && s.v; if (!v || v.kind !== "bike") return; const mate = bkMan(v, 1 - s.i), g = s.i ? v.data.gun : null; drawVehicle(p, { bike: true, hp: v.hp / v.hpMax, reload: !s.i ? 0 : g && g.till ? clampN(1 - (g.till - TNOW) / g.load, 0, 1) : undefined, limp: false, turret: 0, ammo: g ? String(g.k.clip) : "", seats: [s.i, mate ? mate.name || 1 : 0] }); },
  reset() { for (const v of bkAll) { prDrop(v.id); bkHum(v, false); bkSmoke(v, false); bkPark(v); v.state = "none"; } bkAll.length = 0; bkFrags.length = 0; bkRan.length = bkShotAt.length = bkImpactAt.length = 0; },
  leave(p) { bkRan[p.slot] = -99; },
  save() { return bkAll.map((v) => ({ id: v.id, st: v.state, x: v.data.S.x, y: v.data.S.y, yaw: v.data.S.yaw, hp: v.hp, wait: Math.max(0, v.timers.spawnAt - TNOW) })); },
  restore(L) {
    for (const o of L || []) {
      const v = bkAll.find((q) => q.id === o.id); if (!v) continue; v.timers.spawnAt = TNOW + (+o.wait || 0); if ((o.st !== "ready" && o.st !== "live") || !vehRespawn(v, true)) continue; v.hp = clampN(+o.hp || v.hpMax, 1, v.hpMax); v.data.emptyAt = TNOW;
      if (grClear(o.x, o.y) > 20) { BC.put(v.data.S, { x: o.x, y: o.y, z: bkGround([o.x, o.y, 0]), yaw: +o.yaw || 0 }); bkPose(v, 1); bkDraw(v, true); }
    }
  },
  counts() { return { bikes: bkAll.filter(vehAlive).length }; },
});
