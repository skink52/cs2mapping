"""mv_repeat (round 6 J8 V21, B-V13): a read-only repetition audit. For 40 eye points (the 7 check_world eyes, the 17 mv_shots cameras,
16 more on a grid over the play space at eye height) and 8 view directions each (90-degree cones), it counts the props of every model
within RANGE u in the cone, and flags a model when REPEAT or more of them share one view with yaws within YAW_TOL of each other (the
same silhouette repeating). Prints the worst views and a per-model total. Reads the check_play scene cache (or a dump), writes nothing.
usage: python mv_repeat.py [--canopy <canopy.pkl from F1 lanes.py>] [--keys banyan,palm]   (simulated; candidate for tools/mv_repeat.py)"""
import sys, os, math, glob, pickle, collections, argparse
TOOLS = r'C:/source1/cs2mapping/projects/monsoon-cs2/tools'
sys.path.insert(0, TOOLS)
import numpy as np
RANGE, REPEAT, YAW_TOL = 1500.0, 4, 30.0
ap = argparse.ArgumentParser(); ap.add_argument('--canopy'); ap.add_argument('--keys', default='banyan'); a = ap.parse_args()
import layout as L, mv_shots as MS
OUT = r'C:/source1/cs2mapping/projects/monsoon-cs2/out'
SC = pickle.load(open(glob.glob(OUT + '/cache/play_scene_237129612_*.pkl')[0], 'rb'))
keys = a.keys.split(',')
def want(m): return any(k in m for k in keys) and 'roots' not in m and 'vines' not in m
P = [(p['model'], p['o'][0], p['o'][1], p['o'][2], p['yaw']) for p in SC['props'] if want(p['model']) and p['o'][2] > -1000]
if a.canopy:
    C = pickle.load(open(a.canopy, 'rb')); cs = {(round(x, 1), round(y, 1)) for (m, x, y, z, yw, sc) in C}
    J = pickle.load(open(a.canopy.replace('canopy_', 'jt_'), 'rb')); grid = {(round(float(x), 1), round(float(y), 1)) for x, y in zip(J['X'], J['Y'])}
    P = [q for q in P if (round(q[1], 1), round(q[2], 1)) not in grid] + [(m, x, y, z, yw) for (m, x, y, z, yw, sc) in C]
M_ = np.array([q[0] for q in P]); X = np.array([q[1] for q in P]); Y = np.array([q[2] for q in P]); YW = np.array([q[4] for q in P]) % 360.0
gz = lambda x, y: float(L.gz(x, y))
eyes = [(c[0], c[1], gz(c[0], c[1]) + 64.0) for _, _, c in L.FLAGS] + [(L.CT_BASE[0], L.CT_BASE[1], gz(*L.CT_BASE) + 64.0), (L.T_BASE[0], L.T_BASE[1], gz(*L.T_BASE) + 64.0)]
eyes += [tuple(s['eye']) for k, s in MS.SHOTS.items() if not s.get('lobby')]
eyes += [(x, y, gz(x, y) + 64.0) for x in (-4800.0, -1600.0, 1600.0, 4800.0) for y in (-3600.0, -1200.0, 1200.0, 3600.0)]
eyes = eyes[:40]
flags = []; per = collections.Counter(); anyv = collections.Counter(); views = 0; worst = []
for (ex, ey, ez) in eyes:
    d = np.hypot(X - ex, Y - ey); az = np.degrees(np.arctan2(Y - ey, X - ex)) % 360.0
    for k in range(8):
        a0 = k * 45.0; inc = (d < RANGE) & (np.abs((az - a0 + 180.0) % 360.0 - 180.0) < 45.0)
        views += 1
        for m in set(M_[inc]):
            yw = np.sort(YW[inc & (M_ == m)])
            if len(yw) >= REPEAT: anyv[m.split('/')[-1][:-5]] += 1; worst.append((len(yw), m.split('/')[-1][:-5], (round(ex), round(ey)), a0))
            best = 0
            for y0 in yw:
                n = int((np.abs((yw - y0 + 180.0) % 360.0 - 180.0) <= YAW_TOL / 2.0).sum()); best = max(best, n)
            if best >= REPEAT: flags.append((best, m.split('/')[-1][:-5], (round(ex), round(ey)), a0)); per[m.split('/')[-1][:-5]] += 1
print('mv_repeat: %d props (%s), %d eyes x 8 views; %d flagged views (a model %d+ times within %g deg of yaw, %g u)' % (len(P), a.keys, len(eyes), len(flags), REPEAT, YAW_TOL, RANGE))
for f in sorted(flags, reverse=True)[:10]: print('  ', f)
print('per model (same-yaw flags):', dict(per.most_common()))
print('views where a model is seen %d+ times (any yaw), of %d views:' % (REPEAT, views), dict(anyv.most_common()))
print('most-repeated views:', sorted(worst, reverse=True)[:6])
