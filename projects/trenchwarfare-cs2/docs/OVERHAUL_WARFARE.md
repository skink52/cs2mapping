# mg_trenchwarfare overhaul: plan (phase 1)

AI-generated (Claude) for skink52, 22 Dec 2026. **Nothing in the map has changed yet.** Everything below comes from the map files, copies of them and computed
pictures, not from CS2, unless it says so.

Working files, reports (`reports/`, newest: `*_r3.md`) and all pictures named here are in `out/ov_warfare/` on skink52's PC, not in git. Words used below: the
**guard** is the script that refuses any map change not announced beforehand; **simulated** means the map script ran in a stand-in for CS2; **M** is million
triangles.

## In short

| # | Wish | Answer | State |
|---|---|---|---|
| 1 | No more grey across no man's land | thin the distance fog, put the mist into the low ground instead | patch and script ready, simulated |
| 2 | Trench line runs on to the horizon | south end of both lines, over the galleries to the map edge and on through the skybox. Scenery | patch ready, passes the guard |
| 3 | Soldiers that work like the library's player models | replace the four `tw_` soldiers with Battlefield 1 soldiers, converted the library's way | 9 of 20 converted: 8 British, 1 German |
| 4 | Visual upgrades | first batch: brown mud, timber briefing room, far fewer things vanishing. Second batch: no 1918 tanks | first batch ready as a patch, second not built |
| 5 | Shop | looks bought with server credits; `!uniform` goes | written on a copy, faults being fixed |

## 1. The greying

**Cause (measured).** Two fogs lie on top of each other. The mist `tw_mist` thickens with distance up to 62 %, and the sky-coloured `env_cubemap_fog` adds more. At
night they cover 45 % of what stands in the enemy trench 3,282 u away. The mist is also far brighter than moonlit mud, so dark things turn grey. About 73 % of the
grey comes from `tw_mist`. The post-processing seems to add none (its file was not read to the end).

**Fix, in two steps.** One script serves both; it recognises the map build by the name of the fog entity. Step 1 can go in alone, before everything else.

| Colour / most / from-to distance | Step 1: script only | Step 2: with the map build (full mist at / no mist above height, curve) |
|---|---|---|
| Night | 48 54 64 / .22 / 900-7000 | 66 73 88 / .52 / 200-950 (-24 / 34, 1.5) |
| Dawn, start | 88 92 98 / .45 / 150-4200 | 98 101 106 / .80 / 100-1100 (-20 / 60, 2.0) |
| Dawn, end | 60 65 74 / .20 / 900-7000 | 74 80 92 / .48 / 200-1000 (-24 / 34, 1.5) |
| Dusk, start (ends as night) | 68 60 55 / .20 / 900-7000 | 84 79 78 / .50 / 200-1000 (-24 / 34, 1.5) |
| Sky haze (`env_cubemap_fog`) | off | 6000-22000, exponent 1.2, most .45: only the far backdrop |

How far an enemy on the fire step stands out through the scope (no fog = 100 %), and how much of the normal view shows mist (computed):

| | Now | Step 1 | Step 2 |
|---|---|---|---|
| Night | 36 % / 28 % | 89 % / 1 % | 95 % / 5 % |
| Dawn, start | 4 % / 78 % | 43 % / 26 % | 74 % / 24 % |
| Dusk, start | 47 % / 26 % | 89 % / 1 % | 94 % / 6 % |

Step 1 should remove most of the grey at night and dusk, less at dawn, and leaves almost no mist. Step 2 is the goal: mist in the shell holes, clear above. Without a
scope an enemy across the field is only 13 to 14 pixels tall, so the clearer view mainly helps scoped players.

**What step 2 costs**
- **Briefing room.** It lies below the mist, so it would fill with it (49 % at 900 u at night, 10 % today). The fix: fog-free copies of the room's materials. They
  need a lighting build, so step 2 ships with batch 1 of section 4. Not proven: if CS2 ignores the furniture's "room" skin, the furniture stays misty. Soldiers keep
  the fog, so far men in the room look pale.
