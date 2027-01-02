"""g2_map.py: pictures of the real layout's ground, from the file test/gen/ground2_map.py writes. AI-generated for skink52. Rendered in software, not seen in CS2.

  python g2_map.py GROUND.npz OUT_FOLDER X,Y[,YAW] ... [--tex FOLDER]     for each place: at eye height (64 u over the ground, 300 u before it) and from a roof (420 u up, 520 u before it), looking to YAW (default 45)"""
import math, os, sys
import numpy as np
import g2_view as V
STOCK = {'g_plough': 'g_mud', 'g_salt': 'snow', 'g_line': 'snow', 'g_kerb': 'edge', 'g_mason': 'edge', 'g_plank': 'earth'}      # stand-ins for what is not of this set


def scene(f, at, r=3600.0, tex=()):
    """everything of the sheet within r of a place, houses as plain blocks 220 u high"""
    z = np.load(f, allow_pickle=True); n = z['n']; first = np.concatenate([[0], np.cumsum(n)[:-1]]); v = z['v']; c = v[first]; hit = np.hypot(c[:, 0] - at[0], c[:, 1] - at[1]) < r; S = V.Scene(tex); names = [str(q) for q in z['names']]
    for i, m in enumerate(names):
        k = np.nonzero(hit & (z['m'] == i))[0]
        if not len(k): continue
        idx = np.concatenate([np.arange(first[j], first[j] + n[j]) for j in k]); e = np.concatenate([[0], np.cumsum(n[k])]); m = STOCK.get(m, m)
        S.mesh(v[idx], [list(range(a, b)) for a, b in zip(e, e[1:])], m, z['uv'][idx], z['paint'][idx], z['tint'][idx], smooth=z['vn'][idx] if 'vn' in z else None)
    for q in z['houses']:
        q = np.asarray(q, float); p = q[1:]
        if np.hypot(*(p.mean(0) - at)) > r: continue
        g = height(v, p.mean(0)); p = p if sum(a[0] * b[1] - a[1] * b[0] for a, b in zip(p, np.roll(p, -1, 0))) > 0 else p[::-1]; m = len(p); S.mesh(np.vstack([np.c_[p, np.full(m, g - 40)], np.c_[p, np.full(m, g + 220)]]), [[i, (i + 1) % m, m + (i + 1) % m, m + i] for i in range(m)] + [list(range(m, 2 * m))], '#a39a8b')
    S.sheet = v; return S


def height(v, p): d = np.hypot(v[:, 0] - p[0], v[:, 1] - p[1]); return float(v[d.argmin(), 2])


def main(a):
    tex = a[a.index('--tex') + 1] if '--tex' in a else (); a = [q for i, q in enumerate(a) if q != '--tex' and (not i or a[i - 1] != '--tex')]; os.makedirs(a[1], exist_ok=True)
    for q in a[2:]:
        x, y, *w = map(float, q.split(',')); w = w[0] if w else 45.0; S = scene(a[0], (x, y), tex=tex); c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
        for n, back, up, pitch in (('eye', 300, 64, 9), ('roof', 520, 420, 34)):
            e = (x - c * back, y - s * back); S.shot('%s/map_%d_%d_%d_%s.jpg' % (a[1], x, y, w, n), (*e, height(S.sheet, e) + up), w, pitch, 74, size=(1600, 900), text='%d %d, %s' % (x, y, n))


if __name__ == '__main__': main(sys.argv[1:])
