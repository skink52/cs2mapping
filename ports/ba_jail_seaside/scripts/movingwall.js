// movingwall.js - ba_jail_seaside's hole-in-the-wall, moved and collided by script.
//
// WHY: CS2 moving brush entities (the six func_tracktrain walls this game used) catch players and leave them stuck inside. The
// 5 Dec 2026 fix (non-solid train + solid func_brush twin parented to it, tools/moversolid.py) did not work in game (skink52,
// 19 Dec 2026). So nothing here is solid: each wall is a never-solid func_brush that only draws, this script moves it along the
// path, and it does the collision itself every tick, the way CS:GO's pusher physics did:
//   - a player in front of a wall is pushed ahead of it at the wall's speed (into the pit at the end, as before);
//   - a player can't walk or jump into a wall from either side;
//   - a player who fits a hole goes through it untouched; inside the hole the edges block sideways, the top blocks a jump and
//     the sill can be landed on.
// A push that would put a player inside the world is not made (the player is left where he is, inside the non-solid wall, until
// it has passed), so nobody can be stuck by this script.
//
// Map wiring (tools/scriptmover.py writes all of it):
//   - point_script `movingwall_script`, cs_script = scripts/movingwall.vjs
//   - movingwall_wall1..6: func_brush, Solidity Never Solid, spawned by movingwall_temp1..6 (point_template, names kept)
//   - movingwall_tempN OnEntitySpawned -> movingwall_script RunScriptInput WallSpawned   (a slow poll is the fallback)
//   - movingwall_timer1..3 OnTimer -> movingwall_script RunScriptInput WallSpeed_200 / _400 / _500 (was SetSpeedReal on the trains)
//   - movingwall_killwalls OnTrigger -> movingwall_script RunScriptInput KillWalls (and Kill movingwall_wall*)
// A wall is adopted when it appears: renamed movingwall_wallN_live<k> (so it is adopted once; movingwall_wall* still matches it),
// put at the start of the path, and moved at its initial speed until a WallSpeed input changes it, then removed where the train
// used to touch train_killzone.
//
// Unverified in CS2 (simulated in test/movingwall_sim.mjs only): Entity.Move on a func_brush every tick (expected smooth, client
// interpolated), pawn.Move / Teleport for the push, TracePlayer as the "is this spot free" test, point_template OnEntitySpawned,
// and template-spawned func_brushes surviving a round restart (reset() removes them either way).
// Known limits: the walls no longer stop bullets, grenades or sight (they have no collision at all); the client predicts its own
// movement through the never-solid wall, so at real pings expect a snap back at a face (SIM_PING below fakes it on a listen server).

import { Instance, Entities, Console, CSPlayerPawn, CSInputs } from "cs_script/point_script";

// ----- config ---------------------------------------------------------------
const DEBUG = false;              // DebugBox each wall piece every tick, log adoptions/kills
const HULL_HALF = 16;             // CS2 player hull: 32 x 32
const HULL_STAND = 72;            //   x 72 standing
const HULL_DUCK = 54;             //   x 54 ducked
const SKIN = 0.1;                 // players are put this far clear of a face
const MAX_DT = 0.1;               // a hitch longer than this moves the walls as if it were this long
const IDLE_POLL = 0.25;           // seconds between "has a template spawned a wall?" polls while no wall is running
const TELEPORT_OVER = 8;          // a push this long or longer uses Teleport; shorter ones Move (keeps interpolation; Teleport every
                                  // tick would fight it). Set 0 to Teleport every push if Move rubber-bands in game.
const STEP_HEIGHT = 18;           // CS2/CS:GO step height: a player walking into a ledge this low steps onto it
const JUMP_SPEED = 301.99;        // CS2 jump impulse, for jumping off a sill (the engine sees no ground under a never-solid piece)
const CHECK_WORLD = true;         // TracePlayer the pushed spot first; never push into the world

