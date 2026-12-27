# slot.sh look <name> | up | build | cube     one step at a time, each under the watchdog
cd /d/work/terrortrain; WD="python C:/source1/cs2port/autoport/watchdog.py"
case $1 in
look) $WD --label "terrortrain look $2" --expect 240 --heartbeat 60 --stall 400 --max 900 --log D:/work/terrortrain/log/look_$2.log -- bash -c "cd /d/work/monsoon_pt9/ingame && bash one.sh ttt_terrortrain ttt_terrortrain D:/work/terrortrain/c_look.txt" ; R=$(ls -td /d/work/monsoon_pt9/ingame/runs/*/ | head -1); mkdir -p out/shots_$2; find $R -name "*.jpg" | while read f; do cp "$f" out/shots_$2/; done; cp /d/work/monsoon_pt9/ingame/out.txt out/shots_$2/out.txt; ls out/shots_$2 | tr '\n' ' '; grep -E "frames:|CLOSED|FAILED|ERR|blocked" out/shots_$2/out.txt | cut -c1-140;;
up) $WD --label "terrortrain x4" --expect 420 --heartbeat 60 --stall 300 --max 1500 --log D:/work/terrortrain/log/up.log -- python tools/up.py run; $WD --label "terrortrain pbr" --expect 120 --heartbeat 60 --stall 300 --max 900 --log D:/work/terrortrain/log/pbr.log -- python tools/up.py pbr; bash tools/stage.sh | tail -1;;
esac
