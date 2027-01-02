"""test_seams.py: made-up junctions against tools/gen/seams.py, as nasty as a hand-made layout gets. Judged with shapely and numpy alone; the module's own check() is only asked last, to see whether it agrees.

  python test/gen/test_seams.py                        all cases, one line each, exit 1 on a failure (at most 3 processes, under 90 s)
  python test/gen/test_seams.py hairpin pit [-v]       only these; -v lists every fault with its place
  python test/gen/test_seams.py --layout               also the whole layout (not one of the made-up ones)
  python test/gen/test_seams.py [names] --shots [--tex folder]     contact sheets out/pics/seams_cases_eye_N.jpg and seams_cases_top_N.jpg in models/ground, 20 cases each
  python test/gen/test_seams.py --draw                 only the junctions as given, without seams.py: out/pics/seams_cases_plan.png
What is looked at (see Judge): cover without holes and double ground, every border metre, every corner of three, T-joints, heights, kerb steps, mouths and doors, normals, size of the pictures, mirrored stones, paint and texture place over the seams,
what a strip shows at its rim against its neighbour there, areas kept, houses and pits left alone, the same result twice (two processes with different hash seeds) and however a polygon is wound. AI-generated for skink52."""
import hashlib, json, math, os, subprocess, sys, threading, time
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'NUMBA_NUM_THREADS'): os.environ.setdefault(k, '1')
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); GROUND = ROOT + '/models/ground'; PICS = GROUND + '/out/pics'
for p in (ROOT + '/tools/gen', GROUND): sys.path.insert(0, p)
import shapely
from shapely import STRtree
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box as Box
SURF = ('sett', 'cobble', 'yard', 'asphalt', 'slab', 'base', 'gravel', 'ballast', 'ash', 'earth', 'mud', 'ice', 'grass', 'snow'); GREY = .85


# ================================================================ the junctions
def at(r, deg, o=(0, 0)): return o[0] + r * math.cos(math.radians(deg)), o[1] + r * math.sin(math.radians(deg))
def road(id, mat, line, half=170, **k): return dict(id=id, mat=mat, line=[tuple(map(float, q)) for q in line], half=half, **k)
def ray(id, mat, deg, half=170, r0=0, r=1100, o=(0, 0)): return road(id, mat, [at(r0, deg, o), at(r, deg, o)], half)
def yard(id, mat, *q): return dict(id=id, mat=mat, poly=[tuple(map(float, c)) for c in (q if len(q) > 2 else [(q[0][0], q[0][1]), (q[1][0], q[0][1]), q[1], (q[0][0], q[1][1])])])
def ring(o, r, n, a0=0.0): return [at(r, a0 + 360 * i / n, o) for i in range(n)]
def ends(a, m=('sett', 'asphalt', 'earth')): return [ray('w', m[0], 180), ray('e', m[1], 0), ray('a', m[2], a)]


def pairs(k, n=4):
    """every pair of surfaces once as two yards side by side on a free ground that is neither of them"""
    P = [(a, b) for i, a in enumerate(SURF) for b in SURF[i + 1:]][k::n]; R = []
    for i, (a, b) in enumerate(P): x, y = i % 5 * 560 - 1120, i // 5 * 560 - 1120; R += [yard('%da_%s' % (i, a), a, (x - 200, y - 200), (x, y + 200)), yard('%db_%s' % (i, b), b, (x, y - 200), (x + 200, y + 200))]
    return R


