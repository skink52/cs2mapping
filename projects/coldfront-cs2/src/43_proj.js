// ------------------------------------------------------------------ 43_proj: ONE loop for everything that flies (plan section 5.7)
// A kind says how it moves and what a hit does; nobody else steps a projectile. PJ itself is declared in 10_util.js, so that files before this
// one (tank, gunship) can register their kinds at the top level: PJ.kind.<name> = {
//   move: "ballistic" | "homing" | "timed" | "line", v0, g, acc, vmax, life, r (thickness against vehicles), veh: false, men: false, air: false,
//   ents: "cf_shell_" | "cf_rocket_" | "cf_missile_", trail: true (cf_rocket_<n>_trail beside the prop), solve(pj) (line), onHit(pj, hit), onEnd(pj),
//   late: s after the start at which the trail begins; a round that has hit by then never had one. Then only light and smoke are seen, not the prop
//   motor: s after the start at which its motor lights: trail and noise (cf_rocket_<n>_snd) begin and acc starts to push. The prop is seen all the way }
// show = where the prop starts (the tube's mouth): it slides from there onto the true path in CONFIG.LAUNCHER.JOIN s
// hit = { kind: "veh", v, face, part, pos, normal } | { kind: "gunship", key, pos, normal } | { kind: "man", pawn, slot, .. } | { kind: "world" | "ground", .. }
const pjEnts = {};                               // entity prefix -> { free: number[] }
const pjPool = { cf_shell_: "SHELL", cf_rocket_: "ROCKET", cf_missile_: "MISSILE" };
const PJ_TIMED = { g25: 1, g40: 1, g105: 1 };    // these three share one limit
// inputs have a delay so that a Stop never overtakes the Start of the same shot: a short flight would leave its smoke on at the parking place
const PJ_ON = 0.08, PJ_OFF = 0.05;
/** @type {{ ent: any, prefix: string, ei: number, at: number, trail: boolean }[]} */
const pjSpent = [];                              // props that wait where they hit, then go back to the pool
function pjCount(kind) { let n = 0; for (const q of PJ.list) if (q.kind === kind || (PJ_TIMED[kind] && PJ_TIMED[q.kind])) n++; return n; }
function pjTake(prefix) {
  const e = pjEnts[prefix] || (pjEnts[prefix] = { free: [] });
  if (!e.set) { e.set = true; const n = CONFIG.POOL[pjPool[prefix]] || 0; for (let i = 1; i <= n; i++) e.free.push(i); }
  if (!e.free.length) { const i = pjSpent.findIndex((s) => s.prefix === prefix); if (i >= 0) pjPark(pjSpent.splice(i, 1)[0]); }
  return e.free.shift() || 0;                    // the one that rests longest: the smoke of the last round still hangs in the air and belongs to its own entity
}
const pjQuiet = (s) => fire(s.prefix + s.ei + "_trail", "Stop", undefined, PJ_OFF);
// off at once, for it moves away now; young = its own Start is still on the way, so a second Stop follows that one
function pjPark(s, young) { if (s.trail) { fire(s.prefix + s.ei + "_trail", "Stop"); if (young) fire(s.prefix + s.ei + "_trail", "Stop", undefined, PJ_ON + 0.02); } parkEnt(s.ent, 100 + s.ei); if (pjEnts[s.prefix]) pjEnts[s.prefix].free.push(s.ei); }
function pjFree(pj, now0) {
  if (!pj.ei) return;
  const wait = pj.K.late || pj.K.motor, s = { ent: pj.ent, prefix: pj.K.ents, ei: pj.ei, at: TNOW + CONFIG.PROJ.LINGER, trail: wait ? pj.lit : !!pj.K.trail }; pj.ei = 0; pj.ent = undefined;
  if (pj.K.motor && pj.lit) fire(s.prefix + s.ei + "_snd", "StopSound");
  if (s.trail && !now0) { pjQuiet(s); pjSpent.push(s); } else pjPark(s, !wait && TNOW - pj.born <= PJ_ON);
}
// a round that is only light: its prop is not drawn, but goes on carrying the trail. Once a prop; without its trail on the map it stays in sight.
// The gunship's 40 and 105 take props of the same pool: theirs stood still in the air at the gun and is not missed, and they start no trail
/** @type {Map<string, any>} */ const pjDark = new Map();
function pjHide(name, e) { if (CONFIG.TANK.FX.BARE || pjDark.get(name) === e || !ent(name + "_trail")) return; try { e.SetColor({ r: 255, g: 255, b: 255, a: 0 }); pjDark.set(name, e); } catch (err) { logErr("hide " + name, err); } }
// a new one in the air, or null when its limit is reached. o = { kind, pos, dir, by, team, owner?: Veh, to?, at?, tag?, ignore?: an entity it flies through, show?: where the prop starts, look?: its model }
function pjFire(o) {
  const K = PJ.kind[o.kind]; if (!K) return null;
  if (pjCount(o.kind) >= (PJ.cap[o.kind] || 8)) { const i = PJ.list.findIndex((q) => q.kind === o.kind && q.cosmetic); if (i < 0) { bump("pjFull"); return null; } pjFree(PJ.list[i], true); PJ.list.splice(i, 1); }
  /** @type {any} */
  const pj = { id: ++PJ.seq, kind: o.kind, K, pos: o.pos, dir: o.dir, vel: vscale(o.dir, K.v0 || 0), by: o.by, team: o.team, owner: o.owner, to: o.to, at: o.at || 0, tag: o.tag, born: TNOW,
    until: TNOW + (K.life || 5), ent: undefined, ei: 0, cosmetic: !!o.cosmetic, hit: null, ignore: o.ignore || null, noAir: false, burst: false, prox: null, lit: false, off: null };
  if (K.move === "timed") {                      // the one trace is taken now: a roof in the way takes the round
    const tr = glTrace("proj", { start: pj.pos, end: pj.to, ignoreEntity: ignoreFor(pj.pos, pj.to), ignorePlayers: true }, true);
    if (tr && tr.didHit) pj.to = tr.end;
  } else if (K.move === "line") { const r = K.solve ? K.solve(pj) : null; pj.at = r ? r.at : TNOW + (K.life || 1); pj.hit = r && r.hit ? r : null; }
  if (K.ents) {
    pj.ei = pjTake(K.ents); pj.ent = pj.ei ? setLook(K.ents + pj.ei, o.look) : undefined;
    if (pj.ent) { pj.ang = angOf(pj.dir); try { pj.ent.Teleport({ position: o.show || pj.pos, angles: pj.ang }); } catch (e) {} if (o.show && K.motor) pj.off = vsub(o.show, pj.pos); if (K.late) pjHide(K.ents + pj.ei, pj.ent); else if (K.trail && !K.motor) fire(K.ents + pj.ei + "_trail", "Start", undefined, PJ_ON); }
  }
  PJ.list.push(pj); bump("pj_" + o.kind);
  return pj;
}
// the plate a shot meets as the gunner sees it: a flat shot that clips the roof counts for the side it came from
function pjPlate(h, dir) {
  const bs = vehBoxes(h.v), b = bs.find((x) => x.key === h.part) || bs[0]; if (h.face !== "top" || !b) return h.face;
  if (vdot(h.normal, b.B.u) > 0 && -vdot(dir, b.B.u) >= CONFIG.PROJ.PLATE) return "top";
  const f = vdot(dir, b.B.f), l = vdot(dir, b.B.l);
  return Math.abs(f) > Math.abs(l) ? (f < 0 ? "front" : "rear") : "side";
}
// the brush sky and the walls round the map stop a round too, but nothing bursts there: a world hit that looks down near the sky, or one at the outer walls
const PJ_WALL = LAYOUT.map.shell || null;
function pjSky(tr) { const e = tr.end, W = PJ_WALL; return (tr.normal && tr.normal.z < -0.7 && e.z > SKY_Z - 64) || (W ? e.x < W[0] + 48 || e.y < W[1] + 48 || e.x > W[2] - 48 || e.y > W[3] - 48 : outOfMap(e.x, e.y, CONFIG.PROJ.OUT * 0.6)); }
// the first thing on the way p0 -> p1: a vehicle box, the gunship, or the world and men by one trace
function pjFirst(pj, p0, p1, t0, t1) {
  const K = pj.K; let t = 2, hit = null;
  if (K.veh !== false) { const h = vehHit(p0, p1, { team: 0, skip: pj.owner, r: K.r || 0 }); if (h) { t = h.t; hit = { kind: "veh", v: h.v, face: pjPlate(h, pj.dir), part: h.part, pos: h.point, normal: h.normal }; } }
  if (K.air !== false && !pj.noAir) { const g = gsHit(p0, p1, t0, t1); if (g && g.t < t) { t = g.t; hit = { kind: "gunship", key: g.key, pos: vadd(p0, vsub(p1, p0), g.t), normal: vscale(pj.dir, -1) }; } }
  const tr = glTrace("proj", { start: p0, end: p1, ignoreEntity: ignoreFor(p0, p1, pj.ignore), ignorePlayers: K.men === false, traceHitboxes: K.men !== false }, true);
  if (tr && tr.didHit && tr.fraction < t) {
    const w = tr.hitEntity ? toPawn(tr.hitEntity) : undefined;
    hit = w ? { kind: "man", pawn: w, slot: slotOfPawn(w), pos: tr.end, normal: tr.normal } : pjSky(tr) ? { kind: "sky", pos: tr.end, normal: tr.normal } : { kind: "world", ent: tr.hitEntity, pos: tr.end, normal: tr.normal };
  }
  return hit;
}
// where its prop is drawn: at first beside the true path, for it left a tube on his shoulder and not his eyes
function pjSeen(pj, at) { if (!pj.off) return at; const k = 1 - (TNOW - pj.born) / CONFIG.LAUNCHER.JOIN; if (k <= 0) { pj.off = null; return at; } return vadd(at, pj.off, k); }
function pjOut(q) { const P = CONFIG.PROJ; return outOfMap(q.x, q.y, P.OUT) || q.z > SKY_Z + P.SKY || q.z < DATUM - P.DEEP; }
function pjTick(dt) {
  for (let i = pjSpent.length - 1; i >= 0; i--) if (TNOW >= pjSpent[i].at) pjPark(pjSpent.splice(i, 1)[0]);
  for (let i = PJ.list.length - 1; i >= 0; i--) {
    const pj = PJ.list[i], K = pj.K; let hit = null, over = false; if (!pj) continue;
    try {
      if (K.move === "timed") { if (TNOW >= pj.at) { hit = { kind: "ground", pos: pj.to, normal: v3(0, 0, 1) }; over = true; } }
      else if (K.move === "line") { if (TNOW >= pj.at) { hit = pj.hit; over = true; } }
      else {
        const p0 = pj.pos;
        if (K.move === "homing") msSteer(pj, dt); else if (K.g) pj.vel = v3(pj.vel.x, pj.vel.y, pj.vel.z - K.g * dt);
        if (K.motor && !pj.lit && TNOW - pj.born >= K.motor - 1e-6) { pj.lit = true; if (pj.ei) { fire(K.ents + pj.ei + "_trail", "Start"); fire(K.ents + pj.ei + "_snd", "StartSound"); } sndAt("motorlit", p0); }
        if (K.acc && (!K.motor || pj.lit)) { const s = vlen(pj.vel) || 1; pj.vel = vscale(pj.vel, Math.min(K.vmax || 1e9, s + K.acc * dt) / s); }
        const p1 = vadd(p0, pj.vel, dt); pj.dir = vnorm(pj.vel);
        if (pj.burst) over = true; else hit = pjFirst(pj, p0, p1, TNOW - dt, TNOW) || pj.prox;
        if (hit) over = true;
        else if (!over) {
          pj.pos = p1; over = TNOW >= pj.until || pjOut(p1);
          if (pj.ent && !over) { pj.ang = anglesNear(angOf(pj.dir), pj.ang); try { pj.ent.Move({ position: pjSeen(pj, p1), angles: pj.ang }); } catch (e) {} if (K.late && !pj.lit && TNOW - pj.born >= K.late) pj.lit = fire(K.ents + pj.ei + "_trail", "Start"); }
        }
      }
    } catch (e) { logErr("projectile " + pj.kind, e); over = true; hit = null; }
    if (!over) continue;
    PJ.list.splice(PJ.list.indexOf(pj), 1); pjFree(pj);
    if (hit && hit.kind === "sky") { hit = null; bump("skyHits"); }
    try { if (hit && K.onHit) K.onHit(pj, hit); if (K.onEnd) K.onEnd(pj, hit); } catch (e) { logErr("hit " + pj.kind, e); }
  }
}
mod({
  name: "proj", order: 10,
  load() { PJ.list.length = 0; pjSpent.length = 0; pjDark.clear(); for (const k of Object.keys(pjEnts)) delete pjEnts[k]; },
  save() { for (const q of PJ.list) pjFree(q, true); for (const s of pjSpent) pjPark(s); pjSpent.length = 0; PJ.list.length = 0; return 0; },      // a script reload: what flies is put away, or its trail runs on
  reset() { for (const q of PJ.list) pjFree(q, true); for (const s of pjSpent) pjPark(s); pjSpent.length = 0; PJ.list.length = 0; },
  leave(p, pawn, why) { if (why === "disconnect" || why === "team") for (const q of PJ.list) if (q.by === p.slot) q.by = -1; },      // a stranger in his slot gets no credit
  counts() { return { proj: PJ.list.length }; },
});
