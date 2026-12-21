// ------------------------------------------------------------------ 07_cfg_server: the MonsoonMode server plugin bridge (overhaul 6, S1)
// docs/SCRIPT.md "Server plugin bridge". With the CounterStrikeSharp plugin plugin/MonsoonMode on the server, the plugin keeps the
// humans' score currency (requisition points), the round's unlocks, the server's class limits, the ammo-crate rule and the skin rule;
// this script keeps the world. Without it (no answer to `hello`) the script runs everything itself, as before.
CONFIG.SERVER = {
  ON: true,                   // talk to a plugin that answers; false = never send a line (everything local)
  PROTOCOL: 1,
  CMD: "mv_evt",              // map -> plugin: Console.ServerCommand("echo mv_evt <slot> <op> [args]")
  MAIL: "mv_mail.",           // plugin -> map: the payload is the name of the input's activator / caller entity (mv_mail.<payload>)
  HELLO_EVERY: 20,            // seconds between hellos until the plugin answers
  HELLO_MAX: 3,               // hellos per activation / round start without an answer, then quiet (no plugin: three console lines)
  ANSWER_WAIT: 3,             // seconds a buy / crate waits for the plugin; no answer = the plugin is gone: everything local again
  LINES_PER_TICK: 12,         // echo lines sent per tick at most (the rest wait for the next tick)
  SKIN_RESEND: 3,             // seconds before the same skin is asked for again while the plugin holds it (dead, just spawned)
  PING_EVERY: 10,             // seconds between pings in server mode (no answer in ANSWER_WAIT s = the plugin is gone: everything local)
  LOST_MAX: 3,                // plugin losses per activation, then no more hellos (an unasked "on" from the plugin still counts)
  MAIL_SCAN: true,            // an input with no activator / caller: look the newest unread mailbox up among the info_targets
  CRATE_COOLDOWN: 45,         // the local rule when no plugin answers (the plugin's Economy.CrateCooldown otherwise)
  CRATES_ALIVE: 1,
};
