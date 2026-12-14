import { Instance, Console, Entities, CSPlayerPawn, CSPlayerController, CSGearSlot, CSDamageTypes } from "cs_script/point_script";

// mg_damons_headshot: CS2 replacements for CS:GO entity behaviour that no longer works, written by the CS2 post-import clean.
// Everything here is driven by `mg_damons_headshot_io_script` -> RunScriptInput <input name>, with the activator passed through.
//
//   Cmd_<n>     replaces point_servercommand (chat messages / cvars)
//   (automatic) replaces game_player_equips without "Use Only" (CS:GO ran them on every spawn, CS2 does not)
//   Weapon_<weapon> / Equip / SweepEquip   replace logic_case_weapon's AddOutput "weapon_x 1" on weapon_equip
//   DestT_<dest> / DestCT_<dest> / TeleOn / TeleOff   replace random_arena_case's AddOutput "target ..." on the teleporters
//   RoundSetup  (logic_auto OnMapSpawn, and the script's own round start) the round's weapon, song, fade and arena: was the logic_auto's
//               PickRandom on three logic_cases plus timed outputs (skink52 13 Dec: players often not teleported, same arena every time)
//   NoFall      backs up !activator SetDamageFilter falldmgoff (no fall damage after touching the spawn triggers)
//   (automatic) round start: trigger states put back, songs stopped

/** @type {Set<CSPlayerPawn>} pawns given the falldmgoff filter this life */
const noFall = new Set();

// ---------------------------------------------------------------- shared think loop
/** @type {(() => boolean)[]} each returns true while it still needs ticks */
const THINKERS = [];
let thinking = false;
let rewake = false;             // woken from inside a thinker (a pending step turning TeleOn on): keep the loop going
function wakeThink() { if (!thinking) { thinking = true; Instance.SetNextThink(Instance.GetGameTime()); } else rewake = true; }
Instance.SetThink(() => {
    let active = false;
    rewake = false;
    for (const t of THINKERS) if (t()) active = true;
    if (active || rewake) Instance.SetNextThink(Instance.GetGameTime()); else thinking = false;
});

// ---------------------------------------------------------------- point_servercommand replacement
// CS2 servers block most point_servercommand commands, so the map's chat messages / cvars are sent from script instead.
/** @type {string[]} */
const COMMANDS = [
    "mp_damage_headshot_only 1",
    "sv_enablebunnyhopping 1",
    "sv_airaccelerate 150",
    "sv_staminajumpcost 0",
    "sv_staminalandcost 0",
    "mp_freezetime 0"
];
COMMANDS.forEach((cmd, i) => {
    Instance.OnScriptInput("Cmd_" + i, () => { Console.ServerCommand(cmd); });
});

