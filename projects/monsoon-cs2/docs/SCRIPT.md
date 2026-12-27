# mg_monsoon game script

`src/NN_*.js` joined by `tools/build_script.mjs` into `out/addon/maps/scripts/mg_monsoon.js`. Names come from
[CONTRACT.md](CONTRACT.md), rules from [DESIGN.md](DESIGN.md) sections 3 and 6. AI-generated (Claude) for skink52.

Status: mv-1.8 (23 Dec 2026) is **simulated** (mock engine, `tsc`, `api.py --strict`) and has not run in CS2. The last version recorded as compiled and
deployed is mv-1.4 (21 Dec). mv-0.5 was the first to run in CS2 (playtest 1, 12 Nov 2026: docs/PLAYTEST_1.md). Sections headed with an overhaul, a pass or a date are the
record of that day; where they differ, the newer one and `src/` count. See "Simulated vs not yet tested".

## HUD contract

The script only talks to the HUD through `hText` / `hClass` / `hSwap` (per-player cache, only changes are sent) on the
`custom_hud_layout` named `mv_hud`. Every panel id and class it uses is in the tables below; `test/mock.mjs` parses these
tables and fails on any id or class that is not listed (and on any listed HUD file id/class that is missing once
`panorama/layout/custom_game/mg_monsoon.xml` and its css exist).

Kinds:
- `text`: a Label whose text is the dialog variable `v` (`text="{s:v}"`); the script calls
  `SetDialogVariableStringForPlayer(slot, id, "v", string)`.
- `class`: the script switches the listed classes on and off independently (`SetHasClassForPlayer`).
- `swap`: exactly one class of the group is on at a time (or none before the first use). `p0..p20` means the 21 classes
  `p0`, `p1`, ... `p20`.

Markers on the artillery board are two nested panels: `<id>` takes class `on` (visible) and one of `x0..x159`
(horizontal position, left to right), its child `<id>y` takes one of `y0..y159` (vertical position, top to bottom).
The board picture is a square, north-up map of x, y in [-6400, 6400] (`CONFIG.BOARD.EXT`, `CONFIG.BOARD.STEPS` = 160):
step `x` = floor((worldX + 6400) / 12800 * 160), step `y` = floor((6400 - worldY) / 12800 * 160).
If `out/hud.json` has `board_steps` / `board_ext` the script uses those instead (nothing else is read from HUDDATA
except an optional `apache` object, see CONFIG guide).

Needles and cards use `a0..a71` = rotation in 5 degree steps clockwise (`aN` = N x 5 degrees).

**HUD API (overhaul 1, `src/70_hud.js`; numbers in `src/02_cfg_hud.js`).** Other tracks call these through the `ui*` wrappers in
`10_util.js` (which fall back on banner / info when a build lacks them):
- `announce(p, title, sub, kind, secs)`: p = null for every human; kind `cap_t` `cap_ct` (that side took a flag), `lost_t` `lost_ct`
  (that side lost one), `round`, `warn`, `info`. Tone (`an_good` / `an_bad` / `an_neutral` / `an_warn`) and badge are worked out per
  reader; a title starting "B " puts the letter on the badge; `pop1` / `pop2` alternate so the pop replays. Hidden after secs.
- `helpPopup(p, title, lines, footer, secs)`: `mv_help`, at most 5 lines of 34 characters (longer ones are cut); hides `mv_info`
  while up and goes when an info card is posted after it.
