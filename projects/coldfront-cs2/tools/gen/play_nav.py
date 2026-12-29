"""play_nav.py: bot navigation: seeds, and NONAV boxes over all ground, roofs and upper floors no bot path needs (called by play.build).

Men walk everywhere; bots walk on the layout's `nav` strips, discs and areas. Every box is a whole entity of its own (form: monsoon mv_entities.nav_markup). The estimate is the one of
tools/layout_extra.py: walkable cells of 16 u inside the list x 0.18 areas a cell (guess from the first compile: 8,097 areas on 49,553 cells, a sixth of them not reached), stop at 75,000 cells = 13,500 areas (monsoon runs with 22,467). A compile must confirm it. AI-generated (Claude) for skink52."""
import json, math, os
import numpy as np
from scipy import ndimage
import ctx as X
import shapes as S

CELL, STOP, PER = 64.0, 75000, 0.18                              # u a cell (32 costs twice the boxes for 2 % fewer cells), walkable 16 u cells at most, areas a cell


WIDEN = 0.0                                                      # u added to each side of the strips (tools/nav_flood.py)


def seeds(C):
    N = C.d['nav']; return [tuple(f['at']) for f in C.d['flags']] + [tuple(b['at']) for b in C.d['bases'].values()] + [tuple(s['line'][0][:2]) for s in N['strips'][::10]]


def on_line(line, t):
    """the points of a line nearest to t, one for each stretch"""
    for a, b in zip(line, line[1:]):
        a, b, p = (np.array(v[:2], float) for v in (a, b, t)); d = b - a; yield tuple(a + d * float(np.clip((p - a) @ d / max(1e-9, d @ d), 0, 1)))


def opened():
    """cells tools/nav_flood.py opened round solids that stand in a strip"""
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'nav_open.json')
    if not os.path.exists(p): return []
    with open(p, encoding='utf8') as f: return json.load(f)['cells']


def grid(C, cell=CELL):
    """keep (wanted by the list), play (inside the play line, with a margin); arrays [x, y]"""
    N = C.d['nav']; b = np.array(C.d['boundary'], float); x0, y0 = np.floor(b.min(0) / 64) * 64 - 64; nx, ny = np.ceil((b.max(0) + 64 - (x0, y0)) / cell).astype(int)
    GX, GY = np.meshgrid(x0 + (np.arange(nx) + 0.5) * cell, y0 + (np.arange(ny) + 0.5) * cell, indexing='ij'); keep = np.zeros((nx, ny), bool); h = 0.0
    for s in N['strips']: keep |= C.core.line_dist(GX, GY, s['line'])[0] < s['w'] / 2 + WIDEN
    for d in N['discs']: keep |= np.hypot(GX - d['at'][0], GY - d['at'][1]) < d['r'] + h
    for f in C.d['flags']:                                                         # every deploy point with a step round it: 18 of 80 were off the first compiled nav (23 Dec)
        for q in f['spawns']: keep |= (np.abs(GX - q['at'][0]) < 80) & (np.abs(GY - q['at'][1]) < 80)
    for a in N['areas']: p = np.array(a['poly'], float); keep |= C.core.inside(GX, GY, p) | (C.core.line_dist(GX, GY, p, True)[0] < h)
    for p in C.d['portals']:                                                       # the drain stairs and a way from their top to the next strip: a box over a well cut its nav three steps up (v12)
        t = p['top']; near = min((q for s in N['strips'] for q in on_line(s['line'], t)), key=lambda q: math.dist(q, t)); keep |= C.core.line_dist(GX, GY, [p['bottom'], t, near])[0] < 64
    for x, y in opened(): keep |= (np.abs(GX - x) < 1) & (np.abs(GY - y) < 1)
    play = C.core.inside(GX, GY, b) | (C.core.line_dist(GX, GY, b, True)[0] < cell * 2); return x0, y0, GX, GY, keep, play


def closed(keep, play):
    """the cells that get a box, and those a box may cover. A sliver one cell wide between two strips is left to the bots: it costs a box each"""
    may = ~keep; return play & ndimage.binary_opening(may, np.ones((2, 2))), may


def boxes(no, may):
    """few rectangles that cover every True cell of `no` and stay on `may`: biggest first grown from each open cell"""
    left = no.copy(); out = []; nx, ny = no.shape
    for i in range(nx):
        for j in range(ny):
            if not left[i, j]: continue
            best = None
            for first in (0, 1):
                i1, j1 = i, j
                for ax in ((0, 1) if first else (1, 0)):
                    if ax:
                        while j1 + 1 < ny and may[i:i1 + 1, j1 + 1].all(): j1 += 1
                    else:
                        while i1 + 1 < nx and may[i1 + 1, j:j1 + 1].all(): i1 += 1
                n = left[i:i1 + 1, j:j1 + 1].sum()
                if best is None or n > best[0]: best = (n, i1, j1)
            _, i1, j1 = best; left[i:i1 + 1, j:j1 + 1] = False; out.append((i, j, i1 + 1, j1 + 1))
    return out


