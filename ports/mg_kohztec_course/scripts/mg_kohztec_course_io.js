import { Instance, CSPlayerPawn, CSPlayerController, CSGearSlot, Entities, CSDamageTypes } from "cs_script/point_script";

// mg_kohztec_course: CS2 replacements for CS:GO entity behaviour that no longer works, written by the CS2 post-import clean.
// Everything here is driven by `mg_kohztec_course_io_script` -> RunScriptInput <input name>, with the activator passed through.
//
//   PushIn_<n> / PushOut_<n>   replaces the trigger_push brushes (CS:GO "set speed" behaviour)
//   Score_<pts> replaces game_score (ApplyScore)
//   (automatic) replaces game_player_equips without "Use Only" (CS:GO ran them on every spawn, CS2 does not)
//   Name_<x> replaces !activator AddOutput "targetname x"; BhopIn_<k> / BhopOut_<k> the bhop pads; DartLaunch the dart trap

// ---------------------------------------------------------------- shared think loop
/** @type {(() => boolean)[]} each returns true while it still needs ticks */
const THINKERS = [];
let thinking = false;
function wakeThink() { if (!thinking) { thinking = true; Instance.SetNextThink(Instance.GetGameTime()); } }
Instance.SetThink(() => {
    let active = false;
    for (const t of THINKERS) if (t()) active = true;
    if (active) Instance.SetNextThink(Instance.GetGameTime()); else thinking = false;
});

// ---------------------------------------------------------------- trigger_push replacement
// CS2's trigger_push keeps adding velocity every tick while you are inside it, so CS:GO pushes became rocket launchers.
// CS:GO's push simply moved you at the push speed in the push direction. Each former trigger_push is now a
// trigger_multiple that fires PushIn_<id> / PushOut_<id>; while a player is inside, their velocity along the push
// direction is held at the push speed (sideways / other movement is left alone), clamped to sv_maxvelocity (3500).
/** @type {Record<string, { dir: number[], speed: number, mins: number[], maxs: number[] }>} */
const PUSH = {
    "1": {
        "dir": [
            1.0,
            0.0,
            0.0
        ],
        "speed": 100.0,
        "mins": [
            -4504.0,
            3781.0,
            160.0
        ],
        "maxs": [
            -4440.0,
            3837.0,
            162.0
        ]
    },
    "2": {
        "dir": [
            1.0,
            0.0,
            0.0
        ],
        "speed": 100.0,
        "mins": [
            -4504.0,
            3520.0,
            160.0
        ],
        "maxs": [
            -4440.0,
            3576.0,
            162.0
        ]
    },
    "3": {
        "dir": [
            1.0,
            0.0,
            0.0
        ],
        "speed": 100.0,
        "mins": [
            -4504.0,
            2688.0,
            160.0
        ],
        "maxs": [
            -4440.0,
            2744.0,
            162.0
        ]
    },
    "4": {
        "dir": [
            1.0,
            0.0,
            0.0
        ],
        "speed": 100.0,
        "mins": [
            -4504.0,
            2949.0,
            160.0
        ],
        "maxs": [
            -4440.0,
            3005.0,
            162.0
        ]
    }
};
// CS:GO trigger_push on players = base velocity (CTriggerPush::Touch, gamemovement.cpp, player_command.cpp CheckMovingGround):
//  - horizontal push moves the player during their move but is not part of their own velocity, so running, air strafing,
//    friction and the 250 run-speed cap all work on the player's own speed (own + push = total). Emulated here by moving the
//    position by push*dt each tick (hull trace, slides along walls) and leaving the engine's velocity alone.
//  - leaving every push hands the push over as momentum: velocity += (1 + dt/2) * push.
//  - vertical push is an acceleration (v.z += push.z * dt), not a set speed; an upward push on the ground lifts the player
//    1u every tick, so they slide with no friction. CS2 can't unground a player, so ground friction is undone instead: only what
//    this tick actually took off and never past last tick's speed. Assuming the full friction grew speed about 9% a tick wherever the real
//    friction was lower (slides, water), which is what made an up push feel like a forward boost.
const MAX_VELOCITY = 3500;
const FRICTION = 5.2, STOP_SPEED = 80;   // sv_friction, sv_stopspeed
const PUSH_HULLS = [{ mins: { x: -16, y: -16, z: 2 }, maxs: { x: 16, y: 16, z: 72 } },   // standing, then ducked
                    { mins: { x: -16, y: -16, z: 2 }, maxs: { x: 16, y: 16, z: 54 } }];