tilt = lambda x, y: .2 * np.asarray(x, float) + .03 * np.asarray(y, float)                                   # 20 per cent
hump = lambda x, y: 40 * np.exp(-(np.asarray(x, float) ** 2 + np.asarray(y, float) ** 2) / 300 ** 2)
TOWN = lambda x, y: np.ones(np.shape(x), bool)
OPEN = lambda x, y: np.zeros(np.shape(x), bool)
HALF = lambda x, y: np.asarray(x) < 0                                                                       # the town ends in the middle of the junction
L_ = lambda id, mat, s=1: yard(id, mat, *[(0, 0), (0, -400 * s), (400 * s, -400 * s), (400 * s, 400 * s), (-400 * s, 400 * s), (-400 * s, 0)])
# name -> (regions, options). r: radius of the disc that is judged, round o. base, near, height, obstacles, keep as in plan(); drop: lines a tank drives besides the roads themselves; twin: the same place given in another way
C = {
    # ---- roads that meet as they should
    't_90': ([road('ring', 'cobble', [(-1200, 0), (1200, 0)]), road('lane', 'asphalt', [(0, 0), (0, 1100)])], dict(near=TOWN)),
    't_60': ([road('main', 'asphalt', [(-1200, 0), (1200, 0)]), ray('lane', 'gravel', 60)], {}),
    'y_120': (ends(0)[:0] + [ray('a', 'sett', 90), ray('b', 'asphalt', 210), ray('c', 'earth', 330)], {}),
    'x_90': ([road('ew', 'asphalt', [(-1100, 0), (1100, 0)]), road('ns', 'slab', [(0, -1100), (0, 1100)], 150)], dict(near=HALF)),
    'star_5': ([ray(m, m, a) for m, a in (('sett', 10), ('asphalt', 75), ('gravel', 150), ('slab', 222), ('earth', 300))], dict(r=800)),
    # ---- three ends in one point, like bridge_street, north_road and field_lane at -1680, 2010
    'ends_20': (ends(20), dict(r=950)), 'ends_45': (ends(45, ('asphalt', 'sett', 'gravel')), dict(r=800)), 'ends_70': (ends(70, ('cobble', 'asphalt', 'slab')), dict(near=TOWN)),
    'ends_110': (ends(110, ('asphalt', 'cobble', 'earth')), {}), 'ends_160': (ends(160, ('sett', 'asphalt', 'earth')), dict(r=950)),
    'layout_w': ([road('field_lane', 'earth', [(-700, -900), (-340, -420), (0, 0)]), road('north_road', 'asphalt', [(1050, 560), (480, 190), (0, 0)]), road('bridge_street', 'sett', [(614, -1136), (260, -520), (0, 0)])], {}),
    # ---- ends that do not quite meet
    'before_5': ([road('main', 'asphalt', [(-1100, 0), (1100, 0)]), road('lane', 'sett', [(0, 175), (0, 1100)])], {}),
    'inside_5': ([road('main', 'asphalt', [(-1100, 0), (1100, 0)]), road('lane', 'earth', [(0, 165), (60, 1100)], 120)], {}),
    'past_30': ([road('main', 'sett', [(-1100, 0), (1100, 0)]), road('lane', 'asphalt', [(0, -200), (0, 1100)], 140)], dict(near=TOWN)),
    # ---- side by side, at a small angle
    'side_10': ([road('a', 'asphalt', [(-900, 0), (900, 0)]), road('b', 'sett', [(-900, 350), (900, 350)])], {}),
    'side_40': ([road('a', 'asphalt', [(-900, 0), (900, 0)]), road('b', 'gravel', [(-900, 380), (900, 380)])], dict(near=TOWN)),
    'cross_12': ([road('a', 'asphalt', [(-1700, 0), (1700, 0)]), road('b', 'earth', [at(1700, 192), at(1700, 12)], 110)], dict(r=1400)),
    # ---- lines that come back on themselves
    'loop_chord': ([road('loop', 'cobble', ring((0, 0), 620, 20) + [at(620, 0)], loop=True), road('chord', 'asphalt', [at(620, 130), at(620, -40)], 120)], dict(near=TOWN, r=900)),
    'hairpin': ([road('pin', 'asphalt', [(-900, 110), (0, 110), (70, 60), (70, -60), (0, -110), (-900, -110)])], dict(r=700)),
    'hairpin_wide': ([road('pin', 'sett', [(-900, 240), (0, 240), (120, 190), (190, 90), (190, -90), (120, -190), (0, -240), (-900, -240)]), yard('eye', 'grass', (-500, -40), (-200, 40))], dict(near=TOWN, r=700)),
    's_bend': ([road('s', 'sett', [(x, 190 * math.sin(x / 150)) for x in range(-800, 801, 20)])], {}),
    'eight': ([road('8', 'asphalt', [(560 * math.sin(t), 420 * math.sin(2 * t)) for t in np.linspace(0, 2 * math.pi, 49)[:-1]] + [(0.0, 0.0)], 100, loop=True)], dict(r=900)),
    # ---- yards
    'concave': ([L_('l', 'cobble')], dict(near=TOWN)), 'concave_soft': ([L_('l', 'ash'), yard('in', 'gravel', (0, 0), (-400, -400))], {}),
    'yard_edge': ([road('r', 'asphalt', [(-900, 0), (900, 0)]), yard('y', 'yard', (-300, 170), (300, 560))], {}),
    'yard_over_3': ([yard('y', 'cobble', (-300, 167), (300, 560)), road('r', 'asphalt', [(-900, 0), (900, 0)])], dict(near=TOWN)),
    'yard_gap_3': ([yard('y', 'slab', (-300, 173), (300, 560)), road('r', 'sett', [(-900, 0), (900, 0)])], dict(near=TOWN)),
    'yard_in_road': ([road('r', 'asphalt', [(-900, 0), (900, 0)]), yard('y', 'sett', (-120, -60), (90, 70))], {}),
    'road_in_yard': ([yard('y', 'cobble', *ring((0, 0), 520, 9, 13)), road('r', 'asphalt', [(-60, 40), (1100, 300)], 130)], dict(near=TOWN)),
    'yards_3': ([yard('a', 'slab', (0, 0), (420, 420)), yard('b', 'gravel', (-420, 0), (0, 420)), yard('c', 'earth', (-420, -420), (420, 0))], {}),
    'checker': ([yard('a', 'slab', (0, 0), (420, 420)), yard('b', 'asphalt', (-420, 0), (0, 420)), yard('c', 'slab', (-420, -420), (0, 0)), yard('d', 'asphalt', (0, -420), (420, 0))], {}),
    'sliver_4': ([yard('a', 'asphalt', (-420, -300), (-2, 300)), yard('b', 'cobble', (2, -300), (420, 300))], {}),
    'needle': ([yard('a', 'sett', (-600, 0), (600, 0), (600, 300), (-600, 300)), yard('b', 'asphalt', (-600, 0), (-600, -300), (600, -300), (600, -25))], {}),       # a wedge of grass from 0 to 25 u
    # ---- what stands in the way
    'pit': ([road('ew', 'asphalt', [(-1000, 0), (1000, 0)]), ray('n', 'earth', 90)], dict(obstacles=[[(-90, 110), (60, 110), (60, 230), (-90, 230)]])),
    'houses': ([road('r', 'sett', [(-1000, 0), (1000, 0)]), ray('n', 'asphalt', 90, 120)], dict(near=TOWN, obstacles=[[(-600, 178), (-126, 178), (-126, 500), (-600, 500)], [(130, 190), (640, 190), (640, 520), (130, 520)]], keep=[(-400, 176, 40), (300, 180, 40)])),
    'door_corner': ([road('r', 'cobble', [(-1000, 0), (1000, 0)]), ray('n', 'sett', 90, 150)], dict(near=TOWN, obstacles=[[(200, 260), (240, 220), (620, 220), (620, 600), (200, 600)]], keep=[(190, 215, 50), (-165, 190, 30), (-165, 300, 30)])),
    'tank_over': ([road('r', 'asphalt', [(-1000, 0), (1000, 0)])], dict(near=TOWN, keep=[[(-500, -800), (-80, 0), (500, 800)]], drop=[[(-500, -800), (-80, 0), (500, 800)]])),
    # ---- careless data
    'zero': ([road('r', 'asphalt', [(-900, 0), (-900, 0), (-200, 0), (-200, 0), (-200, 0), (900, 60), (900, 60)]), yard('y', 'cobble', (-200, 400), (-200, 400), (200, 400), (200, 400), (200, 600), (-200, 600), (-200, 400))], {}),
    'doubled': ([road('r', 'sett', [(-900, 0), (-300, 0), (-299.99, .01), (0, 0), (0, .004), (900, 0)]), road('r2', 'sett', [(900, 0), (0, 0), (-900, 0)]), yard('y', 'gravel', (-300, 170), (0, 170.01), (300, 170), (300, 500), (-300, 500))], {}),
    'wound': ([yard('a', 'slab', *[(0, 0), (420, 0), (420, 420), (0, 420)][::-1]), yard('b', 'asphalt', *[(-420, 0), (0, 0), (0, 420), (-420, 420)]), road('r', 'sett', [(-900, -180), (900, -180)])],
        dict(twin=[yard('a', 'slab', (0, 0), (420, 0), (420, 420), (0, 420)), yard('b', 'asphalt', *[(-420, 0), (0, 0), (0, 420), (-420, 420)][::-1]), road('r', 'sett', [(900, -180), (-900, -180)])])),
    'stub': ([road('main', 'asphalt', [(-1000, 0), (1000, 0)]), road('stub', 'slab', [(0, 60), (0, 215)], 150), road('path', 'earth', [(-400, 0), (-430, 900)], 36)], {}),
    'far': ([ray('a', 'asphalt', 97, o=(12011.3, -13007.9)), ray('b', 'sett', 215, o=(12011.3, -13007.9)), ray('c', 'gravel', 340, 150, o=(12011.3, -13007.9))], dict(o=(12011.3, -13007.9))),
    # ---- slopes
    'slope_20': ([road('ew', 'asphalt', [(-1000, 0), (1000, 0)]), ray('n', 'sett', 80)], dict(near=TOWN, height=tilt)), 'hump': (ends(70), dict(height=hump)),
    # ---- every pair of surfaces
    'pairs_a': (pairs(0), dict(r=1500, base='grass', o=(0, 0))), 'pairs_b': (pairs(1), dict(r=1500, base='earth', near=TOWN)), 'pairs_c': (pairs(2), dict(r=1500, base='snow')), 'pairs_d': (pairs(3), dict(r=1500, base='asphalt', near=TOWN)),
}


def look(x, y):
    """the paint of the made-up ground: snow as a share, wetness as paint, tint. Smooth, different everywhere, so that a strip that does not listen is found out"""
    x, y = np.asarray(x, float), np.asarray(y, float); g = GREY * (1 + .06 * np.sin(x / 310 + y / 170)); return dict(b=.45 + .4 * np.sin(x / 190) * np.cos(y / 230), snow=.35 + .25 * np.sin(x / 270 + 1) * np.cos(y / 330), wet=.25 + .2 * np.sin(y / 290), tint=np.stack([g, g * .99, g * 1.01], -1))


# ================================================================ the judge
def plain(r):
    """a region as a polygon, without the module's help"""
    if r.get('poly'): return shapely.make_valid(Polygon(r['poly'])).buffer(0)
    ln = shapely.remove_repeated_points(LineString(r['line']), .05); k = list(ln.coords)
    if r.get('loop'):
        k = k if k[0] == k[-1] else k + k[:1]; return shapely.union_all([LineString(k).buffer(r['half'], cap_style='flat', join_style='mitre', mitre_limit=2), LineString([k[-2], k[0], k[1]]).buffer(r['half'], cap_style='flat', join_style='mitre', mitre_limit=2)])
    return ln.buffer(r['half'], cap_style='flat', join_style='mitre', mitre_limit=2)


def painter(regions, base, D):
    """the plain painter's order: surface -> its area in the disc D"""
    free, out = D, {}
    for r in regions[::-1]: g = plain(r); out.setdefault(r['mat'], []).append(free & g); free = free - g
    out.setdefault(base, []).append(free); return {m: shapely.union_all(v) for m, v in out.items()}


def whole(g, e=1 / 256):
    """only the areas of a geometry, on a fine grid: GEOS cannot subtract rings that touch themselves within a rounding error"""
    return shapely.union_all([q for q in shapely.get_parts(shapely.set_precision(shapely.union_all([q for q in shapely.get_parts(g) if q.geom_type == 'Polygon']), e)) if q.geom_type == 'Polygon'])
def lines(g): return [q for q in shapely.get_parts(g, return_index=False) if q.geom_type == 'LineString'] if not g.is_empty else []
def spots(g, least, n=3):
    """a small area as words: size and place of its largest parts"""
    p = sorted((q for q in shapely.get_parts(g) if q.area > least), key=lambda q: -q.area); return ['%.1f u2 at %.0f,%.0f' % (q.area, *q.representative_point().coords[0]) for q in p[:n]] + (['and %d more' % (len(p) - n)] if len(p) > n else [])


ORDER = ('asphalt', 'sett', 'cobble', 'slab', 'base', 'yard', 'gravel', 'ballast', 'ash', 'ice', 'earth', 'mud', 'grass', 'snow')                      # which road is the greater one (SEAMS.md, rule 1)


