# mg_coldfront: from layout to a map in CS2

AI-generated (Claude). Order of a full build with our own models and materials. Steps 0 to 6 need no CS2 and write nothing into it; steps 7 to 10 need a slot from the management session.
Never run these from `C:\source1`. Times: "measured" is from this PC, "(guess)" is not. Everything our own content does is **checked offline**: no `.vmdl` or `.vmat` of ours but the West tank has been in CS2.

```
cd C:/source1/cs2mapping/projects/coldfront-cs2
WD=C:/source1/cs2port/autoport/watchdog.py ; MG=C:/source1/cs2mapping/autoport/memgate.py ; R=C:/source1/cs2mapping ; G=D:/work/warfare3/gen/v12/out
A="C:/source1/links/content_addons/mg_coldfront"
```

## Without CS2

0. **What is built once** (only when its source changed). Results lie in `D:/work/warfare3/`, never in the repo.
   - Ground and town materials: `python tools/gen/ground_own.py` -> `own/ground/out` (107 materials) and `own/ground/own.json`. Without that file the stock table stays.
   - House kit: its pictures by the kit's own `build.py`. The kit **with our changes** is `own/houses/src/projects/coldfront-cs2/models/houses`; `models/houses` in the repo wins when it is there, `COLDFRONT_HOUSES` over both.
     The 72 trim models and 113 materials themselves are written by step 2 into `own/houses/out`.
   - Gunships, AA guns, tanks: `models/<kind>/build.py`. The stage takes both tanks and their `parts.json` from `D:/work/warfare3/models/tanks/out`: copy a finished build (`w4/out/cf_tank_w`, `e4/out/cf_tank_e`) there. Soldiers: `docs/SOLDIERS.md`. Launchers: `docs/LAUNCHER_HANDS.md`.
   - Radar, after every change of the layout or of walls, houses, cover: `python tools/make_radar.py --fresh` -> `own/ui`.
1. **Stage our models**: `python tools/own_addon.py` -> `D:/work/warfare3/stage/own_addon`. **Before** the generator: it takes a tank, gunship, gun or rack of ours only when all its parts are staged (else the stand-in, with a note), and soldiers only from there.
2. **Map** (5.5 to 6 min measured, 13 on a busy PC; 2.1 GB):
   `python $WD --label gen --expect 600 --heartbeat 60 --stall 1800 --max 7200 --log D:/work/warfare3/gen/v12/gen.log -- python $MG --need 3 --label gen -- python -u tools/gen/run_gen.py --layout data/layout_blockout.json --look full --own --out $G`
   Wanted: `0 red`. Leave `--own` out for stock stand-ins, `--look full` too for the grey map. The same command twice gives the same bytes.
3. **Bots' paths**: `python tools/nav_flood.py $G/mg_coldfront.vmap`, wanted: `cut off: none`. (`--fix` rewrites `data/nav_open.json`: only on purpose, then step 2 again.)
4. **Stage again and check every name**: `python tools/own_addon.py --gen $G`. The generator writes house models and materials, so the stage of step 1 is out of date now. Wanted: `Every name is there once`. Writes `stage/own_compile_list.txt` (pictures, materials, then models).
5. **Put the addon together** (writes nothing into CS2): `python tools/make_addon.py --gen $G --vmap-base f71ec578 --vmap-base 604701bf` (why: step 7): script from the same layout, HUD, sound events, our content, radar overview (game side), API check, dry run of the copy.
   It stops when the map names a file of ours that is not staged, when a machine is half ours, or when the layout is not the map's.
6. **Tests and cost**: `python test/test_own_addon.py`, `python test/test_export_layout.py`, `python test/gen/test_loose.py`, `node test/mock.mjs all`, `node test/test_tank.mjs`, `test_tank_core.mjs quick`, `test_gunship.mjs`, `test_weapons.mjs`, `test_review1.mjs`, `test_machines.mjs`,
   `node --jitless test/test_hud.mjs`, `node test/test_shop_looks.mjs <catalogue> $G/mg_coldfront_entities.json` (every uniform on sale is loaded by the map and worn once), `sh $R/create/test/tscheck.sh D:/work/warfare3/stage/addon/maps/scripts/mg_coldfront.js`; `python $R/tools/perfcheck.py $G/mg_coldfront.vmap`; pictures: `python test/gen/ground_view.py $G/mg_coldfront.vmap --out <folder>`.
   `python test/gen/test_ground.py <map>` needs a map made **without** `--own` (`--look full` alone, the shapes are the same): with our materials it finds no ground, says so and still ends with 0; without an argument it tests an old map.
   Result of 23 Dec: all green but one of 517 mock checks, `full10` (at least 4 rockets in a round of ten players; 3 were fired). It turned red with the tank change `0e06f25c`, not with the map.

## In a slot

7. **Copy**: step 5 with `--apply --vmap-base f71ec578 --vmap-base 604701bf`. Those are the CRC32 of the two maps in the addon now (our v7, put there from another folder). Without them the copy stops with exit 5, on purpose: before, it kept the OLD maps without a word and the compile would have built them. If the addon's maps have changed since, exit 5 comes back: find out who edited them (Hammer?) before giving a new number. After this deploy the numbers are no longer needed.
   Held while CS2's tools or a compile has the addon. `--debug` puts the test script in; put the normal one in before anybody plays.
   Before a map build: `python ../../create/refcheck.py $G/mg_coldfront.vmap $G/mg_coldfront_3dskybox.vmap --addon <game addon folder>` (wanted: 0 broken): are the textures of every stock model still in CS2?
8. **Compile**: `python tools/compile_addon.py` shows the steps, `--go` does them: `own` (our content in lots of 60, only what changed), `parts` (script, HUD, sounds, sky picture), `sky`, `map`. One alone: `--only own`.
   - **First time: one file of each kind by hand** before the whole list, because the compiler has never seen these forms: `python $R/tools/rcompile.py asset "$A/materials/<...>/cf_house_glass.vmat" --force`, then one ground blend, one overlay, one house, a gunship body (body groups, skins), an AA base, a soldier.
   - `--preset nav`: no baked light, 446 s measured. `--preset full`: baked light, about 57 min measured on 23 Dec; the houses and materials of ours were not in it.
   - The sky and the map wait until every material and model of the lists has its compiled file.
   - Read the log for `DELETED` and errors, not only the last line. Nav areas: 8,000 at most.
9. **Look**: `python lab/tools/cf_look.py --launch --onscreen --fps`. What to look at first: `NOTES.md`.
10. **Script cost**: `python lab/tools/cf_server.py --go --bots 64`: a server of our own, taken away afterwards. Read the script's `perf:` lines.