- `drawSight(p, s)`: s = `{ xhair: 'off'|'show'|'hot'|'limit', cam: { pos, ang }, pips: { gun, rkt, fpm, bore } }` (a pip: a world
  point or `{ pos, far }`, null = none). Projection d = pt - cam, z = d.f, x = -d.l, y = d.u (`angleBasis(cam.ang)`), screen = FOCAL x / z,
  -FOCAL y / z, snapped to STEP px: `mv_p<k>` x0..x159 (x80 = centre), `mv_p<k>y` y0..y90 (y45 = centre). Gun / rocket marks past
  EDGE_X / EDGE_Y or behind become edge arrows (`edge` + `d0..d7`). A sight not redrawn for SIGHT_STALE s is cleared.
  `p.sightCam` keeps the last camera (the helmet sight's ladder uses it in cockpit view).
- `drawFlight(p, h, seat)`: pilot = the helmet sight `mv_hm_*` (reads h.ias, h.alt, h.vs, h.hdg/h.yaw, h.pitch, h.roll, h.coll, h.nr,
  h.tq, h.slip, h.view, h.hold, h.warns (or h.warn as an array / short string), h.hp, rockets and the pilot gun); gunner / rider = the dash.
- `drawObjective(p)`: always on; reads game.phase / phaseEnd / start / tickets / bleeding and per flag owner, prog, capTeam, state,
  need, n (number or { 2, 3 }), att, contested. Also runs the panel timers (`hudTimers`).
- `drawBrief(p, team)`: p.deployAt ("REINFORCEMENTS IN 7", "ASSAULT IN 12" in prep), class from p.cls -> CONFIG.GAME.CLASSES.
- `drawEnd(p, data)`: data = 60_conquest `endData(p)` ({ winner, tickets, flags, top: [{ name, team, kills, caps }], me }).
- `classPopup(p, title, lines, footer, secs)` (overhaul 2): `mv_cls`, bottom centre (700 x 252 at y 740), at most 6 lines of 56
  characters (a line starting with `>` is lit amber), title 34, footer 72; replaces the help popup while up, hidden after secs.
- (overhaul 4) `aidState` and the `mv_aid` pill are gone: a refill says "+ MEDI-SHOT" in a toast once the item is seen in the inventory.
  Only shown while the status box is drawn; cleared when not refreshed for AID_STALE s.
- `missileState(p, s)` (overhaul 2): s = `{ state: 'off'|'seek'|'lock', pip: world point or null, label? }`: tone box `mv_msl` and
  the sight mark `mv_pmsl` (projected from the camera drawSight stored, so call it after drawSight in the same tick). Cleared when not
  redrawn for MSL_STALE s; `{ state: 'off' }` or null clears it at once.
- Budget: `hudRoom(p, need)` (CONFIG.HUDCFG.BUDGET calls a tick; held-back players go first next tick). drawFlight and drawSight ask it.

### PT9 (22 Dec 2026, J4): round cvars, pick window, clickable class menu, HUD copies, particle gate

- **Round cvars (issue 1a).** `enforceCvars(why)` reads `CONFIG.ROUNDCFG.ENFORCE` back with `Console.GetConvarNumber` (`BOOL`: `GetConvarBoolean`) and sets what
  differs (one `[mv] cvar ... set` line per new wrong value, `stats.cvarFix`). At OnActivate a check window opens (every 2 s for 45 s:
  the mode cfg lands after OnActivate), at OnRoundStart it runs at once and for 6 s. A warmup still on 1 s after OnActivate is ended.
- **Pick window (1b).** `game.frozen` = `GameRules.IsFreezePeriod()` once a tick. `pickWindow(p)`: while frozen, or while a human in the
  briefing room has no HUD yet, the prep is pushed out to PICK_MIN (6) s from now, PICK_EXT_MAX (15) s a round at most. The briefing
  room reads 5 keys (`KEYS_LOBBY`) and also `WasInputJustPressed` edges of MOUSE1 / MOUSE2 / R (a tap inside one tick).
- **Clickable class menu (1c).** `clickMenu()` (CLICK_MENU.ON and out/hud.json lists `mv_cls_b1`): once per stay in the briefing room,
  once his HUD is up, `hudCapture(p, true)` (SetInputCaptureEnabled on his copy) and the card stays up. `Instance.OnCustomHudClicked`:
  `mv_cls_b<n>` = `clickClass(p, CLASS_ORDER[n-1])` (PILOT through `requestRole`), then the cursor goes (RELEASE_ON_PICK);
  `mv_brief_bsp` = the next deploy point. `hudCapture(p, false)` at deploy, OnPlayerKill, leaveTeam, forgetPlayer (disconnect),
  hudReset / ResetForPlayer, after CLICK_MENU.MAX s, and a per-tick net in thinkPlayer (deployed, dead, no side, HUD down). The first
  time the copies are found, every slot's capture is let go on every copy (a script reload). The mock fails a capture held by a
  player in the field, dead or gone for more than 0.25 s. MOUSE1 / MOUSE2 / R work whenever the cursor is off.
- **HUD copies and hidden boxes (B2).** `hud(p)` is p's copy (slot % `hudCount`); each copy keeps its tables and a packed-size
  estimate (`hudNote`; `stats.hudPackMax`, perf line `HUD pack x KB max (mv_hud_N), n copies`). `HUDDATA.groups`: a hidden box's
  texts are sent as "" and remembered in `r.w` (`hText`, `hudKids`). `hudLeave(p)` resets a departing player on his copy.
- **Particle gate (B4).** `tickFxGate()` finds `info_particle_system` entities named `mv_falls_fx_*` / `mv_atmos_fog_*` once a round
  and fires Stop / Start by the nearest living human (CONFIG.FXGATE). K3: `mv_rain_*` too, within its own `NEAR` radius (1800 u); each emitter is looked at once a second.
- **Earned PILOT seat (decision).** A flag capture gives a seat for 1 + `GRANT_GRACE` (1) lives (`grantSeat`, `p.seatLives`; since mv-1.6 the
  map's own state, which no plugin answer adds or takes): `reqLifeEnd` keeps the class through the first death (`stats.graceKept`, toast
  "PILOT: NEXT DEPLOY"). A bought seat ends at its first death.
- **Not done here:** the second-helicopter hooks (`tickSecondHeli` / `relockSecond`, J1's 30_heli.js) are a TODO in think; perf B3's
  `p.foot` prompt-scan trim was left (E-key edges and hold timers read it every tick).

<!-- HUD-CONTRACT-BEGIN (machine-read by test/mock.mjs: | id | kind | classes | meaning |) -->
| id | kind | classes | meaning |
|---|---|---|---|
| mv_brief | class | show | briefing card (lobby, before deploying); overhaul 4: compact, 640 x 120 at y 476, under the centre band |
| mv_brief_role | text | | the class, big ("RIFLEMAN", "PILOT") |
| mv_brief_l1 | text | | the weapon ("M16A1", "FIVE-SEVEN") |
| mv_brief_l2 | text | | the class picker ("MOUSE1 / MOUSE2  CLASS") |
| mv_brief_spawn | text | | chosen deploy point ("DEPLOY  B BRIDGE   R") |
| mv_brief_bsp | button | | (PT9 1c) click target over mv_brief_spawn: the next deploy point (as R) |
| mv_brief_count | text | | countdown ("DEPLOY IN 7" / "ASSAULT IN 12" in the prep phase / "DEPLOYING") |
| mv_info | swap | hl1..hl8 | the line that is lit: the first that starts with ">" (the armory's selection) |
| mv_info | class | tall | the plate for up to 8 lines (more than 5 given) |
| mv_info | class | show | armory card (the right column; !help pages use `mv_help`) |
| mv_info_title | text | | card title |
| mv_info_l1 | text | | card line 1 |
| mv_info_l2 | text | | card line 2 |
| mv_info_l3 | text | | card line 3 |
| mv_info_l4 | text | | card line 4 |
| mv_info_l5 | text | | card line 5 |
| mv_info_l6 | text | | card line 6 (the tall plate: an armory with more than 5 lines) |
| mv_info_l7 | text | | card line 7 |
| mv_info_l8 | text | | card line 8 |
| mv_info_foot | text | | card footer |
| mv_help | class | show | !help / !controls popup (overhaul 1): a compact card in the right column, over `mv_info` (helpPopup in 70_hud.js; hidden when the info card is re-shown after it) |
| mv_help_title | text | | popup title ("COMMANDS  1/3") |
| mv_help_l1 | text | | popup line 1 (at most 34 characters) |
| mv_help_l2 | text | | popup line 2 |
| mv_help_l3 | text | | popup line 3 |
| mv_help_l4 | text | | popup line 4 |
| mv_help_l5 | text | | popup line 5 |
| mv_help_foot | text | | popup footer (empty since 23 Dec: `!help` again while the card is up shows its next page) |
| mv_banner | class | show | big banner after deploying / round end |
| mv_banner_title | text | | banner title |
| mv_banner_sub | text | | banner subtitle |
| mv_announce | class | show | big centre announcement (overhaul 1, `announce()` in 70_hud.js): captures, losses, phases, last tickets |
| mv_announce | swap | pop1, pop2 | the drop-in animation; alternated on every announcement so it replays (an animation replays only when its name changes) |
| mv_announce | swap | an_good, an_bad, an_neutral, an_warn | tone as this player sees it: rules and title colour |
| mv_announce | swap | bd_t, bd_ct, bd_n | badge: the PAVN / US emblem, or the neutral compass star |
| mv_announce | swap | ltr_a, ltr_b, ltr_c, ltr_d, ltr_e | a flag badge with that letter over the emblem (none = the emblem) |
| mv_an_word | swap | w_paddies_captured, w_paddies_lost, w_paddies_under_attack, w_bridge_captured, w_bridge_lost, w_bridge_under_attack, w_village_captured, w_village_lost, w_village_under_attack, w_temple_captured, w_temple_lost, w_temple_under_attack, w_crash_site_captured, w_crash_site_lost, w_crash_site_under_attack, w_pavn_took_paddies, w_us_took_paddies, w_pavn_took_bridge, w_us_took_bridge, w_pavn_took_village, w_us_took_village, w_pavn_took_temple, w_us_took_temple, w_pavn_took_crash_site, w_us_took_crash_site, w_assault_begins, w_we_are_bleeding, w_pavn_is_bleeding, w_us_is_bleeding, w_pavn_nearly_beaten, w_us_nearly_beaten, w_last_50_tickets, w_final_2_minutes, w_final_minute, w_second_ah_64_ready, w_second_mi_8tv_ready, w_second_mi_8_ready, w_round_1, w_round_2, w_round_3, w_round_4, w_round_5, w_round_6, w_round_7, w_round_8, w_round_9 | the title as a picture (out/hud.json "words"; none = the live label) |
| mv_an_title | text | | announcement title as live text: only one without a picture (mv_an_word) |
| mv_an_sub | text | | announcement subtitle |
| mv_toast | class | show | short message, lower centre |
| mv_toast | swap | w0..w2 | its plate, by the length of the text (200 / 282 / 392 px; `msgFit`, 10_util.js) |
| mv_toast_text | text | | toast text |
| mv_prompt | class | show | "[E] ..." interaction prompt |
| mv_prompt | swap | w0..w2 | its plate, by the length of the text (140 / 226 / 290 px) |
| mv_prompt_text | text | | prompt text |
| mv_status | class | show | class tag under the radar: up for HUDCFG.TAG_SECS at a deploy, a new class or new points, else gone (hidden while flying / on a gun / at the sight) |
| mv_st_role | text | | class and points ("INFANTRY  12 PTS"; no weapon since 24 Dec) |
| mv_hold | class | show | HOLD E progress (the class's ability, the armory at a rack, gun repair, stealing) |
| mv_hold_text | text | | what is being held, at most 2 words ("FIRE MISSION", "AMMO CRATE", "HEALTH BOX", "RECON RUN", "ARMORY", "BUY", "REPAIRING", "STEALING") |
| mv_hold_bar | swap | p0..p20 | progress fill, p20 = complete |
| mv_obj | class | show | objective strip, top centre (always on: briefing room, alive, dead) |
| mv_obj | swap | me_t, me_ct | the "YOU" caret under this player's side's ticket well |
| mv_phase | text | | round phase in the clock tab ("PREPARE" / "BATTLE" / "ROUND OVER") |
| mv_phase | swap | ph_prep, ph_battle, ph_end | phase colour (amber / cream / red) |
| mv_flag_a | swap | own_n, own_t, own_ct | flag A owner colour (neutral / T / CT) |
| mv_flag_a | swap | cap0..cap10 | flag A capture progress fill, cap10 = about to flip |
| mv_flag_a | swap | capt_t, capt_ct | which team's colour the progress fill has |
| mv_flag_a | class | here | this player is inside its radius |
| mv_flag_a | swap | contest, defend | nobody takes it now (blink): defend = men of both sides inside an owned flag and the owner has as many or more; contest = even numbers at a neutral flag |
| mv_flag_b | swap | own_n, own_t, own_ct | flag B, as flag A |
| mv_flag_b | swap | cap0..cap10 | |
| mv_flag_b | swap | capt_t, capt_ct | |
| mv_flag_b | class | here | |
| mv_flag_b | swap | contest, defend | |
| mv_flag_c | swap | own_n, own_t, own_ct | flag C, as flag A |
| mv_flag_c | swap | cap0..cap10 | |
| mv_flag_c | swap | capt_t, capt_ct | |
| mv_flag_c | class | here | |
| mv_flag_c | swap | contest, defend | |
| mv_flag_d | swap | own_n, own_t, own_ct | flag D, as flag A |
| mv_flag_d | swap | cap0..cap10 | |
| mv_flag_d | swap | capt_t, capt_ct | |
| mv_flag_d | class | here | |
| mv_flag_d | swap | contest, defend | |
| mv_flag_e | swap | own_n, own_t, own_ct | flag E, as flag A |
| mv_flag_e | swap | cap0..cap10 | |
| mv_flag_e | swap | capt_t, capt_ct | |
| mv_flag_e | class | here | |
| mv_flag_e | swap | contest, defend | |
| mv_fst_a | text | | flag A state tag under its badge ("CAPTURING", "DEFENDING", "CONTESTED", "REVERTING", "") |
| mv_fst_b | text | | flag B state tag under its badge ("CAPTURING", "DEFENDING", "CONTESTED", "REVERTING", "") |
| mv_fst_c | text | | flag C state tag under its badge ("CAPTURING", "DEFENDING", "CONTESTED", "REVERTING", "") |
| mv_fst_d | text | | flag D state tag under its badge ("CAPTURING", "DEFENDING", "CONTESTED", "REVERTING", "") |
| mv_fst_e | text | | flag E state tag under its badge ("CAPTURING", "DEFENDING", "CONTESTED", "REVERTING", "") |
| mv_tk_t | text | | T tickets (number) |
| mv_tk_t | class | bleed | T is bleeding tickets (enemy holds 3+ flags) |
| mv_tk_ct | text | | CT tickets (number) |
| mv_tk_ct | class | bleed | CT is bleeding tickets |
| mv_tkbar_t | swap | w0..w20 | T ticket bar width, w20 = full |
| mv_tkbar_ct | swap | w0..w20 | CT ticket bar width |
| mv_clock | text | | clock "m:ss" of the phase (prep countdown, battle clock, time to the next round) |
| mv_fly | class | show | helicopter instruments (anyone aboard) |
| mv_fly | swap | seat_pilot, seat_gunner, seat_rider | which seat this player has (pilot = the helmet sight `mv_hm_*`, no dash; gunner / rider = the dash) |
| mv_hm_roll | swap | x0..x11 | coarse step: N div 12; N = helmet sight: ladder roll, rotateZ((N - 72) x 2.5 deg), x72 = level, N = round(-roll / 2.5) + 72 (signed: no 0/360 seam). Cockpit view: the camera's roll (0); chase view: the airframe's |
| mv_hm_rollf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_hm_bank | swap | x0..x11 | coarse step: N div 12; N = helmet sight: bank pointer over the fixed bank scale, rotateZ((N - 72) x 2.5 deg), N = round(airframe roll / 2.5) + 72 (right bank = clockwise) |
| mv_hm_bankf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_hm_pitch | swap | y0..y5 | coarse step: N div 12; N = helmet sight: ladder pitch, 1 degree a step, y35 = level, N = 35 - camera pitch (nose up = horizon down), conformal at FOCAL 720 |
| mv_hm_pitchf | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_hm_pitch | class | hide | the view is pitched past the ladder's +-35 degrees: the ladder is hidden, not pinned at its end |
| mv_hm_ias | text | | indicated airspeed km/h |
| mv_hm_alt | text | | radar altitude m (AGL) |
| mv_hm_vs | text | | vertical speed "+2.4 M/S" |
| mv_hm_vsi | swap | p0..p20 | VSI caret, 1 m/s a step, p10 = level, p20 = +10 m/s |
| mv_hm_tq | swap | w0..w20 | torque bar, w20 = 130 % (red over 100) |
| mv_hm_tq_txt | text | | torque % |
| mv_hm_nr | swap | w0..w20 | rotor rpm bar, w20 = 115 % (green band 95-105, red under 90 / over 110) |
| mv_hm_nr_txt | text | | rotor rpm % |
| mv_hm_coll | swap | w0..w20 | collective bar, w20 = full up |
| mv_hm_slip | swap | p0..p20 | slip ball, 1 degree a step, p10 = in trim |
| mv_hm_hold | class | on | HOVER HOLD lamp lit |
| mv_hm_view | swap | v_cockpit, v_chase | view lamp |
| mv_hm_warn1 | text | | warning lamp 1 ("LOW RPM", "VRS", "OVERTORQUE", "PULL UP", "ENGINE", "RTB") |
| mv_hm_warn1 | class | on | lamp lit (blinks) |
| mv_hm_warn2 | text | | warning lamp 2 |
| mv_hm_warn2 | class | on | |
| mv_hm_warn3 | text | | warning lamp 3 |
| mv_hm_warn3 | class | on | |
| mv_hm_hp | swap | hp0..hp20 | airframe bar on the helmet sight, hp20 = 100 |
| mv_hm_wpn | text | | weapons line ("RKT 22   GUN 400") |
| mv_ai_roll | swap | x0..x72 | artificial horizon roll (rotation of the horizon card; signed, x36 = level, 5 degrees a step) |
| mv_ai_pitch | swap | pit0..pit20 | artificial horizon pitch, 2 degrees per step, pit10 = level, pit20 = 20 degrees nose up |
| mv_n_alt | swap | a0..a71 | radar altimeter needle (one turn = 100 m) |
| mv_hdg | swap | h0..h71 | heading tape position, hN = heading N x 5 degrees (0 = north) |
| mv_hdg_txt | text | | heading "045" |
| mv_alt_txt | text | | radar altitude in metres |
| mv_heli_hp | swap | hp0..hp20 | airframe health bar, hp20 = 100 |
| mv_rtb | class | on | low-health "RTB" lamp |
| mv_seat_1 | text | | seat list line 1 ("PILOT  name") |
| mv_seat_1 | class | me | this line is the player's own seat |
| mv_seat_2 | text | | seat list line 2 |
| mv_seat_2 | class | me | |
| mv_seat_3 | text | | seat list line 3 |
| mv_seat_3 | class | me | |
| mv_seat_4 | text | | seat list line 4 |
| mv_seat_4 | class | me | |
| mv_seat_5 | text | | seat list line 5 |
| mv_seat_5 | class | me | |
| mv_seat_6 | text | | seat list line 6 |
| mv_seat_6 | class | me | |
| mv_fly_info | text | | one line under the instruments (warnings, pad repair / re-arm state) |
| mv_gun | class | show, hot | gun heat box (door gun, chin gun, mounted gun); hot = overheated, locked out |
| mv_gun_name | text | | gun name ("M2 .50 CAL") |
| mv_gun_heat | swap | ht0..ht10 | heat bar, ht10 = overheated |
| mv_board | class | show | artillery plotting board (full-screen map + read-outs) |
| mv_board | swap | lay_idle, lay_laying, lay_laid, lay_disabled | state lamp of the player's gun |
| mv_ret | class | on | marker: the reticle the player moves |
| mv_ret | swap | x0..x13 | coarse step: N div 12 |
| mv_retf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_rety | swap | y0..y13 | coarse step: N div 12 |
| mv_retz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_lock | class | on | marker: locked target of the player's gun |
| mv_lock | swap | x0..x159 | |
| mv_locky | swap | y0..y159 | |
| mv_cep | class | on | predicted 50 % circle; make it a child of mv_locky, centred on the lock |
| mv_cep | swap | cep0..cep8 | circle radius: cepN = (N + 1) x 60 world units (scale to board pixels: board px / 12800 per unit) |
| mv_gpos | class | on | marker: the player's own gun |
| mv_gpos | swap | x0..x159 | |
| mv_gposy | swap | y0..y159 | |
| mv_imp0 | class | on | marker: last impact of the player's gun |
| mv_imp0 | swap | x0..x13 | coarse step: N div 12 |
| mv_imp0f | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_imp0y | swap | y0..y13 | coarse step: N div 12 |
| mv_imp0z | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_imp1 | class | on | marker: impact before that |
| mv_imp1 | swap | x0..x13 | coarse step: N div 12 |
| mv_imp1f | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_imp1y | swap | y0..y13 | coarse step: N div 12 |
| mv_imp1z | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_imp2 | class | on | marker: oldest impact shown |
| mv_imp2 | swap | x0..x13 | coarse step: N div 12 |
| mv_imp2f | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_imp2y | swap | y0..y13 | coarse step: N div 12 |
| mv_imp2z | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_msn0 | class | on, sel | marker: fire mission 1 of the team (sel = the one RELOAD selected) |
| mv_msn0 | swap | x0..x159 | |
| mv_msn0y | swap | y0..y159 | |
| mv_msn1 | class | on, sel | marker: fire mission 2 |
| mv_msn1 | swap | x0..x159 | |
| mv_msn1y | swap | y0..y159 | |
| mv_msn2 | class | on, sel | marker: fire mission 3 |
| mv_msn2 | swap | x0..x159 | |
| mv_msn2y | swap | y0..y159 | |
| mv_msn3 | class | on, sel | marker: fire mission 4 |
| mv_msn3 | swap | x0..x159 | |
| mv_msn3y | swap | y0..y159 | |
| mv_msn4 | class | on, sel | marker: fire mission 5 |
| mv_msn4 | swap | x0..x159 | |
| mv_msn4y | swap | y0..y159 | |
| mv_fl0 | class | on, sel | marker: counter-battery flash 1 (an enemy gun fired here) |
| mv_fl0 | swap | x0..x159 | |
| mv_fl0y | swap | y0..y159 | |
| mv_fl1 | class | on, sel | marker: flash 2 |
| mv_fl1 | swap | x0..x159 | |
| mv_fl1y | swap | y0..y159 | |
| mv_fl2 | class | on, sel | marker: flash 3 |
| mv_fl2 | swap | x0..x159 | |
| mv_fl2y | swap | y0..y159 | |
| mv_fl3 | class | on, sel | marker: flash 4 |
| mv_fl3 | swap | x0..x159 | |
| mv_fl3y | swap | y0..y159 | |
| mv_b_range | text | | "1240 M" (gun to reticle) |
| mv_b_grid | text | | empty since overhaul 4 (kept for the layout) |
| mv_b_gun | text | | the gun and one state word: "GUN 2  READY" / "LAYING" / "LOADING 3" / "DISABLED" |
| mv_b_shell | text | | the next round: "HE" / "SMOKE" / "3 RKT" / "EMPTY" |
| mv_b_state | text | | empty since overhaul 4 (no instructions on the sight) |
| mv_b_msn | text | | the missions: "MISSION 2/3" / "3 MARKS" / "GUN FLASH" / "NO MISSIONS" |
| mv_b_stats | text | | empty since overhaul 4 |
| mv_end | class | show | win screen (overhaul 1, `drawEnd()`; hidden by drawObjective outside the end phase) |
| mv_end | swap | win_t, win_ct, win_n | the winner's band and emblems (n = stalemate) |
| mv_end | swap | res_win, res_lose, res_draw | title colour as this player sees it |
| mv_end_word | swap | w_victory, w_defeat, w_stalemate, w_pavn_wins, w_us_wins | the title as a picture (as mv_an_word) |
| mv_end_title | text | | "VICTORY" / "DEFEAT" / "STALEMATE" |
| mv_end_sub | text | | "US FORCES HOLD THE VALLEY" |
| mv_end_tk_t | text | | PAVN tickets left |
| mv_end_fl_t | text | | PAVN flags held |
| mv_end_tk_ct | text | | US tickets left |
| mv_end_fl_ct | text | | US flags held |
| mv_end_n1 | text | | top player 1: "1.  name" |
| mv_end_n1 | swap | tm_t, tm_ct | name colour by side |
| mv_end_k1 | text | | kills |
| mv_end_c1 | text | | captures |
| mv_end_n2 | text | | top player 2: "2.  name" |
| mv_end_n2 | swap | tm_t, tm_ct | name colour by side |
| mv_end_k2 | text | | kills |
| mv_end_c2 | text | | captures |
| mv_end_n3 | text | | top player 3: "3.  name" |
| mv_end_n3 | swap | tm_t, tm_ct | name colour by side |
| mv_end_k3 | text | | kills |
| mv_end_c3 | text | | captures |
| mv_end_n4 | text | | top player 4: "4.  name" |
| mv_end_n4 | swap | tm_t, tm_ct | name colour by side |
| mv_end_k4 | text | | kills |
| mv_end_c4 | text | | captures |
| mv_end_n5 | text | | top player 5: "5.  name" |
| mv_end_n5 | swap | tm_t, tm_ct | name colour by side |
| mv_end_k5 | text | | kills |
| mv_end_c5 | text | | captures |
| mv_end_foot | text | | "NEXT ROUND IN 9" |
| mv_xhair | swap | xh_show, xh_hot, xh_limit | shared centre crosshair of every script gun (none = off): hot = overheated, limit = at the end of its arc |
| mv_pgun | class | on | sight mark: gun pipper (where the gun's rounds go) (drawSight) |
| mv_pgun | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_pgunf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pguny | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_pgunz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pguna | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_pguna | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_prkt | class | on | sight mark: rocket pipper (drawSight) |
| mv_prkt | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_prktf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_prkty | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_prktz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_prkta | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_prkta | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_pfpm | class | on | sight mark: flight path marker (drawSight) |
| mv_pfpm | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_pfpmf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pfpmy | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_pfpmz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pfpma | class | far | far = dimmed |
| mv_pbore | class | on | sight mark: boresight / waterline (drawSight) |
| mv_pbore | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_pboref | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pborey | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_pborez | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pborea | class | far | far = dimmed |
| mv_cls | class | show | class popup (overhaul 2, classPopup): bottom centre, 700 x 252 at y 740, never clipped |
| mv_cls | swap | hl1..hl6 | the lit line (the reader's own class in the list: a line starting with ">") |
| mv_cls_title | text | | popup title ("CLASSES", "CLASS: ASSAULT", "SUPPORT MG IS FULL (4)") |
| mv_cls_l1 | text | | popup line 1 (at most 56 characters; longer ones are cut) |
| mv_cls_l2 | text | | popup line 2 |
| mv_cls_l3 | text | | popup line 3 |
| mv_cls_l4 | text | | popup line 4 |
| mv_cls_l5 | text | | popup line 5 |
| mv_cls_l6 | text | | popup line 6 |
| mv_cls_foot | text | | popup footer |
| mv_cls_b1 | button | | (PT9 1c) click target over class line 1 (CONFIG.GAME.CLASS_ORDER[0], INFANTRY): Instance.OnCustomHudClicked buttonId; visibility collapse unless mv_cls is shown |
| mv_cls_b2 | button | | click target over class line 2 (SNIPER) |
| mv_cls_b3 | button | | click target over class line 3 (SUPPORT) |
| mv_cls_b4 | button | | click target over class line 4 (MEDIC) |
| mv_cls_b5 | button | | click target over class line 5 (PILOT: through requestRole / the pilot gate) |
| mv_msl | class | show | missile tone box over the crosshair (overhaul 2, missileState) |
| mv_msl | swap | ms_seek, ms_lock | seeker hunting (amber) / locked (red, blinking text) |
| mv_msl_txt | text | | "MSL  SEEKING" / "LOCK  -  FIRE" |
| mv_pmsl | class | on | sight mark: the missile seeker / lock cue (missileState, the shared sight grid) |
| mv_pmsl | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_pmslf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pmsly | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_pmslz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pmsla | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_pmsla | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_pmsla | swap | ms_seek, ms_lock | dashed amber diamond (seeking) / red box and diamond (locked) |
<!-- HUD-CONTRACT-END -->

Total: 183 panel ids since overhaul 1 (CS2 limit 1024 per layout); the additions at the end of this file are included in the layout.

Layout hints (not checked by the mock): `mv_obj` top centre under CS2's round timer; `mv_fly` bottom centre; `mv_gun`
bottom right; `mv_status` bottom left above CS2's health; `mv_board` centred, about 70 % of the screen height, read-outs
in a column on its right; `mv_hold` centre, under the crosshair; `mv_brief` / `mv_info` / `mv_banner` as mg_trenchwarfare's.

## Structure

Build: `node tools/build_script.mjs` joins `src/NN_*.js` in name order under one import line and bakes in
`const LAYOUT = <out/layout.json>` and `const HUDDATA = <out/hud.json, or {}>`. Source files must not import anything.

| File | Holds |
|---|---|
| `00_config.js` | `VERSION`, the one `CONFIG` object |
| `03_cfg_game.js` | overhaul 1, game track: `CONFIG.GAME` (phases, per-flag `FLAGS` need / time, `WAVE`, `CLASSES`, stings, `MOUNT_GEOM`) |
| `05_cfg_game2.js` | overhaul 2, game track: `CONFIG.AID` (aid stations), `KITS.pilot`, `SKIN_KEY` / `SKIN_EVERY` / `CACHE_PROPS`, `MOUNT.BASE_FALLOFF`, `MOUNT.FLAG_TIE`, `GAME.CLASS_POPUP_SECS` |
| `07_cfg_server.js` | overhaul 6 S1: `CONFIG.SERVER` (the server plugin bridge: hellos, answer wait, lines per tick, the local crate rule) |
| `07_cfg_server.js` (end) | 22 Dec: `CONFIG.SERVER.EVENTS` (what is reported for the server's credits) and `CONFIG.SHOP` (the server shop's switches). "Server shop", "Server credits" below |
| `08_cfg_spawn.js` | PLAN_SPAWN (22 Dec): `CONFIG.SPAWNSAFE` (base zones, the spawn sanctuary, the deploy cover by spawn kind, base small-arms fall-off, no reward for long base kills, `ARTY_KEEP`, base AA and the field reward, both off) |
| `10_util.js` | vectors, angle bases (`angleBasis`, `anglesFromBasis`, `anglesNear`), entity cache (`ent`, `need`, `fire`), HUD cache (`hText`, `hClass`, `hSwap`), effect pools, tracers, smoke screens, `hitscan`, `groundZ` / `approxGround` |
| `20_players.js` | player state `P(slot)`, roles (`chooseRole`, `requestRole`), kits (upgrade kits only once unlocked) and the AT rocket trigger (`atCfg`: per side), grenades kept through seats, uniforms, deploy points, `deploy` |
| `25_weapons.js` | batch G (docs/WEAPONS.md): deeds told to the plugin (`reqEarn`, assists from `OnPlayerDamage`, bounty), the PILOT seat of a capture (`grantSeat`, `reqLifeEnd`), the armory of a server that has one (`armoryOpen`, `costOf`, `reqBuy`, the card at a rack, HOLD E / E), single grenades (`nadeBuy`, `nadeAnswer`), `reqNewRound` |
| `27_server.js` | overhaul 6 S1: the server plugin bridge (`srv`, `srvSend`, `srvInput` / `srvMail`, `srvTick`, `srvLost`, `srvShut` = the armory closes), the plugin's limits (`srvLimit`), skins (`srvSkin`), the ammo-crate rule (`crateRequest` / `crateGone`, `crateHooks.granted` for S3). "Server plugin bridge" below |
| `28_crate.js` | the SUPPORT's ammo crate and (24 Dec) the MEDIC's health box: one box a man, `c.kind` says which. "Classes, ammo crates" and "Abilities" below |
| `09_cfg_ability.js`, `34_ability.js` | (24 Dec) HOLD E, the one ability key on foot: `tickAbility`, `tickTapHold` (E at a rack), `botAbility`; `CONFIG.ABILITY`, `HEALTHBOX`, `RECON`. "Abilities" below |
| `36_recon.js` | (24 Dec) the SNIPER's recon run: `reconCall`, `tickRecon`, the radar marks, the aircraft. "Abilities" below |
| `29_shop.js` | 22 Dec: uniforms from the server's shop (`shop`, `shopSkin`, `shopWear` = payload w1, `shopTake` = i1, `shopTick`, `!looks` = `shopChat`). "Server shop" below |
| `30_heli.js` | helicopters: pose to entities, seats and cameras, boarding / leaving / fast-rope, shared gun code (heat, tracers), rockets, damage, crash, wreck, respawn, the flight model `tickHeli` |
| `09_cfg_chute.js`, `33_chute.js` | (23 Dec) the parachute of a helicopter's gunner and passengers, `CONFIG.CHUTE`. "Parachutes" below |
| `09_cfg_guest.js`, `37_guest.js` | (26 Dec, mv-2.9) who harms the map's guest dies: input `guest_hurt`, `CONFIG.GUEST`. "The map's guest" below |
| `09_cfg_gunseat.js`, `31_hull.js`, `35_gunseat.js`, `73_points.js` | (26 Dec) clear of the solid hull on the way out, the gunner's seat as a deploy point, the points on the screen. After "Parachutes" below |
| `40_arty.js` | guns (laying, loading, firing, recoil, disable / repair), shells, `blast` (damage + assist split), fire missions, each gun's sight (overhaul 4: `enterBoard` / `tickBoard` / `leaveBoard`, `sightFields` for the HUD), auto-load while manned, the battery prompts for any soldier (`tickBattery`) |
| `44_cfg_ground.js` | generated (`tools/mv_combatfx.py ground`): which 128-u cells are open earth, under trees or stone |
| `45_combatfx.js` | combat effects (22 Dec, `CONFIG.CFX`): layered bursts, craters, gun flashes, near-miss cracks, burning helicopters and wrecks, smoke over fights, capture flares, the last minute. Cosmetic only. "Combat effects" below |
| `09_cfg_guns.js` | (23 Dec) the eyes of the aircraft seats, the turning gun parts (`GUN.PART`), the anti-air mounts `quad50` / `zpu4` (`arc`, `barrels`), the second emitter of every gun report (`GUN_STOCK`) |
| `50_mounted.js` | emplaced guns: gunner at the grips (`mountGeom`, `mountGround`, `mountStandPos`), sight camera, `mountAimPoint` (convergence), the sight (`uiSight`) |
| `60_conquest.js` | round phases (`game.phase` prep / battle / end, `game.phaseEnd`), flags (`need`, `att`, `state`), tickets, bleed, waves (`wavePeriod`, `waveDeploy`), defences, the win screen data (`game.end`, `endData`), round end and its fallbacks |
| `62_spawnsafe.js` | PLAN_SPAWN (22 Dec): `ssRing` (spawn ring centres from the `mv_spawn_*` points), `ssBase` / `inOwnBase`, `ssFalloff` / `baseFalloff` (B2), `isBaseKill` (B3), `nearEnemyReserve` (B5), `ssCover` / `tickCover` (B4), `tickSanctuary` (B1), `tickSpawnSafe` (B6 / B7), `inOwnSanct` / `sanctShield` (the spawn shield, review). See "Safe spawns and base camping" |
| `70_hud.js` | role cards, objective bar, instruments, board, status box |
| `80_ambient.js` | occasional far-off cosmetic burst |
| `85_ai.js` | bot director, AI pilot / gunner / battery crew, infantry bot deploy choice and leash (DESIGN lists bots under `90_main`; split out for size) |
| `90_main.js` | roster, think loop (try/catch per player and per helicopter, `SetNextThink` first), events, chat, damage guard, per-minute script-time log, `globalThis.__mvDebug` |

One think per tick: load points (first tick of a round) -> roster -> AI director and AI pilots' stick inputs -> the plugin bridge's queue -> every player
(keys, seats, stations, HUD) -> helicopters -> guns, shells, rockets, tracers, missions, flags (4 Hz), tickets, ambience.

Things worth knowing:
- All helicopter offsets are in the nose frame (x forward, y left, z up, origin on the ground under the mast). The model's
  own nose direction (`NOSE_YAW`, Apache -90) is applied only when entity angles are written.
- The height of a helicopter's origin over its pad and the Hip's rotor / tail hub positions are measured from the map
  entities at round start, so the map decides them; CONFIG values are the fallback.
- Hits on helicopters by script weapons are sphere tests (`HELI.HIT_RADIUS`), not engine collision; player bullets arrive
  through `OnBulletImpact` and need the prop to have collision.
- **A script cannot read entity keyvalues**, so the `message` of `mv_mountinfo_N` never reaches it directly. The build copies
  those keys from `out/entities.json` into `LAYOUT.mountinfo` when the dump has a `message` field (today's
  `tools/dump_entities.py` does not write one), a `mounts` list in layout.json also works, and otherwise a mount's team
  is its base within `MOUNT.BASE_RADIUS` (else anyone) and its kind m2 (CT) / dshk.
- Optional entities, used when present and not in CONTRACT: `mv_flag_snd_<a..e>` (point_soundevent, `StartSound` on capture).
  `mv.capture`, `mv.flag_lost`, `mv.radio_blip`, `mv.heli_turbine`, `mv.rocket_fly` have no entity in CONTRACT and are not played.
- The armory (docs/WEAPONS.md) exists only where a plugin keeps the round's points (`armoryOpen`): at a rack HOLD E opens the card on `mv_info`, E
  steps, HOLD E buys (24 Dec; F until then), or `!armory <id>` anywhere (a primary is issued at the next rack / deploy). Kept through death and a team switch; a new
  round clears it. A rack prompts "HOLD E  ARMORY" only while an upgrade is affordable, and one toast "UPGRADE READY" says so once per
  upgrade per round (`reqAffordable`, `drawReq`, `p.reqTold`); the grenades share one such toast a round. The card has room for all lines (at most 7 of
  `INFO_ROWS`, `armoryLines`).
- Grenades (mv-1.8, WarfareMode 1.3; docs/WEAPONS.md): `UNLOCKS` entries with `nade`. `nadeBuy` asks only for a man alive, on foot, deployed, in the battle phase; `b1` is only a toast (`nadeAnswer`),
  the plugin has put the grenade in his hands. `p.unlocks` holds the kinds bought this life because `s1` names them (card: OWNED; bounty: `carriesUpgrade`). `equip` / `stow` keep every class in `NADES`,
  for a pilot too; at a deployment only those bought since his spawn. `!smoke`, `!fire`, `!frag`, `!nades` are the plugin's chat words.
- Chat: `!help [2|3]` / `!commands` (pages of the help popup, `helpPopup`), `!controls` / `!keys` (the keys
  for the seat, gun or battery the player is on, same popup), `!infantry` / `!air` (overhaul 4: the RIFLEMAN / PILOT class, at once in the briefing room, a PILOT also at his own pad, else at the next deploy; `!artillery` only says to walk to the battery), `!rifle !mg !at`,
  `!class <rifleman|assault|support|sniper|rto|at>` (also `!assault` etc.), `!roles`, `!spawn <a-e|base|heli>`, `!pos` (a toast), `!looks` (the server's shop),
  and `!swap` = next free seat in a helicopter, or the next kit at an arms rack. Any other `!word` gets no answer (23 Dec, skink52: other plugins
  listen to `!` words); without an armory `!buy`, `!req` and `!upgrades` get none either. No screen and no chat line names `!help`; the first deploy shows a toast about `!controls`. The table "Chat commands" below. Overhaul 1 chat diet: `say` is server-wide, so per-player answers
  go to the HUD; chat only for a player whose HUD is not up (one short line, `GAME.HELP_FALLBACK_GAP` / `CAPTURE_FALLBACK_GAP`).
  `CHAT.HELP` / `CHAT.CAPTURES` true bring back the playtest-1 chat lines (the `pt1` / `review2` mock pieces expect them: run those with
  `cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true` until the mock is updated). Server chat lines (`sayLater`) go out one per `CHAT.SAY_GAP` s.
- Overhaul 1 game flow (DESIGN 3.4): `game.phase` prep -> battle -> end. Prep (`GAME.PREP_SECONDS`, `PREP_FIRST` on the map's first
  round) holds every deploy to `game.phaseEnd` and locks the flags; the round clock (`game.start`) starts with the battle. Announcements
  go through `uiAnnounce(p, title, sub, kind, secs)` (the HUD track's `announce`, else the old banner, only to a screen that is up), the
  win screen through `uiEnd(p, endData(p))` every `END_EVERY` s inside `END_DELAY`. Sound stings: `sting("mv.cap_us")` etc. fire
  `mv_snd_<event>` (or the `_a` / `_b` pair) when the map has them; `GAME.STINGS false` skips the lookups (the mock fails on a missing
  entity outside its OPTIONAL list: run with `cfg.GAME.STINGS=false` until `/^mv_snd_/` is added there).
  Flags carry `n` (men per side, `{2, 3}`), `contested` (men of both sides inside), `time` (a factor, none set) and `state` (`idle` / `capturing` / `blocked` / `contested` / `reverting`). Players carry `cls`, `rk` / `caps` / `defs` /
  `rdeaths` (this round), `deployAt` (the wave). Damage guard: a weapon held by a seated player (helicopter, emplaced gun, board)
  never hurts anyone; the script's own damage passes (`scriptHurting`).
- HUD (playtest 1): a client gets HUD calls once it is ready (`OnPlayerActivate`, or `HUDRUN.READY` s after first seen); a call that
  throws holds back only that player (1-8 s, doubling), then his screen is reset and sent again; several players failing together back
  off the layout. Nothing switches the HUD off for good (pass 1 did, after 20 throws).
- Flags (playtest 1): the cloth runs up and down the pole with the capture (`drawPole`, pose sequences `flag_00..20` of
  `models/mv/flag_pole/flag_pole.vmdl`, built by `tools/mv_flag_anim.py`; `SetAnimationLooping` + `SetIdleAnimationLooping`, `Skin` for the
  colour): the owner's flag comes down over the first half of an enemy capture, the taker's goes up over the second; a neutral flag hangs
  white at the foot. A player in a circle sees "CAPTURING B BRIDGE 45%  x2" / "UNDER ATTACK  45%" (outnumbered at his own flag) / "DEFENDING" /
  "CLEARING" / "CONTESTED" / "HOLDING" in the prompt box. Captures are announced on the HUD (chat: `CHAT.CAPTURES`). The capture circle is centred on `mv_flag_<id>`, else the pole, else the layout point (logged at load).
- **The cloth as a prop of its own (26 Dec 2026; simulated, not compiled, not seen in CS2).** skink52 on a real server: the waving starts anew every time a flag
  climbs. Cause: the 21 poses are 21 sequences, and a prop starts each new one at its first frame. Now `mv_flagpole_<id>` is the bare mast and `mv_flagcloth_<id>` the
  cloth with one endless sequence; `tickCloths` (each tick, only while a cloth travels) moves it with `Move` along the pole like a damped spring and never touches the
  animation; the colour changes when it is down (`CONQUEST.CLOTH`: `FOLLOW`, `MAX`, `FOOT`). A map without `mv_flagcloth_*`, or `CLOTH.ON` false: the poses as before.
  Test: `node test/flagcloth.mjs`.
- Helicopter weapons (playtest 1): Apache pilot MOUSE1 rockets, MOUSE2 the chin gun at his crosshair while the gunner seat is empty;
  Mi-8 slick pilot MOUSE1 the A-12.7 nose gun (`PILOT_GUN`); Mi-8TV pilot MOUSE1 rockets; gunner seats MOUSE1. Impact puffs where rounds
  land, tracers every 2nd round, the seat's controls on the instruments' info line, a card on boarding, a toast when a trigger can't fire.
  The Apache's rotors: `SetAnimationLooping` / `SetIdleAnimationLooping` `idle` / `spin_slow` / `spin`, `SetPlaybackRate` to spool.
  Only `!` works, `/` is not read. (The `!bots` vote went on 23 Dec: bots are the server's.)
- Bot takeover (`Instance.OnBotControl`, `bot_controllable`): a dead human who takes over a bot of his side plays its pawn as a
  deployed infantryman where it stands. If the bot was an AI pilot / gunner / crewman, it gives up its role, seat, gun crew and
  helicopter at once (pawn back to full size, unfrozen) and the director picks another bot. The script reads the controlled pawn
  through `GetControlledBotPawn()` and keeps the bot's own record idle until the takeover ends (the pawn dies, the round ends, the
  human leaves). Assumed, not seen in CS2: the event fires on both take and release.
- A helicopter the AI brings home for a human who asked (`!air`): in the briefing room or at the base he goes to it at once; out in
  the field he is no longer teleported: it is his, it waits on its pad, and he deploys at it next life (or walks back).

### The second helicopter (22 Dec 2026)

A side gets its reserve airframe under `HELI.SECOND.BELOW` (200) own tickets, for the rest of the round, **or** while it is more than `BEHIND` (100) tickets behind. `BEHIND_HYST` (20) keeps it from
flickering; after the gap has closed an airframe already given stays until it is lost. Details and tests: docs/HELI_SIM.md "Issue 7", `test/mock_heli_sim.mjs`.

### Small games (22 Dec 2026)

With at most `AI.LOW_MEN` (11) players on each side a bot-flown AH-64's gun does `HELI_MODELS.apache.AI.LOW_GUN` (0.6) of its damage to men (`pilotRounds`, `lowPop`): bot matches of 12 went from 32 % to 54 % T.
Human pilots and bigger games are untouched. `LOW_MEN` went from 8 to 11 (up to 22 players) after the mv-1.7 sweep: 20 bots 46 % to 51 % T, within chance; 24 players and up play the same match.

### More tickets on a full server (22 Dec 2026, OFF)

`CONQUEST.FULL = { ON: false, ABOVE: 40, TICKETS: 900 }`. Switched on, a round with more than `ABOVE` players on the two sides (bots count) starts with `FULL.TICKETS` instead of `CONQUEST.TICKETS`. Counted at the round
start and again when the battle begins, then fixed for the round (`startTickets`, `game.full`). The ticket bars are a share of `game.full`; a script reload keeps it. The other ticket limits stay absolute numbers
(`HELI.SECOND.BELOW` 200 and `BEHIND` 100, `GAME.LAST_TICKETS` 50, `FEED.TICKETS_LOW`). Test: `scenario=fulltickets`.

### Doing less per tick (22 Dec 2026, performance pass; numbers in design/monsoon_script/REPORT.md)

- **Quiet players** (`isQuiet`, 90_main): a player on foot or waiting in the briefing room who presses nothing and has nothing running (hold,
  carry, card, aid, steal) is only asked for his keys; his full look comes every `HUDCFG.QUIET_EVERY` (8) ticks, when `(tickNo + slot) % 8 === 0`,
  and at once on any key. **A new per-tick job in thinkPlayer must sit on that phase (every 8 / 16 ticks), or be named in isQuiet.**
- **Keys** (`keySet`): only the keys that do something where he is; all twelve in the pilot's seat, at the sight and every 16 ticks. A key that was
  not read last tick is never a fresh press (`p.keysRead`).
- **Roster**: a living player keeps controller and pawn for 16 ticks (at once anew when a call on the pawn throws); an empty slot is looked at every 16.
- **What is in reach** (`nearBits`): one byte per 64 u cell of the ground (emplaced guns, artillery, racks, aid, capture circles). They must not move.
- **HUD** (`hudBump` / `hudKept`): `p.hudGen` changes with everything really sent; steady blocks of calls are skipped while it stands still. Code
  that empties `p.hud` must call `hudBump(p)`. The objective strip is worked out once a side (`stripFor`, `STRIP_EVERY`), announcements go to
  `ANNOUNCE_A_TICK` screens a tick, sights are drawn every `SIGHT_EVERY` ticks, the board every `BOARD_EVERY`, the briefing card every `BRIEF_EVERY`.
- The module times (`stats.mod`) are taken on every 8th tick.

### Combat effects (22 Dec 2026, `src/45_combatfx.js`; the whole design: design/monsoon_combat/REPORT.md)

- **It may never change a match**: no damage, no `stats`, no `Math.random` (use `cfxRnd`). `node test/combatfx.mjs same base=<a build without the change>` proves it.
  `CFX.ON: false` = every hook falls back to the old `effects()` line, call for call.
- Hooks, one line each: `cfxBurst` (in `blast`), `cfxCrash` (`explodeHeli`), `cfxGun` (`gunReport`), `cfxRound` (`gunRound`), `cfxWhistle` (`tickShells`), `cfxClear` (`clearWorld`), `tickCombatFx` (think). A new
  explosion that goes through `blast` gets its layers by its `src`: `arty` = shell, `crash`, anything else = rocket.
- **Limits**: pools `mv_cfx_*` (docs/CONTRACT.md) cap what is live, and a missing pool only drops its layer; added layers wait in a queue, nearest to a human first, `CALLS_TICK` engine calls a tick, dropped when `STALE` s late.
- **Smoke added here starts 130 u or more over the ground** and is dark, never the grey `ambient_smokestack` of the WP screen, which stops rounds.
- `mv_fx <what>` in the console (sv_cheats 1) shows each effect alone; `mv_fx off <NAME>` / `on <NAME>` switches one while playing; `mv_fx stats` prints what is live.
- `mv_skin <0|1|2|3>` in the console (sv_cheats 1, mv-2.5, `src/25_weapons.js`): as issued, camo, gold, second camo (mv-2.6) on the own gun the first living human holds (input `Skin` on the weapon). Nothing with the server plugin present, nothing per tick. docs/WEAPONS.md "Skins".
- `mv_dgun` in the console (sv_cheats 1): the gun parts of the free helicopters swing 45 deg to either side for 6 s, then one line each, read back from the entity: `MOVES: turned 90 deg, aimed over 90 deg` or `STANDS STILL`. Without the command: one line `gun part <tag> ...` whenever a man leaves the gunner's seat (`src/30_heli.js` `dgSay`).

## Chat commands (23 Dec 2026)

(26 Dec 2026, simulated: `test/chatans_hook.mjs`) `!class`, `!air` / `!pilot` answer on the HUD as before and also in chat (`chatAnswer`, `CONFIG.CHAT.ANSWER`): the first time a player asks on a map, when he asks again within
30 s, and while his HUD is off. At most one line per 3 s and player, none while 4 lines wait. A pilot seat he has not earned: "PILOT: CAPTURE A FLAG" first ("OR 18 PTS" where a server sells it), wherever he stands; "AT YOUR PAD"
only with an earned seat, "BUY AT YOUR PAD" with the points for one.

Everything else is not answered. "Key" = the same without chat.

| Word | Does | Key |
|---|---|---|
| `!help [page]` (`!commands`, `!cmds`, `!?`) | the command card; again while it is up: its next page | none |
| `!controls` (`!keys`) | the keys of the seat, gun or battery he is on | none |
| `!class [name]`, or the name alone (`!infantry`, `!rifleman`, `!sniper` is the kit, `!support`, `!medic` (`!corpsman`), and the old `!assault` `!rto` `!radio` ...) | the class list / a class | briefing room: MOUSE1 / MOUSE2, or a click on the menu |
| `!pilot` (`!air`) | the PILOT class when he has a seat | briefing room: MOUSE1 / MOUSE2 |
| `!rifle` `!galil` `!famas` `!mg` `!lmg` `!smg` `!mac10` `!mp5` `!sniper` `!scout` `!ssg` `!awp` `!ak` `!m4` `!m4s` ... | a kit | E at an arms rack |
| `!spawn a-e / base / heli / gunner` | the deploy point | briefing room: R, or a click |
| `!swap` | the next free seat in a helicopter / the next kit at a rack | rack: E; the seat: none |
| `!crate` (`!ammo`) | SUPPORT: the ammo crate; MEDIC: the health box | HOLD E |
| `!artillery` (`!arty`) | says to walk to a gun | E at a gun |
| `!armory [item]` | the armory (a server with WarfareMode); without one: NO ARMORY HERE | HOLD E at a rack |
| `!buy` `!req` `!upgrades` | the same, only while there is an armory, else no answer | HOLD E at a rack |
| `!looks` | the server's uniform shop | none |
| `!roles`, `!pos`, `!nohud` / `!hud` | pilots and guns; his position; the HUD off / on | none |

## Abilities: HOLD E (24 Dec 2026; simulated, not seen in CS2)

Playtest 10 (skink52): one key for the abilities on foot, and that key is E held down; F / look-at-weapon does nothing on foot any more (`KS_FOOT` does not even
read it). In a seat F keeps its meaning. `CONFIG.ABILITY` in `src/09_cfg_ability.js`, code in `src/34_ability.js`.

| Class | HOLD E | Rule |
|---|---|---|
| INFANTRY (`rifleman`) | fire mission where he looks (`missionAim`, 40_arty) | the token of 5 kills in one life. Only INFANTRY earns kills toward it and calls it (`msnStreak`, `callMission`). The guns stay everybody's |
| SUPPORT | ammunition crate (`crateKey`, 28_crate) | one alive, 45 s between two |
| MEDIC (`medic`, new) | health box (the same code, `c.kind` "health") | as the crate: +50 health (`HEALTHBOX.HEAL`) for a teammate short of 10 or more, once a man per 30 s, 12 men, 120 s |
| SNIPER | recon run over the point he looks at (`reconAim`, 36_recon) | the token of 3 kills as a SNIPER in one life (`reconStreak`, `RECON.STREAK`; 25 Dec), one run a side at a time, 25 s pause for the side after it |
| PILOT | none (his hold steals helicopters, 32_steal) | |

- **When a press counts** (`tickAbility`): a fresh press of E on foot, with nothing in reach that E uses (gun sight, repair, emplaced gun, helicopter, steal), and nothing in front of him
  that CS2's own use answers to (`usableAhead`: one trace of 96 u at the press). Then `HOLD` 0.6 s. A press that got him out of a seat or into something is spent until he lets go.
- **What he sees:** the bar `mv_hold` with the ability's name from 0.12 s on, then the ability's own toast. Not to be had: no bar, and at the end of the hold the reason ("AMMO CRATE IN 32 S",
  "FIRE MISSION: 2/5 KILLS", "RECON RUN: 2/3 KILLS", "PLANE REFUELLING: 12 S"). One toast "HOLD E  <NAME>" the first time he deploys in a class on this map (`abilityHint`); the fire mission and the recon run are told when earned.
- **At a rack and in the briefing room** (`tickTapHold`): E let go before 0.6 s = the next kit; HOLD E = the armory card where the server has one, else his ability. With the card open E is the next
  line and HOLD E buys or takes; it closes after 10 s without a key (`ABILITY.CARD`).
- **Bots** (`botAbility`, from `tickBot` every `BOT_EVERY` 2 s, so with no bots nothing runs): one in eight is a MEDIC, one in eight a SNIPER (`settleKit`). A bot MEDIC puts his box down when two men of
  his side (he counts) are under 60 health within 350 u. A bot SNIPER calls a run over his flag with 4 enemies in the circle, and only while a human of his side is alive: bots read no radar. Ammunition
  crates and fire missions stay the humans' and the gun crews'.

### Boxes that can be destroyed (25 Dec 2026; simulated, not seen in CS2)

`src/28_crate.js`, numbers `CONFIG.BOX_HIT`, `CRATE.HP` / `BOOM`, `HEALTHBOX.HP` in `src/09_cfg_ability.js`. Health box 100, ammunition crate 300.
- **What harms one:** the enemy's bullets (`OnBulletImpact`: the weapon's own damage at that distance; a round that reports going in and coming out counts once), HE grenades (`OnGrenadeThrow`, followed until the
  projectile is gone; 110 at the box, falling off like CS2's), emplaced and helicopter guns (`hitscan`), shells, rockets, missiles and a falling helicopter (`blast`). Not: knives, fire, flashbangs.
- **The owner's side does no harm to it**, whatever it fires. So nobody breaks his own by accident, or uses one as a bomb.
- **The ammunition crate explodes:** 50 health within 90 u, down to 0 at 280 u, armour does not help, nothing behind a wall. It hurts the enemies of the man who shot it and the shooter himself, not his side.
  The kill is his; it counts for his streaks unless a shell or a helicopter set the crate off (then it counts as theirs). For the server's statistics it is `other`.
- **No spawn wave dies of it:** inside its own side's base or spawn ring a crate only breaks; a man in his own ring takes nothing (`SANCT.SHIELD`), nor does one under deploy cover; a man is hurt by one crate in 3 s;
  crates never set each other off.
- The effect is a rocket's burst (`cfxBurst`), a box that only breaks throws dirt and the debris sound. `crategone` goes to the server as for every end of a crate; the 45 s between two run on.
- Cost: nothing without a box on the ground (`crates.length` is asked first everywhere). Stats: `cratesShot`, `crateBooms`, `crateBoomHits`.
- **Not known before CS2:** whether a bullet reports the spawned prop as `hitEntity` (the helicopters' props do), and whether the grenade's projectile is gone at once when it goes off.

### The period guns' names (`src/09_cfg_own_guns.js`, 25 Dec 2026)

`CONFIG.OWN_GUNS = { ON: true, RPD: true, BOLT: true, SMG: true }`, read while the script loads. ON: the US rifle is `weapon_sg556` "M14" in the FAMAS's place; `weapon_m4a1` "M16A1", `weapon_m4a1_silencer` "XM177E2", `weapon_m249` "M60",
`weapon_galilar` "TYPE 56", `weapon_glock` "TYPE 54". RPD: the PAVN machine gunner gets `weapon_negev` "RPD". Chat words !m14, !type56, !m16, !xm177, !m60, !rpd. The numbers are weapons.vdata's: `weapon_sg556` must have the
FAMAS's (and no scope), `weapon_negev` the M249's, before the switches go on. ON false: everything as in mv-2.1. Mock: `own=0`, `own=rpd`, `own=bolt`, `own=smg`.
BOLT: names only, no kit and no number changes: `weapon_ssg08` is "MOSIN PU", `weapon_awp` "M40", for both sides. Chat words !mosin, !m40 (`!armory m40`); !ssg08, !awp, !sniper stay. `tools/mv_weapons.py` reads the same switch for the models: after a change run it too and compile `weapons.vdata`.
SMG (mv-2.4): the MEDICs' guns. PAVN: `weapon_ump45` "THOMPSON" instead of `weapon_mac10`, with the MAC-10's numbers in weapons.vdata and its factor against helicopters; US: `weapon_mp5sd` "SWEDISH K", numbers unchanged. Chat words !thompson, !swedishk; !smg, !mac10, !mp5 stay. `tools/mv_weapons.py` reads this switch as well.

**The server's switch (mv-2.5; WarfareMode docs/CONTRACT.md section 21):** the plugin's line `g1.0` = CS2's own guns, `g1.1` = the map's. No line: our own. The first one decides for the whole map load, over rounds, a lost
plugin and a script reload; a different one later is only logged. `g1.0` does what ON false does: classes, names, chat words, helicopter damage (`ownGunsOff()` takes back every entry made through `ownSet`, so make new ones the same way and
copy none of these tables while the script loads). It comes with the answer to the first hello, before anybody deploys; nothing waits for it. Later in the first round, men on foot with one of our classes get CS2's gun at once,
men in a seat on the way out. After the first round it is too late: the next map load. **Only a dedicated server switches fully:** on a listen server the guns' look and numbers sit in the map's `weapons.vdata`, so FAMAS and MAC-10 would come back, but the other classes would keep our models.
Mock: `guns=0`, `guns=1`, `scenario=ownguns case=none|own|cs2|late|next`.

**A sniper rifle for each side (mv-2.6, `CONFIG.OWN_GUNS.SIDES` and `LOOK`):** start rifle `weapon_ssg08` = PAVN MOSIN PU, US MODEL 70; bought rifle `weapon_awp` = US M40, PAVN VZ. 54. One class, same numbers and hands. `give()` in
`src/20_players.js`, the only place that hands a gun out, puts the other model on in the same tick (`GiveNamedItem`, `SetModel`); on a gun held already it does nothing in first person. A gun on the ground keeps its model, whoever picks it up.
The model must be loaded: `looksTick()` asks CS2 (`Instance.Precache`), tries it on the hidden prop `mv_cache_1` every half second for 20 s after a round's start, and only then the look and the names of that side count; else both sides keep the class's gun and name.
Three things load it: a cache prop (`out/cache_models.json`, from the next map build), the entries `9170` / `9171` in weapons.vdata (nobody is handed them), and `Precache`. **Which of them works in CS2 was not seen.** `gunLabel()` names a kit or an unlock for a side.
`SIDES` is false until the models are here: `D:/work/monsoon_pt13/add_guns.sh snipers` brings them and sets it. After `g1.0` nothing is put on. AKM: `weapon_ak47`, name only; chat words !akm, !ak. Mock: `scenario=sides sides=1`, `sides=1`, `looks=0` (CS2 loads nothing).

### Recon run (`src/36_recon.js`)

What cs_script can do was looked up in the game's own `point_script.d.ts` and `csgo.fgd`: nothing sets or reads a player's "spotted" state, and `Glow` shows to everybody. But the radar has an entity of its
own, `radar_element` ("will display on the radar and map overview"; class `CSRadarPoint`: `SetIcon`, `SetColor`, `SetVisibleToTeam`); in every game mode since 22 Oct 2026 (Steam release notes).
So the run drives the real minimap:
- **25 Dec 2026, measured in CS2 (this comes before the lines below):** CS2 draws only ONE `radar_element` for a player, however many he may see; hidden from T and CT it is visible to both again (so a waiting mark
  is set visible to team 1, the spectators, alone); `Entities.Spawn` refuses the class (`bad classname`), so the map's 40 are needed. Now one red mark goes from enemy to enemy in the circle, one every 0.5 s, and the side
  reads how many are where. `mv_recon` (console, sv_cheats 1) calls a run over the enemy's largest group. Red dots on all of them at once: only a server plugin can (the players' own `spotted` state).
- 3.5 s after the call, for 20 s, every living enemy within 1,800 u (2D) of the point has a red mark on the radar of the caller's side only; marks follow every 0.5 s, appear and go as men walk in and out.
  A helicopter with men aboard has one. The marks are the map's 40 `mv_radar_<k>`; a map without them: `Entities.Spawn` (up to 32). Neither: the side reads numbers and places in its event lines.
- The enemies in the circle are told "ENEMY RECON PLANE". A marked man killed by another man of the side pays the caller `earn fo` / `ev spotter` (the fire mission's assist), at most 3 a run.
- The aircraft (`mv_recon_1` for T, `_2` for CT, with its engine `mv_recon_snd_<k>`): in from the caller's side, a left turn round the point at 1,700 u and 1,500 u/s, 600 u over everything under it, and out. Looks and
  sound only, nobody can shoot it. One Move a tick while it flies, one more every fourth for its sound.
- `ICON` (0 tower, 1 C4, 2 hostage) and `COLOR` (5 red) are numbers on purpose: importing an enum name CS2 lacks would stop the whole script.
- **Not known before CS2:** how the hostage icon looks in red at the radar's size, whether spectators see the marks, and whether a mark outside the radar's edge sticks to its rim.

Mock: `24 300 scenario=abilities humans=10`, with `plugin=1`, `recon=0` (a map without the new entities), `recon=0 nospawn=1`.

### Balance with the new classes (24 Dec 2026, simulated)

24 seeds each, mv-1.9 against this build on the same seeds and the same map data (`sim_balance.mjs 24 <n> set=both wounds=1`, humans 8 / 16 / 28). In brackets the 95 % range; `mixed` = with the test's humans.

| Players, set | T wins %, before | after | tickets T - CT before / after | deaths a round T / CT before | after | recon runs a round, enemies seen, assists | boxes a round, heals | fire missions a round |
|---|---|---|---|---|---|---|---|---|
| 12 bots (24) | 21 (9-40) | 21 (9-40) | -115 / -115 | 95 / 94 | 95 / 94 | 0.0, 0.0, 0.0 | 0.0, 0.0 | 0.0 / 0.0 |
| 12 mixed (24) | 21 (9-40) | 25 (12-45) | -122 / -94 | 109 / 101 | 115 / 107 | 12.8, 3.8, 14.2 | 0.0, 0.0 | 0.8 / 0.3 |
| 24 bots (24) | 4 (1-20) | 8 (2-26) | -108 / -124 | 307 / 282 | 303 / 280 | 0.0, 0.0, 0.0 | 8.6, 31.6 | 0.0 / 0.0 |
| 24 mixed (24) | 50 (31-69) | 54 (35-72) | -12 / +8 | 201 / 205 | 205 / 209 | 18.6, 4.3, 44.4 | 4.7, 13.5 | 0.6 / 0.6 |
| 40 bots (24) | 25 (12-45) | 29 (15-49) | -52 / -46 | 391 / 363 | 388 / 367 | 0.0, 0.0, 0.0 | 15.8, 77.6 | 0.0 / 0.0 |
| 40 mixed (24) | 42 (24-61) | 50 (31-69) | -32 / +8 | 372 / 369 | 364 / 372 | 36.7, 6.6, 171.1 | 21.0, 77.9 | 4.9 / 1.1 |

- No shift between the sides beyond the noise in any row, and the same number of deaths. What leans to CT in the bots' sets leant before.
- At 12 players the test's four human places for the new classes are taken by pilots and gunners, and the bots that would be MEDICS fly and gun: no health box in those rows.
- INFANTRY's fire missions get rare with 28 humans (4.9 -> 1.1 a round): fewer men earn them. To make them more frequent: `ARTY.STREAK.KILLS`.
- (25 Dec) with the recon run as a killstreak: 33 -> 1.2 runs a round at 32 players mixed, T wins 55 -> 43 %, tickets -4 -> -9 (+- 14), deaths the same (40 seeds each): noise. More often: `RECON.STREAK.KILLS`.
- ASSUMED, not measured: three hits to kill, a man on the radar dies 1.2 times as fast to humans (`reconedge`), SMGs 20 % faster than a rifle under 600 u and 30 % slower beyond, how the test's men use the abilities.

## The map's guest (26 Dec 2026, mv-2.9; simulated, not seen in CS2)

A map may house a guest with a script of his own (skink52: whoever knifes him dies). His script sees the knife and tells ours: `RunScriptInput guest_hurt` on `mv_script`, activator = the player's pawn, caller = the guest's own
prop_dynamic. A script input carries no value, so his targetname is the parameter: the feed reads "<player> hurt <Name>." (a targetname `guest:<words>`: other words). `src/37_guest.js`, `CONFIG.GUEST` (`ON: false`: the input does nothing).

- The man dies at once, on foot, in a seat or at a gun, through deploy cover too. No killer: no kill, no assist, no points, no streak, whoever hurt him before and whoever CS2 names.
- The first time a player and round costs no ticket, every further one the usual one. By name, so leaving and coming back does not make it free again; a script reload keeps it. Once a life.
- Nothing happens when the call does not come from a named prop_dynamic of the map (our own are all `mv_`), when the man is more than 300 u from it, dead or still in the briefing room. The console says why, five times at most.
- The kill comes in the same tick as the input: a guest's script may kill by itself whoever still lives a moment later (0.15 s), which costs a ticket and has no line. So in warm-up, prep and after the end he dies too, and no ticket is touched.
- Without a guest nothing calls: not one engine call more than before.
- Test: `test/guest_hook.mjs` (kill, second life, refusals, hurt by others before, seats, a bot, leaving, reload, everybody in one tick; `storm=1`: anybody at any moment beside churn or fuzz).

## Parachutes (23 Dec 2026; simulated, not seen in CS2)

For the RIDER seats and, since 26 Dec (playtest 14), the GUNNER; the pilot only with `CHUTE.PILOT` (off until skink52 decides). E in the air: under `BOARD_ALT` the door, under `ROPE_ALT` and slower than `ROPE_SPEED` the fast-rope, otherwise from `CHUTE.MIN_ALT` (200 u) up the
parachute; also out of a helicopter that is going down (a bot passenger does it by itself). A pilot is told "LAND FIRST: NO PILOT PARACHUTE".
The prompt under the crosshair says what E does up there (`seatPrompt`, 31_hull): "E  BAIL OUT (PARACHUTE)", "E  FAST-ROPE"; under way "W A S D  STEER". No "TOO HIGH" any more. Out of one that is going down he also jumps to the side (`HELI.OUT.PUSH`).
**The hull is solid** (`31_hull.js`, `HELI_MODELS.*.HULL` = boxes measured from the models' collision hulls; a new model needs new ones). Until mv-2.6 every way out in the air ended `ROPE_DROP` (60 u) under the seat,
40-55 u inside the hull, and the man stayed stuck in it (playtest 14, Mi-8 gunner). Now `underHull` goes down until he is clear; `doorSpot` on the ground takes another door when his own is walled in; and whoever is
found inside the hull within 3 s of leaving a seat is put out of it (`tickOut`, `stats.hullFreed`, one log line "out of the hull: ..."). An admin's noclip in a seat: the seat takes his legs back, the way out gives them again.
He falls free for `OPEN_DROP` u (the canopy must clear the hull), is braked to `FALL` and steers with W A S D in the direction he looks. No fall damage until he is down; bullets
and shells hurt him as anybody. On foot rules (out of bounds, the enemy's sanctuary, flags, prompts) start again when he is down: at the edge of the area on foot the wind
carries him back in. It ends on the ground, a roof, a rock, in the river, after `STUCK` s hung up on a ledge, with death, a disconnect, a side change, a deploy, a round's end and a
script reload. `leaveHeli` (30_heli) calls `chuteStart`, 90_main `thinkPlayer` calls `tickChute`, `think` calls `tickChutes` (one look at an empty list when nobody jumps).
**Map contract (optional):** `mv_chute_1..10` (`chute_canopy`, tools/p_chute.py) and `mv_chute_snd_1..10` (event `mv.chute_open`), placed by tools/mv_entities.py. Without them he comes down the same, with nothing to see.
Risk to look at in the game: the fall is one `Teleport({ velocity })` a tick, as the fast-rope: his own screen may tremble a little.

### The gunner's seat as a deploy point (26 Dec 2026; simulated)

`35_gunseat.js`, `CONFIG.GUNSEAT` (09_cfg_gunseat.js). Choice "GUNNER SEAT" in the briefing room (R or a click; `!spawn gunner`), humans only, while a helicopter of the side has a pilot (man or bot), a free gunner's seat, an engine and at least
`HELI.SMOKE_HP`, on the ground or in the air. The first who chooses it has it until his wave; a second is offered it only when there is a second seat. Taken meanwhile by a man on foot: "NO GUNNER SEAT: BASE". The pilot reads "GUNNER ON BOARD".
Limits: one per helicopter every `EVERY` 20 s, `SORTIE` 3 between two visits to its pad, one per man every `AGAIN` 45 s, and his choice is BASE again afterwards; every death costs its ticket. Cover `COVER` 3 s, over with his first shot; a crash is no cover.
"HELICOPTER" now means a rider's seat in a waiting one. The Apache has no riders (skink52, 26 Dec): `CONFIG.HELI.RIDERS = { apache: false }` (`09_cfg_gunseat.js`; `true`: its two wing seats again). So
the US side is not offered "HELICOPTER"; `!spawn heli` chooses the free gunner's seat or says "NO PASSENGER SEATS"; whoever presses E beside a full helicopter reads "NO FREE SEAT". Test: `bail_hook.mjs case=rides`.

### Points on the screen (26 Dec 2026; simulated)

`73_points.js`, `CONFIG.POINTS`. On a server that keeps round points: SCORE in the scoreboard (TAB) = the points he has to spend, by `GetScore` / `AddScore` of the difference, at most once a second a man (`TAB: "own"` = CS2's own). CS2 adds its own points
for kills to the same number: overwritten within a second. Bots, and every server without points, keep CS2's score. "12 PTS  +2 KILL" in the class tag for 2.5 s when points come in (a toast in a seat); the class card's title says "YOU HAVE 12 PTS"; the PILOT line
"18 PTS OR CAP A FLAG" with the live price, "CAP A FLAG" without an armory. Nothing new in the plugin protocol: the plugin knows the points itself.

Mock for all three: `node test/mock.mjs 24 600 humans=16 scenario=fuzz fuzz=none river=1 hook=test/bail_hook.mjs` (case=exits|noclip|net|pilot|gunseat|abuse|points; points again with `plugin=1`). It has solid hulls: a man put into one can't move.

## CONFIG guide

| Section | What to tune |
|---|---|
| `LOBBY_*`, `ROLES` | briefing time; `ROLES.ARTY_CREW` (overhaul 4: the old role draw is gone; humans are infantry, a PILOT is a class) |
| `KITS`, `PISTOL`, `AT`, `AT_TEAM`, `BULLET_VS_HELI` | weapon classes per team, kit limits (`share`, `per`, `unlock`), the AT rocket (`AT_TEAM[3]`: the US M79's speed, gravity, blast, reload), rifle damage to helicopters |
| `REQ`, `UNLOCKS`, `UNLOCK_ORDER`, `UNLOCK_ALIAS` | the assist rule, the earned PILOT seat's grace; the upgrades (kit, class or single grenade). No amount and no price: those are the plugin's |
| `UNIFORMS*` | models per team; only applied when an `mv_cache_N` prop holds that model. Overhaul 2: the fallback of `CONFIG.SKINS` (see "Overhaul 2") |
| `AID`, `PILOT_PISTOL`, `SKIN_*`, `MOUNT.BASE_FALLOFF`, `MOUNT.FLAG_TIE` (`05_cfg_game2.js`) | overhaul 2: aid stations (cooldown, capture gift, pilots, bots' heal, reach), the pilots' side arm per side, which skin list a class wears, base guns' damage on men by range, flag guns (see "Overhaul 2") |
| `CONQUEST` | tickets, bleed, capture time, round length, round-end fallbacks; `POSES`, `POSE_RATE`, `POSE_ANIM` / `POSE_IDLE`: the flag on its pole |
| `CHAT`, `HUDRUN` | chat pacing, legacy chat (`CAPTURES`, `HELP`); HUD readiness and back-off after a failed call (PT9: `READY` 2 s, was 4) |
| `ROUNDCFG` (PT9 1a) | cvars read back and set again (`ENFORCE`: mp_freezetime 0, mp_team_intro_time 0 and, since mv-2.11, respawning, round time, buy time, free armour, dropped guns, solid mates; all on Valve's Workshop read list; `BOOL`: read with `GetConvarBoolean`; one wrong value sends all of `CVARS` once more; `TIMELIMIT`: exactly CS2's own 5 minutes become 45) at OnActivate, every `CHECK_EVERY` s for `CHECK_FOR` s after it, at each round start and for `ROUND_FOR` s after; `END_WARMUP`: a warmup still on 1 s after OnActivate is ended (`GameRules.EndWarmup`) |
| `HUD_COPIES`, `HUD_PACK_BUDGET` (PT9 / perf B2) | layout copies the script looks for (mv_hud, mv_hud_2 .. mv_hud_N; a player uses slot % copies found); the packed-size estimate a copy is logged at |
| `FXGATE` (PT9 / perf B4) | the waterfall spray / river fog emitters (name prefixes) stopped beyond `RADIUS` of every living human, started inside `RADIUS - HYST`; `EVERY` s, `PER_TICK` inputs |
| `GAME` (`03_cfg_game.js`) | overhaul 1: `PREP_SECONDS` / `PREP_FIRST`, announcement times, `LAST_TICKETS`, `FINAL_WARN`; `FLAGS` (per-flag `time`; empty since the majority rule of 23 Dec), `DEFEND_*`; `WAVE`; `CLASSES` / `CLASS_ORDER` / `RTO_ONLY_ARTY` / `BOT_RTO`; `STINGS`; `MOUNT_GEOM` (per kind `standBack`, `camBack`, `camUp`, `hide`; `LAYOUT.models.<kind>.stand_back / cam_back / cam_up / hide` override it), `MOUNT_FOLLOW`, `MOUNT_SIGHT_EVERY` |
| `HELI` | flight feel (collective, pedals, cyclic `ACCEL`, tilt), landing limits, collision, crash, pad service, boarding and rope limits, camera, rockets; `ABANDON` (an empty helicopter left in the field is fetched to its pad after this long), `FETCH` (3 s: the same when its own pilot is alive, on foot and back on his pad: review 2) |
| `HELI_MODELS`, `HELI_KINDS`, `WRECK_YAW` | per model: nose yaw, rotor size, seat / exit / pod / gun offsets, gun cone and damage; which model sits on which pad. These are **defaults**: `LAYOUT.models` (written into `out/layout.json` by `tools/mv_models.py` from the models the map was built with; the Apache block comes from `out/apache.json`) overwrites nose yaw, rotor radius, hub / tail hub, seats, exits, pods and the gun's muzzle / camera / cone in `heliModel()`, the pad list in `heliKind()` and the hulk's yaw in `wreckYaw()`. To change a seat or a hub, edit `mv_models.py`, re-run `make_map.py` (or `python -c "import layout; layout.export('../out/layout.json')"` in `tools/`) and rebuild the script. Damage, rate of fire and heat stay in CONFIG. Without a `models` block the old `LAYOUT.apache` / `HUDDATA.apache` route still works |
| gun pivots | `40_arty.js` measures each tube's trunnion from the `mv_tube_*` prop's place on its carriage (fallback `LAYOUT.models.howitzer / rocket .trunnion`); `50_mounted.js` takes the pintle from the `mv_mount_N` origin and the muzzle distance from `LAYOUT.models.<kind>.muzzle` (fallback `MOUNT.MUZZLE`) |
| `ARTY`, `BOARD` | shells, spread, flight time, laying speed, counter-battery, missions, board size; overhaul 4: `GUNS` (T 3, CT 2), `AUTO_LOAD` (s per round while manned), `SEAT_OFF` (sight seat fallback per side = `tools/mv_entities.py` `GUNSEAT_OFF`), `BEEHIVE.AUTO`; `AI.CREW_RAIL` (rockets a bot crew waits for); 21 Dec: `MISSION.TIME` 20 (was 45) and `STREAK` (the fire mission killstreak: `KILLS` 5, `MAX` 1, `BOTS` false, `WARN` 2, `ROUNDS` T 2 / CT 3 per gun, `GAP` 0.8, `GUN_STAGGER` 0.25, `MARK_AFTER` 2, `INCOMING_RADIUS` 700, `NO_COUNT` sources; `ON: false` = every player mission a free crew mark as before). Code: 40_arty.js `msnStreak` (from OnPlayerKill), `callMission` (takes the token, queues `streakOrders`), `tickStreak` / `fireStreakRound` (in `tickMissions`), `queueShell` / `gunReport` (shared with `fireRound`), `parkMark` / `parkMarkers`; the ring parks at `m.markUntil` = last impact + MARK_AFTER, the record stays to `m.until` |
| `MOUNT` | emplaced gun kinds, cone, heat; `SOUND_EVERY` (1: a report per round) |
| `POOL` | pool sizes: must match the map |
| `BOT_KITS`, `AI` | bots carry MG and AT launcher or not. The script adds no bots (skink52, 23 Dec). It takes back those of CS2's own mode config, once at map start (`tickBotCfg`: `bot_quota 0` when `bot_quota_mode` is `fill` / `competitive`, or `normal` with exactly 10; can't be read: hands off). It looks as a round starts, and until its battle begins, whether there are any (`game.ai`), and gives them roles for that round; who joins a round that began without bots is a plain soldier until the next. `MIN_HUMANS_FOR_ROLES`, how many AI pilots / gunners / crews, their reaction times and spread, leash times; `PAD_HOLD` and `REARM_GO` (an AI pilot lifts off from its pad once repaired with this share of its rockets back, after at least `PAD_HOLD` s; the rotor keeps turning on the pad) |
| `AI.PLAN` | where infantry bots deploy (review 3, `teamPlan` in `85_ai.js`): per side a weight per flag, refreshed every `EVERY` s. Own flag under attack `DEFEND` x (1 + capture progress); own quiet flag `GARRISON`; neutral / enemy flag `NEUTRAL` / `ATTACK` x exp(-distance from the side's nearest deploy point / `REACH`), x `PUSH` for the enemy flag nearest the side's front (`BLEED_PUSH` while the side is being bled), never under `FLOOR`; x pace = (our run / the enemy's run to it)^`PACE`, clamped to `PACE_MIN`..`PACE_MAX` (the side that reinforces a flag more slowly sends more men to it); x (1 + `HUB` x centrality^`HUB_EXP`). A deploying bot is sent to the flag the plan is shortest of (weight share x bots - bots already sent there) and deploys at that flag if it holds it, else at its held flag nearest it, else the base. A held flag with enemies within `SAFE` u (more than `SAFE_FRIEND` x our men there) is not a bot deploy point; `SAFE_BLED` is that radius while the side is being bled, `SAFE_CROWD` while the side has enough humans that the AI roles are off (there the bots reinforce the humans' fight). AI pilots patrol by the same weights, and stay away from flags inside the arc of an enemy-manned emplaced gun (`AI.MOUNT_AVOID`); an AI pilot whose helicopter is lost takes a free one standing on its pad. AI gunners pick the emplaced gun whose arc covers a flag |
| `SPAWN_PROTECT`, `BASE_RADIUS`, `AFK`, `FEED` | deploy cover (ends with the first shot; PLAN_SPAWN: used only with `SPAWNSAFE.ON` or `SPAWNSAFE.COVER.ON` false); where a role change is immediate; AFK time; event-feed lines |
| `SPAWNSAFE` (`08_cfg_spawn.js`) | PLAN_SPAWN, 22 Dec: `BASE` (base zone discs, r 1150), `SANCT` (sanctuary R T 230 / CT 270, `WARN` 6 s, `RESET` 20 s, `SHIELD` shells / rockets / heli weapons), `COVER` (BASE 8, PILOT 8, FLAG 3 s), `FALLOFF` (1800 -> 3000 u, x 0.25), `NO_REWARD` (`DIST` 2500, `SRC` rifle / mg, `NO_TICKET` off), `ARTY_KEEP` 700, `AA` and `FIELD` (off). `ON` false = all of it off (see "Safe spawns and base camping") |
| `PILOT_SWITCH` | (21 Dec) `PAD_RADIUS` 700, `PAD_Z` 300, `COMBAT` 4: the PILOT class (!pilot, !air, !class pilot, the armory seat) is taken only dead / in the briefing room, or alive within PAD_RADIUS (2D) and PAD_Z of an own pad and not hurt or shooting for COMBAT s nor in a helicopter in the air (`pilotGate`, `nearOwnPad` in 20_players.js; `requestRole`'s third argument `bought` = a purchase that passed it); elsewhere refused, nothing charged |
| `CVARS` | server settings sent on activate (all on Valve's Workshop command allow list, checked against pak01 on 12 Nov 2026) |
| `BOT_PATH_FREE` | off. On: `bot_path_require_reachable_goal 0` at map start (more bots walk, but single paths cost 30 to 45 ms in CS2; not on the allow list, so local tests only) |

Departures from DESIGN, on purpose (reconsidered in review pass 1 with `test/sim_balance.mjs`, docs/REVIEW_SCRIPT_1.md):
cyclic `ACCEL` 0.7 (design 0.45: at 0.45 the median airframe life fell from 63 to 41 s in bot matches and more helicopters were
lost); rockets re-arm progressively over `REARM_TIME` (per model); a flag flips straight to the capturing team
(`CONQUEST.NEUTRAL_FIRST` true = via neutral: it made the side that wins the race to B hold it longer, T 90 % in bot matches);
nobody aboard a helicopter takes pawn damage (the airframe does: riders cannot be picked off a hull the script can't trace
into); the pilot can only leave when landed; the Apache pilot fires the chin gun (MOUSE2) only while nobody is in the gunner seat, and
the Hip slick's pilot has a fixed nose gun (playtest 1: "helicopters need weapons"); the Hip slick has one door
gunner (CONTRACT); tickets 500 and bleed 1 per 6 s per flag over 2 (DESIGN 400 / 3 s: 8 min rounds); the Mi-8s are tougher than the
Apache (170 / 160 / 100) because they carry the riders and land at flags; a flag with an enemy in its circle is not a deploy
point; the AT rocket does 45 to a helicopter (DESIGN 60).

## Overhaul 2 (game track, 16 Dec 2026)

Playtest feedback items 2 (pilot role), 4, 5, 6, 7, 9 and the balance finding F13 of overhaul 1. Simulated only.

- **Skins** (`applySkin(p)` in `20_players.js`). `CONFIG.SKINS[team][LIST]` (`06_cfg_skins.js`, skins track), LIST = `RIFLEMAN`,
  `ASSAULT`, `SUPPORT`, `SNIPER`, `RTO`, `PILOT` (`CONFIG.SKIN_KEY` maps the classes; AT and the artillery crews wear `AT` / `ARTILLERY`
  if the skins file has them, else RIFLEMAN). `PILOT` = role `air` (walking to the pad, seated, bailed out, until he deploys as anything
  else) or anyone in a pilot seat; the contract said "seated as pilot", but a seated pawn is shrunk out of sight, so only the role shows
  the skin anyone sees. A model is used only when the map has it: a cache prop `mv_cache_1..64` holds it, or `LAYOUT.precache` /
  `LAYOUT.skins` (any nesting of `.vmdl` strings) lists it. An empty or unusable list falls back on `CONFIG.UNIFORMS`, then the agent.
  Checked every `SKIN_EVERY` (8) ticks per player as a string compare; `SetModel` only when the wanted model changes (death resets it:
  `UNIFORM_DELAY` after the reset). The only other look is one worn from the server's shop (22 Dec; `!uniform` is gone). The model of a slot: `list[slot % list.length]`.
- **Pilots' gun, since mv-2.12**: the MEDIC's submachine gun (`KITS.pilot` reads `KITS.smg`) and no pistol; where a server refuses it he gets the side's pistol. Before that: role `air` got `PILOT_PISTOL` (CT `weapon_fiveseven`, T `weapon_tec9`) instead of the era pistol, at every
  issue (`equip`): the deploy, and after leaving the seat. If the class is refused, the era pistol.
- **Aid stations** (`60_conquest.js`: `loadAid`, `tickAid`, `giveAid`, `aidConfirm`, `aidSettle`, `botAid`). One per flag, at `LAYOUT.aid[letter].pos`
  (world-geo exports the `mv_aid_<letter>` props), else at the flag's arms rack. The side holding the flag picks a `weapon_healthshot` up by
  walking within 80 u (no key: the contract said E or F, but the fallback spot is the arms rack, whose E is the kits and F the armory),
  once every 60 s per player (not a second one while he carries one). Overhaul 4: everyone deploys with one (`AID.DEPLOY`); the capture
  gift is gone (`AID.CAPTURE` false). A give is announced ("+ MEDI-SHOT", cooldown, stats) only once `FindWeapon` sees the item; if not
  at once, `aidSettle` looks again after `AID.VERIFY` s, gives once more, and drops it silently (`stats.aidLost`) if it never appears. The medi-shot rides through seats like the grenades (`NADES`). Bots: a bot
  under 60 health in a circle his side holds is healed 50 there, on the same 60 s cooldown. The prompt "MEDI-SHOT n S" shows the cooldown only at
  the crate, to a player without one; a one-time hint ("FLAG CRATES REFILL YOUR MEDI-SHOT") follows the first use. A new round makes every station ready again.
- **Class popup**: `!class` (no name: every class with count / limit; a name: that class's card) and the briefing picker (MOUSE1 / 2)
  call `uiClass` -> the hud track's `classPopup(p, title, lines, footer, secs)` (bottom centre); without it, `helpPopup`, then the
  info card. The long class toasts (cut off) are gone. The list has 6 lines (6 classes); the fallback shows 5.
- **Bomb sites**: the script never referenced them (no `func_bomb_target` / `bombsite` name anywhere in `src/`); `mp_give_player_c4 0`
  stays. Removing the entities is world-geo's.
- **Emplaced guns and the balance (F13)**: see "Overhaul 2 balance" below. `MOUNT.FLAG_TIE` 1200: a gun either side can take that stands
  at a flag belongs to that flag (only its holder mans it, either side while it is neutral; the gunner lets go when the enemy takes it;
  the prompt says "hold B BRIDGE to man it").
  `MOUNT.BASE_FALLOFF`: a base gun's damage on men falls from full at 1,800 u to 25 % at 3,000 u (helicopters always full).

### Overhaul 2 balance (F13 of overhaul 1)

**What sim_balance measures (overhaul 5 review, 18 Dec 2026).** `test/sim_balance.mjs` runs the script on the mock's stand-in
world: entity positions come from `out/entities.json` (`out/layout.json` before a generate), but there is no map geometry, so the
walls, the moat, the B court and temple D's galleries do not block or slow anyone in it. A change of the map shows up in it only
through entity and layout data (flag positions, spawns, flag D's capture box). Judge the map's effect on balance in a playtest.

`node test/sim_balance.mjs 40 32 set=mixed` (seeds 101 + 7i unless noted; 1 seed = 2.5 points, seed sets differ by about 3). "Game
only" = this track's files on the overhaul-1 tree (the other tracks' work left out); "full tree" = every track's work as it stood at
16:30 on 16 Dec (heli track: one helicopter a side, both armed; still in progress, its missing sound emitters flag every match).

| Run | T win rate | T : CT | T / CT deaths to emplaced guns a round | T / CT deaths to helicopter rockets |
|---|---|---|---|---|
| Overhaul 1 (HEAD a249975c) | 23 % | 9 : 31 | 28 / 6 | 19 / 8 |
| Other tracks only (no game-track change) | 25 % | 10 : 30 | | |
| Game only, before the flag guns (aid, skins, pistols, base-gun falloff) | 25 % | 10 : 30 | 28 / 1 | 18 / 9 |
| Game only: + flag guns (`FLAG_TIE`) | 33 % | 13 : 27 | 18 / 1 | 18 / 9 |
| Full tree (game + heli + hud as they stood) | 30 % | 12 : 28 | 15 / 1 | 8 / 11 |
| Game only + the two mirrored flag guns (world-geo request) | 40 % | 16 : 24 | 13 / 10 | 18 / 9 |
| the same, second seed set (`seed0=1001`) | 45 % | 18 : 22 | 11 / 12 | 18 / 11 |
| **Full tree + the two mirrored flag guns** | **45 %** | 18 : 22 | 9 / 3 | 10 / 11 |
| Bots set, game only (was 57 % / 55 %) | 55 % | 22 : 18 | 4 / 0 | |

What it showed:
- The emplaced-gun gap was not the firebase: a debug count of shots per gun (one seed) put all 1,431 mount rounds and 60 T deaths on
  **mv_mount_8, the bridge M2**, a gun either side could take, standing on the CT (south) bank. The other free gun, the temple DShK,
  stands at D, on the CT half too. T's half of the valley has no free gun. Tying a free gun to its flag (`FLAG_TIE`) took 10 T deaths
  a round off it and 8 points onto T; the base-gun falloff measured nothing in the sim (its humans pick the bridge gun) and stays as a
  guard for real players on the firebase hill, who can see D and E from 2,700-3,000 u.
- The helicopter-rocket gap (T 19, CT 8) was the three CT Apaches against one armed Mi-8: the heli track's one-a-side, both-armed change
  closes it (10 / 11 in the full tree).
- What is left is the map: T loses about 15 men a round to emplaced guns and CT none, because every free gun is on CT's half. Mirroring
  the two through the valley's centre (the map is point-symmetric between the bases) gives T a DShK at A and an M2 on the north bank of
  B: 40-45 % on both seed sets, the emplaced-gun deaths even. That is a world-geo change (requested), not a script number.
- The bots set stays at 55 %.

**Fix pass (16 Dec, review of overhaul 2): the bots-only set at 65-68 % T.** The reviewer blamed the late additions (mv_mount_9, `FLAG_TIE`,
`botAid`). Each was switched off alone, 40 seeds each (`node test/sim_balance.mjs 40 32 set=bots ...`, logs `out/logs/fix_bal_*.log`):

| Run (bots set, 40 seeds) | T win rate |
|---|---|
| as shipped (integration) | 68 % (27 : 13) |
| `cfg.AID.BOT_HEAL=0` (no bot heal) | 73 % |
| `cfg.MOUNT.SKIP=[9]` (no DShK at A; new lever, `50_mounted.loadMounts`) | 65 % |
| `cfg.MOUNT.FLAG_TIE=0` | 65 % |
| **`cfg.HELI.PER_SIDE=3 cfg.HELI.RESPAWN=45` (three helicopters a side, as overhaul 1)** | **53 %** |
| Apache 140 hp + 24 rockets | 63 % |
| CT respawn 35 s (`cfg.HELI.RESPAWN_TEAM={"3":35}`; new lever, default off) | 68 % |

None of the three suspects moves it (one seed set is about 7 points of noise). The **one-a-side rule** (playtest point 2) does: with one
airframe and a 60 s respawn the single AI pilot is grounded for about a third of each round (balance report "no AI pilot 33 %"), and the
CT side, whose bots lean on the helicopter for D and E, loses more by it. The two retunes tried did not bring it back. It is left as is:
the mixed set, the closest to a real server, is in band (53 %), and the rule is skink52's. Playtest 4 decides; the next levers are the
Apache's numbers against the Mi-8TV's (100 hp / 12 rockets against 160 hp / 40) and `RESPAWN_TEAM`.
**Superseded by "Fix pass 2 balance" below:** on 80 seeds of a second seed set three helicopters a side gives 64 %, not 53 %; the
one-a-side rule is not the cause.

### Fix pass 2 balance (17 Dec 2026): the AI Apache, the stranded heli gunner

Simulated only (`test/sim_balance.mjs`, bots set unless noted). 40 seeds move the win rate by about 8 points by chance, so every
decision below was taken on 80 seeds, and on the new **ticket difference** line (T - CT at the round's end, mean +- standard error),
which is steadier. Seed set 1 = `seed0=101` (the default), set 2 = `seed0=1001`, set 3 = `seed0=2001`. The per-side diagnostics
("AI pilot time by state" split by side, helicopter losses by AI state, infantry head-count) came from a scratch copy of the mock run
with `mock=_run_diag_mock.mjs` (copy it back from `out/scratch_balance/diag_mock.mjs`, outside git); match results were kept with `raw=<file>`. Logs: `out/logs/bt_*.log`, `fix2_bal_*.log`.

| Run (80 seeds unless noted) | set | T win | T - CT tickets |
|---|---|---|---|
| as shipped (mv-0.9) | 1 / 2 | 69 % / 65 % | 62 +- 15 / 63 +- 16 |
| no AI pilots (`cfg.AI.PILOTS=0`) | 2 / 3 | 57 % / 59 % | 22 +- 17 / 24 +- 16 |
| three helicopters a side (`PER_SIDE=3 RESPAWN=45`) | 2 | 64 % | 39 +- 18 |
| AI pilot on T only (`cfg.AI.PILOTS_TEAM={"3":0}`, new test lever) | 2 | 56 % | 14 +- 19 |
| AI pilot on CT only (`PILOTS_TEAM={"2":0}`) | 2 | 69 % | 62 +- 13 |
| T only, passive (no strafes, no heli gunner) | 2 | 39 % | -42 +- 17 |
| CT only, passive | 2 | 75 % | 74 +- 14 |
| Apache 160 hp / Apache 40 rockets + 30 s re-arm / Apache AI RTB at 25 hp | 1 | 69 / 69 / 61 % | 54 / 55 / 45 |
| stand-off rocket runs + overwatch orbit, both sides / Apache only | 1 | 75 % / 75 % | 71 / 80 |
| plan `HUB` 1, 2, 4 / `PACE` 0, 1 / `PACE_MAX` 1 | 2 | 71, 71, 71 / 69, 70 / 69 % | 64-74 / 71, 64 / 61 |
| wave `HOLD_BONUS` 0 / + 2 s catch-up for the bled side / + 4 s | 2 | 66 / 68 / 56 % | 44 / 65 / 26 |
| AI pilot fires its own gun, both airframes | 2 | 79 % | 93 +- 14 |
| no AI heli gunner (both) / and `GUNNERS` 1 | 2 | 71 % / 63 % | 58 / 57 |
| **AI Apache flown alone, chin gun by the pilot, its gunner slot back to the infantry (shipped)** | 1 / 2 | **56 % / 61 %** | **16 +- 15 / 23 +- 16** |
| the same + 2 s catch-up wave | 1 / 2 | 55 % / 59 % | 30 / 36 |

What it showed:
- **The one-a-side rule is not the cause** (three a side: 64 %); the overhaul-2 ablation (53 %) was a 40-seed draw.
- **An AI helicopter costs its side bots on the ground, and the ground fight punishes that hard.** The stand-in infantry fight is a
  square law: a passive AI helicopter (it flies, it is shot down, it kills nobody) costs its own side about 18 points (T only: 39 %;
  CT only: 75 %; neither: 57-59 %) for about 0.8 of a bot fewer on the ground on average (pilot plus door / chin gunner, less the time
  the pilot is on foot while the airframe respawns). The AI Mi-8TV (160 hp, 40 rockets, door gunner) earns that back (T only, flying:
  56 %, the same as no pilots). The AI Apache (100 hp, 12 rockets, chin gunner) earns a third of it (CT only, flying: 69 %).
- Survival alone is not it. Losses happen almost all on the way home (state `rtb`, hurt under 50 hp). A stand-off and overwatch
  doctrine doubled the airframe life, but helped the Mi-8TV more (75 %). Neither 160 hp nor 40 rockets on the Apache alone moved it.
  The plan levers (`HUB`, `PACE`) do not move it either: the round follows whoever holds B (correlation 0.97 with the ticket
  difference), and B is 500 u nearer T's front flag than CT's.
- **The change (behaviour, not a number, AI only):** `CONFIG.HELI_MODELS.apache.AI = { HELI_GUNNER: false, PILOT_GUN: true }`
  (04_cfg_heli2.js; `aiK` in 85_ai reads per-airframe AI keys). A bot pilot flies the Apache alone and fires the chin gun himself
  (`pilotGun`: the chin gun is the pilot's while the gunner seat is empty; same target choice, reaction, bursts and spread as an AI
  gunner). `CONFIG.AI.GUNNERS` counts a helicopter gun seat, so the side's gunner budget drops by that one slot and the bot stays in
  the infantry. The AI Mi-8TV keeps its door gunner and does not use its 7° nose gun (with it the AI Mi-8TV is the stronger
  again: 79 %). A human who takes the Apache's gunner seat stops the AI pilot's chin gun (`pilotGun` returns null).
- **Bug fixed (the "bot waits at the base" item).** The pilot director was already clean: the longest spell of an AI pilot holding a
  dead airframe is about 3 s a round, the crash itself. The AI **gunner** was not: a bot whose helicopter had been shot down stayed a
  heli gunner and stood at the base through the 60 s respawn, a third of his gunner time. He is now let go at once (back to the
  infantry or a free gun). A seat that cannot be offered yet (airframe down, or on its pad with no pilot) is kept out of the
  emplaced-gun count, so a gunner boards again when it is back (gunner aboard 10-11 % → 11-12 % of the side's time, idle 5-6 % → 0).
  On its own this does not move the balance (65 %).
- **Not adopted** (tried and removed, no effect within noise): a quicker RTB, staying out on the gun when out of rockets,
  stand-off / overwatch, the catch-up wave. Kept as test levers: `AI.PILOTS_TEAM` (per-side pilot count) and the `aiK` keys.
- **Final (real mock, default command `node test/sim_balance.mjs 40 32`):** bots **50 %** (20 : 20, tickets 3 +- 22), mixed
  **53 %** (21 : 19, unchanged to the last digit: the mixed set has no AI roles). Pooled over every bots run of the final code
  (220 rounds) T wins **56 %**. What is left is the ground at B (no AI pilots at all: 57-59 %, and 55-57 % before overhaul 2). That
  takes a world change: B or the deploy points at C and E (a request, outside this track).

**Fix pass: other game-side changes.**
- (The agent model kept for `!uniform`, `p.stockModel`, was fixed here; both are gone since 22 Dec.)
- `drawAid(p, pawn)` sends `aidState(p, -1)` (pill hidden) while the player carries a medi-shot or his side holds no flag with a station.
- `classCard` passes `CONFIG.HUDCFG.CLS.LINES` (6) lines: ASSAULT with a note kept its limit line cut before.
- `pilotKit` swaps the era pistol for the pilot pistol only when the pilot pistol is really held (a refused class keeps the era pistol).
- Missiles and engine sounds: docs/HELI_SIM.md "Missiles" and "Sound" (fix pass rows).

## Tests

```
node tools/build_script.mjs
node test/mock.mjs 32 600      # 22 humans in every role + 10 infantry bots, every set piece, coverage table (a feature at 0 fails)
node test/mock.mjs 4 600       # 4 humans, bots by the server's bot_quota: AI pilot / gunner / crew must act and yield seats
node test/mock.mjs 64 600 humans=32                       # full server: 32 humans + 32 bots
node test/mock.mjs 32 300 scenario=churn|edge|reload
node test/mock.mjs 32 450 scenario=restart                  # (overhaul 1: prep, waves and the 14 s end make a round longer: 450 s for 4 rounds)
node test/mock.mjs 32 300 scenario=edge piece="shot down"  # one bug class alone (piece= matches set-piece names)
node test/mock.mjs 32 450 scenario=review2 humans=4         # review pass 2's bug classes (docs/REVIEW_SCRIPT_2.md)
node test/mock.mjs 32 450 scenario=review3 humans=4         # review pass 3's fixes (REVIEW_SCRIPT_2.md "Round 3")
node test/mock.mjs 12 240 scenario=pt1 humans=4             # playtest 1 (docs/FIX_PT1_S.md); add script=out/pt1/before_pt1.js: 11 failures
node test/mock.mjs 14 300 scenario=weapons humans=6         # batch G + overhaul 6 S2 (docs/WEAPONS.md): first no plugin (starting kits, no points, card or prompt, one line for every armory word), then the server's points, armory, AWP / rifle (M4A4 or M4A1-S) / pilot seat, rejoin, keep time, kept / cleared, launchers; bots buy nothing
node test/mock.mjs 32 450 scenario=review3 humans=4 script=out/review3/before_review3.js   # the same against the build before (PC only: out/review3 is not in the repository; so are the before_* builds above)
node test/mock.mjs 12 240 scenario=pt1 humans=4 cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true cfg.GAME.STINGS=false   # overhaul 1: pt1 with the legacy chat
node test/mock.mjs 32 200 scenario=overhaul1 humans=20       # overhaul 1 (docs/OVERHAUL_1.md): round phases, waves, DoD capture rules, !help popup, HUD budget, emplaced gun, door gunner, autorotation, end screen
node test/mock.mjs 32 300 scenario=arty4 humans=20          # overhaul 4 track A: the guns (below)
node test/mock.mjs 32 420 scenario=overhaul2 humans=20      # overhaul 2 (docs/OVERHAUL_2.md): one helicopter a side + respawn, missiles (lock, homing, command guidance, re-arm), Mi-8TV MOUSE2 gun, pilot pistols / medi-shot, aid stations, class skins, !class popup with no chat
node test/mock.mjs 14 200 scenario=server humans=6          # overhaul 6 S1: the plugin bridge with the stand-in plugin (mailmode=spawn|rename|none)
node test/mock.mjs 14 420 scenario=nades humans=6           # mv-1.8: single grenades: card, field, every seat, each refusal, briefing room, death, rejoin, plugin / script reload, other side (dead, and alive from a seat), a grenade that shows a tick late, new round
node test/mock.mjs 14 480 scenario=armory humans=6          # mv-1.6: the armory and the looks are the server's or nobody's: no plugin, it comes, buys, its economy goes, it is lost with a card open and a buy under way, reloaded, back with an empty ledger; the earned seat through all of it; a crate on its way
node test/mock.mjs 14 480 scenario=review4 humans=6         # mv-1.6, its hostile review: what no other piece would have noticed (the earned seat, late answers, the HUD off, a plugin without features or before 1.2)
node test/mock.mjs 32 300 scenario=chaos plugin=1           # mv-1.6: random play on the bridge, also `16 300`, `64 300 humans=48` (below)
node test/mock.mjs 20 300 scenario=classes humans=12        # overhaul 6 S3: the classes + the card, the PILOT earned / lost, the ammo crate, stealing
node test/mock.mjs 20 300 scenario=classes humans=12 plugin=1   # the same with the server's prices, a bought seat, points for a refill
MOCK_NOSPAWN=1 node test/mock.mjs 20 300 scenario=classes humans=12 piece=crate   # the crate with no prop to be had
node test/mock.mjs 32 600 plugin=1                          # any run in server mode (the stand-in plugin WarfareMode 1.3.0 answers); the humans buy. plugin=1.2: the one before, no grenades
node test/mock.mjs 32 600 plugin=old                        # the old MonsoonMode: no prices, no shop, no event line; the armory stays closed. plugin=1.1: WarfareMode 1.1, no map items, the armory closed too
node test/mock.mjs 14 260 scenario=shop humans=6            # the server's shop (29_shop.js): lines, purchase alive / dead, refusals, late answer, side change, pack item, one for every class (at a gun, in both kinds of helicopter seat), 10 / 19 / 46 items, plugin reloaded / lost
node test/mock.mjs 14 380 scenario=events humans=8          # the events for the server's credits: each from its real place, once; none from bots, for refused rewards, after the round, without the feature
node test/mock.mjs 64 300 humans=40 plugin=1 shopown=1      # a full server where every human wears a shop uniform
node test/mock.mjs 20 240 scenario=pt9 humans=12            # PT9 (J4): mode cfg after load (modecfg=1), a late freeze + the pick window, the clickable class menu (capture, clicks, release), the one-tick MOUSE1 tap, M249 both sides, 8 HUD copies, the particle gate
node test/mock.mjs 32 300 humans=32 hudcopies=1             # the map as it was (one layout): the 12.5 KB pack gate fails it (expected), the 8-copy default passes
(cd ../../create/serverplugins/WarfareMode/tests && C:/dotnet10/dotnet.exe run -c Release)   # the plugin's unit tests (761 with 1.3.0)
node test/mock.mjs 1 1 scenario=heli                        # the sim flight model's own harness (test/mock_heli_sim.mjs; also runs on its own)
node test/mock.mjs 14 300 scenario=spawnsafe humans=6       # PLAN_SPAWN (22 Dec): sanctuary, deploy cover by spawn kind, base fall-off, no reward for long base kills, no mission on a ring, B6 / B7 on briefly
node test/mock.mjs 24 380 humans=16 scenario=fuzz fuzz=none river=1 hook=test/chute_hook.mjs   # the passengers' parachutes (chutes=0: a map without the canopy props; case=bail|others|low|death|gone|places|edge|many|bots|round)
node test/mock.mjs 32 600 'cfg.HELI.MODEL="arcade"'         # overhaul 1: the old flight model still runs (the fallback switch)
node test/join.mjs only=solid=1                              # men are solid here (test/solid_hook.mjs): mass deploys, men put on one spot; nobody may stand in another (CONFIG.FREESPOT)
node test/join.mjs                                          # the join of 23 Dec (design/monsoon_script/JOIN_REVIEW.md): one set piece for each fault it found, and long runs that follow every effect entity (about 3 min)
node test/combatfx.mjs live                                 # combat effects: pools, run times, heights, calls a tick over whole rounds, every mv_fx command (30 s)
node test/combatfx.mjs cost base=<file>                     # 64 players in the worst moment, before and after (40 s); same base=<file>: the game is the same tick by tick (several minutes)
node test/sim_balance.mjs 40 32                             # many seeded rounds, real CONFIG: balance report (about 1 min per set on the PC); no armory (as on a server without the plugin)
node test/sim_balance.mjs 40 32 set=mixed plugin=1          # the humans earn round points and buy with them (mixed only: bots buy nothing; who could pay for what by minute 5 / 10 / 15)
node test/diff_before.mjs                                   # the working tree against the last commit, every engine call: for a change that should change nothing
node test/sim_balance.mjs 40 32 seed0=1001 set=bots         # three more bots sets: judge the four POOLED (see "Judging the balance")
node test/sim_balance.mjs 40 32 seed0=2001 set=bots
node test/sim_balance.mjs 40 32 seed0=3001 set=bots
node --cpu-prof test/mock.mjs 64 300 humans=32             # hot spots
npx tsc -p test/tsconfig.json
python create/test/api.py --strict --check <full path>/out/addon/maps/scripts/mg_monsoon.js   (from cs2mapping)
sh create/test/tscheck.sh <same path>
```
node test/run_all.mjs workers=3                             # every run above that this repo can do, in parallel, one line each (about 4 min; seed=17: all on that seed)
node test/mock.mjs 32 90 scenario=fuzz seed=1 plugin=1      # random actions by many players, every invariant after every tick (test/mock_fuzz.mjs; fuzzlog=1 tells what led to a failure)
node test/mock.mjs 16 120 scenario=fuzzbugs humans=8 plugin=1   # one piece per bug the fuzz runs found
node test/mock.mjs 20 150 scenario=fulltickets humans=8   # CONQUEST.FULL: more tickets on a full server
node test/perf.mjs cost script=<built file>                 # script time a tick (--jitless and JIT), engine calls by kind, garbage, at 32 / 64 players, plugin off / on
node test/perf.mjs same base=<old build> script=<new build> # do two builds play the same game? a digest per tick: pawns, script state, counters, world, screens, chat
node test/balance_pool.mjs <raw file of sim_balance> [other]   # pooled balance tables with 95 % ranges; two files: paired difference

**Judging the balance (gen 10 check, 22 Dec 2026).** One 40-match bots set is noise: about +-8 points by chance, and moving 11 entities
by under 290 u took seed 1001 from 68 % to 55 % T. Judge the 45-55 % target on the four bots sets pooled (seed0 101 = the bots half of
the plain `40 32` run, 1001, 2001, 3001: 160 matches, about +-4 points) and on the pooled ticket difference, never on one set. Gen 10: T
38 to 68 % by set, 54 % pooled, tickets -8 +- 13: inside the target. A map change is due only when the pooled rate leaves 45-55 %.
Simulated only; real rounds decide.
**mv-1.6 (22 Dec 2026: no armory without the plugin, bots never buy), the same four bots sets:** T 57 / 48 / 48 / 40 %, 48 % pooled, tickets -18 +- 13:
inside the target. Mixed set, seed0 101: T 40 %, tickets -29 +- 21, without an armory; T 43 %, -30 +- 23, with `plugin=1` (one set each, so within
chance of each other); there a human earns 43 points a round, 23 % more run into the cap, and buys (all humans, a round) 19 rifles, 14 AWPs, 13 pouches,
5 PILOT seats. The rows that read MISS (rifle share, at, helirocket, mount) are the ones that did before.

21 Dec (killstreak and PILOT switch): the observer drivers get one fire mission token whenever they hold none (`msnGift`; not in balance
runs, where they must earn it by kills; `streakgift=0` turns it off); a driver asking for the PILOT class alive away from his pad is put
on the pad apron first (`padHop` in `say()`; `padhop=0` off; direct `hooks.chat` calls do not hop). The legacy pieces "fire missions" and
"forward observer mark" (crew-answered marks, the observer's assist) run with `ARTY.STREAK.ON` false (`streakOff`); the new pieces
"fire mission killstreak" (no mission without a token, earned at 5 real kills and not 4, arty / heli kills not counted, streak reset
and token kept by death, the scripted salvo, the ring parked within MARK_AFTER + 0.1 s of the last impact and no marker left in the
world, refund when the battery is silenced, token kept with every gun out; 22 Dec review: an artillery kill reported after TakeDamage
returned, read from the victim's `lastHit` that `markHeliHit` now also records for "arty", does not count) and "pilot switch: at the pad or when dead" (701 u alive:
refused, points and class unchanged, the armory too; 22 Dec review: `pilotGate` refuses aboard a helicopter in the air over the pad; 699 u under fire: refused; 699 u: PILOT and redeployed; dead: PILOT at the pad on
respawn) cover the change. "two on one seat" now checks that an `!air` in the field is refused (it was deferred). In balance runs a
human driver holding a token uses it on the thickest enemy group within 6000 u. `sim_balance.mjs 40 32` (22 Dec, seeds 101..): bots
unchanged (bots earn none; T 63 %, as with the streak off); mixed T 53 % (streak off: 45 %), round 17:28 median, fire missions 3.8 a
round (streak off: 51.4), 0.30 men hit per mission round (0.15), artillery 14 % of kills (12 %). The MISS rows (rifle share, at,
helirocket, mount; bots' T rate) are the same with the streak off.
**Chaos (mv-1.6, 22 Dec 2026).** `scenario=chaos plugin=1`, 16 to 64 players: turns of 30 s of random events and 18 s of calm. The plugin goes
quiet (what the script sends is lost, as when it is unloaded), comes back (the same copy, or a new one with an empty ledger that says `on` 5 s later), is reloaded
between two pings, changes its features, prices and limits; players join, leave, come back in another slot, change sides, die, play a bot, buy, ask for
classes and crates and get, change and lose looks while on foot, dead, in the briefing room, aboard, at a gun and in a bot's body; rounds restart and the
script is reloaded in the tools. In every tick: all of `invariants()`, no model on a dead pawn or in its first 0.2 s, no look of the server on a bot or on the
wrong side, no refusal of a look the plugin had a right to send, no points / card / prompt / open armory without the economy, no unlock kit without its unlock,
every line of the contract's form (`LINES`, checked in every other run too), no line the plugin cannot read, no script error. After each calm: server mode,
economy and shop on exactly when they are there, points and unlocks equal to the server's, nobody in anything but what he should wear. Its events have random
numbers of their own (`seed=`); every kind and every state must occur (300 s runs).
Allowed by design, and written into the checks: an unlock the server took back leaves the weapon in hand for that life (`takenBack`); after a script reload pawns
and records stay as they are until the next deploy.
Mv-1.6 script faults these runs found, fixed in `src/`: the points stayed in a dead man's class tag after the plugin was lost; an `on` within 5 s of a hello
nobody had answered (or of a second reload) was taken for its answer, so the plugin never got a hello and `c1` had no price; with the skins going from the plugin to the
script a model still held was never set; lines of the shop still in the queue went to a plugin that no longer had it; a card (`!armory`, `!roles`) asked for before
the HUD was up came up empty; a script reload left a cursor on; a human playing a bot could dress its body in his own look.

22 Dec, seeds 3 / 17 / 41 (the shop merge): nine test pieces that depended on the moment are steadier in `test/mock.mjs`, none was a fault of
the script (all failed the same way on the script before the merge): "on foot outside the ring" (he stands inside 6 s first, his deploy's
toast replaced the one looked for), "waiting human, AI pilot gone" (not under fire), "AI gunner in an abandoned helicopter" (AI pilots
already up are retired after 40 s), the Apache's rotor (a sequence already running counts), "spawn modes" (waits for a free T walker), the
low-population hand-over (170 s, not 110), "fire missions" (a bot is the victim when no CT human walks), arty4 "two guns, two targets" (only
the rockets of the two men count) and "forward observer mark" (no round end inside, nobody else kills the victim). `scenario=arty4` passes on these seeds now.
Two mock runs at the same time need different `tag=<name>` values: each run writes its script to `test/_run<tag>.mjs` and deletes it
at the end, so an untagged second run breaks the first (fix pass 16 Dec; sim_balance tags its workers itself).
`scenario=overhaul1` also checks the class limits at deploy and the IN THE ZONE toast; `scenario=reload` also reloads on a win screen.
Scenarios: `churn` (disconnects, slots changing hands, team switches, spectating, suicides, from every seat), `restart` (rounds
ending while helicopters fly; CS2 restarts and the script's own restart alternate), `edge` (helicopter shot down with every seat
taken, pilot disconnects mid-air, deaths at the board / on a gun / with a round in hand, contested flag, capture cap, ticket
underflow; runs with the HUD additions), `reload` (the tools reload the script twice: tickets, clock, flag owners, preferences
and counters carry over), `review2` (review pass 2, run with `humans=4` so the AI holds seats: a departed controller left in its
slot, one AI helicopter per waiting human and a withdrawn request, a waiting human whose AI pilot left, a pilot gone over the river,
a pilot back on his pad, an AI gunner in an abandoned helicopter, control characters in `say`), `review3` (review pass 3, `humans=4`:
a human joining a gun an AI crewman runs, a helicopter the AI brings home for a human out in the field, a human
taking over an AI pilot / crewman / gunner bot and the takeover ending), `arty4` (overhaul 4 track A, 32 players, `humans=20`: a rifleman sits at
a gun, it loads itself, one MOUSE1 lays and fires; no round to pick up at the crates; two guns on two targets; a forward observer's
mark opened / cycled with R / snapped by MOUSE1 and credited; a PILOT gets the pilot seat and a rifleman a gunner seat; an AI crew
fires and gives way to a soldier). Set pieces of the default run: kits and limits, marksman, Beehive, smoke vs gunners and observers, AT vs
helicopter, counter-battery and repair, fire missions and flashes on the board, flight envelope (soft / hard / crash landings,
soft wall, ceiling, wreck, pad repair / re-arm), spawn modes (flag, aboard, deploy cover), fast-rope, helicopter gun, belt reload,
AFK gunner, AFK pilot in the air, late join, two E on one seat, role change deferred in the field.
Every run takes each entity class's inputs from CS2's own FGDs (`game/core/*.fgd`, `game/csgo/*.fgd`; a hand table when the game is not
installed) and FAILS on an input the class lacks or an animation input that names no sequence of the entity's model (playtest 1: the
mock allowed `SetAnimation`, which CS2's `prop_dynamic` does not have). `pt1` (humans=4): HUD up for everyone with a client that loads for
25 s while its HUD calls throw (`hudthrow=1`) and a host that never gets `OnPlayerActivate`; a lone man at a neutral flag's visible pole
takes it in the real 15 s (cloth up the pole, prompt, chat line); `!help` / `!commands` / `!controls` / words that are not the map's (no answer); the Apache's
rotor sequences and both pilot guns in the air (impact puffs, gun box, hint line); a report per round on an emplaced gun. `overhaul1` (32 players,
humans=20; docs/OVERHAUL_1.md): prep -> battle (nobody deploys in prep, everyone at once at the assault, the round calls), `!help` as
the paged popup with no chat line, the majority rule (1:0, 1:1, 2:1, 3:1, 3:3, a man dying in the circle, more defenders, a neutral flag, a man in a helicopter does not count,
who gets the capture, the CAPTURED / LOST announcements, the words on strip and prompt), wave reinforcements (two men killed 1 s
apart deploy together at the wave; a death just before a wave waits LOBBY_RESPAWN), an emplaced gun (gunner at the grips behind the
pintle after a traverse, render alpha 254, the barrel line through the screen-centre ground point, a man there is hit, reticle, bore
pip, `limit` past the arc, a clean exit), the HUD call budget (BUDGET 1 holds the sight, restored it catches up), a door gunner (empty
held MG, reticle, the damage guard for seated weapons, `!swap` to a rider seat strips both), a sim autorotation by a human pilot in the
whole world, and the end (VICTORY / DEFEAT on every screen with the win call, kept until CS2's new round, then ROUND 2 in prep).
Overhaul 1 chat diet: `CHAT.HELP` and `CHAT.CAPTURES` default false (`!help` and captures go to the HUD only); the pt1 pieces check the
HUD and fail on a chat line, and pass the old way with `cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true`. The seated-weapon invariant
allows the held dummy MG (0/0 ammo) beside the knife for a human door gunner only.
Mock switches: `hudthrow=1`, `MOCK_NORESTART=1` (CS2 never starts a new round: exercises the FireWinCondition and self-restart path),
`MOCK_TICKETS`, `MOCK_ROUND`, `MOCK_LOG=1`, `DEBUGFLY=<slot>`, `hudnew=1`, `seed=`, `cfg.<path>=<json>`, `move.<flag>=dx,dy`,
`spawnflip.<flag>=1`, `script=<file>` (run that prebuilt script instead of building `src/`: e.g. `out/review2/before_review2.js`,
`out/review3/before_review3.js`, the builds before each review pass), `river=1` (the river bed lies 120 u below the water, 180 u each
side of the layout's river line, the bridge dry: on in `scenario=review2`), `fwd=<0-1>` (balance mode: the share of the test humans'
deploys made at the held flag nearest the front instead of the base; default 0 = always the base, as every earlier balance run).
`world=<dir>` (S5: read layout.json / entities.json / hud.json from that folder, a snapshot; the `script=` build must carry the same
layout), `helisize=0` (S5: the old flat rifle-vs-helicopter rate), `heliaim=<k>` (S5 round 2: the human helicopter gunner's aim
error as a multiple of the steady gunner's 1.1 / 0.8 deg; default 5).
`test/sim_balance.mjs` passes `cfg.*`, `move.*`, `spawnflip.*`, `ttk`, `engage`, `helihits`, `helisize`, `heliaim`, `script`, `fwd`, `world` through, and takes
`seed0=<n>` (first seed; seeds are seed0 + 7 i), `set=bots|mixed|both`, `md=1`. Its report also gives captures per flag by side,
the rounds in which both sides took each flag, contested seconds, and where the AI pilot's time goes (flying, pad repair / re-arm /
hold, helicopter dead, bot dead or briefing). The mock uses `out/entities.json` and the real HUD xml/css when they exist (otherwise it synthesises the
entities from layout.json) and checks the HUD against the contract above. Default runs use 30 tickets (40 before overhaul 1; restart: 5; overhaul1: 400, it ends its own round) and 8 s captures
so rounds end inside the run; `mode=balance` (sim_balance) uses the real CONFIG.

Overhaul 6 S2 in the mock: the test's pilot drivers stand for players who earned the pilot seat: a human asking for the PILOT class
(`!air`, `!pilot`, `!class pilot`) without a seat gets an earned one for this life first or, where the stand-in plugin sells it, the points for it in the plugin's
ledger (then the script's own path buys the seat; `pilotgift=0` turns the gift off). The balance mode's human loadout model (`FIGHTW`): Galil AR / FAMAS
x1.12 time-to-kill against the bought AK-47 / M4A4 (x1, the review-pass rifle numbers), the M4A1-S x1.05 close / x0.97 far, the SSG 08
x0.7 far / x1.0 mid / x1.75 close, the AWP x0.5 / x0.75 / x1.45, MAC-10 / MP7 as the old carbine; humans buy from `HUMAN_PICKS` (mostly
the rifle, one in four the AWP) where there is an armory; bots buy nothing. sim_balance (`plugin=1`) reports the points earned per human per round, the share lost
to the cap, the deeds by reason and the upgrades bought per round.

**What a price asks of a man (23 Dec 2026, prices x 1.5, cap 45; `sim_balance.mjs`, only with `plugin=1`).** The report looks at every human at minute 5, 10
and 15 of the battle: the points he has earned in this round as if nothing were spent and with no cap, plus what he carried in (0 here: a match is one round),
and what he has really bought. A round that is over by then does not count for that minute. **These are the mock's human models, not people:** they never
stop, shoot by a rate and buy from a fixed list every 20 s. `40 32 set=mixed plugin=1`, seeds 101 .., 22 humans a round, simulated:

| | minute 5 | minute 10 | minute 15 |
|---|---|---|---|
| rounds it rests on (of 40) | 40 | 40 | 35 |
| points earned, p25 / median / p75 | 7 / 14 / 21 | 14 / 30 / 42 | 24 / 48 / 62 |
| could have paid for a rifle (15) / an AWP (21) / a seat (18), each alone | 47 / 27 / 37 % | 74 / 67 / 71 % | 82 / 78 / 80 % |
| the same, had each carried in 6 points (the most) | 68 / 47 / 60 % | 82 / 74 / 78 % | 89 / 82 / 85 % |
| the same men at the old prices (10 / 14 / 12) | 66 / 52 / 60 % | 81 / 76 / 78 % | 88 / 83 / 85 % |
| had bought a rifle / an AWP / a seat | 16 / 6 / 9 % | 38 / 17 / 9 % | 49 / 19 / 9 % |
| grenades bought by all of them, a round | 11.9 | 32.0 | 54.3 |

"Had bought" is lower than "could have paid" by the models' rules: grenades stand on their list too (16 points a man by minute 15), and each man
waits for the next thing on his own list. A seat is bought by the pilot drivers alone, with points the test gives them, which are not counted as earned. The bots bought nothing (the stand-in counts their `buy` lines: 0; one is an error).

**The new prices and the balance (23 Dec 2026).** `sim_balance.mjs 60 24|32 set=mixed plugin=1`, seeds 101 .. 514, the same 60 for each column; "before" is the same code with
rifle 10, AWP 14, seat 12, cap 30 in the stand-in plugin. **No effect on who wins was found:** paired by seed, T -> CT 5 and CT -> T 10 at 24 players (exact test, p 0.30),
14 and 14 at 32 (p 1.0), 19 and 24 together (p 0.54); tickets T - CT +7 +- 18 for both sizes together, round length +0 +- 11 s. 60 pairs would miss a shift of less than about 20 points at 24 players and 25 at 32.
Outside chance (paired, p < 0.001): less is lost to the cap (what a man's deeds are worth is the same), and 1.4 fewer rifles a round are bought, at 32 players also 0.7 fewer AWPs. +- is one standard error; simulated, models and not people.

| | 24 before | 24 after | 32 before | 32 after |
|---|---|---|---|---|
| rounds; humans in each | 60; 17 | 60; 17 | 60; 22 | 60; 22 |
| T wins | 11 = 18 +- 5 % | 16 = 27 +- 6 % | 30 = 50 +- 6 % | 30 = 50 +- 6 % |
| tickets T - CT | -142 +- 21 | -136 +- 25 | -24 +- 19 | -16 +- 18 |
| round length, median | 20:00 | 20:00 | 17:08 | 17:33 |
| points kept a human a round; lost to the cap | 35.5; 23 % | 39.4; 14 % | 42.5; 20 % | 46.0; 12 % |
| bought a round: rifle / AWP / seat | 9.1 / 2.0 / 3.7 | 7.7 / 2.0 / 3.5 | 12.4 / 4.8 / 5.2 | 11.1 / 4.2 / 5.3 |
| bought a round: smoke / frag / fire | 7.7 / 8.1 / 21.9 | 6.8 / 7.4 / 21.1 | 6.9 / 37.7 / 23.0 | 7.1 / 35.7 / 20.6 |
| could have paid by minute 5: rifle / AWP / seat | 54 / 40 / 47 % | 37 / 16 / 27 % | 67 / 54 / 62 % | 47 / 28 / 38 % |
| by minute 10 | 71 / 67 / 68 % | 64 / 55 / 60 % | 80 / 76 / 78 % | 75 / 67 / 71 % |
| by minute 15 | 82 / 76 / 78 % | 72 / 67 / 70 % | 87 / 83 / 85 % | 81 / 78 / 80 % |
| rounds behind minute 5 / 10 / 15 | 60 / 60 / 60 | 60 / 60 / 60 | 60 / 60 / 55 | 60 / 60 / 51 |

The seats say nothing about the seat's price: the test gives its pilot drivers what is missing. Prices and cap were changed together, so their effects aren't told apart. At 24 players
CT wins far too often at either price (T 27 of 120), so that lean is not the prices'; the men of the mixed set always deploy at the base, which may favour CT, and 17 human models are 9 T and 8 CT with six fixed jobs a side. The cause was not looked into here.
Most of what is lost to the cap (half to two thirds at least) is lost by the models that only crew guns and buy little; the men who fight and buy lose almost nothing at 45.

## Weapon progression and score currency (overhaul 6, S2)

Rules and numbers: `docs/WEAPONS.md` (top: mv-1.6, the armory is the server's or there is none). Code: `CONFIG.KITS` / `UNLOCKS` /
`UNLOCK_ALT_WORDS` (`00_config.js`), `CLASSES[c].up` (the unlock that upgrades a class's weapon) and `CLASSES.pilot.unlock` (`03_cfg_game.js`),
`classKit` / `inClass` / `classLocked` / `lockedAsk` (`20_players.js`), `reqEarn(p, why)` / `armoryOpen` / `costOf(id)` / `upgradeTell` /
`reqBuy(p, id, pawn, atRack, pick)` / `buyKit` / `armoryEntries` (`25_weapons.js`), the pick carried through the buy (`srvBuy` / `b1`,
`27_server.js`), `KIT_WORDS` and the `!armory <word>` pick (`90_main.js`), the points at the end of the class tag (`classTag`, `70_hud.js`). A kit's
`unlock` is the unlock id (a string) and one unlock may open two kits (`rifle`: `ak` and the US-only `m4s`). `costOf(id)` is undefined for
what this server does not sell; while the armory is closed that is everything, so the card is empty, nothing is affordable and no prompt shows.
Review fixes (19 Dec, S2-A2 / A5): the armory card also works in the briefing room (`lobby()` calls `tickArmory`; since 24 Dec HOLD E opens it and buys, E steps;
the prompt "HOLD E  ARMORY" only while something is affordable; a rifle or AWP bought there is the kit at the deploy, with its class); the
MOUSE1 / MOUSE2 class picker still skips a PILOT whose seat is not bought (the seat is bought on the card or with `!pilot`, so a mouse
cycle never spends points). `weapons` scenario piece 'S2 lobby armory'.

## Classes, ammo crates and stealing (overhaul 6, S3)

Rules: `docs/DESIGN.md` 3.1 "Classes (overhaul 6, S3)" and 3.2 "Stealing"; the HUD side: `docs/HUD.md` "Overhaul 6 (S3)". Checked:
generated and simulated (mock `scenario=classes`, the suite, `test/mock_heli_sim.mjs` "S3 steal", the plugin's unit tests); nothing has run in CS2.

- **Classes** (`CONFIG.GAME.CLASSES`, `03_cfg_game.js`): `rifleman` (label INFANTRY), `sniper` (max 5), `support` (max 4, `crate: true`),
  `medic` (24 Dec: max 4, `crate: true`, kit `smg`), `pilot` (max 3, `unlock: "pilot"`); `card` = the one ability on the class card. `CLASS_ORDER` is those five. A numeric `max` is the
  class limit; kits got `max` too (`mg` 4, `scout` / `awp` 5; `kitLimit`). `KITS.at.aiOnly`: `kitAllowed` refuses it to a human; the
  AT bots keep it. `carbine` (kit and unlock), `RTO_ONLY_ARTY`, `BOT_RTO` and the class smoke went. `CONFIG.SKIN_MERGE` puts the
  ASSAULT / RTO / AT uniforms into the infantry's pool (`skinList`). Chat: `CLASS_WORDS` (`90_main.js`) maps old class names to INFANTRY.
- **The class card** (`classLine` / `classMenuLines` / `classCard`, `20_players.js`): the class menu, through `uiClass` -> `classPopup`
  (`mv_cls`). `classListPopup` is the same card. `lobby()` shows it once a round on arrival (`p.cardRound`).
- **The PILOT seat.** A capture earns one (`grantSeat` in `captureFlag`): `p.seatLives`, the map's own, for 1 + `CONFIG.REQ.GRANT_GRACE` lives;
  it ends with the round and on leaving the side. For a man who leaves the server, and over a script reload, it waits under his name (`seatLeft`) and is
  his again on the same side. A bought one is the unlock `pilot`, for a life
  (`CONFIG.REQ.LIFE_UNLOCKS`). `ownsUpgrade` knows both; `reqLifeEnd` (`OnPlayerKill`) ends them, then `dropLockedClass`. `dropLockedClass` is the one place a human leaves a class he
  no longer holds (death, `reqNewRound`, `applyClass`, and `srvState` when the plugin's `s1` took the unlock away).
- **Ammo crates** (`src/28_crate.js`, `CONFIG.CRATE`): `crateKey` (HOLD E, 34_ability, or `!crate` / `!ammo`) ->
  `crateSpot` -> `crateRequest(p, replace)` (`27_server.js`: the local rule or the plugin's `crate [1]` -> `k1`) -> `crateHooks.granted`
  = `crateDrop` (the old crate of his ends as "replaced", without a `crategone`: the rule counted it out; a grant more than
  `ANSWER_WAIT` + 1 s late places nothing and leaves the old crate down and counted, the local cooldown given back: S3 review R5) -> `crateProp` (pool
  `mv_crate_<k>`, else `Entities.Spawn` of `CLASS` with the side's `MODEL`, precached once with `Instance.Precache`, else none).
  `tickCrates` (every `EVERY` s, from `think`): `refillAmmo` (primary + pistol reserve to `GetData().GetMaxReserveAmmo()`), `reqEarn(owner, "resupply")`
  per teammate, `crateEnd` on time / used / owner gone / round (every end but "replaced" sends `crategone`, also when the owner is on
  the other side by then: R5) (`clearWorld` -> `crateDropAll`); a spawned prop is `Remove()`d, a
  pooled one parked. **Map contract (optional):** `mv_crate_1..8` props (any class with the crate model; parked anywhere): none in the
  map yet; the world lane may add them if `Entities.Spawn` proves unusable in CS2.
- **Stealing** (`src/32_steal.js`, `CONFIG.STEAL`): `stealTarget` / `stealable` (landed, parked or flying-but-landed, not engine-out,
  `crewCount(h) === 0`), `tickSteal(p, pawn, pos, held, pressed)` from the on-foot tick (after the boarding prompt: returns the prompt or
  the hold fraction for `drawHold` "STEALING"; cancels on let go / `p.stealHurtAt` (`OnPlayerDamage`) / `h.dmgAt` (`damageHeli`, any
  damage) / not stealable / walked off), `stealHeli` (`moveHeli` between `helis[T]` and `helis[CT]`, `h.team`, `h.stolen`, `h.home`,
  `h.homePad` / `homePads` kept, `h.pad` = `awayPad` (a spare pad of the thief side), `h.pads` = all their pads, `enterHeli` seat 0) and
  `unsteal` (`explodeHeli` end, `resetRound` before the respawn, and `tickStolen` once a second from `think`: landed with no one in any
  seat for `STEAL.ABANDON` 60 s -> `unsteal` + `recallHeli` to its home pad; S3 review R6). Park slots and the respawn time go by `h.home`. `85_ai.js`: no AI pilot
  is given a stolen airframe (`!h.stolen`); the AI pilot who owned one that is stolen is released.
- **Plugin**: `hello` carries the life unlocks (`pilot`; the grants argument is `0` since mv-1.6): `Economy.MapRules`, used while the server
  config's `LifeUnlocks` is empty; `crate 1` = replace (`Economy.CrateAsk(...,
  replace)`). Unit tests 83 (S3 added 10).
- **Mock:** `Entities.Spawn` (spawned entities can be `Remove()`d; removing a map entity fails the run; `MOCK_NOSPAWN=1` returns
  nothing), `Instance.Precache`, `GetData().GetMaxReserveAmmo` / `GetReserveAmmo` / `GetClipAmmo`, `mv_crate_<k>` optional. Scenario
  `classes` (`20 300 scenario=classes humans=12`: 6 humans a side, so no AI roles): "S3 four classes and the card", "S3 pilot earned and
  lost", "S3 ammo crate" (with the R5 late grant and owner-off-side checks), "S3 steal an enemy helicopter". Older pieces adapted: the AT pieces arm a record by hand (no human launcher), the
  low-population yield asks for the pilot seat again after a death, review2's "pilot back on his pad" re-takes PILOT after his death (the
  airframe may come home with an AI pilot), the FEATURES "kits" piece frees the SNIPER class first (the drivers' MOUSE1 in the briefing
  room lands on SNIPER first now), the weapons "S2 bot AWP" piece sets `max`.

## Knife sparks and the skin gate (overhaul 6, S4)

Plan: `docs/OVERHAUL_6.md` S4. Checked: generated and simulated (mock `scenario=classes` S4 pieces, the per-tick seat check in every
mock run, `test/mock_heli_sim.mjs` "S4 no knife aboard"); nothing has run in CS2.

- **No knife aboard** (`20_players.js` `stow(pawn, bare)`, `30_heli.js`). The seated pawn rides shrunk (scale 0.02) inside the hull, and
  it held a knife: MOUSE1 (the rockets, the door gun) also swung it into the airframe, and everyone aboard saw and heard the sparks.
  `enterHeli` now stows **bare**: every helicopter seat holds nothing, except a human door gunner's empty dummy MG (`giveHeldGun`, dry
  clicks only). Every exit re-equips as before (`leaveHeli` -> `equip`); the `role` exit, which re-equips through `deploy` or not at
  all (an AI hand-off), gives the knife back so an AI crewman is never left empty-handed on foot. Backstop: `Instance.OnKnifeAttack`
  (`90_main.js`) -> `seatKnife`: a knife swung by anyone aboard (given by another plugin or a command) is destroyed at that first swing
  (`stats.seatKnife`). The point_script API has no call that blocks an input (only reads: `IsInputPressed`), so taking the knife away is
  the fix. Emplaced guns and the plotting board stowed with the knife until the integration pass (20 Dec), which stows them bare too
  (see "Integration pass" below).
- **Skin gate** (`20_players.js` `setModelSafe` / `skinSafe`): the ClothCrashGuard rule
  (`create/serverplugins/ClothCrashGuard/README.md`, "Building it into your own plugin"), built into the script. Every `SetModel` the script
  makes goes through `setModelSafe`: only on a valid, living pawn (`IsAlive`) at least `CONFIG.SKIN_GRACE` (0.2 s, `05_cfg_game2.js`) after
  its spawn (`p.spawnAt`, stamped in `OnPlayerReset`; a player record made fresh at a spawn, such as a slot that changed hands in the
  same tick, starts with `spawnAt` = now, so it gets the grace too: the mock's churn run found 21 such sets at 0.0 s before that). Otherwise the model is only noted (`p.skinPend`) and
  `applySkin` asks again on the living pawn's next skin check and decides afresh; every set is followed by
  `skinRestore` (a seated pawn shrunk again, its tint back). `applySkin` returns "" on a dead pawn;
  a team switch and a respawn drop a held model. With the plugin's skins
  (`srv.skins`) the script only asks (`srvSkin`) and the plugin's `SkinGate` holds by the same rule; the `m1` answer runs `skinRestore`.
  The tick never reaches the skin check for a dead pawn (`if (!r.alive) return` comes first), so the gate is the second line.
- **Models checked** 19 Dec: `python -I create/playermodels/clothcheck.py --all` on the addon's 15 compiled player models (all of
  `CONFIG.SKINS` incl. both PILOT skins, and the `UNIFORMS`): **0 cloth bones in every one** (`out/ov6/s4/clothcheck.txt`), and their
  `.vmdl` sources carry no JiggleBone: nothing to rebuild with `PM_JIGGLE=0`. The `SKINS_NEXT` models are not in the addon: check
  them before they ship. Recommended on the server anyway: ClothCrashGuard loaded alongside (it also covers CS2's own and other plugins'
  model changes, which neither the script nor MonsoonMode hook).
- **Mock:** `Instance.OnKnifeAttack` (`hooks.knife`); `pawn.bornAt`; every run now fails on a `SetModel` on a dead pawn (was plugin mode
  only) and on a script `SetModel` inside 0.2 s of a spawn (`stats.setModelGrace`); the per-tick seat check expects no weapon aboard a
  helicopter (the held gun alone for a human gunner). Scenario `classes` pieces "S4 skins: a dead pawn gets no SetModel" (the gate and
  `applySkin` tried on the corpse; the model goes on after the respawn and its grace) and "S4 no knife aboard, held skin
  keeps the seat scale" (no knife in the seat, one swung aboard taken, the knife back on foot, a model held in the grace while seated set
  shrunk and tinted). `mock_heli_sim` "S4 no knife aboard": every seat of an airframe.
- **Review fixes (19 Dec, S4 review R1-R3).** R1, the last request wins for real: a held class skin is never set from
  memory, `applySkin` re-asks by itself and decides afresh (setting it first put the superseded model on, then the class skin:
  two `SetModel`s and a flash at 0.20 s). `OnPlayerReset` drops any held model. Mock: the dead-pawn piece requires exactly one set on
  the new pawn (script mode); the seated grace piece holds through `applySkin`, its real
  caller. R2: a soft round reset (`resetRound(true)`: `unseat(..., "deploy")`, no deploy until the lobby ends) left a seated pawn with no
  weapon at all; `leaveHeli` now gives the knife back for `deploy` as well as `role` (`deploy()`'s `equip` replaces it anyway); mock
  piece "soft-reset unseat gives the knife back". R3: the per-tick weapon-aboard check now covers bots in helicopter seats too (it was
  humans only). Not checkable in the mock: what a CS bot does with no weapon while frozen in a seat. Plugin mode: the stand-in plugin
  still shows 2 sets when a model was asked for a dead pawn directly (the test's own call); the script never asks for a dead pawn
  (`applySkin` returns first), so the plugin's held model and the script's next ask do not race in play.

## S5 balance pass and obvious issues (overhaul 6, 20 Dec 2026)

Simulated only. skink52 (20 Dec): obvious issues such as the mixed set's 88 % T win rate are to be corrected before the overhaul is
presented. Steps, one lever at a time, each on 4 seed sets x 40 (101 / 1001 / 2001 / 3001), both set types where the lever can touch
them: `out/ov6/bal/fix_r1/steps.md` (table, reasons, logs, raw results). Every step ran against one world snapshot (`world=`) so the
world lane's regenerates could not move the numbers between steps; the last check ran on the world lane's current layout.

**Sim artifacts fixed in the drivers / rate model (test/mock.mjs), each with its reason in a comment:**
- `humanBuys` reads `HUMAN_PICKS` from `(slot >> 1)`: the team is the slot's parity, so `(slot + k)` gave T humans the rifle first and
  CT humans the frag pouch first. The walker kit ask is `(slot >> 1) % 4 < 2 -> !mg` (two a side; the T-only `!at` is gone).
- One pilot driver a side while `CONFIG.HELI.PER_SIDE` is 1 (the second stood at the pad all round); stand-off rocket runs (fire
  2200-1300 u, break at 1200 u, not over the rifle crowd at 650 u); home at 45 % of the airframe's health (not an absolute 45); a door-gun
  gunship with its gunner aboard circles the fight door-on after its rockets; the break turn by `(slot >> 1)`.
- `PISTOLW`: a man with only a pistol (a PILOT on foot) fights as a pistol and does not shoot helicopters (he counted as a rifle).
- `heliSize`: the rifle-vs-helicopter rate scales with hull area (`HELI_AREA`: AH-64 0.64 of the Mi-8; `helisize=0` = the old flat rate).
- The crew driver fires once the gun is full (`ARTY.MAX_LOAD`) or after 9 s: the CT howitzer (one shell, 5 s) had stood loaded 4 s in 9.
  This was the largest single cause left after the buy lists: T deaths to artillery 23 -> 37 a round, mixed 71 -> 53 %.
- Outside balance runs a pilot-job human asks for the seat again once a new round's battle begins (review2 waited 200 s for one).

**Game changes (CONFIG / rules), with reasons:**
- AH-64 `GUN.damage` 24 -> 36 (`00_config.js`): the 30 mm round hit for less than the Mi-8TV's PK (32); 36 at 0.1 s = the PK's damage a
  second. Bots set: the AH-64 killed 5-6 a round against the Mi-8TV's 12-13; an airframe that kills little costs its side its crew.
- AI Mi-8 `RTB_HP` 65 / 70 (`HELI_MODELS.hip_gun.AI` / `hip.AI`, `04_cfg_heli2.js`; `CONFIG.AI.RTB_HP` 50 stays for the AH-64): 50 was
  under a third of a Mi-8 (T airframe life 59 s after the M230 change); half (80 / 85) overshot (bots 44 %).
- Obvious issues: class limits on every route (`setKit` checks every limited class, `applyClass` re-checks at the deploy without a
  pick, `kitFree` counts SSG 08 + AWP against SNIPER 5 and the MG against SUPPORT 4); no PILOT seat bought with no airframe open
  (`airframeOpen`, "NO AIRFRAME FREE", card tail "NO HELI"); the "PILOT EARNED" toast only when usable, once a round; crate resupply
  pay per owner (`rsSeen`, `rsPaid`, `CRATE.PAY_ROUND` 8, a primary 10+ short); `STEAL.RESPAWN_GUARD` 20 s; ABANDON counts only a pilot
  seat or a human aboard (`stolenInUse`); no AI gunner moved into a stolen airframe. New stat `stats.heliLivesTeam` (sim_balance row
  "airframe life median T / CT"), `stats.pilotNoAirframe`, `stats.crateUnpaid`.

**Result (snapshot world, final build):** bots 55 / 40 / 42 / 58 % = 49 % pooled (ticket difference -19 +- 13), mixed 60 / 38 / 50 / 42 %
= 48 % pooled (-8 +- 12); before: bots 53 % (+6), mixed 78 % (+98). Airframe life median bots T 81 / CT 95 s, mixed T 125 / CT 90 s
(before 70 / 53 and 110 / 53). Round medians 12:46 / 17:03 (before 12:48 / 17:16), captures 25.7 / 28.1 a round (25.4 / 27.8).
The shipped build re-run on the world lane's current layout (20 Dec 06:20; only the aid stations moved) gave the same matches.
Per-set 42-58 % is not met in every set (40 rounds a set: about 8 points of chance; C4 of the diagnosis); the pooled rates and the ticket
difference are inside the targets.

**Measured, not adopted:** `fwd=0.5` forward deploys (74 %, not the cause); flag B moved onto the centre line (`move.b=0,-251`: mixed
-65 tickets but bots 27 %): B's place is a strong lever both ways, for the world lane to keep in mind, not a change made here.
**Not simulated:** stealing (no driver steals), the ammo crate (no driver drops one), the real vdata (the sims assume stock for the
Galil / FAMAS / M4A4 / M4A1-S / SSG 08 / AWP; since the integration pass, 20 Dec, S2-A1, tools/mv_weapons.py writes them stock, so the
sims and the vdata agree).

### S5 round 2 (fixer round 2, 20 Dec 2026)

Simulated only. Steps: `out/ov6/bal/fix_r2/steps.md`, judged on 8 seed sets x 40 (101-3001 and the verifier's 4001-7001; the pooled
ticket difference then has an s.e. of about 9). The verifier of round 1 found the bots set leaning CT on fresh seeds (8 sets: T 45 %,
-29 +- 9) and a stolen airframe going home with the thief side's bot gunner aboard.

**Game:**
- The AI Mi-8TV pilot fires the A-12.7 nose gun (`HELI_MODELS.hip_gun.AI.PILOT_GUN = true`, `04_cfg_heli2.js`), as the AI AH-64 pilot
  fires his chin gun. Fix pass 2 held it back when the bots set leaned T; since then the bots set had come to lean CT. Bots set 8 x 40:
  45 % (-29 +- 9) -> 50 % (+0 +- 9), every set 45-58 %, airframe life T 84 / CT 84 s, lost 3.3 / 3.2 a round, bleed 97 / 97. Not kept:
  AI Mi-8 RTB 57 / 62 (no change), `AI.PLAN.PACE` 1 (noise), flag A need 2 or D need 1 (25-40 tickets toward CT: a flag rule helps
  whoever holds the flag).
- A stolen airframe that goes home after ABANDON first unseats anyone of the thief's side (`tickStolen`): `recallHeli` carries riders
  along, so a thief-side bot gunner arrived sitting in the enemy's airframe (verifier P3; mock_heli_sim checks it).
- New stat `stats.heliLostByTeam` (sim_balance row "helicopters lost to, T airframes / CT airframes").

**Drivers (test/mock.mjs), each with its reason in a comment:**
- The helicopter gunner aims from his sight (GUN.EYE / cam), not from the hull centre + 60: the script fires down the look line from the
  eye, so the old aim ran about 120 u wide of every target for the Mi-8's left-door PK (eye 119 u ahead, the target to the left) and much
  less for the AH-64's chin gun. The mixed set's T helicopter had killed 2.6 a round against the CT one's 12, with both gunners on a
  target about 270 s a round. With the sight fixed a gunner at the steady error (1.1 / 0.8 deg) killed about 80 a round; `HELI_AIM_ERR`
  x5 (`heliaim=`) gives 13-15 a round on both sides, the order of the script's own AI gunner (11-12 in the bots set).
- A gunship with its gunner aboard stays out after its rockets: the Mi-8TV circles door-on 800 u out (round 1), the AH-64 now 1400 u out
  with the fight 50 deg off the nose, in the chin gun's arc (it went home 40 s after its last rocket).
- The pilot fires his own gun (A-12.7, or the AH-64's chin gun with its gunner seat empty) on MOUSE2 while the nose is on the target.

**Result:** bots 8 sets 50 % (+0 +- 9; target sets 48 / 45 / 48 / 58 %). Mixed 8 sets 59 % (+38 +- 8; target sets 60 / 52 / 65 / 70 % =
62 %): **the mixed target is not met.** The round-1 mixed 48-50 % had depended on the broken door gun. The per-job kills and deaths are
even between the sides; the gap is the bleed, and that is flag B (held T 61 % / CT 34 %), 300 u nearer the T base. With B on the centre
line the mixed set is 49 %; with every flag point-symmetric (B centred, A at D's mirror point) bots 43 % and mixed 51 %, with shorter
rounds and fewer captures. Flag positions are the world lane's; nothing script-side that was tried (B capture time, wave hold bonus,
AH-64 health 130, forward deploys) moved the mixed set beyond the noise.
**Also found, not changed:** the mount driver (`driveMountBal`) hardly moves while it has no gun (it returns on 127 ticks in 128);
letting it walk to its gun made the emplaced guns kill 115 a round (the steady aim error, no cover) and the mixed set 80 %. It needs the
same aim calibration as the helicopter gunner, and a look at the neutral guns by A and B (layout), before it is changed.

### S5 round 3 (fixer round 3, 20 Dec 2026)

Simulated only. Steps: `out/ov6/bal/fix_r3/steps.md`, judged on the 4 target seed sets (101-3001) and checked on fresh 4001-7001. The
round-2 build was mixed 62 % (+50 +- 12) on the target sets, with CT losing twice the airframes (1.9 / 3.9 a round, verifier V2).

**Game:**
- Flag B's capture time is per side, T x1.2 / US x0.8 (`CONFIG.GAME.FLAGS.b.time = { 2: 1.2, 3: 0.8 }`; `flagRule` takes a number or
  `{ 2, 3 }`, `flagTime(f, team)` reads it). B is where the bridge crosses the river, 251 u north of the centre the bases are symmetric
  about: 4603 u from the T deploy points against 4979 u from the US ones, and nearer C than E. A / C and D / E pair off, so B decides
  the bleed (T held it 61 / 34 %). A per-team capture rule is Day of Defeat's (dod_capture_area). Mixed 62 % -> 52 %, bots 49 -> 50 %.
  Set it back to 1 if the world lane moves B to the centre. **Integration pass (20 Dec): back to 1 for both sides** (`FLAGS.b.time = 1`),
  as the world fixer moves B to the centre; the per-side form stays supported; the balance phase re-measures on the new B.
- AH-64 HEALTH 100 -> 120 and the AI AH-64 goes home at 60 (`HELI_MODELS.apache.AI.RTB_HP`, half its health as 50 was at 100). The AT
  damage taken a round is even (about 470 / 510), but the RPG-7's 45 a hit was 45 % of the AH-64 (the M79's 24 is 15 % of the Mi-8TV),
  so a hurt AH-64 rarely got home: 258 damage per airframe lost against 920. Mixed lost 2.0 / 3.8 -> 2.1 / 2.7, CT airframe life 77 ->
  133 s; with RTB_HP left at 50 the bots set went to 44 %, at 60 51 %.

**Drivers:** none kept. The AH-64 chin-gun orbit at 1900 u instead of 1400 was measured (`mkdiag3.py`: hits a second by pilot-driver
phase) and changed nothing: the AH-64's losses are AT chunks on a small airframe, not the orbit.

**Result:** target sets bots 52 / 50 / 45 / 58 % = 51 % (-13 +- 13), mixed 50 / 58 / 45 / 40 % = 48 % (-8 +- 12); airframe life bots
T 79 / CT 107 s, mixed 111 / 133 s. Fresh 4001-7001: bots 44 % (-29 +- 13), mixed 51 % (-6 +- 12). All 8 sets: bots 48 % (-21 +- 9),
mixed 49 % (-7 +- 9). The bots set now leans a little CT: B's rule removes a T advantage that had been offsetting D's (D is 511 u nearer
the US deploy than A is to the T one). Round lengths, captures and deaths are unchanged within the noise.
**Tests:** the 'flags and tickets' piece expects the capture rate with the flag's T factor (B: x1.2). Two set pieces failed on timing
the changes shifted, not on game behaviour, and were made robust: 'wave reinforcements' (overhaul1) keeps its two men god until it
shoots them (a bot had killed one first, so the shot hit a man already in the briefing room), and 'spawn modes' (m64_600) allows a round
end in its aboard-a-helicopter redeploy wait, as its flag loop already did.

## Integration pass (overhaul 6, 20 Dec 2026)

Closes the completeness critic's script leftovers before the compile. Generated and simulated only; nothing has run in CS2.

- **Weapons vdata (S2-A1, critic C1):** `tools/mv_weapons.py` leaves the S2 loadout classes stock (Galil AR, FAMAS, SSG 08, M4A4,
  M4A1-S, AWP) and `--check` fails if an edit reaches one; reasons per weapon in docs/WEAPONS.md "Overhaul 6 (S2)". The sims already
  assumed stock, so the script, the sims and the vdata now agree. No script change beyond a comment.
- **On-foot rule follows the FOOT line (C9):** `10_util.js` `footOut(x, y)` is the signed distance from `LAYOUT.map.foot` (W2's rubble
  line, layout.py FOOT, embedded by `tools/build_script.mjs` with the rest of out/layout.json, as `map.ring` is), the same sum as
  `layout.foot_dist` (nearest edge, sign by crossings; the polygon is not convex). `playOut` = more than `CONFIG.RING.FOOT_M` (200) past
  the FOOT line, or more than `RING.OUT_M` (120) past the ring's centre line (kept for the river notches, where the FOOT line runs on the
  ring). FOOT_M: the player clip stands 170 u behind the line (`mv_ruins.CLIP_OFF`, mitred); a standing man reaches at most 167 u past
  the line (measured on a 10 u grid at the mitred corners, 154 on the straight runs), so nobody at the rubble is told. Toast
  `OUT OF BOUNDS: RESPAWNING`, kill after `OUT_S` as before (`stats.ringOut`). A man set down on karst 1 or 2 (their centres
  250 / 100 u past the line) by a helicopter is told and respawned too: they are outside the foot area by W2's design. Mock:
  `scenario=review3` piece "on foot outside the ring": 150 u past the line kept, 320 u (freed band, inside the ring) toast, re-entry
  reset, kill, a bot the same, then 300 u past the ring wall still told.
- **30_heli exitRefused (round 6 J1, gen 9):** an E-press exit, rope or jump whose landing spot is out of play is refused with
  `NO EXIT HERE - OUTSIDE THE PLAY AREA` and the man stays seated (`CONFIG.RING.EXIT_GUARD` 1; never a forced exit, never from a
  crashing airframe). (F4 review) "Out of play" for an exit is more than `RING.EXIT_M` 40 u (140 until 24 Dec 2026: no way back on foot from most spots behind 50 u) past the FOOT line (or `OUT_M` past the
  ring), not FOOT_M 200: the clip's inner face is 162 u out, so a spot 146-200 u out put him into or behind the clip, stuck for the
  round. A downed engine-out airframe (`engineOut && landed`, "DOWN SAFE - E OUT") can always be left. 85_ai's bot rider / gunner of a
  landed airframe leaves with "use", so the guard keeps him seated in the band too. Mock: test/mock_heli_sim.mjs "R6 J1 exit guard" and
  "R6 review: EXIT_M margin and downed airframe" (door 100 u past the line allowed, 160 and 190 refused, a downed airframe allowed).
- **Emplaced guns and the plotting board stow bare (C16):** they kept the knife after S4. At an M2 / DShK the pawn origin is 46 / 42 u
  behind the pintle with the spade grips 17 u in front of it, the quad .50 gunner stands inside its tub, and MOUSE1 fires the gun (or
  works the board): the knife's swing (about 48 u reach) met the gun's own mesh, the S4 spark again. `takeMount` / `enterBoard` now
  `stow(pawn, true)`; `leaveMount` / `leaveBoard` equip gives the knife back; the `OnKnifeAttack` backstop (`seatKnife`) covers these
  seats too. Mock: the per-tick seat check expects nothing in hand at a gun / board seat; `scenario=overhaul1` "emplaced gun: stand,
  convergence, sight" checks no knife, a given one taken at its swing, the knife back on exit.
- **Flag B per-side time removed (item 4):** `CONFIG.GAME.FLAGS.b.time` 1 for both sides (was T 1.2 / US 0.8), as the world fixer moves
  B to the centre. The AH-64 numbers stay for the balance phase.
- **HUD preview (C16):** `tools/mv_hud.py` preview states `class_list`, `class_card`, `help`, `infantry`, `capture` show the four S3
  classes and S2 weapons as the game writes them (out/hud.json, the layout and the css unchanged byte for byte). The class tag stays as
  it is (skink52's call on R4 / C10).
- **Balance on the integrated world (balance fixer round 1, 20-21 Dec):** the script rebuilt from the final out/layout.json (B at
  (0, 67.2)), then sim_balance 80 x 32 on seed sets 101 / 2001 / 4001 / 6001, both set types. Start: bots **37 %** (-52 +- 8 tickets),
  mixed 50 %. One change, AI only: `CONFIG.HELI_MODELS.hip_gun.AI.HELI_GUNNER = false` (04_cfg_heli2.js): the AI Mi-8TV flies alone
  and fires its own nose gun, as the AI AH-64 does since fix pass 2 (one doctrine for both AI gunships; the gunner slot goes to an
  emplaced gun; a human pilot still gets a bot gunner). Bots **49 %** (-12 +- 8; 49 / 59 / 45 / 44 %), mixed **50 %** (unchanged round
  for round: no AI pilots there). Airframe life medians bots 78 / 133 s, mixed 104 / 121 s. AH-64 120 hp / AI RTB 60 kept: 100 / 50
  evens the bots losses but S5 measured the mixed set at 3.8 / 2.0; health moves both sets the same way and they need opposite moves.
  Airframes lost a round stay outside the 25 % band: bots 3.4 / 1.7 (the AI Mi-8TV is lost 5-6 s after turning for home, at the
  fight; the rifle model hits it by its 1.56x hull area), mixed 2.1 / 2.8 (half the AH-64 losses are empty airframes after a human
  crew's autorotation). Tried and not kept: AI RTB at 50 % / 45 % of health for every airframe, RTB at full speed. Details:
  out/ov6/integ/bal/steps.md.
- **PILOT class after the seat ends in the air (server mode, found by the suite on the integrated world):** `30_heli leaveHeli` now
  drops a human's class when he leaves a seat in a class he no longer holds (`dropLockedClass`), as `27_server srvState` intends (it
  keeps the class only while he is aboard). Mock `scenario=arty4` "AI crew fires under the new loop" counts crewed gun-seconds only
  while the side has a target by `aiCrewTarget`'s rule (the pinned run had idle crews with nothing in sight on the new world).
- **Balance round 2 (balance fixer round 2, 21 Dec): airframe-loss parity.** Round 1 left the airframes lost a round outside the 25 %
  band in both set types and pointing opposite ways (bots T 3.37 / CT 1.68, mixed T 2.07 / CT 2.81). Health moves both sets alike, so
  each set got its own lever. (1) `HELI_MODELS.apache.HEALTH` 120 -> **125** (00_config.js), for the set with human pilots: mixed
  2.07 / 2.46 (19 %), T 51 % (-2 +- 9), CT life median 121 -> 155 s. (2) AI only, the AI Mi-8TV is a **stand-off gunship**
  (04_cfg_heli2.js `hip_gun.AI`): new per-airframe AI keys in 85_ai.js, read through `aiK` like RTB_HP: `PATROL_OFF` 1300 (`aiWaypoint`
  puts the patrol point that far short of the flag on the line to its own pad), `LOITER` 15 (at the patrol point it holds 15 s before
  the next flag), `LOITER_AIM` (`aiLoiterLook`: while holding, the nose on the nearest enemy on foot near a flag inside `AI.GUN_RANGE`,
  so the fixed A-12.7 bears), `STRAFE_FIRE_MIN` 1200 (rocket runs end at 960 u, not 520), `RTB_HP` 45 (28 %). `CRUISE`, `STRAFE_ALT`,
  `STRAFE_FIRE_MAX` are per-airframe keys now too (not set). The diagnostic (test/_run_r2diag.mjs) had the AI Mi-8TV taking most of
  its damage on patrol over the flags, at 1.5-1.9x the AH-64's rate a second (hull 1.56x to the rifle model, fixed forward guns).
  (3) AI AH-64 `RTB_HP` 60 -> **50** (40 % of 125: the same absolute margin on station it had at 120 / 60). Bots: T 49 % -> **51 %**
  (-6 +- 9; 41 / 49 / 55 / 58 %), lost **2.50 / 2.08** (20 %), life T 88 / CT 113 s. The stand-off alone cost T 8-13 points (the
  Mi-8TV over the flag wins small fights there); the later RTB and the nose on a target gave it back. Both gunships standing off made
  the AH-64 safer still (ratio 1.7-2.0), so the AH-64 keeps the over-the-flag patrol. Every key defaults off (no RNG use added: the
  keys unset give round 1's matches). Mock `scenario=arty4` "AI crew fires": under 20 target gun-seconds in the window it now fails
  (it passed without measuring, verifier F5). Details and every run: out/ov6/integ/bal2/steps.md.
- **Out-of-area timer and the suite on the round-2 build (21 Dec).** The new AI play ends rounds at other moments inside the mock runs,
  and the first suite run (out/ov6/integ/bal2/suite_run1/) failed 4 of 34; all 4 pass on round 1's build and on this build with the
  round-2 numbers set back (`cfg.`), so they are scenes, and the trace showed what each one was. One script fix: `ringOutAt` (the
  out-of-area timer) was cleared only by an on-foot check inside the line, so a man sent to the lobby by a new round (or killed)
  kept it; now `resetRound` and the lobby entry clear it (90_main). Mock fixes: review3 "on foot outside the ring" runs (a)-(c) again
  once with a man of the new round when a round ends inside it, and asserts the timer did not carry; classes "S3 steal" grabs the T
  humans before it picks the airframe and takes any empty T airframe on the ground (a T pilot driver boarded the first one in the
  1-30 s between); weapons "S2 rifle upgrade" puts its man back on the starting rifle before it takes the rifle unlock away (the
  reload piece's man was still on his M4A1-S, and the per-tick check saw a kit held without its unlock).

## Server plugin bridge (overhaul 6, S1; WarfareMode since 22 Dec 2026)

**MAP CONTRACT** between `src/27_server.js` and `create/serverplugins/WarfareMode` (`docs/CONTRACT.md`, `Core/Protocol.cs`; it replaces
`plugin/MonsoonMode`). Add, never rename. Checked: the script's half simulated against a stand-in plugin (`test/mock_plugin.mjs`,
`scenario=server`, `scenario=armory`, `plugin=1`), and with WarfareMode's real C# code (`create/serverplugins/WarfareMode/tests/joined`: `node run.mjs`
plays both together; `node twin.mjs` holds the stand-in against the real code, line by line: run it after a change of `mock_plugin.mjs` or of the plugin).
**Nothing of it has run in CS2.**

**What goes where.** Per-tick world logic stays in the script (helicopters, artillery, flags, AI, HUD, the killstreaks, the earned PILOT seat). With
the plugin on the server ("server mode", `srv.on`) the plugin keeps what its features name. `economy` (`srvEco()`), for **humans**: the
round's points (what a deed pays, balance, cap, carry into the next round, an account by SteamID kept through a disconnect), the purchases and
prices (`c1`), the class / pilot limit numbers (`ClassLimits`; 0 = the map's rule; who holds a class or a pilot seat is still counted and
enforced by the script, `classFree` / `classLimit`) and the ammo-crate rule (one alive, a cooldown). Flag 1, for **every pawn**, the skin
rule: the plugin sets the model only on a living pawn past a 0.2 s spawn grace (the ClothCrashGuard rule, `create/serverplugins/ClothCrashGuard`
"Building it into your own plugin"). The script reports deeds, asks, and shows; `p.rq`, `p.unlocks` and `srv.costs` are a display copy the
plugin's answers overwrite. It predicts no balance. Before a `buy` it checks what only the map knows: the kit limit, the PILOT places,
`airframeOpen`, `pilotGate`.

**Without the economy** (no plugin: no answer to 3 hellos; an `on` that does not name it; a buy / crate / ping unanswered for `ANSWER_WAIT` s, the
script pings every `PING_EVERY` = 10 s, so a plugin that goes away while nobody buys is noticed within 13 s) there is no armory: nothing is
taken over locally (`srvShut`). Its card, prompt and points go, a buy under way ends with "ARMORY CLOSED", a crate request is decided by the
map's own rule, what a player holds he keeps until the new round. Lost altogether (`srvLost`): the skins are the script's again too. When the
plugin is back its `s1` is the truth. After `LOST_MAX` = 3 losses in one activation the script stops saying hello (an unasked `on` still counts).
An unasked `on` (not within 1 s of a hello of ours that is still unanswered) is a plugin that was loaded or reloaded and knows nothing: it gets a new hello, every model and every refusal is told again, and
requests its old copy took with it are settled.

**Channel** (researched 19 Dec 2026: cs_script-notes "Talking to a server plugin", cs2-gotchas Workshop command filter, slime-mg-gm
`MgStat.cs` / `IronFrame/Contract.cs`, ironframe-cs2 `70_server.js`): map -> plugin `Console.ServerCommand("echo mv_evt <slot> <op>
[args]")` (echo is on Valve's Workshop allow list; the plugin listens to echo, and to a plain `mv_evt` for unfiltered builds). Scripts
can't read cvars, so plugin -> map is `RunScriptInput` on `mv_script`: `mv_srv_on` (the plugin is here) and `mv_srv` (one payload).
The payload is the targetname of an `info_target` the plugin spawns (`mv_mail.<seq>.<payload>`, `MailMode` "spawn"; removed after
0.5 s) or renames with AddOutput (`"rename"`, IronFrame's way), passed as the input's activator **and** caller. The script reads
`caller || activator`, always. An input that brings neither: the script looks among the info_targets (`MAIL_SCAN`) for the mailbox
with the next unread sequence number (`mv_srv_on`: the newest `on`), and drops a payload whose number it has read already
(`srv.stale`): a spawned mailbox still alive or an unchanged renamed one is never applied twice. An `on` whose payload cannot be read
at all: the script stays local (no server mode that would only time out) and sends `-1 nomail`; in `spawn` the plugin switches to
`rename` and says `on` again, in `rename` it logs an error. Which of these reaches a cs_script in CS2 is unverified (the mock runs
`mailmode=spawn|rename|none|spawnnone|blind`). No map entity is needed: the mailboxes are the plugin's.

| map -> plugin (`echo mv_evt ...`) | when |
|---|---|
| `-1 hello <protocol> <version> 0 0 0 <life ids> 0 <shop>` (cap, carry, keep and grants are 0 since mv-1.6) | activation, a round start while no plugin answered, every `HELLO_EVERY` s up to `HELLO_MAX`, an unasked `on` |
| `-1 round <n>` | `resetRound` in server mode (CS2's restart or the script's own): unlocks end, points carry (idempotent per n). Also when the plugin answers again after a loss in a later round |
| `<slot> join` | a new human controller in a slot (`srvJoin`): the plugin answers his state (a rejoin: his account back) |
| `<slot> earn <why> 0 100` | every `reqEarn` for a human (why: kill, bounty = a second line right after the kill of a man with a bought upgrade, assist, capture, defend, heli, gun, fo, repair, resupply, field) |
| `<slot> buy <id> <cost>` | `reqBuy`, after the script's own checks; cost = the price it showed (from `c1`) |
| `<slot> skin <model.vmdl>` | `applySkin` when the wanted model differs (again after `SKIN_RESEND` s if still not set), and at once for a new pawn |
| `<slot> crate` / `<slot> crategone` | `crateRequest` / `crateGone` (S3 places the crate) |
| `-1 items`, `<slot> wear`, `<slot> refused`, `<slot> shop` | 22 Dec, only while the plugin names `shop`: "Server shop" below |
| `-1 events <names>`, `<slot> ev <name> [count]` | 22 Dec, only while the plugin names `credits`: "Server credits" below |
| `-1 ping` | every `PING_EVERY` s in server mode (answer `p1`; none in `ANSWER_WAIT` s = `srvLost`) |
| `-1 nomail` | an `mv_srv_on` arrived whose payload the script could not read (at most every 2 s) |

| plugin -> map (payload in `mv_mail.<seq>.<payload>`; a name without `<seq>.` is read too) | effect in the script |
|---|---|
| `on.<protocol>.<version>.<flags>` (input `mv_srv_on`) | server mode; flag 1: the plugin sets the skins (the script stops calling SetModel) |
| `s1.<slot>.<points>.<ids joined by - or 0>.<gain>.<why>` | the display copy: `p.rq`, `p.unlocks`; a lost kit unlock -> rifle at the next deploy; why `resupply`: "+n RESUPPLY" |
| `b1.<slot>.<id>.<code>.<cost>` | 0 sold / 3 owned: `reqBought` issues it; 1 points, 4 closed, 6 busy (10 buys / 10 s): refused, toast. A grenade: a toast whatever the code (3 has one or had his, 7 side limit, 8 not now), nothing issued |
| `l1.<class>-<n>...` or `l1.0` | `classLimit` uses the server's per-side limit for those classes |
| `c1.<id>-<cost>...` or `c1.0` | `srv.costs`: `costOf` (armory card, prompts, refusals, "enough points?" before asking). No price: not shown, not sold; `c1.0`, or a plugin before 1.2 whatever it names (it pays base 0 as told: nobody could earn a point): no armory |
| `p1.<n>` | the ping answered |
| `k1.<slot>.<ok>.<wait>` | `crateAnswer`: `crateHooks.granted(p)`, or "AMMO CRATE IN n S" / "CRATE ALREADY DOWN" |
| `m1.<slot>.<1 set / 0 held>` | 1: `skinRestore` (a seated pawn shrunk again, its tint back) |

Skin gate details (plugin `Core/SkinGate.cs`, review 19 Dec): a request for a pawn that is alive by `LifeState` while the gate still
says dead (the line came before the plugin's `player_spawn` handler, or the plugin loaded late) counts as a spawn and is held one grace;
a "fake" death seen through the next frame ends the hold without a new grace; a different pawn handle behind the slot gets a fresh
grace. The plugin hooks no `SetModelFunc`: model changes by CS2 or other plugins are covered only by loading ClothCrashGuard too
(recommended).

**Think time** (per-module timing, `stats.mod`, the perf line's `top`, the mock's `script modules` line): see the overhaul 6 tracker for
the before / after numbers. The economy was never a per-tick cost (it runs on events), so the split moves state and authority, not
think time; the per-tick work is the seats (`p.seat`), soldiers on foot (`p.foot`) and the helicopters (`heli`).

## Server shop (22 Dec 2026: WarfareMode)

**MAP CONTRACT** with `create/serverplugins/WarfareMode` (`docs/CONTRACT.md` there, sections 4 and 5; this map is its profile
`monsoon`). Permanent uniforms bought with **server credits** (SlimeMG's, or any shop that drives the plugin), worn on this map.
Simulated only (mock `scenario=shop`, `scenario=armory`); nothing of it has run in CS2. In the script since **mv-1.5**. **Since mv-1.6 the script has
no list of looks of its own**: the only one is the server's catalog (docs/SKINS.md "Shop uniforms": 18 of them use models of this map). An
item whose model no cache prop of the map build holds (`out/cache_models.json`) is not taken, and says "not in this map build" in the shop.

- **The shop is the only place where a player chooses a look**, also to go back to the normal one. `!uniform` is removed, with its state
  (`p.noUniform`, `p.stockModel`, `skinFlush`). Nothing worn, or no plugin: the class uniform.
- **Two currencies.** The round's points (`!armory`) are another thing. This script never sees a credit, a price or a SteamID, and has no
  line that buys, grants or changes what is worn.
- **When it runs.** Only after the plugin's `on` names the feature `shop` (its 5th field). No plugin, the old MonsoonMode, or a server
  with no shop: not one extra line, the class uniforms, as before. `hello` ends with an 8th argument, `1` = this script knows the shop.
- **Flow.** `on` -> `items skin 0` (this kind is known here) and `wear <t|ct>` for every human on a side -> one `i1` per item of the server's
  catalog for this map -> the script takes what this build can show and answers in one go, `items skin <ids>` -> `w1.<slot>.<side>.<kind>.<key>-<id>...`
  = everything he wears of that kind, kept in `p.wear` until the next one, a side change, his leaving, or the plugin's loss. No answer to `wear`: asked
  again after 5, 10 and 15 s, then every 60 s; that is never taken for a lost plugin (his account may still be loading; the ping decides).
- **Dressing.** `applySkin` asks `shopSkin(p, key)` first, then the class list. Everything after that is the old path (`setModelSafe`):
  never on a dead pawn, never in the 0.2 s grace, never on a bot; scale and tint put back.
- **Checks.** `shopTake` checks the form of an `i1` (id, side, classes, a path under `models/player/`) and, for the map's own models (last
  field `map`), that a cache prop holds the model. A worn id that does not fit is told back once, `refused <kind> <key> <id> <code>` (1 unknown,
  2 wrong side, 3 wrong class, 4 model not loaded; again after every new list, and after an `i1` of that id). An `i1` that does not fit also ends the item of that id the script had. He keeps the class uniform and reads "UNIFORM NOT ALLOWED".
- **Pack items** (`i1` without the last field, `CONFIG.SHOP.PACK`, on): a skin from a separate Workshop addon that the plugin loads, so a new
  uniform needs no map build. At most `PACK_MAX`. The script cannot see whether such a model really loaded: try each on the server before
  selling it. None ships.
- **Features.** `economy` missing from the list: no armory, and the shop works all the same. An
  unasked `on` (a plugin loaded late, or reloaded between two pings) is answered with a new hello, so it learns the map
  again. A payload this script does not know is ignored (`srv.unknown`), not counted as unreadable.
- **What the player sees.** `!looks`: opens the server's shop page, or "NO SHOP HERE". After a purchase: "UNIFORM ON", "SAVED - NOT FOR
  THIS CLASS" or, with nothing worn, "CLASS UNIFORM"; nothing at a join. With a shop, a chat command this script does not know (`!shop`) gets no
  "UNKNOWN COMMAND": it may be another plugin's.

**Adding uniforms.** One row in the plugin's `catalog.json` (`Source` map or pack; ids are permanent: they are what players own). A look of the
map's own also needs its model in the addon and in `out/cache_models.json`, a **map build** (each model gets its `mv_cache_N` prop) and a row
in CREDITS.md. No script change.

Think time (mock, 64 players of whom 32 human, with the plugin, two seeds, before -> after, shop and events together): 0.650 -> 0.634 and
0.643 -> 0.698 ms a tick, which is the noise of the PC; the bridge's own share goes from 0.0006 to 0.0009 ms.

**Two faults of the skin bridge found and fixed on the way** (server mode only, there since S1):
- Lines to the plugin wait in a queue (12 a tick). A man whose model was already right could still have an older line for another model
  on its way, which then changed him. `applySkin` now asks again when the last line named another model (`srvSkinOther`).
- A death or a round restart within `SKIN_RESEND` (3 s) of a line left the new pawn in its agent model for that life: the same model was
  not asked for again. `OnPlayerReset` now clears `p.skinAsk`.

## Server credits (22 Dec 2026: WarfareMode)

**MAP CONTRACT** with WarfareMode's `docs/CONTRACT.md`, sections 4 and 13. The map says **what happened**; what that is worth, the limits
and who gets nothing are the plugin's (`credits.json` on the server, changed there without a map build). Simulated only (mock
`scenario=events`, and a check in every run with the plugin).

- Only after an `on` that names `credits`. Each such `on` is answered with `-1 events <names>` (`CONFIG.SERVER.EVENTS`, `srvEvents`); then
  `srvEvent(p, name, count)` sends `<slot> ev <name> [count]`. No feature, no plugin, the plugin lost: not one line, and nothing is kept for later.
- **Beside the round's points, not part of them.** Each call stands next to the `reqEarn` of the same deed, so the same rules decide both. It
  is sent also when his points are at their ceiling, and to a plugin that keeps no points. Neither reads the other.
- Humans on a side only. Only while the round runs, but for `roundwon`. No amount is ever sent, no answer is expected, the player is told nothing.

| Event | Sent for | Beside |
|---|---|---|
| `kill` / `killbot` | the killer of an enemy human / bot. A long shot from the own base (`isBaseKill`) sends nothing | `reqKill` (25_weapons) |
| `assist` | each enemy who did `REQ.ASSIST_DMG` in the last `ASSIST_TIME` s, also when the kill itself was a long shot from base | `reqKill` |
| `defend` | a kill near a flag his side holds, on top of `kill` | `flagDefence` (60_conquest) |
| `capture` | each man standing on the flag when it changes hands | `captureFlag` (60_conquest) |
| `aircraft` | who brought an enemy helicopter down; a crash of its own sends nothing | `explodeHeli` (30_heli) |
| `gun` | who put an enemy gun out of action; not while it is out or in its grace after a repair | `disableGun` (40_arty) |
| `spotter` | the owner of a freshly shelled mark when an enemy dies at it; not for a streak salvo. (24 Dec) Also the caller of a recon run when a teammate kills a marked man (`reconAssist`) | `missionAssist` (40_arty) |
| `heal` | (24 Dec) the MEDIC, for a teammate healed at his box: once per 30 s a man, at most 8 a round (`HEALTHBOX`). New: a server whose `credits.json` / `Rates` do not name it pays 0 | `tickCrates` (28_crate) |
| `repair` | who put an own gun back in action | `tickBattery` (40_arty) |
| `resupply` | the crate's owner, for a refill that earns him the point (`CRATE.AGAIN`, `PAY_ROUND`) | `tickCrates` (28_crate) |
| `field` | a minute near a flag that is not his side's. Never sent today: `SPAWNSAFE.FIELD.ON` is false | `tickSpawnSafe` (62_spawnsafe) |
| `roundwon` | at the round's end each man of the winning side who first deployed for it at least `CONFIG.SERVER.WIN_SECS` (120) seconds ago in this round (`p.fought`, `p.foughtAt`; dead or alive; going over to the winners starts the time again) and is not AFK; a draw: nobody | `endGame` (60_conquest) |

- **A new event:** its name in `CONFIG.SERVER.EVENTS`, one `srvEvent(p, "<name>")` where the script decides it, an amount in the server's
  `credits.json` (without one it pays 0 and the plugin logs it once), a line in `scenario_events` of the mock.
- **Load.** `ev` lines share the plugin queue (`LINES_PER_TICK` 12). In the mock with 64 players, 60 of them human,
  over 300 s: 4 lines a second in all, 1.2 of them `ev`, never more than 12 in a tick of the script; the longest queue was 111 lines
  (10 ticks), when everyone deploys at once. The queue drops lines only above 600.

## Safe spawns and base camping (PLAN_SPAWN, 22 Dec 2026)

skink52 asked for safe spawns (no sniping into a spawn), a perimeter round each base and less reason for CT to sit in the firebase and
snipe. The map side (walls, screens, the camo net, the concertina) is PLAN_SPAWN's SP2 / SP3 work; this is the script side, all of it
in `CONFIG.SPAWNSAFE` (`src/08_cfg_spawn.js`) and `src/62_spawnsafe.js`, and all of it the rule the base guns already follow (overhaul
2, `MOUNT.BASE_FALLOFF`): the base defends the base. Simulated only (mock scenario `spawnsafe`); none of it has been seen in game.

| Rule | What happens | Code |
|---|---|---|
| B1 sanctuary | An enemy on foot within `SANCT.R` (T 230, CT 270; 2D, any height) of a spawn ring is told `ENEMY RESERVE: LEAVE <s>` and killed (`scriptKill`, source `sanctuary`: a death and a ticket) after `WARN` 6 s inside. The count is kept while he steps out; it goes back to 6 only after `RESET` 20 s outside without a break. In a helicopter, on a gun or at a sight he is not counted. The ring centre is the mean of that side's `mv_spawn_<t\|ct>_N` points (T -3820, 2820; CT 3700, -3080 on gen 7a), so no constant can drift from the map | `tickSanctuary`, every 8 ticks per deployed player, bots too (90_main thinkPlayer, after the ring check) |
| B4 deploy cover | Enemy damage is refused after a deploy (as before) for: a base-ring spawn `COVER.BASE` 8 s, or until he leaves his own base zone; a PILOT beside his pad (or a soldier sent aboard) `PILOT` 8 s, or until he boards or leaves the base zone; a flag spawn `FLAG` 3 s (the old `SPAWN_PROTECT`). The first shot ends any of them (humans, as before), and so does any damage he deals to an enemy (review: bots read no keys, and a knife's MOUSE2 is not ATTACK, so either could fight 8 s untouchable; `stats.coverFired`). `p.coverKind` / `protectBase` / `protectPilot` | `ssCover` (20_players deploy), `tickCover` (90_main, every tick, bots too) |
| B2 base fall-off | Small arms (a CS2 weapon, not the script's damage) fired from inside the shooter's own base zone at a man outside his own base zone and outside the shooter's (review: a raider inside the base takes full fire, even 2,000 u across it): full to 1,800 u, then down in a line to 0.25 x at 3,000 u (the base guns' curve). The MG bipod bonus is multiplied by it. A man at home shot from the other base, and anyone shooting from the field, take full damage. `stats.baseFalloff` counts the scaled hits | `baseFalloff` (90_main OnModifyPlayerDamage, after the damage guard) |
| B3 no reward | A kill from inside the killer's own base zone, by small arms (`NO_REWARD.SRC` rifle / mg: never the base guns, shells or rockets, which have their own rules), on a victim more than 2,500 u away (3D) and outside the killer's base zone: no points, no fire mission or barrage streak, no merit, no flag defence; the killer is told `LONG SHOT FROM BASE - NO POINTS` (`- NO REWARD` without an armory). The kill still counts on the scoreboard and the victim's side still loses its ticket (`NO_TICKET` true would spare it). Assisters are paid as usual, never the killer. `stats.baseKills` | `isBaseKill` (90_main OnPlayerKill, worked out before the ticket) |
| B5 arty keep-out | No fire mission aimed within `ARTY_KEEP` 700 u (2D) of the enemy's spawn ring: `TOO CLOSE`, the token kept. Guns laid by hand at their sight are not limited (counter-battery on the pits, 320-450 u from the rings, stays). `stats.reserveRefused` | `nearEnemyReserve` (top of 40_arty callMission: every caller) |
| Spawn shield (review) | Enemy script fire whose source is in `SANCT.SHIELD` (`arty`: shells and rockets; `heligun`, `helirocket`, `helimissile`, `helibarrage`) does no harm to a man on foot inside his own side's sanctuary disc. B5 stops only fire missions; without this a gun laid by hand at its sight (RANGE_MAX 13,000 u reaches the other base) or a gunship over the ring could farm the spawn after the 8 s cover. Counter-battery on the pits still works (every pit is outside R). `[]` = off. `stats.sanctShield` | `sanctShield` (90_main OnModifyPlayerDamage, after the damage guard) |
| B6 base AA (off) | `AA.ON`: an enemy airframe under `AGL` 600 u within its base zone + `R_ADD` 600 u, for `AFTER` 8 s, takes `DPS` 4 a second (the script's damage, no attacker) and its crew is told `BASE AA LOCK` | `tickSpawnSafe` (90_main think) |
| B7 field reward (off) | `FIELD.ON`: a `field` deed every `EVERY` 60 s for each man deployed on foot within `R` 1,200 u of a flag his side does not hold (WarfareMode pays 0 for it unless its `Rates` say otherwise) | `tickSpawnSafe` |

Base zones: discs of r 1150 round each base centre (`SPAWNSAFE.BASE`; `c` null = the LAYOUT centre). They stand for the T perimeter
(PLAN_SPAWN T-P, 460-1480 u out) and the CT sandbag ring (r 1090). tools/check_spawn.py (SP4) S6 compares the centres with layout.py and
checks that no pad, gun or rocket pit, FDC, ammo point, tunnel or sap portal or steal spot lies inside a sanctuary.

What it does not do, on purpose (PLAN_SPAWN 3): resupply only at the base; anything about the CT tower (its view of the T spawn is past
CS2's 8,192 u bullet range); raising the CT west faces; closing K1 to helicopters. B7 is coded and off until a playtest asks for it.

Mock scenario `spawnsafe` (`node test/mock.mjs 14 300 scenario=spawnsafe humans=6`; seeds 7, 11, 23 pass): the sanctuary kill at 6 s,
3 s in + 5 s out + back in -> 3 s more, 21 s out -> a full 6 s, the own ring safe; the base cover refusing a hit, ending outside the base
zone, at 8 s (still on at 6) and on the first shot; the pilot cover ending on boarding; a flag 3 s; COVER off = `SPAWN_PROTECT`; fall-off
40 -> 10 from the base at 3,600 u, full at 1,400, full on a man at home, full from the field; a base kill at 3,000 u paying nothing and
the ticket still lost, a kill at 2,000 u paid in full; a mission 650 u from the T ring refused with the token kept, 750 u passed; B7 and
B6 switched on for a moment (B6 only when an airframe is up); (review) SS3 also a raider 2,100 u across the CT base at full damage, and SS7: a shell and heli gun fire inside the victim's own sanctuary do 0, a shell outside it 50, and a covered shooter's cover ends with the hit he deals.

## Simulated vs NOT YET TESTED IN CS2

(The list grew from November on; an item without a date is from then.)

Simulated (mock engine, 12 Nov 2026, review pass 1): role and spawn flow, kits and limits, marksman, captures, tickets, round end
and both restart paths, script reload, human and AI flight (take-off, patrol, rocket runs, pad landings, repair, re-arm), the
flight envelope, boarding, fast-rope, door / chin / emplaced guns with belts, Beehive, smoke, AT rockets, the battery loop for
both sides, fire missions (four at once), flashes, counter-battery and repair, the bot leash and bot AT men, seat hand-over from AI
to humans, AFK, late join, slot reuse, team switches, HUD ids. `tsc`, `tscheck` and `api.py --strict` clean. Every feature's count
is in the coverage table of `node test/mock.mjs 32 600`.

Not yet tested in CS2 (every item is an assumption):
- `GameRules.TerminateRound` with `mp_ignore_round_win_conditions`, and whether `AddTeamScore` shows on the scoreboard.
- `SetAnimationLooping` / `SetIdleAnimationLooping` / `SetPlaybackRate` on the Apache (its rotors) and on the flag poles (the 21 poses:
  played, but each restarts the waving, 26 Dec; `mv_flagcloth_*` replaces them); `Skin` on the flag poles; particle `Start` / `Stop` re-triggering (the impact
  puffs reuse the dirt particles of the explosion pool).
- Whether a HUD call for a client still loading throws or is lost; `OnPlayerActivate` for a listen-server host. The script copes either way.
- Batch G: the addon's `scripts/weapons.vdata` overriding the stock entries for this map (stats, the M1911 / M14 / M21 models in first and
  third person, the stock animations on them); F (`LOOK_AT_WEAPON`) read at a rack while CS2 plays the inspect animation; the grenades
  the plugin hands out (in his hands in the same moment? CS2's grenade limits); bots using a sniper rifle / shotgun the script hands them; the M79's lob in a
  player's hands (the script's projectile under real gravity).
- Moving a parked pawn (`MOVETYPE_NONE`, scale 0.02) every tick under a `FOLLOW_POSITION` / `CONTROLLED_POSITION` camera
  on a helicopter; restoring the camera parent; what CS2 bots do while parked in a seat.
- `OnGunFire` for `weapon_taser` and re-giving the Zeus.
- Bullets reaching `OnBulletImpact` with the helicopter as `hitEntity` (needs collision on a `model_archetype ""` prop).
- The loader's speed cap by velocity teleport; the rope's fall-speed cap; `pawn.Reset()` in the self-restart path.
- The assist rule behind the loader / observer damage share (inherited from mg_trenchwarfare, unverified there too).
- AI altitude over the real terrain (`approxGround` reads the `LAYOUT.terrain` grid of `out/layout.json`, backed by a look-ahead trace).
- Overhaul 6 S1, the plugin bridge: `echo mv_evt` lines reaching the plugin's echo listener from a cs_script (SlimeMG's `mgstat`
  works this way from Hellmatch); `RunScriptInput` from CounterStrikeSharp arriving with the plugin's info_target as `caller` /
  `activator`; a plugin-spawned info_target's targetname read by `GetEntityName()`; the plugin's `SetModel` racing the script's scale /
  tint (the `m1` answer re-applies them). First server test: `create/serverplugins/WarfareMode/docs/SERVER_TEST.md`.
- Overhaul 6 S3: `Entities.Spawn` of a `prop_physics_override` with `model` / `massScale` keyvalues (experimental API) and its `Remove()`;
  `Instance.Precache` of the two crate models; `GetData().GetMaxReserveAmmo()` / `SetReserveAmmo` on the vdata weapons; F on foot
  (CS2's inspect animation plays as the crate goes down); a stolen helicopter's sounds, which stay its own side's emitters.
- Overhaul 6 S4: a pawn with no weapon at all in a helicopter seat (what CS2 shows and does on MOUSE1 / the weapon keys; whether CS2
  gives a weapon back by itself); `Instance.OnKnifeAttack` with the knife's `GetOwner()`; `DestroyWeapon` on a knife mid-swing.
- Combat effects (22 Dec): all of it. What stopping a looping stock particle leaves behind, whether `SetColor` tints the self-lit tracer, two `env_shake` at once, `Console.RegisterCheatCommand` registered again after a
  script reload. The list to go through, one command each: design/monsoon_combat/REPORT.md.
- PLAN_SPAWN (22 Dec): the sanctuary kill (`scriptKill` with no attacker: a suicide in the kill feed?), the fall-off read from
  `GetAbsOrigin` of both pawns at the hit, how the long-shot rule feels to a CT player on the west rim, bots walking into a sanctuary.
- Script time on a server: the mock measured 0.82 ms/tick average at 64 players without JIT (mv-1.8, no plugin), its
  own trace stand-ins included. The per-minute `perf:` console line reports the real figure.
- Balance: `test/sim_balance.mjs` runs the script's own vehicles, guns and AI against a rate model of the infantry fight; T/CT
  newest figures: design/monsoon_script/REPORT.md.

## HUD additions (pass 1)

Ids the script would like and the generated HUD (`tools/mv_hud.py`, `out/hud.json` `ids`) does not have yet. **The script only uses
an id below when `out/hud.json` lists it** (`hudHas()` in `10_util.js`); until then the same information goes through panels the
HUD already has (noted per row). The mock fails if the script touches one of these without `hud.json` listing it; `hudnew=1`
(and `scenario=edge`) adds them to the baked `HUDDATA.ids` so the code that uses them runs. For the HUD generator to pick up:

<!-- HUD-ADDITIONS-BEGIN (machine-read by test/mock.mjs, same columns) -->
| id | kind | classes | meaning |
|---|---|---|---|
| mv_feed_1 | text | | event feed, newest line: "We took B BRIDGE", "p12 shot down a Mi-8", "Our howitzer 2 is knocked out", "C VILLAGE is under attack", "We are down to 50 tickets". Without it: flag lines go to `mv_toast`, the rest is not shown |
| mv_feed_1 | class | show | the line is visible (each line lives `CONFIG.FEED.TIME` = 6 s) |
| mv_feed_1 | swap | feed_good, feed_bad | colour: good / bad news for this player's side (none = neutral) |
| mv_feed_2 | text | | feed line 2 |
| mv_feed_2 | class | show | |
| mv_feed_2 | swap | feed_good, feed_bad | |
| mv_feed_3 | text | | feed line 3 (oldest) |
| mv_feed_3 | class | show | |
| mv_feed_3 | swap | feed_good, feed_bad | |
| mv_gun_ammo | text | | belt read-out in the `mv_gun` box: "BELT 87" / "RELOADING 3 s". Without it the read-out rides on `mv_gun_name` ("M2 .50 CAL   BELT 90", in steps of 5) |
<!-- HUD-ADDITIONS-END -->

Layout hints: `mv_feed_1..3` stacked top right under CS2's kill feed, right-aligned, small caps; `mv_gun_ammo` under `mv_gun_name`.
