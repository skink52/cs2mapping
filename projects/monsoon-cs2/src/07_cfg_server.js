// ------------------------------------------------------------------ 07_cfg_server: the server plugin bridge (overhaul 6, S1)
// docs/SCRIPT.md "Server plugin bridge". With the plugin create/serverplugins/WarfareMode on the server, the plugin keeps the round's points,
// prices and purchases, the server's class limits, the ammo-crate rule, the skin rule, the shop and the credits; this script keeps the
// world. Without it (no answer to `hello`): no armory and no shop, and the map's own limits, crate rule and skins.
CONFIG.SERVER = {
  ON: true,                   // talk to a plugin that answers; false = never send a line (as without one)
  PROTOCOL: 1,
  CMD: "mv_evt",              // map -> plugin: Console.ServerCommand("echo mv_evt <slot> <op> [args]")
  MAIL: "mv_mail.",           // plugin -> map: the payload is the name of the input's activator / caller entity (mv_mail.<payload>)
  HELLO_EVERY: 20,            // seconds between hellos until the plugin answers
  HELLO_MAX: 3,               // hellos per activation / round start without an answer, then quiet (no plugin: three console lines)
  ANSWER_WAIT: 3,             // seconds a buy / crate waits for the plugin; no answer = the plugin is gone (srvLost)
  LINES_PER_TICK: 12,         // echo lines sent per tick at most (the rest wait for the next tick)
  SKIN_RESEND: 3,             // seconds before the same skin is asked for again while the plugin holds it (dead, just spawned)
  PING_EVERY: 10,             // seconds between pings in server mode (no answer in ANSWER_WAIT s = the plugin is gone)
  LOST_MAX: 3,                // plugin losses per activation, then no more hellos (an unasked "on" from the plugin still counts)
  MAIL_SCAN: true,            // an input with no activator / caller: look the newest unread mailbox up among the info_targets
  CRATE_COOLDOWN: 45,         // the local rule when no plugin answers (the plugin's Economy.CrateCooldown otherwise)
  CRATES_ALIVE: 1,
  // what this build reports to a plugin that names the feature "credits" (WarfareMode): srvEvent in 27_server.js, docs/SCRIPT.md "Server
  // credits". The map says what happened; what that is worth is the server's own table (its credits.json), never a number here. The
  // round's points (`earn`) are a different thing: neither reads the other. [] = report nothing.
  EVENTS: ["kill", "killbot", "assist", "capture", "defend", "aircraft", "gun", "spotter", "repair", "resupply", "field", "roundwon", "heal"],      // (heal: 24 Dec, a teammate healed at a MEDIC's box; an older plugin or config pays 0 for it)
  WIN_SECS: 120,              // "roundwon" only for a man whose first deploy for the winners is this many seconds old (a new side starts it again)
};
// ---- the server's shop (29_shop.js; docs/SCRIPT.md "Server shop"): permanent uniforms bought with SERVER credits, through a plugin that
// names the feature "shop" (create/serverplugins/WarfareMode). Not the round's points: nothing here is bought, priced or counted by the map.
// Which looks there are is the server's catalog alone (payload i1); the map only says whether it can show one.
CONFIG.SHOP = {
  ON: true,                   // false: tell the plugin this map has no shop (no other shop line is sent)
  KINDS: ["skin"],            // what this build can wear. "kit" (gameplay) is not here: skink52's decision
  PACK: true,                 // also take skins from the server's own model pack (only under models/player/)
  PACK_MAX: 24,               // at most this many of them (every loaded model costs every player memory)
  ASK: 5, ASK_TRIES: 3, ASK_SLOW: 60,   // no answer to "what does he wear": again after ASK s, ASK_TRIES times, then every ASK_SLOW s
  PUMP: 0.5,                  // seconds between two looks at the questions still open
  OPEN_GAP: 1,                // seconds between two "open the shop" lines from one player
  KEYS: ["rifleman", "support", "sniper", "artillery", "pilot", "medic"],     // skinKey() in lower case (medic: 24 Dec)
};