// ---------------------------------------------------------------- spawn equips (game_player_equip without "Use Only")
// CS:GO ran these on every spawn ("Strip First" = start with nothing but their items). CS2 doesn't, so each (re)spawning
// player is handled one tick after OnPlayerReset (after CS2 has handed out its default loadout).
/** @type {{ strip: boolean, items: string[] }[]} */
const SPAWN_EQUIPS = [{"strip": true, "items": []}];
/** @type {Set<CSPlayerPawn>} */
const spawnQueue = new Set();
Instance.OnPlayerReset(({ player }) => {
    noFall.delete(player);                                   // falldmgoff lasted until respawn (see "no fall damage")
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

// ---------------------------------------------------------------- round weapon (logic_case_weapon -> weapon_equip)
// CS:GO: logic_case_weapon PickRandom at round start added "weapon_<x> 1" to weapon_equip (Use Only + Strip First, knife), and every
// weapontrigger at an arena's arrival point Used it on whoever touched it. CS2 ignores weapon keys added at run time, so the script
// keeps the round's weapon and does the strip + knife + weapon itself.
const WEAPONS = ["weapon_awp", "weapon_deagle", "weapon_elite", "weapon_ak47", "weapon_m4a1", "weapon_m4a1_silencer", "weapon_ump45",
    "weapon_mp5sd", "weapon_tec9", "weapon_nova", "weapon_usp_silencer", "weapon_glock", "weapon_p90", "weapon_sg556"];
let roundWeapon = "";
for (const w of WEAPONS) Instance.OnScriptInput("Weapon_" + w, () => { roundWeapon = w; });

/** @param {CSPlayerPawn} pawn */
function equip(pawn) {
    if (!pawn || !pawn.IsValid() || !pawn.IsAlive()) return;
    pawn.DestroyWeapons();
    pawn.GiveNamedItem("weapon_knife", false);
    if (roundWeapon) pawn.GiveNamedItem(roundWeapon, true);
}
/** @param {any} ent @returns {CSPlayerPawn | undefined} */
function toPawn(ent) {
    if (ent instanceof CSPlayerPawn) return ent;
    if (ent instanceof CSPlayerController) return ent.GetPlayerPawn();
    return undefined;
}
Instance.OnScriptInput("Equip", ({ activator }) => { const p = toPawn(activator); if (p) equip(p); });

/** @returns {CSPlayerPawn[]} */
function livePawns() {
    const out = [];
    for (let slot = 0; slot < 64; slot++) {
        const pawn = Instance.GetPlayerController(slot)?.GetPlayerPawn();
        if (pawn && pawn.IsValid() && pawn.IsAlive()) out.push(pawn);
    }
    return out;
}
/** player hull (32 x 32 x 72 from the feet) touching a box, like a CS:GO trigger touch */
function touching(/** @type {CSPlayerPawn} */ p, /** @type {number[]} */ mins, /** @type {number[]} */ maxs) {
    const o = p.GetAbsOrigin();
    return o.x + 16 >= mins[0] && o.x - 16 <= maxs[0] && o.y + 16 >= mins[1] && o.y - 16 <= maxs[1] && o.z + 72 >= mins[2] && o.z <= maxs[2];
}

// The spawn battle (random_arena_case case 7) enables the spawn-room weapontrigger with everyone already inside it. CS:GO touched
// them all at once; CS2 doesn't re-check players inside a trigger that gets enabled, so this equips them (bounds = CS:GO *3).
const SPAWN_WEAPONTRIGGER = { mins: [3936, 3296, -2144], maxs: [4776, 4896, 996] };
Instance.OnScriptInput("SweepEquip", () => {
    for (const p of livePawns()) if (touching(p, SPAWN_WEAPONTRIGGER.mins, SPAWN_WEAPONTRIGGER.maxs)) equip(p);
});

// ---------------------------------------------------------------- arena teleporters (random_arena_case -> teleporter_for_t / _ct)
// CS:GO: the case set each teleporter's target with AddOutput, and the logic_auto enabled both at 8.05 s with everyone standing in
// the spawn rooms (the teleporters cover the spawn rooms and the shaft under them). CS2 has no run-time target change and doesn't
// teleport players already inside an enabled trigger, so while TeleOn the script teleports each T / CT touching their teleporter
// (bounds = CS:GO brush models *12 / *13) to the round's destination with its angles and no velocity, like trigger_teleport.
// The spawn battle (case 7) sets no destination: CS:GO's teleporters were on with no target for 1.1 s, which did nothing.
const TELE = {
    T: { team: 2, mins: [4128, 3296, -2176], maxs: [4640, 4896, 1000] },
    CT: { team: 3, mins: [4124, 3296, -2176], maxs: [4636, 4896, 1000] }
};
const DESTS = ["sonic_level", "rooftop_level", "kirby_level", "massive_level", "parking_level", "sa2_level"];
/** @type {{ T: string, CT: string }} */
const dest = { T: "", CT: "" };
let teleOn = false;
for (const d of DESTS) {
    Instance.OnScriptInput("DestT_" + d + "_t", () => { dest.T = d + "_t"; });
    Instance.OnScriptInput("DestCT_" + d + "_ct", () => { dest.CT = d + "_ct"; });
}
Instance.OnScriptInput("TeleOn", () => { teleOn = true; wakeThink(); });
Instance.OnScriptInput("TeleOff", () => { teleOn = false; });
THINKERS.push(() => {
    if (!teleOn) return false;
    for (const side of /** @type {("T" | "CT")[]} */ (["T", "CT"])) {
        const name = dest[side];
        if (!name) continue;
        const target = Entities.FindByName(name)[0];
        if (!target || !target.IsValid()) continue;
        const box = TELE[side];
        for (const p of livePawns()) {
            if (p.GetTeamNumber() !== box.team || !touching(p, box.mins, box.maxs)) continue;
            p.Teleport({ position: target.GetAbsOrigin(), angles: target.GetAbsAngles(), velocity: { x: 0, y: 0, z: 0 } });
            if (!teleported.has(p)) { teleported.add(p); Console.Log("[damons] teleported a " + side + " to " + name); }
        }
    }
    return true;
});

// ---------------------------------------------------------------- no fall damage (filter_damage_type falldmgoff)
// The spawn-room triggers give every player the falldmgoff filter (everything but fall damage) for the rest of their life. CS2 may
// not honour SetDamageFilter on players, so the script blocks their fall damage too, until they respawn (OnPlayerReset above).
Instance.OnScriptInput("NoFall", ({ activator }) => { const p = toPawn(activator); if (p) noFall.add(p); });
Instance.OnModifyPlayerDamage(({ player, damageTypes }) => {
    if ((damageTypes & CSDamageTypes.FALL) !== 0 && noFall.has(player)) return { abort: true };
});

// ---------------------------------------------------------------- round setup (weapon, song, fade, arena)
// CS:GO: logic_auto OnMapSpawn -> logic_case_weapon / random_music_case PickRandom at 0 s, fade_1 + fade_sound at 7.1 s,
// random_arena_case PickRandom at 8 s, teleporters on at 8.05 s. In CS2 that chain left players unteleported (worse on CT) and kept
// picking the same arena (skink52, 13 Dec 2026), so the script runs it: on RunScriptInput RoundSetup from the logic_auto and on its own
// round start, whichever comes first (once per round). The arena is sent to random_arena_case as InValue 1..7, so the case's own
// outputs (DestT/DestCT, the spawn battle's triggers, alarm, SweepEquip) still run from the map; 1..6 also set the destination here.
// No arena twice in a row. Each pick and each teleport is written to the console ("[damons]").
const ARENAS = ["sonic_level", "rooftop_level", "kirby_level", "massive_level", "parking_level", "sa2_level", "spawn battle"];
/** @type {{ at: number, fn: () => void }[]} */
const pending = [];
let lastSetup = -1e9;
let lastArena = 0;
/** @type {Set<CSPlayerPawn>} */
const teleported = new Set();
/** @param {number} delay @param {() => void} fn */
function later(delay, fn) { pending.push({ at: Instance.GetGameTime() + delay, fn }); wakeThink(); }
THINKERS.push(() => {
    const now = Instance.GetGameTime();
    for (let i = pending.length - 1; i >= 0; i--) {
        if (pending[i].at > now) continue;
        const fn = pending[i].fn; pending.splice(i, 1); fn();
    }
    return pending.length > 0;
});
/** @param {number} n @returns {number} 0..n-1 */
function rand(n) { return Math.min(n - 1, Math.floor(Math.random() * n)); }
/** @param {string} source */
function roundSetup(source) {
    const now = Instance.GetGameTime();
    if (now - lastSetup < 5) return;
    lastSetup = now;
    roundWeapon = WEAPONS[rand(WEAPONS.length)];
    const song = SONGS[rand(SONGS.length)];
    Entities.FireInput({ name: song, input: "PlaySound" });
    let arena = 1 + rand(ARENAS.length - 1);
    if (arena >= lastArena && lastArena > 0) arena++;          // 1..7 without the last one
    lastArena = arena;
    Console.Log("[damons] round setup (" + source + "): " + roundWeapon + ", " + song + ", arena " + arena + " " + ARENAS[arena - 1]);
    Entities.FireInput({ name: "fade_1", input: "Fade", delay: 7.1 });
    Entities.FireInput({ name: "fade_sound", input: "PlaySound", delay: 7.1 });
    later(8, () => {
        if (arena <= 6) { dest.T = DESTS[arena - 1] + "_t"; dest.CT = DESTS[arena - 1] + "_ct"; }
        Entities.FireInput({ name: "random_arena_case", input: "InValue", value: String(arena) });
    });
    later(8.05, () => { if (arena <= 6) { teleOn = true; wakeThink(); } });
}
Instance.OnScriptInput("RoundSetup", () => { roundSetup("logic_auto"); });

// ---------------------------------------------------------------- round start
// Round setup (above) runs from here and from the logic_auto. The script also puts the trigger states back (no-ops when CS2 respawned
// them), stops the songs at round restart and cancels the previous round's pending steps.
const SONGS = ["shadowsong", "kirbysong1", "kirbysong2", "shadowsong2", "ratchetsong", "nakedsong"];
Instance.OnBeginRoundRestart(() => {
    teleOn = false; dest.T = ""; dest.CT = ""; roundWeapon = ""; noFall.clear();
    for (const s of SONGS) Entities.FireInput({ name: s, input: "StopSound" });
    pending.length = 0; lastSetup = -1e9; teleported.clear();
});
Instance.OnRoundStart(() => {
    roundSetup("round start");
    Entities.FireInput({ name: "weapontrigger", input: "Enable", delay: 0.1 });
    Entities.FireInput({ name: "weapontrigger_spawn", input: "Disable", delay: 0.1 });
    for (const n of ["teleporter_for_t", "teleporter_for_ct", "spawnbattle1"]) Entities.FireInput({ name: n, input: "Disable", delay: 0.1 });
});
