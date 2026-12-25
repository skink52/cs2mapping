"""Paddy rice in merged rows (round 7 K1; PLAN_SPAWN 4.2 / round 6 E3's rice_row): rice_row_a / b, five transplanted hills on about 108-110 u of
one row, and rice_row_c, three hills on about 71 u for a row's end. The row runs along x, the origin is on the floor under its middle.

mv_places.rice_rows (MV_RICE_MODE=row) lays them 27 u apart at a uniform scale of 0.95-1.05: a uniformly scaled static prop instances, the
old stand-in (rice_clump_b stretched 1.3-1.55 x 0.38-0.55) did not. Every top is under 34 u at 1.08 x: under the crouch eye (46 u), so rice
hides nobody and blocks no sightline. No collision.
A hill is three crossed cards of a young plant (a narrow bunch of tillers, leaves arching over, a few green-gold ears) and three low fans
leaning out of it; the hills' feet stay apart, so the water shows between them. Strips, shared charts and the LOD rule: p_grass.py.
The three models have the same atlas (same strips, same packing): after a build, `python p_rice.py` points b and c at a's material and
removes their own copies (one material instead of three; without that step everything still works).
LODs: 1 at 120 (1,728 u at 1080p), 2 at 180 (2,592 u, inside the ground cover's 2400-3200 fade).
AI-generated (Claude) for skink52."""
import numpy as np
import geo
import p_grass as G

DEEP, LIT, PALE, EAR = (0.27, 0.37, 0.12), (0.60, 0.70, 0.26), (0.80, 0.80, 0.42), (0.84, 0.76, 0.42)      # under mv_tint's rice tone (0.56 0.74 0.39)
TOP = 33.5                      # u, the tallest leaf of a row at scale 1
LOD_T = (120.0, 180.0)


def _col(rng, dep):
    c = G.mix(DEEP, PALE if rng.rand() < 0.12 else LIT, 0.25 + 0.75 * dep * rng.uniform(0.65, 1.0)); return G.mix(DEEP, c, 0.5), c


def hill(seed, w=27.0, h=31.0, n=40, ears=4, q=15.0):
    """one hill from the side: tillers from a 4-u foot, near upright, the leaves arching over at the top; ears hang among them"""
    key = ('hill', seed, w, h, n, ears, q)
    if key in G._IMG: return G._IMG[key]
    rng = np.random.RandomState(seed); s = G.Strip(w, h, q)
    for i in range(n):
        dep = (i + 0.5) / n; c0, c1 = _col(rng, dep); ang = rng.normal(0, 0.23)
        s.leaf(rng.normal(0, 1.1), -0.6, float(np.clip(ang, -0.6, 0.6)), h * rng.uniform(0.62, 1.10) * (1 - 0.25 * abs(ang)), rng.uniform(0.58, 0.88), c0, c1, droop=rng.uniform(0.2, 1.5))
        if i >= n - ears * 2 and i % 2:
            a = rng.normal(0, 0.22); P = s.leaf(rng.normal(0, 0.9), -0.6, a, h * rng.uniform(0.84, 0.98), 0.42, G.mix(DEEP, LIT, 0.5), G.mix(LIT, EAR, 0.6), droop=rng.uniform(1.0, 1.9), n=16)
            for k in range(26):                  # the ear: grains along the last third of its stalk, close to it
                f = rng.uniform(10.2, 16.0); j = min(int(f), 15); p = P[j] * (j + 1 - f) + P[j + 1] * (f - j); d = P[j + 1] - P[j]; d /= np.linalg.norm(d) + 1e-9
                o = np.array([-d[1], d[0]]) * rng.uniform(-0.45, 0.45); p = np.array([np.clip(p[0], 1.0 - w / 2, w / 2 - 1.0), p[1]]); g = np.array([-d[1], d[0]]) * 0.17
                s.poly([p + o - d * 0.42, p + o + g, p + o + d * 0.42, p + o - g], G.mix((0.68, 0.70, 0.32), EAR, rng.rand()))
    G._IMG[key] = s.done(); return G._IMG[key]


def fan(seed, w=23.0, h=17.0, n=20, q=15.0):
    """the low outer leaves of a hill"""
    key = ('fan', seed, w, h, n, q)
    if key in G._IMG: return G._IMG[key]
    rng = np.random.RandomState(seed); s = G.Strip(w, h, q)
    for i in range(n):
        c0, c1 = _col(rng, (i + 0.5) / n * 0.9); a = rng.uniform(-1.0, 1.0)
        s.leaf(rng.normal(0, 0.9), -0.5, a, h * rng.uniform(0.6, 1.15) * (1 - 0.15 * abs(a)), rng.uniform(0.55, 0.85), c0, c1, droop=rng.uniform(0.2, 1.1))
    G._IMG[key] = s.done(); return G._IMG[key]


