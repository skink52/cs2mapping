// ------------------------------------------------------------------ 04_cfg_server: the WarfareMode plugin bridge, contract 1.1 (plan section 10)
// The map reports what happened, asks what a man wears and shows announced skins; nothing else. Without the plugin: class uniforms.
CONFIG.SERVER = {
  ON: true, PROTOCOL: 1,
  CMD: "cf_evt",                // map -> plugin: echo cf_evt <slot> <op> [args]
  MAIL: "cf_mail.",             // plugin -> map: the payload is the name of the input's caller entity, cf_mail.<seq>.<payload>
  IN_ON: "cf_srv_on", IN_MAIL: "cf_srv",
  HELLO_EVERY: 20, HELLO_MAX: 3, ANSWER_WAIT: 3, LINES_PER_TICK: 4, SKIN_RESEND: 3, PING_EVERY: 10, LOST_MAX: 3, MAIL_SCAN: true,
  PACK: true,                   // an announced model counts as loaded; false = only what the map itself has loaded
  PACK_MAX: 24,                 // announced models at most (as monsoon): each one is memory on every client
  WEAR_WAIT: 5, WEAR_TRIES: 3, WEAR_SLOW: 60,
  WIN_SECS: 120,                // roundwon only for a man this long on the winning side
  EVENTS: ["kill", "gunkill", "killbot", "assist", "capture", "defend", "aircraft", "airassist", "tank", "tankassist", "repair", "resupply", "roundwon", "bike", "bikeassist"],
};
