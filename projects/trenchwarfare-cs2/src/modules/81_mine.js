// 81_mine: the mines under no man's land (25 Dec 2026, tools/mine_plan.py). Under each side's line lies a charge room. Men of the OTHER side who are alone in it for CONFIG.MINE.NEED s set
// off a small charge: the mortars over them, and their gas, are out for OUT s; points; nobody is hurt. Both sides in there = nothing moves. The big mine (FINISH) is switched off.
// Also here: the listening posts (which gallery enemies RUN in; who walks or stands is not heard), the bomb store (one grenade a minute) and inMine(), which keeps shells, gas and the
// mortar crews' eyes off men who have earth over them. Nothing in here needs a map entity but the unlock undergroundopen; no room = no effect.
// Everywhere below, own = the side that attacks: its charge lies in the room under the enemy's line.

const mine = { next: 0, last: 0, n: { [T]: 0, [CT]: 0 }, prog: { [T]: 0, [CT]: 0 }, coolAt: { [T]: 0, [CT]: 0 }, warnAt: { [T]: -99, [CT]: -99 }, att: { [T]: 0, [CT]: 0 }, def: { [T]: 0, [CT]: 0 },
               heard: { [T]: "", [CT]: "" }, heardAt: 0, fuseAt: { [T]: 0, [CT]: 0 }, cut: { [T]: 0, [CT]: 0 }, big: { [T]: 0, [CT]: 0 }, damp: { [T]: 0, [CT]: 0 }, kind: { [T]: 0, [CT]: 0 }, gas: { [T]: 0, [CT]: 0 } };
function mineReset(t) {
  mine.next = 0; mine.last = t; mine.heardAt = 0;
  for (const s of [T, CT]) { for (const k of ["n", "prog", "coolAt", "att", "def", "fuseAt", "cut", "big", "damp", "kind", "gas"]) mine[k][s] = 0; mine.warnAt[s] = -99; mine.heard[s] = ""; }
  for (const p of players.values()) p.bombAt = -999;
}
// under the earth: the galleries and the lower half of the ways down (the briefing room lies far deeper and is not it). Between Z and DEEP only behind SIDE, where the ways
// down are: the big crater at (928, -1248) goes down to -189 and lies open to the sky
function inMine(o) { const M = CONFIG.MINE.UNDER, x = Math.abs(o.x); return o.z < (x > M.SIDE ? M.Z : M.DEEP) && o.z > CONFIG.BOTS.LOBBY_Z && o.y < M.Y && x < M.X; }
// the side that is attacked in the half at x > 0 is the British one
function inBox(o, b, sx) { const x = o.x * sx; return x > b[0] && x < b[2] && o.y > b[1] && o.y < b[3] && o.z > b[4] && o.z < b[5]; }
const mineSide = (owner) => (owner === T ? 1 : -1);          // where the owner's charge lies: under the other side's line
// may this side lay the big mine now? (never while the switch is off)
function mineBig(own) { const F = CONFIG.MINE.FINISH; return F.ON && !mine.big[own] && front.limit > 0 && front.score[own] >= front.limit * F.SHARE; }

