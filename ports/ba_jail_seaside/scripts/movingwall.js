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
// movement through the never-solid wall, so at real pings expect a snap back at a face (judge it on a server, not a listen server).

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
let warnLog = 0;

function log(msg) { Console.Log("[movingwall] " + msg); }
function warn(msg) { if (warnLog++ < 10) log(msg); }
function v(x, y, z) { return { x, y, z }; }
function arr2v(a) { return v(a[0], a[1], a[2]); }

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
            const w = { ent, name, pieces, box: wallBox(pieces), s: 0, speed: sp, maxSpeed: mx, pos: posAt(0), vel: ZERO, id, carried: new Set() };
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
    for (const pw of w.carried) {
        try {
            if (!pw.IsValid() || !pw.IsAlive()) continue;
            const pv = pw.GetAbsVelocity();
            const along = pv.x * pathDir.x + pv.y * pathDir.y + pv.z * pathDir.z;
            if (along > 0) {
                const k = Math.min(along, w.speed);
                pw.Teleport({ velocity: v(pv.x - pathDir.x * k, pv.y - pathDir.y * k, pv.z - pathDir.z * k) });
            }
        } catch (e) { /* player gone */ }
    }
    w.carried.clear();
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

function collidePlayer(pawn, slot, dt) {
    const org = pawn.GetAbsOrigin();
    let pos = v(org.x, org.y, org.z);
    let vel0 = null, vel = null;          // read lazily: most players never come near a wall
    const h = (pawn.IsDucked() || pawn.IsDucking()) ? HULL_DUCK : HULL_STAND;
    let changed = false, standing = null;
    for (const w of walls) {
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
        if (!vel0) vel0 = pawn.GetAbsVelocity();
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
    const far = Math.hypot(pos.x - org.x, pos.y - org.y, pos.z - org.z) > TELEPORT_OVER;
    if (far) pawn.Teleport({ position: pos, velocity: vel });
    else pawn.Move({ position: pos, velocity: vel });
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
        if (dt <= 0) { alive.push(w); continue; }
        w.s += w.speed * dt;
        if (w.s >= pathLen) {
            if (DEBUG) log("wall #" + w.id + " reached the end");
            removeWall(w);
            continue;
        }
        w.carried.clear();
        w.pos = posAt(w.s);
        w.vel = v(pathDir.x * w.speed, pathDir.y * w.speed, pathDir.z * w.speed);
        try { w.ent.Move({ position: w.pos }); } catch (e) { removeWall(w); continue; }
        if (DEBUG) for (const p of w.pieces) Instance.DebugBox({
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

function reset() {
    // template-spawned func_brushes probably survive a CS2 round restart (func_brush is not respawned): remove ours
    killAll();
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
wake();
