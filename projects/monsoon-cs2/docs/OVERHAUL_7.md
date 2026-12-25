# Overhaul 7 (21-23 Dec 2026): generator "gen 11", script mv-1.8, the WARFARE HUD

AI-generated (Claude) for skink52. This page replaces the first version of 21 Dec, which held only the five look notes (now section 2.11).

## 1. Status
- **What it is:** the whole map gone over after overhaul 6: look, bases, spawns, models, render cost, script cost, HUD, sounds of battle. Same five flags, same rules of Conquest.
- **How far checked: simulated, unit tested and rendered outside CS2.** It is compiling on the PC (23 Dec). **Nobody has seen it in CS2**; below, "done" never means more than that. The last compile on record is mv-1.4 (21 Dec).
- **Built from** `aba8341` (map tools with round 8). The script in it is the tested one of `0005722`, `mv-1.8`: only its map data (`src/44_cfg_ground.js`) was made again from the PC's map. The joined map before round 8 was `d79f2db`.
- **PC settings:** `MV_OURS=m2,howitzer MV_TV_COLLISION=1 MV_STONE_TINT_SWAP=1 MV_LOBBY_NAV=1`, everything else at its default (section 5).
- **Next:** read the compile log, bake the reflections in the game (cubemaps, after every compile), play it. Then the frame rate test (`design/monsoon_perf/REPORT.md`, "What only CS2 can settle") and the decisions in section 6.

Words for "how far" as in the public repo's `docs/reference/compatibility.md`; "rendered" = a picture made outside CS2. "Round" = a pass of the map generator inside this overhaul (rounds 1 to 6 came before gen 11, rounds 7 and 8 are part of it).

## 2. What changed for players, and why
### 2.1 Bases and spawns
Why: skink52 asked for safe spawns, fences round both bases and less reason for CT to stay in the firebase and snipe (playtest 9, rows 15 and 16).
- **Perimeters** round both bases: drum and sandbag walls (US), log walls with an earth bank and a bamboo palisade (PAVN), wire, and a camouflage net over each spawn. All ways out of the T ring work without a jump; the US outer wall can't be climbed.
- **Rules** (`CONFIG.SPAWNSAFE`): an enemy on foot in your spawn ring is warned and dies after 6 s; enemy damage is refused for 8 s after a base spawn, until you fire or leave the base; shells, rockets and helicopter guns do nothing to a man on foot in his own spawn ring; small arms fired from your own base at a man outside both bases lose damage beyond 1,800 u (only a quarter is left from 3,000 u); a small-arms kill over 2,500 u away from inside your base pays nothing, but the ticket is lost; no fire mission within 700 u of the enemy ring.
- **Two helicopter pads a side** instead of three. The old third T pad is a command post with a munitions reserve. The T pads have a lime-washed H and a wind sock.
- The "Welcome to the valley" sign stands beside the road, not in the path.
- **Nobody is put into another man** any more at a deploy, a door exit or a gun (`CONFIG.FREESPOT`): before, men got stuck at every full first deploy of the simulation, and it was seen in CS2 on Trench Warfare.
- **Briefing rooms** are two different places: a US bunker and a dug PAVN room, each with that side's plan on the map board.

### 2.2 Valley and views
- **Two corners without a base (SW, NE) are cut in** for men on foot: 4.3 % less foot area on top of overhaul 6's 13.6 %. Helicopters still fly there.
- The foot line reads as 51 collapsed walls and rubble mounds with plants, not as plain heaps.
- **Skyline:** broken limestone massifs, a painted far range, mist at the feet, a storm front in the south-west and one bright break over the temple. The five rock towers inside the map have the same stone, ledges and plants.
- **Waterfall** rebuilt twice (2.11, V1): now six separate streams that part round the lip rocks, thin strands, low spray. You can walk behind it from bank to bank.
- River, ground and light: foam at the banks and rocks, vehicle tracks, craters and bullet marks, leaf litter, one colour family for sky, fog and ambient light.
- **Paddies** have planted rows of rice instead of a grid of clumps. **Rubber trees and bamboo** have new crowns (the "cartoon leaf slab" is gone). Bamboo hides more at 105-240 u height: above a standing man on level ground, but it counts from higher ground (9 of 14 clumps stand at flag A).

### 2.3 Village and temple
- **48 village, farm, base and bridge models rebuilt** (huts, school, well, shrine, ox cart, jars, tents, signs, bridge): four detail levels, same places. Collision unchanged except the bridge pier and the school (2.4).
- **Ten village scenes:** three shrines, two wells, a meal left half eaten, a kite in a tree, garden, seedlings, fishing.
- **22 story scenes** from the loose kit in both bases, the village and at the wrecks (a card game, a field kitchen, a rocket crew), plus soil, weeds and brass where things stand on the ground. **The French bunker** south of the bridge can be entered: door 58 u wide (was 43).
- **Temple:** straight Khmer lintels instead of round arches; a stone slope fills the slot beside the southern stair where players got stuck; carved relief on the piers; stone courses at a believable size.
- **Walls of the ring and the B court:** strangler figs, slumped facing, creepers; damp feet, darker stains.

### 2.4 Falls (being shot or stuck where you should not be)
- The bridge pier is solid along its whole shaft (before: only the top 5.5 u, bullets and men went through). The school loses four invisible hulls in the air. Both come from `MV_TV_COLLISION=1`.
- Offline, no confirmed stuck spot is left and all 146 test targets can be reached.

