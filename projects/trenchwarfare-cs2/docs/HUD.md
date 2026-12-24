# mg_trenchwarfare HUD

AI-generated (Claude) for skink52. Remaster step 8 (12 Nov 2026). Status: **simulated** (layout check `tools/hud_check.py`, the mock
engine reading the same xml / css). Nothing in this layout has been compiled or seen in CS2 yet. How it is built, the art and what
only CS2 can confirm: [PRESENTATION.md](PRESENTATION.md). Names shared with the map and the script: [CONTRACT.md](CONTRACT.md).

## The pack limit: layout copies and a byte budget (10 Dec 2026)

CS2 packs a `custom_hud_layout` entity's state into about 16 KB: its panel-id and class-name tables (never freed), about 4 bytes per
switched-on (player, panel, class) and every text it holds for every player. Over that it crashes the server in PackEntity (seen on Space
Racer and IRONFRAME; `docs/reference/cs2-gotchas.md`). Measured in the mock before the fix, one layout for every human: ~12.3 KB with 10
humans, ~21 KB with 22, ~31 KB with 42; most of it texts of panels that were hidden (brief, info card, score lines). Now:
- **12 copies** of the layout (`tw_hud`, `tw_hud2..12`, chain stage 8h_hud, `tools/patch_hud.py`, all on the same xml); each human is put
  on the copy with the fewest players when he first needs one (`hudOf`) and keeps it until he leaves. 42 humans: fullest copy ~4.9 KB.
- **Hidden groups hold no text** (`HUD_KIDS`): while a panel group is not shown its texts are sent as "" and only remembered; showing it
  sends them. One copy with 22 humans: 21 KB -> 11.4 KB.
- **A byte budget per copy** (`CONFIG.HUD_PACK_BUDGET` 12500, the script's own estimate, matching the mock's): a send that would take a
  copy over it is held (`stats.hudHeld`, one console line `[tw] HUD byte budget`), never sent. The mock fails a run over 14000.
- **Lost sends**: HUD sends to a client that is still loading are dropped by CS2, and the script's cache would think they arrived. The
  player's HUD is reset (`ResetForPlayer` on every copy, cache cleared) on OnPlayerActivate, on a team change, at round start and when he
  leaves; it is redrawn from his state on the next tick. Mock: `hudwipe=1` drops sends while a client loads and compares every screen
  with the cache (`screens checked, wrong 0`); a build without the activate reset fails it.

## Failsafe: nothing stays on screen (13 Dec 2026)

skink52 saw the orders sheet ("MORTAR CREW ... Moving up in 0s") stay up after joining. The cache only sends changes, and once a
player was deployed nothing sent the sheet's hide again, so one hide that never took effect (a client still loading, a copy missing on
that tick, a deploy that threw and left the player in the briefing room with the sheet redrawn every tick) left it up for good.
`hudGuard` (40_hud), every tick for every human, sends hides past the cache, on every layout copy (`hudForceOff`), whenever the game
state rules a panel out; settings `CONFIG.HUD_FAILSAFE`:
- **orders sheet**: off once deployed or dead; off `BRIEF_OVER` (3) s past the deploy time; a hard stop after `BRIEF_MAX` (20) s shown
  in a row, latched until the next spawn. The briefing loop no longer shows it past the deploy time or while a failed deploy is retried.
- **deploy that throws**: logged (`[tw] error in deploy N`), `stats.deployFails`, retried every second with the sheet down; after 3
  failures the player goes in as a rifleman.
- **flight panels and sights** off when not flying; **plotting board** off the sight; **gas tint** and **prompt** off while dead;
  **info card, toast, banner** at most `TIMED_OVER` (2) s past their time.
- **scrub**: every `SCRUB` (10) s each top-level panel the cache has hidden is hidden again on the player's copy (`stats.hudScrubs`): a lost
  hide lasts 10 s at most.
