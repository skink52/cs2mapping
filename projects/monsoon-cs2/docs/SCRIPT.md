# mg_monsoon game script

`src/NN_*.js` joined by `tools/build_script.mjs` into `out/addon/maps/scripts/mg_monsoon.js`. Names come from
[CONTRACT.md](CONTRACT.md), rules from [DESIGN.md](DESIGN.md) sections 3 and 6. AI-generated (Claude) for skink52.

Status: **simulated** (mock engine, `tsc`, `api.py --strict`). mv-0.5 ran once in CS2 (playtest 1, 12 Nov 2026: docs/PLAYTEST_1.md);
mv-0.6 carries the fixes for its script rows (docs/FIX_PT1_S.md); mv-0.7 adds the era weapons, requisition and the armory (batch G,
docs/WEAPONS.md, docs/FIX_PT1_G.md). Neither has run in CS2. See "Simulated vs not yet tested".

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

<!-- HUD-CONTRACT-BEGIN (machine-read by test/mock.mjs: | id | kind | classes | meaning |) -->
| id | kind | classes | meaning |
|---|---|---|---|
| mv_brief | class | show | briefing card (lobby, before deploying); overhaul 4: compact, 640 x 120 at y 476, under the centre band |
| mv_brief_role | text | | the class, big ("RIFLEMAN", "PILOT") |
| mv_brief_l1 | text | | the weapon ("M16A1", "FIVE-SEVEN") |
| mv_brief_l2 | text | | the class picker ("MOUSE1 / MOUSE2  CLASS") |
| mv_brief_spawn | text | | chosen deploy point ("DEPLOY  B BRIDGE   R") |
| mv_brief_count | text | | countdown ("DEPLOY IN 7" / "ASSAULT IN 12" in the prep phase / "DEPLOYING") |
| mv_info | class | show | role / armory card (the right column; !help pages use `mv_help`) |
| mv_info_title | text | | card title |
| mv_info_l1 | text | | card line 1 |
| mv_info_l2 | text | | card line 2 |
| mv_info_l3 | text | | card line 3 |
| mv_info_l4 | text | | card line 4 |
| mv_info_l5 | text | | card line 5 |
| mv_info_foot | text | | card footer |
| mv_help | class | show | !help / !controls popup (overhaul 1): a compact card in the right column, over `mv_info` (helpPopup in 70_hud.js; hidden when the info card is re-shown after it) |
| mv_help_title | text | | popup title ("COMMANDS  1/3") |
| mv_help_l1 | text | | popup line 1 (at most 34 characters) |
| mv_help_l2 | text | | popup line 2 |
| mv_help_l3 | text | | popup line 3 |
| mv_help_l4 | text | | popup line 4 |
| mv_help_l5 | text | | popup line 5 |
| mv_help_foot | text | | popup footer ("!help 2  /  !help 3") |
| mv_banner | class | show | big banner after deploying / round end |
| mv_banner_title | text | | banner title |
| mv_banner_sub | text | | banner subtitle |
| mv_announce | class | show | big centre announcement (overhaul 1, `announce()` in 70_hud.js): captures, losses, phases, last tickets |
| mv_announce | swap | pop1, pop2 | the drop-in animation; alternated on every announcement so it replays (an animation replays only when its name changes) |
| mv_announce | swap | an_good, an_bad, an_neutral, an_warn | tone as this player sees it: rules and title colour |
| mv_announce | swap | bd_t, bd_ct, bd_n | badge: the PAVN / US emblem, or the neutral compass star |
| mv_announce | swap | ltr_a, ltr_b, ltr_c, ltr_d, ltr_e | a flag badge with that letter over the emblem (none = the emblem) |
| mv_an_title | text | | announcement title (46 px, about 20 characters) |
| mv_an_sub | text | | announcement subtitle |
| mv_toast | class | show | short message, lower centre |
| mv_toast_text | text | | toast text |
| mv_prompt | class | show | "[E] ..." interaction prompt |
| mv_prompt_text | text | | prompt text |
| mv_status | class | show | class tag, one line at the left (overhaul 4; hidden while flying / on a gun / at the sight) |
| mv_st_role | text | | class + weapon ("RIFLEMAN  M16A1", "PILOT  FIVE-SEVEN", "+ FRAGS" with the pouch) |
| mv_hold | class | show | hold-USE progress (fire mission, gun repair) |
| mv_hold_text | text | | what is being held, at most 2 words ("FIRE MISSION", "REPAIRING") |
| mv_hold_bar | swap | p0..p20 | progress fill, p20 = complete |
| mv_obj | class | show | objective strip, top centre (always on: briefing room, alive, dead) |
| mv_obj | swap | me_t, me_ct | the "YOU" caret under this player's side's ticket well |
| mv_phase | text | | round phase in the clock tab ("PREPARE" / "BATTLE" / "ROUND OVER") |
| mv_phase | swap | ph_prep, ph_battle, ph_end | phase colour (amber / cream / red) |
| mv_flag_a | swap | own_n, own_t, own_ct | flag A owner colour (neutral / T / CT) |
| mv_flag_a | swap | cap0..cap10 | flag A capture progress fill, cap10 = about to flip |
| mv_flag_a | swap | capt_t, capt_ct | which team's colour the progress fill has |
| mv_flag_a | class | contest, here | contest = both teams inside (blink); here = this player is inside its radius |
| mv_flag_b | swap | own_n, own_t, own_ct | flag B, as flag A |
| mv_flag_b | swap | cap0..cap10 | |
| mv_flag_b | swap | capt_t, capt_ct | |
| mv_flag_b | class | contest, here | |
| mv_flag_c | swap | own_n, own_t, own_ct | flag C, as flag A |
| mv_flag_c | swap | cap0..cap10 | |
| mv_flag_c | swap | capt_t, capt_ct | |
| mv_flag_c | class | contest, here | |
| mv_flag_d | swap | own_n, own_t, own_ct | flag D, as flag A |
| mv_flag_d | swap | cap0..cap10 | |
| mv_flag_d | swap | capt_t, capt_ct | |
| mv_flag_d | class | contest, here | |
| mv_flag_e | swap | own_n, own_t, own_ct | flag E, as flag A |
| mv_flag_e | swap | cap0..cap10 | |
| mv_flag_e | swap | capt_t, capt_ct | |
| mv_flag_e | class | contest, here | |
| mv_fst_a | text | | flag A state tag under its badge ("CAPTURING", "BLOCKED 1/2", "CONTESTED", "REVERTING", "NEED 2", "") |
| mv_fst_a | swap | fs_t, fs_ct, fs_warn, fs_dim | tag colour: capturing side / blink red / grey |
| mv_fst_b | text | | flag B state tag under its badge ("CAPTURING", "BLOCKED 1/2", "CONTESTED", "REVERTING", "NEED 2", "") |
| mv_fst_b | swap | fs_t, fs_ct, fs_warn, fs_dim | tag colour: capturing side / blink red / grey |
| mv_fst_c | text | | flag C state tag under its badge ("CAPTURING", "BLOCKED 1/2", "CONTESTED", "REVERTING", "NEED 2", "") |
| mv_fst_c | swap | fs_t, fs_ct, fs_warn, fs_dim | tag colour: capturing side / blink red / grey |
| mv_fst_d | text | | flag D state tag under its badge ("CAPTURING", "BLOCKED 1/2", "CONTESTED", "REVERTING", "NEED 2", "") |
| mv_fst_d | swap | fs_t, fs_ct, fs_warn, fs_dim | tag colour: capturing side / blink red / grey |
| mv_fst_e | text | | flag E state tag under its badge ("CAPTURING", "BLOCKED 1/2", "CONTESTED", "REVERTING", "NEED 2", "") |
| mv_fst_e | swap | fs_t, fs_ct, fs_warn, fs_dim | tag colour: capturing side / blink red / grey |
| mv_tk_t | text | | T tickets (number) |
| mv_tk_t | class | bleed | T is bleeding tickets (enemy holds 3+ flags) |
| mv_tk_ct | text | | CT tickets (number) |
| mv_tk_ct | class | bleed | CT is bleeding tickets |
| mv_tkbar_t | swap | w0..w20 | T ticket bar width, w20 = full |
| mv_tkbar_ct | swap | w0..w20 | CT ticket bar width |
| mv_clock | text | | clock "m:ss" of the phase (prep countdown, battle clock, time to the next round) |
| mv_fly | class | show | helicopter instruments (anyone aboard) |
| mv_fly | swap | seat_pilot, seat_gunner, seat_rider | which seat this player has (pilot = the helmet sight `mv_hm_*`, no dash; gunner / rider = the dash) |
| mv_hm_roll | swap | x0..x143 | helmet sight: ladder roll, rotateZ((N - 72) x 2.5 deg), x72 = level, N = round(-roll / 2.5) + 72 (signed: no 0/360 seam). Cockpit view: the camera's roll (0); chase view: the airframe's |
| mv_hm_bank | swap | x0..x143 | helmet sight: bank pointer over the fixed bank scale, rotateZ((N - 72) x 2.5 deg), N = round(airframe roll / 2.5) + 72 (right bank = clockwise) |
| mv_hm_pitch | swap | y0..y70 | helmet sight: ladder pitch, 1 degree a step, y35 = level, N = 35 - camera pitch (nose up = horizon down), conformal at FOCAL 720 |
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
| mv_n_asi | swap | a0..a71 | airspeed needle (a0 = 0, full scale 300 degrees = 100 km/h... see CONFIG.HUD.ASI_MAX_KMH) |
| mv_n_alt | swap | a0..a71 | radar altimeter needle (one turn = 100 m) |
| mv_n_vsi | swap | a0..a71 | vertical speed needle (a0 = level, +-135 degrees = +-10 m/s; a45..a71 = descending) |
| mv_hdg | swap | h0..h71 | heading tape position, hN = heading N x 5 degrees (0 = north) |
| mv_hdg_txt | text | | heading "045" |
| mv_alt_txt | text | | radar altitude in metres |
| mv_spd_txt | text | | airspeed km/h |
| mv_heli_hp | swap | hp0..hp20 | airframe health bar, hp20 = 100 |
| mv_rtb | class | on | low-health "RTB" lamp |
| mv_rkt_txt | text | | rockets left ("RKT 28" / "RE-ARM" / "") |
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
| mv_ret | swap | x0..x159 | |
| mv_rety | swap | y0..y159 | |
| mv_lock | class | on | marker: locked target of the player's gun |
| mv_lock | swap | x0..x159 | |
| mv_locky | swap | y0..y159 | |
| mv_cep | class | on | predicted 50 % circle; make it a child of mv_locky, centred on the lock |
| mv_cep | swap | cep0..cep8 | circle radius: cepN = (N + 1) x 60 world units (scale to board pixels: board px / 12800 per unit) |
| mv_gpos | class | on | marker: the player's own gun |
| mv_gpos | swap | x0..x159 | |
| mv_gposy | swap | y0..y159 | |
| mv_imp0 | class | on | marker: last impact of the player's gun |
| mv_imp0 | swap | x0..x159 | |
| mv_imp0y | swap | y0..y159 | |
| mv_imp1 | class | on | marker: impact before that |
| mv_imp1 | swap | x0..x159 | |
| mv_imp1y | swap | y0..y159 | |
| mv_imp2 | class | on | marker: oldest impact shown |
| mv_imp2 | swap | x0..x159 | |
| mv_imp2y | swap | y0..y159 | |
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
| mv_pgun | swap | x0..x159 | column, 12 px a step, x80 = screen centre |
| mv_pguny | swap | y0..y90 | row, 12 px a step, y45 = screen centre |
| mv_pguna | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_pguna | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_prkt | class | on | sight mark: rocket pipper (drawSight) |
| mv_prkt | swap | x0..x159 | column, 12 px a step, x80 = screen centre |
| mv_prkty | swap | y0..y90 | row, 12 px a step, y45 = screen centre |
| mv_prkta | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_prkta | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_pfpm | class | on | sight mark: flight path marker (drawSight) |
| mv_pfpm | swap | x0..x159 | column, 12 px a step, x80 = screen centre |
| mv_pfpmy | swap | y0..y90 | row, 12 px a step, y45 = screen centre |
| mv_pfpma | class | far | far = dimmed |
| mv_pbore | class | on | sight mark: boresight / waterline (drawSight) |
| mv_pbore | swap | x0..x159 | column, 12 px a step, x80 = screen centre |
| mv_pborey | swap | y0..y90 | row, 12 px a step, y45 = screen centre |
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
| mv_msl | class | show | missile tone box over the crosshair (overhaul 2, missileState) |
| mv_msl | swap | ms_seek, ms_lock | seeker hunting (amber) / locked (red, blinking text) |
| mv_msl_txt | text | | "MSL  SEEKING" / "LOCK  -  FIRE" |
| mv_pmsl | class | on | sight mark: the missile seeker / lock cue (missileState, the shared sight grid) |
| mv_pmsl | swap | x0..x159 | column, 12 px a step, x80 = screen centre |
| mv_pmsly | swap | y0..y90 | row, 12 px a step, y45 = screen centre |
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
| `03_cfg_game.js` | overhaul 1, game track: `CONFIG.GAME` (phases, per-flag `FLAGS` need / time, `WAVE`, `CLASSES`, `BIPOD`, stings, `MOUNT_GEOM`) |
| `05_cfg_game2.js` | overhaul 2, game track: `CONFIG.AID` (aid stations), `PILOT_PISTOL`, `SKIN_KEY` / `SKIN_EVERY` / `CACHE_PROPS`, `MOUNT.BASE_FALLOFF`, `MOUNT.FLAG_TIE`, `GAME.CLASS_POPUP_SECS` |
| `10_util.js` | vectors, angle bases (`angleBasis`, `anglesFromBasis`, `anglesNear`), entity cache (`ent`, `need`, `fire`), HUD cache (`hText`, `hClass`, `hSwap`), effect pools, tracers, smoke screens, `hitscan`, `groundZ` / `approxGround` |
| `20_players.js` | player state `P(slot)`, roles (`chooseRole`, `requestRole`), kits (upgrade kits only once unlocked) and the AT rocket trigger (`atCfg`: per side), grenades kept through seats, uniforms, deploy points, `deploy` |
| `25_weapons.js` | batch G (docs/WEAPONS.md): requisition points (`reqEarn`, assists from `OnPlayerDamage`, bounty), `reqBuy`, the armory card at a rack (F / E), the frag pouch, `botBuy`, the REQ HUD row, round / disconnect ledger (`reqNewRound`, `reqRemember`, `reqRestore`) |
| `30_heli.js` | helicopters: pose to entities, seats and cameras, boarding / leaving / fast-rope, shared gun code (heat, tracers), rockets, damage, crash, wreck, respawn, the flight model `tickHeli` |
| `40_arty.js` | guns (laying, loading, firing, recoil, disable / repair), shells, `blast` (damage + assist split), fire missions, each gun's sight (overhaul 4: `enterBoard` / `tickBoard` / `leaveBoard`, `sightFields` for the HUD), auto-load while manned, hand load, the battery prompts for any soldier (`tickBattery`) |
| `50_mounted.js` | emplaced guns: gunner at the grips (`mountGeom`, `mountGround`, `mountStandPos`), sight camera, `mountAimPoint` (convergence), the sight (`uiSight`) |
| `60_conquest.js` | round phases (`game.phase` prep / battle / end, `game.phaseEnd`), flags (`need`, `att`, `state`), tickets, bleed, waves (`wavePeriod`, `waveDeploy`), defences, the win screen data (`game.end`, `endData`), round end and its fallbacks |
| `70_hud.js` | role cards, objective bar, instruments, board, status box |
| `80_ambient.js` | occasional far-off cosmetic burst |
| `85_ai.js` | bot director, AI pilot / gunner / battery crew, infantry bot deploy choice and leash (DESIGN lists bots under `90_main`; split out for size) |
| `90_main.js` | roster, think loop (try/catch per player and per helicopter, `SetNextThink` first), events, chat, damage guard, per-minute script-time log, `globalThis.__mvDebug` |