function tickMine(t) {
  const M = CONFIG.MINE, F = M.FINISH;
  if (!M.ON || front.over || warmup() || !unlocked.has("undergroundopen") || t < mine.next) return;
  const dt = Math.min(1, Math.max(0, t - mine.last)); mine.last = t; mine.next = t + M.EVERY;
  const men = [];
  for (const p of players.values()) {
    if ((p.team !== T && p.team !== CT) || p.air || !p.deployed) continue;
    const pawn = pawnOf(p.slot); if (!pawn) continue;
    try { if (pawn.IsAlive()) men.push({ p, pawn, o: pawn.GetAbsOrigin() }); } catch (e) {}
  }
  if (t >= mine.heardAt) { mine.heardAt = t + M.HEAR_EVERY; for (const s of [T, CT]) mine.heard[s] = mineHear(s, men); }
  for (const own of [T, CT]) {
    const foe = enemyOf(own), inn = men.filter((m) => inBox(m.o, M.ROOM, mineSide(own)));
    const mates = inn.filter((m) => m.p.team === own), a = mates.length, d = inn.length - a, man = mates.find((m) => !m.p.bot);
    mine.att[own] = a; mine.def[own] = d;
    if (t < mine.damp[own] && t >= mine.gas[own]) { mine.gas[own] = t + 1; for (const m of inn) hurt(m.pawn, { damage: F.DAMP_DPS, damageTypes: CSDamageTypes.POISON }, "mine"); }
    if (mine.fuseAt[own]) {                                     // the big mine's fuse burns
      mine.cut[own] = d > 0 && a === 0 ? mine.cut[own] + dt : 0;
      if (mine.cut[own] >= F.CUT) {
        mine.fuseAt[own] = 0; mine.cut[own] = 0; mine.prog[own] = 0; mine.coolAt[own] = t + M.COOL; stats.mineCuts = (stats.mineCuts || 0) + 1;
        addScore(foe, F.CUT_POINTS, inn[0].p, "minecut");
        mineSay(own, "THE LEADS ARE CUT - our mine will not fire", foe, "LEADS CUT - their mine is dead");
      } else if (t >= mine.fuseAt[own]) mineBlow(own, t, inn);
      continue;
    }
    const big = mineBig(own);
    if (t < mine.coolAt[own] && !big && !(mine.prog[own] && mine.kind[own])) { mine.prog[own] = 0; continue; }
    if (a > 0 && d > 0) continue;                               // contested: nothing moves
    if (!man) { mine.prog[own] = Math.max(0, mine.prog[own] - dt * M.UNDO); continue; }
    if (t - mine.warnAt[own] > M.WARN) { mine.warnAt[own] = t; for (const p of players.values()) if (p.team === foe && !p.air) headline(p, "ENEMY IN OUR CHARGE ROOM - drive him out or our mortars fall silent", 4); }
    if (!mine.prog[own]) mine.kind[own] = big ? 1 : 0;           // what they began is what goes off, also when the limit moves in between
    mine.prog[own] += dt;
    if (mine.prog[own] < (mine.kind[own] ? F.HOLD : M.NEED)) continue;
    mine.prog[own] = 0;
    if (!mine.kind[own]) { mineSmall(own, t, man.p); continue; }
    mine.kind[own] = 0; mine.big[own] = 1; mine.cut[own] = 0; mine.fuseAt[own] = t + F.FUSE; stats.mineSets = (stats.mineSets || 0) + 1;
    mineSay(own, "OUR MINE IS SET - keep them out for " + F.FUSE + "s", foe, "MINE UNDER OUR TRENCH - cut the leads or clear the south bays");
  }
}
function mineSay(own, a, foe, b) { for (const p of players.values()) { if (p.team === own) headline(p, a, 5); else if (p.team === foe) headline(p, b, 5); } }
// the small charge: the enemy's mortars and gas are silent for a minute
function mineSmall(own, t, by) {
  const M = CONFIG.MINE, foe = enemyOf(own);
  mine.n[own]++; mine.coolAt[own] = t + M.COOL; stats.mines = (stats.mines || 0) + 1;
  for (const c of crews[foe]) {
    c.spikedUntil = Math.max(c.spikedUntil || 0, t + M.OUT); c.gasAt = Math.max(c.gasAt || 0, t + M.OUT);
    c.loaded = false; c.gasLoaded = false; c.loader = -1; c.loaderGen = 0;
  }
  addScore(own, M.POINTS, by, "mine");
  barrage.nextOk[foe] = Math.max(barrage.nextOk[foe], t + 6);      // these points may call up the enemy's barrage: its sign must not wipe this one (seen in CS2, 25 Dec)
  // earth and smoke on the ground over the room; it hurts nobody
  const b = M.ROOM, x = mineSide(own) * (b[0] + b[2]) / 2, y = (b[1] + b[3]) / 2; try { effects(v3(x, y, groundZ(x, y) + 8), false); } catch (e) { logErr("mine fx", e); }
  mineSay(own, "CHARGE BLOWN - their mortars are out for " + M.OUT + "s", foe, "CHARGE UNDER OUR LINE - our mortars are out for " + M.OUT + "s");
  say("[tw] " + nameOf(by.slot) + " blew the charge under the " + SIDE_ADJ[foe] + " line (+" + M.POINTS + "): mortars and gas out for " + M.OUT + "s");
}
// the big mine: the south bays of the enemy's fire trench go up. Shells of nobody's (they score nothing), all within half a second
function mineBlow(own, t, inn) {
  const M = CONFIG.MINE, F = M.FINISH, foe = enemyOf(own), sx = mineSide(own), n = Math.max(1, Math.round(front.limit * F.POINTS_SHARE));
  mine.fuseAt[own] = 0; mine.prog[own] = 0; mine.coolAt[own] = t + M.COOL; mine.damp[own] = t + F.DAMP; stats.minesBig = (stats.minesBig || 0) + 1;
  F.BLAST.forEach((q, i) => shells.push({ team: own, k: -1, firerSlot: -1, firerGen: 0, loaderSlot: -1, loaderGen: 0, src: "mine", x: sx * q[0], y: q[1], t: t + 0.05 + i * 0.12,
                                          whistled: true, radius: F.RADIUS, damage: F.DAMAGE, spare: F.SPARE }));
  // and the room it was tamped in: who is still inside had the whole fuse to leave
  for (const m of inn) hurt(m.pawn, { damage: 400, damageTypes: CSDamageTypes.BLAST }, "mine");
  addScore(own, n, undefined, "minebig");
  mineSay(own, "OUR MINE IS UP  +" + n, foe, "THEIR MINE IS UP");
  say("[tw] The " + SIDE_ADJ[own] + " mine goes up under the " + SIDE_ADJ[foe] + " line (+" + n + ")");
}
// what a man at his side's listening post hears: enemies below ground, by gallery ("Haulage way 2, High drive 1")
function mineRuns(pawn) { try { const v = pawn.GetAbsVelocity(); return Math.hypot(v.x, v.y) > CONFIG.MINE.HEAR_SPEED; } catch (e) { return false; } }
function mineHear(team, men) {
  const l = [];
  for (const g of CONFIG.MINE.GALLERIES) {
    let n = 0; for (const m of men) if (m.p.team !== team && (inBox(m.o, g.box, 1) || inBox(m.o, g.box, -1)) && mineRuns(m.pawn)) n++;
    if (n) l.push(g.name + " " + n);
  }
  return l.length ? "You hear running: " + l.join(", ") : "Nothing stirs";
}
// the prompt line of a rifleman in the mine ("" = nothing here)
function minePrompt(p, pawn, o, t, dt, held) {
  const M = CONFIG.MINE;
  if (!M.ON || !unlocked.has("undergroundopen") || !inMine(o)) { p.bombT = 0; return ""; }
  for (const own of [T, CT]) {
    if (!inBox(o, M.ROOM, mineSide(own))) continue;
    if (front.over || warmup()) return "";
    const F = M.FINISH, big = mine.prog[own] ? !!mine.kind[own] : mineBig(own), us = p.team === own;
    if (mine.fuseAt[own]) return us ? "Fuse lit: " + Math.max(0, Math.ceil(mine.fuseAt[own] - t)) + "s, get clear" : "Cutting the leads  " + Math.floor(100 * mine.cut[own] / F.CUT) + " %";
    if (t < mine.coolAt[own] && !big) return "New charge in " + Math.ceil(mine.coolAt[own] - t) + "s";
    const pc = Math.min(99, Math.floor(100 * mine.prog[own] / (big ? F.HOLD : M.NEED)));
    if (mine.att[own] && mine.def[own]) return us ? "Clear the room to lay the charge" : "Drive them out of the charge room";
    return us ? "Laying the charge  " + pc + " %" : "They can blow a charge here: hold the room";
  }
  const sg = p.team === CT ? 1 : -1;
  if (Math.hypot(o.x - sg * M.POST.x, o.y - M.POST.y) < M.POST.R && Math.abs(o.z - M.POST.z) < 60) return mine.heard[p.team];
  if (Math.hypot(Math.abs(o.x) - M.STORE.x, o.y - M.STORE.y) < M.STORE.R && Math.abs(o.z - M.STORE.z) < 60) {
    const w = (p.bombAt === undefined ? -999 : p.bombAt) + M.STORE.EVERY - t;
    if (w > 0) return "Bombs again in " + Math.ceil(w) + "s";
    let has = false; try { has = !!pawn.FindWeapon("weapon_hegrenade"); } catch (e) {}
    if (has) { p.bombT = 0; return "You carry a bomb already"; }      // (it cost him the wait and gave him nothing)
    if (!(held & CSInputs.USE)) { p.bombT = 0; return "E (HOLD)  Take a bomb"; }
    p.bombT = (p.bombT || 0) + dt;
    if (p.bombT < M.STORE.TIME) return "Taking a bomb  " + Math.floor(100 * p.bombT / M.STORE.TIME) + " %";
    p.bombT = 0; p.bombAt = t;
    try { if (!pawn.FindWeapon("weapon_hegrenade")) { pawn.GiveNamedItem("weapon_hegrenade", false); stats.mineBombs = (stats.mineBombs || 0) + 1; } } catch (e) { logErr("bomb", e); }
    return "";
  }
  return "";
}
try { globalThis.__twDebug.mine = mine; globalThis.__twDebug.inMine = inMine; } catch (e) {}
