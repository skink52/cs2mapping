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
  // (S5 round 3, 20 Dec) B had a hidden per-side capture time (T x1.2, US x0.8) because it sat 251 u north of the centre, nearer the T
  // deploy points (out/ov6/bal/fix_r3/steps.md). (Overhaul 6 integration, 20 Dec) gone: the world fixer moves B to the map centre, and a
  // capture rule the players cannot see should not stand in for a place. Both sides x1 again; the per-side form ({ 2: .., 3: .. })
  // still works (60_conquest flagRule) if a playtest asks for it. The balance phase re-measures on the new B.
  FLAGS: { b: { need: 2, time: 1 }, d: { need: 2, time: 1 } },
  NEED_FULL: 6,                            // a side with fewer infantry than this needs only 1 man at any flag (DoD lowers the
                                           // requirement for small teams; at 2 v 2 a 2-man flag would never fall)
  DEFEND_RADIUS: 450,                      // a kill this close to a flag your side owns (killer or victim inside) is a defence
  DEFEND_REQ: 2,                           // points for a defence (the capture itself pays CONFIG.REQ.CAPTURE; overhaul 6 S2 scale)
  // ---- wave reinforcements: the dead deploy together. deployAt = the side's first wave at or after death + LOBBY_RESPAWN (re-checked
  // at every wave, since the period moves with the head count; fix pass 16 Dec: it was max(death + 5, next wave)). The wave period
  // is BASE + PER x living teammates, at most CAP; HOLD_BONUS shorter while the side holds HOLD_FLAGS+ flags; never under MIN.
  // (The brief asked ~6 + 0.4 / man, cap 14: PER 0.2 / CAP 10 keeps the longest wait under the mock's 12 s redeploy expectation at
  // 64 players and the balance runs readable; raise after a playtest if the waves feel too quick.)
  WAVE: { ON: true, BASE: 6, PER: 0.2, CAP: 10, HOLD_FLAGS: 3, HOLD_BONUS: 2, MIN: 4 },
  // ---- classes, picked in the briefing room (MOUSE1 next, MOUSE2 previous; R cycles the deploy point) or by !class / the kit commands.
  // A class issues its kit. Overhaul 6 (S3, Playtest 7: "make it clearer what the roles are ... no need for anti-tank ... unclear how
  // assault, RTO and support differ"): four classes. ASSAULT, RTO and ANTI-TANK merged into INFANTRY (the artillery stays anyone's,
  // overhaul 4). The id "rifleman" is kept (plugin ClassLimits, skins, saved state); the label says INFANTRY.
  //   kit   = the starting kit; up = the unlock that upgrades it (the rifle: AK-47 / M4A4 or M4A1-S; the AWP), a class with its upgrade
  //           owned this round deploys with the upgraded kit; unlock = the unlock the class itself needs (PILOT)
  //   max   = the class limit per side (none: the kit's own limit); card = the class's one ability, on the class card (the class menu
  //           only: the briefing room picker and !class; no HUD text in play, skink52: "less HUD is better")
  CLASSES: {
    rifleman: { label: "INFANTRY", kit: "rifle",  up: "rifle", card: "TAKES AND HOLDS FLAGS" },
    sniper:   { label: "SNIPER",   kit: "scout",  up: "awp",   max: 5, card: "SCOPE, LONG RANGE" },
    // (S3) the ammo crate: F away from a rack (or !crate) puts one down in front of him (src/28_crate.js; CONFIG.CRATE)
    support:  { label: "SUPPORT",  kit: "mg",     max: 4, crate: true, card: "F: AMMO CRATE" },
    // overhaul 4: the one class that differs in more than kit. E on a friendly helicopter puts a PILOT in the pilot seat (isPilot,
    // 20_players.js); everyone else gets a gunner / rider seat. kit "pilot" = the side's pilot pistol, no primary (CONFIG.KITS.pilot,
    // 05_cfg_game2.js). Deploys beside the side's helicopter pad.
    // (S3) earned: 12 points (the pilot seat unlock) or a flag capture (CONFIG.REQ.GRANT_ON), until his death or the round's end
    // (CONFIG.REQ.LIFE_UNLOCKS); up to 3 a side, more than the side's airframes: the others hold E on a landed, empty enemy helicopter
    // to steal it (src/32_steal.js). Bots fly by the AI director.
    pilot:    { label: "PILOT",    kit: "pilot",  max: 3, unlock: "pilot", card: "E: FLY, HOLD E: STEAL ONE" },
  },
  CLASS_ORDER: ["rifleman", "sniper", "support", "pilot"],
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
