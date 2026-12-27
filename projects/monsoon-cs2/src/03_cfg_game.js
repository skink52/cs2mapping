// ------------------------------------------------------------------ 03_cfg_game: game flow (overhaul 1, game track; docs/DESIGN.md 3.4, docs/SCRIPT.md)
// Extends CONFIG (00_config.js) with the Day of Defeat style round flow: phases, per-flag capture rules, wave reinforcements, classes
// picked in the briefing room, round stings, and the emplaced guns' gunner geometry.
CONFIG.GAME = {
  // ---- round phases: prep (flags locked, everyone held in the briefing room, countdown) -> battle -> end (win screen inside
  // CONQUEST.END_DELAY). The round clock (ROUND_SECONDS) starts when the battle does.
  PREP_SECONDS: 15,
  PREP_FIRST: 10,                          // the map's first round: clients are still loading; the prep overlaps LOBBY_FIRST
  // (PT9 issue 1b, 22 Dec) a pick window: while CS2 still freezes the round (GameRules.IsFreezePeriod) or a human in the briefing room
  // has no HUD yet, the prep is pushed out so the assault starts at least PICK_MIN s after that ends; PICK_EXT_MAX s in all at most a
  // round (a stuck freeze cannot hold the round). While frozen the card says "WAIT - ROUND STARTING" instead of asking for keys.
  PICK_MIN: 6, PICK_EXT_MAX: 15,
  // (PT9 issue 1c) the clickable class menu in the briefing room: the cursor comes up (CustomHudLayout.SetInputCaptureEnabled on the
  // player's own layout copy) over the class card, the class lines and the deploy point are buttons (mv_cls_b1..b5, mv_brief_bsp; a
  // click is Instance.OnCustomHudClicked). A click on a class picks it and gives the keys back (RELEASE_ON_PICK: MOUSE1 / MOUSE2, E,
  // R work again in the briefing room); the cursor is let go at the deploy, at death, on a team change, a disconnect, a round restart,
  // a HUD reset, and after MAX s in any case, so it can never hold a player. ON false or an older HUD (no button ids in out/hud.json):
  // the MOUSE1 / MOUSE2 picker only, as before (it stays as the fallback either way).
  CLICK_MENU: { ON: true, RELEASE_ON_PICK: true, MAX: 40 },
  ANNOUNCE_SECS: 4,                        // how long a capture / loss / phase announcement stays up
  FINAL_WARN: 120,                         // "FINAL 2 MINUTES" this many seconds before the clock ends the round
  LAST_TICKETS: 50,                        // big warning (and the mv.last_tickets sting) when a side drops to this many tickets
  END_EVERY: 1.0,                          // seconds between redraws of the win screen while the round is over
  TOP_PLAYERS: 3,                          // rows on the win screen
  // ---- capture (skink52, 23 Dec: "all flags should only need one person to capture ... they just need more of their team than the enemy
  // team"): one man takes any flag; the side with more men in the circle moves the bar, min(CAPTURE_MAX, own - enemy) men's worth of
  // CONQUEST.CAPTURE_SECONDS; even = it stands still. (Until mv-1.8: B and D needed two men, and one defender froze any number.)
  // FLAGS: { <id>: { time } } = a factor on the capture time of one flag, a number or per side { 2: .., 3: .. } (60_conquest flagRule). None is set.
  FLAGS: {},
  DEFEND_RADIUS: 450,                      // a kill this close to a flag your side owns (killer or victim inside) is a defence
  // ---- wave reinforcements: the dead deploy together. deployAt = the side's first wave at or after death + LOBBY_RESPAWN (re-checked
  // at every wave, since the period moves with the head count; fix pass 16 Dec: it was max(death + 5, next wave)). The wave period
  // is BASE + PER x living teammates, at most CAP, never under MIN; HOLD_WAIT s longer while the side holds HOLD_FLAGS+ flags, whichever
  // side that is (skink52, 23 Dec: "it seems fair reinforcement wait is longer for winning side"; never a wait that differs by side from the
  // start). Until mv-1.8 the winning side came 2 s sooner, which fed its lead. Measured: design/monsoon_script/REPORT.md
  // (The brief asked ~6 + 0.4 / man, cap 14: PER 0.2 / CAP 10 keeps the longest wait under the mock's 12 s redeploy expectation at
  // 64 players and the balance runs readable; raise after a playtest if the waves feel too quick.)
  WAVE: { ON: true, BASE: 6, PER: 0.2, CAP: 10, HOLD_FLAGS: 3, HOLD_WAIT: 4, MIN: 4 },
  // ---- classes, picked in the briefing room (PT9: a click on the class menu; MOUSE1 next, MOUSE2 previous; R cycles the deploy point) or by !class / the kit commands.
  // A class issues its kit. Overhaul 6 (S3, Playtest 7: "make it clearer what the roles are ... no need for anti-tank ... unclear how
  // assault, RTO and support differ"): four classes. ASSAULT, RTO and ANTI-TANK merged into INFANTRY (the artillery stays anyone's,
  // overhaul 4). The id "rifleman" is kept (plugin ClassLimits, skins, saved state); the label says INFANTRY.
  //   kit   = the starting kit; up = the unlock that upgrades it (the rifle: AK-47 / M4A4 or M4A1-S; the AWP), a class with its upgrade
  //           owned this round deploys with the upgraded kit; unlock = the unlock the class itself needs (PILOT)
  //   max   = the class limit per side (none: the kit's own limit); card = the class's one ability, on the class card (the class menu
  //           only: the briefing room picker and !class; no HUD text in play, skink52: "less HUD is better")
  // (playtest 10, 24 Dec; skink52) one ability a class, all on HOLD E (CONFIG.ABILITY, 09_cfg_ability.js): INFANTRY the fire mission, SUPPORT the
  // ammunition crate, MEDIC (new: a sub-machine gun) the health box, SNIPER the recon run. At most 56 characters a line (HUDCFG.CLS.CHARS)
  CLASSES: {
    rifleman: { label: "INFANTRY", kit: "rifle",  up: "rifle", card: "HOLD E  FIRE MISSION (5 KILLS)" },
    sniper:   { label: "SNIPER",   kit: "scout",  up: "awp",   max: 5, card: "HOLD E  RECON RUN (3 KILLS)" },
    // (S3) the ammo crate: HOLD E (or !crate) puts one down in front of him (src/28_crate.js; CONFIG.CRATE)
    // (PT9 issue 3) both sides: the M249 (CONFIG.KITS.mg)
    support:  { label: "SUPPORT",  kit: "mg",     max: 4, crate: true, card: "HOLD E  AMMO CRATE" },
    medic:    { label: "MEDIC",    kit: "smg",    max: 4, crate: true, card: "HOLD E  HEALTH BOX" },      // (playtest 10) the box: 28_crate.js, CONFIG.HEALTHBOX
    // overhaul 4: the one class that differs in more than kit. E on a friendly helicopter puts a PILOT in the pilot seat (isPilot,
    // 20_players.js); everyone else gets a gunner / rider seat. kit "pilot" = the MEDIC's submachine gun, no pistol (CONFIG.KITS.pilot,
    // 05_cfg_game2.js). Deploys beside the side's helicopter pad.
    // (S3) earned by a flag capture (PT9: that seat survives one death, CONFIG.REQ.GRANT_GRACE) or, where the server has an armory, bought
    // (CONFIG.REQ.LIFE_UNLOCKS: until his death), at most until the round's end; up to 3 a side, more than the side's airframes: the others hold E on a landed, empty enemy helicopter
    // to steal it (src/32_steal.js). Bots fly by the AI director.
    pilot:    { label: "PILOT",    kit: "pilot",  max: 3, unlock: "pilot", card: "" },
  },
  CLASS_ORDER: ["rifleman", "sniper", "support", "medic", "pilot"],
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
