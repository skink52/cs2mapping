# mg_coldfront: from layout to a map in CS2

AI-generated (Claude). Times marked (guess) have no measurement yet. Never run these from `C:\source1`. A compile, CS2 or a deploy needs a slot.

```
WD=C:/source1/cs2port/autoport/watchdog.py ; MG=C:/source1/cs2port/autoport/memgate.py ; R=C:/source1/cs2mapping
A="C:/source1/links/content_addons/mg_coldfront"
```
1. **Map** (no CS2, 285 s, 1.6 GB): `python $WD --label gen --expect 285 --heartbeat 60 --stall 300 --max 1200 --log run.log -- python $MG --need 3 --label gen -- python tools/gen/run_gen.py --layout data/layout_blockout.json --out <gen>/out`.
   Two red lines are known and harmless (one wall, one cover piece without a place; six terrain slivers).
2. **Stage** (30 s): `python tools/make_addon.py --gen <gen>/out`: script from the same layout, HUD, sound events, api check, dry run of the copy. With `--apply` it copies.
   Held while CS2's tools or a compile has the addon.
3. **Compile the parts**: `python $R/tools/rcompile.py asset --force --log out/rc_assets.log` + script, `panorama/**/*.xml`, `*.css`, `*.png`, `soundevents/*.vsndevts`, `maps/mg_coldfront_3dskybox.vmap` last as a map.
4. **Compile the map**: `python $WD ... --watch out/rc.log -- python $R/tools/rcompile.py map "$A/maps/mg_coldfront.vmap" --preset nav --navcheck --log out/rc.log` (no baked light, about 5 min, guess).
   With light: `--preset full`. Read the log for `DELETED` and errors, not only the last line. Nav areas: 8,000 at most.
5. **Look at it**: `K4_ADDON=mg_coldfront python lab/tools/lab_session.py --launch --load` (needs `-tools` for a loose addon; `-dx11`, no `-gpuraytracing`).
6. **Script cost**: `K4_ADDON=mg_coldfront python lab/tools/server_cost.py`: a server of our own, map copied to `game/csgo/maps` with the script inside, taken away afterwards. Read the script's own `perf:` lines.
