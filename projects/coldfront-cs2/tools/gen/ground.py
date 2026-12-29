"""ground.py: terrain with roads, rail bank, river, bridge, weir, turntable pit and the far fields of mg_coldfront.

  plan(C)   holes in the terrain that belong to the ground (the turntable pit)
  build(C)  everything here; sets C.T (vmapgen.Terrain) first, so that C.surf works for all later passes
Parts: ground_mesh.py (one tight sheet: grid cells, roads with their own strips), ground_look.py (stock materials and blend paint), ground_rail.py (track, crossings, turntable),
ground_bridge.py (stone bridge, weir), ground_far.py (field plots, ditches, land beyond the play line),
ground_break.py (shell holes in streets, fords), ground_own.py (our own materials), ground_dress.py (marks, leaves and weeds on the ground),
ground_vault.py (dressing of the drains and the Vault, whose rooms are town.py's). All places come from the layout. AI-generated (Claude) for skink52."""
import math
import numpy as np
import shapes as S
import ground_mesh as M, ground_look as LK, ground_rail as RL, ground_bridge as BR, ground_far as FA, ground_vault as VA, ground_dress as DR, ground_break as BK
import props_out as PO

GROUNDS = {'farm_yard': 'yard', 'mill_quay': 'sett', 'market': 'market', 'alleys': 'sett', 'rail_yard': 'ballast', 'crossing': 'slab', 'gate_street_w': 'sett', 'gate_street_e': 'sett',
    'base_w': 'base', 'base_e': 'slab'}
SURFACES = {'asphalt': 'asphalt', 'cobble': 'sett', 'slab': 'slab', 'dirt': 'lane', 'path': 'lane', 'gravel': 'lane'}
CUTS = {'asphalt': (.79, .60, .44, .28), 'sett': (.86, .60, .44, .28), 'slab': (.80, .60, .44, .28), 'lane': (.76, .44, .20)}                             # strip lines as parts of half the width: gutter, wheel tracks, ridge
KERB_W, KERB_H, DASH = 11.0, 6.0, 4.5


def plan(C):
    for p in C.R.sharp: C.holes.append(S.ngon(p['at'], p['r'], 24))


def strips(half, kind, line=False):
    c = sorted({half} | {half * k for k in CUTS[kind]} | ({DASH} if line else {0.0})); return tuple([-q for q in c[::-1] if q] + [q for q in c])


def road_lines(C):
    """roads as smooth lines, the lesser first: a later one lies over an earlier one. Rails are the lowest"""
    out = [dict(id=k, line=ln, half=RL.BED, kind='ballast') for k, ln in RL.rails(C).items()]; order = {'slab': 0, 'dirt': 1, 'asphalt': 2, 'cobble': 3}
    for r in sorted(C.d['roads'], key=lambda r: (r['id'] == 'ring', order.get(r['surface'], 1), r['id'])):
        ln = [tuple(map(float, q[:2])) for q in r['line']]; loop = r['id'] == 'ring'
        if loop and math.dist(ln[0], ln[-1]) > 1: ln.append(ln[0])
        out.append(dict(id=r['id'], line=ln, half=r['w'] / 2.0, kind=SURFACES[r['surface']], loop=loop, main=r['surface'] == 'asphalt'))
    return out


