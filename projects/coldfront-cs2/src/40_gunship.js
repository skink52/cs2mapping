// ------------------------------------------------------------------ 40_gunship: the orbiting gunship with one gunner (DECISIONS "Gunship", research g1, plan section 5.6)
// Its place is a formula of the game time, so nothing can stick and an anti-air gun knows where it will be. A sortie (GS) goes
// called -> in -> station -> out, or crash. One in the sky. The seat, damage credit and death are 30_vehicle's. Simulated only, never seen in CS2.
/** @type {any} */
let gsNow = null;                                // the vehicle while it is in the sky (from "in" to the end of "out"), else null
/** @type {any} */
let GS = null;                                   // the running sortie, the fresh wreck included
/** @type {any} */
let gsSide = { 2: { n: 0, next: 0 }, 3: { n: 0, next: 0 } };          // sorties used in this round, earliest time of the next
/** @type {any} */
const gsPlane = LAYOUT.orbit === undefined ? null : Object.assign({}, CONFIG.GUNSHIP.ORBIT, LAYOUT.orbit || {});      // the circle; null = this map has none
/** @type {any} */
let gsRest = null;                               // the circle as gsPose sees it with no sortie
const gsShooters = new Map();                    // slot -> { at, ok }: is the sky open above this man? asked twice a second at most
const gsHurtMen = new Set();                     // slots this sortie's guns have killed
const GS_GUNS = ["g25", "g40", "g105"];
const GS_SMALL = ["rifle", "gun", "mg"], GS_MG = ["roofmg", "coax"];      // damage sources with a limit for the whole side
/** @type {any[]} */
const gsLog = [];                                // the last sorties: how they ended, what hit them
const gsSmooth = (u) => { const x = clampN(u, 0, 1); return x * x * (3 - 2 * x); };
const gsModel = (team) => (LAYOUT.models && LAYOUT.models["gunship_" + sideOf(team)]) || {};
const gsName = (team, part) => "cf_gunship_" + sideOf(team) + "_" + part;
const GS_CHILD = ["prop1", "prop2", "prop3", "prop4", "guns", "gun_40", "gun_105", "station"];      // what hangs on the body

// ------------------------------------------------------------------ the way it flies: no engine calls
// how far outside the circle it may start or end, so that the wing tip stays inside the play area all the way
function gsRoom(ang, turn) {
  const O = gsPlane, F = CONFIG.GUNSHIP.FAR;
  for (let d = F.OUT; d > 0; d -= 100) {
    let ok = true;
    for (let k = 0; k <= 10 && ok; k++) { const u = k / 10, a = ang + turn * u, R = O.r + d * u * u; ok = !outOfMap(O.c[0] + Math.cos(a) * R, O.c[1] + Math.sin(a) * R, -F.WING); }
    if (ok) return d;
  }
  return 0;
}
// it comes in over the side's own base; t0 = when the station starts
function gsPlan(team, t0) {
  const O = gsPlane, T0 = CONFIG.GUNSHIP.TIME, F = CONFIG.GUNSHIP.FAR, w = O.dir * 2 * Math.PI / O.lap, b = arr3(baseOf(team).at);
  const a0 = Math.atan2(b.y - O.c[1], b.x - O.c[0]) + w * T0.IN;
  return { t0, t1: t0 + T0.STATION, a0, w, din: gsRoom(a0, -w * T0.IN), dout: gsRoom(a0 + w * T0.STATION, w * T0.OUT), up: Math.max(0, Math.min(F.UP, F.TOP - O.h - 200)), crash: null };
}
// hit: a curve from there to the crash place, nose down, rolling over
function gsFallPose(C, t) {
  const u = Math.min(1, (t - C.at) / C.secs), q = u * u, c = q * u, L = C.secs, O = gsPlane;
  const h0 = 2 * c - 3 * q + 1, h1 = (c - 2 * q + u) * L, h2 = 3 * q - 2 * c, h3 = (c - q) * L, d0 = (6 * q - 6 * u) / L, d1 = 3 * q - 4 * u + 1, d3 = 3 * q - 2 * u;
  const f = (k) => C.p0[k] * h0 + C.v0[k] * h1 + C.p1[k] * h2 + C.v1[k] * h3, g = (k) => (C.p0[k] - C.p1[k]) * d0 + C.v0[k] * d1 + C.v1[k] * d3;
  const vel = v3(g("x"), g("y"), g("z")), a = angOf(vnorm(vel)), ang = { pitch: Math.min(65, a.pitch), yaw: a.yaw, roll: -O.dir * (O.BANK + 95 * q) };
  return { pos: v3(f("x"), f("y"), f("z")), vel, ang, B: angleBasis(ang) };
}
function gsPoseOf(S, t) {
  if (S.crash && t >= S.crash.at) return gsFallPose(S.crash, t);
  const O = gsPlane, T0 = CONFIG.GUNSHIP.TIME, a = S.a0 + S.w * (t - S.t0), c = Math.cos(a), s = Math.sin(a); let u = 0, d = 0, len = 1;
  if (t < S.t0) { len = -T0.IN; u = Math.min(1, (S.t0 - t) / T0.IN); d = S.din; } else if (t > S.t1) { len = T0.OUT; u = Math.min(1, (t - S.t1) / T0.OUT); d = S.dout; }
  const R = O.r + d * u * u, on = u > 0 && u < 1, dR = on ? 2 * d * u / len : 0, dz = on ? 2 * S.up * u / len : 0;
  const vel = v3(dR * c - R * S.w * s, dR * s + R * S.w * c, dz);
  const ang = { pitch: -Math.atan2(dz, Math.hypot(vel.x, vel.y)) * R2D, yaw: Math.atan2(vel.y, vel.x) * R2D, roll: -O.dir * O.BANK };      // roll below 0 = left wing down
  return { pos: v3(O.c[0] + c * R, O.c[1] + s * R, DATUM + O.h + S.up * u * u), vel, ang, B: angleBasis(ang) };
}
// where it is, was or will be at game time t
function gsPose(t) { return gsPoseOf(GS || gsRest || (gsRest = Object.assign(gsPlan(CT, 0), { t1: 1e12 })), t); }
// drawn small far out, so that it grows out of the distance
function gsScale(S, t) {
  const T0 = CONFIG.GUNSHIP.TIME, F = CONFIG.GUNSHIP.FAR;
  const k = t < S.t0 ? gsSmooth((t - S.t0 + T0.IN) / (T0.IN + T0.HURT_FROM)) : t > S.t1 + T0.HURT_TILL ? 1 - gsSmooth((t - S.t1 - T0.HURT_TILL) / (T0.OUT - T0.HURT_TILL)) : 1;
  return F.SCALE + (1 - F.SCALE) * k;
}
function gsCanHurt(S, t) { const T0 = CONFIG.GUNSHIP.TIME; return !S.crash && t >= S.t0 + T0.HURT_FROM && t <= S.t1 + T0.HURT_TILL; }

