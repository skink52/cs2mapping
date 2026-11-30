// ---------------------------------------------------------------- player names (CS:GO: !activator AddOutput "targetname x")
// CS2 ignores that AddOutput on players; the outputs now send Name_<x>, so the filter_activator_name filters see the name.
for (const n of __NAMES__) {
    Instance.OnScriptInput("Name_" + n, ({ activator }) => {
        if (activator instanceof CSPlayerPawn && activator.IsValid()) activator.SetEntityName(n);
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
