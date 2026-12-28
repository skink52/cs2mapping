// ------------------------------------------------------------------ 00_cfg_core: names, pools, performance (docs/SCRIPT_PLAN.md section 11)
// AI-generated (Claude) for skink52. The script starts as a fork of mg_monsoon's (repo HEAD 39209ce5, last monsoon commit 08c23542).
// One file per system; no file overrides another. Tests may overwrite CONFIG before the script starts. Simulated only: never seen in CS2.
const VERSION = "0.3.1";
const CONFIG = /** @type {any} */ ({
  NAME: "mg_coldfront", TITLE: "COLDFRONT", TAG: "[cf] ", PREFIX: "cf_", SCRIPT: "cf_script", HUDENT: "cf_hud", PARAMS: "cf_params",
  TEAMS: { 2: "EAST", 3: "WEST" },
  // read back and set again, because the mode's own config is executed after this script has started: every CHECK_EVERY s for CHECK_FOR s after the map
  // starts and ROUND_FOR s after each round start and join. mp_maxrounds and mp_timelimit are the server's: both 0 end a custom match after one round
  ROUNDCFG: { CHECK_EVERY: 2, CHECK_FOR: 45, ROUND_FOR: 6, END_WARMUP: 1, WARMUP_AGAIN: 3, WARMUP_TRIES: 20,
    ENFORCE: { mp_freezetime: 0, mp_team_intro_time: 0, mp_respawn_on_death_t: 1, mp_respawn_on_death_ct: 1, mp_ignore_round_win_conditions: 1, mp_roundtime: 31, mp_death_drop_gun: 0, mp_solid_teammates: 1, mp_free_armor: 0, mp_buytime: 0, mp_halftime: 0, mp_match_can_clinch: 0, mp_taser_recharge_time: 1000000, mp_death_drop_taser: 0, mp_weapons_allow_zeus: -1 },
    BOOL: ["mp_respawn_on_death_t", "mp_respawn_on_death_ct", "mp_ignore_round_win_conditions", "mp_halftime", "mp_match_can_clinch", "mp_death_drop_taser"] },      // read with GetConvarBoolean
  // must equal the number of entities the map has (LAYOUT.pools, plan 12.4)
  POOL: { BOOM: 16, TRACER: 24, MUZZLE: 8, SHELL: 24, ROCKET: 12, MISSILE: 4, PICKUP: 6, MINE: 20, SMOKE: 6, TORCH: 4 },
  // LINE = seconds between perf lines; SHED_UP / SHED_DOWN = mean ms over WINDOW ticks at which work is given up / taken back, one step a second
  PERF: { LINE: 60, SHED_UP: 5, SHED_DOWN: 4, WINDOW: 32, MODULES: true },
  // traces a tick; a kind waits for the next tick once this many are used (plan section 14: cover waits first). proj and gun never wait
  TRACES: { LIMIT: 40, WAIT: { cover: 24, exit: 30, guard: 34, ai: 36, use: 40 } },
  TRACER_SPEED: 9000, TRACER_FAR: 5, TRACER_AA: 2.5,      // u/s; size of the gunship's and the AA gun's, a man's gun has 1
  PARK_XY: { x: 0, y: 0 },
  CHAT: { SAY_GAP: 0.8, SAY_MAX: 6 },
  ADMINS: [],                   // player names that may type !bench; empty = the first human on a listen server only
  // bot_path_require_reachable_goal stays at CS2's own 1 (left alone here; CS2 refuses it from a Workshop map anyway). At 1 bots refuse every area the nav build did not reach from a player start: v13 has one start a side
  // in the base for that, and 37 to 44 of 47 bots move at 1 as at 0 (dedicated server, 25 Dec 2026)
  CVARS: ["mp_respawn_on_death_t 1", "mp_respawn_on_death_ct 1", "mp_respawn_immunitytime 0", "mp_respawnwavetime_t 0", "mp_respawnwavetime_ct 0",
          "mp_freezetime 0", "mp_roundtime 31", "mp_ignore_round_win_conditions 1", "mp_buy_anywhere 0", "mp_buytime 0",
          "mp_death_drop_gun 0", "mp_weapons_allow_map_placed 1", "mp_free_armor 0", "mp_solid_teammates 1", "mp_give_player_c4 0",
          "mp_halftime 0", "mp_match_can_clinch 0", "mp_team_intro_time 0",
          // the torch (CONFIG.TORCH) is a Zeus: never charged again by itself (0 or more, or CS2 takes an empty one away), not left behind by the dead, and no limit to how many a man gets in a round (-1)
          "mp_taser_recharge_time 1000000", "mp_death_drop_taser 0", "mp_weapons_allow_zeus -1", "mp_playercashawards 0", "mp_teamcashawards 0", "mp_startmoney 0", "mp_maxmoney 0", "mp_afterroundmoney 0", "mp_autoteambalance 1"],
});
