// trainface_push.js: experiment for the trainface_test map (tools/tests/make_trainface_test.py). The trains stay real, solid
// func_tracktrains moved by the engine; this script only keeps players out of the way of each train's LEADING face, which is the only
// face that catches players in CS2 (in game, 21 Dec 2026). Every tick, per train:
//   - its velocity comes from how far it moved since the last tick (axis-aligned movement assumed: the biggest axis leads);
//   - a player overlapping the train's box on the other two axes, whose near side is within one tick of travel (plus a margin) in
//     front of the leading face, or slightly inside it, is moved to sit just ahead of where that face will be next tick, and given the
//     train's speed along that axis;
//   - nothing else: the trailing face, the sides and the top are the engine's own (they don't catch).
// All the trains are solid up to their drawn faces: the look-ahead alone keeps players clear (an inset solid core, tried first, let
// players stand in the gap while the train was stopped). Status: in-game verified on trainface_test, listen server (skink52, 21 Dec 2026).
import { Instance, Entities } from "cs_script/point_script";

const DEBUG = false;
const HULL_HALF = 16, HULL_STAND = 72, HULL_DUCK = 54;
const LOOK = 6;          // extra units ahead of one tick of travel that count as "about to be hit"
const SKIN = 1;          // where a pushed player is put: this far ahead of the face's next-tick position
const MIN_SPEED = 1;     // u/s below which a train counts as stopped

// box = the drawn extent (relative to the train's origin), the part the player must stay in front of
const TRAINS = [
    { name: "wall", box: { mins: [-16, -96, 0], maxs: [16, 96, 48] } },
    { name: "core_plat", box: { mins: [-64, -64, 0], maxs: [64, 64, 40] } },
    { name: "autostart", box: { mins: [-16, -16, 0], maxs: [16, 16, 32] } },
    { name: "ledge1", box: { mins: [-48, -32, 0], maxs: [48, 32, 16] } },
    { name: "ledge2", box: { mins: [-48, -32, 0], maxs: [48, 32, 16] } },
    { name: "ledge3", box: { mins: [-48, -32, 0], maxs: [48, 32, 16] } },
];

const last = new Map();   // name -> {ent, pos, t}

function comp(v, a) { return a === 0 ? v.x : a === 1 ? v.y : v.z; }
function withComp(v, a, x) { return { x: a === 0 ? x : v.x, y: a === 1 ? x : v.y, z: a === 2 ? x : v.z }; }

function trainMotion(t, now) {
    const ent = Entities.FindByName(t.name)[0];
    if (!ent || !ent.IsValid()) { last.delete(t.name); return null; }
    const pos = ent.GetAbsOrigin();
    const prev = last.get(t.name);
    last.set(t.name, { ent, pos, t: now });
    if (!prev || prev.ent !== ent || now - prev.t <= 0 || now - prev.t > 0.25) return null;   // new entity (round restart) or a gap
    const dt = now - prev.t;
    const vel = { x: (pos.x - prev.pos.x) / dt, y: (pos.y - prev.pos.y) / dt, z: (pos.z - prev.pos.z) / dt };
    let a = 0;
    for (let k = 1; k < 3; k++) if (Math.abs(comp(vel, k)) > Math.abs(comp(vel, a))) a = k;
    const speed = Math.abs(comp(vel, a));
    if (speed < MIN_SPEED) return null;
    return { pos, a, s: comp(vel, a) > 0 ? 1 : -1, speed, dt };
}

function push(t, mo, pawn) {
    const p = pawn.GetAbsOrigin();
    const h = (pawn.IsDucked() || pawn.IsDucking()) ? HULL_DUCK : HULL_STAND;
    const pmin = [p.x - HULL_HALF, p.y - HULL_HALF, p.z], pmax = [p.x + HULL_HALF, p.y + HULL_HALF, p.z + h];
    const o = [mo.pos.x, mo.pos.y, mo.pos.z];
    const bmin = [0, 1, 2].map((k) => o[k] + t.box.mins[k]), bmax = [0, 1, 2].map((k) => o[k] + t.box.maxs[k]);
    for (let k = 0; k < 3; k++) {
        if (k === mo.a) continue;
        if (pmax[k] <= bmin[k] + 0.5 || pmin[k] >= bmax[k] - 0.5) return false;   // beside, above or below it: the engine's job
    }
    const a = mo.a, s = mo.s;
    const face = s > 0 ? bmax[a] : bmin[a];
    const near = s > 0 ? pmin[a] : pmax[a];
    const step = mo.speed * mo.dt;
    const gap = s * (near - face);                       // how far ahead of the leading face the player's near side is
    if (gap > step + LOOK || gap < -(HULL_HALF + 8)) return false;   // well ahead, or already deep inside (behind its front)
    const want = face + s * (step + SKIN);                // near side goes here: ahead of the face's next-tick position
    const pv = pawn.GetAbsVelocity();
    const vAlong = s * Math.max(s * comp(pv, a), mo.speed);
    const shift = s * Math.max(0, s * (want - near));
    const pos = withComp(p, a, comp(p, a) + shift);
    if (shift > 0) pawn.Teleport({ position: pos, velocity: withComp(pv, a, vAlong) });
    else pawn.Teleport({ velocity: withComp(pv, a, vAlong) });
    if (DEBUG) Instance.DebugScreenText({ text: t.name + " push " + shift.toFixed(1), x: 0.1, y: 0.2, duration: 0.1 });
    return true;
}

Instance.SetThink(() => {
    const now = Instance.GetGameTime();
    try {
        const moving = [];
        for (const t of TRAINS) { const mo = trainMotion(t, now); if (mo) moving.push([t, mo]); }
        if (moving.length) {
            for (const c of Instance.GetAllPlayerControllers()) {
                try {
                    const pawn = c.GetPlayerPawn();
                    if (!pawn || !pawn.IsValid() || !pawn.IsAlive() || pawn.IsNoclipping()) continue;
                    for (const [t, mo] of moving) if (push(t, mo, pawn)) break;
                } catch (e) { /* one player's error must not stop the rest */ }
            }
        }
    } finally { Instance.SetNextThink(now); }
});
Instance.SetNextThink(Instance.GetGameTime());
