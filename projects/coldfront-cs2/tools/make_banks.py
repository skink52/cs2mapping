"""make_banks.py: what grows on the shoulders of the field banks of mg_coldfront: a bare thorn hedge, dead grass hanging over both edges and standing at the foot, loose brambles and twigs on the back, long canes.

  python tools/make_banks.py                 models, sizes, check  -> F:/CS2Offload/coldfront_extras_20261229/banks/addon, banks.json
  python tools/make_banks.py draw [q=0]      picture -> .../banks/look/
Frame: x along the bank, y = 0 its middle (48 wide), z = 0 the top of its core; the earth over it (tools/gen/walls_extra.py turf) is 2 to 9 high and stays behind the top course of the stones, which stands 1 to 3 out. No new picture and no new
material: the sheet of make_green.py. Nothing here is solid in the map. AI-generated (Claude) for skink52. Not compiled here, not seen in CS2."""
import json, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True; sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))]
import numpy as np
import make_green as MG
from make_green import many, ring, unit
OUT = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229') + '/banks'; ADD = OUT + '/addon'; REL = 'models/coldfront/banks'; SHEET = MG.REL + '/cf_green.vmat'


def fringe(M, L, seed, thick):
    """grass in clumps along both shoulders: some blades stand, most have fallen over the edge; between the clumps the earth is bare"""
    r = M.r; c = r.uniform(-.5, .5, (2, 7)) * L * .92
    for k, sd in enumerate((-1, 1)):
        for i in range(many(M, int(26 * thick), int(15 * thick), 5)):
            x = float(np.clip(c[k][i % 7] + r.normal(0, 7), -L / 2, L / 2)); h = r.uniform(13, 21) * (1, 1.2, 1.7)[M.q]; j = i % 4; w = h * r.uniform(.9, 1.35)
            if j < 2: M.card('grass', (x, sd * r.uniform(22, 25.5), r.uniform(1.5, 3.5)), (r.normal(0, .25), sd * 1.0, r.uniform(.15, .5)), (1, 0, 0), h, (x, 0, -14), w=w, bend=r.uniform(.55, .95), seg=2, up=.5)      # fallen over the edge
            elif j == 2: M.card('grass', (x, sd * r.uniform(26.6, 28.4), r.uniform(-4, 1)), (r.normal(0, .22), sd * r.uniform(.12, .3), -1.0), (1, 0, 0), h * .95, (x, 0, -10), w=w, up=.3)                                         # hanging over the top course of the stones
            else: M.card('grass', (x, sd * r.uniform(17, 23), 2.5), (r.normal(0, .2), sd * r.uniform(.1, .45), 1.0), ring(r.uniform(-.6, .6)), h * .95, (x, 0, -10), w=w, up=.6)
    for i in range(many(M, int(9 * thick), 5, 2)):
        x = r.uniform(-.46, .46) * L; h = r.uniform(17, 30) * (1, 1.1, 1.4)[M.q]; y = r.uniform(-15, 15); M.card(('bramble', 'twigB', 'bramble', 'twigA')[i % 4], (x, y, 2 - h * .12), (r.normal(0, .3), y * .025, 1.0), ring(r.uniform(-.9, .9)), h, (x, 0, -8), w=h * r.uniform(1.1, 1.5), up=.6)
    t = np.linspace(0, 1, 6)
    for i in range(many(M, 3, 1, 0)): s = 1 if i % 2 else -1; x0 = r.uniform(-.4, .4) * L; e = r.uniform(-26, 26); M.tube(np.stack([x0 + e * t, s * (6 + 28 * t), 5 + 30 * t * (1 - t) - r.uniform(14, 24) * t ** 2.2], -1), np.linspace(.34, .16, 6), n=3, caps=False)      # canes that arch over and hang down
    M.hbox(-L * .45, L * .45, -20, 20, -2, 6)


