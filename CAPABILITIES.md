# What this toolkit can do

A plain-language list of everything skink52 and Claude (an AI agent) can do for Counter-Strike 2 maps with the tools and methods in this repo and the
project repos it links (Hellmatch, Space Racer, mg_trenchwarfare, Puppet Brawl). Lines marked *(by hand)* are done by Claude per map rather than by a tool;
lines marked *(project repos)* use tools that live in one of those projects, with the method written up here.
No coding knowledge needed to read it. Each line links to the detailed write-up for whoever does the work.

**How it works in practice:** everything runs on your Windows PC. Claude Code works in the mapping folder next to Hammer and CS2 and runs the tools,
Valve's importer and the compiler itself; you test in game and say what's wrong. (The older way still works: Claude in the cloud, reading and writing
your map folders through the Claude desktop app and handing you batch files to double-click for importing and compiling.)

**How sure each line is:** "tested" in this repo's write-ups can mean anything from a unit test to a playtest. The exact words and what they
mean are in [docs/reference/compatibility.md](docs/reference/compatibility.md); a simulated test or a clean compile is never proof that something works in game.

---

## Getting set up

- Find your CS2 install (on any drive, through Steam's own list) and keep every folder the tools need in one settings file, asking you
  about each one (`python cs2mapping.py init`; [setup](docs/porting/setup.md#paths-without-editing-files)).
- Install the Python packages for what you want to do (porting, creation, models) in one double-click, kept apart from the rest of the PC (`setup.bat`).
- Start your own map with a script in one command: a project folder with a small working script, its checks, the licence files and step-by-step instructions for the map in Hammer (`python cs2mapping.py new-project <name>`; [QUICKSTART.md](QUICKSTART.md)).
- Work with any AI assistant, not only Claude: Cursor, GitHub Copilot, Gemini and Codex are pointed at the same house rules, and there are [ready-to-paste prompts](docs/reference/ai-workflow.md#prompt-cookbook) for the common jobs.
- Keep the copy of the tools that actually runs on the PC in step with the shared copy in one command: it shows what's different, keeps edits made on the PC and files meant to differ, and copies the rest (`python cs2mapping.py sync-pc`).
- Check the PC and, for anything missing, say where to download it and which folder it goes in (`python cs2mapping.py doctor`).

## Porting CS:GO maps to CS2

**Before starting**
- Check whether a CS2 port of the map already exists (our list, the Steam Workshop, GameBanana) and tell you before doing anything.
- Name the CS2 addon cleanly (strips `_v2`, `_final`, `_fix` and similar).
- Keep a running list of which maps are ported, in progress, or ported by someone else.

**Getting the map into CS2**
- Decompile the CS:GO map file (BSP) with its packed-in textures, models and sounds.
- Fix the decompiled map so Valve's importer accepts it, without opening CS:GO's Hammer.
- Run the import and the leftover model/material conversion unattended from one double-click, and even chain it straight into the build while you're away. Models that freeze the importer are stopped and skipped instead of hanging the run, and the report says where each missing file was used and where a file with the same name exists.

- Port whole maps with nobody watching: give it BSPs on your PC and come back to built addons plus one list of what's left for an agent or a playtest, with a live progress window and stuck steps stopped automatically ([autoport](autoport/README.md)).

**Automatic fixes after import** ([details](docs/porting/pipeline.md))
- Put back map logic (outputs) the importer silently drops.
- Stop moving walls and trains trapping players: the script moves them and pushes or blocks players itself, the way CS:GO did (played and working on a hole-in-the-wall game; trains that go back and forth, loop or turn corners are built and simulated, not yet played; for ledges and platforms players climb on, the trains can stay solid and only the face moving towards a player is handled, tested in game on a test map; [how to do it on your own map](docs/porting/scripted-movers.md)).
- Merge the importer's separate prefab pieces back into one map.
- Replace things CS2 no longer has, with scripts that behave like the original:
  push triggers (CS:GO-style speed), low-gravity zones, player speed changers, scoreboard points, server commands, weapon givers (with the right slots),
  toggling walls, hallucination props, breakable glass, multiplayer physics boxes, round-ending entities (a team wins or a draw), weapon strippers,
  player colour tints, and "global state" switches that remember things between rounds (a mini-game picker's cooldowns).
- Display props showing CS:GO weapon models swapped for CS2's own weapon models.
- Controls that take over the player's movement keys ("game_ui": steering a boat, aiming a cannon) rebuilt in script with the same outputs *(follow-up step)*.
- Screen overlays rebuilt as on-screen HUD overlays *(by hand per map, e.g. Mario Party)*.
- Lasers and beams (which CS2 can't create) redrawn as glowing beams in the right colour; lasers that did damage get a damage zone along them (a separate step right after the automatic fixes).
- Missing skies rebuilt from the original six sky pictures; sky brushes the importer dropped rebuilt as sky shells.
- Old 3D skyboxes (the miniature scenery CS:GO drew in the distance) moved into their own CS2 skybox map and linked back in *(follow-up step)*; the map's water
  faded into the skybox's water so the sea has no visible edge *(follow-up step)*.
- Cannons that fire physics balls made to fire again.
- Breakable props given back the pieces they break into (and the materials imported models were missing).
- Vents behind breakable grates given their own light; props the old engine drew solid but CS2 draws see-through fixed.
- Valve's own compiled materials turned back into editable ones, so a stock material can be copied and tuned (now every KV3 version, not only the newest: unit tested on made-up v4/v5 files; stock files were read in an offline check, not a test).
- Missing textures rebuilt from CS:GO's own files, water swapped for CS2 water, anything unrecoverable swapped for the closest CS2 texture and flagged.
- CS2 textures that Valve shipped broken (they show the pink error texture) replaced with the map's original CS:GO version.
- Ported textures given the surface values of their closest CS2 equivalent (how rough or metallic they are), plus their CS:GO shine and bump maps back, so CS2's lighting treats them as CS:GO did instead of giving everything the same satin sheen.
- Ported surfaces keep what they're made of, so a metal floor sounds like metal underfoot, sparks like metal when shot and lets bullets through like metal. Their fine detail textures (the grain on brick and concrete) are kept too.
- Transparent textures (fences, glass, decals) that came through solid made transparent again; glowing/additive and double-sided textures restored.
- Decals and overlays: correct size, position and orientation on the wall, with transparent backgrounds.
- Older ports: missing CS:GO decal materials rebuilt from CS:GO's own files into the addon (new files only, the map untouched), and damaging lasers, spotlight beams and dust motes can be added to older ports, including those whose decompiled map is gone (read from the original BSP) *(unit tested; dry runs on copies of the ports, not yet applied or compiled)*.
- Texture alignment and scale on brushes repaired where the importer got it wrong.
- Displacements (terrain) the importer dropped rebuilt from the original map; new ports also get the terrain details the decompiler leaves out filled in before the import, so the importer should keep the terrain itself *(not yet tried with the importer)*.
- Props that cast no shadow in CS:GO made shadowless again (the importer gives them sun shadows) *(optional step, not yet checked in game)*.
- Lighting so players and weapons aren't black: the right number of lights switched to Stationary per room; for dark indoor maps a follow-up daylight step
  adds sunlight and light probe volumes so props and players match the world; breakables and brush walls that don't move are checked to sit fully
  inside a light probe volume, and volumes are added where they don't.
- Door sounds, ambient sounds and looping sounds converted to CS2 sound events, including stock CS:GO sounds; sound files in formats CS2 can't play re-encoded. Doors that had no sound of their own get CS:GO's default door sound.
- Named CS:GO sounds ("sound scripts", e.g. a grate clang used by a button) recreated under the same names so they play again.
- Map ambience ("soundscapes": wind loops plus birds or creaks at random times and places) rebuilt the way Valve converts its own maps, one CS2 sound event per loop and per random sound under a parent, instead of one event that picks a single file *(tested on copies, not in game)*.
- Every light rebuilt from the original map: real colours, brightness, spotlight cones and aim, flickering and switchable lights, plus lights under water so it isn't pitch black.
- Steam jets and heat-shimmer effects (gone in CS2) rebuilt as particle effects that switch on and off the same way.
- Checking a map without opening Hammer: against CS2's own entity definitions, for spawn, light and probe problems, and for floating or buried props; then loading the built map in the running game and reading its errors and script output (learned from cs2-map-mcp).
- Finding where players can get out of a map or walk off its edge into nothing, with a picture from above; how many triangles a map draws, which models cost the most and what nobody ever sees; a quick picture of a map from above and from its corners without compiling it; and cutting one area out as a small map to compile and look at quickly (learned from cs2-map-mcp; *checked on our maps offline, not yet acted on in game*).
- Built-in CS:GO particle effects (embers, burning engines, splashes, sparks, confetti) pointed at CS2's own copies so they play again.
- Fires that burn and hurt again (CS2's own fire effect, switched and burnt out like the original) and sparks that spark again.
- Huge floors cut into tiles so they light evenly; water given one lighting volume so its reflection doesn't show squares.
- Lighting and look taken from the original map's compiled file *(opt-in, not yet checked in game)*: glowing light panels glow and light the room again, light brightness matched to how CS:GO lit each room, maps that had no baked light stay fully bright, colour-correction filters and tinted underwater views come across.
- Blend terrain (two textures painted across the ground) keeps its painting when the ground has to be rebuilt.
- Smoke stacks, floating dust, embers and sprite trails come back as particles; entity names that look like numbers (`000`) keep their exact text so the logic using them works.
- Bhop and surf maps made for Momentum Mod keep their special triggers (teleports that keep speed, speed gates, slides, push pads) *(simulated only)*.
- Lights that maps switch or flicker work the CS2 way, teleports keep their "use landmark angles" setting, looping sounds stop when the map stops them, animated props play their animation, and player-only clips stop only players *(tested on copies, not in game)*.
- Scrolling textures (moving water, conveyor-style ground) move again, AddOutput tricks that CS2 rejects are rewritten into inputs it accepts, sleeping physics objects wake when their trigger turns on, and props stay attached to the same parent as in CS:GO *(tested on copies, not in game)*.
- New ports: physics boxes get their CS:GO weight and spawn points floating in the air are put on the floor (already-published ports are left as they are). Optional: an in-game debug console (find, watch, follow outputs) can be added for testing *(tested on copies, not in game)*.
- Paper-thin boost pads and spawns sunk into the floor are reported, and fixed on request.
- Blend terrain rebuilt with both textures, so painted grass / rock edges show; spotlight beams (including CS:GO's rotating ones) rebuilt as glowing cones; statues of CS:GO agents, hostages and chickens switched to CS2's own models *(on request)*.
- A minimap drawn from where bots and players can actually walk (the compiled map's nav mesh), as an option beside the floor-based one; tighter on maps with big unreachable scenery.
- Give a ported map the walkable seeds its bot nav mesh needs (the importer writes none, so bots stand still): one seed on the floor under each group of spawns; it reports first and only writes when asked (`tools/navseed.py`, stage D pass `navseed`; *unit tested; not yet compiled into a port's nav or checked with bots in game*).
- Check a built map's bot nav mesh: separate islands, one-way drops and pits with no way out, jumps, ladders that lead nowhere, and whether every spawn, bomb site, buy zone and rescue zone sits on the main walkable area; the map build can run it straight after compiling and warns when the nav is very small (`tools/navcheck.py`, `rcompile.py map --navcheck`; *unit tested, and read on the stock maps; bot behaviour not checked in game*).
- Run that nav check, the map sanity check or the compiled-output check over every built map on the PC in one go and get one table (`tools/sweep.py navcheck`; *unit tested; run once on the PC, read-only*).
- Importer leftovers cleaned up: sea floors under water put back, trigger volumes spread over several pieces split so they work, decorative brushes merged into the world for even lighting, stray copies of moving parts in the middle of the map found.
- Physics props (crates, balls) pushed by players according to how heavy they are *(optional step)*.
- Material names the importer mangled (spaces in folder names) pointed back at the real files.
- Glows attached to moving objects (e.g. thrown grenades) made to follow them again.
- Visibility hints placed for fast compiles, and huge sky shells taken out of the visibility calculation.
- A minimap (radar) drawn from the map's own floors with their real textures, plus the props from their original models, up to 2048 px. Stacked maps can get a second, lower-level image with the split height found automatically, plus bomb-site markers *(unit tested; whether CS2 switches the images on an addon map is untested)*.
- Loading-screen credit to the original author ("original map by … / Ported to CS2 by skink52") and loading-screen pictures *(by hand, from the Workshop images you save on the PC)*.
- Round settings (no freeze time, long rounds, a knife on spawn for one-team maps).
- A report of everything that still needs a human look.
- A list of what is still open across all the ports and which existing fix would close each item (for example damaging lasers that
  no longer hurt, missing spotlight beams, dust, decals), with the exact commands per map for a person to review and run, and the
  README lines a later fix already made out of date (`tools/openissues.py`; it only reads and prints) *(unit tested, 20 Dec 2026)*.

A ported map is mostly there, not finished: it still needs a person to load it and check lighting, materials, skyboxes, collisions and
map logic before it goes on the Workshop. Multi-game and scripted maps need the most.

**Building and checking**
- Compile maps from the command line one at a time, compiling textures/models/sounds/scripts first and copying the result into the game folder safely.
- Read the build logs and fix compile errors.
- Say which lights lost their baked shadows in a build because too many overlap, with their positions (`tools/rcompile.py analyze`; *unit tested, and read from 120 real build logs*).
- Draw a map from above with the height of every crate, wall and other piece of cover written on it (`create/check_play.py --map out.png --heights`; *unit tested, tried on two real maps*).
- Check a built map against its Hammer file without the game: no lost map logic, no missing models or materials, sound names that exist, and whether cubemaps were baked (`tools/compiledcheck.py`; it reads the compiled files back, it does not show how the map plays). Unattended ports (autoport) run it and the nav check after every build, and hold a map that lost map logic or references; the nav results are notes only (*unit tested; not yet run in a real autoport build*).
- Point out port problems before the build, without changing anything: two bomb sites that both count as A, a bomb site with no
  "BombsiteA/B" place round it, filters that name nothing, grenades with no item number, use outputs that may now aim at the wrong
  entity, removed `.vts` scripts, crushers that may kill players when teammates don't collide, and how many CS:GO detail props
  (grass sprites) the source map had (`tools/mapsanity.py`, `tools/mapcheck.py`, `python tools/csgocompat.py <map.vmap> --json`).
  The checks are unit tested; what each problem does in game is Untested *(20 Dec 2026)*.
- Preview the map as pictures (top-down and from each corner) without opening Hammer.
- Test the map's scripts against a stand-in for CS2 before you load the map.
- Find out when Valve has changed the scripting API, by comparing the repo's copy of Valve's script typings with the one in your CS2 install (`python create/test/dts_check.py`).
- Keep a record of every port: what was fixed, what's still open, the Workshop link.

---

## Creating new CS2 addons

**Whole games inside one map, no server plugins** ([guide](docs/creation/guide.md))
- Script-driven minigames where the map itself runs the game: deathmatch arenas, racing, fighting, grid bomb arenas, platform/KZ courses with monsters,
  team battles with mortars and aircraft.
- A drop-in game mode for any existing map: Trouble in Terrorist Town (hidden traitors, carryable bodies to search, a shop, karma, its own Tab scoreboard
  and a panel that hides the killfeed) added to a map with one script and a few entities ([cs2mapTTT](https://github.com/skink52/cs2mapping/tree/main/projects/cs2mapTTT)).
- Several arenas in one map for big servers (e.g. 4 × 16 players), with automatic arena sizing, modes that change each round, spectating, AFK handling,
  bots, chat commands, and round results.
- Real CS2 kills and scores from script, so server ranking plugins count them; podium/kill-share systems for games without shooting.
- Custom cameras (chase cams, fixed fight cameras), players driving vehicles or characters instead of walking.
- Physics games the CS:GO way: pushable props and balls hit by bullets and knives, low-gravity balls, chasing enemies that slide along walls,
  thrown-grenade tracking, vehicles steered with the movement keys.
- Balance and bug testing by simulating thousands of rounds before you ever load the map *(project repos: each game's own simulator; the shared test engine is in this repo)*.

**Maps built by the tools**
- Write a whole map (rooms, terrain, trenches, tracks, lobbies, spawns, lights, sky shells, visibility hints, all the entities the script needs) straight into your
- Terrain from pictures: a greyscale height picture becomes ground, and the ground can be weathered the way rain does it (stream gullies, scree, terraces, rock breaking through on steep slopes) while flags, bases, roads and water stay exactly as designed; the same pass gives pictures of where rock, mud and grass go and where trees and undergrowth grow, plus before / after relief pictures to judge it by. Facade photos can be straightened and measured (floors, windows, colours), and a photo can be laid beside a game screenshot. *(unit tested; not yet compiled into a map)*
  Hammer map, keeping your own edits; or apply small changes to your latest save without regenerating anything else.
- Merge a regenerated map with your Hammer edits object by object: what you changed in Hammer stays, what the generator changed comes in, and anything both changed is shown as a conflict before anything is written ([vmapmerge](docs/creation/vmapmerge.md)). *(unit tested on test maps; a merged map not yet opened in Hammer)*
- Regenerating keeps every Hammer edit to a generated object, not just moves: a changed key or output, a texture alignment, a vertex pulled in, objects you grouped, and objects you deleted stay deleted (each generated object carries a fixed ID). Removed objects are also taken out of Hammer's visibility and selection lists. *(unit tested on synthetic edits; not yet Hammer verified)*
- 3D skyboxes (distant terrain and forests), several different skies in one map, lightmap resolution and light probe setup.
- Check every generated mesh for errors and render previews before you open it; the check exits non-zero on a broken mesh (the example build script stops there) and can write a JSON report *(unit tested, 19 Dec 2026)*.
- Custom texture layouts on generated meshes are stored the way Hammer describes them (texture direction, scale and offset per face, worked out from the layout), and texture sizes are read from the real textures instead of assumed *(unit tested; not yet checked in Hammer)*.
- Game-mode entity setups: bomb sites A and B marked correctly (site B used to default to A), bomb-reset zones, an opt-in layout of 16 spawns a team in two priority tiers (the first 5 used first) with warnings when spawns are closer than CS2's advised 128 units to each other or a wall, four hostages, and deathmatch / arms race spawns spread evenly through the rooms ([spawns](docs/creation/guide.md#spawns)). *(unit tested, 20 Dec 2026; not yet seen in game)*
- Check generated rooms, doors, stairs and slopes against the player's size: stairs players have to jump, ramps they slide down, doors they only get through crouching, ceilings too low; and add player clip over generated stairs (a smooth ramp) and low railings (so nobody stands on them), plus cover blocks at the standard full / head-glitch / low heights ([create/README.md](create/README.md#maps-vmap)). *(unit tested; not checked in game)*
- Find where T and CT first see each other when both run out of spawn at once, and who gets where first: a timing map of the layout with the first-contact lines drawn on it, using one shared set of movement and weapon-speed numbers across the tools ([competitive analysis](docs/creation/competitive-analysis.md)). *(simulated, not playtested)*
- Check a competitive layout's balance before anyone plays it: how much ground each team holds safely, where the line of scrimmage falls, how long each team takes to reach each bomb site and get back (one-way drop-in sites flagged), and how the layout's rooms connect (loops, choke rooms, dead ends, routes to each site, mirror symmetry) ([competitive analysis](docs/creation/competitive-analysis.md#territory-and-line-of-scrimmage)). *(simulated, not playtested; the timing targets are a community rule of thumb, not measurements)*
- Check a generated map for what players and bots will trip over: guns that look into a wall, steps that need a jump, slots and clips that lead bots astray, places nobody can leave; and prove that a changed generator still writes the same map. *(simulated on one generated map, not confirmed in game)*

**Models** ([details](docs/creation/models.md))
- Convert downloaded 3D models (GLB/glTF, e.g. from Sketchfab) into CS2 props with materials, collision and credits.
- Generate original props from scratch with realistic baked textures (wood, rust, cloth, mud, paint), detail levels and collision, or with CS2's own textures.
- Low-poly creatures, voxel characters and objects built from 2D sprites, animated textures (voxel builder in the toolkit; creatures *(project repos)*).
- Turn old CS:GO custom player models (e.g. Octodad) into working CS2 player models with proper animations, hitboxes, ragdolls and first-person arms.
- Download Garry's Mod workshop player models and convert them in a batch into CS2 player models (CS2 animations, hitboxes, ragdoll), with preview pictures and a report per model.
- Find new Garry's Mod player models on the Workshop that haven't been looked at yet, and test converted models on a server with bots wearing them (hits by body part).
- Convert Garry's Mod Workshop hats, glasses and masks into CS2 hats a server can put on any player (stock agents or converted models): they follow the head through every animation, sit right on each model's head, and are hidden in the wearer's own first-person view. Placement comes from the items' Pointshop data or is fitted automatically, with a preview picture of each on a CS2 head.
- Animated characters driven by script, with hand-keyed and motion-capture animation retargeted onto the CS2 skeleton (toolkit: mocap retarget, joint checks, rig model writer; game-specific animation *(project repos)*).
- Read and preview CS2's built-in textures and models to reuse them.
- SmartProps (Hammer's procedural fences, pipes, railings, scatters): a checker that finds the mistakes that make one place nothing, plus authoring notes.
- Collision fitted to the drawn mesh, with a check for invisible walls and walk-through; far detail levels for plants that are kept only when a picture test cannot see the switch. *(unit tested, not seen in game)*

**Weapons** ([details](docs/creation/custom-weapons.md))
- New weapons without plugins by replacing a stock weapon's entry: new model, magazine size, spare ammo, zoom, scope.
- Rig a weapon model (FBX/GLB) onto a stock weapon's skeleton so the bolt, trigger and magazine animate; build period scopes; weathered textures.
- Give different weapons per team from script.

**HUD and screens** ([details](docs/creation/hud.md))
- Custom on-screen HUDs: health bars, scores, timers, minimaps with your position, menus with clickable buttons, messages per player, pixel-font or retro styles
  (pixel-font and retro-look generators in the toolkit).
- Full-screen overlays (the CS2 replacement for CS:GO screen overlays).
- Loading-screen slideshows, map icons, minimaps (radar), Workshop preview images, and alignment checks.
- Layout checking at widescreen, ultrawide and 4:3 against where CS2 draws its own HUD, before testing in game.

**Sound and music** ([details](docs/creation/sound.md))
- Sound events (3D sounds with range, looping sounds, music heard everywhere).
- Original synthesised sound effects and music (chiptune and synth generators in the toolkit; Hellmatch's metal soundtrack *(project repos)*), so there's nothing to licence.
- Adding a game's sound events to the addon's sound file without disturbing the ones already there, safe to re-run.

**Publishing** ([details](docs/creation/workshop.md))
- Workshop images; trailers and GIFs with original music *(project repos)*.
- Keeping an addon safe to publish: no copyrighted names, art or ripped models; credits and licences in place.
- Splitting one map into its own clean release addon with upload steps, and warning about files the Workshop upload would leave out (only the folders CS2's own settings list get packed) plus a check for missing materials before upload *(the folder list is read from the install; what the upload does is untested)*.

**Keeping the projects in step** ([details](create/README.md#keeping-the-projects-in-step))
- A fix to a shared tool reaches every game that uses it: one master copy here, checked and copied out to each game's repo, and a warning when a game's own version of a tool changes and the shared one hasn't caught up.

---

## Reference for anyone

- **Find any page:** [docs/INDEX.md](docs/INDEX.md) lists the known issues and fixes, the picture galleries (player models, hats), the script notes, porting and map generation on one page.
- [What breaks in CS2 and how it was fixed](docs/reference/cs2-gotchas.md) — a long list of real problems from these projects. Start from what you saw in its [By symptom](docs/reference/cs2-gotchas.md#by-symptom) table (doors stay shut, bots stand still, map too dark, a sound missing...), or type `python cs2mapping.py gotcha doors stay shut` and it prints the rows that fit best.
- [Scripting notes](docs/reference/cs_script-notes.md) — how map logic is done in CS2's JavaScript.
- [Working with Claude](docs/reference/ai-workflow.md) — how the work is split, the house rules, and the practical limits.
- [What CS:GO had that CS2's game files no longer name](docs/reference/engine-diff-csgo-cs2.md) — entity classes, inputs and settings compared straight from both games' program files, checked against Hammer's entity list (a text scan: it shows what the files name, not what works).
- Read CS2's compiled files (models, materials, particles, sound events, anim graphs, ...) straight from the game's or an addon's packs, in Python or Node, and turn them into readable text *(unit tested on made-up files; reading stock files is an offline check, not a test)*: [create/README.md](create/README.md#compiled-cs2-files-s2).
- Check CS2's official update notes against this repo: map, scripting, Workshop and misc lines that name a setting, launch option,
  entity or script call the repo never mentions, as a reading list for the next research round (`tools/valvenotes.py`; reads Steam's
  public news feed, changes nothing) *(unit tested on a made-up sample, 20 Dec 2026)*.
- [Outside tools](docs/reference/external-tools.md) — the non-Valve and Valve tools used alongside this repo, and their traps.

## Keeping your work safe

- Compressed, checked backups of a map before it is changed, kept in tiers (recent, hourly, daily, weekly) with pinned copies kept for ever, and a restore that can itself be undone ([file-safety.md](docs/reference/file-safety.md)).
- A preview of what copying a cleaned map back into your addon would create and overwrite, before anything changes; every overwritten file backed up first; and a rollback that puts it all back but leaves anything you edited since.
- A deploy into your addon keeps the map you saved in Hammer unless you force it (it is replaced only when it is still the recorded map the changes were made from, after a backup) and stops while Hammer or a compile has the addon open *(unit tested, 20 Dec 2026)*.
- Automatic checks on every change to this repo, with no game needed: the tools' own tests, every ported map's script in a simulated engine, links and licence statements ([compatibility.md](docs/reference/compatibility.md#what-ci-covers)).

## What it can't do

- Play-test for you, or run Valve's tools from the cloud: on the PC Claude Code runs the importer and compiler itself; on the cloud route you double-click the import/build batch files. Either way you play-test.
- Move parts of CS2's own HUD (it can only be hidden all at once), read number keys from script, or change the camera's near clipping.
- Guarantee anything untested in game: every write-up marks what was confirmed in CS2 and what wasn't.