// ----- simulated ping (TEST BUILDS ONLY: set SIM_PING back to 0 before release) ------------------------------------------------
// A listen-server host has no ping, so he never sees what a real client sees at a wall. SIM_PING > 0 fakes a round trip of that
// many seconds for every player:
//   - each push / stop / carry / sill correction reaches the player SIM_PING after the tick that caused it, added on top of where
//     he has moved since (as client prediction replays his inputs on top of the server's correction): he sinks into a face for one
//     round trip, then snaps out;
//   - each wall is drawn SIM_PING behind where it collides (a client sees entities about a round trip behind the server's answer to
//     his own moves), so a wall hits him before it visibly reaches him, and is drawn on to the end after it is gone.
// Collision itself still runs on the up-to-date state, as a real server's does. Change it in game (sv_cheats 1):
//   ent_fire movingwall_script RunScriptInput SimPing_0     (or SimPing_25 / _50 / _100 / _150)
let SIM_PING = 0.05;
const SIM_PINGS = [0, 25, 50, 100, 150];   // ms values with a SimPing_<ms> input
const LAG_JUMP = 16;              // a player this far from where his last tick's velocity put him was teleported: drop his corrections

// ----- data written by tools/scriptmover.py from the map (do not edit by hand; rerun the tool) ------------------------------
// @scriptmover-begin
const MOVER = {"names": ["movingwall_wall1", "movingwall_wall2", "movingwall_wall3", "movingwall_wall4", "movingwall_wall5", "movingwall_wall6"], "pathStart": "movingwall_path1", "pathEnd": "movingwall_path2", "start": [-2375.68, -1360.0, 416.0], "end": [-1560.0, -1360.0, 416.0], "height": 0.0, "killAt": 802.0, "speed": {"movingwall_wall2": 200.0, "movingwall_wall4": 200.0, "movingwall_wall5": 200.0, "movingwall_wall3": 200.0, "movingwall_wall1": 200.0, "movingwall_wall6": 200.0}, "maxSpeed": {"movingwall_wall2": 500.0, "movingwall_wall4": 500.0, "movingwall_wall5": 500.0, "movingwall_wall3": 500.0, "movingwall_wall1": 500.0, "movingwall_wall6": 500.0}, "speeds": [200, 400, 500], "pieces": {"movingwall_wall2": [
    {"mins": [-3.99, -194.0, 16.62], "maxs": [4.01, 200.0, 120.0]}, 
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, 200.0, -60.92]}, 
    {"mins": [-3.99, 118.63, -60.92], "maxs": [4.01, 200.0, 16.62]}, 
    {"mins": [-3.99, -194.0, -60.92], "maxs": [4.01, 45.83, 16.62]}], "movingwall_wall4": [
    {"mins": [-3.99, -194.0, -35.08], "maxs": [4.01, 200.0, 120.0]}, 
    {"mins": [-3.99, -61.24, -104.0], "maxs": [4.01, 200.0, -35.08]}, 
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, -125.48, -35.08]}], "movingwall_wall5": [
    {"mins": [-3.99, -194.0, -78.15], "maxs": [4.01, -5.57, -13.54]}, 
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, 200.0, -78.15]}, 
    {"mins": [-3.99, 54.39, -78.15], "maxs": [4.01, 200.0, -13.54]}, 
    {"mins": [-3.99, -194.0, -13.54], "maxs": [4.01, 200.0, 120.0]}], "movingwall_wall3": [
    {"mins": [-3.99, -194.0, 25.23], "maxs": [4.01, 200.0, 120.0]}, 
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, 200.0, -39.38]}, 
    {"mins": [-3.99, -1.28, -39.38], "maxs": [4.01, 200.0, 25.23]}, 
    {"mins": [-3.99, -194.0, -39.38], "maxs": [4.01, -65.52, 25.23]}], "movingwall_wall1": [
    {"mins": [-3.99, -194.0, 25.23], "maxs": [4.01, 200.0, 120.0]}, 
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, 200.0, -56.62]}, 
    {"mins": [-3.99, 161.46, -56.62], "maxs": [4.01, 200.0, 25.23]}, 
    {"mins": [-3.99, -194.0, -56.62], "maxs": [4.01, 80.09, 25.23]}], "movingwall_wall6": [
    {"mins": [-3.99, -194.0, -104.0], "maxs": [4.01, 101.5, -35.08]}, 
    {"mins": [-3.99, 161.46, -104.0], "maxs": [4.01, 200.0, -35.08]}, 
    {"mins": [-3.99, -194.0, -35.08], "maxs": [4.01, 200.0, 120.0]}]}};
// @scriptmover-end