// ------------------------------------------------------------------ being hit
// the segment p0 (at t0) -> p1 (at t1) against the model's four boxes, taken in the aircraft's own frame at both times
function gsHit(p0, p1, t0, t1) {
  const S = GS; if (!S || !gsNow || !gsCanHurt(S, t1)) return null;
  const H = CONFIG.GUNSHIP.HIT, low = DATUM + gsPlane.h - H.R; if (p0.z < low && p1.z < low) return null;
  const B = gsPoseOf(S, t1), A = t0 === t1 ? B : gsPoseOf(S, t0), a = toLocal(A.pos, A.B, p0), b = toLocal(B.pos, B.B, p1), d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], n2 = d[0] * d[0] + d[1] * d[1] + d[2] * d[2];
  const k = n2 > 0 ? clampN(-(a[0] * d[0] + a[1] * d[1] + a[2] * d[2]) / n2, 0, 1) : 0, x = a[0] + d[0] * k, y = a[1] + d[1] * k, z = a[2] + d[2] * k;
  if (x * x + y * y + z * z > H.R * H.R) return null;
  let best = "", bt = 2;
  for (const q of gsModel(S.team).hit || H.BOX) {
    let u0 = 0, u1 = 1, ok = true;
    for (let i = 0; i < 3 && ok; i++) {
      const h = q.h[i] + H.PAD, e = a[i] - q.c[i];
      if (Math.abs(d[i]) < 1e-9) { ok = Math.abs(e) <= h; continue; }
      const u = (-h - e) / d[i], w = (h - e) / d[i]; u0 = Math.max(u0, Math.min(u, w)); u1 = Math.min(u1, Math.max(u, w)); ok = u0 <= u1;
    }
    if (ok && u0 < bt) { bt = u0; best = q.key; }
  }
  return best ? { t: bt, key: best } : null;
}
// HP a second for a whole side, with a small reserve: how much of `want` it still has
function gsBucket(b, C, want) { b.lvl = Math.min(C.BURST, b.lvl + (TNOW - b.at) * C.CAP); b.at = TNOW; return Math.min(want, b.lvl); }
// every source comes through here. Returns the HP that were really lost
function gsDamage(amount, by, src) {
  const S = GS, G = CONFIG.GUNSHIP; if (!S || !gsNow || !gsCanHurt(S, TNOW) || !(amount > 0)) return 0;
  const q = by >= 0 ? players.get(by) : undefined; if (q && q.team === S.team) return 0;
  let n = amount, k = src;
  if (GS_SMALL.includes(src)) { k = "rifle"; n = gsBucket(S.small, G.RIFLE, n); S.small.lvl -= n; }
  else if (GS_MG.includes(src)) { k = "tankmg"; n = gsBucket(S.tank, G.TANK_MG, n); S.tank.lvl -= n; }
  else if (src === "missile") { if (S.msHits >= G.MISSILE.MAX_SORTIE) return 0; S.msHits++; }
  else if (src !== "aa") n = Math.min(n, G.OTHER_MAX);
  if (!(n > 0)) return 0;
  const done = vehDamage(S.v, n, by, src, null); S.lost[k] = (S.lost[k] || 0) + done;
  return done;
}
// may one more missile be fired at it? 46_missile's lock asks. Only hits count: what a flare drew off costs the shooters nothing but the missile
function gsMissileOk() { return !!GS && !!gsNow && gsCanHurt(GS, TNOW) && GS.msHits < CONFIG.GUNSHIP.MISSILE.MAX_SORTIE; }
// somebody fired his gun: at it? The side's limit is asked first, so most shots cost nothing
function gsRifle(p, pawn) {
  const S = GS, R = CONFIG.GUNSHIP.RIFLE; if (!gsNow || p.team === S.team || p.seat || !gsCanHurt(S, TNOW) || gsBucket(S.small, R, R.HIT) < R.HIT) return;
  const r = rosterAt[p.slot]; if (!r) return;
  const e = eyeOf(pawn); if (e.pitch > -R.MIN_UP) return;
  const o = v3(r.pos.x, r.pos.y, r.pos.z + 64); if (!gsHit(o, vadd(o, dirOf(e), R.RANGE), TNOW, TNOW)) return;
  let k = gsShooters.get(p.slot); if (!k) gsShooters.set(p.slot, k = { at: -9, ok: false });
  if (TNOW - k.at > R.SKY_EVERY) {
    const tr = trace("guard", { start: o, end: S.v.pose.pos, ignoreEntity: ignoreFor(o, S.v.pose.pos), ignorePlayers: true }); if (!tr) return;
    k.at = TNOW; k.ok = !tr.didHit || tr.fraction > 0.97;
  }
  if (k.ok) gsDamage(R.HIT, p.slot, "rifle");
}

// ------------------------------------------------------------------ flares: a burst draws every missile until `until` (46_missile reads this)
function gsFlares() {
  const S = GS; if (!S || !S.flPos) return null;
  const s = TNOW - S.flAt; return { active: TNOW < S.flUntil, until: S.flUntil, pos: v3(S.flPos.x + S.flVel.x * s, S.flPos.y + S.flVel.y * s, S.flPos.z - 60 * s * s) };
}
function gsDropFlares(S) {
  const F = CONFIG.GUNSHIP.FLARES; if (S.flares <= 0 || TNOW - S.flAt < F.GAP || !gsCanHurt(S, TNOW)) return false;
  const P = S.v.pose; S.flares--; S.flAt = TNOW; S.flUntil = TNOW + F.BEAT; S.flPos = vadd(P.pos, P.B.f, -340); S.flVel = vscale(P.vel, 0.35); bump("gsFlares");
  for (let i = 0; i < 3; i++) {
    const nm = "cf_gunship_flare_" + ((S.flFx++ % 6) + 1), e = ent(nm); if (!e) continue;
    const M = gsModel(S.team).flares, at = M && M.length ? M[(S.flFx - 1) % M.length] : [-300 - i * 60, (i - 1) * 70, 0];      // out of the model's dispensers, or behind the wing
    try { e.Teleport({ position: local(P.pos, P.B, at) }); } catch (err) {} fire(nm, "Stop"); fire(nm, "Start", undefined, 0.02);
  }
  sndAt("flare", P.pos);
  return true;
}

