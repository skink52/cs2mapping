#!/bin/sh
# Builds everything from your own installs into out/addon (content) and out/game (game folder files).
# usage: tools/build_all.sh <Half-Life dir> <CS2 dir (".../Counter-Strike Global Offensive")> [map]
#   no map:  mg_cs16, de_dust2 + de_train + de_nuke side by side       -> out/addon, out/game; template content/csgo_addons/mg_cs16
#   map:     cs16_<map> (dust2 | train | nuke), the 1.6 map once, up to 32 v 32 (CS16_STACK=2 in the environment: the map twice,
#            one copy far above the other, two 16 v 16 arenas, as until 6 Dec 2026 r8)
#            -> out/<map>/addon, out/<map>/game; template content/csgo_addons/cs16_<map>/maps/cs16_<map>.vmap if it exists
#               (keeps your Hammer edits outside the cs16_gen vis group), else mg_cs16's
set -e
HL="$1"; CS2="$2"; MAPKEY="$3"
cd "$(dirname "$0")/.."
if [ -n "$MAPKEY" ]; then
  NAME="cs16_$MAPKEY"; O="out/$MAPKEY"
  export CS16_MAPS="$MAPKEY" CS16_STACK="${CS16_STACK:-1}" CS16_VOXEL=24
else
  NAME="mg_cs16"; O="out"
fi
ADDON="$CS2/content/csgo_addons/$NAME"
TEMPLATE="$ADDON/maps/$NAME.vmap"
[ -f "$TEMPLATE" ] || TEMPLATE="$CS2/content/csgo_addons/mg_cs16/maps/mg_cs16.vmap"
[ -f "$TEMPLATE" ] || TEMPLATE="$CS2/content/csgo_addons/cs16_dust2/maps/cs16_dust2.vmap"     # mg_cs16 is retired
SNDEV="$ADDON/soundevents/soundevents_addon.vsndevts"
[ -f "$SNDEV" ] || SNDEV="$CS2/content/csgo_addons/mg_cs16/soundevents/soundevents_addon.vsndevts"
export CS16_OUT="$O/addon" CS16_MAP_NAME="$NAME"
mkdir -p build "$O/addon" "$O/game"
[ -x build/cliphull ] || [ -x build/cliphull.exe ] || gcc -O2 -o build/cliphull tools/goldsrc/cliphull.c -lm
[ -f build/soundevents_weapons.json ] || python3 tools/dump_soundevents.py "$CS2/game/csgo/pak01_dir.vpk" build weapons
python3 tools/sounds.py "$HL/cstrike" "$HL/valve" "$SNDEV" build/soundevents_weapons.json "$O/addon"
# 1.6 gun models (tools/weapons16_build.py, built once into CS16_WEAPONS, default out/weapons_build): copied in, named in the vdata
WEAP="${CS16_WEAPONS:-out/weapons_build}"; MODELS=""
if [ -f "$WEAP/weapons16_models.json" ]; then
  mkdir -p "$O/addon/models/weapons" "$O/addon/materials/models/weapons"
  rm -rf "$O/addon/models/weapons/cs16" "$O/addon/materials/models/weapons/cs16"
  cp -r "$WEAP/models/weapons/cs16" "$O/addon/models/weapons/"
  cp -r "$WEAP/materials/models/weapons/cs16" "$O/addon/materials/models/weapons/"
  MODELS="--models $WEAP/weapons16_models.json"
fi
# shot sounds through weapons.vdata (unique cs16.* events: no CS2 shot before the 1.6 one)
python3 tools/weapons_vdata.py "$CS2/game/csgo/pak01_dir.vpk" "$O/addon/soundevents/soundevents_addon.vsndevts" "$O/addon" $MODELS
python3 tools/convert_map.py "$TEMPLATE" "$HL/cstrike" "$HL/valve" "$O/addon" "$O/addon/maps/$NAME.vmap"
# lighting checks (7 Dec 2026, dark guns in sunlit places): probe tiles of at most 128 voxels an axis with their origins in the map,
# toolsskybox sky faces, no moondome faces. Stops the build on any; after the lighting build run tools/probecheck.py on the .vpk.
python3 ../../tools/mapsanity.py "$O/addon/maps/$NAME.vmap" --light
# loading screens: renders of the converted map(s)
python3 preview/scene.py "$O/addon/maps/$NAME.vmap" "$O/addon" preview/build
if [ -n "$MAPKEY" ]; then
  SHOTS=$(python3 tools/shots.py "$O/addon/_gen/maps.json")
else
  SHOTS='[{"x":-832,"y":-704,"z":196,"yaw":159,"pitch":0,"fov":85},{"x":3872,"y":1568,"z":-156,"yaw":270,"pitch":0,"fov":85},{"x":5264,"y":-5648,"z":-284,"yaw":180,"pitch":0,"fov":85}]'
fi
python3 preview/shot.py build/load_$NAME "$SHOTS" 1920 1080
python3 tools/loading.py "$O/addon/maps/$NAME.vmap" "$O/addon" "$O/game" build/load_${NAME}_0.png build/load_${NAME}_1.png build/load_${NAME}_2.png      # (27 Dec 2026: the installed screens of nuke and train are Workshop renders instead, docs/STATUS.md v0.2.4)
python3 tools/hud.py "$HL/cstrike" "$O/addon"
python3 tools/models.py "$HL/cstrike" "$CS2/content/csgo_addons/mg_mario_party/models/player/custom_player/kuristaja/octodad/cs2" "$O/addon" build/models
# ragdoll mass / damping / joint friction of the stock agent (else the bodies fly on death)
python3 ../../create/playermodels/ragdoll_fix.py --out "$O/addon" --root "$O/addon" "$O/addon/models/player/cs16"
# the third-person bodies again in the GMod converter's shadow mode (r18, 20 Dec 2026: 1.6 proportions, hit boxes on CS2's joints with
# the 95 / 80 % cover, stock ragdoll); the first-person arms stay models.py's 1.6 hands. CS16_SHADOW=0 keeps models.py's bodies.
if [ "${CS16_SHADOW:-1}" = 1 ]; then
  python3 tools/shadow16.py "$HL/cstrike" "${CS16_SHADOW_TEMPLATE:-C:/source1/playermodels/template}" build/shadow16 "$O/addon"
fi
node tools/build.mjs
node test/core_test.cjs
node test/mock_cs2.mjs 64 300
