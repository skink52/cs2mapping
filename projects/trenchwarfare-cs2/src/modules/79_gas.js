// 79_gas: gas shells (10 Dec 2026). Each mortar tube gets a gas bomb every GAS.EVERY seconds (the first GAS.FIRST s into the round):
// a crewman takes it from the ammo box with [R] instead of [E], loads and fires it as usual (70_mortar), and AI crews load one when
// their target has company. It bursts with a small charge (BURST_R / BURST_DMG) and leaves a cloud: it grows from R0 to R1 over GROW s,
// drifts with the round's wind and lasts LASTS s. Anyone of the other side inside it (2D radius; from BELOW under the burst to ABOVE
// over it, so it fills the trench under it) takes DPS a second, credited to the crewman who fired it while he is still that player on
// that side (creditOf), as a mortar kill. The men near it hear the alarm; a man in a cloud sees the tw_gas tint and feels the hits (no toasts:
// skink52, 11 Dec 2026). Rigs (tools/patch_gas.py, chain stage 8g_gas): tw_gas_N (info_particle_system, particles/tw/tw_gas.vpcf, moved with the
// cloud) and tw_gas_snd_N (point_soundevent tw.gas_alarm, started at the burst). On a map without rigs the clouds still work, unseen.

let gasRigs = null;                    // found per round (map entities are re-created every round)
const clouds = [];
let gasWind = { x: 0, y: 0 }, gasLast = 0;
const gassed = new Set();              // slots that see the tint
function gasReset(t) {
  gasRigs = null; clouds.length = 0; gassed.clear(); gasLast = t;
  for (const team of [T, CT]) for (const c of crews[team]) { c.gasAt = t + CONFIG.GAS.FIRST; c.gasLoaded = false; }
}
function gasFind() {
  gasRigs = [];
  const G = CONFIG.GAS;
  for (let k = 1; k <= 8; k++) {
    const p = byName("tw_gas_" + k); if (!p) continue;
    const r = { k, p, snd: byName("tw_gas_snd_" + k), park: v3(-240 + 160 * (k - 1), 200, G.PARK_Z), on: false };
    gasPark(r); gasRigs.push(r);
  }
  // the clouds drift with the star shells' wind when there is one, else a breeze of their own
  const a = Math.atan2(flareWind.y, flareWind.x) || Math.random() * 2 * Math.PI;
  gasWind = { x: Math.cos(a) * G.WIND, y: Math.sin(a) * G.WIND };
}
function gasPark(r) {
  r.on = false;
  try { fire(r.p.GetEntityName(), "Stop"); } catch (e) {}
  try { r.p.Teleport({ position: r.park }); if (r.snd) r.snd.Teleport({ position: v3(r.park.x, r.park.y + 24, r.park.z) }); } catch (e) {}
}
function gasReady(c, t) { return t >= (c.gasAt || 0); }
function gasRadius(cl, t) { const G = CONFIG.GAS; return G.R0 + (G.R1 - G.R0) * Math.min(1, (t - cl.t0) / G.GROW); }
// the burst (70_mortar impact): a cloud where it landed
function gasStart(sh, pos) {
  const G = CONFIG.GAS, t = now();
  if (gasRigs === null) gasFind();
  let rig = gasRigs.find((r) => !r.on);
  if (!rig && gasRigs.length) {                       // all rigs busy: the oldest cloud gives its rig up (it goes on, unseen)
    const old = clouds.find((q) => q.rig); if (old) { rig = old.rig; old.rig = undefined; }
  }
  const cl = { x: pos.x, y: pos.y, z: pos.z, t0: t, team: sh.team, firerSlot: sh.firerSlot, firerGen: sh.firerGen, rig, next: t + 0.2 };
  if (rig) {
    rig.on = true;
    try { rig.p.Teleport({ position: v3(cl.x, cl.y, cl.z) }); fire(rig.p.GetEntityName(), "Stop"); fire(rig.p.GetEntityName(), "Start", undefined, 0.02); } catch (e) {}
    if (rig.snd) { try { rig.snd.Teleport({ position: v3(cl.x, cl.y, cl.z + 40) }); fire(rig.snd.GetEntityName(), "StartSound"); stats.gasSounds++; } catch (e) {} }
  }
  clouds.push(cl); stats.gasClouds++;
}
function tickGas(t) {
  const G = CONFIG.GAS, dt = Math.min(0.5, Math.max(0, t - gasLast)); gasLast = t;
  const inside = new Set();
  for (let i = clouds.length - 1; i >= 0; i--) {
    const cl = clouds[i];
    if (t - cl.t0 >= G.LASTS) { if (cl.rig) gasPark(cl.rig); clouds.splice(i, 1); continue; }
    cl.x += gasWind.x * dt; cl.y += gasWind.y * dt;
    if (cl.rig) { try { cl.rig.p.Teleport({ position: v3(cl.x, cl.y, cl.z) }); } catch (e) {} }
    const r = gasRadius(cl, t), dmgNow = t >= cl.next;
    if (dmgNow) cl.next = t + G.TICK;
    const firer = dmgNow ? creditOf(cl.firerSlot, cl.team, cl.firerGen) : undefined;
    for (let s = 0; s < 64; s++) {
      const pawn = pawnOf(s); if (!pawn) continue;
      let o, team;
      try { if (!pawn.IsAlive()) continue; team = pawn.GetTeamNumber(); o = pawn.GetAbsOrigin(); } catch (e) { continue; }
      if (team !== T && team !== CT) continue;
      if (team === cl.team && !CONFIG.FRIENDLY_SPLASH) continue;
      if (dist2(o, cl) > r || o.z < cl.z - G.BELOW || o.z > cl.z + G.ABOVE) continue;
      inside.add(s);
      if (dmgNow) {
        stats.gasHits++;
        const was = stats.killsBy.gas || 0;
        hurt(pawn, { damage: G.DPS * G.TICK, damageTypes: CSDamageTypes.POISON, attacker: firer, inflictor: firer }, "gas");
        if ((stats.killsBy.gas || 0) > was) stats.gasKills++;
      }
    }
  }
  // the tint: on while in a cloud, off when out of them all
  // (on every pass, not only on entering: the cache sends nothing new, and a HUD reset inside a cloud had left the tint off)
  for (const s of inside) { const q = players.get(s); gassed.add(s); if (q) hClass(q, "tw_gas", "show", true); }
  for (const s of gassed) if (!inside.has(s)) { gassed.delete(s); const q = players.get(s); if (q) hClass(q, "tw_gas", "show", false); }
}
try { globalThis.__twDebug.gas = () => ({ rigs: gasRigs, clouds, wind: gasWind }); globalThis.__twDebug.gasStart = gasStart; } catch (e) {}