// ------------------------------------------------------------------ asking for it. One personal token, one sortie (who has a token is the reward code's business)
function gsSeatFree(S) { return S.want < 0 && S.v.seats[0].slot < 0 && !S.crash && TNOW < S.t1 - CONFIG.GUNSHIP.RULES.TAKE_MIN; }
function gsFullHp(n) { const H = CONFIG.GUNSHIP.HP; return Math.max(H.MIN, H.PER_ENEMY * Math.min(n, H.MEN)); }
const gsPerSide = () => Math.min(CONFIG.GUNSHIP.RULES.PER_SIDE, game.small ? CONFIG.SMALL.PER_SIDE : 99);
// why this man cannot have a gunship or the empty seat of one now, in a few words; "" = he can. Asks only
function gsWhy(p) {
  const G = CONFIG.GUNSHIP, R = G.RULES, s = gsSide[p.team];
  if (!gsPlane || !s) return "NO GUNSHIP";
  if (game.phase !== "battle" || TNOW - game.start < R.FIRST) return "NOT YET";
  if (p.bot && (!G.AI.BOTS || sideCount(p.team, (q) => !q.bot && !q.afk) > 0)) return "WAIT";      // a bot never takes one from a human
  if (GS && GS.team === p.team && !p.bot && gsSeatFree(GS)) return "";
  if (GS) return "ONE IN THE SKY";
  if (s.n >= gsPerSide()) return "NONE LEFT";
  if (TNOW < s.next) return "WAIT " + mmss(s.next - TNOW);
  if (CONFIG.PHASE.ROUND - (TNOW - game.start) < R.LATE) return "TOO LATE";
  return "";
}
// no gunship can come for this side any more in this round, and none of its own is up
function gsNever(team) {
  const s = gsSide[team]; if (!gsPlane || !s) return true; if (GS && GS.team === team && !GS.crash) return false; const t = TNOW - game.start;
  return s.n >= gsPerSide() || CONFIG.PHASE.ROUND - Math.max(t, s.next - game.start) < CONFIG.GUNSHIP.RULES.LATE;
}
// "" = done, the token is spent. Otherwise the reason. The empty seat of an own gunship is taken the same way
function gsSortie(p) {
  const why = gsWhy(p); if (why) return why;
  if (GS) { GS.want = p.slot; GS.sayAt = 0; GS.vac = TNOW; toast(p, "BOARDING", 2); bump("gsRelief"); return ""; }
  return gsCall(p.team, p);
}
// F again before he is aboard: the seat is free for others and his to take once more. True when there was something to give back
function gsRefund(p) { const K = p.stk; if (!K.token) { K.token = true; K.seatT = 0; K.seatAt = TNOW; if (!K.due.includes("gunship")) K.due.push("gunship"); } }
function gsCancel(p) {
  const S = GS; if (!S || S.want !== p.slot || p.bot) return false; S.want = -1; S.vac = TNOW; gsRefund(p);
  toast(p, "SEAT GIVEN UP", 2); bump("gsCancelled"); return true;
}
function gsCall(team, p) {
  const G = CONFIG.GUNSHIP, T0 = G.TIME, v = vehs.find((q) => q.kind === "gunship" && q.team === team), s = gsSide[team], foe = otherTeam(team); if (!v) return "NO GUNSHIP";
  s.n++; s.next = TNOW + G.RULES.GAP;
  const hp = gsFullHp(sideCount(foe, (q) => !q.afk));
  Object.assign(v, { hp, hpMax: hp, hitAt: -99, hitFrom: null, last: { slot: -1, src: "", at: -99 }, crewedAt: -99, state: "none" }); v.dmgBy.clear();
  // want: the slot to be taken aboard. bot: the bot in whose name the crew shoots. vac: empty since. ms: missiles. fl: flares
  GS = Object.assign(gsPlan(team, TNOW + T0.SIREN + T0.IN), {
    v, team, st: "called", want: p.bot ? -1 : p.slot, sayAt: 0, bot: p.bot ? p.slot : -1, vac: TNOW, freeAt: 0,
    gun: 0, g25: gunFresh(), clip: G.GUNS.g40.CLIP, next40: 0, load40: 0, ready105: 0, zoom: false, L: 0, checkAt: 0, actAt: 0, actYaw: 999, actPitch: 999, bail: 0, useUp: false,
    small: { lvl: G.RIFLE.BURST, at: TNOW }, tank: { lvl: G.TANK_MG.BURST, at: TNOW }, msHits: 0, msSeen: 0, msAt: -99, limit: false, flares: G.FLARES.COUNT, flAt: -99, flUntil: 0, flPos: null, flVel: null, flFx: 0,
    ai: { next: 0, t: null, since: 0, n: -1, off: v3(0, 0, 0) }, sent: null, scale: 1, smoke: false, burn: false, droneAt: 0, lost: {}, kills: 0, shots: 0, manned: 0, crew: 0 });
  gsHurtMen.clear(); gsShooters.clear();
  announceTeam(team, "OUR GUNSHIP", "", "good", 3, 3); announceTeam(foe, "ENEMY GUNSHIP", "", "warn", 4, 3);
  sndWarn("siren", { team: foe, id: "gs" }); gsLamps("amber"); if (!p.bot) toast(p, "ABOARD IN " + Math.round(T0.SIREN + T0.IN - T0.BOARD), 4);
  log("gunship: " + TEAM_NAME[team] + ", called by " + p.name + ", " + hp + " HP, number " + s.n);
  return "";
}
// the lamps in the world (LAYOUT.lamps: cf_lamp_<id>_amber and _red): amber from the siren, red on station, "" = off. The ones on the AA guns are lit all the time
function gsLamps(how) {
  for (const l of LAYOUT.lamps || []) for (const c of ["amber", "red"]) fire("cf_lamp_" + l.id + "_" + c, how === c ? "Enable" : "Disable");
  gsPilot(how);
}
function gsPilot(on) { for (let i = 1; i <= (LAYOUT.aa || []).length; i++) fire("cf_aa_" + i + "_lamp", on ? "Enable" : "Disable"); }
// for the screen and the sounds: left = s until the station starts, then s it still lasts
function gsPhase() { const S = GS; return S ? { state: S.st, left: Math.max(0, S.st === "station" ? S.t1 - TNOW : S.t0 - TNOW), team: S.team, hp: S.v.hp / S.v.hpMax } : { state: "none", left: 0, team: 0, hp: 0 }; }

