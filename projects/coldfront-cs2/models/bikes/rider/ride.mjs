// ride.mjs: the riding poses that hold the bar, one for every steer angle of the bar (2 degrees apart, 40 each way) and for the lean of the bend, solved for the hand one SEES of each body family (families.py).
// Everything in the BIKE's own frame of docs/SCRIPT_BIKE.md: origin on the ground between the wheels, +x forward, +y left, +z up. The carrier therefore stands at the bike's own origin and angles: no pose_shift.
//   import { pose, clips, STEER, LEAN } from "./ride.mjs"      node ride.mjs -> a table of reach, joints and misses       AI-generated (Claude) for skink52.
process.env.CS2_SKELETON ||= "C:/source1/cs2mapping/projects/cs2-fighter/tools/cs2_skeleton.json";
import fs from "node:fs";
import path from "node:path";
const A = "file:///C:/source1/cs2mapping/create/anim/", HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/i, "$1"));
export const WORK = process.env.RIDER_WORK || "F:/CS2Offload/coldfront_r2_20270101/rider";
const { q, v3, DEG, clamp } = await import(A + "m3.mjs"), { SK, IDX, BIND, setWorld, setWorldRot } = await import(A + "rig.mjs"), { posture } = await import(A + "posture.mjs");
const { ik2, ARM, spreadTwist } = await import(A + "post.mjs"), { placeFoot, bendSpine } = await import(A + "pose.mjs");
export const FAM = JSON.parse(fs.readFileSync(path.join(WORK, "families.json"), "utf8")), PARTS = JSON.parse(fs.readFileSync(path.join(HERE, "../parts.json"), "utf8")).models;
FAM.families.S = null;                                                          // S: a figure drawn on CS2's own joints (the stock agents)
export const STEER = { step: 2, max: 40 }, LEAN = { step: 38 / 6, max: 6 };     // lean steps -6 .. 6; how many of them a steer angle has: leanMax
export const leanMax = (deg) => (Math.abs(deg) <= 14 ? 6 : Math.abs(deg) <= 24 ? 4 : 2);
export const GRIP = { r: 0.68, x: 0.27, y0: 11.5, dir: [-0.62, 6.8, -0.05], mid: 3.3 };      // bikekit.bar: the rubber, from its inner end outward
const add = v3.add, sub = v3.sub, mul = v3.mul, dot = v3.dot, norm = v3.norm, len = v3.len, cross = v3.cross, sg = (s) => (s === "L" ? 1 : -1), rot = q.rotate, FING = ["index", "middle", "ring", "pinky"];

// ---- the body one sees: world places of the gm_ joints for a pose W of CS2's skeleton (shadow_constraints of create/playermodels/gmod2cs2.py)
export function seen(W, fam) {
  const F = FAM.families[fam], G = {}; if (!F) return (n) => W[IDX[n]];
  for (const j of F.joints) { const c = IDX[j.name.slice(3)], P = G[j.parent] || W[IDX[j.parent]]; G[j.name] = { q: q.norm(q.mul(q.mul(W[c].q, q.conj(BIND[c].q)), j.q)), p: add(P.p, rot(P.q, j.p)) }; }
  const miss = sub(add(W[IDX.hand_L].p, sub(G.gm_hand_R.p, W[IDX.hand_R].p)), G.gm_hand_L.p);
  return (n) => { const g = G["gm_" + n]; if (!g) return W[IDX[n]]; const k = n.endsWith("_L") || n.includes("_L_") ? F.left[n] || 0 : 0; return k ? { q: g.q, p: add(g.p, mul(miss, k)) } : g; };
}
const REST = {}; for (const f of Object.keys(FAM.families)) REST[f] = seen(BIND, f);

