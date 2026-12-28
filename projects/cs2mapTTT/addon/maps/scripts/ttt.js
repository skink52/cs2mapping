// ttt.js: Trouble in Terrorist Town for any CS2 map, one cs_script. AI-generated (Claude), PolyForm Noncommercial 1.0.0, game servers allowed (see LICENSE). github.com/skink52/cs2mapping/tree/main/projects/cs2mapTTT
import { Instance, Entities, Console, GameRules, CSPlayerPawn, CSPlayerController, CustomHudLayout, PointTemplate, BaseModelEntity, CSGearSlot, CSWeaponType, CSInputs, CSDamageFlags, CSDamageTypes, CSRoundEndReason, CSMoveType } from "cs_script/point_script";

const VERSION = "1.2.6";          // said in the console and in the hello to a server plugin; raise it with every build that is uploaded
const CONFIG = {
    SERVER_WAIT: 3,               // seconds after the map loads before TTT starts, so a server-side TTT plugin can switch this script off first
                                  // (it sends this point_script RunScriptInput "ttt:server" or "ttt_server"; players can't, ent_fire needs sv_cheats)
    APPLY_CVARS: true,
    PREP_TIME: 25,
    ROUND_TIME: 360,
    HASTE_START: 210,
    HASTE_PER_DEATH: 20,
    POST_TIME: 8,
    MIN_PLAYERS: 3,
    TRAITOR_RATIO: 0.25,
    DETECTIVE_MIN_PLAYERS: 8,
    DETECTIVE_RATIO: 0.125,
    HIDE_KILLER: true,
    TRY_HIDE_KILLFEED: false,
    HUD_IN_KILLFEED: true,
    SCOREBOARD: true,             // Tab shows the TTT scoreboard over CS2's: the dead stay listed as alive until their body is found
    COVER_TOPBAR: true,           // cover CS2's top bar (alive avatars, clock) with the TTT clock
    HIDE_NATIVE_HUD: false,       // true: no CS2 HUD at all (SetHUDVisibility; also blocks weapon switching and chat, so tap F cycles weapons, Ctrl+F opens chat)
    SHOP_HOLD: 0.45,              // hold F this long for the shop (traitor / detective)
    HIDE_ONLY_ALIVE_ACTIVE: true, // CS2's HUD (chat box, weapon wheel) comes back in prep, after the round and for the dead
    CHAT_HUD_TIME: 15,            // Ctrl+F: CS2's HUD back for this long, to type in chat
    CHAT_LINES: 5, CHAT_KEEP: 14, // chat shown on the TTT HUD while CS2's is hidden
    GIVE_PRIMARY: "auto",
    MAP_PRIMARIES_PER_PLAYER: 0.5, // "auto": no free primary when so many rifles, SMGs, shotguns and snipers lie on the map for each player (pistols do not count)
    BUTTON_CONE: 0.92,            // how close to a traitor button you must aim (cos of the angle, ~23°); within BUTTON_NEAR units 0.85 (~32°)
    BUTTON_NEAR: 128,
    PRIMARIES: ["weapon_ak47", "weapon_m4a1", "weapon_famas", "weapon_galilar", "weapon_mp7", "weapon_ump45", "weapon_mac10",
                "weapon_mp9", "weapon_p90", "weapon_nova", "weapon_xm1014", "weapon_ssg08"],
    BODY_RANGE: 110,
    BODY_CONE: 0.8,
    DNA_TIME: 45,
    RADAR_TIME: 60,
    KARMA_START: 1000, KARMA_MAX: 1000, KARMA_MIN_MULT: 0.4,
    KARMA_HURT: 0.5, KARMA_KILL: 60, KARMA_GOOD_KILL: 15, KARMA_CLEAN_ROUND: 30, KARMA_ROUND_REGEN: 5,
    // karma lives for the map session (a script can't keep data across maps); kept by player name over reconnects. Changes during a round
    // apply at the next round start (scoreboard, HUD, damage), so they leak nothing about who was hit.
    TRAITOR_CREDITS: 2, DETECTIVE_CREDITS: 1, CREDIT_EVERY_N_DEATHS: 3,
    SHOP_CURSOR: false,
    SHOP_TIMEOUT: 20,
    F_CYCLE: true,                // tap F = next weapon while CS2's HUD is hidden
    CHAT_ANNOUNCE: true,
    NOHUD_TRAITOR_ITEM: "weapon_decoy",
    DETECTIVE_TINT: { r: 120, g: 160, b: 255, a: 255 },
    HUD_NAME: "ttt_hud",
    HUD_BUDGET: 600,
    // CS2 packs a HUD entity with all its players into about 16 KB; past that the server crashes. LIMIT: bytes the script lets one hold (class HudPack below), HARD for what must be right, 1000
    // more for a player's role. For 64 players the map needs copies of the entity (ttt_hud2 ... ttt_hud16, all with observable 0; create/hud_copies.py): the script shares the players out over
    // them. With one entity it runs as well, up to about 24 people without leaving anything out.
    HUD_PACK: { LIMIT: 11500, HARD: 13000, COPIES: 32 },
    CARRY: true,
    CARRY_CLASSES: ["prop_physics", "prop_physics_multiplayer", "prop_physics_override", "func_physbox"],
    CARRY_RANGE: 110, CARRY_AIM_RADIUS: 28, CARRY_HOLD_TIME: 0.35, CARRY_DIST: 70, CARRY_GAIN: 12, CARRY_MAX_SPEED: 900, CARRY_BREAK_DIST: 200, CARRY_THROW: 550,
    BODY_TEMPLATE: "ttt_body_tpl",       // CT body (agents/models/ctm_sas); also the fallback
    BODY_TEMPLATE_T: "ttt_body_tpl_t",   // T body (agents/models/tm_phoenix)
    BODY_MAX: 64,
    BODY_SET_MODEL: false,        // crash risk, see spawnBody
    CARRY_BODIES: true,           // the 29 Oct crash was a one-bone placeholder model + SetModel; set false if carrying a body ever crashes
    HIDE_CLIENT_RAGDOLL: true,
};

const SHOP = {
    2: [
        { id: "armor", name: "Kevlar + helmet", cost: 1 },
        { id: "knife", name: "Assassin knife (one hit)", cost: 1 },
        { id: "m4s", name: "Silenced M4A1-S", cost: 1 },
        { id: "radar", name: "Radar (" + CONFIG.RADAR_TIME + "s)", cost: 1 },
        { id: "nades", name: "HE + Molotov", cost: 1 },
        { id: "heal", name: "2 x Healthshot", cost: 1 },
        { id: "awp", name: "AWP", cost: 2 },
    ],
    3: [
        { id: "armor", name: "Kevlar + helmet", cost: 1 },
        { id: "heal", name: "2 x Healthshot", cost: 1 },
        { id: "taser", name: "Zeus x27", cost: 1 },
        { id: "radar", name: "Radar (" + CONFIG.RADAR_TIME + "s)", cost: 1 },
        { id: "util", name: "Smoke + Flash", cost: 1 },
    ],
};
const SHOP_ROWS = 7;
const RULES = "Rules: no random killing, only kill with a reason (you saw it, they shot you, KOS with proof). KOS calls need a reason. "
    + "The dead don't help the living (no ghosting). Don't use the Esc scoreboard. Traitors don't kill traitors; nobody kills the detective. "
    + "Shooting your own side costs karma and damage.";

// MAP_DATA_BEGIN (tools/build_data.py writes this from maps/*.json; edit those, not this block)
const MAP_DATA = {"ttt_minecraft":{"buttons":[{"id":"ttt_auto_2","pos":[-248.0,16.0,88.0],"desc":"Transforms the water in lava, Single use.","once":true,"wait":0.0,"range":1024.0,"off":false},{"id":"ttt_auto_3","pos":[-960.0,96.0,-5272.0],"desc":"Use this to destroy the little nether island. (with the glowstone)","once":true,"wait":0.0,"range":1024.0,"off":false},{"id":"Ttest_T1_Button","pos":[768.0,-512.0,512.0],"desc":"Destroys the glass floor.","once":true,"wait":0.0,"range":1024.0,"off":false},{"id":"Ttest_T2_Button","pos":[592.0,-560.0,456.0],"desc":"Break dungeon glass","once":false,"wait":0.0,"range":1024.0,"off":false},{"id":"ttt_auto_4","pos":[528.0,-448.0,640.0],"desc":"Sabotage the tester and make indicator red.","once":true,"wait":0.0,"range":1024.0,"off":false}],"checks":{"T1_Check":{"mins":[-970.0,-288.0,32.0],"maxs":[-954.0,-252.0,112.0],"on":true},"T_Cheat_Check":{"mins":[-928.0,-384.0,32.0],"maxs":[-768.0,-160.0,288.0],"on":true},"Portal_Check":{"mins":[0.0,672.0,416.0],"maxs":[64.0,688.0,512.0],"on":true},"Ttest_check":{"mins":[480.0,-480.0,576.0],"maxs":[520.0,-416.0,672.0],"on":true},"T2_Check":{"mins":[-1984.0,820.0,-228.0],"maxs":[-1920.0,840.0,-164.0],"on":true}},"roles":{"T1_logic":"any","Ttest_logic":"tra","T1_logic2":"tra","T_Cheat_Logic":"tra","Ttest_check_any":"any","Portal_Logic":"tra","Ttest_check_detect":"det","T2_Role":"tra"},"texts":{"Start_Text_1":{"msg":"","rcv":1},"Start_Text_2":{"msg":"","rcv":1},"Cave_Text":{"msg":"Crowbar the iron ore!","rcv":0},"Start_Text_T":{"msg":"The traitor room is now available!","rcv":1},"Ttest_Text":{"msg":"Traitor tester is now available!","rcv":1},"Cave2_Text":{"msg":"Crowbar the iron ore!","rcv":0},"T2_Text_Decoy":{"msg":"You've got a Decoy!","rcv":0},"T2_Text_Radio":{"msg":"You've got a Radio!","rcv":0},"T2_Text_Knife":{"msg":"You've got a Knife!","rcv":0},"T2_Text_Tele":{"msg":"You've got a Teleporter!","rcv":0},"T2_Text_Pistol":{"msg":"You've got a Silenced Pistol!","rcv":0},"T2_Text_Flare":{"msg":"You've got a Flaregun!","rcv":0}},"owners":{"T1_Creeper_Owner":{"damager":"Trap_Creeper_Explosion","name":"the TNT minecart"},"Trap_Lava_Owner":{"damager":"Trap_Lava_Hurt","name":"the lava pool"},"Trap_Nether_Owner":{"damager":"Trap_Nether_Hurt","name":"the island as a trap"},"Trap_Portal_Owner":{"damager":"Trap_Portal_Hurt","name":"False nether portal"},"Ttest_Owner":{"damager":"Ttest_Hurt","name":"the traitor tester"},"Ttest_T1_Owner":{"damager":"Ttest_T1_Hurt","name":"glass floor fall"},"Ttest_T3_Owner":{"damager":"Ttest_Hurt","name":"the sabotaged tester"},"Ttest_T2_Owner":{"damager":"Ttest_T2_Hurt","name":"dungeon trap"}},"credits":{"T2_Credits":1},"wins":1,"settings":1,"ptouch":{"ttt_pt_1":{"ent":"minecart","mins":[-1796.0,480.0,128.0],"maxs":[-1792.0,544.0,224.0],"half":[20.0,20.0,10.0],"off":[0.0,0.0,0.0]},"ttt_pt_2":{"ent":"minecart","mins":[-2016.0,544.0,960.0],"maxs":[-1952.0,640.0,992.0],"half":[20.0,20.0,10.0],"off":[0.0,0.0,0.0]},"Ttest_CraftTrigger":{"ent":"GoldBlock","mins":[576.0,-448.0,608.0],"maxs":[608.0,-416.0,612.0],"half":[8.0,8.0,8.0],"off":[0.0,0.0,8.0]},"ttt_pt_3":{"ent":"minecart","mins":[480.0,-640.0,608.0],"maxs":[544.0,-624.0,672.0],"half":[20.0,20.0,10.0],"off":[0.0,0.0,0.0]},"ttt_pt_4":{"ent":"minecart","mins":[608.0,-640.0,608.0],"maxs":[672.0,-624.0,672.0],"half":[20.0,20.0,10.0],"off":[0.0,0.0,0.0]},"ttt_pt_5":{"ent":"DiaBlock","mins":[-1824.0,576.0,736.0],"maxs":[-1792.0,608.0,740.0],"half":[8.0,8.0,8.0],"off":[0.0,0.0,0.0]},"Pigman_Furnace_Trigger":{"ent":"Clay","mins":[-1248.0,-640.0,-5344.0],"maxs":[-1216.0,-636.0,-5312.0],"half":[8.0,8.0,8.0],"off":[0.0,0.0,0.0]},"ttt_pt_6":{"ent":"minecart","mins":[16.0,632.0,496.0],"maxs":[48.0,664.0,576.0],"half":[20.0,20.0,10.0],"off":[0.0,0.0,0.0]}},"alphas":[],"duck":1,"post_time":20},"ttt_skyscraper":{"buttons":[],"checks":{},"roles":{},"texts":{},"owners":{},"credits":{},"wins":0,"settings":0,"ptouch":{},"alphas":[0,35,70,140,170,225],"duck":0}};
// MAP_DATA_END

const R_NONE = 0, R_INN = 1, R_TRA = 2, R_DET = 3;
const ROLE_NAME = ["", "INNOCENT", "TRAITOR", "DETECTIVE"];
const ROLE_CLS = ["", "stInn", "stTra", "stDet"];
const P_WAIT = 0, P_PREP = 1, P_ACTIVE = 2, P_POST = 3;
const DIRS = ["ahead", "ahead-left", "left", "behind-left", "behind", "behind-right", "right", "ahead-right"];

class PState {
    constructor(slot) {
        this.slot = slot;
        this.role = R_NONE;
        this.karma = CONFIG.KARMA_START;
        this.karmaBase = CONFIG.KARMA_START;
        this.cleanRound = true;
        this.credits = 0;
        this.knife = false;
        this.radarUntil = 0;
        this.trackSlot = -1;
        this.trackUntil = 0;
        this.shopOpen = false;
        this.shopSel = 0;
        this.shopAt = 0;
        this.fDownAt = -1;
        this.fUsed = false;
        this.prevKeys = 0;
        this.frozen = false;
        this.msg = "";
        this.msgUntil = 0;
        this.trap = "";
        this.trapUntil = 0;
        this.lastHit = null;
        this.pendingKill = false;
        this.name = "";
        this.hud = new Map();         // what this player has of his own on the HUD ("panel#class", "panel.variable")
        this.hudWait = new Map();     // what had no room: the tick to try it again
        this.loadoutAt = 0;
        this.ctrl = null;             // whose state this is: the controller (claim)
        this.bot = false;
        this.hold = null;
        this.holdStall = 0;
        this.alpha = 255;
        this.duckUntil = 0;
        this.useAt = -1;
        this.grabTried = false;
        this.bodyPend = false;
        this.pendingAttacker = undefined;
        this.deathModel = "";
        this.scaled = false;
        this.scoreDelta = 0;
        this.nativeAt = 0;
        this.nativeHidden = null;
        this.chatHudUntil = 0;
        this.radarText = "";
        this.confirmed = false;
        this.shopDrawn = false;
        this.shopReady = false;       // the open shop is on his screen, whole: only then it holds him and sells
        this.hudNow = true;
        this.msgMust = false;
    }
}