// ------------------------------------------------------------------ the seat
function gsSeatEye(v) { return local(v.pose.pos, v.pose.B, v.data.eye); }
vehKind({
  kind: "gunship", count: 1, reach: 0, leaveKey: false, pay: { event: "aircraft", assist: "airassist" },      // no boxes here: gsHit has them
  make(team) {
    if (!gsPlane) return null;
    const C = CONFIG.GUNSHIP.SEAT, M = gsModel(team), e = M.eye || C.EYE, D = gsPlane.dir;
    const v = vehNew("gunship", "gunship_" + sideOf(team), team, CONFIG.GUNSHIP.HP.BASE, [{ key: "gunner", cam: { mode: "eye", at: gsSeatEye }, body: (q) => ({ pos: gsSeatEye(q), ang: { pitch: 40, yaw: wrap180(q.pose.ang.yaw + 90 * D), roll: 0 } }) }]);
    v.ent.body = need(gsName(team, "body"));
    // the eye and the muzzles are on the inner side of the turn, the eye clear of the hull
    v.data = { eye: [e[0], D * Math.max(C.SIDE, Math.abs(e[1])), e[2]], guns: [0, 1, 2].map((k) => { const g = M.guns && M.guns[k] || [80 - 85 * k, 60, -8]; return [g[0], D * Math.abs(g[1]), g[2]]; }) };
    // with a gunner aboard flash, streak and shell come out of the guns he sees beside him (the ones outside hang 170 u further ahead: his rounds came from nowhere, seen in CS2 28 Dec)
    if (C.STATION && M.station && M.near) { const y = v.data.eye; v.data.near = M.near.map((q) => [y[0] + q[0], y[1] + D * Math.abs(q[1]), y[2] + q[2]]); }
    return v;
  },
  canEnter: (v, seat, p) => (GS && GS.v === v && !GS.crash && !p.bot ? "" : "NO"),
  onEnter: gsAboard, onLeave: gsAshore, boxes: () => [], exits: () => [], home: (v) => v.pose, onDeath: gsFall,
});
// the hidden sniper rifle whose scope is the zoom: no rounds, and nothing else in his hands CS2 could switch to
function gsGiveScope(pawn) {
  const W = CONFIG.GUNSHIP.SEAT.WEAPON; give(pawn, W, true);
  try { const w = pawn.FindWeapon(W); if (w) { w.SetClipAmmo(0); w.SetReserveAmmo(0); } } catch (e) {}
}
function gsAboard(v, seat, p, pawn) {
  Object.assign(GS, { want: -1, bot: -1, actAt: TNOW, actYaw: 999, bail: 0, useUp: false, zoom: false, L: 0, checkAt: TNOW + 1 }); GS.crew++; seat.cam.mode = "eye"; seat.at = null;
  if (CONFIG.LAB.ZOOM === "scope") gsGiveScope(pawn);
  gsStation(v.team, true);
  hintOnce(p, "gs", "A S D  GUNS"); bump("gsBoarded");
}
function gsAshore(v, seat, p, why) {
  const w = pawnOf(p.slot); drawGunner(p, null); gsStation(v.team, false); seat.cam.mode = "eye"; if (p.hold.kind === "bail") holdStop(p);
  if (isAlive(w)) { try { w.DestroyWeapons(); } catch (e) {} }      // the scope is not his to keep
  if (GS && GS.v === v && v.hp > 0 && why !== "round") gsVacant(GS);
}
// his place with the breeches of the three guns, drawn round the camera while he sits there. It fades out at 600 u, so nobody on the ground sees it
function gsStation(team, on) { if (gsModel(team).station && CONFIG.GUNSHIP.SEAT.STATION) fire(gsName(team, "station"), on ? "TurnOn" : "TurnOff"); }
// nobody has the seat: whoever holds a token may take it; until then the crew shoots by itself, worse than a man
function gsVacant(S) {
  S.want = -1; S.vac = TNOW; if (!gsSeatFree(S)) return;
  for (const q of players.values()) if (!q.bot && q.team === S.team && hasToken(q)) { if (!q.seat) q.stk.sayAt = TNOW; toast(q, q.seat ? "GET OUT: GUNSHIP" : "F (HOLD)  GUNSHIP", 4); }
}
// out of the seat and into the briefing room, no death counted; he deploys again from there. The flight ends his streak
function gsPutOut(p, pawn) { vehLeave(p, pawn, "deploy"); stkEnd(p); if (!isAlive(pawn)) return; toLobby(p, pawn); lobbyIn(p, false); bump("gsHome"); }
// where he may step aboard: the briefing room, his own base, an own flag. Nobody is taken out of a fight, or out of a place he reached
function gsDoor(p, r) { if (!p.deployed) return true; if (!r || !r.alive) return false; return inBase(p, r.pos) || flags.some((f) => f.active && f.owner === p.team && inFlag(f, r.pos)); }
// takes the caller aboard. A dead man, or one too far out, is waited for a little; then the seat is offered on
function gsBoard(S) {
  const R = CONFIG.GUNSHIP.RULES, p = players.get(S.want), r = rosterAt[S.want], t = S.t0 - CONFIG.GUNSHIP.TIME.BOARD, late = TNOW > S.t0 + R.BOARD_LATE && TNOW - S.vac > R.BOARD_LATE;
  if (!p || p.team !== S.team || p.afk) { gsVacant(S); return; }
  if (TNOW > S.t1 - 3) { gsCancel(p); toast(p, "TOO LATE", 2); return; }      // hardly any station left: he keeps his seat for the next one
  const door = gsDoor(p, r); if (TNOW >= t - R.SOON && TNOW >= S.sayAt && p.deployed) { S.sayAt = TNOW + 1; if (!door) toast(p, "GO TO A FLAG", 1.2); else if (TNOW < t) toast(p, "ABOARD IN " + Math.ceil(t - TNOW), 1.2); }
  if (TNOW < t) return;
  if (!r || !r.alive || !r.pawn || !door || TNOW - p.spawnAt < 0.3) { if (late) { toast(p, "SEAT GIVEN UP", 3); gsVacant(S); } return; }
  if (p.seat) { if (p.seat.v) vehLeave(p, r.pawn, "vehicle"); else mountLeave(p, r.pawn, "key"); }
  const was = p.deployed; if (!was) { p.deployed = true; p.deployedAt = TNOW; p.safe.until = -1; }
  if (!vehEnter(p, r.pawn, S.v, 0)) { p.deployed = was; if (late) gsVacant(S); }
}

