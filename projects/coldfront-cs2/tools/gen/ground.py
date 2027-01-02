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
import ground_mesh as M, ground_look as LK, ground_rail as RL, ground_bridge as BR, ground_far as FA, ground_vault as VA, ground_dress as DR, ground_break as BK, ground_seam as SM
import approach as AP
import ground2 as G2, ground_new as NW                                                              # what the cloud jobs deliver, each behind its switch
import props_out as PO

GROUNDS = {'farm_yard': 'yard', 'mill_quay': 'sett', 'market': 'market', 'alleys': 'sett', 'rail_yard': 'ballast', 'crossing': 'slab', 'gate_street_w': 'sett', 'gate_street_e': 'sett',
    'base_w': 'base', 'base_e': 'slab'}
SURFACES = {'asphalt': 'asphalt', 'cobble': 'sett', 'slab': 'slab', 'dirt': 'lane', 'path': 'lane', 'gravel': 'lane'}
CUTS = {'asphalt': (.79, .60, .44, .28), 'sett': (.86, .60, .44, .28), 'slab': (.80, .60, .44, .28), 'lane': (.78, .60, .44, .26, .10)}                             # strip lines as parts of half the width: gutter, wheel tracks, ridge
KERB_W, KERB_H, DASH = 11.0, 6.0, 4.5


def plan(C):
    for p in C.R.sharp: C.holes.append(S.ngon(p['at'], p['r'], 24))
    C.approach = AP.ends(C.d, C.ground); R = C.R; R.sheet0 = R.sheet.copy()
    if NW.banks_plan(C): C.note('bridge ends and river banks: banks2.py'); return
    X_, Y = np.meshgrid(R.xs, R.ys); R.sheet, R.ground = AP.lift(C.approach, X_, Y, R.sheet), AP.lift(C.approach, X_, Y, R.ground); R.water = np.where(R.sheet > np.maximum(R.water, R.sheet0), np.float32(-1e9), R.water)      # the road goes on level to its bridge (approach.py)
    for q in C.approach:                                                                          # no earth in the plane of a stone or concrete deck: the sheet ends where the deck begins, both at one height
        if q['foot']: continue
        at = lambda a, t: (q['at'][0] + b_[0] * a - b_[1] * t, q['at'][1] + b_[1] * a + b_[0] * t); ln = [tuple(map(float, k[:2])) for k in next(b for b in C.d['bridges'] if b['id'] == q['id'])['line']]; ln = ln if q['end'] == 0 else ln[::-1]; e = math.dist(ln[0], ln[1]); b_ = ((ln[0][0] - ln[1][0]) / e, (ln[0][1] - ln[1][1]) / e); w = q['hw'] - 1; C.holes.append(S.ccw([at(-18, -w), at(0, -w), at(0, w), at(-18, w)]))
    up = float((R.sheet - R.sheet0).max()); C.note('bridge ends: ground raised to the deck at %s; most %.0f u%s' % (', '.join('%s/%d %.0f' % (q['id'], q['end'], q['drop']) for q in C.approach if q['drop'] > AP.TOL), up, '' if up > 1 else ' (the layout tools have it already)'))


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


