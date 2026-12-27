"""winter_trees.py: bare broad-leaved trees for mg_coldfront in winter: trunk and limbs as tubes, twigs as cards.

  python tools/gen/winter_trees.py [--draw picture.jpg]     writes models/coldfront/winter/cf_w_tree_*.{vmdl,smd} into winter_mats.W_OUT
Both materials are stock and used by their paths: the bark of de_cbble's cypress, which takes snow on whatever looks up, and the winter twigs of the poplar (alpha tested, both sides; UV boxes below were read off the
picture). Stock has no broad bare tree: only the poplars have a winter skin (town_marks.py uses them for the birches). Three distance steps. Not compiled, not seen in CS2. AI-generated (Claude) for skink52."""
import math, os, random, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../../../create')]
import winter_mats as WM

REL = 'models/coldfront/winter'; BARK, TWIG = 'models/de_cbble/cbble_foliage/cbble_pine_bark_snow_01.vmat', 'models/foliage/trees/poplar/tree_poplar_branch_winter.vmat'
# twigs of the picture, thousandths: box x0 y0 x1 y1, foot x y, length in units when 1 : 1
CARD = {'A': (18, 108, 238, 535, 132, 534, 125), 'B': (24, 556, 186, 990, 55, 989, 125), 'C': (600, 300, 716, 613, 653, 612, 92), 'D': (750, 360, 809, 650, 777, 649, 84), 'E': (563, 672, 630, 986, 600, 985, 88), 'F': (648, 694, 750, 990, 747, 989, 86), 'G': (751, 696, 808, 992, 790, 991, 84), 'H': (468, 340, 577, 638, 506, 637, 84), 'J': (508, 120, 643, 296, 513, 294, 55)}
# name -> (height, crown radius, seed, limbs, share of the height where the crown begins, how steep the limbs rise, trunk radius)
KIND = {'broad_a': (400, 150, 4, 7, .27, .78, 11.5), 'broad_b': (400, 140, 11, 8, .24, .95, 11), 'orchard': (240, 112, 7, 6, .28, .55, 9), 'ash': (470, 128, 23, 7, .30, 1.25, 11.5), 'slim': (400, 76, 31, 7, .24, 1.7, 9)}
SWITCH = (0.0, 30.0, 85.0)


def unit(v): return v / max(1e-9, np.linalg.norm(v))


class Mesh:
    def __init__(self): self.t = []

    def tube(self, P, R, n):
        """a limb through the points P with radii R, n sides; the picture repeats every 32 u round and 64 u along"""
        rows = []; s = 0.0; u = None; rep = max(1, round(2 * math.pi * max(R) / 32))
        for i, p in enumerate(P):
            d = unit(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]); u = unit(np.cross(d, (0.31, 0.95, .05))) if u is None else unit(u - d * (u @ d)); w = np.cross(d, u); s += np.linalg.norm(P[i] - P[i - 1]) if i else 0
            rows.append([(p + R[i] * (math.cos(a) * u + math.sin(a) * w), math.cos(a) * u + math.sin(a) * w, (k / n * rep, s / 64)) for k in range(n + 1) for a in (2 * math.pi * k / n,)])
        for a, b in zip(rows, rows[1:]):
            for k in range(n): self.t += [('bark', a[k], a[k + 1], b[k + 1]), ('bark', a[k], b[k + 1], b[k])]

    def card(self, k, p, d, side, size, mid):
        x0, y0, x1, y1, fx, fy, l = CARD[k]; s = size * l / (y1 - y0); w = unit(side - d * (side @ d)); q = []
        for x, y in ((x0, y1), (x1, y1), (x1, y0), (x0, y0)): v = p + d * (fy - y) * s + w * (x - fx) * s; q.append((v, unit(unit(v - mid) + (0, 0, .35)), (x / 1000, y / 1000)))
        self.t += [('twig', q[0], q[1], q[2]), ('twig', q[0], q[2], q[3])]