// ------------------------------------------------------------------ the guns. Where a round lands is fixed at the trigger; what it does is worked out when it arrives
for (const k of GS_GUNS) PJ.kind[k] = { move: "timed", men: false, veh: false, ents: k === "g25" ? null : "cf_shell_", life: 3, onHit: (pj, h) => gsBurst(k, pj, h.pos) };
function gsEyeAt(S, t) { const P = gsPoseOf(S, t); return { o: local(P.pos, P.B, S.v.data.eye), yaw: P.ang.yaw + 90 * gsPlane.dir }; }
// can the guns point there, and is it outside the other side's sanctuary?
function gsAllowed(S, E, yaw, pitch) {
  const G = CONFIG.GUNSHIP.GUNS; if (Math.abs(wrap180(yaw - E.yaw)) > G.ARC || pitch < (S.zoom ? G.DOWN_ZOOM : G.DOWN_MIN) || pitch > G.DOWN_MAX) return false;
  const d = dirOf({ pitch, yaw, roll: 0 }); return !safeFrom(vadd(E.o, d, (E.o.z - DATUM) / -d.z), "gunship", S.team);
}
function gsShoot(S, k, o, dir, by) {
  const G = CONFIG.GUNSHIP.GUNS, g = GS_GUNS[k], K = G[g], pj = pjFire({ kind: g, pos: o, dir, to: vadd(o, dir, Math.min(G.RANGE, (o.z - DATUM + 400) / -dir.z)), at: TNOW + K.FLIGHT, by, team: S.team }); if (!pj) return false;
  const m = local(S.v.pose.pos, S.v.pose.B, (by !== undefined && by >= 0 && S.v.data.near || S.v.data.guns)[k]), d = vsub(pj.to, m), n = vlen(d) || 1, a = angOf(vscale(d, 1 / n)); S.shots++; pj.from = m; bump("gs_" + g);
  if (k === 0) { tracer(m, vscale(d, 1 / n), n, CONFIG.TRACER_FAR); if (S.g25.shots % 4 !== 1) return true; }
  else if (pj.ent) { try { pj.ent.Teleport({ position: m, angles: a }); } catch (e) {} }
  fxMuzzle(m, a); sndAt(g, m); if (k === 2) gsWarn(S, pj, K);
  return true;
}
// the 105 is announced where it will land, before it does: the whistle, and for each man near it an arc at the screen edge towards the place
function gsWarn(S, pj, K) {
  const R = K.R_EDGE + K.WARN; sndWarn("whistle", { pos: pj.to, r: R, id: "g105" });
  for (const r of roster) if (r.alive && r.p.deployed && !r.p.bot && !r.p.seat && r.team !== S.team && dist3(r.pos, pj.to) < R) edgeArcAt(r.p, pj.to, "shell", K.FLIGHT);
}
function gsBurst(g, pj, at) {
  const K = CONFIG.GUNSHIP.GUNS[g], pos = v3(at.x, at.y, at.z + 10);
  if (g === "g25") { if (pj.id & 1) fxMuzzle(pos, { pitch: -90, yaw: 0, roll: 0 }); }
  else { fxBoom(pos); sndAt(g + "hit", pos); if (g === "g105") { fxBoom(vadd(pos, v3(70, 30, 0), 1)); fxBoom(vadd(pos, v3(-50, 60, 0), 1)); } }
  blast({ pos, r0: K.R_FULL, r1: K.R_EDGE, dmg: K.DAMAGE, edge: K.EDGE, by: pj.by, team: pj.team, src: g, cover: 0.4 });
  if (!K.TANK) return;
  for (const v of tkAll) {                       // armour by the tank's own table: on the hull, or for the 105 close to it
    if (!vehAlive(v) || !vehFoe(v, pj.team) || dist2(v.pose.pos, at) > 420 || safeFrom(v.pose.pos, g, pj.team)) continue;
    let d = 1e9; for (const b of vehBoxes(v)) d = Math.min(d, boxDist(b, at));
    if (d <= K.TANK) tkHurtBy(v, g, "top", pj.by); else if (d <= (K.TANK_NEAR || 0)) tkHurtBy(v, "g105near", "top", pj.by);
  }
}
// one tick of the three guns: want = the gun that fires now, or -1. The others go on cooling and loading
function gsGuns(S, want, o, dir, by, dt) {
  const G = CONFIG.GUNSHIP.GUNS;
  if (gunTick(S.g25, G.g25, want === 0, dt)) gsShoot(S, 0, o, dir, by);
  if (!S.clip && TNOW >= S.load40) S.clip = G.g40.CLIP;
  if (want === 1 && S.clip > 0 && TNOW >= S.next40 && gsShoot(S, 1, o, dir, by)) { S.next40 = TNOW + G.g40.GAP; if (--S.clip === 0) S.load40 = TNOW + G.g40.RELOAD; }
  if (want === 2 && TNOW >= S.ready105 && gsShoot(S, 2, o, dir, by)) S.ready105 = TNOW + G.g105.RELOAD;
}
// how ready the three guns are, 0..1: cool, loaded, loaded
function gsReady(S) { const G = CONFIG.GUNSHIP.GUNS; return [1 - S.g25.heat, S.clip ? S.clip / G.g40.CLIP : clampN(1 - (S.load40 - TNOW) / G.g40.RELOAD, 0, 0.99), clampN(1 - (S.ready105 - TNOW) / G.g105.RELOAD, 0, 1)]; }