class Judge:
    def __init__(s, name, P, regions, k):
        s.P, s.bad, s.info = P, [], {}; s.o = k.get('o', (0, 0)); b = shapely.union_all([plain(q) for q in regions]).bounds; s.D = Point(s.o).buffer(k.get('r', 650), 32) & Box(b[0] - 250, b[1] - 250, b[2] + 250, b[3] + 250); s.O = k['obst'] if 'obst' in k else shapely.union_all([Polygon(q) for q in k.get('obstacles', ())]); s.D = (s.D & k['dom'] if 'dom' in k else s.D) - s.O; s.k, s.regions, s.base = k, regions, k.get('base', 'grass')
        import g2_table as TB, g2_pairs as GP
        for q, v in getattr(GP, 'EXTRA', {}).items(): TB.MAT.setdefault(q, v)
        s.TB, s.RIM = TB, GP.RIM; W = P.pieces; n = len(W); g = lambda a, m: np.array([np.asarray(getattr(q, a), float).reshape(3, *m) for q in W]).reshape(n, 3, *m)
        s.n = n; s.xy, s.dz, s.uv, s.pa, s.ti = g('xy', (2,)), g('dz', ()), g('uv', (2,)), g('paint', (3,)), g('tint', (3,)); s.mat = np.array([q.mat for q in W]); s.sg = np.array([q.sg for q in W]); s.sg = s.sg if s.sg.ndim == 1 else s.sg[:, 0]
        e1, e2 = s.xy[:, 1] - s.xy[:, 0], s.xy[:, 2] - s.xy[:, 0]; s.ar = (e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2; s.T = shapely.polygons(s.xy) if n else np.zeros(0, object); s.tree = STRtree(s.T); s.mid = s.xy.mean(1)
        # slope of the strip itself over the plan: the gradient of dz
        d1, d2 = s.dz[:, 1] - s.dz[:, 0], s.dz[:, 2] - s.dz[:, 0]; a = np.where(np.abs(s.ar) < 1e-9, 1e-9, s.ar) * 2; s.grad = np.stack([(d1 * e2[:, 1] - d2 * e1[:, 1]) / a, (d2 * e1[:, 0] - d1 * e2[:, 0]) / a], 1); s.steep = np.hypot(*s.grad.T) > 1
        key = np.round(s.xy.reshape(-1, 2) * 64).astype(np.int64); s.V, i = np.unique(key, axis=0, return_inverse=True); s.V = s.V / 64.; s.t = i.reshape(-1, 3); s.stone = s.mat == 'g_edge'

    def no(s, what, n=None, where=()):
        s.bad.append((what, n, [w if isinstance(w, str) else '%.0f,%.0f' % tuple(w) for w in list(where)[:4]]))

    def run(s):
        inside = lambda p: shapely.contains_xy(s.D, p[:, 0], p[:, 1]); s.inT = inside(s.mid) if s.n else np.zeros(0, bool)
        for f in (s.cover, s.borders, s.corners, s.joints, s.height, s.drive, s.shape, s.pictures, s.paint, s.rim, s.fade, s.areas, s.obstacles, s.finished):
            try: f()
            except Exception as e: import traceback; s.no('the test itself fell over in %s: %r %s' % (f.__name__, e, traceback.format_exc().strip().splitlines()[-3].strip()[:90]))
        return s.bad

    # ------------------------------------------------ plan
    def cover(s):
        F = [(f.mat, f.poly & s.D) for f in s.P.faces]; U = [(f.mat, f.poly & s.D) for f in s.P.surfaces]; s.F = {}; s.U = {}; W = shapely.union_all(s.T) if s.n else Polygon(); s.W = W
        for L, d in ((F, s.F), (U, s.U)):
            for m, g in L: d.setdefault(m, []).append(g)
        s.F = {m: shapely.union_all(v) for m, v in s.F.items()}; s.Ul, s.U = [g for _, g in U], {m: shapely.union_all(v) for m, v in s.U.items()}; f = shapely.union_all(list(s.F.values())); u = shapely.union_all(s.Ul)
        for what, hole in (('surfaces leave a hole', s.D - f), ('surfaces and strips leave a hole', s.D - u - W), ('the cut is not what the strips fill', (s.P.cut ^ W) & s.D)):
            q = hole.buffer(-.01).buffer(.01) if not hole.is_empty else hole
            if q.area > .5: s.no('%s: %s' % (what, ', '.join(spots(q, .05))))
        for what, gs in (('surfaces lie over each other', [g for _, g in F]), ('surfaces without strips lie over each other', s.Ul)):
            x = sum(g.area for g in gs) - shapely.union_all(gs).area
            if x > .5: s.no('%s: %.1f u2' % (what, x))
        x = u & W & s.D
        if x.area > .5: s.no('strip over a surface: ' + ', '.join(spots(x, .05)))
        x = s.ar[s.ar > 0].sum() - W.area
        if x > .5:
            i, j = s.tree.query(s.T, 'intersects'); m = i < j; i, j = i[m], j[m]; a = shapely.area(shapely.intersection(s.T[i], s.T[j])); m = a > .02; s.no('strips over each other: %.1f u2' % x, int(m.sum()), s.mid[i[m][np.argsort(-a[m])]])
        r = np.random.default_rng(5); p = r.uniform(-1, 1, (2000, 2)) * s.k.get('r', 650) + s.o; p = p[shapely.contains_xy(s.D, p[:, 0], p[:, 1])]; q = shapely.points(p); n = np.bincount(s.tree.query(q, 'within')[0], minlength=len(p)) if s.n else np.zeros(len(p), int)
        for g in s.Ul: n += shapely.contains_xy(g, p[:, 0], p[:, 1])
        if (n != 1).any(): s.no('dropped pebbles that fell on nothing %d, on two %d' % ((n == 0).sum(), (n > 1).sum()), None, p[n != 1])

    def outline(s, g): return LineString() if g.is_empty else shapely.union_all([q.boundary for q in shapely.get_parts(g) if q.geom_type == 'Polygon'])

    def borders(s):
        """every metre where two surfaces meet lies under a strip, and no two different surfaces touch beside the strips"""
        W = s.W.buffer(.3); m = sorted(s.F); tot = bare = 0; where = []; s.B = []
        for i, a in enumerate(m):
            for b in m[i + 1:]:
                g = shapely.intersection(s.outline(s.F[a]), s.F[b].buffer(.02)); L = g.length
                if L < .5: continue
                tot += L; s.B.append(g); o = g - W
                if o.length > 2: bare += o.length; where += ['%s|%s %.0f u at %.0f,%.0f' % (a, b, o.length, *o.representative_point().coords[0])]
                v = shapely.intersection(s.outline(s.U[a]), s.U[b].buffer(.02)) if a in s.U and b in s.U else None
                if v is not None and v.length > 1: where += ['knife edge %s|%s %.0f u at %.0f,%.0f' % (a, b, v.length, *v.representative_point().coords[0])]
        if where: s.no('border without treatment', len(where), where)
        n = {q for b in s.P.borders if not b.treatment for q in b.mats}
        if n: s.no('borders listed without a treatment: %s' % n)
        L = sum(b.length for b in s.P.borders); s.info['border'] = tot
        if L < .6 * tot: s.no('the list of borders has %.0f u, the plan %.0f u' % (L, tot))

    def corners(s):
        """every point with three surfaces has an entry in nodes and lies inside the strips, with room round it"""
        m = sorted(s.F); G = [s.F[a] for a in m]; V = np.unique(np.round(np.concatenate([shapely.get_coordinates(g) for g in G]), 2), axis=0); V = V[shapely.contains_xy(s.D.buffer(-20), V[:, 0], V[:, 1])]; q = shapely.points(V); n = sum((shapely.distance(g, q) < .05).astype(int) for g in G) if len(V) else np.zeros(0); K = V[n >= 3] if len(V) else V; one = []
        for p in K:
            if not any(math.dist(p, c) < 3 for c in one): one.append(tuple(p))
        N = np.array([np.asarray(q.at, float).ravel()[:2] for q in s.P.nodes]).reshape(-1, 2); s.info['corners'] = len(one); miss, naked = [], []
        for p in one:
            if not len(N) or np.hypot(*(N - p).T).min() > 30: miss.append(p)
            if (Point(p).buffer(5) - s.W).area > 2: naked.append(p)
        pinch = []                                                                                 # where no stone closes the corner the three must run into each other: 20 u round it nothing plain
        Q = shapely.union_all(s.T[s.stone]) if s.stone.any() else Polygon()
        for p in one:
            if p not in naked and Q.distance(Point(p)) > 3 and ((Point(p).buffer(20) & s.D) - s.W).area > 40: pinch.append('%.0f %% plain within 20 u of %.0f,%.0f' % (((Point(p).buffer(20) & s.D) - s.W).area / 12.5, *p))
        if pinch: s.no('blends pinched to a point at a corner of three', len(pinch), pinch)
        for a, g in s.F.items():
            for q in shapely.get_parts((whole(g) - whole(g.buffer(-12).buffer(13, join_style='mitre'))) & s.D.buffer(-30)):
                if q.area > 1500: s.no('sliver of %s under 24 u wide, %.0f u2' % (a, q.area), None, [q.representative_point().coords[0]])
        if miss: s.no('corner of three without an entry in nodes', len(miss), miss)
        if naked: s.no('corner of three without a piece over it', len(naked), naked)
        x = [q for q in s.P.nodes if not getattr(q, 'corner', None)]
        if x: s.no('nodes without a corner treatment', len(x))

    def joints(s):
        """a corner of one triangle on the side of another: the cracks light falls through"""
        if not s.n: return
        E = np.concatenate([s.t[:, [0, 1]], s.t[:, [1, 2]], s.t[:, [2, 0]]]); S = np.sort(E, 1); u, c = np.unique(S, axis=0, return_counts=True); a, b = s.V[u[:, 0]], s.V[u[:, 1]]; L = shapely.linestrings(np.stack([a, b], 1)); i, j = STRtree(L).query(shapely.points(s.V), 'dwithin', .03); m = (u[j, 0] != i) & (u[j, 1] != i); i, j = i[m], j[m]; d = b[j] - a[j]; f = ((s.V[i] - a[j]) * d).sum(1) / (d ** 2).sum(1); m = (f > 1e-6) & (f < 1 - 1e-6); k = np.unique(i[m])
        if len(k): s.no('T-joints', len(k), s.V[k])
        if (c > 2).any(): s.no('sides with more than two triangles', int((c > 2).sum()), a[c > 2])
        s.rimE = u[c == 1]; R = np.unique(s.rimE)
        # the surfaces beside the strips have the same corners
        g = [q for q in s.Ul if not q.is_empty]; C = np.concatenate([shapely.get_coordinates(q) for q in g]); near = lambda P, Q: shapely.STRtree(shapely.points(Q)).query_nearest(shapely.points(P), return_distance=True, all_matches=False)[1]
        on = np.zeros(len(R), bool); q = shapely.points(s.V[R])
        for x in g: on |= shapely.distance(s.outline(x), q) < .03
        q = R[on]; d = near(s.V[q], C) if len(q) else np.zeros(0); k = q[d > .05]; k = k[shapely.contains_xy(s.D.buffer(-2), s.V[k, 0], s.V[k, 1])]
        if len(k): s.no('strip corners on a plain side of the surface beside them', len(k), s.V[k])
        C = C[shapely.contains_xy(s.D.buffer(-2), C[:, 0], C[:, 1])]; w = C[shapely.distance(s.W.boundary, shapely.points(C)) < .03]; d = near(w, s.V) if len(w) else np.zeros(0)
        if (d > .05).any(): s.no('surface corners on a plain side of a strip', int((d > .05).sum()), w[d > .05])

    # ------------------------------------------------ height
    def z(s, p):
        """height of the strips over the ground at points, 0 beside them"""
        p = np.asarray(p, float).reshape(-1, 2); i, j = s.tree.query(shapely.points(p), 'dwithin', 1e-6); o = np.zeros(len(p)); o[i] = s.dz[j, 0] + ((p[i] - s.xy[j, 0]) * s.grad[j]).sum(1); return o

    def height(s):
        if not s.n: return
        z = s.dz.ravel(); i = s.t.ravel(); lo, hi = np.full(len(s.V), 1e9), np.full(len(s.V), -1e9); np.minimum.at(lo, i, z); np.maximum.at(hi, i, z); k = np.nonzero(hi - lo > .02)[0]
        if len(k): s.no('a corner at two heights (up to %.1f u)' % (hi - lo).max(), len(k), s.V[k])
        R = np.unique(s.rimE); R = R[shapely.contains_xy(s.D.buffer(-2), *s.V[R].T)]; R = R[shapely.distance(s.O, shapely.points(s.V[R])) > 1] if not s.O.is_empty else R; k = R[np.abs(hi[R]) > .05]
        if len(k): s.no('the rim of the strips stands off the ground (up to %.1f u)' % np.abs(hi[k]).max(), len(k), s.V[k])
        if s.dz.max() > 12 or s.dz.min() < -8: s.no('heights from %.1f to %.1f u' % (s.dz.min(), s.dz.max()))
        k = np.nonzero(s.steep & s.inT)[0]; s.info['kerb'] = int(len(k))
        if len(k):
            d = s.grad[k] / np.hypot(*s.grad[k].T)[:, None]; up = np.maximum(s.z(s.mid[k] + d * 2.5), s.dz[k].max(1)) - np.minimum(s.z(s.mid[k] - d * 2.5), s.dz[k].min(1)); w = up > 8.6
            if w.any(): s.no('kerb higher than 8.5 u (%.1f)' % up.max(), int(w.sum()), s.mid[k][w])
            w = np.hypot(*s.grad[k].T) > 40
            if w.any(): s.no('upright faces: not a height field for the Sheet', int(w.sum()), s.mid[k][w])
            w = ~s.stone[k] & (np.ptp(s.dz[k], 1) > .6)
            if w.any(): s.no('cliff in soft ground (%s)' % ' '.join(sorted(set(s.mat[k][w]))), int(w.sum()), s.mid[k][w])

    def drive(s):
        """tanks and men go along every road, over its end into what lies there, and through doors: nothing higher than a low stone under them"""
        L = [list(q) for q in s.k.get('drop', ())]; A = [(r, plain(r)) for r in s.regions if r.get('line')]
        for r, _ in A:
            k = [tuple(q) for q in shapely.remove_repeated_points(LineString(r['line']), .05).coords]
            if not r.get('loop'):
                for e, f in ((0, 1), (-1, -2)):                                                         # goes on over the end when another road or yard lies there
                    d = math.dist(k[e], k[f]); u = ((k[e][0] - k[f][0]) / d, (k[e][1] - k[f][1]) / d); far = (k[e][0] + u[0] * 60, k[e][1] + u[1] * 60)
                    if any(plain(q).contains(Point(far)) for q in s.regions if q is not r): k = [far] + k if e == 0 else k + [far]
            L.append((k, r['half']))
        where = []; w0 = 0.0
        for q in L:
            k, h = q if isinstance(q, tuple) else (q, 90); ln = LineString(k); m = np.arange(0, ln.length, 2.0); a, b = shapely.get_coordinates(shapely.line_interpolate_point(ln, m)), shapely.get_coordinates(shapely.line_interpolate_point(ln, np.minimum(m + 1, ln.length))); u = b - a; u /= np.maximum(np.hypot(*u.T), 1e-6)[:, None]; t = np.stack([-u[:, 1], u[:, 0]], 1)
            for o in (0, -56, 56, -72, 72):
                if abs(o) > h - 24: continue
                p = a + t * o; ok = shapely.contains_xy(s.D, *p.T) & (np.r_[np.hypot(*np.diff(p, axis=0).T), 2] < 6); z = s.z(p); d = np.abs(z[3:] - z[:-3]); w = (d > 2.3) & ok[3:] & ok[:-3]; w0 = max(w0, d[ok[3:] & ok[:-3]].max(initial=0))
                if w.any(): where.append(p[3:][w][0])
        if where: s.no('a step of %.1f u under the wheels of a road or tank route' % w0, len(where), where)
        where = []
        for q in s.k.get('keep') or ():
            if not np.isscalar(q[0]): continue
            r = (q[2] if len(q) > 2 else 56) * .7; g = np.arange(-r, r + .1, 3.0); X, Y = np.meshgrid(g, g); m = np.hypot(X, Y) < r; z = s.z(np.stack([X.ravel() + q[0], Y.ravel() + q[1]], 1)).reshape(X.shape); d = np.maximum(np.abs(np.diff(z, axis=0, n=1, append=z[-1:])), np.abs(np.diff(z, axis=1, append=z[:, -1:])))
            if (d[m] > 2.3).any(): where.append('%.1f u at %.0f,%.0f' % (d[m].max(), q[0], q[1]))
        if where: s.no('a kerb stands before a door', len(where), where)

    # ------------------------------------------------ triangles
    def shape(s):
        if not s.n: return
        k = s.ar <= 0
        if k.any(): s.no('faces that look down or have no area', int(k.sum()), s.mid[k])
        e = s.xy - np.roll(s.xy, 1, 1); L = np.hypot(e[..., 0], e[..., 1]).max(1); alt = 2 * np.abs(s.ar) / np.maximum(L, 1e-9); w = (alt < .3) & ~s.steep
        if w.any(): s.no('needles thinner than .3 u', int(w.sum()), s.mid[w])
        if L.max() > 200: s.no('a triangle %.0f u long: paint and ground cannot follow' % L.max(), int((L > 200).sum()), s.mid[L > 200])

    def pictures(s):
        """size, squeeze and hand of the texture on each face, measured on the face itself (a kerb's face is upright)"""
        if not s.n: return
        for m in set(s.mat):
            if m not in s.TB.MAT: s.no('material %s is not in g2_table.py' % m)
        U = np.array([s.TB.unit(m) if m in s.TB.MAT else 512 for m in s.mat], float); X = np.concatenate([s.xy, (s.dz * s.stone[:, None])[..., None]], -1); e1, e2 = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0]; l = np.maximum(np.linalg.norm(e1, axis=1), 1e-9); a = e1 / l[:, None]; n = np.cross(e1, e2); A = np.maximum(np.linalg.norm(n, axis=1), 1e-9); b = np.cross(n / A[:, None], a)
        E = np.stack([np.stack([l, 0 * l], 1), np.stack([(e2 * a).sum(1), (e2 * b).sum(1)], 1)], 2); d1, d2 = s.uv[:, 1] - s.uv[:, 0], s.uv[:, 2] - s.uv[:, 0]; d = np.stack([d1, d2], 2) * U[:, None, None]; ok = np.abs(np.linalg.det(E)) > .5; J = d[ok] @ np.linalg.inv(E[ok]); sv = np.linalg.svd(J, compute_uv=False); det = np.linalg.det(J); mid, ma, st, sp = s.mid[ok], s.mat[ok], s.stone[ok], s.steep[ok]; big = (s.ar[ok] > 4) & ~shapely.contains_xy(s.O, *s.mid[ok].T); lo = np.linalg.norm(X - np.roll(X, 1, 1), axis=-1).max(1)[ok]; slim = st & (sp | (A[ok] / lo < 3.2))                        # the plan reaches 4 u into the walls of the layout's houses: nobody sees that. Soft ground is measured from above, as the map lays it. Kerb face and bevel: only the length counts, a dropped kerb squeezes its face
        a2 = np.where(np.abs(s.ar) < 1e-9, 1e-9, s.ar)[:, None] * 2; e1, e2 = s.xy[:, 1] - s.xy[:, 0], s.xy[:, 2] - s.xy[:, 0]; r = (np.linalg.norm((d1[:, :1] * np.stack([e2[:, 1], -e2[:, 0]], 1) + d2[:, :1] * np.stack([-e1[:, 1], e1[:, 0]], 1)) / a2, axis=1) * 512)[ok]; sv[slim] = r[slim, None]
        hard = st | np.isin(ma, ('g_sett', 'g_fan', 'g_slab', 'g_base', 'g_yard')); lim = np.where(hard, 1.12, 1.2); w = ((sv[:, 0] > lim) | (sv[:, 1] < 1 / lim)) & big
        for t, q in (('stones', w & hard), ('soft ground', w & ~hard)):
            if q.any(): s.no('texture on %s %.2f to %.2f times its size' % (t, sv[q, 1].min(), sv[q, 0].max()), int(q.sum()), mid[np.nonzero(q)[0][np.argsort(-np.maximum(sv[q, 0], 1 / np.maximum(sv[q, 1], 1e-9)))]])
        w = (det > 0) & big
        if w.any(): s.no('mirrored picture (%s)' % ' '.join(sorted(set(ma[w]))), int(w.sum()), mid[w])
        import g2_edge as GE                                                                    # stones of a line stay inside their own row
        if s.stone.any():
            v = s.uv[s.stone][..., 1]; lo, hi = v.min(1), v.max(1); R = np.array([r[:2] for r in GE.ROWS.values()]); t = .6 / 512; k = ~((lo[:, None] >= R[:, 0] - t) & (hi[:, None] <= R[:, 1] + t)).any(1)
            if k.any(): s.no('faces of g_edge over more than one row of the picture', int(k.sum()), s.mid[s.stone][k])

    # ------------------------------------------------ paint
    def paint(s):
        if not s.n: return
        if min(s.pa.min(), s.ti.min()) < -1e-6 or s.pa.max() > 1 + 1e-6 or s.ti.max() > 1.6 or not all(np.isfinite(a).all() for a in (s.pa, s.ti, s.uv, s.dz)): s.no('paint out of 0..1 or not a number')
        i = s.t.ravel(); pa, ti, uv = s.pa.reshape(-1, 3), s.ti.reshape(-1, 3), s.uv.reshape(-1, 2); mats = sorted(set(s.mat)); mi = np.searchsorted(mats, np.repeat(s.mat, 3))
        def spread(key, a):
            """largest difference of a inside each group of corners"""
            _, k = np.unique(key, return_inverse=True); lo, hi = np.full((k.max() + 1, a.shape[1]), 1e9), np.full((k.max() + 1, a.shape[1]), -1e9); np.minimum.at(lo, k, a); np.maximum.at(hi, k, a); f = np.zeros(k.max() + 1, int); f[k] = np.arange(len(k)); return (hi - lo).max(1), f
        k = i * 100 + mi; k = np.where(np.repeat(s.stone, 3), k + (np.unique(s.sg, return_inverse=True)[1].repeat(3) + 1) * 10 ** 9, k); d, f = spread(k, pa); w = d > .03                  # kerb, gutter and edge course are stones of their own
        if w.any(): s.no('paint jumps inside one material (up to %.2f: %s)' % (d.max(), ' '.join(sorted({mats[mi[q]] for q in f[w]}))), int(w.sum()), s.V[i[f[w]]])
        d, f = spread(k, ti); w = d > .03
        if w.any(): s.no('tint jumps inside one material (up to %.2f)' % d.max(), int(w.sum()), s.V[i[f[w]]])
        k = ~np.isin(np.repeat(s.mat, 3), ('g_edge', 'g_sett', 'g_fan', 'g_slab', 'g_base', 'g_yard'))
        if k.any():
            U = np.repeat([s.TB.unit(m) if m in s.TB.MAT else 512 for m in s.mat], 3); d, f = spread((i * 100 + mi)[k], uv[k] * U[k, None]); w = d > .5
            if w.any(): s.no('texture place jumps inside soft ground (up to %.0f u)' % d.max(), int(w.sum()), s.V[i[k][f[w]]])
        sh = s.snow(s.mat, s.pa).reshape(-1); k = np.repeat(~s.stone & ~s.steep, 3); d, f = spread(i[k], sh.reshape(-1, 1)[k]); w = d > .12
        if w.any(): s.no('snow jumps from strip to strip (share up to %.2f)' % d.max(), int(w.sum()), s.V[i[k][f[w]]])
        d, f = spread(i[k], pa[k][:, 2:]); w = d > .12
        if w.any(): s.no('wetness jumps from strip to strip (up to %.2f)' % d.max(), int(w.sum()), s.V[i[k][f[w]]])
        # what the eye sees: the layers each corner shows, compared from material to material
        N = {'snow': 'trod', 'grass_long': 'grass', 'slab_worn': 'slab', 'asphalt_old': 'asphalt', 'sett_worn': 'sett', 'cobble_worn': 'cobble', 'mud': 'earth'}; names = sorted({N.get(l, l) for v in s.TB.MAT.values() for l in v['L']}); M3 = np.repeat(s.mat, 3); S_ = np.zeros((len(pa), len(names))); T, B = TABLE(), BSHARE(); x = np.linspace(0, 1, 41)
        for m in mats:
            if m not in s.TB.MAT: continue
            q = M3 == m; b, c = np.interp(pa[q, 0], x, B[m]) if m in B else pa[q, 0], np.interp(pa[q, 1], x, T[m]) if m in T else pa[q, 1]
            for l, v in zip(s.TB.MAT[m]['L'], ((1 - b) * (1 - c), b * (1 - c), c)): S_[q, names.index(N.get(l, l))] += v
        d, f = spread(i[k], S_[k]); w = d > .3
        if w.any(): s.no('two pictures meet on a line (share of a layer jumps by %.2f)' % d.max(), int(w.sum()), ['%s at %.0f,%.0f' % ('|'.join(sorted(set(M3[k][i[k] == i[k][f[z]]]))), *s.V[i[k][f[z]]]) for z in np.nonzero(w)[0][np.argsort(-d[w])][:4]])
        # stones of one row that lie against each other go on, or are cut at a joint
        import g2_edge as GE
        q = np.nonzero(s.stone & ~s.steep)[0]
        if len(q):
            R = list(GE.ROWS); lo = np.array([GE.ROWS[r][0] for r in R]); o = np.argsort(lo); row = o[np.clip(np.searchsorted(lo[o], s.uv[q][..., 1].mean(1), 'right') - 1, 0, len(R) - 1)]; E = np.concatenate([np.c_[s.t[q][:, [a, b]], q, np.full(len(q), a), np.full(len(q), b), row] for a, b in ((0, 1), (1, 2), (2, 0))]); flip = E[:, 0] > E[:, 1]; E[flip] = E[flip][:, [1, 0, 2, 4, 3, 5]]; E = E[np.lexsort((E[:, 1], E[:, 0]))]; m = (E[1:, :2] == E[:-1, :2]).all(1) & (E[1:, 5] == E[:-1, 5]); a, b = E[:-1][m], E[1:][m]
            A, B = [s.uv[e[:, 2][:, None], e[:, 3:5]] * 512 for e in (a, b)]; du = (A - B + [256, 0]) % [512, 1e9] - [256, 0]; jump = np.abs(du[..., 0]).max(1) > 1.0; half = np.zeros(len(a), bool)
            for n in np.nonzero(jump)[0]:
                J = np.asarray(getattr(GE, 'JOINTS', {}).get(R[a[n, 5]], (0,)), float)
                if not len(J): continue
                half[n] = any(np.abs((Q[n].mean(0)[0] - J + 256) % 512 - 256).min() > 2.5 for Q in (A, B)) and abs(s.V[a[n, 0]] - s.V[a[n, 1]]).max() > 1.5
            if half.any(): s.info['cut stones'] = int(half.sum())

    def snow(s, mat, pa):
        """share of snow a paint y stands for in its material"""
        T, B = TABLE(), BSHARE(); y = pa[..., 1]; o = y.copy(); x = np.linspace(0, 1, 41)
        for m in set(mat):
            k = mat == m
            if m in T: o[k] = np.interp(y[k], x, T[m])
            if m in s.TB.MAT and s.TB.MAT[m]['L'][1] in ('trod', 'snow'): o[k] = 1 - (1 - o[k]) * (1 - (np.interp(pa[k][..., 0], x, B[m]) if m in B else pa[k][..., 0]))             # two kinds of snow in one strip
        return o

    def rim(s):
        """at its outer side a strip shows what lies there: the neighbour's own layer, its snow, wetness and tint"""
        if not s.n: return
        edge = {tuple(e) for e in s.rimE.tolist()}; L = look if 'look' not in s.k else s.k['look']; bs = BSHARE(); E = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            q = np.sort(s.t[:, [a, b]], 1); E += [(i, a, b) for i, e in enumerate(map(tuple, q.tolist())) if e in edge]
        if not E: return
        E = np.array(E); A, B = s.xy[E[:, 0], E[:, 1]], s.xy[E[:, 0], E[:, 2]]; m = (A + B) / 2; d = B - A; l = np.hypot(*d.T); out = m + np.stack([d[:, 1], -d[:, 0]], 1) / np.maximum(l, 1e-9)[:, None] * .3; ok = shapely.contains_xy(s.D.buffer(-4), *m.T) & (l > .5); E, out, l = E[ok], out[ok], l[ok]; who = np.full(len(E), '', object)
        for step in (.3, .1, .03):                                                                  # first a step away, where a surface runs out in a thin tip less
            k = who == ''
            for a, g in s.U.items() if k.any() else (): who[np.nonzero(k)[0][shapely.contains_xy(g, *(out[k] + np.stack([-d[ok][k][:, 1], d[ok][k][:, 0]], 1) / l[k][:, None] * (.3 - step)).T)]] = a
        k = who == ''
        if (k & (l > 2)).any(): s.no('rim of a strip with nothing beside it', int((k & (l > 2)).sum()), out[k])
        bad, wh = {}, {}
        for n in np.nonzero((who != '') & (s.mat[E[:, 0]] != 'g_edge'))[0]:
            i, c = E[n, 0], E[n, 1:]; a = s.mat[i]; M = s.TB.MAT.get(a)
            if not M: continue
            want = s.RIM[who[n]][1]; x = s.pa[i, c, 0].mean(); share = np.interp(x, np.linspace(0, 1, 41), bs[a]) if a in bs else x; shown = {M['L'][0]: 1 - share}; shown[M['L'][1]] = shown.get(M['L'][1], 0) + share; got = shown.get(want, 0)
            if M['L'][1] in ('trod', 'snow'): got = got / max(1 - share, .02) if want == M['L'][0] and who[n] not in () else got               # its second layer is snow: that is compared below
            if got < .85: bad[who[n], a] = bad.get((who[n], a), 0) + l[n]; wh.setdefault((who[n], a), out[n])
        for (a, b), v in sorted(bad.items(), key=lambda q: -q[1])[:5]:
            if v > 3: s.no('beside %s the strip %s does not show %s, %.0f u' % (a, b, s.RIM[a][1], v), None, [wh[a, b]])
        for what, col, lim in (('snow', None, .15), ('wetness', 2, .15), ('tint', 3, .06)):
            i = E[:, 0]; k = np.nonzero((who != '') & (s.mat[i] != 'g_edge'))[0]
            if not len(k): break
            p = np.concatenate([s.xy[E[k, 0], E[k, j]] for j in (1, 2)]); T = L(p[:, 0], p[:, 1]); mt = np.concatenate([s.mat[E[k, 0]]] * 2); pa = np.concatenate([s.pa[E[k, 0], E[k, j]] for j in (1, 2)]); ti = np.concatenate([s.ti[E[k, 0], E[k, j]] for j in (1, 2)])
            if what == 'snow':
                g = s.snow(mt, pa)
                if s.base == 'snow' or any(r['mat'] == 'snow' for r in s.regions): keep = np.concatenate([who[k] != 'snow'] * 2)
                else: keep = np.ones(len(g), bool)
                d = np.abs(g - T['snow']) * keep
            elif what == 'wetness': d = np.abs(pa[:, 2] - T['wet'])
            else: d = np.abs(ti - T['tint']).max(1)
            w = d > lim
            if w.mean() > .01: s.no('%s at the rim of the strips is not that of the ground there (off by up to %.2f, %.0f %% of the corners: %s)' % (what, d.max(), 100 * w.mean(), ' '.join(sorted(set(mt[w])))), int(w.sum()), p[w])

    def fade(s):
        if not s.n: return
        p = s.V[np.setdiff1d(np.unique(s.rimE), s.t[s.stone])]; p = p[shapely.contains_xy(s.D.buffer(-2), *p.T)]; f = np.asarray(s.P.fade(p[:, 0], p[:, 1]), float); r = np.random.default_rng(3); q = r.uniform(-1, 1, (600, 2)) * s.k.get('r', 650) + s.o; g = np.asarray(s.P.fade(q[:, 0], q[:, 1]), float); d = shapely.distance(s.W, shapely.points(q))
        if g.min() < 0 or g.max() > 1: s.no('fade() leaves 0..1')
        if (f > .1).sum() > max(2, .01 * len(f)): s.no('fade() is not 0 at the rim of a strip', int((f > .1).sum()), p[f > .1])
        if (g[d > 90] < .99).any(): s.no('fade() is not 1 far from the strips')

    # ------------------------------------------------ the whole
    def areas(s):
        """planning moves a border, it does not eat a yard"""
        R = painter(s.regions, s.base, s.D); tot = sum(g.area for g in R.values()); s.info['moved'] = sum((R[m] - s.F.get(m, Polygon())).area for m in R)
        if abs(tot - sum(g.area for g in s.F.values())) > 25: s.no('area not kept: %.0f u2 of %.0f' % (sum(g.area for g in s.F.values()), tot))
        for m, g in R.items():
            for q in shapely.get_parts(g):
                core = q.buffer(-40)
                if core.area > 400 and (core & s.F.get(m, Polygon())).area < .6 * core.area and q.area < 6e4: s.no('%s of %.0f u2 at %.0f,%.0f is gone' % (m, q.area, *q.representative_point().coords[0]))
        A = [(r, plain(r)) for r in s.regions]
        for r, g in A:
            if not r.get('line'): continue
            ln = LineString(r['line']); m = np.arange(5, ln.length, 10.0); p = shapely.line_interpolate_point(ln, m); xy = shapely.get_coordinates(p); own = shapely.contains_xy(s.F.get(r['mat'], Polygon()), *xy.T) | ~shapely.contains_xy(s.D, *xy.T); K = ln.boundary if not r.get('loop') else None
            if K is not None and not K.is_empty: own |= shapely.distance(K, p) < 520
            less = r['half'] * 2
            for q, h in A:
                if q is r: continue
                if q.get('line') and not q.get('loop') and any(g.contains(Point(c)) or g.distance(Point(c)) < 20 for c in (q['line'][0], q['line'][-1])):                # it only ends here
                    less = -1 if ORDER.index(q['mat']) >= ORDER.index(r['mat']) and less != q['half'] * 2 + 260 else q['half'] * 2 + 260
                else: own |= shapely.distance(h, p) < 130
            L = 10 * int((~own).sum())
            if L > max(less, 30): s.no('road %s (%s) loses %d u of its axis to a road that only ends there' % (r['id'], r['mat'], L), None, xy[~own])

    def obstacles(s):
        for i, o in enumerate(s.k.get('obstacles', ())):
            x = Polygon(o).buffer(-1) & s.W; k = s.stone | (np.abs(s.dz).max(1) > 1.5) if s.n else []
            if s.n and k.any():
                y = Polygon(o).buffer(-2) & shapely.union_all(s.T[k])
                if y.area > 4: s.no('kerb or raised ground inside obstacle %d: %s' % (i, ', '.join(spots(y, 1))))

    def finished(s):
        """the vertex lists the map gets: height added, nothing looks down, shading normals sound"""
        h = s.k.get('height') or (lambda x, y: 0 * np.asarray(x)); n = 0
        for m in s.P.meshes(h):
            v, f = np.asarray(m['v'], float), np.array(m['f']); n += len(f); a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; N = np.cross(b - a, c - a); S = np.asarray(m['smooth'], float)
            if (N[:, 2] <= 0).any(): s.no('mesh %s: faces that look down' % m['mat'], int((N[:, 2] <= 0).sum()))
            if not np.isfinite(S).all() or (S[:, 2] < .05).any(): s.no('mesh %s: shading normals lie flat' % m['mat'], int((S[:, 2] < .05).sum()))
            r = ~(((N / np.linalg.norm(N, axis=1, keepdims=True))[:, None] * S.reshape(len(f), 3, 3)).sum(-1) > .3).all(1)
            if r.any(): s.no('mesh %s: shading normal turned from its face' % m['mat'], int(r.sum()), (a[r])[:, :2])
            z = v[:, 2] - h(v[:, 0], v[:, 1]); q = s.z(v[:, :2]); w = np.abs(z - q) > .1
            if w.any(): s.no('mesh %s does not lie on the ground' % m['mat'], int(w.sum()), v[w][:, :2])
        if n != s.n: s.no('%d triangles in the meshes, %d in the pieces' % (n, s.n))