### 2.5 Guns and vehicles
- Rebuilt: M2 on a high M63 mount, quad .50, howitzer, rocket launchers, racks, shells, crates. **The US howitzer is an M102** in the PC build, with a cover piece behind gun 1. The DShK stays the converted model: ours does not fit at the temple.
- The howitzer is seen to turn only between 85 and 194 degrees; the shell still lands where it was aimed. The gunner's seat moved clear of the carriage. A man alone can take a round from the US rack.
- C-123 wreck: new hull, wing and engine. Our own Mi-8, crash hulks, M113 and truck wrecks exist but are **not used** (section 6).

### 2.6 Helicopters
- **Quicker take-off and climb** (simulated): off the ground in 1.8 s instead of 2.7. Peak climb of the PAVN Mi-8TV 173 u/s instead of 117, of the AH-64 265 instead of 251.
- **A second helicopter** for a side under 200 tickets, or more than 100 tickets behind. In the second case a lost one is not replaced once the gap has closed to 80.
- Damage can be read from outside: coughing smoke under 60 %, smoke under 35 %, fire under 18 %. A crash leaves a burning wreck.
- Bots flying the AH-64 do 60 % of its gun damage to men in games of at most 11 a side: that gun alone decided 12-player rounds.

### 2.7 Classes, points, grenades
- SUPPORT has the M249 on both sides. The class menu can be clicked. A fire mission is earned with five kills. PILOT can only be taken near your own pad or when dead; a seat earned with a flag survives one death.
- **Points, prices, looks and grenades belong to the server's plugin or do not exist** (mv-1.6): without WarfareMode everyone plays with starting weapons and no armory shows. **Grenades need WarfareMode 1.3:** smoke 5, HE 6, fire 8 points, two a life. Rifle 15, pilot seat 18, AWP 21, cap 45.
- **Uniforms:** PAVN infantry wears a pith helmet. With WarfareMode 18 looks can be bought with server credits, 12 of them new. The 11 older uniforms get hit boxes that move with the body: in the last build they stood still behind it (seen by skink52 in game; the fix is not seen yet).

### 2.8 Bots
- **The map brings no bots and there is no `!bots`** (skink52, 23 Dec). It removes the ten of CS2's own mode config once at map start. A server that wants bots sets `bot_quota_mode normal` and a number other than 10.
- Bots get roles (pilot, gunner, crew) only if they are there when a round starts.
- `bot_path_require_reachable_goal` stays at CS2's default: with 0 more bots walked on Trench Warfare (20 of 24 instead of 11), but single paths cost 30-45 ms on Coldfront (both measured in CS2, not on Monsoon). The line in `design/monsoon_join/REPORT.md` that asks for 0 is overtaken.

### 2.9 HUD
- WARFARE look: painted steel and canvas, titles as pictures, shorter texts, 4:3 and wide screens checked. Loading screens and briefing banners match.
- A flag with men of both sides says DEFENDING when it belongs to one of them, CONTESTED when neutral or when too few men stand there.
- Up to eight copies of the HUD share the load of a full server (one copy could overflow with many players).

### 2.10 Effects, sound, performance
- Shells throw up earth, leave a crater, sound different far away, splash in the river. Rounds that pass close crack. Tracers are green (PAVN) and red (US). A capture sends up a flare. In the last minute shells land along the valley wall.
- Rules and damage are untouched: the same matches play tick for tick with the effects on and off (simulated).
- By design no added smoke starts lower than 130 u. The dust ring at the ground lasts about half a second and is the one layer that could hide a man.
- Fewer scene objects and triangles (section 4); rain and falls effects only run near a living player; the script makes less than half the engine calls.

### 2.11 The five look notes of 21 Dec (skink52, on the overhaul 6 renders)

| # | Feedback | Cause | Fix of 21 Dec | Now |
|---|---|---|---|---|
| V1 | Waterfall texture unrealistic, shrunk | a narrow picture repeated 13 times across the fall, squashed at the top and stretched at the bottom | wider picture, 4 repeats, even along the fall, denser foam | **overtaken:** the front sheets were replaced by separate streams (`MV_FALLS_V2`), the back sheet stays |
| V2 | Bare stone straight on moss and grass | 6,800 faces near the ground in plain stone | moss rises 40-75 u from the ground (`mv_moss.py`) | in; round 7 added damp feet and stains (`MV_WALL_R7`), the PC build also tints stone higher up (`MV_STONE_TINT_SWAP=1`) |
| V3 | Square-cut boulders by the falls | noised boxes | rounded before the noise (`MV_ROUND_BOULDERS`) | in; a second version by `MV_BOULDER_V2` |
| V4 | Flat grass and reed cards near the paths | flat pictures of plants beside the paths | 156 grass cards to shrubs, 60 reed spots to taro | in; far detail levels for these plants came with round 8 |
| V5 | Too few vines, wants ropes of vine | 9 vine props on the map | wall ivy and sagging lianas (`mv_vines.py`) | in; lianas rebuilt (`MV_LIANA_V2`), creepers and figs added in round 7 |

None of the five has been seen in game.

