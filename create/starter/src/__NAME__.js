// __NAME__: starter cs_script for a CS2 map (made by `python cs2mapping.py new-project __NAME__`).
// AI-generated starting point. Ships as content\csgo_addons\__ADDON__\maps\scripts\__NAME__.js; CS2 compiles it to .vjs_c.
// The map's point_script entity names it as maps/scripts/__NAME__.vjs and is called __NAME___io_script (README.md "Make the map").
//
// Before changing a call, look it up: python create/test/api.py <word>   (Valve's typings; the API moves between CS2 updates)
// After changing anything:            python test/check.py               (API check, type check, mock engine: "simulated", not "works in game")

import { Instance, Console, Entities, CSPlayerPawn, CSPlayerController } from "cs_script/point_script";

const VERSION = "__NAME__ v0.1";

// Every setting in one place, so a change never means hunting through the code.
const CONFIG = {
    BUTTON: "__NAME___button",      // the func_button whose OnPressed sends RunScriptInput "press" to this script
    ANNOUNCE: true,                 // say each press in chat
};

let presses = 0;

// Triggers pass the player's pawn, some outputs pass the controller: turn either into the pawn.
function toPawn(ent) {
    if (ent instanceof CSPlayerPawn) return ent;
    if (ent instanceof CSPlayerController) return ent.GetPlayerPawn();
    return undefined;
}

function playerName(ent) {
    const pawn = toPawn(ent);
    const controller = pawn ? pawn.GetPlayerController() : undefined;
    return controller ? controller.GetPlayerName() : "someone";
}

function say(text) {
    if (CONFIG.ANNOUNCE) Console.ServerCommand("say " + text.replace(/[";]/g, "").slice(0, 120));
}

// The version banner: the first thing to look for in the console after loading the map.
Instance.OnActivate(() => {
    const button = Entities.FindByName(CONFIG.BUTTON).length > 0 ? "found" : "MISSING";
    Console.Log(`[__NAME__] ${VERSION} ready: button ${CONFIG.BUTTON} ${button}`);
});

// Map I/O talks to the script by name: func_button OnPressed -> __NAME___io_script RunScriptInput press
Instance.OnScriptInput("press", ({ activator }) => {
    presses++;
    const who = playerName(activator);
    Console.Log(`[__NAME__] press ${presses} by ${who}`);
    say(`${who} pressed the button (${presses} this round)`);
});

Instance.OnRoundStart(() => {
    presses = 0;
});

Instance.OnPlayerActivate(({ player }) => {
    Console.Log(`[__NAME__] ${player.GetPlayerName()} joined`);
});
