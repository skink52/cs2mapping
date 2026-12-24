// ------------------------------------------------------------------ 98_trial: only in a trial build: one person tries the tank alone (lab/TRIAL.md)
// The same words in the yard (mg_tanklab) and in the town (mg_coldfront). Every word moves numbers of 05_cfg_tank.js; the log line "TRIAL {...}" names them.
// Never in the script people play. Simulated only: never seen in CS2. AI-generated (Claude) for skink52
Object.assign(CONFIG.PHASE, { PREP: 1, PREP_FIRST: 1, ROUND: 3500 }); Object.assign(CONFIG.WAVE, { FIRST: 0.5, RESPAWN: 1, BASE: 1, PER: 0, MIN: 1 }); CONFIG.ROUNDCFG.ENFORCE.mp_roundtime = 60;
Object.assign(CONFIG.TANK.RULE, { FIRST: 0, RESPAWN: 5, SECOND: 9, IDLE: 99999 }); CONFIG.SMALL.TANK = {}; CONFIG.SMALL.GUN = {}; Object.assign(CONFIG.TANK.HOG, { BASE: 99999, IDLE: 99999, LOST: 999 }); CONFIG.TANK.AI.ON = false; CONFIG.AFK.TIME = 99999; CONFIG.SAFE.INTRUDER = 99999;
CONFIG.TICKETS.DEATH = 0; CONFIG.TICKETS.BLEED = 0; CONFIG.SMALL.BLEED = 0;

const trD = CONFIG.TANK.DRIVE, trT = CONFIG.TANK.TURRET, trC = CONFIG.TANK.CAM, trG = CONFIG.TANK.GUN;
const TR0 = JSON.parse(JSON.stringify({ D: trD, T: trT, C: trC, G: trG }));               // the numbers of the real map, for !reset
const trR = (x) => +x.toFixed(2), trI = (x) => String(Math.round(x)), trHas = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
/** @type {{ [k: number]: string[] }} */ const TR_GROUND = { 0: ["FIELD", "in the field"], 1: ["STREET", "on the street"], 2: ["ROAD", "on the road"] };
/** the ground under the tank: [its number in DRIVE, words] */
const trGround = (v) => (v && TR_GROUND[grSurf(v.data.S.x, v.data.S.y)]) || TR_GROUND[1];
// One word = one share f of the real map's number (1 = as there; more = a higher f). base = the number shown at f 1 (what a typed number is measured with),
// put = writes f into the config, by = one step: a factor, or add = a sum. Everything is held between lo and hi
/** @param {any} o @param {any} z @param {string[]} keys */
const trKeys = (o, z, keys) => (f) => { for (const n of keys) o[n] = trR(z[n] * f); };
/** @type {{ [k: string]: { f: number, lo: number, hi: number, by?: number, add?: number, base: (v: any) => number, put: (f: number) => void, say: (a: number, b: number, v: any) => string } }} */
const TR_WORDS = {
  speed: { f: 1, lo: 0.5, hi: 1.6, by: 1.15, base: (v) => TR0.D[trGround(v)[0]], put: trKeys(trD, TR0.D, ["STREET", "ROAD", "FIELD", "REV"]), say: (a, b, v) => "SPEED " + trGround(v)[1] + "  " + trI(a) + " -> " + trI(b) + (trGround(v)[0] === "STREET" ? "" : "   (street " + trI(trD.STREET) + ")") },
  start: { f: 1, lo: 0.4, hi: 3, by: 1.25, base: () => TR0.D.ACC, put: trKeys(trD, TR0.D, ["ACC"]), say: (a, b) => "START  " + trI(a) + " -> " + trI(b) },
  brake: { f: 1, lo: 0.4, hi: 2, by: 1.25, base: () => TR0.D.BRAKE, put: trKeys(trD, TR0.D, ["BRAKE"]), say: (a, b) => "BRAKE  " + trI(a) + " -> " + trI(b) },
  roll: { f: 1, lo: 0.3, hi: 3, by: 1.25, base: () => TR0.D.STREET / TR0.D.COAST, put: (f) => { trD.COAST = trR(TR0.D.COAST / f); }, say: (a, b) => "ROLLS ON  " + a.toFixed(1) + " s -> " + b.toFixed(1) + " s  without a key" },
  turn: { f: 1, lo: 0.5, hi: 2, by: 1.15, base: () => TR0.D.PIVOT, put: trKeys(trD, TR0.D, ["PIVOT", "WFAST"]), say: (a, b) => "TURN  " + trI(a) + " -> " + trI(b) },
  bend: { f: 1, lo: 0.5, hi: 2.5, add: 0.375, base: () => (1 - TR0.D.TURN_DROP) * 100, put: (f) => { trD.TURN_DROP = trR(1 - (1 - TR0.D.TURN_DROP) * f); }, say: (a, b) => "BENDS  keep " + trI(a) + " % -> " + trI(b) + " % of the speed" },
  turret: { f: 1, lo: 0.4, hi: 3, by: 1.25, base: () => TR0.T.YAW, put: trKeys(trT, TR0.T, ["YAW", "PITCH"]), say: (a, b) => "TURRET  " + trI(a) + " -> " + trI(b) },
  reload: { f: 1, lo: 0.4, hi: 1.6, by: 1.25, base: () => TR0.G.RELOAD, put: trKeys(trG, TR0.G, ["RELOAD"]), say: (a, b) => "RELOAD  " + a.toFixed(1) + " s -> " + b.toFixed(1) + " s" },
};
const TR_CAM = { D: [240, 720, 40], UP: [40, 280, 20] };                                    // lowest, highest, one step
const TR_LESS = ["less", "down", "slow", "slower", "lower", "-"], TR_MORE = ["more", "up", "fast", "faster", "higher", "+"];
const TR_ROCK = { on: false, W: 9, ZETA: 0.35, ACC: 2, BRAKE: 2.5, TURN: 1.2, MAX: 4, RECOIL: 22 };      // body rock of the first test tank; the real map has none yet
const TR_HELP = ["speed, start = how hard it pulls away, brake = S", "roll = how far it rolls without a key, turn = how fast it turns", "bend = speed it keeps in a bend, turret, reload", "each with  more  or  less  or a number:   !turret 70", "!fast = a quicker set of numbers, again = back     !reverse = A and D swapped backwards", "!cross = your own crosshair or a small white one of ours", "!paint = the next paint     !hurt = hit, hit worse, on fire, whole     !boom = it blows up, watch from outside, !home = a new one", "!numbers  !reset  !home  !tank"];
/** @type {any} */ const trS = { auto: true, lines: [], until: 0, p: 0, r: 0, pv: 0, rv: 0, v: 0, reload: 0, touch: 0, hits: 0, at: -99, team: 0, side: 0, sheet: true, foot: 0, fast: false, other: null, hurt: 0, boom: 0 };