## 3. What changed for whoever builds the map
- **Order:** `design/monsoon_join/REPORT.md`, "What the PC runs" (steps 0-8), with [BUILD.md](BUILD.md) for the details. Two points in it are easy to miss: the script branch is merged already, so its step 0 `git merge` is done; and round 8 (BUILD.md 1f) is newer than that list.
- **New build steps:** better LODs for our heavy props (1c2), LOD wrappers for 12 stone pieces (1d2), re-meshed far banyans and bamboo (1e), far plants (1f), effect models (3b), bamboo and net tiles (3d), cubemap bake after each compile (11b), the scenes (1b3, `p_vignette.py`) and the karst plants (1b2, `p_karst.py`). After a rebuild of `rubber_tree`, `bamboo_clump` or `dead_tree`, 1f must run again for them: the REPORT's list does not say so.
- **Models before the map.** A missing effect, briefing-room or karst model is left out with "NOT placed" in the log. **One missing `vg_*` model removes all 22 scenes.** Look for `22 scenes`, `122 pooled entities` and `64 meshes`.
- **Models with their own LODs must not go through `lod_decimate.py`:** the guns, artillery and crates, `p_*_tv.py` and `p_veh_*.py`. After every build of `c123_engine`: `hull_fit.py fit c123_engine`.
- **New models:** 19 guns and artillery, 55 village / base / bridge / temple (the 7 Khmer ones stand nowhere on the map), 14 vehicles (the map shows 3), 22 scenes, 18 for the briefing rooms, 3 karst plants, 2 creepers, a second rubber tree, concertina wire, effect models. Materials: list at the end of step 7 in REPORT.md.
- **New checks:** `check_spawn.py` (who sees the spawns), `mv_cost.py` (objects and triangles per view), `mv_readability.py` (not run on gen 11), `mv_vista.py <skybox>` (trees rooted), `design_run.py` (map, checks and difference in one command), `test/join.mjs`, `test/perf.mjs`, `test/run_all.mjs`, fuzz scenarios.
- **Generator speed:** 249 s instead of 1,929 s in the cloud; old and new code give the same map (13 random seeds differ).
- **Round 7** (seven jobs, reports in `design/monsoon_r7/`): A karst, B near-field ground, C scenes, D walls, E foliage, F briefing rooms, G2 perimeter.
- **Round 8** (`lod_foliage.py`, `mv_foliage_lod.py`): earlier and lighter far LODs for up to 23 stock plants and 17 of our own plants and trees, on the same materials. The map changes only the model name of a stock plant whose wrapper was built. 37 plants got 75 new steps; three found none that passes the picture test. The PC's `out/foliage_lods.json` of `3cbb415` holds 38 plants with 71 steps in 35 models: `rubber_tree` and `bamboo_clump`, rebuilt in round 7, are not in it (BUILD.md 1f), and the tool does not know `rubber_tree_b`, which stands in for 20 of the 38 rubber trees. Report: `design/monsoon_r8/README.md`. Before the map compile: `python mv_foliage_lod.py --check-compiled`.
- **Two builds side by side:** `build_all_props.py` now adds each prop to `out/props.json` under `props.json.lock` and keeps the other build's entries. A build that has waited 30 s for the lock goes on without it. `out/build.lock` is something else: only the deploy looks at it.
- **Two faults that stopped or spoiled builds:** collision pieces under 1 u³ are left out (`build_prop.py`), and normals that cancel each other take the face's own (`lod_decimate.py`, `mv_lodfar.py`).
- `out/layout.json`, `entities.json`, `hud.json` and `src/44_cfg_ground.js` in this repo are the PC's own of gen 11 since `3cbb415`, so a script built here fits that map. One mock run on them passes (32 players, 120 s; simulated).

## 4. What was measured
Prop counts and views are of the joined map `d79f2db`, before round 8 unless noted. Nothing in this table was measured in CS2 on this map.