// ----- state ----------------------------------------------------------------
const ZERO = { x: 0, y: 0, z: 0 };
const AX = ["x", "y", "z"];
let walls = [];                   // { ent, name, pieces, box, s, speed, maxSpeed, pos, vel, id, carried }
let nextId = 1;
let lastTime = 0;
let nextPoll = 0;
let pathA = null, pathDir = null, pathLen = 0, TA = 0;   // TA: the axis the walls travel along
const prevRel = new Map();        // `${slot}:${wallId}` -> { x, y, z, h }: player origin relative to the wall last tick, and his hull
const jumpHeld = new Map();       // slot -> JUMP was down last tick (edges are polled, see cs_script-notes "Input")
const pending = new Map();        // simulated ping: slot -> [{ due, t0, dp, dv }] corrections in flight
const lastSeen = new Map();       // simulated ping: slot -> { pos, vel, t } of a player with corrections in flight (teleport check)
let warnLog = 0;

function log(msg) { Console.Log("[movingwall] " + msg); }
function warn(msg) { if (warnLog++ < 10) log(msg); }
function v(x, y, z) { return { x, y, z }; }
function arr2v(a) { return v(a[0], a[1], a[2]); }
function add(a, b, k = 1) { return v(a.x + b.x * k, a.y + b.y * k, a.z + b.z * k); }
function sub(a, b) { return v(a.x - b.x, a.y - b.y, a.z - b.z); }
function len(a) { return Math.hypot(a.x, a.y, a.z); }

function setupPath() {
    const hz = MOVER.height || 0;     // a func_tracktrain rides its path_tracks at their origin + height
    let a = arr2v(MOVER.start), b = arr2v(MOVER.end);
    // the path_tracks win if they are in the map (moved in Hammer since the tool ran)
    try {
        const pa = Entities.FindByName(MOVER.pathStart)[0], pb = Entities.FindByName(MOVER.pathEnd)[0];
        if (pa && pa.IsValid() && pb && pb.IsValid()) {
            const oa = pa.GetAbsOrigin(), ob = pb.GetAbsOrigin();
            a = v(oa.x, oa.y, oa.z + hz); b = v(ob.x, ob.y, ob.z + hz);
        }
    } catch (e) { /* keep the table's */ }
    const d = v(b.x - a.x, b.y - a.y, b.z - a.z);
    const len = Math.hypot(d.x, d.y, d.z) || 1;
    pathA = a; pathDir = v(d.x / len, d.y / len, d.z / len);
    TA = [0, 1, 2].reduce((m, k) => (Math.abs(pathDir[AX[k]]) > Math.abs(pathDir[AX[m]]) ? k : m), 0);
    // killAt was measured on the table's path; keep it as a fraction of the path if the path_tracks moved
    const tableLen = Math.hypot(MOVER.end[0] - MOVER.start[0], MOVER.end[1] - MOVER.start[1], MOVER.end[2] - MOVER.start[2]) || 1;
    pathLen = Math.min(len, MOVER.killAt * len / tableLen);
}

function posAt(s) { return v(pathA.x + pathDir.x * s, pathA.y + pathDir.y * s, pathA.z + pathDir.z * s); }

function wallBox(pieces) {
    if (!pieces.length) return null;
    const mins = [Infinity, Infinity, Infinity], maxs = [-Infinity, -Infinity, -Infinity];
    for (const p of pieces) for (let a = 0; a < 3; a++) { mins[a] = Math.min(mins[a], p.mins[a]); maxs[a] = Math.max(maxs[a], p.maxs[a]); }
    return { mins, maxs };
}

// ----- wall lifecycle -------------------------------------------------------
function adopt() {
    let found = 0;
    for (const name of MOVER.names) {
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
                // without the rename every poll would find this wall again and restart it: remove it instead
                warn("could not rename " + name + "; wall removed");
                try { ent.Remove(); } catch (e) { /* gone */ }
                continue;
            }
            if (!walls.length) lastTime = Instance.GetGameTime();   // the first wall starts from now, not from the last idle poll
            const pieces = MOVER.pieces[name] || [];
            const sp = MOVER.speed[name] ?? 200;
            const mx = (MOVER.maxSpeed && MOVER.maxSpeed[name]) || 0;
            // hist: [game time, s] each tick, for drawing the wall SIM_PING behind; dead: past the end, drawn on until the lag is up
            const w = { ent, name, pieces, box: wallBox(pieces), s: 0, speed: sp, maxSpeed: mx, pos: posAt(0), vel: ZERO, id, carried: new Set(),
                hist: [[Instance.GetGameTime(), 0]], dead: false, deadAt: 0 };
            try { ent.Teleport({ position: w.pos, velocity: ZERO }); } catch (e) { try { ent.Remove(); } catch (e2) { /* gone */ } continue; }
            walls.push(w);
            found++;
            if (DEBUG) log("adopted " + name + " as #" + id + " speed " + w.speed);
        }
    }
    if (found) wake();
    return found;
}