def grow(name):
    """the skeleton: [(points, radii, depth)] and the twigs [(kind, foot, direction, side, size)]"""
    H, Rr, seed, limbs, base, rise, tr = KIND[name]; r = random.Random(seed); out, tw = [], []; g = lambda s: r.gauss(0, s)
    def way(p, d, l, n, bend, up): P = [p]; [(P.append(P[-1] + d * l / n), (d := unit(d + np.array((g(bend), g(bend), g(bend * .6) + up))))) for _ in range(n)]; return P
    def at(P, t): i = min(int(t * (len(P) - 1)), len(P) - 2); f = t * (len(P) - 1) - i; return P[i] + (P[i + 1] - P[i]) * f, unit(P[i + 1] - P[i])
    T = way(np.zeros(3), np.array((0, 0, 1.0)), H * .74, 8, .05, .06); TR = [tr * (1.55 if i == 0 else 1) * (1 - .82 * (i / 8) ** 1.1) for i in range(9)]; out.append((T, TR, 0)); az = r.uniform(0, 6.28)
    for i in range(limbs + 2):
        t = (base / .74) + (1 - base / .74) * (i / (limbs + 1)) ** .9; p, d = at(T, min(t, .999)); az += 2.4 + g(.25); k = i / (limbs + 1); a = np.array((math.cos(az), math.sin(az), rise * (.75 + 1.1 * k) + g(.1))); L = (Rr * 1.12 * (1 - .52 * k)) * r.uniform(.88, 1.12); r0 = tr * .52 * (1 - .55 * k)
        P = way(p, unit(a), L, 5, .13, .07); out.append((P, [r0 * (1 - .8 * (j / 5) ** .9) for j in range(6)], 1)); e, ed = at(P, .999); tw.append((r.choice('AB'), e, ed, np.array((g(1), g(1), g(.4))), r.uniform(.55, .75)))
        for j in range(5):
            s = .30 + .16 * j + g(.03); q, qd = at(P, min(.97, s)); side = unit(np.cross(qd, (0, 0, 1))) * (1 if (j + i) % 2 else -1); b = unit(qd * .85 + side * r.uniform(.6, .95) + np.array((0, 0, r.uniform(-.05, .5)))); l = L * r.uniform(.34, .5) * (1.1 - .4 * s)
            Q = way(q, b, l, 3, .16, .08); q0 = max(.9, r0 * .42 * (1 - .5 * s)); out.append((Q, [q0, q0 * .75, q0 * .5, .5], 2)); e, ed = at(Q, .97); tw.append((r.choice('ABCF'), e, ed, np.array((g(1), g(1), g(.5))), r.uniform(.5, .72)))
            for m in range(3): f, fd = at(Q, .25 + .25 * m); w = unit(np.cross(fd, (0, 0, 1))) * (1 if m % 2 else -1); tw.append((r.choice('CDEFGHJ'), f, unit(fd * .7 + w * .75 + np.array((0, 0, r.uniform(0, .55)))), np.array((g(1), g(1), g(.6))), r.uniform(.55, .85)))
        for m in range(3): f, fd = at(P, .4 + .2 * m); tw.append((r.choice('CDEGH'), f, unit(fd * .4 + np.array((g(.4), g(.4), .9))), np.array((g(1), g(1), g(.3))), r.uniform(.6, .85)))
    e, ed = at(T, .999); [tw.append((k, e, unit(ed + np.array((g(.3), g(.3), .4))), np.array((g(1), g(1), 0)), .8)) for k in 'ABA']
    A = np.vstack([np.vstack(P) for P, _, _ in out] + [np.array([p + d * CARD[k][6] * s * .8 for k, p, d, _, s in tw])]); sz = H / A[:, 2].max(); sx = Rr * 1.12 / np.hypot(A[:, 0], A[:, 1]).max(); f = np.array((sx, sx, sz))
    return [([p * f for p in P], R, q) for P, R, q in out], [(k, p * f, unit(d * f), w, s) for k, p, d, w, s in tw], H


def build(name, lod):
    out, tw, H = grow(name); M = Mesh(); n = ((9, 6, 4), (6, 4, 3), (4, 3, 0))[lod]; mid = np.array((0, 0, H * .55))
    for P, R, q in out:
        if not n[q]: continue
        if lod and q: P, R = P[::2] + ([] if len(P) % 2 else P[-1:]), R[::2] + ([] if len(R) % 2 else R[-1:])
        if q == 0: P = [P[0] + (0, 0, -14.0), P[0], P[0] + (P[1] - P[0]) * .28, P[0] + (P[1] - P[0]) * .75] + P[1:]; R = [R[0] * 1.10, R[0], R[1] * 1.26, R[1] * 1.06] + R[1:]
        M.tube(P, R, n[q])
    for i, (k, p, d, w, s) in enumerate(tw):
        if lod == 1 and i % 2 and s < .62 or lod == 2 and i % 3: continue
        s *= (1, 1.1, 1.4)[lod]; M.card(k if lod < 2 or k in 'AB' else 'AB'[i % 2], p, d, w, s, mid)
    return M


