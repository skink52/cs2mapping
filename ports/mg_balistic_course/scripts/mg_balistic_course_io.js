import { Instance, Console, CSPlayerPawn, CSPlayerController, CSGearSlot, CSDamageFlags, Entity } from "cs_script/point_script";

// mg_balistic_course: CS2 replacements for CS:GO entity behaviour that no longer works.
// Everything here is driven by `mg_balistic_course_io_script` -> RunScriptInput <input name>, with the activator passed through.
//
//   Finish      the end teleporter: slay + score, the first finisher starts the countdown (course finish below)
//   (automatic) a knife for every player on every spawn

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

// ---------------------------------------------------------------- course finish (tools/coursefinish.py)
// The end teleporter kills whoever touches it and adds to their score: the first finisher gets the most and each later one less
// (FINISH_SCORES, then FINISH_SCORE_LAST for everyone after). The first finisher also starts a FINISH_COUNTDOWN-second countdown;
// when it runs out, every player still alive is slain so the round ends. Wired: <end trigger> OnStartTouch -> RunScriptInput Finish.
// A finisher who respawns (respawn window) and finishes again is killed with no second score.
// Knife: every player gets one on every spawn, the first round included. CS2 doesn't run plain game_player_equips on spawn, and on
// map load players spawn before this script is active (no OnPlayerReset for them), so a sweep after round start catches them too.
const FINISH_SCORES = [100, 80, 65, 50, 40, 30, 25, 20, 15];
const FINISH_SCORE_LAST = 10;
const FINISH_COUNTDOWN = 60;
const FINISH_ANNOUNCE = [60, 30, 10, 5];            // seconds left when the countdown is said in chat
const KNIFE_SWEEPS = [0.5, 2, 5];                   // seconds after round start (and script start) to check every live player's knife
const SAY_GAP = 1.1;                                // CS2 drops script chat sent faster than about 1 a second

/** @type {Set<number>} player slots that finished this round */
const finished = new Set();
let countdownEnd = 0, announceNext = 0;
/** @type {number[]} game times of the pending knife sweeps */
let knifeSweeps = [];
/** @type {Set<CSPlayerPawn>} */
const knifeQueue = new Set();
/** @type {string[]} */
const sayQueue = [];
let sayNext = 0;

/** @param {number} place 1 = first finisher */
function finishPoints(place) { return place <= FINISH_SCORES.length ? FINISH_SCORES[place - 1] : FINISH_SCORE_LAST; }
/** @param {number} n */
function ordinal(n) { const t = n % 100, o = n % 10; return n + (t >= 11 && t <= 13 ? "th" : o === 1 ? "st" : o === 2 ? "nd" : o === 3 ? "rd" : "th"); }
/** @param {string} text */
function say(text) { sayQueue.push("say " + text.replace(/[;"]/g, "")); wakeThink(); }
/** @param {Entity | undefined} e */
function finishPawn(e) {
    if (e instanceof CSPlayerPawn) return e;
    if (e instanceof CSPlayerController) return e.GetPlayerPawn();
    return undefined;
}
/** world kill (no attacker): no suicide penalty on the scoreboard @param {CSPlayerPawn} pawn */
function slay(pawn) {
    if (pawn.IsValid() && pawn.IsAlive()) pawn.TakeDamage({ damage: 100000, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR });
}
function livePlayerPawns() {
    const out = [];
    for (let slot = 0; slot < 64; slot++) {
        const pawn = Instance.GetPlayerController(slot)?.GetPlayerPawn();
        if (pawn && pawn.IsValid() && pawn.IsAlive()) out.push(pawn);
    }
    return out;
}
/** @param {CSPlayerPawn} pawn */
function giveKnife(pawn) {
    if (pawn.IsValid() && pawn.IsAlive() && !pawn.FindWeaponBySlot(CSGearSlot.KNIFE)) pawn.GiveNamedItem("weapon_knife", false);
}
function finishReset() {
    finished.clear(); countdownEnd = 0; announceNext = 0; sayQueue.length = 0;
    const now = Instance.GetGameTime();
    knifeSweeps = KNIFE_SWEEPS.map((s) => now + s);
    wakeThink();
}

Instance.OnScriptInput("Finish", ({ activator }) => {
    const pawn = finishPawn(activator);
    if (!pawn || !pawn.IsValid() || !pawn.IsAlive()) return;
    const ctrl = pawn.GetPlayerController();
    if (ctrl && ctrl.IsValid() && !finished.has(ctrl.GetPlayerSlot())) {
        finished.add(ctrl.GetPlayerSlot());
        const place = finished.size, pts = finishPoints(place);
        ctrl.AddScore(pts);
        say(`${ctrl.GetPlayerName()} finished ${ordinal(place)}: +${pts} points`);
        if (place === 1) {
            countdownEnd = Instance.GetGameTime() + FINISH_COUNTDOWN;
            announceNext = FINISH_ANNOUNCE.findIndex((s) => s <= FINISH_COUNTDOWN);
            if (announceNext < 0) announceNext = FINISH_ANNOUNCE.length;
        }
    }
    slay(pawn);
});
Instance.OnPlayerReset(({ player }) => {
    if (player && player.IsValid()) { knifeQueue.add(player); wakeThink(); }
});
Instance.OnRoundStart(finishReset);
finishReset();

THINKERS.push(() => {
    const now = Instance.GetGameTime();
    for (const pawn of knifeQueue) giveKnife(pawn);           // one tick after OnPlayerReset: after CS2's own loadout
    knifeQueue.clear();
    if (knifeSweeps.length && now >= knifeSweeps[0]) {
        knifeSweeps.shift();
        for (const pawn of livePlayerPawns()) giveKnife(pawn);
    }
    if (countdownEnd) {
        const left = countdownEnd - now;
        while (announceNext < FINISH_ANNOUNCE.length && left <= FINISH_ANNOUNCE[announceNext]) {
            say(`Course closes in ${FINISH_ANNOUNCE[announceNext]} seconds: reach the end or be slain`);
            announceNext++;
        }
        if (left <= 0) {
            countdownEnd = 0;
            const late = livePlayerPawns();
            for (const pawn of late) slay(pawn);
            say(late.length ? `Time is up: ${late.length} player${late.length === 1 ? "" : "s"} slain` : "Time is up");
        }
    }
    if (sayQueue.length && now >= sayNext) { Console.ServerCommand(/** @type {string} */ (sayQueue.shift())); sayNext = now + SAY_GAP; }
    return knifeSweeps.length > 0 || countdownEnd > 0 || sayQueue.length > 0;
});
// ---------------------------------------------------------------- end of course finish
