# mg_cs16 status

AI-generated (Claude) for skink52. Words for how far something was checked follow
[docs/reference/compatibility.md](../../../docs/reference/compatibility.md).

## Resume here

**Two more maps, 30 Dec 2026: `cs16_inferno` and `cs16_aztec`** (skink52: "make a cs16 for inferno and aztec"). Converted from the 1.6 BSPs with the same script, guns, skins and HUD (v0.2.5); uploaded 30 Dec 2026: `cs16_inferno` 3866325072, `cs16_aztec` 3866326231 (to be Unlisted); dust2, train and nuke uploaded again the same evening (radar, matte surfaces).
- **Build:** `sh tools/build_new.sh "<Half-Life>" "<CS2>" aztec` (or `inferno`): the parts all maps share are copied from the installed `cs16_dust2`, the map, radar, loading screens, style sheet and script are made. Then deploy, compile the assets, map with `--preset final`.
- **Aztec** needed `tools/extras16.py`: the river and the pond are a `func_water` (Valve's shallow Aztec water; players wade), 72 grass sprites as crossed cards, 27 plants and skeletons from their `.mdl`, rain round each viewer (mg_trenchwarfare's particle) with the 1.6 rain loops, the thunder
  of the two triggers. Its sun is grey (`LOOK` in `convert_map.py`), its sites are told apart by their crates' names. The mapper filled the sky with clip brushes: probe origins keep out of them now.
