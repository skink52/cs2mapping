// poses.mjs: the riding poses (driver, passenger: upright, leaning left, leaning right) on the CS2 agent skeleton, in the BIKE's own frame:
// origin on the ground between the wheels, +X forward, +Y left, +Z up. So carrier, figure and bike share one origin and lean together.
//   node poses.mjs   -> writes poses.json (one pose per clip, for the pictures) and exports clips() for build.mjs
// Uses create/anim (Puppet Brawl's tools). AI-generated (Claude) for skink52.
process.env.CS2_SKELETON ||= "C:/source1/cs2mapping/projects/cs2-fighter/tools/cs2_skeleton.json";
import fs from "node:fs";
import path from "node:path";
const A = "file:///C:/source1/cs2mapping/create/anim/";
const { posture } = await import(A + "posture.mjs");
const { spreadTwist } = await import(A + "post.mjs");
const { IDX, SK } = await import(A + "rig.mjs");
const HERE = path.dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Z]:)/i, "$1"));
export const BIKE = JSON.parse(fs.readFileSync(path.join(HERE, "bike_points.json"), "utf8"));
const GRIP = ["relaxed", "fist", 0.72], HOLD = ["relaxed", "fist", 0.25];

// lean -1 left .. +1 right: the bike itself leans by its roll; the body adds a little, the head stays level. t 0..1: the small movement of a two second loop
export function driver(lean = 0, t = 0) {
  const b = Math.sin(t * 2 * Math.PI), B = BIKE, hx = B.grip[0], hy = B.grip[1], hz = B.grip[2];
  const hand = (s) => { const k = s === "L" ? 1 : -1; return { p: [hx - 3.6, k * (hy + 1.4), hz + 2.8], elbow: [hx - 14, k * (hy + 9), hz - 5], palm: [0.25, 0, -1] }; };
  const foot = (s) => { const k = s === "L" ? 1 : -1; return { p: [B.peg1[0] - 3.2, k * (B.peg1[1] + 0.8)], z: B.peg1[2] + 5.6, yaw: k * 7, pitch: -13, knee: [B.peg1[0] + 34, k * 24, B.peg1[2] + 26] }; };
  return posture({
    pelvis: { p: [B.seat1[0], -lean * 1.2, B.seat1[2] + 6.2 + 0.08 * b], pitch: 6, roll: -lean * 2 },
    chest: { pitch: 15 + 0.7 * b, side: lean * 7, yaw: -lean * 3 },
    look: [120, -lean * 34, 62], headRoll: -lean * 9,
    feet: { L: foot("L"), R: foot("R") }, hands: { L: hand("L"), R: hand("R") }, shape: { L: GRIP, R: GRIP },
  });
}
// the passenger holds the driver round the waist
export function passenger(lean = 0, t = 0) {
  const b = Math.sin(t * 2 * Math.PI + 1), B = BIKE;
  const hand = (s) => { const k = s === "L" ? 1 : -1; return { p: [B.seat1[0] - 2.0, k * 8.4 - lean * 1.2, B.seat1[2] + 10.5], elbow: [B.seat2[0] + 2, k * 19, B.seat2[2] + 9], palm: [0, -k, 0] }; };
  const foot = (s) => { const k = s === "L" ? 1 : -1; return { p: [B.peg2[0] - 3.2, k * (B.peg2[1] + 0.8)], z: B.peg2[2] + 5.6, yaw: k * 12, pitch: -14, knee: [B.peg2[0] + 26, k * 19, B.peg2[2] + 22] }; };
  return posture({
    pelvis: { p: [B.seat2[0], -lean * 1.2, B.seat2[2] + 6.2 + 0.08 * b], pitch: 2, roll: -lean * 2 },
    chest: { pitch: 8 + 0.7 * b, side: lean * 8, yaw: -lean * 4 },
    look: [120, -lean * 40 + (lean ? 0 : 22), 64], headRoll: -lean * 9,
    feet: { L: foot("L"), R: foot("R") }, hands: { L: hand("L"), R: hand("R") }, shape: { L: HOLD, R: HOLD },
  });
}
export const N = 128;      // frames of a loop, 64 a second
export function clips() {
  const out = [];
  for (const [who, f] of [["drive", driver], ["ride", passenger]]) for (const [n, l] of [["idle", 0], ["left", -1], ["right", 1]]) {
    const poses = []; for (let i = 0; i <= N; i += 4) poses.push(f(l, i / N));       // the last frame is the first again
    for (const W of poses) if (spreadTwist) spreadTwist(W);
    out.push({ name: `${who}_${n}`, poses, loop: true, fade: 0.3 });
  }
  return out;
}
if (process.argv[1] && path.basename(process.argv[1]) === "poses.mjs") {
  const J = {}; for (const c of clips()) J[c.name] = Object.fromEntries(SK.map((b, i) => [b.name, { q: c.poses[0][i].q, p: c.poses[0][i].p }]));
  fs.writeFileSync(path.join(HERE, "poses.json"), JSON.stringify(J));
  const d = J.drive_idle; for (const n of ["pelvis", "head_0", "hand_L", "hand_R", "arm_upper_L", "arm_lower_L", "leg_upper_L", "leg_lower_L", "ankle_L", "ball_L"]) console.log(n, d[n].p.map((x) => x.toFixed(1)).join(" "), "|", J.ride_idle[n].p.map((x) => x.toFixed(1)).join(" "));
}