// ---- the hand in its rest pose: forward, across (index to little finger), out of the palm; then the fingers closed round a rod
function handFrame(fam, s) {
  const p = (n) => REST[fam](`${n}_${s}`).p, f0 = norm(sub(p("finger_middle_0"), p("hand"))), k = norm(v3.perp(sub(p("finger_pinky_0"), p("finger_index_0")), f0)); let n = norm(cross(f0, k)); if (dot(n, sub(p("finger_thumb_2"), p("finger_middle_0"))) < 0) n = mul(n, -1);
  return { f: f0, k, n, m: mul(add(p("finger_index_0"), p("finger_pinky_0")), 0.5), at: p("hand"), curl: norm(cross(f0, n)) };
}
const aboutLine = (p, o, ax, a) => add(o, rot(q.axisAngle(ax, a), sub(p, o)));
const lineDist = (p, o, d) => { const w = sub(p, o); return len(sub(w, mul(d, dot(w, d)))); };
const segDist = (a, b, o, d) => { let m = 1e9; for (let i = 5; i <= 12; i++) m = Math.min(m, lineDist(v3.add(a, mul(sub(b, a), i / 12)), o, d)); return m; };      // the far half of the bone: its near joint already lies on the rod
const SIZE = (fam, s) => (FAM.families[fam] ? FAM.families[fam].size[s] : { palm: 0.62, back: 0.6, fr: { index: [0.42, 0.38, 0.33], middle: [0.42, 0.38, 0.33], ring: [0.42, 0.37, 0.32], pinky: [0.38, 0.34, 0.3], thumb: [0.6, 0.48, 0.42] }, tip: { index: 0.95, middle: 1, ring: 0.95, pinky: 0.85, thumb: 1.1 } });
const memo = {};
// closes a hand round a rod of radius r whose axis lies across the palm: `slip` u behind the knuckles, under the palm. curls about the hand's own axis, thumb the other way round
export function grasp(fam, s, r, slip = 0.55, loose = 0) {
  const key = [fam, s, r, slip, loose].join(); if (memo[key]) return memo[key];
  const H = handFrame(fam, s), Z = SIZE(fam, s), p = (n) => REST[fam](`${n}_${s}`).p, O = add(add(H.m, mul(H.f, -slip)), mul(H.n, r + Math.min(Z.palm, 0.68))), D = H.k, out = { O, D, H, c: {}, th: null };
  for (const f of FING) {
    const J = [0, 1, 2].map((i) => p(`finger_${f}_${i}`)); J.push(add(J[2], mul(norm(sub(J[2], J[1])), Math.max(0.7, Z.tip[f])))); const c = [];
    for (let i = 0; i < 3; i++) {      // each joint turns until its finger bone touches the rod
      const lim = [1.6, 1.85, 1.25][i], need = r + Math.min([0.5, 0.42, 0.36][i], Z.fr[f][i]) + loose; let a = 0; for (; a < lim; a += 0.02) if (segDist(J[i], aboutLine(J[i + 1], J[i], H.curl, a), O, D) <= need && a > 0) break;
      if (segDist(J[i], J[i + 1], O, D) < need) { a = 0; while (a > -0.4 && segDist(J[i], aboutLine(J[i + 1], J[i], H.curl, a), O, D) < need - 0.02) a -= 0.02; }
      c.push(a); for (let k = i + 1; k < 4; k++) J[k] = aboutLine(J[k], J[i], H.curl, a);
    }
    out.c[f] = c;
  }
  // the thumb: under the rod from behind, against the side of the index finger. Four numbers found by trying
  const T = [0, 1, 2].map((i) => p(`finger_thumb_${i}`)), tipL = Math.max(0.9, Z.tip.thumb); T.push(add(T[2], mul(norm(sub(T[2], T[1])), tipL))); const tc = norm(cross(norm(sub(T[2], T[1])), H.n)), ik = dot(sub(p("finger_index_0"), O), D), rt = Math.min(0.55, Z.fr.thumb[1]);
  const run = (x) => { const J = T.map((v) => v.slice()), ax = [[H.f, x[0] * sg(s)], [H.n, x[1] * sg(s)]]; for (const [d, a] of ax) for (let k = 1; k < 4; k++) J[k] = aboutLine(J[k], J[0], d, a); let c = tc; for (const [d, a] of ax) c = rot(q.axisAngle(d, a), c); for (let k = 2; k < 4; k++) J[k] = aboutLine(J[k], J[1], c, x[2]); J[3] = aboutLine(J[3], J[2], c, x[3]); return { J, c }; };
  const cost = (x) => { const { J } = run(x); let e = 0; for (const [a, b, w] of [[1, 2, 1], [2, 3, 2]]) for (let i = 1; i <= 4; i++) { const P = add(J[a], mul(sub(J[b], J[a]), i / 4)), d = lineDist(P, O, D) - r - rt - loose; e += w * (d < 0 ? 9 : 1) * d * d; const over = dot(sub(P, O), D) - (ik - 0.75); if (over > 0) e += 3 * over * over; }
    const t = sub(J[3], O), low = dot(t, H.n), ahead = dot(t, H.f); e += 0.8 * Math.max(0, 0.75 - low) ** 2 + 0.35 * Math.max(0, 0.2 - ahead) ** 2; return e + 0.05 * (x[0] ** 2 + x[1] ** 2) + 0.03 * (x[2] ** 2 + x[3] ** 2); };
  let best = [0.5, 0.3, 0.3, 0.3], b = cost(best); for (const a of [-0.3, 0.3, 0.9, 1.4]) for (const c of [-0.6, 0, 0.6]) for (const d of [0, 0.5, 0.9]) for (const e of [0, 0.5, 1]) { const x = [a, c, d, e], v = cost(x); if (v < b) { b = v; best = x; } }
  for (let h = 0.2; h > 0.004; h *= 0.7) for (let k = 0; k < 24; k++) { const i = k % 4, x = best.slice(); x[i] = clamp(x[i] + (k & 4 ? h : -h), [-0.6, -0.9, -0.2, -0.2][i], [1.6, 0.9, 1.1, 1.2][i]); const v = cost(x); if (v < b) { b = v; best = x; } }
  out.th = best; out.thumbCost = b; out.thumbCurl = tc; return (memo[key] = out);
}
function turnLocal(W, i, list) { let lq = SK[i].local.q; for (const [ax, a] of list) lq = q.mul(lq, q.axisAngle(rot(q.conj(BIND[i].q), ax), a)); const P = W[SK[i].pi]; setWorld(W, i, { q: q.mul(P.q, lq), p: add(P.p, rot(P.q, SK[i].local.p)) }); }
function close(W, s, g) {
  for (const f of FING) { turnLocal(W, IDX[`finger_${f}_meta_${s}`], []); for (let i = 0; i < 3; i++) turnLocal(W, IDX[`finger_${f}_${i}_${s}`], [[g.H.curl, g.c[f][i]]]); }
  const x = g.th; turnLocal(W, IDX[`finger_thumb_0_${s}`], [[g.H.n, x[1] * sg(s)], [g.H.f, x[0] * sg(s)]].reverse().reverse()); turnLocal(W, IDX[`finger_thumb_1_${s}`], [[g.thumbCurl, x[2]]]); turnLocal(W, IDX[`finger_thumb_2_${s}`], [[g.thumbCurl, x[3]]]);
}