_T = {}
def _own():
    if not _T: f = os.environ.get('SEAMS_TABLE', ''); _T.update(json.load(open(f)) if os.path.exists(f) else tables())
    return _T
def tables():
    """what the paint means in each material: ground2.json, and the same measured for strips that are not in it yet"""
    f = GROUND + '/out/addon/ground2.json'; d = json.load(open(f)) if os.path.exists(f) else dict(table={}, share_b={}); import g2_table as TB, g2_pairs as GP, g2_vmats as VM
    for q, v in getattr(GP, 'EXTRA', {}).items(): TB.MAT.setdefault(q, v)
    for m in TB.MAT:
        if m in d['table'] and m in d['share_b']: continue
        try: d['table'][m], d['share_b'][m] = VM.table(m, GROUND + '/out/addon/' + VM.REL), VM.table(m, GROUND + '/out/addon/' + VM.REL, 1)
        except OSError: pass
    return dict(table=d['table'], share_b=d['share_b'])


def TABLE(): return _own()['table']
def BSHARE(): return _own()['share_b']


# ================================================================ running
def module():
    """seams.py as it was when the run began, also when somebody saves it meanwhile"""
    if 'seams' not in sys.modules and os.environ.get('SEAMS_SRC'):
        import types; f = ROOT + '/tools/gen/seams.py'; m = types.ModuleType('seams'); m.__file__ = f; sys.modules['seams'] = m; exec(compile(open(os.environ['SEAMS_SRC'], encoding='utf-8').read(), f, 'exec'), m.__dict__)
    import seams; return seams