/** @type {Map<number, Set<string>>} player slot -> push zones the player is in */
const pushBySlot = new Map();
/** @type {Map<number, {x: number, y: number}>} player slot -> horizontal push applied last tick */
const pushBase = new Map();
/** @type {Map<number, number>} player slot -> horizontal speed last tick while an up push holds them on the ground */
const pushGround = new Map();
let pushTime = 0;

/** @param {any} ent @returns {CSPlayerPawn | undefined} */
function toPawn(ent) {
    if (ent instanceof CSPlayerPawn) return ent;
    if (ent instanceof CSPlayerController) return ent.GetPlayerPawn();
    return undefined;
}
function slotOf(pawn) { const c = pawn.GetPlayerController(); return c ? c.GetPlayerSlot() : -1; }
function startPushThink() { if (pushBySlot.size > 0) wakeThink(); }
for (const id of Object.keys(PUSH)) {
    Instance.OnScriptInput("PushIn_" + id, ({ activator }) => {
        const pawn = toPawn(activator);
        if (!pawn || !pawn.IsValid()) return;
        const slot = slotOf(pawn);
        if (slot < 0) return;
        if (!pushBySlot.has(slot)) pushBySlot.set(slot, new Set());
        pushBySlot.get(slot).add(id);
        startPushThink();
    });
    Instance.OnScriptInput("PushOut_" + id, ({ activator }) => {
        const pawn = toPawn(activator);
        if (!pawn || !pawn.IsValid()) return;
        const zones = pushBySlot.get(slotOf(pawn));
        if (zones) zones.delete(id);   // the think loop hands over the momentum once the set is empty
    });
}
function inside(pos, z) {
    const m = 24;   // a little slack: the player box sticks out of the trigger before EndTouch fires
    return pos.x > z.mins[0] - m && pos.x < z.maxs[0] + m && pos.y > z.mins[1] - m && pos.y < z.maxs[1] + m && pos.z > z.mins[2] - 80 && pos.z < z.maxs[2] + m;
}
function clampV(a) { return Math.max(-MAX_VELOCITY, Math.min(MAX_VELOCITY, a)); }
/** Move the hull from pos by d, sliding along what it hits (like the engine's own move). @returns {{x: number, y: number, z: number} | undefined} */
function pushMove(pawn, pos, d) {
    for (const hull of PUSH_HULLS) {
        let start = pos, ex = d.x, ey = d.y, ez = d.z, moved = false, solid = false;
        for (let i = 0; i < 3; i++) {
            const tr = Instance.TraceBox({ mins: hull.mins, maxs: hull.maxs, start, end: { x: start.x + ex, y: start.y + ey, z: start.z + ez },
                                           ignoreEntity: pawn, ignorePlayers: true });
            if (tr.startedInSolid) { solid = !moved; break; }
            const n = tr.normal;
            start = tr.didHit ? { x: tr.end.x + n.x * 0.03, y: tr.end.y + n.y * 0.03, z: tr.end.z + n.z * 0.03 } : tr.end;
            moved = true;
            if (!tr.didHit || tr.fraction >= 1) break;
            const rem = 1 - tr.fraction; ex *= rem; ey *= rem; ez *= rem;
            const into = ex * n.x + ey * n.y + ez * n.z;
            if (into < 0) { ex -= into * n.x; ey -= into * n.y; ez -= into * n.z; }
            if (Math.abs(ex) + Math.abs(ey) + Math.abs(ez) < 0.01) break;
        }
        if (!solid) return moved ? start : undefined;
    }
    return undefined;
}
THINKERS.push(() => {
    const now = Instance.GetGameTime();
    let dt = now - pushTime; pushTime = now;
    if (!(dt > 0.001 && dt < 0.1)) dt = 1 / 64;
    for (const [slot, zones] of pushBySlot) {
        const pawn = Instance.GetPlayerController(slot)?.GetPlayerPawn();
        if (!pawn || !pawn.IsValid() || !pawn.IsAlive()) { pushBySlot.delete(slot); pushBase.delete(slot); pushGround.delete(slot); continue; }
        const pos = pawn.GetAbsOrigin();
        for (const id of [...zones]) if (!inside(pos, PUSH[id])) zones.delete(id);   // safety net if EndTouch was missed (e.g. trigger disabled)
        const v = pawn.GetAbsVelocity();
        if (zones.size === 0) {   // out of every push: the push becomes the player's own momentum
            const b = pushBase.get(slot), f = 1 + dt * 0.5;
            if (b && (b.x || b.y)) pawn.Move({ velocity: { x: clampV(v.x + b.x * f), y: clampV(v.y + b.y * f), z: v.z } });
            pushBySlot.delete(slot); pushBase.delete(slot); pushGround.delete(slot); continue;
        }
        let bx = 0, by = 0, bz = 0;
        for (const id of zones) { const zone = PUSH[id]; bx += zone.speed * zone.dir[0]; by += zone.speed * zone.dir[1]; bz += zone.speed * zone.dir[2]; }
        bx = clampV(bx); by = clampV(by); bz = clampV(bz);
        /** @type {{position?: {x: number, y: number, z: number}, velocity?: {x: number, y: number, z: number}}} */
        const mv = {};
        const onGround = pawn.GetGroundEntity() !== undefined;
        if (bz !== 0 && !onGround) mv.velocity = { x: v.x, y: v.y, z: clampV(v.z + bz * dt) };
        if (bz > 0 && onGround) {   // lifted off the ground in CS:GO: undo this tick's ground friction
            const s = Math.hypot(v.x, v.y), last = pushGround.get(slot) ?? s;
            const loss = Math.max(last, STOP_SPEED) * FRICTION * dt, s0 = Math.min(last, s + loss);   // never faster than last tick
            if (s > 0.1 && s0 > s) mv.velocity = { x: v.x * s0 / s, y: v.y * s0 / s, z: v.z };
            pushGround.set(slot, Math.max(s, s0));
        } else pushGround.delete(slot);
        if (bx || by) { const p = pushMove(pawn, pos, { x: bx * dt, y: by * dt, z: 0 }); if (p) mv.position = p; }
        pushBase.set(slot, { x: bx, y: by });
        if (mv.position || mv.velocity) pawn.Move(mv);
    }
    return pushBySlot.size > 0;
});

