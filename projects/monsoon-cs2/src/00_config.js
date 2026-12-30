// mg_monsoon - Conquest in a monsoon valley: infantry kits, helicopters you fly and ride, a howitzer battery against a rocket
// battery, five flags, tickets. cs_script, with an optional server plugin (WarfareMode: 27_server.js, 29_shop.js; without it no armory and no shop). Rules: docs/DESIGN.md 3; names: docs/CONTRACT.md; HUD ids: docs/SCRIPT.md.
// Every tunable is in CONFIG. Units: Hammer units (40 u = 1 m), seconds, degrees.

const VERSION = "mv-2.13 (30 Dec 2026: the support's ammo crate is a crate on servers too; !armory is named on the class card, in !help, in !controls and once as a hint; mv-2.12: a pilot carries the medic's submachine gun; the medi-shots on the aid crates are there; mv-2.11: eight more uniforms the server can sell; mv-2.10: the lightning stays in the sky, no white screen; mv-2.9: who harms the map's guest dies; mv-2.8: a clear way out of every helicopter seat, parachutes for gunners, a free gunner's seat is a deploy point, no riders on the Apache, points in the scoreboard, real torque, 32 HUD copies that stay small; mv-2.7, playtest 14: no panel of a watched player stays on the screen, the flags climb without starting their waving anew, !class and !air answer in chat; mv-2.6: the AKM, a second camo, a sniper rifle for each side; mv-2.5: a camo and a gold skin for each of our own guns, mv_skin to look at them, the server can switch to CS2's own guns; mv-2.4: the medics' own guns, Thompson and Swedish K; mv-2.3: recon run for 3 kills, a Support can blow up his own crate; mv-2.2, playtest 11: the recon run is a killstreak, boxes can be destroyed, the period guns' names, M14 in the FAMAS slot; mv-2.1: after our own look in CS2: a kit word in the field changes the class too, one recon mark that sweeps over the enemies; mv-2.0: playtest 10: HOLD E is the one ability key on foot, a MEDIC with a health box, the SNIPER's recon run, fire missions for INFANTRY only; mv-1.9: playtest 9: parachutes for helicopter passengers, helicopter guns that turn, the ZPU-4, all-round anti-air guns, no answer to unknown ! words, no round carrying, no bipod, flags go to the side with more men; mv-1.8: single grenades for round points (WarfareMode 1.3), the frag pouch is gone; mv-1.7.1: the WARFARE HUD, the guns ready for the M102, nobody put into another man; mv-1.7: half the engine calls, combat effects, an early second helicopter for the side behind, a weaker bot gunship in small games; mv-1.6: the armory and the shop looks are the server's alone (WarfareMode), no plugin = starting kits; overhaul 7: helicopter picks and class menu (PT9), fire mission killstreak, PILOT at a pad, safe spawns)";