// Take the wall's speed back off the players it was carrying (a pusher moves a player; it doesn't throw him when it stops).
function uncarry(w) {
    const now = Instance.GetGameTime();
    for (const pw of w.carried) {
        try {
            if (!pw.IsValid() || !pw.IsAlive()) continue;
            let slot = -1;
            try { const c = pw.GetPlayerController(); if (c) slot = c.GetPlayerSlot(); } catch (e) { slot = -1; }
            // the velocity the server has for him: his own plus the corrections still in flight to him
            const pv = slot >= 0 ? add(pw.GetAbsVelocity(), lagOffset(slot, now).dv) : pw.GetAbsVelocity();
            const along = pv.x * pathDir.x + pv.y * pathDir.y + pv.z * pathDir.z;
            if (along > 0) {
                const k = Math.min(along, w.speed);
                const dv = v(-pathDir.x * k, -pathDir.y * k, -pathDir.z * k);
                if (SIM_PING > 0 && slot >= 0) enqueue(pw, slot, now, ZERO, dv);
                else { const av = pw.GetAbsVelocity(); pw.Teleport({ velocity: add(av, dv) }); }
            }
        } catch (e) { /* player gone */ }
    }
    w.carried.clear();
}

// ----- simulated ping -------------------------------------------------------
// What the corrections in flight to a player add up to now: dp is where they will have put him (each one's position change plus
// its velocity change times its age: replayed inputs move him with the corrected velocity), dv the velocity they change.
function lagOffset(slot, now) {
    const q = pending.get(slot);
    let dp = ZERO, dv = ZERO;
    if (q) for (const c of q) { dp = add(add(dp, c.dp), c.dv, now - c.t0); dv = add(dv, c.dv); }
    return { dp, dv };
}

function enqueue(pawn, slot, now, dp, dv) {
    if (len(dp) < 1e-6 && len(dv) < 1e-6) return;
    let q = pending.get(slot);
    if (!q) { q = []; pending.set(slot, q); }
    q.push({ due: now + SIM_PING, t0: now, dp, dv });
    if (!lastSeen.has(slot)) lastSeen.set(slot, { pos: pawn.GetAbsOrigin(), vel: pawn.GetAbsVelocity(), t: now });
}

// Put the player at pos with vel (pos null: velocity only). Short pushes use Move (keeps interpolation), long ones Teleport.
function put(pawn, org, pos, vel) {
    if (!pos) { pawn.Teleport({ velocity: vel }); return; }
    if (len(sub(pos, org)) > TELEPORT_OVER) pawn.Teleport({ position: pos, velocity: vel });
    else pawn.Move({ position: pos, velocity: vel });
}