// ------------------------------------------------------------------ the man in the seat
function gsMan(S, p, r, dt) {
  const G = CONFIG.GUNSHIP, C = G.SEAT, pawn = r.pawn, e = eyeOf(pawn), on = S.st === "station" && !game.over; S.manned += on ? dt : 0;
  if (inHeld(p, IN.ATTACK) || p.in.pressed || Math.abs(wrap180(e.yaw - S.actYaw)) > 0.3 || Math.abs(e.pitch - S.actPitch) > 0.3) { S.actAt = p.afkAt = TNOW; S.actYaw = e.yaw; S.actPitch = e.pitch; }
  if (on && TNOW - Math.max(S.actAt, S.t0) > G.RULES.IDLE) { bump("gsIdle"); gsPutOut(p, pawn); toast(p, "SEAT GIVEN UP", 3); return; }
  // E held for a second: out. An E still down from before does not count
  if (!inHeld(p, IN.USE)) { S.useUp = true; if (S.bail) { S.bail = 0; holdStop(p); } }
  else if (S.useUp) { S.bail += dt; p.hold.kind = "bail"; if (S.bail >= C.BAIL) { gsPutOut(p, pawn); return; } if ((TICK & 3) === 0) drawHold(p, "LEAVE", S.bail / C.BAIL); }
  if (inPressed(p, IN.LEFT)) S.gun = 0; else if (inPressed(p, IN.BACK)) S.gun = 1; else if (inPressed(p, IN.RIGHT)) S.gun = 2;
  if (inPressed(p, IN.JUMP)) gsDropFlares(S);
  gsZoom(S, p, pawn, e);
  const E = gsEyeAt(S, TNOW - G.GUNS.LAG), ok = on && gsAllowed(S, E, e.yaw, e.pitch);      // from where he saw it, a moment ago
  gsGuns(S, ok && inHeld(p, IN.ATTACK) ? S.gun : -1, E.o, dirOf(e), p.slot, dt);
  S.limit = !ok;                                 // the reticle and the three bars are drawGunner's
}
// MOUSE2. "scope": CS2 zooms the hidden rifle all by itself; the script only sees to it that he has it. "dolly": the camera moves in along the view. "none": no zoom
function gsZoom(S, p, pawn, e) {
  const C = CONFIG.GUNSHIP.SEAT, way = CONFIG.LAB.ZOOM;
  if (way === "dolly") { if (inPressed(p, IN.ATTACK2)) S.zoom = !S.zoom; gsDolly(S, p, e); }
  if (way === "scope" && (TICK & 3) === 0) { try { S.zoom = pawn.IsScoped(); } catch (err) {} }
  if (way !== "scope" || TNOW < S.checkAt) return; S.checkAt = TNOW + C.GUN_CHECK;      // G drops it
  let have = true; try { have = !!pawn.FindWeapon(C.WEAPON); } catch (err) {} if (!have) { gsGiveScope(pawn); bump("gsRegive"); }
}
function gsDolly(S, p, e) {
  const D = CONFIG.GUNSHIP.DOLLY, cam = p.cam, a = ent("cf_gunship_cam"), eye = gsSeatEye(S.v); if (!cam || !a) return;
  let L = 0; if (S.zoom && e.pitch > D.OFF_BELOW) { const s = Math.sin(e.pitch * D2R); L = Math.max(0, gsPlane.h / s - Math.max(D.BACK, D.CLEAR / s)); }
  if (L > 0) { try { a.Move({ position: eye }); } catch (err) {} }
  if (TICK % D.EVERY || (Math.abs(L - S.L) < D.STEP && (L > 0) === (S.L > 0))) return;
  try {
    if (L > 0) { cam.SetFollowConfig({ followEntity: a, followOffset: v3(0, 0, 0), cameraOffset: v3(L, 0, 0), clipCameraOffset: false }); if (!(S.L > 0)) cam.SetMode(CustomCameraMode.FOLLOW_POSITION); }
    else { cam.Teleport({ position: eye }); cam.SetMode(CustomCameraMode.CONTROLLED_POSITION); }
    S.v.seats[0].cam.mode = L > 0 ? "dolly" : "eye"; S.L = L;
  } catch (err) { logErr("gunship zoom", err); }
}

// ------------------------------------------------------------------ nobody in the seat: the crew shoots by itself, 25 and 40 mm, late and wide of the mark
function gsPick(S, E, keep) {                    // the man it already shoots at, or of a few enemies in the arc the one with most others round him; one line of sight
  const A = CONFIG.GUNSHIP.AI, n = roster.length, from = keep ? Math.max(0, roster.indexOf(keep)) : Math.floor(Math.random() * n); let best = null, bn = 0;
  for (let i = 0, k = 0; i < (keep ? 1 : n) && k < A.PICK; i++) {
    const r = roster[(from + i) % n]; if (!r.alive || r.team !== otherTeam(S.team) || !r.p.deployed || r.p.seat || inSafe(r.team, r.pos) || safeCovered(r.p)) continue;
    const a = angOf(vnorm(vsub(r.pos, E.o))); if (!gsAllowed(S, E, a.yaw, a.pitch)) continue; k++;
    let c = 1; for (const q of roster) if (q !== r && q.alive && q.team === r.team && q.p.deployed && dist3(q.pos, r.pos) < A.GROUP) c++;
    if (c > bn) { bn = c; best = r; }
  }
  if (!best) return null;
  const c = v3(best.pos.x, best.pos.y, best.pos.z + 40), tr = glTrace("ai", { start: E.o, end: c, ignoreEntity: ignoreFor(E.o, c), ignorePlayers: true });
  return !tr || (tr.didHit && tr.fraction < 0.98) ? null : { r: best, n: bn };
}
function gsCrew(S, dt) {
  const A = CONFIG.GUNSHIP.AI, I = S.ai; let want = -1, dir = null, o = null; S.v.crewedAt = TNOW;
  if (A.COVER && S.st === "station" && !game.over && TNOW - S.vac > A.WAIT) {
    const E = gsEyeAt(S, TNOW), el = TNOW - I.since - A.REACT;
    if (TNOW >= I.next) { I.next = TNOW + A.RETARGET * (SHED >= 3 ? 2 : 1); const old = I.t && TNOW - I.since < A.HOLD ? I.t : null; let t = old && gsPick(S, E, old.r); if (!t) t = gsPick(S, E, null); if (t && (!I.t || I.t.r !== t.r)) { I.since = TNOW; I.n = -1; } I.t = t; }
    else if (I.t && I.t.r.alive && el >= 0 && el % (A.BURST + A.PAUSE) < A.BURST) {
      const n = Math.floor(el / (A.BURST + A.PAUSE)); if (n !== I.n) { I.n = n; I.off = v3(gauss() * A.ERR, gauss() * A.ERR, 20); }      // each burst has its own miss
      o = E.o; dir = vnorm(vsub(vadd(I.t.r.pos, I.off, 1), o)); const a = angOf(dir);
      if (gsAllowed(S, E, a.yaw, a.pitch)) want = I.t.n >= A.GROUP_MIN && S.clip > 0 ? 1 : 0;
    }
  }
  gsGuns(S, want, o, dir, S.bot, dt);
}