One think per tick: load points (first tick of a round) -> roster -> AI director and AI pilots' stick inputs -> every player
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
- Requisition (batch G, docs/WEAPONS.md): kills 10, assists 5, captures 15, bounty +5, helicopter 25, gun knocked out 10, FO assist /
  repair 5 (x1.3 for a side 60+ tickets behind), cap 100. Spent on `UNLOCKS` (round-long: frag pouch 20, shotgun 30, carbine 35, sniper 45)
  at a rack (F opens the armory card on `mv_info`, F steps, E buys) or by `!armory <id>` anywhere (a primary is issued at the next rack /
  deploy). Kept through death and a team switch (unlocks are side-neutral); a new round clears unlocks and keeps 30 REQ; a disconnected
  player's points and unlocks wait 15 min under his name; reload carries them. Bots buy one thing at deploy (`BOT_BUY`). Overhaul 4: the
  points are not on the HUD; they show on the armory card title ("ARMORY   n POINTS"), a rack prompts "F  ARMORY" only while an upgrade
  is affordable, and one toast "UPGRADE READY - F AT RACK" says so once per upgrade per round (`reqAffordable`, `drawReq`, `p.reqTold`).
- Chat: `!help [2|3]` / `!commands` (pages of the help popup, `helpPopup`), `!controls` / `!keys` (the keys
  for the seat, gun or battery the player is on, same popup), `!infantry` / `!air` (overhaul 4: the RIFLEMAN / PILOT class, at once at the base or in the briefing room, else at the next deploy; `!artillery` only says to walk to the battery), `!rifle !mg !at`,
  `!class <rifleman|assault|support|sniper|rto|at>` (also `!assault` etc.), `!roles`, `!spawn <a-e|base|heli>`, `!pos` (a toast), `!uniform`,
  `!bots <n>`, and `!swap` = next free seat in a helicopter, or the next kit at an arms rack. Any other `!word` answers "Unknown command:
  !help lists them". The first deploy shows a toast about `!help`. Overhaul 1 chat diet: `say` is server-wide, so per-player answers
  go to the HUD; chat only for a player whose HUD is not up (one short line, `GAME.HELP_FALLBACK_GAP` / `CAPTURE_FALLBACK_GAP`).
  `CHAT.HELP` / `CHAT.CAPTURES` true bring back the playtest-1 chat lines (the `pt1` / `review2` mock pieces expect them: run those with
  `cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true` until the mock is updated). Server chat lines (`sayLater`) go out one per `CHAT.SAY_GAP` s.