// Deliver the corrections that have arrived (all of them with force): added to where he is now, as prediction replays them.
function deliver(pawn, slot, now, force) {
    const q = pending.get(slot);
    if (!q || !q.length) { pending.delete(slot); lastSeen.delete(slot); return; }
    const org = pawn.GetAbsOrigin(), pv = pawn.GetAbsVelocity();
    // teleported since last tick (the pit's trigger_teleport, a respawn): the corrections were for a place he has left
    const seen = lastSeen.get(slot);
    if (seen && len(sub(org, add(seen.pos, seen.vel, now - seen.t))) > LAG_JUMP + 0.5 * 800 * (now - seen.t) * (now - seen.t)) {
        pending.delete(slot); lastSeen.delete(slot);
        for (const w of walls) prevRel.delete(slot + ":" + w.id);
        return;
    }
    const due = force ? q : q.filter((c) => c.due <= now + 1e-6);
    let pos = null, vel = pv;
    if (due.length) {
        const rest = force ? [] : q.filter((c) => c.due > now + 1e-6);
        if (rest.length) pending.set(slot, rest); else pending.delete(slot);
        let dp = ZERO, dv = ZERO;
        for (const c of due) { dp = add(add(dp, c.dp), c.dv, now - c.t0); dv = add(dv, c.dv); }
        vel = add(pv, dv);
        if (len(dp) > 1e-6) pos = add(org, dp);
        if (pos && CHECK_WORLD) {
            // he has moved since: the corrected spot may now be in the world (prediction would have slid him); keep the velocity part
            try { const tr = Instance.TracePlayer({ start: pos, player: pawn }); if (tr && tr.startedInSolid && !(tr.hitEntity instanceof CSPlayerPawn)) pos = null; }
            catch (e) { /* no trace: deliver anyway */ }
        }
        put(pawn, org, pos, vel);
    }
    if (pending.has(slot)) lastSeen.set(slot, { pos: pos || org, vel, t: now });
    else lastSeen.delete(slot);
}

function deliverAll(force) {
    const now = Instance.GetGameTime();
    for (const c of Instance.GetAllPlayerControllers()) {
        let slot = -1;
        try {
            slot = c.GetPlayerSlot();
            if (!pending.has(slot)) continue;
            const pawn = c.GetPlayerPawn();
            if (!pawn || !pawn.IsValid() || !pawn.IsAlive()) { pending.delete(slot); lastSeen.delete(slot); continue; }
            deliver(pawn, slot, now, force);
        } catch (e) { if (slot >= 0) { pending.delete(slot); lastSeen.delete(slot); } }
    }
}

// The wall's s SIM_PING ago, from its history (its first s before the history starts).
function drawS(w, now) {
    if (SIM_PING <= 0) return w.s;
    const t = now - SIM_PING, h = w.hist;
    if (t <= h[0][0]) return h[0][1];
    for (let i = h.length - 1; i >= 0; i--) {
        if (h[i][0] <= t) {
            if (i === h.length - 1) return h[i][1];
            const [t0, s0] = h[i], [t1, s1] = h[i + 1];
            return t1 > t0 ? s0 + (s1 - s0) * (t - t0) / (t1 - t0) : s1;
        }
    }
    return h[0][1];
}

function record(w, now) {
    w.hist.push([now, w.s]);
    // keep the window the lag can reach back to, plus one entry older than it
    const keep = now - Math.max(SIM_PING, 0.15) - 0.1;
    while (w.hist.length > 2 && w.hist[1][0] < keep) w.hist.shift();
}

function removeWall(w) {
    uncarry(w);
    try { if (w.ent.IsValid()) w.ent.Remove(); } catch (e) { /* already gone */ }
    for (const k of prevRel.keys()) if (k.endsWith(":" + w.id)) prevRel.delete(k);
}

function killAll() {
    for (const w of walls) removeWall(w);
    walls = [];
    prevRel.clear();
    // walls a template spawned that were not adopted yet
    for (const name of MOVER.names) {
        try { for (const e of Entities.FindByName(name)) if (e && e.IsValid()) e.Remove(); } catch (e) { /* ignore */ }
    }
}

function forgetSlot(slot) {
    for (const k of prevRel.keys()) if (k.startsWith(slot + ":")) prevRel.delete(k);
    jumpHeld.delete(slot);
    pending.delete(slot);
    lastSeen.delete(slot);
}

// ----- collision ------------------------------------------------------------
// Player box in the wall's frame: x/y in [-16, 16], z in [0, h] around rel (the player origin relative to the wall origin).
// Pieces are axis-aligned boxes { mins: [x,y,z], maxs: [x,y,z] } relative to the wall origin (the walls never turn).
function overlaps(rel, h, p) {
    return rel.x + HULL_HALF > p.mins[0] && rel.x - HULL_HALF < p.maxs[0]
        && rel.y + HULL_HALF > p.mins[1] && rel.y - HULL_HALF < p.maxs[1]
        && rel.z + h > p.mins[2] && rel.z < p.maxs[2];
}