- **Both:** 1.6's random wall tiles (`-0name`, `-1name`): one of the set per face, as in `R_TextureRandomTiling` (our own hash, not the engine's table). The radar has no holes any more (`loading.py` took a face's normal from its first corner; the three older radars still have the holes).
- **For the server:** the plugins go by map name. Add both names to the `cs16` group of `WarfareMode.json`, to the line in `weapons.jsonc` and to `ClothCrashGuard.json`, and copy `cs16_dust2.cfg`.

**v0.2.4, 27 Dec 2026: E (use) is the buy key.** skink52: "change buy menu from F to default buy menu, and if not, to E/+use". CS2's own buy key can't do it: a script only sees that CS2's buy menu is open
(`IsBuyMenuOpen`), nothing can stop a purchase in it or shut it, so the map keeps it shut. E opens and closes the 1.6 menu where F did. The E belongs to what it is for: a gun on the ground, a door or button where he looks (96 units), the bomb
(a CT beside it, the carrier in a site): then no menu. A held E opens it once and does not close it. F inspects again. `!buy` as before. Code: `useTaken` / `playerInput` in `80_main.js`, `BUY_KEY_*` in the config. Test: `node test/mock_cs2.mjs 8 120 usekey`.
The loading screens say E; nuke's and train's have better pictures (the Workshop renders; two of the old ones stood half in the black): `tools/loading.py slides`. Seen in CS2 on dust2 (27 Dec 2026): E opens and closes the menu, also with the cursor on; F only inspects.
**v0.2.5:** the hint in the menu says E, the class menu's says only CLICK A ROW (E is no way out of it); without the mouse (`MENU_MOUSE: false`) R closes on the first page. Layout, styles and script belong together (`tools/hud.py`). Simulated.

**Missing lamps on nuke and train, 27 Dec 2026 (calculated and rendered in CS2 as they were; the build with the new lamps has not run yet).** skink52: dark indoor areas, "it's possible there was never good lighting in those areas to begin with". Right:
- **Cause.** `convert_map.py` made texture lamps only from world faces with a `~` in the texture's name. 1.6 also lit nuke's skylights (`skkylite`, over bomb site A) and train's 29 emergency lamps (`emerglight`), and 35 of nuke's tubes
  (`~light3c`), 8 red lamps and 2 fluorescent tubes are `func_wall`. They had no light in CS2. One nuke lamp sat inside a wall. Ruled out in CS2 at eight spots a map: the entities-only build of 27 Dec (all lightmap and probe files are byte
  for byte those of 7 Dec) and `-noconfig` in the hidden test kit (it makes the picture brighter, not darker).
- **How to see what glows:** all lit faces of such a texture carry one flat lightmap colour with a channel at full (`relight.glowing()`), and that colour is the lamp's.
- **Mend:** `tools/relight.py` (also used by `convert_map.py`): nuke 74 -> 140 lamps, train 19 -> 48, in 1.6's colours; train's `skyintensity` 2 (its open ground had half the sky light of nuke, 1.6 lit it more). Floor cells that are nearly black
  though 1.6 had light: nuke 998 -> 16, train 1,194 -> 1 (calculated from the probes of the old build plus lumens / 4 pi r^2). dust2 has none: no build. The lamp textures shine themselves now (`F_SELF_ILLUM`; one test compile).
- **Build:** `bash /d/work/cs16_light/night.sh` (about 45 minutes, needs the PC): before pictures, `cs16_light.py go`, after pictures, sheet `before_after.jpg`. `cs16_light.py check | go | back [nuke] [train]` alone: backup, lamps on the .vmap
  that is there, full build of each map in a folder of its own, checks, then in; a map that fails is taken back by itself. Tested on a copy with a stand-in compiler (`test_go.sh`), not yet with the real one. On 7 Dec nuke took 14 min and train 9,
  nav included. To look at in the game: guns and players in the rooms, no over-bright spots under nuke's skylights, train's open yard not too pale.
- Pictures from the hidden kit: at some spots nothing below the horizon shows. It looks like the camera ending 64 units low, on the floor itself (the cut is on the same pixel row at every such spot); `look.py` aims 40 units higher.
- `tools/lightgrid.py` lists 1.6's light against CS2's on every floor cell of a compiled map. The probe atlas order is +x +y **+z** -x -y -z: `probecheck.py` read -y as "up" until today (its sun check was right all along).

**v0.2.3, 27 Dec 2026 (final audit; simulated, not installed yet).** (1) The round rules are sent once more 2 s after the start, and at a round start when something undid them (`mp_playercashawards` not 0); a server owner's own start money stays.
(2) One side empty: a new round 2 s after the first opponent joins, or when nobody is alive (was: up to 3 minutes). (3) The class menu stays open when the match starts. (4) M4A1 headshots do 1.6's damage. (5) A round is never paid twice.
(6) `!rebuy` says why, and never brings back what was bought in the warmup; `!map`, `!maps`, `!knife` are the server's words. (7) `mp_weapons_glow_on_ground` is gone (a dedicated server refuses it).
Not mended: more than 32 on one side share spawns (keep `mp_limitteams 1`). Test: `node test/mock_cs2.mjs 24 400 churn,reset`. **Stay on for the next map** (a server resets them in its common.cfg): `sv_jump_impulse`, `sv_accelerate`,
`sv_friction`, `sv_stopspeed`, `mp_c4timer`, `ammo_grenade_limit_default` / `_flashbang` / `_total`, `mp_display_kill_assists`.

**v0.2.1, 27 Dec 2026: spare ammo (simulated; the script goes in with `python D:/work/cs16_script/deploy.py go`, no map compile).** 0.2.0 was seen in CS2 on dust2 the same morning: version, hello, skins, magazines, menus and HUD are right.
One fault: CS2 counts spare ammo in **magazines**, the script wrote rounds. The Glock started with 3 magazines instead of 2, and a full gun was sold ammo again and again. Now one place converts (`40_buy.js`: `getSpare`, `setSpare`,
`maxSpare`): 1.6's rounds up to whole magazines of the gun that is really there, no more than CS2 lets it hold; he pays for what the gun took; full is refused; the shotguns count shells. The 1.6 HUD shows rounds.
**What CS2's limits mean:** fewer rounds than in 1.6, because `scripts/weapons.vdata` caps the magazines (Glock 60 of 120, USP 24 of 100: full at the round start, P90 100 of 100, AK 90 of 90, Scout 20 of 90). Raising
`m_nPrimaryReserveAmmoMax` there would give 1.6's amounts; the script would follow by itself. Not done: skink52 to decide.
Test: `node test/mock_cs2.mjs 24 200 swap,hudon` (also `defer`, `byclass`, `nodata`): every gun, empty, part full and full, with much, little and no money; the mock counts magazines and cuts like CS2, and the 0.2.0 script fails on it.

**v0.2.0, 27 Dec 2026 (simulated, not seen in the game, not installed yet; skins, script, HUD copies and compile go in together: `sh D:/work/cs16_plugin/cs16_update.sh go`, `back` undoes it).**
- **HUD size.** One layout holds about 16 KB for all players; past that the server crashes. Closed menus kept every text: 14.8 / 31.6 / 57.9 KB with 12 / 32 / 64 players (counted as in Nov 2026), 32 / 80 / 168 KB with every
  entry that ever was. Now a closed menu is emptied and `src/cs2/16_hudpack.js` (create/hudpack.js) counts everything that goes out, also what the HUD guard sends for people who watch others: 9.8 / 12.2 / 13.0 KB, never more.
  Pictures and descriptions stop first; a menu without room does not open (the class menu picks a random model, the buy menu says which chat words buy); `!hud raised` only while the layout has 1,400 bytes left for each who has it.
  **64 players: 32 copies in the map**, observable 0 (cs16_hud2 .. 32; `tools/convert_map.py` makes them, `create/hud_copies.py --name cs16_hud --copies 32 --observable 0` adds them to an installed map, then an entities-only
  compile). In an hour with everybody buying in the same tick at every round start and the 1.6 HUD on for all: nothing left out, 7.3 KB on the fullest copy (24 copies: 9.9 KB, 16: something was left out). With one layout every menu
  opens for about 40 people. A slot keeps its copy. The room for a page is booked before it opens, the cursor comes when every line is there, a bar only shows with its text. The script finds the copies; it cannot make them.
- **Hello for the server's plugin:** `echo cs16 hello <version>` at the map's start and at every round start.
- **Words of the server.** `!shop` belongs to the server (skink52), `!skin`, `!model` and `!smoke` to its plugin: the map no longer answers them, and the inputs `cs16_cmd_shop`, `_skin`, `_model`, `_smoke` are gone. `!class` is
  the player model, `!sgren` or `!smokegrenade` the grenade, `!buy smoke` still works.
- **Guns swapped in the loadout** (M4A4, MP7, R8, CZ75, P2000) are looked up by what is in the hand a moment after `GiveNamedItem`: 1.6 spare ammo and magazine for them too.
- Tests: `node test/mock_cs2.mjs 24 300 swap`, the server's words in every run, `node ../../create/test/hud64.mjs . seconds=3600`; every run also fails on a menu with the cursor and a missing line, and on a bar without text.

**Buying with F in a buy zone works: seen in game by skink52, 26 Dec 2026.** Next (skink52, same day): three skins per gun, the same on every cs16_ map
(two interpretations of popular CS2 skins, gold last), and the guns through the server plugin, because the map's own `weapons.vdata` does not work on the dedicated server.

**1.6 magazine sizes** (skink52, 26 Dec 2026: "yes, use the 1.6 magazine sizes"): M4A1 and SG 550 30, AWP 10, P2000 12 (as the USP it looks like). `tools/weapons_vdata.py` reads them from
`src/core/00_data.js`. Made offline and compared with the installed file: exactly these four `m_iMaxClip1` change. Not installed yet: it goes in with the skins. CS2's file has `m_bReserveAmmoAsClips = true`
while the script writes the reserve in rounds: look at the number in game.

**HUD of a watched player (26 Dec 2026; simulated, installed in the three addons 26 Dec, not seen in the game).** With `observable 1` the panels of a player somebody watched stayed on that somebody's screen until he joined again
(seen on mg_monsoon with two players). Cure in the script: `src/cs2/15_hudguard.js` (a copy of `create/hudguard.js`), switch `CONFIG.HUD_GUARD`. The maps keep `observable 1`: who watches a team
mate sees that player's HUD. Test: `node ../../create/test/hudstuck.mjs suite=test/hudstuck.json`.

20 Dec 2026, r18 (skink52: "update the custom player models on the three cs16 maps to be the new shadow player models with correct
hitboxes and ragdoll weight ... make sure the first person arms remain too").
- The 16 player models (8 classes, with and without the pack) rebuilt by the GMod converter in mode `shadow`
  (`create/playermodels/gmod2cs2.py`), through the new `tools/shadow16.py`: the GoldSrc .mdl in its reference pose goes to the converter
  as a `.npz` (bones renamed to ValveBiped: Spine3 -> Spine4, Neck / Head -> Neck1 / Head1; the "--" helper bones' vertices moved to
  the main bone they follow). The 1.6 body keeps its own proportions (one uniform scale) instead of models.py's stretch onto CS2's
  bind pose, so models.py's HEAD_DROP / SHOULDER_RAISE no longer apply to the bodies. Hit boxes on CS2's joints, cover head 95 %,
  chest 80-99 %, stomach 87-99 % on every model (leet_pack and guerilla_pack chest exactly 80 %, at the growth caps). Ragdoll: the
  stock agent's (272 kg over 15 bodies). The hands are mittens (thumb + one finger): the converter holds them rigid on the hand bone.
- First-person arms unchanged: the vmdls point at models.py's `models/player/cs16/shared/firstperson_arms.dmx` + sleeves. The shadow
  template's tools preview pose is beside them as `shared/tools_preview_shadow.dmx`. Paths and file names are as before (no script change).
- `build_all.sh` runs shadow16 after models.py (`CS16_SHADOW=0` keeps models.py's bodies; template `CS16_SHADOW_TEMPLATE`, default
  `C:/source1/playermodels/template`).
- Deploy `F:\CS2Offload\cs16_deploy_20261205\r18\deploy_r18.py` (backups of the pre-r18 files in `r18\backups`): 16 vmdls compiled
  per addon, 0 failed, 22:46 20 Dec. Compiled, not seen in game (TESTING r18 items). Previews: `D:\work\cs16_shadow\preview`.
- Also in the `skink52/slime-mg-models` release `library-2026-12-16` as `cs16_playermodels.zip` (compiled files, with SHA256SUMS).

8 Dec 2026, r17 (skink52: "the "terrorists" or "counterterrorists" win audio at end of round plays twice").
- Cause: CS2's announcer (`soundevents/vo/announcer/game_sounds_cs2_classic`: `Event.TERWin`, `Event.CTWin`, `Event.RoundDraw`,
  with a 0.5 s delay, and `Event.BombPlanted` / `Event.BombDefused`) says the result itself when the script ends the round, after the
  script's own 1.6 radio line. The plant and defuse lines were doubled the same way.
- Fix: `RESULT_RADIO: false` (config): the script no longer plays terwin / ctwin / rounddraw / bombpl / bombdef; CS2's classic
  announcer says them once, dead players included. The round-start lines and "Fire in the hole" are the script's alone and stay.
  Muting CS2's events by name in `soundevents_addon.vsndevts` was tried first and taken back before anyone heard it: an addon event
  with a stock name did not stop CS2's own on 5 Dec (gun shots), so it could not be trusted.
- Checks: api 0 problems, tscheck OK, core rules, mock 64 players 300 s on all three maps (15 rounds, plants and defuses). Deploy
  `F:\CS2Offload\cs16_deploy_20261205\r17\deploy_r17.py` copied `cs16.js` and compiled `cs16.vjs_c` into all three addons at 15:21
  8 Dec (0 failed); the sound events are as r16 left them. Not heard in game.

7 Dec 2026, r16, before the dust2 Workshop upload (skink52: "!knife strips the knife, but doesnt give anything. let's just remove
the !knife command - people with default knives get the cs1.6 one, others dont"; "dust2 lighting solved - ... make sure this is
part of the building/import pipeline ... make sure it's an active check for maps").
- `!knife` / `/knife` removed (command, help line, SlimeMG input word, `KNIFE_16`, the swap and SetModel fallback). Default T / CT
  knives still show the 1.6 knife through weapons.vdata; inventory knives keep their own. weapons.vdata still gives the Classic
  Knife (`weapon_knife_css`) the 1.6 model too (no asset rebuild before the upload); a player with the Classic Knife sees the 1.6 one.
- `TIMING` off (it logged the script time once a minute). DEBUG flags were already off.
- Steam descriptions: no AUG / SG 553 zoom (r13), no `!knife`, inventory knives keep their look; the credit line as skink52 edited
  it on dust2 (the tool now writes it that way for all three).
- Checks: api 0 problems, tscheck OK, core rules, mock 64 players 300 s on all three maps. Deploy
  `F:\CS2Offload\cs16_deploy_20261205\r16\run_r16.sh` copied `cs16.js` and compiled `cs16.vjs_c` into all three addons at
  17:45 7 Dec (0 failed). Not seen in game.
- Lighting checks made active: `tools/mapsanity.py --light` (repo root) flags probe volumes over 128 voxels an axis, probe origins
  in the void (rays leave the map on 2+ sides), moondome faces, env_sky without toolsskybox faces. Run on the pre-r15 vmaps it
  flags exactly nuke tiles 1, 2, 5, 6 (the inside-out ones), dust2's moondome and missing shell; the r15 vmaps are clean.
  `build_all.sh` stops on a finding; `tools/probecheck.py` exits 1 on a WRONG volume (run it after each lighting build); the port
  pipeline's stage C `probes` step lists the same findings in TO CHECK (ba_jail_seaside, mg_kohztec_course and mg_monsoon have
  probe volumes over the cap).

7 Dec 2026, r15 (skink52: "guns still dark in several areas where they shouldn't be. it seemed to slightly fix it but still
pretty bad, especially coming out of B side tunnels onto site on dust 2. please determine what EXACTLY is causing it, and correct
it. we don't need moondomes anymore i think too if each map gets its own skybox").
How it was found (`tools/probecheck.py` does it for any build now): the compiled probe atlases decoded (Source 2 Viewer CLI, `env_light_probe_volume_atlas*.vtex_c` -> slices; atlas
x/Y/Z and sizes from the compiled entity lump) and compared with sun rays traced through the 1.6 hull, at eye height over every
floor, and against Valve's de_dust2.
- Not the cause: the probes' baked sun. On dust2 it matches the trace on 96-98 % of playable air (misses only on shadow edges);
  at the B tunnel exit (x -2000, y 1884-1950) the probes say full sun, as the floor does.
- dust2 at the B tunnel exit: the baked probes are right there (full sun; up-facing fill 0.16-0.30, lower than the open site's
  0.45-0.6 because the walls hide most of the sunlit ground). A first reading of "no sky light on dust2" (up-facing light under
  open sky orange, blue/red 0.49) was wrong: dust2's 1.6 sky is pale and its sand bounce about twice nuke's; in shadow, under open
  sky, the up-facing blue is 0.15 on dust2 and 0.17 on nuke, so the sky light is there. Removing the moondomes and restoring the
  shell changed dust2's bake by under 10 %. **So the dust2 darkness is not in the baked data**: it comes from how CS2 lights the
  gun at run time (not readable from the files). **In-game verified fixed by the sky change** (skink52, 7 Dec: "dust2 lighting
  solved - whatever you did fixed it"): moondome faces / no toolsskybox shell darken guns in walled sunlit spots at run time.
- **Cause on nuke: four of six r14 tiles baked inside out.** Their origins were in the void outside the map; with "Ignore
  Unreachable Space" (flood_fill) the bake took the void as the reachable space: playable air read 0.97 shadowed (agreement with the
  trace 5-32 %). Dust2 and train tiles were fine (95-99 %).
- Fix (nuke): probe tiles' origins moved into air reachable from the spawns, 48 u from solid, edge fade 0 (`tools/probes.py`).
- Moondomes removed (skink52's call): moondome meshes out of all three maps (`tools/skyshell.py`; CS2's env_sky on the
  toolsskybox faces shows each map's 1.6 sky), dust2's toolsskybox shell (gone in the Hammer save of 7 Dec 15:53) copied back. `convert_map.py` builds both the same way; `preview/scene.py` draws the
  sky on toolsskybox faces. skink52's other dust2 Hammer edits (team_select, light brightness) are kept.
- Also found, not changed: no CLI build has a cubemap (`cubemaps/env_cubemap_array.vtex` is referenced but only Hammer's in-engine
  "Bake Cubemaps" makes it); the 1.6 gun materials are metalness 0, roughness 0.8, so it barely shows on them.
- Deploy `F:\CS2Offload\cs16_deploy_20261205\r15\run_r15.sh` (vmaps backed up in `r15\backups`). Final lighting builds rc 0 on all three
  (dust2 17:21, train 17:30, nuke 17:44, 7 Dec). probecheck sun agreement: dust2 0.950-0.979, train 0.982-0.988, nuke
  0.977-0.996 on all six tiles (r14: four at 0.05-0.32). dust2 in-game verified by skink52; nuke and train not seen in game.

7 Dec 2026, r14 (skink52: "weapon lighting is inconsistent across map - several areas weapons are dark despite baked shadows
indicating it should be a lit area"; "update testing doc to prune outdated tests related to multi arena").
- Cause: CS2 caps one light probe volume at about 128 voxels an axis and widens the voxels to fit. Each arena map had one volume
  over the whole map at `voxel_size 24`; the compiled atlases were 116x132x24 (dust2), 132x124x32 (train), 132x72x20 (nuke), so
  the probes were really about 43 u, 33 u and 55 u apart (nuke worse than the old 48). Valve's de_dust2 atlas is 192x176x120
  (many volumes), so the cap is per volume.
- Fix: `tools/probes.py` splits the box into tiles of at most 120 voxels an axis, 64 u overlap (dust2 and train 4 tiles, nuke 6);
  `convert_map.py` builds them, and `probes.py <in> <out>` patched the three addon vmaps in place (Hammer edits kept, the
  vmaps backed up to `F:\CS2Offload\cs16_deploy_20261205\r14\backups`). Final lighting builds: `r14\run_r14.sh` 16:06-16:33 7 Dec, rc 0 on
  all three (only the known train ladder errors). Compiled atlases now 216x124x88 (dust2), 92x176x80 (train), 108x176x144 (nuke)
  voxels: 2.4M / 1.3M / 2.7M probes, which is the full 24 u (before 0.37M / 0.52M / 0.19M). Not seen in game.
- Not changed: the second suspect from the 5 Dec diagnosis (func_brush rails casting real-time shadows); look at it if guns are
  still dark in places.
- TESTING.md pruned: the two-arena checks and the items r9-r13 replaced are gone.

6 Dec 2026, r13 (skink52, screenshots: "got flashbang mesh fill angles wrong? same with smoke"; "aug zoom is how it was before,
zooms but image isn't sharp and scope is in view. maybe just remove zoom from both aug and sg556").
- Grenades: r12's copied strip went in tilted (wide at the top, sticking out at the bottom): the axis came from all the
  grenade's faces, and the lever and ring skewed it. `fill_gap` now refines the axis from the body wall alone (the direction its
  normals are square to) and refits the centre on the wall; copies are limited to the round body (side faces from 0.6 R, end
  faces from 0.4 R), so the HE's fuse block is no longer copied. Checked on six-side renders of the CS:S meshes: the strip sits
  flush on the can / egg.
- AUG / SG 553: no zoom at all (`weapons_vdata.py` `NO_ZOOM`: no `aimsight`, `m_nZoomLevels` 0, as the AK-47).
- Deploy `F:\CS2Offload\cs16_deploy_20261205\r13\deploy_r13.py`. Not seen in game.

6 Dec 2026, r12 (skink52: "famas still has invisible sections. aug scope doesnt zoom but it does make bullets appear to come from
the centre bottom of screen and slows walk down. same w sg556"; "hole clearly visible here - front grip play side, up to trigger";
"flashbang still has hole in mesh too").
- FAMAS / Galil: r7's `mirror_missing` only mirrored faces whose centroid had no partner, which missed the FAMAS's slanted
  handguard on the player's side (+y), grip to trigger. New `mode: coverage` (`tools/weapons/build_weapon.py`): each side's outer
  faces are projected side-on, and a face is mirrored wherever the other side has nothing in front of it. Side check (side-on
  raster of +y vs -y walls): FAMAS 12161 px missing on +y before, 739 after (slivers at the mag well); Galil 298.
- Flash / smoke / HE: the CS:S viewmodels leave out the strip of the body the hand covers (flash and smoke ~70 deg of the can
  wall, HE a ~95 deg patch); doubling (r8) could not help. `items_build.py` `fill_gap`: the body (components on the long axis, not
  the lever or ring) unrolled into angle x height cells; the empty run is filled with the strip beside it, copied round the axis,
  6 deg overlap, 0.5 % inside the radius. `CS16_FILLGAP_DEBUG=<dir>` writes `<item>_gap.png` (white = CS:S, blue = added).
- AUG / SG 553: r4's dropped `aimsight` tag gives no FOV zoom in CS2 (zoom level set: zoomed walk speed; shots from the bottom
  centre). `weapons_vdata.py` `PLAIN_ZOOM` is empty again: CS2's own scope (FOV 45) with the 1.6 model.
- Deploy `F:\CS2Offload\cs16_deploy_20261205\r12\deploy_r12.py` (models + materials of the five items, weapons.vdata; changed files
  only, backups in r12\backups). Not seen in game.

6 Dec 2026, r11 (skink52: "if you press F through the skin menu, it doesn't apply any skin - make sure if no skin is selected
players are allocated a random one"). F in a buy zone opened the buy menu over the class menu, which dropped it with no class
picked. Now whenever the class menu goes away without a pick (F / the buy menu over it, cancel, !close, death) the player gets a
random model of the team it was opened for (`30_menu.js` `classFallback`; a team change still opens the new team's menu).
Mock: `mock_cs2.mjs 64 300 classf` presses F over every class menu and fails if the player has no model half a second later
(the old script fails it, the new one passes); api check 0 problems, tscheck OK. Deploy (`F:\CS2Offload\cs16_deploy_20261205\r11\run_r11.sh`)
copies `cs16.js` into the three addons and compiles `cs16.vjs_c` once CS2 is closed (it was open at 19:52). Not seen in game.

6 Dec 2026, r10 (skink52: "the heads are still elongated. can we drop the head bones down a little. or raise the shoulders even
more"; "write the steam descriptions for each map too, put them all in the content folder of the addons").
- **Heads 2 u lower, shoulders +4 u** (`models.py` `HEAD_DROP` 2.0, env `CS16_HEAD_DROP`; `SHOULDER_RAISE` 3 -> 4): the neck between
  the 1.6 neck and head joints is squeezed by 2 u, the head moves down with it (CS2's head bone and hit box stay where they were).
  Before the change the bind-pose silhouette already matched the 1.6 model's head height, so this goes past 1.6 for the look in game.
  Built into `out/models_r10` (+ `ragdoll_fix.py`), copied into the three addons (17 meshes each, old ones in
  `F:\CS2Offload\cs16_deploy_20261205\r10\backups`) and the 16 player vmdls compiled per addon, 0 failed. No map build needed.
  Compiled, not seen in game. `build_all.sh` picks the new defaults up.
- **Steam descriptions:** `tools/steam_description.py` writes `cs16_<map> STEAM DESCRIPTION.txt` into each content addon (a copy in
  the addon's `_gen`, so a hand-edited file is kept and the new text goes to `.new.txt`). The Workshop images are copied beside them
  in `workshop_images/`.

6 Dec 2026, r9 (skink52: "maybe we should just have one arena per map. it seems unnecessary to have more. just add support for up
to 32 spawns a side. don't rebuild the maps yet, do that at 2130"; then "update api calls, build, push. dont bother waiting for
2130"). Rebuilt 18:36-19:14 by `F:\CS2Offload\cs16_deploy_20261205\r9\build_r9.sh` (the 21:30 task was dropped): each map built with
1 map and (32, 32) spawns, deployed with CS2 closed (each vmap backed up to the addon's `backups\deploy_20261206_1843*`), compiled,
final lighting rc 0 on all three (only the known train ladder errors at 4868 -320). Compiled, not yet seen in game: the r9 checks
in TESTING. r8's queued entity builds were cancelled before they ran (its vmap patches and grenades are superseded by r9).
- **Workshop art** (6 Dec, skink52: "a high quality workshop preview for each map"): `preview/ws_*` renders a 1024 icon and 5-6
  1920x1080 gallery shots per map into `out/workshop/<map>/` (not in git: they show the 1.6 maps); see [workshop.md](workshop.md).
- **One arena per map.** `build_all.sh` builds `CS16_STACK` 1 by default (2 still gives the old two-arena layout); the map keeps
  its 1.6 height, one radar copy, one bomb target per letter (the r8 merge code with a single mesh each), 32 spawns per team (the
  converter already filled to `SPAWNS_PER_TEAM` 32). Script: one map = everyone on it (`MAPS_BY_PLAYERS` [[0, 1]]), no map
  rotation every 10 rounds, no `!<arena>` line in `!help`; loading screen says "up to 32 v 32". Mock: `mock_cs2.mjs 64 300` on a
  one-map dust2 runs whole rounds; `api.py --strict --check` 0 invalid (10 deprecated `Instance.*` calls, already there), tscheck OK.

6 Dec 2026, r8 (skink52 after r7: "a and b are still flipped", "me on b site, while the minimap says A"; "first created entity is
bomb site a. that's what it says on the cs2hammer default map"; "the flashbang has invisible faces too"). Patched; grenade deploy and
entity builds queued behind CS2 being closed (`F:\CS2Offload\cs16_deploy_20261205\r8\build_r8.sh`). Not seen in game.
- **Radar A / B.** The compiled entity lump was right in r7 (A = designation 0 = east site = Valve's A position, first in the lump,
  places BombsiteA / B on the right sites) and the radar still put A on B. Valve's maps have exactly two bomb targets; ours had
  four (one per letter per copy). Each letter is now ONE `func_bomb_target` (`cs16_site_a` / `_b`) whose two meshes cover the site
  in both copies, A created first (`convert_map.py` emits them after the copies; deployed vmaps by `r8\patch_r8.py`). A plant in
  either arena breaks that site's crates in both copies (one target, one BombExplode); the script finds the arena from the C4.
- **Grenades.** The CS:S flash / HE / smoke have 13 / 10 / 13 % open edges (one-sided lever, ring, spoon pieces); `items_build.py`
  now doubles every face of an item over 5 % open, reversed with flipped normals.
  The CS:S bodies also lack the strip the hand covers: r12 `fill_gap` copies the neighbouring strip into it.

6 Dec 2026, r7 (skink52 after r6: "a and b are still wrong on the mini map"; "heads are still slightly elongated - can shoulders be
brought up a bit"; "galil still has invisible face", with two first-person shots). Patched / rebuilt, deploy and final builds
queued behind CS2 being closed (`F:\CS2Offload\cs16_deploy_20261205\r7\build_r7.sh`). Not seen in game.
- **Radar A / B, the actual rule** (Valve wiki, func_bomb_target "Bombsite A and B"): A is the bomb target with the lowest entity
  index, B the highest, unless the nearest nav area has a place name: `Bombsite` / `BombsiteA` -> A, anything else -> B; the game
  then spawns `info_bomb_target_hint_A` / `_B` for the radar. r6's "last is A" idea was wrong. Every site now gets an
  `env_cs_place` (nav markup) named `BombsiteA` / `BombsiteB` round it (site box + 32 u sideways, 64 u below), A written first
  again (`convert_map.py`, deployed vmaps by `r7\patch_r7.py`). Needs a nav build, so final builds, not entity builds.
- **Galil / FAMAS.** Doubling the faces (r5) showed the inside of the far wall: 1.6 never modelled the near side. Sideways faces
  near the gun's centre plane (the muzzle's middle) with no partner on the other side are now mirrored across it
  (`build_weapon.py` `mirror_missing`, set by `weapons16_build.py` with `double_sided`): Galil 227 faces, FAMAS 172. Back-face
  render before / after: the open side was all inside, now closed but for slivers.
- **Shoulders** 3 u above the 1.6 shoulder height (`SHOULDER_RAISE` 1.5 -> 3.0); 8 classes + packs + first-person arms rebuilt
  (`out/models_r7`).

6 Dec 2026, r6 (skink52 after r5: "A bomb site on dust2 still says B on minimap and vice versa"; the Glock's shot sounds like a
burst, a burst like 3x3). Patched in the deployed addons (`F:\CS2Offload\cs16_deploy_20261205\r6\patch_r6.py`, backups beside it)
and in the tools for the next build. Not seen in game.
- **Radar A / B** (superseded by r7: the order idea was wrong). In r5 both the vmap's `bomb_site_designation` (0 / 1) and the overview's `bombA_x` ... were right and CS2 still
  swapped the letters, so they don't decide it. The file order was A, B, A, B over the two copies; the swap fits CS2 taking the
  radar's A from the last bomb target and B from the first (inferred from this one case). `convert_map.py` now writes each copy's
  sites B before A (B, A, B, A: last is an A, first a B); the deployed vmaps were reordered the same way and entity-built.
- **Glock sound.** `glock18-1` is 1.6's three-shot burst sound and CS2 plays the shot event per bullet; `sounds.py` now uses
  `glock18-2` (the single shot). Deployed vsndevts switched and compiled (2 refs each, 0 failed).

6 Dec 2026, r5 (skink52: A / B were swapped "on the radar"; "we stacked them so the radar was accurate", "make the below map not
be touched by shadows from the top map", the Galil still see-through, shoulders slightly higher). Built, deployed and compiled in
the three arena addons (`F:\CS2Offload\cs16_deploy_20261205\r5\`, 155 files per addon, 0 failed); final lighting builds all OK:
dust2 24 min (3894 nav areas), train 20 min (3110), nuke 31 min (4289); train's unconnected-ladder and nuke's physics hull
messages are the ones r4 had.
Not seen in game.
- **Copies straight above each other again, far apart** (`convert_map.py`): r4's sideways offset is gone. A ray from the lower copy
  towards the sun rises (footprint length along the sun) x tan(sun elevation) before it is past the upper copy's footprint, so
  the copies are that + the map's height + 1024 apart: dust2 10752 u (sun 60 deg), train 12288 u (65), nuke 22016 u (70). Nuke's
  copies would pass the world edge (kept inside +-15000), so both moved down 7680 u; dust2's and train's lower copies keep the
  1.6 z. Same x,y: one full-detail radar again, the lowest copy drawn (`loading.py`). Whether the bake still dims the lower
  copy's sky light under a copy that far up is for the in-game check.
- **Radar A / B.** The generated overview had no `bombA_x` / `bombB_x` / spawn keys (Valve's `de_dust2.txt` has them), so CS2
  put its own A / B markers somewhere else. `loading.py` now writes the site centres and the mean CT / T spawn as fractions of
  the radar (dust2 A 0.75 / 0.28, B 0.31 / 0.25: on the red letters). Nuke's A and B are one above the other, so their markers
  nearly meet, as on Valve's nuke.
- **Galil / FAMAS.** r4's `F_RENDER_BACKFACES 1` compiled into the vmat (checked in the vmat_c) but the Galil's open side stayed
  see-through in game. The 1.6 Galil is a half shell: seen from the side CS2 shows, every surface is a back face. The faces are
  now doubled in the mesh, reversed with flipped normals (`build_weapon.py` `double_sided`, set by `weapons16_build.py` where
  over 20 % of edges are open); the vmat flag is no longer written.
- **Shoulders** 1.5 u higher on top of the 1.6 shoulder height (`models.py` `SHOULDER_RAISE`, env `CS16_SHOULDER_RAISE`).
  The 1.6 skeletons can't be used as they are: CS2's animations, hit boxes and weapon attachments need CS2's skeleton.

6 Dec 2026, r4 (skink52's in-game notes on r3). Built, deployed and compiled in the three arena addons
(`F:\CS2Offload\cs16_deploy_20261205\r4\`); not seen in game. Changed assets compiled (38 per addon, 0 failed; a model
whose `.dmx` changed but not its `.vmdl` text is compiled by folder, `r4/compile_r4.py`), then the final lighting build per map:
all OK, dust2 14 min (3963 nav areas), train 11 min (3110), nuke 35 min (4265). Train's "unconnected ladder" errors and nuke's
physics hull warnings were in the 5 Dec builds too.
- **`mg_cs16` retired.** One map per addon now; its content and game folders moved to `F:\CS2Offload\archive_mg_cs16_20261206\`.
  `build_all.sh` with no map still builds it.
- **C4 would not plant.** The generated `func_bomb_target` (and door `trigger_multiple`) meshes were written with `physicsType
  "none"`: nothing touches them. Now `"default"`, as Valve's maps; `func_buyzone` stays `"none"` on purpose (cs2-gotchas).
- **A / B "swapped" on dust2:** not found. The 1.6 targets are `tgt_a` east (x 1152) and `tgt_b` west (x -1536), and the vmap sets
  `bomb_site_designation` 0 / 1 to match; asked skink52 where it showed (TESTING r4).
- **Shadows of the upper copy on the lower one.** The upper copy also moves sideways, along the map's narrower axis towards where
  the sun shines (light_environment yaw), by its width + 2048 rounded up to 512 (`STACK_SIDE`): dust2 +7168 x, train and nuke
  +6144 y. The radar now covers and labels both copies (`tools/loading.py`), at about half the old detail.
- **HUD off by default** (`HUD_MODE: 'off'`): CS2's own health / ammo can't be hidden without hiding chat, so two HUDs only
  confused. Menus and centre messages still draw; `!hud raised` / `classic` turns the 1.6 HUD on per player. The "109" / "105"
  health and armour were stale digit classes, not real values (health is read from the pawn): a cell the HUD cache hasn't drawn
  yet now clears all digit classes first (`hudNum`).
- **Necks.** The even torso stretch (x1.44 up, from the hips to CS2's neck) went on through the neck, so the neck was 1.44x long.
  Above the 1.6 neck joint the torso now grows by GIRTH only (`NECK_GIRTH`): heads ~2 u lower, silhouette IoU from the hips up
  0.913 -> 0.936 (terror), 0.893 -> 0.921 (arctic).
- **`/knife` gave the inventory knife back.** CS2 swaps a given `weapon_knife` / `weapon_knife_t` for the loadout knife. `!knife`
  now gives `weapon_knife_css` (the Classic Knife), whose vdata model is the 1.6 knife too (`items_build.py` item `knife_classic`,
  IoU 0.98); the SetModel fallback stays. Whether CS2 gives that class as itself is for the in-game check; players who own the
  Classic Knife see the 1.6 knife on it.
- **Guns** (`weapons16_build.py`): the Galil and FAMAS are modelled on one side only in 1.6 (36 % / 24 % open edges): their vmats
  render back faces. The AUG's and M4A1's mag textures also cover other pieces (AUG: two by the scope / handle, one at the front
  grip; M4A1: two on the receiver), which left with the mag: only pieces in the stock mag's box move now. P2000 (no 1.6 gun): the
  1.6 USP without its silencer (`EXTRA`), IoU 0.85; the fit now measures only vertices the kept faces use (each glTF part carries
  the whole vertex list). The SCAR-20's (1.6 SG550) "rectangle" is the 1.6 forearm's flat top cover, part plain grey in its
  texture: left as 1.6 has it.
- **AUG / SG 553 zoom**: r4 dropped their `aimsight` tag for a 1.6 FOV-only zoom; CS2 then gives no zoom at all (r12: back on
  CS2's scope; r13: no zoom at all, `NO_ZOOM`).

6 Dec 2026, night (skink52: "yes, download" CS:S; "bring in the css knife too, unless there's a 1.6 knife; only the default CT and T
knife overwritten; a /knife command to revert to the 1.6 knife").
- **CS:S models.** CS:S dedicated server (app 232330, SteamCMD anonymous, 2.4 GB) in `F:\CS2Offload\css_ds`; the models and materials
  used are extracted to `F:\CS2Offload\css_extract` (`tools/css_extract.py`). `tools/items_build.py` builds the Elites (`v_pist_elite`), HE /
  flash / smoke grenades (`v_eq_*`) and C4 (`v_c4`) from CS:S, and both default knives from the 1.6 `v_knife` (there is a 1.6 knife, so
  no CS:S knife), each fitted to its stock CS2 model (Source 2 Viewer decompiles in `C:\source2\projects\cs16\stock\weapons\models`).
  Fits (three-view silhouette IoU): Elites 0.89 / 0.89 (slide, hammer, trigger, mag on their `_r` / `_l` bones, own drop mag),
  HE 0.71 (pull ring, pin, lever on `ring` / `pin` / `handle`: they come off when thrown), flash 0.73, smoke 0.84 (one CS:S bone: pin and
  lever pieces go to the nearest stock part, the flash's lever stays on), C4 0.65 (turn fixed to the brick's own faces: a free turn tilted
  the narrower CS:S brick ~10 degrees to fill CS2's twin brick; CS2's screen mesh left out), knife 0.82 / knife_t 0.74. Pictures:
  `out/items_build/<item>_fit.png`. Deployed + compiled in the three arena addons (`F:\CS2Offload\cs16_deploy_20261205\r3\`,
  `stage_r3.py`); `out/weapons_build` now holds them too, so `build_all.sh` copies them and names them in `weapons.vdata`.
- **Knives.** Only `weapon_knife` (CT) and `weapon_knife_t` get the 1.6 knife (vdata `m_szWorldModel`); inventory knives are their own
  vdata classes (`weapon_knife_karambit`, ...) and keep their models. `!knife` / `/knife` (`CONFIG.KNIFE_16`): the player's own knife
  is swapped for the team's default knife at once and on every spawn until asked again; if CS2 hands the inventory knife back on that
  give, the knife entity's model is set to the 1.6 one instead (`knifeCheck`, 0.2 s later; whether a weapon `SetModel` also changes the
  first-person view is not known). Mock: inventory knives on a quarter of the players, 53 swaps, 0 errors.

5 Dec 2026, evening (skink52: "/command support", Galil / MAC-10 mags, CS:S elites / grenades / C4, bots out as players join).
Deployed to and compiled in the three arena addons (`F:\CS2Offload\cs16_deploy_20261205\r2\`); `mg_cs16` not touched. Not seen in game.
- **`/` commands.** The script already took `!` and `/` in chat, but CounterStrikeSharp hides every `/` line on the server. Each
  command is now also a script input, `cs16_cmd_<word>` and `cs16_cmd_<word>_<arg>` (`/buy ak47` -> `cs16_cmd_buy_ak47`; 80_main.js
  `CMD_INPUTS`: every command, buy name, `hud_<mode>`, map key), and SlimeMG passes `/` lines on as those inputs (slime-mg-gm
  `MapChat.cs`, SlimeMG.json `MapChatCommands` `{"cs16_script": "cs16_cmd_"}`; built, static test passed, not run on the server).
  In a local game (no CounterStrikeSharp) `/` lines reach the chat hook as before. Mock: 2110 inputs, 0 errors.
- **Bots leave as players join.** `CONFIG.BOT_QUOTA_MODE: 'fill'` sends `bot_quota_mode fill` at load: `bot_quota` counts humans,
  and CS2 kicks a bot for each human who joins (`bot_quota 10` = 10 players; `bot_quota 40` for both arenas).
- **Galil and MAC-10 mags.** Both had a separate mag piece after all; the auto-mag test was too strict sideways (the 1.6 mags sit
  ~1 u off the stock bore plane). Now: inside the stock mag box along and up / down, middle within 0.6 u of it sideways. Galil: the
  mag slab (+ a 4-face lever behind it) on `magazine`; MAC-10: the long mag in the grip on `clip`. The other 21 guns are unchanged.
- **Compiled map script was missing** in all three arena addons' game folders (only `mg_cs16` had one): outside `-tools` they would
  have run without the 1.6 script. Compiled now (`cs16.vjs_c`, cs2-gotchas "changed map script" row).
- **CS:S elites, grenades, C4:** skink52 said yes to the download (6 Dec, above).

5 Dec 2026, afternoon (skink52's answers to the morning run). **Three new addons, one per 1.6 map: `cs16_dust2`, `cs16_train`,
`cs16_nuke`**, each the map twice, one copy 2048 u above the other: two arenas, up to 16 v 16 each, every copy with its own 1.6 bomb
sites. Built with `tools/build_all.sh <HL> <CS2> <map>`, deployed (content + game, records in `F:\CS2Offload\cs16_deploy_20261205\`),
models compiled, and a final lighting build per map (`rcompile.py map ... --preset final`, light probes at 24 u): all three OK, 0 failed,
light baked in ~5 min each, nav on both arenas (dust2 3903 areas, train 3115, nuke 4293). The addon's materials have to be compiled
before the first CLI map build (cs2-gotchas, Vis and compile); the first attempt baked no light. Logs: `F:\CS2Offload\cs16_deploy_20261205\`.
`mg_cs16` stays as it was, apart from its 16 player models (shoulder / neck fix, compiled).

**For skink52 to check in game** (`map cs16_dust2`, then train and nuke; `bot_quota 10`, then 40 for both arenas):
1. **Shoulders and neck** (all 8 classes, also on `mg_cs16`): no raised lump at the back of the neck, shoulders level with the base of
   the neck as in 1.6. Silhouette check (`preview/silhouette.py`): side view, hips up, IoU 0.61 -> 0.83 against the 1.6 model.
2. **1.6 guns** (23): each gun shows the 1.6 model in first and third person, in the hand (not floating or sunk), the mag drops on
   reload, dropped guns lie on the floor. Elites, grenades and C4 are CS:S's, the default knives 1.6's (6 Dec). A wrong one: `<gun>_fit.png` in `out/weapons_build`.
3. **Arenas**: under 33 players everyone plays the lower copy; with 33+ both run, each with both bomb sites; `!lower` / `!upper`.
   Nothing of the other copy is visible or reachable (2048 u apart, sky between).
4. **Lighting on weapons** in the spots that were dark on mg_cs16 (probe voxels now 24 u).
5. **Bots** roam on each map (nav built per map).
6. **Ragdolls** (every custom model, all addons, patched this morning and recompiled): bodies drop like stock agents.

**Done elsewhere this session**
- Ragdoll fix on every other player model (1,448 vmdls in 7 addons, compiled; `chicken_dude` was missed, done later) and in
  `create/playermodels/pipeline.py` for new batches. The `skink52/slime-mg-models` release has `playermodels_patch.zip`,
  `playermodels_own_arms_6.zip` and `model_source_for_arms_6.zip` with it (get_models.py takes them first).

## Changes, 5 Dec 2026 afternoon

### One addon per map, two stacked arenas (built, deployed)
skink52: "each cs1.6 map is its own project, two instances stacked ... so the bomb sites remain accurate; two 16v16 arenas per map".
`build_all.sh <HL> <CS2> <map>` sets `CS16_MAPS=<map> CS16_STACK=2 CS16_VOXEL=24` and writes `out/<map>/addon`, `out/<map>/game`
(addon `cs16_<map>`; the template is that addon's own vmap once it exists, so Hammer edits outside `cs16_gen` survive a rebuild).
`convert_map.py` converts the BSP once and places it twice: `lower` at the 1.6 coordinates (the radar still matches) and `upper`
`ceil((height + 1024) / 512) * 512` u above (2048 on all three). Each copy has its 32 + 32 spawns, buy zones, both bomb sites and nav seeds.
The script: `MAPS_BY_PLAYERS [[0, 1], [33, 2]]` (33+ players: both arenas), `ROUNDS_PER_MAP 0` (no rotation), `!lower` / `!upper`.
Loading screens from `tools/shots.py` (T spawn, CT spawn, site A); the radar draws the lower copy only. Light probe voxels 24 u
(the weapon-lighting diagnosis below). Not seen in game.

### 1.6 weapon models (built, compiled, in the three arena addons)
Source 2 Viewer CLI decompiled the 23 stock guns (`C:\source2\projects\cs16\stock_flat`). `tools/weapons16_build.py` fits each 1.6
gun (`out/weapons16/<gun>.glb`) to its stock gun's side silhouette (scale 0.75-1.35 x the length ratio, offset by FFT overlap), centres
it sideways on the stock bore, maps mag / slide / bolt by 1.6 texture name (or mag pieces inside the stock mag's box), drops small parked
pieces outside the stock box (the M3's spare shell), and runs the trenchwarfare builder. IoU 0.55 (M249) to 0.92. `build_all.sh` copies
`out/weapons_build` into the addon and `weapons_vdata.py --models` sets `m_szWorldModel` for the 23 classes. Not seen in game.
Galil and MAC-10: first built with no mag piece (the reload dropped an invisible stub, which needed the gun's own material: builder
fix, else "missing material" on compile); the evening run found their mag pieces (Resume here).
Elites, grenades, C4 (CS:S) and default knives (1.6): `tools/items_build.py`, 6 Dec (Resume here).

### Shoulders and neck (changed, compiled on all four addons)
skink52 (in game): "back of neck around c1 very heightened, shoulders dropped". Two causes, checked with `preview/silhouette.py`
(front + side silhouette against the 1.6 `.mdl`, a stock agent outline, IoU from the hips up):
1. per-segment spine stretching to CS2's joint spacing pulled the upper chest up 1.6x; now one even stretch from the hips to CS2's
   neck height (`TORSO_EVEN`), and the clavicle / arm joints are raised to the 1.6 shoulder (`SHOULDER_KEEP_HEIGHT`, the GMod method);
2. the torso was also turned from 1.6's hip-to-neck line (2 deg forward) onto CS2's (2.5 deg back), carrying the neck and head ~2 u
   behind CS2's head bone and the stock agent's head: the bulge at the back of the neck. Now upright (`TORSO_UPRIGHT`).
Side view, hips up, all 8 classes: 0.61-0.64 before, 0.80-0.86 after; front view 0.87-0.93. The rest is leg stance (1.6's reference
pose stands wider; animation drives both). Env `CS16_TORSO_EVEN=0`, `CS16_SHOULDER_KEEP=0`, `CS16_TORSO_UPRIGHT=0` bring each back.

## Findings and changes, 5 Dec 2026

### Weapon sounds (changed, compiled)
The 1.6 gun sounds replaced CS2's events by name (`Weapon_AK47.Single` ...) in `soundevents_addon.vsndevts`; skink52 heard CS2's shot
first and the 1.6 one a moment later. Each weapon's `scripts/weapons.vdata` names its shot events (`m_aShootSounds`:
`WEAPON_SOUND_SINGLE`, `WEAPON_SOUND_SPECIAL1` for the silenced M4A1-S / USP-S, `WEAPON_SOUND_SINGLE_ACCURATE` for the Negev).
`tools/weapons_vdata.py` now writes the addon a `weapons.vdata` (CS2's current one read from pak01, only the shot events changed) that
points 23 guns + the C4 at copies named `cs16.<event>`, which CS2 has no stock version of. The stock-name overrides stay too.
Also found: CS2's own names differ in case from our table for three guns (`Weapon_scar20`, `Weapon_SG556`, `Weapon_Elite`); the vdata
route matches without case. **Re-run `weapons_vdata.py` after a CS2 update that changes weapon stats** (the addon's vdata replaces the
stock one, stale numbers included). Compiled: `weapons.vdata_c` (ak47 shot = `cs16.Weapon_AK47.Single`) and the sound events (124,
the 30 `cs16.Weapon_*` among them). Fallback if this fails in game: delete `scripts/weapons.vdata` from the addon (content + game) to
go back to CS2's sounds for guns.

### Ragdolls (changed on cs16's 16 models, compiled; tool for all models)
Stock `tm_phoenix.vmdl_c` physics: 272 kg over 15 bodies (pelvis/spine 50, thighs 35, calves 25, head 12, arms 7, hands/feet 3), inertia
scale 7, angular damping 1-3, joint friction 0.16-0.38. Every custom player model built from a decompiled agent (cs16, gmod batch,
monsoon...) compiled with mass 0 (engine default from the capsule volumes), inertia 1, no damping and frictionless joints
(`motion_resistance "none"`): light and springy, so the death push throws them. New `create/playermodels/ragdoll_fix.py` adds a
`PhysicsBodyMarkupList` (`target_body`, `mass_override`, `inertia_scale`, `linear_damping`, `angular_damping`, drags) and
`motion_resistance "friction"` + `friction` per joint, with the stock values read from the VPK. It also removes the decompile's empty
`CPhysicsBodyGameMarkupData` game data, which the compiler otherwise rejects as "Duplicate target body ... in body markup". Compiled
`terror.vmdl_c` reads back identical to stock (masses, inertia, damping, friction). `build_all.sh` runs it after `models.py`.
Map-side alternatives checked: `phys_pushscale` is a disallowed Workshop convar (cs2-gotchas), so the model fix is the route.

### Bots / nav (fixed in the tools; needs a full build)
The compiled nav has **0 areas on dust2** (nuke 2102, train 1573), so dust2 bots stand at spawn. `convert_map.py` put one
`point_nav_walkable` per map, then its map-wide pass moved every seed to dust2's T spawn, 48 u in the air (all 4 seeds in the vmap sit
at -832 -704 176). Fixed in `convert_map.py` (a seed over a T and a CT spawn of each map, 16 u up, left there) and
`tools/fix_nav_seeds.py` patches the existing vmap (6 seeds; installed in the content addon). A nav-only test build of the patched map
(`rcompile.py --preset nav`, a separate `mg_cs16_navtest` map, 14 min, removed afterwards) gave **dust2 2014, train 1573, nuke 2102 areas**
(5689; the live vpk has 3675 with none on dust2). So the seed sitting 48 u in the air was the cause; the live map changes with the next full build.

### Loading screen (changed, compiled)
The title band was at x 80 and y 890-1010: CS2 scales a slide to cover the screen, so 4:3 cuts 240 px each side and 21:9 keeps only
y 128-952 (`create/loading.py overlay` draws these). `tools/loading.py` now draws the band at y 740-950 and the text from x 280, under
1360 (CS2's own column on 4:3). The three deployed slides were re-framed (picture above the old band, cover-scaled by 1.26, new text);
a full `build_all.sh` re-render makes them from the map shots instead. `loading.py` also finds a font on Windows now.

### Buy menu on B (answer: not cleanly; workaround)
The map has `info_map_parameters` buying = "Nobody can buy", so CS2's B opens nothing and `IsBuyMenuOpen()` (which the script already
polls, `BUY_KEY_CS2`) never turns true. Letting CS2's menu open would let players buy CS2 items at CS2 prices with the 1.6 money (it is
CS2's account) and cs_script has no purchase hook to stop it (`point_script.d.ts`: only `IsBuyMenuOpen`), and our panel can't hide
CS2's menu (keyboard buys in it work anyway). Workaround with no risk: players `bind b +lookatweapon` (B then does what F does: the
1.6 menu in a buy zone). Proposed: add that line to `HELP_LINE` / `!help`. Not changed.

### C4 and bomb sites (answer: keep them)
C4 here is not map-scripted: the script gives CS2's own `weapon_c4` (`70_game.js` `giveBombs`), CS2 plants it and reads
`IsBombsiteA()`; the planted bomb, its timer, defusing and the HUD bomb icons are CS2's. Without `func_bomb_target` the bomb can't be
planted (`mp_plant_c4_anywhere 0`), bots lose their bomb objective (they'd only hunt), the 1.6 HUD's C4 blink-in-site and the
rounds' bomb win paths stop working. Remove them only if the C4 is replaced by a scripted bomb (TESTING.md item 3 asks whether
two bombs can be planted at once on two maps; that is the case that would need it).

### Weapon lighting (diagnosis, 5 Dec; r14 found the real voxel size, see Resume here)
The sun is `directlight 3` = **Stationary** (CS2 `lights2.fgd`: dynamic direct light with baked shadows); the 104 `light_omni2` are
Static. A weapon or player is lit by the light-probe grid, not the lightmap: Stationary sun shadow on dynamic objects comes from the
probe volume's baked direct-shadow texture (`lightprobetexture_dlshd`) and the static lights from its baked probes, at the volume's
voxel size. The three `env_combined_light_probe_volume` use 48 u voxels (`voxel_size 48`, flood fill and voxelize on). A 48 u cell
next to a wall or a shadow edge takes in samples from the dark side, so a gun can be dark one step from a lit floor: what skink52 sees.
Second suspect: 41 `func_brush` (from 1.6 `func_illusionary`), 21 `func_breakable` and 17 doors cast real-time shadows
(`disableshadows 0`) but are not in the bake; 14 are large (fence rails 1024 x 8 x 48 on nuke, a 1152 u one on train at
5824 -1634 -89, 608 x 72 slabs at 2688 -4644 / -5036 / -6016 -46). No nodraw/clip meshes cast shadows (`castshadows false` on sky,
clips, triggers, ladders, buy zones). Proposed (needs a full lighting build, skink52's call): `voxel_size 24` on the three volumes
(8x the probe memory) and `disableshadows 1` on the func_brush rails. In game first: note two or three spots where the gun goes dark
(`getpos`), so the change can be checked against them.

### Weapon models (morning: extracted; afternoon: built, see above)
`tools/weapons16.py` reads every `v_*.mdl` posed at its idle frame (new `MDL.pose()` decodes GoldSrc animations: the reference pose
leaves silencers and mags parked away from the gun), leaves the hands out and writes `out/weapons16/<gun>.glb` (+ textures,
`weapons16.json`, `sheet.png` side views): 29 items (24 guns, knife, 3 grenades, C4), +X muzzle, inches. The CS2 model each replaces and
the stock base the trenchwarfare builder (`tools/weapons/build_weapon.py`, docs/weapons_handover.md) rigs it to are in the table at
the top of the tool. Stock bases decompiled on the PC (`C:\source2\projects\trenchwarfare\stock`): AWP, SSG 08, G3SG1, SCAR-20, Glock.
The other 24 need Source 2 Viewer CLI (`-d` decompile of `weapons/models/<base>/<base>.vmdl_c`), not installed. Per gun after that: a
builder config (`shift_wo` / bore alignment, mag and slide rules: M3's loose reload shell goes via `drop`), then `weapons_vdata.py
--models` sets `m_szWorldModel`. Detail bar: 1.6 guns are 212-966 triangles with 8-bit textures; they will look like 1.6 (that is the
point), not like CS2 guns.

