# Working notes (AI session log)

Read this first when resuming. Newest state at the top.

## Smaller download (30 Dec 2026; compiled, and compared in CS2 at 15 or 16 spots a map: no difference seen)

skink52: the maps are over 1 GB, "do 1-3 for all maps"; sandbags are not to be touched. **1,591 -> 1,178 MB.** 258 pictures at 1024 (`data/textures_1024.txt`; `create/texture_shrink.py`), materials compiled, the main map's .vpk is the same file as before.
3D skybox: `create/sky_lods.py <addon> <skybox> --box 7500 6500 --lean`, then the maples with `--box 6400 5400 --unit 7.8` and their new far LOD (`models/tw/bare/maple_tree_0*_far1.smd`, from `foliage_lod.py`): 91 -> 66 MB.
`tools/deploy_tw.py` halves the pictures again after every deploy (`out/` and the stage keep the full ones). Everything from before: `F:/CS2Offload/pre_texsize_20261230`. Uploaded 30 Dec 2026, 15:1x.

> **Committed untested, 14 Dec 2026** (skink52: commit now, test the next time this project is worked on). Check in game before building on it: `TESTER_NOTE_HUD.md` (the HUD failsafe note for testers) next to the 13 Dec HUD failsafe: read it against what the game shows.

> **Warfare overhaul, phase 1 done, 22 Dec 2026: read [docs/OVERHAUL_WARFARE.md](docs/OVERHAUL_WARFARE.md) first.** Fog, trench extension, Battlefield 1 soldiers, look and shop:
> causes, measured plan, build order, open questions. Nothing is in the map or the script yet. The staged patches to build from are in `out/ov_warfare/integrate/` (not in git).
> The shop script is staged in `out/ov_warfare/shop/`; `docs/SERVER_SHOP.md` is rewritten there and is committed with it, not before. `!uniform` goes away with it.
> **Resume here (phase 2, building since 22 Dec):** `out/ov_warfare/RESUME.md` (not in git) says what runs, what comes next and what skink52 approved.

## Resume here: the build of 28 December 2026 is in the addon, pruned and seen in CS2

