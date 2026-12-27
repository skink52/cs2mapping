// 81_mine: the mines under no man's land (25 Dec 2026, tools/mine_plan.py). Under each side's line lies a charge room. Men of the OTHER side who are alone in it for CONFIG.MINE.NEED s set
// light its fuse (26 Dec 2026, skink52: "once laid, there should be a warning to leave, and an explosion should occur"): for CHARGE.FUSE s everybody near sees the count, shouts and a fuse
// that burns faster and faster; then the room is death for whoever is in it, friend or foe, and the blast goes down the drives, less with the distance and round a corner (70_mortar
// blastShare, as with a shell). The mortars over it, and their gas, are out for OUT s; points. Both sides in there = nothing moves. The big mine (FINISH) is switched off.
// Also here: the listening posts (which gallery enemies RUN in; who walks or stands is not heard), the bomb store (one grenade a minute) and inMine(), which keeps shells, gas and the
// mortar crews' eyes off men who have earth over them. Nothing in here needs a map entity but the unlock undergroundopen; no room = no effect.
// Lights, smoke, wreckage and sounds of the charge are entities tw_mine_* (docs/SCRIPT.md "The charge"); each may be missing, then it is left out or the shells' own pool stands in.
// Work on every tick only while a fuse burns; what comes after the blast is sent off at once with delays.
// Everywhere below, own = the side that attacks: its charge lies in the room under the enemy's line.

const mine = { next: 0, last: 0, n: { [T]: 0, [CT]: 0 }, prog: { [T]: 0, [CT]: 0 }, coolAt: { [T]: 0, [CT]: 0 }, warnAt: { [T]: -99, [CT]: -99 }, att: { [T]: 0, [CT]: 0 }, def: { [T]: 0, [CT]: 0 },
               heard: { [T]: "", [CT]: "" }, heardAt: 0, fuseAt: { [T]: 0, [CT]: 0 }, cut: { [T]: 0, [CT]: 0 }, big: { [T]: 0, [CT]: 0 }, damp: { [T]: 0, [CT]: 0 }, kind: { [T]: 0, [CT]: 0 }, gas: { [T]: 0, [CT]: 0 }, fuse: { [T]: null, [CT]: null }, kept: false };
function mineReset(t) {
  mine.next = 0; mine.last = t; mine.heardAt = 0; mine.fuse[T] = mine.fuse[CT] = null; mine.kept = false;
  for (const s of [T, CT]) { for (const k of ["n", "prog", "coolAt", "att", "def", "fuseAt", "cut", "big", "damp", "kind", "gas"]) mine[k][s] = 0; mine.warnAt[s] = -99; mine.heard[s] = ""; }
  for (const p of players.values()) { p.bombAt = -999; p.flee = undefined; }
}
// a script reload (90_main): what was laid, the wait and a burning fuse go on; the map's entities keep their state by themselves
function mineMemo() {
  const t = now(), m = { n: [mine.n[T], mine.n[CT]], cool: [mine.coolAt[T] - t, mine.coolAt[CT] - t], fuse: [] };
  for (const s of [T, CT]) { const f = mine.fuse[s]; m.fuse.push(f ? { left: f.at - t, slot: f.slot } : null); }
  return m;
}
function mineRestore(m) {
  const t = now(); mineReset(t); mine.kept = true;
  [T, CT].forEach((s, i) => { mine.n[s] = m.n[i] || 0; mine.coolAt[s] = t + (m.cool[i] || 0); if (m.fuse[i]) mine.fuse[s] = newFuse(s, t + m.fuse[i].left, m.fuse[i].slot, 0, undefined); });
}
// under the earth: the galleries and the lower half of the ways down (the briefing room lies far deeper and is not it). Between Z and DEEP only behind SIDE, where the ways
// down are: the big crater at (928, -1248) goes down to -189 and lies open to the sky
function inMine(o) { const M = CONFIG.MINE.UNDER, x = Math.abs(o.x); return o.z < (x > M.SIDE ? M.Z : M.DEEP) && o.z > CONFIG.BOTS.LOBBY_Z && o.y < M.Y && x < M.X; }
// the side that is attacked in the half at x > 0 is the British one
function inBox(o, b, sx) { const x = o.x * sx; return x > b[0] && x < b[2] && o.y > b[1] && o.y < b[3] && o.z > b[4] && o.z < b[5]; }
const mineSide = (owner) => (owner === T ? 1 : -1);          // where the owner's charge lies: under the other side's line
// may this side lay the big mine now? (never while the switch is off)
function mineBig(own) { const F = CONFIG.MINE.FINISH; return F.ON && !mine.big[own] && front.limit > 0 && front.score[own] >= front.limit * F.SHARE; }