// ------------------------------------------------------------------ hit, burning, falling
// body groups of our models (no call for them: the input SetBodyGroup, "<name>,<choice>"): the propellers as discs or as blades, the left wing whole or broken off
function gsParts(team, disc, wing) {
  const M = gsModel(team); if (M.prop) for (let i = 1; i <= 4; i++) fire(gsName(team, "prop" + i), "SetBodyGroup", M.prop + "," + (disc(i) ? 1 : 0));
  if (M.wing) fire(gsName(team, "body"), "SetBodyGroup", M.wing + "," + (wing ? 0 : 1));
}
function gsWhole(team) { gsParts(team, () => true, true); if (gsModel(team).skins > 1) fire(gsName(team, "body"), "Skin", 0); gsStation(team, false); }      // new for the next flight
function gsStick(nm, v, on, at) {                // smoke and fire hang on the body, at a burning engine
  const e = ent(nm); if (!e) return;
  try { if (on) { e.Teleport({ position: local(v.pose.pos, v.pose.B, at || [20, 190, 30]), angles: v.pose.ang }); e.SetParent(v.ent.body); fire(nm, "Start"); } else { fire(nm, "Stop"); e.SetParent(undefined); parkEnt(e, 60); } } catch (err) { logErr("gunship smoke", err); }
}
function gsLook(S) {                             // smoke at half, fire at a quarter: looks only, no gun is lost
  const v = S.v, H = CONFIG.GUNSHIP.HP, f = v.hp / v.hpMax, M = gsModel(S.team), skins = M.skins | 0;
  if (!S.smoke && f <= H.SMOKE) { S.smoke = true; gsStick("cf_gunship_smoke", v, true, M.smoke); if (skins > 1) fireEnt(v.ent.body, "Skin", 1); }
  if (!S.burn && f <= H.FIRE) { S.burn = true; gsStick("cf_gunship_fire", v, true, M.fire); if (skins > 2) fireEnt(v.ent.body, "Skin", 2); }
}
// shot down (30_vehicle has reported it and killed the gunner): a curve to the crash place that asks for the least of a turn
function gsFall(v) {
  const S = GS, T0 = CONFIG.GUNSHIP.TIME; if (!S || S.v !== v) return;
  const P = gsPoseOf(S, TNOW), h = vnorm(v3(P.vel.x, P.vel.y, 0)), foe = otherTeam(S.team); let site = null, bs = 1e9;
  for (const c of LAYOUT.crash || []) { const q = arr3(c), d = dist2(q, P.pos) || 1, s = Math.abs(d - 3000) + 1500 * (1 - ((q.x - P.pos.x) * h.x + (q.y - P.pos.y) * h.y) / d); if (s < bs) { bs = s; site = q; } }
  // a map with no crash place: down along its own way, no wreck left
  const to = site || v3(P.pos.x + h.x * 1500 - (P.pos.x - gsPlane.c[0]) * 0.3, P.pos.y + h.y * 1500 - (P.pos.y - gsPlane.c[1]) * 0.3, DATUM), secs = clampN(dist3(P.pos, to) / T0.CRASH_V, T0.CRASH_MIN, T0.CRASH_MAX), k = 1.15 / secs;
  gsLook(S); gsParts(S.team, (i) => i > 2, false);      // the left wing goes, the two left engines (prop 1 and 2) stand still
  S.crash = { at: TNOW, secs, p0: P.pos, v0: P.vel, p1: to, v1: v3((to.x - P.pos.x) * k, (to.y - P.pos.y) * k, (to.z - P.pos.z) * 1.6 / secs), wreck: !!site, site, done: false }; S.st = "crash"; gsNow = null;
  const w = players.get(S.want); S.want = -1; if (w && !w.bot && w.team === S.team) gsRefund(w);      // he waited for a seat that is gone: the reward stays his
  announceTeam(S.team, "GUNSHIP LOST", "", "bad", 4, 3); announceTeam(foe, "GUNSHIP DOWN", "", "good", 4, 3);
  const q = players.get(v.last.slot); if (q) feed(String(q.name).slice(0, 16) + ": GUNSHIP DOWN", sideOf(foe));
  sndWarn("gsdown", { pos: P.pos, id: "gs" }); gsLamps(""); gsReport(S, "shot down by " + v.last.src);
}
function gsImpact(S) {
  const C = S.crash, K = CONFIG.GUNSHIP.CRASH, v = S.v, at = C.p1, yaw = angOf(vnorm(vsub(at, C.p0))).yaw, B = angleBasis({ pitch: 0, yaw, roll: 0 }); C.done = true; S.freeAt = TNOW + CONFIG.GUNSHIP.TIME.WRECK_SKY; v.state = "none";
  for (let i = 0; i < 4; i++) fxBoom(v3(at.x + gauss() * 120, at.y + gauss() * 120, at.z + 30 + i * 20));
  sndAt("gscrash", at); gsStick("cf_gunship_smoke", v, false); gsStick("cf_gunship_fire", v, false); parkEnt(v.ent.body, 40);
  blast({ pos: v3(at.x, at.y, at.z + 40), r0: K.R_FULL, r1: K.R_EDGE, dmg: K.DAMAGE, edge: K.EDGE, by: -1, team: 0, src: "crash", cover: 0.4 });
  if (!C.wreck) return;
  const put = (nm, p, y) => { const e = ent(nm); if (e) { try { e.Teleport({ position: p, angles: { pitch: 0, yaw: wrap180(y), roll: 0 } }); } catch (err) {} } };
  // the layout knows for eight ways of falling where the pieces lie clear of houses and walls ([x, y, z, pitch, yaw, roll, scale], 0 = no room for it)
  const W = (LAYOUT.wrecks || [])[(LAYOUT.crash || []).findIndex((q) => dist2(arr3(q), C.site) < 1)], row = W && W[((Math.round(yaw / 45) % 8) + 8) % 8]; let seat = at;
  K.WRECK.forEach(([part, f, l, y], i) => {
    const nm = gsName(S.team, "wreck_" + part), q = row ? row[i] : null; if (!row) { put(nm, local(at, B, [f, l, 0]), yaw + y); return; } if (!q) return;
    const e = ent(nm); if (!e) return; if (part === "engine") seat = arr3(q);
    try { e.Teleport({ position: arr3(q), angles: { pitch: q[3], yaw: q[4], roll: q[5] } }); e.SetModelScale(q[6]); } catch (err) { logErr("wreck", err); }
  });
  for (const nm of ["cf_gunship_smoke", "cf_gunship_fire"]) { put(nm, vadd(seat, v3(0, 0, 1), 40), yaw); fire(nm, "Start"); }      // at the engine, where there is one
}
// the last wreck stays until the next gunship comes or the round ends
function gsClear() { for (const t of TEAMS) for (const k of ["tail", "wing", "engine"]) parkEnt(ent(gsName(t, "wreck_" + k)), 50); gsStick("cf_gunship_smoke", null, false); gsStick("cf_gunship_fire", null, false); }
// one line a sortie: CONFIG.GUNSHIP.HP.PER_ENEMY is tuned with it (g1 section 5.3)
function gsReport(S, how) {
  const row = { team: S.team, how, secs: Math.max(0, Math.min(TNOW, S.t1) - S.t0), manned: S.manned, hp: S.v.hpMax, left: S.v.hp, lost: S.lost, kills: S.kills, shots: S.shots, crew: S.crew }; gsLog.push(row); if (gsLog.length > 40) gsLog.shift();
  log("gunship: " + TEAM_NAME[S.team] + " " + how + ", " + row.secs.toFixed(0) + " s on station (" + S.manned.toFixed(0) + " with a gunner), " + S.kills + " kills, " + S.shots + " shots, HP " + Math.round(row.left) + " of " + row.hp + ", lost to " + (Object.entries(S.lost).map(([k, n]) => k + " " + Math.round(n)).join(" ") || "nothing"));
}
// home, or cut short by the end of the round
function gsEnd(S, how) {
  const v = S.v; gsReport(S, how); v.state = "none"; gsNow = null; GS = null; parkEnt(v.ent.body, 40);
  gsClear(); gsLamps("");
}