def terrain(C, roads, height):
    bars = [q for b in C.d['bridges'] if b.get('tank') for q in S.convex_parts(BR.outline([tuple(q[:2]) for q in b['line']], b['w']))]; sh = C.sheet; core = C.core
    lines = [(r['line'], r['half']) for r in roads] + [(ln, 60.0) for ln, k in FA.ways(C) if k != 'ditch'] + [([tuple(q) for q in w['line']], w['w'] / 2) for w in C.d['water']]
    L = LK.Look(C, roads, FA.ways(C)); C.gl = L
    C.gl_plots = FA.plots(C, L)
    for p, cls, yaw in C.gl_plots: sh.area(p, cls, yaw)
    for g in C.d['grounds']:
        if len(g['poly']) > 2 and g['id'] in GROUNDS: sh.area([tuple(map(float, q)) for q in g['poly']], GROUNDS[g['id']])
    ends = [q for ln, k in FA.ways(C) if k == 'ditch' for q in (ln[0], ln[-1])]
    D = np.minimum.reduce([L.near([ln]) - h for ln, h in lines] + [np.hypot(L.X - q[0], L.Y - q[1]) - 100 for q in ends])                    # room round a ditch: it ends before a road, a bank, water
    def sink(p, t): return FA.DITCH_D * float((1 - LK.ss(26, FA.DITCH_W, abs(t))) * LK.ss(26, 130, L.at(D, *p)))
    for ln, kind in FA.ways(C):
        if kind == 'ditch': sh.road(ln, (-FA.DITCH_W, -54, -20, 20, 54, FA.DITCH_W), 'ditch', step=128, sink=sink, tag='ditch')
        elif kind == 'track': sh.road(ln, (-62, -30, 0, 30, 62), 'lane', step=128, tag='track')
        else: sh.road(ln, strips(150.0, 'slab'), 'slab', step=128, tag='main')
    for r in roads:
        if r['kind'] == 'ballast': sh.road(r['line'], RL.COLS, 'ballast', step=96, tag=r['id']); continue
        def cls(s, t, k=r['kind'], main=r.get('main'), ln=r['line']): return 'line' if main and not LK.SNOW and abs(t) < DASH and s % 384 < 128 and not BK.bad(C, *S.at_s(ln, s), 40, 200) else k
        sh.road(r['line'], strips(r['half'], r['kind'], r.get('main')), cls, step=64 if r.get('main') else 84, bars=bars, tag=r['id'], closed=r.get('loop', False))
    BK.patches(C, roads); n = sh.build(L); C.note('terrain: %(faces)d faces, %(triangles)d triangles in %(tiles)d tiles, %(corners)d corners, %(mended)d joints mended, %(dropped)d slivers left out' % n)
    if n['overlaps']: C.note('RED terrain: %d pieces left out because they lie over another, first at %s' % (n['overlaps'],
            [[round(c) for c in S.centre(o[1])] + [round(S.area(o[1]), 1)] for o in sh.over[:6]]))
    C.note('terrain faces by kind: ' + ', '.join('%s %d' % q for q in sorted(L.count.items(), key=lambda q: -q[1])))


def kerbs(C, roads):
    """dressed kerb stones beside town streets where houses are near, not across other streets, doors or water. 6 u high: a step, so not registered as a solid"""
    d = C.d; H = [S.ccw(C.core.poly_of(b)) for b in d['buildings']]; hb = [S.bounds(p) for p in H]; doors = [q[:2] for b in d['buildings'] for q in b.get('doors') or []]; n = 0
    ends = [S.ccw(S.grow(BR.outline([tuple(q[:2]) for q in b['line']], b['w']), 20)) for b in d['bridges']]
    def free(r, x, y):
        if not any(b[0] - 260 < x < b[2] + 260 and b[1] - 260 < y < b[3] + 260 and S.dist(x, y, p) < 240 for p, b in zip(H, hb)): return False
        if any(S.dist(x, y, p) < 4 for p, b in zip(H, hb) if b[0] - 9 < x < b[2] + 9 and b[1] - 9 < y < b[3] + 9): return False
        if any(math.dist((x, y), q) < 62 for q in doors) or any(S.inside(x, y, p) for p in ends + C.holes): return False
        if C.R.water[int((y - C.R.y0) / 8), int((x - C.R.x0) / 8)] > C.surf(x, y) - 4 or BK.bad(C, x, y, 14, 90): return False
        return all(o is r or S.arc(o['line'], (x, y))[1] > o['half'] + 14 for o in roads)
    for r in roads:
        if r['kind'] not in ('sett', 'asphalt'): continue
        ln = r['line']; q = S.cum(ln); st = S.stations(ln, 0, q[-1], 48); pts = [S.at_s(ln, s, q) for s in st]; A, B = S.offsets(pts, r['half'] + KERB_W / 2 - 1)
        for side, P in (('l', A), ('r', B)):
            run, k = [], 0
            for p in P + [None]:
                if p is not None and S.inside(*p, d['boundary']) and free(r, *p): run.append(p); continue
                if len(run) > 2 and S.cum(run)[-1] > 120:
                    z = [C.surf(*c) for c in run]; key = 'kerb/%s_%s%d' % (r['id'], side, k)
                    top = [c + KERB_H for c in z]; top[0], top[-1] = z[0] - .6, z[-1] - .6                        # the last stone at each end runs into the ground
                    PO.kerb(C, run, z, key, KERB_H, KERB_W) or C.mesh(S.ribbon(run, KERB_W, [c - 10 for c in z], top, 'g_kerb'), 'detail', key); k += 1; n += 1
                run = []
    C.note('kerbs: %d runs' % n)


