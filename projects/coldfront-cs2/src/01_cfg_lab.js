// ------------------------------------------------------------------ 01_cfg_lab: every switch the CS2 lab decides (plan section 16)
// Only the coordinator edits values. Each value must have working code behind it before the lab runs.
CONFIG.LAB = {
  ARCH: "A",                    // "A" scripted hull with Move | "E" physics body steered by velocity
  HULL_FORM: "excl",            // read by the generator, not by the script. excl = stops bullets, not men (the script pushes them); pair, exclmove, nocol. "solid" is out: it trapped men in CS2
  BULLETS: "none",              // none | impact | ray: sparks on a hull only, no damage depends on it
  TURRET_MOUNT: "move",         // move (world pose each tick) | parent
  PAWN_RIDE: "teleport",        // teleport | parent: the exposed roof gunner
  CAM_ANCHOR: "target",         // target (cf_tank_*_cam, an info_target that must be networked: spawnflags 2) | hull (the hull prop with an offset)
  ZOOM: "scope",                // scope (hidden scoped weapon) | dolly | none
  LAUNCHER: { TRIGGER: "both", HANDS: "weapon", SLOT: "store" },      // gunfire | poll | both; weapon | fixed; store | add
  SOUND_WARN: "3d",             // 3d | flat (single client) | both (tests only)
  KEY_MASK: false,              // true: one key call may ask for several keys at once
  TRACK_ANIM: "skin",           // skin (8 phases) | none
  CHILD_SCALE: false,           // true: the gunship's propellers and guns are scaled one by one. Only if they do not grow with the body they hang on
  TANKS: 2,                     // tanks a side: 2 | 1
  GRID_WATCH: true,             // the safety sphere ahead of a moving tank
};
