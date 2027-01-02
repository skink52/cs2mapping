"""pack.py: what the riders of the motorbikes need, as a source of tools/own_addon.py: the two carriers with the riding poses (rigs.mjs) and the box over the seats that stops bullets.
  python models/bikes/rider/pack.py [--old]      runs families.py, check.mjs and rigs.mjs, then packs; --old also packs cfr_rig, the carrier of build v23 (carrier.mjs), for a script that still asks for it
AI-generated (Claude) for skink52."""
import os, shutil, subprocess, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', '..', 'aa'))
import numpy as np, modelio
SRC = os.environ.get('CF_CARRIER', 'F:/CS2Offload/coldfront_partb_20261228/rider/addon'); OUT = os.environ.get('CF_WORK', 'D:/work/warfare3') + '/models/bikes/rider/addon'
M, D = 'models/coldfront/rider/cfr_rig', 'materials/coldfront/rider/cfr_rig'; HIT = ((-36, -9, 32), (4, 9, 74))      # docs/SCRIPT_BIKE.md, row <b>_hit
RW = os.environ.get('RIDER_WORK', 'F:/CS2Offload/coldfront_r2_20270101/rider'); os.makedirs(RW, exist_ok=True)
for c in ([sys.executable, H + '/families.py'], ['node', H + '/check.mjs'], ['node', H + '/rigs.mjs', RW + '/pack']): subprocess.run(c, check=True, env=dict(os.environ, RIDER_WORK=RW), stdout=subprocess.DEVNULL)
shutil.rmtree(OUT, ignore_errors=True); shutil.copytree(RW + '/pack', OUT); shutil.copy2(RW + '/ride_clips.json', H + '/ride_clips.json')      # the table the map script needs, beside this file
for p in (M, D) if '--old' in sys.argv else (D,): shutil.copytree(SRC + '/' + p, OUT + '/' + p)
B = 'models/coldfront/bikes'; os.makedirs(OUT + '/' + B, exist_ok=True)
with open(OUT + '/%s/cf_bike_hit.smd' % B, 'w', newline='\n') as f:                          # a speck inside the driver: a model without a mesh does not compile
    f.write('version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles\ncfr_rig_dot\n' + ''.join('0 %g %g %g 0 0 1 0 0\n' % q for q in ((-14, 0, 46), (-14, .03, 46), (-14, 0, 46.03))) + 'end\n')
modelio.write_hull_smd(OUT + '/%s/cf_bike_hit_hull.smd' % B, [np.array([(x, y, z) for x in (HIT[0][0], HIT[1][0]) for y in (HIT[0][1], HIT[1][1]) for z in (HIT[0][2], HIT[1][2])], float)])
t = modelio.vmdl_text('cf_bike_hit', B, ['cf_bike_hit'], [('cfr_rig_dot.vmat', D + '/cfr_rig_dot.vmat')], ['cf_bike_hit_hull'], surface='flesh', archetype='', entity='prop_dynamic', single_lod=True)
open(OUT + '/%s/cf_bike_hit.vmdl' % B, 'w', newline='\n').write(t); print(sum(len(f) for _, _, f in os.walk(OUT)), 'files in', OUT)