def smd(M, f):
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for m, *q in M.t: L.append('cf_' + m); L += ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (y, -x, z, b, -a, c, u, 1 - v) for (x, y, z), (a, b, c), (u, v) in q]
    open(f, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def main():
    import modelio
    d = WM.W_OUT + '/' + REL; os.makedirs(d, exist_ok=True); all_ = {}
    for name in KIND:
        n = 'cf_w_tree_' + name; ms = []
        for i in range(3): M = build(name, i); all_[name, i] = M; smd(M, '%s/%s_lod%d.smd' % (d, n, i)); ms.append('%s_lod%d' % (n, i))
        tr = KIND[name][6]; modelio.write_hull_smd('%s/%s_hull.smd' % (d, n), [np.array([(tr * .9 * math.cos(a), tr * .9 * math.sin(a), z) for a in np.arange(8) * math.pi / 4 for z in (-10, KIND[name][0] * .3)])])
        open('%s/%s.vmdl' % (d, n), 'w', newline='\n').write(modelio.vmdl_text(n, REL, ms, [('cf_bark.vmat', BARK), ('cf_twig.vmat', TWIG)], [n + '_hull'], surface='wood', lod_thresholds=[t / modelio.LOD_SCALE for t in SWITCH]))
        A = np.array([v[0] for t in all_[name, 0].t for v in t[1:]]); print(n, 'triangles', [len(all_[name, i].t) for i in range(3)], 'size', A.min(0).round(), A.max(0).round())
    if '--draw' in sys.argv: draw(all_, sys.argv[sys.argv.index('--draw') + 1])


def draw(all_, f):
    """side view on the processor: bark brown, twigs with their real cut-out"""
    import ground_own as GO
    from PIL import Image, ImageDraw
    q = GO.stock(TWIG); a = GO.picture(q, ['TextureTranslucency'], 1024, 'L').point(lambda v: 255 if v > 90 else 0); c = GO.picture(q, ['TextureColor'], 1024, 'RGB'); W, H = 430, 560; o = Image.new('RGB', (W * len(KIND), H * 2), (196, 204, 212))
    for i, name in enumerate(KIND):
        for j, lod in enumerate((0, 2)):
            M = all_[name, lod]; s = 1.08; ox, oy = i * W + W / 2, j * H + H - 20; P = lambda v: (ox + v[0] * s, oy - v[2] * s); L = sorted(range(len(M.t)), key=lambda k: -sum(q_[0][1] for q_ in M.t[k][1:])); d = ImageDraw.Draw(o); done = set()
            for k in L:
                m, *t = M.t[k]
                if m == 'bark': n = np.mean([v[1] for v in t], 0); b = 90 + 40 * n[2]; d.polygon([P(v[0]) for v in t], fill=(236, 240, 244) if n[2] > .45 else (int(b), int(b * .92), int(b * .84))); continue
                g = [v for v in t]; k0 = k - (M.t[k][3][2] == M.t[k - 1][3][2] and 0); D = np.array([[*P(v[0]), 1] for v in g]); U = np.array([[v[2][0] * 1024, v[2][1] * 1024] for v in g])
                if abs(np.linalg.det(D)) < 4: continue
                A = np.linalg.solve(D, U); x0, y0 = np.floor(D[:, :2].min(0)).astype(int); x1, y1 = np.ceil(D[:, :2].max(0)).astype(int); w, h = x1 - x0 + 1, y1 - y0 + 1
                if w < 2 or h < 2 or w > 900 or h > 900: continue
                cf = (A[0, 0], A[1, 0], A[0, 0] * x0 + A[1, 0] * y0 + A[2, 0], A[0, 1], A[1, 1], A[0, 1] * x0 + A[1, 1] * y0 + A[2, 1]); tri = Image.new('L', (int(w), int(h)), 0); ImageDraw.Draw(tri).polygon([(x - x0, y - y0) for x, y, _ in D], fill=255)
                mk = a.transform((int(w), int(h)), Image.AFFINE, cf, Image.BILINEAR); o.paste(c.transform((int(w), int(h)), Image.AFFINE, cf, Image.BILINEAR), (int(x0), int(y0)), Image.composite(mk, Image.new('L', mk.size, 0), tri)); d = ImageDraw.Draw(o)
    o.save(f, quality=88)


if __name__ == '__main__': main()
