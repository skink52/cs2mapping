# Round-reset audit: func_brushes that a round Kills or switches (13 Dec 2026)

**Level: untested.** A read of every port's `.vmap` through `tools/mapdigest.py` plus the original BSP entity lumps; no map was edited
and nothing was checked in game. The audit edited nothing; the 13 Dec fixes below were made afterwards on skink52's go-ahead. Nothing is committed.

## The bug

CS:GO respawned most map entities every round, but kept a preserve list that included `func_brush`, `func_wall` and `func_illusionary`.
CS2 keeps func_brushes across rounds too. The ports turn entities that *did* respawn (above all `func_wall_toggle`, and in places
`func_door`, `func_rotating`, `env_laser` / `env_beam`) into func_brushes. So in the port:

- **a Kill (or KillHierarchy) on such a brush removes it for the rest of the map** (mg_yolo_multigames' volleyball digits, fixed 13 Dec);
- **a Toggle / Enable / Disable during a round carries into the next round**, and a later Toggle then works inverted.

A Kill or switch on a brush that was a *native* func_brush / func_wall / func_illusionary in CS:GO behaves as it did in CS:GO and is not a
port regression; those are listed at the end, not ranked.

The yolo fix ([ports/mg_yolo_multigames/README.md](../../ports/mg_yolo_multigames/README.md), [gotchas](../reference/cs2-gotchas.md)):
the Kill outputs that hit a brush become **Disable** for the brushes, plus an explicit **Kill by name** for the other entities a wildcard
matched (they still respawn); and every converted brush is set back to its `StartDisabled` state at round start
(`resetBrushes()` in `yolo_io.js`, from `Instance.OnRoundStart`). A map without a script can do the same with a round-start relay
(cs2mapTTT's `ttt_ms__prep` on ttt_minecraft).

## Status (13 Dec 2026)

skink52: swag isn't needed (a community port already exists); fix the others where easy. Fixed yolo-style, each with a mapbackup pin
"pre brush-kill fix", api.py --strict + tscheck + mock engine OK, deployed and built (entity-only; mg_minecraft_multigames assets only), not
seen in game:

- **mg_arcs_multigames**: `1v1` OnBreak Disables `1v1_deag_toggle`; `resetBrushes()` resets `nope` ×13 and `1v1_deag_toggle`.
  Left: `wall_toggle_shotguns` (two brushes, one name, both at origin 0 0 0, opposite start states: needs a rename) and `spawnroomspotlight`
  (shares its name with two func_breakables).
- **mg_minecraft_multigames**: `resetBrushes()` resets `nope` ×5, `boss_toggle`, `toggel_spawn_fight`, `toggle_breadge_awp` (script only).
- **mg_nature_multigames**: the 5 Kills Disable instead; `resetBrushes()` resets those 7 names plus `deathrun_pit_blocker`, `slider_3rd_stage_wall`.

Skipped, and why:

| Port | Reason |
|---|---|
| mg_swag_multigames | Not wanted: a community port already exists (skink52). |
| mg_antique_course | Depends on whether CS2's logic_auto fires OnNewGame / OnMapSpawn every round; no script. |
| ba_jail_skylight | Depends on the same logic_auto question (`hoffreset`). |
| jb_mangaroons | `Cell_Vent_Door` is a former func_door: left out on request. |
| mg_color_multigames | No io script with a round-start hook: needs a new script or relay. |
| jb_sides_cs2 | No script: needs a new script or relay. |
| jb_water_prison_cs2 | No io script (only `vehicles.js`); `ladderdoor` is a former func_door. |
| ba_jail_seaside | `outsideshape` is a former func_door; no io script. |
| mg_lego_course | No script; low impact. |
| mg_50arenas | Nothing to gain: the brushes are killed within a second of every round start anyway. |
| env_laser lasers (mg_bob2, mg_galaxy_course, mg_jahoukarail_2015) | Low impact; no io script on most. |
| jb_renegade, ba_jail_lightsout | Low impact; original class not checked (no BSP here). |

## Ranked results (before the 13 Dec fixes)

"Origin" is the CS:GO class from the original BSP. "Carries" = switched during a round, never reset. 51 ports checked;
25 are clean (list at the end).

| # | Port | What breaks | Outputs and brushes | Origin | Fix needed |
|---|---|---|---|---|---|
| 1 | **mg_swag_multigames** (not fixing: a community port exists, skink52) | Several games lose parts for the rest of the map after their first play or after any other game is picked; the race / picker lobby starts later rounds in the previous round's state. Same converter as yolo, none of yolo's fix. | **Kills:** 17 `spawn_buttonN` OnPressed → `hold` Kill (25 brushes, map-wide; 0.5-3 s after a game is picked). `kill_range` (`range_*`) → `range_toggleCT/T`, `range_tick1..14` (the range game's score ticks: the yolo digit case). `kill_airdrop` (`ad_*`) → `ad_wall`. `kill_vip` (`vip_*`) → `vip_block`, `vip_block2`. `kill_foot` (`foot_*`) → `foot_toggle`. `kill_smoke` (`smoke_*`) and `smoke_relay` (3 s / 75 s) → `smoke_safe` ×2, `smoke_wall` (the 75 s "you may now cross over" wall: after one smoke game players can cross at once). `spawn_tele` OnStartTouch → `rotating` ×4. **Carries (75):** `spawn_wall1..13`, `spawn_circle1..28` + `spawn_circlestart`, `spawn_floor` (spawn_relay, fired by the race winner), `spawn_build1..13` + `spawn_func_wall` (spawn_tele), `spawn_cross` (spawn_port), `range_tick*` / `range_toggle*` (range_break*, range_tcounter*), `foot_toggle` (goals). | func_wall_toggle (all but `rotating`: func_rotating, non-solid; `smoke_wall` shares its name with a func_door) | Yolo fix: the 8 Kill sources above Disable the brushes and Kill the rest by name (`range_*`, `ad_*`, `vip_*`, `smoke_*`, `foot_*` also match makers, timers, triggers, doors). `smoke_wall`: rename the brush or the door so one can be Disabled and the other Killed. `swag_io.js` gets `BRUSH_STARTS` for the 81 named brushes converted from func_wall_toggle, plus `rotating` and `resetBrushes()` in its `OnRoundStart` (it resets teleport targets but no brushes today). |
| 2 | **mg_antique_course** | Locks and progress walls start later rounds open (or inverted). | **Carries:** `acces`, `verou` (math1 OnHitMax), `actif`/`nonactif` (mac2), `actif2`/`nonactif2` (roange), `ouipet`/`nonpet` (ciblefete break), `ouiovni`/`nonovni` (cibleovni break), `comp fait`/`comp pasfait` (totale), `tomb1/2` (oncetomb), `break1/2`, `bobo1/2` (breakables), `tooka`/`tooka2` (zam damage), `pinv` (trigger_once, 12 s). **logic_auto OnNewGame** Kills `comp fait`, `comp pasfait`, `tomb1/2`, `break1/2`, `bobo1/2`, `tooka`/`tooka2` and Toggles 16 others (`comp fait2`, `tomb3`, `break3`, `bobo3`, `tooka3`, `pik5`, the pairs above); OnMapSpawn Toggles `wall1`/`wall2`. | func_wall_toggle (31); `l5..l13`, `la1`, `la3` are env_laser | No script. Turn the logic_auto Toggles into explicit Enable/Disable of the state they produced from StartDisabled (a Toggle at round start flips every round if CS2 fires OnNewGame / OnMapSpawn every round, see below), its Kills into Disable, and add a round-start reset of all 31 brushes (round-start relay or a small script). |
| 3 | **mg_arcs_multigames** (partly fixed 13 Dec) | Shotgun arena loses its walls for the rest of the map 122 s into its first play; the deagle 1v1 wall is gone after its first break; arena gates carry. | **Kills:** `SHOTGUNS_BOXES` / `SHOTGUNS_PLUS_SIGNS` OnUser1 → `wall_toggle_shotguns` (×2) Kill at 122 s; `1v1` OnBreak → `1v1_deag_toggle` Kill. **Carries:** `nope` ×13 (Toggle from every `ARENA_*` relay), `wall_toggle_shotguns`, `1v1_deag_toggle`, `spawnroomspotlight` (lowslopespawn1tele). | func_wall_toggle | Kills → Disable; reset the 4 names (17 brushes) in `mg_arcs_multigames_io.js` OnRoundStart. |
| 4 | **mg_minecraft_multigames** (fixed 13 Dec) | Game picker walls carry: the next pick of the same game toggles them the wrong way. | **Carries:** `nope` ×5 (button_spawn_1/9/10), `boss_toggle` (button_spawn_6), `toggel_spawn_fight` (button_spawn_2), `toggle_breadge_awp` (awp_relay); `one_round_ban_brush` (AddOutput, native func_brush). | func_wall_toggle | Reset the 4 names in `mg_minecraft_multigames_io.js` OnRoundStart. |
| 5 | **mg_nature_multigames** (fixed 13 Dec) | Spawn fountain sides, spawn laser and the pick lag block are gone after round 1; battleslider loses fountain and floor clip after its first explosion; deathrun pit blocker and slider stage-3 wall carry. | **Kills:** `spawn_teleport_to_pick` OnStartTouch → `spawn_laser` (env_beam), `spawn_pick_lag_block` (6 s); `spawn_someone_got_to_pick` → `fountain_sides` ×24; `battleslider_explosion_trigger` → `battleslider_fountain`, `battleslider_floor_clip`. **Carries:** `deathrun_pit_blocker` (deathrun_pit_trap), `slider_3rd_stage_wall` (slider_relay). | func_wall_toggle (`spawn_laser`: env_beam) | Kills → Disable; reset the 7 names in `mg_nature_multigames_io.js` OnRoundStart. |
| 6 | **jb_mangaroons** | The cell vent stays open for the rest of the map once a button opens it. | **Carries:** `Cell_Vent_Door` (button → Disable, nothing Enables it). | func_door (respawned closed in CS:GO) | Enable `Cell_Vent_Door` at round start (no script: a logic_auto OnMultiNewRound or round-start relay). The other 13 switched brushes were native func_brushes (see the end). |
| 7 | **mg_color_multigames** | The race start gate and the negev wall carry (inverted next time); the 8 spawn lasers are off after round 1. | **Carries:** `race_start_wall` (button_race, case_random OnCase08), `wall` (weapon_negev OnPlayerPickup), `spawn_lazer` ×8 (spawn_tele Disable, never Enabled). | func_wall_toggle; `spawn_lazer` env_laser | No round-start script: round-start reset of the 3 names (relay or a new script). |
| 8 | **jb_sides_cs2** | Warden game releases carry: a game opened last round starts open and its button closes it. | **Carries:** `bhoprelease`, `fallrelease`, `sliderelease`, `climb_wall1/2`, `lj_toggle` (buttons; `lj_toggle` also ljtimer). | func_wall_toggle | Round-start reset of the 6 names (10 brushes). |
| 9 | **jb_water_prison_cs2** | Four-square wall and ladder door carry; the maze starts as the last round left it. | **Carries:** `4squaretoggle` (button1-4), `ladderdoor` (celldoorbutton Toggle), `mazeopen` (explicit Enable/Disable buttons, so it corrects itself on the next press). | func_wall_toggle; `ladderdoor` func_door | Round-start reset of the 3 names. |
| 10 | **ba_jail_seaside** | The cells' outside door shape carries. | **Carries:** `outsideshape` (`button door cells` Toggle). The `movingwall_wallN_solid` Kills are template copies (`movingwall_tempN` respawns them): not affected. | func_door | Reset `outsideshape` at round start. |
| 11 | **ba_jail_skylight** | The dodgeball door carries. | **Carries:** `dodgeballdoor` (button Toggle). `hoff` is switched at round start by `hoffcase` and reset by `hoffreset` OnMapSpawn: fine if OnMapSpawn fires every round. | func_wall_toggle | Reset `dodgeballdoor` in a round-start hook (`keypad.js` already has OnRoundStart). |
| 12 | mg_lego_course | Odin indicator lights carry. | `brush_odin_red`, `brush_odin_green` (odin_trigger Toggle). | func_wall_toggle | Round-start reset. Low. |
| 13 | mg_50arenas | Almost nothing: `grav_fun` (a map-wide trigger_multiple) Kills all 100 `nope` brushes 1 s after anyone touches it, so they go within a second of every round start anyway. Rounds after the first just lack them for that first second. | `grav_fun` OnStartTouch → `nope` Kill (1 s). | func_wall_toggle (README: 100 converted; no BSP here) | Only if that first second matters: Disable + round-start Enable. |
| 14 | env_laser lasers: mg_bob2 (`lvl4laser*`, `lvl8laser*`), mg_galaxy_course (`obstacle4_onoff_laser`), mg_jahoukarail_2015 (`Laser_3`), mg_antique_course (`l5..l13`, `la1`, `la3`) | A laser left off at round end starts the next round off until its next Enable. | Enable/Disable from timers and buttons. | env_laser | Low; reset with the rest when a port gets its reset. |
| 15 | jb_renegade | The 7-segment counter (`Counter_digit_*`, 28 brushes) shows last round's number until the counter next changes. | Enable/Disable from `Counter_digit_N` relays (Counter_case). | not checked (no BSP here) | Low: fire the "0" relays at round start. |
| 16 | ba_jail_lightsout | The music light (`rotatelightbrush` ×4) stays on into the next round until "stop" is pressed. | music buttons Enable, `button music stop` Disable. | not checked (no BSP here) | Low. |

### Not port regressions (native in CS:GO, which never respawned them either)

ba_jail_keimusho (`msbrush` Kill, `firebrush`, `jumpgame`, `spleefbrush`), ba_jail_seaside (`bhop`, `bhop1`, `bhop3`, `232132`),
ba_jail_skylight (`hoop1blocker`, `hoop2blocker`), jb_mangaroons (13: disco floor, climb, 4Corners, Wipeout, Colours, Air_Strafe doors),
mg_crash_bandicoot_course (`box 1/2`, `plochac`, `plochac 2`), mg_faohu_course (20: `g_*`, `st4_*`), mg_mario_party (`pp_wall`),
mg_pirates (`mastrope1/2`, `t_mastrope1/2` Kills: func_illusionary), ttt_minecraft (`Win_Hold` Kill: func_wall; `Win_Breakable`: comes
back from its template by design). They behave as in CS:GO; fixing them would change the original map, so they are left alone.

### Clean (no Kill on a func_brush, nothing switched and left unreset)

de_nuketown, de_rats_1337, jb_yeetnam, mg_awp_submarine, mg_balistic_course, mg_bombardment, mg_circle_course, mg_color_dev,
mg_draw_course, mg_egypt_course, mg_enjoy_multigames, mg_fred_all, mg_insomnia_course, mg_kohztec_course, mg_metal_course_level_2,
mg_minecraft_adventure, mg_n64_goldeneye, mg_pokemon_adventure, mg_simpsons_course, mg_smee_tower_cs2, mg_super_tower,
mg_yolo_multigames (fixed 13 Dec; the check finds every switched brush in `resetBrushes()`), ttt_cg_skyscraper_2017, ttt_island17_pezversion,
ttt_terrortrain. ttt_minecraft's switches are all reset by `ttt_ms__prep`. mg_ski_mountain has no `.vmap` in its addon folder.

## How it was checked, and what it can miss

- Each port's main `.vmap` (3D skybox maps skipped) through `mapdigest.py --out`. Every output with input `Kill` / `KillHierarchy`
  whose target matches (fnmatch, case-insensitive) a named func_brush, plus `!self` from a func_brush, `func_brush` as a class target,
  and AddOutputs that build a `:Kill` output (none found).
- "Switched": Toggle / Enable / Disable / TurnOn / TurnOff / SetSolidity / Alpha / AddOutput on a brush. "Reset": an Enable / Disable
  reachable from a round-start source: logic_auto (OnMapSpawn, OnNewGame, OnMultiNewRound, OnMultiNewMap), logic_eventlistener,
  a relay named like `ttt_ms__prep` / `*round*start*`, through relays, cases, branches and counters; or a port script with `resetBrushes`
  that names the brush. A Toggle reached from round start is reported as flipping every round, not as a reset.
- **Settled 13 Dec 2026 (skink52): CS2's logic_auto fires OnMapSpawn every round start**, as CS:GO's did. OnNewGame not checked.
  Nothing in the docs says. It decides whether mg_antique_course's logic_auto Toggles flip every round and whether ba_jail_skylight's
  `hoffreset` works. Worth one check in game; record it in the gotchas either way.
- Origin classes come from the BSPs under `C:\source1\bspsrc-windows` (found for 46 of the 51 ports; none for ba_jail_lightsout, de_rats_1337,
  jb_renegade, mg_50arenas, mg_super_tower). Map scripts can switch or kill brushes by name at run time; the check only sees a script
  that names a brush in quotes and resets it.
- The audit script is in the session notes, not the repo (`audit_kill_brush.py`, standard library + `tools/mapdigest.py`).
