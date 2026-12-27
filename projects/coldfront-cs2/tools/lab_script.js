// lab_script.js: the script of the test map mg_cflab (tools/lab_map.py puts the list of panes in and writes maps/scripts/mg_cflab.js).
// Commands, three ways: console "cflab <word>" (needs sv_cheats 1), console "ent_fire lab RunScriptInput <word>", chat "!lab <word>".
// Nothing starts by itself: "auto" (about 40 s) ends with mp_restartgame 1, which would disturb the rider bay.   Words: list, trace, break, blast, grid10, grid50, count, restart, auto, flags, stop
// Every answer is one line "[cflab] ..."; the last line of a run is "[cflab] LABRESULT {json}". AI-generated (Claude) for skink52. Simulated until seen in CS2.
import { Instance, Entities, Console, CSDamageTypes } from "cs_script/point_script";
/** @type {{ panes: any[][], bays: any }} */
const LAB = /*LAB*/null;

const log = (t) => Console.Log("[cflab] " + t);
const res = { panes: LAB.panes.length, missing: 0, traceHit: 0, traceMiss: 0, inputBroke: 0, inputFailed: 0, damageBroke: 0, damageFailed: 0, onBreak: 0, back: -1, worstTick: 0 };
const row = LAB.panes.filter((p) => !p[0].startsWith("lab_grid")), grid = LAB.panes.filter((p) => p[0].startsWith("lab_grid"));
let jobs = [], last = 0, worst = 0, runs = 0;
/** @param {string} n */
const one = (n) => { const e = Entities.FindByName(n)[0]; return e && e.IsValid() ? e : undefined; };
const later = (dt, fn) => jobs.push({ t: Instance.GetGameTime() + dt, fn });

function list() {
  res.missing = 0;
  for (const p of row) { const e = one(p[0]); if (!e) res.missing++; log(p[0] + ": " + (e ? e.GetClassName() + ", health " + e.GetHealth() : "NOT THERE (deleted by the compiler, or its model has no file)")); }
  log("grid: " + grid.filter((p) => one(p[0])).length + " of " + grid.length); res.missing += grid.filter((p) => !one(p[0])).length;
}
function trace(tag = "whole") {                                                    // straight through the middle of every pane, and once more past it
  for (const [n, x, y, z] of row) {
    const start = { x: x + 120, y: y + 6, z }, end = { x: x - 90, y: y + 6, z }, a = Instance.TraceLine({ start, end }), h = a.hitEntity, mine = !!h && h.GetEntityName() === n;
    const b = h ? Instance.TraceLine({ start, end, ignoreEntity: h }) : a; if (tag === "whole") { if (mine) res.traceHit++; else res.traceMiss++; }
    log("trace " + tag + " " + n + ": " + (a.didHit ? "hit " + (h ? h.GetClassName() + " '" + h.GetEntityName() + "'" : "world") + " at " + (a.fraction * 210).toFixed(1) + " u" : "free") + ", past it " + (b.didHit ? (b.fraction * 210).toFixed(1) + " u" : "free"));
  }
}
function hook() {
  for (const p of row) { const e = one(p[0]); if (e) Entities.ConnectOutput({ target: e, output: "OnBreak", callback: () => { res.onBreak++; log("OnBreak " + p[0]); } }); }
}
/** @param {any[]} L */
function breakAll(L, how) {
  for (const p of L) { const e = one(p[0]); if (!e) continue; if (how === "damage") e.TakeDamage({ damage: 40, damageTypes: CSDamageTypes.BLAST }); else e.FireInput({ input: "Break" }); }
  later(0.5, () => { let gone = 0, left = 0; for (const p of L) if (one(p[0])) left++; else gone++; if (how === "damage") { res.damageBroke = gone; res.damageFailed = left; } else { res.inputBroke += gone; res.inputFailed += left; } log("broken by " + how + ": " + gone + ", still there: " + left); });
}
function count() { log("there: " + LAB.panes.filter((p) => one(p[0])).length + " of " + LAB.panes.length + ", slowest tick since the last count " + (worst * 1000).toFixed(1) + " ms"); worst = 0; }
function cuts(n) { const L = grid.filter((p) => one(p[0])).slice(0, n); worst = 0; breakAll(L, "input"); later(3, () => { res.worstTick = Math.max(res.worstTick, worst); log(n + " panes at once: slowest tick " + (worst * 1000).toFixed(1) + " ms (15.6 = on time)"); }); }
function auto() {
  log("auto starts, about 40 s"); let t = 0; const step = (dt, fn) => later((t += dt), fn);
  step(0.1, list); step(1, () => trace()); step(1, hook); step(1, () => breakAll(row.filter((_, i) => i % 2 === 0), "input")); step(2, () => breakAll(row.filter((_, i) => i % 2 === 1), "damage"));
  step(2, () => trace("broken")); step(2, () => cuts(10)); step(6, () => cuts(50)); step(6, () => Console.ServerCommand("mp_restartgame 1"));
  step(6, () => { res.back = LAB.panes.filter((p) => one(p[0])).length; log("after mp_restartgame: " + res.back + " of " + LAB.panes.length + " panes"); log("LABRESULT " + JSON.stringify(res)); });
}
const WORDS = { list, trace: () => trace(), break: () => breakAll(row, "input"), blast: () => breakAll(row, "damage"), grid10: () => cuts(10), grid50: () => cuts(50), count, restart: () => Console.ServerCommand("mp_restartgame 1"), auto, flags: () => { flagsOn = !flagsOn; log("flags " + (flagsOn ? "on" : "stopped")); }, stop: () => { jobs = []; log("stopped"); } };

