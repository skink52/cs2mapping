// trainpush.js: the cs_script for tools/trainpush.py. Copy it into the addon (scripts/<name>.js); the tool writes the table.
// The trains stay real, solid func_tracktrains moved by the engine. In CS2 such a train catches a player only on the face it is moving
// towards (in game, 21 Dec 2026), so this script handles that face alone. Every tick, for every entity named in the table:
//   - its velocity is how far it moved since the last tick; the biggest axis is the one it leads with (axis-aligned movement);
//   - a player overlapping one of its boxes on the other two axes, whose near side is less than one tick of travel plus LOOK in front of
//     that box's leading face (or a little inside it), is moved to just ahead of where the face will be next tick and given the train's
//     speed along that axis;
//   - CHECK_WORLD: the move is traced first (TraceBox from where he is to the pushed spot, raised 0.5 u off the floor, players and this
//     train ignored); with a wall or another train in the way the push is not made, and the train then catches him as a plain train
//     would, until it stops or turns back (give it Block Damage if that must hurt). He is never pushed through anything;
//   - the trailing face, the sides and the top are left to the engine: they don't catch.
// Templated copies of a train (point_template with Preserve Entity Names) are all handled: every entity with the name is.
// Status: the approach is in-game verified on tools/tests/make_trainface_test.py's map (listen server, skink52, 21 Dec 2026); this
// template with its world check is simulated (tools/tests/trainpush_sim.mjs), not yet seen in game.
import { Instance, Entities, Console } from "cs_script/point_script";

const DEBUG = false;          // on-screen text per push, console line per skipped push
const HULL_HALF = 16, HULL_STAND = 72, HULL_DUCK = 54;
const LOOK = 6;               // units ahead of one tick of travel that count as "about to be hit"
const SKIN = 1;               // a pushed player's near side goes this far ahead of the face's next-tick position
const MIN_SPEED = 1;          // u/s below which a train counts as stopped
const MAX_GAP_DT = 0.25;      // a longer gap between ticks (or a teleport) starts the train's history again
const CHECK_WORLD = true;     // never push a player into the world

// @trainpush-begin
const TABLE = {"version": 1, "trains": []};
// @trainpush-end

const hist = new Map();       // entity -> {pos, t}

function log(s) { Console.Log("[trainpush] " + s); }
function comp(v, a) { return a === 0 ? v.x : a === 1 ? v.y : v.z; }
function withComp(v, a, x) { return { x: a === 0 ? x : v.x, y: a === 1 ? x : v.y, z: a === 2 ? x : v.z }; }

function motion(ent, now) {
    const pos = ent.GetAbsOrigin();
    const prev = hist.get(ent);
    hist.set(ent, { pos, t: now });
    if (!prev || now - prev.t <= 0 || now - prev.t > MAX_GAP_DT) return null;
    const dt = now - prev.t;
    const vel = { x: (pos.x - prev.pos.x) / dt, y: (pos.y - prev.pos.y) / dt, z: (pos.z - prev.pos.z) / dt };
    let a = 0;
    for (let k = 1; k < 3; k++) if (Math.abs(comp(vel, k)) > Math.abs(comp(vel, a))) a = k;
    const speed = Math.abs(comp(vel, a));
    if (speed < MIN_SPEED || speed * dt > 512) return null;   // stopped, or teleported (TeleportToPathTrack)
    return { pos, a, s: comp(vel, a) > 0 ? 1 : -1, speed, dt };
}

// how far along the train's axis the player must move to clear this box's leading face (0: not in its way)
function shiftFor(piece, mo, pmin, pmax) {
    const o = [mo.pos.x, mo.pos.y, mo.pos.z];
    const bmin = [0, 1, 2].map((k) => o[k] + piece.mins[k]), bmax = [0, 1, 2].map((k) => o[k] + piece.maxs[k]);
    for (let k = 0; k < 3; k++) {
        if (k === mo.a) continue;
        if (pmax[k] <= bmin[k] + 0.5 || pmin[k] >= bmax[k] - 0.5) return 0;   // beside, above or below it: the engine's job
    }
    const a = mo.a, s = mo.s;
    const face = s > 0 ? bmax[a] : bmin[a];
    const near = s > 0 ? pmin[a] : pmax[a];
    const step = mo.speed * mo.dt;
    const gap = s * (near - face);
    if (gap > step + LOOK || gap < -(HULL_HALF + 8)) return 0;         // well ahead of it, or deep inside (behind its front)
    return Math.max(0, step + SKIN - gap);
}