// ---------------------------------------------------------------- game_score replacement (entity removed in CS2)
// Outputs that fired <game_score>.ApplyScore now fire Score_<points>; the activator's scoreboard score goes up.
for (const pts of [100]) {
    Instance.OnScriptInput("Score_" + pts, ({ activator }) => {
        const pawn = activator instanceof CSPlayerPawn ? activator : undefined;
        const ctrl = pawn ? pawn.GetPlayerController() : (activator instanceof CSPlayerController ? activator : undefined);
        if (ctrl && ctrl.IsValid()) ctrl.AddScore(pts);
    });
}

// ---------------------------------------------------------------- spawn equips (game_player_equip without "Use Only")
// CS:GO ran these on every spawn ("Strip First" = start with nothing but their items). CS2 doesn't, so each (re)spawning
// player is handled one tick after OnPlayerReset (after CS2 has handed out its default loadout).
/** @type {{ strip: boolean, items: string[] }[]} */
const SPAWN_EQUIPS = [{"strip": false, "items": ["weapon_knife", "weapon_usp_silencer"]}];
/** @type {Set<CSPlayerPawn>} */
const spawnQueue = new Set();
Instance.OnPlayerReset(({ player }) => {
    noFall.delete(slotOf(player));
    if (player && player.IsValid()) { spawnQueue.add(player); wakeThink(); }
});
THINKERS.push(() => {
    for (const pawn of spawnQueue) {
        spawnQueue.delete(pawn);
        if (!pawn.IsValid() || !pawn.IsAlive()) continue;
        for (const eq of SPAWN_EQUIPS) {
            if (eq.strip) pawn.DestroyWeapons();
            for (const item of eq.items) {
                if (!item.startsWith("item_") && (item === "weapon_knife" ? pawn.FindWeaponBySlot(CSGearSlot.KNIFE) : pawn.FindWeapon(item))) continue;
                pawn.GiveNamedItem(item, false);
            }
        }
    }
    return false;
});