// The player went from one side of piece p to the other along the travel axis in one tick (a hitch: the wall moves up to
// MAX_DT * speed, more than its 8 u plus the 32 u hull), overlapping it on the other two axes: a hit on the face he was in front of.
function crossed(rel, prev, h, p) {
    if (!prev) return 0;
    for (let a = 0; a < 3; a++) if (a !== TA) {
        const lo = a === 2 ? rel.z : rel[AX[a]] - HULL_HALF, hi = a === 2 ? rel.z + h : rel[AX[a]] + HULL_HALF;
        if (hi <= p.mins[a] || lo >= p.maxs[a]) return 0;
    }
    const c = AX[TA];
    if (prev[c] - HULL_HALF >= p.maxs[TA] - 1e-3 && rel[c] + HULL_HALF <= p.mins[TA]) return 1;    // was on the max side
    if (prev[c] + HULL_HALF <= p.mins[TA] + 1e-3 && rel[c] - HULL_HALF >= p.maxs[TA]) return -1;   // was on the min side
    return 0;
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

function collidePlayer(pawn, slot, dt, now) {
    const org = pawn.GetAbsOrigin();
    // with simulated ping the server's view of him is where he is plus the corrections still in flight to him
    const lag = pending.has(slot) ? lagOffset(slot, now) : null;
    let pos = lag ? add(org, lag.dp) : v(org.x, org.y, org.z);
    const pos0 = v(pos.x, pos.y, pos.z);
    let vel0 = null, vel = null;          // read lazily: most players never come near a wall
    const h = (pawn.IsDucked() || pawn.IsDucking()) ? HULL_DUCK : HULL_STAND;
    let changed = false, standing = null;
    for (const w of walls) {
        if (w.dead) continue;
        const key = slot + ":" + w.id;
        const rel = v(pos.x - w.pos.x, pos.y - w.pos.y, pos.z - w.pos.z);
        const wspeed = Math.abs(w.speed);
        // broad phase on the wall's overall box, padded by a tick of the fastest relative motion so real history exists at contact
        const M = 2 + (wspeed + 320) * Math.max(dt, 1 / 64);
        const b = w.box;
        if (!b || rel.x + HULL_HALF <= b.mins[0] - M || rel.x - HULL_HALF >= b.maxs[0] + M
            || rel.y + HULL_HALF <= b.mins[1] - M || rel.y - HULL_HALF >= b.maxs[1] + M
            || rel.z + h <= b.mins[2] - M || rel.z >= b.maxs[2] + M) {
            prevRel.delete(key);
            continue;
        }
        if (!vel0) vel0 = lag ? add(pawn.GetAbsVelocity(), lag.dv) : pawn.GetAbsVelocity();
        let prev = prevRel.get(key);
        const jump = 64 + (wspeed + 320) * dt;
        if (!prev) {
            // first tick near this wall: where the player was relative to the wall a tick ago, from both velocities
            const edt = dt > 1e-4 ? dt : 1 / 64;
            prev = { x: rel.x - (vel0.x - w.vel.x) * edt, y: rel.y - (vel0.y - w.vel.y) * edt, z: rel.z - (vel0.z - w.vel.z) * edt, h };
        } else if (Math.abs(prev.x - rel.x) > jump || Math.abs(prev.y - rel.y) > jump || Math.abs(prev.z - rel.z) > jump) {
            prev = null;                  // teleported (the pit's trigger_teleport): no history to go by
        }
        const skip = new Set();
        const passing = prev && prev.pass ? prev.pass : null;
        for (let pass = 0; pass < 4; pass++) {
            let hit = null, cross = 0;
            for (const p of w.pieces) {
                if (skip.has(p)) continue;
                if (overlaps(rel, h, p)) {
                    // standing up inside the never-solid wall (unducked in a crouch hole) is not a collision: CS:GO would have kept
                    // him ducked; let the wall pass him (kept up while he overlaps that piece)
                    if ((passing && passing.includes(p)) || (prev && (prev.h || h) < h && !overlaps(rel, prev.h, p))) { skip.add(p); continue; }
                    hit = p; break;
                }
                cross = crossed(rel, prev, h, p);
                if (cross) { hit = p; break; }
            }
            if (!hit) break;
            let r;
            if (cross > 0) r = { axis: TA, d: hit.maxs[TA] - (rel[AX[TA]] - HULL_HALF) + SKIN, t: 1 };
            else if (cross < 0) r = { axis: TA, d: hit.mins[TA] - (rel[AX[TA]] + HULL_HALF) - SKIN, t: 1 };
            else r = resolve(rel, prev, h, hit);
            if (!vel) vel = v(vel0.x, vel0.y, vel0.z);
            const ax = AX[r.axis];
            // step up onto a low ledge (wall5's 17.85 u sill) when the player walks into it, as CS:GO's StepMove did on the train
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
            // stop the player's motion into the face; on the faces the wall drives, carry him at the wall's speed
            const wv = w.vel[ax];
            if (r.d > 0 && vel[ax] < wv) vel[ax] = wv;
            if (r.d < 0 && vel[ax] > wv) vel[ax] = wv;
            if (r.axis === TA && wv !== 0 && Math.sign(r.d) === Math.sign(wv)) w.carried.add(pawn);
            if (r.axis === 2 && r.d > 0) standing = w;      // landed on a piece (a sill)
            changed = true;
        }
        const still = [...skip].filter((p) => overlaps(rel, h, p));
        prevRel.set(key, { x: rel.x, y: rel.y, z: rel.z, h, pass: still.length ? still : null });
        pos = v(rel.x + w.pos.x, rel.y + w.pos.y, rel.z + w.pos.z);
    }
    // jump edge, polled (a sill is never-solid, so the engine never lets him jump off it himself)
    let jumpEdge = false;
    if (standing) {
        let down = false;
        try { down = pawn.IsInputPressed(CSInputs.JUMP); } catch (e) { down = false; }
        jumpEdge = down && !jumpHeld.get(slot);
        jumpHeld.set(slot, down);
    } else if (jumpHeld.has(slot)) jumpHeld.delete(slot);
    if (!changed) return;
    if (standing) {
        // stand on the piece and ride the wall, as on CS:GO ground; jump off it on a fresh press
        vel.x = standing.vel.x; vel.y = standing.vel.y;
        vel.z = jumpEdge ? JUMP_SPEED : Math.max(0, standing.vel.z);
    }
    if (CHECK_WORLD) {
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
        if (blocked) {
            warn("push into the world skipped at " + Math.round(pos.x) + " " + Math.round(pos.y) + " " + Math.round(pos.z));
            // leave the player where he is, inside the never-solid wall, until it has passed him
            for (const w of walls) { prevRel.delete(slot + ":" + w.id); w.carried.delete(pawn); }
            return;
        }
    }
    if (SIM_PING > 0) {
        // simulated ping: the correction reaches him a round trip from now
        enqueue(pawn, slot, now, sub(pos, pos0), sub(vel, vel0));
        return;
    }
    put(pawn, org, pos, vel);
}

// ----- think ----------------------------------------------------------------
function wake() {
    // think this tick (an idle think may be up to IDLE_POLL away); SetNextThink replaces the pending time
    Instance.SetNextThink(Instance.GetGameTime());
}

function step() {
    const now = Instance.GetGameTime();
    const dt = Math.min(MAX_DT, Math.max(0, now - lastTime));
    // dt is 0 on a second think in the same tick (woken by an input) and on a wall's first tick: nothing moves, but a wall
    // that has just appeared on top of a player still collides
    lastTime = now;
    if (now >= nextPoll) { nextPoll = now + IDLE_POLL; adopt(); }

    // move the walls
    const alive = [];
    for (const w of walls) {
        let ok = false;
        try { ok = w.ent.IsValid(); } catch (e) { ok = false; }
        if (!ok) { removeWall(w); continue; }
        if (w.dead) {
            // past the end (simulated ping): no collision; drawn on until the lagged view reaches the end too
            if (now - SIM_PING >= w.deadAt - 1e-6) { removeWall(w); continue; }
            try { w.ent.Move({ position: posAt(drawS(w, now)) }); } catch (e) { removeWall(w); continue; }
            alive.push(w);
            continue;
        }
        if (dt <= 0) { alive.push(w); continue; }
        w.s += w.speed * dt;
        if (w.s >= pathLen) {
            if (DEBUG) log("wall #" + w.id + " reached the end");
            if (SIM_PING > 0) {
                uncarry(w);
                for (const k of prevRel.keys()) if (k.endsWith(":" + w.id)) prevRel.delete(k);
                w.s = pathLen; w.dead = true; w.deadAt = now; w.vel = ZERO;
                record(w, now);
                try { w.ent.Move({ position: posAt(drawS(w, now)) }); } catch (e) { removeWall(w); continue; }
                alive.push(w);
                continue;
            }
            removeWall(w);
            continue;
        }
        w.carried.clear();
        w.pos = posAt(w.s);
        w.vel = v(pathDir.x * w.speed, pathDir.y * w.speed, pathDir.z * w.speed);
        record(w, now);
        try { w.ent.Move({ position: SIM_PING > 0 ? posAt(drawS(w, now)) : w.pos }); } catch (e) { removeWall(w); continue; }
        if (DEBUG) for (const p of w.pieces) Instance.DebugBox({
            mins: v(w.pos.x + p.mins[0], w.pos.y + p.mins[1], w.pos.z + p.mins[2]),
            maxs: v(w.pos.x + p.maxs[0], w.pos.y + p.maxs[1], w.pos.z + p.maxs[2]), duration: 0.05, color: { r: 255, g: 80, b: 0 } });
        alive.push(w);
    }
    walls = alive;
    if (!walls.length && !pending.size) return false;

    // deliver the corrections that have arrived (simulated ping), then push the players
    for (const c of Instance.GetAllPlayerControllers()) {
        let slot = -1;
        try {
            slot = c.GetPlayerSlot();
            const pawn = c.GetPlayerPawn();
            if (!pawn || !pawn.IsValid() || !pawn.IsAlive() || pawn.IsNoclipping()) { forgetSlot(slot); continue; }
            if (pending.has(slot)) deliver(pawn, slot, now, SIM_PING <= 0);
            if (walls.length) collidePlayer(pawn, slot, dt, now);
        } catch (e) { if (slot >= 0) forgetSlot(slot); /* one player's error must not stop the walls */ }
    }
    return true;
}

Instance.SetThink(() => {
    let again = true;
    try { again = step(); }
    catch (e) { log("error: " + e); }
    finally {
        // full rate while a wall runs, a slow poll while none does (a template may spawn one without the input reaching us)
        const now = Instance.GetGameTime();
        Instance.SetNextThink(again ? now : now + IDLE_POLL);
    }
});

// ----- inputs and events ----------------------------------------------------
Instance.OnScriptInput("WallSpawned", () => { adopt(); wake(); });
Instance.OnScriptInput("KillWalls", () => { killAll(); });
for (const sp of MOVER.speeds) {
    Instance.OnScriptInput("WallSpeed_" + sp, () => {
        adopt();                          // a wall spawned this tick gets the new speed too, as SetSpeedReal on movingwall_wall* did
        for (const w of walls) w.speed = w.maxSpeed > 0 ? Math.min(sp, w.maxSpeed) : sp;   // CS:GO clamped SetSpeedReal to Max Speed
    });
}

for (const ms of SIM_PINGS) {
    Instance.OnScriptInput("SimPing_" + ms, () => {
        deliverAll(true);                 // what is in flight arrives now; new corrections use the new round trip
        SIM_PING = ms / 1000;
        log(ms ? "SIMULATED PING " + ms + " ms (corrections and wall drawing delayed; test builds only)" : "simulated ping off");
        wake();
    });
}

function reset() {
    // template-spawned func_brushes probably survive a CS2 round restart (func_brush is not respawned): remove ours
    killAll();
    pending.clear();                      // everyone respawns: nothing in flight applies any more
    lastSeen.clear();
    setupPath();
    lastTime = Instance.GetGameTime();
    wake();
}

Instance.OnRoundStart(() => reset());
Instance.OnPlayerReset(({ player }) => {
    try { const c = player.GetPlayerController(); if (c) forgetSlot(c.GetPlayerSlot()); } catch (e) { /* ignore */ }
});
Instance.OnPlayerDisconnect(({ playerSlot }) => forgetSlot(playerSlot));
Instance.OnScriptReload({ before: () => { killAll(); return null; }, after: () => reset() });
setupPath();
lastTime = Instance.GetGameTime();
if (SIM_PING > 0) log("SIMULATED PING " + Math.round(SIM_PING * 1000) + " ms is ON (test build; RunScriptInput SimPing_0 turns it off)");
wake();
