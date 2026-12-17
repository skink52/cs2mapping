// ------------------------------------------------------------------ 03_cfg_game: game flow (overhaul 1, game track; docs/DESIGN.md 3.4, docs/SCRIPT.md)
// Extends CONFIG (00_config.js) with the Day of Defeat style round flow: phases, per-flag capture rules, wave reinforcements, classes
// picked in the briefing room, the MG bipod, round stings, and the emplaced guns' gunner geometry.
CONFIG.GAME = {
  // ---- round phases: prep (flags locked, everyone held in the briefing room, countdown) -> battle -> end (win screen inside
  // CONQUEST.END_DELAY). The round clock (ROUND_SECONDS) starts when the battle does.
  PREP_SECONDS: 15,
  PREP_FIRST: 10,                          // the map's first round: clients are still loading; the prep overlaps LOBBY_FIRST
  ANNOUNCE_SECS: 4,                        // how long a capture / loss / phase announcement stays up
  FINAL_WARN: 120,                         // "FINAL 2 MINUTES" this many seconds before the clock ends the round
  LAST_TICKETS: 50,                        // big warning (and the mv.last_tickets sting) when a side drops to this many tickets
  END_EVERY: 1.0,                          // seconds between redraws of the win screen while the round is over
  TOP_PLAYERS: 3,                          // rows on the win screen
  // ---- DoD capture rules per flag. need = attackers needed in the circle for the bar to move; time = capture time factor on
  // CONQUEST.CAPTURE_SECONDS (man-seconds per capture: n attackers, up to CAPTURE_MAX, fill it n times as fast). A flag not listed: need 1, time 1.
  FLAGS: { b: { need: 2, time: 1 }, d: { need: 2, time: 1 } },
  NEED_FULL: 6,                            // a side with fewer infantry than this needs only 1 man at any flag (DoD lowers the
                                           // requirement for small teams; at 2 v 2 a 2-man flag would never fall)
  DEFEND_RADIUS: 450,                      // a kill this close to a flag your side owns (killer or victim inside) is a defence
  DEFEND_REQ: 5,                           // REQ for a defence (the capture itself pays CONFIG.REQ.CAPTURE)
  // ---- wave reinforcements: the dead deploy together. deployAt = the side's first wave at or after death + LOBBY_RESPAWN (re-checked
  // at every wave, since the period moves with the head count; fix pass 16 Dec: it was max(death + 5, next wave)). The wave period
  // is BASE + PER x living teammates, at most CAP; HOLD_BONUS shorter while the side holds HOLD_FLAGS+ flags; never under MIN.
  // (The brief asked ~6 + 0.4 / man, cap 14: PER 0.2 / CAP 10 keeps the longest wait under the mock's 12 s redeploy expectation at
  // 64 players and the balance runs readable; raise after a playtest if the waves feel too quick.)
  WAVE: { ON: true, BASE: 6, PER: 0.2, CAP: 10, HOLD_FLAGS: 3, HOLD_BONUS: 2, MIN: 4 },
  // ---- classes, picked in the briefing room (MOUSE1 next, MOUSE2 previous; R cycles the deploy point) or by the kit commands.
  // A class issues its kit; `grant` = the upgrade the class carries free while it is that class (the REQ armory still sells the
  // others); per / share = the class limit per side (none: the kit's own limit). duty = the one line on the briefing card.
  CLASSES: {
    rifleman: { label: "RIFLEMAN",   kit: "rifle",   duty: "Take and hold the flags" },
    assault:  { label: "ASSAULT",    kit: "carbine", grant: "carbine", per: 4, smoke: true, duty: "Close in, smoke and clear the flag" },
    support:  { label: "SUPPORT MG", kit: "mg",      duty: "Crouch and stand still: bipod (+20 %)" },
    sniper:   { label: "SNIPER",     kit: "sniper",  grant: "sniper", per: 8, duty: "Long-range rifle" },
    rto:      { label: "RTO",        kit: "rifle",   per: 6, smoke: true, duty: "Rifle and a smoke grenade" },      // (fix pass: no script reads smoke as a mark)
    at:       { label: "ANTI-TANK",  kit: "at",      duty: "Rockets for helicopters and guns" },
    // overhaul 4: the one class that differs in more than kit. E on a friendly helicopter puts a PILOT in the pilot seat (isPilot,
    // 20_players.js); everyone else gets a gunner / rider seat. max "airframes" = CONFIG.HELI.PER_SIDE a side (fix pass: it was a fixed
    // 2 with one airframe a side, and the second PILOT deployed at the pad with a pistol and nothing to fly); kit "pilot" = the side's pilot pistol, no
    // primary (CONFIG.KITS.pilot, 05_cfg_game2.js). Deploys beside the side's helicopter pad.
    pilot:    { label: "PILOT",      kit: "pilot",   max: "airframes", duty: "E on a helicopter: fly it" },
  },
  CLASS_ORDER: ["rifleman", "assault", "support", "sniper", "rto", "at", "pilot"],
  // RTO_ONLY_ARTY: only an RTO may call fire missions. Off (overhaul 4: classes differ in kit only; any soldier calls them). The RTO
  // still carries the smoke marker and the duty line.
  RTO_ONLY_ARTY: false,
  BOT_RTO: 0.15,                           // share of the bots' riflemen shown as RTOs (cosmetic unless RTO_ONLY_ARTY)
  // ---- MG bipod: a SUPPORT gunner crouched, still (under SPEED u/s) with the MG in hand for HOLD s is DEPLOYED: his MG does x DAMAGE
  BIPOD: { ON: true, HOLD: 0.6, SPEED: 12, DAMAGE: 1.2, EVERY: 8 },
  // ---- round stings (world track: point_soundevent mv_snd_<event>, optional _a / _b round robin). STINGS false: never looked up.
  STINGS: true,
  GO_GAP: 3.2,                             // seconds between the two sides' assault calls (each 2.2-3.2 s long, tools/sounds.py; they used to play together)
  // ---- chat: !help pages are a HUD popup; the old six-line chat list only with CHAT.HELP (legacy); one short chat line when the
  // asker's HUD is not up, at most every HELP_FALLBACK_GAP s. Capture lines go to chat only when CHAT.CAPTURES, or as a fallback for
  // humans whose HUD is not up, at most every CAPTURE_FALLBACK_GAP s.
  HELP_SECS: 12, HELP_FALLBACK_GAP: 60, CAPTURE_FALLBACK_GAP: 10,
  // ---- emplaced guns: where the gunner stands and where his camera sits, per kind (00_config MOUNT.CAM is the fallback).
  // standBack = pawn origin this far behind the pintle (at the spade grips: M2 grips end 28.6 behind the pintle, DShK 24.7);
  // camBack / camUp = the FOLLOW_POSITION camera behind / above the pintle (never under 42 back: CS2's near plane cuts ~15 u in front
  // of the camera, the grips stay ahead of it); hide = the quad .50 gunner sits inside the tub (a standing pawn pokes through):
  // render alpha 0; the others are drawn at alpha 254, which CS2 does not draw as the local body (cs2-gotchas). LAYOUT.models[kind]
  // stand_back / cam_back / cam_up / hide override these when the generator exports them.
  MOUNT_GEOM: {
    m2:     { standBack: 46, camBack: 46, camUp: 16, hide: false },
    dshk:   { standBack: 42, camBack: 42, camUp: 14, hide: false },
    quad50: { standBack: 10, camBack: 42, camUp: 14, hide: true },
  },
  MOUNT_FOLLOW: 1.5,                       // degrees of traverse before the gunner's body is moved round behind the gun
  MOUNT_SIGHT_EVERY: 2,                    // ticks between reticle updates on an emplaced gun
};