def hedge(M, L, seed, gappy):
    """hawthorn and sloe left to grow for years: bare crooked stems, twigs, no leaves; high and low by turns, some of it dead or gone. Stays under 44"""
    r = M.r; a, b, c = r.uniform(0, 6.28, 3); top = lambda x: 29 + 8 * math.sin(x * .061 + a) + 5 * math.sin(x * .137 + b) - gappy * 16 * max(0.0, math.sin(x * .043 + c)) ** 2 - 9 * abs(2 * x / L) ** 5
    n = many(M, 36, 20, 10)
    for i in range(n):
        x = -L / 2 + L * (i + .5) / n + r.normal(0, 2.2); h = top(x) * r.uniform(.86, 1.12) * (1, 1.04, 1.1)[M.q]
        if h < 12: continue
        s = .22 * (i % 2); M.card(('twigA', 'twigB', 'twigA', 'twigB', 'bramble')[i % 5], (x, r.uniform(-9, 9), -3 - s * h), (r.normal(0, .17), r.normal(0, .22), 1.0), ring(r.uniform(-.75, .75) + (1.57 if i % 5 == 3 else 0)), h * (1 + s) * (.7 if i % 5 == 4 else 1), (x * .95, 0, -10), w=h * r.uniform(.95, 1.3) * (1, 1.25, 1.7)[M.q], up=.55)
    for i in range(many(M, 13, 6, 0)):
        x = -L * .46 + L * .92 * (i + r.random()) / 13; h = top(x) * r.uniform(.6, 1.0)
        if h > 11: y, u, w = r.uniform(-7, 7), r.normal(0, 5), r.normal(0, 4); M.tube([(x, y, -5), (x + u * .5, y + w * .3, h * .34), (x + u * .3 + r.normal(0, 2), y + w * .8, h * .66), (x + u, y + w, h)], (r.uniform(.6, .95), .5, .3, .1), n=5, caps=False)
    M.hbox(-L * .45, L * .45, -9, 9, -4, 18)


def endpiece(M, L, seed, thick):
    """the same for a round end of a bank: x = 0 is the end of its core, +x points away from it"""
    r = M.r
    for i in range(many(M, 17, 10, 4)):
        y = r.uniform(-22, 22); h = r.uniform(13, 21) * (1, 1.2, 1.6)[M.q]; w = h * r.uniform(.95, 1.4); j = i % 4
        if j == 0: M.card('grass', (r.uniform(-3, 1), y, r.uniform(1.5, 3.5)), (1.0, y * .02 + r.normal(0, .2), r.uniform(.15, .45)), (0, 1, 0), h, (-20, y, -14), w=w, bend=r.uniform(.6, 1.0), seg=2, up=.5)
        elif j < 3: M.card('grass', (3.0, y, r.uniform(-4, 1)), (r.uniform(.12, .3), r.normal(0, .22), -1.0), (0, 1, 0), h * .95, (-20, y, -10), w=w, up=.3)
        else: M.card('grass', (r.uniform(-20, -3), y, 3.5), (r.uniform(0, .4), r.normal(0, .25), 1.0), ring(r.uniform(.9, 2.2)), h, (-14, 0, -10), w=w, up=.6)
    for i in range(many(M, 4, 2, 1)): y = r.uniform(-14, 14); h = r.uniform(17, 27); M.card(('bramble', 'twigB')[i % 2], (r.uniform(-24, -8), y, 1), (.25, y * .02, 1.0), ring(r.uniform(.4, 2.6)), h, (-16, 0, -8), w=h * 1.3, up=.6)
    M.hbox(-24, 0, -20, 20, -2, 6)


