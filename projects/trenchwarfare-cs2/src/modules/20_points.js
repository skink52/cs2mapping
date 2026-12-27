// 20_points: named map points (CONTRACT.md "Entities"), read once per round

// named map points (cached per round, map entities are re-created every round)
let points = null;
let parkCarry = null;        // after a script reload: name -> where each aircraft (and its propeller) parks; the entities may be mid-air
function findList(prefix, max) {
  const out = [];
  for (let i = 1; i <= max; i++) { const e = byName(prefix + i); if (e) out.push(e); }
  return out;
}
// the player models this map has loaded: what its hidden props tw_uniform_1..UNIFORM_PROPS show (tools/patch_uniforms.py). A pawn never gets a
// model that is not in here: one the game has not loaded gives giant first-person weapons (docs/ASSETS.md). A loaded model stays loaded
const UNIFORM_PROPS = 64;
const loadedModels = new Set();
let uniformsBlind = false;   // the props are there but not one of them names a player model of this map: today's four are used unasked, as before
const modelKey = (m) => String(m || "").toLowerCase().replace(/\\/g, "/").replace(/\.vmdl_c$/, ".vmdl");
function modelLoaded(m) { return loadedModels.has(modelKey(m)); }
function readUniforms() {
  const had = loadedModels.size, blind = uniformsBlind, props = findList("tw_uniform_", UNIFORM_PROPS);
  for (const e of props) { try { const m = modelKey(e.GetModelName()); if (m) loadedModels.add(m); } catch (err) {} }
  uniformsBlind = props.length > 0 && ![...loadedModels].some((m) => /^models\/(tw\/players|player\/tw)\//.test(m));
  if (loadedModels.size === had && had && uniformsBlind === blind) return;
  Console.Log("[tw] uniforms: " + loadedModels.size + " models in the map; normal T " + normalUniforms(T).length + ", CT " + normalUniforms(CT).length +
              (uniformsBlind ? ". The " + props.length + " props name no player model of this map: the old ones are put on unasked" : ""));
}
function loadPoints() {
  readUniforms();
  points = { spawns: {}, trench: {}, heal: {}, plane: {}, pit: {}, seatA: {}, seatB: {}, aircraft: {}, locks: {}, mortar: {} };
  for (const u of CONFIG.UNLOCKS) {
    points.locks[u.name] = [];
    for (const e of Entities.FindByName(u.name)) { try { if (e.IsValid()) points.locks[u.name].push(e.GetAbsOrigin()); } catch (err) {} }
  }
  for (const team of [T, CT]) {
    const tg = tagOf(team);
    points.spawns[team] = [];                          // where CS2 puts this side in the briefing room (50_roles roomCheck puts a man back there)
    for (const e of Entities.FindByClass(team === T ? "info_player_terrorist" : "info_player_counterterrorist") || []) {
      try { const o = e.GetAbsOrigin(); if (o.z < CONFIG.BOTS.LOBBY_Z) points.spawns[team].push({ pos: o, ang: e.GetAbsAngles() }); } catch (err) {}
    }
    points.trench[team] = findList("trench_" + tg + "_", 64).map(e => ({ pos: e.GetAbsOrigin(), ang: e.GetAbsAngles(), used: 0 }));
    points.heal[team] = findList("heal_" + tg + "_", 16).map(e => e.GetAbsOrigin());
    points.plane[team] = findList("plane_" + tg + "_", 16).map(e => ({ pos: e.GetAbsOrigin(), ang: e.GetAbsAngles() }));
    points.aircraft[team] = findList("tw_plane_" + tg + "_", 16).map(e => {
      const n = e.GetEntityName().slice("tw_plane_".length), park = e.GetAbsOrigin();
      const ent = (nm) => byName(nm);
      return { ent: e, team, park, parkAng: e.GetAbsAngles(), pilot: -1, void: v3(park.x, park.y, -3600), ti: 0, si: 0,
               bombEnts: [1, 2].map(k => ent("tw_bomb_" + n + "_" + k)).filter(x => x),
               tracerEnts: [1, 2, 3, 4, 5, 6].map(k => ent("tw_tracer_" + n + "_" + k)).filter(x => x),
               bsight: ent("tw_bombsight_" + n), gsight: ent("tw_gunsight_" + n), spin: 0,
               prop: ent("tw_prop_" + n), hub: undefined };
    });
    points.pit[team] = []; points.seatA[team] = []; points.seatB[team] = []; points.mortar[team] = [];
    for (let k = 1; k <= CONFIG.CREWS; k++) {
      const tube = byName("mortar_" + tg + "_" + k);   // the mortar prop_dynamic (fire animation); prop_static today (CONTRACT "Known missing")
      points.mortar[team].push(tube);
      const pit = byName("mortarpit_" + tg + "_" + k) || tube;
      const a = byName("mortarcrew_" + tg + "_" + k + "_a");
      const b = byName("mortarcrew_" + tg + "_" + k + "_b");
      points.pit[team].push(pit ? pit.GetAbsOrigin() : undefined);
      points.seatA[team].push(a ? { pos: a.GetAbsOrigin(), ang: a.GetAbsAngles() } : undefined);
      points.seatB[team].push(b ? { pos: b.GetAbsOrigin(), ang: b.GetAbsAngles() } : undefined);
    }
  }
  const n = (o) => o[T].length + "/" + o[CT].length;
  for (const team of [T, CT]) for (const a of points.aircraft[team]) {
    const c = parkCarry && parkCarry[a.ent.GetEntityName()];
    if (c) {                                   // reloaded mid-round: the old script's flights are gone, so every aircraft goes home
      a.park = c.park; a.parkAng = c.parkAng; a.void = v3(c.park.x, c.park.y, -3600);
      try { a.ent.Teleport({ position: a.park, angles: a.parkAng, velocity: v3(0, 0, 0) }); } catch (e) {}
      for (const e of [...a.bombEnts, ...a.tracerEnts, a.bsight, a.gsight]) park(a, e);
    }
    if (!a.prop) continue;
    propModels(a);
    if (c && c.hub) { a.hub = c.hub; a.propParkAng = c.propParkAng; placeProp(a); continue; }
    // from all three angles: the aircraft stand on wheels and tail skid, nose up
    const d = vadd(a.prop.GetAbsOrigin(), a.park, -1), B = angleBasis(a.parkAng);
    a.hub = v3(vdot(d, B.f), vdot(d, B.l), vdot(d, B.u));
    a.propParkAng = a.prop.GetAbsAngles();
  }
  parkCarry = null;
  Console.Log("[tw] points: trench " + n(points.trench) + ", heal " + n(points.heal) + ", plane spawns " + n(points.plane) + ", aircraft " + n(points.aircraft));
}
// what a script reload must carry: where each aircraft parks (read at round start, when they all stand on the field)
function parkMemo() {
  const out = {};
  if (points) for (const team of [T, CT]) for (const a of points.aircraft[team] || []) {
    try { out[a.ent.GetEntityName()] = { park: a.park, parkAng: a.parkAng, hub: a.hub, propParkAng: a.propParkAng }; } catch (e) {}
  }
  return out;
}
// the propeller on its parked aircraft
function placeProp(ac) {
  if (!ac.prop || !ac.hub) return;
  const B = angleBasis(ac.parkAng), h = ac.hub;
  try { ac.prop.Teleport({ position: vadd(vadd(vadd(ac.park, B.f, h.x), B.l, h.y), B.u, h.z), angles: ac.propParkAng, velocity: v3(0, 0, 0) }); } catch (e) {}
}
// the airscrew at rest and at speed. The blurred one is set only when a hidden prop of this map shows it, so the game has loaded it, and only when
// it belongs to the airscrew this aircraft has; ac.blurModel stays undefined otherwise and the solid one keeps turning, as before 23 Dec 2026
function propModels(ac) {
  ac.blur = false; ac.restModel = ac.blurModel = undefined;
  if (!CONFIG.AIR.PROP_BLUR.ON) return;
  try {
    const s = byName("tw_prop_spin_" + (ac.team === CT ? "ct" : "t")), blur = s ? modelKey(s.GetModelName()) : "", has = modelKey(ac.prop.GetModelName());
    if (!blur.endsWith("_prop_spin.vmdl")) return;
    const rest = blur.replace("_prop_spin.vmdl", "_prop.vmdl");
    if (has !== rest && has !== blur) return;
    ac.restModel = rest; ac.blurModel = blur;
    if (has === blur) { ac.blur = true; propBlur(ac, false); }        // a script reload caught it in the air
  } catch (e) {}
}
function propBlur(ac, on) {
  if (!ac.prop || !ac.blurModel || ac.blur === on || !live(ac.prop)) return;
  try { ac.prop.SetModel(on ? ac.blurModel : ac.restModel); ac.blur = on; } catch (e) {}
}
