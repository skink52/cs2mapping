cd /d/work/terrortrain; L=log/chain.txt; : > $L
python tools/apply.py build > log/s_build2.txt 2>&1; echo "$(date +%H:%M) build $?" >> $L
grep -E "OK |FAILED" log/build.log | tail -4 >> $L
python C:/source1/cs2port/autoport/watchdog.py --label "terrortrain cubemaps" --expect 240 --heartbeat 60 --stall 400 --max 900 --log D:/work/terrortrain/log/cube.log -- python D:/work/monsoon_pt9/ingame/k4/desk.py --name cube -- python C:/source1/cs2mapping/create/bake_cubemaps.py --addon ttt_terrortrain --go >> $L 2>&1; echo "$(date +%H:%M) cubemaps $?" >> $L
python C:/source1/cs2mapping/create/bake_cubemaps.py --addon ttt_terrortrain --check >> $L 2>&1
bash slot.sh look after2 >> $L 2>&1; python tools/shotsheet.py after2 ADEQRKBCGHJMFO out/a2.jpg 640 3; echo "$(date +%H:%M) ALL" >> $L