// ---------------------------------------------------------------- player names (CS:GO: !activator AddOutput "targetname x")
// CS2 ignores that AddOutput on players; the outputs now send Name_<x>, so the filter_activator_name filters see the name.
for (const n of ["active", "default", "eLeftM3", "eRightM3", "left", "normal", "platform", "pro", "right"]) {
    Instance.OnScriptInput("Name_" + n, ({ activator }) => {
        if (activator instanceof CSPlayerPawn && activator.IsValid()) { activator.SetEntityName(n); recheckFilters(activator, n); }
    });
}

// ---------------------------------------------------------------- bhop pads: 0.2 s on one pad sends that player back to room_1
const BHOP_TIME = 0.2;
/** @type {Map<CSPlayerPawn, Map<number, number>>} player -> pad -> time they stepped on it */
const bhopOn = new Map();
for (let k = 1; k <= 8; k++) {
    Instance.OnScriptInput("BhopIn_" + k, ({ activator }) => {
        if (!(activator instanceof CSPlayerPawn) || !activator.IsValid()) return;
        /** @type {Map<number, number>} */
        const pads = bhopOn.get(activator) ?? new Map();
        pads.set(k, Instance.GetGameTime());
        bhopOn.set(activator, pads);
        wakeThink();
    });
    Instance.OnScriptInput("BhopOut_" + k, ({ activator }) => {
        if (activator instanceof CSPlayerPawn) bhopOn.get(activator)?.delete(k);
    });
}
THINKERS.push(() => {
    const now = Instance.GetGameTime();
    for (const [pawn, pads] of bhopOn) {
        if (!pawn.IsValid() || !pawn.IsAlive() || pads.size === 0) { bhopOn.delete(pawn); continue; }
        for (const t of pads.values()) {
            if (now - t < BHOP_TIME) continue;
            const dest = Entities.FindByName("room_1")[0];
            bhopOn.delete(pawn);
            if (dest) pawn.Teleport({ position: dest.GetAbsOrigin(), angles: dest.GetAbsAngles(), velocity: { x: 0, y: 0, z: 0 } });
            break;
        }
    }
    return bhopOn.size > 0;
});

// ---------------------------------------------------------------- dart trap (CS:GO: physics-only trigger_push, speed 1000)
// The timer fires DartLaunch just after each ForceSpawn: every dart still resting in a launch slot is thrown across.
const DART_SPEED = 1000;
const DARTS = ["4", "5", "6"].flatMap(n => ["mg_kohztec_course_dart_trap_" + n, "mg_kohztec_course_dart_trap_" + n + "_n"]);
Instance.OnScriptInput("DartLaunch", () => {
    for (const name of DARTS) {
        for (const ent of Entities.FindByName(name)) {
            const o = ent.GetAbsOrigin(), v = ent.GetAbsVelocity();
            if (Math.hypot(v.x, v.y) > 100 || o.x < 1780 || o.x > 1932) continue;
            const dir = o.y > 12 && o.y < 60 ? -1 : o.y > -268 && o.y < -220 ? 1 : 0;
            if (dir) ent.Teleport({ velocity: { x: 0, y: dir * DART_SPEED, z: 0 } });
        }
    }
});

// ---------------------------------------------------------------- no fall damage under the boulder shaft
// The trapdoor teleports players to the top of a shaft over the boulder tunnel, a 1040 u drop. CS:GO had a sheet of real water on the tunnel floor.
// CS:GO set filter_falldmg (no fall damage) on everyone who walked through the start arch, until they died; NoFall is that touch.
// SOFT_LANDINGS covers players who got past the arch another way (noclip, a late spawn).
/** @type {Set<number>} */
const noFall = new Set();   // player slots
Instance.OnScriptInput("NoFall", ({ activator }) => { const s = activator instanceof CSPlayerPawn ? slotOf(activator) : -1; if (s >= 0) noFall.add(s); });
const SOFT_LANDINGS = [
    { mins: [-1600, -4288, -1520], maxs: [-384, -3968, -860] },     // boulder tunnel under the shaft
    { mins: [-672, -1936, 20], maxs: [-128, -1440, 200] },          // pool under the left / right drop
];
Instance.OnModifyPlayerDamage(({ player, damageTypes }) => {
    if (!(damageTypes & CSDamageTypes.FALL)) return;
    if (noFall.has(slotOf(player))) return { abort: true };
    const o = player.GetAbsOrigin(), p = [o.x, o.y, o.z];
    if (SOFT_LANDINGS.some(b => p.every((v, k) => v >= b.mins[k] && v <= b.maxs[k]))) return { abort: true };
});

