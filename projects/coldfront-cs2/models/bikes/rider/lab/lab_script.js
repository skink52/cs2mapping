// lab_script.js: the script of the test map mg_cfr2_rider (lab.py puts the bikes in). Console "cfr <words>" with sv_cheats 1:
//   cfr hold <steer> <lean> | cfr swing <amp> <hz> | cfr keys (the bar as the map's script turns it, A and D in turn) | cfr ride (circles, leaning) | cfr ring (a tight one round 0,-700) | cfr bend (leans from side to side) | cfr group a|b|all | cfr cost      AI-generated (Claude) for skink52. Simulated until seen in CS2.
import { Instance, Entities, Console } from "cs_script/point_script";
/*ARMS*/
const B = /*BIKES*/null, log = (t) => Console.Log("[cfr] " + t), clamp = (x, a, b) => (x < a ? a : x > b ? b : x), PARTS = ["body", "wf", "wr", "fork", "rigd", "rigp", "figd", "figp", "uarm_l", "farm_l", "hand_l", "uarm_r", "farm_r", "hand_r", "pass"];
let reps = 1, mode = "hold", H = [0, 0], S = [30, 0.5], t0 = 0, group = "all", worst = 0, sumMs = 0, nMs = 0, moves = 0, clips = 0;
const mulB = (X, Y) => ({ f: to(X, Y.f), l: to(X, Y.l), u: to(X, Y.u) }), to = (X, v) => [X.f[0] * v[0] + X.l[0] * v[1] + X.u[0] * v[2], X.f[1] * v[0] + X.l[1] * v[1] + X.u[1] * v[2], X.f[2] * v[0] + X.l[2] * v[1] + X.u[2] * v[2]];
const V = (a) => ({ x: a[0], y: a[1], z: a[2] }), NEAR = (was, a) => a - Math.round((a - was) / 360) * 360;
function load() { for (const b of B) { b.e = {}; b.last = {}; b.sent = {}; b.d = ""; b.p = ""; b.st = 0; b.x = b.at[0]; b.y = b.at[1]; b.yaw = 0; b.spin = 0; for (const k of PARTS) { const e = Entities.FindByName(b.n + "_" + k)[0]; if (e && e.IsValid()) b.e[k] = e; } } log("bikes " + B.map((b) => b.n + ":" + Object.keys(b.e).length).join(" ")); }
function send(b, k, p, X) { const e = b.e[k]; if (!e) return; const a = anglesOf(X), w = b.last[k]; if (w) { a.yaw = NEAR(w.yaw, a.yaw); a.roll = NEAR(w.roll, a.roll); } b.last[k] = a; const s = p.concat(a.pitch, a.yaw, a.roll), o = b.sent[k]; if (o && s.every((x, i) => Math.abs(x - o[i]) < 1e-3)) return; b.sent[k] = s; moves++; if (!w) e.Teleport({ position: V(p), angles: a }); else e.Move({ position: V(p), angles: a }); }
function play(b, k, clip) { const w = k === "rigd" ? "d" : "p"; if (b[w] === clip || !b.e[k]) return; b[w] = clip; clips++; b.e[k].FireInput({ input: "SetAnimationLooping", value: clip }); }
function draw(b, steer, lean) {
  const c = driverClip(b.kd, steer, lean), st = c.steer, X = basisOf({ pitch: 0, yaw: b.yaw, roll: -lean }), o = [b.x, b.y, 1], at = (p) => { const q = to(X, p); return [o[0] + q[0], o[1] + q[1], o[2] + q[2]]; };
  const A = b.arms, drawn = b.way === "p" ? clamp(steer, -40, 40) : st, turn = (v) => spin(v, A.axis, drawn), F = { f: turn([1, 0, 0]), l: turn([0, 1, 0]), u: turn([0, 0, 1]) }, roll = (Y, d) => ({ f: spin(Y.f, Y.l, d), l: Y.l, u: spin(Y.u, Y.l, d) });
  send(b, "body", o, X); send(b, "wr", at(b.hub_r), roll(X, b.spin)); send(b, "wf", at(spinAbout(b.hub_f, A.pivot, A.axis, drawn)), roll(mulB(X, F), b.spin)); if (b.way !== "a") send(b, "fork", at(A.pivot), mulB(X, F));
  if (b.way === "p") { send(b, "pass", o, X); const q = driverArms(A, drawn); for (const s of ["L", "R"]) for (const k of ["uarm", "farm", "hand"]) send(b, k + (s === "L" ? "_l" : "_r"), at(q[s][k].p), mulB(X, q[s][k].B)); }
  else { send(b, "rigd", o, X); send(b, "rigp", o, X); play(b, "rigd", c.clip); play(b, "rigp", passengerClip(b.kp, lean)); }
}
function tick(now, dt) {
  const t = now - t0; B.forEach((b, i) => {
    if (group !== "all" && b.n[0] !== group) return; let steer = H[0], lean = H[1];
    if (mode === "swing") { steer = S[0] * Math.sin(t * S[1] * 2 * Math.PI); lean = H[1]; } else if (mode === "keys") { const k = [1, 0, -1, 0][Math.floor(t) % 4]; b.st += (k * 30 - b.st) * Math.min(1, dt * 10); steer = b.st; lean = 0; }
    if (mode === "bend") { lean = 36 * Math.sin(t * 2.2); steer = lean / 5; }
    if (mode === "ride") { const r = 260 + (i % 4) * 90, w = Math.sin(t * 0.35 + i) > 0 ? 1 : -1, v = 260; b.w = (b.w || 0) + (w * v / r - (b.w || 0)) * Math.min(1, dt * 3); b.yaw += b.w * dt * 180 / Math.PI; const c = Math.cos(b.yaw * Math.PI / 180), s = Math.sin(b.yaw * Math.PI / 180); b.x = clamp(b.x + c * v * dt, -1200, 1200); b.y = clamp(b.y + s * v * dt, -1200, 1200); b.spin += v * dt / b.r * 180 / Math.PI; b.st += (w * 9 - b.st) * Math.min(1, dt * 10); steer = b.st; lean = Math.atan(v * b.w / 800) * 180 / Math.PI * 1.6; }
    else if (mode === "ring") { const a = t * 2 + i * Math.PI / 2; b.x = Math.cos(a) * 150; b.y = -700 + Math.sin(a) * 150; b.yaw = a * 180 / Math.PI + 90; b.spin = a * 150 / b.r * 180 / Math.PI; steer = 8; lean = 36.9; }
    else if (b.x !== b.at[0] || b.y !== b.at[1] || b.yaw) { b.x = b.at[0]; b.y = b.at[1]; b.yaw = 0; b.last = {}; }
    draw(b, steer, clamp(lean, -38, 38));
  });
}
function word(a) {
  const w = String(a).trim().split(/\s+/), n = w.slice(1).map(Number); if (w[0] === "cfr") w.shift();
  if (w[0] === "hold") { mode = "hold"; H = [n[0] || 0, n[1] || 0]; } else if (w[0] === "swing") { mode = "swing"; S = [n[0] || 30, n[1] || 0.5]; t0 = Instance.GetGameTime(); } else if (w[0] === "keys" || w[0] === "ride" || w[0] === "ring" || w[0] === "bend") { mode = w[0]; t0 = Instance.GetGameTime(); }
  else if (w[0] === "group") { group = w[1] || "all"; for (const b of B) for (const k of Object.keys(b.e)) b.e[k].FireInput({ input: group === "all" || b.n[0] === group ? "TurnOn" : "TurnOff" }); }
  else if (w[0] === "hide") { for (const b of B) for (const k of ["figd", "figp"]) if (b.e[k]) b.e[k].FireInput({ input: "TurnOff" }); } else if (w[0] === "show") { for (const b of B) for (const k of ["figd", "figp"]) if (b.e[k]) b.e[k].FireInput({ input: "TurnOn" }); }
  else if (w[0] === "look") { const b = B.find((q) => q.n === w[1]); if (b) { b.e.figd.SetModel(w[2]); b.kd = w[3]; log("look " + w.slice(1).join(" ") + " -> " + b.e.figd.GetModelName()); } } else if (w[0] === "reps") reps = n[0] || 1; else if (w[0] === "cost") { log(`COST group ${group} mode ${mode}: script ${(sumMs / Math.max(1, nMs)).toFixed(3)} ms a tick (worst ${worst.toFixed(2)}), Move calls ${(moves / Math.max(1, nMs)).toFixed(1)} and clip changes ${(clips / Math.max(1, nMs)).toFixed(2)} a tick, ${nMs} ticks, worked ${reps} times a tick`); worst = sumMs = 0; nMs = moves = clips = 0; }
  else if (w[0] === "say") { for (const b of B) for (const k of (w[1] || "fork,wf,body,rigd").split(",")) { const e = b.e[k]; if (e) { const a = e.GetAbsAngles(), p = e.GetAbsOrigin(); log(`SAY ${b.n} ${k} ${[p.x, p.y, p.z].map((x) => x.toFixed(2)).join(" ")} | ${[a.pitch, a.yaw, a.roll].map((x) => x.toFixed(1)).join(" ")}`); } } }
  else log("hold swing keys ride group hide show cost"); log("now " + mode + " " + H.join() + " " + group);
}
Console.RegisterCheatCommand("cfr", (a) => word(a)); let last = 0;
Instance.SetThink(() => { const now = Instance.GetGameTime(); Instance.SetNextThink(now); const dt = clamp(now - last, 0, 0.05); last = now; if (!B[0].e) return; const a = Date.now(); try { const k = reps; for (let i = 0; i < k; i++) { if (i) for (const b of B) b.sent = {}; tick(now, i ? 0 : dt); } } catch (e) { log("ERROR " + e + " " + (e.stack || "")); mode = "hold"; } const ms = Date.now() - a; sumMs += ms; nMs++; worst = Math.max(worst, ms); });
Instance.OnActivate(() => { for (const [k, v] of Object.entries({ mp_roundtime: 60, mp_freezetime: 0, mp_warmuptime: 0, mp_ignore_round_win_conditions: 1, mp_autoteambalance: 0, mp_limitteams: 0 })) Console.SetConvar(k, v); load(); Instance.SetNextThink(Instance.GetGameTime()); });
Instance.OnRoundStart(() => { load(); Instance.SetNextThink(Instance.GetGameTime()); });
