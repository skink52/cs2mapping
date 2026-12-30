// ------------------------------------------------------------------ 02_cfg_hud: HUD numbers (overhaul 1, hud track; docs/HUD.md, docs/SCRIPT.md "HUD contract")
// Extends CONFIG.HUDCFG (00_config.js). SIGHT and HMD must match tools/mv_hud.py (SIGHT, HMD_PITCH, HMD_ROLL_STEPS): mv_hud.py fails
// its build when they differ.
//
// SIGHT: the shared sight grid of drawSight (heli pilot, heli gunner, emplaced guns). A world point is projected from the camera pose
// the caller passes: FOCAL px per unit of view tangent at 1080 high (CS2's 90 degrees across 4:3; the custom camera's real FOV is
// unverified in CS2), snapped to STEP px, NX / NY steps either side of the centre (columns x0..x159, rows y0..y90: the board's class
// names). Past EDGE_X / EDGE_Y (a 16:9 screen less the mark, above CS2's health row) a gun / rocket pip turns into an edge arrow.
// EDGE_X 680 (fix pass 16 Dec, was 880 for 16:9): a 4:3 screen is 1440 x 1080 (half width 720), so a pip past 680 px gets its arrow there too.
CONFIG.HUDCFG.SIGHT = { FOCAL: 720, STEP: 12, NX: 80, NY: 45, EDGE_X: 680, EDGE_Y: 372 };
// HMD: the pilot's helmet sight. PITCH = ladder steps either side of level (1 degree a step), ROLL_STEPS = roll classes round the
// circle (2.5 degrees a step, signed: x72 = level, fix pass 16 Dec). VSI_MAX m/s and SLIP_MAX degrees at the end of their scales (10 steps each side); TQ_MAX / NR_MAX the top
// of the torque / rotor rpm bars (1 = 100 %). ATT_EVERY / TXT_EVERY / LAMP_EVERY: ticks between attitude, number and lamp updates.
CONFIG.HUDCFG.HMD = { PITCH: 35, ROLL_STEPS: 144, VSI_MAX: 10, SLIP_MAX: 10, TQ_MAX: 1.3, NR_MAX: 1.15, ATT_EVERY: 2, TXT_EVERY: 4, LAMP_EVERY: 8, SMOKE_RTB: true };
// BUDGET: HUD calls a tick, all players together (Hellmatch 600). A draw that would go past it waits a tick; the players it held back
// go first next tick (STARVED_SHARE of the budget is kept for them). SIGHT_STALE: a sight nobody has redrawn for this many seconds is
// cleared (a caller that forgets to clear it on death / leaving a seat). ANNOUNCE_SECS / HELP_SECS: defaults for announce / helpPopup.
CONFIG.HUDCFG.BUDGET = 600;
CONFIG.HUDCFG.STARVED_SHARE = 0.5;
CONFIG.HUDCFG.SIGHT_STALE = 0.5;
CONFIG.HUDCFG.ANNOUNCE_SECS = 4;
CONFIG.HUDCFG.HELP_SECS = 12;
// ---- overhaul 2 (hud track, 16 Dec 2026). CLS: the class popup (classPopup; mv_hud.py CLS_LINES / CLS_CHARS): LINES lines of at most
// CHARS characters (longer ones end in ".."), the title and footer likewise. MSL_STALE: a missile cue nobody redrew for this long is
// cleared. (Overhaul 4: the aid pill and its AID_STALE are gone: everyone deploys with a medi-shot, CS2's weapon bar shows it.)
CONFIG.HUDCFG.CLS = { LINES: 6, CHARS: 54, TITLE_CHARS: 34, FOOT_CHARS: 60 };
CONFIG.HUDCFG.MSL_STALE = 0.6;
// ---- overhaul 4 (HUD track, 17 Dec 2026; docs/OVERHAUL_4.md R2). One centre message at a time, short words, no standing instructions.
// ROUND_SECS: "ROUND n" in the centre for this long (not the whole prep: the briefing card's countdown carries the prep).
// TOAST_SECS: a toast's default life. HINT_GAP: seconds between two first-time hints (once per mechanic per player per map);
// The first ones are queued 6 s after the first deploy (after "ASSAULT BEGINS"). HINTS: the hint texts (R2: at most 7 words).
// WORDS: the R2 limits tools/hud_check.py --script-words checks the source strings against (prompt = words after the key token).
CONFIG.HUDCFG.ROUND_SECS = 4;
CONFIG.HUDCFG.TOAST_SECS = 2.5;
// (playtest 10) the class tag under the radar (class and points) comes up for this long at a deploy and when one of them changes, else it is gone
CONFIG.HUDCFG.TAG_SECS = 6;
CONFIG.HUDCFG.HINT_GAP = 9;
CONFIG.HUDCFG.HINTS = { keys: "!controls  YOUR KEYS", armory: "!armory  UPGRADES FOR POINTS" };
CONFIG.HUDCFG.WORDS = { TOAST: 5, PROMPT: 3, HOLD: 2, HINT: 7, ANN_TITLE: 3, ANN_SUB: 8 };
// (perf pass) ticks between: a side's objective strip being worked out (its clock and counts are up to 7 ticks late); the briefing card's lines;
// the artillery board while its gunner presses nothing. 1 = every tick, as before (test/perf.mjs same ... cfg.HUDCFG.STRIP_EVERY=1 proves equal screens).
CONFIG.HUDCFG.STRIP_EVERY = 8;
CONFIG.HUDCFG.BRIEF_EVERY = 4;
CONFIG.HUDCFG.BOARD_EVERY = 4;
// ticks between redraws of a helicopter pilot's / gunner's sight marks (the helmet sight's attitude, ATT_EVERY, and MOUNT_SIGHT_EVERY are 2 too)
CONFIG.HUDCFG.SIGHT_EVERY = 2;
// (perf pass) how many players' screens one tick may write a centre announcement to (70_hud announce); the others follow in the next ticks
CONFIG.HUDCFG.ANNOUNCE_A_TICK = 8;
// (perf pass) a player who presses nothing and has nothing running gets his full look every this many ticks (90_main isQuiet): 8 or 4 (1 = always)
CONFIG.HUDCFG.QUIET_EVERY = 8;
