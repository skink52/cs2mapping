# Soldiers

AI-generated (Claude) for skink52, 23 Dec 2026. Status: **converted, judged, mended; checked in pictures of our own renderer. Not compiled, not seen in game.**
Private server only. Models, textures and pictures stay out of git; everything is in `D:/work/warfare3/soldiers` (this file is the only part in the repo). Copy, compile and first look in CS2: `D:/work/warfare3/soldiers/HANDOVER.md`.

West Germany with one US gunner is CT, East Germany with Warsaw Pact tank crew is T. Eight men a side; none is used by mg_monsoon or mg_trenchwarfare.

## Sources

No item states a licence. Only these four may be downloaded (DECISIONS.md, 6).

| Workshop item (Garry's Mod) | Used for | Credits on the page |
|---|---|---|
| 1567521068 East / West German Playermodels | 13 men | community mod for Arma II; Simkas (port), J. Jonah Jameson, Michael Conway, Kryptonite (rigging) |
| 726970352 Gulf War / Cold War American soldiers | `cf_west_gunner` | converted from Simkas' ragdolls |
| 3315559799 Warsaw Pact Tank Crew | `cf_east_crew`, `cf_east_gunner` | models by Kally (item 206717661) |
| 3356290110 Cold War / 90s Russian soldiers | the shop's East uniforms | original item 258449023 |

## The cast

Triangles: near / from about 580 u / from about 1,870 u (1080p). Textures: all the near model uses (how many only it uses). Model: source DMX + vmdl. Textures MB: a guess for the compiled files, from monsoon's measured 0.53 MB a megapixel; in brackets what this man alone adds.

| Slug | Vertices | Triangles | Materials | Textures | Model MB | Textures MB | Hit cover head / chest / stomach % | Look |
|---|---|---|---|---|---|---|---|---|
| `cf_west_rifle_1` | 10009 | 15523 / 3104 / 1397 | 7 | 17 (3) | 2.2 | 8 (1.2) | 96 / 96 / 82 | camouflage cover with net |
| `cf_west_rifle_2` | 8310 | 13319 / 2663 / 1198 | 7 | 18 (4) | 1.9 | 8 (1.3) | 96 / 97 / 96 | plain steel helmet, belt and straps only |
| `cf_west_rifle_3` | 9407 | 14794 / 2957 / 1331 | 7 | 17 (2) | 2.1 | 8 (1.1) | 96 / 97 / 84 | green cover, rolled sleeves, holster |
| `cf_west_rifle_4` | 9686 | 15058 / 3011 / 1355 | 7 | 18 (4) | 2.1 | 8 (1.3) | 96 / 97 / 82 | netted helmet, beard |
| `cf_west_support` | 10339 | 15997 / 3199 / 1438 | 7 | 17 (2) | 2.2 | 8 (1.1) | 96 / 95 / 94 | pack, beard |
| `cf_west_sniper` | 8365 | 13450 / 2689 / 1210 | 7 | 17 (3) | 1.9 | 8 (1.6) | 95 / 97 / 96 | field cap |
| `cf_west_crew` | 7807 | 12600 / 2519 / 1134 | 7 | 18 (4) | 1.8 | 9 (2.1) | 97 / 97 / 96 | black beret, rolled sleeves |
| `cf_west_gunner` | 6634 | 10373 / 1924 / 865 | 7 | 15 (14) | 1.5 | 4 (4.2) | 98 / 97 / 90 | US woodland, cap |
| `cf_east_rifle_1` | 9674 | 15172 / 3033 / 1365 | 7 | 16 (1) | 2.1 | 8 (0.5) | 99 / 98 / 84 | netted flat helmet, bread bag |
| `cf_east_rifle_2` | 8032 | 12907 / 2580 / 1160 | 7 | 16 (1) | 1.9 | 7 (0.5) | 98 / 98 / 95 | plain flat helmet, rolled sleeves, belt only |
| `cf_east_rifle_3` | 9595 | 15147 / 3028 / 1362 | 8 | 18 (1) | 2.1 | 8 (0.5) | 99 / 98 / 84 | netted helmet, fur collar, gloves |
| `cf_east_rifle_4` | 8843 | 14137 / 2826 / 1272 | 7 | 16 (1) | 2.0 | 7 (0.5) | 98 / 98 / 96 | light gear, beard |
| `cf_east_support` | 10518 | 16455 / 3290 / 1480 | 7 | 16 (1) | 2.2 | 7 (0.5) | 98 / 95 / 95 | pack |
| `cf_east_sniper` | 8181 | 13114 / 2621 / 1180 | 7 | 15 (1) | 1.9 | 7 (0.5) | 99 / 98 / 95 | side cap, fur collar |
| `cf_east_crew` | 6168 | 9574 / 1875 / 842 | 9 | 20 (8) | 1.4 | 4 (1.6) | 96 / 95 / 95 | black padded tank helmet |
| `cf_east_gunner` | 6453 | 9511 / 1867 / 840 | 9 | 20 (8) | 1.5 | 4 (1.3) | 98 / 99 / 96 | sand overall, goggles |


Together: 89 materials (16 of them for the distance), 118 textures (73 megapixels), 86 MB of source, **about 38 MB of compiled textures plus a few MB of models** (guess; monsoon ships 87 MB).
The stomach figure is from before the boxes of the men with belly pouches were widened (below).

## How they were made

`pipeline.py`, mode shadow (docs/creation/gmod-playermodels.md), from recoloured copies. In order, all in the work folder, `python -I`:
`extract_all.py`, `recolour.py`, `fix_palm.py`, `fix_rhand.py`, `fix_rhand_west.py`, `make_catalog.py`, `pipeline.py catalog_coldfront.json --no-download --jobs 3`, `build_addon.py` (runs `mend.py`, `make_arms.py`, `build_coldfront.py`, `make_lods.py`, `check_addon.py`). Every check and picture: `look/all.py`.

- **Colour** (`recolour.py`): as shipped the two armies were 5.7 Lab apart. West coats are green, East coats light straw (jacket `B59F78`, tank overalls `A59069` / `9D8A62`).
- **Left hand of the East Germans** is folded inside out in the item: replaced by the West German's (`fix_palm.py`).
- **Right hand:** the heel of the palm followed the little finger and flared out in a fist, re-weighted (`fix_rhand.py`). On the seven West Germans the thumb was a club and the fist stayed open: they have the East German's right hand now, wrist included (`fix_rhand_west.py`).
- **Tint:** coat and trousers of each German differ by up to 6 % (`g_vColorTint` in the vmat, table `TINT` in `build_addon.py`). `cf_west_rifle_2` and `cf_east_rifle_2` wear belt gear only.
- **`mend.py`:** crotch web of the three men from other items (weights, and the dark patch in the texture), the tank belts moved out of the cloth, spade handles tilted back and shortened, the slot under the East pack's lid closed, zero-area triangles removed.
- **US gunner:** 3 % bigger (eyes 62.7 u, West Germans 62.4), lighter cloth, less red skin.
- **Eyes** stared (pale, small iris): iris 1.2 times larger and darker, whites greyer.
- **Shared once:** `materials/models/player/gmod/cf_shared`, 2048 x 1024 at most (the coats). Flat roughness pictures are a number, unused texels carry the nearest used colour.
- **Distance models** (`make_lods.py`, Blender): 20 % and 9 % of the triangles, one material and one 512 sheet a man, so a far man is one draw instead of 7 to 9. Same form as trenchwarfare's soldiers, which compile with theirs.
- **First-person arms:** every man has his own hands and sleeves. Since 24 Dec 2026 the hands and gloves are fitted to CS2's own finger joints (`hands/tools/build_coldfront.py` in the work folder, called by `build_addon.py` after `make_arms.py`):
  before, fingers kept the source rig's places and sat up to 1.6 u from CS2's knuckles; now 0.68 u at most (measured on 5 of the 16 men over 77 of CS2's clips). Not compiled, not seen in CS2. The old files: `old/fp_before_hands_24dec`.
- **Hit boxes** hang on CS2's own joints. For the seven men with belly pouches the box at belly height (`spine_0`) is 15 % thicker and 60 % longer (`hit_widen.json`, chosen by `look/boxes.py`).
- **No jiggle bones**, so no cloth crash is expected; `clothcheck.py` must confirm it on the compiled files.

`fpview.py` draws the inside of the arms (its `FRONT = 'cw'` should be `'ccw'`: the meshes, Valve's too, are counter-clockwise). `fp_sheet.py` in the work folder sets it right. The shared tool is not changed.

## Measured (our own renderer, planned light and fog)

Lab distance between a West and an East man, all pairs. Under 10 is hard to tell apart.

| | 1,000 u: mean (worst pair) | 2,000 u |
|---|---|---|
| open light | 14.0 (10.6) | 12.8 (9.8) |
| open, red-green colour blind | 13.1 (9.5) | 12.2 (8.9) |
| shade | 10.9 (8.3) | 9.3 (7.1) |
| shade, colour blind | 10.2 (7.4) | 8.9 (6.4) |

- Against the ground in the open at 1,000 u: East 13 to 30 everywhere. West 12 or more on grass, earth, sett and ballast, but **8 to 10 on the slab road**. In shade West falls to 6 to 7 on slab, East to 8 to 10 on bank stone.
- Outside the hit boxes, rifle pose: 8 to 14 % of the body (stock agent 12 %). West Germans crouching 16 to 20 %, mostly hands and forearms.
- The seven men with pouches: of the shots at the belly 2.2 % hit no box (4.6 % before the change); of the shots at the legs 4.2 % count as stomach (3.8 % before). The judges' setting, pelvis box widened too, had made that 9.1 %.
- Distance models: 95 % of the surface within 0.4 to 0.7 u (first) and 0.5 to 1.5 u (second) of the full body.
- Tank belts: under 2 % sunk in the bind pose; in motion up to 7 % of the points of `cf_east_crew`, not visible in the pictures.

## Putting them in the map

`tools/own_addon.py` collects `soldiers/addon`, `make_addon.py --apply` copies, `compile_addon.py --go --only own` compiles. **One man first**, `clothcheck.py` after; steps in HANDOVER.md.
The lists in `src/03_cfg_class.js` are filled (loop over `cf_<west|east>_<role>`), the two gunners included. A model is only used when a `cf_cache_<n>` prop holds it.

## The shop's uniforms (27 Dec 2026)

19 more men, sold by the server's shop, not by the map: nine West (`cfw*`), ten East (`cfe*`). Source files, tools, pictures and the full table: `D:/work/warfare3/uniforms/README.md`. **Not compiled, not seen in CS2** (the v18 build of 27 Dec stopped on one picture, mended since: NOTES.md). Ids and classes: [SERVER_HOOKS.md](SERVER_HOOKS.md).
West stays green, East yellow (the snow sniper is white on purpose; the tank ace is black with much sand, skink52's choice). Each has one thing you know him by: skull helmet, gas mask, beret, crossed belts, armour, medals. No red cross, no gore, no forbidden signs.

- **Built, then judged by somebody who did not build them**, up to four rounds. What the numbers missed and eyes found: cloth that opens under a raised arm, straps that sink into the jacket only while aiming, a mask that floats off the cheek from the side, holes in the distance models. Bind pose looks right in all of these.
- **Look-through is measured**, near and far models apart (`kit/seethrough.py`): the triangle reducer opens loose patches. One closed jacket survives it; patches sewn under an arm do not.
- Same skeleton, hit boxes, first-person hands and three distance models as the class men; no cloth, no jiggle bones. About 114 MB compiled for all (an estimate; the limit is 120).
- **In the map:** `uniforms/ship.py` makes a fixed copy of what the 19 name (`uniforms/ship/addon`), `tools/own_addon.py` takes that; `tools/gen/play.py` hangs one `cf_cache_<n>` prop for each staged one. The script has no list of its own: the plugin announces what is on sale (`src/29_skins.js`). Shop lines: `D:/work/warfare3/uniforms/catalog_lines.json`.
- Sources: the four items above, and three men of the converted library (`marine_aviator`, `kf_survior_gasmask`, `mgs_tps_soviet_soldier`).

## Still open

- **In game, everything:** compile, the step to the distance models, coat colours and tint under the map's light, eyes, first-person arms, real weapons in the hands, ragdoll.
- **Cost with 64 men.** Every man has 141 animation constraints, a stock agent 16. Never measured: 64 bots with these against 64 with stock agents.
- West on the slab road and both sides in shade stay under 10 Lab. A lighter West coat would cost the distance between the sides.
- Both support men: the chest boxes grew over the pack, so a shot in the pack counts as a chest hit.
- All 13 Germans share one head shape. They differ by face texture, headgear, sleeves and gear.
- No NATO tank suit or flight helmet in the four items: the West crew wears a beret.
- Small things left: a bright speck at the crotch seam of the tank men in a deep crouch; the spade handle shows a slight kink; small West German flags on the sleeves.