// ---- the bar
export function barAt(bike, deg) {
  const M = PARTS["cf_bike_" + bike], o = M.steer_pivot, Q = q.axisAngle(norm(M.steer_axis.dir), deg * DEG), turn = (p) => add(o, rot(Q, sub(p, o))), G = {};
  for (const s of ["L", "R"]) { const k = sg(s), d = norm([GRIP.dir[0], GRIP.dir[1] * k, GRIP.dir[2]]), a = [M.grip_l[0] + GRIP.x, k * GRIP.y0, M.grip_l[2]]; G[s] = { p: turn(add(a, mul(d, GRIP.mid))), out: rot(Q, d), front: rot(Q, norm(v3.perp([1, 0, 0], d))), up: rot(Q, [0, 0, 1]) }; }
  return { M, Q, G };
}
// puts the SEEN hand on a rod: a = where the rod's middle lies in the hand, the rod's direction = index to little finger
function handOn(W, fam, s, g, rod, want, elbow) {
  const [ua, la, ha] = ARM[s].map((n) => IDX[n]), H = g.H; let Q = W[ha].q, miss = [0, 0, 0], p = rod.p, info;
  for (let n = 0; n < 14; n++) {
    const fore = norm(sub(rod.p, seen(W, fam)("arm_lower_" + s).p)), f = norm(v3.perp(fore, rod.out)), el = Math.atan2(-dot(f, rod.up), dot(f, rod.front)) / DEG, e = clamp(el + want.tip, want.lo, want.hi) * DEG, fw = sub(mul(rod.front, Math.cos(e)), mul(rod.up, Math.sin(e)));
    // the hand's own frame (forward, across, palm) onto the rod's
    const pn = norm(cross(fw, rod.out)), n0 = norm(cross(H.f, H.k)), side = dot(n0, H.n) > 0 ? 1 : -1, R0 = q.fromBasis(H.f, H.k, n0), R1 = q.fromBasis(fw, rod.out, pn), T = q.mul(R1, q.conj(R0)); if (side * dot(pn, rod.up) > 0 && n === 0) throw new Error("palm looks up: " + s);
    Q = q.mul(T, BIND[ha].q); p = add(rod.p, rot(T, sub(H.at, g.O)));       // where the seen hand's joint must be
    ik2(W, ...ARM[s], add(p, miss), { pole: elbow, keepEnd: false }); setWorldRot(W, ha, Q); const now = seen(W, fam)("hand_" + s).p; info = { e: e / DEG, el, err: len(sub(now, p)) }; miss = add(miss, sub(p, now));
  }
  return info;
}
const jointAng = (W, s) => { const [ua, la, ha] = ARM[s].map((n) => IDX[n]), rel = q.mul(q.conj(q.mul(W[la].q, q.mul(q.conj(BIND[la].q), BIND[ha].q))), W[ha].q); return 2 * Math.acos(Math.min(1, Math.abs(rel[3]))) / DEG; };

