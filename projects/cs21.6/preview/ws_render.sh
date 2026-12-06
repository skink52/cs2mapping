#!/bin/sh
# Renders the Workshop shots in preview/workshop_shots.json for one map: sh preview/ws_render.sh <map> [W H SS]
# Needs out/<map>/addon (build_all) and builds preview/ws_<map> (scene) if missing. Writes build/ws/<map>_<k>.png and, at full
# size (W 1920 or more), the icon shot (the "icon" entry, fov +8) as build/ws/<map>_icon_0.png at 1024x1024.
set -e
M=$1; W=${2:-960}; H=${3:-540}; SS=${4:-1}
[ -f preview/ws_$M/scene.json ] || python3 preview/scene.py out/$M/addon/maps/cs16_$M.vmap out/$M/addon preview/ws_$M
mkdir -p build/ws
SPECS=$(python3 -c "import json,sys; print(json.dumps(json.load(open('preview/workshop_shots.json'))[sys.argv[1]]))" $M)
CAMS=$(python3 preview/ws_cams.py preview/ws_$M "$SPECS")
python3 preview/ws_shot.py preview/ws_$M out/$M/addon build/ws/$M "$CAMS" $W $H $SS
if [ "$W" -ge 1920 ]; then
  ICON=$(python3 -c "
import json,sys; J=json.load(open('preview/workshop_shots.json')); m=sys.argv[1]
s=dict(next(x for x in J[m] if x['name']==J['icon'][m])); s['fov']=min(90,s.get('fov',75)+8); print(json.dumps([s]))" $M)
  python3 preview/ws_shot.py preview/ws_$M out/$M/addon build/ws/${M}_icon "$(python3 preview/ws_cams.py preview/ws_$M "$ICON")" 1024 1024 $SS
fi