// the player's first tank; where the map has only one, it is theirs whatever side they are on
function trMine(team) { const q = tkAll.find((t) => t.id === sideOf(team) + 1); if (q) return q; const o = tkAll[0]; if (o && !vehCrew(o)) o.team = team; return o; }
function trNumbers() { return { STREET: trD.STREET, ROAD: trD.ROAD, FIELD: trD.FIELD, REV: trD.REV, ACC: trD.ACC, BRAKE: trD.BRAKE, COAST: trD.COAST, PIVOT: trD.PIVOT, WFAST: trD.WFAST, TURN_DROP: trD.TURN_DROP, YAW: trT.YAW, PITCH: trT.PITCH, RELOAD: trG.RELOAD, TOWN: trC.TOWN, OPEN: trC.OPEN, REV_STEER: CONFIG.TANK.REV_STEER, ROCK: TR_ROCK.on, FAST: trS.fast }; }
function trLog() { log("TRIAL " + JSON.stringify(trNumbers())); }                          // tools/try_tank.py keeps the last one
// on the screen by the tools' own text (the yard has no HUD), and once in the chat
function trSay(p, text, more) { trS.lines = [text].concat(more || []); trS.until = TNOW + (more ? 20 : 6); log("trial: " + text); if (!more) sayLater(text[0] === "!" ? "Type  " + text : text);      // a line that starts with "!" would be a word of its own
  if (p) toast(p, text, 4); }