let players = new Map();
let phase = P_WAIT;
let phaseEnd = 0;
let roundEnded = false;
let endFallbackAt = 0;
let bodies = [];
let killQueue = [];
let deathsSinceCredit = 0;
let globalMsg = "";
let globalMsgUntil = 0;
let tick = 0;
let now = 0;
let hudFails = 0;
let hudBudget = 0;
let killing = false;
let lastStatus = "";
let thinkStarted = false;
let activeCap = 0;
let hasteEnd = 0;             // the end as it stood when the roles were dealt: what the living innocents see. The real one moves with every hidden death and would tell them
let dealtTraitors = [];       // their names, for the end of the round: also who has left by then
let traitorLeft = false;
let waitAnnounced = "";
let waitAnnouncedAt = -100;
let waitFor = "";              // "2/3": too few players when the roles were due (looked at again every 5 s): WAITING on the HUD, no clock
const waiting = () => phase === P_WAIT || (phase === P_PREP && !!waitFor);
const M_WAIT = 0, M_ON = 1, M_OFF = 2;
let mode = M_WAIT;            // M_OFF: a server plugin runs TTT on this server, and this script does nothing until the map changes
let startAt = 0;
let cvarsAt = 0;
let roundPending = false;     // a round started during SERVER_WAIT: replayed when the script starts
const live = () => mode === M_ON;

