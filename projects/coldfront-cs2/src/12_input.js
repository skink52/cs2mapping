// ------------------------------------------------------------------ 12_input: the only file that reads keys (plan section 6; test/mock.mjs greps for it)
// A key read is an engine call, so a man only has the keys his place needs: some every tick, some every 2nd. A press is a change of level.
const IN = CSInputs;
const IN_MOVES = [IN.FORWARD, IN.LEFT, IN.BACK, IN.RIGHT, IN.DUCK, IN.JUMP];
/** @type {{ [k: string]: { every: number[], second: number[] } }} */
const IN_SETS = {
  foot:    { every: [IN.USE], second: [IN.LOOK_AT_WEAPON] },
  tube:    { every: [IN.USE, IN.ATTACK], second: [IN.LOOK_AT_WEAPON, IN.RELOAD] },             // a launcher in the hands
  lobby:   { every: [], second: [IN.ATTACK, IN.ATTACK2, IN.RELOAD, IN.LOOK_AT_WEAPON] },
  driver:  { every: [IN.FORWARD, IN.BACK, IN.LEFT, IN.RIGHT, IN.ATTACK, IN.USE], second: [IN.WALK] },
  mg:      { every: [IN.ATTACK, IN.USE], second: [IN.RELOAD] },
  mount:   { every: [IN.ATTACK, IN.USE], second: [IN.RELOAD] },
  pillion: { every: [IN.ATTACK, IN.USE], second: [IN.RELOAD] },                                // on the back of a motorbike
  gunner:  { every: [IN.ATTACK, IN.USE, IN.JUMP], second: [IN.LEFT, IN.BACK, IN.RIGHT, IN.ATTACK2] },
};
function inRec() { return { set: "", held: 0, pressed: 0, moved: false, want: "", wantTill: 0, warned: 0 }; }
function inWant(p, set, ticks) { p.in.want = set; p.in.wantTill = TICK + ticks; }
function inSetOf(p) {
  if (p.in.want && TICK < p.in.wantTill) return p.in.want;
  if (!p.deployed) return "lobby";
  const s = p.seat;
  if (s) return s.mount ? "mount" : s.v.seats[s.i].key;
  return p.held ? "tube" : "foot";
}
function inRead(pawn, k) { try { return pawn.IsInputPressed(k); } catch (e) { return false; } }
function inKey(p, pawn, k) {
  const r = p.in, on = inRead(pawn, k);
  if (on) { if (!(r.held & k)) r.pressed |= k; r.held |= k; p.afkAt = TNOW; } else r.held &= ~k;
}
// step 3, once a tick for every living human
function inSample(r) {
  const p = r.p, rec = p.in, pawn = r.pawn, name = inSetOf(p);
  rec.pressed = 0; rec.moved = false;
  if (name !== rec.set) { rec.set = name; rec.held = IN_ALL; }      // keys still down from before count as held, not as pressed
  const S = IN_SETS[name] || IN_SETS.foot;
  if (CONFIG.LAB.KEY_MASK && name === "foot" && !(rec.held & (IN.USE | IN.LOOK_AT_WEAPON))) { if (!inRead(pawn, IN.USE | IN.LOOK_AT_WEAPON)) return; }
  for (let i = 0; i < S.every.length; i++) inKey(p, pawn, S.every[i]);
  if (((TICK + p.slot) & 1) === 0) for (let i = 0; i < S.second.length; i++) inKey(p, pawn, S.second[i]);
  if (name === "foot" || name === "tube") {
    // a hold ends when he walks: one movement key a tick in turn. Otherwise one key every 8th tick, only to see that he is there
    if (p.hold.kind) { if (inRead(pawn, IN_MOVES[TICK % 4])) rec.moved = true; }
    else if (((TICK + p.slot) & 7) === 0 && inRead(pawn, IN_MOVES[((TICK + p.slot) >> 3) % IN_MOVES.length])) p.afkAt = TNOW;
  }
}
const IN_ALL = Object.values(IN_SETS).reduce((a, s) => a | [...s.every, ...s.second].reduce((x, y) => x | y, 0), 0);
function inHas(p, k) {
  const S = IN_SETS[p.in.set]; if (!S || S.every.includes(k) || S.second.includes(k)) return true;
  if (!(p.in.warned & k)) { p.in.warned |= k; logOnce("key " + p.in.set + k, "key " + k + " asked for but not read in the place " + p.in.set); }
  return false;
}
function inHeld(p, k) { return (p.in.held & k) !== 0 && inHas(p, k); }
// a press that has done its work: nothing else in this tick may answer it (the E that leaves a seat must not take it again)
function inEat(p) { p.in.pressed = 0; }
function inPressed(p, k) { return (p.in.pressed & k) !== 0; }