- Overhaul 1 game flow (DESIGN 3.4): `game.phase` prep -> battle -> end. Prep (`GAME.PREP_SECONDS`, `PREP_FIRST` on the map's first
  round) holds every deploy to `game.phaseEnd` and locks the flags; the round clock (`game.start`) starts with the battle. Announcements
  go through `uiAnnounce(p, title, sub, kind, secs)` (the HUD track's `announce`, else the old banner, only to a screen that is up), the
  win screen through `uiEnd(p, endData(p))` every `END_EVERY` s inside `END_DELAY`. Sound stings: `sting("mv.cap_us")` etc. fire
  `mv_snd_<event>` (or the `_a` / `_b` pair) when the map has them; `GAME.STINGS false` skips the lookups (the mock fails on a missing
  entity outside its OPTIONAL list: run with `cfg.GAME.STINGS=false` until `/^mv_snd_/` is added there).
  Flags carry `need` (men needed; 1 while the side has under `NEED_FULL` infantry, `flagNeed`), `att` (attackers counted), `n` (men per
  side, `{2, 3}`) and `state` (`idle` / `capturing` / `blocked` / `contested` / `reverting`). Players carry `cls`, `rk` / `caps` / `defs` /
  `rdeaths` (this round), `bipod`, `deployAt` (the wave). Damage guard: a weapon held by a seated player (helicopter, emplaced gun, board)
  never hurts anyone; the script's own damage passes (`scriptHurting`).
- HUD (playtest 1): a client gets HUD calls once it is ready (`OnPlayerActivate`, or `HUDRUN.READY` s after first seen); a call that
  throws holds back only that player (1-8 s, doubling), then his screen is reset and sent again; several players failing together back
  off the layout. Nothing switches the HUD off for good (pass 1 did, after 20 throws).
- Flags (playtest 1): the cloth runs up and down the pole with the capture (`drawPole`, pose sequences `flag_00..20` of
  `models/mv/flag_pole/flag_pole.vmdl`, built by `tools/mv_flag_anim.py`; `SetAnimationLooping` + `SetIdleAnimationLooping`, `Skin` for the
  colour): the owner's flag comes down over the first half of an enemy capture, the taker's goes up over the second; a neutral flag hangs
  white at the foot. A player in a circle sees "CAPTURING B BRIDGE 45%  x2" / "B BRIDGE NEEDS 2 MEN (1/2)" / "BLOCKED" / "DEFENDING" /
  "CLEARING" / "CONTESTED" / "HOLDING" in the prompt box. Captures are announced on the HUD (chat: `CHAT.CAPTURES`). The capture circle is centred on `mv_flag_<id>`, else the pole, else the layout point (logged at load).
- Helicopter weapons (playtest 1): Apache pilot MOUSE1 rockets, MOUSE2 the chin gun at his crosshair while the gunner seat is empty;
  Mi-8 slick pilot MOUSE1 the A-12.7 nose gun (`PILOT_GUN`); Mi-8TV pilot MOUSE1 rockets; gunner seats MOUSE1. Impact puffs where rounds
  land, tracers every 2nd round, the seat's controls on the instruments' info line, a card on boarding, a toast when a trigger can't fire.
  The Apache's rotors: `SetAnimationLooping` / `SetIdleAnimationLooping` `idle` / `spin_slow` / `spin`, `SetPlaybackRate` to spool.
  `/` works as well as `!`. `!bots <n>` is a vote (review 3): it takes effect when more than half of the humans on the server have
  asked for the same number within `BOTS_VOTE` (30) s; a player alone on the server is a majority by himself. `BOTS_CHAT false`
  switches it off.
- Bot takeover (`Instance.OnBotControl`, `bot_controllable`): a dead human who takes over a bot of his side plays its pawn as a
  deployed infantryman where it stands. If the bot was an AI pilot / gunner / crewman, it gives up its role, seat, gun crew and
  helicopter at once (pawn back to full size, unfrozen) and the director picks another bot. The script reads the controlled pawn
  through `GetControlledBotPawn()` and keeps the bot's own record idle until the takeover ends (the pawn dies, the round ends, the
  human leaves). Assumed, not seen in CS2: the event fires on both take and release.