def footing(M, L, seed, thick):
    """what grows where the earth meets the stones at the foot of a bank: dead grass in clumps, thickest against the stones and thinner out to the field, a few dry stalks, a bramble. y = 0 is the foot of the stones, +y looks
    into the wall, the ground is z = 0 (ground_dress.toes puts it on the earth there, sunk by 2)"""
    r = M.r; c = r.uniform(-.48, .48, 6) * L
    for i in range(many(M, int(30 * thick), int(17 * thick), 7)):
        x = float(np.clip(c[i % 6] + r.normal(0, 8), -L / 2, L / 2)); y = -abs(r.normal(0, 9)) + 4; h = (r.uniform(12, 23) - .35 * abs(y)) * (1, 1.2, 1.6)[M.q]; w = h * r.uniform(.8, 1.3)
        if i % 5 < 3: M.card('grass', (x, y, -1.5), (r.normal(0, .25), -r.uniform(.1, .5), 1.0), ring(r.uniform(-.8, .8)), h, (x, 14, -8), w=w, up=.6)
        else: M.card('grass', (x, y, -.5), (r.normal(0, .5), -1.0, r.uniform(.12, .4)), (1, 0, 0), h, (x, 14, -10), w=w, bend=r.uniform(.3, .7), seg=2, up=.55)      # laid down by snow
    for i in range(many(M, int(7 * thick), 4, 1)):
        x = r.uniform(-.45, .45) * L; h = r.uniform(20, 36) * (1, 1.1, 1.3)[M.q]; M.card(('bramble', 'twigB', 'twigA')[i % 3], (x, r.uniform(-6, 5), -2), (r.normal(0, .3), -r.uniform(0, .35), 1.0), ring(r.uniform(-.9, .9)), h, (x, 12, -8), w=h * r.uniform(.8, 1.2), up=.6)
    t = np.linspace(0, 1, 6)
    for i in range(many(M, 2, 1, 0)): x0 = r.uniform(-.4, .4) * L; e = r.uniform(-30, 30); M.tube(np.stack([x0 + e * t, 4 - 30 * t, -1 + 40 * t * (1 - t)], -1), np.linspace(.34, .16, 6), n=3, caps=False)      # a cane that arches out and roots again
    M.hbox(-L * .45, L * .45, -8, 6, -2, 6)


MODELS = {'foot_a': (92.0, 71, 1.0), 'foot_b': (92.0, 73, .75), 'foot_c': (56.0, 79, .7), 'hedge_a': (148.0, 11, .25), 'hedge_b': (148.0, 29, .8), 'hedge_c': (104.0, 3, .5), 'end': (40.0, 67, 1.0), 'fringe_a': (148.0, 5, 1.0), 'fringe_b': (148.0, 23, .8), 'fringe_c': (86.0, 41, .62)}


def mesh(name, q): M = MG.Mesh(q, MODELS[name][1]); (endpiece if name == 'end' else footing if name[:4] == 'foot' else hedge if name[:5] == 'hedge' else fringe)(M, *MODELS[name]); return M


def models():
    import modelio; d = ADD + '/' + REL; os.makedirs(d, exist_ok=True); J = {}
    for m in MODELS:
        tri, ms = [], []
        for q in (0, 1, 2):
            M = mesh(m, q); P, NN, U, S = M.done(); ok = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 2e-3; P, NN, U, S = P[ok], NN[ok], U[ok], S[ok]; assert np.isfinite(P).all() and np.isfinite(NN).all() and (S == 'green').all(), m
            n = 'cf_b_%s_lod%d' % (m, q); tri.append(len(P)); ms.append(n); MG.smd('%s/%s.smd' % (d, n), P, NN, U, S)
            if not q: H, lo, hi = [MG.thin(h) for h in M.hulls], P.min((0, 1)), P.max((0, 1))
        modelio.write_hull_smd('%s/cf_b_%s_hull0.smd' % (d, m), [H[0]])
        open('%s/cf_b_%s.vmdl' % (d, m), 'w', newline='\n').write(modelio.vmdl_text('cf_b_' + m, REL, ms, [('cf_g_green.vmat', SHEET)], ['cf_b_%s_hull0' % m], surface='foliage', lod_thresholds=[v / modelio.LOD_SCALE for v in (0, 28, 75)]))
        J[m] = dict(tris=tri, min=lo.round(1).tolist(), max=hi.round(1).tolist()); print(m, J[m], flush=True); assert tri[0] > tri[1] > tri[2] and tri[2] <= 600
    json.dump(J, open(OUT + '/banks.json', 'w'), indent=1); print('ok')


def draw(q=0):
    MG.OUT = OUT; MG.mesh = mesh; MG.draw(list(MODELS), q)


if __name__ == '__main__':
    if sys.argv[1:2] == ['draw']: draw(int(next((a[2:] for a in sys.argv if a.startswith('q=')), 0)))
    else: models()
