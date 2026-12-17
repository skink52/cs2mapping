// mg_monsoon - Conquest in a monsoon valley: infantry kits, helicopters you fly and ride, a howitzer battery against a rocket
// battery, five flags, tickets. cs_script only, no plugins. Rules: docs/DESIGN.md 3; names: docs/CONTRACT.md; HUD ids: docs/SCRIPT.md.
// Every tunable is in CONFIG. Units: Hammer units (40 u = 1 m), seconds, degrees.

const VERSION = "mv-1.2.1 (18 Dec 2026, overhaul 5 + review fix pass: walled valley + moat, temple D, stone lions, karst feet, tunnel grade, LODs, chase camera)";

const CONFIG = {
  HUD: "mv_hud", PARAMS: "mv_params",
  LOBBY_FIRST: 10, LOBBY_RESPAWN: 5,     // seconds in the briefing room (first spawn / round start, later respawns)
  STATION_RADIUS: 80,                    // E range of kit racks, ammo racks, board seats
  PARK_XY: { x: 0, y: 0 },               // pooled props are parked at LAYOUT.map.park_z under this point
  SPAWN_PROTECT: 3,                      // seconds after deploying in which enemy damage is refused (ends early when the player fires)
  // overhaul 5 (walled valley): a living player on foot more than OUT_M u outside the ring wall's centre line (layout.json map.ring:
  // a bail-out over the moat or the outer bank, where there is no way back in) is told, then killed after OUT_S s and respawns
  RING: { OUT_M: 120, OUT_S: 3, EVERY: 8 },
  BASE_RADIUS: 1700,                     // "at the base" for an immediate role change (elsewhere a role request waits for the next deploy)
  AFK: { TIME: 120, MOVE: 48, EVERY: 1.0 },   // a human with no key, no look and no step for TIME s frees their seat and stops counting
  FEED: { LINES: 3, TIME: 6, UNDER_ATTACK: 20, TICKETS_LOW: [100, 50, 20] },   // event feed (HUD additions, pass 1); toasts stand in without it
  // chat. Server chat lines go out one per SAY_GAP s (CS2's flood limit). `say` is server-wide, so since overhaul 1 per-player things
  // (!help, hints, !pos, the armory list) go to the HUD and captures to the announcement panel; chat is the fallback for a player whose
  // HUD is not up, rate-limited (CONFIG.GAME). CAPTURES / HELP true bring back the playtest-1 chat lines (legacy; HELP covers !help and !pos).
  CHAT: { SAY_GAP: 1.1, SAY_MAX: 12, CAPTURES: false, HELP: false, HINT_AT: 4, HINT_EVERY: 240 },
  // the custom HUD: a call that throws makes the script wait BACKOFF s (doubling up to BACKOFF_MAX), forget what it believed was on screen
  // and send it all again; it never gives up for the map (pass 1 switched the HUD off for good after 20 throws). A client is sent HUD
  // calls only once it is ready: OnPlayerActivate, or READY s after the script first saw it (a listen-server host can miss the event).
  HUDRUN: { BACKOFF: 1, BACKOFF_MAX: 8, READY: 4 },

  // ---- roles. Overhaul 4: every human is "infantry" (classes differ in kit only; PILOT is a class: 03_cfg_game.js CLASSES). The
  // artillery and air roles remain for the AI director's bots only; the role draws (ARTY_CHANCE, AIR_*) went with the human roles.
  ROLES: {
    ARTY_CREW: 2,                        // AI crew bots per gun (the director seats one)
  },

  // ---- infantry kits (DESIGN 3.1, docs/WEAPONS.md). Weapon classes are stock CS2 entries; era stats and the remodelled models come
  // from the addon's scripts/weapons.vdata (tools/mv_weapons.py), never from the script. One class = one model for both sides.
  PISTOL: { 2: "weapon_glock", 3: "weapon_hkp2000" },
  PISTOL_NAME: { 2: "TT-33", 3: "M1911A1" },
  // `unlock`: a kit only for a player who has requisitioned it this round (WEAPONS.md "Earned upgrades"; REQ / UNLOCKS below)
  KITS: {
    rifle:    { label: "RIFLEMAN",       weapon: { 2: "weapon_ak47", 3: "weapon_m4a1" },   name: { 2: "AK-47", 3: "M16A1" } },
    mg:       { label: "MACHINE GUNNER", weapon: { 2: "weapon_negev", 3: "weapon_m249" },  name: { 2: "RPD", 3: "M60" }, share: 0.25 },
    at:       { label: "ANTI-TANK",      weapon: { 2: "weapon_taser", 3: "weapon_taser" }, name: { 2: "RPG-7", 3: "M79" }, share: 0.25 },
    marksman: { label: "MARKSMAN",       weapon: { 2: "weapon_galilar", 3: "weapon_scar20" }, name: { 2: "SKS", 3: "M14" }, per: 6 },
    carbine:  { label: "CARBINE",        weapon: { 2: "weapon_mac10", 3: "weapon_m4a1_silencer" }, name: { 2: "K-50M", 3: "XM177E2" }, per: 5, unlock: true },
    shotgun:  { label: "SHOTGUN",        weapon: { 2: "weapon_nova", 3: "weapon_nova" }, name: { 2: "ITHACA 37", 3: "ITHACA 37" }, per: 6, unlock: true },
    sniper:   { label: "SNIPER",         weapon: { 2: "weapon_ssg08", 3: "weapon_g3sg1" }, name: { 2: "MOSIN PU", 3: "M21" }, per: 8, unlock: true },
  },
  KIT_ORDER: ["rifle", "mg", "at", "marksman", "carbine", "shotgun", "sniper"],
  INF_ARMOR: 50, INF_HELMET: true,
  // the launcher (the Zeus is its trigger). AT_TEAM overrides per side: the US grenadier's M79 lobs a 40 mm grenade at its real 76 m/s
  // (3040 u/s) under real gravity (392 u/s2) and reloads in seconds; the NVA's RPG-7 flies flat and hits harder but reloads slowly
  AT: { SPEED: 2200, GRAVITY: 60, BLAST: 180, DAMAGE: 120, HELI: 45, RELOAD: 25, LIFE: 5, GUN_DISABLE: 150, PROX: 44 },
  AT_TEAM: { 3: { SPEED: 3040, GRAVITY: 392, BLAST: 150, DAMAGE: 100, HELI: 24, RELOAD: 8, LIFE: 4, GUN_DISABLE: 110 } },
  // rifle rounds on a helicopter, by weapon class (OnBulletImpact); anything else = DEFAULT
  BULLET_VS_HELI: { DEFAULT: 1.2, weapon_m249: 3, weapon_negev: 3, weapon_scar20: 2, weapon_galilar: 1.8, weapon_g3sg1: 2.5, weapon_ssg08: 3, weapon_nova: 0.6, weapon_mac10: 0.9 },

  // ---- requisition and the armory (docs/WEAPONS.md). Points for what helps the side, spent on optional upgrades that last the round.
  REQ: {
    ON: true,
    KILL: 10, ASSIST: 5, ASSIST_DMG: 30, ASSIST_TIME: 10, CAPTURE: 15, BOUNTY: 5, HELI: 25, GUN: 10, FO_ASSIST: 5, REPAIR: 5,
    CAP: 100,                            // balance ceiling: no hoarding a war chest
    CARRY: 30,                           // what a player keeps into the next round (the unlocks themselves end with the round)
    BEHIND: 60, BEHIND_MULT: 1.3,        // the side this many tickets behind earns x BEHIND_MULT (catch-up, no snowball)
    KEEP: 900,                           // a disconnected player's points and unlocks wait this long for him under his name
    SHOW_EVERY: 8,                       // ticks between REQ row refreshes
  },
  // id -> { cost, kit (a primary upgrade = an unlock kit) | perk, labels }. `!armory <id>`; aliases name the weapons.
  UNLOCKS: {
    grenades: { cost: 20, perk: true, label: "FRAG POUCH", name: { 2: "RGD-5 + SMOKE", 3: "M26 + SMOKE" }, give: ["weapon_hegrenade", "weapon_smokegrenade"] },
    shotgun:  { cost: 30, kit: "shotgun", label: "SHOTGUN" },
    carbine:  { cost: 35, kit: "carbine", label: "CARBINE" },
    sniper:   { cost: 45, kit: "sniper",  label: "SNIPER" },
  },
  UNLOCK_ORDER: ["grenades", "shotgun", "carbine", "sniper"],
  UNLOCK_ALIAS: { nades: "grenades", frags: "grenades", pouch: "grenades", ithaca: "shotgun", xm177: "carbine", car15: "carbine", k50: "carbine", k50m: "carbine",
                  smg: "carbine", m21: "sniper", m40: "sniper", mosin: "sniper", scope: "sniper" },
  // bots buy one thing when they deploy with enough REQ: their slot picks from PICKS; at most SNIPERS bot snipers per side
  BOT_BUY: { ON: true, PICKS: ["grenades", "carbine", "grenades", "shotgun", "carbine", "grenades", "sniper", "carbine"], SNIPERS: 1 },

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
    ROUND_SECONDS: 1200, CAPTURE_SECONDS: 15, CAPTURE_MAX: 3, DECAY: 0.05, CAP_HEIGHT: 260,
    // the flag on its pole (models/mv/flag_pole: poses flag_00 = at the foot .. flag_20 = at the top, tools/mv_flag_anim.py) follows the
    // capture: the owner's flag comes down over the first half, the taker's goes up over the second, it reaches the top at the flip.
    // POSE_RATE: poses per second the cloth may travel (smooths the 4 Hz capture steps); ANIM: input that plays a pose
    POSES: 21, POSE_RATE: 6, POSE_ANIM: "SetAnimationLooping", POSE_IDLE: "SetIdleAnimationLooping",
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
      label: "AH-64", HEALTH: 100, NOSE_YAW: -90, ROTOR_R: 303, ROTOR_Z: 156, ANIMATED: true, ANIM_INPUT: "SetAnimationLooping",
      IDLE_INPUT: "SetIdleAnimationLooping", RATE_INPUT: "SetPlaybackRate",
      ANIMS: { off: "idle", slow: "spin_slow", full: "spin" },
      // the pilot can fire the chin gun himself (MOUSE2, slaved to his crosshair) while nobody sits in the gunner seat, as the real AH-64
      PILOT_GUN: "chin",
      SEATS: [{ kind: "pilot", off: [58.6, 0, 68.5] }, { kind: "gunner", off: [109.3, 0, 50.9] },
              { kind: "rider", off: [-4.6, 79.3, 80.2] }, { kind: "rider", off: [-4.6, -79.3, 80.2] }],
      EXIT: [[40, 150, 0], [40, -150, 0], [-60, 170, 0], [-60, -170, 0]],
      ROCKETS: 4, REARM_TIME: 20, PODS: [[27.1, 63.6, 59.6], [27.1, -63.6, 59.6], [27, 95, 60], [27, -95, 60]],
      GUN: { name: "M230 30 MM", muzzle: [153, 0, 27.2], cam: [118, 0, 74], yaw: 0, cone: 110, up: 15, down: 60,
             interval: 0.1, damage: 24, heli: 2.5, range: 5200, spread: 0.012, overheat: 6, cool: 4, belt: 120, reload: 5 },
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
    BREECH_RADIUS: 110, CARRY_SPEED: 0.75, RUN_SPEED: 250, RACK_NEAR: 40,     // RACK_NEAR (fix pass): the crates' E reach while nobody else is at the sight
    // overhaul 4: a manned gun loads itself, one round per AUTO_LOAD s (T launcher 4 s a rocket up to MAX_LOAD 4, CT howitzer 5 s a
    // shell); a second soldier's hand load (rack -> breech) is instant. SEAT_OFF = the sight seat in the gun's frame [forward, left, up]
    // when the map has no mv_gunseat_<tg>_<k> (beside the breech, outside the carriage's trail)
    // (overhaul 4 fix pass, review 4: T 3 s put about twice the HE of the CT battery on target; sim_balance bots, 4 seed sets x 40:
    // T 3 s 55-63 %, 4 s 60 / 33 / 48 / 57 % (mean 50), 4.5 s 45 / 28 / 50 / 48 %, 6 s 38 %: 4 s)
    AUTO_LOAD: { 2: 4, 3: 5 }, SEAT_OFF: { 2: [-88, 4, 0], 3: [-40, 95, 0] },      // SEAT_OFF = tools/mv_entities.py GUNSEAT_OFF
    DISABLE_RADIUS: 260, DISABLE_TIME: 40, REPAIR_HOLD: 6, DISABLE_PUFF: 4, REPAIR_GRACE: 15,   // GRACE: a gun just back in action can't be silenced again
    FLASH_DELAY: 3, FLASH_TIME: 12, FLASH_MAX: 4,
    MISSION: { HOLD: 1.2, MIN_DIST: 400, MAX_DIST: 9000, TIME: 45, PER_TEAM: 5, ASSIST_RADIUS: 320, ASSIST_TIME: 15, LOCK_RADIUS: 200 },
    SHARE_MIN: 55, SHARE_FRAC: 0.4,                       // loader / observer non-lethal share (assist), as mg_trenchwarfare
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
  BOTS_ON: true, BOT_QUOTA: 10, BOT_QUOTA_MAX: 24, BOT_QUOTA_MODE: "fill", BOTS_CHAT: true, BOT_KITS: true,
  BOTS_VOTE: 30,                         // !bots <n>: more than half of the humans must ask for the same n within this many s (one human alone: at once)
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
  AMBIENT: { ON: true, MIN: 14, MAX: 40, CLEAR: 1500 },

  HUDCFG: { ASI_MAX_KMH: 100, OBJ_EVERY: 0.25, STATUS_EVERY: 16 },   // STATUS_EVERY: ticks between status-box rebuilds
  PERF_LOG: 60,                          // seconds between script-time lines in the console

  CVARS: ["mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_respawn_immunitytime 0", "mp_respawnwavetime_t 0", "mp_respawnwavetime_ct 0",
          "mp_freezetime 0", "mp_roundtime 21", "mp_ignore_round_win_conditions 1", "mp_buy_anywhere 0", "mp_buytime 0",
          "mp_death_drop_gun 0", "mp_weapons_allow_map_placed 1", "mp_free_armor 0", "mp_solid_teammates 1", "mp_give_player_c4 0",
          "mp_playercashawards 0", "mp_teamcashawards 0", "mp_startmoney 0", "mp_maxmoney 0", "mp_afterroundmoney 0", "mp_autoteambalance 1"],
};
