// ------------------------------------------------------------------ 36_tank_burn: what a hit tank looks and sounds like, and what is left of it (skink52, 24 Dec)
// Looks only: no health is lost by it. Three steps by health (CONFIG.TANK.BURN: thin smoke, dark smoke, fire), then the explosion and the burnt hull, which burns, smokes
// and goes out. cf_tank_<id>_thin, _dark, _burn (endless effects), _death (once), _fire (loop of the fire). A map without them: the pool's explosion, nothing else
const TB_PARTS = ["thin", "dark", "burn", "fire"], TB_ON = [[], ["thin"], ["dark"], ["dark", "burn", "fire"]];
// how bad it is, 0..3. A step back only BACK over its limit, so a repair does not flicker
function tbStep(v) {
  const B = CONFIG.TANK.BURN, D = v.data;
  if (v.state === "wreck") { const t = TNOW - v.timers.wreckAt, W = tkRules().WRECK; return t < Math.min(B.FLAME, W * 0.4) ? 3 : t < Math.min(B.BLACK, W * 0.75) ? 2 : t < W - B.OUT ? 1 : 0; }
  if (!vehAlive(v)) return 0;
  const f = v.hp / v.hpMax, at = (k) => f <= B.STEP[k] + ((D.burn || 0) > k ? B.BACK : 0); return at(2) ? 3 : at(1) ? 2 : at(0) ? 1 : 0;
}
// hangs what belongs to this step on the hull, or on the wreck; what is on already and stays on is only moved, so its smoke does not tear
function tbShow(v, step) {
  const D = v.data, host = v.state === "wreck" ? "wreck" : "hull", on = TB_ON[step], was = D.burnOn || {}; if (D.burn === step && D.burnHost === host) return;
  const B = CONFIG.TANK.BURN, S = D.V, at = host === "wreck" ? B.AT_WRECK : B.AT, pos = S.B.u.z > 0.4 ? local(taPos(S), S.B, at) : vadd(taPos(S), v3(0, 0, 1), 60);      // on its roof: over what lies on top
  for (const k of TB_PARTS) {
    const e = v.ent[k], want = on.includes(k); if (!e) continue; const start = k === "fire" ? "StartSound" : "Start", stop = k === "fire" ? "StopSound" : "Stop";
    try {
      if (want && (!was[k] || D.burnHost !== host)) { e.SetParent(undefined); e.Teleport({ position: pos, angles: { pitch: 0, yaw: S.yaw, roll: 0 } }); if (v.ent[host]) e.SetParent(v.ent[host]); }
      if (want !== !!was[k] || D.burn === undefined) fireEnt(e, want ? start : stop); if (!want && was[k]) e.SetParent(undefined);
    } catch (err) { logErr("smoke of " + v.id, err); }
    was[k] = want;
  }
  if (host === "hull" && step > (D.burn || 0)) bump("tankStep" + step); D.burnOn = was; D.burn = step; D.burnHost = host;
}
// it goes up: called when the wreck stands where the hull was
function tbDeath(v) {
  const D = v.data, B = CONFIG.TANK.BURN, at = vadd(v.pose.pos, v3(0, 0, 1), 60), e = v.ent.death; let own = false;
  if (e) { try { e.Teleport({ position: at, angles: { pitch: 0, yaw: v.pose.ang.yaw, roll: 0 } }); fireEnt(e, "Stop"); fireEnt(e, "Start", undefined, 0.02); own = true; } catch (err) { logErr("explosion of " + v.id, err); } }
  fxBoom(at); if (!own) { fxBoom(local(v.pose.pos, v.pose.B, [70, 30, 80])); fxBoom(local(v.pose.pos, v.pose.B, [-70, -30, 80])); }
  sndAt("tankboom", at); D.cook = B.COOK.map((s) => TNOW + s); D.free = B.FREE.map((s) => TNOW + s); tbShow(v, tbStep(v)); bump("tankBlasts");
}
// the wreck is solid: who stood where it lies now is set beside it. Asked a few times, for the engine may move the prop a tick later and a wreck may still fall
const TB_LO = v3(-15, -15, 0), TB_HI = v3(15, 15, 50);
function tbStuck(x, y, z) { const a = v3(x, y, z + 2), tr = trace("guard", { start: a, end: v3(x, y, z + 3), mins: TB_LO, maxs: TB_HI, ignorePlayers: true }, "box"); return !!tr && !!tr.startedInSolid; }
function tbFree(v) {
  const c = v.pose.pos;
  for (const r of roster) {
    if (!r.alive || !r.pawn || r.p.seat || r.p.hidden || !r.p.deployed || dist2(r.pos, c) > 300 || Math.abs(r.pos.z - c.z) > 160 || !tbStuck(r.pos.x, r.pos.y, r.pos.z)) continue;
    const yaw = Math.atan2(r.pos.y - c.y, r.pos.x - c.x); let done = false;
    for (let ring = 0; ring < 4 && !done; ring++) for (let i = 0; i < 9 && !done; i++) {
      const a = yaw + (i & 1 ? 1 : -1) * Math.ceil(i / 2) * 0.4, d = 120 + ring * 55, x = c.x + Math.cos(a) * d, y = c.y + Math.sin(a) * d, z = grHeight(x, y); if (!Number.isFinite(z) || Math.abs(z - r.pos.z) > 90 || takenAt(x, y, z, r.slot) || !tkFree(x, y, z + 1, r.slot) || tbStuck(x, y, z)) continue;
      place(r.p, r.pawn, { pos: v3(x, y, z), ang: null }); r.pos = v3(x, y, z); done = true; bump("wreckFreed");
    }
    if (!done) bump("wreckHeld");
  }
}
function tbClear(v) { const D = v.data; D.burn = undefined; D.burnOn = {}; D.burnHost = ""; D.cook = D.free = null; fireEnt(v.ent.death, "Stop"); tbShow(v, 0); }

mod({
  name: "tankburn", order: 43,
  tick() {
    if ((TICK & 3) !== 2) return;
    for (const v of tkAll) {
      const D = v.data; if (!D || !D.V) continue;
      if (D.cook && v.state === "wreck" && TNOW >= D.cook[0]) { D.cook.shift(); const p = local(v.pose.pos, v.pose.B, [gauss() * 60, gauss() * 30, 70]); fxBoom(p); sndAt("boomat", p); if (!D.cook.length) D.cook = null; }      // what was left of its rounds
      if (D.free && v.state === "wreck" && TNOW >= D.free[0]) { D.free.shift(); tbFree(v); if (!D.free.length) D.free = D.sink ? [TNOW + 0.5] : null; }
      tbShow(v, tbStep(v));
    }
  },
});