// the swept hull from where the player is to the pushed spot, against everything but players and this train (he may already touch it):
// anything in the way (a wall, another train) and the push is not made
function worldBlocked(pawn, from, to, h, trainEnt) {
    if (!CHECK_WORLD) return false;
    try {
        const tr = Instance.TraceBox({ mins: { x: -HULL_HALF, y: -HULL_HALF, z: 0 }, maxs: { x: HULL_HALF, y: HULL_HALF, z: h },
            start: { x: from.x, y: from.y, z: from.z + 0.5 }, end: { x: to.x, y: to.y, z: to.z + 0.5 },
            ignorePlayers: true, ignoreEntity: [pawn, trainEnt] });
        return !!(tr && (tr.startedInSolid || (tr.didHit && tr.fraction < 0.999)));
    } catch (e) { return false; /* no trace: push anyway */ }
}

function handle(pawn, moving) {
    const p = pawn.GetAbsOrigin();
    const h = (pawn.IsDucked() || pawn.IsDucking()) ? HULL_DUCK : HULL_STAND;
    const pmin = [p.x - HULL_HALF, p.y - HULL_HALF, p.z], pmax = [p.x + HULL_HALF, p.y + HULL_HALF, p.z + h];
    let best = null;
    for (const [t, ent, mo] of moving) {
        let sh = 0;
        for (const piece of t.pieces) sh = Math.max(sh, shiftFor(piece, mo, pmin, pmax));
        if (sh > 0 && (!best || sh > best.sh)) best = { t, ent, mo, sh };
    }
    if (!best) return;
    const { a, s, speed } = best.mo;
    const pv = pawn.GetAbsVelocity();
    const vel = withComp(pv, a, s * Math.max(s * comp(pv, a), speed));
    const pos = withComp(p, a, comp(p, a) + s * best.sh);
    if (worldBlocked(pawn, p, pos, h, best.ent)) {
        if (DEBUG) log("push into the world skipped: " + best.t.name + " at " + Math.round(pos.x) + " " + Math.round(pos.y) + " " + Math.round(pos.z));
        return;
    }
    pawn.Teleport({ position: pos, velocity: vel });
    if (DEBUG) Instance.DebugScreenText({ text: best.t.name + " push " + best.sh.toFixed(1), x: 0.1, y: 0.2, duration: 0.1 });
}

Instance.SetThink(() => {
    const now = Instance.GetGameTime();
    try {
        const moving = [], live = new Set();
        for (const t of TABLE.trains) {
            let ents = [];
            try { ents = Entities.FindByName(t.name); } catch (e) { ents = []; }
            for (const ent of ents) {
                if (!ent || !ent.IsValid()) continue;
                live.add(ent);
                const mo = motion(ent, now);
                if (mo) moving.push([t, ent, mo]);
            }
        }
        for (const ent of [...hist.keys()]) if (!live.has(ent)) hist.delete(ent);   // removed, or replaced at round start
        if (moving.length) {
            for (const c of Instance.GetAllPlayerControllers()) {
                try {
                    const pawn = c.GetPlayerPawn();
                    if (!pawn || !pawn.IsValid() || !pawn.IsAlive() || pawn.IsNoclipping()) continue;
                    handle(pawn, moving);
                } catch (e) { /* one player's error must not stop the rest */ }
            }
        }
    } catch (e) { log("error: " + e); }
    finally { Instance.SetNextThink(now); }
});
Instance.SetNextThink(Instance.GetGameTime());