// ------------------------------------------------------------------ the frame
function gsDrive() {
  const S = GS; if (!S) return; const T0 = CONFIG.GUNSHIP.TIME, v = S.v, C = S.crash, k = v.seats[0].slot;
  if (C && C.done) { if (TNOW >= S.freeAt) GS = null; return; }
  if (S.st === "called") { if (TNOW < S.t0 - T0.IN) return; gsClear(); gsWhole(S.team); S.st = "in"; v.state = "ready"; gsNow = v; }
  if (S.st === "in" && TNOW >= S.t0) { S.st = "station"; gsLamps("red"); }
  if (S.st === "station" && TNOW >= S.t1) { S.st = "out"; gsLamps(""); }
  if (S.st === "out" && k >= 0 && TNOW >= S.t1 + T0.OFF) { const q = players.get(k); if (q) gsPutOut(q, pawnOf(k)); }
  if (S.st === "out" && TNOW >= S.t1 + T0.OUT) { gsEnd(S, "went home"); return; }
  v.pose = gsPoseOf(S, TNOW); v.vel = v.pose.vel;
  if (C && TNOW >= C.at + C.secs) gsImpact(S);
}
function gsApply() {
  const S = GS; if (!S || S.st === "called" || (S.crash && S.crash.done)) return; const v = S.v, b = v.ent.body, first = !S.sent, k = gsScale(S, TNOW); S.sent = anglesNear(v.pose.ang, S.sent);
  if (b) {
    try {
      if (first) b.Teleport({ position: v.pose.pos, angles: S.sent }); else b.Move({ position: v.pose.pos, angles: S.sent });
      if (first || (k !== S.scale && (TICK & 3) === 0)) { S.scale = k; b.SetModelScale(k); for (const q of GS_CHILD) { const e = CONFIG.LAB.CHILD_SCALE ? ent(gsName(S.team, q)) : undefined; if (e) e.SetModelScale(k); } }
    } catch (e) { logErr("gunship body", e); }
  }
  vehBody(v);
}
function gsFire(dt) {
  const G = CONFIG.GUNSHIP, S = GS, k = S && !S.crash ? S.v.seats[0].slot : -1, p = k >= 0 ? players.get(k) : undefined, r = k >= 0 ? rosterAt[k] : undefined;
  for (const q of PJ.list) {
    if (q.from && q.ent) {                       // the shells of the 40 and 105 are seen falling, on the straight line to where they land
      const u = 1 - (q.at - TNOW) / G.GUNS[q.kind].FLIGHT; if (u > 0 && u < 1) { try { q.ent.Move({ position: vadd(q.from, vsub(q.to, q.from), u) }); } catch (e) {} }
    } else if (q.kind === "missile" && S && !S.crash && q.team !== S.team) {
      S.msAt = TNOW; if (!q.gsSeen) { q.gsSeen = true; S.msSeen++; if (p) hintOnce(p, "gsfl", "SPACE  FLARES"); else q.gsBeat = Math.random() < G.AI.FLARE; }
      if (q.gsBeat && !p && dist3(q.pos, S.v.pose.pos) < G.AI.FLARE_R) { q.gsBeat = false; gsDropFlares(S); }
    }
  }
  if (!S || S.crash || S.st === "called") return;
  if (p && r && r.alive && r.pawn) gsMan(S, p, r, dt); else gsCrew(S, dt);
}
mod({
  name: "gunship", order: 7, drive: gsDrive, apply: gsApply, shoot: gsFire,
  load() { if (!gsPlane) logOnce("orbit", "no orbit in the layout: no gunship"); else gsLamps(""); },
  // a new CS2 round has made every entity anew (their old handles are dead); only the script's own restart has to tidy the sky
  reset(soft) { if (GS && !GS.crash) gsReport(GS, "round over"); if (GS) GS.v.state = "none"; if (soft && gsPlane) { if (GS) parkEnt(GS.v.ent.body, 40); gsClear(); } GS = null; gsNow = null; gsShooters.clear(); gsHurtMen.clear(); gsSide = { 2: { n: 0, next: 0 }, 3: { n: 0, next: 0 } }; },
  tick() {
    const S = GS; if (!S || S.crash) return;
    if (S.want >= 0) gsBoard(S);
    if (S.st === "called") return;
    gsLook(S); if (TNOW >= S.droneAt) { S.droneAt = TNOW + CONFIG.GUNSHIP.DRONE; sndWarn("drone", { pos: S.v.pose.pos, r: 6000, id: "gs" }); }
  },
  hud(p) { const S = GS; if (S && p.seat && p.seat.v === S.v) drawGunner(p, { gun: S.gun, bars: gsReady(S), left: gsPhase().left, flares: S.flares, hp: S.v.hp / S.v.hpMax, warn: TNOW - S.msAt < 0.3, limit: S.st === "station" && S.limit }); },
  leave(p, pawn, why) { const S = GS; gsShooters.delete(p.slot); if (!S || (why !== "team" && why !== "disconnect")) return; gsHurtMen.delete(p.slot); if (S.bot === p.slot) S.bot = -1; if (S.want === p.slot) gsVacant(S); },
  onKill(ev) { const S = GS; if (S && GS_GUNS.includes(ev.src)) { S.kills++; gsHurtMen.add(ev.victim.slot); } },
  onGunFire(ev) { if (gsNow) gsRifle(ev.p, ev.pawn); return undefined; },
  // a man it has killed takes half its damage for his first seconds back
  onDamage(ev) { const A = CONFIG.GUNSHIP.AGAIN; return gsHurtMen.has(ev.p.slot) && GS_GUNS.includes(ev.src) && TNOW - ev.p.deployedAt < A.SECS ? { damage: ev.damage * A.K } : undefined; },
  save() { return { side: gsSide }; }, restore(d) { if (d && d.side) gsSide = d.side; },
  counts() { return GS ? { gunship: GS.st } : {}; },
});