const st = (slot) => { let p = players.get(slot); if (!p) { p = new PState(slot); players.set(slot, p); } return p; };
const clean = (s, n = 40) => String(s).replace(/[;"\\\n\r]/g, "").slice(0, n);
const mmss = (s) => { s = Math.max(0, Math.ceil(s)); return Math.floor(s / 60) + ":" + String(s % 60).padStart(2, "0"); };
const haste = () => (hasteEnd > now ? mmss(hasteEnd - now) : "overtime");
const say = (t) => { if (CONFIG.CHAT_ANNOUNCE) Console.ServerCommand("say " + clean(t, 120)); };
const log = (t) => Console.Log("[ttt] " + t);

function toPawn(ent) {
    if (ent instanceof CSPlayerPawn) return ent;
    if (ent instanceof CSPlayerController) return ent.GetPlayerPawn();
    return undefined;
}
function slotOf(ent) {
    try {
        if (ent instanceof CSPlayerController) return ent.GetPlayerSlot();
        if (ent instanceof CSPlayerPawn) { const c = ent.GetPlayerController(); return c ? c.GetPlayerSlot() : -1; }
    } catch (e) { }
    return -1;
}
function pawnOf(slot) {
    const c = Instance.GetPlayerController(slot);
    if (!c) return undefined;
    const p = c.GetPlayerPawn();
    return p && p.IsValid() ? p : undefined;
}
function liveControllers() {
    const out = [];
    for (const c of Instance.GetAllPlayerControllers()) {
        try { if (c && c.IsValid() && c.IsConnected()) out.push(c); } catch (e) { }
    }
    return out;
}
function isAlive(slot) { const p = pawnOf(slot); return !!p && p.IsAlive(); }
function side(role) { return role === R_TRA ? 2 : (role === R_INN || role === R_DET) ? 1 : 0; }

function applyCvars(respawn) {
    if (!CONFIG.APPLY_CVARS) return;
    Console.ServerCommand([
        "mp_teammates_are_enemies 1", "mp_friendlyfire 1", "mp_autokick 0", "mp_respawn_immunitytime 0", "mp_freezetime 0",
        "mp_ignore_round_win_conditions 1", "mp_roundtime 15", "mp_round_restart_delay " + CONFIG.POST_TIME, "mp_give_player_c4 0",
        "mp_buy_anywhere 0", "mp_buytime 0", "mp_startmoney 0", "mp_maxmoney 0", "mp_afterroundmoney 0", "mp_playercashawards 0",
        "mp_teamcashawards 0", "mp_free_armor 0", "sv_disable_radar 1", "mp_solid_teammates 1", "mp_death_drop_gun 1",
        "sv_alltalk 0", "sv_deadtalk 0", "sv_talk_enemy_dead 0", "sv_talk_enemy_living 1", "mp_halftime 0",
        "mp_respawn_on_death_t " + (respawn ? 1 : 0), "mp_respawn_on_death_ct " + (respawn ? 1 : 0),
    ].join(";"));
}

// HUDPACK_BEGIN (a copy of create/hudpack.js; test/run_mock.sh compares them)
// hudpack.js: what a script sends to its custom_hud_layout, counted, so that no layout entity can grow past what CS2 can pack. Neutral cs_script code, joined into a map script before
// its HUD code (no import of its own). Master: create/hudpack.js; project copies are kept the same by create/libsync.py. Size test: create/test/hudsize.mjs. AI-generated (Claude) for skink52.
//
// CS2 packs a custom_hud_layout with everything it holds for every player into 98,304 bytes; past that the server crashes in PackEntity. Measured 27 Dec 2026 on a Windows server with a real client (Linux not
// measured): 94,000 letters or 23,200 (player, panel, class) entries hold, 96,000 or 24,000 do not. What fills it: every panel id and class name ever used (once each), every entry that was EVER set, about 4
// bytes each, also when it is off again, after ResetForPlayer or when the player has left, and every text with its letters (an emptied one costs next to nothing). ENTRY 5 and TEXT 6 are on the safe side.
// The limit is one entity's, but all of them go to somebody who joins at once: 480 KB together was fine, at 960 KB his HUD stayed empty, at 1,920 KB he was thrown out. Aim: under 60 KB an entity and
// 400 KB together after three hours with 64 players (create/test/hud64.mjs). The LIMITs in use (about 12 KB) are far under it: they also keep the network traffic of a join small.
//   - Send what is the same for everybody once with clsAll / textAll; a player's own value goes before it.
//   - Do not send "off" for a class he never had (cls() leaves it out), and empty the texts of what is not shown.
//   - level: how full the layout may be for this write, 1 = LIMIT. Pictures and descriptions get less, so they go first; MUST (2) goes on to HARD, LAST (3) 1,000 bytes further: only for what would
//     be a lie when it is missing (a player's role). A write that makes nothing bigger always goes.
//   - A default that everybody has must never look like a real value ("Karma 1000", INNOCENT): it is what a player reads when his own was refused. And it is never the aim that something is
//     refused: enough copies for 64 players (create/test/hud64.mjs), the limits are the net under it.
//   - Several copies of the layout (<name>, <name>2, <name>3 ...) share the players out. They must be in the map: Entities.Spawn refuses the class (its list of allowed classes, read from
//     server.dll 17 Dec 2026: cable_*, chicken, func_*, info_target*, info_teleport_destination, light_*, post_processing_volume, prop_*, snd_*, trigger_*, weapon_*).
//     create/hud_copies.py adds them; that needs an entities-only compile.
//
//   const pack = new HudPack({ LIMIT: 12000, HARD: 13000, COPIES: 16 }, 'my_hud', { find: (name) => Entities.FindByName(name)[0], fresh: () => forgetWhatWasSent(), log,
//     start: [['bar', 'red']] })      start: classes the layout file has on, so that "off" is sent for them
//   pack.ready(tickNo) once a tick before the first write: false = no layout. fresh() is called when a layout is a new entity: nothing that was sent is on it any more.

const HUDPACK_MUST = 2, HUDPACK_LAST = 3;
/** bytes of a text on the wire @param {string} s */
function hudBytes(s) {
  let n = 0;
  for (let i = 0; i < s.length; i++) { const c = s.charCodeAt(i); n += c < 0x80 ? 1 : c < 0x800 ? 2 : c >= 0xd800 && c < 0xe000 ? 2 : 3; }
  return n;
}

class HudPack {
  /** @param {any} cfg @param {string} name @param {any} io */
  constructor(cfg, name, io) {
    this.LIMIT = cfg.LIMIT || 12000; this.HARD = cfg.HARD || 13000; this.COPIES = cfg.COPIES || 1; this.ENTRY = cfg.ENTRY || 5; this.TEXT = cfg.TEXT || 6;
    this.name = name; this.io = io; this.tick = -1;
    /** @type {any[]} */ this.lays = [];           // { ent, ids, names, cls: Set of entries, txt: Map text entry -> letters, bytes, n: players on it, said }
    /** @type {Map<number, number>} */ this.on = new Map();       // slot -> copy
    /** @type {Map<number, number>} */ this.home = new Map();     // slot -> its copy, also when nobody is on it
    /** @type {Map<string, any[]>} */ this.all = new Map();       // what everybody has: key -> [panel, class or variable, value, is a text]
    this.start = new Set((io.start || []).map((x) => x[0] + '#' + x[1]));      // classes the layout file itself has on
    /** @type {Map<number, number>} */ this.booked = new Map();   // slot -> bytes somebody is about to send
    this.held = 0; this.refused = 0; this.calls = 0;           // held: writes left out; refused: book() said no
  }
  /** the layouts are there (looked at once a tick) @param {number} tick */
  ready(tick) {
    if (this.tick === tick && tick >= 0) return this.lays.length > 0;
    this.tick = tick;
    let ok = this.lays.length > 0;
    for (const L of this.lays) { try { if (!L.ent.IsValid()) ok = false; } catch (err) { ok = false; } }
    if (ok) return true;
    const old = this.lays; this.lays = [];
    for (let k = 0; k < this.COPIES; k++) {
      const ent = this.io.find(k ? this.name + (k + 1) : this.name);
      if (!ent || !ent.IsValid()) break;
      const was = old.find((L) => L.ent === ent);
      if (!was) { try { ent.Reset(); } catch (err) { /* ignore */ } }      // (a script reload: the entity still has what the old script sent)
      this.lays.push(was || { ent, ids: new Set(), names: new Set(), cls: new Set(), txt: new Map(), bytes: 0, n: 0, said: false });
    }
    for (const L of this.lays) L.n = 0;
    const slots = [...this.on.keys()]; this.on.clear();
    if (!this.lays.length) return false;
    for (const s of slots) { this.copyOf(s); try { this.entOf(s).ResetForPlayer(s); } catch (err) { /* ignore */ } }
    for (const [panel, key, value, txt] of this.all.values()) for (let k = 0; k < this.lays.length; k++) if (!old.includes(this.lays[k])) this.write(k, 'all', panel, key, value, txt, HUDPACK_MUST);
    this.io.fresh();
    return true;
  }
  /** the copy that serves this slot. A slot stays with its copy for the whole map, also for whoever comes after him: what a slot was sent is never freed, so on a new copy it would be paid for
   *  twice, and after an hour of coming and going every copy would hold every slot. So no copy ever holds more than slots / copies players, rounded up */
  copyOf(slot) {
    let k = this.on.get(slot);
    if (k === undefined) {
      if (!this.lays.length) return -1;
      k = this.home.get(slot);
      if (k === undefined || k >= this.lays.length) {
        const of = this.lays.map(() => 0); for (const x of this.home.values()) if (x < of.length) of[x]++;
        k = 0; for (let i = 1; i < of.length; i++) if (of[i] < of[k]) k = i;
        this.home.set(slot, k);
      }
      this.on.set(slot, k); this.lays[k].n++;
    }
    return k;
  }
  entOf(slot) { const k = this.copyOf(slot); return k < 0 ? undefined : this.lays[k].ent; }
  /** bytes this player's copy may still grow for a write of this level, without what others have booked there */
  room(slot, level) { const k = this.copyOf(slot); return k < 0 ? 0 : this.cap(level) - this.lays[k].bytes - this.bookedBy(k, slot); }
  bookedBy(k, not) { let n = 0; for (const [s, x] of this.booked) if (s !== not && this.on.get(s) === k) n += x; return n; }
  /** Things that belong together (a box and its text, all rows of a menu and the cursor) go out whole or not at all: book their bytes before the first of them, start nothing that takes the
   *  player's control or money when this says false, send them with MUST, and unbook() when the last one is out */
  book(slot, bytes, level) { if (this.room(slot, level) < bytes) { this.refused++; return false; } this.booked.set(slot, bytes); return true; }
  unbook(slot) { this.booked.delete(slot); }
  cap(level) { return level === undefined || level === 1 ? this.LIMIT : level > 2 ? this.HARD + 1000 : level > 1 ? this.HARD : this.LIMIT * level; }
  /** did he ever have this class (since the layout exists)? Only then "off" has to be sent */
  had(slot, panel, cls) { const k = this.copyOf(slot); return k >= 0 && this.lays[k].cls.has(slot + '|' + panel + '|' + cls); }
  cls(slot, panel, cls, on, level) {
    const k = this.copyOf(slot); if (k < 0) return false;
    if (!on && !this.lays[k].cls.has(slot + '|' + panel + '|' + cls) && !this.all.has(panel + '#' + cls) && !this.start.has(panel + '#' + cls)) return true;      // (nothing there to switch off)
    return this.write(k, slot, panel, cls, on, false, level);
  }
  /** his own value for a class away again: everybody's counts for him */
  unset(slot, panel, cls) { const k = this.copyOf(slot); return k < 0 || !this.lays[k].cls.has(slot + '|' + panel + '|' + cls) || this.write(k, slot, panel, cls, undefined, false, HUDPACK_MUST); }
  /** value undefined: his own text away again, everybody's counts for him */
  text(slot, panel, v, value, level) { const k = this.copyOf(slot); return k >= 0 && this.write(k, slot, panel, v, value, true, level); }
  /** the same for everybody, on every copy. on undefined: as the layout file has it */
  clsAll(panel, cls, on, level) { return this.every(panel + '#' + cls, panel, cls, on, false, level); }
  textAll(panel, v, value, level) { return this.every(panel + '$' + v, panel, v, value, true, level); }
  /** bytes the fullest copy grows by when everybody gets these [panel, class or variable, value, is a text] */
  growAll(list) {
    let most = 0;
    for (const L of this.lays) { let n = 0; const ids = new Set(), names = new Set();
      for (const [panel, what, value, txt] of list) { const key = 'all|' + panel + '|' + what; if (!L.ids.has(panel) && !ids.has(panel)) { ids.add(panel); n += panel.length + 2; }
        if (txt) { const had = L.txt.get(key), len = value ? hudBytes(value) : 0; n += had === undefined ? this.TEXT + len : len - had; } else { if (!L.names.has(what) && !names.has(what)) { names.add(what); n += what.length + 2; } if (!L.cls.has(key)) n += this.ENTRY; } }
      most = Math.max(most, n); }
    return most;
  }
  roomAll(level) { return this.lays.length ? this.cap(level) - this.fullest() : 0; }
  every(key, panel, what, value, txt, level) {
    const a = this.all.get(key); if (a && a[2] === value) return true;
    let ok = true; for (let k = 0; k < this.lays.length; k++) if (!this.write(k, 'all', panel, what, value, txt, level)) ok = false;
    if (ok) this.all.set(key, [panel, what, value, txt]);
    return ok;
  }
  write(k, who, panel, what, value, txt, level) {
    const L = this.lays[k], key = who + '|' + panel + '|' + what;
    let grow = L.ids.has(panel) ? 0 : panel.length + 2, len = 0;
    if (txt) { const had = L.txt.get(key); len = value ? hudBytes(value) : 0; grow += had === undefined ? this.TEXT + len : len - had; }
    else { if (!L.names.has(what)) grow += what.length + 2; if (!L.cls.has(key)) grow += this.ENTRY; }
    if (grow > 0 && L.bytes + grow + (level > 1 ? 0 : this.bookedBy(k, who === 'all' ? -1 : who)) > this.cap(level)) {
      this.held++;
      if (!L.said && (level === undefined || level >= 1)) { L.said = true; if (this.io.log) this.io.log('HUD: ' + L.bytes + ' of ' + this.LIMIT + ' bytes on ' + (k ? this.name + (k + 1) : this.name) + ' with ' + L.n + ' players; parts of the HUD wait'); }
      return false;
    }
    L.bytes += grow; L.ids.add(panel); this.calls++;
    if (txt) { L.txt.set(key, len); if (who === 'all') L.ent.SetDialogVariableString(panel, what, value); else if (value === undefined) L.ent.SetDialogVariableStringForPlayer(who, panel, what); else L.ent.SetDialogVariableStringForPlayer(who, panel, what, value); }
    else {
      L.names.add(what); L.cls.add(key);
      if (who === 'all') { if (value === undefined) L.ent.SetHasClass(panel, what); else L.ent.SetHasClass(panel, what, value); }
      else if (value === undefined) L.ent.SetHasClassForPlayer(who, panel, what); else L.ent.SetHasClassForPlayer(who, panel, what, value);
    }
    return true;
  }
  /** create/hudguard.js sends a class of one player (his own value: false, later undefined) through this: counted like the rest, left out when the layout is too full for it */
  guard(k, slot, panel, cls, value) { const L = this.lays[k]; return !!L && (value === false || L.cls.has(slot + '|' + panel + '|' + cls)) && this.write(k, slot, panel, cls, value, false, HUDPACK_MUST); }
  /** something else (create/hudguard.js) sent a class for everybody on this copy: count it */
  count(k, panel, cls) {
    const L = this.lays[k], key = 'all|' + panel + '|' + cls; if (!L) return;
    if (!L.ids.has(panel)) { L.ids.add(panel); L.bytes += panel.length + 2; } if (!L.names.has(cls)) { L.names.add(cls); L.bytes += cls.length + 2; } if (!L.cls.has(key)) { L.cls.add(key); L.bytes += this.ENTRY; }
  }
  /** his HUD back to the layout file and the values for everybody. The entries stay (they are never freed), their letters go */
  reset(slot) {
    const k = this.copyOf(slot); if (k < 0) return;
    const L = this.lays[k]; try { L.ent.ResetForPlayer(slot); } catch (err) { /* ignore */ }
    for (const [key, len] of L.txt) if (len && key.startsWith(slot + '|')) { L.bytes -= len; L.txt.set(key, 0); }
  }
  /** he has left: reset */
  free(slot) { const k = this.on.get(slot); if (k === undefined) return; this.unbook(slot); this.reset(slot); this.lays[k].n--; this.on.delete(slot); }
  fullest() { return this.lays.reduce((m, L) => Math.max(m, L.bytes), 0); }
}
// HUDPACK_END

// ------------------------------------------------------------------ HUD
// What is the same for everybody goes out once (hudShare, drawBoard), and only what differs for a player is sent for him (27 Dec 2026). Until then everything
// went to everybody, the scoreboard every second: 15 KB on the HUD entity with 12 players, 86 KB with 32, and CS2 crashes near 16.
const hudPack = new HudPack(CONFIG.HUD_PACK, CONFIG.HUD_NAME, {
    find: (name) => {
        const e = Entities.FindByName(name)[0];
        if (e instanceof CustomHudLayout) return e;
        if (name === CONFIG.HUD_NAME) for (const h of Entities.FindByClass("custom_hud_layout")) if (h instanceof CustomHudLayout) return h;
        return undefined;
    },
    fresh: () => { for (const p of players.values()) p.hud.clear(); share.clear(); shareSent.clear(); shareRole = ""; boardAt = 0; },
    log,
});
const share = new Map(), shareSent = new Map();      // "panel#class" / "panel.variable" -> what everybody has: wanted now / on the layout
let shareRole = "", shareDirty = false, boardAt = 0, hudGone = false;
function findHud() {
    if (hudFails > 5) {                                                         // (something is wrong with the HUD: none rather than a wrong one)
        if (!hudGone) { hudGone = true; log("the HUD is off for the rest of the map"); for (const L of hudPack.lays) try { L.ent.Reset(); } catch (e) { } }
        return undefined;
    }
    try { return hudPack.ready(tick) ? hudPack.lays[0].ent : undefined; } catch (e) { hudFails++; log("hud failed " + e); return undefined; }
}
// a player's own value; the same as everybody's: none (his own, if he had one, is taken back)
function hudOwn(p, k, panel, what, value, txt, level) {
    const all = share.has(k) ? share.get(k) : txt ? "" : false, had = p.hud.has(k);
    if (value === all ? !had : had && p.hud.get(k) === value) return true;
    if (hudBudget <= 0) { hudShort = true; return false; }
    if (!had && value !== all && (p.hudWait.get(k) || 0) > tick) return false;          // (no room a moment ago)
    try {
        const send = value === all ? undefined : value;
        if (txt ? hudPack.text(p.slot, panel, what, send, level) : send === undefined ? hudPack.unset(p.slot, panel, what) : hudPack.cls(p.slot, panel, what, send, level)) {
            if (send === undefined) p.hud.delete(k); else p.hud.set(k, value);
            hudBudget--; return true;
        }
        p.hudWait.set(k, tick + 64);
        if (had && txt) { hudPack.text(p.slot, panel, what, undefined, HUDPACK_MUST); p.hud.delete(k); }
    } catch (e) { hudFails++; log("hud failed " + e); }
    return false;
}
let hudShort = false;
// a map made for 64: many copies, nobody is shown another player's HUD (observable 0). What everybody has stands on every copy, so each player's own copy is switched on for him alone (drawHud)
function hudWide() { return hudPack.lays.length >= 2; }
// how full the entity may be for what matters less (1 = LIMIT): only a map with one entity needs such marks
function less(x) { return hudWide() ? 1 : x; }
const HUD_TICK = 640;      // calls a tick at most for what everybody has (each value goes to every copy)
// a text of at most n bytes: CS2 packs bytes, and a Cyrillic letter has two, a Chinese one three
function cutBytes(t, n) {
    if (hudBytes(t) <= n) return t;
    let o = "", len = 1; for (const ch of t) { const b = hudBytes(ch); if (len + b > n) break; o += ch; len += b; }
    return o + ".";
}
function hudVar(p, panel, v, value, level) { return hudOwn(p, panel + "." + v, panel, v, value, true, level); }
function hudCls(p, panel, cls, on, level) { return hudOwn(p, panel + "#" + cls, panel, cls, on, false, level); }
function resetHud(slot) {
    const p = players.get(slot);
    if (p) { if (p.shopOpen || p.frozen) closeShop(p); p.hud.clear(); p.hudWait.clear(); p.hudNow = true; }
    if (!findHud()) return;
    try { hudPack.reset(slot); } catch (e) { }
    if (!p || !p.ctrl || !live() || !share.size) return;
    const b = hudBudget; hudBudget = 60;                                       // (his own values again at once: until then he would have no role on his HUD)
    try { drawHud(p, p.ctrl); } catch (e) { } finally { hudBudget = b; }
}
// what everybody has on the HUD now (hudShareSend puts it on the layout once every player's own values are out)
function hudShare() {
    const left = phaseEnd - now, K = CONFIG.HUD_IN_KILLFEED ? "K" : "", set = (k, v) => { if (share.get(k) !== v) { share.set(k, v); shareDirty = true; } };
    const role = waiting() ? "stWait" : phase === P_PREP ? "stPrep" : "stSpec";      // (a role is never for everybody: it would be what a traitor reads when his own had no room)
    if (role !== shareRole) { shareRole = role; hudAll = true; hudAllAt = tick; }              // (everybody's own values first, all in this tick)
    set("Ttt#stOn", !hudWide()); set("Ttt#stKF", CONFIG.HUD_IN_KILLFEED); set("Ttt#stTop", CONFIG.COVER_TOPBAR); set("Ttt#stNoNat", false);
    for (const k of ROLE_CLS.concat(["stSpec", "stWait", "stPrep"])) if (k) set("Ttt#" + k, k === role);
    set("ShopBox#stOpen", false); set("Trap#show", false);
    for (let i = 0; i < SHOP_ROWS; i++) { set("Shop" + i + "#stSel", false); set("Shop" + i + "#stOff", false); }      // (a value for everybody also takes it off the screen of who watched a shopper)
    set(K + "Role.role", waiting() ? (GameRules.IsWarmupPeriod() ? "WARMUP" : "WAITING") : phase === P_PREP ? "PREPARING" : "");
    set(K + "Sub.sub", phase === P_WAIT ? "TTT starts next round" : waiting() ? "Players " + waitFor : phase === P_PREP ? "Roles in " + mmss(left) : phase === P_POST ? "Round over" : "Haste " + haste());
    set(K + "Info.info", "");
    set("Sb#stSees", false); for (const k of SB_ME) for (let v = 0; v < 3; v++) set("Sb#" + k + v, false);
    set("MsgA.msga", now < globalMsgUntil ? globalMsg : ""); set("MsgB.msgb", now < dealtUntil ? DEALT_MSG : "");
    if (CONFIG.COVER_TOPBAR) set("TopT.t", phase === P_WAIT ? "WAITING" : waiting() ? "WAITING " + waitFor : phase === P_PREP ? "PREP " + mmss(left) : phase === P_POST ? "ROUND OVER" : "HASTE " + haste());
    SHOP[R_TRA].forEach((it, i) => set("ShopL" + i + ".row", it.name + "  [" + it.cost + "]"));      // (the box is open only for who shops)
}
function hudShareSend() {
    if (!shareDirty && shareSent.size) return;
    shareDirty = false; const calls = hudPack.calls;
    for (const [k, v] of share) if (shareSent.get(k) !== v) {
        if (hudPack.calls - calls > HUD_TICK) { shareDirty = true; return; }              // (the rest in the next tick)
        const i = k.search(/[#.]/), panel = k.slice(0, i), what = k.slice(i + 1);
        try { if (k[i] === "#" ? hudPack.clsAll(panel, what, v, HUDPACK_MUST) : hudPack.textAll(panel, what, v, HUDPACK_MUST)) shareSent.set(k, v); else shareDirty = true; } catch (e) { hudFails++; log("hud failed " + e); return; }
    }
}
let hudAll = false, hudAllAt = 0, dealtUntil = 0;
const DEALT_MSG = "The roles are dealt. Yours is at the top.";      // (for everybody, so it names none)

function dirText(from, yaw, to) {
    const dx = to.x - from.x, dy = to.y - from.y, dz = to.z - from.z;
    const dist = Math.sqrt(dx * dx + dy * dy + dz * dz) * 0.0254;
    let rel = Math.atan2(dy, dx) * 180 / Math.PI - yaw;
    rel = ((rel % 360) + 540) % 360 - 180;
    const d = DIRS[((Math.round(rel / 45) % 8) + 8) % 8];
    const v = dz > 150 ? ", above" : dz < -150 ? ", below" : "";
    return Math.round(dist) + "m " + d + v;
}

function drawHud(p, c) {
    const pawn = c.GetPlayerPawn();
    const alive = !!pawn && pawn.IsValid() && pawn.IsAlive();
    hudCls(p, "Ttt", "stNoNat", p.nativeHidden === true && alive);
    hudVar(p, "Chat", "chat", p.nativeHidden === true ? chatText(p) : "");
    if (p.nativeHidden === true && alive) {
        hudVar(p, "Hp", "hp", String(Math.max(0, Math.round(pawn.GetHealth()))));
        hudVar(p, "Ar", "ar", pawn.GetArmor() > 0 ? String(Math.round(pawn.GetArmor())) : "");
        let ammo = "";
        const w = pawn.GetActiveWeapon();
        if (w) {
            let t = -1;
            try { t = w.GetData().GetType(); } catch (e) { }
            ammo = t === CSWeaponType.KNIFE || t === CSWeaponType.GRENADE || t === CSWeaponType.STACKABLEITEM || t === CSWeaponType.EQUIPMENT || t < 0
                ? weaponName(w) : w.GetClipAmmo() + " / " + w.GetReserveAmmo();
        }
        hudVar(p, "Ammo", "ammo", ammo);
        hudCls(p, "Cross", "stScope", pawn.IsScoped());
    }
    let roleCls = "stSpec", role = "SPECTATING", sub = "", info = "", track = "";
    const left = phaseEnd - now;
    if (phase === P_WAIT) { roleCls = "stWait"; role = GameRules.IsWarmupPeriod() ? "WARMUP" : "WAITING"; sub = "TTT starts next round"; }
    else if (waiting()) { roleCls = "stWait"; role = "WAITING"; sub = "Players " + waitFor; }
    else if (phase === P_PREP) { roleCls = "stPrep"; role = "PREPARING"; sub = "Roles in " + mmss(left); }
    else {
        if (alive && p.role) { roleCls = ROLE_CLS[p.role]; role = ROLE_NAME[p.role]; }
        sub = phase === P_POST ? "Round over" : (p.role === R_TRA || !alive ? "Time " + mmss(left) : "Haste " + haste());
    }
    if (phase >= P_ACTIVE) {
        if (alive && p.role === R_TRA) info = "Traitors: " + traitorNames(p.slot, hudPack.room(p.slot, less(0.75)) > 0 ? 90 : hudPack.room(p.slot, 1) > 0 ? 80 : 40) + "\nCredits " + p.credits;
        else if (alive && p.role === R_DET) info = "Credits " + p.credits + "   Tap E on a body: inspect / DNA";
        else if (!alive) info = hudPack.room(p.slot, less(0.75)) > 0 ? "Traitors: " + traitorNames(-1, 60) : share.get((CONFIG.HUD_IN_KILLFEED ? "K" : "") + "Info.info");
    }
    if (alive) info += (info ? (p.role === R_TRA ? "   " : "\n") : "") + "Karma " + Math.round(p.karmaBase);
    if (alive && p.trackSlot >= 0 && now < p.trackUntil) {
        const t = pawnOf(p.trackSlot);
        if (t && t.IsAlive()) track = "DNA: " + dirText(pawn.GetAbsOrigin(), pawn.GetEyeAngles().yaw, t.GetAbsOrigin()) + " (" + Math.ceil(p.trackUntil - now) + "s)";
        else p.trackUntil = 0;
    }
    if (alive && now < p.radarUntil && (!p.radarText || (tick + p.slot) % 32 === 0)) p.radarText = radarText(p, pawn);
    if (alive && now < p.radarUntil) track += (track ? "\n" : "") + (p.radarText || "");
    let own = true;
    for (const k of ROLE_CLS.concat(["stSpec", "stWait", "stPrep"])) if (k && !hudCls(p, "Ttt", k, k === roleCls, HUDPACK_LAST)) own = false;
    const K = CONFIG.HUD_IN_KILLFEED ? "K" : "";
    if (!hudVar(p, K + "Role", "role", role, HUDPACK_LAST)) own = false;
    hudVar(p, K + "Sub", "sub", sub, HUDPACK_MUST);
    if (!hudVar(p, K + "Info", "info", info, !alive ? less(0.8) : p.role === R_TRA ? HUDPACK_LAST : HUDPACK_MUST) && alive) own = false;
    hudVar(p, K + "Track", "track", track);
    hudVar(p, "MsgB", "msgb", now < p.msgUntil ? p.msg : now < dealtUntil ? DEALT_MSG : "", p.msgMust ? HUDPACK_MUST : less(0.8));
    hudCls(p, "Trap", "show", hudVar(p, "Trap", "trap", now < p.trapUntil ? p.trap : "") && now < p.trapUntil);      // (the box only with its text)
    if (CONFIG.COVER_TOPBAR) hudVar(p, "TopT", "t", phase === P_WAIT ? "WAITING" : waiting() ? "WAITING " + waitFor : phase === P_PREP ? "PREP " + mmss(left) : phase === P_POST ? "ROUND OVER" : (p.role === R_TRA || !alive ? mmss(left) : "HASTE " + haste()));
    if (CONFIG.SCOREBOARD) drawMates(p, alive);
    if (hudWide()) hudCls(p, "Ttt", "stOn", own, HUDPACK_LAST);                     // (last: he sees his copy once everything of his own is on it)
    const items = SHOP[p.role] || [];
    const open = p.shopOpen && alive;
    if (open) {
        // title and rows, then the box, then the freeze or the cursor: nothing holds him or takes his credits before he can see it
        let ok = hudVar(p, "ShopTitle", "title", ROLE_NAME[p.role] + " SHOP - credits " + p.credits, HUDPACK_MUST);
        for (let i = 0; i < SHOP_ROWS; i++) {
            const it = items[i];
            if (!hudVar(p, "ShopL" + i, "row", it ? it.name + "  [" + it.cost + "]" : "", HUDPACK_MUST)) ok = false;
            if (!hudCls(p, "Shop" + i, "stSel", !!it && i === p.shopSel, HUDPACK_MUST)) ok = false;
            hudCls(p, "Shop" + i, "stOff", !it || it.cost > p.credits, less(0.9));
        }
        p.shopDrawn = true;
        if (ok && hudCls(p, "ShopBox", "stOpen", true, HUDPACK_MUST)) {
            if (!p.shopReady) {
                p.shopReady = true; hudPack.unbook(p.slot);
                if (CONFIG.SHOP_CURSOR) { try { hudPack.entOf(p.slot).SetInputCaptureEnabled(p.slot, true); } catch (e) { } }
                else if (pawn.GetGroundEntity()) freeze(p, pawn, true);
            }
        } else if (p.shopReady || now > p.shopAt + 1) { closeShop(p); tell(p.slot, NO_SHOP, 3); }
    } else {
        hudCls(p, "ShopBox", "stOpen", false, HUDPACK_MUST);
        if (p.shopDrawn) {                                // closed: his own title and rows go
            let ok = hudVar(p, "ShopTitle", "title", "");
            for (let i = 0; i < SHOP_ROWS; i++) if (!hudVar(p, "ShopL" + i, "row", share.get("ShopL" + i + ".row") || "")) ok = false;
            if (ok) p.shopDrawn = false;
        }
    }
}
const NO_SHOP = "No room for the shop right now. Try again in a moment.";
// 64 players and 4 headings: 24 rows a column, two columns from 25 rows on, three from 49
const BOARD_NAME = 40;      // bytes of a name on the board: 64 names stand on every copy
const SB_ROWS = 68, SB_COL = 24, SB_ME = ["mA", "mB", "mC", "mD"], SB_KINDS = ["stH0", "stH1", "stH2", "stH3", "stDet", "stTra", "stMia", "stDead", "stSpec"];
let sbCache = { at: -1, views: [] };
function boardRows(view) {
    if (sbCache.at !== tick) sbCache = { at: tick, views: [] };
    if (sbCache.views[view]) return sbCache.views[view];
    const g = [[], [], [], []];
    const live = phase >= P_ACTIVE;
    for (const c of liveControllers()) {
        const slot = c.GetPlayerSlot(), q = players.get(slot);
        if (!q) continue;
        const team = c.GetTeamNumber(), al = isAlive(slot);
        const name = cutBytes(q.name || c.GetPlayerName() || "player", BOARD_NAME);
        const role = live && q.role ? ROLE_NAME[q.role] : "";
        const row = { t: name, k: String(Math.round(q.karmaBase)), s: String(c.GetScore()), c: "", slot };
        if (live ? !q.role : team !== 2 && team !== 3) { row.c = "stSpec"; g[3].push(row); continue; }
        let gi = 0;
        if (!al && q.confirmed) { gi = 2; row.c = "stDead"; row.t += "  (" + role + ")"; }
        else if (!al && view === 2) { gi = 1; row.c = "stMia"; if (role) row.t += "  (" + role + ")"; }
        if (gi === 0 && live) {
            if (q.role === R_DET) row.c = "stDet";
            else if (q.role === R_TRA && view >= 1) row.c = "stTra";
            row.tra = q.role === R_TRA && phase === P_ACTIVE;
        }
        g[gi].push(row);
    }
    const titles = ["Terrorists", "Missing in action", "Confirmed dead", "Spectators"];
    const rows = [];
    for (let i = 0; i < 4; i++) {
        if (i && !g[i].length) continue;
        g[i].sort((a, b) => a.t.toLowerCase() < b.t.toLowerCase() ? -1 : 1);
        rows.push({ t: titles[i] + "  (" + g[i].length + ")", k: i === 3 ? "" : "Karma", s: i === 3 ? "" : "Score", c: "stH" + i, slot: -1 });
        for (const r of g[i]) rows.push(r);
    }
    sbCache.views[view] = rows;
    return rows;
}
// The scoreboard's texts are the same for everybody and go out once: the innocent's view while the round runs (nobody's role but the detectives', nobody missing), the whole truth when it is over.
// A living traitor sees his mates in red: their rows carry the class stT for everybody, which shows nothing by itself, and only his own "Sb" has stSees (ttt_hud.css). So all mates are red for him
// at any number of players, for one entry of his own. (What is on a HUD entity reaches every client anyway, each player's role text too: nothing is given away that was not there.) Everybody's own row
// is marked by its number in base 3, four classes on his "Sb".
function drawBoard() {
    if (now < boardAt) return;
    boardAt = now + 1;
    const rows = boardRows(phase === P_POST ? 2 : 0), L = less(0.9);
    const n = Math.min(rows.length, SB_ROWS), todo = []; let moved = false;
    const add = (list, k, panel, what, value, txt) => { const old = share.has(k) ? share.get(k) : txt ? "" : undefined; if (old !== value && !(value === false && old === undefined)) list.push([panel, what, value, txt, k]); };
    const send = (list) => { for (const [panel, what, value, txt, k] of list) if (txt ? hudPack.textAll(panel, what, value, HUDPACK_MUST) : hudPack.clsAll(panel, what, value, HUDPACK_MUST)) { share.set(k, value); shareSent.set(k, value); } };
    const rowOf = (i, r) => {
        const list = [];
        add(list, "SbN" + i + ".n", "SbN" + i, "n", r ? r.t : "", true); add(list, "SbK" + i + ".k", "SbK" + i, "k", r ? r.k : "", true); add(list, "SbS" + i + ".s", "SbS" + i, "s", r ? r.s : "", true);
        for (const k of SB_KINDS) add(list, "SbR" + i + "#" + k, "SbR" + i, k, !!r && r.c === k, false);
        add(list, "SbR" + i + "#stT", "SbR" + i, "stT", !!r && r.tra === true, false);
        return list;
    };
    try {
        const head = []; add(head, "Sb#stOn", "Sb", "stOn", !hudWide(), false); add(head, "Sb#stTwo", "Sb", "stTwo", rows.length > SB_COL, false); add(head, "Sb#stThree", "Sb", "stThree", rows.length > SB_COL * 2, false);
        add(head, "SbSub.sub", "SbSub", "sub", Instance.GetMapName() + "   " + (waiting() ? "waiting for players" : phase === P_PREP ? "preparing" : phase === P_POST ? "round over" : "round in progress"), true); send(head);
        for (let i = 0; i < SB_ROWS; i++) {
            let r = i < n ? rows[i] : undefined;
            if (i === SB_ROWS - 1 && rows.length > SB_ROWS) r = { t: "+" + (rows.length - SB_ROWS + 1) + " more", k: "", s: "", c: "stH3", slot: -1 };
            const list = rowOf(i, r), slot = r ? r.slot : -1;
            if (list.length) todo.push([hudPack.growAll(list), i, list, slot]); else if (boardSlots[i] !== slot) { boardSlots[i] = slot; moved = true; }
        }
        todo.sort((a, b) => a[0] - b[0]);                 // (what gets shorter first: it makes the room for the rest)
        const calls = hudPack.calls;
        for (const [, i, list, slot] of todo) {
            if (hudPack.calls - calls > HUD_TICK) { boardAt = 0; break; }                 // (the rest in the next tick)
            const g = hudPack.growAll(list), room = g <= 0 || g <= hudPack.roomAll(L); send(room ? list : rowOf(i, undefined));      // (no room for the whole row: rather an empty one than half of one man and half of another)
            const now_ = room ? slot : -1; if (boardSlots[i] !== now_) { boardSlots[i] = now_; moved = true; }
        }
    } catch (e) { hudFails++; log("hud failed " + e); }
    if (moved) for (const p of players.values()) p.hudNow = true;      // (the marks of their own rows move with the rows, in this tick)
}
const boardSlots = [];                    // whose row each line of the scoreboard is, as it was sent
function drawMates(p, alive) {
    if (hudWide()) hudCls(p, "Sb", "stOn", true, HUDPACK_LAST);               // (the board of his own copy; it lies outside "Ttt")
    hudCls(p, "Sb", "stSees", alive && p.role === R_TRA && phase === P_ACTIVE, HUDPACK_LAST);
    const row = boardSlots.indexOf(p.slot);
    for (let d = 0, n = row; d < 4; d++, n = Math.floor(n / 3)) for (let v = 0; v < 3; v++) hudCls(p, "Sb", SB_ME[d] + v, row >= 0 && n % 3 === v, less(0.9));
}
// names in max letters at most (more has no room in its box): the rest are counted, the scoreboard shows them all
function someNames(list, max) {
    const n = list.map((x) => cutBytes(x, 24));
    for (let len = 0, i = 0; i < n.length; i++) { len += hudBytes(n[i]) + 2; if (len > max && i) { const more = n.length - i; n.length = i; return n.join(", ") + " +" + more; } }
    return n.length ? n.join(", ") : "none";
}
const traitorNames = (exceptSlot, max) => someNames([...players.values()].filter((q) => q.role === R_TRA && q.slot !== exceptSlot).map((q) => q.name + (isAlive(q.slot) ? "" : " (dead)")), max);
function radarText(p, pawn) {
    const me = pawn.GetAbsOrigin(), yaw = pawn.GetEyeAngles().yaw, list = [];
    for (const q of players.values()) {
        if (q.slot === p.slot || !q.role || (p.role === R_TRA && q.role === R_TRA)) continue;
        const t = pawnOf(q.slot);
        if (!t || !t.IsAlive()) continue;
        const o = t.GetAbsOrigin();
        list.push({ d: (o.x - me.x) ** 2 + (o.y - me.y) ** 2 + (o.z - me.z) ** 2, o });
    }
    list.sort((a, b) => a.d - b.d);
    return "Radar " + Math.ceil(p.radarUntil - now) + "s: " + (list.slice(0, 3).map(e => dirText(me, yaw, e.o)).map((t, i) => (i === 2 ? "\n" : i ? ", " : "") + t).join("") || "nobody");
}
function wrap(text, n = 78) {
    if (text.length <= n) return text;
    const out = []; let line = "";
    for (const w of text.split(" ")) {
        if (line && line.length + 1 + w.length > n) { out.push(line); line = w; } else line = line ? line + " " + w : w;
    }
    if (line) out.push(line);
    return out.join("\n");
}
function tell(slot, text, secs = 6) {
    const p = st(slot); p.msg = wrap(text); p.msgUntil = now + secs; p.msgMust = false;
    if (!findHud()) log("to " + p.name + ": " + text);
}
function announce(text, secs = 7) { globalMsg = wrap(text, 70); globalMsgUntil = now + secs; say(text); }

// ------------------------------------------------------------------ rounds
function onRoundStart() {
    waitFor = ""; roundEnded = false; endFallbackAt = 0; bodies = []; heldBy.clear(); killQueue = []; deathsSinceCredit = 0; globalMsgUntil = 0;
    for (const p of players.values()) {
        if (p.role) p.karma = Math.min(CONFIG.KARMA_MAX, p.karma + CONFIG.KARMA_ROUND_REGEN + (p.cleanRound ? CONFIG.KARMA_CLEAN_ROUND : 0));
        p.karmaBase = p.karma;
        p.scoreDelta = 0; p.confirmed = false; p.role = R_NONE; p.credits = 0; p.knife = false; p.radarUntil = 0; p.trackUntil = 0; p.trackSlot = -1; p.cleanRound = true;
        p.lastHit = null; p.pendingKill = false; closeShop(p); p.msgUntil = 0; p.trapUntil = 0; p.hold = null;
    }
    if (GameRules.IsWarmupPeriod()) { phase = P_WAIT; applyCvars(true); return; }
    phase = P_PREP; phaseEnd = now + CONFIG.PREP_TIME;
    mapRoundStart();
    applyCvars(true);
    GameRules.SetRoundRemainingTime(CONFIG.PREP_TIME + CONFIG.ROUND_TIME + 20);
    for (const c of liveControllers()) { const p = st(c.GetPlayerSlot()); p.loadoutAt = now + 0.5; tint(c.GetPlayerPawn(), false); }
    announce("Preparing - roles are dealt in " + CONFIG.PREP_TIME + "s", 5);
}

function startActive() {
    const cands = [];
    for (const c of liveControllers()) {
        const pawn = c.GetPlayerPawn(), team = c.GetTeamNumber();
        if ((team === 2 || team === 3) && pawn && pawn.IsValid() && pawn.IsAlive()) cands.push(c);
    }
    if (cands.length < CONFIG.MIN_PLAYERS) {
        phaseEnd = now + 5;
        const w = waitFor = cands.length + "/" + CONFIG.MIN_PLAYERS;
        if (w !== waitAnnounced || now - waitAnnouncedAt > 60) { waitAnnounced = w; waitAnnouncedAt = now; announce("Waiting for players (" + w + ")", 8); }
        else globalMsgUntil = now + 6;
        return;
    }
    for (let i = cands.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [cands[i], cands[j]] = [cands[j], cands[i]]; }
    const nT = Math.max(1, Math.floor(cands.length * CONFIG.TRAITOR_RATIO));
    const nD = cands.length >= CONFIG.DETECTIVE_MIN_PLAYERS ? Math.max(1, Math.floor(cands.length * CONFIG.DETECTIVE_RATIO)) : 0;
    const hasHud = !!findHud();
    cands.forEach((c, i) => {
        const p = claim(c); p.name = clean(c.GetPlayerName());
        p.role = i < nT ? R_TRA : i < nT + nD ? R_DET : R_INN;
        p.credits = p.role === R_TRA ? CONFIG.TRAITOR_CREDITS : p.role === R_DET ? CONFIG.DETECTIVE_CREDITS : 0;
        const pawn = c.GetPlayerPawn();
        if (p.role === R_DET) { tint(pawn, true); give(pawn, "weapon_taser"); }
        if (p.role === R_TRA && !hasHud && CONFIG.NOHUD_TRAITOR_ITEM) give(pawn, CONFIG.NOHUD_TRAITOR_ITEM);
        tell(p.slot, p.role === R_TRA ? "You are a TRAITOR. Kill the innocents. Hold F for the shop."
            : p.role === R_DET ? "You are the DETECTIVE. Find the traitors. Hold F for the shop."
            : "You are INNOCENT. Survive and find the traitors.", 8);
        p.msgMust = p.role !== R_INN;
    });
    dealtUntil = now + 8;
    mapFire("start");
    phase = P_ACTIVE; activeCap = now + CONFIG.ROUND_TIME; hasteEnd = phaseEnd = Math.min(activeCap, now + CONFIG.HASTE_START); waitAnnounced = waitFor = "";
    applyCvars(false);
    GameRules.SetRoundRemainingTime(phaseEnd - now + 20);
    const dets = cands.filter(c => st(c.GetPlayerSlot()).role === R_DET).map(c => st(c.GetPlayerSlot()).name);
    announce("Roles dealt: " + nT + " traitor" + (nT > 1 ? "s" : "") + (dets.length ? ". Detective" + (dets.length > 1 ? "s: " : ": ") + someNames(dets, 70) : ""), 7);
    dealtTraitors = cands.map((c) => st(c.GetPlayerSlot())).filter((p) => p.role === R_TRA).map((p) => p.name); traitorLeft = false;
    if (!hasHud && CONFIG.NOHUD_TRAITOR_ITEM) say("No TTT HUD on this map: traitors were given a " + CONFIG.NOHUD_TRAITOR_ITEM.replace("weapon_", ""));
}

function checkWin() {
    if (phase !== P_ACTIVE || roundEnded) return;
    let inn = 0, tra = 0;
    for (const p of players.values()) {
        if (!p.role || p.pendingKill || !isAlive(p.slot)) continue;
        if (p.role === R_TRA) tra++; else inn++;
    }
    if (tra === 0) endRound(R_INN, traitorLeft ? "All traitors are dead or gone" : "All traitors are dead");
    else if (inn === 0) endRound(R_TRA, "The traitors killed everyone");
    else if (now >= phaseEnd) endRound(R_INN, "Time ran out");
}

function endRound(winner, why) {
    roundEnded = true; phase = P_POST; phaseEnd = now + postTime();
    mapFire("end");
    for (const p of players.values()) {
        closeShop(p);
        let d = p.scoreDelta + (p.role && side(p.role) === side(winner) && isAlive(p.slot) ? 1 : 0);
        p.scoreDelta = 0;
        if (d) { const c = Instance.GetPlayerController(p.slot); if (c) c.AddScore(d); }
    }
    announce((winner === R_TRA ? "TRAITORS WIN. " : "INNOCENTS WIN. ") + why + ". Traitors: " + someNames(dealtTraitors, 70), postTime() + 2);
    const reason = winner === R_TRA ? CSRoundEndReason.TERRORISTS_WIN : CSRoundEndReason.CTS_WIN;
    Console.ServerCommand("mp_ignore_round_win_conditions 0;mp_default_team_winner_no_objective " + (winner === R_TRA ? 2 : 3) + ";mp_round_restart_delay " + postTime());
    const imp = Entities.FindByClass("info_map_parameters")[0];
    if (imp) imp.FireInput({ input: "FireWinCondition", value: reason, delay: 0.1 });
    endFallbackAt = now + (imp ? 3 : 0.2);
}

// ------------------------------------------------------------------ players
function wantHidden(p) {
    if (!CONFIG.HIDE_NATIVE_HUD) return false;
    if (now < p.chatHudUntil) return false;
    return !CONFIG.HIDE_ONLY_ALIVE_ACTIVE || phase === P_ACTIVE;
}
function syncNativeHud(p, pawn) {
    if (!CONFIG.HIDE_NATIVE_HUD && p.nativeHidden === null) return;
    const h = wantHidden(p);
    if (p.nativeHidden === h) return;
    p.nativeHidden = h; nativeHud(pawn, !h);
}
const chatLog = [];
function chatText(p) {
    const lines = chatLog.filter(m => now - m.t < CONFIG.CHAT_KEEP && (m.alive || !isAlive(p.slot) || phase !== P_ACTIVE));
    return lines.slice(-CONFIG.CHAT_LINES).map(m => m.name + ": " + m.text).join("\n");
}
function nativeHud(pawn, visible) {
    try { if (pawn && pawn.IsValid()) pawn.FireInput({ input: "SetHUDVisibility", value: visible }); } catch (e) { }
}
function tint(pawn, det) {
    try { if (pawn && pawn.IsValid()) pawn.SetColor(det ? CONFIG.DETECTIVE_TINT : { r: 255, g: 255, b: 255, a: 255 }); } catch (e) { }
    const s = slotOf(pawn);
    if (s >= 0) st(s).alpha = 255;
}
function setAlpha(pawn, a) {
    const s = slotOf(pawn);
    if (s < 0 || !pawn.IsAlive()) return;
    st(s).alpha = a;
    const base = st(s).role === R_DET && phase === P_ACTIVE ? CONFIG.DETECTIVE_TINT : { r: 255, g: 255, b: 255 };
    try { pawn.SetColor({ r: base.r, g: base.g, b: base.b, a }); } catch (e) { }
    try { const w = pawn.GetActiveWeapon(); if (w) w.SetColor({ r: 255, g: 255, b: 255, a }); } catch (e) { }
}
// CS2's own ragdoll of a dead player (our body lies in its place): tiny and see-through. Tiny alone was still seen as a small skeleton now and then (skink52, 28 Dec 2026).
// Before the kill where we make the kill ourselves; his next life gets size and colour back (OnPlayerReset)
function hideDead(p, pawn) {
    try { pawn.SetModelScale(0.02); p.scaled = true; } catch (e) { }
    try { pawn.SetColor({ r: 255, g: 255, b: 255, a: 0 }); } catch (e) { }
}
function give(pawn, cls) {
    if (!pawn || !pawn.IsValid() || !pawn.IsAlive()) return;
    if (cls !== "weapon_healthshot" && pawn.FindWeapon(cls)) return;
    pawn.GiveNamedItem(cls, false);
}
function giveLoadout(pawn) {
    if (!CONFIG.GIVE_PRIMARY || (CONFIG.GIVE_PRIMARY === "auto" && gunsEnough) || !pawn || !pawn.IsValid() || !pawn.IsAlive()) return;
    if (pawn.FindWeaponBySlot(CSGearSlot.RIFLE)) return;
    pawn.GiveNamedItem(CONFIG.PRIMARIES[Math.floor(Math.random() * CONFIG.PRIMARIES.length)], false);
}
function freeze(p, pawn, on) {
    if (p.frozen === on) return;
    p.frozen = on;
    try { if (pawn && pawn.IsValid()) pawn.SetMoveType(on ? CSMoveType.NONE : CSMoveType.WALK); } catch (e) { }
}
function closeShop(p) {
    if (!p.shopOpen && !p.frozen) return;
    p.shopOpen = false; p.shopReady = false; hudPack.unbook(p.slot); p.hudNow = true;
    freeze(p, pawnOf(p.slot), false);
    if (CONFIG.SHOP_CURSOR && findHud()) try { hudPack.entOf(p.slot).SetInputCaptureEnabled(p.slot, false); } catch (e) { }
}
function openShop(p, pawn) {
    if (!findHud() || !SHOP[p.role] || phase !== P_ACTIVE) return;
    let need = 80; for (const it of SHOP[p.role]) need += 28 + hudBytes(it.name);
    if (!hudPack.book(p.slot, need, 1)) { tell(p.slot, NO_SHOP, 3); return; }
    p.shopOpen = true; p.shopReady = false; p.shopSel = 0; p.shopAt = now; p.hudNow = true;      // (drawHud freezes him when the box is there)
}
// would the shop take his credits for nothing? (every detective starts with a Zeus)
function hasAlready(p, pawn, id) {
    const has = (...w) => w.every((k) => pawn.FindWeapon("weapon_" + k));
    switch (id) {
        case "armor": return pawn.GetArmor() >= 100 && pawn.HasHelmet();
        case "knife": return p.knife;
        case "m4s": return !!has("m4a1_silencer");
        case "awp": return !!has("awp");
        case "radar": return now < p.radarUntil;
        case "nades": return !!has("hegrenade", "molotov");
        case "taser": return !!has("taser");
        case "util": return !!has("smokegrenade", "flashbang");
    }
    return false;
}
function buy(p, pawn, idx) {
    const it = (SHOP[p.role] || [])[idx];
    if (!it) return;
    if (it.cost > p.credits) { tell(p.slot, "Not enough credits", 3); return; }
    if (hasAlready(p, pawn, it.id)) { tell(p.slot, "You have that already", 3); return; }
    p.credits -= it.cost;
    switch (it.id) {
        case "armor": pawn.SetArmor(100); pawn.SetHasHelmet(true); break;
        case "knife": p.knife = true; break;
        case "m4s": { const w = pawn.FindWeaponBySlot(CSGearSlot.RIFLE); if (w) pawn.DropWeapon(w); give(pawn, "weapon_m4a1_silencer"); break; }
        case "awp": { const w = pawn.FindWeaponBySlot(CSGearSlot.RIFLE); if (w) pawn.DropWeapon(w); give(pawn, "weapon_awp"); break; }
        case "radar": p.radarUntil = now + CONFIG.RADAR_TIME; p.radarText = ""; break;
        case "nades": give(pawn, "weapon_hegrenade"); give(pawn, "weapon_molotov"); break;
        case "heal": pawn.GiveNamedItem("weapon_healthshot", false); pawn.GiveNamedItem("weapon_healthshot", false); break;
        case "taser": give(pawn, "weapon_taser"); break;
        case "util": give(pawn, "weapon_smokegrenade"); give(pawn, "weapon_flashbang"); break;
    }
    tell(p.slot, "Bought " + it.name, 3);
}

const KEYS = [CSInputs.FORWARD, CSInputs.BACK, CSInputs.USE, CSInputs.LOOK_AT_WEAPON, CSInputs.JUMP, CSInputs.RELOAD];
function playerInput(p, c, pawn) {
    if (phase === P_WAIT && !CONFIG.CARRY) { p.prevKeys = 0; return; }
    let keys = 0;
    if (p.shopOpen) { for (let i = 0; i < 5; i++) if (pawn.IsInputPressed(KEYS[i])) keys |= 1 << i; }
    else {
        if (pawn.IsInputPressed(CSInputs.USE)) keys |= 4;
        if (pawn.IsInputPressed(CSInputs.LOOK_AT_WEAPON)) keys |= 8;
        if (p.hold && pawn.IsInputPressed(CSInputs.RELOAD)) keys |= 32;
    }
    const down = keys & ~p.prevKeys, up = p.prevKeys & ~keys;
    p.prevKeys = keys;
    if (p.shopOpen && !p.shopReady) return;               // (not on his screen yet: no key counts)
    if (p.shopOpen) {
        if (down & 8) p.fUsed = true;
        const n = (SHOP[p.role] || []).length;
        if (down & 1) p.shopSel = (p.shopSel + n - 1) % n;
        if (down & 2) p.shopSel = (p.shopSel + 1) % n;
        if (down & 4) buy(p, pawn, p.shopSel);
        if ((down & 8) || (down & 16) || now - p.shopAt > CONFIG.SHOP_TIMEOUT) closeShop(p);
        return;
    }
    // F: hold = shop; tap = next weapon only with HIDE_NATIVE_HUD (CS2's own switching is off then); Ctrl+F = chat window
    if (down & 8) {
        p.fDownAt = now; p.fUsed = false;
        if (CONFIG.HIDE_NATIVE_HUD && pawn.IsInputPressed(CSInputs.DUCK)) {
            p.fUsed = true; p.chatHudUntil = now < p.chatHudUntil ? 0 : now + CONFIG.CHAT_HUD_TIME;
            if (p.chatHudUntil) tell(p.slot, "Chat open for " + CONFIG.CHAT_HUD_TIME + "s: press Y / U to type", 3);
            syncNativeHud(p, pawn);
        }
    }
    if ((keys & 8) && !p.fUsed && p.fDownAt >= 0 && now - p.fDownAt >= CONFIG.SHOP_HOLD && SHOP[p.role] && phase === P_ACTIVE) {
        p.fUsed = true; openShop(p, pawn); return;
    }
    if (up & 8) {
        if (!p.fUsed && p.fDownAt >= 0 && now - p.fDownAt < CONFIG.SHOP_HOLD && CONFIG.F_CYCLE && p.nativeHidden === true) cycleWeapon(p, pawn);
        p.fDownAt = -1; p.fUsed = false;
    }
    if (p.hold) {
        if (down & 4) { drop(p, null); p.grabTried = true; }
        else if (down & 32) drop(p, pawn);
    } else if (down & 4) {
        p.useAt = now; p.grabTried = false; p.bodyPend = false;
        if (phase >= P_ACTIVE && CONFIG.CARRY && CONFIG.CARRY_BODIES && aimedBody(pawn)) p.bodyPend = true;   // tap = search, hold = carry
        else if (phase >= P_ACTIVE && !searchBody(p, pawn, pawn.IsInputPressed(CSInputs.WALK)) && p.role === R_TRA && phase === P_ACTIVE) pressButton(p, pawn);
    } else if ((keys & 4) && CONFIG.CARRY && !p.grabTried && now - p.useAt >= CONFIG.CARRY_HOLD_TIME) {
        p.grabTried = true; p.bodyPend = false; tryGrab(p, pawn);
    }
    if ((up & 4) && p.bodyPend) { p.bodyPend = false; if (!p.grabTried) searchBody(p, pawn, pawn.IsInputPressed(CSInputs.WALK)); }
    if (p.hold) carry(p, pawn);
}

const CYCLE_EXTRA = ["weapon_taser", "weapon_hegrenade", "weapon_flashbang", "weapon_smokegrenade", "weapon_molotov", "weapon_incgrenade",
    "weapon_decoy", "weapon_tagrenade", "weapon_healthshot"];
function cycleWeapon(p, pawn) {
    const list = [];
    const add = (w) => { if (w && !list.includes(w)) list.push(w); };
    try {
        add(pawn.FindWeaponBySlot(CSGearSlot.RIFLE)); add(pawn.FindWeaponBySlot(CSGearSlot.PISTOL)); add(pawn.FindWeaponBySlot(CSGearSlot.KNIFE));
        for (const n of CYCLE_EXTRA) add(pawn.FindWeapon(n));
        add(pawn.FindWeaponBySlot(CSGearSlot.GRENADES)); add(pawn.FindWeaponBySlot(CSGearSlot.BOOSTS));
    } catch (e) { return; }
    if (list.length < 2) return;
    const cur = pawn.GetActiveWeapon();
    const next = list[(list.indexOf(cur) + 1) % list.length];
    try { pawn.SwitchToWeapon(next); } catch (e) { return; }
    p.msg = list.map(w => (w === next ? "[" : "") + weaponName(w).toUpperCase() + (w === next ? "]" : "")).join("  ");
    p.msgUntil = now + 1.5;
}

// ------------------------------------------------------------------ carrying (props and bodies)
const heldBy = new Map();
function forward(a) {
    const py = a.pitch * Math.PI / 180, yw = a.yaw * Math.PI / 180;
    return { x: Math.cos(py) * Math.cos(yw), y: Math.cos(py) * Math.sin(yw), z: -Math.sin(py) };
}
function tryGrab(p, pawn) {
    const eye = pawn.GetEyePosition(), f = forward(pawn.GetEyeAngles()), r = CONFIG.CARRY_RANGE;
    const tr = Instance.TraceLine({ start: eye, end: { x: eye.x + f.x * r, y: eye.y + f.y * r, z: eye.z + f.z * r }, ignoreEntity: pawn });
    let e = tr.didHit ? tr.hitEntity : undefined;
    const reach = tr.didHit ? Math.min(r, tr.fraction * r + 8) : r;
    if (!e || e instanceof CSPlayerPawn || e.IsWorld() || !carryable(e)) e = nearestCarryable(eye, f, reach);
    // a trace goes through a body and its origin is at the hips: whichever body the search would take (its hint is on the screen) can be picked up too
    if (!e && CONFIG.CARRY_BODIES) { const b = aimedBody(pawn); if (b && b.ent && b.ent.IsValid()) e = b.ent; }
    if (!e) return;
    if (heldBy.has(e) || pawn.GetGroundEntity() === e) return;
    p.hold = e; p.holdStall = 0; heldBy.set(e, p.slot);
    try { e.SetOwner(pawn); } catch (err) { }
}
function carryable(e) {
    try { return CONFIG.CARRY_CLASSES.includes(e.GetClassName()) || (CONFIG.CARRY_BODIES && bodies.some(b => b.ent === e)); } catch (err) { return false; }
}
function nearestCarryable(eye, f, reach) {
    // debris objects (the gold block) can be missed by the trace: take the carryable entity closest to the aim line
    let best = null, bestD = CONFIG.CARRY_AIM_RADIUS;
    const list = [];
    for (const cls of CONFIG.CARRY_CLASSES) for (const e of Entities.FindByClass(cls)) list.push(e);
    if (CONFIG.CARRY_BODIES) for (const b of bodies) if (b.ent) list.push(b.ent);
    for (const e of list) {
        let o;
        try { o = e.GetAbsOrigin(); } catch (err) { continue; }
        const dx = o.x - eye.x, dy = o.y - eye.y, dz = o.z - eye.z, t = dx * f.x + dy * f.y + dz * f.z;
        if (t < 0 || t > reach + 16) continue;
        const px = dx - f.x * t, py = dy - f.y * t, pz = dz - f.z * t, dd = Math.sqrt(px * px + py * py + pz * pz);
        if (dd >= bestD) continue;
        const tr = Instance.TraceLine({ start: eye, end: o, ignoreEntity: e, ignorePlayers: true });
        if (tr.didHit && tr.fraction < 0.9) continue;
        bestD = dd; best = e;
    }
    return best;
}
const ownerClear = [];
function releaseOwner(e, later) {
    if (!e) return;
    if (later) { ownerClear.push({ e, at: now + 1.5 }); return; }
    try { if (e.IsValid()) e.SetOwner(undefined); } catch (err) { }
}
function drop(p, throwerPawn) {
    const e = p.hold;
    p.hold = null;
    if (!e) return;
    heldBy.delete(e);
    releaseOwner(e, !!throwerPawn);
    if (!throwerPawn) return;
    try {
        const f = forward(throwerPawn.GetEyeAngles()), v = throwerPawn.GetAbsVelocity(), t = CONFIG.CARRY_THROW;
        push(e, { x: v.x + f.x * t, y: v.y + f.y * t, z: v.z + f.z * t + 80 }, false);
    } catch (err) { }
}
// a body is pushed with Move: a Teleport with a velocity every tick shoots a prop_ragdoll away against the push, about 900 u/s (measured in CS2, 28 Dec 2026; props are fine)
function push(e, velocity, still) {
    if (e.GetClassName() === "prop_ragdoll") e.Move({ velocity });
    else e.Teleport(still ? { velocity, angularVelocity: { x: 0, y: 0, z: 0 } } : { velocity });
}
function carry(p, pawn) {
    const e = p.hold;
    try {
        if (!e.IsValid() || pawn.GetGroundEntity() === e) { drop(p, null); return; }
        const eye = pawn.GetEyePosition(), f = forward(pawn.GetEyeAngles()), d = CONFIG.CARRY_DIST;
        const o = e.GetAbsOrigin();
        const dx = eye.x + f.x * d - o.x, dy = eye.y + f.y * d - o.y, dz = eye.z + f.z * d - 12 - o.z;
        const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (dist > CONFIG.CARRY_BREAK_DIST) { drop(p, null); return; }
        let k = CONFIG.CARRY_GAIN;
        if (dist * k > CONFIG.CARRY_MAX_SPEED) k = CONFIG.CARRY_MAX_SPEED / dist;
        // motion disabled (DisableMotion, frozen by the map): it doesn't move however we push it, so let go
        const v = e.GetAbsVelocity();
        if (dist > 24 && v.x * v.x + v.y * v.y + v.z * v.z < 4) { if (++p.holdStall > 16) { drop(p, null); return; } } else p.holdStall = 0;
        push(e, { x: dx * k, y: dy * k, z: dz * k }, true);
    } catch (err) { drop(p, null); }
}
function bodyPos(b) {
    if (b.ent) { try { if (b.ent.IsValid()) return b.ent.GetAbsOrigin(); } catch (e) { } b.ent = null; }
    return b.pos;
}
function findTemplate(name) {
    const t = name ? Entities.FindByName(name)[0] : undefined;
    return t instanceof PointTemplate ? t : undefined;
}
function bodyTemplate(team) {
    const ct = findTemplate(CONFIG.BODY_TEMPLATE), t = findTemplate(CONFIG.BODY_TEMPLATE_T);
    return team === 2 ? t || ct : ct || t;
}
function spawnBody(pawn, model) {
    let team = 3;
    try { team = pawn.GetTeamNumber(); } catch (e) { }
    const tpl = bodyTemplate(team);
    if (!tpl || bodies.length >= CONFIG.BODY_MAX) return null;
    try {
        const o = pawn.GetAbsOrigin();
        const ents = tpl.ForceSpawn({ x: o.x, y: o.y, z: o.z + 8 }, { pitch: 0, yaw: pawn.GetAbsAngles().yaw, roll: 0 });
        const e = ents && ents[0];
        if (!e) return null;
        // no SetModel / Teleport on a fresh prop_ragdoll: a model swap left its bone list empty and the next Teleport crashed the server
        if (CONFIG.BODY_SET_MODEL && model && e instanceof BaseModelEntity) e.SetModel(model);
        return e;
    } catch (err) { log("body spawn failed " + err); return null; }
}

// ------------------------------------------------------------------ map entities (converted ttt_* entities, see tools/ttt_convert.py)
const MD = MAP_DATA[Instance.GetMapName()] || MAP_DATA[String(Instance.GetMapName()).replace(/^.*[\\/]/, "")] || null;
const mapState = { btn: new Map(), chk: new Map(), txtOff: new Set(), owner: new Map() };
let gunsEnough = false;
const PRIMARY_CLASSES = ["ak47", "m4a1", "m4a1_silencer", "famas", "galilar", "aug", "sg556", "awp", "ssg08", "scar20", "g3sg1", "mp7", "mp9",
    "mp5sd", "mac10", "ump45", "p90", "bizon", "nova", "xm1014", "mag7", "sawedoff", "m249", "negev"];
// a map's own post-round time (map data "post_time", seconds): ttt_minecraft's diamond win teleports everyone to the End 7 s after the win
function postTime() { return (MD && MD.post_time) || CONFIG.POST_TIME; }   // only called from endRound, after MD exists
function mapFire(ev) { if (MD && MD.settings) Entities.FireInput({ name: "ttt_ms__" + ev, input: "Trigger", delay: 0.05 }); }
function relay(id, ev, activator) { Entities.FireInput({ name: id + "__" + ev, input: "Trigger", activator }); }
function mapRoundStart() {
    ptState.clear(); ownerClear.length = 0;
    mapState.btn.clear(); mapState.chk.clear(); mapState.txtOff.clear(); mapState.owner.clear();
    if (MD) {
        for (const b of MD.buttons || []) mapState.btn.set(b.id, { used: false, next: 0, off: !!b.off });
        for (const id in MD.checks || {}) mapState.chk.set(id, MD.checks[id].on);
    }
    let guns = 0, people = 0;
    for (const w of PRIMARY_CLASSES) for (const e of Entities.FindByClass("weapon_" + w)) { try { if (!e.GetOwner()) guns++; } catch (x) { } }
    for (const c of liveControllers()) if (c.GetTeamNumber() >= 2) people++;
    gunsEnough = guns > 0 && guns >= people * CONFIG.MAP_PRIMARIES_PER_PLAYER;
    if (MD && MD.settings) Entities.FireInput({ name: "ttt_ms__prep", input: "Trigger", delay: 0.05 });
}
function roleOk(slot, want) {
    const r = st(slot).role;
    if (!r || !isAlive(slot)) return false;
    return want === "any" || (want === "inn" && r === R_INN) || (want === "tra" && r === R_TRA) || (want === "det" && r === R_DET);
}
function trapOwner(inflictor) {
    if (!MD || !MD.owners || !inflictor || !mapState.owner.size) return null;
    let n = "";
    try { n = inflictor.GetEntityName(); } catch (e) { return null; }
    if (!n) return null;
    for (const [id, slot] of mapState.owner) { const o = MD.owners[id]; if (o && o.damager === n && slot >= 0) return { slot, name: o.name || "a trap" }; }
    return null;
}
function aimButton(pawn) {
    if (!MD || !MD.buttons || !MD.buttons.length) return null;
    const eye = pawn.GetEyePosition(), f = forward(pawn.GetEyeAngles());
    let best = null, bestDot = -1;
    for (const b of MD.buttons) {
        const s = mapState.btn.get(b.id);
        if (!s || s.off || (b.once && s.used) || now < s.next) continue;
        const dx = b.pos[0] - eye.x, dy = b.pos[1] - eye.y, dz = b.pos[2] - eye.z, d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (d > b.range || d < 1) continue;
        const dot = (dx * f.x + dy * f.y + dz * f.z) / d;
        const cone = d < CONFIG.BUTTON_NEAR ? Math.min(CONFIG.BUTTON_CONE, 0.85) : CONFIG.BUTTON_CONE;   // up close a small button is a big angle
        if (dot > cone && dot > bestDot) { bestDot = dot; best = b; }
    }
    return best;
}
function pressButton(p, pawn) {
    const b = aimButton(pawn);
    if (!b) return;
    const s = mapState.btn.get(b.id);
    s.used = true; s.next = now + Math.max(0.5, b.wait > 0 ? b.wait : 0.5);
    relay(b.id, "pressed", pawn);
    tell(p.slot, "Traitor trap: " + (b.desc || "activated"), 4);
}
function buttonHint(p, pawn) {
    const b = aimButton(pawn);
    if (b) { p.trap = "[E] Traitor trap: " + (b.desc || "use"); p.trapUntil = now + 0.5; }   // its own dark box, see .TrapHint
}
const ptState = new Map();
function ptouchFire(id, activator) {
    if (phase !== P_ACTIVE) return;   // map trigger outputs (win sequences) only in live rounds
    const s = ptState.get(id) || { last: -10, inside: false };
    ptState.set(id, s);
    if (now - s.last < 1) return;
    s.last = now;
    let act = activator;
    if (!act) { const c = MD.ptouch[id]; act = Entities.FindByName(c.ent)[0]; }
    for (const q of players.values()) if (q.hold && act && q.hold === act) drop(q, null);
    relay(id, "touch", act);
}
function ptouchPoll() {
    if (!MD || !MD.ptouch || phase !== P_ACTIVE) return;   // live rounds only; a prop placed during warmup/prep fires once the round goes live
    for (const id in MD.ptouch) {
        const c = MD.ptouch[id], s = ptState.get(id) || { last: -10, inside: false };
        ptState.set(id, s);
        let hit = null;
        for (const e of Entities.FindByName(c.ent)) {
            let o;
            try { o = e.GetAbsOrigin(); } catch (err) { continue; }
            const x = o.x + c.off[0], y = o.y + c.off[1], z = o.z + c.off[2];
            if (x + c.half[0] >= c.mins[0] && x - c.half[0] <= c.maxs[0] && y + c.half[1] >= c.mins[1] && y - c.half[1] <= c.maxs[1]
                && z + c.half[2] >= c.mins[2] && z - c.half[2] <= c.maxs[2]) { hit = e; break; }
        }
        if (hit && !s.inside) ptouchFire(id, hit);
        s.inside = !!hit;
    }
}
// Switched off by a server plugin, the script passes the map's messages on to it as a server command (a plugin can't read map outputs
// safely: CounterStrikeSharp crashes reading IO connections): "echo ttt_srv_msg <slot> <activator name> <op> <id>" (through echo
// because a dedicated server drops Workshop map commands that aren't on Valve's allow list, and echo is on it). slot is the player's
// (-1 for a prop or none), the activator name is "-" for a player or none. Ids are targetnames, never with spaces in converted maps.
function toServer(name, activator) {
    const parts = String(name).split(":");
    let an = "-";
    try { if (activator && slotOf(activator) < 0 && activator.GetEntityName) an = clean(activator.GetEntityName(), 64).replace(/\s/g, "") || "-"; } catch (e) { }
    Console.ServerCommand("echo ttt_srv_msg " + slotOf(activator) + " " + an + " " + clean(parts[1] || "", 16) + " " + clean(parts.slice(2).join(":"), 64));
}
function mapInput(name, fn) {
    Instance.OnScriptInput(name, (inp) => {
        if (mode === M_OFF) { toServer(name, inp && inp.activator); return; }
        if (!live()) return;
        try { fn(inp); } catch (e) { log(name + ": " + e); }
    });
}
if (MD) {
    for (const b of MD.buttons || []) {
        mapInput("ttt:btnoff:" + b.id, () => { const s = mapState.btn.get(b.id); if (s) s.off = true; });
        mapInput("ttt:btnon:" + b.id, () => { const s = mapState.btn.get(b.id); if (s) s.off = false; });
        mapInput("ttt:btntog:" + b.id, () => { const s = mapState.btn.get(b.id); if (s) s.off = !s.off; });
    }
    for (const id in MD.checks || {}) {
        const c = MD.checks[id];
        mapInput("ttt:chkon:" + id, () => mapState.chk.set(id, true));
        mapInput("ttt:chkoff:" + id, () => mapState.chk.set(id, false));
        mapInput("ttt:chk:" + id, ({ activator }) => {
            if (!mapState.chk.get(id)) return;
            relay(id, "found", activator);
            let n = 0;
            for (const q of players.values()) {
                if (q.role !== R_TRA) continue;
                const t = pawnOf(q.slot);
                if (!t || !t.IsAlive()) continue;
                const o = t.GetAbsOrigin(), z = o.z + 36;
                if (o.x >= c.mins[0] - 16 && o.x <= c.maxs[0] + 16 && o.y >= c.mins[1] - 16 && o.y <= c.maxs[1] + 16 && z >= c.mins[2] - 36 && z <= c.maxs[2] + 36) n++;
            }
            if (n) log("tester " + id + ": " + n + " traitor(s) inside");
        });
    }
    for (const id in MD.roles || {}) {
        const want = MD.roles[id];
        mapInput("ttt:role:" + id, ({ activator }) => relay(id, roleOk(slotOf(toPawn(activator)), want) ? "pass" : "fail", activator));
    }
    for (const id in MD.texts || {}) {
        const t = MD.texts[id];
        mapInput("ttt:txtoff:" + id, () => mapState.txtOff.add(id));
        mapInput("ttt:txt:" + id, ({ activator }) => {
            if (mapState.txtOff.has(id) || !t.msg) return;
            if (t.rcv === 0) { const s = slotOf(toPawn(activator)); if (s >= 0) tell(s, t.msg, 5); return; }
            for (const c of liveControllers()) {
                const s = c.GetPlayerSlot(), r = st(s).role;
                if (t.rcv === 1 || (t.rcv === 2 && r === R_DET) || (t.rcv === 3 && r === R_TRA) || (t.rcv === 4 && (r === R_INN || r === R_DET))) tell(s, t.msg, 5);
            }
        });
    }
    for (const id in MD.owners || {}) {
        mapInput("ttt:own:" + id, ({ activator }) => mapState.owner.set(id, slotOf(toPawn(activator))));
        mapInput("ttt:unown:" + id, () => mapState.owner.delete(id));
    }
    for (const id in MD.credits || {}) {
        const n = MD.credits[id];
        mapInput("ttt:cred:" + id, ({ activator }) => {
            const s = slotOf(toPawn(activator)), q = s >= 0 ? st(s) : null;
            if (q && q.credits >= n) { q.credits -= n; relay(id, "ok", activator); } else relay(id, "fail", activator);
        });
    }
    for (const id in MD.ptouch || {}) {
        mapInput("ttt:ptouch:" + id, ({ activator }) => ptouchFire(id, activator));
    }
    if (MD.duck) {
        mapInput("ttt:duck:on", ({ activator }) => { const s = slotOf(toPawn(activator)); if (s >= 0) { st(s).duckUntil = now + 30; tell(s, "Crouch (hold Ctrl) to crawl through", 4); } });
        mapInput("ttt:duck:off", ({ activator }) => { const s = slotOf(toPawn(activator)); if (s >= 0) st(s).duckUntil = 0; });
    }
    for (const a of MD.alphas || []) mapInput("ttt:alpha:" + a, ({ activator }) => { const pw = toPawn(activator); if (pw) setAlpha(pw, a); });
    if (MD.wins) {
        mapInput("ttt:win:t", () => { if (phase === P_ACTIVE) endRound(R_TRA, "The map gave the traitors the win"); });
        mapInput("ttt:win:i", () => { if (phase === P_ACTIVE) endRound(R_INN, "The map gave the innocents the win"); });
        mapInput("ttt:win:d", () => { if (phase === P_ACTIVE) endRound(R_INN, "Draw"); });
    }
}

// ------------------------------------------------------------------ bodies
function aimedBody(pawn) {
    if (!bodies.length) return null;
    const eye = pawn.GetEyePosition(), a = pawn.GetEyeAngles();
    const py = a.pitch * Math.PI / 180, yw = a.yaw * Math.PI / 180;
    const f = { x: Math.cos(py) * Math.cos(yw), y: Math.cos(py) * Math.sin(yw), z: -Math.sin(py) };
    let best = null, bestDot = CONFIG.BODY_CONE;
    for (const b of bodies) {
        const bp = bodyPos(b);
        const dx = bp.x - eye.x, dy = bp.y - eye.y, dz = bp.z + 12 - eye.z;
        const d = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (d > CONFIG.BODY_RANGE + 40) continue;
        const dot = d < 40 ? 1 : (dx * f.x + dy * f.y + dz * f.z) / d;
        if (dot > bestDot) { bestDot = dot; best = b; }
    }
    return best;
}
function searchBody(p, pawn, covert) {
    const best = aimedBody(pawn);
    if (!best) return false;
    // one text for all he learns: a second tell() would replace the first
    const what = best.name + " was " + (best.role === R_INN ? "an " : "a ") + ROLE_NAME[best.role] + ".";
    let text = what;
    if (!best.found && covert) text = "Covert search (not announced): " + what;
    else if (!best.found) {
        best.found = true;
        const bq = players.get(best.slot);
        if (bq && bq.role === best.role) bq.confirmed = true;
        announce(p.name + " found the body of " + best.name + ". They were " + (best.role === R_INN ? "an " : "a ") + ROLE_NAME[best.role] + ".");
        text = "";
    }
    if (p.role === R_DET) {
        text = (text || what) + " Killed by " + best.weapon + " " + Math.round(now - best.time) + "s ago.";
        if (!best.dna.has(p.slot)) {              // (the trail once for each detective)
            best.dna.add(p.slot);
            if (best.killerSlot >= 0 && best.killerSlot !== best.slot && isAlive(best.killerSlot)) {
                p.trackSlot = best.killerSlot; p.trackUntil = now + CONFIG.DNA_TIME; text += " DNA trail on the killer for " + CONFIG.DNA_TIME + "s.";
            } else text += " No DNA trail.";
        }
    }
    if (text) tell(p.slot, text, 8);
    return true;
}

function weaponLabel(hit) {
    if (!hit) return "unknown causes";
    if (hit.weapon) return hit.weapon;
    if (hit.types & CSDamageTypes.BLAST) return "an explosion";
    if (hit.types & CSDamageTypes.BURN) return "fire";
    if (hit.types & CSDamageTypes.FALL) return "a fall";
    return "unknown causes";
}

function onDeath(pawn, attacker, weapon) {
    const vs = slotOf(pawn);
    if (vs < 0) return;
    const p = st(vs);
    p.pendingKill = false;
    closeShop(p);
    if (p.hold) drop(p, null);
    if (!p.deathModel) { try { p.deathModel = pawn.GetModelName(); } catch (e) { } }
    if (phase < P_ACTIVE || !p.role) { p.deathModel = ""; return; }
    let ks = slotOf(attacker);
    const hit = p.lastHit && now - p.lastHit.t < 15 ? p.lastHit : null;
    if ((ks < 0 || ks === vs) && hit) ks = hit.slot;
    const wname = weapon ? weaponName(weapon) : null;
    let pos;
    try { pos = pawn.GetAbsOrigin(); } catch (e) { pos = { x: 0, y: 0, z: 0 }; }
    const ent = spawnBody(pawn, p.deathModel);
    // CS2's own ragdoll beside our body: runKills hides it for a death that came as damage. "kill" in the console, a plugin's suicide, a team change or a death after the round come here only
    if (ent && !p.scaled && CONFIG.HIDE_CLIENT_RAGDOLL) hideDead(p, pawn);
    p.deathModel = "";
    bodies.push({ slot: vs, name: p.name || "someone", role: p.role, pos, ent, time: now, killerSlot: ks, weapon: wname || weaponLabel(hit), found: false, dna: new Set() });
    if (phase !== P_ACTIVE) return;
    const k = ks >= 0 && ks !== vs ? players.get(ks) : undefined;
    if (k && k.role) {
        const kc = Instance.GetPlayerController(ks);
        if (side(k.role) === side(p.role)) { k.karma = Math.max(0, k.karma - CONFIG.KARMA_KILL); k.cleanRound = false; if (CONFIG.HIDE_KILLER) k.scoreDelta--; else if (kc) kc.AddScore(-1); }
        else { if (p.role === R_TRA) k.karma = Math.min(CONFIG.KARMA_MAX, k.karma + CONFIG.KARMA_GOOD_KILL); if (CONFIG.HIDE_KILLER) k.scoreDelta++; else if (kc) kc.AddScore(1); }
    }
    if (p.role === R_TRA) {
        for (const q of players.values()) if (q.role === R_DET && isAlive(q.slot)) q.credits++;
    } else {
        phaseEnd = Math.min(phaseEnd + CONFIG.HASTE_PER_DEATH, activeCap);
        deathsSinceCredit++;
        const bonus = p.role === R_DET || deathsSinceCredit >= CONFIG.CREDIT_EVERY_N_DEATHS;
        if (deathsSinceCredit >= CONFIG.CREDIT_EVERY_N_DEATHS) deathsSinceCredit = 0;
        if (bonus) for (const q of players.values()) if (q.role === R_TRA && isAlive(q.slot)) { q.credits++; tell(q.slot, "+1 credit", 3); }
        GameRules.SetRoundRemainingTime(phaseEnd - now + 20);
    }
}
function weaponName(w) {
    try { const n = w.GetData().GetName(); if (n) return n.replace(/^weapon_/, ""); } catch (e) { }
    try { return w.GetClassName().replace(/^weapon_/, ""); } catch (e) { return "a weapon"; }
}

// ------------------------------------------------------------------ damage
Instance.OnModifyPlayerDamage((ev) => {
    if (!live() || killing) return;
    const victim = ev.player, vs = slotOf(victim);
    const as = slotOf(ev.attacker);
    // prep: players can't hurt each other, but the world (trigger_hurt, falls, traps) still kills, and the dead respawn
    if (phase === P_PREP) return as >= 0 && as !== vs ? { abort: true } : undefined;
    let dmg = ev.damage, changed = false;
    if (phase === P_ACTIVE && as >= 0 && as !== vs) {
        const a = st(as);
        if (a.karmaBase < CONFIG.KARMA_MAX) { dmg *= Math.max(CONFIG.KARMA_MIN_MULT, a.karmaBase / CONFIG.KARMA_MAX); changed = true; }
        if (a.knife && ev.weapon) {
            try { if (ev.weapon.GetData().GetType() === CSWeaponType.KNIFE) { dmg = 500; a.knife = false; changed = true; } } catch (e) { }
        }
    }
    const byPlayer = as >= 0 && as !== vs;
    if (vs >= 0 && phase === P_ACTIVE && dmg >= victim.GetHealth() && ((CONFIG.HIDE_KILLER && byPlayer) || (CONFIG.HIDE_CLIENT_RAGDOLL && bodyTemplate()))) {
        const v = st(vs);
        v.pendingKill = true;
        v.pendingAttacker = !CONFIG.HIDE_KILLER && byPlayer ? ev.attacker : undefined;
        return { damage: Math.max(1, Math.round(dmg)), damageFlags: ev.damageFlags | CSDamageFlags.PREVENT_DEATH };
    }
    if (changed) return { damage: Math.max(1, Math.round(dmg)) };
});

Instance.OnPlayerDamage((ev) => {
    if (!live() || killing) return;
    const vs = slotOf(ev.player);
    if (vs < 0) return;
    const p = st(vs), as = slotOf(ev.attacker);
    if (as >= 0 && as !== vs) {
        p.lastHit = { slot: as, t: now, types: ev.damageTypes, weapon: ev.weapon ? weaponName(ev.weapon) : null };
        const a = st(as);
        if (phase === P_ACTIVE && a.role && p.role && side(a.role) === side(p.role)) {
            a.karma = Math.max(0, a.karma - ev.damage * CONFIG.KARMA_HURT); a.cleanRound = false;
        }
    } else {
        const own = trapOwner(ev.inflictor);
        if (own) p.lastHit = { slot: own.slot, t: now, types: ev.damageTypes, weapon: own.name };
        else if (!p.lastHit || now - p.lastHit.t > 15) p.lastHit = { slot: -1, t: now, types: ev.damageTypes, weapon: null };
    }
    if (p.shopOpen) closeShop(p);
    if (p.pendingKill) {
        if (ev.player.GetHealth() <= 1) killQueue.push(vs);
        else p.pendingKill = false;
    }
});

function runKills() {
    while (killQueue.length) {
        const vs = killQueue.shift(), p = st(vs), pawn = pawnOf(vs);
        if (!pawn || !pawn.IsAlive()) { p.pendingKill = false; continue; }
        try { p.deathModel = pawn.GetModelName(); } catch (e) { p.deathModel = ""; }
        if (CONFIG.HIDE_CLIENT_RAGDOLL && bodyTemplate()) hideDead(p, pawn);
        let attacker = p.pendingAttacker;
        try { if (attacker && !attacker.IsValid()) attacker = undefined; } catch (e) { attacker = undefined; }
        p.pendingAttacker = undefined;
        killing = true;
        try { pawn.TakeDamage({ damage: 1000, attacker, inflictor: attacker, damageTypes: attacker ? CSDamageTypes.BULLET : CSDamageTypes.GENERIC, damageFlags: CSDamageFlags.FORCE_DEATH | CSDamageFlags.IGNORE_ARMOR }); }
        catch (e) { log("kill failed " + e); }
        finally { killing = false; }
        if (pawn.IsValid() && pawn.IsAlive()) { log("hidden kill blocked; check plugins/damage settings"); p.pendingKill = false; if (p.scaled) { p.scaled = false; try { pawn.SetModelScale(1); } catch (e) { } tint(pawn, p.role === R_DET && phase === P_ACTIVE); } }
    }
}

Instance.OnPlayerKill(({ player, attacker, weapon }) => { if (live()) onDeath(player, attacker, weapon); const p = players.get(slotOf(player)); if (p) p.hudNow = true; });      // (his role goes off his HUD in this tick)

// ------------------------------------------------------------------ lifecycle
Instance.OnRoundStart(() => {
    if (mode === M_WAIT) { roundPending = true; return; }
    if (!live()) return;
    now = Instance.GetGameTime(); onRoundStart(); ensureThink();
});
function flushScores() {
    for (const p of players.values()) {
        if (!p.scoreDelta) continue;
        const c = Instance.GetPlayerController(p.slot);
        if (c) c.AddScore(p.scoreDelta);
        p.scoreDelta = 0;
    }
}
Instance.OnRoundEnd(() => { if (!live()) return; flushScores(); if (phase !== P_WAIT) { phase = P_POST; roundEnded = true; endFallbackAt = 0; } for (const p of players.values()) closeShop(p); });
const savedKarma = new Map();
function restoreKarma(p) {
    const k = p.name && savedKarma.get(p.name);
    if (k === undefined) return;
    savedKarma.delete(p.name); p.karma = k; p.karmaBase = k;
}
// Who holds a slot now? Every way in goes through claim(): the first event or tick with a controller. CS2 calls OnPlayerConnect for a bot before his controller exists, `player` is undefined then (seen in CS2,
// 27 Dec 2026, 14 bots of 14; for people nobody has looked), and a slot can change hands with no event at all: whoever is new starts fresh, with the karma he left with if he has been here.
function forget(slot) {
    const q = players.get(slot);
    if (q && q.role === R_TRA) traitorLeft = true;
    if (q && q.hold) drop(q, null);
    if (q && q.name && q.karma < CONFIG.KARMA_START) savedKarma.set(q.name, q.karma);
    players.delete(slot); hudPack.free(slot); boardAt = 0;
    killQueue = killQueue.filter((s) => s !== slot);
    for (const b of bodies) { if (b.killerSlot === slot) b.killerSlot = -1; b.dna.delete(slot); }
    for (const [id, s] of mapState.owner) if (s === slot) mapState.owner.delete(id);
    for (const p of players.values()) { if (p.trackSlot === slot) { p.trackSlot = -1; p.trackUntil = 0; } if (p.lastHit && p.lastHit.slot === slot) p.lastHit.slot = -1; }
}
function claim(c) {
    const s = c.GetPlayerSlot(), old = players.get(s);
    if (!old || old.ctrl !== c) { const L = liveControllers(); if (!L.includes(c)) c = L.find((x) => x.GetPlayerSlot() === s) || c; }      // (compared as think() gets them: an event may hand over another object for the same controller)
    const bot = c.IsBot(); if (old && old.ctrl === c && old.bot === bot) return old;
    const other = !!old && !!old.ctrl;
    if (other) forget(s);
    const p = st(s); p.ctrl = c; p.bot = bot; p.name = clean(c.GetPlayerName()); restoreKarma(p); boardAt = 0;
    if (phase === P_ACTIVE && !p.role && isAlive(s)) p.role = R_INN;
    if (other) resetHud(s);
    return p;
}
Instance.OnPlayerConnect(({ player }) => {
    if (!live() || !player) return;
    if (players.has(player.GetPlayerSlot())) forget(player.GetPlayerSlot());
    claim(player);
});
Instance.OnPlayerActivate(({ player }) => {
    if (!live() || !player) return;
    const p = claim(player); p.name = clean(player.GetPlayerName()); restoreKarma(p); resetHud(p.slot);
    if (CONFIG.TRY_HIDE_KILLFEED) Console.ClientCommand(p.slot, "cl_drawhud_force_deathnotices -1");
});
Instance.OnPlayerDisconnect(({ playerSlot }) => { if (live()) forget(playerSlot); });
Instance.OnPlayerReset(({ player }) => {
    if (!live()) return;
    const s = slotOf(player);
    if (s < 0) return;
    const c = player.GetPlayerController(), p = c ? claim(c) : st(s); p.frozen = false; p.shopOpen = false; p.shopReady = false; p.pendingKill = false;
    if (p.hold) drop(p, null);
    if (p.scaled) { p.scaled = false; try { player.SetModelScale(1); } catch (e) { } }
    try { p.name = clean(player.GetPlayerController().GetPlayerName()); } catch (e) { }
    tint(player, false);
    if (phase === P_ACTIVE && !p.role) {
        p.role = R_INN;
    }
    if (phase === P_ACTIVE && p.role === R_DET) tint(player, true);
    if (phase === P_PREP || phase === P_WAIT) p.loadoutAt = now + 0.3;
    p.nativeHidden = null; p.nativeAt = now + 0.5; p.chatHudUntil = 0;
    resetHud(s);
});
Instance.OnPlayerTeamChanged(({ player }) => { if (!live()) return; const s = slotOf(player); if (s >= 0) resetHud(s); });
Instance.OnCustomHudClicked(({ player, buttonId }) => {
    if (!live() || !player || !/^Shop\d$/.test(buttonId)) return;
    const p = st(player.GetPlayerSlot()), pawn = player.GetPlayerPawn();
    if (!p.shopReady || !pawn || !pawn.IsAlive()) return;
    p.shopSel = Number(buttonId.slice(4)); buy(p, pawn, p.shopSel);
});
Instance.OnPlayerChat(({ player, text }) => {
    if (!live() || !player) return;
    try {
        const s = player.GetPlayerSlot();
        chatLog.push({ t: now, name: clean(player.GetPlayerName()).slice(0, 16), text: String(text).replace(/[\r\n]/g, " ").slice(0, 90), alive: isAlive(s) });
        if (chatLog.length > 20) chatLog.shift();
    } catch (e) { }
    const t = text.trim().toLowerCase();
    if (t === "!rules") tell(player.GetPlayerSlot(), RULES, 15);
    if (t === "!ttt") tell(player.GetPlayerSlot(), "Tap E on a body = identify (Shift+E = covert, not announced). Hold E on a prop or body = carry (E drop, R throw). Hold F = shop (traitor/detective): W/S pick, E buy, F close. Tab = scoreboard. Traitors: aim at a trap and press E. !rules = rules." + (CONFIG.HIDE_NATIVE_HUD ? " Tap F = next weapon. Ctrl+F = chat for " + CONFIG.CHAT_HUD_TIME + "s." : ""), 12);
});

function think() {
    if (mode === M_OFF) return;               // no next think: the script stays idle for the rest of the map
    Instance.SetNextThink(Instance.GetGameTime());
    if (mode === M_WAIT) {
        if (Instance.GetGameTime() < startAt) return;
        start();
    }
    try {
        now = Instance.GetGameTime(); tick++;
        hudBudget = CONFIG.HUD_BUDGET;
        if (GameRules.IsWarmupPeriod() && phase !== P_WAIT) phase = P_WAIT;
        if (cvarsAt && now >= cvarsAt) { cvarsAt = 0; applyCvars(phase !== P_ACTIVE); }
        runKills();
        if (tick % 8 === 4) {
            ptouchPoll();
            for (let i = ownerClear.length - 1; i >= 0; i--) if (now >= ownerClear[i].at) { releaseOwner(ownerClear[i].e, false); ownerClear.splice(i, 1); }
        }
        if (phase === P_PREP && now >= phaseEnd) startActive();
        if (phase === P_ACTIVE && tick % 8 === 0) checkWin();
        if (roundEnded && endFallbackAt && now >= endFallbackAt) {
            endFallbackAt = 0;
            Console.ServerCommand("mp_ignore_round_win_conditions 0");
            GameRules.SetRoundRemainingTime(1);
        }
        const h = findHud();
        const cs = liveControllers();
        if (h) { hudShort = false; hudShare(); if (CONFIG.SCOREBOARD) drawBoard(); }
        for (const c of cs) {
            try {
                const p = claim(c);
                const pawn = c.GetPlayerPawn();
                const alive = !!pawn && pawn.IsValid() && pawn.IsAlive();
                if (alive) {
                    if (!c.IsBot() && (tick + p.slot) % 8 === 0 && now >= p.nativeAt) syncNativeHud(p, pawn);
                    if (p.loadoutAt && now >= p.loadoutAt) { p.loadoutAt = 0; if (phase === P_PREP) giveLoadout(pawn); }
                    playerInput(p, c, pawn);
                    if (p.role === R_TRA && phase === P_ACTIVE && !p.shopOpen && MD && (tick + p.slot) % 8 === 0) buttonHint(p, pawn);
                    if (p.duckUntil > now && (tick + p.slot) % 32 === 0 && !pawn.IsDucked()) { p.msg = "Crouch (hold Ctrl) to crawl through"; p.msgUntil = now + 0.6; }
                    if (p.alpha < 255 && (tick + p.slot) % 16 === 0) { try { const w = pawn.GetActiveWeapon(); if (w) w.SetColor({ r: 255, g: 255, b: 255, a: p.alpha }); } catch (e) { } }
                } else {
                    if (p.shopOpen || p.frozen) closeShop(p);
                    if (p.nativeHidden === true && pawn && pawn.IsValid()) { p.nativeHidden = false; nativeHud(pawn, true); }
                }
                if (h && (hudAll || p.hudNow || (tick + p.slot) % 8 === 0)) { try { p.hudNow = false; drawHud(p, c); } catch (e) { hudShort = true; throw e; } }
            } catch (e) { log("player " + c.GetPlayerSlot() + ": " + e); }
        }
        if (h) {
            if (!hudAll || !hudShort || tick - hudAllAt > 64) { hudAll = false; hudShareSend(); }      // (the tick's budget ran out before everybody had his own: in the next tick; a second at most)
        }
        if (tick % 640 === 0) {
            const s = "phase " + phase + " players " + cs.length + " hud " + (h ? "yes" : "no");
            if (s !== lastStatus) { lastStatus = s; log(s); }
        }
    } catch (e) { log("think: " + e); }
}
function ensureThink() {
    if (thinkStarted) return;
    thinkStarted = true;
    Instance.SetThink(think);
    Instance.SetNextThink(Instance.GetGameTime());
}

// One workshop upload serves both kinds of server. With no server plugin, the script starts SERVER_WAIT seconds after the map loads.
// A server running its own TTT plugin sends "ttt:server" (at map load, and again each round start to be safe) and the script stays off.
function start() {
    mode = M_ON;
    now = Instance.GetGameTime();
    applyCvars(true); cvarsAt = now + 2;            // (once more: a server's mode cfg may run after the map's start and undo them)
    log("started; HUD " + (findHud() ? "found" : "missing (add custom_hud_layout '" + CONFIG.HUD_NAME + "')"));
    if (roundPending) { roundPending = false; onRoundStart(); }
}
function serverOff() {
    if (mode === M_OFF) return;
    const was = mode;
    mode = M_OFF;
    log("a server TTT plugin runs this server; ttt.js is off until the map changes");
    if (was !== M_ON) return;
    // switched off mid-game: hand the players back as CS2 left them
    for (const p of players.values()) {
        try {
            if (p.hold) drop(p, null);
            closeShop(p);
            const pawn = pawnOf(p.slot);
            if (pawn && pawn.IsValid()) {
                if (p.scaled) { p.scaled = false; pawn.SetModelScale(1); }
                if (p.nativeHidden === true) nativeHud(pawn, true);
                if (p.alpha < 255) setAlpha(pawn, 255);   // also the held weapon
                tint(pawn, false);                         // after setAlpha, which keeps the detective tint
            }
            resetHud(p.slot);
        } catch (e) { }
    }
    for (const o of ownerClear.splice(0)) releaseOwner(o.e, false);
    for (const L of hudPack.lays) try { L.ent.Reset(); } catch (e) { }      // the values for everybody too: nothing of this HUD is left
}
Instance.OnScriptInput("ttt:server", () => serverOff());
Instance.OnScriptInput("ttt_server", () => serverOff());   // same, for typing at the console: unquoted, ent_fire splits "ttt:server" at the colon

Instance.OnActivate(() => {
    now = Instance.GetGameTime();
    if (mode === M_OFF) return;
    startAt = now + CONFIG.SERVER_WAIT;
    ensureThink();
    // Handshake: a server TTT plugin answers with ttt:server at once, so switching off doesn't depend on SERVER_WAIT.
    // A server without one just prints the echo line in its console, and the script starts after SERVER_WAIT as before.
    // Sent through echo: a dedicated server drops Workshop map commands that aren't on Valve's allow list, and echo is on it.
    Console.ServerCommand("echo ttt_srv_hello " + VERSION);
    log("v" + VERSION + " loaded; TTT starts in " + CONFIG.SERVER_WAIT + "s unless a server TTT plugin switches this script off");
});
Instance.OnScriptReload({
    before: () => { for (const p of players.values()) closeShop(p); return null; },
    after: () => { thinkStarted = false; roundPending = true;      // (no round start comes by itself: the script holds the round)
        if (mode !== M_OFF) ensureThink(); },
});