function trPut(v, x, y, yaw) { v.pose.pos = v3(x, y, tkGround([x, y, 0])); taApply.reset(v, { x, y, z: v.pose.pos.z, yaw }); tkPose(v, 1); v.boxAt = -1; for (const q of tkAll) q.data.envAt = -1; }
function trIn(p, pawn) {
  const v = trMine(p.team); if (!v || !pawn || !isAlive(pawn) || !p.deployed) return false; if (p.seat && p.seat.v === v && p.seat.i === 0) return true;
  if (p.seat && p.seat.v !== v) vehLeave(p, pawn, "vehicle"); if (!vehAlive(v)) { if (v.state === "wreck") tkWreckGone(v); vehRespawn(v, true); }      // "vehicle": out at once, with his weapons
  const q = tkMan(v, 0); if (q && q !== p && !q.bot) return p.seat ? true : !tkMan(v, 1) && vehEnter(p, pawn, v, 1);      // somebody else drives: nobody is thrown out, the roof gun is left
  return p.seat ? vehSwap(p, pawn, v, 0) : vehEnter(p, pawn, v, 0);
}
function trCam() {
  for (const v of tkAll) {
    const c = v.seats[0].cam, p = tkMan(v, 0), C = v.data.open ? trC.OPEN : trC.TOWN; c.pivot = v3(0, 0, trC.PIVOT); c.back = C[0]; c.lift = C[1]; c.ret = trC.RET; if (!p || p.bot || !p.cam || p.camMode !== "chase") continue;
    try { p.cam.SetFollowConfig({ followEntity: vehAnchor(v), followOffset: c.pivot, cameraOffset: v3(-c.back, 0, c.lift), clipCameraOffset: true, cameraOffsetReturnStrength: c.ret }); } catch (e) { logErr("trial camera", e); }
  }
}
// puts one word at the share f; returns false when a limit held it back
function trScale(w, f) { const W = TR_WORDS[w]; W.f = clampN(f, W.lo, W.hi); W.put(W.f); return Math.abs(W.f - f) < 1e-6; }
function trView(d, up) {
  const D = TR_CAM.D, U = TR_CAM.UP; trC.TOWN[0] = clampN(trC.TOWN[0] + d * D[2], D[0], D[1]); trC.TOWN[1] = clampN(trC.TOWN[1] + up * U[2], U[0], U[1]);
  trC.OPEN[0] = trC.TOWN[0] + TR0.C.OPEN[0] - TR0.C.TOWN[0]; trC.OPEN[1] = trC.TOWN[1] + TR0.C.OPEN[1] - TR0.C.TOWN[1]; trCam();
}
/** @type {{ [k: string]: number[] }} */ const TR_WAYS = { near: [-1, 0], nearer: [-1, 0], close: [-1, 0], closer: [-1, 0], far: [1, 0], farther: [1, 0], further: [1, 0], high: [0, 1], higher: [0, 1], low: [0, -1], lower: [0, -1] };
// the second set of !fast: quicker driving, turret and bends. The first use takes these; after that each set keeps what was changed in it
const TR_FAST = () => Object.assign(trAll(), { speed: 1.25, turret: 65 / TR0.T.YAW, bend: 0.65 / (1 - TR0.D.TURN_DROP) });
function trAll() { /** @type {{ [k: string]: number }} */ const o = {}; for (const w of Object.keys(TR_WORDS)) o[w] = TR_WORDS[w].f; return o; }
const trShown = () => { const N = trNumbers(), W = TR_WORDS; return ["speed  street " + trI(N.STREET) + "  road " + trI(N.ROAD) + "  field " + trI(N.FIELD) + "  back " + trI(N.REV), "start " + trI(N.ACC) + "   brake " + trI(N.BRAKE) + "   rolls on " + (W.roll.f * W.roll.base(null)).toFixed(1) + " s",
  "turn " + trI(N.PIVOT) + "   bends keep " + trI((1 - N.TURN_DROP) * 100) + " %", "turret " + trI(N.YAW) + "   gun up and down " + trI(N.PITCH) + "   reload " + N.RELOAD.toFixed(1) + " s", "cam  " + N.TOWN.join(" ") + "   on road and field " + N.OPEN.join(" "), "rock " + (N.ROCK ? "on" : "off") + "   reverse " + (N.REV_STEER ? "swapped" : "normal") + "   set " + (N.FAST ? "fast" : "real map")]; };