- **resync**: `RESYNC` (2) s after a human's first deploy his whole HUD is reset and redrawn once.
- The gas tint is re-sent while in a cloud (a HUD reset inside one had left it off).
Console: `[tw] HUD failsafe: <panel> hidden for slot N (<why>)` once per player; `stats.hudForced`. Mock scenario `hudstuck`: a lost
hide of the sheet at deploy, a deploy that throws twice, a countdown that never ends, a lost toast hide; each must clear.

## HUD contract

Every panel id the script writes, how, and the classes it switches. `tools/tw_hud.py` reads the table between the markers and exits 1
if the layout lacks an id, if a class has no css rule, if the script (`src/modules/*.js`: `hText`, `hClass`, `hSwap`, `placeMarker`)
writes an id that is not in the table, or if a table id is no longer written by the script. `tools/check_contract.py` and
`test/mock.mjs` check the script against the same xml / css independently.

Kinds: **text** = `hText` (dialog variable `v` of a `{s:v}` Label, `SetDialogVariableStringForPlayer`); **class** = `hClass`
(`SetHasClassForPlayer` on / off); **swap** = `hSwap` (one class of a group at a time: marker steps, needle angles, the map picture).
A step range `x0..x191` means every class from the first to the last. The layout has no other dynamic ids; static art has no id
except the containers named in the css (`tw_dash`, `tw_dashrow`, `tw_side`, `tw_counter`, `tw_lamps`, `tw_fly_help`, `tw_tside`, and the
four dial faces `tw_g_bank`, `tw_g_asi`, `tw_g_alt`, `tw_g_rpm`).

