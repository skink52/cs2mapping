#!/bin/sh
# Regenerate the 3D zombie-view frames (lab only; nothing here touches build/, the CS2 install or tools/zviews.py).
#   zvlib.py   Blender helpers: swept-tube / ellipsoid mesh builder, voxel fuse, numpy noise, skin/fire shaders, camera, lights
#   imp_arm.py imp (TROO) arm + hand + claws + bone spurs, and the BAL1-style fireball
#   worm.py    flesh worm (SARG) mouth: lobes, lip roll, teeth, feelers
#   skull.py   deadflare (SKUL) orb, legs, flame tongues, sparks
#   frames.py  the 14 poses / scenes      render.py  Blender driver      post.py  downscale + PLAYPAL + crop + sheets
# Final render: 1280x960 (4x the 4:3 view), 48 samples, CPU, about 25 min on 12 threads; drafts: --res 640 --samples 24 (~4 min).
cd "$(dirname "$0")"
python C:/source1/cs2port/autoport/watchdog.py --label "zviews render" --expect 1500 --heartbeat 30 --stall 300 --max 4500 \
  --log wd_final.log -- "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python render.py -- \
  --res 1280 --samples 48 --out renders
python post.py --renders renders --out out --sheet sheet.png      # ~2 s: out/*.png + out/offsets.json, sheet.png, sheet_ingame.png, strip_*.png