/** every word that starts with "!" is answered here. p = who asks; from the console: the first person. @param {any} p @param {string} c @param {string[]} a */
function trWord(p, c, a) {
  p = p || [...players.values()].find((q) => !q.bot); if (!p) return; const r = rosterAt[p.slot], pawn = r ? r.pawn : undefined, v = trMine(p.team), places = trHas(TR_PLACES, c) ? TR_PLACES[c] : null;
  if (trHas(TR_WORDS, c)) {
    const W = TR_WORDS[c], b = W.base(v), was = W.f, x = a[0] || "more", n = +x.replace(/[^\d.]+$/, ""), up = TR_MORE.includes(x), down = TR_LESS.includes(x);
    const f = up || down ? (W.add ? was + (up ? W.add : -W.add) : up ? was * W.by : was / W.by) : Number.isFinite(n) && n > 0 ? n / b : NaN;
    if (!Number.isFinite(f)) { trSay(p, "!" + c + " more    !" + c + " less    !" + c + " " + trI(b)); return; } const free = trScale(c, f); trLog(); trSay(p, W.say(was * b, W.f * b, v) + (free ? "" : "   (the limit)"));
  } else if (c === "cam" || c === "camera" || c === "view") {
    let d = 0, u = 0, n = 0, both = false; for (const x of a) if (trHas(TR_WAYS, x)) { const q = TR_WAYS[x]; if (d * q[0] < 0 || u * q[1] < 0) both = true; d += q[0]; u += q[1]; n++; }
    if (both) { trSay(p, "ONE AT A TIME:   !cam near"); return; } if (!n) { trSay(p, "!cam near    !cam far    !cam high    !cam low"); return; }
    const was = trC.TOWN.slice(); trView(d, u); trLog(); trSay(p, "VIEW  " + was[0] + " -> " + trC.TOWN[0] + " back   " + was[1] + " -> " + trC.TOWN[1] + " up" + (was[0] === trC.TOWN[0] && was[1] === trC.TOWN[1] ? "   (the limit)" : ""));
  } else if (c === "rock") { TR_ROCK.on = a[0] === "on" ? true : a[0] === "off" ? false : !TR_ROCK.on; trLog(); trSay(p, "ROCK " + (TR_ROCK.on ? "ON" : "OFF")); }
  else if (c === "cross") { const T1 = CONFIG.TANK; T1.OWN_XHAIR = T1.OWN_XHAIR ? 0 : 1; log("trial cross " + T1.OWN_XHAIR); trSay(p, T1.OWN_XHAIR ? "CROSSHAIR: YOURS" : "CROSSHAIR: OURS, WHITE"); }
  else if (c === "paint") {                                                                  // the shop's paints one after the other
    const L = v && vehAlive(v) ? tpList(v.team) : []; if (L.length < 2) { trSay(p, L.length ? "ONLY ONE PAINT HERE" : "NO PAINTS IN THIS BUILD"); return; } const i = (L.indexOf(tpOf(v)) + 1) % L.length; v.data.paint = L[i].id; tpShow(v); log("trial paint " + L[i].id); trSay(p, "PAINT " + L[i].id.toUpperCase() + "  (" + (i + 1) + " of " + L.length + ")");
  } else if (c === "hurt") { trS.hurt = (trS.hurt + 1) % 4; if (v && vehAlive(v)) { v.hp = trHp(v); tpShow(v); } trSay(p, ["WHOLE AGAIN", "HIT: THIN SMOKE.   !hurt = worse", "HIT WORSE: BLACK SMOKE.   !hurt = worse", "ON FIRE.   !hurt = whole again"][trS.hurt]); }
  else if (c === "boom") { if (!v || !vehAlive(v)) { trSay(p, "NO TANK.   !home = a new one"); return; } if (p.seat && pawn) vehLeave(p, pawn, "key"); trS.hurt = 0; trS.boom = TNOW + 3; trSay(p, "IT BLOWS UP IN 3 SECONDS.   !home = a new one"); }      // from outside: the crew would die with it
  else if (c === "reverse") { const T1 = CONFIG.TANK; T1.REV_STEER = !T1.REV_STEER; trLog(); trSay(p, "BACKWARDS: A AND D " + (T1.REV_STEER ? "SWAPPED" : "NORMAL")); }
  else if (c === "fast") { const now1 = trAll(), to = trS.other || TR_FAST(); trS.other = now1; trS.fast = !trS.fast; for (const w of Object.keys(to)) trScale(w, to[w]); trLog(); trSay(p, trS.fast ? "FAST SET.   !fast again = back" : "BACK TO THE FIRST SET"); }
  else if (c === "numbers" || c === "number") { trLog(); trSay(p, "NUMBERS", trShown()); for (const s of trShown()) sayLater(s); }
  else if (c === "reset") { for (const w of Object.keys(TR_WORDS)) trScale(w, 1); trC.TOWN = TR0.C.TOWN.slice(); trC.OPEN = TR0.C.OPEN.slice(); TR_ROCK.on = false; CONFIG.TANK.REV_STEER = false; trS.fast = false; trS.other = null; trCam(); trLog(); trSay(p, "RESET: THE NUMBERS OF THE REAL MAP"); }
  else if (c === "home" || c === "tank" || places) {
    if (!v || !vehAlive(v)) { trS.auto = true; trSay(p, "ONE MOMENT"); return; }
    const h = places || [v.home0.at[0], v.home0.at[1], v.home0.yaw || 0]; if (p.seat && p.seat.v !== v) return; if (c !== "tank") trPut(v, h[0], h[1], h[2]); if (trIn(p, pawn) && c !== "tank") trLook(p, pawn, h[2]); trSay(p, c.toUpperCase());
  } else if (c === "help" || c === "words") trSay(p, "TRY", TR_SHEET.concat(TR_HELP));
  else if (c === "sheet") { trS.sheet = !trS.sheet; log("trial sheet " + (trS.sheet ? "on" : "off")); }      // the window beside the game listens for this line
  else trSay(p, "NO SUCH WORD. !help shows them");
}
const trHp = (v) => Math.round(v.hpMax * [1, 0.7, 0.45, 0.2][trS.hurt]);                   // nothing here destroys it: its health is set anew all the time
function trLook(p, pawn, yaw) { try { pawn.SetEyeAngles({ pitch: 8, yaw, roll: 0 }); } catch (e) {} }
/** the chat handler of 90_main.js asks this first */
function trChat(p, c, a) { if (c === "bench") return false; try { trWord(p, c, a); } catch (e) { logErr("trial word", e); } return true; }
try { Console.RegisterCheatCommand("tt", (args) => { const w = String(args || "").replace(/^\s*tt\s+/, "").trim().toLowerCase().split(/\s+/); if (w[0]) trWord(null, w[0].replace(/^!/, ""), w.slice(1)); }); } catch (e) { log("trial: no console word tt: " + e); }

