// ------------------------------------------------------------------ 08_cfg_hud: HUD queue, panels and sights. Shared numbers (SIGHT, ARC, TURRET) are checked by tools/cf_hud.py
CONFIG.HUD = {
  BUDGET: 64,                   // calls a tick for the whole server; WARN_MAX of them for warnings
  WARN_MAX: 32, AGE: 16,        // a write that waited AGE ticks moves up one level
  // one layout copy holds 98,304 bytes for all its players (measured 27 Dec 2026); past that the server crashes. BYTES = where the script stops by its own count:
  // every id and class name once (+ STR each), CLASS a class entry, TEXT a text that was ever set, and its letters. A class entry (slot, panel, class) stays until the map changes, whether it is off, reset or its
  // man has left (read from CS2's files, mg_monsoon 26 Dec 2026). Cosmetic texts stop at SOFT x BYTES, and the sight's marks then keep to steps they have used; hidden panels lose their texts at TRIM x BYTES
  COPIES: 32, BYTES: 40000, STR: 2, CLASS: 5, TEXT: 6, SOFT: 0.8, TRIM: 0.6,
  READY: 4, BACKOFF: 3, BACKOFF_MAX: 60,
  GUARD: 1.0, ROOT: 10,         // s between guard passes per player; s between repeats of the root state
  // FOCAL px per unit of view tangent at 90 degrees; marks sit on a grid of STEP px, NX columns and NY rows each way; past EDGE they become arrows; STALE s without a redraw = off
  SIGHT: { FOCAL: 720, STEP: 12, FINE: 2, NX: 57, NY: 31, EDGE_X: 672, EDGE_Y: 360, STALE: 0.6 },
  ARC: { SLOTS: 3, STEP: 15, SECS: 1.5, MERGE: 40 },      // threat arcs: at most SLOTS, STEP degrees apart; the same tone within MERGE degrees moves the old one
  TURRET: 7.5,                  // degrees a step of the turret picture
  SKIP: ["SourceTV", "CSTV", "GOTV", "Slime Demo Recorder"],      // names of recorders: they count as bots everywhere, so nothing is drawn or said for them
  OBJ_HZ: 4, BRIEF_HZ: 2, CARD_HZ: 8, STATUS_HZ: 2,
  TOAST: 2.5, ANN_WAIT: 6, FEED_LINES: 3, FEED_TIME: 7, CARD_STALE: 1.0,      // ANN_WAIT: s an announcement may wait for a more important one to end
};
