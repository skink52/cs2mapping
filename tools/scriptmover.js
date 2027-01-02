// scriptmover.js - CS2 movers (func_tracktrain / func_tanktrain) moved and collided by script, so they can't trap players.
//
// The generic template behind tools/scriptmover.py. Copy it into your addon (scripts/<name>.js), run the tool, which writes the table
// between the @scriptmover markers, and build. How-to: docs/porting/scripted-movers.md.
//
// WHY: CS2 moving brush entities catch players and leave them stuck inside. A non-solid train with a solid parented func_brush twin
// (tools/moversolid.py) did not work in game (skink52, 19 Dec 2026). So nothing about a mover is solid: each is a never-solid
// func_brush that is only drawn, this script moves it along its path_tracks, and it does the collision itself every tick:
//   - a player in front of a moving face is pushed ahead of it at the mover's speed;
//   - nobody can walk or jump into any face;
//   - a player who fits a hole goes through untouched; inside it the edges, top and sill block, and a low sill can be stepped on;
//   - a push that would put a player inside the world is not made (he's left inside the never-solid mover until it has passed), so
//     the script can never get anyone stuck. If the train had a Block Damage (dmg) value, he takes it as crush damage and is shoved
//     away from the mover, as Source's func_tracktrain Blocked() did.
//
// Train behaviour follows Source SDK 2013's func_tracktrain / path_track (trains.cpp, pathtrack.cpp):
//   - paths: a chain of path_tracks, straight between them (corners), open or closed into a loop; a disabled path_track ends the path
//     (the tool cuts it there); a path_track flagged Teleport is jumped to from the one before it (OnTeleport fires);
//   - spawn: placed at its first path_track (+ height), the start node's OnPass fires, and it moves forward at Initial Speed if > 0;
//   - dead end: the train coasts to the last path_track and stops (Resume carries on at the old speed), and that path_track's OnPass
//     fires again (Source's DeadEnd());
//   - spawn: the start node's OnPass fires (Source's Find()), except train inputs it aims at !activator: in Source a Reverse there at
//     spawn races the train's own first move (queued I/O against Next()), and what CS:GO made of it isn't settled. Skipping them keeps
//     the usual ping-pong (both end path_tracks OnPass -> !activator Reverse, the train starting at one end) working;
//   - OnPass fires when the train comes within 0.1 s of travel of a path_track (Source's look-ahead), with !activator = the mover;
//   - New Train Speed on a path_track applies only to a train with No User Control (or after a Disable Train path_track), instantly or
//     blended along the segment (Change Velocity: linear / ease in-out);
//   - inputs: SetSpeed (0..1 of max), SetSpeedReal (u/s, clamped to max), SetSpeedDir (-1..1; the sign sets direction),
//     SetSpeedDirAccel (the same, ramped at Manual Accel / Decel Speed when Change Velocity is not instantaneous; instant otherwise),
//     SetSpeedForwardModifier, Stop, Resume, StartForward / StartBackward / Toggle (to max speed), Reverse (keeps the speed),
//     TeleportToPathTrack; and, from CS:GO's FGD (not in the SDK code, behaviour assumed): SetMaxSpeed, MoveToPathNode,
//     MoveToPathNodeBackward (go to that path_track and stop there, then OnArrivedAtDestinationNode);
//   - outputs: OnStart (speed 0 -> moving, Resume, every SetSpeedDirAccel), OnNextPoint (each path_track reached; Source fires it every
//     frame, which nobody relies on), OnArrivedAtDestinationNode. The script fires them, since a func_brush never would.
// Not handled (the tool warns): alternate paths and branches, path_track Enable/DisablePath at run time, walls that turn (Fixed
// Orientation off on a path that turns: the walls keep their angles), sloped or rotated meshes (their bounding box is used), vertical
// movement (lifts: untested, a player standing on one isn't carried up).
//
// Map wiring (tools/scriptmover.py writes all of it): the point_script; each mover a never-solid func_brush keeping its name, meshes and
// point_template; inputs aimed at the movers become `<script> RunScriptInput <name>` (the names are listed in the table below), the
// templates send `OnEntitySpawned -> RunScriptInput WallSpawned`, and path_track / train outputs are read into the table.
// A mover is adopted when it appears: renamed <name>_live<n> (so it is adopted once; outputs aimed at <name>_live* still reach it).
//
// Status: the one-way case (ba_jail_seaside's hole-in-the-wall) is in-game verified on a listen server (skink52, 19 Dec 2026) with the
// earlier ports/ba_jail_seaside/scripts/movingwall.js. Everything this generic version adds (reversing, loops, corners, the inputs and
// outputs, several paths, block damage) is simulated only (tools/tests/scriptmover_sim.mjs; the Seaside checks also run against this
// file: ports/ba_jail_seaside/test/movingwall_sim.mjs script=tools/scriptmover.js). Known limits: the movers no longer stop bullets,
// grenades or sight; each player's client predicts its own movement through the never-solid mover, so at real pings expect a snap back
// at a face, most of all where a mover reverses (judge it on a server, not a listen server).

import { Instance, Entities, Console, CSPlayerPawn, CSInputs, CSDamageTypes } from "cs_script/point_script";

// ----- config ---------------------------------------------------------------
const DEBUG = false;              // DebugBox each mover piece every tick, log adoptions, node passes, kills
const HULL_HALF = 16;             // CS2 player hull: 32 x 32
const HULL_STAND = 72;            //   x 72 standing
const HULL_DUCK = 54;             //   x 54 ducked
const SKIN = 0.1;                 // players are put this far clear of a face
const MAX_DT = 0.1;               // a hitch longer than this moves the movers as if it were this long
const IDLE_POLL = 0.25;           // seconds between "has a template spawned a mover?" polls while none exists
const TELEPORT_OVER = 8;          // a push this long or longer uses Teleport; shorter ones Move (keeps interpolation). 0 = always Teleport
const STEP_HEIGHT = 18;           // a player walking into a ledge this low steps onto it
const JUMP_SPEED = 301.99;        // CS2 jump impulse, for jumping off a sill (the engine sees no ground under a never-solid piece)
const CHECK_WORLD = true;         // TracePlayer the pushed spot first; never push into the world
const PASS_LOOKAHEAD = 0.1;       // Source's train reaches a path_track (OnPass, speed, Reverse...) this many seconds of travel early
const DEFAULT_MAX = 100;          // Source: Max Speed when both Initial and Max Speed are 0
// sloped pieces only (a mover made of plain boxes never uses these)
const LAUNCH = 1;                 // a ramp driven into a player: 1 = physical, 2 = twice the upward speed the hit gives (once per hit). 1 or more
const WALKABLE = 0.7;             // Source: a surface this level (normal z) is ground, a steeper one is slid off
const LEAVE_GROUND = 140;         // Source: a player rising faster than this is in the air, whatever is under his feet
const FRICTION = 5.2;             // sv_friction, sv_accelerate, sv_stopspeed: walking on a slope is done here, because the engine sees no
const ACCELERATE = 5.5;           //   ground under a never-solid mover
const STOP_SPEED = 80;
const GRAVITY = 800;
const WALK_SPEED = 250;           // knife speed; the API can't say how fast the held weapon lets a player run
const WALK_KEY = 0.52;            //   x this with the walk key, x DUCK_KEY ducked (Source)
const DUCK_KEY = 0.34;

// ----- data written by tools/scriptmover.py from the map (do not edit by hand; rerun the tool) ------------------------------
// @scriptmover-begin
const MOVER = {"version": 2, "groups": [], "inputs": {}};
// @scriptmover-end

// ----- state ----------------------------------------------------------------
const ZERO = { x: 0, y: 0, z: 0 };
const AX = ["x", "y", "z"];
const NOCONTROL = 2, FIXED = 16;  // func_tracktrain spawnflags
let walls = [];
let nextId = 1;
let lastTime = 0;
let nextPoll = 0;
let timers = [];                  // { at, fn }: delayed train commands from outputs
const fired = new Map();          // output entry -> times fired (Times to Fire)
const prevRel = new Map();        // `${slot}:${wallId}` -> { x, y, z, h, pass }: player origin relative to the mover last tick
const jumpHeld = new Map();       // slot -> JUMP was down last tick
const slopeGround = new Map();    // slot -> { id, vel, n }: the sloped mover he stands on, its velocity and the surface's normal last tick
let warnLog = 0;