- **Galleries.** Haze over the long straights rises from 17 to 38 % on average at night, 9 to 36 % at dusk, for both sides alike. At night a lit man at 800 u stands
  out half as much as today, and an unlit man past about 1,200 u disappears. Under about 400 u little changes. If that is too blind, stay on step 1.
- **Men lying in shell holes** more than about 500 u away are partly veiled. Standing men are not.
- **Things that vanish at 2,600 to 3,200 u** (wire, grass, crates, bushes) were hidden by the grey and will show. Batch 1 removes most of those limits, not all.

**Try step 1 in game now**, no build needed. Local game, `sv_cheats 1`, in a night round (the console says `[tw] weather: night`). A map restart undoes it:
```
ent_fire env_cubemap_fog Disable
ent_fire tw_mist SetFogColor "48 54 64"
ent_fire tw_mist SetFogMaxOpacity 0.22
ent_fire tw_mist SetFogStartDistance 900
ent_fire tw_mist SetFogEndDistance 7000
```
The first line names a class, not an entity; that this works is assumed. If the far view keeps a sky-coloured haze, that line did nothing.

`env_player_visibility` (Valve's switch that brightens distant players): not now. It works only on models with the `csgo_character` shader, so it is fair only once
every soldier has it.

Pictures: `fog/r2/img/step_night.jpg`, `wide_step_dawn_start.jpg`, `fog/r3/room_banner.jpg`.

## 2. The trench runs on

**What is there now.** At the north end the trench stops at a blunt wall with the wood of the woods fight behind it. At the south end it stops at a blunt wall (y
-996) above the galleries, with nothing beyond.

**Proposal.**
- **South:** both lines go on from y -996 over the galleries to the map edge at y -6,144, and from there through the skybox to y -30,720. Bays, fire steps, sandbags,
  telegraph lines and a shelled corridor, then a far rise where the line shows on the slope: clearly from the British side, weakly from the German side without a
  scope. Scenery only: a sandbag block closes the trench where play ends today. 572 generated props go, most of them trees of the southern wood, and 356 come in.
- **North:** the wood stays. It is the end of the line. Optional: a thinning trail of bags, planks and a felled log from the last ladder to the wood.
- **No man's land:** same width. With the new fog the far trench is equally clear at every width. Shorter still means bigger targets and quicker crossings, at a
  price. 10 % less (2,954 u): a standing man at the far line is 17.6 pixels tall instead of 15.8, 11 % less ground, 51 props cut (15 of them cover). 20 % less (2,626
  u): 19.7 pixels, 23 % less ground, 113 props cut (28 cover). Either way up to 69 of your recorded Hammer edits must be redone.

| Effect of the extension | Measured on a copy, or computed |
|---|---|
| Walkable area | unchanged: a simulated walk reaches the same places as today. Climbing and boosting not tried |
| Earth over the galleries | 95 u or more under the new trench. Elsewhere 80.5 u at the thinnest (80.3 today) |
| skink52's objects | all 174 (149 entities, 25 meshes) unchanged |
| Triangles, last British bay looking south | props only: 1.74 M to 1.13 M. The worst direction rises once batch 1 is in, see section 4 |
| Bots | the build plans its own no-walk boxes. Bots on the finished map: not tested |

With today's fog the far rise disappears at night. Step 2 shows it; with step 1 it was not checked.

**How it goes in.** A new build step `5x_extend` after `5s_smooth` and before `6_sounds`, one patch of the skybox map, and two changed deploy checks (section 6).

Pictures: `layout/r2/plan_topdown.png` (from above, now and proposed), `layout/r3/south_view.png`, `block_before_after.png`, `north_end.png`, `plan_nml_options.png`
(widths).

## 3. Soldiers

**Diagnosis.** The four `tw_` soldiers already carry CS2's stock hit boxes on CS2's own joints, and 6 to 8 % of the visible body is missed from the front, like a
stock agent. The bodies are the problem: odd generated faces, WW2 kit on three of four. skink52 rejected them on 22 Dec.

**Choice (skink52, 22 Dec): Battlefield 1 soldiers on both sides**, for the private server.

| Use | British (all 8 converted) | German (12, first one compiled) |
|---|---|---|
| Normal uniforms | assault, scout and support, five men with three faces | six men in the plain 1915 tunic (*Bluse*) with M1916 helmet and leg wraps, six faces |
| Shop looks | gas mask, Indian Army medic with turban, pilot | stormtrooper, stormtrooper with gas mask, pioneer, greatcoat with steel helmet, NCO in a peaked cap, greatcoat with peaked cap |

Sources: Workshop 1966634203 (British), 3716661506 (German), 3449723119 (more Germans and Austro-Hungarians, library only). One texture name in the German pack points
to another game, so its origin is checked before the credits are written. "Converted" means compiled for the library, not seen in game; the map needs its own copies.

**Route: the player model library's own way ("shadow"), with hit boxes like the player models you already like.** The boxes sit on CS2's own joints; first-person arms
are cut from the model. Still to do on each model:
1. **Hit boxes: one set for both sides, measured on every body.** The converter's own do not pass yet: on the two British scouts the enlarged torso takes 40 % of the
   arm hits, on the British support man 28 % of the **head** hits. The stomach could not be measured on the plain German infantryman, neither chest nor stomach on the
   greatcoat.
2. Night test. Similar brown uniforms in the library could hardly be told apart at 1,100 to 3,000 u. If these can't either, shift the German cloth towards grey.
3. Rifle against chest: seven of the eight British chests sit 4 to 7 u further forward than on a stock agent, the German greatcoat 4 u.
4. No swinging parts, because those can crash clients: `clothcheck.py` must find none.
5. One shared texture folder per side.
6. A height of 80 u or less, and simpler versions for distance: these have 36,000 to 51,000 triangles and no reduced versions yet. **64 men would be about 2.6 M, so
   this comes before a full server.**
7. One hidden prop per model in the map, so that the game loads it. A player set to a model that is not loaded gets giant first-person weapons.

**Steam page:** models from a commercial game rule out a public Workshop release. The disclaimer goes in together with them (draft ready; the description must first
shrink from 8,731 characters to Steam's limit of about 8,000). Which visibility lets players download the map is not checked: test with a second account (question 7).

## 4. Visual upgrades

Setting: **Ypres, October 1917.** It fits the Mark IV wreck, the triplanes and the R.F.C. sign. It rules out the A7V (first action 21 March 1918) and the Renault FT
(31 May 1918).

| Batch | What a player notices | Build | Work | Risk |
|---|---|---|---|---|
| **1. Look** | mud banked against walls and posts, brown weathered boards, no green posts, a timbered briefing room, wire and crates no longer vanish | lighting | about 1 h | low to medium: the German bay gets 17 % darker, look there first |
| **2. Period** | no 1918 tanks, no modern pallets, no brass cases in the pits, right signs | final | about 1 h | low |
| **3. Trench life** | bomb boxes, shell crates, tins, tools, lanterns in the 10 fire bays | same as 2 | about 1 h | medium: bots on the fire steps |
| **4. Detail levels for trees and bushes** | more frames per second, bushes never vanish | lighting | 2 to 3 h | highest: trees could visibly switch. **Not doing it** (section 7) |
| **5. British mortar and field telephones** | few players | final | 1 to 2 h | medium: the script needs the old names and firing animation |

**Batch 1 in detail** (counts for the map with the extension)
- 355 mud strips and 271 mud collars in 18 meshes, in the ground's own texture and tint. 65,000 triangles.
- The green on the posts is painted into one bark texture of ours. A new texture should cure it. It also changes 46 props skink52 placed.
- 2,942 props tinted. skink52's own 122 props keep their tint.
- No distance limit any more on grass, small things, wire and the 130 viburnum bushes. The 186 dogwoods near the trenches fade at 5,000 to 5,600 u instead of 2,600 to
  3,200: today a man behind such a bush believes he is hidden while an enemy across no man's land sees no bush.
- **What still vanishes:** about 100 dogwoods further back keep today's limit, and most can be seen from a fire step. From the mortar pits most of the near ones are
  still gone.
- No new detail switching, so nothing new can pop.

**Budget (computed; props only, nothing hidden by walls taken off).** The ground adds 0.3 to 0.5 M, the skybox about 1 M, and soldiers come on top.

| | Now | Fog, extension and batch 1 together |
|---|---|---|
| Worst view on foot (24 trench posts and mortar seats) | 7.86 M | **7.59 M** |
| Typical post (median) | 6.27 M | 6.91 M |
| Last bay looking south, British / German | 1.74 / 2.07 M | 1.13 / 1.27 M |
| Last bay, worst direction, British / German | 6.18 / 5.53 M | 7.09 / 6.60 M |
| Aerodrome | 9.87 M | 9.11 M |
| Props the game must draw one by one | 3,011 | 483 |
| Worst rise at any post | | +1.14 M, a German fire trench post |

Our own target for the trenches is 8.1 M. Batch 1 without the extension would add about 0.6 M at the British mortar pit and miss it, so both go into one build.

**From monsoon:** methods only (mud banks, tinting, briefing room), none of its assets.

Pictures: `visuals/r2/final/fire_bay.jpg`, `support_trench.jpg`, `no_mans_land.jpg`, `mortar_pit.jpg`, `life_bay.jpg` (batch 3), `visuals/r3/pic/briefing_room.jpg`,
`night_german_support.jpg`. Everything together: `integrate/pics/1_fire_step_night.jpg`, `2_last_bay_south_night.jpg`, `3_briefing_room.jpg`.

## 5. Shop

How a map and a server plugin talk: [map-server-hooks.md](../../../docs/creation/map-server-hooks.md). The map's side in detail comes as `docs/SERVER_SHOP.md` with
the shop script.

- **`!uniform` goes.** The shop is the only thing that decides a look. Nothing bought means the map's normal uniform. Without the plugin the map otherwise plays as now.
- **The map reports what happened, never an amount:** `kill`, `killbot`, `mortar`, `aircraft`, `defend`, `spotter`, `raid` (20 s in the enemy trench, added up over
  the round), `gun` (mortar spiked), `roundwon`. Amounts, limits and prices are the server manager's.
- **What is earned in a round stays in the round:** the rifles for three kills in one life cost nothing and never touch credits.
- **When a look changes:** in the briefing room, before the weapons are handed out. A purchase in the field shows in the next life. (True once the fixes are in.)
- **For sale at first:** the nine shop looks of section 3. An item's internal name can never change once it is sold, so the list is settled first.

State: written on a copy, 23 of 23 test scenarios pass, no measurable cost per tick (all simulated). Two reviews found ten faults. Two let players earn credits
unfairly. One matters even without the plugin: if CS2 does not give the script the names of the hidden uniform props, everybody loses today's uniform and becomes a
stock agent. The fixes are being written and tested; after that the patch is made again, because it still has the old German names.

## 6. Order, time and tests

Nothing is compiled before the PC is free. Turn order: monsoon, this map, the tank map.

**Proven together (22 Dec, on a copy of the live map):** extension, fog and look patches in one map. The guard passes every step, none of skink52's 174 objects
changed, and with the rule changes below every check gives the live map's own result (which includes 3 known failures in `check_play` and 1 in `check_contract`).
**Build only from `integrate/`**; the single patches in the other folders collide in five places. Not run yet: the full build chain with the new steps inside it.

| Step | What | Time (estimate) |
|---|---|---|
| 1 | Test the step 1 fog in game with the console lines of section 1 | 5 min, skink52 |
| 2 | Finish and check the soldiers: shared hit boxes, colours, simpler far versions, arms | 3 to 5 h, on the PC |
| 3 | Shop script and fog values into the project, full test list | 1 h |
| 4 | Port the merged patches and check rules to `tools/`, split the look step (see below) | 1 h |
| 5 | **Safety copies (below)**, `user_edits.py list`, full chain, all checks | 1.5 h |
| 6 | Compile materials, 24 furniture models, 20 soldiers and the skybox | 1.5 to 2 h (library soldiers mostly took 2 to 9 min each, one 23) |
| 7 | **Final build** | 50 to 60 min, PC to itself |
| 8 | In-game tests (below) and corrections | half a day |
| 9 | One second build: corrections, batches 2 and 3, and the new guns, trench kit and aircraft being modelled separately, if they pass review | as steps 5 to 7 |

If batches 2 and 3 are approved and ready before step 7, they go into that build instead.

**Check rules that must change** (the deploy refuses the map otherwise, question 10): the new trench's outline in `check_seams` and `check_play`, the briefing room's
non-solid timber in `check_play` and `check_world`, the fog's new name in `check_contract`, and a new `check_look` for the mud. Faults planted on purpose showed that
the mud and briefing room rules do not hide real ones; the others have no such test on record.

**Script and map ship together:** the old script never changes the fog on the new map. The new script on today's map is fine.

**Later Hammer edits.** The look step will be split in two: new objects before skink52's edits are replayed, colour and fade changes after. Not built yet. Without it
the chain stops as soon as skink52 moves a prop this step added.

**Safety.** `python tools/user_edits.py list` first, every time. Every patch must pass the guard. Never run the old generator on this map.
**Way back:** before step 5, copy the live map, the skybox map and the script into a dated folder outside `out/step9/`. The copies inside `out/step9/` are overwritten
by the chain and the deploy. The skybox patch always starts from the original skybox file.

**What stops the build:** a new Hammer save (it is captured first), CS2 tools open on the addon, too little free memory, no yes to the check rules.

**In-game tests, in this order**
1. Fog at night, dawn and dusk from both fire steps: enemy heads clear at 3,282 u, mist in the shell holes. Briefing room clear, furniture too. A gallery at 800 u.
2. The seam at y -6,144 and the last bay on both sides, day and night, on foot and from the air. At the sandbag block: boost, throw grenades, look at the water's edge.
3. Soldiers: shoot head, chest, arms and legs at 100 and 1,000 u; first-person arms; crouching in low dugouts; a ragdoll; tell the sides apart at night.
4. Ten bots a side for two rounds: nobody stuck at the block or on the fire steps.
5. Frame rate from the British mortar pit and a German fire trench post. Pass: not lower than before.
6. The shop with the plugin: does an answer arrive, does a bought look show, does it survive a map change. Without it: does everybody wear the normal uniform.

## 7. Decisions and questions for skink52

**Going ahead with** (22 Dec: skink52 read these with the defaults and objected to none; say so any time before the build to change one):
1. **Fog:** step 2, mist in the shell holes with hazier galleries. The console lines show step 1.
2. **Bark:** the new texture everywhere, also on 46 props skink52 placed (31 tunnel sets, 14 trench wall pieces, 1 fallen log).
3. **1918 tanks:** the A7V and the Renault FT are replaced with Mark IV wrecks.
4. **Trees and bushes** (batch 4): no, because a tree could visibly switch detail.
5. **The wood:** the thinning trail from the last ladder (`north_end.png`), if a route and sightline check passes. It can't be seen from the fire step.

**Still to answer:**
6. **No man's land.** Keep the width, or shorten it (section 2)? Default: keep.
7. **Steam.** With these soldiers the map can't be released publicly. Is that all right, and should the page be private or unlisted? Default: private.
8. **The SPADs** carry French stork markings beside an R.F.C. sign, and you moved the two parked ones. British squadron markings, or a French sign? Default: leave as
   is.
9. **Shop list.** Are the nine looks of section 3 the right ones to sell? Default: yes. Nothing is sold before you say so.
10. **Go-ahead** for the look (pictures in section 4), the trench extension, the changed deploy checks and the soldiers' hit boxes. No default: the build waits for
    your yes.

## 8. Not known until it runs in CS2

- Real brightness: how strong the night mist reads, how dark the trenches feel, how wet the mud shines.
- Light and fog at the join between map and skybox, and whether the briefing room's furniture stays clear.
- Frame rate. The number of props drawn one by one should fall by about 80 %; no gain is promised. The lighting time with the new mud is unknown too.
- Whether bots find their way. Hits on the new soldiers, their first-person arms, and whether they clip low trench roofs.
- The shop: whether the plugin's answer reaches the map script, and whether the script can read the names of the hidden uniform props.