def row_cards(seed, hills, pitch=20.0, small=()):
    """hills along x, pitch apart; small: hills that took badly (0.7 x)"""
    rng = np.random.RandomState(seed); out = []
    for k in range(hills):
        x = (k - (hills - 1) / 2.0) * pitch + rng.uniform(-1.6, 1.6); y = rng.uniform(-1.6, 1.6); g = 0.70 if k in small else rng.uniform(0.88, 1.0); t0 = rng.uniform(0, np.pi)
        for j in range(3):
            a = t0 + j * np.pi / 3 + rng.uniform(-0.2, 0.2); ud = np.array([np.cos(a), np.sin(a), 0.0]); nd = np.array([-ud[1], ud[0], 0.0]) * (1 if rng.rand() < 0.5 else -1)
            h = TOP * g * rng.uniform(0.92, 1.0)
            out.append(dict(kind='up', hill=k, img=(k + j) % 3, p=np.array([x, y, -1.5]) + nd * 0.8, u=ud * 27.0 * g * (1 if rng.rand() < 0.5 else -1), v=np.array([0, 0, h]) + nd * h * 0.04, bend=nd * h * rng.uniform(0.05, 0.16), nv=2, up=0.6))
        for j in range(3):
            a = t0 + (j + rng.uniform(-0.2, 0.2)) * 2 * np.pi / 3; d = np.array([np.cos(a), np.sin(a), 0.0]); ud = np.array([-d[1], d[0], 0.0]); tilt = np.radians(rng.uniform(28, 52)); l = rng.uniform(15.0, 18.5) * g
            out.append(dict(kind='fan', hill=k, img=3 + (k + j) % 2, p=np.array([x, y, -1.2]) + d * 1.2, u=ud * 23.0 * g, v=(d * np.sin(tilt) + np.array([0, 0, np.cos(tilt)])) * l, nv=1, up=0.7))
    return out


def lods(cards):
    l1 = [dict(c, nv=1) for c in cards if c['kind'] == 'up'] + [c for c in cards if c['kind'] == 'fan'][::3]
    l2 = [dict(c, nv=1) for c in cards if c['kind'] == 'up'][::3] + [dict(c, nv=1) for c in cards if c['kind'] == 'up'][1::3]
    return [cards, l1, l2]


ROWS = {'a': dict(seed=71, hills=5), 'b': dict(seed=72, hills=5, small=(1,)), 'c': dict(seed=73, hills=3)}


def rice_spec(v):
    strips = [(hill(61, ears=4), 0.34), (hill(62, ears=0), 0.34), (hill(63, n=36, ears=3), 0.34), (fan(65), 0.30), (fan(66), 0.30)]
    return G.spec(lods(row_cards(**ROWS[v])), strips, LOD_T, cut=1024)


def specs():
    return {'rice_row_' + v: (lambda v=v: rice_spec(v)) for v in ROWS}


def share(out):
    """rice_row_b / c use rice_row_a's material. Only when the colour and cut-out pictures really are the same (a level or two of rounding)"""
    import os, shutil
    from PIL import Image
    base = 'materials/models/mv/%s/%s_cut'; rd = lambda n, k: np.asarray(Image.open(os.path.join(out, (base % (n, n)) + k)), np.int32)
    for n in ('rice_row_b', 'rice_row_c'):
        p = os.path.join(out, 'models', 'mv', n, n + '.vmdl'); t = open(p).read(); to = (base % (n, n)) + '.vmat'
        if to not in t: print(n, 'shares already'); continue
        if any(np.abs(rd(n, k) - rd('rice_row_a', k)).mean() > 0.5 for k in ('_color.png', '_trans.png', '_ao.png')): print(n, 'has another atlas: left alone'); continue
        open(p, 'w', newline='\n').write(t.replace(to, (base % ('rice_row_a', 'rice_row_a')) + '.vmat')); shutil.rmtree(os.path.join(out, 'materials', 'models', 'mv', n))
        print(n, 'uses the material of rice_row_a')


if __name__ == '__main__':
    import os, sys
    share(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.environ.get('MV_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out', 'addon'))))