// ------------------------------------------------------------------ body rock: the picture of the tank leans, the tank of the rules does not
function trRock(v, dt) {
  const S = v.data.S, K = TR_ROCK, dv = clampN((S.v - trS.v) / dt, -trD.BRAKE, trD.BRAKE), v0 = trS.v; trS.v = S.v;
  if (S.impact > 0) trS.pv += Math.sign(v0) * Math.min(45, S.impact * 0.14);                // the nose dips when it hits something
  if (v.data.reload > trS.reload) { if (trS.reload) { const g = S.gun || S.B.f; trS.pv -= K.RECOIL * vdot(g, S.B.f); trS.rv += K.RECOIL * 0.5 * vdot(g, S.B.l); } trS.reload = v.data.reload; }
  const p = clampN(dv * v0 < 0 ? -K.BRAKE * dv / trD.BRAKE : -K.ACC * dv / trD.ACC, -K.MAX, K.MAX), r = clampN(K.TURN * (S.w / trD.PIVOT) * (S.v / trD.ROAD), -K.MAX, K.MAX);
  trS.pv += (K.W * K.W * (p - trS.p) - 2 * K.ZETA * K.W * trS.pv) * dt; trS.p = clampN(trS.p + trS.pv * dt, -K.MAX, K.MAX);
  trS.rv += (K.W * K.W * (r - trS.r) - 2 * K.ZETA * K.W * trS.rv) * dt; trS.r = clampN(trS.r + trS.rv * dt, -K.MAX, K.MAX);
}
const trApply = taKinds.A.apply;
taKinds.A.apply = (v, dt) => {
  if (v.seats[0].slot < 0) { trApply(v, dt); return; } if (!trS.reload) trS.reload = 1e-6; trRock(v, dt); const S = v.data.S;
  if (!TR_ROCK.on || Math.abs(trS.p) + Math.abs(trS.r) + (Math.abs(trS.pv) + Math.abs(trS.rv)) * 0.1 < 0.02) { trApply(v, dt); return; }
  const k = { p: S.pitch, r: S.roll, B: S.B, m: S.moved }; S.pitch += trS.p; S.roll += trS.r; S.B = angleBasis(S); S.moved = true;
  try { trApply(v, dt); } finally { S.pitch = k.p; S.roll = k.r; S.B = k.B; S.moved = k.m; }
};

