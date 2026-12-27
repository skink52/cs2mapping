# mg_monsoon presentation: HUD, sounds, radar, board, skybox, loading screen

AI-generated (Claude) for skink52. Status: the WARFARE HUD below is **simulated** (layout check, mock engine) and rendered; not seen in CS2. Earlier HUDs were compiled with
every build up to mv-1.4. Sections headed with an overhaul or a date are the record of that day.

## A HUD that stays (playtest 14, 26 Dec 2026)

skink52: "the choose team hud persists on the laptop", "the infantry select screen from round one, with prepare 0:09 up the top", "fixed by reconnect". Certainty: the engine part is **read from CS2's files**
(client.dll and server.dll of 17 Dec 2026, disassembled); the fault and the cure are **simulated** against a client written after them (`test/hudstuck.mjs`); the cure is not seen in game.

- **A round restart does not re-create the layouts.** `custom_hud_layout` (as `point_script`) is on the server's list of entities a restart keeps. "HUD: 8 layout copies" came with every round because our script looked them up again.
- **`observable 1` is the cause.** Whoever watches a player (dead, spectating, or before he has a side) is shown that player's panels, on the watched man's layout copy. When he stops, the client looks up only the classes
  that copy holds for *him*: on another man's copy none, so nothing is taken off, and the server sends him no more changes for the watched one. The picture stands until he joins again. Simulated with the join order of that
  evening it is the class menu, the briefing card, the strip with PREPARE and the announcement.
- `ResetForPlayer` works: it sets each entry to "not set", and the client follows.