def layout(): return json.load(open(next(f for f in (os.environ.get('COLDFRONT_LAYOUT', ''), ROOT + '/data/layout_blockout.json', '/home/user/cs2mapping/projects/coldfront-cs2/data/layout_blockout.json') if os.path.exists(f))))


def make(name, twin=False):
    M = module()
    if name == 'layout':
        d = layout(); return M.from_layout(d, look=look)
    R, k = C[name]; R = k['twin'] if twin else R; o = dict(base='grass', height=None, look=look, near=OPEN, obstacles=(), keep=None); o.update({q: v for q, v in k.items() if q in o}); return M.plan([dict(r) for r in R], **o)


def digest(P):
    h = hashlib.sha1()
    for q in P.pieces: h.update(str(q.mat).encode()); [h.update(np.round(np.asarray(getattr(q, a), float), 4).tobytes()) for a in ('xy', 'dz', 'uv', 'paint', 'tint')]
    for f in P.faces: h.update(str((f.id, f.mat)).encode() + shapely.to_wkb(shapely.set_precision(f.poly, 1 / 256)))
    return h.hexdigest()[:12]


def job(name, mode):
    t = time.process_time(); o = dict(name=name, mode=mode, bad=[], info={})
    try:
        P = make(name); o['s'] = time.process_time() - t; o['hash'] = digest(P)
        if mode == 'full':
            if name == 'layout': d = layout(); J = Judge(name, P, module().regions_of(d), dict(r=3900, dom=P.dom, obst=shapely.union_all([P.obst] + [Polygon(module()._foot(b)) for b in d['buildings']]), drop=[[q[:2] for q in t['line']] for t in d['tank_routes'] if not t.get('loop')]))
            else: J = Judge(name, P, *C[name])
            o['bad'] = J.run(); o['info'] = dict(tri=J.n, **J.info); o['judge'] = time.process_time() - t - o['s']
            try: M = module(); o['own'] = [str(q) for q in M.check(P)]
            except Exception as e: o['bad'].append(('check() of the module fell over: %r' % e, None, []))
            if name != 'layout' and 'twin' in C[name][1]:
                T = make(name, True); x = sum((shapely.union_all([f.poly for f in P.faces if f.mat == m]) ^ shapely.union_all([f.poly for f in T.faces if f.mat == m])).area for m in {f.mat for f in P.faces}) / 2; c = (P.cut ^ T.cut).area
                if x > 300 or c > .05 * P.cut.area: o['bad'].append(('given the other way round the place comes out different: surfaces %.0f u2, strips %.0f u2 of %.0f' % (x, c, P.cut.area), None, []))
    except Exception as e: import traceback; o['bad'].append(('FELL OVER: %r %s' % (e, ' < '.join(q.strip() for q in traceback.format_exc().splitlines() if 'line ' in q)[-200:]), None, [])); o.setdefault('hash', 'x%s' % mode)
    return o