<!-- HUD-CONTRACT-BEGIN -->
| Panel id(s) | Kind | Classes / steps | Written by (module: function) | What it is |
|---|---|---|---|---|
| `tw_banner` | class | `show`, `pic`, `solo` | 90_main: thinkPlayer (5 s after `banner()`); 40_hud: banner (`solo`: no second line) | headline board under the score plank: the role after a deploy, a front headline when an area opens |
| `tw_banner_word` | swap | `w_rifleman`, `w_mortar_crew`, `w_pilot`, `w_marksman`, `w_the_wood_is_open`, `w_the_mines_are_open`, `w_stalemate`, `w_our_barrage`, `w_the_germans_take_the_front`, `w_the_germans_hold_the_front`, `w_the_british_take_the_front`, `w_the_british_hold_the_front`, `w_over_the_top`, `w_barrage_incoming` | 40_hud: hudTitle | the headline as a picture |
| `tw_brief_word`, `tw_st_word` | swap | `w_rifleman`, `w_mortar_crew`, `w_pilot` | 40_hud: hudTitle | the role as a picture |
| `tw_info_word` | swap | `w_rifleman`, `w_mortar_crew`, `w_pilot`, `w_mortar_crew_log`, `w_combat_roles`, `w_trench_warfare` | 40_hud: hudTitle | the card title as a picture |
| `tw_banner_title`, `tw_banner_sub` | text | | 40_hud: banner, headline | headline and its second line |
| `tw_score` | class | `show` | 80_score: drawScore | the score plank hung under CS2's clock, a slot sawn out of its top edge for CS2's round score and players alive |
| `tw_sc_l`, `tw_sc_r` | text | | 40_hud: hudScore (from 80_score: drawScore) | the points: British left, Germans right, as CS2's own counter; the names are in the picture |
| `tw_sc_sub` | text + class | `alarm` | 80_score: drawScore | under the slot: raid news or the limit; red (`alarm`) while enemy raiders are in our trench |
| `tw_brief` | class | `show`, `pic`, `aside` | 90_main: thinkPlayer (briefing room) | the orders sheet while waiting to move up |
| `tw_brief_role`, `tw_brief_l1`, `tw_brief_l2`, `tw_brief_l3`, `tw_brief_count` | text | | 90_main: thinkPlayer | role, three lines of orders, the countdown |
| `tw_status` | class | `show`, `pic` | 90_main: thinkPlayer; 60_air: drawFlight (hides it) | role card under the radar |
| `tw_st_role`, `tw_st_l1`, `tw_st_l2`, `tw_st_l3` | text | | 90_main: thinkPlayer | role and three status lines (rifle / streak / kills, crew / tube / mortar kills, lives) |
| `tw_toast` | class + swap | `show`, `low`; `z1..z3` | 90_main: thinkPlayer; 40_hud: hText (the slat's width) | one-line message low in the screen; `low` = under the plotting board |
| `tw_gas` | class | `show` | 79_gas: tickGas | yellow-green haze over the whole screen while the player is in a gas cloud (gas.png, drawn under every other panel) |
| `tw_toast_text` | text | | 40_hud: toast | the message (one line) |
| `tw_info` | class | `show`, `pic` | 90_main: thinkPlayer | orders card, right (role commands, `!roles`) |
| `tw_info_title`, `tw_info_l1`, `tw_info_l2`, `tw_info_l3`, `tw_info_l4`, `tw_info_l5`, `tw_info_foot` | text | | 40_hud: info, roleCard; 90_main: `!roles` | card title, five lines, footnote |
| `tw_prompt` | class + swap | `show`; `z1..z3` | 90_main: thinkPlayer; 40_hud: hText (the slat's width) | the context prompt (dressing station, ammunition box, table) |
| `tw_prompt_text` | text | | 90_main: thinkPlayer (from tickMortar / tickAir) | the prompt |
| `tw_target` | class | `show` | 70_mortar: drawSight; 90_main: thinkPlayer (hides it) | the mortar plotting board |
| `tw_tmap` | swap | `mt`, `mct` | 70_mortar: enterSight | the team's trench map (enemy line at the top) |
| `tw_ret`, `tw_lock`, `tw_imp0`, `tw_imp1`, `tw_imp2`, `tw_pit` | class + swap | `on`; `x0..x191` | 70_mortar: placeMarker | marker column: shown, and its step across (0 = left) |
| `tw_rety`, `tw_locky`, `tw_imp0y`, `tw_imp1y`, `tw_imp2y`, `tw_pity` | swap | `y0..y191` | 70_mortar: placeMarker | the marker inside its column: step down (0 = top) |
| `tw_spot0`, `tw_spot1`, `tw_spot2`, `tw_spot3`, `tw_spot4`, `tw_spot5` | class + swap | `on`; `x0..x191` | 76_spot: drawSpots (placeMarker) | men an aircraft of the crew's side spotted (red diamond, cream edge), nearest the target first |
| `tw_spot0y`, `tw_spot1y`, `tw_spot2y`, `tw_spot3y`, `tw_spot4y`, `tw_spot5y` | swap | `y0..y191` | 76_spot: drawSpots (placeMarker) | the spot marker inside its column |
| `tw_t_range`, `tw_t_grid`, `tw_t_tube`, `tw_t_state` | text | | 70_mortar: drawSight | range, grid square, tube state, what to do next |
| `tw_t_gas` | text | | 40_hud: hText (the GAS part of `tw_t_tube`) | the gas shell, on its own line |
| `tw_fly` | class | `show` | 60_air: drawFlight, endFlight | the flight instruments |
| `tw_n_asi`, `tw_n_alt`, `tw_n_rpm`, `tw_n_bank`, `tw_card` | swap | `a0..a71` | 60_air: drawFlight | needle / compass card turned by N x 5 degrees (`rotateZ`) |
| `tw_alt_drum`, `tw_hdg_txt`, `tw_ammo_txt`, `tw_fly_info` | text | | 60_air: drawFlight | altitude drum, heading, rounds left, lives / kills / re-arm line |
| `tw_bomb1`, `tw_bomb2` | class | `on` | 60_air: drawFlight | bomb lamps |
| `tw_gpip`, `tw_bring` | class + swap | `on`; `gx0..gx194` | 60_air: placeSight, drawSights, endFlight | pilot sights (pilot's screen only): gun pip, bomb ring; shown, and the x step from the screen centre (12 px, 97 = centre) |
| `tw_gpipy`, `tw_bringy` | swap | `gy0..gy88` | 60_air: placeSight | the sight's y step (12 px, 44 = centre) |
| `tw_gpipa`, `tw_bringa` | swap | `far`, `edge`, `d0..d7`, `s0..s3` | 60_air: placeSight, drawSights | the sight's art: `far` (guns on nothing in range), `edge` + `d0..d7` (off screen: an arrow on the edge, turned N x 45 deg), ring size `s0..s3` (72 px near, 36 px far: it marks where the bomb lands, not the blast) |
<!-- HUD-CONTRACT-END -->

56 ids, 4 groups of stepped classes (`x0..x191`, `y0..y191`, `a0..a71`, `mt` / `mct`), 2 toggles (`show`, `on`); the layout holds 67
panel ids in all (the 56, plus the 11 static ones above), far under CS2's 1024 per layout. Marker steps: step k sits at
`(k + 0.5) x 640 / 192` px on the 640 px map = `CONFIG.TARGET_STEPS` (192, `out/hud.json` `steps`); the map covers
`CONFIG.TARGET_EXT` (4600) either side of the centre (`tools/render_sight.py`).

## Where things are (1080 high; x at 1920 wide)

| Panel | Box | Notes |
|---|---|---|
| `tw_score` | centre, y 80, 364 x 48, slot 90 x 28 in its top edge | hung under CS2's clock block, see below; opaque |
| `tw_banner` | centre, y 130, 560 x 60 | right under the plank, ends where CS2's round-end panel starts (y 190) |
| `tw_brief` | centre, y 214, 760 x 430 | a printed field-message form; 760 wide so it clears the chat box (x < 576) while someone types |
| `tw_status` | left 24, y 304, 220 x 90 | right under CS2's radar (square ends y 295, round 275), above the chat |
| `tw_info` | right 22, y 214, 520 x 330 | under the kill feed (ends y 190) |
| `tw_prompt` / `tw_toast` | centre, y 732 / 764, 28 high, 150 / 230 / 330 / 440 wide by the text (`z1`, `z2`, `z3`, none) | low in the screen, under CS2's player name (ends y 654); the message goes to y 892 while the plotting board is up |
| `tw_target` | centre + 80, y 196, 920 x 690 | the plotting board: 640 px map, the ledger card right (x 580-1500 at 1920: clear of the chat and under the kill feed) |
| `tw_fly` | full screen | help line right y 724, info line centre y 797 (24 high), dash centre y 800 (760 x 196, five 128 px gauges), side plate (rounds, bomb lamps) at x W/2 + 390, y 812 |

## The score plank and CS2's own clock (24 Dec 2026)

`tools/hud_sizes.py` holds the sizes; `tw_hud.py place_check` fails when a picture or a place leaves them. CS2's block, at 1080 high (from its
compiled layout and style, checked against a 1920 x 1080 and a 1600 x 900 screenshot, right within 2 px):

- clock y 4 to 36, both round scores y 37 to 67, players alive y 74 to 92; 84 wide, centred; its dark ground fades out by y 110;
- avatars from 2 px beside the block outwards, y 4 to 45 or 58 (they shrink with their number), health bars under them, kill marks to y 79. British (CT) are
  left, Germans (T) right. When they no longer fit, CS2 shows one number a side in their place.

So there is no room beside the clock, and the plank hangs under it: everything of ours starts at y 80, and the players alive and the dark ground
hang into a real hole in the plank. All of it is measured from the screen's height, so it is the same at 4:3, 16:9, 21:9 and 32:9.
**Limit:** a map's HUD does not follow a player's own HUD size or safe zone. With a smaller HUD or a safe zone pulled in, CS2's block moves and the slot no longer
fits it exactly (it leaves 14 px below the digits). We draw no clock of our own: CS2's cannot be hidden from a map, so there would be two.

## The small plates' pictures

`python tools/hud_plates.py --kit <folder with hudkit.py>` draws them at twice their size into `out/hud_art` (kept out of git), `tw_hud.py` takes them from there.
The bomb ring and the gun mark come from `tw_hud.py sight_art`: one picture for each size, four times as large as shown, never scaled by a class.

The checked widths are 1920 and 2333 (21:9); pictures are also drawn at 1440 (4:3). CS2's own HUD places (kill feed, team counter,
money / health row, the chat box while typing) come from `hud_check.py`'s `cs2_zones()`.