// ---------------------------------------------------------------- filtered triggers the player is already inside
// CS:GO checked a trigger's filter on every touch; CS2 checks it on entry. When Name_<x> names a player, the triggers wanting that name are checked here.
// offset: landmark teleport (position shifted, speed and view kept); dest alone: speed 0, the destination's view. damage: the bhop pads (200 and no
// teleport in CS:GO; skink52: 25 and back to the ramp).
/** @type {{ name: string, mins: number[], maxs: number[], damage?: number, dest?: string, offset?: number[] }[]} */
const FILTERED = [
    {"name": "eLeftM3", "mins": [-4608.0, 3424.0, -480.0], "maxs": [-2816.0, 3936.0, 480.0], "dest": "port_shift_r", "offset": [0.0, -832.0, 0.0]},
    {"name": "eRightM3", "mins": [-4608.0, 2592.0, -480.0], "maxs": [-2816.0, 3104.0, 480.0], "dest": "port_shift_l", "offset": [0.0, 832.0, 0.0]},
    {"name": "active", "mins": [568.0, -697.0, 479.89], "maxs": [1312.0, -696.0, 522.0], "dest": "mg_kohztec_course_tele_b2"},
    {"name": "active", "mins": [568.01, -1007.99, 479.89], "maxs": [1312.01, -1006.99, 522.0], "dest": "mg_kohztec_course_tele_b2"},
    {"name": "active", "mins": [2176.0, 1232.0, 210.0], "maxs": [2224.0, 1280.0, 212.0], "damage": 25.0, "dest": "port_bhop_back"},
    {"name": "active", "mins": [1968.0, 896.0, 227.0], "maxs": [2016.0, 944.0, 229.0], "damage": 25.0, "dest": "port_bhop_back"},
    {"name": "active", "mins": [2096.0, 1072.0, 164.0], "maxs": [2144.0, 1120.0, 166.0], "damage": 25.0, "dest": "port_bhop_back"},
    {"name": "active", "mins": [1904.0, 544.0, 132.0], "maxs": [2288.0, 592.0, 134.0], "damage": 25.0, "dest": "port_bhop_back"},
    {"name": "active", "mins": [2048.0, 652.0, 164.0], "maxs": [2096.0, 700.0, 166.0], "damage": 25.0, "dest": "port_bhop_back"},
    {"name": "active", "mins": [2144.0, 776.0, 196.0], "maxs": [2192.0, 824.0, 198.0], "damage": 25.0, "dest": "port_bhop_back"},
];
/** @param {CSPlayerPawn} pawn @param {string} name */
function recheckFilters(pawn, name) {
    if (!pawn.IsAlive()) return;
    const o = pawn.GetAbsOrigin(), lo = [o.x - 16, o.y - 16, o.z], hi = [o.x + 16, o.y + 16, o.z + 72];
    for (const t of FILTERED) {
        if (t.name !== name || !t.mins.every((v, k) => hi[k] > v && lo[k] < t.maxs[k])) continue;
        const hit = Math.min(t.damage ?? 0, pawn.GetHealth() - 1);   // never the last hit point
        if (hit > 0) pawn.TakeDamage({ damage: hit });
        if (t.offset) pawn.Teleport({ position: { x: o.x + t.offset[0], y: o.y + t.offset[1], z: o.z + t.offset[2] } });
        else {
            const d = Entities.FindByName(t.dest ?? "")[0];
            if (d) pawn.Teleport({ position: d.GetAbsOrigin(), angles: d.GetAbsAngles(), velocity: { x: 0, y: 0, z: 0 } });
        }
        return;
    }
}