| Layer | Where | Reaches |
|---|---|---|
| each visible-making class (27: `show`, the sight's `on` and `xh_`) has a value for everybody that alternates between off and not set: every client looks it up again for the man he is now. A round over all copies every 2 s, and at once after a spawn, a join, a round start | `src/15_hudguard.js`, `CONFIG.HUDCFG.COVER` | the map as it is, script only |
| `observable 0`: nobody is ever shown another man's panels; per-player state goes to its owner only | `tools/make_map.py` (`MV_HUD_OBSERVABLE=1`: as before) | needs a map or entity compile |

Left over on a map with `observable 1` and more than 8 humans: two men on one copy (slots 0 and 8) may keep a colour or a bar of the watched man inside a panel of their own until it next changes. With `observable 0` a pure spectator
sees no HUD of the man he watches, and no strip.

**Entries are never freed.** Each (player, panel, class) that was ever on stays in the layout until the map changes; off or reset only changes its value, and CS2 packs all of them, for every man who ever had that slot. **The limit is 98,304 bytes for each HUD entity** (measured on a Windows server, 27 Dec 2026: 3.9 bytes an entry), not the 16 KB we
had assumed when the numbers below were written; the budgets stay where they are, far on the safe side. The check for 64 players: `node ../../create/test/hud64.mjs . seconds=3600` (`test/hud64.json`).
The older estimate ("HUD pack") counts what is on. Since mv-2.8 the perf line ends with the fullest copy's entries and its whole size ("930 entries, 9.0 KB"): 5 bytes an entry (a guess), the id and class tables, the texts.
One log line over `CONFIG.HUD_ENTRIES` (2000).

What keeps it small (26 Dec 2026, mv-2.8; simulated: 64 men, 45 minutes, 30 % of them replaced by others in their slots, `test/entries_hook.mjs`):

| 5 bytes an entry; whole = with the id and class tables (3.5 to 5 KB) and the texts (0.5 to 1.7 KB) | Fullest copy | whole |
|---|---|---|
| before: 8 copies | 3826 entries, 18.7 KB | about 24 KB |
| marks in two panels, 8 copies | 2866, 14.0 KB | about 19.5 KB |
| marks in two panels, 16 / 24 copies | 1504, 7.3 KB / 1354, 6.6 KB | 12.7 / 11.8 KB |
| marks in two panels, **32 copies** | **930, 4.5 KB** | **9.0 KB** |
| the hard case: the jobs go round every 150 s, so that nearly everybody flies, crews and shoots once: 16 / 24 / 32 copies, without the brake below | 3059 / 2274 / 1924 | 20.6 / 16.9 / 14.5 KB |
| the hard case, **32 copies with the brake** | 1799 | 13.6 KB; the brake acts on 6 of the 32 copies in the last minutes |

- **A mark in two panels** (`tools/mv_hud.py` `STEP2`, `src/10_util.js` `hStep`): the sights, the reticle, the impacts, the pilot's ladder and bank. The outer panel jumps 12 steps at a time, the inner one does the rest: 14 + 12 classes
  instead of 160. Both run the same linear transition, so the sum is the same movement; every step lands where it did (`split_check.py` of the build), all 112 pictures of the HUD check are equal bit by bit.
- **32 copies** (`tools/make_map.py` `HUD_COPIES`, `CONFIG.HUD_COPIES`): two men on one. A map with 8 plays on with 8. The price: every client builds all copies, 376 panels each: about 12,000 instead of 2,800, nearly all of them hidden
  (load time, memory and frames were not measured in CS2). If they cost too much, a smaller `CONFIG.HUD_COPIES` is enough, no new map: the script takes the rest off the map at the start. On the server the guard (`15_hudguard.js`) goes through one used copy
  every 0.25 s, as with 8 copies (27 calls each, 1.7 a tick); the quick round after each spawn is left out on such a map, which has `observable 0`. Players' own calls stay as many.
- **The brake** (`CONFIG.HUD_SIZE_MAX`, 12,700 bytes of the whole; `hudFull`): on a copy that full no new STEP of a bar, a needle or the heading tape goes out, 1,300 bytes later (`HUD_MARKS_MORE`) none of a sight either: it keeps the step it has. Words, colours, boxes
  and all steps used there before still go. The console says once "is full". As far as the 5 bytes an entry hold (at 6 it is still under 16 KB), the server can't run into CS2's limit any more.

## Playtest 10 (24 Dec 2026): smaller, the bar at the top edge

skink52: "The top hud can become opaque and be moved to top of screen too", "detail pane below minimap showing weapon type is still quite large", "Holding C and other flag messages could move down a bit and be less wide too".
Simulated (gate, mock) and drawn over his own test pictures; **not seen in CS2**. Where the table further down says otherwise, this part counts.

| Panel | Now (1080 high) | Before |
|---|---|---|
| `mv_obj` strip | top edge, y 0-83 (25 Dec: 5 px taller), 564 wide, **opaque**; clock tab y 81-105 | y 72-202, 580 wide, 90 % |
| capture ring under it | y 111-195, only while the flag is being taken, contested or defended | y 212-328, always at a flag |
| `mv_status` class tag | 160 x 22, class and points, 6 s (`HUDCFG.TAG_SECS`) at a deploy, a new class or new points, else gone | 300 x 30, always, with the weapon |
| `mv_prompt` ("HOLDING C") | y 676-706, 140 / 226 / 290 wide by its text | y 612-658, 480 wide |
| `mv_toast` | y 712-744, 200 / 282 / 392 wide by its text | y 680-732, 560 wide |
| `mv_hold` (HOLD E, repair, steal) | y 640-670, 200 wide | y 556-598, 320 wide |
| `mv_announce` | y 350-445, 460 wide | y 336-468, 640 wide |
| `mv_cls` | y 774-992, 540 wide, 5 buttons (MEDIC) | y 740-992, 700 wide, 4 buttons |
| `mv_brief` / `mv_info` / `mv_help` | 560 x 105 / 320 wide / 320 x 200 | 640 x 120 / 360 / 380 x 236 |
| `mv_gun`, crew list, crew dash | 240 x 76, 236 x 165, 300 x 156 | 300 x 104, 280 x 196, 716 x 200 |
| heading tape | y 104, 259 wide | y 190, 324 wide |

- **Over CS2's clock on purpose.** The test pictures show that a custom HUD is drawn over CS2's top bar (its count of the living shone through our plate at 90 %). CS2's round clock ran 15 s off ours, so the strip
  hides it, the 0 : 0 and the count (W/2 +- 42, y 0-92) whole. The gate fails if the strip's picture is see-through there. Portraits: with ten men a side the strip's ends fall between two of them (six a side hidden, four stay); no other
  number was measured. `hud_check.py --covers team-counter=mv_obj` lets this one panel into that zone.
- **The crosshair stays free.** State key `_clear_centre`: on foot no plate within 86 px of the crosshair (the green circle of a moving man). The build fails otherwise.
- **Plates by text.** `msgFit` (10_util.js) sums the font's widths (`adv` in out/hud.json) and sets `w0` / `w1` / `w2`. Without a class the widest plate shows.
- **The crew's dash** lost its airspeed, vertical speed and rocket wells (blank covers for everyone who sees the dash): `mv_n_asi`, `mv_n_vsi`, `mv_spd_txt`, `mv_rkt_txt` are gone from the layout and the contract. 197 ids.
- Unchanged: the artillery board (its 4 px a step), the helmet sight but for the slip ball, two lamps and the airframe bar (moved out of the toast's way), the win screen.
- Test: `node test/mock.mjs 14 300 humans=8 plugin=1 hook=test/hud_hook.mjs`.

## WARFARE identity (cloud session, Dec 2026): what the HUD is now

Simulated: layout check, pictures and mock runs. **Not seen in CS2.** The rules are in `design/warfare/BRAND.md` and `MESSAGES.md`. Where an older part of this file says otherwise, this part counts.

- **Source.** `tools/warfare/` draws every plate, badge, ring, bar, dial and title in painted steel and canvas (`hud_art.py`), the loading and Workshop sheets
  (`slides*.py`) and the briefing rooms' banner (`room.py`). `mv_hud.py` lays them out. A rebuild gives the whole look; nothing is patched afterwards.
  Python needs `pip install -r tools/warfare/requirements.txt`.
- **Font.** Live text is `"Noto Sans JP"`, bold, with Noto Sans, Stratum2 and Arial behind it. `lab()` shifts each label up 0.23 em and gives it 1.45 em of height. `tools/fonts/` is
  only for the pictures and for `hud_check.py`; the game uses its own copy of the font.
- **Titles are pictures.** `hud_art.words()` and `ENDS` list them, `out/hud.json` "words" hands the list to the script, and `hudTitle()` (70_hud.js) sets `w_<name>` on `mv_an_word` or
  `mv_end_word` and leaves the live label empty. A title without a picture shows as live text. New title: add it to `words()` and to the row in SCRIPT.md (the build prints the row). The mock fails on a title with no picture.
- **Flag words** (skink52; majority rule since 23 Dec). More attackers than defenders: CAPTURING. DEFENDING: men of both sides inside an owned flag and the owner has as many or more. CONTESTED: even numbers at a neutral flag.
  Bar and big ring show the same word to both sides. The prompt speaks to the man: taker `CAPTURING 45%  x2` (x = men more), owner outnumbered `UNDER ATTACK  45%`, owner holding `DEFENDING B`, a man outnumbered at a neutral flag `ENEMY CAPTURING`, anyone else inside `CONTESTED`.
- **Colours of the flag tags** come from the flag's own classes (`capt_t`, `capt_ct`, `cap0`, `contest`, `defend`); the script no longer sends one.
- **Info card (armory):** up to 8 lines (`INFO_ROWS`). 5 fit the short plate; from the sixth on, `tall` shows the long one. The selected line is lit (`hl1..hl8`). It appears only with the server's plugin.
- **Numbered classes.** `.q1`, `.q2` .. shift with every new panel. `number_problems()` in `mv_hud.py` stops the build if any rule but the panel's own names one.
- **Screens.** `hud_check` runs at 1440, 1728, 1920 and 2333 wide, all 1080 high, because Panorama scales every screen to 1080: 1280x960 is 1440, 2560x1440 is 1920. Narrower than 16:9, CS2's open chat
  covers the left of the class menu, the board and the cockpit, as before; the check prints these as notes.
- 200 panel ids (budget 400).
- The missile cue reads `MOUSE1  MISSILE` on a lock; older text further down (`LOCK - FIRE`, SHIFT) is history.

## Regenerate

From `tools/` (order matters: the HUD preloads the slides and uses the board picture):

```
python sounds.py ../out/addon "C:/source1/links/content_addons/addon_template/soundevents/soundevents_addon.vsndevts"   # 8 s
python make_radar.py ../out/addon ../out/game      # ~2.5 min after layout.py changes (terrain raster, cached in out/cache), else 1 min
python render_board.py ../out/addon                # board picture, 8 loading slides, map icon (~2 min)
python make_sky.py                                 # out/sky_template.vmap -> out/addon/maps/mg_monsoon_3dskybox.vmap, check_mesh (1 min)
python mv_hud.py ../out/addon                      # art + xml + css + out/hud.json + the hud_check gate (1 min; --no-art: 5 s)
```

`MV_RADAR_STALE=1` reuses the last terrain raster while iterating on looks (never for a final run).
`mv_hud.py` exits 1 if the layout breaks the HUD contract, names a picture that does not exist, or fails `hud_check.py`.
The gate by hand: `python hud_check.py --addon ../out/addon --name mg_monsoon --states ../out/hud_states.json --out ../out/hud/hud`.
Then `node tools/build_script.mjs && node test/mock.mjs 32 300` (the mock reads the xml / css and `out/hud.json`).
(History: in November the plain mock run needed `hudnew=1`.)
(Overhaul 1, 16 Dec 2026: every new id is in the main contract table, so the plain run reads them; see "Overhaul 1" below.)

Outputs: `out/addon/panorama/{layout,styles}/custom_game/mg_monsoon.*`, `panorama/images/custom_game/mv/*.png` (425 pictures since overhaul 1, most of them bar / tape / horizon frames),
`panorama/images/overheadmaps/mg_monsoon_radar_psd.png + .vtex`, `panorama/images/map_icons/...`, `sounds/mv/*.wav`,
`soundevents/soundevents_addon.vsndevts`, `maps/mg_monsoon_3dskybox.vmap`, `out/game/resource/overviews/mg_monsoon.txt` (game side),
and the reports `out/hud.json`, `out/hud_states.json`, `out/hud/*.png`, `out/sounds_report.json`, `out/radar_region.json`,
`out/board.json`, `out/sky.json`, `out/slides/*_cs2.png`.

## Overhaul 1 (16 Dec 2026, hud track): what changed

Status: **simulated** (hud_check gate at 1920 / 2333 / 1440 clean, mock engine, tsc, api.py). Not compiled, not seen in CS2.

- **The css error.** The stylesheet had `animation-name: "mvblink"` (quoted) and `@keyframes "mvblink"` (double quotes); every HUD
  that loads clean writes `@keyframes 'name'` and a bare `animation-name: name`. Also gone: `white-space: nowrap` (no other HUD uses
  it) and `padding-right` (now `padding: 0px 16px 0px 0px`). Before the change out/ was regenerated with the unchanged generator to
  check the "stale out/" suspicion: xml, css, hud.json, hud_states.json and all 303 pictures came out byte-identical, so out/ was not stale.
- **CSS lint in the gate** (`hud_check.py css_lint`, mastered in `create/hud_check.py`): a property allowlist taken from the HUDs that
  load clean (mg_trenchwarfare, Hellmatch, cs16, cs2mapTTT, Space Racer, Hellmatch ZE all lint clean), animation-name bare and matching a
  single-quoted `@keyframes` in the file, no quotes outside font-family / url(), enum values (overflow, align, flow-children ...),
  transform functions, colours, durations, balanced braces. The pre-overhaul monsoon css gives 8 problems; the new one 0.
  `--css-allow PROP` adds a property once it has been seen to load; `--no-css-lint` skips it. The gate also clips children to their
  parents now (Panorama does unless `overflow: noclip`), for the zone check and the pictures.
- **Objective strip** (`drawObjective`, always on: briefing room, alive, dead): 580 wide, bigger badges (60 px discs, letter + name
  under them), a 10-step progress **ring** in the capturing side's colour round the badge, a state tag under each (`mv_fst_x`: CAPTURING,
  DEFENDING, CONTESTED, REVERTING), the phase and its clock in the tab (`mv_phase`: PREPARE /
  BATTLE / ROUND OVER, `mv_clock`), tickets with bars for both sides and a YOU caret under the reader's side (`me_t` / `me_ct`).
  The capture box under the tab (letter, ring, name) shows with `here`.
- **Announcements** (`announce(p, title, sub, kind, secs)`, p = null: everyone): a 680 x 132 centre panel at y 336, a badge (PAVN /
  US emblem, or the compass star; a flag letter over it when the title starts with one), 46 px title coloured by tone as the reader sees
  it (cap of his side green, loss red, `warn` amber, neutral cream), a drop-in pop that alternates `pop1` / `pop2` so it plays
  again on every announcement.
- **Help popup** (`helpPopup`): `mv_help`, 380 x 236 in the right column (5 lines of 34 characters, title, footer); hides the info
  card while it is up, and goes as soon as an info card is posted after it.
- **Win screen** (`drawEnd`): `mv_end`, 700 x 430 at y 216: band in the winner's colours with emblems, VICTORY / DEFEAT / STALEMATE
  as the reader sees it, tickets and flags held per side, top players (up to 5 rows: name in side colour, kills, captures), the
  reader's own line and the next-round countdown.
- **Briefing** (`drawBrief`): role and class label (`p.cls` -> `CONFIG.GAME.CLASSES`), the class duty line, the deploy strip,
  a big amber countdown well ("REINFORCEMENTS IN 7", "ASSAULT IN 12" in the prep phase, "DEPLOYING") and a grey chat-hint line.
- **Shared sight** (`drawSight(p, s)`): one centred crosshair `mv_xhair` (`xh_show` / `xh_hot` / `xh_limit`) for every script gun,
  and four projected marks `mv_p<gun|rkt|fpm|bore>`, ported from mg_trenchwarfare's sightProject / placeSight: FOCAL 720 at 1080 high
  (CS2's 90 degrees across 4:3), snapped to a 12 px grid that reuses the board's x0..x159 / y0..y90 class names (no new class names);
  past EDGE_X 680 (fix pass 16 Dec: was 880, off a 4:3 screen) / EDGE_Y 372 or behind the camera the gun and rocket marks become an edge arrow in 8 directions, the others go off.
  `far` dims a mark. Numbers: `CONFIG.HUDCFG.SIGHT` in `src/02_cfg_hud.js` (mv_hud.py fails its build when they differ).
- **Pilot helmet sight** (`drawFlight`, seat_pilot): a see-through overlay, not a cockpit picture: conformal pitch ladder (+-35 degrees,
  1 degree a step, rolled in 2.5 degree steps: `mv_hm_roll` x0..x143 (signed: x72 level, no wrap at the 0/360 seam) holds
  `mv_hm_pitch` y0..y70 (`hide` past +-35); fix pass 16 Dec: one frame per view, the camera's pitch and roll 0 in cockpit view (the
  CONTROLLED_POSITION camera cannot roll, so the ladder stays level with the view), the airframe's in chase view; a bank scale
  `mv_hm_bank` (pointer x0..x143 over a fixed arc, pictures `hm_bank` / `hm_bank_ptr`) shows the airframe roll in both), IAS and radar-altitude boxes, VSI caret, torque / rotor rpm / collective bars with numbers,
  slip ball, HOVER HOLD [R] and VIEW [F] lamps, up to three warning lamps (`h.warns`; RTB under SMOKE_HP), airframe bar and weapons line.
  The gunner and riders keep the dash (now classed `Dash`, hidden for the pilot). `out/hud/hmd_preview.png` / `_2.png` are drawn with
  the rotation and pitch applied over a stand-in valley.
- **Budget**: `hudRoom(p, need)` caps HUD calls at `CONFIG.HUDCFG.BUDGET` (600) a tick for everyone; a held-back draw waits a tick and
  that player goes first next tick (Hellmatch's round-robin). The objective strip, announcements, help and win screen are not held back.
  Mock at 64 humans: 13.4 calls a tick on average (8.4 before; the new work is mostly the pilot sight and pips, never drawn before).
- Layout: 183 panel ids (110 before; limit 1024), no id on the root, Panel / Label / Image only, 1737 css rules. Pictures: 425
  (151 new, 44 redrawn: the strip plate, briefing plate and ticket bars; 32 retired: `flag_*`, `flagcap_*`, `flag_l_*`).

## HUD

200 panel ids (183 after overhaul 1): the table in [SCRIPT.md](SCRIPT.md#hud-contract) plus its "HUD additions (pass 1)" table (`mv_feed_1..3`, `mv_gun_ammo`);
`mv_hud.py` reads both and fails on a missing id or a class with no css rule. Static art has no id. `out/hud.json` carries `board_steps`
160, `board_ext` 6400 (what the script reads), the step counts of every swap group and the id list `ids`: the script's `hudHas()`
switches the feed and the belt read-out on because the additions are in it.
Look before the WARFARE identity (history; today: top of this page): dark olive glass plates with a cream keyline and corner ticks (the same plates as the loading slides), Stratum2 for live
text, baked Bahnschrift stencil lettering for titles, green phosphor for instruments, amber for the player's own things,
sand = PAVN (T), blue = US (CT).

| Panel | Where (1080 high) | What |
|---|---|---|
| `mv_obj` | top centre, y 72, 580 wide (inside W/2 +-290, under CS2's team counter) | tickets + bars, five flag badges with ring and state tag, phase + clock on a tab under the bar (to y 202). Each `mv_flag_x` is a transparent 580 x 256 panel holding its badge slot and a capture box under the tab (y 212) that shows with `here` |
| `mv_announce` | centre, y 336, 680 x 132 | announcement: badge, title, subtitle, team-relative tone |
| `mv_help` | right 20, y 290, 380 x 236 | help / controls popup |
| `mv_cls` | centre, y 740, 700 x 252 (overhaul 2) | class popup: title, 6 lines (one lit), footer |
| ~~`mv_aid`~~ | removed in overhaul 4 | the aid pill; a refill is a "+ MEDI-SHOT" toast |
| `mv_msl`, `mv_pmsl` | centre, y 446, 236 x 30 / projected (overhaul 2) | missile tone box (SEEKING / LOCK) and the seeker / lock mark |
| `mv_end` | centre, y 216, 700 x 430 | win screen |
| `mv_xhair`, `mv_p*` | centre / projected | shared sight (SightLayer, hidden with the scoreboard) |
| `mv_feed_1..3` | right 24, y 198 / 226 / 254, 460 x 26 (under CS2's kill feed, which ends ~y 190) | event feed, newest on top: right-aligned 18 px Label on a dark band that fades out to the left, a 4 px tone tick at the right end; `feed_good` green, `feed_bad` red-orange, none = cream |
| `mv_brief` | centre, y 216, 640 x 400 | briefing card: role + class, 3 lines, deploy point strip, countdown well, chat-hint line |
| `mv_info` | right 20, y 290, 360 x 330 | role / help card, under the feed; 360 wide so it clears the briefing card on 4:3 (1440: brief 400-1040, card 1060-1420); overhaul 6 S2 review: the armory card also opens in the briefing room (F), beside the briefing card |
| `mv_banner` | centre, y 300 | title + subtitle between two amber rules |
| `mv_hold` / `mv_prompt` / `mv_toast` | centre, y 556 / 612 / 680 | hold-USE bar (21 steps; ends y 598, above the 4:3 chat box), `[E]` prompt, toast (SPLASH and the like); in the briefing room (S2 review) the prompt shows "F  ARMORY" while an upgrade is affordable (only on a server with an armory), under the briefing card (ends y 596) |
| `mv_status` | left, y 336, 360 x 136 (under CS2's radar, clear of the chat; overhaul 4: the one-line 300 x 30 class tag; overhaul 6 S2: on a server with an armory (since mv-1.6 only there) the tag ends in the player's points, "RIFLEMAN  FAMAS  12 PTS" (S3: "INFANTRY  FAMAS  12 PTS"), the small number that replaced the unexplained "REQ"; longest real tag "RIFLEMAN  GALIL AR  30 PTS", 219 px of 16 px Bahnschrift (0.5 px spacing) in 278, measured with PIL on 19 Dec; "+ FRAGS" dropped on purpose (review S2-A4): with it 292 px and 7 words, over the label and over mv_hud's 5-word tag check; a bought grenade shows in CS2's weapon bar and as OWNED on the armory card) | role (20 px, fits "INFANTRY  /  MACHINE GUNNER") + 3 lines. SCRIPT.md's hint says bottom left; that is CS2's chat box, so it sits under the radar as mg_trenchwarfare's did |
| `mv_gun` | right, y 880, 300 x 104 | gun name, belt read-out `mv_gun_ammo` ("BELT 87" / "RELOADING 3 s") under it, 10-segment heat bar; `hot` shows a red wash and an OVERHEAT tag beside the belt line (drawn under the text) |
| `mv_fly` | full screen container | pilot: the helmet sight (`Hmd`, 1000 wide, centred); everyone: heading tape top centre (y 190), info line y 758, dash bottom centre (716 x 200 at y 792: airframe bar, RTB lamp, rocket counter, airspeed, horizon, radar altimeter, vertical speed), crew list right (y 640). `seat_gunner` / `seat_rider` hide airspeed, vertical speed and the rocket counter; their wells then show a riveted NOT FITTED cover plate instead of an empty hole |
| `mv_board` | centre + 70 px, y 208, 900 x 772 | under the objective bar and its clock tab, and below CS2's kill feed at every width. 640 px map (4 px per reticle step), state lamps STANDBY / LAYING / LAID / DISABLED, gun, shell, range, grid, legend, controls, footer with next action, mission and stats |

How the moving parts work (picture swaps and rotations only, no class-driven sizes or margins). Since HUD pass 2 nothing relies on
`overflow: clip`, a child wider than its parent or `scale3d` except the board map's marker clip: every stepped read-out is one picture
per step, so the panel never leaves its box and `hud_check.py` draws exactly what Panorama should.
- **Bars** (tickets `tk_t_N` / `tk_ct_N`, hold `hold_N`, heat `heat_N`, airframe `hp_N`): one picture per step, the full bar cut to N / steps
  of its width (`frames()`); T's ticket bar is lit from the left, CT's from the right, so both drain towards the flags. Unset = full bar (empty for hold / heat).
- **Flag capture ring** (overhaul 1): `fr_<t|ct>_N`, a 10-step arc round the badge, picked by `.Flag.capt_x.capN`; badge disc by `own_x` (`fb_t` / `fb_ct` / `fb_n`).
- **Needles**: `.Rot.a0..a71` = `rotateZ(N x 5deg)`. Airspeed 0 at the top, 100 km/h at 300 degrees (CONFIG.HUDCFG.ASI_MAX_KMH); altimeter one
  turn per 100 m; the vertical-speed needle picture points to 9 o'clock at `a0`, so clockwise = climb and `a45..a71` = sinking.
- **Horizon**: `mv_ai_roll` (`rotateZ`, signed classes x0..x72 with x36 level since the fix pass) holds `mv_ai_pitch`, which swaps 21 round pictures `ai_0..ai_20` (horizon 6.8 px per step = 2 degrees,
  `pit10` level, `pit20` = nose up = horizon down; pitch ladder every 5 degrees, numbered at 10 / 20), and the bank pointer. The pictures are
  discs, transparent outside the window, so the roll never shows a corner; the bezel (fixed bank scale and aircraft symbol) sits on top.
- **Heading tape**: `mv_hdg` is the 300 x 36 window itself and swaps 72 window pictures `tape_0..tape_71` (heading N x 5 under the caret).
- **Board markers**: `.MCol.x0..x159` / `.MSq.y0..y159`, every marker a 64 px square with its art centred; `mv_cep` is a child of
  `mv_locky` and swaps one of nine ring pictures (radius (N + 1) x 3 px = 60 world units each). `sel` swaps the mission / flash picture.
- Blinks (`bleed`, `contest`, RTB, OVERHEAT, warning lamps, CONTESTED tags) are `@keyframes 'mvblink'` with a bare `animation-name: mvblink`;
  the announcement pop is `mvpop1` / `mvpop2` (opacity + translatey). The HUD reads the same without them.

States drawn by the gate (`out/hud_states.json` -> `out/hud/hud_<state>.png`, also at 2333 and 1440 wide): `lobby` (prep phase,
briefing with countdown), `infantry`, `capture` (with an announcement), `contested` (warn announcement), `help`, `fly_pilot`,
`fly_pilot_2` (hold on, chase view, three warnings, gun mark as an edge arrow), `fly_gunner`, `mounted_hot`, `mounted_limit`, `board`,
`end`. `hud_check.py` does not rotate, so needles and the ladder's roll stand still in its pictures; `out/hud/hmd_preview.png` /
`hmd_preview_2.png` (pilot helmet sight) and `fly_preview_gunner.png` (gunner dash), drawn by `mv_hud.py`, have the rotations applied. Pass 1's pictures are kept in `out/hud/before/` for comparison.

Checked at 1920 and 2333 (the gate, clean) and at 1440 (4:3, `--check-widths 1440,1920,2333`): at 4:3 only CS2's chat box *while someone
types* (x 0-576, y 600-1010) is left, under the prompt, the toast, the dash and the board: the centre column there is x 576-1010 (434 px),
narrower than those panels, so they stay where they are. Also looked at over a bright-sky / dark-jungle picture (plates and the feed band
keep every text readable).

Not in the HUD: a per-team board picture. `render_board.py` writes `board_t.png` / `board_ct.png` (enemy base at the top) but the layout
uses the north-up `board.png`, because the contract positions markers north-up for both teams. Using them needs a class on `mv_board`
and mirrored steps in the script.

## Sounds (`tools/sounds.py`)

The first set, of November; the helicopter, gun and combat effect sounds since then, some layered from CS:GO recordings: [SOUNDS.md](SOUNDS.md).
41 wavs, all synthesised (numpy / scipy, 44.1 kHz 16-bit), 21 events in the `mg_monsoon` block of `soundevents_addon.vsndevts`.

| Event | Kind | Files |
|---|---|---|
| `mv.heli_rotor` | 3D loop, 9000 | 2 s, 22 blade slaps (11 Hz), whole cycles, smpl + cue |
| `mv.heli_turbine` | 3D loop, 3500 | 2 s whine + gearbox + exhaust |
| `mv.heli_gun`, `mv.mount_gun` | 3D, 8000 / 7500, random pitch | 3 variants each |
| `mv.rocket_launch`, `mv.rocket_fly` | 3D, 7000 / 4500 | 2 variants; fly is a 4 s one-shot that fades (not a loop) |
| `mv.howitzer_fire`, `mv.rocket_fire` | 3D, **14000** | 2 variants each, 4.7 s with valley echoes |
| `mv.shell_whistle` | 3D, 4200 | 2.0 s, loudest at the end: start it 2 s before the impact |
| `mv.shell_impact` | 3D, 11000 | 3 variants, 4.5 s |
| `mv.capture`, `mv.flag_lost`, `mv.radio_blip` | flat `csgo_mega` (same volume everywhere, everyone hears it) | horn call / falling horns / radio key-up |
| `mv.amb.valley` | soundscape parent | children `mv.amb.cicadas` + `mv.amb.river` (stereo loops), `mv.amb.birds` (6), `mv.amb.gecko`, `mv.amb.frogs` (3), `mv.amb.thunder` (3), `mv.amb.guns` (4), random around the player |

The numeric listen-check (`out/sounds_report.json`, exit 1 on a failure) reads every wav back from disk: peak (-0.72 dBFS for all),
RMS, crest, DC, spectral centroid and band shares against what the sound should be (the howitzer must keep half its energy
under 200 Hz and still be audible 2 s in, the whistle must swell, cicadas must sit above 3 kHz...), a start / end step for
one-shots, and for loops the wrap step and slope kink against the file's own 99.9th percentile sample step (all four loops < 1).
The loops are built from noise that is periodic over the file and whole numbers of cycles, so there is no crossfade.

## Radar, board, slides, skybox

- **Radar**: 1024 px, the square x, y in [-6400, 6400] (`pos_x -6400`, `pos_y 6400`, `scale 12.50`), the valley sides outside the
  play space dimmed. Drawn from `layout.py` only: hill shade, river / paddies / marsh, roads, a crown per tree from the jungle
  mask, karst towers with long shadows, bases, bridge, flags A-E with capture radius and name plates, and the 16 x 16 grid `!pos`
  reports with every square named (overhaul 2, see below).
  Village huts are stand-ins (the real footprints live in `mv_places.py`).
- **Board**: the same square as a printed 1:25 000 map, `out/board.json` = `{ext 6400, steps 160, px 640}`.
- **Slides** (8 since overhaul 6, `tools/warfare/slides_monsoon.py`): content inside CS2's safe area
  (`out/slides/*_cs2.png` show CS2's column and the 4:3 / 21:9 cuts). Icon: a helicopter, `map_icon_mg_monsoon.svg`.
- **Skybox**: `make_sky.py` on a copy of the mg_trenchwarfare skybox map, and since overhaul 7 `mv_vista.py`: 23 massifs of 70 towers, mist, a storm front and a painted far range
  (`design/monsoon_vistas/README.md`, `MV_VISTA=0` for the old one).

## Overhaul 6 (S3, 19 Dec 2026, script agent): classes, the card, crates, stealing

No new panel, id or class: everything uses panels already in `out/hud.json` (`mv_cls`, `mv_prompt`, `mv_hold`, `mv_toast`, `mv_status`).
Simulated only (mock scenario=classes and the suite); not seen in CS2.

- **The class card** (`classPopup`, `mv_cls`): the class menu, one line per class (4 lines of the popup's 6: lines 5-6 are sent empty):
  `> INFANTRY  GALIL AR  TAKES AND HOLDS FLAGS`, `   SNIPER  SSG 08  SCOPE, LONG RANGE  2/5`, `   SUPPORT  M249  HOLD E  AMMO CRATE  1/4`,
  `   PILOT  TEC-9  E: FLY, HOLD E: STEAL ONE  18 PTS` (the weapon he would deploy with: the bought upgrade once owned; count / limit;
  the PILOT's price while it is still to earn, `1 FLAG` where no server sells the seat). The reader's own class is lit (`>`). Title "CLASS: INFANTRY", or what happened
  ("SNIPER IS FULL (5)", "SUPPORT AT YOUR NEXT DEPLOY"); footer "MOUSE1 / MOUSE2  CHANGE      !class <name>" in the briefing room,
  "!class <name>: NEXT DEPLOY" in the field. Shown on arrival in the briefing room once a round, at every pick and on `!class`;
  never by itself in play. Widths (PIL, 20 px Bahnschrift, the line label is 644 px): longest line 510 px ("   PILOT  FIVE-SEVEN  E: FLY,
  HOLD E: STEAL ONE  18 PTS", 55 characters of the 56 the popup allows); longest title 383 px at 24 px.
- **The class tag** (`mv_st_role`): the class label is INFANTRY now (was RIFLEMAN): "INFANTRY  GALIL AR  30 PTS" 214 px of 278 (16 px,
  0.5 px spacing; in Noto Sans JP 228 px, and "45 PTS", the most since WarfareMode 1.3, is exactly as wide); SUPPORT 174, PILOT with the Five-SeveN 208.
- **Prompts and the hold bar:** a PILOT next to a landed, empty enemy helicopter: "(no prompt)  STEALING AH-64" / "(no prompt)  STEALING Mi-8TV"; the
  hold bar reads STEALING (3 s). A SUPPORT soldier gets no prompt for the crate (F is the key; the card and `!controls` say so).
- **Toasts** (short, on an event only): "AMMO CRATE DOWN" (or "AMMO CRATE DOWN (NO PROP)" when no prop could be spawned), "AMMO CRATE
  IN n S" / "CRATE ALREADY DOWN", "NO ROOM", "SUPPORT ONLY", "+1 RESUPPLY" to the crate's owner per
  teammate refilled, "AMMO" to the teammate, "AMMO CRATE EMPTY" / "AMMO CRATE GONE"; "PILOT EARNED  !pilot" after a capture, "PILOT ENDS
  WITH YOUR LIFE" at a PILOT's death; "STEAL CANCELLED", "AH-64 STOLEN" / "Mi-8TV BACK". Feed lines for both sides at a steal.
- **Help:** page 2 of `!help` has "SUPPORT: F OR !crate: AMMO" and "PILOT: HOLD E: STEAL A HELI"; `!controls` on foot gives the class's
  own key on its last line.
- (Integration pass, 20 Dec, C16: done) `tools/mv_hud.py`'s preview states now show the four classes as `classLine` writes them
  (`class_list`: the briefing variant with SUPPORT full and the US PILOT's "NO HELI" line, 56 characters, the longest; `class_card`: the
  deployed variant, NVA, SNIPER lit; lines 5-6 empty) and the S2 / S3 tags and help page 2 (`infantry`, `capture`, `help`). hud_check
  19 states, 0 problems; out/hud.json, the layout and the css byte-identical (preview text only). The class tag itself is unchanged
  (skink52's call on R4 / C10).

## 21 Dec 2026: fire mission killstreak and the PILOT switch (script only, no new panel)

New toasts (all in `mv_toast`, 560 x 52, at most 31 characters, within the longest earlier toast's 34):
"E (HOLD)  FIRE MISSION" (3 s, the token earned),
"FIRE MISSION: n/5 KILLS" (2.5 s, a full hold of E without a token, once a life; no `mv_hold` bar without a token), "FIRE FOR EFFECT"
(the caller), "MISSION <grid>" (friendlies at a gun sight), "INCOMING" (2 s, enemies within 700 u of the mark as the first round
leaves), "BATTERY SILENCED" (every gun out: the token kept), "MISSION RETURNED" (refund), "MISSION IN PROGRESS";
"PILOT: AT YOUR PAD" / "PILOT: IN COMBAT" (3 s; a chat line when the HUD is not up). Removed with the streak:
"MISSION SENT", "SENT: NO CREW", "FIRE MISSION  E AT GUN" for player marks (still used when `ARTY.STREAK.ON` is false). Help
lines: "5 KILLS: FIRE MISSION (HOLD E)" in place of "HOLD E ON GROUND: ARTILLERY" (!help page 2, !controls on foot).

## PT9 (22 Dec 2026, J4): the clickable class menu, layout copies, hidden boxes carry no text

- **Buttons.** `tools/mv_hud.py` `btn()`: `<Button id=.. class="ClsBtn q..">` with **no** `hittest` attribute (cs2-gotchas g-2d9b20:
  CS2 rejects the whole layout for one). `mv_cls_b1`..`mv_cls_b4` lie over the class card's lines 1-4 (CONFIG.GAME.CLASS_ORDER),
  `mv_brief_bsp` over the briefing card's deploy point. css: `.ClsBtn { visibility: collapse; background-color: #00000000 }`,
  `.Box.show .ClsBtn { visibility: visible }` (a hidden card's buttons cannot be clicked), `.ClsBtn:hover` a faint amber tint
  (`#ffb43233`; whether :hover works in a custom_hud_layout is unconfirmed). The contract has a new kind `button` (docs/SCRIPT.md):
  no classes, no text; mv_hud.py checks the tag; out/hud.json lists them in `ids` and `button_ids`. 195 panel ids (was 190).
- **Input capture.** The script turns the cursor on with `CustomHudLayout.SetInputCaptureEnabled(slot, true)` on the player's own
  copy, in the briefing room once his HUD is up, and listens with `Instance.OnCustomHudClicked`. Off at the pick, the deploy, death,
  a team change, a disconnect, a round restart, a HUD reset, after 40 s, and from a per-tick safety net (docs/SCRIPT.md "PT9").
- **Hidden boxes carry no text (perf B2).** out/hud.json `groups`: each top-level box with "show" -> the text ids inside it (16 boxes).
  While a box is hidden its texts are sent as "" and only remembered; showing it sends them. In the mock that cut the packed estimate
  most (trenchwarfare's numbers: 23.7 of 34 KB were hidden texts). A test reading a hidden box's text must use the remembered one
  (`textEver` in test/mock.mjs).
- **Layout copies.** The map is to carry `mv_hud`, `mv_hud_2` .. `mv_hud_8` (tools/make_map.py, same xml); a player uses copy
  slot % copies. The script counts the copies once and logs `HUD: N layout copies`; its perf line shows the fullest copy's estimate.
  Mock (8 copies): the fullest copy peaks at about 5-7 KB with 32 humans (budget 12.5 KB; the run fails over it).

## To look at in CS2 first

1. Compile the layout and css with `resourcecompiler` and check for "compiled" (a failed layout is ignored silently).
2. The client console at map load: no Panorama css error (overhaul 1 removed the quoted animation names, white-space and padding-right).
3. Pip alignment: a mark at FOCAL 720 should sit on what it marks at 16:9 and 4:3 (CS2's real custom-camera FOV is unverified; change
   `CONFIG.HUDCFG.SIGHT.FOCAL` and `SIGHT` in `mv_hud.py` together). The ladder is linear (12.57 px a degree): about 4 % off true at 20 degrees.
4. The helmet sight: the 2.5 degree roll steps (`rotateZ` on a 920 px panel) and the ladder's translatey look smooth; legible over bright
   sky and dark jungle; the announcement's translatey pop plays and replays.
5. The horizon's roll on the gunner's dash; `overflow: clip` on the board map (markers at the edge).
6. 64 players: the packed size of the eight layout copies (cs2-gotchas: a 16 KB packed-entity overflow crashed servers); the `perf:` line shows the fullest.
7. The frame time looking at the valley sides (skybox trees, mist cards).
8. Sound levels against stock weapons, and whether the flat stingers are too loud for players far from the action.

## Overhaul 2 (16 Dec 2026, hud track): what changed

Status: **simulated** (hud_check gate: 17 states at 1920 / 2333, 0 problems including css_lint and the new text-fit check; pictures at
1440 too; a harness drove the three new functions against the generated xml / css; mock runs identical with and without these changes).
Not compiled, not seen in CS2. The helicopter HUD's look is kept (playtest: liked).

- **Class popup** (`classPopup(p, title, lines, footer, secs)`, playtest feedback 6: the class card in the right column cut its lines
  off): `mv_cls`, 700 x 252 at y 740 centred (ends y 992: under the toast 680-732, above CS2's money / health row at y 1000). A 24 px
  green title, up to 6 lines of 20 px (`CONFIG.HUDCFG.CLS`: 56 characters, longer ones end in ".."), a 16 px footer; alternate rows
  shaded; a line starting with ">" (the reader's own class in the list) is lit amber (`hl1..hl6`). Replaces the help popup while up;
  times out after `secs` (`CONFIG.GAME.CLASS_POPUP_SECS`). Without `mv_cls` in `out/hud.json` it falls back on `helpPopup` (5 lines).
  On 4:3 (1440) it spans x 370-1070, so CS2's chat box crosses its left 200 px while someone types (as the toast, prompt and dash do).
- **Missile cue** (`missileState(p, { state: 'off' | 'seek' | 'lock', pip, label })`, both helicopters now carry missiles): a tone box
  `mv_msl` (236 x 30 at y 446, between the warning lamps and the crosshair) reading MSL SEEKING (amber) or LOCK - FIRE (red plate,
  blinking text), and a fifth mark on the shared sight grid, `mv_pmsl` (`mv_pmsly`, `mv_pmsla`): a dashed amber diamond while the seeker
  hunts, a red box round a diamond with four ticks once locked, a red double chevron on the screen edge when the target is off screen
  or behind (`edge` + `d0..d7`, as the gun and rocket marks). Projected from the camera `drawSight` last had (draw the sight first in
  the same tick). A cue not redrawn for `CONFIG.HUDCFG.MSL_STALE` (0.6 s) is cleared. The tone itself is the audio track's
  `mv.heli_missile_lock` event (the heli track plays it); the box text is the visual tone state.
- **Aid indicator** (removed in overhaul 4: the pill read as a promise and confused players; a refill is now a "+ MEDI-SHOT" toast after the item is seen). Was: `mv_aid`, a 250 x 36 pill at left 24, y 538 (under the requisition row,
  above the chat): a red-on-white medic cross and MEDI-SHOT READY in green at 0, a grey cross and MEDI-SHOT 42 s while the cooldown
  runs, hidden for secs < 0. It shows only while the status box is drawn (`drawStatus` marks it; `hudTimers` hides it 1.5 s after,
  and the helicopter dash / board hide it at once).
- **Text-fit gate** (`hud_check.py --text-fit`, mastered in `create/hud_check.py`; `mv_hud.py` passes it): a shown Label whose state
  text is wider than its box (letter-spacing counted, measured in Arial Bold, which runs wider than Stratum2) or whose font is taller
  than the box fails the gate. It found three clipped labels already in the HUD, now fixed: the flag state tag (`BLOCKED 1/2`, 78 px
  in a 74 px cell: letter-spacing dropped), the phase tab (`ROUND OVER`, 121 px in 104: 112 wide, 1 px spacing) and the status role
  line (`INFANTRY  /  MACHINE GUNNER`, 337 in 330: 0.5 px spacing).
- **Plates**: the win screen's shaded rows were drawn straight onto the plate, which replaced its alpha and punched lighter holes; they
  (and the class popup's rows) are drawn on their own layer now.
- New states drawn by the gate: `class_list` (the !class list at its fullest, a full class, the toast over it, aid ready), `class_card`
  (6 lines, the longest the game writes, aid cooldown), `fly_missile` (seeker), `fly_missile_lock` (lock, with the rocket mark as an
  edge arrow), `fly_missile_edge` (lock off screen). 200 panel ids (183 before), 437 pictures (12 new), 1861 css rules.
- **25 Dec 2026: readable minimap labels** (skink52: "minimap labels aren't high def enough to be intelligible"). Measured against a screenshot of CS2: the game first draws the
  whole picture as small as the minimap panel (248 x 248 px at 1080p with skink52's HUD scale, 331 at 1440p), one tap per pixel and no mips, and enlarges that 1.68 x. So the whole map has 248
  pixels, 51.6 u each, however large the picture is; the 24 Dec lettering had capitals 5 of them high. `radar_map.py` softens the picture to that grid (`SOFT`) and letters it
  large: `MV_RADAR_LABELS=names` (default: 21 px letters, one short 16 px name each) or `letters` (27 px letters alone; the names stand in the top bar). `tools/radar_pick.py` swaps
  the two. `radar_map.hud_view()` repeats CS2's two steps; it matches the screenshot. Still BGRA8888, one mip: a mip chain would add nothing the softening does not do. The numbers
  of the paragraph below (487 px, half a pixel of softness, 2048 for 4K) are out of date.
- **Round 9: a new radar picture** (skink52: "minimap should be higher quality"). `tools/radar_map.py`, called by `make_radar.py`; the text below
  describes the picture before (`MV_RADAR_OLD=1`). CS2 draws the picture 2.4 x the radar panel wide times `cl_radar_scale`, whatever its pixels (read
  from client.dll): 487 px for the whole valley at 1080p and 0.7, so everything is sized in those screen pixels (26 u each). `scale` is world units per
  pixel of the real picture. 1024 px is what ships; `MV_RADAR_PX=2048` (the largest CS2's own maps use) only gains on a 4K screen at radar scale 1 and
  crawls more at 1080p. `radar_map.hud_view()` shows any picture as the minimap does.
- **Radar / minimap** (playtest feedback 14: grid squares and flag names must read on the minimap). The grid and the flags are drawn on
  their own layer after the vignette and grain (`radar_marks()` in `make_radar.py`), so they stay crisp:
  - the 16 x 16 grid of `gridRef()` / `!pos` / the board (A-P west to east, 1-16 north to south, 800 u squares): every line a cream
    1 px stroke on a 2.6 px dark halo, every 4th line heavier, so it reads over jungle and paddy alike;
  - **every square named** in its lower-right corner (`F7`, 12 px, outlined): the in-game minimap shows a zoomed piece of the picture
    with no edges in view, so the square under the player must carry its own name. Names under a flag disc or name plate, another
    label (LZ heights, FALLS, MARSH, SONG MUA, CAMP / FIREBASE) or the firebase pads are left out;
  - A..P along a dark band at the top, 1..16 down a band at the left (the full overview);
  - flags: a 19 px disc with the letter (24 px, white ring), the dashed capture radius dark under light, and a dark plate with
    "A  PADDIES" (15 px, letter in amber, name in white, outlined).
  Kept: the 1024 px picture, `pos_x -6400`, `pos_y 6400`, `scale 12.50` (the square the board and `gridRef` use); the play space
  (+-6400 x +-5120 from `layout.py`) sits inside it, and `make_radar.py` asserts every flag lands on the picture. The overview txt was
  regenerated (unchanged). Previews: `out/radar_preview.png` (as shipped), `out/radar_zoom_preview.png` (a 320 px piece at 2x, about
  what the minimap shows), `out/radar_clean.png` (no lettering). `render_board.py` still calls `render_sat(..., radar=False)`: the board
  and slides keep their own lettering.

Overhaul 2 checks in CS2: the class popup's lines at 1080p (Stratum2 is narrower than the stand-in, so they should have room), the
missile marks over a target (FOCAL as for the other pips), whether the 12 px square names read on the minimap at the default radar
zoom (`cl_radar_scale`) and on the big overview (they are 64 px squares on the 1024 picture; a 0.4 radar scale may need 14 px).

## Overhaul 2 panel rows (hud track, 16 Dec 2026)

`mv_hud.py` builds and checks these like the contract in [SCRIPT.md](SCRIPT.md#hud-contract). They reach `out/hud.json` `ids`
(what the script's `hudHas()` reads) only once `docs/SCRIPT.md` lists them too, because `test/mock.mjs` reads its contract from
SCRIPT.md alone and throws on any panel it does not list. Until then they wait in `out/hud.json` `ids_pending` and the three
functions fall back (classPopup -> helpPopup, aidState / missileState draw nothing). To switch them on: copy the table rows below into
SCRIPT.md's HUD contract table (between `HUD-CONTRACT-BEGIN` / `-END`), then rerun `python mv_hud.py ../out/addon` and `node tools/build_script.mjs`.

<!-- HUD-O2-BEGIN (machine-read by tools/mv_hud.py: | id | kind | classes | meaning |, the columns of SCRIPT.md's contract) -->
| id | kind | classes | meaning |
|---|---|---|---|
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
| mv_pmsl | swap | x0..x13 | coarse step: N div 12; N = column, 12 px a step, x80 = screen centre |
| mv_pmslf | swap | x0..x11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pmsly | swap | y0..y7 | coarse step: N div 12; N = row, 12 px a step, y45 = screen centre |
| mv_pmslz | swap | y0..y11 | the rest of the step, in the panel inside: N mod 12 |
| mv_pmsla | class | far, edge | far = dimmed, edge = off-screen arrow |
| mv_pmsla | swap | d0..d7 | arrow direction, N x 45 degrees clockwise from pointing right |
| mv_pmsla | swap | ms_seek, ms_lock | dashed amber diamond (seeking) / red box and diamond (locked) |
<!-- HUD-O2-END -->