def walkable(C, x, y):
    """can a man stand at these points of the ground (raster of the layout tools): dry enough, nothing solid, not steep"""
    R = C.R; i = np.clip(((x - R.x0) / R.cell).astype(int), 0, R.nx - 1); j = np.clip(((y - R.y0) / R.cell).astype(int), 0, R.ny - 1)
    return R.inb[j, i] & ~R.foot_block[j, i] & (R.water[j, i] - R.ground[j, i] < 60)


def estimate(C, no_rects=None):
    """walkable cells of 16 u left outside the boxes, their share in one connected piece, and whether every flag and base is in that piece"""
    rects = C.nav_rects if no_rects is None else no_rects; x0, y0, x1, y1 = S.bounds(C.d['boundary']); xs, ys = np.arange(x0 + 8, x1, 16.0), np.arange(y0 + 8, y1, 16.0)
    U, V = np.meshgrid(xs, ys, indexing='ij'); ok = walkable(C, U, V)
    for q in rects: a, b = np.searchsorted(xs, (q[0], q[2])); c, d = np.searchsorted(ys, (q[1], q[3])); ok[a:b, c:d] = False
    lab, n = ndimage.label(ok, np.ones((3, 3))); size = ndimage.sum(ok, lab, range(1, n + 1)) if n else np.zeros(1); main = int(np.argmax(size)) + 1; far = []
    for tag, at, r in [('flag ' + f['id'], f['at'], 200) for f in C.d['flags']] + [('base ' + k, b['at'], 300) for k, b in C.d['bases'].items()]:
        if not (lab[(np.hypot(U - at[0], V - at[1]) < r)] == main).any(): far.append(tag)
    return dict(cells=int(ok.sum()), areas=int(ok.sum() * PER), share=round(float(size.max() / max(1, ok.sum())), 3), cut_off=far)


def build(C):
    n = 0
    for i, (x, y) in enumerate(seeds(C)): z = C.stand(x, y); X.G.nav_seed((x - 24, y - 24, z + 2, x + 24, y + 24, z + 34), X.GROUP, key='nav/seed%d' % i); n += 1
    x0, y0, GX, GY, keep, play = grid(C); C.nav_rects = []; no, may = closed(keep, play)
    def box(q, z0, z1, key):
        C.brush('func_nav_markup', X.P.box((q[0], q[1], z0), (q[2], q[3], z1)), 'nav', key=key, at=(0, 0, 0), navProperty_NavGen='NONAV', flags='1')
    R = C.R
    for k, (i, j, i1, j1) in enumerate(boxes(no, may)):
        q = (x0 + i * CELL, y0 + j * CELL, x0 + i1 * CELL, y0 + j1 * CELL); C.nav_rects.append(q)
        u, v = np.meshgrid(np.linspace(q[0], q[2], int((q[2] - q[0]) / 64) + 2), np.linspace(q[1], q[3], int((q[3] - q[1]) / 64) + 2)); z = C.ground(u, v)
        w = R.water[np.clip(((v - R.y0) / 8).astype(int), 0, R.ny - 1), np.clip(((u - R.x0) / 8).astype(int), 0, R.nx - 1)]
        box(q, float(min(z.min(), -120)) - 40, max(float(z.max()), float(w.max())) + 420, 'nav/no%d' % k)
    import breaks
    for i, w, x, y, wide in breaks.places(C.d):                                           # a hole that only opens when the wall is shot: bots never plan a way through it, men walk through
        r = math.radians(breaks.pose(w, x, y)); m = math.ceil(wide / 24); z = float(C.ground(np.array([x]), np.array([y]))[0])
        for j in range(m):
            e = (j - (m - 1) / 2) * wide / m; q = (x + math.cos(r) * e - 14, y + math.sin(r) * e - 14, x + math.cos(r) * e + 14, y + math.sin(r) * e + 14); C.nav_rects.append(q); box(q, z - 60, z + 260, 'nav/breach%d_%d' % (i, j))
    C.nav_up = []
    for i, b in enumerate(C.d['buildings']):                                              # first floors, roofs and the tops of the roof clips
        if b.get('roof') == 'none' and not b.get('enter'): continue
        # a street on a slope beside it stays open
        q = S.bounds(C.core.poly_of(b)); z = float(C.R.bz[i]) + (132 if b.get('upper') else min(b['h'], 126) - 8)
        z = max(z, max(C.ground(x, y) for x in np.linspace(q[0], q[2], 9) for y in np.linspace(q[1], q[3], 9)) + 72)
        C.nav_up.append((b['id'], q, z)); box(q, z, 1500, 'nav/up/' + b['id'])
    for r in C.d['rooms']: q = S.bounds(C.core.poly_of(r)); C.nav_up.append((r['id'], q, r['floor'] - 8)); box(q, r['floor'] - 8, 1500, 'nav/up/' + r['id'])
    import town_way
    for k, q, z in town_way.no_nav(C): C.nav_up += [(k, q, z)] * (not k.startswith('up_')); box(q, z, 1500, 'nav/up/' + k)      # covered ways and outer stairs: men only, like the first floors they lead to
    C.nav_est = e = estimate(C)
    C.note('nav: %d seeds, %d NONAV boxes on the ground, %d over roofs and first floors; about %d walkable cells of 16 u left = %d areas (stop 13,500), %.0f %% in one piece' % (
        n, len(C.nav_rects), len(C.nav_up), e['cells'], e['areas'], 100 * e['share']))
