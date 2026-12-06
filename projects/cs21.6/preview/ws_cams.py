"""Turns Workshop shot specs into camera JSON for ws_shot.py, standing cameras on the floor of the scene.

usage: python3 preview/ws_cams.py <scene dir> '<json list of specs>'      prints the shot list
A spec is {"from": [x, y, h], "at": [x, y, h], "fov": 75, ...}: h is height above the floor under that point (the highest
upward face below "probe", default 100000, so a roof can be skipped with a probe under it); "z" in a spec's "from_z"/"at_z" sets the
height outright. Other keys (sun, haze, exp, nosky, shadow, bg) pass through.
"""
import sys, json, math
import numpy as np

scene, specs = sys.argv[1], json.loads(sys.argv[2])
meta = json.load(open(scene + '/scene.json')); blob = open(scene + '/scene.bin', 'rb').read()
T = np.concatenate([np.frombuffer(blob, np.float32, b['n'] * 3, b['off']).reshape(-1, 3, 3) for b in meta if b['kind'] != 'sky'])
N = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
up = np.abs(N[:, 2]) > 0.7 * np.linalg.norm(N, axis=1)
U = T[up]


def floor(x, y, probe):
    a, b, c = U[:, 0, :2], U[:, 1, :2], U[:, 2, :2]
    p = np.array([x, y])
    def cr(o, d, q): return (d[:, 0] - o[:, 0]) * (q[1] - o[:, 1]) - (d[:, 1] - o[:, 1]) * (q[0] - o[:, 0])
    s1, s2, s3 = cr(a, b, p), cr(b, c, p), cr(c, a, p)
    inside = ((s1 >= 0) & (s2 >= 0) & (s3 >= 0)) | ((s1 <= 0) & (s2 <= 0) & (s3 <= 0))
    zs = U[inside].mean(1)[:, 2]
    zs = zs[zs < probe]
    if not len(zs):
        print('ws_cams: no floor under %d %d (taken as 0)' % (x, y), file=sys.stderr)
        return 0.0
    return float(zs.max())


out = []
for s in specs:
    pr = s.get('probe', 100000)
    f, a = s['from'], s['at']
    fz = s['from_z'] if 'from_z' in s else floor(f[0], f[1], pr) + f[2]
    az = s['at_z'] if 'at_z' in s else floor(a[0], a[1], s.get('at_probe', pr)) + a[2]
    dx, dy, dz = a[0] - f[0], a[1] - f[1], az - fz
    c = {'x': f[0], 'y': f[1], 'z': round(fz), 'yaw': round(math.degrees(math.atan2(dy, dx)), 2),
         'pitch': round(-math.degrees(math.atan2(dz, math.hypot(dx, dy))), 2), 'fov': s.get('fov', 75)}
    c.update({k: v for k, v in s.items() if k in ('sun', 'haze', 'exp', 'nosky', 'shadow', 'bg')})
    out.append(c)
print(json.dumps(out))
