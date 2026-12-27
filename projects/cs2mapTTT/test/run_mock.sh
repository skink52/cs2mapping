#!/bin/sh
# usage: sh test/run_mock.sh [path to cs2mapping root, default ../..] [extra mock options]
CM=${1:-../..}; [ $# -gt 0 ] && shift
D=$(cd "$(dirname "$0")/.." && pwd); T=$(mktemp -d)
echo '[{"name":"ttt_hud","cls":"custom_hud_layout","origin":[0,0,0],"angles":[0,0,0]},{"name":"ttt_params","cls":"info_map_parameters","origin":[0,0,0],"angles":[0,0,0]},{"name":"ttt_body_tpl","cls":"point_template","origin":[0,0,0],"angles":[0,0,0]},{"name":"crate1","cls":"prop_physics","origin":[50,0,0],"angles":[0,0,0]}]' > "$T/ents.json"
JS="$D/addon/maps/scripts/ttt.js"; HUD="$D/addon/panorama/layout/custom_game/ttt_hud.xml"
sh "$CM/create/test/tscheck.sh" "$JS" || exit 1
# the class HudPack inside ttt.js is create/hudpack.js
node -e "const f=require('fs'),r=(p)=>f.readFileSync(p,'utf8').replace(/\\r\\n/g,'\\n'),s=r(process.argv[1]),a=s.indexOf('HUDPACK_BEGIN'),i=s.indexOf('\\n',a)+1,j=s.indexOf('// HUDPACK_END');if(a<0||s.slice(i,j)!==r(process.argv[2])){console.log('FAIL: HudPack in ttt.js differs from create/hudpack.js');process.exit(1)}" "$JS" "$CM/create/hudpack.js" || exit 1
# everybody reads his own role, nobody a secret; the HUD entity stays under its limit with everybody on Tab; nothing of a watched player's HUD stays
{ cat "$JS"; echo 'globalThis.__ttt = { players, get phase() { return phase; } };'; } > "$T/ttt_state.js"
# one HUD entity (a map as it was) up to 24 players, 16 copies (ents64.json) for more
for o in "ents.json players=12 seconds=400 seed=3" "ents.json players=24 seconds=400 seed=5 churn" "ents64.json players=40 seconds=400 seed=4 churn" "ents64.json players=64 seconds=300 seed=6 unassigned"; do
  echo "== roles $o"; node "$CM/create/test/mock_point_script.mjs" "$T/ttt_state.js" "$D/test/"$o held noinputs=ttt:server,ttt_server hud="$HUD" scenario="$D/test/roles.mjs" | grep -E "^roles|^OK|ERRORS|PROBLEMS|^  " | grep -v "script time" | head -16 | cut -c1-260; done
# who takes over a slot starts fresh, however CS2 tells it (a bot's OnPlayerConnect has no player; barejoin: nobody's has one)
for o in "seed=3" "seed=4 barejoin" "seed=5 resetfirst"; do echo "== slots change hands, $o"; node "$CM/create/test/mock_point_script.mjs" "$T/ttt_state.js" "$D/test/ents64.json" players=16 seconds=300 $o held noinputs=ttt:server,ttt_server hud="$HUD" scenario="$D/test/slots.mjs" | grep -E "^slots|^OK|ERRORS|PROBLEMS|^  scenario" | head -12 | cut -c1-260; done
echo "== a death without a damage event; too few players"; { cat "$JS"; echo 'globalThis.__ttt = { players, get phase() { return phase; }, get bodies() { return bodies; } };'; } > "$T/ttt_deaths.js"
node "$CM/create/test/mock_point_script.mjs" "$T/ttt_deaths.js" "$T/ents.json" players=4 seconds=400 seed=3 held noinputs=ttt:server,ttt_server hud="$HUD" scenario="$D/test/suicide.mjs" | grep -E "^scenario|^OK|ERRORS|PROBLEMS|^  scenario" | cut -c1-260
for n in 12 24; do echo "== HUD size, one entity, $n players"; node "$CM/create/test/hudsize.mjs" "$JS" humans watch names=31 press=2048 limit=13500 -- node "$CM/create/test/mock_point_script.mjs" {script} "$T/ents.json" players=$n seconds=600 held churn noinputs=ttt:server,ttt_server || exit 1; done
node "$CM/create/test/hud64.mjs" "$D" seconds=300 || exit 1
node "$CM/create/test/hudstuck.mjs" suite="$D/test/hudstuck.json" || exit 1
for o in "players=16 seconds=900 seed=5 held churn" "players=24 seconds=900 seed=9 silent unassigned resetfirst" \
         "players=64 seconds=600 seed=2 held churn hudwipe" "players=24 seconds=400 seed=7 held churn barejoin" "players=8 seconds=300 warmup norespawn" "players=2 seconds=200"; do
  echo "== $o"; node "$CM/create/test/mock_point_script.mjs" "$JS" "$T/ents.json" $o noinputs=ttt:server,ttt_server hud="$HUD" "$@" | grep -E "^rounds|^script time|^OK|ERRORS|PROBLEMS" || exit 1
done
for f in "$D"/maps/*.json; do
  [ -f "$f" ] || continue; m=$(basename "$f" .json)
  sed "s|{\"$m\":|{\"mock_map\":|; s|,\"$m\":|,\"mock_map\":|" "$JS" > "$T/map_$m.js"
  echo "== map data $m (autoents)"; node "$CM/create/test/mock_point_script.mjs" "$T/map_$m.js" players=16 seconds=600 seed=3 held churn autoents noinputs=ttt:server,ttt_server hud="$HUD" | grep -E "^OK|ERRORS|PROBLEMS" || exit 1
done
# server off switch: a server TTT plugin sends ttt:server. Before the script starts (SERVER_WAIT), it must never touch the server;
# mid-game, it must hand players back and stop without errors.
echo "== server plugin at load"
out=$(MOCK_VERBOSE=1 node "$CM/create/test/mock_point_script.mjs" "$JS" "$T/ents.json" players=16 seconds=300 seed=4 held churn noinputs=ttt:server,ttt_server fire=ttt_server@1 hud="$HUD") || { echo "$out" | tail -20; exit 1; }
echo "$out" | grep -q "ttt.js is off" || { echo "FAIL: no off message"; exit 1; }
# only the plugin channel (echo ttt_srv_hello at load, echo ttt_srv_msg for map messages) may reach the server while switched off
echo "$out" | grep -E "^Instance calls:" | grep -oE "ServerCommand [A-Za-z_]+ x" | grep -vE "ServerCommand (ttt_srv_|echo)" | grep -q . && { echo "FAIL: ServerCommand while switched off"; exit 1; }
echo "$out" | grep -E "^EntFire:" | grep -q "ttt_" && { echo "FAIL: map relays fired while switched off"; exit 1; }
echo "$out" | grep -E "^OK" || exit 1
m="$D/maps/ttt_minecraft.json"; [ -f "$m" ] || m=$(ls "$D"/maps/*.json 2>/dev/null | head -1)
if [ -n "$m" ]; then m=$(basename "$m" .json)
  echo "== server plugin mid-game ($m map data)"
  out=$(MOCK_VERBOSE=1 node "$CM/create/test/mock_point_script.mjs" "$T/map_$m.js" players=16 seconds=400 seed=6 held churn autoents noinputs=ttt:server,ttt_server fire=ttt:server@200 hud="$HUD") || { echo "$out" | tail -20; exit 1; }
  echo "$out" | grep -q "\[ttt\] started" || { echo "FAIL: never started"; exit 1; }
  echo "$out" | grep -q "ttt.js is off" || { echo "FAIL: no off message"; exit 1; }
  echo "$out" | grep -E "^OK" || exit 1
fi