- A helicopter the AI brings home for a human who asked (`!air`): in the briefing room or at the base he goes to it at once; out in
  the field he is no longer teleported: it is his, it waits on its pad, and he deploys at it next life (or walks back).

## CONFIG guide

| Section | What to tune |
|---|---|
| `LOBBY_*`, `ROLES` | briefing time; `ROLES.ARTY_CREW` (overhaul 4: the old role draw is gone; humans are infantry, a PILOT is a class) |
| `KITS`, `PISTOL`, `AT`, `AT_TEAM`, `BULLET_VS_HELI` | weapon classes per team, kit limits (`share`, `per`, `unlock`), the AT rocket (`AT_TEAM[3]`: the US M79's speed, gravity, blast, reload), rifle damage to helicopters |
| `REQ`, `UNLOCKS`, `UNLOCK_ORDER`, `UNLOCK_ALIAS`, `BOT_BUY` | batch G: points per deed, cap, carry into the next round, catch-up, disconnect keep time; the upgrades (cost, kit or perk); bot purchases |
| `UNIFORMS*` | models per team; only applied when an `mv_cache_N` prop holds that model. Overhaul 2: the fallback of `CONFIG.SKINS` (see "Overhaul 2") |
| `AID`, `PILOT_PISTOL`, `SKIN_*`, `MOUNT.BASE_FALLOFF`, `MOUNT.FLAG_TIE` (`05_cfg_game2.js`) | overhaul 2: aid stations (cooldown, capture gift, pilots, bots' heal, reach), the pilots' side arm per side, which skin list a class wears, base guns' damage on men by range, flag guns (see "Overhaul 2") |
| `CONQUEST` | tickets, bleed, capture time, round length, round-end fallbacks; `POSES`, `POSE_RATE`, `POSE_ANIM` / `POSE_IDLE`: the flag on its pole |
| `CHAT`, `HUDRUN` | chat pacing, legacy chat (`CAPTURES`, `HELP`); HUD readiness and back-off after a failed call |
| `GAME` (`03_cfg_game.js`) | overhaul 1: `PREP_SECONDS` / `PREP_FIRST`, announcement times, `LAST_TICKETS`, `FINAL_WARN`; `FLAGS` (per-flag `need`, `time`), `NEED_FULL`, `DEFEND_*`; `WAVE`; `CLASSES` / `CLASS_ORDER` / `RTO_ONLY_ARTY` / `BOT_RTO`; `BIPOD`; `STINGS`; `MOUNT_GEOM` (per kind `standBack`, `camBack`, `camUp`, `hide`; `LAYOUT.models.<kind>.stand_back / cam_back / cam_up / hide` override it), `MOUNT_FOLLOW`, `MOUNT_SIGHT_EVERY` |
| `HELI` | flight feel (collective, pedals, cyclic `ACCEL`, tilt), landing limits, collision, crash, pad service, boarding and rope limits, camera, rockets; `ABANDON` (an empty helicopter left in the field is fetched to its pad after this long), `FETCH` (3 s: the same when its own pilot is alive, on foot and back on his pad: review 2) |
| `HELI_MODELS`, `HELI_KINDS`, `WRECK_YAW` | per model: nose yaw, rotor size, seat / exit / pod / gun offsets, gun cone and damage; which model sits on which pad. These are **defaults**: `LAYOUT.models` (written into `out/layout.json` by `tools/mv_models.py` from the models the map was built with; the Apache block comes from `out/apache.json`) overwrites nose yaw, rotor radius, hub / tail hub, seats, exits, pods and the gun's muzzle / camera / cone in `heliModel()`, the pad list in `heliKind()` and the hulk's yaw in `wreckYaw()`. To change a seat or a hub, edit `mv_models.py`, re-run `make_map.py` (or `python -c "import layout; layout.export('../out/layout.json')"` in `tools/`) and rebuild the script. Damage, rate of fire and heat stay in CONFIG. Without a `models` block the old `LAYOUT.apache` / `HUDDATA.apache` route still works |
| gun pivots | `40_arty.js` measures each tube's trunnion from the `mv_tube_*` prop's place on its carriage (fallback `LAYOUT.models.howitzer / rocket .trunnion`); `50_mounted.js` takes the pintle from the `mv_mount_N` origin and the muzzle distance from `LAYOUT.models.<kind>.muzzle` (fallback `MOUNT.MUZZLE`) |
| `ARTY`, `BOARD` | shells, spread, flight time, laying speed, counter-battery, missions, board size; overhaul 4: `GUNS` (T 3, CT 2), `AUTO_LOAD` (s per round while manned), `SEAT_OFF` (sight seat fallback per side = `tools/mv_entities.py` `GUNSEAT_OFF`), `BEEHIVE.AUTO`; `AI.CREW_RAIL` (rockets a bot crew waits for) |
| `MOUNT` | emplaced gun kinds, cone, heat; `SOUND_EVERY` (1: a report per round) |
| `POOL` | pool sizes: must match the map |
| `BOTS_ON`, `BOT_QUOTA*`, `BOTS_CHAT`, `BOTS_VOTE`, `AI` | bots on/off and quota (`bot_quota_mode fill`); `!bots` on/off and its vote window; `MIN_HUMANS_FOR_ROLES`, how many AI pilots / gunners / crews, their reaction times and spread, leash times; `PAD_HOLD` and `REARM_GO` (an AI pilot lifts off from its pad once repaired with this share of its rockets back, after at least `PAD_HOLD` s; the rotor keeps turning on the pad) |
| `AI.PLAN` | where infantry bots deploy (review 3, `teamPlan` in `85_ai.js`): per side a weight per flag, refreshed every `EVERY` s. Own flag under attack `DEFEND` x (1 + capture progress); own quiet flag `GARRISON`; neutral / enemy flag `NEUTRAL` / `ATTACK` x exp(-distance from the side's nearest deploy point / `REACH`), x `PUSH` for the enemy flag nearest the side's front (`BLEED_PUSH` while the side is being bled), never under `FLOOR`; x pace = (our run / the enemy's run to it)^`PACE`, clamped to `PACE_MIN`..`PACE_MAX` (the side that reinforces a flag more slowly sends more men to it); x (1 + `HUB` x centrality^`HUB_EXP`). A deploying bot is sent to the flag the plan is shortest of (weight share x bots - bots already sent there) and deploys at that flag if it holds it, else at its held flag nearest it, else the base. A held flag with enemies within `SAFE` u (more than `SAFE_FRIEND` x our men there) is not a bot deploy point; `SAFE_BLED` is that radius while the side is being bled, `SAFE_CROWD` while the side has enough humans that the AI roles are off (there the bots reinforce the humans' fight). AI pilots patrol by the same weights, and stay away from flags inside the arc of an enemy-manned emplaced gun (`AI.MOUNT_AVOID`); an AI pilot whose helicopter is lost takes a free one standing on its pad. AI gunners pick the emplaced gun whose arc covers a flag |
| `SPAWN_PROTECT`, `BASE_RADIUS`, `AFK`, `FEED` | deploy cover (ends with the first shot); where a role change is immediate; AFK time; event-feed lines |
| `CVARS` | server settings sent on activate (all on Valve's Workshop command allow list, checked against pak01 on 12 Nov 2026) |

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
  `UNIFORM_DELAY` after the reset). `!uniform` still takes it off. The model of a slot: `list[slot % list.length]`.
- **Pilots' side arm**: role `air` gets `PILOT_PISTOL` (CT `weapon_fiveseven`, T `weapon_tec9`) instead of the era pistol, at every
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
- `applySkin` takes `p.stockModel` again at every spawn that shows a non-skin model, and a team switch clears it: `!uniform` no longer
  puts the other side's agent on (90_main also checks the pawn's team before SetModel).
- `drawAid(p, pawn)` sends `aidState(p, -1)` (pill hidden) while the player carries a medi-shot or his side holds no flag with a station.
- `classCard` passes `CONFIG.HUDCFG.CLS.LINES` (6) lines: ASSAULT with a note kept its limit line cut before.
- `pilotKit` swaps the era pistol for the pilot pistol only when the pilot pistol is really held (a refused class keeps the era pistol).
- Missiles and engine sounds: docs/HELI_SIM.md "Missiles" and "Sound" (fix pass rows).

## Tests

```
node tools/build_script.mjs
node test/mock.mjs 32 600      # 22 humans in every role + 10 infantry bots, every set piece, coverage table (a feature at 0 fails)
node test/mock.mjs 4 600       # 4 humans vote "!bots 14": AI pilot / gunner / crew must act and yield seats
node test/mock.mjs 64 600 humans=32                       # full server: 32 humans + 32 bots
node test/mock.mjs 32 300 scenario=churn|edge|reload
node test/mock.mjs 32 450 scenario=restart                  # (overhaul 1: prep, waves and the 14 s end make a round longer: 450 s for 4 rounds)
node test/mock.mjs 32 300 scenario=edge piece="shot down"  # one bug class alone (piece= matches set-piece names)
node test/mock.mjs 32 450 scenario=review2 humans=4         # review pass 2's bug classes (docs/REVIEW_SCRIPT_2.md)
node test/mock.mjs 32 450 scenario=review3 humans=4         # review pass 3's fixes (REVIEW_SCRIPT_2.md "Round 3")
node test/mock.mjs 12 240 scenario=pt1 humans=4             # playtest 1 (docs/FIX_PT1_S.md); add script=out/pt1/before_pt1.js: 11 failures
node test/mock.mjs 14 300 scenario=weapons humans=6         # batch G (docs/FIX_PT1_G.md): requisition, armory, upgrades kept / cleared, launchers, bots
node test/mock.mjs 32 450 scenario=review3 humans=4 script=out/review3/before_review3.js   # the same against the build before
node test/mock.mjs 12 240 scenario=pt1 humans=4 cfg.CHAT.HELP=true cfg.CHAT.CAPTURES=true cfg.GAME.STINGS=false   # overhaul 1: pt1 with the legacy chat
node test/mock.mjs 32 200 scenario=overhaul1 humans=20       # overhaul 1 (docs/OVERHAUL_1.md): round phases, waves, DoD capture rules, !help popup, HUD budget, emplaced gun, door gunner, autorotation, end screen
node test/mock.mjs 32 420 scenario=overhaul2 humans=20      # overhaul 2 (docs/OVERHAUL_2.md): one helicopter a side + respawn, missiles (lock, homing, command guidance, re-arm), Mi-8TV MOUSE2 gun, pilot pistols / medi-shot, aid stations, class skins, !class popup with no chat
node test/mock.mjs 1 1 scenario=heli                        # the sim flight model's own harness (test/mock_heli_sim.mjs; also runs on its own)
node test/mock.mjs 32 600 'cfg.HELI.MODEL="arcade"'         # overhaul 1: the old flight model still runs (the fallback switch)
node test/sim_balance.mjs 40 32                             # many seeded rounds, real CONFIG: balance report (about 1 min per set)
node test/sim_balance.mjs 40 32 seed0=1001 set=bots         # a second seed set, to check a tuning is not fitted to the first
node --cpu-prof test/mock.mjs 64 300 humans=32             # hot spots
npx tsc -p test/tsconfig.json
python create/test/api.py --strict --check <full path>/out/addon/maps/scripts/mg_monsoon.js   (from cs2mapping)
sh create/test/tscheck.sh <same path>
```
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
a human joining a gun an AI crewman runs, the `!bots` vote, a helicopter the AI brings home for a human out in the field, a human
taking over an AI pilot / crewman / gunner bot and the takeover ending), `arty4` (overhaul 4 track A, 32 players, `humans=20`: a rifleman sits at
a gun, it loads itself, one MOUSE1 lays and fires; a second soldier loads by hand; two guns on two targets; a forward observer's
mark opened / cycled with R / snapped by MOUSE1 and credited; a PILOT gets the pilot seat and a rifleman a gunner seat; an AI crew
fires and gives way to a soldier). Set pieces of the default run: kits and limits, marksman, Beehive, smoke vs gunners and observers, AT vs
helicopter, counter-battery and repair, fire missions and flashes on the board, flight envelope (soft / hard / crash landings,
soft wall, ceiling, wreck, pad repair / re-arm), spawn modes (flag, aboard, deploy cover), fast-rope, helicopter gun, belt reload,
AFK gunner, AFK pilot in the air, late join, two E on one seat, role change deferred in the field.
Every run takes each entity class's inputs from CS2's own FGDs (`game/core/*.fgd`, `game/csgo/*.fgd`; a hand table when the game is not
installed) and FAILS on an input the class lacks or an animation input that names no sequence of the entity's model (playtest 1: the
mock allowed `SetAnimation`, which CS2's `prop_dynamic` does not have). `pt1` (humans=4): HUD up for everyone with a client that loads for
25 s while its HUD calls throw (`hudthrow=1`) and a host that never gets `OnPlayerActivate`; a lone man at a neutral flag's visible pole
takes it in the real 15 s (cloth up the pole, prompt, chat line); `!help` / `!commands` / `!controls` / an unknown command; the Apache's
rotor sequences and both pilot guns in the air (impact puffs, gun box, hint line); a report per round on an emplaced gun. `overhaul1` (32 players,
humans=20; docs/OVERHAUL_1.md): prep -> battle (nobody deploys in prep, everyone at once at the assault, the round calls), `!help` as
the paged popup with no chat line, a need-2 flag (one man BLOCKED 1/2 and the NEEDS 2 MEN prompt, two capture, an enemy makes it
CONTESTED and freezes it, the CAPTURED / LOST announcements, a defender blocks an owned flag), wave reinforcements (two men killed 1 s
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
`test/sim_balance.mjs` passes `cfg.*`, `move.*`, `spawnflip.*`, `ttk`, `engage`, `helihits`, `script`, `fwd` through, and takes
`seed0=<n>` (first seed; seeds are seed0 + 7 i), `set=bots|mixed|both`, `md=1`. Its report also gives captures per flag by side,
the rounds in which both sides took each flag, contested seconds, and where the AI pilot's time goes (flying, pad repair / re-arm /
hold, helicopter dead, bot dead or briefing). The mock uses `out/entities.json` and the real HUD xml/css when they exist (otherwise it synthesises the
entities from layout.json) and checks the HUD against the contract above. Default runs use 30 tickets (40 before overhaul 1; restart: 5; overhaul1: 400, it ends its own round) and 8 s captures
so rounds end inside the run; `mode=balance` (sim_balance) uses the real CONFIG.

## Simulated vs NOT YET TESTED IN CS2

Simulated (mock engine, 12 Nov 2026, review pass 1): role and spawn flow, kits and limits, marksman, captures, tickets, round end
and both restart paths, script reload, human and AI flight (take-off, patrol, rocket runs, pad landings, repair, re-arm), the
flight envelope, boarding, fast-rope, door / chin / emplaced guns with belts, Beehive, smoke, AT rockets, the battery loop for
both sides, fire missions (four at once), flashes, counter-battery and repair, the bot leash and bot AT men, seat hand-over from AI
to humans, AFK, late join, slot reuse, team switches, HUD ids. `tsc`, `tscheck` and `api.py --strict` clean. Every feature's count
is in the coverage table of `node test/mock.mjs 32 600`.

Not yet tested in CS2 (every item is an assumption):
- `GameRules.TerminateRound` with `mp_ignore_round_win_conditions`, and whether `AddTeamScore` shows on the scoreboard.
- `SetAnimationLooping` / `SetIdleAnimationLooping` / `SetPlaybackRate` on the Apache (its rotors) and on the flag poles (the 21 poses; the
  0.3 s fade between them should read as the cloth sliding); `Skin` on the flag poles; particle `Start` / `Stop` re-triggering (the impact
  puffs reuse the dirt particles of the explosion pool).
- Whether a HUD call for a client still loading throws or is lost; `OnPlayerActivate` for a listen-server host. The script copes either way.
- Batch G: the addon's `scripts/weapons.vdata` overriding the stock entries for this map (stats, the M1911 / M14 / M21 models in first and
  third person, the stock animations on them); F (`LOOK_AT_WEAPON`) read at a rack while CS2 plays the inspect animation; the frag pouch
  (one HE + one smoke) against CS2's grenade limits; bots using a sniper rifle / shotgun the script hands them; the M79's lob in a
  player's hands (the script's projectile under real gravity); a rejoining player keeping his name (the ledger key).