def worker():
    for q in sys.stdin: a = json.loads(q); r = job(*a); sys.__stdout__.write(json.dumps(r, default=float) + '\n'); sys.__stdout__.flush()


def judge_all(names, procs, verbose):
    """three processes with three hash seeds; each case is judged in one and made once more in another"""
    import tempfile, shutil; tmp = tempfile.mkdtemp(); shutil.copy(ROOT + '/tools/gen/seams.py', tmp); os.environ.update(SEAMS_SRC=tmp + '/seams.py', SEAMS_TABLE=tmp + '/table.json'); json.dump(tables(), open(tmp + '/table.json', 'w')); Q = [(n, 'full') for n in names] + [(n, 'again') for n in names if n not in ('pairs_b', 'pairs_c', 'pairs_d')]; out, lock, t0 = {}, threading.Lock(), time.time(); done = {}
    def feed(w):
        p = subprocess.Popen([sys.executable, '-B', os.path.abspath(__file__), '--worker'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=dict(os.environ, PYTHONHASHSEED=str(w * 97 + 1)))
        while True:
            with lock:
                k = next((i for i, (n, m) in enumerate(Q) if m == 'full' or done.get(n) not in (None, w)), None if any(m == 'full' for _, m in Q) else 0 if Q else None)
                if k is None and not Q: break
                j = Q.pop(k) if k is not None else None
                if j and j[1] == 'full': done[j[0]] = w
            if j is None: time.sleep(.05); continue
            p.stdin.write(json.dumps(j) + '\n'); p.stdin.flush(); r = p.stdout.readline(); r = json.loads(r) if r else dict(name=j[0], mode=j[1], bad=[('the process died', None, [])], info={}, hash='dead')
            with lock:
                out[j] = r
                if (j[0], 'full') in out and ((j[0], 'again') in out or not any(q == (j[0], 'again') for q in Q) and (j[1] == 'again' or j[0][:6] in ('pairs_',) and j[0] != 'pairs_a')): show(j[0], out, verbose)
        p.stdin.close(); p.wait()
    T = [threading.Thread(target=feed, args=(w,)) for w in range(min(procs, max(2, len(names))))]; [t.start() for t in T]; [t.join() for t in T]; shutil.rmtree(tmp, ignore_errors=True); bad = [n for n in names if out[n, 'full']['bad']]; kinds = {}
    for n in names:
        for b in out[n, 'full']['bad']: k = ''.join(c for c in b[0].split(':')[0] if not c.isdigit()); kinds.setdefault(k, []).append(n)
    print('\n%d of %d cases pass, %.0f s. ' % (len(names) - len(bad), len(names), time.time() - t0) + ('' if not bad else 'Faults by kind:'))
    for k, v in sorted(kinds.items(), key=lambda q: -len(q[1])): print('  %3d  %-90s %s' % (len(v), k[:90], ' '.join(sorted(set(v)))[:150]))
    return 1 if bad else 0


def show(n, out, verbose):
    a = out[n, 'full']; b = out.get((n, 'again'), a)
    if a.get('hash') != b.get('hash'): a['bad'].append(('two runs differ', None, []))
    if a.get('s', 0) > (40 if n == 'layout' else 12): a['bad'].append(('plan takes %.0f s' % a['s'], None, []))
    i = a['info']; f = ['%s%s%s' % (w, ' x%d' % c if c else '', ' (%s)' % '; '.join(at) if at and verbose else ' (%s)' % at[0] if at else '') for w, c, at in a['bad']]; own = a.get('own', [])
    print('%-13s %-4s %5.0f u border %3d corners %6d triangles %5.1f s %s%s' % (n, 'FAIL' if f else 'ok', i.get('border', 0), i.get('corners', 0), i.get('tri', 0), a.get('s', 0), ' '.join('%s %.0f' % (k, i[k]) for k in ('moved', 'cut stones') if i.get(k)), '' if not own else '  own check: %d' % len(own)) + ''.join('\n      - ' + q for q in (f if verbose else f[:6])) + ('\n      - and %d more (-v)' % (len(f) - 6) if len(f) > 6 and not verbose else '') + (''.join('\n      own: ' + q[:200] for q in own[:12]) if verbose else ''), flush=True)


# ================================================================ pictures
COLR = dict(sett='#565149', cobble='#7a6a52', yard='#6d5f4a', asphalt='#3f4145', slab='#a9a69c', base='#8b887c', gravel='#8a8270', ballast='#4a3b35', ash='#2b2726', earth='#6b4f30', mud='#4a3418', ice='#9fc0d0', grass='#8c9a5a', snow='#eef0f6')
def draw(names, file=PICS + '/seams_cases_plan.png'):
    """the junctions as given: a check of this file's own data"""
    from PIL import Image, ImageDraw
    S_, col = 300, 8; im = Image.new('RGB', (col * S_, -(-len(names) // col) * S_), 'white'); g = ImageDraw.Draw(im)
    for n, name in enumerate(names):
        R, k = C[name]; r = k.get('r', 650) * 1.05; o = k.get('o', (0, 0)); x0, y0 = n % col * S_, n // col * S_; f = lambda q: [(x0 + S_ / 2 + (a - o[0]) / r * (S_ / 2 - 2), y0 + S_ / 2 - (b - o[1]) / r * (S_ / 2 - 2)) for a, b in q]
        for m, a in painter(R, k.get('base', 'grass'), Box(o[0] - r, o[1] - r, o[0] + r, o[1] + r)).items():
            for p in shapely.get_parts(a):
                if p.geom_type == 'Polygon':
                    for t in shapely.get_parts(shapely.constrained_delaunay_triangles(p)): g.polygon(f(t.exterior.coords), fill=COLR[m])
        for q in R:
            if 'line' in q: g.line(f(q['line']), fill='#ffd000')
        for q in k.get('obstacles', ()): g.polygon(f(q), fill='#c03030')
        for q in k.get('keep') or ():
            if np.isscalar(q[0]): g.ellipse(f([(q[0] - q[2], q[1] + q[2]), (q[0] + q[2], q[1] - q[2])]), outline='#00ff60')
        g.rectangle((x0, y0, x0 + S_ - 1, y0 + S_ - 1), outline='white'); g.text((x0 + 5, y0 + 4), name, fill='black'); g.text((x0 + 4, y0 + 3), name, fill='white')
    os.makedirs(os.path.dirname(file), exist_ok=True); im.save(file); print(file)


EYE = {'hairpin': ((-420, 300), -40)}
def picture(a):
    """one case -> two small pictures"""
    name, tex = a; import cv2, g2_view as GV; P = make(name); R, k = C[name]; o = k.get('o', (0, 0)); h = k.get('height') or (lambda x, y: 0 * np.asarray(x, float)); S = GV.Scene([tex] if tex else ()); w = min(k.get('r', 650), 900)
    TB = GV.TB; import g2_pairs as GP
    for q, v in getattr(GP, 'EXTRA', {}).items(): TB.MAT.setdefault(q, v)
    for m in P.meshes(h) + P.ground((o[0] - w, o[1] - w, o[0] + w, o[1] + w), height=h): S.mesh(**m)
    for q in k.get('obstacles', ()):
        if name != 'pit': c = np.array(q); S.box((*((c.min(0) + c.max(0)) / 2), 0), (*np.ptp(c, axis=0), 260))
    b = max(P.nodes, key=lambda q: -math.dist(np.ravel(q.at)[:2], o)).at if P.nodes else o; b = np.asarray(b, float).ravel()[:2]; e = EYE.get(name) or (b + (-210, -250), 50); z = float(h(*e[0])); S.man(b[0] + 40, b[1] + 60, float(h(b[0] + 40, b[1] + 60)))
    L = lambda x, y: np.stack([look(x, y)['b'], look(x, y)['snow'] * .5 + .2, look(x, y)['wet']], -1); S.plane('g_dirt', (o[0] - 4000, o[1] - 4000, o[0] + 4000, o[1] + 4000), lambda x, y: h(x, y) - 3, 125, L)                 # so that the eye does not look over the end of the world
    return S.shot(None, (*e[0], z + 64), e[1], 15, 90, (640, 360), ss=2, text='%s: eye height' % name), S.shot(None, (o[0], o[1], float(h(*o)) + w * 1.35), 90, 89.9, 74, (640, 480), ss=2, text='%s: %s' % (name, ', '.join(dict.fromkeys(r['mat'] for r in R))[:60]))


def shots(names, tex):
    from concurrent.futures import ProcessPoolExecutor
    import cv2
    with ProcessPoolExecutor(2) as ex: V = list(ex.map(picture, [(n, tex) for n in names]))
    os.makedirs(PICS, exist_ok=True)
    for i, t in enumerate(('eye', 'top')):
        for p in range(0, len(V), 20):
            q = [v[i] for v in V[p:p + 20]]; q += [np.zeros_like(q[0])] * (-len(q) % 4); f = '%s/seams_cases_%s_%d.jpg' % (PICS, t, p // 20 + 1); cv2.imwrite(f, np.concatenate([np.concatenate(q[j:j + 4], 1) for j in range(0, len(q), 4)]), [cv2.IMWRITE_JPEG_QUALITY, 84]); print(f)


if __name__ == '__main__':
    a = sys.argv[1:]
    if '--worker' in a: sys.stdout = sys.stderr; worker(); sys.exit(0)
    tex = os.path.abspath(a[a.index('--tex') + 1]) if '--tex' in a else None; names = [q for i, q in enumerate(a) if q[0] != '-' and a[i - 1] != '--tex']; bad = [n for n in names if n not in C and n != 'layout']
    if bad: raise SystemExit('no such case: %s. Known: %s' % (' '.join(bad), ' '.join(C)))
    names = names or list(C) + ['layout'] * ('--layout' in a)
    if '--draw' in a: draw([n for n in names if n in C]); sys.exit(0)
    if '--shots' in a: shots([n for n in names if n in C], tex); sys.exit(0)
    sys.exit(judge_all(names, 3, '-v' in a))
