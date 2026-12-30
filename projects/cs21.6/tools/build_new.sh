#!/bin/sh
# A further cs16_<map> from an installed one (30 Dec 2026: inferno, aztec): everything that is the same on all maps (guns with their skins, players, sounds,
# HUD pictures, vdata) is copied from the content folder of cs16_dust2, so all maps carry the same bytes; the map, its materials, radar, loading screens, HUD
# style sheet and script are made here. build_all.sh makes the shared parts from the 1.6 install instead (hours of model fitting).
# usage: tools/build_new.sh <Half-Life dir> <CS2 dir> <map>        -> out/<map>/addon, out/<map>/game; then compile
set -e
HL="$1"; CS2="$2"; K="$3"; cd "$(dirname "$0")/.."
NAME="cs16_$K"; O="out/$K"; FROM="$CS2/content/csgo_addons/cs16_dust2"; [ -d "$FROM/models" ] || { echo "cs16_dust2 is not installed"; exit 2; }
export CS16_MAPS="$K" CS16_STACK=1 CS16_VOXEL=24 CS16_OUT="$O/addon" CS16_MAP_NAME="$NAME"
rm -rf "$O/addon" "$O/game"; mkdir -p build "$O/addon/_gen" "$O/addon/materials" "$O/addon/panorama/images" "$O/game"
for d in models sounds soundevents scripts postprocess; do cp -r "$FROM/$d" "$O/addon/"; done
cp -r "$FROM/materials/models" "$O/addon/materials/"; cp -r "$FROM/panorama/images/custom_game" "$O/addon/panorama/images/" ; cp "$FROM/_gen/sounds.json" "$O/addon/_gen/"
T="$CS2/content/csgo_addons/$NAME/maps/$NAME.vmap"; [ -f "$T" ] || T="$FROM/maps/cs16_dust2.vmap"
python3 tools/convert_map.py "$T" "$HL/cstrike" "$HL/valve" "$O/addon" "$O/addon/maps/$NAME.vmap"
python3 ../../tools/mapsanity.py "$O/addon/maps/$NAME.vmap" --light
python3 preview/scene.py "$O/addon/maps/$NAME.vmap" "$O/addon" preview/build
python3 preview/shot.py build/load_$NAME "$(python3 tools/shots.py "$O/addon/_gen/maps.json")" 1920 1080
python3 tools/loading.py "$O/addon/maps/$NAME.vmap" "$O/addon" "$O/game" build/load_${NAME}_0.png build/load_${NAME}_1.png build/load_${NAME}_2.png
python3 tools/hud.py "$HL/cstrike" "$O/addon"
node tools/build.mjs
node test/core_test.cjs
node test/mock_cs2.mjs 64 300