def natural(C, height):
    """river banks and fields that are not ruled lines: the bank comes and goes by a foot or two, open ground has shallow waves. Nothing changes on roads, tank tracks, footways, near houses, walls, cover, bridges and fords"""
    import noise as N
    R = C.R; k = 2; xs, ys = R.xs[::k] + R.cell / 2, R.ys[::k] + R.cell / 2; X_, Y = np.meshgrid(xs, ys); core = C.core; d = C.d; keep = np.ones(X_.shape); bank = np.zeros(X_.shape); from scipy import ndimage as ndi
    def off(lines, a, b):
        for ln in lines: D = core.line_dist(X_, Y, np.array(ln, float)[:, :2])[0]; keep[:] = np.minimum(keep, LK.ss(a, b, D))
    for r in d['roads']: off([r['line']], r['w'] / 2 + 8, r['w'] / 2 + 80)
    off([q['line'] for q in d['tank_routes']], 96, 170); off([q['line'] for q in d['foot_routes']], 26, 70); off([e['line'] for e in d['embankments']], 150, 260); off([b['line'] for b in d['bridges']], 60, 60.1)
    for b in d['bridges']: off([b['line']], b['w'] / 2 + 10, b['w'] / 2 + 80)
    for q in C.approach: off([[q['at'], (q['at'][0] + q['u'][0] * q['e'], q['at'][1] + q['u'][1] * q['e'])]], q['hw'] + 10, q['hw'] + 90)
    for q in [[f['at'], f['at']] for f in d['flags']] + [[s['at'], s['at']] for f in d['flags'] for s in f['spawns']] + [[s, s] for b in d['bases'].values() for s in b['spawns']] + [[p['at'], p['at']] for p in d['tank_parks'] + d['repair'] + d['racks']]: off([q], 90, 190)
    solid = R.foot_block[::k, ::k][:X_.shape[0], :X_.shape[1]] & (R.water[::k, ::k][:X_.shape[0], :X_.shape[1]] < -1e8); keep = np.minimum(keep, LK.ss(20, 90, ndi.distance_transform_edt(~solid) * R.cell * k))
    for w in d['water']:
        if w['bank_slope'] > 5: off([w['line']], w['w'] / 2 + 60, w['w'] / 2 + 160); continue                             # quays of the town
        D = core.line_dist(X_, Y, np.array(w['line'], float)[:, :2])[0] - w['w'] / 2; e = w['depth'] / w['bank_slope']; bank = np.maximum(bank, LK.ss(-10, 50, D) * (1 - LK.ss(e + 70, e + 200, D)))
        for f in w.get('fords') or (): off([[f[:2], f[:2]]], f[2] / 2 - 40, f[2] / 2 + 60)
    if NW.BANKS: keep = np.minimum(keep, NW.off_banks(C, X_, Y))
    f = lambda L, s, o=3: N.fbm(X_ / L, Y / L, np.full(X_.shape, .61), o, seed=s); inb = core.inside(X_, Y, np.array(d['boundary'], float)); w = keep * (bank * (15.0 * f(210, 31) + 7.0 * f(74, 32, 2)) + (1 - bank) * inb * (3.4 * f(330, 33) + 1.6 * f(110, 34, 2)))
    def h(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); u = np.clip((x - xs[0]) / (R.cell * k), 0, len(xs) - 1.001); v = np.clip((y - ys[0]) / (R.cell * k), 0, len(ys) - 1.001); i, j = u.astype(int), v.astype(int); a, b = u - i, v - j
        return height(x, y) + w[j, i] * (1 - a) * (1 - b) + w[j, i + 1] * a * (1 - b) + w[j + 1, i] * (1 - a) * b + w[j + 1, i + 1] * a * b
    C.note('natural ground: banks move by up to %.0f u, open ground by %.0f' % (np.abs(w[bank > .5]).max(), np.abs(w[bank < .1]).max())); return h


