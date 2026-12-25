"""mg_monsoon: chickens round the village and the paddies (skink52, second live test, 24 Dec 2026: "we probably need some chickens around too,
particularly around the village and paddies").

usage: python tools/mv_chickens.py list        where they would stand (without the map's props in the way)

They are CS2's own `chicken` entities (csgo.fgd; class CChicken in server.dll with its own think, touch and use), so model, animation, clucking,
running from noise and people, and dying are Valve's; nothing of ours is downloaded and no script runs for them. Twelve on the map, in groups
where hens would be: at the rice baskets, a cook fire, the village lane, the farm's pig pen, the ground by the shrine at the paddies. They are not
props: no collision of ours, no place on a route is taken, and one that is shot comes back with the next round.
E on a chicken makes it follow (Valve's use); the script's hold-E leaves chickens to the game already (src/09_cfg_ability.js USABLE).
fademindist / fademaxdist: not drawn past 2,600 u (they are 20 u tall: under 4 pixels there).
MV_CHICKENS=0: none; MV_CHICKENS_N=<n>: at most n. Not compiled, not seen in CS2. AI-generated (Claude) for skink52.
"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout as L

ON = os.environ.get('MV_CHICKENS', '1') != '0'
MAX = int(os.environ.get('MV_CHICKENS_N', '12'))
# (what they are at, x, y, how many, least and most distance from it)
FLOCKS = (('the rice baskets by the village road', -487.0, 2074.0, 3, 34.0, 120.0), ('the farm\'s pig pen', -2360.0, -2493.0, 3, 80.0, 170.0), ('a cook fire', -737.0, 2254.0, 2, 46.0, 130.0),
          ('the paddies by the shrine', -1650.0, -1440.0, 2, 10.0, 100.0), ('the lane by the village square', 120.0, 2030.0, 2, 15.0, 90.0))


def in_paddy(x, y, pad=8.0):
    """inside a paddy field (they stand under water)"""
    yr = y - float(L.river_y(x)); return any(a0 - pad < x < a1 + pad and b0 - pad < yr < b1 + pad for a0, a1, b0, b1 in
                                             ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1), (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1)))


def spots(W=None):
    """-> [(x, y, z, yaw, what)]: level, dry, free of everything placed, a hen's length apart"""
    rng = np.random.RandomState(2424); out = []; short = []
    for (what, ax, ay, n, r0, r1) in FLOCKS:
        got = 0; a0 = rng.uniform(0, 360)
        for _ in range(160):
            if got >= n or len(out) >= MAX: break
            a = math.radians(a0 + rng.uniform(-70, 70)); r = rng.uniform(r0, r1); x, y = ax + math.cos(a) * r, ay + math.sin(a) * r; yaw = float(rng.uniform(0, 360))
            if _ % 20 == 19: a0 = rng.uniform(0, 360)          # (the group stays together: another side when this one is full)
            z = float(L.height(np.array([x]), np.array([y]))[0])
            if float(L.slope(x, y)) > 12.0 or z < L.WATER_Z + 8.0 or in_paddy(x, y): continue
            wet = [float(L.height(np.array([x + dx]), np.array([y + dy]))[0]) for dx, dy in ((26, 0), (-26, 0), (0, 26), (0, -26))]
            if max(wet) - min(wet) > 9.0 or any(math.hypot(x - q[0], y - q[1]) < 34.0 for q in out): continue
            if W is not None and not W.free(x, y, 15.0, h=30.0): continue
            out.append((x, y, z + 2.0, yaw, what)); got += 1
        if got < n and len(out) < MAX: short.append('%s: %d of %d' % (what, got, n))
    return out, short


def build(W):
    if not ON: return dict(off=True)
    from vmaplib import ent
    S, short = spots(W)
    for k, (x, y, z, yaw, what) in enumerate(S): ent('chicken', (x, y, z), (0.0, yaw, 0.0), group=W.group, targetname='mv_chicken_%d' % k, fademindist='2200', fademaxdist='2600')
    return dict(chickens=len(S), flocks=len({s[4] for s in S}), short=short)


if __name__ == '__main__':
    for s in spots()[0]: print('(%.0f, %.0f, %.0f) yaw %.0f  %s' % s)
