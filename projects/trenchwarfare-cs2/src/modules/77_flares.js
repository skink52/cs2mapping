// 77_flares: star shells (10 Dec 2026). Now and then a side sends a flare up from its fire trench over no man's land: it climbs, bursts
// into light and sinks on the wind for BURN seconds, lighting the ground (and anyone out on it) from above. Enemy raiders in a trench
// bring one up over them within RAID_SOON seconds. The rigs are map entities (tools/patch_flares.py): tw_flare_N, the particle, and
// tw_flare_light_N, a dynamic shadowed light_omni2; on a map without them nothing happens. At most MAX_LIT burn at once (frame rate).
// Sound (optional emitters): tw_flare_pop_N, moved to the trench and started at launch; tw_flare_burn_N, following the star, from ignition to the end.

let flareRigs = null;                  // found per round (map entities are re-created every round)
let flareNext = 0, flareWind = { x: 0, y: 0 };
const flareRaidAt = { [T]: 0, [CT]: 0 };
function flaresFind(t) {
  flareRigs = [];
  for (let k = 1; k <= 8; k++) {
    const p = byName("tw_flare_" + k), l = byName("tw_flare_light_" + k);
    if (!p || !l) continue;
    // where patch_flares parks rig k; put back there, off, in case a reloaded script left one in the air
    const r = { k, p, l, park: v3(-240 + 160 * (k - 1), 0, CONFIG.FLARES.PARK_Z), on: false, t0: 0, from: undefined, apex: undefined, flickAt: 0, lit: false,
                pop: byName("tw_flare_pop_" + k), burn: byName("tw_flare_burn_" + k) };
    flareEnd(r); flareRigs.push(r);
  }
  const F = CONFIG.FLARES, a = Math.random() * 2 * Math.PI, w = F.DRIFT * (0.5 + Math.random() * 0.5);
  flareWind = { x: Math.cos(a) * w, y: Math.sin(a) * w };
  flareNext = t + F.FIRST[0] + Math.random() * (F.FIRST[1] - F.FIRST[0]);
  flareRaidAt[T] = 0; flareRaidAt[CT] = 0;
}
function flaresBurning() { let n = 0; for (const r of flareRigs) if (r.on) n++; return n; }
// send one up from team's fire trench at y, toward over-no-man's-land x (out: how far past the trench line)
function flareLaunch(t, team, y, out) {
  const F = CONFIG.FLARES;
  if (flaresBurning() >= F.MAX_LIT) return false;
  const r = flareRigs.find((q) => !q.on); if (!r) return false;
  const s = team === CT ? 1 : -1, fx = s * F.TRENCH_X, ax = s * (F.TRENCH_X - out);
  const gz = groundZ(ax, y);
  r.from = v3(fx, y, groundZ(fx, y) + 24);
  r.apex = v3(ax, y + (Math.random() - 0.5) * 160, gz + F.APEX[0] + Math.random() * (F.APEX[1] - F.APEX[0]));
  r.on = true; r.lit = false; r.t0 = t; r.flickAt = 0;
  try { r.p.Teleport({ position: r.from }); r.l.Teleport({ position: r.from }); } catch (e) { r.on = false; return false; }
  fire(r.p.GetEntityName(), "Start");
  if (r.pop) { try { r.pop.Teleport({ position: r.from }); fire(r.pop.GetEntityName(), "StartSound"); stats.flareSounds++; } catch (e) {} }
  stats.flares++;
  return true;
}
function flareEnd(r) {
  r.on = false; r.lit = false;
  try { fire(r.p.GetEntityName(), "Stop"); fire(r.l.GetEntityName(), "Disable"); if (r.burn) fire(r.burn.GetEntityName(), "StopSound"); } catch (e) {}
  try { r.p.Teleport({ position: r.park }); r.l.Teleport({ position: v3(r.park.x, r.park.y, r.park.z - 8) }); } catch (e) {}
}
function flareFly(r, t) {
  const F = CONFIG.FLARES, age = t - r.t0;
  let pos;
  if (age < F.RISE) {
    const u = age / F.RISE, e = 1 - (1 - u) * (1 - u);
    pos = v3(r.from.x + (r.apex.x - r.from.x) * e, r.from.y + (r.apex.y - r.from.y) * e, r.from.z + (r.apex.z - r.from.z) * e);
  } else {
    const b = age - F.RISE;
    if (b >= F.BURN) { flareEnd(r); return; }
    pos = v3(r.apex.x + flareWind.x * b, r.apex.y + flareWind.y * b, r.apex.z - F.FALL * b);
    const nm = r.l.GetEntityName();
    if (!r.lit) {
      r.lit = true; fire(nm, "SetBrightnessScale", "0.15"); fire(nm, "Enable"); r.flickAt = t + 0.08;
      if (r.burn) { const bn = r.burn.GetEntityName(); fire(bn, "SetSourceEntity", r.p.GetEntityName()); fire(bn, "StartSound"); }   // the map sets the source too
    }
    else if (t >= r.flickAt) {
      r.flickAt = t + F.FLICKER;
      const up = Math.min(1, (b - 0.08) / F.IGNITE), down = Math.min(1, (F.BURN - b) / F.FADE);
      const k = Math.max(0.02, Math.min(up, down) * (0.82 + Math.random() * 0.18));
      fire(nm, "SetBrightnessScale", k.toFixed(2));
    }
  }
  try { r.p.Teleport({ position: pos }); r.l.Teleport({ position: v3(pos.x, pos.y, pos.z - 8) }); } catch (e) { flareEnd(r); }
}
function tickFlares(t) {
  if (flareRigs === null) flaresFind(t);
  if (!flareRigs.length) return;
  const F = CONFIG.FLARES;
  for (const r of flareRigs) if (r.on) flareFly(r, t);
  if (!weatherDark(t)) { if (t >= flareNext) { flareNext = t + 5; stats.flaresHeld++; } return; }   // 74_weather: dawn, or dusk before dark
  // raiders in a trench: its defenders send one up over them (one side at a time, RAID_COOL apart)
  for (const team of [T, CT]) {
    const raiders = front.raiders[enemyOf(team)];
    if (!raiders) { flareRaidAt[team] = 0; continue; }
    if (!flareRaidAt[team]) { flareRaidAt[team] = t + F.RAID_SOON; continue; }
    if (t < flareRaidAt[team]) continue;
    let y = (Math.random() - 0.5) * 1600;
    for (const p of players.values()) if (p.raiding && p.team === enemyOf(team)) { const pw = pawnOf(p.slot); if (pw) { try { y = pw.GetAbsOrigin().y; } catch (e) {} } break; }
    if (flareLaunch(t, team, Math.max(-900, Math.min(900, y)), F.RAID_OUT)) { stats.flaresRaid++; flareRaidAt[team] = t + F.RAID_COOL; }
  }
  if (t >= flareNext) {
    flareNext = t + F.EVERY[0] + Math.random() * (F.EVERY[1] - F.EVERY[0]);
    flareLaunch(t, Math.random() < 0.5 ? T : CT, (Math.random() - 0.5) * 1800, F.OUT[0] + Math.random() * (F.OUT[1] - F.OUT[0]));
  }
}
try { globalThis.__twDebug.flares = () => flareRigs; } catch (e) {}