def close(C):
    """places whose ground is looked at from a few steps away and is steep: bridge ends that were filled up, fords. 16 u cells there"""
    if NW.BANKS: return []                                                                        # the sheet must have whole cells of 32 u at the rim of the banks
    return [S.rect((q['at'][0], q['at'][1]), (2 * q['hw'] + 150, 2 * min(q['e'], 90) + 60), math.degrees(math.atan2(q['n'][1], q['n'][0]))) for q in C.approach if q['drop'] > 10] + [S.rect(tuple(f[:2]), (260, 260)) for w in C.d['water'] for f in w.get('fords') or ()]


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
        if r['kind'] == 'ballast': sh.road(r['line'], RL.COLS, 'ballast', step=64, tag=r['id']); continue
        def cls(s, t, k=r['kind'], main=r.get('main'), ln=r['line']): return 'line' if main and not LK.SNOW and abs(t) < DASH and s % 384 < 128 and not BK.bad(C, *S.at_s(ln, s), 40, 200) else k
        sh.road(r['line'], strips(r['half'], r['kind'], r.get('main')), cls, step=56, bars=bars, tag=r['id'], closed=r.get('loop', False))
    if not NW.BANKS: BR.cones(C, sh)
    BK.patches(C, roads); C.kerb_plan = [] if G2.IN else kerb_lines(C, roads); C.borders = SM.courses(C, sh, L, roads, bars, [q for _, _, q in C.kerb_plan], lay_=not G2.IN); SM.report(C, C.borders)
    if G2.IN: NW.seams_plan(C, roads)                                                             # how the surfaces meet: kerbs, gutters, edge courses, blends
    n = sh.build(L)
    C.note('ground paint: %d corners shared by two materials have one share of snow, %d of them on road edges' % (n.get('shared', 0), n.get('edges', 0))); C.note('terrain: %(faces)d faces, %(triangles)d triangles in %(tiles)d tiles, %(corners)d corners, %(mended)d joints mended, %(dropped)d slivers left out' % n)
    if n['overlaps']: C.note('RED terrain: %d pieces left out because they lie over another, first at %s' % (n['overlaps'],
            [[round(c) for c in S.centre(o[1])] + [round(S.area(o[1]), 1)] for o in sh.over[:6]]))
    C.note('terrain faces by kind: ' + ', '.join('%s %d' % q for q in sorted(L.count.items(), key=lambda q: -q[1])))


def kerb_lines(C, roads):
    """where kerb stones stand: beside town streets where houses are near, not across other streets, doors or water -> [(road, side, line)]"""
    d = C.d; H = [S.ccw(C.core.poly_of(b)) for b in d['buildings']]; hb = [S.bounds(p) for p in H]; doors = [q[:2] for b in d['buildings'] for q in b.get('doors') or []]; out = []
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
            run = []
            for p in P + [None]:
                if p is not None and S.inside(*p, d['boundary']) and free(r, *p): run.append(p); continue
                if len(run) > 2 and S.cum(run)[-1] > 120: out.append((r['id'], side, run))
                run = []
    return out


def kerbs(C, roads):
    """dressed kerb stones, 6 u high: a step, so not registered as a solid"""
    n = {}
    for i, side, run in getattr(C, 'kerb_plan', None) or kerb_lines(C, roads):
        k = n[i, side] = n.get((i, side), -1) + 1; z = [C.surf(*c) for c in run]; key = 'kerb/%s_%s%d' % (i, side, k)
        top = [c + KERB_H for c in z]; top[0], top[-1] = z[0] - .6, z[-1] - .6                        # the last stone at each end runs into the ground
        PO.kerb(C, run, z, key, KERB_H, KERB_W) or C.mesh(S.ribbon(run, KERB_W, [c - 10 for c in z], top, 'g_kerb'), 'detail', key)
    C.note('kerbs: %d runs' % sum(k + 1 for k in n.values()))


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
    LK.register(C); height = natural(C, FA.extra(C)); C.sheet = M.Sheet(C, height, close(C)); roads = road_lines(C); surf = C.surf
    if not C.quick: terrain(C, roads, height); NW.banks_build(C, surf)           # run_gen --only <other pass>: heights yes, sheet no (it takes most of the time)
    water(C)
    for b in C.d['bridges']: BR.bridge(C, b)
    if not NW.BANKS: BR.wings(C)
    NW.bridge_pieces(C); DR.toes(C)
    for p in C.R.sharp: RL.pit(C, p)
    RL.build(C, RL.rails(C)); G2.IN or kerbs(C, roads); FA.vista(C); VA.build(C)
    if not C.quick: BK.dress(C, roads); DR.build(C)
    if LK.SNOW: import winter; winter.ground(C)