// steer + = to the left, lean + = to the LEFT here (the same sign as S.lean and S.steer of the script). t: 0 .. 1 breath
export function driver(fam, bike, deg, lean) {
  const { M, G } = barAt(bike, deg), u = deg / 40, w = Math.abs(u), l = lean / 38, S = M.seat_driver, d0 = FAM.families[fam] ? [2.0, 0, -2.6] : [0, 0, 0], g = { L: grasp(fam, "L", GRIP.r), R: grasp(fam, "R", GRIP.r) };
  const pegs = { L: M.foot_driver_l, R: M.foot_driver_r }, foot = (s) => { const k = sg(s), P = pegs[s]; return { p: [P[0] - 3.4, P[1] + k * 0.9], z: P[2] + 5.6, yaw: k * 8, pitch: -11, knee: [P[0] + 34, k * 21, P[2] + 27] }; };
  // he turns his shoulders with the bar and bends to the hand that goes away; in a bend he goes with the machine and his head stays level
  const spec = { pelvis: { p: [S[0] - d0[0] + 0.6 + 1.2 * w, 0.5 * l, S[2] + 6.4 - d0[2] * 0.45], pitch: 7 + 2 * w, roll: -l * 2, yaw: 1.5 * u }, chest: { pitch: 15 + (fam === "N" ? 8 : fam === "G" ? 2 : 0) + 9 * w * w + 2 * Math.abs(l), side: -l * 6 - u * 2, yaw: 24 * u + 3 * l, yawW: [0, 0.14, 0.4, 0.46] }, look: [120, 34 * l + 62 * u, 60], headRoll: l * 36, feet: { L: foot("L"), R: foot("R") } };
  const W = posture(spec), info = {}; feetSeen(W, fam, pegs);
  for (const s of ["L", "R"]) {
    const k = sg(s), far = -k * u;      // > 0: this hand goes away from him
    if (far > 0) turnLocalAdd(W, "clavicle_" + s, [0, 0, 1], -k * 13 * far * DEG);
    info[s] = handOn(W, fam, s, g[s], G[s], { tip: 6, lo: 8, hi: 44 }, [G[s].p[0] - 14, k * (24 + 2 * far), G[s].p[2] - 6 + 2 * l * k]); close(W, s, g[s]); info[s].wrist = jointAng(W, s);
    const [a, b, c] = ARM[s].map((n) => W[IDX[n]].p); info[s].reach = len(sub(c, a)) / (len(sub(b, a)) + len(sub(c, b)));
  }
  twist(W); return Object.assign(W, { info });
}
// spreadTwist (create/anim/post.mjs) reads a turn of 330 degrees where it is -30 when a quaternion has the other sign: the sleeve then wrings. So the signs are put right first
function twist(W) { for (const n of ["arm_upper", "hand", "leg_upper"]) for (const s of ["_L", "_R"]) { const i = IDX[n + s], r = q.mul(q.conj(SK[i].local.q), q.mul(q.conj(W[SK[i].pi].q), W[i].q)); if (r[3] < 0) W[i] = { q: W[i].q.map((x) => -x), p: W[i].p }; } spreadTwist(W); }
function turnLocalAdd(W, name, axis, a) { const i = IDX[name]; setWorldRot(W, i, q.mul(q.axisAngle(axis, a), W[i].q)); }
// the boots one SEES on the pegs
function feetSeen(W, fam, pegs) {
  for (const s of ["L", "R"]) { const k = sg(s), P = pegs[s], want = [P[0] - 3.2, P[1] + k * 0.7, P[2] + 5.3], pole = [P[0] + 34, k * 21, P[2] + 27]; let t = want.slice(); for (let n = 0; n < 10; n++) { placeFoot(W, s, t, k * 8, { pitch: -11, pole }); t = add(t, sub(want, seen(W, fam)("ankle_" + s).p)); } }
}
// the passenger: his palms on the driver's flanks, over the belt
export function passenger(fam, bike, lean) {
  const M = PARTS["cf_bike_" + bike], l = lean / 38, S = M.seat_passenger, D = M.seat_driver, d0 = FAM.families[fam] ? [2.0, 0, -2.6] : [0, 0, 0], pegs = { L: M.foot_passenger_l, R: M.foot_passenger_r }, foot = (s) => { const k = sg(s), P = pegs[s]; return { p: [P[0] - 3.4, P[1] + k * 0.9], z: P[2] + 5.6, yaw: k * 12, pitch: -12, knee: [P[0] + 26, k * 19, P[2] + 23] }; };
  const W = posture({ pelvis: { p: [S[0] - d0[0] + 0.6, 0.5 * l, S[2] + 6.4 - d0[2] * 0.45], pitch: 4 }, chest: { pitch: 10, side: -l * 7, yaw: 3 * l }, look: [120, 34 * l + (1 - Math.abs(l)) * -16, 66], headRoll: l * 36, feet: { L: foot("L"), R: foot("R") } }), info = {}; feetSeen(W, fam, pegs);
  for (const s of ["L", "R"]) {
    const k = sg(s), g = grasp(fam, s, 5.2, 0.9, 0), y = 7.4;      // the driver's waist as a wide rod: the hand lies flat on it, thumb behind
    const rod = { p: [D[0] + 1.2, k * (y - 5.2) + 1.6 * l, D[2] + 14], out: norm([-0.10, 0.12 * k, -1]), front: norm([1, 0.05 * -k, -0.1]), up: [0, k, 0] };
    info[s] = handOn(W, fam, s, g, Object.assign(rod, { front: norm(v3.perp([1, 0, -0.35], rod.out)), up: norm(v3.perp([0, k, 0], rod.out)) }), { tip: 0, lo: -20, hi: 26 }, [S[0] + 2, k * 21, S[2] + 10]); close(W, s, g); info[s].wrist = jointAng(W, s);
    const [a, b, d] = ARM[s].map((q_) => W[IDX[q_]].p); info[s].reach = len(sub(d, a)) / (len(sub(b, a)) + len(sub(d, b)));
  }
  twist(W); return Object.assign(W, { info });
}
export const RIDES = { w: ["W", "G", "N", "E", "S"], e: ["E", "A", "S"] };      // which bodies ride which machine
const two = (x) => String(x).padStart(2, "0");
export const name = (fam, deg, l) => `${fam}_s${String(deg / STEER.step + STEER.max / STEER.step).padStart(2, "0")}_l${two(l + LEAN.max)}`;
export function clips(bike) {
  const out = []; for (const f of RIDES[bike]) { for (let d = -STEER.max; d <= STEER.max; d += STEER.step) for (let l = -leanMax(d); l <= leanMax(d); l++) out.push({ name: "d" + name(f, d, l), poses: [driver(f, bike, d, l * LEAN.step)] }); for (let l = -LEAN.max; l <= LEAN.max; l++) out.push({ name: `p${f}_l${two(l + LEAN.max)}`, poses: [passenger(f, bike, l * LEAN.step)] }); }
  return out;
}
if (process.argv[1] && path.basename(process.argv[1]) === "ride.mjs") {
  const fam = process.argv[2] || "W", bike = process.argv[3] || "w", out = {}; const r = (x, n = 2) => x.toFixed(n);
  for (const s of "LR") { const g = grasp(fam, s, GRIP.r); console.log(s, "curls", JSON.stringify(Object.fromEntries(Object.entries(g.c).map(([k, v]) => [k, v.map((a) => Math.round(a / DEG))]))), "thumb", g.th.map((a) => Math.round(a / DEG)).join(), "cost", r(g.thumbCost)); }
  for (const d of [-40, -30, -20, -10, 0, 10, 20, 30, 40]) { const W = driver(fam, bike, d, 0); out["s" + d] = W; console.log(String(d).padStart(4), ["L", "R"].map((s) => { const i = W.info[s]; return `${s} reach ${r(i.reach)} wrist ${r(i.wrist, 0)} tip ${r(i.e, 0)} (${r(i.el, 0)}) miss ${r(i.err)}`; }).join(" | ")); }
  for (const l of [-6, 0, 6]) { const W = passenger(fam, bike, l * LEAN.step); out["p" + l] = W; console.log("pass", l, ["L", "R"].map((s) => { const i = W.info[s]; return `${s} reach ${r(i.reach)} wrist ${r(i.wrist, 0)} tip ${r(i.e, 0)} miss ${r(i.err)}`; }).join(" | ")); }
  for (const l of [-6, 6]) out["l" + l] = driver(fam, bike, 0, l * LEAN.step);
  fs.writeFileSync(path.join(WORK, `poses_${fam}_${bike}.json`), JSON.stringify(Object.fromEntries(Object.entries(out).map(([k, W]) => [k, Object.fromEntries(SK.map((b, i) => [b.name, { q: W[i].q, p: W[i].p }]))]))));
}