def water(C):
    """func_water: one closed prism for each stretch (form: monsoon mv_terrain.water_volume; a long or curved mesh gets no physics hull)"""
    for w in C.d['water']:
        ln = [q[:2] for q in w['line']]; st = S.stations(ln, 0, S.cum(ln)[-1], 256); pts = [S.at_s(ln, s) for s in st]; half = max(w['w'], w.get('surface_w', 0)) / 2 + 40.0; nb = lambda e: next((v['line'][k][:2] for v in C.d['water'] if v is not w for j, k in ((0, 1), (-1, -2)) if math.dist(v['line'][j][:2], ln[e]) < 1), None); p_, q_ = nb(0), nb(-1)      # the next reach: both ends are cut along the bend between them, no wedge without water
        L, R = S.offsets([p_] * bool(p_) + pts + [q_] * bool(q_), half); L, R = (o[bool(p_):][:len(pts)] for o in (L, R))      # surface_w: as wide as the banks let it stand, and 40 u into them, else it ends in a ruled line on the snow
        for i, q in enumerate(pts):                                                                # between the quays of the town it is as wide as the pond there
            for v in C.d['water']:
                if v is not w and v['w'] > w['w'] and min(math.dist(q, k[:2]) for k in (v['line'][0], v['line'][-1])) < 40 and half > v['w'] / 2 + 40:
                    f = (v['w'] / 2 + 40) / half; L[i], R[i] = [(q[0] + (o[0] - q[0]) * f, q[1] + (o[1] - q[1]) * f) for o in (L[i], R[i])]
        x0, y0, _, x1, y1, _ = C.shell; box = [(x0 + 1, y0 + 1), (x1 - 1, y0 + 1), (x1 - 1, y1 - 1), (x0 + 1, y1 - 1)]; out = []
        for i in range(len(pts) - 1):
            p = S.ccw([R[i], R[i + 1], L[i + 1], L[i]])
            for a, b in zip(box, box[1:] + box[:1]): p = S.clip(p, a, b)
            if S.alive(p, 50): out.append(S.prism(p, w['z'] - w['depth'] - 24, w['z'], 'nodraw', top='water'))
        C.brush('func_water', out, mat=None, key='water/' + w['id'])


def build(C):
    LK.register(C); height = FA.extra(C); C.sheet = M.Sheet(C, height); roads = road_lines(C)
    if not C.quick: terrain(C, roads, height)           # run_gen --only <other pass>: heights yes, sheet no (it takes most of the time)
    water(C)
    for b in C.d['bridges']: BR.bridge(C, b)
    for p in C.R.sharp: RL.pit(C, p)
    RL.build(C, RL.rails(C)); kerbs(C, roads); FA.vista(C); VA.build(C)
    if not C.quick: BK.dress(C, roads); DR.build(C)
    if LK.SNOW: import winter; winter.ground(C)