- `mv.mount_gun` naming the game's own `sounds/weapons/m249/m249_0N.vsnd` from an addon event (compiled; the sound itself unheard).
- Moving a parked pawn (`MOVETYPE_NONE`, scale 0.02) every tick under a `FOLLOW_POSITION` / `CONTROLLED_POSITION` camera
  on a helicopter; restoring the camera parent; what CS2 bots do while parked in a seat.
- `OnGunFire` for `weapon_taser` and re-giving the Zeus.
- Bullets reaching `OnBulletImpact` with the helicopter as `hitEntity` (needs collision on a `model_archetype ""` prop).
- The loader's speed cap by velocity teleport; the rope's fall-speed cap; `pawn.Reset()` in the self-restart path.
- The assist rule behind the loader / observer damage share (inherited from mg_trenchwarfare, unverified there too).
- Flight feel, and AI altitude over the real terrain: layout.json has no height samples, so `approxGround` guesses from the
  bases and the karst list, backed by a look-ahead trace; a `LAYOUT.terrain = { x0, y0, cell, nx, ny, z[] }` grid is used if exported.
- Script time on a server: the mock measured 0.09-0.11 ms/tick average, max 5.8-7.4 ms, at 64 players (32 humans + 32 bots), its
  own trace stand-ins included. The per-minute `perf:` console line reports the real figure.
- Balance: `test/sim_balance.mjs` runs the script's own vehicles, guns and AI against a rate model of the infantry fight; T/CT
  fairness in bot-only matches is decided by who reaches flag B first (geometry), see docs/REVIEW_SCRIPT_1.md.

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