// ---- the flags: the pole part of the map's own script, put in here by tools/lab_map.py; round it the least it asks for. Runs from the start, "flags" stops and starts it
const T = 2, CT = 3, v3 = (x, y, z) => ({ x, y, z }), clampN = (v, a, b) => Math.max(a, Math.min(b, v)), ent = one, fireEnt = (e, input, value) => { if (e && e.IsValid()) e.FireInput({ input, value }); }, fire = (n, input, value) => fireEnt(one(n), input, value), logErr = (w, e) => log("ERROR " + w + ": " + e);
/** @type {any[]} */
let flags = [];
let flagsOn = true, flagTick = 0, flagAt = 0, flagStep = 0, flagWas = 0;
/*FLAGCODE*/
function flagLoad() {
  flags = ["g", "r"].map((id) => Object.assign({ id, owner: 0, capTeam: 0, prog: 0, skin: -1 }, poleCloth(id))).filter((f) => f.cloth); flagAt = 0; flagStep = 0; for (const f of flags) drawPole(f, true, 0);
  log("flags: " + flags.length + " of 2 cloths, size " + flags.map((f) => f.size.toFixed(2)).join(" ") + ", GetModelScale " + flags.map((f) => { try { return f.cloth.GetModelScale(); } catch (e) { return "none"; } }).join(" "));
}
// every 12 s the next of West, East, free: a capture of 10 s in the steps of the map's flag count (16 a second), then 2 s at the top; free = the colours come down and the white one hangs low
function flagRun(now) {
  if (!flags.length || !flagsOn) { flagWas = now; return; }
  const dt = Math.min(0.1, now - flagWas); flagWas = now; if (flags.some((f) => !f.cloth.IsValid())) { flags = []; return; }
  if (!flagAt) flagAt = now; const s = Math.floor((now - flagAt) / 12), at = (now - flagAt) % 12, to = [CT, T, 0][s % 3];
  if (s !== flagStep || s === 0 && at < 0.02) { flagStep = s; log("flags: now " + (to === CT ? "West" : to === T ? "East" : "free")); }
  if ((flagTick++ & 3) === 0) for (const f of flags) {
    if (!to) { f.owner = 0; f.capTeam = 0; f.prog = 0; } else if (f.owner !== to) { f.capTeam = to; f.prog = at / 10; if (f.prog >= 1) { f.owner = to; f.capTeam = 0; f.prog = 0; } }
    drawPole(f, false, dt * 4);
  }
  tickCloths(dt);
}
Instance.OnRoundStart(() => later(0.2, flagLoad));

/** @param {string} w */
function word(w) { const f = WORDS[w.trim().toLowerCase()]; if (f) f(); else log("words: " + Object.keys(WORDS).join(", ")); }

for (const w of Object.keys(WORDS)) Instance.OnScriptInput(w, () => word(w));
Console.RegisterCheatCommand("cflab", (a) => word(a));
Instance.OnPlayerChat((e) => { if (e.text.startsWith("!lab")) word(e.text.slice(4)); });
Instance.SetThink(() => {
  const now = Instance.GetGameTime(); Instance.SetNextThink(now); if (last && now - last < 1) worst = Math.max(worst, now - last); last = now; runs++;
  try { flagRun(now); } catch (e) { flags = []; log("ERROR flags " + e); }
  const due = jobs.filter((j) => j.t <= now); if (due.length) { jobs = jobs.filter((j) => j.t > now); for (const j of due) try { j.fn(); } catch (e) { log("ERROR " + e); } }
});
Instance.SetNextThink(Instance.GetGameTime());
Instance.OnActivate(() => {
  later(1, () => { if (!flags.length) flagLoad(); });
  for (const [k, v] of Object.entries({ mp_buy_anywhere: 1, mp_maxmoney: 60000, mp_startmoney: 60000, mp_roundtime: 60, mp_roundtime_defuse: 60, mp_freezetime: 0, mp_warmuptime: 0, mp_ignore_round_win_conditions: 1, mp_autoteambalance: 0, mp_limitteams: 0, mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1 })) Console.SetConvar(k, v);
  log("ready: " + LAB.panes.length + " panes, bays " + JSON.stringify(LAB.bays) + ". For the whole test: cflab auto (sv_cheats 1), ent_fire lab RunScriptInput auto, or !lab auto");
});