function log(msg) { Console.Log("[scriptmover] " + msg); }
function warn(msg) { if (warnLog++ < 20) log(msg); }
function v(x, y, z) { return { x, y, z }; }
function arr2v(a) { return v(a[0], a[1], a[2]); }
function dot(a, b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
function len(a) { return Math.hypot(a.x, a.y, a.z); }
function scale(a, k) { return v(a.x * k, a.y * k, a.z * k); }
function clamp(x, lo, hi) { return Math.max(lo, Math.min(hi, x)); }
function num(p, d = 0) { const n = parseFloat(p); return Number.isFinite(n) ? n : d; }

// target name patterns as Source matches them: exact (any case), or a trailing *
function nameMatches(pattern, name) {
    const p = String(pattern).toLowerCase(), n = String(name).toLowerCase();
    return p === n || (p.endsWith("*") && n.startsWith(p.slice(0, -1)));
}

// ----- paths ----------------------------------------------------------------
// Each group: nodes P[i] (path_track origin + height), arc length S[i] at node i; a segment into a Teleport node has no length.
function setupGroup(g) {
    const hz = g.height || 0;
    g.P = g.nodes.map((n) => {
        try {
            const e = Entities.FindByName(n.name)[0];
            if (e && e.IsValid()) { const o = e.GetAbsOrigin(); return v(o.x, o.y, o.z + hz); }   // moved in Hammer since the tool ran
        } catch (e) { /* keep the table's */ }
        return arr2v(n.pos);
    });
    const n = g.P.length, segs = g.loop ? n : n - 1;
    g.S = [0];
    g.seg = [];
    for (let i = 0; i < segs; i++) {
        const a = g.P[i], b = g.P[(i + 1) % n], d = v(b.x - a.x, b.y - a.y, b.z - a.z), l = len(d);
        const tele = !!g.nodes[(i + 1) % n].teleport;
        g.seg.push({ a, b, l: tele ? 0 : l, dir: l > 1e-6 ? scale(d, 1 / l) : null, tele });
        g.S.push(g.S[i] + (tele ? 0 : l));
    }
    g.L = g.S[segs];                     // a loop: S[n] = L is node 0 again
    // killAt was measured on the table's path; keep it as a fraction of the path if the path_tracks moved
    g.kill = g.killAt == null ? null : Math.min(g.L, g.tableLength > 0 ? g.killAt * g.L / g.tableLength : g.killAt);
    g.nodeEnt = g.nodes.map(() => null);
}

function nodeEnt(g, i) {
    if (!g.nodeEnt[i] || !g.nodeEnt[i].IsValid()) { try { g.nodeEnt[i] = Entities.FindByName(g.nodes[i].name)[0] || null; } catch (e) { g.nodeEnt[i] = null; } }
    return g.nodeEnt[i];
}

function wrap(g, s) { return g.loop && g.L > 0 ? ((s % g.L) + g.L) % g.L : clamp(s, 0, g.L); }

// segment index for arc position s (on a node, the segment leaving it in direction dir)
function segAt(g, s, dir) {
    const q = wrap(g, s), m = g.seg.length;
    for (let i = 0; i < m; i++) {
        const lo = g.S[i], hi = g.S[i + 1];
        if (dir >= 0 ? (q >= lo && q < hi) : (q > lo && q <= hi)) return i;
    }
    return dir >= 0 ? m - 1 : 0;
}

function posAt(g, s) {
    const q = wrap(g, s), i = segAt(g, q, 1), sg = g.seg[i];
    if (!sg || sg.l <= 0) return sg ? { ...(q >= g.S[i + 1] ? sg.b : sg.a) } : { ...g.P[0] };
    const f = clamp((q - g.S[i]) / sg.l, 0, 1);
    return v(sg.a.x + (sg.b.x - sg.a.x) * f, sg.a.y + (sg.b.y - sg.a.y) * f, sg.a.z + (sg.b.z - sg.a.z) * f);
}

function tangentAt(g, s, dir) {
    let i = segAt(g, s, dir);
    for (let k = 0; k < g.seg.length && !g.seg[i].dir; k++) i = (i + (dir >= 0 ? 1 : g.seg.length - 1)) % g.seg.length;
    return g.seg[i].dir || ZERO;
}

// the next node ahead of s in direction dir, as { i, at } with `at` an unwrapped arc position; null at the end of an open path
function nextNode(g, s, dir) {
    const n = g.P.length, eps = 1e-6;
    if (!g.loop) {
        if (dir >= 0) { for (let i = 0; i < n; i++) if (g.S[i] > s + eps) return { i, at: g.S[i] }; }
        else { for (let i = n - 1; i >= 0; i--) if (g.S[i] < s - eps) return { i, at: g.S[i] }; }
        return null;
    }
    const base = Math.floor(s / g.L) * g.L, q = s - base;
    if (dir >= 0) { for (let i = 0; i <= n; i++) if (g.S[i] > q + eps) return { i: i % n, at: base + g.S[i] }; return { i: 0, at: base + g.L }; }
    for (let i = n; i >= 0; i--) if (g.S[i] < q - eps) return { i: i % n, at: base + g.S[i] };
    return { i: n - 1, at: base - g.L + g.S[n - 1] };
}

// the node after nx = { i, at } in direction dir, by index (a Teleport node sits at the same arc position as the one before it)
function following(g, nx, dir) {
    const n = g.P.length, i = nx.i;
    if (dir >= 0) {
        if (!g.loop) return i + 1 < n ? { i: i + 1, at: g.S[i + 1] } : null;
        return { i: (i + 1) % n, at: nx.at + (g.S[i + 1] - g.S[i]) };
    }
    if (!g.loop) return i > 0 ? { i: i - 1, at: g.S[i - 1] } : null;
    return { i: (i - 1 + n) % n, at: nx.at - (i > 0 ? g.S[i] - g.S[i - 1] : g.S[n] - g.S[n - 1]) };
}

// New Train Speed blended along the coming segment (No User Control, Change Velocity linear / ease)
// (a blend still under way runs on to its node: OnPass comes early, the blend ends at the node itself)
function planBlend(w) {
    const g = w.g;
    if ((w.flags & NOCONTROL) && w.vt !== 0 && w.next && g.nodes[w.next.i].speed)
        w.blend = { from: w.speed, to: g.nodes[w.next.i].speed, s0: w.s, s1: w.next.at, ease: w.vt === 2 };
}

// arc position of node i reached from s going dir (unwrapped on a loop)
function nodeAt(g, i, s, dir) {
    if (!g.loop) return g.S[i];
    const base = Math.floor(s / g.L) * g.L;
    let at = base + g.S[i];
    if (dir >= 0 && at <= s + 1e-6) at += g.L;
    if (dir < 0 && at >= s - 1e-6) at -= g.L;
    return at;
}

function nodeIndex(g, name) { const n = String(name).toLowerCase(); return g.nodes.findIndex((x) => x.name.toLowerCase() === n); }

// ----- sloped pieces ----------------------------------------------------------
// A convex piece { verts } gets its planes once, at load: outward unit normals, n.p <= d inside. Two kinds: its real faces, and bevels.
// The player is treated as a point (his origin) and the piece grown by his box; only with the bevels (the six axis planes at its bounds,
// and hull edge x axis) is that grown shape exact at the edges and corners. Source's brushes carried the same ones for its box traces.
const PLANE_TOL = 0.02;           // the tool rounds corners to 3 decimals, so a face's corners are not perfectly flat
const AXES = [v(1, 0, 0), v(0, 1, 0), v(0, 0, 1)];

function cross(a, b) { return v(a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x); }
function sub(a, b) { return v(a.x - b.x, a.y - b.y, a.z - b.z); }
function unit(a) {
    const l = len(a) || 1, c = (q) => (Math.abs(q / l) < 1e-4 ? 0 : q / l);      // a rounded corner must not tip a level edge
    const u = v(c(a.x), c(a.y), c(a.z)), m = len(u) || 1;
    return scale(u, 1 / m);
}
// grow: how far the player's box reaches past his origin along -n (his height adds to it for a face that looks down)
function plane(n, d, face) { return { n, d, face, grow: d + HULL_HALF * (Math.abs(n.x) + Math.abs(n.y)) }; }
function reach(pl, h) { return pl.n.z < 0 ? pl.grow - pl.n.z * h : pl.grow; }
function gap(pl, r, h) { return pl.n.x * r.x + pl.n.y * r.y + pl.n.z * r.z - reach(pl, h); }

function boxPlanes(p) { return AXES.flatMap((n, a) => [plane(n, p.maxs[a], true), plane(scale(n, -1), -p.mins[a], true)]); }

// planes and edges of the hull of pts; null when it has no volume
function hullPlanes(pts) {
    const far = (n) => { let hi = -Infinity, lo = Infinity; for (const q of pts) { const k = dot(n, q); hi = Math.max(hi, k); lo = Math.min(lo, k); } return { hi, lo }; };
    const found = [];
    for (let i = 0; i < pts.length; i++) for (let j = i + 1; j < pts.length; j++) for (let k = j + 1; k < pts.length; k++) {
        const a = sub(pts[j], pts[i]), b = sub(pts[k], pts[i]), c = cross(a, b), area = len(c);
        if (area < 0.05 * Math.max(len(a), len(b), len(sub(a, b)))) continue;       // three corners nearly in a line give no direction
        let n = unit(c);
        const { hi, lo } = far(n), at = dot(n, pts[i]);
        if (hi - lo < 2 * PLANE_TOL) return null;                                  // flat
        if (hi > at + PLANE_TOL) { if (lo < at - PLANE_TOL) continue; n = scale(n, -1); }
        found.push({ n, area, tri: [pts[i], pts[j], pts[k]] });
    }
    found.sort((x, y) => y.area - x.area);                                          // the largest triple of a face gives its best normal
    const planes = [];
    for (const f of found) {
        if (planes.some((q) => dot(q.n, f.n) > 0.99 && f.tri.every((t) => dot(q.n, t) > q.d - 2 * PLANE_TOL))) continue;
        planes.push(plane(f.n, far(f.n).hi, true));
    }
    if (planes.length < 4) return null;
    const faces = planes.slice(), edges = [];
    const bevel = (n) => { const d = far(n).hi; if (!planes.some((q) => dot(q.n, n) > 0.999999 && Math.abs(q.d - d) < PLANE_TOL)) planes.push(plane(n, d, false)); };
    for (const n of AXES) { bevel(n); bevel(scale(n, -1)); }
    for (let i = 0; i < faces.length; i++) for (let j = i + 1; j < faces.length; j++) {
        const on = pts.filter((q) => dot(faces[i].n, q) > faces[i].d - PLANE_TOL && dot(faces[j].n, q) > faces[j].d - PLANE_TOL);
        if (on.length < 2) continue;
        let e = null;                                                               // the two corners furthest apart on both faces
        for (const a of on) for (const b of on) if (!e || len(sub(b, a)) > len(sub(e[1], e[0]))) e = [a, b];
        const dir = sub(e[1], e[0]);
        if (len(dir) < 0.05) continue;
        edges.push(e);
        for (const ax of AXES) {
            const c = cross(dir, ax);
            if (len(c) < 1e-3 * len(dir)) continue;
            const n = unit(c), at = dot(n, e[0]), { hi, lo } = far(n);
            if (hi <= at + PLANE_TOL) bevel(n); else if (lo >= at - PLANE_TOL) bevel(scale(n, -1));
        }
    }
    return { planes, edges };
}

// the pieces of one mover, ready to collide. A mover made only of boxes keeps its table entries untouched (and its own code path).
function readyPieces(list, name) {
    if (!list.some((p) => p && p.verts !== undefined)) return { pieces: list, sloped: false };
    const pieces = [];
    let sloped = false;
    for (const p of list) {
        let box = p;
        if (p && p.verts !== undefined) {
            const pts = [];
            for (const q of Array.isArray(p.verts) ? p.verts : []) {
                if (!Array.isArray(q) || q.length < 3 || !q.slice(0, 3).every(Number.isFinite)) continue;
                if (!pts.some((o) => Math.hypot(o.x - q[0], o.y - q[1], o.z - q[2]) < 2e-3)) pts.push(arr2v(q));
            }
            const mins = AX.map((a) => Math.min(...pts.map((q) => q[a]))), maxs = AX.map((a) => Math.max(...pts.map((q) => q[a])));
            const hull = pts.length >= 4 ? hullPlanes(pts) : null;
            if (hull) { pieces.push({ mins, maxs, planes: hull.planes, edges: hull.edges }); sloped = true; continue; }
            box = Array.isArray(p.mins) && Array.isArray(p.maxs) ? { mins: p.mins, maxs: p.maxs } : { mins, maxs };
            const ok = [...box.mins, ...box.maxs].every(Number.isFinite);
            log(name + ": piece " + list.indexOf(p) + " is not a solid shape (" + pts.length + " usable corners); " + (ok ? "its bounding box is used" : "left out"));
            if (!ok) continue;
        }
        pieces.push({ mins: box.mins, maxs: box.maxs, planes: boxPlanes(box), edges: null });
    }
    // nothing sloped left (every shape was malformed): plain boxes again
    return sloped ? { pieces, sloped } : { pieces: pieces.map((p) => ({ mins: p.mins, maxs: p.maxs })), sloped };
}

function wallBox(pieces) {
    if (!pieces.length) return null;
    const mins = [Infinity, Infinity, Infinity], maxs = [-Infinity, -Infinity, -Infinity];
    for (const p of pieces) for (let a = 0; a < 3; a++) { mins[a] = Math.min(mins[a], p.mins[a]); maxs[a] = Math.max(maxs[a], p.maxs[a]); }
    return { mins, maxs };
}

// ----- outputs ----------------------------------------------------------------
// entries: { target, input, value, delay, times } (an output to fire) or { target, cmd, value, delay, times } (a train input aimed at a
// mover: !activator / !self / a mover name, run here, since the movers are func_brushes now)
function fireList(list, w, activator, caller, spawn = false) {
    if (!list || !list.length) return;
    for (const e of list) {
        if (spawn && e.cmd && /^!(activator|self|caller)$/i.test(e.target || "")) continue;
        if (e.times > 0) { const k = fired.get(e) || 0; if (k >= e.times) continue; fired.set(e, k + 1); }
        const t = String(e.target || "").toLowerCase();
        try {
            if (e.cmd) {
                const targets = (t === "!activator" || t === "!self" || t === "!caller") ? [w] : walls.filter((x) => nameMatches(e.target, x.base));
                const run = () => { for (const x of targets) if (walls.includes(x)) command(x, e.cmd, e.value); };
                if (e.delay > 0) timers.push({ at: Instance.GetGameTime() + e.delay, fn: run }); else run();
            } else {
                const cfg = { input: e.input, delay: e.delay || 0, activator, caller };
                if (e.value !== undefined && e.value !== "") cfg.value = e.value;
                if (t === "!activator") { if (activator && activator.IsValid()) activator.FireInput(cfg); }
                else if (t === "!self" || t === "!caller") { if (caller && caller.IsValid()) caller.FireInput(cfg); }
                else Entities.FireInput({ name: e.target, ...cfg });
            }
        } catch (err) { warn("output " + (e.cmd || e.input) + " -> " + e.target + " failed: " + err); }
    }
}

function trainOut(w, name, activator) { fireList(w.out[name], w, activator || w.ent, w.ent); }

// ----- train state --------------------------------------------------------------
function signedSpeed(w) { return w.speed * w.dir * (w.dir > 0 ? w.fwdMod : 1); }

function setSpeed(w, sp, accel = false) {
    w.blend = null;
    if (accel && w.vt !== 0) { w.desired = sp; w.accel = true; trainOut(w, "OnStart"); return; }
    const was = w.speed;
    w.speed = w.desired = sp; w.accel = false;
    if ((was === 0 && sp !== 0) || accel) trainOut(w, "OnStart");
}

function setDir(w, d) {
    if (d === w.dir) return;
    w.dir = d;
    w.blend = null;
    w.next = nextNode(w.g, w.s, w.dir);
}

function stop(w) { w.oldSpeed = w.speed; w.speed = w.desired = 0; w.accel = false; w.blend = null; }

function teleportTo(w, i) {
    const g = w.g;
    w.s = g.S[i]; w.dest = null; w.blend = null;
    w.next = following(g, { i, at: w.s }, w.dir);
    w.pos = posAt(g, w.s);
    w.teleported = true;
    for (const k of prevRel.keys()) if (k.endsWith(":" + w.id)) prevRel.delete(k);
    try { w.ent.Teleport({ position: w.pos, velocity: ZERO }); } catch (e) { /* checked next think */ }
    fireList(g.nodes[i].out && g.nodes[i].out.OnTeleport, w, w.ent, nodeEnt(g, i));
}

function command(w, cmd, value) {
    const c = String(cmd).toLowerCase(), x = num(value);
    if (DEBUG) log("#" + w.id + " " + cmd + (value !== undefined && value !== "" ? " " + value : ""));
    switch (c) {
        case "setspeed": setSpeed(w, w.maxSpeed * clamp(x, 0, 1)); break;
        case "setspeedreal": setSpeed(w, clamp(x, 0, w.maxSpeed > 0 ? w.maxSpeed : Infinity)); break;
        case "setspeeddir": setDir(w, x >= 0 ? 1 : -1); setSpeed(w, w.maxSpeed * clamp(Math.abs(x), 0, 1)); break;
        case "setspeeddiraccel": setDir(w, x >= 0 ? 1 : -1); setSpeed(w, w.maxSpeed * clamp(Math.abs(x), 0, 1), true); break;
        case "setspeedforwardmodifier": w.fwdMod = clamp(Math.abs(x), 0, 1); break;
        case "setmaxspeed": w.maxSpeed = Math.max(0, x); if (w.speed > w.maxSpeed) setSpeed(w, w.maxSpeed); break;   // CS:GO FGD; assumed
        case "stop": stop(w); w.dest = null; break;
        case "resume": w.speed = w.desired = w.oldSpeed; w.accel = false; trainOut(w, "OnStart"); break;
        case "startforward": setDir(w, 1); w.dest = null; setSpeed(w, w.maxSpeed); break;
        case "startbackward": setDir(w, -1); w.dest = null; setSpeed(w, w.maxSpeed); break;
        case "toggle": setSpeed(w, w.speed === 0 ? w.maxSpeed : 0); break;
        case "reverse": setDir(w, -w.dir); break;
        case "teleporttopathtrack": { const i = nodeIndex(w.g, value); if (i >= 0) teleportTo(w, i); else warn("TeleportToPathTrack: no " + value + " on this path"); break; }
        case "movetopathnode": case "movetopathnodebackward": {                                       // CS:GO FGD; assumed
            const i = nodeIndex(w.g, value);
            if (i < 0) { warn(cmd + ": no " + value + " on this path"); break; }
            const back = c.endsWith("backward");
            const d = w.g.loop ? (back ? -1 : 1) : (w.g.S[i] >= w.s ? 1 : -1);
            const at = nodeAt(w.g, i, w.s, d);
            if (Math.abs(at - w.s) < 1e-6) { stop(w); trainOut(w, "OnArrivedAtDestinationNode", nodeEnt(w.g, i)); break; }
            setDir(w, d); w.dest = { i, at }; setSpeed(w, w.maxSpeed); break;
        }
        case "kill": case "killhierarchy": w.dead = true; break;
        default: warn("input " + cmd + " is not handled");
    }
}

// reached node i (Source's ArriveAtNode): OnPass, New Train Speed, Disable Train, OnNextPoint
function arrive(w, i, spawn = false) {
    const g = w.g, nd = g.nodes[i], ne = nodeEnt(g, i);
    if (DEBUG) log("#" + w.id + " passes " + nd.name);
    if (nd.disableTrain) w.flags |= NOCONTROL;
    if ((w.flags & NOCONTROL) && nd.speed) { if (w.vt === 0) setSpeed(w, nd.speed); }
    w.departSpeed = w.speed;
    fireList(nd.out && nd.out.OnPass, w, w.ent, ne, spawn);
    if (!spawn) trainOut(w, "OnNextPoint", ne);
}

// ----- mover lifecycle -------------------------------------------------------
function adopt() {
    let found = 0;
    for (const g of MOVER.groups) for (const name of g.names) {
        let ents;
        try { ents = Entities.FindByName(name); } catch (e) { continue; }
        for (const ent of ents) {
            if (!ent || !ent.IsValid()) continue;
            const id = nextId++;
            const live = name + "_live" + id;
            try { ent.SetEntityName(live); } catch (e) { /* checked below */ }
            let renamed = false;
            try { renamed = ent.GetEntityName() === live; } catch (e) { renamed = false; }
            if (!renamed) {
                // without the rename every poll would find this mover again and restart it: remove it instead
                warn("could not rename " + name + "; mover removed");
                try { ent.Remove(); } catch (e) { /* gone */ }
                continue;
            }
            if (!walls.length) lastTime = Instance.GetGameTime();
            const t = g.train[name] || {};
            const pieces = g.ready[name].pieces;
            const sp = t.speed ?? 0;
            const mx = t.maxSpeed > 0 ? t.maxSpeed : (sp !== 0 ? Math.abs(sp) : DEFAULT_MAX);
            const w = { ent, base: name, g, id, pieces, sloped: g.ready[name].sloped, box: wallBox(pieces), s: 0, dir: 1, speed: Math.abs(sp), desired: Math.abs(sp), oldSpeed: 0,
                maxSpeed: mx, fwdMod: 1, accel: false, blend: null, flags: t.spawnflags || 0, vt: t.velocityType || 0, accelRate: t.accel || 0,
                decelRate: t.decel || 0, dmg: t.dmg || 0, out: t.out || {}, pos: posAt(g, 0), vel: ZERO, carried: new Set(), next: null, dest: null,
                departSpeed: Math.abs(sp), dead: false, teleported: false };
            if (sp < 0) w.dir = -1;
            try { ent.Teleport({ position: w.pos, velocity: ZERO }); } catch (e) { try { ent.Remove(); } catch (e2) { /* gone */ } continue; }
            walls.push(w);
            arrive(w, 0, true);                             // Source's Find(): the start node's OnPass
            w.next = nextNode(g, w.s, w.dir);
            planBlend(w);
            found++;
            if (DEBUG) log("adopted " + name + " as #" + id + " speed " + w.speed + " max " + w.maxSpeed);
        }
    }
    if (found) wake();
    return found;
}

// Take a mover's speed back off the players it was carrying when it stops, slows, turns a corner or reverses (a pusher moves a
// player; it doesn't throw him). oldVel: the mover's velocity they were carried at; newVel: its velocity now.
function uncarry(w, oldVel, newVel) {
    const os = len(oldVel);
    if (!w.carried.size || os < 1e-6) { w.carried.clear(); return; }
    const od = scale(oldVel, 1 / os);
    const keep = Math.max(0, dot(newVel, od));      // what the mover still moves along the old direction
    for (const pw of w.carried) {
        try {
            if (!pw.IsValid() || !pw.IsAlive()) continue;
            const pv = pw.GetAbsVelocity();
            const along = dot(pv, od);
            if (along > keep) {
                const k = Math.min(along - keep, os - keep);
                if (k > 0) pw.Teleport({ velocity: v(pv.x - od.x * k, pv.y - od.y * k, pv.z - od.z * k) });
            }
        } catch (e) { /* player gone */ }
    }
    w.carried.clear();
}

function removeWall(w) {
    uncarry(w, w.vel, ZERO);
    try { if (w.ent.IsValid()) w.ent.Remove(); } catch (e) { /* already gone */ }
    for (const k of prevRel.keys()) if (k.endsWith(":" + w.id)) prevRel.delete(k);
}

// kill: every mover matching one of the patterns (all of them with no patterns), and template copies not adopted yet
function killMatching(patterns) {
    const hit = (n) => !patterns || patterns.some((p) => nameMatches(p, n));
    const keep = [];
    for (const w of walls) { if (hit(w.base)) removeWall(w); else keep.push(w); }
    walls = keep;
    if (!walls.length) prevRel.clear();
    for (const g of MOVER.groups) for (const name of g.names) {
        if (!hit(name)) continue;
        try { for (const e of Entities.FindByName(name)) if (e && e.IsValid()) e.Remove(); } catch (e) { /* ignore */ }
    }
}

function forgetSlot(slot) {
    for (const k of prevRel.keys()) if (k.startsWith(slot + ":")) prevRel.delete(k);
    jumpHeld.delete(slot);
    slopeGround.delete(slot);
}

// ----- collision ------------------------------------------------------------
// Player box in the mover's frame: x/y in [-16, 16], z in [0, h] around rel (the player origin relative to the mover origin).
// Pieces are axis-aligned boxes { mins: [x,y,z], maxs: [x,y,z] } relative to the mover origin (the movers never turn).
function overlaps(rel, h, p) {
    return rel.x + HULL_HALF > p.mins[0] && rel.x - HULL_HALF < p.maxs[0]
        && rel.y + HULL_HALF > p.mins[1] && rel.y - HULL_HALF < p.maxs[1]
        && rel.z + h > p.mins[2] && rel.z < p.maxs[2];
}

function hullLo(r, a) { return a === 2 ? r.z : r[AX[a]] - HULL_HALF; }
function hullHi(r, a, h) { return a === 2 ? r.z + h : r[AX[a]] + HULL_HALF; }

// The player went through piece p in one tick (a hitch, or a fast mover: it moves up to MAX_DT * speed, more than a thin piece plus
// the hull) without overlapping it at either end: a swept-box test of the relative motion prev -> rel. Returns { axis, side } with
// side +1 when he came from the max face, -1 from the min face; null when the sweep misses.
function crossed(rel, prev, h, p) {
    if (!prev) return null;
    let tIn = -Infinity, tOut = Infinity, axis = -1, side = 0;
    for (let a = 0; a < 3; a++) {
        const p0 = hullLo(prev, a), p1 = hullHi(prev, a, h), d = hullLo(rel, a) - p0;
        if (Math.abs(d) < 1e-9) {
            if (p1 <= p.mins[a] || p0 >= p.maxs[a]) return null;
            continue;
        }
        let t0 = (p.mins[a] - p1) / d, t1 = (p.maxs[a] - p0) / d, s = d > 0 ? -1 : 1;
        if (t0 > t1) { const tt = t0; t0 = t1; t1 = tt; }
        if (t0 > tIn) { tIn = t0; axis = a; side = s; }
        tOut = Math.min(tOut, t1);
    }
    if (axis < 0 || tIn > tOut || tIn < 0 || tIn > 1) return null;
    return { axis, side };
}

// The move that takes the player box out of piece p, through the face he entered by: of the axes that kept them apart last tick,
// the one whose gap closed last (swept-box entry time). With no such axis (he was inside already: spawned or teleported there),
// the shortest way out.
function resolve(rel, prev, h, p) {
    const lo = [rel.x - HULL_HALF, rel.y - HULL_HALF, rel.z], hi = [rel.x + HULL_HALF, rel.y + HULL_HALF, rel.z + h];
    let best = null;
    if (prev) {
        const ph = prev.h || h;
        const plo = [prev.x - HULL_HALF, prev.y - HULL_HALF, prev.z], phi = [prev.x + HULL_HALF, prev.y + HULL_HALF, prev.z + ph];
        for (let a = 0; a < 3; a++) {
            let t, d;
            if (plo[a] >= p.maxs[a] - 1e-3) {             // came through the max face
                const m = plo[a] - lo[a];
                t = m > 1e-6 ? (plo[a] - p.maxs[a]) / m : 0; d = p.maxs[a] - lo[a] + SKIN;
            } else if (phi[a] <= p.mins[a] + 1e-3) {      // came through the min face
                const m = hi[a] - phi[a];
                t = m > 1e-6 ? (p.mins[a] - phi[a]) / m : 0; d = p.mins[a] - hi[a] - SKIN;
            } else continue;
            if (!best || t > best.t) best = { axis: a, d, t };
        }
        if (best) return best;
    }
    for (let a = 0; a < 3; a++) {
        const up = p.maxs[a] - lo[a] + SKIN, dn = p.mins[a] - hi[a] - SKIN;
        if (!best || up < Math.abs(best.d)) best = { axis: a, d: up, t: -1 };
        if (-dn < Math.abs(best.d)) best = { axis: a, d: dn, t: -1 };
    }
    return best;
}

function onGround(pawn) { try { return !!pawn.GetGroundEntity(); } catch (e) { return false; } }

// would his box be inside the world at pos?
function inWorld(pawn, pos, h) {
    if (!CHECK_WORLD) return false;
    let blocked = false;
    try {
        const tr = Instance.TracePlayer({ start: pos, player: pawn });
        blocked = !!(tr && tr.startedInSolid);
        if (blocked && tr.hitEntity && tr.hitEntity instanceof CSPlayerPawn) {
            // another player is in the way: the engine sorts players out; only the world may stop the push
            const tb = Instance.TraceBox({ mins: v(-HULL_HALF, -HULL_HALF, 0), maxs: v(HULL_HALF, HULL_HALF, h), start: pos, end: pos,
                ignorePlayers: true, ignoreEntity: pawn });
            blocked = !!(tb && tb.startedInSolid);
        }
    } catch (e) { blocked = false; /* no trace: push anyway */ }
    return blocked;
}

// a fresh press of JUMP, polled (the engine never lets him jump off a never-solid piece himself)
function pollJump(pawn, slot) {
    let down = false;
    try { down = pawn.IsInputPressed(CSInputs.JUMP); } catch (e) { down = false; }
    const edge = down && !jumpHeld.get(slot);
    jumpHeld.set(slot, down);
    return edge;
}

// ----- collision with sloped pieces -----------------------------------------
// Same idea as for boxes (last tick's place relative to the mover -> this tick's, find the face he came through), with planes of any
// direction. What differs is the response: he is moved out along the face's own normal and his velocity is clipped to the face in the
// mover's frame, as Source clips a player running into a slope. So a ramp driven into a standing player sends him up it and off the top.
const LEAD = 1;                   // u/s a face must be driven at him to count as leading
const JERK = 40;                  // u/s: a mover that starts into the player standing on it faster than this throws him; less carries him
const OFF_FLOOR = 2.2;            // the engine takes a player this close above the floor (2 u) as standing on it
const STEEP_CLIMB = 4;            // u: a blunt toe under a steep ramp that can't throw him this high is a wall
const SEAM = 2;                   // a rise this small at a joint between pieces is no edge at all

function insidePiece(r, h, p) {
    if (!overlaps(r, h, p)) return false;
    for (const pl of p.planes) if (gap(pl, r, h) >= 0) return false;
    return true;
}

// Did he meet piece p between prev and rel (inside it now, or passed through it)? { p, t, pl }: when (0..1), and the plane he came
// through, the last one he crossed on the way in. At a ramp's toe the slope and the upright bevel in front are crossed at the same
// instant; the tie goes to the real face, the one that looks up. pl null: he was inside already (spawned there), no way in is known.
function contact(rel, prev, h, p) {
    const q = prev || rel, ph = (prev && prev.h) || h, H = HULL_HALF;
    if (Math.max(rel.x, q.x) + H <= p.mins[0] || Math.min(rel.x, q.x) - H >= p.maxs[0] || Math.max(rel.y, q.y) + H <= p.mins[1]
        || Math.min(rel.y, q.y) - H >= p.maxs[1] || Math.max(rel.z + h, q.z + ph) <= p.mins[2] || Math.min(rel.z, q.z) >= p.maxs[2]) return null;
    let tIn = -1, tOut = 2, best = null, bestRank = -1;
    for (const pl of p.planes) {
        const g1 = gap(pl, rel, h);
        if (!prev) { if (g1 >= 0) return null; continue; }
        const g0 = gap(pl, prev, ph);
        if (g1 >= 0) {
            if (g0 >= 0) return null;
            tOut = Math.min(tOut, g0 / (g0 - g1));
        } else if (g0 >= -1e-3) {
            const t = g0 <= 0 ? 0 : g0 / (g0 - g1), tie = Math.min(0.05, 2e-3 / Math.max(g0 - g1, 1e-6));
            const rank = (pl.face ? 2 : 0) + (pl.n.z > 0 ? pl.n.z : 0);
            if (!best || t > tIn + tie || (t >= tIn - tie && rank > bestRank)) { best = pl; bestRank = rank; }
            tIn = Math.max(tIn, t);
        }
    }
    if (best) return tIn <= tOut ? { p, t: tIn, pl: best } : null;
    return tOut > 1 ? { p, t: 0, pl: null } : null;           // no way in and one way out: he's leaving it by himself
}

// inside with no history: the plane that takes the least push, real faces first (never down into the floor he stands on)
function nearestPlane(rel, h, p, floor) {
    let best = null, cost = Infinity;
    for (const pl of p.planes) {
        if (floor && pl.n.z < -0.1) continue;
        const c = -gap(pl, rel, h) * (pl.face ? 1 : 1.5) + (pl.face ? 0 : 1);
        if (c < cost) { cost = c; best = pl; }
    }
    return best || p.planes[0];
}

// where the upright line through the player leaves the top of the grown piece: { z, pl }, null when it misses
function topOf(r, h, p) {
    let hi = Infinity, lo = -Infinity, pl = null;
    for (const q of p.planes) {
        const c = reach(q, h) - q.n.x * r.x - q.n.y * r.y;
        if (q.n.z > 1e-6) { const z = c / q.n.z; if (z < hi) { hi = z; pl = q; } }
        else if (q.n.z < -1e-6) lo = Math.max(lo, c / q.n.z);
        else if (c <= 0) return null;
    }
    return pl && lo < hi ? { z: hi, pl } : null;
}

// the first clear height straight up from r, out of piece p and whatever of the mover is on top of it: { z, pl } or null (over `most`)
function climb(w, r, h, p, skip, most) {
    let q = p;
    for (let k = 0; k < 8; k++) {
        const t = topOf(r, h, q);
        if (!t || t.z + SKIN - r.z > most) return null;
        const up = v(r.x, r.y, t.z + SKIN);
        q = w.pieces.find((o) => !skip.has(o) && insidePiece(up, h, o));
        if (!q) return { z: up.z, pl: t.pl };
    }
    return null;
}

// the mover's surface under his feet, no further down than `drop`: { z, pl } (z: his origin standing on it)
function surface(w, r, h, skip, drop) {
    let best = null;
    for (const p of w.pieces) {
        if (skip.has(p) || r.x + HULL_HALF <= p.mins[0] || r.x - HULL_HALF >= p.maxs[0] || r.y + HULL_HALF <= p.mins[1]
            || r.y - HULL_HALF >= p.maxs[1] || p.mins[2] > r.z || p.maxs[2] + SKIN < r.z - drop) continue;
        const t = topOf(r, h, p);
        if (t && t.z <= r.z + 0.01 && t.z + SKIN >= r.z - drop && (!best || t.z > best.z - SKIN)) best = { z: t.z + SKIN, pl: t.pl };
    }
    return best;
}

// the smallest change to a that puts it on the outer side of every plane { n, b } (n.a >= b). One plane: a straight clip. Two or more
// (the bottom of a V hole, a slope over the floor): Hildreth's method, which finds the exact nearest point and never undoes one plane
// to satisfy another for good.
function outOf(a, cons) {
    let x = v(a.x, a.y, a.z);
    const lam = cons.map(() => 0);
    for (let it = 0; it < 300; it++) {
        let most = 0;
        for (let i = 0; i < cons.length; i++) {
            const c = cons[i], d = Math.max(-lam[i], c.b - dot(c.n, x));
            if (d === 0) continue;
            lam[i] += d;
            x = v(x.x + c.n.x * d, x.y + c.n.y * d, x.z + c.n.z * d);
            most = Math.max(most, Math.abs(d));
        }
        if (cons.length < 2 || most < 1e-4) break;
    }
    return x;
}

// from `from` along dir until every contact is behind him and nothing of the mover overlaps him; null when that never happens
function slideOut(w, from, h, cons, dir, skip) {
    let k = 0;
    for (const c of cons) { const nd = dot(c.n, dir), need = c.b - dot(c.n, from); if (need > 0 && nd > 0.05) k = Math.max(k, need / nd); }
    for (let i = 0; i < 12; i++) {
        const x = v(from.x + dir.x * k, from.y + dir.y * k, from.z + dir.z * k);
        const p = w.pieces.find((o) => !skip.has(o) && insidePiece(x, h, o));
        if (!p) return x;
        let out = Infinity;
        for (const pl of p.planes) { const nd = dot(pl.n, dir); if (nd > 1e-3) out = Math.min(out, (SKIN - gap(pl, x, h)) / nd); }
        if (!(out < 4096)) return null;
        k += out;
    }
    return null;
}

// can he be put at x (relative to the mover)? Not into the world; a long push is looked at every 24 u too, so it can't jump a thin wall
function canGo(pawn, w, h, from, x) {
    const at = v(x.x + w.pos.x, x.y + w.pos.y, x.z + w.pos.z);
    if (inWorld(pawn, at, h)) return false;
    const n = Math.ceil(len(sub(x, from)) / 24);
    for (let i = 1; i < n; i++) {
        const f = i / n;
        if (inWorld(pawn, v(at.x + (from.x - x.x) * f, at.y + (from.y - x.y) * f, at.z + (from.z - x.z) * f), h)) return false;
    }
    return true;
}

// Source's ground movement (friction, then acceleration toward the pressed keys) in the mover's frame, on the slope n: like the engine's it
// works on the level part of the velocity, and the slope decides how fast that takes him up or down
function walkOn(pawn, vel, W, n, h, dt) {
    let x = vel.x - W.x, y = vel.y - W.y;
    const sp = Math.hypot(x, y);
    if (sp > 0) { const k = Math.max(0, sp - FRICTION * Math.max(sp, STOP_SPEED) * dt) / sp; x *= k; y *= k; }
    const on = (key) => { try { return pawn.IsInputPressed(key) ? 1 : 0; } catch (e) { return 0; } };
    const f = on(CSInputs.FORWARD) - on(CSInputs.BACK), l = on(CSInputs.LEFT) - on(CSInputs.RIGHT);
    if (f || l) {
        const a = pawn.GetEyeAngles().yaw * Math.PI / 180, c = Math.cos(a), s = Math.sin(a), m = Math.hypot(f, l);
        const wx = (c * f - s * l) / m, wy = (s * f + c * l) / m;
        const top = WALK_SPEED * (h < HULL_STAND ? DUCK_KEY : on(CSInputs.WALK) ? WALK_KEY : 1), add = top - (x * wx + y * wy);
        if (add > 0) { const k = Math.min(add, ACCELERATE * top * dt); x += wx * k; y += wy * k; }
    }
    return v(W.x + x, W.y + y, W.z - (n.x * x + n.y * y) / n.z);
}

// One player against one mover with sloped pieces. Returns his new place relative to it (x), his new velocity (null: untouched) and:
// pushed (a face is being driven into him), stuck (no free spot: leave him), ride (he stands on it), on / pass (for next tick).
function collideSloped(pawn, slot, w, rel, prev, h, v0, dt, jumpEdge) {
    const W = w.vel, hw = Math.hypot(W.x, W.y);
    const skip = new Set(), passing = prev && prev.pass ? prev.pass : null;
    const wasOn = slopeGround.get(slot), was = wasOn && wasOn.id === w.id ? wasOn : null, touching = !!(prev && prev.on);
    let floor = null;                                                    // on the engine's ground? asked only when it matters
    const grounded = () => (floor === null ? (floor = onGround(pawn)) : floor);
    let vel = v(v0.x, v0.y, v0.z), riding = !!was, kick = touching && prev.kick;      // kick: this hit has had its LAUNCH
    if (was) {
        // he goes along with the mover's changes of speed, unless it starts into him: then he is hit like anyone else
        const dW = sub(W, was.vel);
        if (dot(dW, was.n) > JERK) riding = kick = false; else vel = v(vel.x + dW.x, vel.y + dW.y, vel.z + dW.z);
    }
    const entry = vel;
    const leads = (n) => W.x * n.x + W.y * n.y > LEAD * Math.max(0.05, Math.hypot(n.x, n.y));
    // how fast he goes up slope n once clipped to it, and the velocity he then has
    const onto = (n) => {
        const a = outOf(vel, [{ n, b: dot(n, W) }]), nh = Math.hypot(n.x, n.y);
        return { a, up: nh > 1e-3 ? -((a.x - W.x) * n.x + (a.y - W.y) * n.y) / nh * Math.hypot(1, nh / n.z) : 0 };
    };

    // ---- where he has to go: out of every face he came through
    let base = v(rel.x, rel.y, rel.z), x = base, clear = false, stand = riding, hitUp = false, low = false;
    let path = prev;                                                     // where the way he took this tick is measured from
    const cons = [];                                                     // { n, b, lead, pl }: outside means n.x >= b
    for (let pass = 0; pass < 10; pass++) {
        let hit = null;
        for (const p of w.pieces) {
            if (skip.has(p)) continue;
            const c = contact(x, path, h, p);
            if (!c) continue;
            // stood up inside the never-solid mover (see the box case): let it pass him
            if ((passing && passing.includes(p)) || (prev && (prev.h || h) < h && insidePiece(x, h, p) && !insidePiece(x, prev.h, p))) { skip.add(p); continue; }
            if (!hit || c.t < hit.t - 1e-6 || (c.t < hit.t + 1e-6 && c.pl && hit.pl && c.pl.n.z > hit.pl.n.z)) hit = c;
        }
        if (!hit) { clear = true; break; }
        let pl = hit.pl || nearestPlane(x, h, hit.p, grounded()), step = false;
        if (hit.pl && path && pl.n.z < 0.2 && pl.n.z > WALKABLE - 1.4) {
            // An upright edge in front of a surface he could be on: a ramp's blunt toe, the joint between two pieces, a ledge. Judged where
            // he met it, not where the tick ended: a 1500 u/s ramp has gone 23 u further by then.
            const l = Math.hypot(pl.n.x, pl.n.y) || 1, at = v(path.x + (x.x - path.x) * hit.t - pl.n.x / l * 0.05,
                path.y + (x.y - path.y) * hit.t - pl.n.y / l * 0.05, path.z + (x.z - path.z) * hit.t);
            const c = climb(w, at, h, hit.p, skip, STEP_HEIGHT + 2 * SKIN);
            if (c && c.pl.n.z > 0.2) {
                const rise = c.z - at.z, ramp = leads(c.pl.n), own = riding ? sub(entry, W) : v0;
                // (a slow ramp too steep to stand on would only drop him back in front of its toe: there the toe is a wall, and pushes)
                const steep = c.pl.n.z < WALKABLE && onto(c.pl.n).up ** 2 / (2 * GRAVITY) < STEEP_CLIMB;
                if ((ramp && !steep && leads(pl.n)) || (rise <= SEAM + SKIN && (ramp || touching || riding))) pl = c.pl;
                else if (c.pl.n.z >= WALKABLE && dot(own, pl.n) < -1 && dot(sub(entry, W), pl.n) < 0 && (riding || touching || grounded())) { pl = c.pl; step = true; }
                if (pl === c.pl) path = { x: at.x, y: at.y, z: c.z, h };      // over the edge there, then on: the straight way would cut its corner
            }
        }
        const n = pl.n, b = reach(pl, h) + SKIN, need = b - dot(n, x), lead = leads(n);
        if (n.z > 0.2) {
            hitUp = true;
            const { a: after, up: uphill } = onto(n);
            // Ground or not, by Source's rules: level enough, and he isn't being thrown up it. A ramp driven into him is ground only once
            // the climb it gave him is spent; then he rides it instead of sliding back to its toe to be hit again.
            if (n.z >= WALKABLE && (riding || step || (after.z - W.z <= LEAVE_GROUND && (!lead || uphill <= 5)))) stand = true;
            // Straight up onto it when he stands on it. And when the engine would put him straight back on the floor (it does within 2 u of
            // it, below 140 u/s up), part of the way up, enough to get clear: pushed along the normal alone, a slow ramp would shovel him
            // along at its toe for ever and he'd never get on it.
            if (need > 0 && stand && n.z >= WALKABLE) base = v(base.x, base.y, base.z + need / n.z);
            else if (need > 0 && need * n.z < OFF_FLOOR && after.z < LEAVE_GROUND && grounded())
                base = v(base.x, base.y, base.z + Math.min(need / n.z, (OFF_FLOOR - need * n.z) / Math.max(1e-6, 1 - n.z * n.z)));
        }
        if (cons.some((c) => c.pl === pl)) {
            // that face is behind him already and he still touches the piece (a lip sticking out past its slope): over the top of it
            const c = climb(w, x, h, hit.p, skip, STEP_HEIGHT + 2 * SKIN);
            if (!c) break;
            base = v(base.x, base.y, base.z + c.z - x.z);
        } else {
            if (n.z < 0 && !low && (stand || grounded())) { low = true; cons.push({ n: AXES[2], b: base.z, lead: false, pl: null }); }   // not down into the floor
            cons.push({ n, b, lead, pl });
        }
        for (const c of cons) if (!c.pl) c.b = Math.max(c.b, base.z);
        x = outOf(base, cons);
    }
    const hits = cons.filter((c) => c.pl), leading = hits.filter((c) => c.lead), pushed = leading.length > 0;
    const still = () => { const l = [...skip].filter((p) => insidePiece(x, h, p)); return l.length ? l : null; };
    const lost = () => { slopeGround.delete(slot); return { x: rel, vel: null, pushed, stuck: true, ride: false, on: false, pass: null }; };

    // ---- standing on it: hold him to the surface over a crest and down the far side, as the engine does on world ground
    let under = null;
    if (stand && clear) {
        under = surface(w, x, h, skip, riding ? STEP_HEIGHT : 2);
        if (under && (under.pl.n.z < WALKABLE || (under.z < x.z - 0.05 && grounded()))) under = null;      // the floor has him, or too steep
        if (under) {
            const down = v(x.x, x.y, under.z);                            // (and never left to sink into the skin: that would show as a tremble)
            if (w.pieces.some((p) => !skip.has(p) && insidePiece(down, h, p)) || inWorld(pawn, v(down.x + w.pos.x, down.y + w.pos.y, down.z + w.pos.z), h)) under = null;
            else x = down;
        }
    }
    if (!hits.length && !under) {
        if (was) slopeGround.delete(slot);
        const on = touching && !!surface(w, rel, h, skip, SEAM);
        return { x: rel, vel: riding && was ? vel : null, pushed: false, stuck: false, ride: false, on, kick, pass: still() };
    }

    // ---- can he go there? otherwise straight up the slope, along with the mover, or level away from the face
    const cl = cons.map((c) => ({ n: c.n, b: c.pl ? dot(c.n, W) : 0 }));      // the faces' own speeds; the floor's is 0
    const over = leading.find((c) => c.n.z < -0.1);                       // a leading face that leans over him
    const go = (to) => to && canGo(pawn, w, h, rel, to);
    let how = "";
    if (over && low) {                                                    // on the floor: pushed along, never down into it
        const to = slideOut(w, base, h, cons, v(W.x / hw, W.y / hw, 0), skip);
        if (go(to)) { x = to; how = "along"; }
    }
    if (!how && clear && go(x)) how = "out";
    if (!how && hits.some((c) => c.n.z > 0.2)) {
        const to = slideOut(w, rel, h, cons, AXES[2], skip);
        if (go(to)) { x = to; how = "up"; }
    }
    if (!how && leading.length) {
        const to = slideOut(w, rel, h, cons, v(W.x / hw, W.y / hw, 0), skip);
        if (go(to)) { x = to; how = "along"; }
    }
    if (!how) for (const c of hits) {
        const nh = Math.hypot(c.n.x, c.n.y);
        if (nh < 0.1) continue;
        const to = slideOut(w, rel, h, cons, v(c.n.x / nh, c.n.y / nh, 0), skip);
        if (go(to)) { x = to; how = "level"; break; }
    }
    if (!how) return lost();

    // ---- and his velocity to match
    let ride = false;
    if (how === "out" && under) {
        ride = true;
        if (jumpEdge) { const o = outOf(vel, cl); vel = v(o.x, o.y, JUMP_SPEED); slopeGround.delete(slot); }
        else {
            vel = walkOn(pawn, vel, W, under.pl.n, h, dt);
            const side = cl.filter((c, i) => cons[i].pl && c.n.z <= 0.2);  // he may be walking into another face of it
            if (side.length) vel = outOf(vel, side);
            slopeGround.set(slot, { id: w.id, vel: W, n: under.pl.n });
        }
    } else {
        slopeGround.delete(slot);
        if (how === "along") {
            const d = v(W.x / hw, W.y / hw, 0), k = hw - dot(vel, d);
            if (k > 0) vel = v(vel.x + d.x * k, vel.y + d.y * k, vel.z);
            vel = v(vel.x, vel.y, Math.min(vel.z, Math.max(0, W.z)));
        } else {
            const before = vel;
            vel = outOf(vel, cl);
            // still within the engine's reach of the floor: it will take the upward half of a launch away again before he moves, and keep
            // the forward half, which spoils it. He keeps his own speed until the ramp has him clear of the floor, then gets all of it.
            if (how === "out" && Math.abs(before.z) < 1 && hits.every((c) => c.lead && c.n.z > 0.2) && vel.z < LEAVE_GROUND && x.z - rel.z < 2 && grounded()) vel = before;
            if (how === "up") for (const c of leading) {
                // the world is in front of him: nothing into it, and up as fast as the slope comes
                const nh = Math.hypot(c.n.x, c.n.y), into = c.n.z > 0.2 ? Math.max(0, (vel.x * c.n.x + vel.y * c.n.y) / nh) : 0;
                if (!(c.n.z > 0.2)) continue;
                vel = v(vel.x - c.n.x / nh * into, vel.y - c.n.y / nh * into, vel.z);
                vel.z = Math.max(vel.z, (dot(W, c.n) - vel.x * c.n.x - vel.y * c.n.y) / c.n.z);
            }
            if (how === "level") for (const c of hits) {
                const nh = Math.hypot(c.n.x, c.n.y);
                if (nh < 0.1) continue;
                vel.z = c.n.z < 0 ? Math.min(vel.z, Math.max(0, W.z)) : Math.max(vel.z, Math.min(0, W.z));
                const k = (dot(W, c.n) - dot(vel, c.n)) / nh;
                if (k > 0) vel = v(vel.x + c.n.x / nh * k, vel.y + c.n.y / nh * k, vel.z);
            }
            // LAUNCH: once per hit, and never more than the ramp's own share of it, or a long ramp would be a growing trampoline
            const ramp = leading.find((c) => c.n.z > 0.2);
            if (ramp && !kick && vel !== before) {
                kick = true;
                if (LAUNCH > 1) vel.z += (LAUNCH - 1) * Math.max(0, Math.min(vel.z - before.z, how === "up" ? dot(W, ramp.n) / ramp.n.z : dot(W, ramp.n) * ramp.n.z));
            }
        }
        // A pusher moves a player, it doesn't throw him: what an upright or overhanging face gave him is taken back when the mover stops
        // or turns (uncarry). What a slope gave him is his: he flies on.
        if (leading.length && (how === "along" || !leading.some((c) => c.n.z >= 0.1))) w.carried.add(pawn);
    }
    return { x, vel, pushed, stuck: false, ride, on: hitUp || !!under || (touching && !!surface(w, x, h, skip, SEAM)), kick, pass: still() };
}

function collidePlayer(pawn, slot, dt) {
    const org = pawn.GetAbsOrigin();
    let pos = v(org.x, org.y, org.z);
    let vel0 = null, vel = null;          // read lazily: most players never come near a mover
    const h = (pawn.IsDucked() || pawn.IsDucking()) ? HULL_DUCK : HULL_STAND;
    let changed = false, standing = null;
    let ride = false, stuck = false, checked = null;      // sloped movers: standing on one, no free spot, the spot already tested
    let near = false, edge = false;                       // near a sloped mover: JUMP is polled every tick, so holding it doesn't hop again
    const pushers = [];
    for (const w of walls) {
        const key = slot + ":" + w.id;
        const rel = v(pos.x - w.pos.x, pos.y - w.pos.y, pos.z - w.pos.z);
        const wspeed = len(w.vel);
        // broad phase on the mover's overall box, padded by a tick of the fastest relative motion so real history exists at contact
        const M = 2 + (wspeed + 320) * Math.max(dt, 1 / 64);
        const b = w.box;
        if (!b || rel.x + HULL_HALF <= b.mins[0] - M || rel.x - HULL_HALF >= b.maxs[0] + M
            || rel.y + HULL_HALF <= b.mins[1] - M || rel.y - HULL_HALF >= b.maxs[1] + M
            || rel.z + h <= b.mins[2] - M || rel.z >= b.maxs[2] + M) {
            prevRel.delete(key);
            if (w.sloped && slopeGround.get(slot)?.id === w.id) slopeGround.delete(slot);
            continue;
        }
        if (!vel0) vel0 = pawn.GetAbsVelocity();
        let prev = prevRel.get(key);
        const jump = 64 + (wspeed + 320) * dt;
        if (!prev) {
            // first tick near this mover: where the player was relative to it a tick ago, from both velocities
            const edt = dt > 1e-4 ? dt : 1 / 64;
            prev = w.teleported ? null : { x: rel.x - (vel0.x - w.vel.x) * edt, y: rel.y - (vel0.y - w.vel.y) * edt, z: rel.z - (vel0.z - w.vel.z) * edt, h };
        } else if (Math.abs(prev.x - rel.x) > jump || Math.abs(prev.y - rel.y) > jump || Math.abs(prev.z - rel.z) > jump) {
            prev = null;                  // teleported (a trigger_teleport, or the mover TeleportToPathTrack'd): no history to go by
        }
        if (w.sloped) {
            if (!near) { near = true; edge = pollJump(pawn, slot); }
            const r = collideSloped(pawn, slot, w, rel, prev, h, vel || vel0, dt, edge);
            prevRel.set(key, { x: r.x.x, y: r.x.y, z: r.x.z, h, pass: r.pass, on: r.on, kick: r.kick });
            if (r.pushed) pushers.push(w);
            if (r.stuck) { stuck = true; break; }
            if (r.ride) ride = true;
            if (!r.vel) continue;
            vel = r.vel; changed = true;
            pos = checked = v(r.x.x + w.pos.x, r.x.y + w.pos.y, r.x.z + w.pos.z);
            continue;
        }
        const skip = new Set();
        const passing = prev && prev.pass ? prev.pass : null;
        let pushed = false;
        for (let pass = 0; pass < 4; pass++) {
            let hit = null, cross = null;
            for (const p of w.pieces) {
                if (skip.has(p)) continue;
                if (overlaps(rel, h, p)) {
                    // standing up inside the never-solid mover (unducked in a crouch hole) is not a collision: CS:GO would have kept
                    // him ducked; let the mover pass him (kept up while he overlaps that piece)
                    if ((passing && passing.includes(p)) || (prev && (prev.h || h) < h && !overlaps(rel, prev.h, p))) { skip.add(p); continue; }
                    hit = p; break;
                }
                cross = crossed(rel, prev, h, p);
                if (cross) { hit = p; break; }
            }
            if (!hit) break;
            let r;
            if (cross) {
                const a = cross.axis;
                r = { axis: a, d: cross.side > 0 ? hit.maxs[a] - hullLo(rel, a) + SKIN : hit.mins[a] - hullHi(rel, a, h) - SKIN, t: 1 };
            } else r = resolve(rel, prev, h, hit);
            if (!vel) vel = v(vel0.x, vel0.y, vel0.z);
            const ax = AX[r.axis];
            // step up onto a low ledge when the player walks into it, as CS:GO's StepMove did on a train
            if (r.axis !== 2 && Math.sign(vel0[ax] - w.vel[ax]) === -Math.sign(r.d) && Math.abs(vel0[ax]) > 1 && onGround(pawn)) {
                const rise = hit.maxs[2] - rel.z;
                const up = v(rel.x, rel.y, hit.maxs[2] + SKIN);
                if (rise > 0 && rise <= STEP_HEIGHT && !w.pieces.some((q) => overlaps(up, h, q))) {
                    rel.z = up.z;
                    standing = w;
                    changed = true;
                    continue;
                }
            }
            rel[ax] += r.d;
            // stop the player's motion into the face; on the faces the mover drives, carry him at its speed
            const wv = w.vel[ax];
            if (r.d > 0 && vel[ax] < wv) vel[ax] = wv;
            if (r.d < 0 && vel[ax] > wv) vel[ax] = wv;
            if (r.axis !== 2 && Math.abs(wv) > 1e-6 && Math.sign(r.d) === Math.sign(wv)) { w.carried.add(pawn); pushed = true; }
            if (r.axis === 2 && r.d > 0) standing = w;      // landed on a piece (a sill)
            changed = true;
        }
        if (pushed) pushers.push(w);
        const still = [...skip].filter((p) => overlaps(rel, h, p));
        prevRel.set(key, { x: rel.x, y: rel.y, z: rel.z, h, pass: still.length ? still : null });
        pos = v(rel.x + w.pos.x, rel.y + w.pos.y, rel.z + w.pos.z);
    }
    // jump edge, polled (a sill is never-solid, so the engine never lets him jump off it himself)
    let jumpEdge = false;
    if (ride) standing = null;                              // a sloped mover has set his velocity already
    else if (standing) jumpEdge = near ? edge : pollJump(pawn, slot);
    else if (!near && jumpHeld.has(slot)) jumpHeld.delete(slot);
    if (!changed && !stuck) return;
    if (standing && !stuck) {
        // stand on the piece and ride the mover, as on CS:GO ground; jump off it on a fresh press
        vel.x = standing.vel.x; vel.y = standing.vel.y;
        vel.z = jumpEdge ? JUMP_SPEED : Math.max(0, standing.vel.z);
    }
    if (stuck || (pos !== checked && inWorld(pawn, pos, h))) {
        warn("push into the world skipped at " + Math.round(pos.x) + " " + Math.round(pos.y) + " " + Math.round(pos.z));
        // leave the player where he is, inside the never-solid mover, until it has passed him
        for (const w of walls) { prevRel.delete(slot + ":" + w.id); w.carried.delete(pawn); }
        slopeGround.delete(slot);
        blockedBy(pawn, org, pushers);
        return;
    }
    const far = Math.hypot(pos.x - org.x, pos.y - org.y, pos.z - org.z) > TELEPORT_OVER;
    if (far) pawn.Teleport({ position: pos, velocity: vel });
    else pawn.Move({ position: pos, velocity: vel });
}

// Source's func_tracktrain Blocked(): with Block Damage (dmg) > 0 the blocker is shoved away from the train at dmg u/s and takes dmg
// crush damage (every tick he blocks it, as in Source); with 0 nothing happens.
function blockedBy(pawn, org, pushers) {
    for (const w of pushers) {
        if (!(w.dmg > 0)) continue;
        try {
            const c = w.box ? v(w.pos.x + (w.box.mins[0] + w.box.maxs[0]) / 2, w.pos.y + (w.box.mins[1] + w.box.maxs[1]) / 2, w.pos.z + (w.box.mins[2] + w.box.maxs[2]) / 2) : w.pos;
            const d = v(org.x - c.x, org.y - c.y, org.z + HULL_STAND / 2 - c.z), l = len(d) || 1;
            pawn.Teleport({ velocity: scale(d, w.dmg / l) });
            pawn.TakeDamage({ damage: w.dmg, damageTypes: CSDamageTypes.CRUSH, inflictor: w.ent, attacker: w.ent });
        } catch (e) { /* player gone */ }
        return;
    }
}

// ----- think ----------------------------------------------------------------
function wake() {
    // think this tick (an idle think may be up to IDLE_POLL away); SetNextThink replaces the pending time
    Instance.SetNextThink(Instance.GetGameTime());
}

// move one mover by dt: speed (accel / path blend), travel with dead ends, destinations and the kill point, then node arrivals
function moveWall(w, dt) {
    const g = w.g;
    // speed
    if (w.accel && w.speed !== w.desired) {
        const rate = w.desired > w.speed ? w.accelRate : w.decelRate;
        w.speed = rate > 0 ? (w.desired > w.speed ? Math.min(w.desired, w.speed + rate * dt) : Math.max(w.desired, w.speed - rate * dt)) : w.desired;
    }
    if (w.blend) {
        const f = clamp((w.s - w.blend.s0) / (w.blend.s1 - w.blend.s0 || 1), 0, 1), e = w.blend.ease ? f * f * (3 - 2 * f) : f;
        w.speed = w.desired = w.blend.from + (w.blend.to - w.blend.from) * e;
        if (f >= 1) w.blend = null;
    }
    const vs = signedSpeed(w);
    let s = w.s + vs * dt;
    // a destination (MoveToPathNode) or the end of an open path stops the train there
    if (w.dest && (vs > 0 ? s >= w.dest.at : vs < 0 ? s <= w.dest.at : false)) {
        s = w.dest.at; const i = w.dest.i; w.dest = null; w.s = s; stop(w);
        trainOut(w, "OnArrivedAtDestinationNode", nodeEnt(g, i));
    }
    w.s = s;
    if (g.kill != null && w.dir > 0 && w.s >= g.kill) return false;
    // node arrivals, Source's look-ahead early
    for (let k = 0; k < 8 && w.next; k++) {
        const ahead = (w.next.at - w.s) * w.dir;
        if (ahead > Math.max(0, w.speed * PASS_LOOKAHEAD) + 1e-6) break;
        const i = w.next.i, dirWas = w.dir;
        const tele = g.nodes[i].teleport && w.dir > 0;
        w.next = following(g, w.next, w.dir);
        if (tele) teleportTo(w, i);       // Source: arriving at the path_track before a Teleport one jumps there (OnTeleport, no OnPass)
        else arrive(w, i);
        if (w.dir !== dirWas) w.next = nextNode(g, w.s, w.dir);
        planBlend(w);
    }
    // past the end of an open path: back on it; still heading out (no Reverse at the end node) is a dead end: stop there, and
    // Source's DeadEnd() sends that path_track InPass again (its OnPass fires again)
    if (!g.loop && (w.s > g.L || w.s < 0)) {
        const out = w.s > g.L ? 1 : -1;
        w.s = clamp(w.s, 0, g.L);
        if (w.dir === out && w.speed > 0) {
            stop(w);
            const i = out > 0 ? g.nodes.length - 1 : 0;
            fireList(g.nodes[i].out && g.nodes[i].out.OnPass, w, w.ent, nodeEnt(g, i));
        }
    }
    if (g.loop && Math.abs(w.s) > 1e6) { const base = Math.floor(w.s / g.L) * g.L; w.s -= base; if (w.next) w.next.at -= base; if (w.dest) w.dest.at -= base; }
    return !w.dead;
}

function step() {
    const now = Instance.GetGameTime();
    const dt = Math.min(MAX_DT, Math.max(0, now - lastTime));
    // dt is 0 on a second think in the same tick (woken by an input) and on a mover's first tick: nothing moves, but a mover that has
    // just appeared on top of a player still collides
    lastTime = now;
    if (now >= nextPoll) { nextPoll = now + IDLE_POLL; adopt(); }
    if (timers.length) {
        const due = timers.filter((t) => t.at <= now + 1e-6);
        timers = timers.filter((t) => t.at > now + 1e-6);
        for (const t of due) { try { t.fn(); } catch (e) { warn("delayed input failed: " + e); } }
    }

    // move the movers
    const alive = [];
    for (const w of walls) {
        let ok = false;
        try { ok = w.ent.IsValid(); } catch (e) { ok = false; }
        if (!ok || w.dead) { removeWall(w); continue; }
        if (dt <= 0) { alive.push(w); continue; }
        const oldVel = w.vel;
        if (!moveWall(w, dt)) {
            if (DEBUG) log("mover #" + w.id + " removed");
            removeWall(w);
            continue;
        }
        w.pos = posAt(w.g, w.s);
        w.vel = scale(tangentAt(w.g, w.s, w.dir), signedSpeed(w));
        if (len(oldVel) > 1e-6) {
            const nv = len(w.vel);
            if (nv < len(oldVel) - 1e-6 || dot(oldVel, w.vel) < nv * len(oldVel) * 0.999) uncarry(w, oldVel, w.vel);
        }
        w.carried.clear();
        // a mover that jumped (TeleportToPathTrack, a Teleport path_track) is Teleported, so the client doesn't slide it there
        try { if (w.teleported) w.ent.Teleport({ position: w.pos, velocity: ZERO }); else w.ent.Move({ position: w.pos }); }
        catch (e) { removeWall(w); continue; }
        if (DEBUG) for (const p of w.pieces) if (p.edges) for (const [a, b] of p.edges) Instance.DebugLine({
            start: v(w.pos.x + a.x, w.pos.y + a.y, w.pos.z + a.z), end: v(w.pos.x + b.x, w.pos.y + b.y, w.pos.z + b.z), duration: 0.05, color: { r: 255, g: 200, b: 0 } });
        else Instance.DebugBox({
            mins: v(w.pos.x + p.mins[0], w.pos.y + p.mins[1], w.pos.z + p.mins[2]),
            maxs: v(w.pos.x + p.maxs[0], w.pos.y + p.maxs[1], w.pos.z + p.maxs[2]), duration: 0.05, color: { r: 255, g: 80, b: 0 } });
        alive.push(w);
    }
    walls = alive;
    if (!walls.length) return false;

    // push the players
    for (const c of Instance.GetAllPlayerControllers()) {
        let slot = -1;
        try {
            slot = c.GetPlayerSlot();
            const pawn = c.GetPlayerPawn();
            if (!pawn || !pawn.IsValid() || !pawn.IsAlive() || pawn.IsNoclipping()) { forgetSlot(slot); continue; }
            collidePlayer(pawn, slot, dt);
        } catch (e) { if (slot >= 0) forgetSlot(slot); /* one player's error must not stop the movers */ }
    }
    for (const w of walls) w.teleported = false;    // collision has seen the jump (no history across it)
    return true;
}

Instance.SetThink(() => {
    let again = true;
    try { again = step(); }
    catch (e) { log("error: " + e); }
    finally {
        // full rate while a mover exists, a slow poll while none does (a template may spawn one without the input reaching us)
        const now = Instance.GetGameTime();
        Instance.SetNextThink(again || timers.length ? now : now + IDLE_POLL);
    }
});

// ----- inputs and events ----------------------------------------------------
Instance.OnScriptInput("WallSpawned", () => { adopt(); wake(); });
Instance.OnScriptInput("KillWalls", () => { killMatching(null); });
// the map's inputs to the movers, each { target, cmd, value } (the tool names them; the list is in the table)
for (const [name, acts] of Object.entries(MOVER.inputs || {})) {
    if (name === "WallSpawned" || name === "KillWalls") continue;
    Instance.OnScriptInput(name, () => {
        adopt();                          // a mover spawned this tick takes the input too, as the train would have
        for (const a of acts) {
            const c = String(a.cmd).toLowerCase();
            if (c === "kill" || c === "killhierarchy") { killMatching([a.target]); continue; }
            for (const w of walls) if (nameMatches(a.target, w.base)) command(w, a.cmd, a.value);
        }
        walls = walls.filter((w) => !w.dead || (removeWall(w), false));
        wake();
    });
}

// Let go of every mover: template-spawned ones are removed (func_brushes probably survive a CS2 round restart: func_brush is not
// respawned); one placed in the map keeps its entity and gets its own name back, so the next adopt() starts it afresh at its path's
// start (if CS2 respawned it instead, the new copy is adopted and the old one has gone).
function release() {
    for (const w of walls) {
        if (w.g.templated.includes(w.base)) { removeWall(w); continue; }
        uncarry(w, w.vel, ZERO);
        for (const k of prevRel.keys()) if (k.endsWith(":" + w.id)) prevRel.delete(k);
        try { if (w.ent.IsValid()) w.ent.SetEntityName(w.base); } catch (e) { /* adopt() checks the rename */ }
    }
    for (const g of MOVER.groups) for (const name of g.templated) {
        try { for (const e of Entities.FindByName(name)) if (e && e.IsValid()) e.Remove(); } catch (e) { /* ignore */ }
    }
    walls = [];
    prevRel.clear();
    slopeGround.clear();
    timers = [];
    fired.clear();
}

function reset() {
    release();
    for (const g of MOVER.groups) setupGroup(g);
    lastTime = Instance.GetGameTime();
    adopt();
    wake();
}

Instance.OnRoundStart(() => reset());
Instance.OnPlayerReset(({ player }) => {
    try { const c = player.GetPlayerController(); if (c) forgetSlot(c.GetPlayerSlot()); } catch (e) { /* ignore */ }
});
Instance.OnPlayerDisconnect(({ playerSlot }) => forgetSlot(playerSlot));
Instance.OnScriptReload({ before: () => { release(); return null; }, after: () => reset() });
for (const g of MOVER.groups) {
    g.templated = g.templated || [];
    g.ready = {};
    for (const name of g.names) g.ready[name] = readyPieces(g.pieces[name] || [], name);
    setupGroup(g);
}
lastTime = Instance.GetGameTime();
wake();