const CONFIG = {
  HUD: "mv_hud", PARAMS: "mv_params",
  // (PT9 / perf B2, 22 Dec) CS2 packs a custom_hud_layout into one buffer (98,304 bytes an entity, measured 27 Dec; an entry counts for ever; our budgets stay far below it: every player's switched-on classes and texts plus the
  // id / class-name tables); one layout for every player passed it at about 9-12 humans (EncodeField overflowed / PackEntity: the
  // server crashes; docs/reference/cs2-gotchas.md). The map carries HUD_COPIES copies of the layout: mv_hud, mv_hud_2 .. mv_hud_<N>
  // (tools/make_map.py), every one on the same xml; a player uses copy (slot % copies found). A map with fewer copies uses what it has
  // (the copies are counted once when the HUD is first found: mv_hud_2, _3 .. until one is missing). HUD_PACK_BUDGET: the script's
  // estimate of a copy's packed size (strings + 2, a switched-on class 4, a text + 4) is logged once when a copy passes it, and shown
  // in the perf line; test/mock.mjs fails a run whose fullest copy passes it.
  // HUD_ENTRIES (26 Dec): one line in the log when a copy holds more (player, panel, class) entries than this; what CS2 can take is not known
  // (26 Dec, playtest 14) 32 copies (8 before): two men a copy. An older map with 8 plays on with 8. Fewer here than the map has: the rest is taken off the map (hudCountCopies),
  // should so many layouts cost the players frames; 16 were enough for 64 men in simulation as long as only few fly
  HUD_COPIES: 32, HUD_PACK_BUDGET: 12500, HUD_ENTRIES: 2000, HUD_SIZE_MAX: 12700, HUD_MARKS_MORE: 1300,      // (HUD_SIZE_MAX: bytes at which bars and needles take no new steps, sights MORE bytes later: 10_util.js hudFull)
  LOBBY_FIRST: 10, LOBBY_RESPAWN: 5,     // seconds in the briefing room (first spawn / round start, later respawns)
  STATION_RADIUS: 80,                    // E range of kit racks, ammo racks, board seats
  PARK_XY: { x: 0, y: 0 },               // pooled props are parked at LAYOUT.map.park_z under this point
  SPAWN_PROTECT: 3,                      // seconds after deploying in which enemy damage is refused (ends early when the player fires)
  // overhaul 5 (walled valley): a living player on foot more than OUT_M u outside the ring wall's centre line (layout.json map.ring:
  // a bail-out over the moat or the outer bank, where there is no way back in) is told, then killed after OUT_S s and respawns
  // Overhaul 6 integration (C9): the play area on foot is now the FOOT line (layout.json map.foot, W2: rubble and collapsed walls with a
  // player clip CLIP_OFF 170 u behind them, tools/mv_ruins.py): more than FOOT_M u past it (the freed band between the line and the ring,
  // a karst top outside it) counts as outside too. FOOT_M 200: behind the clip a standing man reaches at most 167 u past the line (at
  // the mitred corners; 154 on the straight runs), so nobody at the rubble is told. The ring rule stays for the river notches (there the
  // FOOT line runs on the ring's centre line) and for a map without map.foot.
  // Round 6 J1 (PLAN_R6 1): the SW and NE corners (no base there) are cut in by 3 FOOT vertices each, out to the karst bastions
  // (layout.py FOOT, MV_FOOT_CORNERS); the band behind them is heli-only (the karst crowns 4 and 6 stay landing spots). The new
  // edges keep the clip reach at 146-180 u, so FOOT_M 200 still holds. EXIT_GUARD 1: an E press that would put a man on foot
  // outside (playOut at the door, under the seat for a rope, along the track for a jump) is refused with "NO EXIT HERE - OUTSIDE
  // THE PLAY AREA" (30_heli exitRefused; never from a crashing airframe, never a forced exit). 0: exits anywhere, as before.
  // (r6b review) EXIT_M 140: the exit guard refuses a door / rope / jump spot more than 140 u past the FOOT line (the clip_line's inner
  // face is 162 u out, less a 16 u hull): 146-200 u out a man was teleported into the player clip or behind it, under FOOT_M, stuck.
  // (24 Dec 2026) 140 -> 40: measured on the map (check_play 1c), 50-140 u behind the line about 2,600 spots (16 u) have no way back on foot, 0-50 u nine.
  RING: { OUT_M: 120, OUT_S: 3, EVERY: 8, FOOT_M: 200, EXIT_GUARD: 1, EXIT_M: 40 },
  BASE_RADIUS: 1700,                     // "at the base" for an immediate role change (elsewhere a role request waits for the next deploy)
  // (21 Dec, skink52: "!pilot pulls the player straight to the heli pad even if they're alive") the PILOT class (!pilot, !air, !class
  // pilot, the armory's pilot seat) is taken only when dead / in the briefing room (applies at the next deploy, at the pad), or alive within
  // PAD_RADIUS (2D) and PAD_Z of one of his side's pads and not hurt or shooting for COMBAT s. Elsewhere it is refused: no charge, no class
  // change. 700 covers the pad apron, not the base spawns (662-969 u from the nearest pad).
  PILOT_SWITCH: { PAD_RADIUS: 700, PAD_Z: 300, COMBAT: 4 },
  AFK: { TIME: 120, MOVE: 48, EVERY: 1.0 },   // a human with no key, no look and no step for TIME s frees their seat and stops counting
  FEED: { LINES: 3, TIME: 6, UNDER_ATTACK: 20, TICKETS_LOW: [100, 50, 20] },   // event feed (HUD additions, pass 1); toasts stand in without it
  // chat. Server chat lines go out one per SAY_GAP s (CS2's flood limit). `say` is server-wide, so since overhaul 1 per-player things
  // (!help, hints, !pos, the armory list) go to the HUD and captures to the announcement panel; chat is the fallback for a player whose
  // HUD is not up, rate-limited (CONFIG.GAME). CAPTURES / HELP true bring back the playtest-1 chat lines (legacy; HELP covers !help and !pos).
  CHAT: { SAY_GAP: 1.1, SAY_MAX: 12, CAPTURES: false, HELP: false, HINT_AT: 4, HINT_EVERY: 240 },
  // the custom HUD: a call that throws makes the script wait BACKOFF s (doubling up to BACKOFF_MAX), forget what it believed was on screen
  // and send it all again; it never gives up for the map (pass 1 switched the HUD off for good after 20 throws). A client is sent HUD
  // calls only once it is ready: OnPlayerActivate, or READY s after the script first saw it (a listen-server host can miss the event).
  // (PT9 1b) READY 4 -> 2: at map load the class card waited 4 s of a 10 s prep for a host that missed OnPlayerActivate
  HUDRUN: { BACKOFF: 1, BACKOFF_MAX: 8, READY: 2 },
  // (PT9 issue 1a, 22 Dec) the mode config (gamemode_casual.cfg: mp_freezetime 5, mp_warmuptime 60) is applied AFTER the map's
  // OnActivate and reset mp_freezetime, so the briefing ran inside a 5 s freeze in which the class keys were dropped, and warmup end
  // restarted the round again. ENFORCE: read back (Console.GetConvarNumber) and set again at OnActivate, at every round start, every
  // CHECK_EVERY s for CHECK_FOR s after OnActivate and for ROUND_FOR s after each round start (a late mode cfg or a plugin); each fix is
  // one console line "[mv] cvar ... set". (27 Dec) ENFORCE also holds what decides the battle: gamemode_casual.cfg sets mp_respawn_on_death_t / _ct 0, and nobody
  // came back after a death. BOOL: read with GetConvarBoolean (GetConvarNumber on them logs an error and gives undefined). One wrong value means that a
  // whole config came over ours (or the cvars were reset while the empty server slept): then all of CVARS goes out once more. TIMELIMIT: mp_timelimit 5 is CS2's
  // own value (gamemode_custom.cfg) and would end the match after one round: exactly that one becomes this; any other is the server's choice and stays. END_WARMUP: a warmup still running 1 s after OnActivate is ended (GameRules.EndWarmup), so its
  // restart lands before anyone's HUD is up. An operator who wants a freeze or a warmup: END_WARMUP false and an empty ENFORCE.
  ROUNDCFG: { ENFORCE: { mp_freezetime: 0, mp_team_intro_time: 0, mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1, mp_roundtime: 21, mp_buytime: 0, mp_free_armor: 0,
                         mp_death_drop_gun: 0, mp_solid_teammates: 1 }, BOOL: ["mp_respawn_on_death_t", "mp_respawn_on_death_ct"], TIMELIMIT: { FROM: 5, TO: 45 }, END_WARMUP: true, CHECK_EVERY: 2, CHECK_FOR: 45, ROUND_FOR: 6 },
  // (PT9 perf B4, 22 Dec) server-side particle gating: the waterfall spray (mv_falls_fx_*, tools/mv_falls_fx.py) and the river fog
  // (mv_atmos_fog_*, tools/mv_atmos.py) emitters are stopped while no living human is within RADIUS (2D) and started again inside
  // RADIUS - HYST. Found once by class (Entities.FindByClass info_particle_system) and name prefix; checked every EVERY s, at most
  // PER_TICK inputs a tick. Saves client particle work only while nobody is near; a map without the emitters does nothing.
  // (round 7 K3) mv_rain_*: the seven rain columns at the flags and bases spawn 1,750 particles / s each and have no draw distance of
  // their own; NEAR gives a prefix its own radius (a 120-u column of thin streaks is nothing to see past 1,800 u)
  FXGATE: { ON: true, PREFIX: ["mv_falls_fx_", "mv_atmos_fog_", "mv_rain_"], NEAR: { mv_rain_: 1800 }, RADIUS: 3000, HYST: 500, EVERY: 1.0, PER_TICK: 24 },

  // ---- roles. Overhaul 4: every human is "infantry" (classes differ in kit only; PILOT is a class: 03_cfg_game.js CLASSES). The
  // artillery and air roles remain for the AI director's bots only; the role draws (ARTY_CHANCE, AIR_*) went with the human roles.
  ROLES: {
    ARTY_CREW: 2,                        // AI crew bots per gun (the director seats one)
  },

  // ---- infantry kits (DESIGN 3.1, docs/WEAPONS.md). Weapon classes are stock CS2 entries; era stats and the remodelled models come
  // from the addon's scripts/weapons.vdata (tools/mv_weapons.py), never from the script. One class = one model for both sides.
  PISTOL: { 2: "weapon_glock", 3: "weapon_hkp2000" },
  PISTOL_NAME: { 2: "TT-33", 3: "M1911A1" },
  // `unlock`: the upgrade (CONFIG.UNLOCKS id) a kit needs, bought this round in the server's armory (docs/WEAPONS.md; UNLOCKS below).
  // Overhaul 6 (S2, Playtest 7): everyone starts on the weaker rifle (Galil AR / FAMAS) and the sniper on the SSG 08; the server's armory sells the
  // AK-47 / M4A4 or M4A1-S (the US player picks: two kits under one unlock) and the AWP. Stock names: the feedback asked for them by name.
  // (The marksman SKS / M14 and the shotgun went: weapon_galilar is the T rifle now. Integration S2-A1: tools/mv_weapons.py leaves the
  // Galil AR, FAMAS, SSG 08, M4A4, M4A1-S and AWP stock, and checks it; docs/WEAPONS.md "Stats".)
  KITS: {
    rifle:    { label: "RIFLEMAN",       weapon: { 2: "weapon_galilar", 3: "weapon_famas" }, name: { 2: "GALIL AR", 3: "FAMAS" } },
    // (S3) max = a fixed limit per side (the class's: SUPPORT 4, SNIPER 5); per / share = a share of the side
    // (PT9 issue 3, 22 Dec) both sides' SUPPORT carries the M249 (the T Negev was very inaccurate until it had fired a while); one
    // vdata entry (tools/mv_weapons.py weapon_m249: 35 damage, 100 rounds, 600 rpm, 190 u/s) for both, the world model is the M249
    mg:       { label: "MACHINE GUNNER", weapon: { 2: "weapon_m249", 3: "weapon_m249" },  name: { 2: "M249", 3: "M249" }, max: 4 },
    // (playtest 10, 24 Dec) the MEDIC's sub-machine gun: the MAC-10 (1964) and the MP5-SD (the MP5 of 1964), under their CS2 names like the other
    // kits. Both stock (tools/mv_weapons.py STOCK): 29 damage, 30 rounds, 800 rpm against 28, 30, 750: the same gun in a fight
    smg:      { label: "MEDIC",          weapon: { 2: "weapon_mac10", 3: "weapon_mp5sd" }, name: { 2: "MAC-10", 3: "MP5-SD" }, max: 4 },
    // (S3) the launcher is the AI's only: ANTI-TANK left the classes (Playtest 7 "no need for anti-tank"); no rack issues it, the
    // AT bots (CONFIG.AI.AT_BOTS) keep their scripted rockets at flying helicopters (85_ai), which the balance runs are tuned with
    at:       { label: "ANTI-TANK",      weapon: { 2: "weapon_taser", 3: "weapon_taser" }, name: { 2: "RPG-7", 3: "M79" }, share: 0.25, aiOnly: true },
    scout:    { label: "SNIPER",         weapon: { 2: "weapon_ssg08", 3: "weapon_ssg08" }, name: { 2: "SSG 08", 3: "SSG 08" }, max: 5 },
    ak:       { label: "RIFLE",          weapon: { 2: "weapon_ak47", 3: "weapon_m4a1" },   name: { 2: "AK-47", 3: "M4A4" }, unlock: "rifle" },
    m4s:      { label: "RIFLE",          weapon: { 2: "weapon_ak47", 3: "weapon_m4a1_silencer" }, name: { 2: "AK-47", 3: "M4A1-S" }, unlock: "rifle", ctOnly: true },
    awp:      { label: "AWP",            weapon: { 2: "weapon_awp", 3: "weapon_awp" },     name: { 2: "AWP", 3: "AWP" }, max: 5, unlock: "awp" },
    // (S3: the ASSAULT class's carbine went with the class)
  },
  KIT_ORDER: ["rifle", "ak", "m4s", "mg", "smg", "scout", "awp"],
  INF_ARMOR: 50, INF_HELMET: true,
  // the launcher (the Zeus is its trigger). AT_TEAM overrides per side: the US grenadier's M79 lobs a 40 mm grenade at its real 76 m/s
  // (3040 u/s) under real gravity (392 u/s2) and reloads in seconds; the NVA's RPG-7 flies flat and hits harder but reloads slowly
  AT: { SPEED: 2200, GRAVITY: 60, BLAST: 180, DAMAGE: 120, HELI: 45, RELOAD: 25, LIFE: 5, GUN_DISABLE: 150, PROX: 44 },
  AT_TEAM: { 3: { SPEED: 3040, GRAVITY: 392, BLAST: 150, DAMAGE: 100, HELI: 24, RELOAD: 8, LIFE: 4, GUN_DISABLE: 110 } },
  // rifle rounds on a helicopter, by weapon class (OnBulletImpact); anything else = DEFAULT
  // (S2: the starting Galil AR / FAMAS 1.0, the bought AK-47 / M4 DEFAULT 1.2: the bots' carbines (0.9) and shotguns (0.6) became
  // rifles, and with the starters at 1.2 the bots-set helicopter life median fell from 61-65 s to 49-50 s in sim_balance; the SSG 08 both
  // sides 2.5 (the old M21 figure); the AWP 2 (review S2-A3: at 3 the bots-set helicopter life averaged 54.5 s over 4 seed sets
  // against 59.3 s before S2; at 2 it is 59.8 s))
  BULLET_VS_HELI: { DEFAULT: 1.2, weapon_galilar: 1.0, weapon_famas: 1.0, weapon_m249: 3, weapon_negev: 3, weapon_scar20: 2, weapon_g3sg1: 2.5, weapon_ssg08: 2.5, weapon_awp: 2, weapon_nova: 0.6, weapon_mac10: 0.9, weapon_mp7: 0.9, weapon_mp5sd: 0.9 },

  // ---- deeds and the armory (docs/WEAPONS.md). The points, the prices and the purchases are the server's (a plugin with the feature
  // `economy`, 27_server.js); without it there is no armory and everyone plays with his class's starting kit. No amount is kept here.
  REQ: {
    ASSIST_DMG: 30, ASSIST_TIME: 10,     // an assist: this much damage in the last ASSIST_TIME s to a man someone else kills
    // (overhaul 6, S3) unlocks that last "until death or round end"; the plugin hears of them in `hello` (its Economy.LifeUnlocks)
    LIFE_UNLOCKS: ["pilot"],
    // (PT9 decision, 22 Dec) the PILOT seat a flag capture earns (25_weapons grantSeat; the map's own, with or without a plugin) survives
    // this many deaths: the PILOT keeps the class through his next death and deploys at the pad as PILOT (he can only take the class alive at
    // his pad, so a capture far from it was almost never usable); his following death ends it. A BOUGHT seat, and 0 here: his next death.
    GRANT_GRACE: 1,
    SHOW_EVERY: 8,                       // ticks between "upgrade ready" checks
  },
  // id -> { kit (a primary upgrade: the kit it opens; `alt` = the other kit the same unlock opens, the US M4A1-S) | cls (a class it opens) |
  // nade (one grenade: the server's plugin checks, charges and hands it out itself, WarfareMode 1.3), labels }. The server's c1 says which are sold here and for how much. `!armory <id>`; aliases name the weapons.
  UNLOCKS: {
    rifle:    { kit: "ak", alt: "m4s", label: "RIFLE" },
    pilot:    { cls: "pilot", label: "PILOT", name: { 2: "PILOT SEAT", 3: "PILOT SEAT" } },
    awp:      { kit: "awp", label: "AWP" },
    smoke:    { nade: true, label: "SMOKE", name: { 2: "RDG-2 SMOKE", 3: "M18 SMOKE" } },
    fire:     { nade: true, label: "FIRE", name: { 2: "MOLOTOV", 3: "AN-M14 INCENDIARY" } },
    frag:     { nade: true, label: "FRAG", name: { 2: "RGD-5 FRAG", 3: "M26 FRAG" } },
  },
  UNLOCK_ORDER: ["rifle", "pilot", "awp", "smoke", "fire", "frag"],
  UNLOCK_ALIAS: { ak: "rifle", ak47: "rifle", m4: "rifle", m4a4: "rifle", m4a1: "rifle", m4s: "rifle", m4a1s: "rifle", silencer: "rifle", upgrade: "rifle",
                  nades: "frag", frags: "frag", pouch: "frag", grenades: "frag", he: "frag", molotov: "fire", incendiary: "fire", incgrenade: "fire", sniper: "awp", scope: "awp", seat: "pilot", heli: "pilot", fly: "pilot" },
  // the alias words that pick the US M4A1-S (the rifle unlock's `alt` kit) rather than the M4A4
  UNLOCK_ALT_WORDS: ["m4s", "m4a1s", "silencer"],

  // ---- (overhaul 6, S3) the SUPPORT class's ammo crate (src/28_crate.js). One alive per soldier and the cooldown: CONFIG.SERVER
  // CRATES_ALIVE / CRATE_COOLDOWN (45 s; the plugin's Economy rule in server mode). AHEAD: put down this far in front of him (pulled in
  // short of a wall; STEP = most height difference from his feet); LIFE s, REFILLS teammates; RADIUS / Z = reach; a teammate is
  // refilled when he lacks at least MIN_ROUNDS reserve (in the API's unit) or MIN_FRAC of the maximum (magazine-counted vdata), each teammate once per AGAIN s per crate; EVERY s between checks.
  // The prop: a map pool POOL<k> (k 1..POOL_MAX; none yet), else Entities.Spawn of CLASS with the side's MODEL (both already in the map:
  // the NVA ammo case, the US ammo crate) and KEYVALUES (massScale: heavy, so walking teammates do not shove it about). BOTS: bots
  // put none down (their ammo is the CS2 bot's own).
  // PAY_ROUND (S5): resupplies that count for a SUPPORT in a round (one a teammate per AGAIN s, for a primary short of MIN_ROUNDS)
  CRATE: { ON: true, AHEAD: 56, STEP: 48, LIFE: 120, REFILLS: 12, RADIUS: 110, Z: 90, MIN_ROUNDS: 10, MIN_FRAC: 0.2, AGAIN: 30, EVERY: 0.5, BOTS: false, PAY_ROUND: 8,
           POOL: "mv_crate_", POOL_MAX: 8, SPAWN: true, PRECACHE: true, CLASS: "prop_physics_override", KEYVALUES: { massScale: 6 },
           MODEL: { 2: "models/mv/ext/nva_ammo_case/nva_ammo_case.vmdl", 3: "models/mv/ammo_crate/ammo_crate.vmdl" } },
  // ---- (overhaul 6, S3) pilots steal enemy helicopters (src/32_steal.js). A PILOT on foot holds E for HOLD s within RADIUS of an enemy
  // airframe that is landed (on its pad or in the field), empty and not engine-out: it changes sides and he is in its pilot seat. Any
  // damage to him or to it, letting go of E, walking off, or anyone boarding cancels it. A stolen airframe is the thief side's until
  // it is destroyed or the round ends (it then comes back on its own pad for its own side); its ground crew is the thief side's: an
  // abandoned stolen one is fetched to one of their spare pads (any of their pads repairs it). FEED: both sides are told.
  // ABANDON (S3 review R6): a stolen airframe landed with nobody in any seat for ABANDON s goes home (its own side, its own pad), so a
  // side does not lose its one live airframe for the round to a thief who parks it and walks away. 0 = off (stays the thief side's).
  // RESPAWN_GUARD (S5): a respawned airframe cannot be stolen for that long (a PILOT camping the enemy pad took each new one as it
  // appeared: the 3 s SPAWN_GUARD stops damage only). ABANDON counts a stolen airframe as in use only with its pilot seat taken or a
  // human aboard (a bot gunner left in it kept the other side's only airframe away all round).
  STEAL: { ON: true, HOLD: 3, RADIUS: 300, Z: 220, FEED: true, ABANDON: 60, RESPAWN_GUARD: 20 },

  // ---- uniforms: applied only when a cache prop mv_cache_1..16 holds that model (so a missing model is never set).
  // The four converted GMod player models (create/playermodels), copied into the addon at their own paths.
  UNIFORMS_ON: true, UNIFORM_DELAY: 0.25, CACHE_PROPS: 16,
  UNIFORMS: {
    2: ["models/player/gmod/nva_soldier/nva_soldier.vmdl", "models/player/gmod/vietcong_soldier/vietcong_soldier.vmdl"],
    3: ["models/player/gmod/soldier2_woodland/soldier2_woodland.vmdl", "models/player/gmod/us/us.vmdl"],
  },

  // ---- conquest (DESIGN 3.4)
  CONQUEST: {
    // holding BLEED_FLAGS+ bleeds 1 ticket / BLEED_SECONDS per flag over 2. 500 / 6 s is the simulated tuning (review pass 1; DESIGN 3.4
    // records it since overhaul 1: the design's 400 / 3 s gave 8 min rounds). Per-flag need / time, phases, waves: CONFIG.GAME (03_cfg_game)
    TICKETS: 500, DEATH_COST: 1, BLEED_FLAGS: 3, BLEED_SECONDS: 6, NEUTRAL_FIRST: false,
    // (balance, 22 Dec) longer rounds on a full server: with more than ABOVE players on the two sides (bots count) a round starts with
    // FULL.TICKETS. Counted at the round start and again when the battle begins; it then holds for the round. OFF: design/monsoon_script/REPORT.md
    FULL: { ON: false, ABOVE: 40, TICKETS: 900 },
    ROUND_SECONDS: 1200, CAPTURE_SECONDS: 15, CAPTURE_MAX: 3, DECAY: 0.05, CAP_HEIGHT: 260,
    // the flag on its pole (models/mv/flag_pole: poses flag_00 = at the foot .. flag_20 = at the top, tools/mv_flag_anim.py) follows the
    // capture: the owner's flag comes down over the first half, the taker's goes up over the second, it reaches the top at the flip.
    // POSE_RATE: poses per second the cloth may travel (smooths the 4 Hz capture steps); ANIM: input that plays a pose
    // (only where the map has no mv_flagcloth_<id>, or CLOTH.ON is false: every pose is another sequence, so the waving starts anew with each)
    POSES: 21, POSE_RATE: 6, POSE_ANIM: "SetAnimationLooping", POSE_IDLE: "SetIdleAnimationLooping",
    // (26 Dec, skink52: "the flags bug back to the start of their flapping animation every time they climb") the cloth is a prop of its own,
    // mv_flagcloth_<id>, with one endless waving sequence; the script moves the prop up and down the pole (Move, each tick while it travels,
    // the client interpolates) and never touches its animation. TOP: its origin above the pole's foot when hoisted, TRAVEL: how far it comes
    // down (tools/mv_flag_anim.py CLOTH_Z, TRAVEL). FOLLOW: how tightly it follows the bar (1/s), MAX: u/s, FOOT: the colour changes this low.
    // ON: false = the 21 poses as before (the pole gets the model WHOLE back)
    CLOTH: { ON: true, TOP: 345, TRAVEL: 256, FOLLOW: 4, MAX: 130, FOOT: 4, EPS: 0.05, WHOLE: "models/mv/flag_pole/flag_pole.vmdl" },
    TICK: 0.25,                           // seconds between flag presence checks
    // TerminateRound delay (the win screen lives inside it: overhaul 1, was 6); FireWinCondition fallback; the script restarts its own round
    END_DELAY: 14, RESTART_FALLBACK: 30, SELF_RESET: 50,
  },

  // ---- helicopters (DESIGN 3.2). Model numbers are in HELI_MODELS; offsets are in the NOSE frame: x forward, y left, z up,
  // origin on the ground under the mast.
  HELI: {
    COUNT: 3, HEALTH: 100, SMOKE_HP: 35, RESPAWN: 45, WRECK_TIME: 40, SPAWN_GUARD: 3, ABANDON: 45, FETCH: 3, LOSS_TICKETS: 0,   // FETCH: own pilot waits on the pad
    VS_MAX: 380, VS_EASE: 0.4, VS_SETTLE: 1.5,              // collective
    YAW_RATE: 70, YAW_GAIN: 3.5,                            // pedals: nose follows the eye yaw
    V_FWD: 900, V_BACK: 350, V_SIDE: 380, ACCEL: 0.7,       // cyclic: speed eases to the target at ACCEL / s
    TILT_PITCH: 18, TILT_ROLL: 14, TILT_ACC: 0.65, TILT_RATE: 40, PITCH_SIGN: 1, ROLL_SIGN: 1,   // Source pitch + = nose down
    GE_ALT: 120, GE_VS: 120,                                // ground effect
    LAND_TILT: 8, LAND_SPEED: 140, CRASH_BASE: 15, CRASH_DIV: 12, CRASH_KILL: 60,
    HIT_BASE: 5, HIT_DIV: 12, ROTOR_DAMAGE: 12, ROTOR_COOLDOWN: 0.5, ROTOR_MIN_ALT: 40, BODY_UP: 70, BODY_AHEAD: 140,
    SPINDOWN: 2.5, SPIN_RATE: 300, GRAVITY: 600, CRASH_CREDIT: 10, CRASH_BLAST: 300, CRASH_BLAST_DAMAGE: 80,
    PAD_RADIUS: 260, REPAIR_TIME: 8, REARM_TIME: 20,        // on the own pad: full health after REPAIR_TIME, all rockets after REARM_TIME (overhaul 4: 4 in 20 s)
    BOARD_RADIUS: 300, BOARD_ALT: 90, ROPE_ALT: 450, ROPE_SPEED: 300, ROPE_DROP: 60, ROPE_FALL: 260, ROPE_SAFE: 3,
    BOUNDS: { HARD: 600, AHEAD: 1.5, HOME_SPEED: 500 },     // soft box = LAYOUT.map.air; HARD beyond it destroys (= layout.json map.air_hard). ov5 fix pass: back to 600 / 1.5 s (HARD 300 + AHEAD 2.5 took the stick 1,100-1,300 u inside the ring wall at cruise; test/mock_heli_sim "soft wall onset")
    // chase camera (overhaul 5, helicam: docs/OVERHAUL_5_HELICAM.md): pivot FUP over the origin (the rotor hub), the camera BACK behind
    // and LIFT above it in the view frame (BACK_FAST / LIFT_FAST at V_FWD), so the hull sits in the lower third and the centre crosshair
    // is clear air; CLIP_PAD = the script's mirror of clipCameraOffset stops this far short of a solid. These are the Apache's; a model's
    // own CAM (04_cfg_heli2.js) goes over them. UP 110 = the pre-overhaul-5 pivot, read only by test/mock.mjs's pilot drivers.
    CAM: { BACK: 620, BACK_FAST: 760, LIFT: 140, LIFT_FAST: 150, FUP: 150, CLIP_PAD: 16, UP: 110, TAU: 0.5, MIN_STEP: 6, EVERY: 2 / 64, RETURN: 0.3 },
    // overhaul 4 (skink52: "too overpowered ... 4 rockets / base reload ... L, R, L, R ... difficult to use as anti infantry"): single
    // rockets every INTERVAL s, pods alternating; a small warhead (BLAST / DAMAGE, the blast() falloff from the chest) that does not kill a
    // man on a near miss; DIRECT = the hit on a man the rocket's path passes through (the 44 u chest sphere); HELI / GUN_DISABLE stay strong.
    // (mv-1.0.1: pairs every 0.6 s, BLAST 300, DAMAGE 150, GUN_DISABLE 260; the barrage reward keeps those numbers: CONFIG.HELI.BARRAGE)
    // fix pass: DIRECT_R = the two body spheres (hips, chest) a rocket must pass through for DIRECT; SPREAD_MIN (rad) = the least
    // dispersion of a pod rocket (a human pilot fired at 0.008: 1 rocket killed a man standing still at 1500 u about half the time)
    ROCKET: { SPEED: 2600, GRAVITY: 120, BLAST: 120, DAMAGE: 110, DIRECT: 150, DIRECT_R: 20, SPREAD_MIN: 0.028, HELI: 90, INTERVAL: 0.35, LIFE: 6,
              GIMBAL_YAW: 8, GIMBAL_UP: 6, GIMBAL_DOWN: 35, GUN_DISABLE: 200 },
    HIT_RADIUS: 150, HIT_UP: 80,                            // sphere used for hitscan / projectile hits on a helicopter
    TRACER_EVERY: 2, TRACER_SPEED: 9000, SOUND_EVERY: 2, IMPACT_EVERY: 0.18,     // IMPACT_EVERY: s between dirt puffs where a gun's rounds land
    ROTOR_RPM: 1100,                                        // degrees per second of the Hip rotor props at full speed
    SPOOL: 3.0,                                             // seconds for the rotor to spin up / down
    AUTOLAND_VS: -200,                                      // a helicopter left without a pilot in the air settles at this rate
    DUST_ALT: 220,
  },
  // The numbers below are DEFAULTS. The map generator exports the models it was built with as LAYOUT.models (tools/mv_models.py:
  // nose yaw, rotor radius, hub, seats, exits, pods, gun muzzle / camera per helicopter) and heliModel() overwrites these with them,
  // so a model swap is a change in mv_models.py only. Defaults here = the converted Mi-8 (measured from its SMDs, 12 Nov 2026).
  HELI_MODELS: {
    // CC-BY Apache (tools/apache_setup.py -> out/apache.json -> LAYOUT.models.apache)
    apache: {
      // CS2's prop_dynamic has no "SetAnimation" input (playtest 1: the rotors never turned): SetAnimationLooping plays a sequence,
      // SetIdleAnimationLooping makes it the one the prop returns to, SetPlaybackRate spools it (core/base.fgd)
      // (S5 round 3, 20 Dec) HEALTH 100 -> 120. Each airframe takes about the same AT damage a round (sim_balance mixed: about 470 on the
      // AH-64, 510 on the Mi-8TV), but the RPG-7's 45 a hit was 45 % of the AH-64 against the M79's 24 = 15 % of the Mi-8TV, so an AH-64
      // going home hurt rarely got there: it lost 3.8 airframes a round against the Mi-8TV's 2.0 (258 damage taken per airframe lost,
      // against 920). At 120 the mixed set loses 2.1 / 2.7 (CT airframe life median 77 -> 133 s); the AI AH-64 goes home at half (RTB_HP
      // 60, 04_cfg_heli2.js) as it did at 100. 130 overshot in round 2 (CT life 225 s). out/ov6/bal/fix_r3/steps.md
      // (overhaul 6 integration, balance round 2, 21 Dec) 120 -> 125. On the integrated world (B centred) the mixed set (human pilots)
      // still lost 2.81 AH-64s a round against 2.07 Mi-8TVs (CT 36 % over T; target within 25 %). At 125: 2.46 / 2.07 (19 %), T win 50 ->
      // 51 %, CT airframe life median 121 -> 155 s (inside 60-180). sim_balance 80 x 32, seed sets 101 / 2001 / 4001 / 6001.
      // out/ov6/integ/bal2/steps.md
      label: "AH-64", HEALTH: 125, NOSE_YAW: -90, ROTOR_R: 303, ROTOR_Z: 156, ANIMATED: true, ANIM_INPUT: "SetAnimationLooping",
      IDLE_INPUT: "SetIdleAnimationLooping", RATE_INPUT: "SetPlaybackRate",
      ANIMS: { off: "idle", slow: "spin_slow", full: "spin" },
      // the pilot can fire the chin gun himself (MOUSE2, slaved to his crosshair) while nobody sits in the gunner seat, as the real AH-64
      PILOT_GUN: "chin",
      SEATS: [{ kind: "pilot", off: [58.6, 0, 68.5] }, { kind: "gunner", off: [109.3, 0, 50.9] },
              { kind: "rider", off: [-4.6, 79.3, 80.2] }, { kind: "rider", off: [-4.6, -79.3, 80.2] }],
      EXIT: [[40, 150, 0], [40, -150, 0], [-60, 170, 0], [-60, -170, 0]],
      ROCKETS: 4, REARM_TIME: 20, PODS: [[27.1, 63.6, 59.6], [27.1, -63.6, 59.6], [27, 95, 60], [27, -95, 60]],
      // (S5 balance pass) damage 24 -> 36: the 30 mm round hit for less than the Mi-8TV's 7.62 mm PK (32); 36 at 0.1 s is about the
      // PK's damage a second (360 against 356). The sims (bots set: CT's airframe killed 5-6 a round, T's 12-13) had the AH-64 the
      // weaker gunship by far, and a helicopter that kills little costs its side the men in it (docs/SCRIPT.md "Fix pass 2 balance").
      GUN: { name: "M230 30 MM", muzzle: [153, 0, 27.2], cam: [118, 0, 74], yaw: 0, cone: 110, up: 15, down: 60,
             interval: 0.1, damage: 36, heli: 2.5, range: 5200, spread: 0.012, overheat: 6, cool: 4, belt: 120, reload: 5 },
    },
    // Mi-8 slick: pilot left seat, PK in the open left door, four riders on the cabin floor (floor z 30, cockpit floor z 40)
    hip: {
      label: "Mi-8", HEALTH: 170, NOSE_YAW: 0, ROTOR_R: 418, ROTOR_Z: 149.5, ANIMATED: false, HUB: [0, 0, 149.46], TAIL: [-513.2, 22.21, 157.27],
      // the transport's pilot had nothing to fire (playtest 1: "helicopters need weapons"): a fixed nose machine gun on MOUSE1 (the
      // Mi-8TV's A-12.7 mount), a small gimbal around the nose; the door gun stays with the gunner seat
      PILOT_GUN: { name: "A-12.7 NOSE MG", muzzle: [222, 0, 50], yaw: 0, cone: 7, up: 4, down: 14,
                   interval: 0.11, damage: 26, heli: 2.5, range: 4600, spread: 0.012, overheat: 5, cool: 4, belt: 150, reload: 5 },
      SEATS: [{ kind: "pilot", off: [176, 22, 56] }, { kind: "gunner", off: [119, 30, 46] },
              { kind: "rider", off: [62, 22, 46] }, { kind: "rider", off: [62, -22, 46] }, { kind: "rider", off: [4, 22, 46] }, { kind: "rider", off: [4, -22, 46] }],
      EXIT: [[119, 140, 0], [60, 140, 0], [180, 140, 0], [0, 140, 0], [-110, 140, 0], [-170, 140, 0]],
      ROCKETS: 0, PODS: [],
      GUN: { name: "PK DOOR GUN", muzzle: [119.5, 74, 61.5], cam: [119, 44, 78], yaw: 90, cone: 60, up: 25, down: 60,
             interval: 0.09, damage: 32, heli: 2, range: 4800, spread: 0.014, overheat: 8, cool: 4, belt: 200, reload: 4 },
    },
    // Mi-8 gunship: six UB-16 pods on outriggers (fired in left / right pairs), the same door gun, two riders
    hip_gun: {
      label: "Mi-8TV", HEALTH: 160, NOSE_YAW: 0, ROTOR_R: 418, ROTOR_Z: 149.5, ANIMATED: false, HUB: [0, 0, 149.46], TAIL: [-513.2, 22.21, 157.27],
      SEATS: [{ kind: "pilot", off: [176, 22, 56] }, { kind: "gunner", off: [119, 30, 46] },
              { kind: "rider", off: [62, 22, 46] }, { kind: "rider", off: [62, -22, 46] }],
      EXIT: [[119, 175, 0], [180, 175, 0], [60, 175, 0], [0, 175, 0]],
      ROCKETS: 4, REARM_TIME: 20, PODS: [[57, 104, 35], [57, -104, 35], [57, 124, 35], [57, -124, 35], [57, 83, 35], [57, -83, 35]],
      GUN: { name: "PK DOOR GUN", muzzle: [119.5, 74, 61.5], cam: [119, 44, 78], yaw: 90, cone: 60, up: 25, down: 60,
             interval: 0.09, damage: 32, heli: 2, range: 4800, spread: 0.014, overheat: 8, cool: 4, belt: 200, reload: 4 },
    },
  },
  WRECK_YAW: 0,                           // added to the nose yaw when the crash hulk is put down (LAYOUT.models.wreck.yaw overrides)
  HELI_KINDS: { 2: ["hip", "hip", "hip_gun"], 3: ["apache", "apache", "apache"] },

  // ---- artillery (DESIGN 3.3)
  ARTY: {
    GUNS: { 2: 3, 3: 2 }, MAX_LOAD: { 2: 4, 3: 1 }, SHELLS: { 2: ["rocket"], 3: ["he", "smoke", "beehive"] },
    SHELL_NAME: { he: "HE", smoke: "WP SMOKE", beehive: "BEEHIVE", rocket: "HE ROCKET" },
    SIGMA: { 2: [70, 0.035], 3: [30, 0.02] },             // spread sigma = a + b x range
    FLIGHT_BASE: 2.4, FLIGHT_PER_UNIT: 1 / 1700, WHISTLE: 2.0, FALL_TIME: 1.2, FALL_HEIGHT: 2600,
    HE_RADIUS: 360, HE_DAMAGE: 190, COVER: 0.5, HELI_RADIUS: 260, HELI_DAMAGE: 70, FRIENDLY_SPLASH: false,
    SMOKE_TIME: 25, SMOKE_RADIUS: 200,
    BEEHIVE: { RANGE: 900, CONE: 25, DAMAGE: 60, HELI: 30, AUTO: true },   // AUTO (overhaul 4): HE fired inside RANGE goes as beehive
    SALVO_INTERVAL: 0.8, COOLDOWN: 1.5,
    LAY_MIN: 0.5, LAY_MAX: 3, LAY_RATE: 40,              // seconds = angle change / LAY_RATE, clamped
    ELEV_MIN: 12, ELEV_MAX: 62, RANGE_MAX: 13000, RECOIL: 26, RECOIL_TIME: 0.7,
    BREECH_RADIUS: 110,
    // overhaul 4: a manned gun loads itself, one round per AUTO_LOAD s (T launcher 4 s a rocket up to MAX_LOAD 4, CT howitzer 5 s a
    // shell). SEAT_OFF = the sight seat in the gun's frame [forward, left, up]
    // when the map has no mv_gunseat_<tg>_<k> (beside the breech, outside the carriage's trail)
    // (overhaul 4 fix pass, review 4: T 3 s put about twice the HE of the CT battery on target; sim_balance bots, 4 seed sets x 40:
    // T 3 s 55-63 %, 4 s 60 / 33 / 48 / 57 % (mean 50), 4.5 s 45 / 28 / 50 / 48 %, 6 s 38 %: 4 s)
    AUTO_LOAD: { 2: 4, 3: 5 }, SEAT_OFF: { 2: [-88, 4, 0], 3: [-30, 112, 0] },      // SEAT_OFF = tools/mv_entities.py GUNSEAT_OFF (23 Dec: 17 u out, clear of the turned M102)
    // (23 Dec) the world yaws a gun is SEEN to turn to, [from, to]: past them the M102's trail went through its own ammo rack and a wall. Looks
    // only: the shell still lands where it was aimed. All flags lie inside. A side without an entry turns freely
    ARC: { 3: [85, 194] }, ARC_RATE: 90,
    DISABLE_RADIUS: 260, DISABLE_TIME: 40, REPAIR_HOLD: 6, DISABLE_PUFF: 4, REPAIR_GRACE: 15,   // GRACE: a gun just back in action can't be silenced again
    FLASH_DELAY: 3, FLASH_TIME: 12, FLASH_MAX: 4,
    // (21 Dec, skink52: "fire mission is available from the start - overpowered, it should be a killstreak; the target remains on the
    // ground for a long time") TIME 45 -> 20: the most an unanswered crew mark shows. Since the change every player mission is a STREAK one.
    MISSION: { MIN_DIST: 400, MAX_DIST: 9000, TIME: 20, PER_TEAM: 5, ASSIST_RADIUS: 320, ASSIST_TIME: 15, LOCK_RADIUS: 200 },
    // the fire mission killstreak: KILLS enemy kills in one life earn a token (at most MAX; while one is held the streak does not grow;
    // kept through death until used or the round ends, as the helicopter barrage). Kills by NO_COUNT sources never chain it (the guns'
    // own, and the helicopter's: those feed the barrage). BOTS: bots earn none (their artillery stays the AI crew). Only INFANTRY earns and calls them (24 Dec, CONFIG.ABILITY.CLASS). Holding E on open
    // ground with a token: the side's battery fires a scripted salvo whether or not anyone crews it: from TNOW + WARN, round k of gun g at
    // + k x GAP + g x GUN_STAGGER, ROUNDS[team] rounds from every gun in action and in range (T 3 launchers x 2 = 6, CT 2 howitzers x 3 HE
    // = 6). The ring on the ground goes MARK_AFTER s after the last impact. Enemies within INCOMING_RADIUS of the mark get "INCOMING".
    // Nothing fires (every gun out or out of range): the token comes back.
    STREAK: { ON: true, KILLS: 5, MAX: 1, BOTS: false, WARN: 2.0, ROUNDS: { 2: 2, 3: 3 }, GAP: 0.8, GUN_STAGGER: 0.25, MARK_AFTER: 2.0,
              INCOMING_RADIUS: 700, NO_COUNT: ["arty", "heligun", "helirocket", "helimissile", "helibarrage"] },
    SHARE_MIN: 55, SHARE_FRAC: 0.4,                       // the observer's non-lethal share (assist), as mg_trenchwarfare
    IMPACTS_SHOWN: 3,
  },
  BOARD: { EXT: 6400, STEPS: 160, SPEED: 44, FINE: 10, CEP_STEP: 60, CEP_MAX: 8 },   // reticle steps per second

  // ---- emplaced guns (mv_mount_N). kind:team comes from LAYOUT.mountinfo (build copies the mv_mountinfo_N message keys;
  // a script cannot read keyvalues) or, without it, from where the gun stands (see mountInfo()).
  MOUNT: {
    USE_RADIUS: 70, CONE: 30, CONE_ANY: 180, UP: 35, DOWN: 20, RANGE: 5200, BASE_RADIUS: 1500, CAM: { back: 64, up: 22 },
    MUZZLE: 40,                          // pintle to muzzle; LAYOUT.models[kind].muzzle (the model the map uses) overrides it per kind
    SOUND_EVERY: 1,                      // a shot sound per round (mv.mount_gun is CS2's own M249 report since playtest 1: one per round reads as a gun)
    KINDS: {
      m2:     { name: "M2 .50 CAL", interval: 0.11, damage: 40, heli: 4, spread: 0.010, overheat: 6, cool: 4, belt: 100, reload: 4 },
      dshk:   { name: "DShK 12.7",  interval: 0.10, damage: 40, heli: 6, spread: 0.011, overheat: 6, cool: 4, belt: 100, reload: 4 },
      quad50: { name: "QUAD .50",   interval: 0.045, damage: 25, heli: 3, spread: 0.018, overheat: 6, cool: 4, belt: 240, reload: 6 },
    },
    MAX: 16,
  },

  // ---- effect pools (CONTRACT)
  POOL: { BOOM: 16, TRACER: 24, ROCKET: 16, MARKER: 10, SMOKE: 6, SHELL: 12 },
  TRACER_LEN: 5200,

  // ---- bots and AI (low population). CS2 bots are players: the script cannot steer their legs, so infantry bots are placed
  // (deploy point, leash) and the vehicle / battery roles are simulated by the script while the bot's pawn sits in the seat.
  // (skink52, 23 Dec) the map brings no bots: they are the server's (bot_add, bot_quota, its cfg). CS2's own mode files bring ten, which nobody asked for:
  // tickBotCfg (90_main) takes those back at map start. A number set with `bot_quota_mode normal` stays (but 10, CS2's own). The map looks at every
  // round start whether there are any (game.ai, 60_conquest botRoles): then they get the roles below for that round. A bot that joins a round
  // which began without bots is a plain soldier until the next
  BOT_KITS: true,
  AI: {
    MIN_HUMANS_FOR_ROLES: 4,             // a team with fewer humans than this gets AI pilots / gunners / crews
    PILOTS: 1, GUNNERS: 2, CREWS: 1,     // how many of each per team (bots permitting)
    MAX_ROLE_SHARE: 0.5,                 // at most this share of a team's bots leave the infantry
    DIRECTOR_EVERY: 1.0,
    LEASH_IDLE: 20, LEASH_MOVE: 60, LEASH_CHECK: 1.0, BAND_MARGIN: 80, BAND_Z_UNDER: 260, COMBAT_GRACE: 10,
    // pilot
    CRUISE: 520, CRUISE_SPEED: 0.6, ARRIVE: 700, LOOKAHEAD: 2.5, REACT: 1.5,
    STRAFE_RANGE: 2600, STRAFE_FIRE_MAX: 2000, STRAFE_FIRE_MIN: 650, STRAFE_PAIRS: 3, STRAFE_COOLDOWN: 14, STRAFE_ALT: 420,
    ROCKET_SPREAD: 0.035, AIM_YAW: 7, RTB_HP: 50, PAD_HOLD: 4, WAIT_BOARD: 6,
    REARM_GO: 0.6,                       // an AI pilot on its pad lifts off once repaired with this share of its rockets back (review 3: it waited for all)
    MOUNT_AVOID: 0.2,                    // weight of a patrol flag inside the arc of an enemy-manned emplaced gun (review 3)
    // gunner
    GUN_RANGE: 3200, GUN_RETARGET: 0.5, GUN_REACT: 0.9, GUN_SPREAD: 0.025, GUN_BURST: 1.2, GUN_PAUSE: 1.1,
    // battery
    AT_RANGE: 2000, AT_FIRST: 8, AT_SPREAD: 0.08, AT_EVERY: 1.0, AT_BOTS: 2,     // the bot AT man: rockets at flying helicopters in range, this inaccurate
    // team plan for the infantry bots' deploy points (85_ai teamPlan, review 3): weight per flag = what it is worth x exp(-distance
    // from the side's nearest deploy point / REACH); a deploying bot is sent where the plan is shortest (weight share x bots - bots sent)
    PLAN: { EVERY: 1.0, DEFEND: 3, GARRISON: 0, NEUTRAL: 1.5, ATTACK: 1.0, REACH: 3000, PUSH: 3, BLEED_PUSH: 4, FLOOR: 0.05, HUB: 0, HUB_EXP: 3, PACE: 2, PACE_MIN: 0.5, PACE_MAX: 2, SAFE: 1150, SAFE_FRIEND: 0, SAFE_BLED: 1150, SAFE_CROWD: 400 },
    CREW_RAIL: 2, CREW_THINK: 2.0, CREW_EXTRA_SIGMA: 30, CLUSTER_MIN: 2, CLUSTER_RADIUS: 320, CLUSTER_FLAG: 900, MARK_AGE: 6,
  },

  // ---- ambience: cosmetic bursts far from every player
  AMBIENT: { ON: true, MIN: 14, MAX: 40, CLEAR: 1500,
             STAND: { ON: true, WAIT: 1.5 } },     // the standing sounds started again WAIT s into every round (80_ambient.js standAgain)

  HUDCFG: { OBJ_EVERY: 0.25, STATUS_EVERY: 16 },   // STATUS_EVERY: ticks between status-box rebuilds
  PERF_LOG: 60,                          // seconds between script-time lines in the console
  PERF_MODULES: true,                    // (overhaul 6, S1) time each module of the think (stats.mod; the perf line's "top"); false = off

  CVARS: ["mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_respawn_immunitytime 0", "mp_respawnwavetime_t 0", "mp_respawnwavetime_ct 0",
          "mp_freezetime 0", "mp_team_intro_time 0", "mp_roundtime 21", "mp_ignore_round_win_conditions 1", "mp_buy_anywhere 0", "mp_buytime 0",
          "mp_death_drop_gun 0", "mp_weapons_allow_map_placed 1", "mp_free_armor 0", "mp_solid_teammates 1", "mp_give_player_c4 0",
          "mp_playercashawards 0", "mp_teamcashawards 0", "mp_startmoney 0", "mp_maxmoney 0", "mp_afterroundmoney 0", "mp_autoteambalance 1"],
  // OFF: true sends bot_path_require_reachable_goal 0 at map start. The nav build knows only what it reached from a player start, and ours stand in
  // closed briefing rooms, so bots refuse some paths outside (Trench Warfare in CS2: 11 of 24 bots walked, 20 with it). But single paths then cost
  // 30 to 45 ms (Coldfront in CS2, 47 bots, 23 Dec: 10 s of game took 36 to 52). Not on Valve's Workshop list either: local tests only
  BOT_PATH_FREE: false,
};