function trText(text, x, y, c) { try { Instance.DebugScreenText({ text, x, y, duration: 0.15, color: c }); } catch (e) {} }
mod({ name: "trial", order: 98, reset() { trS.auto = true; trS.v = 0; }, tick() {
  if (TNOW < trS.until && (TICK & 7) === 2) for (let i = 0; i < trS.lines.length; i++) trText(trS.lines[i], 40, 260 + i * 22, i ? { r: 235, g: 235, b: 225 } : { r: 255, g: 220, b: 130 });
  if ((TICK & 7) === 3 && trS.foot && TNOW - trS.foot > 3) trText("YOU ARE ON FOOT.   E beside the tank = in      !home = back in the tank", 40, 236, { r: 255, g: 170, b: 90 });
  if ((TICK & 15) === 7) for (const p of players.values()) if (!p.bot && p.team !== trS.side) { trS.side = p.team; if (onSide(p)) log("trial side " + p.team); }      // the launcher does not ask for a team then
  if (game.phase !== "battle" || (TICK & 15) !== 7) return;
  if (trS.boom && TNOW >= trS.boom) { trS.boom = 0; const v = tkAll[0]; if (v && vehAlive(v)) { for (const s of v.seats) { const q = s.slot >= 0 ? players.get(s.slot) : undefined; if (q) vehLeave(q, pawnOf(q.slot), "vehicle"); } vehKill(v, -1, "trial"); } }
  for (const r of roster) {
    const p = r.p; if (p.bot) continue; if (!r.alive || !r.pawn || !p.deployed) { trS.foot = 0; if (onSide(p)) trS.auto = true; continue; }      // dead or in the briefing room: into the tank again after it
    if (p.team !== trS.team) { trS.team = p.team; trS.auto = true; }                          // changed sides: into the tank again
    if (p.seat && p.seat.v) {
      const v = p.seat.v, S = v.data.S; trS.foot = 0; v.hp = trHp(v); if (S.touch && !trS.touch) trS.hits++; trS.touch = S.touch;
      if (TNOW - trS.at >= 5 && (S.v || S.w)) { trS.at = TNOW; log("trial at " + Math.round(S.x) + " " + Math.round(S.y) + " yaw " + Math.round(S.yaw) + " " + trGround(v)[0] + " speed " + Math.round(S.v) + " walls touched " + trS.hits); }
      continue;
    }
    if (!trS.foot) trS.foot = TNOW;
    if (trS.auto && TNOW - p.deployedAt > 0.3) { const t = trMine(p.team), q = t && vehAlive(t) ? tkMan(t, 0) : null; if (q && q !== p && !q.bot) { trS.auto = false; if (!tkMan(t, 1)) vehEnter(p, r.pawn, t, 1); continue; } }      // somebody drives already: a second player gets the roof gun and throws nobody out
    if (trS.auto && TNOW - p.deployedAt > 0.3 && trIn(p, r.pawn)) { trS.auto = false; trS.foot = 0; const v = trMine(p.team); trLook(p, r.pawn, v.home0.yaw || 0); trLog(); trSay(p, "TRY", TR_SHEET); log("trial seated at " + TNOW.toFixed(1) + ", build " + TR_BUILD); }
  }
} });