// every live man on foot
function mineMen() {
  const men = [];
  for (const p of players.values()) {
    if ((p.team !== T && p.team !== CT) || p.air || !p.deployed) continue;
    const pawn = pawnOf(p.slot); if (!pawn) continue;
    try { if (pawn.IsAlive()) men.push({ p, pawn, o: pawn.GetAbsOrigin() }); } catch (e) {}
  }
  return men;
}
function tickMine(t) {
  const M = CONFIG.MINE, F = M.FINISH;
  for (const own of [T, CT]) if (mine.fuse[own]) { try { tickFuse(own, t); } catch (e) { mine.fuse[own] = null; logErr("charge", e); } }      // also when the round has been decided: a lit fuse is lit
  if (!M.ON || front.over || warmup() || !unlocked.has("undergroundopen") || t < mine.next) return;
  const dt = Math.min(1, Math.max(0, t - mine.last)); mine.last = t; mine.next = t + M.EVERY;
  const men = mineMen();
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
        mineSay(own, "LEADS CUT - Our mine is dead", foe, "LEADS CUT - Their mine is dead");
      } else if (t >= mine.fuseAt[own]) mineBlow(own, t, inn);
      continue;
    }
    if (mine.fuse[own]) continue;                               // the small charge is lit: nothing stops it (tickFuse)
    const big = mineBig(own);
    if (t < mine.coolAt[own] && !big && !(mine.prog[own] && mine.kind[own])) { mine.prog[own] = 0; continue; }
    if (a > 0 && d > 0) continue;                               // contested: nothing moves
    if (!man) { mine.prog[own] = Math.max(0, mine.prog[own] - dt * M.UNDO); continue; }
    if (t - mine.warnAt[own] > M.WARN) { mine.warnAt[own] = t; for (const p of players.values()) if (p.team === foe && !p.air) headline(p, "ENEMY IN OUR CHARGE ROOM", 4); }
    if (!mine.prog[own]) mine.kind[own] = big ? 1 : 0;           // what they began is what goes off, also when the limit moves in between
    mine.prog[own] += dt;
    if (mine.prog[own] < (mine.kind[own] ? F.HOLD : M.NEED)) continue;
    mine.prog[own] = 0;
    if (!mine.kind[own]) { mineLight(own, t, man.p, men); continue; }
    mine.kind[own] = 0; mine.big[own] = 1; mine.cut[own] = 0; mine.fuseAt[own] = t + F.FUSE; stats.mineSets = (stats.mineSets || 0) + 1;
    mineSay(own, "OUR MINE IS SET - Hold " + F.FUSE + "s", foe, "MINE UNDER US - Cut the leads");
  }
}
function mineSay(own, a, foe, b) { for (const p of players.values()) { if (p.team === own) headline(p, a, 5); else if (p.team === foe) headline(p, b, 5); } }
// ---- the small charge: fuse, blast, what is left of the room
const newFuse = (own, at, slot, gen, life) => ({ own, at, slot, gen, life, said: -1, flickAt: 0, shout: 0 });
const mineTag = (own) => (mineSide(own) > 0 ? "ct" : "t");      // the half its charge lies in: whose line is over it
const mineNm = (what, own) => "tw_mine_" + what + "_" + mineTag(own);
function rig(name, input, value, delay) { if (!byName(name)) return false; fire(name, input, value, delay); return true; }
function chargePos(own) { const A = CONFIG.MINE.CHARGE.AT; return v3(mineSide(own) * A[0], A[1], A[2]); }
function mineShout(own, team) { return rig(mineNm("shout", own) + "_" + tagOf(team), "StartSound"); }      // in the voice of that side
// in or near the room, on its level
function nearCharge(o, own) { return o.z < CONFIG.MINE.CHARGE.TOP && inMine(o) && dist2(o, chargePos(own)) < CONFIG.MINE.CHARGE.SEE; }
// nobody is put down here while the fuse burns (85_ai aiPost)
function mineHot(x, y) { return [T, CT].some((s) => mine.fuse[s] && dist2({ x, y }, chargePos(s)) < CONFIG.MINE.CHARGE.HOT); }
function mineLight(own, t, by, men) {
  const foe = enemyOf(own), f = mine.fuse[own] = newFuse(own, t + CONFIG.MINE.CHARGE.FUSE, by.slot, by.gen, by.deployedAt);
  stats.mineFuses = (stats.mineFuses || 0) + 1;
  rig(mineNm("fuse", own), "StartSound");
  rig(mineNm("spark", own), "Stop"); rig(mineNm("spark", own), "Start", undefined, 0.02);
  rig(mineNm("fuselight", own), "Enable");
  for (const p of players.values()) if (p.team && !men.some((m) => m.p === p && nearCharge(m.o, own))) headline(p, p.team === foe ? "CHARGE LIT UNDER OUR LINE" : "OUR CHARGE IS LIT", 4);
  tickFuse(own, t);
}
// every tick while it burns: the count, the light, the shouts, and script-run men on their way out
function tickFuse(own, t) {
  const C = CONFIG.MINE.CHARGE, f = mine.fuse[own], left = f.at - t;
  if (left <= 0) { mine.fuse[own] = null; mineSmall(own, t, f); return; }
  const near = mineMen().filter((m) => nearCharge(m.o, own)), n = Math.ceil(left - 1e-6);
  if (n !== f.said) {
    f.said = n; const s = "CHARGE LIT - GET OUT " + n;
    for (const m of near) if (!m.p.bot) { if (front.over) toast(m.p, s, 1.3); else banner(m.p, s, "", 1.3); }      // (the result of the round is not wiped)
  }
  // the men who lit it shout first, then the others, and both again near the end
  const say1 = [[C.FUSE - 0.3, own], [C.FUSE - 1.8, enemyOf(own)], [4.5, own], [3.4, enemyOf(own)]];
  if (f.shout < say1.length && left <= say1[f.shout][0]) { const team = say1[f.shout++][1]; if (near.some((m) => m.p.team === team)) mineShout(own, team); }
  if (t >= f.flickAt) { const k = clampN(left / C.FUSE, 0, 1); f.flickAt = t + 0.05 + 0.09 * k; rig(mineNm("fuselight", own), "SetBrightnessScale", 0.35 + (0.25 + 0.6 * (1 - k)) * Math.random()); }
  for (const m of near) if (m.p.bot) mineFlee(m, f, left);
}
// the way out for a bot at o (x as in the British half) and the point he starts with: in the room by the door he can reach (the south-east corner lies beside the south one); in a
// doorway, or where the blast sees him through one, on round its corner. null = he has cover where he stands (the rule that hurts: 70_mortar blastShare) or is far off
function fleeWay(own, o, x, inside) {
  const C = CONFIG.MINE.CHARGE, R = CONFIG.MINE.ROOM, y = o.y;
  if (inside) return { way: y < C.AT[1] && (x < 1300 || y < -1372) ? C.WAY_S : C.WAY_N, i: 0 };
  if (Math.hypot(x - C.AT[0], y - C.AT[1]) > C.HOT || blastShare(chargePos(own), v3(o.x, y, o.z + 40), C.R).covered) return null;
  if (y >= R[3]) return { way: C.WAY_N, i: y < -1134 ? 1 : x > C.WAY_N[2][0] ? 2 : 3 };
  if (x <= R[0]) return { way: C.WAY_W, i: x > 936 && y > -1456 ? 0 : 1 };
  return { way: C.WAY_S, i: y > -1536 || x > 1276 ? 1 : 2 };
}
// a bot's legs belong to CS2: he is given the speed towards the nearer door and round the corner, every tick. Who is still in the room or in a door (DOORWAY) BOT_LAST s before
// the end is put down in the side drive
function mineFlee(m, f, left) {
  const C = CONFIG.MINE.CHARGE, sx = mineSide(f.own), o = m.o, x = o.x * sx, inside = inBox(o, CONFIG.MINE.ROOM, sx);
  const close = inside || Math.hypot(x - C.AT[0], o.y - C.AT[1]) < C.DOORWAY;
  let q = m.p.flee; if (q && (q.f !== f || (inside ? q.i > 1 : close && q.i >= q.way.length))) q = m.p.flee = undefined;      // (or he went back in)
  if (!q) { const w = fleeWay(f.own, o, x, inside); if (!w) return; q = m.p.flee = { f, way: w.way, i: w.i }; stats.mineFled = (stats.mineFled || 0) + 1; }
  if (left < C.BOT_LAST && close) {
    const pos = v3(sx * C.BOT_TO[0], C.BOT_TO[1], C.BOT_TO[2]);
    m.p.anchor = { area: "undergroundopen", pos }; q.i = 9; placeAt(m.p, m.pawn, { pos, ang: { pitch: 0, yaw: sx > 0 ? 180 : 0, roll: 0 } });
    stats.mineCarried = (stats.mineCarried || 0) + 1; return;
  }
  while (q.i < q.way.length && Math.hypot(q.way[q.i][0] - x, q.way[q.i][1] - o.y) < 34) q.i++;
  if (q.i >= q.way.length) return;
  const dx = (q.way[q.i][0] - x) * sx, dy = q.way[q.i][1] - o.y, d = Math.hypot(dx, dy) || 1;
  let vz = 0; try { vz = Math.min(0, m.pawn.GetAbsVelocity().z); } catch (e) {}
  m.pawn.Teleport({ velocity: v3(dx / d * C.BOT_SPEED, dy / d * C.BOT_SPEED, vz) });
}
// the blast. Whoever is in the room dies; outside it falls off as a shell's does, less behind a corner. The enemy's dead are the layer's (his life, as with a mortar bomb); his own
// side and he himself were warned: nobody's kill. Whom to name is asked anew for each man: the layer may be one of the dead, and a body gets no credit (10_util named).
// Who lives is thrown down the drive: only his speed is touched, so nobody can end up inside a wall
function mineHurt(own, f) {
  const M = CONFIG.MINE, C = M.CHARGE, at = chargePos(own), sx = mineSide(own);
  for (let s = 0; s < 64; s++) {
    const pawn = pawnOf(s); if (!pawn || !pawn.IsAlive()) continue;
    const team = pawn.GetTeamNumber(); if (team !== T && team !== CT) continue;
    const o = pawn.GetAbsOrigin(); if (o.z > C.TOP || !inMine(o)) continue;
    const chest = v3(o.x, o.y, o.z + 40), d = dist3(chest, at); if (d > C.PUSH_R) continue;
    const room = inBox(o, M.ROOM, sx), b = room ? { k: 1, covered: false } : blastShare(at, chest, C.R), dmg = room ? 400 : C.DAMAGE * b.k, by = team === own ? undefined : creditOf(f.slot, own, f.gen);
    if (dmg >= 1) hurt(pawn, { damage: dmg, damageTypes: CSDamageTypes.BLAST, damageFlags: b.covered ? 0 : CSDamageFlags.IGNORE_ARMOR, attacker: by, inflictor: by }, "mine", undefined, by ? f.life : undefined);
    if (!pawn.IsAlive()) continue;
    // the pressure comes out of the nearer door
    const door = C.DOORS.map((q) => v3(sx * q[0], q[1], at.z)).sort((p, q) => dist2(p, o) - dist2(q, o))[0], from = b.covered ? door : at;
    const k = (1 - d / C.PUSH_R) * (b.covered ? 0.6 : 1), h = dist2(o, from) || 1; if (C.PUSH * k < 40) continue;
    let v = v3(0, 0, 0); try { v = pawn.GetAbsVelocity(); } catch (e) {}
    pawn.Teleport({ velocity: v3(v.x + (o.x - from.x) / h * C.PUSH * k, v.y + (o.y - from.y) / h * C.PUSH * k, Math.max(v.z, C.LIFT * k)) });
    stats.minePushed = (stats.minePushed || 0) + 1;
  }
}
// everything that is seen and heard of it. No entity of its own = the shells' pool does it (70_mortar effects)
function mineFx(own) {
  const M = CONFIG.MINE, C = M.CHARGE, at = chargePos(own), nm = (w) => mineNm(w, own), sx = mineSide(own);
  rig(nm("fuse"), "StopSound"); rig(nm("spark"), "Stop"); rig(nm("fuselight"), "Disable");
  let whole = rig(nm("blast"), "Stop") && rig(nm("blast"), "Start", undefined, 0.02);
  whole = rig(nm("snd"), "StartSound") && whole; whole = rig(nm("shake"), "StartShake") && whole;
  if (!whole) effects(at, false);
  rig(nm("ring"), "StartSound", undefined, 0.05);
  // the flash dies down in half a second
  if (rig(nm("flash"), "SetBrightnessScale", 1)) { fire(nm("flash"), "Enable"); for (const [d, v] of [[0.08, 0.7], [0.18, 0.4], [0.3, 0.2]]) fire(nm("flash"), "SetBrightnessScale", v, d); fire(nm("flash"), "Disable", undefined, 0.5); }
  // the lamps of the room are dead, what was whole is gone, what fell lies there; until the next round makes the map new
  rig(nm("lamp"), "Disable"); rig(nm("whole"), "Disable"); rig(nm("whole"), "DisableCollision"); rig(nm("wreck"), "Enable");
  rig(nm("smoke"), "Stop"); rig(nm("smoke"), "Start", undefined, 0.02);
  // the lamps in the drives beside it gutter and come back
  for (let i = 1; byName(nm("near") + "_" + i); i++) for (let j = 0; j <= 9; j++) fire(nm("near") + "_" + i, "SetBrightnessScale", j === 9 ? 1 : (j % 2 ? 0.55 : 0.05) + 0.35 * Math.random(), 0.05 + 0.22 * j + 0.1 * Math.random());
  // the dust rolls out of the doors and down the drives
  let n = 0; for (let e; (e = byName(nm("dust") + "_" + (n + 1))); n++) { const d = dist2(e.GetAbsOrigin(), at) / C.DUST_SPEED; fire(nm("dust") + "_" + (n + 1), "Stop"); fire(nm("dust") + "_" + (n + 1), "Start", undefined, 0.05 + d); }
  if (!n) for (const q of C.DUST) gasPop(v3(sx * q[0], q[1], at.z - 30));
  // on the ground over the room: earth, smoke, a dull shock. It hurts nobody
  const b = M.ROOM, x = sx * (b[0] + b[2]) / 2, y = (b[1] + b[3]) / 2;
  effects(v3(x, y, groundZ(x, y) + 8), rig(nm("rumble"), "StartShake"));
}
// the old round ends in the middle of a fuse (90_main OnBeginRoundRestart)
function mineHush() { for (const own of [T, CT]) if (mine.fuse[own]) { rig(mineNm("fuse", own), "StopSound"); rig(mineNm("spark", own), "Stop"); mine.fuse[own] = null; } }
// it goes off: the enemy's mortars and gas are silent for a minute
function mineSmall(own, t, f) {
  const M = CONFIG.MINE, foe = enemyOf(own), q = players.get(f.slot), by = q && q.team === own && (!f.gen || q.gen === f.gen) ? q : undefined;
  mine.n[own]++; mine.coolAt[own] = t + M.COOL; stats.mines = (stats.mines || 0) + 1;
  for (const c of crews[foe]) {
    c.spikedUntil = Math.max(c.spikedUntil || 0, t + M.OUT); c.gasAt = Math.max(c.gasAt || 0, t + M.OUT);
    c.loaded = false; c.gasLoaded = false; c.loader = -1; c.loaderGen = 0;
  }
  addScore(own, M.POINTS, by, "mine");
  barrage.nextOk[foe] = Math.max(barrage.nextOk[foe], t + 6);      // these points may call up the enemy's barrage: its sign must not wipe this one (seen in CS2, 25 Dec)
  try { mineFx(own); } catch (e) { logErr("mine fx", e); }
  mineHurt(own, f);
  if (front.over) return;
  mineSay(own, "CHARGE BLOWN - Enemy mortars out", foe, "CHARGE BLOWN - Our mortars out");
  say("[tw] " + (by ? nameOf(by.slot) + " blew the " + SIDE_ADJ[foe] + " charge room" : "The " + SIDE_ADJ[foe] + " charge room is blown") + " (+" + M.POINTS + ")");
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
function mineHear(team, men) {      // the two busiest galleries
  const l = [];
  for (const g of CONFIG.MINE.GALLERIES) {
    let n = 0; for (const m of men) if (m.p.team !== team && (inBox(m.o, g.box, 1) || inBox(m.o, g.box, -1)) && mineRuns(m.pawn)) n++;
    if (n) l.push([g.name + " " + n, n]);
  }
  return l.length ? "Heard: " + l.sort((a, b) => b[1] - a[1]).slice(0, 2).map((q) => q[0]).join(", ") : "Nothing stirs";
}
// the prompt line of a rifleman in the mine ("" = nothing here)
function minePrompt(p, pawn, o, t, dt, held) {
  const M = CONFIG.MINE;
  if (!M.ON || !unlocked.has("undergroundopen") || !inMine(o)) { p.bombT = 0; return ""; }
  for (const own of [T, CT]) {
    if (!inBox(o, M.ROOM, mineSide(own))) continue;
    if (front.over || warmup()) return "";
    const F = M.FINISH, big = mine.prog[own] ? !!mine.kind[own] : mineBig(own), us = p.team === own;
    if (mine.fuseAt[own]) return us ? "Fuse lit, get clear  " + Math.max(0, Math.ceil(mine.fuseAt[own] - t)) + "s" : "Cutting the leads  " + Math.floor(100 * mine.cut[own] / F.CUT) + " %";
    if (mine.fuse[own]) return "";                              // the count is on the banner
    if (t < mine.coolAt[own] && !big) return (us ? "New charge in " : "Room is safe for ") + Math.ceil(mine.coolAt[own] - t) + "s";
    const pc = Math.min(99, Math.floor(100 * mine.prog[own] / (big ? F.HOLD : M.NEED)));
    if (mine.att[own] && mine.def[own]) return us ? "Clear the room first" : "Drive them out";
    return us ? "Laying the charge  " + pc + " %" : mine.n[own] ? "Keep them out" : "Friendly explosives, defend";      // (the wreck has none left)
  }
  const sg = p.team === CT ? 1 : -1;
  if (Math.hypot(o.x - sg * M.POST.x, o.y - M.POST.y) < M.POST.R && Math.abs(o.z - M.POST.z) < 60) return mine.heard[p.team];
  if (Math.hypot(Math.abs(o.x) - M.STORE.x, o.y - M.STORE.y) < M.STORE.R && Math.abs(o.z - M.STORE.z) < 60) {
    const w = (p.bombAt === undefined ? -999 : p.bombAt) + M.STORE.EVERY - t;
    if (w > 0) return "Bombs again in " + Math.ceil(w) + "s";
    let has = false; try { has = !!pawn.FindWeapon("weapon_hegrenade"); } catch (e) {}
    if (has) { p.bombT = 0; return "You have a bomb"; }      // (it cost him the wait and gave him nothing)
    if (!(held & CSInputs.USE)) { p.bombT = 0; return "E (HOLD)  Take a bomb"; }
    p.bombT = (p.bombT || 0) + dt;
    if (p.bombT < M.STORE.TIME) return "Taking a bomb  " + Math.floor(100 * p.bombT / M.STORE.TIME) + " %";
    p.bombT = 0; p.bombAt = t;
    try { if (!pawn.FindWeapon("weapon_hegrenade")) { pawn.GiveNamedItem("weapon_hegrenade", false); stats.mineBombs = (stats.mineBombs || 0) + 1; } } catch (e) { logErr("bomb", e); }
    return "";
  }
  return "";
}
try { globalThis.__twDebug.mine = mine; globalThis.__twDebug.inMine = inMine; globalThis.__twDebug.mineFlee = mineFlee; globalThis.__twDebug.mineLight = (own, slot) => mineLight(own, now(), P(slot), mineMen()); } catch (e) {}