| What | Before | Now | Level | Source |
|---|---|---|---|---|
| Scene objects, ten worst views | 660 | **508** (-23 %) with PC settings, 506 with defaults | Simulated; rests on unfaded props merging: at two merged objects a model render-budget's part falls from -25.4 to -15.8 % | `monsoon_join/REPORT.md`, `monsoon_perf/REPORT.md` |
| Prop triangles, ten worst views | 2.48 M | **2.25-2.26 M** (-9 %) | Simulated, before round 8 (next row); target was -25 % | `monsoon_join/REPORT.md` |
| Prop triangles with round 8's far LODs for plants, ten worst views | 2.30 M | **1.68 M** (-27 %); all 696 views on average -18 % | Simulated, with all 37 plants and the older `rubber_tree` and `bamboo_clump`: those two gave about 0.05 M of it and lack the steps in the PC's data of `3cbb415`. The target of -25 % is met by the plants alone (24.9 % without those two). Assumes CS2 switches LODs at 14.4 u a threshold unit, which nobody has measured | `monsoon_r8/README.md` |
| `prop_static`, briefing rooms counted | 8,622 (gen 10 base of round 7) | **8,677** of 9,000 | Simulated | `monsoon_join/REPORT.md` |
| World triangles added (not in the views above) | | mounds and falls about 110,000 (PC's count); near-field ground 157,000; wall events 104,330 (planned: 6,000); perimeters 63,000 -> about 98,000 (before the last net changes); karst +6,600; briefing rooms +7,200 | Simulated | `monsoon_join/REPORT.md`, `monsoon_r7/*.md` |
| Skybox: triangles with LODs; translucent layers a pixel | 1,013,768; 0.05 | 1,013,130; 0.19 (0.04 not hidden by the map) | Simulated; rendered | `monsoon_vistas/README.md` |
| US spawn seen from the ground: cells 1,000-3,000 u / under 1,000 u | 39 / 22 | **28 / 4** (M102), 35 / 5 (M101); target 40 / 20 | Simulated | `monsoon_join/REPORT.md`, `mapgen_cloud/base/checks.json` |
| Rock tops that see a spawn, T / US | 176 / 50 | **7 / 0**; target 0. Nets very close overhead count for too little | Simulated | same |
| Cells in the US base with a line over 2,500 u (S4a) | 298 | 312; target 60, **missed** | Simulated | same |
| Play check | clean | clean: 146 of 146 targets, 0 confirmed stuck | Simulated | same |
| World and place checks | 5 rules fail | the same rules (7, 11, 12, 13, 15); none new | Simulated; 11, 12 and 15 mean little without the PC's meshes | same, `mapgen_cloud/NEEDS.md` |
| Small kit standing alone; US base: median distance to a small natural piece | 41 %; 524 u | 16 % (target 15); 44 u | Simulated | `monsoon_r7/REVIEW_BC.md` |
| Views judged better: skyline | | 14 of 15 | Rendered, reviewers who had not seen it before | `monsoon_vistas/README.md` |
| Engine calls a tick, 64 players, without / with plugin | 991 / 991 | **460 / 465** | Simulated | `monsoon_script/JOIN_REVIEW.md` |
| Script time a tick, 64 players, without / with plugin: average; p99 | 1.35 / 1.36 ms; 1.91 ms | **0.82 / 0.86 ms**; 1.34 / 1.38 ms (mv-1.7, not repeated since; target 1.09 **missed**) | Simulated, no JIT | same, `monsoon_script/REPORT.md` |
| T wins at 12 / 20 / 24 / 32 / 40 / 64 players | 12 bots: 32 % | bots 48 / 44 / 50 / 50 / 47 / 51 %; humans and bots 35 / 43 / 42 / 55 / 47 / 48 % | Simulated, mv-1.7, a rate model for infantry. For 20 players then `LOW_MEN` 11: bots 46 to 51 % in a paired run, within chance | `monsoon_script/REPORT.md` |
| T wins at old / new prices, mixed | 24: 18 %, 32: 50 % | 24: 27 %, 32: 50 % | Simulated, mv-1.8; no effect of prices found. Here all humans deploy at the base, which is known to favour CT | `comms/monsoon-shop-review.md` |
| Rounds at 64 players | | 7:13 bots, 7:41 mixed; target 12-20 min | Simulated | `monsoon_script/REPORT.md` |
| Tests: script mv-1.8; plugin WarfareMode 1.3.0 | | 50 of 50 mock runs on both maps, 42 of 42 join runs, 40 of 40 fuzz seeds, 19 of 19 with the real plugin code; 761 plugin tests | Simulated; Unit tested | `monsoon_script/JOIN_REVIEW.md`, `comms/monsoon-shop-review.md` |
| HUD | | 31 states at 4 widths, 0 problems | Simulated and rendered | `comms/monsoon-hud.md` |

Replaced figures, so that nobody quotes them: 29 % T at 64 players (all humans deployed at the base), 13 and 30 % at 12 mixed (all humans were aircrew), US spawn 34 / 20 (before the perimeter), 66 or 70 rock tops for T (first net), 8,672 / 8,678 / 8,710 props (earlier joins). A nav area count for gen 11 does not exist yet; mv-1.4 had 22,467 (Compiled).

## 5. Every switch
Defaults are read from the code at `aba8341`. "On" = the default `1`; `0` turns it off. Read at: **P** model build, **M** `make_map.py`, **S** `make_sky.py`, **C** checks, **T** the tool named. "Model build" switches do nothing in `make_map.py`, and the other way round.
The PC used the default everywhere but in the first three rows.

### 5.1 Main switches
| Name | Default | What it does | Read at | PC |
|---|---|---|---|---|
| `MV_OURS` | `m2` | our own models instead of converted ones. A list **replaces** the default. Names: `m2`, `howitzer` (M102 plus its cover piece), `dshk` (does not fit at the temple), `mi8`, `wreck_hip` + `wreck_huey` (only together), `m113_hulk`, `truck_wreck`. Empty = none | M | **`m2,howitzer`** |
| `MV_TV_COLLISION` | `0` | 1: bridge pier solid all the way down, school without stray hulls | P (`bridge_pier`, `school`) | **`1`** |
| `MV_STONE_TINT_SWAP` | `0` in the code; `cloud_setup.sh` and `run_mapgen.py` set 1 | bare grey stone away from the ground takes the moss blend, so the tint shows | M | **`1`** |
| `MV_LOBBY_NAV` | on | a nav start in each briefing room; without one a compile step took 1,502 instead of 1.7 s on Coldfront | M | `1` |
| `MV_FOLIAGE_LODS` | on | round 8: far LODs of plants. 0 writes nothing (P) and keeps stock plants (M); our own plants keep their new steps until `lod_foliage.py --drop` | P, M | default |
| `MV_KARST_V2`, `MV_KARST_GREEN` | on | round 7 A: rock towers and boulders; the 60 plants on them | M, S; M | default |
| `MV_NEARFIELD` | on | round 7 B: weeds, scraps, soil. Parts `MV_NF_WEEDS`, `_SCRAPS`, `_SOIL`; cap `MV_NF_TRIS` 110000 | M | default |
| `MV_VIGNETTE` | on | round 7 C: 22 scenes and the gun pit banks. `MV_VIGNETTE_SKIP=C4,V1` leaves scenes out, `MV_VIGNETTE_LOG=1` says why one did not fit | M | default |
| `MV_WALL_R7` | on | round 7 D: figs, slumps, creepers, damp feet | M | default |
| `MV_FOLIAGE_R7` | on | round 7 E: tree models (`m`), second rubber tree (`v`), colours (`c`); letters choose parts | P (`m`), M (`v`, `c`) | default |
| `MV_LOBBY_R7` | on | round 7 F: briefing rooms | M | default |
| `MV_VILLAGE_LIFE` | on | the ten village scenes; `MV_VILLAGE_LIFE_SKIP=meal,kite` | M | default |
| `MV_VISTA` | on | the new skyline. Parts `_KARST`, `_PAINT`, `_MIST`, `_STORM`, `_LIGHT`, `_THIN` | S | default |
| `MV_VISTA_ROCK`, `MV_VISTA_FAR` | `0.7`, `1` | brightness of the far rock and of the painted haze: set once after a look in CS2 | S | default |
| `MV_FALLS_V2`, `MV_FALLS_ABUT` | on | gen 11 waterfall; the rock at its ends. Run `mv_waterfall.py materials` with the same value | M, T | default |
| `MV_MOUND_WALL` | on | the foot line's mounds as collapsed walls | M | default |
| `MV_FOOT_CORNERS` | on | SW and NE corners cut in | M | default |
| `MV_PERIM` | on | the perimeters. `MV_PERIM_T`, `MV_PERIM_CT` one side each | M | default |
| `MV_PERIM_NET`, `MV_PERIM_CT_NET` | on | both spawn nets; the US one | M | default |
| `MV_PERIM_NET2`, `MV_PERIM_DEPOT`, `MV_PERIM_K1LIP` | `0` | a second T net, a US depot, a lip on rock tower 1: tried, no gain or not needed | M | default |
| `MV_PT9_PADS` | on | two pads a side, T command post | M | default |
| `MV_SIGN_OFFROAD`, `MV_GHAT_GLACIS`, `MV_KHMER_LINTEL`, `MV_RICE_ROWS` | on | playtest 9 rows 8, 2, 14, 14 | M | default |
| `MV_RICE_MODE` | `row` | merged rice rows; `strip` or `hills` = older forms | M | default |
| `MV_GUNS2` | on | rebuilt guns and artillery; 0 also empties the default of `MV_OURS` | P, M | default |
| `MV_TV_VILLAGE`, `_BASE`, `_BRIDGE`, `_TEMPLE` | on | rebuilt models of that file | P | default |
| `MV_TV_NET`, `MV_OLD_VEHICLES` | `0`, unset | 1: the farm kit's camo net instead of the perimeter's; our older vehicle models (then `lod_decimate.py` on two of them) | P | default |
| `MV_LODFAR`, `MV_REMESH`, `MV_BANYAN_PIXEL` | on | `mv_lodfar.py --write`, `lod_remesh.py`, the pixel step of `lod_banyan.py` | P | default |
| `MV_STOCK_LODS2` | on | uses the 12 stone wrappers of `lod_banyan.py --stock2` where built and audited | M | default |
| `MV_PERF` | on | render keys. `_UNFADE` 1 (2 = more families), `_FXSHADOW` 1, `_WIRE` 1, `_LAMPS` 0, `_RELIEF` 0; `MV_PERF_FX` 1 = fewer fog and light cards | M | default |
| `MV_PERF2` | on | render budget. `_UNFADE` 1, `_WRAPPED` 1, `_SHADE` 1, `_QUOIN` 4000 (0 = off) | M | default |
| `MV_PERF2_OCCLUDE`, `MV_VIS_FOOT` | `0` | 1: buildings and high sandbag walls block vis; fine vis regions over the whole foot area | M | default, untried |
| `MV_SKY`, `MV_SUN`, `MV_ENV_V3`, `MV_ENV_FOG_LUM` | `overcast`, `low`, on, `1` | sky and sun presets, one colour family, fog brightness; same values for both tools | M, S | default |
| `MV_POST_V11` | on | vignette and local contrast (`MV_POST_VIGNETTE`, `MV_POST_LCONTRAST` override the strength) | T `mv_post.py` | default |
| `MV_DEPLOY_CUBEMAP_CHECK` | on | warns when the live map has no baked cubemaps | T deploy | default |
| `MV_JSON_OUT`, `MV_WORLD_SITES`, `MV_SPAWN_CACHE`, `MV_PERIM_JSON` | unset | other places for reports and caches, for runs beside the live folder | M, C | default |
| `MV_CLOUD_DATA` | unset | the cloud's stand-in numbers. **Never set on the PC** | all | not set |

### 5.2 Smaller ones, by module
All on by default (0 = off) unless a value is given. Read in `make_map.py` if nothing else is said. They exist to compare or to go back, not to be tuned.

| Module | Variables |
|---|---|
| Stone and temple: `mv_moss`, `vmesh`, `mv_bevel`, `mv_khmer`, `mv_temple` | `MV_GROUND_MOSS`, `MV_FULL_MOSS`, `MV_TOPMOSS`, `MV_FULLMOSS` (0; 1 = old all-moss stone), `MV_STONE_TINT`, `MV_STONE_TINT_K` 1, `MV_STONE_DICE`, `MV_SLICE_FAN`, `MV_CONVEX_FACES`, `MV_VALVE_TEXSCALE`, `MV_ANCIENT_TILE`, `MV_TRUE_TEXSCALE`, `MV_STONE_BLOCK` (`_KHMER`, `_TEMPLE`, `_ROOF`, `_U` 22.7), `MV_BEVEL` (`_MERGE`, `_SMOOTH`), `MV_DICE`, `MV_DICE_LATE`, `MV_EDGE_KIT`, `MV_COPING_LAP`, `MV_PIL_TAPER`, `MV_KIT_STACK`, `MV_KIT_SHADOWS` 0, `MV_KIT_SHADOW_MODE` 1, `MV_KIT_PROBE_SMALL`, `MV_KIT_PROBE_MAX` 64, `MV_KHMER_THR_CLEAR`; temple: `MV_GALLERY_SOFFIT`, `MV_GALLERY_CORBEL`, `MV_PIER_RELIEF`, `MV_PIER_PLINTH`, `MV_TEMPLE_ZF10`, `MV_RELIEF_FIT`, `MV_RELIEF_UNIFORM` |
| Foot line, cover: `mv_ruins` | `MV_RUIN_EDGE_RUBBLE`, `MV_FOOT_SEED_HASH`, `MV_FOOT_NATURAL`, `MV_FOOT_BASTION`, `MV_FOOT_MOUND_CLIP`, `MV_FOOT_POCKET_FILL`, `MV_MOUND_LOOK`, `MV_COVER_BLOCK_U` 15.5 |
| Placement: `mv_places`, `layout` | `MV_ROUND_BOULDERS`, `MV_BOULDER_V2`, `MV_BOULDER_RUBBLE`, `MV_ROCK_UV`, `MV_ARC_UV`, `MV_MESH_SMOOTH`, `MV_UNFIGHT`, `MV_POOL_DEDUPE`, `MV_HIDDEN_STRIPS`, `MV_STONE_KEEP`, `MV_GOPURA_KEEP`, `MV_CLUTTER_POS_SEED`, `MV_CLUTTER_STORY`, `MV_CLUTTER_GAP` 0, `MV_DEBRIS_RUBBLE`, `MV_PLACES_WRECKS`, `MV_TUNNEL_STRIPS`, `MV_TUN_PROBE_TILES`, `MV_FB_SEAT_KEEP`, `MV_MAST_RING` 505, `MV_CMD_POL2`, `MV_CAMP_PAD_PILE_SEARCH`, `MV_T_AMMO_V10`, `MV_AA_RING_WALL` 60, `MV_AA_RING_PERIM`, `MV_VILLAGE_POTS3`, `MV_VILLAGE_HUT_YAW`, `_G8`, `_MIN` 6, `MV_JUNGLE_FROZEN`, `MV_JUNGLE_VARIETY`, `_HCAP`, `MV_BUND_TUFT_MESH`, `MV_RICE_STRIP_V10`, `MV_RICE_STRIP_A` 0.3, `MV_STORM_LIGHTNING`, `MV_PLUNGE_BASIN`, `MV_WATER_MERGE`, `MV_FAST_HEIGHT` |
| Perimeter and dressing: `mv_perimeter`, `mv_dress_mil`, `mv_dress_temple` | `MV_PERIM_BASTION_CLIP`, `MV_PERIM_WIRE_CLIP` 140, `MV_PERIM_CT_SCREEN` greedy, `MV_PERIM_CT_R_ARCS` pad+s1b; `MV_DRESS_MIL`, `MV_DRESS_ASM_C`, `MV_MIL_AKIT`, `_LAMPS`, `_LIGHTS`, `_MARKERS`, `_CABLES`, `_MUD`, `_TRACKS`, `_SPILL`, `_RELAX`, `_LIFT`, `_BUNKER_KEEP`, `_A6`, `_DARKWIRE`, `_THROUGH`, `_COVER_NOFADE` 0; `MV_DRESS_TEMPLE`, `_R7`, `_FADE`, `_SHADOW`, `_WOOD`, `_OD`, `_PLANT_Z`, `_ZONE_SOFT` |
| Plants and vines | `MV_VINES`, `MV_LIANA_V2`, `MV_LIANA_TWIN`, `MV_VINE_FIT`, `MV_STRAND_UNIQ`; `MV_DETAIL_FLORA`, `MV_FLORA_EDGE`, `_FERN`, `_FLOWERS`, `_PATCH`, `_ROOTS`, `_VINE1`, `_VINES`, `_R5`, `_TIERS`, `_TIER_MIN` 220, `_TIER_TREES` 2, `_ROOT_TREE_R` 260, `_BANK_NO_PALM`, `_PATCH_FULL`, `_BRIDGE_IN_FLAG` 0 |
| Ground: `mv_detail_ground`, `mv_litter`, `mv_overlay`, `mv_terrain` | `MV_DETAIL_GROUND`, `MV_DG_` + `ROOTS`, `LEAVES` 0, `RCARDS` 0, `DEBRIS`, `ROCKS`, `LILY`, `PUDDLES`, `PEBBLES`, `R6`, `FOOTRUB`, `CREST`, `GULLY`, `LITLEAF`, `LITLEAF_MAX` 64, `DEBRIS_LITTER`, `LITTER_OVERHANG` 0, `LIT_PLANE`, `RIPPLE_RAINONLY`; `MV_LITTER`, `MV_LITTER_` + `SHAPE`, `VALPHA`, `TINT`, `DOWNHILL`, `MUD`, `PUDDLE`, `LAYER2`, `CELL_AT`, `N` 3600, `TRIS` 80000, `FADE` 3200, `RIPPLES` 4; `MV_OVERLAY`, `MV_OVL_` + `GROUND`, `LEAK`, `MOSS`, `MARKS`, `RUT`, `CROWN`, `TRACK`, `SCAR`, `POCK`, `PLASTER`, `SPILL` 0, `BAKE` 0, `MARKS_BAKE`, `MARKS_FADE` 3000, `MOAT_BAND` 0, `MOSS_MOAT_BAND`, `RUT_PUDDLES` 10; `MV_FLOOR` (`_VARY`, `_DRIFT`, `_DRIFTS` 260, `_TRIS` 24000, `_HMAX` 160), `MV_GRIME` (`_PROPS`, `_TRIS` 14000), `MV_LEAK_PROPS`, `MV_TERRAIN_OVL` |
| Falls and river: `mv_waterfall`, `mv_falls_fx` | `MV_FALLS_FX`, `_LIP6`, `_SEP`, `_BOIL`, `_LIT`, `_LIT_BAND`, `_CAUSTICS`, `_SIDE_TRICKLE`, `MV_CAUS_MESH_Z`, `MV_LIP_ROCK_SPACE`, `MV_RIVER_FOAM`, `_SHORE`, `_STREAKS`, `_COLLARS`, `_MAT`, `_STILL`, `_DIR` 0.0 |
| Air, light, colour | `MV_ATMOS`, `MV_ATMOS_` + `SHAFTS`, `FX`, `WIND`, `SOUND`, `WET`, `DRIPS`, `MIST`, `RAINWET`, `MIST_LOCAL` 2, `FOG` 0 (1 with `MV_PERF_FX=0`); `MV_PROBE_ROOMS`, `MV_PROBE_SITES`, `MV_PROBE_VALLEY0`, `MV_CACHE_HIDE`; `MV_TINT`, `MV_TINT_` + `COLOR`, `FADE`, `SHADOW`, `SHADOW_FAR`, `SHADOW_DRESS` far, `ARCH`, `RICE`, `TRIS`, `PAINT_CELL` |
| Skybox (S); sandbags (P) | `MV_SKY_V4`, `_SMOKE`, `_CARD_CLEAR`, `_TINT`, `_SUN` static, `_MIST` and `_CLOUDS` (these two only with `MV_VISTA_MIST=0`); `MV_SANDBAG_V17` with `MV_SANDBAG_TONES`, `_JITTER`, `_SAG`, `_SPLIT`, `_ENDS` |
| Checks and pictures (C, T) | `MV_CP_KEEP_CACHES`, `MV_CP_R8_EXC`, `MV_CP_NAV_PRECISE`, `MV_CW_GROUND_BOUNDS`, `MV_PC_UNDER_BODY`, `MV_SUPPORT_WINDING`, `MV_READABILITY`, `MV_READ_` + `SQUINT`, `BAND`, `CONCEAL`, `GPU`, `SOFT`, `HALO`; `MV_SHOTS_T0`, `_G3`, `_ADDFOG`, `MV_RADAR_BAND`, `MV_RADAR_OD` unset |
| Debugging, unset | `MV_AID_DUMP`, `MV_TUN_DEBUG`, `MV_TUN_DEBUG_OUT`, `MV_DRESS_TEMPLE_DEBUG`, `MV_TOOLS` |

**Older than this overhaul:** `MV_OUT`, `MV_NO_EXT`, `MV_VALVE_GROUND`, `MV_BANYAN_LODS`, `MV_STOCK_LODS` ([BUILD.md](BUILD.md)); `MV_RING_CULL`, `MV_RING_CANOPY`, `MV_FOOT_BAND`, `MV_SKY_BANYAN_LODS`, `MV_SANDBAG_CULL` ([SKYBOX_PERF.md](SKYBOX_PERF.md), [OVERHAUL_6_TRACKER.md](OVERHAUL_6_TRACKER.md)); `MV_WALLS`, `MV_RUINS`, `MV_FOOT`, `MV_STOCK_VPK`, `MV_RADAR_STALE`, `MV_SANDBAG_DILATE` where they are read in `tools/`.

### 5.3 Script switches (`src/*.js`, mv-1.8)
| `CONFIG.` | Default | What |
|---|---|---|
| `SPAWNSAFE.ON` | true | all spawn and base rules; `SANCT`, `COVER`, `FALLOFF`, `NO_REWARD` each have `ON` (true); `ARTY_KEEP` 700 |
| `SPAWNSAFE.AA.ON`, `.FIELD.ON`, `.NO_REWARD.NO_TICKET` | false | base anti-air, points for time in the field, no ticket for a base kill |
| `SPAWNSAFE.SANCT.SHIELD` | list of 5 sources | shells, rockets and helicopter weapons do nothing in a man's own spawn ring; `[]` = off |
| `PILOT_SWITCH` | 700 u, 4 s | how near his pad, and how long out of combat, a living man must be to take PILOT |
| `REQ.GRANT_GRACE` | 1 | deaths that a pilot seat earned with a flag survives |
| `FREESPOT.ON`, `.UNSTICK` | true | a free place for everyone who is put on the ground |
| `HELI.SECOND.ON`, `BELOW`, `BEHIND`, `BEHIND_HYST` | true, 200, 100, 20 | the second helicopter; `BEHIND` 0 = only under 200 tickets |
| `HELI.SPOOL` | 2.0 (was 3.0) | seconds for the rotor to spin up |
| `HELI_MODELS.apache.AI.LOW_GUN`, `AI.LOW_MEN` | 0.6, 11 | the weaker gun of bot-flown AH-64s in small games; `LOW_MEN` 0 = off |
| `CONQUEST.FULL.ON` | **false** | 900 tickets with more than 40 players |
| `CFX.ON` | true | all combat effects; parts in `src/45_combatfx.js` (`DUST`, `SMOKE`, `CRATER.ON`, `SHAKE` 3, `RING` ...). Try them with `mv_fx` (`sv_cheats 1`) |
| `FXGATE.ON` | true | falls, fog and rain effects only near living players |
| `ARTY.STREAK.ON`, `ARTY.ARC` | true, US 85-194 | fire mission for five kills; the angles the howitzer is seen to turn |
| `CLICK_MENU.ON` (in `GAME`), `ROUNDCFG.END_WARMUP` | true | clickable class menu; no warmup |
| `HUDCFG.QUIET_EVERY` | 8 | ticks between full looks at a player who does nothing: prompts up to 0.11 s late |
| `SERVER.ON`, `SHOP.ON` | true | talk to the plugin; its looks. Without an answer: no armory, no looks |
| `BOT_PATH_FREE` | **false** | see 2.8 |

## 6. What stayed open
**Decisions waiting for skink52.** The M102 and the two collision changes are answered: yes, and in the PC build. In the code they are still off by default; making them the default needs a word from skink52.
1. Our own burnt M113s and trucks, then crash hulks, then the Mi-8, in place of converted models (`design/monsoon_join/VEHICLES.md`). The hulks need the hull refit first, the Mi-8 two script changes. All stay off.
2. Refit the wrecks' collision (`hull_fit.py fit`)? Suggested: yes. Turn the Mi-8's rotor the other way (`30_heli.js`)? Still turns against the real one.
3. 900 tickets on full servers (`CONQUEST.FULL`)? Suggested: after a real full round. Cap stealing once a side has two helicopters? Today a side can fly three or four.
4. Our DShK needs a bigger temple terrace; suggested: keep the converted one until then. More shrines and wells (skink52's wish): three and two stand now; more was not placed.
5. A side limit for HE grenades (none today), and deploys spread over a few ticks (the first full one costs about 6 ms, simulated).

**Faults left alone**
- Long sight lines out of the US base: 312 places in it see further than 2,500 u, the target was 60. From 7 spots on the rock tops the T spawn can be seen; the target was none.
- The T spawn screens can be climbed from their braces; launchers 1 and 3 clip the palisade's tips at flags A and C; some bunker roofs and the latrine can be stood on; the earth banks of the US bunkers are open at the ends. A supply crate at (-2710, -1523) and the M113 at the US gate stand partly in the air; the M2 at (-210, 713) looks into a sandbag wall.
- Rice alternates dark and bright, the open lawn is still a flat picture, view 09 (bridge, east) is no better, the largest rocks show facets close up.
- No shout when a teammate dies (needs recorded voices). Two players of the same name can mix up a waiting pilot seat. The howitzer's breech sinks into the ground above about 45 degrees.
- Mixed games at 24 players lean to CT in the simulation (42 %); 12 and 20 mixed too. The cause at 20 was not found, at 24 nobody looked.

**Only CS2 can show:** the frame rate, and whether CS2 draws the rice rows together as assumed (the whole saving in objects rests on it); the script's real cost (the `perf:` line in the console); far rock against the sky; brightness of the briefing rooms and the unlit falls; whether plants and guns visibly change shape with distance; flicker of nets, creepers and soil; whether dust hides a man or smoke bothers a pilot; the M2's view over the sandbags; ten men deploying at once; whether `bot_quota` settings survive; and whether the fight is fair. Longer lists: REPORT.md "What to look at in CS2", `monsoon_script/JOIN_REVIEW.md`, `monsoon_combat/REPORT.md`.

**Never run, as far as this repo shows:** `lod_banyan.py --stock2`; compiles with `MV_VIS_FOOT=1` or `MV_PERF2_OCCLUDE=1`; `mv_readability.py` on gen 11; the cubemap bake; the full checks on the map *with* round 8 in it; `resourcecompiler` on any rebuilt model before the PC build now running.

**Playtest 9 list ([PLAYTEST_9_ISSUES.md](PLAYTEST_9_ISSUES.md)) after gen 11 / mv-1.8.** Its own status column is older than this one. Every row is at most simulated or rendered.

| # | Issue | State | Where |
|---|---|---|---|
| 1 | Class menu dead at map load | done | round settings re-checked, pick window, clicks: `CONFIG.ROUNDCFG`, `CLICK_MENU` |
| 2 | Stuck beside the temple's south stair | done | `MV_GHAT_GLACIS`; play check finds no stuck spot |
| 3 | SUPPORT with P90 or M249 | done | M249 on both sides, `CONFIG.KITS.mg` |
| 4 | Faster take-off and climb | done | `HELI.SPOOL` 2.0, `TW_MAX`; HELI_SIM.md "Issue 4" |
| 5 | No T helipad, no H | done | `helipad_t`, `windsock_t` |
| 6 | Empty area west of the T spawn, two pads | done | command post and munitions reserve, `MV_PT9_PADS` |
| 7 | Second helicopter under 200 tickets | done, widened | also when 100 tickets behind: `HELI.SECOND` |
| 8 | Sign in the path | done | `MV_SIGN_OFFROAD` |
| 9 | Cart, pots, huts lack detail | done | rebuilt with the 48 village and base models |
| 10 | Bunker south of the bridge can't be entered | done | door 58 u, passage kept free; the play check walks in |
| 11 | Shrink the two empty corners | done | `MV_FOOT_CORNERS`; helicopters still fly there |
| 12 | Ten more visual improvements | done in number, not judged in game | rounds 6-8, section 2 |
| 13 | Real performance test in CS2 | **open** | recipe in `monsoon_perf/REPORT.md` and TESTING_MONSOON.md |
| 14 | Khmer lintels, rice rows | done | `MV_KHMER_LINTEL`, `MV_RICE_ROWS` |
| 15 | Safe spawns, fences | done; two sight targets missed | perimeters, nets, `SPAWNSAFE`; T spawn seen from 7 rock-top spots (target 0), 312 places in the US base with a long line (target 60) |
| 16 | Less reason to snipe from the CT base | done as rules; the sight lines are still there | `FALLOFF`, `NO_REWARD` |
