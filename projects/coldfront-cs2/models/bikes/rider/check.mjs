// check.mjs: every riding pose of both bikes: does the hand one sees lie on the grip, the boot on the peg, does nothing jump from one clip to the next, do arms and wrists stay possible?   node check.mjs      AI-generated (Claude) for skink52.
import { driver, passenger, seen, barAt, grasp, GRIP, RIDES, STEER, LEAN, leanMax, FAM } from "./ride.mjs";
const A = "file:///C:/source1/cs2mapping/create/anim/", { q, v3 } = await import(A + "m3.mjs"), { SK, IDX } = await import(A + "rig.mjs"); let bad = 0, n = 0; const fail = (t) => { if (bad++ < 25) console.log("FAIL", t); };
const lineD = (p, o, d) => { const w = v3.sub(p, o); return v3.len(v3.sub(w, v3.mul(d, v3.dot(w, d)))); }, ang = (a, b) => 2 * Math.acos(Math.min(1, Math.abs(a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3]))) * 57.2958;
const BIG = SK.map((b, i) => i).filter((i) => !/root|scapula/.test(SK[i].name));
for (const bike of ["w", "e"]) for (const fam of RIDES[bike]) {
  const M = { miss: 0, peg: 0, move: 0, turn: 0, reach: 0, finger: [9, 0], lean: 0 }, P = {}, at = (d, l) => (P[d + "," + l] ||= driver(fam, bike, d, l * LEAN.step));
  for (let d = -STEER.max; d <= STEER.max; d += STEER.step) for (let l = -leanMax(d); l <= leanMax(d); l++) {
    const W = at(d, l), S = seen(W, fam), B = barAt(bike, d); n++; if (W.some((t) => ![...t.q, ...t.p].every(Number.isFinite))) { fail(`${bike}${fam} ${d} ${l}: not a number`); continue; }
    for (const s of ["L", "R"]) {
      M.miss = Math.max(M.miss, W.info[s].err); M.reach = Math.max(M.reach, W.info[s].reach); const G = B.G[s]; for (const f of ["index", "middle", "ring", "pinky"]) { const a = lineD(S(`finger_${f}_2_${s}`).p, G.p, G.out); M.finger = [Math.min(M.finger[0], a), Math.max(M.finger[1], a)]; }
      const peg = B.M["foot_driver_" + s.toLowerCase()], a = S("ankle_" + s).p; M.peg = Math.max(M.peg, Math.abs(v3.len(v3.sub(a, peg)) - 6.3));
    }
    for (const [d2, l2, k] of [[d + STEER.step, l, "move"], [d, l + 1, "lean"]]) { if (d2 > STEER.max || Math.abs(l2) > leanMax(d2)) continue; const V = at(d2, l2); for (const i of BIG) { const m = v3.len(v3.sub(W[i].p, V[i].p)), t = ang(W[i].q, V[i].q); M[k] = Math.max(M[k], m); if (t > M.turn) { M.turn = t; M.at = `${SK[i].name} at ${d},${l}`; } } }
  }
  let pj = 0, pr = 0; for (let l = -LEAN.max; l <= LEAN.max; l++) { n++; const W = passenger(fam, bike, l * LEAN.step), V = passenger(fam, bike, Math.min(LEAN.max, l + 1) * LEAN.step); pr = Math.max(pr, W.info.L.reach, W.info.R.reach, 0); for (const i of BIG) pj = Math.max(pj, v3.len(v3.sub(W[i].p, V[i].p))); if (Math.max(W.info.L.err, W.info.R.err) > 0.1) fail(`${bike}${fam} passenger ${l}: hand misses`); }
  const r = (x) => x.toFixed(2); console.log(`${bike} ${fam}: hand off its place ${r(M.miss)} u, finger ends ${r(M.finger[0])} to ${r(M.finger[1])} u from the grip's axis, ankle off the peg ${r(M.peg)}, a joint moves at most ${r(M.move)} u for 2 deg of steer, ${r(M.lean)} for a lean step, turns ${M.turn.toFixed(0)} deg (${M.at}), arm stretched ${r(M.reach)}; passenger ${r(pj)} a step, arm ${r(pr)}`);
  if (M.miss > 0.1) fail(`${bike}${fam}: hand off the grip ${M.miss}`); if (M.move > 1.6) fail(`${bike}${fam}: jumps ${M.move}`); if (M.lean > 2.6) fail(`${bike}${fam}: lean jumps ${M.lean}`); if (M.turn > 25) fail(`${bike}${fam}: turns ${M.turn} ${M.at}`); if (M.reach > 0.997) fail(`${bike}${fam}: arm too short`); if (M.finger[1] > 2.8) fail(`${bike}${fam}: open hand ${M.finger[1]}`); if (M.peg > 1.2) fail(`${bike}${fam}: boot off the peg`);
}
console.log(`${n} poses, ${bad} faults`); process.exit(bad ? 1 : 0);