Script version in the hello line: `1 1.2`. **Uploaded on 28 December 2026, 01:19** (Workshop item 3849075473, 1,592 MB; the tools only upload as Public, skink52 sets it to Unlisted by hand). Nothing pushed until skink52 has seen it and likes it. Sheet for them: [docs/PLAYTEST_27DEC_NIGHT.md](docs/PLAYTEST_27DEC_NIGHT.md). The script is frozen but for faults.
- **In-game verified** (hidden desktop, one player; the uniforms on a second, driven player on a test server): the mine's rooms on the British half and four on the German; the charge: laid in 10 s, count from 10, blast, the man inside dies and comes back, mortars out, +5, "New charge in"; all 19 shop uniforms standing, front and side, four of them crouched; the hello line; no error of the script in the console, 0.15 to 0.33 ms a tick; no missing file of ours.
- **Not checked:** sound, many players, frame rate, the real server plugin, the uniforms running and dead.
- **Fault found and mended in this look:** `mp_respawn_on_death_t/ct` are yes/no settings; `Console.GetConvarNumber` gives nothing for them and prints an error with its stack. The script then could not see that the mode config had put them back to 0. Now `ROUNDCFG.BOOL` reads them with `GetConvarBoolean`; on the test server's console: "mp_respawn_on_death_t was 0: set to 1". Only the script was compiled again (it is a loose file, not in the map's vpk).
- **Fault mended, built and seen in CS2 on 28 Dec, 16:21, **uploaded 28 Dec, 22:08** (item 3849075473, 1.48 GB in the tool; went up as Hidden, set to Unlisted by skink52 the same evening) (skink52, 28 Dec: "floating sandbags on the western entrance of eastern trench, same on other side"; their yes for the rebuild and upload the same day):** the rows of bags at (+-1948, -833) hung over the mine's second entrance (x +-1932) once it opened. Chain stage `9z_mend` (`tools/patch_mend.py`): the two rows out, the upper piece of the trench wall's player clip over the mouth back in (without the bags a crouch jump from the lantern on the crate cleared the planks before the mine opens). Staged map `out/step9/mend/mg_trenchwarfare.vmap`, made from the live one; guard, gameplay, mine and float checks as on the live map, rendered from eye height (simulated). Built with `run9.py` (37 min, all steps ok), 17 cubemaps, pruned; both entrances looked at on the hidden desktop with the planks in and after the mine opened by its own clock: no floating row, nothing else in the way (in-game verified, one player; the closed way over the planks is simulated only). Pictures: `out/sandbag_fault_28dec/in_cs2` (not in git). Hello line still `1 1.2`. Before: `F:/CS2Offload/trench_before_mend_20261228`; this map with and without cubemaps: `F:/CS2Offload/trench_build_20261228`. `check_float.py` reports such a row now ("over a hole"): the plank blocker used to count as its support.
- **Known and small:** the highlander's kilt glares white on the thigh when he stands between the viewer and a low sun; a bright speck at the right armpit of the British jackets when aiming; the fuse shows as a flame a metre high.
- **Size:** game folder 1,591 MB, 2,035 files (28 Dec, 16:21; prune stores `trench_prune_20261228b` and `c`). Before that: Prune stores `F:/CS2Offload/trench_prune_20261227` (652 files; 0 of them came back) and `trench_prune_20261228` (4 of the tools' own). The compiled addon before this build: `F:/CS2Offload/trench_before_mine_20261227/game`; this map with and without cubemaps: `F:/CS2Offload/trench_build_20261227`.
- `run8.py from_after` starts at the local step (the deploy is done). Two player rig: `D:/work/two_players/scenarios/g_trench.txt` and `g_trench_all.txt`.

### How it was prepared (27 Dec, evening)

skink52 (27 Dec): map compiles run overnight, once, on the final state; after this build the script is frozen but for faults.
- **New in it** (seen in CS2 as listed above): the one old mine with its charge ([MINE_ONE.md](docs/MINE_ONE.md)), solid room furniture, props that lean against the wall and not out of it, closed bag piles, new hats for the class soldiers, 19 shop uniforms (stage `9y_shop`, list `step48`), one HUD copy per slot (32), short messages, first person as the default in flight, sleeves without unit titles. Test sheet: [docs/PLAYTEST_27DEC_NIGHT.md](docs/PLAYTEST_27DEC_NIGHT.md).
- **The one command:** `python run8.py` in `out/ov_warfare/final` (not in git): gate and deploy, the local step after the deploy, forced compile, 3D sky and map with light. Log `go_live8.log`, result `BUILD_RESULT.md`. After it by hand: `buildcubemaps` in CS2, `prune_game.py --move`, a look, `prune_game.py` again.
- **Respawn rules:** `mp_respawn_on_death_t/ct`, freeze time and team intro are read back and set again (`ROUNDCFG.ENFORCE`); the whole list goes out again 2 s after the map start and at each round start, except time limit and round time. The limit of 24 shop uniforms counts the server's pack only, not the map's own.
- **After a chain that redraws the radar** (it does on `--resume` too): `render_sight.py` and `render_slides.py out/addon`, then the plain `deploy_tw.py`; the models of a new list must be copied over `out/addon` first, the checks read it.
- **Known and left:** the open back of two braziers in the mine (2 % of the model), G6's fur up close, the small bits of kit at the left hip of the trench raider.

## The build of 26 December is live and pruned (26 Dec 2026, 21:58)

**Compiled, pruned and seen in CS2** (hidden desktop, one player). Everything under "In it" below is in the addon. Test sheet for skink52: [docs/PLAYTEST_26DEC_NIGHT.md](docs/PLAYTEST_26DEC_NIGHT.md). Not uploaded; nothing pushed until skink52 has seen it and likes it.
- **In-game verified:** the four rifles and two pistols in all skins (0 to 3); light in the high drive, the listening gallery and at the break-in, no lamp light on the grass; the round restart; the switch `g1.0` sent from the console (at the map start: "CS2's own guns on this map"; after the second round began: refused, as meant). Script 0.22 ms a tick, 0 errors. No missing file in the console.
- **Not checked:** sound, two players, frame rate with many players, the switch with the real plugin.
- **HUD copies are `observable 0` now** (all 12; `patch_hud.py`, `make_map.py`): with 1 a watched player's panels stayed on the watcher's screen until he reconnected (seen on a server with mg_monsoon; not reproduced here). The installed map got it by hand after the deploy; `out/step9/chain` still holds the old value until its stage `8h_hud` runs again (`--chain`).
- **Prune:** players' files 1,533 MB, 1,963 files -> 1,385 MB, 1,384 files (579 unused, 147 MB); the tools' own 1,148 MB (89 files) moved too. After the look 0 of the 668 had come back. Store `F:/CS2Offload/trench_prune_20261226`; back with `prune_game.py --restore <store>`. **Any later compile can bring some back: look with `prune_game.py` again before an upload.**
- **Local step after every deploy:** `out/AFTER_DEPLOY.md` (git-ignored, skink52's PC only), before the map compile.
- **The gate's checks have 90 minutes each** (was 30): `check_seams` ran out of time on a busy PC and read as a failure. A time-out now says "NOT FINISHED".
- **To trigger a server message from the console:** `ent_create logic_relay {"targetname" "tw_mail.1.g1.0"}`, `ent_fire tw_mail.1.g1.0 AddOutput OnTrigger>tw_script>RunScriptInput>tw_srv>0>-1`, `ent_fire tw_mail.1.g1.0 Trigger`. The connection inside `ent_create`'s own block does nothing.
- Backups: the build before (`F:/CS2Offload/trench_before_skins_20261226`), this map with and without cubemaps (`F:/CS2Offload/trench_build_20261226`). A new map compile drops the cubemaps: `buildcubemaps` again.
- **Later:** (the HUD's byte count is mended in the source, 27 Dec: `docs/HUD.md`); flags restart their waving at every step up the pole (being fixed in mg_monsoon); a guard in the script against panels that stay.

### How it was prepared (26 Dec, afternoon)

**The build, on the coordinator's "go":**
1. The short look (about 5 minutes): `python D:/work/trench_pt25/handtest/go_win.py` (`--dry` checks): the mended Winchester and its three skins in the scratch addon `tw_handclip`; sheet `win1.jpg`. Afterwards delete that addon (content and game folder, after a look for links).
2. `python tools/build_step33.py` (already staged on 26 Dec; again only after a change of the guns), `python tools/deploy_tw.py --chain --no-gate --resume` (only after a change of the map; it redraws the radar, so then always `tools/render_sight.py` and `tools/render_slides.py`; its "older than the radar" stop is that), `python tools/deploy_tw.py` (the gate, dry), then `--apply`; cubemaps; the prune (3); a look in CS2. The build of 25 December took 46 minutes from deploy to finished map.
3. **Prune, the last step before that look** (skink52: "an upload prune too"), CS2 closed: `python tools/prune_game.py --also <WarWeapons>/maps/mg_trenchwarfare/weapons.new_guns.jsonc --move F:/CS2Offload/trench_prune_20261226`. It moves what nothing uses out of the GAME folder (never the content folder), with `restore.json` for `--restore`.
   After the look: `--check <store>`, because CS2 with the tools silently compiles a file it misses: a file that is back was wanted. Then `python tools/check_guns.py --game`.
   Both `--move` (before it moves) and `--check` also search the other way round: what is asked for and lies neither in the addon nor in CS2's own packages. Expected in that list: only `burning_fx/barrel_burning_engine_smoke_cheap.vpcf`, a leftover name in the map file; all six crater smokes use the right path in the next map.
   Looked at on the build of 25 December with the next map as one more root (computed, nothing moved): players' files 1,387 MB, 1,873 files -> 1,240 MB, 1,294 files. 579 files are unused: old materials and textures of rebuilt props and signs, the Lewis gun (its credit is gone from the page, so it must not ship), the old telescopes, HUD pictures of the first versions, the template's sounds.
   Also 1,148 MB of the tools' own files (`_vrad3` and caches). Kept on suspicion, 1.4 MB: `minenwerfer`, `mortar_british`, `mortar_58mm`, `mine_blocker`, `mortar_whistle`, `mortar_launch` (the map holds their bare names), and the six magazines.
**In it:**
- **Stocks `thick`** for the four rifles (skink52: "has to be the thickened dropped ones then"): real thickness, going down at the grip, butt lower. In-game verified in the scratch addon, first shape (`D:/work/trench_pt25/handtest/thick_look.jpg`): no wood through the glove at idle, bolt, reload, inspect.
  The Winchester was mended after that look (`bend_wrist.py`, `HOLD` and `SIDE`): its steel tang was a bent S and the wood dropped away from the receiver, which showed a dark hollow. In-game verified 26 Dec, 19:34 (sheet `D:/work/trench_pt25/handtest/win1.jpg`): tang straight, hollow closed, no wood through the glove.
- **Guns come from `out/step33/source`** (default of `build_step33.py`): the live build's guns with the straight rifles. `D:/work/twbig/guns_out/addon`, named here before, is OLDER (23 Dec) and would bring the first Colt back.
- **Three skins on all six guns** (`tools/gun_skins.py`; work folder `D:/work/trench_pt25/skins`, sheet `look/all_three.jpg`): 1 `camo` (polygons of 1917), 2 `gold`, 3 `camo2` (bands of mud, recipe `mud1917`). The numbers never change: the shop sells by them. Gold only for an owner of both camos is the shop's rule, not the map's.
  Painted on the thick stocks with the paint tool of branch `cloud/weapon-skins`, commit 1a9920f. No hand wear, no engraving on the pistols. After a change of a gun's shape: `source`, `paint`, `look`, then `build_step33.py`.
- **Light in the mines.** The black floor of the high drive: a lamp without shadow gets a shorter range so that it doesn't shine through the earth onto the grass, and under thin earth that range ended above its own floor (27 of 90 lamps). `patch_mine.py` now lets such a light come from lower down while the lamp stays where it hangs.
  The listening gallery has a lamp every 220 u or so instead of two in all, and one a side at the fall of the break-in: 98 lamps. Computed on the floor along the routes (no bounce): high drive median 0.9 to 5.9 lux, listening gallery 2.2 to 6.5, haulage way 3.4 to 4.5. Not seen in CS2: look for light on the grass over the drives, and at the frame rate.
- **Server switch `g1.0` / `g1.1`:** `srvGuns` in `35_server.js`, `CONFIG.GUNS_CS2`; scenarios `guns0`, `guns1` (simulated). The SSG 08 and not the AWP for both sides: our rifles do its damage, an AWP would kill with one shot. The map script never sends the input `Skin`.
- **Grid letters of the minimap:** nothing to do. Bigger and softened since the build of 25 December.
- **Steam description** written anew on 26 December (`docs/WORKSHOP.md`, 6,467 characters, already in the content addon; old one in `out/backups/20261226_steam`). It describes this next build. CREDITS.txt now names the Battlefield 1 soldiers and the Counter-Strike recordings under some sounds; it goes in with the build.
**Old work folders are on F: since 26 December** (17.7 GB, C: was short of space): `F:/CS2Offload/trench_out_20261226`, same folder names as in `out/`, a `.sha256.txt` beside each. 38 folders left a junction in their old place, so every path in these notes still opens; never delete through one (`rmdir` takes the link only).
Moved: most of `ov_warfare`, the three big `backups` of 22 and 23 December, `pt24/trench`, `step9/debug_sep`, `determinism`, `short_front`, `start`, `step15`, `backup_models`, `float`, `dress`, `screens`, `hud`, `gas`, `flares`, `user_edits_test`, `handoff`, `review3`.
Without a link, only on F: (12 maps no tool of the build reads): `mg_trenchwarfare_sounds`, `nav_patched_user`, `nav_patched_step5`, `nav_input_step5`, `nav_input_user`, `step9/try_block`, and the retired stages `6_nav`, `5_sounds`, `5_nav`, `4_sounds`, `8w_screens`, `5t_trail` of `step9/chain`. Tool: `D:/work/trench_pt25/offload/offload_trench.py`.
**The hand can't be moved from a map** (in-game verified 26 Dec): CS2 loads its first-person clips at the main menu and keeps them; which set a gun uses hangs on its entry in `weapons.vdata`. `tools/hand_pose.py` and `hand_clips.py` stay for measuring only. Other stocks to go back to: `--necks installed` (slim, in the addon now) and `original` (the hand is 0.65 to 0.87 u in the wood).

## Before that: the mines are in the map (25 Dec 2026, 20:30)

**State:** built, compiled (map 20:01, cubemaps 20:03, script 20:22) and live in the addon on skink52's PC; committed locally, **not pushed: skink52 has not seen it yet**. Sheet for the test: `docs/PLAYTEST_25DEC_NIGHT.md`.
The map before it (both .vpk, content, scripts) is in `F:/CS2Offload/trench_before_mines_20261225`: keep it until skink52 has seen the mines. The skybox map was not rebuilt (unchanged).
- **New:** the mines instead of the old tunnels (`mine_plan.py` and the `build_mine*`, `check_mine.py` tools; 23 benches and 31 timber sets of skink52's went, 12 things moved, agreed by skink52), the charge rooms (`81_mine.js`, `CONFIG.MINE`), wire that runs out, field cable in a dull wood, minimap with letters only, lossless target maps.
- **In-game verified** (hidden desktop, one player): the four closed mouths stop walking and crouch jumping, the shaft cannot be fallen into, after opening one can walk in at all four mouths, the charge goes off after 10 s with sign, 5 points and the 150 s wait, aid post heals, 24 bots without script errors.
  Frames per second with 24 bots, 1080p: hall 82, balcony 79, haulage way 100, fire step 84, trench 108, middle of the field 112, from the air 91; without bots hall 338, field 215.
- **Found in that look and fixed:** the charge's 5 points can put the enemy far enough behind to call his barrage, whose sign wiped the charge's sign at once. The barrage now waits 6 s after a charge (`mineSmall`; in-game verified).
- **Simulated only:** the enemy mortars being out, the warning to the enemy, cutting the leads, the big mine (`FINISH.ON` is false until skink52 has seen the small charge). **Not seen:** the blast on the ground above the charge room, a mortar shell at the crater (928, -1248), sounds, anything with two players.
- **Looks to watch:** the outer end of the high drive has a black floor; the break-in and the listening gallery are dark (mended in the next build, above).
- **Open for skink52:** does the man who blows the charge earn shop credits, as for sabotage by hand (now 5 points, no credits)?

## Before that: skink52's notes of 24 December, all in one build (24 Dec 2026; computed and simulated)

**State on 25 Dec 2026, 01:35:** the build is live in the addon on skink52's PC, cubemaps baked, looked at in CS2 with one player and 24 bots; committed locally, not pushed (skink52 sees it first). Not checked: sounds, frame rate, a fired mortar shot, the bomb ring, anything with two players.
**After skink52's test (25 Dec 2026, "nearly everything good"), live since 11:21:** the stocks of the four rifles are bent into CS2's right hand (`tools/bend_wrist.py`, run by `build_step33.py`; the straight ones are in `out/step33/straight`):
the hand is at most 0.21 to 0.41 u in the wood instead of 0.64 to 0.72, seen in CS2 at idle, reload and inspect. Left: at inspect the Mondragon's butt goes through the right sleeve. A mortar alone fires every 8 s or so (`TUBE_CLEAN.SOLO` 7.5; simulated).
Source only, for the next build: the wire along the way to the wood runs out at the trench end (`woods_plan.TAILS`, rendered on the live ground, not built).
**Next:** 1. faults from skink52's test. 2. The next build: the mines (`apply_project.py <project> --early`; skink52: the 12 benches and timbers may move, open at 20 kills or 150 s: "20/150 sounds good") and the charge rooms (small charge first; the big mine only behind a switch that is off).
In the same build: the pale peg ends of the field telephone line (`wd_cable` still uses Valve's bright wet boards), 6 wire pieces past the edge, `target_ct` / `target_t` lossless. Radar names: CS2 first draws the whole radar picture as small as the minimap panel (248 px at 1080p, one tap a pixel, no mips) and then enlarges it about 1.68 times (measured by the monsoon session), so more pixels do not help: bigger letters, softened for that reduction;
the picture stays BGRA8888, one mip, 1024 px. HOLD until skink52 has seen Monsoon's new letters in CS2; then take over monsoon's `tools/radar_map.py` (`hud_view`) and `radar_pick.py`. The Luger stays as it is (skink52).
**Way to the wood, measured on the live map** (collision shapes, 25 Dec): a body 150 wide gets from the trench to the wood's edge on both sides, 99 (British) and 120 (German) on to the middle; a player is 32. The log breastwork in the lane leaves 164 on the inner side and 33 to 36 on the outer.

Every point of skink52's test of the 23 December build is worked off; an independent review went over each one before the build. What to test is in `docs/PLAYTEST_24DEC_EVENING.md` (short) and `docs/TESTING.md` (all); how each thing works is in the tools' own headers.

- **Two ways to the support trench** instead of one: north at y 832 and south at y -704, 72 wide, with a bend (`layout.py`, `patch_ground`, `patch_kit`). The old middle passage is ground again. The playable trench keeps its size.
  The south ends are closed by a fall of earth and timber (`patch_block.py`, `build_block.py`). Loose sheet ends, the one at (1667, 796) among them, are gone.
- **Way to the wood** (`woods_plan.py`, `patch_woods.py`, `build_woods.py`): 110 to 615 wide instead of 110 all along; the wire that is seen is the wall that stops; pits filled; wreck, graves, shell holes.
- **Beyond the edge** (`edge_plan.py`, `patch_edge.py`, `p_edge.py`, `patch_extend_sky.py`): one line of telegraph posts a side from edge to edge and on in the 3D skybox, debris that thins out, dirt runways, a higher barrier.
- **Signs** (`p_signs.py`, `sign_paint.py`, `build_step41.py`): painted stroke by stroke on uneven, broken boards; one 2048 atlas a side.
- **Briefing room** (`p_room*.py`, `build_room.py`, `room_board.py`): real racks with the map's own rifles, stores, men; the board says how points and upgrades are earned.
- **HUD** (`tw_hud.py`, `hud_plates.py`): role card 220 x 90, score plank 364 x 48 with a slot for CS2's clock, British left as in CS2's own counter.
- **Script**: a restart sends everyone to the briefing room, nobody is hurt there; gas after 2 mortar kills in ONE life; damage counts for the life that fired; a mortar takes 6 to 8 s with a good crew;
  on a very full server (32 to 64 players) its burst shrinks a little; aircraft collide with each other; more room to fly: `BOX_X` 7500, `BOX_Y` 6500. The sky brush would take 8200 x 7400, but past the map's own ground the 3D skybox's trees are cut off in a straight line on the way home.
- **Sound**: CS2 ADDS `pitch_random_min/max` to `pitch`; ours were factors, so every such sound ran at double speed (cs2-gotchas). New shell, mortar bomb, gun and engine sounds from `snd_air.py`.
- **Rain** no longer falls inside the mine. **Soldiers and guns** have CS2's own hand and arm bones (team work, files outside this repo).
- **Simulated**: 42 of 42 scenarios with two seeds. **Only CS2 can tell**: cockpit view on E, rain at the mine mouths, bots' way finding in the two new trenches, sound levels, bomb ring over the dials.
- **Radars are lossless** (`make_radar.py`, `radarvtex.py`; the gate checks it). The HUD target maps `target_ct` / `target_t` follow in the next build.
- **What the review found after everything had passed** (all fixed before the build): a barrel left 33 u of a corridor free (a player is 32 wide; the 16-u grid of `check_play` cannot see that), two fence sections stood inside the play area,
  telephones hung over tables whose tops had come down, notices were half inside a wall, an old mud texture had won over the approved one in a deploy list.
- **What the look in CS2 found** (25 Dec 2026, 00:17 to 00:41, hidden desktop, one player): the sawn ends of the logs in the new cover shone white (now `materials/tw/log_end.vmat`, `build_woods.log_ends`; the material is baked into the map file, so the map was built again), the runways stood out orange with pale discs on them (`build_step43.grade`),
  and a man who had asked for `!air` started the round after `mp_restartgame` as a rifleman: CS2 can reset the player before the new aircraft are known, so `OnRoundStart` now honours the wish too. The script fix is in-game verified; the `restart` scenario of `mock.mjs` does not reproduce the old fault.
- **The build that is live** (main map 25 Dec 2026, 01:21, cubemaps 01:26; seen in CS2 to 01:32): log ends dark, runways brown, no script errors, 24 bots shoot and score, two AI aircraft up. **CS2 refuses `bot_path_require_reachable_goal` from the map's script** (`DISALLOWED WORKSHOP CONVAR`; it stayed 1),
  so the server's config must set it to 0 when bots play. In the dawn mist the ground looks white from high up: a question for skink52, not changed.
- **Left for later** (seen, not disturbing): trees and log works of the wood have no coarse far level; stage 9t_tint sets the small wood pieces' fades to 0; bare trench cuts beyond |y| 1500 from the air; the German strip's repair boards; water sheets under filled craters.

## First look at the 23 December build in CS2 (24 Dec 2026, 00:53 to 01:20, hidden desktop, one player)

- **In-game verified:** loads in 14 s, no script errors in 27 minutes, normal rounds last their 8 minutes (also after a warm-up and a restart), all six guns sit in the hand and reload with moving parts,
  hangars, trenches, wood, briefing room, crater water. Not looked at: other players or bots, sounds, frame rate, flying.
- **Cubemaps** are in the map (`buildcubemaps`; cs2-gotchas). A new map build drops them: bake again as the last step.
- **Rain** fell in the briefing room: `tools/p_rain.py` now stops it for a viewer below z -1000 (compiled, in-game verified). It still falls inside the canvas hangars
  in the live map. Source fixed 24 Dec (simulated): the roof trace never ran for want of one key, `m_nFirstMultipleOverride_BackwardCompat = 5` (cs2-gotchas); the hangars' roof hulls were right. **The rain in the open will look about
  3 times denser**, with drops above eye level and splashes, and costs about 3,440 short client traces a second: judge density and frame rate, and turn the rates in `p_rain.py` down if needed. Staged in `out/step18/addon` and `out/addon`.
- **Next build, ground:** hard-edged patches of mud in no man's land (842, 999 and 840, 660 beside a wreck). `patch_dress.crater_patch` lays the scorch layer on an 18-u grid, whose straight pieces cut through
  the ground between the grid points: 22 of 31 layers dip under it, the eight worst by 20 to 26 % of their area. It has been so since 11 Dec. Source fixed 24 Dec (computed): the layer is cut from the ground's own faces, 0 % under the ground, +19,528 triangles (4 % of the world's).
  The chain reruns from 8d_dress (`--resume` does it by itself, 25 to 30 min); a full trial of those 14 stages and the 8 map checks gave the same results as the live map. Nine loose helmets move by up to 2.7 u with it.
- **Sounds missing in the tools game: restart CS2,** do not load the map a second time (cs2-gotchas `g-16d335`). The fault behind that advice is monsoon's; here the addon holds its own `sounds/bird_01..06`, `interior_01` and `vent_01`,
  and the log of three map loads in one session has no recompile and no failed event file. `tools/sndevents.py` now takes the template's `ambient_example.*` events out all the same (staged in `out/addon`, for the next build).
- **To listen for:** CS2's client seems to stop all sounds but music at a round start (read from the game files by the monsoon session, not heard). Only `tw_ambience` starts with the map here and is the only source of the distant
  front in the briefing room; rain, engines and burning flares are started later by the script or a relay. If the briefing room is quiet after a round restart, send it StopSound and StartSound 1.5 s into the round (monsoon `80_ambient.js` `standAgain`).
- **Kills for the server's statistics** (24 Dec, from the cloud session, simulated): the kill line says with what and as what (`srvKill` in `35_server.js`: small, artillery, airgun, airbomb, gas, grenade, knife ...; infantry, mortar, air).
  No new line, no change in payments; a server plugin without it does not read the two words.
- **A dead man's last shells** (24 Dec, simulated): `named()` in `10_util.js` names a dead gunner, gas gunner or loader by his controller, not by his dead body, for which CS2 may credit nobody (cs_script-notes; not measured in CS2 for this map).
  The mock now fails when the script names a dead body; the script before did it in `crew`, `gas` and `air`. To test in CS2: fire a mortar, die before it lands, look whether the kill feed names you.
- **To look at after that build:** (842, 999) and a few craters from low down and far off (flicker, a visible step); (504, -823) and (547, 1065), where a mud heap comes up through a layer (as before); both hangars, their mouths
  and a dressing station in rain; the open field in rain; draw pieces and lightmap size in the compile log; bake the cubemaps last.
- **30-second rounds** (source fixed 24 Dec, simulated, not in the map yet): in one session five rounds in a row ended at 30 s ("Stalemate") with 59:35 on the HUD. The script ends a round when CS2's
  `GetRoundRemainingTime` is at 2 s or less, and 30 s is the first moment it looks, so CS2 must have handed it a wrong "no time left". Why CS2 did is not known: that session's map had been loaded again by `buildcubemaps`;
  the same steps on a normally loaded map gave whole rounds (8 watched to the end). `remaining()` in `80_score.js` now believes that clock only when it has seen it run down; otherwise the map counts `mp_roundtime` itself and logs
  `[tw] round clock: CS2 says ...` once a round. Mock scenario `clock`; the 23 December script fails it.

## The six new guns and the class change (23 Dec 2026; simulated, not compiled, not seen in CS2)

- **Streak rifles:** T Mondragon M1908 = `weapon_scar20`, CT Winchester 1907 = `weapon_g3sg1` (was: Mondragon on the g3sg1, Lewis gun with 47 rounds and no zoom on the scar20). Both 20 + 4, two zoom steps, gun hidden when zoomed.
  Why: which stock hand animation fits which gun (docs/ASSETS.md "Weapons since 23 Dec 2026"). skink52 chose the Winchester's 20 rounds, its short scope and the invented side handle.
- **All or nothing.** Script, `scripts/weapons.vdata`, the six models and the credits belong to one build. `tools/check_guns.py` (in the gate, reading the merged list) names what is missing. The trap: the Mondragon keeps its path, so the old
  model (built on the g3sg1 skeleton) would load on the scar20 and come apart; the check reads the skeleton. A dedicated server takes the guns from its own plugin: its list changes at the same time.
- **Deploy list 33** (`python tools/build_step33.py --guns <folder>`): six guns, `weapons.vdata`, CREDITS, description. It must stay the last list: 11, 12 and 19 hold the old guns, 10 the old credits, and each deploy would put
  them back. `deploy_tw.py` leaves the old weapon files out when list 33 is there, and stops while it is missing.
- **Compile `scripts/weapons.vdata` by itself** (`resourcecompiler -f -i`): `build_maps.ps1` has no `scripts` folder in its asset list, and none of its logs names the file. After the build `python tools/check_guns.py --game` decodes the
  compiled file and compares it. Searching the `_c` for a gun's name proves nothing, its strings are compressed.
- **Script:** `giveGun` / `gunCheck` in `50_roles.js`: half a second after every give, a man whose rifle was refused or taken away again (server plugins) gets his side's bolt rifle back. Taken away later: not noticed. The third kill clears the rifle slot whatever is in it. Mock scenario `rifles`.
- **Balance:** the SCAR-20 takes the G3SG1's two flinch values (0.5 / 0.65), so both streak rifles slow a man the same. The Mondragon's shorter stock reload (3.07 s against 4.67 s) is left; the lever is three spare magazines.
- **Open:** in-game items Z14 to Z17 in docs/TESTING.md.

## New mortars, field gun and mortar ammunition (23 Dec 2026; computed, not compiled, not seen in CS2)

- **Seven props:** `tools/p_mortars.py` (British 6-inch Newton, 7.58 cm Minenwerfer), `p_ammo.py` (two piles, two single rounds), `p_fieldgun.py` (`wreck_fieldgun`). Four LODs, own hulls. `dyn_models.py` makes the firing twins; the animations are still called `idle` and `fire`, so the script did not change.
- **Chain stage 5g_guns** (`tools/patch_guns.py`), after 5p_period, before 6_sounds and 7_nav: Newton on `mortar_ct_K`, ammunition per side, three single rounds a pit (not solid), launch smoke and sound at the muzzles, both field guns set down on their wheels.
  It leaves alone what skink52 placed or edited, and stops when a prop is not where it expects it.
- **Deploy list 31**, sources in `out/step31/addon`, the same files in `out/addon` for the chain and the gate. **Order:** put `out/step31` in place, run `build_step28.py`, copy `out/step31/addon` over `out/addon`, then the chain and the gate.
  Why: `build_step28.py` takes models from the addon, where `minenwerfer.vmdl`, `minenwerfer_dyn.vmdl` and `wreck_fieldgun.vmdl` are still the first version (two LODs, other hulls) until this is deployed. It now skips every model that lies in
  `out/step31/addon`, and `patch_guns.py` stops with a message when one of the nine models it needs is not the rebuilt one.
- **Duckboards:** in each pit the board that ran into the Newton's bed or the German pile is pushed out of it (2 to 3 u, same turn).
- **Single rounds:** three beside each pile (skink52, 23 Dec 2026: "loose rounds are ok"). The Minenwerfer stays at 1.8 times life size ("a larger mortar makes it feel more lifelike"), and the pits get no higher bags ("the sight lines are part of the risk of playing mortar").
- **`prop_bounds.json`:** six new entries. The old bounds of `minenwerfer` and `wreck_fieldgun` stay on purpose: 0b_gen places by them, new ones could move other props.
- **Open:** the Minenwerfer is 1.8 times life size (footprint and pivot of the old one); 1.3 is the alternative. In-game items Z18 to Z24 in docs/TESTING.md.

## Resume here: the fix build (23 Dec 2026, after the first look in CS2)

What the first look in game showed, and what changed. In-game results: docs/TESTING.md part Z.
- **Grass went black, red and yellow:** stock foliage must not be tinted (`look_lib.py`, families in GRASS keep their own colour).
- **Wood looked grey-white in the open:** the sky mirrored in the wet surface. Own matte material, remapped per model.
- **Skybox props were black:** `bakelighting 1` on them (a skybox map has no light probe volume).
- **October trees:** `tools/bare_trees.py` (called by `build_step28.py`) makes brown, thinned copies of the stock trees and bushes in `models/tw/bare/`, with the
  stock file names, so `look_lib.Owner` and `user_edits.py` still match them. `patch_look.py keys` swaps them in, `patch_extend_sky.py` does the skybox. Poplars near the
  trenches use the stock "Winter" skin. The two trees skink52 placed (one maple, one beech) are brown since 23 Dec 2026 (their words: "turn them brown"); place and shape are theirs. `check_float` leaves `/bare/` out: it samples crowns, not trunks.
- **Night too bright:** the exposure limits sat in a `post_processing_volume` without a mesh, which the compiler drops. They are in one that compiles now.
- **Bots that stood still, men inside each other:** several men deployed in one tick got the same post and were stuck for good (solid team-mates). `freeSpot` /
  `placeAt` in `50_roles.js` give each man a free spot beside the post. `TracePlayer` vets it (`TraceBox` does not see the clip stairs of the fire steps); a full
  post hands him to the next one. `test/mock.mjs` delays a teleport to the end of the tick now, and fails when a man is put into another.
- **Bots that would not walk (found in game 23 Dec, 24 bots):** `bot_path_require_reachable_goal` is 1 by default; the nav build starts at the player
  starts, which are in the closed briefing room, so bots refused paths in the trenches. Walking: 11 of 24, with 0: 20 and 20, back to 1: 0, 0 again: 9 and
  rising. `CONFIG.CVARS` sets it to 0. (Asked before and answered "no": that test had men stuck inside each other.)
- **Bots (skink52, 23 Dec): "we don't want to ship it with bots on by default", "players can add bots if they want".** `BOTS_ON` and `FILL_PER_SIDE` are gone:
  the map starts with none and never adds or kicks one. Only the server adds bots (`bot_add`, `bot_quota`), no chat command ("players who arent mod etc can use
  them"); the script looks once per round start whether some are there and hands out the aircraft and tubes. `bot_quota_mode normal` + a number (not 10) in
  the server's config stays. To check in CS2: `help bot_quota` (is 10 / normal really its default?), and that the config runs before the map script. The path
  setting goes out with the first bot. In CS2 with 38 bots: 36 walked, none hung on a ladder (23 Dec, 12:37). Scenarios `nobots`, `addbots`.
- **Bots on the ladders to the wood:** they walk on to them and hang there, three on one line. `CONFIG.BOTS.LADDERS` / `tickBot`: after 4 s such a man is put
  into the wood. Scenario `bots` tests it. In-game check open.
- **Assist test:** a victim with 1 health left has no room for the loader's own share; the loader is reported all the same. The stand-in engine expects that now.
- **HUD lettering:** real type cut for the map (docs/HUD.md). One British SPAD (`tools/spad_british.py`).
- **Sight from fire step to fire step:** few men could be made out in the first builds. skink52 chose to open the firing lanes (23 Dec 2026): stage `8k_lanes` (`tools/patch_lanes.py`), computed clear lines of 576: British 65 -> 213, German 67 -> 206. Not seen in CS2 yet; the four pictures from both fire steps, by day fog and at night, are to be taken after that build.
  To switch it on, add stage `8k_lanes` before `8l_look` in `tools/deploy_tw.py`.

## Resume here: the overhaul in the chain (23 Dec 2026, step 28; computed, not seen in CS2)

Plan: docs/OVERHAUL_WARFARE.md. The staged patches are real chain stages now. Order: 0a .. 5s, **5x_extend** (front goes on to the south), **5t_trail** (pieces of the
track to the wood), **5p_period** (Mark IV wrecks for the A7V and the Renault FT; pallets, steel wheelbarrows, mortar casings, altar candles out), 6 .. 8d,
**8m_life** (bomb boxes and small groups in the ten fire bays, not solid), **8u_uniforms** (20 hidden soldier props), 8h, **8l_look** (`patch_look.py objects`: mud banks,
briefing room), 9_user, 9s, **9t_tint** (`patch_look.py keys`: colour, fade, LOD pins, room skins). 23 Dec 2026: **9v_planes** (`patch_planes.py`: the rebuilt aircraft stand on wheels and tail skid; pitch and height only, skink52's hangar aircraft too; hidden `tw_prop_spin_t/ct`) is the last stage. The final map is `9v_planes.vmap`; checks and radar read that one.
- **Before the chain:** `python tools/build_step28.py` (materials, room skins, bomb box, sign, 3D skybox; it writes out/ only). It takes the skybox from step 21, which must still be the live one.
- **Why the look is two stages:** its new objects go in before 9_user, so skink52 can move them in Hammer and the capture finds them; its key changes come last, so
  they do not count as Hammer edits. `user_edits.py capture` marks a capture of a map with the look (`look: true`), and what such a capture touched keeps its own keys.
- **A mud mesh changed in Hammer makes `capture` refuse** (exit 3): meshes are not replayed. Move props, not the mud.
- **Colour rule:** nothing skink52 placed or edited is tinted or gets another fade (`look_lib.Owner`).
- **SMD axes:** a compiled model turns an SMD by 90 degrees ((x, y, z) to (-y, x, z)). `look_lib.unhammer` gives what the SMD must hold.
- **Room between props** is measured collision hull to hull (`look_lib.hull_gap`): the box of a dead tree is its crown, not its trunk.
- `deploy_tw.py --chain --resume` (dry runs only) keeps the stages whose input, command and tool file did not change; `--to <stage>` stops after one.
- `check_look.py` is a gate check; `check_life.py` tests the bay props. `check_float` counts the not-solid bay crates as support for what stands on them.
- **Soldiers:** CONFIG.UNIFORMS names eleven Battlefield 1 soldiers (6 German, 5 British). The script only uses models the map holds, and falls back to the four old ones.
- **Shop hooks:** `!uniform` is gone; without a server plugin everyone wears the normal uniform. The map reports events (docs/SERVER_SHOP.md), never amounts.
- **New in the script:** grenades and smoke a player bought come back after a role change or a weapon reissue in the same life; the crew loader is named in the shell report.
- **Not done yet:** in-game check, HUD lettering, the new WW1 guns (section above). Test list: docs/TESTING.md part Z.

## Resume here: attached roots, buttress roots, small props rebuilt (16 Dec 2026, step 27)

skink52: "some of the models are still a bit lacklustre, and further visual improvement of the map would be good. The tree root ball
also has some floating bits of root that are visible from the trench." All **simulated** until seen in CS2 (TESTING Y19); before /
after: `out/step27/models_before_after.png`; table in docs/ASSETS.md "Attached roots, buttress roots, small props rebuilt".
- **Floating roots:** on the fallen tree's root plate each side root started 0.25 rad to the side of its parent root, so past the rim
  it hung in the air (4 of 33 on `log_fallen`); the standing trees' root forks had the same 0.3 rad gap. Both now leave from the parent's
  axis. Checked by building the plate and testing every root's start against the plate and the other roots (0 off of 30).
- **Roots on trees / stumps** (the deployed ones read as horns): flat buttress roots out of lobes on the trunk foot, under the ground
  before they thin. The root plate also got a snapped taproot, clods and sagging outer roots.
- **Small props rebuilt** (worst on the turntable survey): tins, hurricane lantern, box periscope, loose sandbag pile, shell pile,
  casings (`tools/p_trenchlife.py`, `tools/p_misc.py`). `_dyn` twins of the lantern and bag pile re-made from the new vmdls.
- **Files:** models built with `TW_OUT=out/step27/addon tools/build_all_props.py <13 names>`, LODs by `lod_decimate.py` as before,
  then `out/step27/stage27.py` (twins, `out/step27/deploy_files.txt` 96 files, `force_compile.txt` 21 vmdl / vmat, staged into
  out/addon with backups in `out/backup_models/stage_20261216`). Shared stock materials are left out on purpose. deploy_tw STEP_LISTS +27.
- **Gate:** the first dry run refused on check_float: one generated log in no man's land at (-673, 1740) lies across a shell hole with
  both ends 16-24 u under the ground; the deployed log had the same placement (buried 0.71, under the 0.75 limit), the smaller root plate
  made it 0.77. The chain's 8p_float raises buried props, so the fix is a chain run with the new models staged (`out/step27/float_log_probe.py`
  measures that log with the step-26 and step-27 models). The chain rerun raised it 2 u and check_float passed, but check_seams then
  found a slit in the bank at the CT support-trench dog-leg (2192, -258): patch_terrain freezes the ground under every prop by the
  model it finds first in out/addon, and the rebuilt bag pile there (make_map's "corner bags", placed to cover that slit) was wider
  (draped sacks, y +-14.5 instead of +-11). The five bags are now drawn exactly as before (same random draws) and the sacks / spilled
  earth stay inside the old outline. **Lesson:** a rebuilt prop that patch_terrain sees must keep its old outline, or the ground
  under it changes. `make_map` is not byte-deterministic (two runs on the same input: different CRC, identical geometry), so compare
  chain stages by geometry, not by CRC.
- **Deployed 16 Dec 06:50** at skink52's "deploy and compile when it passes, no vis or nav": chain + gate PASS (check_play's known
  sightlines / clipping / water baseline), 12 created / 69 replaced (record `out/step9/deploy/mg_trenchwarfare_deploy_20261216_065045.json`,
  map backup `backups/deploy_20261216_065045`). Forced compile `out/step27/force_compile.py`: 21 ok. It must run on the real addon
  path (`C:\Program Files (x86)\...\content\csgo_addons\mg_trenchwarfare`): through the `links\` junction resourcecompiler says
  "Unable to determine mod". Then `build_maps.ps1 lighting` (no vis / nav / phys): OK in 20.6 min, 627 compiled, 0 failed, vpk in
  game maps 07:14 (log copy `out/step9/logs/mg_trenchwarfare_build_20261216_0714.log`). World physics still from 11 Dec until a `final` build.
- **Map dressing beyond the models:** not done; the software scene renderer can't judge it (terrain only). Needs skink52's pointers
  to the areas that look thin in game.

## Resume here: brown mud, rebuilt trees and root plates, grass on the ground (15 Dec 2026)

skink52: "mud is a bit too reflective / not brown enough. some 2d sprites like grass float sometimes, mostly because they're on top
of a spike of terrain, also the generated trees are a bit odd on top (a bunch of cones going random directions) and the uprooted base
is boring and unrealistic". All **simulated** until seen in CS2 (TESTING Y18); before / after: `out/step26/trees_before_after.png`.
- **Mud** (`tools/mud_brown.py`, step 26): the terrain blend is now `materials/tw/ground/tw_blend_mud_grass.vmat`, Valve's
  groundmud03 / grass blend (decompiled with Source2Viewer-CLI) with the mud layer recoloured brown and rougher (0.49 -> 0.70), wetness
  0.4, puddles 0.12 / 0.8, tint mask on. make_map / patch_terrain / check_play / check_seams know the new name. Prop mud (stock key
  `mud`) points at `materials/models/tw/stock/mud_brown.vmat` through `tools/stock_local.py` (new: the shared `create/stock.py` loads
  a project's overrides from there, so libsync no longer fights the change); 16 revetment / shelter vmdls re-pointed.
- **Trees** (`tools/p_trees.py`): the crown is the trunk wall torn into staves (bark outside, raw wood inside), no cones; branches end
  torn; buttress roots that dive under the ground; `log_fallen` has a root plate (earth disc on edge, roots over and through it) and a
  torn break. LODs re-made with lod_decimate (trees and stumps 3 LODs, log single). `tools/prop_bounds.json` unchanged on purpose.
- **Grass cards** (chain stage 8p_float, `tools/patch_float.py`): every generated weed / grass / leaf card is fitted to the ground
  under its footprint (tilt up to 25 deg, sunk 1 u), turned, shrunk or moved up to 28 u when the ground under it is too rough, removed
  when nothing fits (38 of about 1,550 in the trial on the old terrain). patch_terrain no longer freezes the ground under grass cards
  (it did for every prop footprint, which left the cards on spikes while craters moved the ground round them).
- **skink52's 11 Dec Hammer save** (barbed-wire fences, a cliff piece, 8 player-clip func_brushes near (-430, 1610)) stopped the chain:
  `user_edits.py` could not replay brush entities. It now records an added brush entity or world mesh whole (`op add_tree`, the DMX
  subtree inline in user_edits.json; round trip checked identical on all 8) and grafts it back in 9_user. Capture 6.
- **Chain 15 Dec 22:21** (36 min): every stage's guard PASS; grass cards 1,508 seated (1,319 tilted, 299 turned, 112 shrunk),
  37 removed; 9_user replayed all 73 recorded edits (8 add_tree), 0 missing. Gate first refused on two of skink52's own objects:
  their 11 Dec fences are `prop_dynamic` on static models (check_world archetypes) and 3 sit high (check_float). Their compiled
  11 Dec vpk has them in its entity lump, so they are kept as placed: check_world / check_float now treat any user_edits `add` as
  the user's own (listed, not failed). Rerun clean.
- **Deployed 16 Dec 01:47** with skink52's OK while the other session's player-model CS2 (gmod_playermodels, not this addon) was
  open (`--allow-open`; gate PASS again; 14 created, 41 replaced; record `out/step9/deploy/mg_trenchwarfare_deploy_20261216_014701.json`,
  the user map backed up in the addon's `backups/deploy_20261216_014701`). 25 step 26 vmat / vmdl force-compiled (0 failed).
  **Lighting build** (skink52: "don't do vis or nav if not necessary"): `build_maps.ps1 lighting` = world + lighting, no vis, nav or
  -phys; OK, **32.7 min**, 622 compiled, 0 failed. Nav and vis are the 11 Dec build's. World physics also stays from that build, so
  static-prop collision (the rebuilt trees, the 37 removed cards) is the old one until the next full build: run `final` before the
  Workshop upload. Log copy `out/step9/logs/mg_trenchwarfare_build_20261216_0227.log`. Not seen in game (TESTING Y18).

## Weapons handoff for the manager's dedicated server (15 Dec 2026)

The map's `scripts/weapons.vdata` (6 classes: models + 47 changed keys) is not applied on the manager's dedicated server. Package for
his AI agent to do it from the SlimeMG plugin while mg_trenchwarfare is on: `out/handoff/trenchwarfare_weapons/` (IMPLEMENT.md,
weapons.json, compiled models, credits), zips `out/handoff/trenchwarfare_weapons_handoff_docs_only.zip` (22 KB; the models are in the
Workshop map) and `..._with_models.zip` (31 MB). Not implemented or tested by us; the plugin is the manager's.

## Resume here: HUD failsafe, the stuck orders sheet (13 Dec 2026)

skink52: "HUD stuck on screen upon joining map. Need hard delete after X amount of seconds as failsafe; check other possible HUD
issues" (screenshot: the MORTAR CREW orders sheet at "Moving up in 0s"). The "0s" means the deploy time had passed: either the hide
was lost (the cache never sends it again) or the deploy threw each tick (logErr catches it, the sheet was redrawn every tick).
Fix, **simulated** (docs/HUD.md "Failsafe"): `hudGuard` in 40_hud hides, on every layout copy and past the cache, whatever the game
state rules out (sheet once deployed / dead / 3 s overdue / 20 s shown, flight panels off a plane, plotting board off the sight, gas and
prompt while dead, timed panels 2 s past their time), re-hides every hidden panel every 10 s, and redraws a human's HUD 2 s after his
first deploy. A deploy that throws is logged, retried each second with the sheet down, then as a rifleman. The gas tint is re-sent
while in a cloud. Mock scenario `hudstuck` (20th). **Deployed 13 Dec 11:19** (script copied, `resourcecompiler -f -i` 1 compiled, 0 failed; no map compile). In game: TESTING O5; look for `[tw] HUD failsafe:` / `[tw] error in deploy` lines,
which say which cause it was.

## Resume here: dawn / dusk, trench dressing, model sweeps, crew-death evidence (11 Dec 2026, afternoon)

skink52's list ("implement these"): dawn / dusk rounds, the remaining model sweeps, the old dressing ideas, the two long-open bugs.
All **simulated** until seen in CS2 (TESTING Y17):
- **Delivered 11 Dec 15:09** (gate PASS: seams clean, float 0 generated, 19 / 19 scenarios on both seeds; 65 files created, 3 replaced,
  record `out/step9/deploy/mg_trenchwarfare_deploy_20261211_150901.json`); 26 assets force-compiled (0 failed: script, vsndevts, HUD,
  2 vpcf, 3 crater vmat, 6 new vmdl, helmets / ladder, the 6 Dr.I / SPAD vmdl); **full compile** with the PC build_maps.ps1: OK,
  **48.2 min** (1311 compiled, 0 failed, 560k lightmap charts, 4,104 nav areas). It was 13.5-18.8 min before: the GPU bake blocks
  took 29 min (block 3 714 s). If the next one is as slow, try the crater overlays with bakelighting off (probe-lit) first.
  Build log copy: `out/step9/logs/mg_trenchwarfare_build_20261211_1603.log`.
- **Dawn / dusk** (`src/modules/74_weather.js`, `CONFIG.WEATHER`): each round is night (50 %), dawn (25 %: a thick pale mist that
  holds 40-80 s, then burns off over 150-210 s to a light haze; no star shells) or dusk (25 %: clear and warm-tinted, the night mist
  closes in over 150-210 s, star shells once dark). The baked light stays night: only `tw_mist` (env_gradient_fog) moves, through
  SetFogColor / MaxOpacity / Start / EndDistance, sent only when a rounded value changes (every 2 s at most). Console
  `[tw] weather: ...` at each round start. Mock scenario `weather` (19th).
- **Distant gun flashes** (`tickGuns`, `CONFIG.WEATHER.GUNS`): in the dark only, a ripple of 2-5 flashes on neighbouring far rigs every
  7-18 s, then the side's rumble (`tw.gunflash_boom`, the amb_guns wavs) ~1 s later. Rigs `tw_gunflash_<ct|t>_1..6` (x +-7400, z 380)
  and `tw_gunflash_snd_<ct|t>`; particle `tools/p_gunflash.py`.
- **Trench dressing** (chain stage **8d_dress**, `tools/patch_dress.py`, guarded): about a third of the generated plank revetments become
  wattle / hurdle (`tools/p_trench.py` revet_wattle*, revet_hurdle*, same footprint; chosen per 384-u stretch and side); a telegraph
  line behind each support trench (`tools/p_trenchlife.py` tl_telepole / tl_telepole_end, ~256 u apart, each pole stretched and
  pitched to meet the next; 13 poles); crater scorch overlays (`tools/p_craters.py`, csgo_static_overlay, 0.75 u over the final ground,
  90 dry holes, vis group tw_craters, no physics / shadows). Periscopes were already in (make_map, 40 % of bays). Step 25's list:
  `tools/dress_assets.py` (models built with `TW_OUT=out/step25/addon tools/build_all_props.py ...`; staged copies in out/addon).
- **Model sweeps**: `tools/check_float.py` is now a gate check, and chain stage **8p_float** (`tools/patch_float.py`) seats generated
  props that float or are buried (11: wire coils, wire fences, a cheval, a log, two tl_planks) or removes ones no height seats.
  skink52's own floating wire coils and buried tl_benches (around x +-2140, y -914) are only listed (`out/step9/gate/check_float.json`):
  theirs to fix in Hammer. LODs added to helmet_brodie / helmet_stahl (LOD2-4) and ladder (LOD1-4) in the content addon (backups
  `out/backup_models/lods_20261211`); the shattered trees, stumps, fallen log and tunnel set stay single-LOD on purpose (toolkit.json
  `single_lod`: their lightmap charts), so those were put back.
- **The parked Fokker's cowling** fix (backface lift on 10 plane SMDs) had been reverted by the 11:18 deploy, because their staging
  sources in out/addon, out/step14/18/20 were the old files. Redone and the staging sources synced (38 files; old ones in
  `out/backup_models/staging_20261211_140625`). Lesson: a content-addon edit to a file in any deploy list must also go to its staging source.
- **Radar**: `tools/check_radar.py` is clean offline (constants, 24 / 24 `!pos` squares, the deployed overview). Only skink52's in-game
  `!pos` against the dot remains.
- **Mortar crews dying when they fire**: no script cause found (the launch fx is an info_particle_system; no explosion entity near the
  pits). `!crewlog` (chat) shows the last 5 crew deaths / blocked hits with attacker and inflictor: skink52 screenshots it after one.
- Gate lessons of this run: the plank revetments (103 u tall, out to y -6.3) had been covering parapet joints at their top and floor
  joints at their foot; the first woven ones exposed 10 (check_seams), so wattle / hurdle now carry an earth lip over the top and a mud
  toe at the foot with the planks' envelope (`p_trench.earth_lip_toe`). The crater overlays are decals: `check_play.py`'s adapter skips
  `materials/tw/craters/` (else props bedded in those holes read as buried) and `check_seams.py` skips vis group tw_craters (else 120
  false "user-owned" cracks); check_seams' scene cache key now includes the tool's own time.
- `tools/prop_bounds.json`: only the 6 new models were added. A full `measure_bounds.py` now also changes 19 existing models (the
  sandbag / backface fixes): make_map places by these bounds, so that would move generated props on the next chain; do it on purpose.
- Mock: the 8-player scenarios `spot` / `gas` / `barrage` / `crew` fail on some seeds with the committed script too (they need a
  particular role mix); the gate's 32-player runs pass. `front` now forces night (flares are held at dawn / dusk).

## Resume here: gas shells, HUD layout copies (10-11 Dec 2026, night)

skink52: "do more improvement. also check that we wont run into hud cache issues." All **simulated**, not seen in CS2 (TESTING Y14, Y15):
- **HUD cache / pack limit**: measured in the mock, one `tw_hud` for everyone would have passed CS2's ~16 KB pack limit at about 16
  humans (~21 KB with 22, ~31 KB with 42), mostly texts kept for hidden panels. Fixed three ways (docs/HUD.md "The pack limit"):
  texts of hidden groups cleared (`HUD_KIDS`), 12 layout copies (chain stage **8h_hud**, `tools/patch_hud.py`, `tw_hud2..12`; each
  human on the emptiest, `hudOf`), and a byte budget per copy (`CONFIG.HUD_PACK_BUDGET` 12500; sends over it are held and logged once).
  Lost sends to loading clients: `hudReset` on OnPlayerActivate, team change, round start, leave. Mock: `hudcopies=`, `hudwipe=1`,
  `packbudget=`, a per-run "HUD pack estimate" line and a screen-vs-cache check (fails on any wrong screen). 42 humans: fullest copy
  ~4.9 KB; 1 copy with 42 humans holds at exactly 12500.
- **Gas shells** (`src/modules/79_gas.js`, `CONFIG.GAS`): each tube gets a gas bomb every 120 s (first at 75 s); [R] at the ammo box
  (the script now polls `CSInputs.RELOAD`), "LOADED: GAS" on the sight; AI crews load one when 2+ men stand at their target. Burst 25
  within 90 u, then a cloud 110 -> 300 u over 5 s, drifting 14 u/s with the star shells' wind, 22 s, 8 hp/s to the other side from 260
  under to 150 over the burst (credited to the firer, killsBy "gas"). No toasts (skink52, 11 Dec: the alarm sound and the hits are
  warning enough); `tw_gas` yellow-green screen haze
  (`tools/tw_hud.py` gas.png) inside. Rigs: chain stage **8g_gas** (`tools/patch_gas.py`, tw_gas_1..4 particle + tw_gas_snd_1..4
  `tw.gas_alarm`, parked z 2300); particle `tools/p_gas.py` (tw_gas + tw_gas_wisp); sound `make_gas_alarm` in `tools/sounds.py` (rattle +
  shell-case gong). Mock `gas` scenario (18 scenarios) and a coverage row; 32 x 300 s: 7 gas shells, 3 gas kills; fill run: 5 of 8 by AI.
- **Model fixes** (skink52, 11 Dec), edited in place in the content addon (originals in `out/backup_models/<stamp>/`):
  - Fokker engine z-fighting: the plane materials render back faces and the cowlings are two copies of one surface back to back (Dr.I:
    red outside, dark inside), so the far side fought the near one. `tools/fix_backfaces.py` moves each side 0.35 u along its own
    normals (Dr.I main mesh 1,826 pairs, SPAD 1,072; all LODs, parked and prop meshes). smd_view: the speckled cowling is clean red;
    the SPAD looks unchanged. Then every other model whose materials render back faces had the same shells: field_telephone,
    gun_75mm, both helmets, howitzer_bl8, mortar_58mm, petrol_can, stretcher_ext, stump_burnt, tank_a7v, tank_renault_ft (115-2,350
    pairs each): fixed the same way, the gap 0.25 % of the model's size (0.05-0.35 u). Run the tool once per model only.
- **Stacked faces** (11 Dec, after the deploy): a sweep of all 99 model folders for faces lying on faces the same way (z-fighting even
  without back faces) found the A7V roof doubled (four 544 sq u triangles twice, different UVs), the airfield sign's decal 0.03 u off its
  boards, and smaller sets on the planes, Renault, guns, stretcher, iron revetments, shattered trees, crates, telephone, helmets.
  `tools/fix_stacked.py` lifts each overlay (the one in front, else the later one) to a 0.05-0.35 u gap: 80 meshes, originals in
  `out/backup_models/20261211_115947`. Wire fences and the cheval left alone (wire strands). Compiled after skink52 closed CS2 (below).
- **Push text** (skink52 after playing, 11 Dec): "STAND TO - they are coming over" was corny: the pushed side now gets no headline and
  no tally countdown (the countdown changed nothing for them; the whistle is their warning). The attackers keep "OVER THE TOP: raids
  score double n s". skink52 also said "the countdown doesn't seem to affect anything as the woods open when it first pops up": there
  is no countdown to the wood (it opens at 15 kills or 120 s, `CONFIG.UNLOCKS`); skink52 confirmed it was the push countdown.
  Script copied straight to the addon (only the js changed) and forced with the 23 fix_stacked models' vmdls (31 compiled), then a
  full compile: 18.8 min, 575 compiled, 0 failed, 4,121 nav areas.
- **No man's land stays closed** (skink52, 11 Dec): every trench wall is player-clipped from fire-step height (make_map "player clip"),
  the only gap being the woods exit ladder; raids go through the woods or the mines. The push's "OVER THE TOP" wording and 85_ai's
  push exemption from the no man's land leash predate this and cross nothing.
- **Build script**: `C:\source1\cs2port\build_maps.ps1` (the PC copy) builds "full" at a 2048 lightmap, the repo's
  `scripts/build_maps.ps1` at 1024; with 1024 this map fails "Too many charts for the lightmap" (551,631 charts). Use the PC copy
  (11 Dec: a run of the repo copy failed after 8 min). Not synced: other projects' builds go through the same script.
  - Overhanging sandbags: `tools/fix_sandbags.py` removes end bags that stick out past the row under them, on all six walls from the
    one generator (sandbag_wall_128 top row, sandbag_low / _a / _b / _c second row, sandbag_low_128 both), LODs and hulls pulled in.
- **Deployed 11 Dec 11:18** (CS2 closed; chain with 8g_gas + 8h_hud, every guard PASS, gate PASS incl. 18 / 18 scenarios on both seeds; the
  live map was still the last deploy's, no Hammer edits to keep). Forced 31 files (js, xml, css, both gas vpcf, vsndevts, gas wav, six
  sandbag vmdl, Dr.I / SPAD vmdl, the 11 props' vmdl), all compiled; full compile with the PC `build_maps.ps1`: 13.5 min, 575 compiled,
  0 failed, 4,121 nav areas. Deploy list `out/step24/deploy_files.txt`.

## Resume here: air spotting, woods-run screens (10 Dec 2026, late evening)

skink52: "continue improvements. can push stuff", and "perhaps more props were needed to obscure line of sight from the trench->woods run
a bit more (not heaps, we still want some LOS gaps, but a bit more)". All **simulated**, not seen in CS2 (TESTING Y12, Y13):
- **Air spotting** (`src/modules/76_spot.js`, `CONFIG.SPOT`): an aircraft spots deployed enemies within 650 u (2D) under it, at most 1400 u
  below, for 12 s. The pilot gets "Spotted n for the mortars", his side's human mortar crews "Aircraft reports men near grid X" (8 s apart)
  and red diamonds on the plotting sight (`tw_spot0..5`, `tools/tw_hud.py` m_spot; the card key has a 5th entry). A mortar kill on a spotted
  man is +1 to the pilot ("spot"); AI crews aim at spotted men first with 0.6x their spread. A dead man's spot moves to `vp.diedSpot` (the
  kill credit still sees it, nothing else does). Mock `spot` scenario (17 scenarios); coverage row "air spotting". `check_contract.py`
  knows the dynamic `tw_spot` ids (from `CONFIG.SPOT.MARKS`).
- **Woods-run screens** (chain stage **8w_screens**, `tools/patch_screens.py`; models `tools/p_screen.py`: `screen_hessian_a/_b`, 128-u
  sections, torn hessian strips on three bark pickets and two wires): per side, on the enemy side of the run outside its clip walls, one
  screen section ~150 u along the run, one at ~590 u (the second there is blocked by the wood's trees on both sides), a limber wheel /
  stump / planks between. Each side is fitted to its own ground (craters differ up to 80 u between sides), pitch <= ~11 deg. Measured with
  `check_play.py`'s new woods-run sightlines (report only; heads on the run, eyes on the enemy's run and his half of the clearing), lines
  clear of solid geometry: T exit / mid / wood end 27 / 26 / 21 % -> 8 / 10 / 16 %, CT 33 / 32 / 23 % -> 11 / 18 / 18 %. A plank panel by
  the exit ladder and a second near-trench section were tried first: the exit third went to 0-3 %, too much, so they were dropped.
- **Deployed 22:07** (CS2 closed; chain e2856be1, every guard PASS, gate PASS incl. 17 / 17 scenarios on both seeds; 19 created, 6 replaced;
  record out/step9/deploy/mg_trenchwarfare_deploy_20261210_220756.json; list `out/step23/deploy_files.txt`). Forced: js, xml, css (with
  board.png and m_spot.png), both screen vmdl; assets OK; entity build 0.3 min; then a **full compile** (the screens are prop_static,
  baked into the world and lightmapped: an entity build does not add them): 22:26, 13.2 min, 575 compiled, 0 failed, 4,125 nav areas
  (3,995 on 2 Dec).

## Resume here: barrage and push, star shell sounds, briefing tips (10 Dec 2026, evening)

skink52: "still got heaps of usage left, do more. you can deploy it". The afternoon's work (below) was deployed 17:15 with
`--allow-open` (CS2 was open, not tools; 5 created, 5 replaced) and compiled: the js / xml / css / 4 vpcf forced, `build_maps.ps1 assets
mg_trenchwarfare entities mg_trenchwarfare` (assets OK, entities 0.4 min, 0 DELETED). Then, all **simulated**:
- **Barrage and push** (`src/modules/78_barrage.js`, `CONFIG.BARRAGE`): a side behind by max(12, 15 % of the limit), after the first
  minute and not in the last 45 s, gets its guns: headlines to both sides, 7 s later 16 shells walk along the enemy fire trench over 12 s
  (70_mortar `impact`, radius 280, damage 120, nobody credited: no kills, no points), a star shell over it; then the attack whistle and a
  35 s push: its raids score 2x and 85_ai's no man's land leash lets its bots cross. Tally line says which. 2 a side a round, 150 s apart.
  `tickFlares` / `tickBarrage` have their own try blocks (a throw there skipped `aiThink`).
- **Star shell sounds**: `tw.flare_pop` (Very pistol thump + crack + the fizz climbing away) and `tw.flare_burn` (11.6 s magnesium fizz
  with crackles, guttering out), synthesised in `tools/sounds.py` (check clean); emitters `tw_flare_pop_N` / `tw_flare_burn_N` from
  `tools/patch_flares.py` (burn: sourceEntityName `tw_flare_N`), started / stopped by 77_flares.
- **Deployed 18:15** (CS2 closed; chain final a97042dc, every guard PASS, gate PASS incl. the seed-23 scenarios; 2 created, 4 replaced:
  map, script, soundevents, the 2 wavs; record out/step9/deploy/mg_trenchwarfare_deploy_20261210_181544.json) and compiled: js, vsndevts and
  both wavs forced, assets OK, entity build 0.4 min, 0 DELETED. Not seen or heard in CS2: TESTING Y1-Y11.
- **Briefing tips**: the rifleman's third orders line rotates each deploy (`BRIEF_TIPS`, 80_score): dressing stations, raids, spiking,
  the push.
- Mock: `barrage` scenario (16 scenarios); the gate also runs the scenarios with `seed=23`. Fragile tests fixed: the tester for raids /
  yield was sometimes a mortar crewman (damage-proof at his pit, walked back by the crew driver); the hurt-human driver teleported god test
  subjects; a leash test subject out of play kept "fighting" aircraft (combat grace); the nml leash test now waits out a push; a bot in an
  opened area counts as at a post; the clock-end test's 5-point lead was too thin. 16 / 16 on seeds 3, 5, 7, 11, 23, 42, 99.
- `restage_out.py` checked TARGET_EXT against `render_top.py` (still 4600, long front) and rewrote out/target_map.json with it; now from
  the config / `render_sight.py` (ext 3600, size 1024, steps 192).
- Balance (`sim_balance`): T win rate 32p 50 % (start of day) / 46 % (front score) / 39 % (now), each +-7; 16p fill 45 / 40 / 39 %, each +-4.
  Within noise of each other; CT gets 2-3 % more kills in all three (the mock, before today too). Rifle and plane_gun shares MISS as before.

## Resume here: front score, raids, spiked mortars, star shells (10 Dec 2026)

skink52: "go crazy, try and improve trenchwarfare" (free hand). Rounds had no winner (respawn deathmatch to the clock, CS2's draw), and the
night map had no light that moved. Added, all **simulated** (mock, scenarios, api, tscheck), none seen in CS2 (docs/TESTING.md group Y):
- **Front score** (`src/modules/80_score.js`, `CONFIG.FRONT`): enemy kill 1, aircraft brought down +2, raider stopped +1; a man alive inside
  the enemy's works (`|x|` 1560-2320 from his side, `|y|` < 1010, z -150..140: fire trench to the back of the support trench) scores 1 every
  4 s after the first check (a run through scores nothing). Limit 40 + 5 a player on a side, rounded to 5, 60-300, only grows in a round.
  First to the limit, or the side ahead 2 s before the clock ends: `GameRules.AddTeamScore(w, 1)` + `TerminateRound(TERRORISTS_WIN /
  CTS_WIN / DRAW, 7)`, a plate (TAKE / HOLD THE FRONT, STALEMATE) and a chat report (best rifleman / mortar / pilot / raider).
  `mp_ignore_round_win_conditions` is never set: if TerminateRound does nothing, CS2's own clock still ends the round (console says so).
  Carried over a script reload. Tally strip `tw_score` (centre, y 72, under the team counter; hidden while the banner is up), red
  `ENEMY IN OUR TRENCH: n` for defenders. Mock 32 x 300 s: about 33 points a side a minute (the mock's rate model is faster than people).
- **Spiked mortars**: a rifleman holding E for 3 s at an enemy tube puts it out for 45 s (+5); the crew sees it on the prompt and the board.
- **Star shells** (`77_flares.js`, `CONFIG.FLARES`; rigs `tools/patch_flares.py`, chain stage **8f_flares**; particle `tools/p_flare.py`):
  every 16-38 s from a random side's fire trench, 300-760 u out over no man's land, 560-780 u up; climbs 1.4 s, burns 11 s sinking 48 u/s on
  a per-round wind, flickers, fades over 1.8 s. A raid brings one up over that trench 3 s later (12 s apart per side). At most 2 lit. Each rig:
  `tw_flare_N` info_particle_system + `tw_flare_light_N` light_omni2 (Dynamic, shadows, 60000 lm, range 2200), 4 rigs parked at z 2400.
  Silent (no positioned sound pool fits; a pop / hiss is a follow-up). The brightness is a guess: tune `brightness_lumens` in patch_flares.
- Deploy list `out/step22/deploy_files.txt` (script, HUD xml / css / score.png, the four vpcf). Steam description updated (WORKSHOP.md + step 10).
- `check_contract.py` rows for the rigs (Known missing until deployed); the stale Known-missing entries (mortar, whistle, dive) dropped.
- Mock fixes found on the way: the bots / threshold / botround / handover scenarios wanted 2 AI crews a side even when a human crew held a
  tube (the random draws shifted and a human took the mortar): now an AI crew on every tube no human holds. The front scenario reads the
  score as OnRoundStart left it (a kill in the first ticks of the new round scored before the check).
- Deployed 10 Dec 17:15 and compiled (see the evening section above).

## Resume here: dressing stations, tank, mine mouths, rain (2 Dec 2026)

State: deployed 2 Dec 18:28 with skink52's 17:24 save (capture 5), signs (9s_signs), mines paint/normals/water, the pond fix (gate PASS; record out/step9/deploy/mg_trenchwarfare_deploy_20261202_182820.json), full compile 18:54 (25 min, 573 compiled, 0 failed, 3,995 nav areas); the night light and skybox of 16:19-17:13 before it. Not seen in game (TESTING X10-X21).
- **Dressing stations** (skink52: z-fighting inside, a gap between the front and the walls): `p_trench.shelter` laid three iron sheets
  overlapping in one surface with an outside sheet 0.5 u off, and the mouth's earth did not share the iron's edge. Now the middle sheet laps
  0.8 u inside the others, nothing is doubled, the mouth starts on the iron's own edge vertices, earth stands behind the planks' joints, and
  everything runs 4 u under the floor. Hulls unchanged.
- **Mark IV wreck** (see-through faces from a trench): its frames' inner faces had been culled; `tools/fix_wreck_tank.py` adds them to all LODs.
- **Mine mouths** (invisible face on the way out): the slot behind the trench's outer siding was open toward the gallery and its ground
  cap is one-sided; `patch_seams.py` closes it with a return wall (|x| 2064..2113, y -894.5).
- **Rain** (skink52): `tools/p_rain.py`: streaks round each viewer, off under roofs, one particle system (`tw_rain_0_0`), relay `tw_rain`
  FireUser1 / FireUser2. The four old tiles never drew anything (cs2-gotchas). Script `CONFIG.RAIN`: half the rounds get a 2-4 minute shower.
  Sound: `tw.amb.rain` (stock loop) on 18 `tw_rain_bed_N`, plus the tin loops over the dressing stations.
- **Bushes** (skink52: the woods' bushes change noticeably in plain view): the 478 stock bushes (dogwood, viburnum) were on automatic LOD and
  swap to a much plainer mesh as you walk. `make_map.prop` pins them to LOD0 like the near trees (they still fade at 2,600-3,200 u).
  Weeds and grass (about 1,500) stay on automatic LOD.
- **Rifles** (skink52: an invisible ring on the player side of both scopes; the CT rifle floats in the hand): `scope2.lens_end` ran the rear
  lip's profile backwards, so the lathe built that ring inside out (fixed in the builder). `tools/fix_rifles.py` turns the shipped rings
  (240 faces a rifle) and lowers the Lee-Enfield 1.5 u (body, hull, magazine, attachments): the arms animation grips the SSG 08's vertical
  pistol grip, which reaches z -7.2; the Lee's wrist only reaches -3.2. out/step19.
- **Hangar planes** (skink52: pilots spoil the team cameras; turn them to face the camera): `tools/parked_planes.py` drops the pilot pieces
  from the static plane_dr1 / plane_spad7 (own `_parked` SMD + LODs; the flyable `_dyn` keeps its pilot), out/step20. skink52 moved props in
  Hammer (capture 3, 12 edits, incl. both Dr.Is turned to the camera); `tools/hangar_planes.py` (capture 4) turns the SPADs 180 and keeps all
  four propellers on their noses.
- **Night light** (skink52: the sky is night, the map too bright): tw_sun 1.6 / 196 202 210 -> 0.75 / 160 176 205 (sky light 1.6 -> 0.65,
  112 124 150), auto exposure 0.6-1.8 -> 0.45-1.05 (it would have brightened the darker map back), ground mist 164 166 158 -> 84 90 102
  (make_map.py and patch_fog_2.GRADIENT); the 3D skybox's own light_environment the same (`tools/night_skybox.py`, out/step21). The light
  is baked: a change is a chain run + full compile.
- **No man's land darker** (skink52): `patch_smooth.py` multiplies the battle ground's tint between the fire trenches (mud x0.70, grass
  x0.88, fading over 220 u); `--no-darken` leaves it.
- **Shelter laps**: the middle iron sheet's 0.8-u lap left an open ring at x +-16; seen from low at the mouth, through it the inside of the
  earth mound. Two ring faces close it (`p_trench.shelter`).
- **Loading screen**: credit `Created by skink52 for Slime servers` (game maps/mg_trenchwarfare.txt, out/step21); slide 2 redrawn (it still
  showed the old 8 / 4 minute openings).
- **Signs** (skink52: intersecting other props): all 13 trench signs stood 4-8 u inside the revetment behind them (wall_sign puts them
  3.8 u off the wall line; the revetments stand up to 6.3 u proud of it), the aerodrome signs in a parked plane. New last chain stage
  9s_signs (`tools/patch_signs.py`, after 9_user): each sign straight out from its wall by the least that clears (4.5-10.5 u), along it
  only if that fails (the aerodrome signs: 22-31 u). Its moves go to `out/step9/chain/9s_signs.moves.json`; `user_edits.find` reads them,
  so a sign skink52 moves later in Hammer (recorded where 9s_signs put it) still matches at 9_user.
- **Sap props** (skink52: "continued to be placed in the way"): checked: all 16 earlier tunnel_set moves were still in the deployed map;
  the 17 new ones (capture 5) are sets skink52 had not moved yet. Nothing re-places a moved prop.
- **Mines**: floor and walls on `hr_ancient_blend_groundmud03-grounddirt01-wet`, vertex painted (mud underfoot and up the wall foot, dirt
  at the roof, stains and wet patches by tint), normals smoothed within 50 degrees (`vmesh.polymesh_open(smooth=)`, new, create/ master),
  20 shallow pools in the galleries and cross passages (make_map, own rng MR: no other placement moved; checked: 6,763 entities identical).
- **Crater ponds over the mines** (found 2 Dec while checking the mines): two no man's land ponds' boxes hung 30 u into the gallery at
  y -1352 (an invisible ceiling 60 u over the floor). make_map skips a pond whose box would come within 8 u of a passage roof.
- **AWP / SSG 08** (skink52 asked for 3 / 10 unless their damage is already the same): it is: both 88, every stat equal but the clip (5 and
  10 rounds). Left as they are.
- A changed static prop needs the full map compile (its mesh is merged into the world). out/step18 = the deploy list.

## Sleeves, start cameras, 8-minute rounds (1-2 Dec 2026)

State: deployed 1 Dec 23:50 (gate PASS), assets + entity compile 23:52 (0 failed; 736 -> 785 entities, nothing else in the vpk changed). Not seen in game (TESTING X7-X9).
- **Sleeves** (skink52: pink teeth on the British left cuff): the sleeve meshes kept 15 skin triangles past the hem (gb 11, de 4) and hem
  triangles on skin texels, on all four cuffs. `tools/fix_sleeve_skin.py` drops the teeth and paints the skin texels as cloth (`out/sleeves/`).
- **Start cameras** (skink52: boring, players float): the anchors stood 64 u over the lobby floor. `tools/patch_start.py` (chain stage 8s_start,
  entities only): team select in the mine chamber (Germans west / left, British east / right), team intros and end of match in the hangar
  mouths with the aircraft behind; 42 `_dyn` twins and 7 dynamic lights in vis group tw_start. The prefab numbers are in its header.
  The chamber is in play once the mines open, so a late joiner can see a fight behind the line-up.
- **Rounds** (skink52): `mp_roundtime 8` and `mp_timelimit 42` (CS2 finishes the round in play: 50 minutes at most). A round that runs out of
  time is a draw. Timed openings follow: wood 120 s, mines 240 s (were 240 / 480). slime-mg sets its own map time after the map loads and its
  end-of-map vote can add 25 minutes: the 50 is only kept there by the server's settings.
- out/step17 = the sleeves' and twins' deploy list; twins are also staged in out/addon (the gate reads them there).

## Final touches (1 Dec 2026)

skink52's list: rough squares on the ground, mortar pits that look escapable, fog, a fuller no man's land, floating / sunk sandbags and
props, rifleman <-> mortar in one life, `/` commands. State: 1 Dec 19:17 gate PASS (check_seams clean, 14 / 14 scenarios), deployed (4 files, map backup `backups\deploy_20261201_191703\`); compiled 20:16: assets OK, final 567 compiled / 0 failed (52 min), 0 DELETED, nav 3,968, vpk 257 MB (was 120: the sandbags and revetments are lightmapped again). Level: compiled, not loaded in CS2. Next: TESTING group X.
- **Squares on the ground: cause found.** `vmesh.polymesh_open` stores ONE FLAT NORMAL per face and Hammer keeps stored normals: 18,835 of
  22,784 faces of the 32-u tiles and every parapet face were flat (round 2 had only smoothed the faces it re-patched). Now: 16-u tiles over
  the battlefield and the pits (32 round them), softer height noise (nothing shorter than the grid carries), and chain stage **5s_smooth**
  (`tools/patch_smooth.py`): one smooth normal per point across every tile, parapet, bank and cap, planar uv, softened paint. The lightmap
  shell is one block (its 64-u cells drew squares too).
- **Floating / sunk props: cause found.** `out/props.json` was lost in the PC restage of 12 Nov, so the placer took every model of ours for
  a 24-u box: dressing in walls, and (by the "small clutter" rule) sandbags and revetments without shadows, fading out at 3,200 u. Real sizes
  are now `tools/prop_bounds.json` (`tools/measure_bounds.py`; rerun it after adding a prop). Bank flat under the bags, each wall piece on
  its own ground and slope, cross-wall earth no longer flips height every 16 u (layout.trench_dist's front is a 0..1 weight now).
  **`tools/check_float.py <map>`** lists floating / buried props (deployed map before: 47 floating, 58 buried).
- **Mortar dugouts** (layout.pit_shape / pit_bank, make_map pits): flat floor 22 u down, plank lining all round, earth bank (crest 20 u
  toward the enemy so crews can snipe, 66 on the flanks and behind), round bank sheet, ring of clips inside the lining, hedge and weeds on
  the bank, wire round the foot. skink52 deleted all four stock artillery shells in Hammer: make_map places none any more and the edits in
  `user_edits.json` are marked `absorbed` (9_user checks that none is near).
- **Fog.** The round-2 gradient fog IS in the compiled entity lump but had height fog on with the ground low in its band. Both fogs are
  distance only now (tools/patch_fog_2.py): about 46 % at the far fire trench. Tune live: `ent_fire tw_mist SetFogMaxOpacity 0.5`.
- **No man's land fill** (make_map, its own random streams): splintered trees, stumps, logs, torn wire, chevaux, broken works, sheets,
  helmets, debris, ~640 grass tufts, five smokes; ambient shell bursts every 3-9 s (was 4-13).
- `tools/rng_airfields.json` = the global random state after the mortar pits on 18 Nov: everything generated later keeps its place (the
  user's Hammer edits name objects by position). The user's fallen log is now an `add` edit (no man's land was regenerated).
- **Roles:** `!infantry` / `!mortar` swap at once in the same life: not within 5 s of a fight, 15 s between swaps,
  health kept, no armour or rounds gained. Air stays death only. Reverses the 12 Nov decision that commands wait for the next deploy.

## 1 Dec 2026: bots off (skink52)

`CONFIG.BOTS_ON: false`: `bot_quota 0` + `bot_kick` on activate, no script pilots / crews. Script only (no map change). The mock's fill runs
force it true so the bot code stays tested; new scenario `nobots`. Steam description copies no longer mention bots (the Workshop page
itself is the user's to update).

## The user edits the map in Hammer too (18 Nov 2026): never lose their changes

The user: "Changed some small things on map too so make sure any future map adjustments read my changes". The map is still
regenerated from the tw34 base on every `deploy_tw.py --chain`, but a Hammer save of the deployed map is now captured first
(`tools/user_edits.py capture`, automatic in the chain): its entity edits go to **`user_edits.json`** (in git) and the last chain
stage **9_user** replays them all, so they win over anything generated. Before changing the map:
- run `python tools/user_edits.py list` to see what the user has placed, moved or deleted; do not re-add what they removed;
- if a generator change moves or drops an object an edit points at, 9_user stops (NOT FOUND): re-place the edit, or drop it with the
  user's OK, never silently;
- a save that changes world geometry, vertex paint, brush entities or I/O cannot be replayed yet: capture refuses and the chain
  stops (teach the generator or extend user_edits.py). Hammer's own save noise is ignored (lightmap UVs, tool-face UVs, default
  paint streams, default keyvalues, light brightness re-derived from lumens).
Capture 1 (18 Nov 13:23 save): gallery supports (9 moved, 5 removed), the fallen log by the airfield road moved, the German sap
sign nudged, two wire coils added north-west of no man's land. Loading slides redrawn for the short front the same day
(`tools/render_slides.py`, from the chain's radar; run it after a chain that changes the layout).

## Resume here: round 2 (started 18 Nov 2026)

The user's round-2 list (ambience, fog, terrain grid seams, galleries, mortar sandbags, trench props, forest LOD pop, flight HUD,
text tone, performance): [docs/ROUND2_PLAN.md](docs/ROUND2_PLAN.md), progress in `out/short_front/round2_progress.md`.
**18 Nov 05:18: all of A-K done, deployed and compiled** (gate PASS; map 0 failed, 0 DELETED, nav 3,798). Next: the user's in-game checks (TESTING.md W1-W8, L5, Q2-Q4, V1-V6).

## Resume here: short front revision (started 17 Nov 2026)

**Current work.** Trench cut to a third, 2 mortar pits a side, pilot-only HUD sights, heavier plane/mortar sounds, gentle fog.
Plan, decisions and step table with status: [docs/SHORT_FRONT_PLAN.md](docs/SHORT_FRONT_PLAN.md); finer progress in
`out/short_front/progress.md` (not in git). Resume from the first step without "done".
- 18 Nov 02:10: **deployed** the short front (chain from the user's 29 Oct save: 0a_moved -> 0b_gen -> 1..8, every guard PASS; gate
  PASS: check_world clean, check_play only the baseline's accepted categories, seams clean, radar clean, contract, api, tscheck,
  mocks incl. bots and 13/13 scenarios). Deploy 4 created / 22 replaced; previous map (843a5675) in `backups\deploy_20261118_021053\`.
  Includes the HUD sights, the recorded sounds and the fog. Fixed on the way: AI pilots never bombed after the HUD-sight change
  (a.land is computed before the bot return now). Compiled 02:27: map 503 / 0 failed, 0 DELETED, nav 3,798; sounds + HUD pictures compiled. **Level: compiled, not loaded in CS2.** Next: TESTING.md H2b/H2c, Q2/Q3, L5, V1-V6.

## Earlier: remaster (started 12 Nov 2026)

Remaster to the mg_monsoon standard: rules in [docs/REMASTER_PROMPT.md](docs/REMASTER_PROMPT.md), plan and step table in
[docs/REMASTER_PLAN.md](docs/REMASTER_PLAN.md), evidence in `docs/research/`. Map changes are guarded delta patches only (no generated
baseline exists for EditKeeper). User vmap backed up to `content\csgo_addons\mg_trenchwarfare\backups\remaster_20261112\`.
Working on branch `ironframe-test` (the remaster prompt's commit); do not commit the unrelated uncommitted monsoon edits.
- 12 Nov 12:10: research and plan done.
- 12 Nov 12:21: step 1 done. `python tools/restage_out.py` rebuilds `out/` from the vmap + addon (8 s); `node test/mock.mjs 32 120`
  green on Windows (50 kills, 0 errors, simulated); `docs/CONTRACT.md` + `tools/check_contract.py` (76/77 OK, known missing `mortar_<tg>_K`).
  Not restageable: `radar_clean.png` (step 8 regenerates), `user_edits.json`/`gen_twN.vmap` (no baseline), `ext_src/`+`ext_full/`.
  **Gotcha:** with `ext_src/`/`ext_full/` missing, `weather_ext.py` and `split_props.py` take the already weathered/split addon files as
  source: never rerun them before restoring real sources. Tools importing repo readers must drop project `tools/` from `sys.path`
  (its `dmx.py` shadows the repo one). Linux paths remain in vtexread, preview_scene, toolkit.json, sync_repo.sh, fp.sh.
- 12 Nov 13:14: step 2 done. `python tools/check_play.py` (~35 s, trench adapter over neutral `create/check_play.py`) and
  `python tools/check_world.py` (5 s, FAILS until step 5 patches land). Findings in `docs/REVIEW_WORLD_1.md` (4 high, 6 mid, 11 low)
  with a patch list for step 5. Needs the user: H1 (24 `tl_bench` they placed in the sap mouths keep the mine galleries shut after
  the unlock), M2 (duplicate `info_map_parameters` id 7 is ungrouped). H2: the 4 unlock blockers are `prop_dynamic` on static-archetype
  models (compiler may delete them: areas open from round start) - fix by rebuilding those models dynamic. H3: woods nav seeds outside
  the fence flood 650k cells (likely the 44k nav areas).
- 12 Nov 13:45: step 3 done (simulated). Script is `src/modules/NN_*.js` joined by `node ../../create/build_script.mjs src/build.json`
  into `src/mg_trenchwarfare.js` (never edit the output). Gate in `docs/SCRIPT.md`: api check 0/0/0, tscheck OK, contract, mock,
  6/6 scenarios, coverage, `sim_balance` 50 seeds T 54 % +-7, perf 0.37 ms/tick at 64. 18 bugs fixed (`docs/REVIEW_SCRIPT_1.md`).
  For the user to confirm: role commands now wait for the next deploy instead of teleporting at once (old comment said otherwise);
  `!uniform` only in the briefing room; AFK pilots/crews released after 60/120 s. No script path found for crew deaths on firing:
  `[tw] crew death` / `[tw] blocked` console lines now name the killer. `85_ai.js` is the empty seam for step 4.
- 12 Nov ~17:45: **compiled.** Assets: 13 models (all `_dyn` twins, Canon de 75, LODs, tw_de_a), 0 failed. Forced xml/css(30)/js/svg:
  0 failed. Map `final`: OK in 49.7 min, 407 compiled, 0 failed, vpk moved; log greps: 0 `DELETED`, 0 `RESOURCE COMPILE ERROR`,
  0 out of memory. Logs copied to `out/step9/`. `docs/BUILD_LOG_1.md` filled: nav **10,269 areas** (tw34 44,160; target < 5,000;
  the ~1,470 estimate was 7x off), 24,718 meshes / 1.40 M charts at 2048, vpk 519.9 MB. 4 stale models (wire, ladder) recompiled;
  check_world now fails only on the user's duplicate info_map_parameters.
- 14 Nov ~14:00: step 14 prop rebuilds (staged `out/step14/`, 40 files): wreck_tank rebuilt as a knocked-out Mark IV
  (`tools/p_wreck.py tank2()`, 5.4k -> 29k tris + LODs); petrol can 28.9k -> 3k, Stahlhelm 27.5k -> 6k, field telephone 18.6k -> 4k
  (`tools/decimate_lod0.py`, Blender); stretcher canvas re-textured to period khaki; tw_de_a welded before weight transfer in
  `tools/soldiers.py` (open edges 154 -> 0; same scale and 87 joints). Test compile 6/0. `--pit-sandbags` option prepared (off,
  waiting for the user: crew sightlines 13/54 -> 4/4 of 380).
- 14 Nov 17:15: **pit sandbags shipped** (the user: "Yes, both sides"). `deploy_tw.py --pit-sandbags` now defaults to `both`
  (`off` to drop; a deploy refuses flags that differ from the chain's). Chain final 843a5675, guards PASS, gate PASS: crew sightlines
  13 / 54 -> 4 / 380 a side (the 8 left run through two old breastwork dips, pit_ct_2 SW and pit_t_4 SE; the user said leave them as is, 14 Nov).
  Map compile 7: 0 errors, 0 DELETED, nav 4,530, navcheck 0 of 83 off nav, check_world clean. **Current build; level: compiled,
  not loaded in CS2.** Next: the user's in-game `docs/TESTING.md` (new item E4b).
- 14 Nov 15:24: step 14 deployed + compiled (first deploy held at ~14:20 while the user's CS2 was open; rerun after they
  closed it). Deploy 14:26 (8 created, 26 replaced); assets 0 failed; the 6 rebuilt vmdls force-compiled, 0 failed; map compile 6
  OK in 52.2 min, 0 errors, 0 entity DELETED, nav 4,529; check_world clean (11 known overlap pairs).
- 13 Nov 06:53: world pass 3 deployed + compiled (compile 5: 0 errors, 0 DELETED, nav 4,529, all 83 bot/heal points on
  nav incl. the dressing stations, check_world clean).
- 13 Nov 05:20: world pass 3 (docs/REVIEW_WORLD_3.md): dressing-station shelter rebuilt in `tools/p_trench.py` (85.8 u crown,
  11 convex hulls; staged `out/step13/`), new chain stage `tools/patch_world_3.py` after seams (shell rack turned, 4 CT poplars
  scaled 1.6-7.6 % to clear plane lanes, a poplar moved out of a pool, 56 crater-pool rims reset / 38 water levels lowered).
  Checker artefacts fixed (T2 fire steps, T8, water inside revetments, wing-span lanes). check_play clean except W9 sightlines
  (CT crews ~4x more exposed at 4,900-6,600 u: proposal one more sandbag course on the pit breastworks - user's call). Revetment
  121040 has Hammer's float signature: treated as the user's, listed. Nav 4,394. Deploy: assets before the map.
- 13 Nov 00:27: **deployed + compiled** seams, sap portal fix, Gewehr/Luger/Lee-Enfield replacements, template wavs, full credits.
  Assets 0 failed; map compile 4 OK 39.4 min, 0 errors, 0 entity DELETED, nav 4,397; check_world clean. Old CC BY-ND Luger files
  moved out of the addon to `C:\source1\gmod_assets\trenchwarfare\retired\`. **Current build; level: compiled, not loaded in CS2.**
  Next: the user's in-game `docs/TESTING.md` (now also: new weapons' bolt/toggle animations and hand fit; sap entry crouched).
- 13 Nov ~00:00: seams fixed offline: `tools/check_seams.py` (selftest on planted gaps) + guarded stage `tools/patch_seams.py`
  (chain world_1 -> models -> terrain -> seams -> sounds -> nav). Generated seams 164 -> 0 (siding_top 100: an 11-u slot behind every
  revetment top; holes 9; standing-eye cracks 55); 8 user-owned niche cracks listed, not changed. Sap: floor ramp, lintel, ground
  cap built; entry stays crouched (the user's upper benches set 57-62 u head room); all 23 benches unmoved. Nav 4,397. Gate PASS,
  dry run 188 files. For the user: generated revetment 121040 at (-1892, 144) faces backwards (maybe a Hammer edit; not rotated).
  patch_terrain's different CRC per run: fixed 13 Nov. Cause: repo tools/vmapedit.py draws new elements' guid/referenceID/
  randomSeed from the unseeded global `random` (and patch_seams/patch_nav used os.urandom). Each patch stage now seeds
  `V.random` from its input CRC; two runs per stage are byte-identical. Geometry was always identical. The next chain run gives
  new CRCs from terrain on (the ids are now fixed values); the deployed map is unaffected.
- 12 Nov 23:22: licence items (step 12, staged, not deployed): Lee-Enfield was TurboSquid 1907112 (editorial-only licence) ->
  replaced by "Lee Enfield MKIII" by Moony_State / Giuliano.Sgroi (CC BY 4.0, Sketchfab f6a2160daf134071a84e3cae5f831875; 46.5 u vs
  45.9 old). Mondragón confirmed DilanMendozaHer CC BY 4.0 (2cfae8885fe747feaeb6068133f5fb38). Canon de 75 confirmed
  DopamineWarlock CC BY 4.0 (eb6c4b6b18324e64992615e04b60d2ab). Template wavs (Valve addon_template copies) replaced by synthesised
  ones (`tools/sounds.py --template-wavs`). `out/step12/deploy_files.txt` (39 files); after deploy force-compile lee_enfield.vmdl,
  lee_enfield_mag.vmdl, sounds/*.wav. Credits + Steam description complete. Objaverse index: C:\source1\gmod_assets\trenchwarfare\weapons\objaverse_index\.
- 12 Nov 22:27: weapon replacements built (not deployed): Gewehr 98 -> "Free Mauser Gewehr 98" by lawlordp (CC BY 4.0, Sketchfab
  a4a6399f343143c883e090362bd6222d), Luger -> "Luger - Game ready asset" by Burdock (CC BY 4.0, 365c3bfd19494dfea145fb4e5d15d0bc),
  both via Objaverse (no login). Bolt closed, walnut grade, period scope; same model/vmat paths (vdata + script unchanged). Scale
  56.0 u vs 56.3 old (Luger 9.3 vs 9.0). Test-compiled in scratch addon `tw_weapontest` (4 compiled, 0 failed). Staged
  `out/step11/` (34 files; force-compile the 4 vmdls incl. the `_mag` ones; delete the old CC BY-ND `luger_p08_*` materials).
  Builder: `tools/weapons/build_weapon.py` (material_names, grade, rotx), `compare.py`. Seam fix running in parallel.
- 12 Nov ~20:57: map compile 3 done: OK 33.1 min, 0 errors, 0 entity DELETED, nav 4,376, check_world clean. **This is the current
  compiled build; level reached: compiled.** Next: the user's in-game `docs/TESTING.md`; optional sap seam rebuild (REVIEW_WORLD_2).
- 12 Nov 20:22: decisions applied and deployed (map + script; js force-compiled). (simulated, chain final CRC32 784ddc7b, gate PASS): id 7 `info_map_parameters` (Hammer defaults:
  buying 0, dm spawn keys 0) deleted, `tw_params` kept; bench 72 (exact duplicate of 71, 1 u apart) dropped; all other benches kept.
  Sap roof NOT raised: the user's upper benches set the ceiling (57-62 u over the step benches), so entry stays crouched; proper
  seam fix (portal ramp, lintel, ground cap, roof to floor + 80) proposed in REVIEW_WORLD_2. check_play T9 probes each sap mouth
  with a real player box (the 16-u grid could not see the stepped seam): 0 of 10 targets unreachable. Bots get gallery points again
  (landing, northern gallery, chamber edge). Nav still 4,376 (navtest). deploy_tw defaults `--user-m2 --user-w5`.
- 12 Nov ~19:35: map compile 2 (nav pass 2 deployed 18:52): OK 34.2 min, 0 errors, 0 entity DELETED, **nav 4,376 areas**
  (target < 5,000 met; tw34 44,160). This is the compiled state in the game addon now. The sap/M2 changes below are not in it yet.
- 12 Nov ~19:00: **user decisions:** the 24 `tl_bench` in the sap mouths are the user's **bridges over the bad seam between the
  trench mesh and the tunnel mesh** (the saps were accessible): keep them, never `--user-h1` (unlock/remove would open the gaps);
  REVIEW_WORLD_1 H1 / REVIEW_WORLD_2 W1 misread them as blockers. Sap roofs raised for standing entry if the benches stay usable
  steps; a proper trench-tunnel seam is a later generated-mesh patch; duplicate info_map_parameters deleted if safe (`--user-m2`); role
  commands keep waiting for the next deploy. Being applied in the chain; then redeploy + recompile.
- 12 Nov ~18:50: nav pass 2: `tools/patch_nav.py` height-aware NONAV (326 boxes; cuts trench tops, dugout roofs, ground over the
  galleries, woods outside the clearing, and the southern mine gallery, which no bot is sent to). Measured **4,377 areas** with
  `tools/navtest.py <map> <tag>` (nav-only test compile with its own outroot, ~3 min; calibrated 10,270 vs the final's 10,269);
  `tools/navread.py` reads a .nav (v36), `tools/navcheck.py` checks every post/landing/chamber is in one connected piece.
  `deploy_tw.py --chain` now accepts an addon map that is exactly the last deploy's output (base read from that deploy's backup).
  Dry run: only the vmap changes. Next: `--apply`, final map recompile, expect ~4,377 in the NAVGEN line.
- 12 Nov 16:33: **deployed** with `tools/deploy_tw.py --apply` (gate PASS; 86 created, 29 replaced, 148 MB). The addon's vmap is now
  the chained map (89.8 MB); the user's 29 Oct save is in `backups\deploy_20261112_163314\` and `backups\remaster_20261112\`.
  Record `out/step9/deploy/mg_trenchwarfare_deploy_20261112_163314.json`. The chain's base hash is the user's save (2e3f90d0): to
  re-deploy, run the chain from that backup, not from the deployed map. A Hammer save of the deployed map makes it the user's new
  base. Opt-ins H1/M2 not applied (no answer yet). Before the gate passed: a `separation` false alarm from check_play's scene cache
  (a no-stage scene served to a --stage run; fixed in create/check_play.py). Asset compile started 16:35 (waits for monsoon's compile).
- 12 Nov 16:13: second independent review (simulated): `docs/REVIEW_SCRIPT_2.md` (5 bugs fixed: slot changing hands with no
  disconnect event -> `claim()`; `!pos` server-command injection via player names -> `say()` sanitises; disconnected controllers
  counted as humans; spectators kept HUD; damage-guard log spam), 13/13 scenarios. `docs/REVIEW_WORLD_2.md`: W1 sealed galleries
  (bots were sent there: `undergroundopen` removed from `CONFIG.BOTS.AREAS` until the user picks `--user-h1`), W2 dressing stations
  inside solid shelter hulls (asset fix), W3 10 stale model compiles (DR1, SPAD, A7V, howitzer...: the asset compile covers them),
  W5 doubled bench ids 71/72, W8-W10 lower. Careful: `check_play --help` runs the check (it overwrote out/review/check_play.json).
- 12 Nov 15:59: release docs done: README (status "simulated, not publishable yet"), `docs/TESTING.md` (in-game checklist, groups
  A-U), `docs/WORKSHOP.md` (page text + pre-upload checklist), new CREDITS.txt + Steam description staged in `out/step10/` and merged
  by deploy_tw (dry run 117 files, gate PASS). Template wavs bird_01-06, interior_01, vent_01 are of unknown origin (checklist).
- 12 Nov 15:47: step 9a done (dry run only). `python -u tools/deploy_tw.py --chain` rebuilds the final map from the user's save
  (refuses unless CRC32 2e3f90d0), guards every stage, re-makes the radar; then the gate; then `create/deploy_addon.py` (dry run by
  default, `--apply` copies changed files only, backs up first, holds while Hammer / cs2 -tools has the addon open). Dry run: 110
  files, 148 MB. Docs: `docs/BUILD.md` (deploy, asset compile, forced xml/css/js compiles, map compile, log greps), `docs/BUILD_LOG_1.md`.
  Old unpack-bat route retired (kept inert: leave `cs2port\logs\mg_trenchwarfare_applied.txt` alone, no new twN zips). Next: second
  review finishing, then re-run `--chain` (now with sounds), dry run, `--apply`, compiles under the watchdog, triage BUILD_LOG_1.md.
- 12 Nov 15:39: the 3 pending sounds are wired (simulated). `tw_whistle_attack` (briefing room, 1.5 s after round start, 75_front),
  `tw_plane_dive_1..4` shared pool (60_air `diveSound`: nose 25 deg down at >= 900 u/s; cs_script cannot play a sound itself),
  `tw_rain_tin_<tg>_1..3` over the dressing stations, started/stopped by the `tw_rain` relay. `tools/patch_sounds.py` (guarded,
  11 entities) runs in the chain world_1 -> models -> terrain -> sounds -> nav. Contract 86/86 on the sounds map; deployed map has
  4 known missing until deploy. Perf max fails only under another session's compile load (old build fails the same way).
- 12 Nov 15:20: step 8 done offline (simulated, staged in `out/step8/deploy_files.txt`; force-compile xml/css/js). HUD contract
  in `docs/HUD.md` (56 script ids), `tools/tw_hud.py` fails on any contract/layout/module mismatch, `tools/hud_check.py` 0 problems
  over 6 states x 3 widths; new canvas/brass look, wooden mortar plotting board, walnut cockpit. Script: HUD-only changes (headlines,
  briefing toasts). 28 synthesised sounds (loop seams pass), `tw.amb.front` soundscape enriched. `tools/check_radar.py`: 56/56 points,
  0 u error. Re-run `make_radar.py --vmap <final chained map>` + `check_radar.py` after the chain. Pending sound wiring (sounds in
  `out/step8/pending_sounds/`): `whistle_attack` (round-start), `plane_dive` (60_air hook), `rain_tin` (step 7 rain exists: wire it).
  libsync: 5 trench copies added (hud_check, panorama, loading, sndevents, merge_snd).
- 12 Nov 15:14: step 7 done offline. `tools/patch_terrain.py --in out/mg_trenchwarfare_models.vmap --out out/mg_trenchwarfare_terrain.vmap`
  patches 672 tw_gen terrain tiles: 367 new craters, tank/lorry ruts, puddles, erosion; protect mask (48 % of the map; trenches, pits,
  spawns, runways, props, user objects, the user's explosions) read back at 0.000000 u change. Terrain tris 118k -> 198k (47 tiles
  re-gridded to 16 u), map 67 -> 89 MB. 6 smoke columns `tw_crater_smoke_*` (on), 12 rain tiles `tw_rain` (off; FireUser1/2). Light
  rig untouched (user-tuned). Guard PASS; check_world/check_play unchanged. Renders `out/review/terrain_*.png` (`tools/terrain_views.py`).
  Chain now: world_1 -> models -> terrain -> nav (run `patch_nav.py` on the terrain output before deploy).
- 12 Nov 14:44: step 4 done (simulated). Bots in `src/modules/85_ai.js`: infantry placed at fire/support posts with a leash; a side
  with < 4 active humans gets 1 AI pilot + 2 AI mortar crews, handed to a human on request in the same call. `BOTS_ON: true`,
  `bot_quota_mode fill`, `bot_quota 16` - **only valid with the patched map** (nav seeds + NONAV); on the old compile set BOTS_ON false.
  `tools/patch_nav.py --in --out` (~90 NONAV boxes, guarded) runs last in the chain world_1 -> models -> terrain -> nav; nav estimate
  ~1,470 areas (target < 5,000 after compile). Gate: 12/12 scenarios, balance T 51 % (32 humans) / 52 % (4 humans + 12 bots), perf
  0.09 ms/tick with 58 bots; the 8 ms perf max failed only while another session's resourcecompiler held the CPU: re-run the perf
  gate on a quiet PC. `check_contract.py --vmap --stage` checks the patched map (80/80) and every SetModel model. Never rerun the old
  `tools/patch_bots.py`: it deletes the whole tw_nav visgroup, NONAV boxes included.
- 12 Nov 14:29: step 6 done offline, NOT deployed. 339 WW1 Workshop titles screened, 13 packs downloaded to
  `C:\source1\gmod_assets\trenchwarfare` (outside the repo), catalog `tools/tw_gmod_catalog.json`. Only swap: `gun_75mm` -> Canon de 75
  (3576805717, `tools/patch_models.py` -> `out/mg_trenchwarfare_models.vmap`, guard: 1 change). Ours beat every other low-risk pack;
  all WW1 soldier and BF1/Verdun/etc packs are rips. LODs added to 5 props; `tools/fill_holes.py` tw_de_a 167 -> 154 open edges (rest
  needs a re-weld in soldiers.py). Lewis + MondragÃ³n stay (scale fine). Licence issues for the user (docs/WORKSHOP_COMPLIANCE.md):
  Gewehr 98 confirmed BF1 rip (CC BY Sketchfab candidates need the user's account), Luger is CC BY-ND (replace/ask), Lewis + Colt
  missing from CREDITS.txt, Lee-Enfield author unknown, Canon de 75 exact licence to confirm. Deploy list `out/step6/deploy_files.txt`
  (after step 5; never copy other `gm_*` staging folders). libsync DIFFERS on monsoon check_mesh/vmesh are the other session's edits.
- 12 Nov: **giant first-person weapons, cause (from the user):** the player character was set to an invalid/unloaded model (a CS2
  model picked in Hammer, which didn't have the game assets); Mario Party had the same symptom loading Octodad before it was ported.
  Only ever set compiled-in-addon (or stock, loaded) player models. Recorded in docs/reference/cs2-gotchas.md.
- 12 Nov 13:48: step 5 done offline, NOT deployed. `python tools/patch_world_1.py` -> `out/mg_trenchwarfare_patched.vmap`
  (guarded by `tools/patch_guard.py --strict`: 24 declared nodes, nothing else), `tools/dyn_models.py` builds `_dyn` model twins
  into `out/addon`. Fixed H4 (mortars `prop_dynamic mortar_<tg>_K` with idle/fire anims), H2 (blockers on `_dyn` models), H3 (woods
  seeds inside the fence: flood 654,758 -> 21,764 cells), M3 (barrels), L5 (z-fight). Opt-in, waiting for the user: `--user-h1
  unlock|remove` (24 sap benches, element ids 70-81, 7933-7944), `--user-m2` (duplicate info_map_parameters). Sap entrance roof is
  65.7 u above the floor (crouch to enter): ask the user. Deploy list: `out/step5/deploy_files.txt` (map + 11 model files);
  models need compiling. Deploy happens in step 9 with the deploy tool, after checking Hammer/cs2 -tools are closed.

## State 2026-10-26 ~13:15 ACDT (tw8_content_01.zip radar, tw8_game.zip overview)

- Radar: `tools/make_radar.py <vmap> <addon> <game>` - 1024 px, pos -4300/4700, scale 8.40 (was: 2048 px painted trench map of x,y +-6800, scale
  13.2812): hillshade + contours, churned no man's land, crater and trench pools (clipped to the floor), revetted trenches with sandbag
  lips and duckboards, shelters, mortar pits, wire, wrecks, every tree crown with shadow, both aerodromes with hangars and parked
  aircraft, skirmish fence + exit ladders, labels, compass, scale bar; areas players can't walk are dimmed. BC7. Built from the
  user's latest vmap (out/user_1300.vmap). render_top.py still makes the mortar targeting screens (its old radar output is superseded).

## State 2026-10-26 ~13:05 ACDT (tw7_content_01.zip: banner, HUD role cards, script)

- unpack_mg_trenchwarfare.bat now applies each zip once (logs\mg_trenchwarfare_applied.txt, pre-seeded with tw3..tw6) - a re-run no
  longer overwrites the user's Hammer edits with an older map. Map changes from now on must be regenerated from the user's latest vmap.
- Banner (user's wording): THE WESTERN FRONT / hold the line / rewards and glory / !roles / !swap / Slime Servers discord.
- Chat !infantry / !mortar / !air show a role orders card (HUD #tw_info, right of centre, 9 s) and set the preference; !roles shows
  all roles with team counts. Card text is the user's.
- User's Hammer edits since tw6 (vmap at 13:00, copied to out/user_1300.vmap; not yet regenerated): skirmish ladders moved to y 2904
  near-vertical (pitch -4) with their own toolsinvisibleladder meshes outside tw_gen, skybox_reference at (0,0,0), two skirmish trees
  moved, 10 wire coils + 10 wire fences added along the track/rim. Generator updated to match (ladder pose, no generated climb
  volume, skybox_reference at 0,0,0; ladders no longer exempt from edit preservation). Next regen: make_map.py user_1300.vmap ... gen_tw6.vmap.

## State 2026-10-26 ~11:40 ACDT (tw6_content_01.zip + tw6_map_main.zip; unpack_mg_trenchwarfare.bat applies tw2..tw9 in order)

- Regenerate from the user's Hammer-edited map: `make_map.py <user vmap> <out> <addon> <previous generated vmap>` (here
  out/gen_tw4.vmap; the generated output of each delivery is kept as out/gen_twN.vmap). Generated objects the user moved/added are
  re-tagged vis group `tw_user` (kept, and registered as placer obstacles); the generated originals they replaced are skipped via
  out/user_edits.json. Matching tolerates Hammer's float/angle re-save. User edits so far: 12 revetments on the shelter niche walls,
  a moved field telephone, two widened no man's land puddles; their own explosions/logic_auto/logic_timer are outside tw_gen.
- Ladders adopted from the user's edit: base on the trench floor at x = +-(xw + 49), sunk 7, pitch -29.
- Woods skirmish: north wall of the last fire-trench traverse (x +-1716, y 2916) has a gap in the trench clip, no sandbags, a leaning
  ladder (solid off) and a `toolsinvisibleladder_wood` climb volume, plus TO THE WOOD / ZUM WALD signs. A fenced track (110 wide,
  player-clip slabs + barbed-wire panels with gaps) runs north-west to a shared clearing in the wood (x +-1210, y 3450-4415) with
  mirrored cover (logs, stumps, broken trees, sandbag scrapes, stores). Minimap boundary and battle-zone probe extended to y 4500.
- vmdl hull bug fixed in weather_ext (tw5).

## State 2026-10-26 ~08:00 ACDT (update 4: tw4_map_main.zip + update4_mg_trenchwarfare.bat, apply after update 3)

- Trench water: pools now never overlap (two sheets z-fought where the old planner picked the same basin twice), are capped at 5 u deep,
  and each sheet extends one cell past its shoreline except next to a separate lower basin, so no sheet edge hangs above the floor
  (make_map prints "rim cells below the water": 0). 21 pools.
- Next: in-game check of update 3/4 (plane angles, pawn hiding, decals, stock materials); optional walk-up/taxi take-off; more dressing
  in the mortar pits and airfield.

## State 2026-10-26 ~05:30 ACDT (update 3 delivered: tw3_content_01..05.zip, tw3_map_main.zip, update3_mg_trenchwarfare.bat)

- HD textures: every procedural prop now uses CS2 game textures where one fits (`tools/stock.py`). New custom csgo_complex vmats exported
  from the game files into `materials/models/tw/stock/` (`export_custom`, `CUSTOM` table): hessian a/b/c (pbr_defaults cloth001, tinted),
  canvas / canvas_dark, paint_feldgrau / khaki / dark / white (metalhull003a chipped plate: paint applied to the neutral grey, rust kept,
  roughness derived), brass / steel (de_mirage metal_basic_1), rope (rope_braid_1), boards_dark / boards_warm (train boards 02, tinted).
  Stock vmats used directly: train boards 02 wet, rusty_metal_1, metal_rust_001, ancient mud 03 wet. Modes: plank / box / cyl / chart
  (the chart's own unwrap at real scale), `swap` turns the tile 90 degrees. ASSIGN values may be lists = variants picked per part
  (sandbags mix 3 hessian shades, revetments mix 3 board shades). Unique art stays baked: decals, map table, coals, water, glass.
- Decals: `geo.decal(img_id, origin, u, v, size)` quads + `spec['decal_imgs']` -> alpha-tested `<prop>_decal` atlas (crate stencils,
  red crosses, sign lettering). `tools/clean_stale.py` drops material files no vmdl references any more.
- Aircraft (`tools/weather_ext.py`, source kept in `out/ext_src/`): the Sketchfab models were yawed ~30 deg off their axis - now rotated
  nose +x and centred; ~50 materials -> one 4096 atlas per plane (planar charts, min-area rects), baked with original colours + cloth /
  wood / metal detail + object-space wear (castor oil + soot aft of the engine, wheel mud, faded dope, worn edges, repair patches,
  bullet holes), compound physics hulls (wings, fuselage, tail). SPAD prop-blur disc replaced with real 2-blade prop + hub.
  Script: MODEL_YAW 0, PITCH_SIGN -1, ROLL_SIGN 1 (Source pitch + = nose down); pilot pawn hidden in flight (SetModelScale 0.02 +
  alpha 0, restored on landing/reset), PILOT/COCKPIT offsets moved to the real cockpit (x ~ +46).
- Map: signs on the revetments (post against the wall, face to the walkway, niche walls excluded), no sandbag scraps on wall stubs
  < 40 u, weeds check overlaps, parked planes yaw fixed for nose +x, banner rewritten (roles, controls, chat commands).
- Gameplay check (theory): infantry eye on the fire-step clears the parapet by ~27 u; clips keep infantry in the trench system by design;
  mortar seats/table/box/tube reachable inside the pit clip; pilots drawn every 30 s and air-spawned 1100 above their field (no walk-up yet).

## State 2026-10-26 ~00:00 ACDT

Done this session (since the first delivery):
- Prefabs collapsed: terrain + parapets are in `mg_trenchwarfare.vmap` again (47 MB). Terrain uses Valve blend materials with vertex paint
  (`VertexPaintBlendParams.x` = layer B weight, `VertexPaintTintColor`), stream layout copied from `content/csgo/maps/editor/zoo/ancient_zoo.vmap`:
  battle zone `hr_ancient_blend_groundmud03-groundgrass_01_wet` (mud -> grass away from the churned core), forest `hr_ancient_blend_groundgrass01-grounddirt01-wet`.
- No man's land water: up to 110 flooded craters (was 34).
- Shelter (`p_trench.shelter`): arch double-sided, earth face closes the mouth, back closed, entrance sandbags removed (they blocked the support
  trench), sandbag header on the mound. Placed 4 u clear of the support trench; niche lengthened to XS+150; no revetments on niche walls.
  `SHELTER_Y[0]` moved -1344 -> -1056 (was on a support-trench dog-leg).
- Stretchers side by side in the shelter (y -25 / +25), medical crate at the back.
- Teleports: all `info_teleport_destination` (Hammer shows the player hull). z = bilinear terrain-mesh height (`surf_z`) + clearance.
  The script teleports pawns to entity origin + 4 z (it never fires point_teleport inputs), so any point entity works.
- Mortar pits: radius ~190, breastwork 2 courses of sandbag walls + capping row (~50 u above the ground, ~72 above the pit floor),
  pit floor carve `22 * (1-(r/198)^16)` (flat to ~r160), duckboards, stock `models/generic/ammo_artillery_01` bombs. Clip box +-230.
  Crew seats: a = 38 behind the plotting table, b = 44 behind the ammo box.
- Mortars at real size: French 58 mm No.2 re-converted without the 4 sample bombs (`--drop material.002`), 84 u long / 58 tall.
  New procedural German leichter Minenwerfer 7.58 cm n.A. (`tools/p_minenwerfer.py`, model `models/tw/minenwerfer`) for T, x1.4 scale, 61 u tall.
- Stock texture browser: `tools/vpkdir.py` (VPK dir index) + `tools/vtexread.py` (vtex_c -> PNG, LZ4 mips, BCn via Pillow DDS) to look at
  Valve materials before using them. pak01 archives are staged from the PC on demand (~100 MB each).
- 3D skybox map exists: `maps/mg_trenchwarfare_3dskybox.vmap` (user-made: light_environment, env_sky clone, sky_camera at 0 scale 16,
  mapUsageType skybox). Main map needs a `skybox_reference` (targetMapName maps/mg_trenchwarfare_3dskybox.vmap).

## Decisions / constraints
- Weapons are built by a separate session (see `docs/weapons_handover.md`): T = weapon_awp (Gewehr 98) + weapon_glock (Luger),
  CT = weapon_ssg08 (Lee-Enfield) + weapon_hkp2000 (Colt). Streak upgrade since 23 Dec 2026: T weapon_scar20 (Mondragon), CT weapon_g3sg1 (Winchester 1907).
  Magazines come from vdata, so the script's RIFLE_MAG emulation is to be removed.
- Biplanes later replace jets; helicopters dropped. Flight volume must stay inside the main map (3D skybox content is drawn behind
  everything, so nothing a plane can fly near may live in the skybox). Planned air box x +-6400, y +-5400, z <= 5000; sky shell is at
  MAP_X/Y + 256, z -700..6400.
- Bots: infantry only.

- HQ textures (done for trench props): `tools/stock.py` maps chart materials to stock Valve materials per prop (`ASSIGN`); those faces
  skip the bake and get real-scale tiling UVs per face corner (plank strips / box / cylindrical). In use:
  boards = `hrts2_wood_floor_boards_02_wet` (4 board strips), rust = `de_overpass/metal/rusty_metal_1`, mud = `hr_ancient_ground_mud_03_wet`,
  bark = maple bark exported from the game files into `materials/models/tw/stock/bark_maple*` (the stock vmat has wind animation).
  Still baked: sandbags (no good stock hessian), crates/signs/medical crate (stencils), wrecks, helmets, wire, stretcher canvas.
  Rejected: palletwood/kasbah planks/cloth01 (legacy vertexlitgeneric, flat normals), maple_tree_bark_1 (F_VERTEX_ANIMATION).

- 3D skybox: `tools/make_skybox.py <user skybox vmap> out/addon/maps/mg_trenchwarfare_3dskybox.vmap` (terrain ring beyond the map edge
  at 1/16, ~4000 vista poplars/maples). Main map gets `skybox_reference` at (0,0,-12000) -> maps/mg_trenchwarfare_3dskybox.vmap (generated).
- Script (WIP, NOT yet run through test/mock.mjs or tsc): per-team weapons, RIFLE_MAG emulation removed, arcade flight added
  (startFlight/endFlight/tickAir/tickBombs, OnBulletImpact on `tw_plane_<t|ct>_N` prop_dynamics, CustomCamera FOLLOW_POSITION chase cam).
  Still to do for flight: map entities `tw_plane_<tag>_1..5` (prop_dynamic, `_dyn.vmdl` copies of the ext plane models with
  model_archetype "" ; nose is model -x), mock stubs (Move, GetCustomCamera, OnBulletImpact, ground-aware TraceLine), then tests.

- Flight done + mock-tested (no crashes in 240 s with 24 players): yaw/pitch steered separately (slerp flipped through the vertical),
  A/D roll (bank boosts the mouse turn, held bank turns on its own), soft box + hard clamp at box+600, ground avoidance,
  500-round belt, 2 bombs (rearm 18 s), engine loop (`sounds/tw/plane_engine.wav`, smpl+cue loop markers) and gun sounds on
  point_soundevents `tw_plane_eng|gun_<tag>_N` (SetSourceEntity -> plane). Chase view only (user: cockpit overlay looked silly);
  instruments are dark-faced brass dials bottom-centre (`tools/tw_cockpit.py`): bank, airspeed, compass, altimeter, rpm, ammo counter, bomb lamps.
- Upgraded infantry: SHIFT+E or `!swap` toggles streak weapon <-> scoped rifle (ammo kept). (The iron-sight zoom once planned
  for the Lewis and the Mondragon is dropped: both streak rifles have a telescope, two zoom steps and the scope overlay, 23 Dec 2026.)
- Ambience: cosmetic NML shell bursts every 4-13 s >= 550 u from players (script), soundscape children rifles/MG/distant shells/bullet whiz.
- Planes: `tw_plane_<tag>_1..5` prop_dynamic (`plane_spad7_dyn` / `plane_dr1_dyn`, archetype ""), parked on the strip (spacing 360).

- Delivered 03:10 26 Oct: tw2_content_01..10.zip (<20 MB each; 25+ MB uploads fail), tw2_map_main/skybox.zip, tw2_game.zip + new bat.
  Packaging: stale prop textures removed (only files referenced by vmdl remaps / vmats kept). Detail pass 1: trench clutter, flooded
  trench stretches, NML metal debris, airfield stores.

- tw9 (26 Oct): mine tunnels under the south (rear) ends of both trenches (`LY.tunnels()`, mirrored). Sap from each trench's
  south end ramps from the trench floor to z -260, landing, two parallel galleries + cross-cuts, listening posts, centre charge chamber
  (shell crates). Closed 16-u grid mesh (mud_wet floor, board roof, dirt2 walls), terrain cells over the sap cut by corner height
  (parapet layer covers the opening), revet/sandbags/clip skipped at the portal. Dressing: tunnel_set timber every 48, duckboards,
  26 lamps (light_omni2), sap signs `sign_sap_gb/de`, tunnel_probe. Radar shows galleries (dark band, dashed timber edge, lamp dots).
  Generated output kept as out/gen_tw9.vmap (pass as argv[4] next time with the user's newest vmap as argv[1]).

- tw10 (26 Oct): saps moved to the south end of the SUPPORT trench (x 2096-2192, portal y -2816; `LY.TUN_SAP_XC`, `TUN_LANDING`),
  galleries extended to x 2032, extra cross-cut (1376) and listening post (1680). Tunnel lamps unshadowed (CS2 4-slot shadow limit;
  `tun_lamp` caps range by distance to the surface, max 130), only the chamber keeps 2 shadowed lamps. tunnel_set cap/sill yaw fixed
  (euler(90,0,0)). Agents: script SetModel on OnPlayerReset (T Guerrilla Warfare f2/f/a/b/c, CT Gendarmerie b/a/d, by slot), precached by
  prop_dynamic `tw_agent_N` below the lobby. Next: recolour (khaki/feldgrau) + Brodie/Stahlhelm pass on copies of those agents.
  Generated output: out/gen_tw10.vmap.

- tw11 (26 Oct, from the user's 14:22 vmap, prev gen_tw10): vis hints refit (Low: trenches+saps y -3600..3300 z -300, skirmish track,
  mortar pits, galleries, wood clearing; Lower: no man's land above the galleries; Lowest over all). Lightmap player-space volumes
  (`toolslightmapres.vmat`): one closed shell on a 64 grid over the walkable band (trench floors to parapet +128, NML, skirmish outline,
  mortar pits), a box per tunnel rect, the lobby. Generated output: out/gen_tw11.vmap.

- tw12 (26 Oct, from the user's 14:46 vmap): bake charting stalled on "26669 unique meshes" (every prop forced bakelighting=1, x LODs).
  Now foliage, wire and props < 40 u are light-probed (bakelighting 0, `probed()`): 3356 probed / 2752 lightmapped. Far probe strips
  (`far_probe_N`, voxel 108, z -140..900) around bf_probe cover the outer forest; aerodrome probes extended down to the ground.

- tw13 (26 Oct, first playtest fixes): no periodic air draw - pilots posted on respawn (AIR_CHANCE + merit, !air preference first) or
  immediately by !air/!mortar/!infantry (`requestRole`, queued if full). Planes died on spawn: groundZ() traced into the player's own
  plane (now ignores all aircraft). OnModifyPlayerDamage guard: pilots only take enemy/crash damage, mortar crews in their pit only enemy
  damage; blocked hits logged as "[tw] blocked ..." (crew died on firing, cause not found in script - check console). Clips lowered
  (trench walls g+110, skirmish +128, mortar enclosures +220). Fog lighter (cubemap 400-7500 max 0.85, volumetric 0.6, 3 fog banks,
  15 ground patches). `!agents` toggles SetModel agents (suspect for oversized first-person weapons). Weapons: copy bat
  `copy_ww1_weapons_mg_trenchwarfare.bat` brings weapons.vdata + models/materials ww1 from the testing addon.

- tw14: giant first-person weapon (stock AWP too, !agents made no difference) - suspect hidePawn's SetColor on every reset (render mode
  change draws the local third-person body/weapon). hidePawn now only scales, and only un-hides a pawn it hid. testing weapons.vdata
  needs no edits for this addon (same model paths; loadout classes match the map script).

- tw15: aircraft effects. `tools/fx_models.py <addon>` builds models/tw/fx: tw_bomb (lit), tw_tracer / tw_bombsight / tw_gunsight
  (self-illum, csgo_vertexlitgeneric F_SELF_ILLUM). Per plane prop_dynamics parked at z -3600: tw_bomb_<tg>_1..2, tw_tracer_<tg>_1..6,
  tw_bombsight_<tg>, tw_gunsight_<tg>. Script: bombs ride their entity, every 3rd round a tracer streak flies at 9000 u/s to the hit
  point, gun-sight pip 1600 ahead (or at the first obstacle), bomb-sight ring at the predicted ballistic landing point (visible to all).
  Gun sound: tw.plane_gun = m249_01..03 (pitch 0.96-1.04), 3 point_soundevents per plane (gun, gun2, gun3) round-robin every 2nd round.

- tw16/17: agent models removed entirely (SetModel drew the local body/head in first person; user: disable custom agents altogether),
  agent precache props removed. Shelter (dressing station) had no hull: now one convex hull over the earth mound.

- tw18: minimap misaligned - cs_minimap_boundary corners were (-2900,-3500)/(2900,4500) while the radar image/overview txt cover
  +-6800: boundaries now at the image corners (-6800,6800)/(6800,-6800); radar vtex capped at 1024 (as the validated cs2port radar.py).
  (Unconfirmed which of the two CS2 reads.) Planes: no automatic pull-up any more - touching the ground/world = crash (kill + explosion),
  "PULL UP" warning below 320 u. Mortars: the loader (c.loader, set when loading) deals a non-lethal share first (>= 55 where the victim
  has the health) so CS2 counts an assist; the firer deals the rest and gets the kill.

- tw19: cs_minimap_boundary removed (CS2 drew its own top-down minimap of the lobby from them instead of the radar png).
- tw20 (from the user's 16:58 vmap): full regeneration reshuffled ~450 generated objects (user edits now act as placer obstacles ->
  rng cascade), so this delivery is `tools/patch_vmap.py` applied straight onto the user's vmap: removes minimap boundaries, adds the
  propellers. Propellers: `tools/split_props.py <addon>` splits them out of the weathered plane SMDs (pristine copies in out/ext_full;
  re-run after weather_ext.py) into plane_X_prop models (origin on the hub, out/prop_hubs.json); tw_prop_<tg> prop_dynamics spun by the
  script (roll += 900-2400 deg/s with throttle, Source AngleVectors basis for the hub offset), static ones on the hangar planes.
  Mortar sight map: render_top.py now crops make_radar's unlabelled render (out/radar_clean.png), EXT 4600 (= CONFIG.TARGET_EXT)
  so the wood is on it. Unpack bat fixed: applied-list lines had a trailing space so findstr /x never matched and every zip from
  tw7 on was re-extracted on every run; now /b match, (echo x)>>file, loop tw2..tw99.
  TODO generator: per-section rng so user obstacles don't cascade; until then prefer patch_vmap.py-style deltas on the user's map.

- tw21: radar rebuilt from scratch on the validated cs2port conventions: 1024 png, vtex template (max 1024, no lod, clamp), overview
  txt template (material overviews/<map>_radar, pos = top-left corner, scale %.2f, CT/T spawn fractions). Region fitted to the ground play
  space: pos_x -4300, pos_y 4700, scale 8.40 (span 8601.6; aerodromes off the map). 16x16 lettered grid; `!pos` prints position + grid
  square (CONFIG.RADAR) to check alignment in game. Adds ladders, dressing-station crosses, sap entrances. out/radar_region.json feeds
  render_top.py (mortar sight). If still off in game: compare a `!pos` square with where the dot is drawn.

- tw22: LOD pops visible at ~300 u: all LOD switch thresholds x4 (modelio.LOD_SCALE = 4 applied to every prop's lod_thresholds;
  the 54 existing vmdls patched in place: 12->48, 20->80, 25->100, 30->120, 60->240). Stock Valve foliage keeps its own LODs.

- tw23: plank revetments jumped on LOD swap: p_trench.revetment_planks spaced planks with a LOD-dependent gap (x0.5 in LOD1), so
  LOD1 planks sat lower. Gap now identical in every LOD; the 6 plank revet models rebuilt (bounds LOD0 vs LOD1 within 0.4 u).

- tw24: LOD pops still very noticeable. Measured LOD0-vs-LOD1 shape deviation for every prop (p95 of nearest-surface distance):
  shattered trees 20-48 u, tunnel_set 10, hangar 9, stumps 7-8, log 6, shelter/wire_coil/wreck_tank ~2 -> these ship LOD0 only
  (modelio.SINGLE_LOD). Everything else (revets ~1.2-1.7, sandbags ~0.7, crates ~0.1) keeps LOD1 but LOD_SCALE is now 16
  (thresholds 192-480). Existing vmdls patched in place. Proper fix later: derive LOD1 from LOD0 (decimation) instead of a second generation.

## tw25 (27 Oct ~16:45): soldier player models + per-side first-person arms
- `tools/soldiers.py <template dir> <addon> name=glb ... --arms gb=glb --arms de=glb [--preview dir]` (+ arms.py, glbskin.py, dmx9.py,
  preview_soldier.py). Template = Octodad CS2 agent from mg_mario_party (`models/player/custom_player/kuristaja/octodad/cs2/*`: tm_phoenix
  vmdl with the 14 rebuilt ragdoll joints, body/arms/sleeves/tools_preview DMX). Body: Mixamo bones -> CS2 bones, each piece turned
  T-pose -> A-pose (arc, hands frame-aligned with the thumb), stretched to the CS2 bone length, LBS by the GLB's own weights, weights
  renamed and spread over the TWIST bones, 4 influences; scale = head_0 z / Mixamo Head height (~80 u tall with helmet). Arms: unrigged
  arm pair, skin/cloth split by texture colour (skin = r-g > 1.2(g-b)), roll + side found by chamfer fit of the hand to the template glove,
  forearm/upper/hand blended segment fits, finger weights copied from the glove after a per-axis box match; hand -> arms.dmx, sleeve ->
  sleeves.dmx (glove skins keep our sleeve). Upper arm cut 7 u above the elbow. Metal channel dropped (noise).
- Only `wwi+british+soldier+3d+model.glb` had a usable rig: tw_gb_a. The other three Tripo exports carry weights on 2-4 bones and empty
  joint transforms (user asked to re-rig/re-export): planned names tw_gb_b (wwi british infantry 3d model 2), tw_de_a (3d modell soldat
  wehrmacht), tw_de_b (german infantry 3d model). soldiers.py refuses broken rigs; joints_from_weights() handles missing joint transforms.
- Script: CONFIG.UNIFORMS {2: [], 3: [tw_gb_a]} applied UNIFORM_DELAY 0.25 s after each spawn by slot (`uniform()` in think), `!uniform`
  per-player opt-out restores the stock agent; UNIFORMS_ON false = off. tw16/17 risk: SetModel on a live pawn once drew the local
  body in first person (stock agents) - ask the user to check first person + legs.
- Map: `tools/patch_uniforms.py <user vmap> <out> <addon>` adds cache prop_dynamic tw_uniform_N at z -3600 per model (tw_uniform_1 = tw_gb_a).
  Built from the user's vmap of 26 Oct 17:56 (mtime 1793002207663).
- Mock: out/entities.json from dump_entities.py on the patched vmap, HUD xml/css staged from the PC; mock SetModel checks the model exists
  under out/addon. 24 players 240 s clean, 30 SetModel in 120 s.
- 27 Oct 17:10: re-exports of `wwi british infantry 3d model 2` and `german infantry 3d model` have working rigs (65-bone Mixamo, 52
  weighted) -> tw_gb_b, tw_de_b. tw25 zips were rebuilt in place (not yet applied by the user): content_01..05 + map_main with
  tw_uniform_1..3 (tw_de_b, tw_gb_a, tw_gb_b). UNIFORMS {2: [tw_de_b], 3: [tw_gb_a, tw_gb_b]}. Mock clean (110 SetModel in 240 s).
- 17:45: `3d modell soldat wehrmacht.glb` re-exported twice, still all weight on Hips (Tripo's own animations play, its export doesn't).
  soldiers.py now takes `name=glb@donor.glb`: weights copied from a working Tripo soldier in the same T-pose (normalised by arm span /
  height / torso centre, 6-NN on position + 0.03 normal, 3 smoothing passes, 4 influences) and the donor's joints mapped across.
  tw_de_a = wehrmacht @ wwi+british (tw_gb_a's GLB). tw25 rebuilt again (content_01..06 + map_main, tw_uniform_1..4, still unapplied);
  UNIFORMS {2: [tw_de_a, tw_de_b], 3: [tw_gb_a, tw_gb_b]}. Rebuild command:
  `soldiers.py <octodad cs2 dir> <addon> tw_gb_a=wwi+british+soldier+3d+model.glb "tw_gb_b=wwi british infantry 3d model 2.glb"
   "tw_de_b=german infantry 3d model.glb" "tw_de_a=3d modell soldat wehrmacht.glb@wwi+british+soldier+3d+model.glb"
   --arms "gb=wwi english infantry arms 3d model.glb" --arms "de=wwii german arms 3d model.glb"`.

## tw26 (27 Oct ~19:40): hidden bomb sight, areas that open during the round
- Bomb sight: tw_bombsight is now ONE-SIDED (faces +z; fx_models.py quads/ring/bar `double=False`). The script holds it on the line from
  the chase camera (plane pos + horizontal f * CAM_OFFSET.x, + CAM_OFFSET.z) to the landing point, AIR.BSIGHT_RAISE 260 above the
  ground there (at most 60 % of the way), its +z pointing at the camera (pitch = acos(d.z/|d|), yaw = atan2) and SetModelScale(1-k) so it
  looks the size of a ground ring. Ground players below see the culled back face. Gun-sight pip unchanged.
- Unlocks: CONFIG.UNLOCKS woodsopen (15 kills / 240 s) and undergroundopen (30 kills / 480 s), whichever first; kills = enemy kills by
  anyone since round start (roundKills). tickUnlocks: effects() + Remove() on every FindEntitiesByName match, chat + toast to all.
  Map entities come back each round. User's undergroundopen = 2 prop_dynamic revet_planks_broken at the sap portals; their woods
  blockers were prop_statics in vis group woodsopen: `tools/patch_unlocks.py` turns those into prop_dynamic targetname woodsopen.
- Built from the user's vmap of 27 Oct 19:17 (mtime 1793090872963), tw25 already applied. Mock 600 s clean (both areas opened).

## tw27 (28 Oct ~16:45): bot support
- Map (`tools/patch_bots.py <user vmap> <out>`, applied onto the user's vmap of 27 Oct 20:13, mtime 1793094011927): 25 func_nav_markup
  WALKABLESEED volumes (closed toolsnavattribute box child, vis group `tw_nav`, re-run replaces them): lobby (one per team spawn),
  trench_<tg>_1/5/8/12/15/16/18/20, woods clearing (x +-1210, y 3700/4150), tunnel landings and the mine chamber. Before this only the
  lobby could get nav (seeded by the spawns), so bots deployed to the trenches stood still. Removed the 2 func_bomb_target (stray bomb
  sites in no man's land: defuse scenario, C4). The untagged second info_map_parameters (512,328,32, buying 0) is still in the map.
- Nav is built by the map compile (`-nav`, build_maps.ps1). Unverified: whether nav gen treats the woodsopen/undergroundopen
  prop_dynamics as solid (if not, the tunnels join both sides' nav) and whether the woods ladder gets a nav link. Check with `nav_edit 1`.
- Script: CONFIG.BOTS leash: a bot within 170 u (dz 160) of a still-closed area's blocker for 3 s is teleported to a fire-trench post
  (blocker positions cached in loadPoints as points.locks). `mp_give_player_c4 0` added to CVARS. Mock: bots dropped on blockers
  every 10 s must be back > 300 u away 4.5 s later (leashOk); 24 players 600 s clean, tsc clean.
- Delivery: script written straight to maps/scripts; vmap as `tw27_map_main.zip` in the addon root (67 MB vmap is over the
  30 MB direct-write limit) - user moves it to assets\tw and runs the unpack bat.

## tw28 (28 Oct ~17:40): stock first-person arms
- User: the Tripo arms (arms_gb/arms_de) looked bad in game - keep the default ones. The 4 soldier vmdls now point
  firstperson_default_gloves_arms / firstperson_sleeves at `models/tw/players/arms_stock/arms.dmx|sleeves.dmx` = the Octodad template's
  own stock agent (tm_phoenix) arms + sleeves, copied from mg_mario_party by `use_stock_arms.bat` in the addon root (the session could
  not read that addon). The bat moves the custom arms models/materials to backups. soldiers.py: no --arms = stock arms (default now).
  Both sides share the same (T agent) arms/gloves.

## tw29 (28 Oct ~18:40): bare-skin hands on our sleeves
- User: try a CS2 bare hand on the generated sleeves. `tools/bare_hands.py <arms_stock/arms.dmx> <addon>` takes the stock agent's
  glove_fullfinger hand (shape, weights, weapon fit; the template's bare forearm piece and its jointList dag dropped) and re-skins it:
  generated texture on the glove's own UVs, shading from 3D (proximity occlusion between fingers, fingertip flush, mottling) so seams
  don't show -> models/tw/players/hands_bare/arms.dmx + materials hands_bare. vmdls: arms = hands_bare, sleeves = arms_gb|arms_de
  (Tripo sleeves + their materials restored from backups). soldiers.py `--bare-hands` (with --arms for the sleeves) reproduces this.
  Written straight into the addon; arms_stock stays as the fallback (tw28).

## tw30 (28 Oct ~19:20): default T/CT gloves in our sleeves, no cuff clipping
- User: use the default CT gloves and default T gloves on the respective arms, gloves must not clip through the sleeve cuff.
- `tools/fit_gloves.py <stock arms dmx> <sleeves dmx> <out arms> <out sleeves>`: keeps the stock glove mesh untouched (bare forearm
  piece + its jointList dag dropped) and eases the SLEEVE cuff out over it: glove profile per height/direction around the forearm
  bone (max radius, max-filtered +-0.5 u / +-10 deg), sleeve vertices below the glove top pushed to profile + 0.3 u, smoothed over the
  sleeve, faded out 2 u above; seam vertices welded first (else cracks); then glove edges are ray-tested against the sleeve
  triangles and the margin grows where any cross. Shrinking the glove instead (first attempt) left jagged cuffs: the Tripo hem is
  cut diagonally, so part of the glove cuff is visible.
- T: tm_phoenix default glove (glove_fullfinger, from arms_stock) + de sleeves: 0 crossing edges (was 180). Written:
  arms_de/arms.dmx + arms_de/sleeves.dmx, tw_de_a/b vmdls point there.
- CT (20:15): ctm_sas (CS2's default CT) first-person glove = glove_hardknuckle_black, pulled from pak01_003 with cs2mapping
  `create/s2/fp_gloves.mjs` (tm_phoenix extraction matched the S2V decompile exactly: positions, UVs as-is, normals, weights) and
  written onto the template skeleton by `tools/agent_gloves.py <glove.json> <arms_stock/arms.dmx> <out>` (UV-derived tangents,
  checked against phoenix's: dot p5 0.998). fit_gloves with gb sleeves: 221 -> 0 crossing edges. arms_gb/arms.dmx + sleeves.dmx
  written, tw_gb_a/b vmdls point there. hands_bare (tw29) is now unused.

## tw31 (28 Oct ~21:20): T soldier cracks, FPS over no man's land
- "Second T model has invisible bits": tw_de_a (weights copied from a donor rig) has split vertices along every seam and the copies
  got slightly different weights, so the T->A re-pose pulled them apart (18,993 open edges vs ~100 on tw_de_b; median gap 0.02 u, up
  to ~0.4 u, worst at shoulders/back straps). `tools/weld_cracks.py <body dmx> <out> [tol]`: merges boundary vertices only (closest
  pairs first, group size capped at tol, never two corners of one triangle), averages their weights. Passes 0.5, 0.9, 1.4 -> 199 open
  edges (rest are strap edges). Written straight to models/tw/players/tw_de_a/tw_de_a_body.dmx. tw_de_b checked: closed, no flips.
  Fix at the source for next time: weld GLB vertices before the donor weight transfer in soldiers.py.
- FPS looking over no man's land: ~17M prop triangles drawn. LOD_SCALE 16 (tw22-24) put every LOD1 switch at thresholds 192-480,
  i.e. effectively never, because the generated LOD1s weren't copies of LOD0; worst: duckboard_128 x314 @ 9.5k, sandbag walls,
  revets, fences @ 19.7k, ext CC-BY props with no LODs (petrol can 28.9k, Stahlhelm 27.5k, Renault FT 54.8k).
  `tools/lod_decimate.py <addon> <out> <model dirs> --keep-lod1 wire_fence_a,wire_fence_b,wire_coil`: LOD1-4 decimated from LOD0
  (vertex clustering + quadric per cell, per material; corners keep their face's normal, UVs re-projected through the face's own UV
  map so tiled stock textures hold), cell = largest within ~1 px at the switch distance (MAX_CELL 0.5/1.6/3.2/6.5) aiming at
  35/12/4/1.5 % of LOD0; thresholds 20/60/120/240. Barbed wire keeps its generated LOD1 at 30. 35 models (report in the delivery);
  estimate from the fire trench 17M -> ~4M (assumes threshold ~ distance/15). Delivered as tw31_content_01.zip (new *_lodNd.smd +
  vmdls; old _lod1.smd files stay unused). Generator: after build_all_props, run lod_decimate on the rebuilt models (modelio still
  writes LOD_SCALE x16 single-LOD vmdls).
- Not changed yet: fog particles in NML (15 vietnam_fog_ground + 4 vietnam_fog_volume_1024 = overdraw), every prop casts shadows,
  stock poplar/maple vistas (~1100 in the main map) - next suspects if FPS is still low (`r_drawparticles 0` to test).

## tw32 (28 Oct ~22:00): fog without particles
- User: `r_drawparticles 0` fully fixed the FPS drop looking over no man's land. Always-on fog sprites were the cost: 15
  vietnam_fog_ground + 4 vietnam_fog_volume_1024 (overdraw). `tools/patch_fog.py <user vmap> <out>` removes those 19 and leans on the
  cheap fog: env_cubemap_fog start 400 -> 250, tw_vfog FogStrength 0.6 -> 0.8, NoiseStrength 0.55 -> 0.7. Kept: 6 distant
  ambient_smokestack columns, 4 wreck smoke + 3 fire smoke (always on), event effects. Built from the user's vmap of 28 Oct 21:57
  (mtime 1793186256612); tw32_map_main.zip in the addon root. make_map.py: FOG_PARTICLES = False (rng calls kept), same fog values.
- If drops remain: the 13 always-on smoke columns are next (same overdraw kind).

## tw33 (28 Oct ~23:30): flight feel ported from an earlier flight project of ours
- User: that project's flight is very pleasant; port what fits.
- Ported (script only, CONFIG.AIR.STEER / ROLL / BOUNDS / NOSE / PULLUP_* / GUN_GIMBAL / CAM_*): steerAim (nose slerps toward the
  raw eye aim, proportional GAIN 4, capped by turnRate = 62*(1150/v)^0.6 clamped 40..75 deg/s x TW's stall factor; pitch limit
  75); bank from yaw rate (gain 0.8, max 65, rate 150 deg/s); A/D = free roll phi via flightStick (120 deg/s, in 0.15 / out 0.10,
  no auto level) added on top of the bank, never changes the nose; anglesNear on the plane and propeller (no +-180 jumps; CT
  spawned at yaw 180); boundsWeight look-ahead (1.5 turn radii) blending the aim home instead of the position clamp,
  farOutside (+1500) = crash; crash trace extended by the nose (90) and startedInSolid now crashes; look-ahead PULL UP trace
  (1.5 s, every 8th tick per plane); guns converge on the crosshair (camera ray rebuilt from the follow offset + eye angles,
  clamped 3 deg around the nose), gun pip at that point; chase camera eases back 380 -> 440 with speed (sends >= 4 u, every
  2 ticks, return 0.3); WasInputJustPressed for bombs; think(): SetNextThink first, try/catch per player (logs [tw] error),
  dt guard; planeEnts() cached per tick; bomb landing every 4th tick.
- Biplane-specific changes against it: reversals flown as level turns (aim capped within 90 deg of the heading: slerp between
  nearly opposite vectors went over the top); the bounds blend is by heading + climb (a sum/slerp of opposite directions
  pointed straight up). Old BANK_YAW / BANK_BOOST / ROLL_MAX removed (banking no longer tightens the turn).
- Mock (32 players 600 s): clean, flights avg 56 s (old 37 s with the same dumb mock pilots), plane gun hits up.
- Not ported: its hit spheres with lag mercy (TW keeps prop-collision hitscan), missiles/AI, roll camera.

## Status 27 Oct (handover to a new workspace)
- Last delivery tw24 (LODs). Out-of-repo state lived in the old container's out/ (generated vmaps, addon build) and is gone: restage the
  user's current vmap from the PC before any map work, rebuild the addon outputs from tools/ as needed, and prefer tools/patch_vmap.py
  for small map changes (a full make_map.py run reshuffles random dressing once user edits exist).
- Open: radar alignment (check `!pos` vs the dot), mortar crew death on firing (console `[tw] blocked ...`), per-section rng in make_map.

## Next
- Wait for the user's in-game feedback (flight angles/roll sign, skybox, vertex paint, stock materials on props).
- Done 03:12: shelter candles + baked warm light, wreck/crater smoke, distant smoke columns, damaged-plane smoke (HP <= 45).
- Polish ideas: telephone wire on posts, periscopes, more varied revetments (wattle/hurdle),
  bomb/shell craters decals, smoke columns from wrecks, distant flashes on the horizon at night-ish skies, plane damage smoke.
2. Fill the 3D skybox (distant terrain ring, tree lines beyond the map edge) + skybox_reference in the main map.
3. Script: weapons per team (above), arcade biplane flight.
4. More detail pass; verify (check_mesh, previews, mock, tsc); zip + bat to `C:\source1\cs2port\assets\tw\`; update project doc.

## tw34 (29 Oct ~11:45): lightmap bake out of memory, packing creep
- User: build fails with OUT OF MEMORY (new), and packing needs ever higher lightmapMaxResolution (2048 -> 4096). Log: "Charting 36643
  unique meshes", "Packing 5603771 UV charts", vrad3 `FATAL ERROR: OUT OF MEMORY ... 2147483648` at "Welding seams".
- Cause: the baker charts every LOD x material of every bakelighting-1 instance (36643 ~ 33.8k LOD draws + world), and each
  disconnected piece is a chart. tw31's decimated LODs wrote per-face corners (re-projected UVs, corner normals), so every triangle was
  its own chart: estimated charts 0.62M before tw31 -> 3.9M after (e.g. sandbag_wall_128 LODs 188 -> 2883 charts per instance).
- `tools/lod_decimate.py`: corners shared per cluster and LOD0 chart (area-weighted mean UV and normal; LOD0 seams kept, UV stretch
  unchanged vs tw31). `--lightmapped-from <vmap>`: lightmapped props keep the two LODs that draw fewest triangles (best_pair, bands
  weighted by threshold^2); probe-lit props keep all. Run: `lod_decimate.py <addon> <out> <the 35 model dirs> --keep-lod1
  wire_fence_a,wire_fence_b,wire_coil --lightmapped-from <user vmap>`.
- `tools/patch_lightmap.py`: 18 wire props the user's map had at bakelighting 1 (wire_fence_b 8, wire_fence_a 1, wire_coil 9,
  ~2k charts each) -> 0.
- Estimate 3.9M -> 0.82M charts (pre-tw31 0.62M). Remaining big LOD0 chart counts come from generator UV islands (revet_iron_128 550,
  sandbag_wall_128 188, duckboard_128 162 per instance; position-only weld gives 25/47/27) and the ext vehicles (Renault FT 12.8k).
- Delivered tw34_content_01.zip (115 files: new *_lodNd.smd + vmdls) + tw34_map_main.zip (from the user's 29 Oct vmap). First rebuild still
  packed 5603771 charts: the zips had not been applied. The 115 model files were then written straight into the addon; the vmap (wire
  props) still needs tw34_map_main.zip via the bat.
- tw32_map_main.zip was never applied (applied list ends at tw31; the user kept editing the pre-tw32 vmap), so tw34_map_main.zip
  was rebuilt from the user's 29 Oct vmap with patch_fog.py (19 fog particles out, cubemap fog start 250) + patch_lightmap.py and
  written straight to assets\tw. tw32_map_main.zip is superseded. build_maps.ps1 bakes at -lightmapMaxResolution 1024: build this
  map in Hammer (2048) until the chart count is known.
- tw34 build result (user, 29 Oct 12:40, Hammer, 2048): OK in 19 min. Charting 36643 -> 24754 unique meshes, packing 5,603,771 ->
  1,373,935 charts (-75%), 2048 x 2048 baked (packer scale 0.049 vs 0.105 at 4096 before), lightmapping 381 -> 255 s, no OOM.
  Nav 44160 areas; "Unconnected ladder #1/#2 bottom" at the woods ladders (+-1716, 2904, -72) - bots won't use them yet.

## tw35 (29 Oct ~12:55): bots off by default
- User: FPS 200 with a drop to ~71 every ~0.5 s on a local listen server; `bot_kick` fixed it (mock profile of the script: no
  periodic load). `CONFIG.BOTS_ON false` (default): OnActivate runs `bot_quota 0` + `bot_kick`. Set true to keep the server's
  bot_quota. Bot support (nav seeds, leash) stays in place. Script only - written to maps\scripts.
