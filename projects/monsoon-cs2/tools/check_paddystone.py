"""No masonry in the rice (playtest 9, skink52: "people wouldnt build a rice paddy around wall sized rocks").

usage: python check_paddystone.py <map.vmap> [--max 24]
Lists every world mesh of stone and every stone / rock / rubble prop whose footprint reaches more than 4 u inside a paddy field of layout.py
(outer bund centre lines) and that stands more than --max u over the ground there. Exit 1 when there is one.
AI-generated (Claude) for skink52, 23 Dec 2026. Offline check of the generated vmap."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import layout as L
import check_play as CP

STONE = ('hr_ancient', 'groundrock', 'rock_moss', 'stone'); PROPS = ('rock', 'stone', 'rubble', 'collapsed', 'boulder', 'lintel', 'fallen_blocks', 'sculpture')
FIELDS = ((L.PADDY_X0, L.PADDY_X1, L.PADDY_YR0, L.PADDY_YR1), (L.PADDY2_X0, L.PADDY2_X1, L.PADDY2_YR0, L.PADDY2_YR1))


def inside(x, y, m=4.0):
    yr = y - L.river_y(x)
    return np.any([(x > a + m) & (x < b - m) & (yr > c + m) & (yr < d - m) for a, b, c, d in FIELDS], 0)


def sample(T, n=6):
    """points spread over triangles (N, 3, 3), edges included"""
    w = np.array([(i / n, j / n, 1 - (i + j) / n) for i in range(n + 1) for j in range(n + 1 - i)])
    return np.einsum('wk,nkc->nwc', w, T).reshape(-1, 3)


def main(path, most=24.0):
    sc = CP.load_scene(path); bad = []
    src = sc['srcs']; tris = sc['tris']
    for i, me in enumerate(sc['meshes']):
        if me['kind'] != CP.K_WORLD or not any(k in m for m in me['mats'] for k in STONE): continue
        x0, y0, _ = me['lo']; x1, y1, _ = me['hi']
        if not inside(*(q.ravel() for q in np.meshgrid(np.linspace(x0, x1, 12), np.linspace(y0, y1, 12)))).any(): continue
        P = sample(tris[src == -1 - i]); P = P[inside(P[:, 0], P[:, 1])]
        if not len(P): continue
        h = P[:, 2] - L.height(P[:, 0], P[:, 1])
        if h.max() > most: k = int(h.argmax()); bad.append((float(h.max()), 'mesh', me['mat'].split('/')[-1], P[k].round().tolist()))
    for p in sc['props']:
        if not any(k in CP.short(p['model']).lower() for k in PROPS): continue
        q = np.array(p['poly']); c = q.mean(0); pts = np.concatenate([c + (q - c) * f for f in (0.0, 0.5, 0.9)])
        k = inside(pts[:, 0], pts[:, 1])
        if not k.any(): continue
        h = p['hi'][2] - float(L.height(pts[k, 0], pts[k, 1]).min())
        if h > most: bad.append((h, 'prop', CP.short(p['model']), [round(v) for v in p['o']]))
    for h, kind, nm, at in sorted(bad, reverse=True): print('  %s %s at %s stands %.0f u over the rice' % (kind, nm, at, h))
    print('check_paddystone: %d stones over %.0f u in the paddies' % (len(bad), most))
    return len(bad)


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    sys.exit(1 if main(sys.argv[1], float(sys.argv[sys.argv.index('--max') + 1]) if '--max' in sys.argv else 24.0) else 0)
