"""house(footprint, eave, roof, seed, side, doors, enterable): plans the storeys and openings, then calls the pieces. See README.md.
AI-generated (Claude) for skink52."""
import math
import numpy as np
from mesh import Mesh
from house import *
from house import Ctx, Frame
from roof import Roof

FACADES = ('timber', 'render', 'slate', 'brick', 'sixties', 'east')
# five tints each: wall colour, multiplied with the near-white render (sRGB)
TINTS = {
    'timber':  [(.96, .93, .86), (.95, .88, .70), (.95, .94, .90), (.95, .84, .72), (.93, .90, .82)],
    'render':  [(.91, .80, .58), (.94, .89, .76), (.91, .70, .58), (.76, .82, .67), (.95, .85, .66)],
    'slate':   [(.95, .93, .88), (.90, .89, .86), (.93, .88, .78), (.88, .90, .90), (.96, .93, .84)],
    'brick':   [(1, 1, 1), (.93, .88, .86), (1.0, .92, .84), (.86, .84, .84), (.97, .90, .88)],
    'sixties': [(.90, .88, .80), (.82, .84, .82), (.90, .82, .70), (.78, .82, .86), (.88, .86, .84)],
    'east':    [(.87, .83, .76), (.82, .80, .75), (.88, .82, .69), (.78, .79, .76), (.85, .78, .69)],
}
ROOFS = {'west': [(1, 1, 1), (1, 1, .85), (.93, 1, 1), (.80, .88, .78)], 'east': [(.93, 1, 1), (.78, .85, .84), (.68, .86, .86), (.75, .75, .75)]}          # red, pale, worn, mossy; worn, brown, grey-brown, dark
PAINTS_EAST = [(.33, .15, .12), (.26, .31, .27), (.30, .22, .15), (.56, .52, .42), (.33, .34, .34)]
PAINTS = [(.20, .32, .25), (.42, .16, .12), (.24, .30, .38), (.36, .26, .17), (.52, .48, .38)]


def wall_tint(facade, tint, side):
    t = TINTS[facade][tint % 5]
    if side == 'east' and facade in ('timber', 'slate', 'render'): t = tuple(round(a * b, 3) for a, b in zip(t, (.86, .84, .80)))
    if side == 'east' and facade == 'brick': t = (TINTS['brick'][1], TINTS['brick'][3])[tint % 2]
    return t


def plan_storeys(eave, first=None, upper=False, r=None):
    """floor heights. Without a fixed first floor every house gets its own: neighbours in a row should not share a floor line"""
    n = max(2 if upper else 1, int(round((eave - 4) / 134.0)))
    if first and n > 1: return [0.0] + [first + (eave - first) * k / (n - 1) for k in range(n)]
    C = [(g, (eave - g) / k, k) for k in range(1, 9) for g in (118, 125, 132, 139, 146) if 104 <= (eave - g) / k <= 143]
    if not C: return [0.0, eave] if n == 1 else [eave * k / n for k in range(n + 1)]
    g, h, k = C[r.randint(len(C))] if r is not None else min(C, key=lambda q: abs(q[1] - 130) + abs(q[0] - 134)); return [0.0] + [g + h * i for i in range(k)] + [float(eave)]


def spread(W, n, w, m=24.0):
    if n < 1: return []
    p = (W - 2 * m) / n; return [m + p * (i + .5) - w / 2 for i in range(n)]


def bays(W, r, front, sparse=False, uneven=False):
    """a timber facade's rhythm: groups of 1 to 3 windows that share posts, with blind bays for the struts between them. -> [(s0, s1)] of the windows"""
    best = []
    for ww in (34, 37, 40):
        for g in range(1, 7):
            for per in ((2,), (1,), (3,), (2, 1), (1, 2), (3, 1), (1, 3)):
                sz = [per[i % len(per)] for i in range(g)]
                if sz != sz[::-1] and not uneven: continue
                for ends in (1, 0):
                    nb = g - 1 + 2 * ends; room = W - 9 - sum(q * (ww + 9) for q in sz) - 9 * nb
                    if nb == 0: continue
                    b = room / nb
                    if 27 <= b <= (58 if front else 84): best.append((sum(sz) * ww / W, ww, sz, ends, b))
    if sparse and best: q = min(b[0] for b in best); best = [b for b in best if b[0] < q + .06]
    if not best: return [((W - 38) / 2, (W + 38) / 2)] if W > 80 else []
    best.sort(key=lambda t: -t[0]); cn = [b for b in best if b[3]]; best = cn if cn else best; top = [b for b in best if b[0] > best[0][0] - (.14 if front else .22)]; _, ww, sz, ends, b = top[r.randint(len(top))]; s = 9.0; out = []
    if ends: s += b + 9
    for i, q in enumerate(sz):
        for _ in range(q): out.append((s, s + ww)); s += ww + 9
        s += b + 9
    return out


def cfg(footprint, eave, roof, seed, side, facade, tint, free, kw):
    r = key_rng(seed, 'cfg'); f = facade; east = side == 'east'
    H = dict(seed=seed, side=side, facade=f, c_hulls=[], sill=40.0, head=94.0)
    H['tint'] = wall_tint(f, tint, side); H['strip'] = {'brick': 'brick', 'sixties': 'rough', 'east': 'rough'}.get(f, 'plaster_g'); H['strip_up'] = {'brick': 'brick', 'sixties': 'rough', 'east': 'rough'}.get(f, 'plaster')
    H['timber'] = 'timber_r' if kw.get('red', r.rand() < .2) else ('timber2' if east else 'timber'); v = 1.0 + float(r.uniform(-.08, .12)); H['timber_tint'] = (v, v, v)
    H['figure'] = kw.get('figure') or ['x', 'cx', 'raute', 'studs'][r.randint(4)]
    H['paint'] = kw.get('paint') or (PAINTS_EAST if east else PAINTS)[r.randint(5)]; H['shut'] = kw.get('shut', True); H['wood'] = 'white2' if east and r.rand() < .6 else 'white'; H['white'] = (.77, .70, .57) if H['wood'] == 'white2' else (1, 1, 1)
    H['barge_tint'] = (.62, .56, .50) if not east else (.75, .75, .74); H['rafter_tint'] = (.95, .9, .85)
    H['surround_strip'] = 'stone' if f in ('render', 'timber', 'slate') else 'white'; H['rev'] = lambda masonry: ('stone', (1, 1, 1)) if masonry and H['surround_strip'] == 'stone' else (H['strip'], H['tint']); H['figures'] = [H['figure'], 'studs' if not kw.get('figure') and r.rand() < .5 else H['figure']]; H['fig_share'] = float(r.choice([.5, .75, 1.0])); H['carve'] = kw.get('carve', side == 'west' and r.rand() < .6)
    east_ = east; p = kw.get('plinth') or [9.0, 14.0, 14.0, 21.0][r.randint(4)]; H['plinth'] = p; H['step'] = kw['step'] if kw.get('step') is not None else 8.0 if p < 12 else 16.0 if p < 18 else 24.0; H['course'] = kw.get('course', r.rand() < .45); H['kept'] = kw.get('kept', r.rand() < (.85 if side == 'west' else .2)); H['sign'] = kw.get('sign', int(r.choice([1, 2, 3])) if side == 'west' else int(r.choice([2, 4, 5]))); H['shop_plain'] = kw.get('shop_plain', r.rand() < (.3 if side == 'west' else .6)); H['shop_w'] = kw.get('shop_w', float(r.choice([70, 84, 100])))
    H['jetty'] = kw.get('jetty', f == 'timber'); H['roof_strip'] = kw.get('roof_strip') or ('slate' if f == 'slate' or f in ('timber', 'render') and r.rand() < .18 else 'tile')
    H['roof_tint'] = kw.get('roof_tint') or ROOFS['east' if east else 'west'][r.randint(4)]
    if H['roof_strip'] == 'slate': H['roof_tint'] = (1, 1, 1) if sum(H['roof_tint']) > 2.75 else (.86, .86, .86)          # clay tints are for clay
    return H


def house(footprint, eave, roof, seed=1, side='west', doors=(), enterable=False, ridge=None, facade='timber', tint=0, front=0, free=(200, 200, 200, 200), shop_front=None, lit=None,
          dormers=None, chimneys=None, lods=(0, 1, 2), windows=None, upper=False, first_floor=144.0, stair=None, passage=None, damage=0.0, state='whole', ruin_kind=None, climb=False, ruin_plan=None, scorch=(), holes=None, chimney=None, fronts=(), ground_windows=None, blocked=None, **kw):
    """footprint (length, width) in the local frame; doors [(x, y, w, h)] local; free: open ground in front of walls 0..3 (under 12 u = blind party wall).
    -> dict(body, trim=[lod meshes], glass, parts, hulls, info)"""
    if state == 'damaged' and not damage: damage = float(key_rng(seed, 'state').uniform(.45, .9))
    L, W = float(footprint[0]), float(footprint[1]); H = cfg(footprint, eave, roof, seed, side, facade, tint, free, kw); r = key_rng(seed, 'plan')
    H['rooms'] = (1 + (1 if upper else 0)) if enterable else 0; H['stair'] = stair; H['damage'] = float(damage); H['scorch'], H['holes'] = scorch, holes; H['mix'] = kw.get('mix', True); H['passage'] = passage; H['door_cell'] = kw.get('door_cell'); H['exact'], H['inner'], H['foot'], H['gnd'], H['bare'], H['no_blind'], H['deck'], H['clear'] = kw.get('exact'), kw.get('inner'), kw.get('foot'), kw.get('gnd'), kw.get('bare'), kw.get('no_blind'), kw.get('deck', 14.0), kw.get('clear') or {}; axis = kw.get('ridge_axis') or ('x' if L >= W else 'y'); span = min(L, W) if axis == ('x' if L >= W else 'y') else max(L, W); ridge = ridge or span * .45
    if not H['exact'] and enterable and doors and max(d[3] for d in doors) > (first_floor or 144.0) - 10 and (eave > first_floor + 60 or upper): first_floor = max(d[3] for d in doors) + 14
    if not H['exact'] and upper and enterable and eave < (first_floor or 144.0) + 86: raise ValueError('eave %.0f leaves no room for an upper floor at %.0f' % (eave, first_floor or 144.0))
    H['depth'] = (W, L); party = [f < 12 for f in free]; z = plan_storeys(eave, (first_floor or 144.0) if enterable else None, upper and enterable, None if kw.get('floors') == 'even' else key_rng(seed, 'floors')); z = [float(q) for q in kw.get('storeys') or z]; n = len(z) - 1; gables = {'x': (1, 3), 'y': (0, 2)}[axis] if roof == 'gable' else ()
    if not H['exact'] and enterable and doors and max(d[3] for d in doors) > z[1] - 14: raise ValueError('a door of %.0f does not fit under a ceiling at %.0f' % (max(d[3] for d in doors), z[1] - 9))
    if state == 'ruin' and ruin_plan:
        from laid import laid_ruin
        if any(h > 140 for _, h in ruin_plan['rubble']): z = plan_storeys(eave, 144.0, True)
        return laid_ruin(L, W, H, seed, z, ruin_plan, party, free, front, facade, eave, lods, chimney, scorch, kw.get('ground'))
    if state == 'ruin':
        from ruin import ruin
        return ruin(L, W, eave, ridge, axis, roof, H, seed, front, doors, free, party, z, ruin_kind, lods, facade, blocked, climb)
    # how far each storey leans out over the one below, per wall
    J = np.zeros((n, 4))
    if H['jetty'] and n > 1:
        for w in range(4):
            j = 0 if party[w] else min(kw.get('jetty_max', 99.0), (min(8.0, free[w] / 14) if w == front else min(6.0, free[w] / 18)))
            j = 0 if j < 3 else j
            for k in range(1, n): J[k, w] = J[k - 1, w] + (0 if H['exact'] and k < H['rooms'] else j)
    rect = lambda e: (-L / 2 - e[3], -W / 2 - e[0], L / 2 + e[1], W / 2 + e[2]); C4 = lambda q: [(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])]
    FR = [[Frame(C4(rect(J[k]))[w], C4(rect(J[k]))[(w + 1) % 4]) for w in range(4)] for k in range(n)]
    ov = [1.5 if party[w] else min(9.0 if w in gables else 13.0, free[w] / 3) for w in range(4)]; R = None
    if roof != 'flat': 
        if roof == 'hip': ov = [min(ov)] * 4
        R = Roof(rect(J[-1]), eave, ridge, axis, roof, ov)
    ops = plan_openings(FR, z, n, party, front, doors, H, gables, R, shop_front, lit, windows, enterable, facade, fronts, ground_windows, blocked)
    trim, body, glass, parts, hulls = [], None, None, None, None; eco = kw.get('eco', 0); lods = list(lods); i = 0
    while i < len(lods):
        lod = lods[i]; c = Ctx(lod, eco); H['c_hulls'] = []; c.paint = H['paint']
        shell(c, H, FR, J, z, n, ops, party, gables, R, rect, C4, eave, facade, front, axis)
        if R: roof_trim(c, H, R, J, z, n, party, dormers, chimneys, r_seed=seed, gables=gables, L=L, W=W)
        m = c.m
        if lod == 0 and eco < 7 and m.tris() - m.select(tag='inside').tris() > kw.get('budget', 5650):
            eco += 1
            if eco == 7: H['sparse'] = True; ops = plan_openings(FR, z, n, party, front, doors, H, gables, R, shop_front, lit, windows, enterable, facade, fronts, ground_windows, blocked)      # last resort: fewer windows on the sides
            continue
        i += 1
        if body is None:
            body = weld_t(m.select('body')); extra = m.select('extra'); glass = m.select('glass'); parts = c.parts; hulls = make_hulls(H, R, L, W, z, rect(J[-1]), eave)
        trim.append(m.select('trim'))
    fn = deform(H, L, W, eave, R, key_rng(seed, 'deform'), kw.get('wonk', 1.0 if facade == 'timber' else .4))
    for m in [body, extra, glass] + trim: m.map(fn)
    return dict(body=body, extra=extra, trim=trim, glass=glass, parts=parts, hulls=hulls, info=dict(storeys=[float(q) for q in z], facade=facade, side=side, seed=seed, jetty=J[-1].tolist(), party=party, axis=axis, roof=roof, eave=eave, ridge=ridge, eco=eco, rooms=H['rooms'], wall=WALL))


def st_min(H): return 110 + H['step']


def plan_openings(FR, z, n, party, front, doors, H, gables, R, shop_front, lit, windows, enterable, facade, fronts=(), ground_windows=None, blocked=None):
    """{(storey, wall): [openings]}; storey n = the gable"""
    ops = {}; r = key_rng(H['seed'], 'openings'); ww = 60.0 if facade in ('sixties', 'east') and r.rand() < .5 else 40.0; nw = float(r.choice([34, 40, 44])) if facade != 'timber' and ww == 40 else ww
    D = {}
    for x, y, w, h in doors:
        best = min(range(4), key=lambda q: abs(np.dot(np.array([x, y, 0]) - FR[0][q].a, FR[0][q].n))); s = float(np.dot(np.array([x, y, 0]) - FR[0][best].a, FR[0][best].s)); D.setdefault(best, []).append((s, w, h))
    way = {}
    if H['exact'] is not None: D = {}
    if H['passage']:                                           # (wall, distance along it from its left end, width): goes through to the wall opposite
        w, s, pw = H['passage']; ph = min(118.0, z[1] - 10); o = (w + 2) % 4; W2 = FR[0][o].W; way = {w: dict(kind='passage', s0=s - pw / 2, s1=s + pw / 2, z0=0.0, z1=ph, main=True), o: dict(kind='passage', s0=W2 - s - pw / 2, s1=W2 - s + pw / 2, z0=0.0, z1=ph)}
    for w in range(4):
        W0 = FR[0][w].W; g = [way[w]] if w in way else []
        for s, dw, dh in D.get(w, []): g.append(dict(kind='door', s0=min(max(s, dw / 2 + WALL + 2), max(W0 - dw / 2 - WALL - 2, dw / 2 + WALL + 2)) - dw / 2, s1=min(max(s, dw / 2 + WALL + 2), max(W0 - dw / 2 - WALL - 2, dw / 2 + WALL + 2)) + dw / 2, z0=1.0 if enterable else 0.0, z1=float(dh), open=enterable))
        if not party[w]:
            zs = 44.0 + (H['plinth'] - 14) * .7; zh = min(zs + (50 if enterable else 54), z[1] - 10)          # 50: in an open house nobody fits through a window, not even crouched
            if H['gnd'] and H['gnd'][w] > 24: pass             # the ground lies too high here
            elif enterable: pass                                 # open houses: exactly the doors of the layout; windows follow below
            elif (w == front or w in fronts) and not D.get(w) and w not in way:
                st = H['step'] if z[1] > st_min(H) else 0.0; dh = min(st + 100.0, z[1] - 9); it = [('door', 46.0)]; room = W0 - 46 - 34; deep = 1e9
                if H['passage']:                                   # how far rooms may reach in before they meet the way through
                    pw_, ps, pq = H['passage']; deep = ps - pq / 2 if w == (pw_ + 3) % 4 else FR[0][pw_].W - ps - pq / 2 if w == (pw_ + 1) % 4 else 1e9
                if w == front and deep >= 28 and (shop_front is None or shop_front) and z[1] > 116 and W0 >= 200: sw = min(H['shop_w'], W0 - (166 if lit is None or lit else 158)); it = [('shop', sw)] + it; room -= sw + 26
                if w == front and room >= 50 and deep >= 62 and (R is not None or z[1] >= 130) and (lit is None or lit) and z[1] > 108: it.append(('lit', 37.0)); room -= 57
                while room > 66: it.append(('win', 40.0)); room -= 66
                if H['mix']: it = [it[i] for i in r.permutation(len(it))]
                tot = sum(q[1] + (20 if q[0] == 'shop' else 0) for q in it); gap = (W0 - 2 * 22 - tot) / max(len(it) - 1, 1) if len(it) > 1 else 0; cap = 48.0; x = 22.0 if gap <= cap else 22 + (gap - cap) * (len(it) - 1) / 2; gap = min(gap, cap)
                if len(it) == 1: x = (W0 - 46) / 2
                for kd, ww_ in it:
                    if kd == 'shop': x += 10
                    d_ = {'shop': (30.0, min(100.0, z[1] - 25)), 'door': (st, dh), 'lit': (zs, zh), 'win': (zs, zh)}[kd]; g.append(dict(kind=kd, s0=x, s1=x + ww_, z0=d_[0], z1=d_[1], open=False)); x += ww_ + gap + (10 if kd == 'shop' else 0)
            if (enterable or w not in (front, *fronts) or not any(q['kind'] in ('shop', 'lit', 'win') for q in g)) and ground_windows is None:
                for a in spread(W0, int((W0 - 30) // 82), 40):
                    if all(a + 40 + 13 < q['s0'] or a > q['s1'] + 13 for q in g): g.append(dict(kind='win', s0=a, s1=a + 40, z0=zs, z1=zh, shutters=facade not in ('timber', 'brick') and ww == 40 and H['seed'] % 3 == 0 and (W0 - 48) / max(int((W0 - 30) // 82), 1) > 95))
        ops[0, w] = g if not (H['gnd'] and H['gnd'][w] > 24) else []
        for k in range(1, n):
            W1 = FR[k][w].W; h = z[k + 1] - z[k]; q = []
            if h < 72: ops[k, w] = q; continue                   # too low for a window
            if not party[w] and facade == 'timber':
                for a, b in bays(W1, key_rng(H['seed'], 'bays', w), w == front or w in fronts, H.get('sparse') and w != front, key_rng(H['seed'], 'rhythm').rand() < .5):
                    q.append(dict(kind='win', s0=a, s1=b, z0=z[k] + 41, z1=z[k] + min(90 if k < H['rooms'] else 93, h - 18)))
            elif not party[w]:
                m = int((W1 - 40) // max(nw + 18, 66 if w == front or w in fronts else 80)) if ww == 40 else int((W1 - 20) // 96)
                for a in spread(W1, m, nw, 20 if w == front else 26):
                    q.append(dict(kind='win', s0=a, s1=a + nw, z0=z[k] + 40, z1=z[k] + min(90 if k < H['rooms'] else 94, h - 18), shutters=facade in ('render', 'slate') and ww == 40 and H['seed'] % 2 == 0 and (W1 - 52) / max(m, 1) > 2 * nw + 14, **({'cell': 'win60'} if ww == 60 else {})))
            ops[k, w] = q
        q = []
        if w in gables and not party[w]:
            W1 = FR[-1][w].W; e = z[n]; fits = lambda d, zz: R.under(d) > zz + 9; C2 = W1 / 2
            gp = 5 if facade == 'timber' else 8.5
            if fits(28 + gp, e + 66): q = [dict(kind='win', s0=C2 - 28 - gp, s1=C2 - gp, z0=e + 28, z1=e + 66), dict(kind='win', s0=C2 + gp, s1=C2 + 28 + gp, z0=e + 28, z1=e + 66)]
            elif fits(15, e + 66): q = [dict(kind='win', s0=C2 - 15, s1=C2 + 15, z0=e + 26, z1=e + 66)]
            elif fits(12, e + 48): q = [dict(kind='win', s0=C2 - 12, s1=C2 + 12, z0=e + 20, z1=e + 48)]
            if fits(13, e + 134): q.append(dict(kind='win', s0=C2 - 13, s1=C2 + 13, z0=e + 104, z1=e + 134))
        ops[n, w] = q
        for a, b in (blocked or {}).get(w, ()):                 # another house stands right in front: no windows there
            for k in range(n + 1): ops[k, w] = [q_ for q_ in ops[k, w] if q_['kind'] != 'win' or q_['s1'] < a or q_['s0'] > b]
        if ground_windows is not None:
            for gw, s_, wd in ground_windows:
                if gw != w or party[w]: continue
                a, b = max(s_ - wd / 2, WALL + 3), min(s_ + wd / 2, FR[0][w].W - WALL - 3)
                for q_ in ops[0, w]:                              # a pier of 8 u stays between two openings
                    if q_['s0'] < b + 8 and q_['s1'] > a - 8: a, b = (max(a, q_['s1'] + 8), b) if s_ > (q_['s0'] + q_['s1']) / 2 else (a, min(b, q_['s0'] - 8))
                if b - a > 20: ops[0, w].append(dict(kind='win', s0=a, s1=b, z0=44.0, z1=min(92.0, z[1] - 12)))
        if H['exact'] is not None: exact_ops(H, ops, w, z, n, party)
        if facade == 'timber' and H['exact'] is None and n > 2 and H['seed'] % 3 == 0 and len(ops[n - 1, w]) > 2: ops[n - 1, w].pop(int(r.randint(len(ops[n - 1, w]))))      # a blind bay on the same posts
    for w in range(4):                                          # the warm room stops where the shop begins
        for q in ops[0, w]:
            if q['kind'] == 'lit': q['room'] = (max([p['s1'] + 1.5 for p in ops[0, w] if p['kind'] in ('shop', 'passage') and p['s1'] <= q['s0']] + [10.5]), min([p['s0'] - 1.5 for p in ops[0, w] if p['kind'] in ('shop', 'passage') and p['s0'] >= q['s1']] + [FR[0][w].W - 10.5]))
    dress(ops, n, H, enterable)
    return ops


def exact_ops(H, ops, w, z, n, party):
    """rooms of the map: exactly its doors and windows, the kit's other windows on those floors have their shutters closed (no hole)"""
    given = H['exact'].get(w, [])
    for k in range(H['rooms']):
        g = [dict(kind='door', s0=s - wd / 2, s1=s + wd / 2, z0=0.5 if k == 0 else float(max(lo, z[k])), z1=float(hi), open=True) if kd == 'way' else dict(kind='win', s0=s - wd / 2, s1=s + wd / 2, z0=float(lo), z1=float(hi), cell='open') for s, wd, lo, hi, kd in given if z[k] - 100 <= lo < z[k + 1] - 20 and (k == 0) == (lo < z[1] - 20)]
        old = [] if H.get('no_blind') or party[w] else [q for q in ops[k, w] if q['kind'] == 'win']
        for q in old:
            if any(j == k and q['s1'] > a and q['s0'] < b for j, a, b in H['clear'].get(w, [])): continue      # behind an outer stair a builder leaves the wall whole
            if all(q['s1'] < o['s0'] - 14 or q['s0'] > o['s1'] + 14 for o in g): g.append(dict(q, cell='shut', mock=True, shutters=False))
        ops[k, w] = g


def dress(ops, n, H, enterable):
    """what is in each window: no two alike side by side or one above the other; closed houses have shutters shut on the ground, a few lights are on"""
    r = key_rng(H['seed'], 'panes'); cells = ['win0', 'win1', 'win2', 'win3']
    for w in range(4):
        above = []
        for k in range(n + 1):
            row = sorted([q for q in ops[k, w] if q['kind'] == 'win' and q.get('cell') not in ('open', 'shut')], key=lambda q: q['s0']); left = None; used1 = False; now = []
            for i, q in enumerate(row):
                c = [x for x in cells if x != left and not (i < len(above) and x == above[i]) and not (x == 'win1' and used1)] or ['win2']; x = c[r.randint(len(c))]; u = r.rand(); now.append(x)
                if q.get('cell') != 'win60':
                    if not enterable and u < (.5 if k == 0 else .16 if k < n else 0) and H['shut']: q['cell'] = 'shut'
                    elif u > .95 and 0 < k < n and left != 'winlit' and not H['damage']: x = 'winlit'; q['cell'] = x
                    else: q['cell'] = x
                left = x; used1 |= x == 'win1'
            above = now


def C4_(q): return [(q[0], q[1]), (q[2], q[1]), (q[2], q[3]), (q[0], q[3])]


def strip_g(H): return H['strip']


def shell(c, H, FR, J, z, n, ops, party, gables, R, rect, C4, eave, facade, front, axis):
    lod0 = H['lod0'] = c.lod
    timber = facade == 'timber'
    for k in range(n):
        for w in range(4):
            fr = FR[k][w]; o = ops[k, w]; H['wall'], H['storey'] = w, k; r = key_rng(H['seed'], 'wall', w, k); H['figure'] = H['figures'][(k - 1) % 2 if n > 2 else 0]; u0 = float(r.uniform(0, 500)); ground = k == 0
            u0 = u0 if strip_g(H) != 'plaster_g' or not ground else ((8.0 + float(r.uniform(0, max(1, 345 - fr.W)))) if H['kept'] else 385.0 + float(r.uniform(-30, 30))); strip = H['strip'] if ground else H['strip_up']; tint = H['tint']; tf = timber and not ground and not party[w]
            if facade == 'slate' and not ground and not party[w]: slate_wall(c, H, fr, z[k], z[k + 1], o, u0)
            else: wall_band(c, fr, 0, fr.W, z[k], z[k + 1], o, strip, u0, tint, not ground)
            if ground and H['foot']:                             # the wall goes on into the ground
                m = int(math.ceil(H['foot'] / 90)); [wall_band(c, fr, 0, fr.W, -H['foot'] * (i + 1) / m, -H['foot'] * i / m, [], strip, u0 + 50, tuple(.8 * t for t in tint)) for i in range(m)]
            room = k < H['rooms']; lod_ = c.lod
            if lod_ == 0 and (c.eco >= 6 and (not ground or w != front) or c.eco == 5 and (k >= 2 or w != front and not ground)): c.lod = 1      # a very large house: flat relief away from the eye
            for q in o:
                if room and not q.get('mock'): (open_window(c, fr, q, H, not tf, WALL) if q['kind'] == 'win' else open_door(c, fr, q, H, WALL, tf) if q['kind'] == 'door' else bad_kind(q))
                else: opening(c, fr, q, H, not tf)
            if tf:
                timber_band(c, fr, fr.W, z[k], z[k + 1], o, H); j = J[k, w] - J[k - 1, w]
                if j > 0: beam_ends(c, H, fr, z[k], j, k, w, H['posts'], J[k, (w + 1) % 4] - J[k - 1, (w + 1) % 4], J[k, w - 1] - J[k - 1, w - 1])
            if w in H['scorch'] and not party[w] and lod0 == 0: scorched(c, H, fr, z[k], z[k + 1], o, strip, tint, u0, ground, tf, facade == 'slate' and not ground)
            if not party[w]:
                if ground: plinth(c, H, fr, o)
                if ground and facade in ('timber', 'render', 'slate'): quoins(c, H, fr, z[1], party, w, o)
                if not ground and not timber and c.lod < 2 and H['course']: string_course(c, H, fr, z[k])
            c.lod = lod_
        if k < H['rooms']: room_shell(c, H, FR[k], z, k, [ops[k, w] for w in range(4)], C4(rect(J[k])))
        if k + 1 < n and (J[k + 1] - J[k]).max() > 0:         # the underside of a jetty and its beam ends
            a, b = C4(rect(J[k])), C4(rect(J[k + 1]))
            for w in range(4):
                j = J[k + 1, w] - J[k, w]
                if j <= 0: continue
                p, q, Q, P = a[w], a[(w + 1) % 4], b[(w + 1) % 4], b[w]; zz = z[k + 1]
                c.strip('boards', [(*p, zz), (*q, zz), (*Q, zz), (*P, zz)], [float(np.dot(np.subtract(x, p), np.subtract(q, p))) / math.dist(p, q) for x in (p, q, Q, P)], [0, 0, 8, 8], layer='body', tag='soffit')
    e = eave
    if R is None: flat_roof(c, H, FR[-1], C4(rect(J[-1])), e, party); return
    for w in gables:
        fr = FR[-1][w]; H['wall'], H['storey'] = w, n; c.lod = 1 if lod0 == 0 and c.eco >= 5 else lod0; o = ops[n, w]; r = key_rng(H['seed'], 'gable', w); u0 = float(r.uniform(0, 500)); lim = R.lim(fr.W); top = R.zr - 6; Hs = strip_h(H['strip_up']); zz = [e, top]
        if top - e > Hs * .98 or timber: zz = [e, e + 84, top] if R.ridge > 110 else [e, top]
        st = 'slate' if facade == 'slate' or (facade == 'timber' and H['seed'] % 4 == 3) else H['strip_up']; tint = (1, 1, 1) if st == 'slate' else H['tint']
        if st == 'slate': zz = [e + 70 * i for i in range(int((top - e - 8) // 70) + 1)] + [top]
        for i, (a, b) in enumerate(zip(zz[:-1], zz[1:])):
            oo = [q for q in o if a - .1 <= q['z0'] and q['z1'] <= b + .1]; od = [q for q in o if q['z0'] < b and q['z1'] > a]
            gable_band(c, fr, a, b, lim, R, od, st, u0, tint)
        for q in o: opening(c, fr, q, H, not timber)
        if timber and st != 'slate' and not party[w]:
            for i, (a, b) in enumerate(zip(zz[:-1], zz[1:])):
                H['storey'] = n + i; H2 = dict(H, sill=28.0, head=66.0) if i == 0 else dict(H, sill=20, head=50, figure='none')
                timber_band(c, fr, fr.W, a, b, [q for q in o if a <= q['z0'] < b], H2, top=i == 0 and len(zz) > 2, gable=lim)
            for sg in (-1, 1):                                  # the outer rafter
                pts = [(fr.W / 2 + sg * (y - 0), R.under(y) - 6.4) for y in (2.0, R.yb, R.half - 1)]
                member(c, fr, pts, 9, 3.3 + (.6 if sg > 0 else 0), H['timber'], 33.0, H['timber_tint'])
    c.lod = lod0
    R.damage = H['damage']; R.holes = H['holes']; R.seed = H['seed']; R.body(c, H['roof_strip'], H['roof_tint'], float(key_rng(H['seed'], 'roof').uniform(0, 600)))


WALL = 8.0      # thickness of the outer walls of a house you can enter


def room_shell(c, H, FR4, z, k, ops, C):
    """the inside of one storey: four walls with the same holes, floor and ceiling (with the stair's hole). Stairs, inner walls and furniture are the generator's"""
    T = WALL; z0 = z[k] + (1.0 if k == 0 else .6); z1 = z[k + 1] - 9.0; I = [(C[0][0] + T, C[0][1] + T), (C[1][0] - T, C[1][1] + T), (C[2][0] - T, C[2][1] - T), (C[3][0] + T, C[3][1] - T)]
    if H['inner']: z0, z1 = H['inner'][k]
    for w in range(4):
        fi = Frame(I[(w + 1) % 4], I[w]); W = FR4[w].W; o = [dict(q, s0=W - T - q['s1'], s1=W - T - q['s0'], z0=max(q['z0'], z0)) for q in ops[w] if not q.get('mock')]
        band(c, fi, z0, z1, o, 'plaster', 40.0 * w, (.95, .93, .89) if H['inner'] else (.93, .88, .78))
    if H['inner']: return                                       # floors, stairs and ceiling are the map's
    st = H['stair']; hole = lambda j: st if st and H['rooms'] == 2 and j == 1 else None
    slab(c, I, z0, hole(k), 'boards', True); slab(c, I, z1, hole(k + 1), 'plaster', False)
    if hole(k + 1):                                            # the sides of the stair's hole through the slab
        x0, y0, x1, y1 = st; P = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
        for a, b in zip(P, P[1:] + P[:1]): c.strip('boards', [(*b, z1), (*a, z1), (*a, z[k + 1] + .6), (*b, z[k + 1] + .6)], [0, 90, 90, 0], [2, 2, 11, 11], layer='body', tag='room')


def band(c, fr, z0, z1, o, strip, u0, tint): wall_band(c, fr, 0, fr.W, z0, z1, o, strip, u0, tint)


def slab(c, I, z, hole, strip, up):
    x0, y0, x1, y1 = I[0][0], I[0][1], I[2][0], I[2][1]; H = strip_h(strip); h = [max(hole[0], x0), max(hole[1], y0), min(hole[2], x1), min(hole[3], y1)] if hole else None
    if hole and (h[2] - h[0] < 20 or h[3] - h[1] < 20): h = None
    n = max(1, int(math.ceil((y1 - y0) / H - .05))); ys = sorted({y0 + (y1 - y0) * i / n for i in range(n + 1)} | ({h[1], h[3]} if h else set()))
    for i, (a, b) in enumerate(zip(ys[:-1], ys[1:])):
        for xa, xb in ([(x0, h[0]), (h[2], x1)] if h and a >= h[1] - 1e-6 and b <= h[3] + 1e-6 else [(x0, x1)]):
            if xb - xa < .01: continue
            P = [(xa, a, z), (xb, a, z), (xb, b, z), (xa, b, z)]; us = [xa, xb, xb, xa]; vs = [0, 0, b - a, b - a]
            c.strip(strip, P if up else P[::-1], us if up else us[::-1], vs if up else vs[::-1], i * 61.0, 'body', (1, 1, 1) if up else (.93, .88, .78), tag='room')


def opening(c, fr, o, H, masonry):
    k = o['kind']
    if k == 'win': window(c, fr, o, H, masonry)
    elif k == 'door': door(c, fr, o, H)
    elif k == 'shop': shop(c, fr, o, H)
    elif k == 'lit': lit_room(c, fr, o, H)
    elif k == 'passage': passage(c, fr, o, H, H['depth'][H['wall'] % 2])


def bad_kind(q): raise ValueError('an open house cannot have a %s' % q['kind'])


def gable_band(c, fr, z0, z1, lim, R, ops, strip, u0, tint):
    a, b = lim(z0); W = fr.W; H = strip_h(strip); vs = min(1.0, H / (z1 - z0)); vb = max(0.0, H - (z1 - z0)); brk = [W / 2 - R.yb, W / 2, W / 2 + R.yb]
    roof = lambda s: min(z1, R.under(s - W / 2)); a2, b2 = lim(z1); brk += [a2, b2] if b2 - a2 > .1 else []
    cuts = sorted({a, b} | {q['s0'] for q in ops} | {q['s1'] for q in ops})
    def put(P):
        Q = [P[0]]
        for p in P[1:]:
            if abs(p[0] - Q[-1][0]) + abs(p[1] - Q[-1][1]) > 1e-3: Q.append(p)
        if abs(Q[0][0] - Q[-1][0]) + abs(Q[0][1] - Q[-1][1]) < 1e-3: Q.pop()
        if len(Q) > 2: c.strip(strip, [fr(*p) for p in Q], [p[0] for p in Q], [p[1] - z0 + vb for p in Q], u0, 'body', tint, tag='wall', vscale=vs)
    for x0, x1 in zip(cuts[:-1], cuts[1:]):
        if x1 - x0 < 1e-3: continue
        mids = sorted({q for q in brk if x0 + 1e-3 < q < x1 - 1e-3}); topl = [(x, max(roof(x), z0)) for x in [x0] + mids + [x1]]
        h = [q for q in ops if q['s0'] <= x0 + 1e-6 and q['s1'] >= x1 - 1e-6]
        if h:
            lo, hi = max(h[0]['z0'], z0), min(h[0]['z1'], z1)
            if lo > z0 + 1e-6: put([(x0, z0), (x1, z0), (x1, lo), (x0, lo)])
            if hi < z1 - 1e-6: put([(x0, hi), (x1, hi)] + topl[::-1])
        else: put([(x0, z0), (x1, z0)] + topl[::-1])


def slate_wall(c, H, fr, z0, z1, ops, u0):
    zz = [z0, (z0 + z1) / 2, z1]
    for a, b in zip(zz[:-1], zz[1:]):
        # openings cross the seam: draw each half with its part of the hole
        o = [dict(q, z0=max(q['z0'], a), z1=min(q['z1'], b)) for q in ops if q['z0'] < b - .1 and q['z1'] > a + .1]; H_ = strip_h('slate'); vs = min(1.0, H_ / (b - a)); cuts = sorted({0.0, fr.W} | {q['s0'] for q in o} | {q['s1'] for q in o})
        for x0, x1 in zip(cuts[:-1], cuts[1:]):
            h = [q for q in o if q['s0'] <= x0 + 1e-6 and q['s1'] >= x1 - 1e-6]
            for lo, hi in ([(a, h[0]['z0']), (h[0]['z1'], b)] if h else [(a, b)]):
                if hi - lo > .01: c.strip('slate', [fr(x0, lo), fr(x1, lo), fr(x1, hi), fr(x0, hi)], [x0, x1, x1, x0], [lo - a, lo - a, hi - a, hi - a], u0, 'body', tag='wall', vscale=vs)


def scorched(c, H, fr, z0, z1, ops, strip, tint, u0, ground, timber, slate):
    """soot over the windows of a wall that faced the fire: a sheet just off the wall, under the timbers"""
    for o in ops:
        r = key_rng(H['seed'], 'scorch', H['wall'], round(o['s0']), round(z0))
        if o['kind'] not in ('win', 'lit') or r.rand() > .8: continue
        w, m = float(r.uniform(o['s1'] - o['s0'] + 4, 74)), (o['s0'] + o['s1']) / 2 + float(r.uniform(-6, 6)); a, b, lo, hi = max(m - w / 2, 2), min(m + w / 2, fr.W - 2), o['z1'], min(o['z1'] + float(r.uniform(30, 90)), z1 - 1)
        if hi - lo < 9: continue
        if strip in ('plaster', 'plaster_g') and not slate: f = min((hi - lo) / 58, 1); c.m.add([fr(a, lo, .5), fr(b, lo, .5), fr(b, hi, .5), fr(a, hi, .5)], [cuv('soot', 0, 0), cuv('soot', 1, 0), cuv('soot', 1, f), cuv('soot', 0, f)], 'b', 'extra', tint, 0, 'soot'); continue
        st, tn = ('slate', (1, 1, 1)) if slate else (strip, tint); Hs = strip_h(st); vb = 0.0 if ground or slate else max(0.0, Hs - (z1 - z0)); e = (hi - lo) * .5
        for k, (p, q, d) in enumerate(((lo, lo + e, .36), (lo + e, hi, .62))): i = 3.0 * k; P = [(o['s0'] + i, p), (o['s1'] - i, p), (o['s1'] - i - 4, q), (o['s0'] + i + 4, q)]; c.strip(st, [fr(s, v, .5) for s, v in P], [s for s, _ in P], [min(v - z0 + vb, Hs) if not slate else 2 + (v - p) for _, v in P], u0, 'extra', tuple(d * t for t in tn), tag='soot')


def plinth(c, H, fr, ops):
    """a sandstone base 2.4 u proud with a sloped top; broken by doors and shop fronts"""
    gaps = sorted((o['s0'] - (6 if o['kind'] == 'door' else 10), o['s1'] + (6 if o['kind'] == 'door' else 10)) for o in ops if o['kind'] in ('door', 'passage')); x = -2.4; seg = []
    for a, b in gaps:
        if a > x + 1: seg.append((x, a))
        x = max(x, b)
    if x < fr.W + 1: seg.append((x, fr.W + 2.4))
    for a, b in seg:
        c.strip('base', [fr(a, -2, 2.4), fr(b, -2, 2.4), fr(b, H['plinth'], 2.4), fr(a, H['plinth'], 2.4)], [a, b, b, a], [1, 1, 14.5, 14.5], u0=H['wall'] * 111)
        if c.lod < 2:
            c.strip('base', [fr(a, H['plinth'], 2.4), fr(b, H['plinth'], 2.4), fr(b, H['plinth'] + 2.6, -.2), fr(a, H['plinth'] + 2.6, -.2)], [a, b, b, a], [13.5, 13.5, 16.5, 16.5], u0=H['wall'] * 111)
            for s, e in ((a, 0), (b, 1)):
                if -2 < s < fr.W + 2:
                    q = [fr(s, -2, -.2), fr(s, -2, 2.4), fr(s, H['plinth'], 2.4), fr(s, H['plinth'] + 2.6, -.2)]; c.strip('base', q if e == 0 else q[::-1], [0, 2.6, 2.6, 0], [2, 2, 18, 20] if e == 0 else [20, 18, 2, 2])


BLOCK80, BLOCK32 = [2.0 + 80 * i for i in range(4)], [324.0 + 32 * i for i in range(6)]          # where the tones of the 'stone' strip begin


def quoins(c, H, fr, z1, party, w, ops):
    """dressed corner stones on the ground storey, long and short, 1 u proud"""
    z = H['plinth'] + 2.8; i = 0; r = key_rng(H['seed'], 'quoin')
    while z < z1 - 12:
        h = 15.0; lng = (i + w) % 2 == 0; b = 17.0 if lng else 10.0
        for e in (0, 1):
            if party[(w + (1 if e else 3)) % 4]: continue
            near = [o['s0'] if e == 0 else fr.W - o['s1'] for o in ops if o['z0'] < z + h and o['z1'] + 8 > z]; bb = min([b] + [q - (14 if any(o['kind'] == 'shop' for o in ops) and q > 14 else 6.5) for q in near])
            if bb < 5: continue
            s0, s1 = (-1.1, bb) if e == 0 else (fr.W - bb, fr.W + 1.1); u0 = BLOCK32[(i * 7 + e * 3 + w * 5) % 6]
            c.strip('stone', [fr(s0, z, 1.1), fr(s1, z, 1.1), fr(s1, z + h - .8, 1.1), fr(s0, z + h - .8, 1.1)], [0, s1 - s0, s1 - s0, 0], [0, 0, 14, 14], u0=u0)
            if c.lod == 0:
                s, q = (s1, 1) if e == 0 else (s0, 0); p = [fr(s, z, 1.1), fr(s, z, -.2), fr(s, z + h - .8, -.2), fr(s, z + h - .8, 1.1)]
                c.strip('stone', p if q else p[::-1], [0, 1, 1, 0], [0, 0, 14, 14] if q else [14, 14, 0, 0], u0=u0)
                if c.eco < 2: c.strip('stone', [fr(s0, z + h - .8, 1.1), fr(s1, z + h - .8, 1.1), fr(s1, z + h - .8, -.2), fr(s0, z + h - .8, -.2)], [0, 14, 14, 0], [12, 12, 14, 14], u0=u0)
        z += h; i += 1


def string_course(c, H, fr, z):
    p = 2.2; c.strip('stone', [fr(-p, z - 3, p), fr(fr.W + p, z - 3, p), fr(fr.W + p, z + 2, p), fr(-p, z + 2, p)], [0, fr.W, fr.W, 0], [3, 3, 8, 8], tint=(.95, .93, .9))
    c.strip('stone', [fr(-p, z + 2, p), fr(fr.W + p, z + 2, p), fr(fr.W, z + 3.5, -.1), fr(0, z + 3.5, -.1)], [0, fr.W, fr.W, 0], [8, 8, 11, 11])
    if c.lod == 0: c.strip('stone', [fr(0, z - 3, -.1), fr(fr.W, z - 3, -.1), fr(fr.W + p, z - 3, p), fr(-p, z - 3, p)], [0, fr.W, fr.W, 0], [0, 0, 3, 3], tint=(.6, .6, .6))


def beam_ends(c, H, fr, z, j, k, w, posts, jn, jp):
    """rounded joist ends under a jetty, with moulded boards between them"""
    if c.lod == 2: return
    tt = H['timber_tint']; d1 = 1.6; back = -j + .1; S = [min(max(p, 4.5), fr.W - 4.5) for p in posts]          # a joist under every post, more between
    for p, q in zip(posts[:-1], posts[1:]):
        m = int(round((q - p) / 27.0)); S += [p + (q - p) * i / m for i in range(1, m)]
    if jn > 0: S = [q for q in S if q < fr.W - 12]
    if jp > 0: S = [q for q in S if q > 12]
    if c.lod == 0: 
        c.strip('timber2', [fr(0, z - 8, back + 1.0), fr(fr.W, z - 8, back + 1.0), fr(fr.W, z - .1, back + 2.4), fr(0, z - .1, back + 2.4)], [0, fr.W, fr.W, 0], [0, 0, 8, 8], u0=70, tint=tuple(.8 * t for t in tt))
    for i, s in enumerate(sorted(S)):
        a, b = s - 3.8, s + 3.8
        if c.lod: c.cell('beam_end', [fr(a, z - 8, d1), fr(b, z - 8, d1), fr(b, z, d1), fr(a, z, d1)], tint=tt); continue
        pf = [(back, z - 9.8), (d1 - 2.5, z - 8), (d1, z - 5), (d1, z - .05)] if z < c.hi - 60 else [(back, z - 9.8), (d1, z - 7.5), (d1, z - .05)]
        for (d0, z0), (d2, z2) in zip(pf[1:-1], pf[2:]):
            f0, f1 = ((0, .35) if z0 < z - 6 else (.35, 1)) if len(pf) == 4 else (.1, 1); c.cell('beam_end', [fr(a, z0, d0), fr(b, z0, d0), fr(b, z2, d2), fr(a, z2, d2)], fr=(0, f0, 1, f1), tint=tt)
        c.strip('timber2', [fr(a, pf[0][1], pf[0][0]), fr(b, pf[0][1], pf[0][0]), fr(b, pf[1][1], pf[1][0]), fr(a, pf[1][1], pf[1][0])], [0, 0, j, j], [8, 0, 0, 8], tint=tuple(.7 * t for t in tt))
        for x, e in ((a, 0), (b, 1)):
            q = [fr(x, zz, dd) for dd, zz in pf] + [fr(x, z - .05, back)]; us = [dd for dd, zz in pf] + [back]; vs = [1 + (zz - z + 9) for dd, zz in pf] + [9.9]
            c.strip('timber2', q if e == 0 else q[::-1], us if e == 0 else us[::-1], vs if e == 0 else vs[::-1], u0=i * 13, tint=tt)
    if jn > 0:                                                  # the corner joist, laid on the diagonal
        o = fr(fr.W, z - 8, 0); f = fr.s + fr.n; f = f / np.linalg.norm(f); g = np.cross(f, Z); L_ = j * 1.6
        if c.lod == 0: c.box(o - f * L_ - g * 3.8 + f * 2.6, g * 7.6, f * L_, Z * 7.9, 'timber2', 'xXyYz', tint=tt)


def flat_roof(c, H, FR4, C, e, party):
    """a low parapet with a coping round a tarred deck"""
    t, d = 9.0, H['deck']; x0, y0, x1, y1 = C[0][0] + t, C[0][1] + t, C[2][0] - t, C[2][1] - t; I = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    for w in range(4):
        a, b, A, B = C[w], C[(w + 1) % 4], I[w], I[(w + 1) % 4]; l = FR4[w].W
        c.strip('stone', [(*a, e), (*b, e), (*B, e), (*A, e)], [0, l, l - t, t], [2, 2, 11, 11], layer='body', tag='roof', tint=(1, 1, 1))
        c.strip('stone', [(*A, e), (*B, e), (*B, e - d), (*A, e - d)], [0, l, l, 0], [d, d, 0, 0], layer='body', tag='roof', tint=(1, 1, 1))
    n = max(1, int(math.ceil((y1 - y0) / 140)))
    ys = np.linspace(y0, y1, n + 1)
    for i in range(n): c.strip('rough', [(x0, ys[i], e - d), (x1, ys[i], e - d), (x1, ys[i + 1], e - d), (x0, ys[i + 1], e - d)], [x0, x1, x1, x0], [2, 2, 2 + ys[i + 1] - ys[i], 2 + ys[i + 1] - ys[i]], u0=i * 97, layer='body', tint=(.27, .27, .28), tag='roof')
    if c.lod < 2:
        for w in range(4):
            fr = FR4[w]; p = .4 if party[w] else 2.5
            c.strip('zinc', [fr(-p, e - 5, p + .1), fr(fr.W + p, e - 5, p + .1), fr(fr.W + p, e + 1.2, p + .1), fr(-p, e + 1.2, p + .1)], [0, fr.W, fr.W, 0], [0, 0, 6, 6])
            c.strip('zinc', [fr(-p, e + 1.2, p + .1), fr(fr.W + p, e + 1.2, p + .1), fr(fr.W - 10, e + 1.8, -10), fr(10, e + 1.8, -10)], [0, fr.W, fr.W, 0], [0, 0, 7, 7])
    for i in range(1 + H['seed'] % 2):
        r = key_rng(H['seed'], 'box', i); s = 40.0; nb = 1 + H['seed'] % 2; w_ = (x1 - x0 - 10) / nb; x = x0 + 5 + w_ * i + float(r.uniform(.05, .95)) * max(w_ - 56, 0); y = float(r.uniform(y0 + 12, max(y0 + 13, y1 - 50))); c.box((x, y, e - d - 1), (s, 0, 0), (0, 30, 0), (0, 0, 34), 'brick_c', 'xXyYZ', tint=(.8, .8, .8))
        if c.lod < 2: c.box((x - 3, y - 3, e - d + 33), (s + 6, 0, 0), (0, 36, 0), (0, 0, 3), 'stone', 'xXyYzZ', tint=(.7, .7, .7))


def roof_trim(c, H, R, J, z, n, party, dormers, chimneys, r_seed, gables, L, W):
    if H['damage'] > .3 and dormers is None: dormers = []
    r = key_rng(r_seed, 'rooftop'); st, tn = H['roof_strip'], H['roof_tint']; path = {}
    for w in range(4):
        p = []
        for k in range(n - 1, -1, -1):
            o = J[n - 1, w] - J[k, w]; p += [(o, z[k + 1] - (12 if k == n - 1 else 10)), (o, z[k] + (4 if k == 0 else 1))]
        path[w] = None if party[w] else p
    R.trims(c, H, st, tn, party, path, J[-1])
    a, b = R.u0 + 40, R.u1 - 40; hip = R.kind == 'hip'
    if dormers is None:
        dormers = []
        if not hip or R.L > 2.4 * R.half:
            for sd in (-1, 1):
                if party[R.wall[sd]] and R.half < 90: continue
                m = r.randint(0, 3) if b - a > 130 else r.randint(0, 2)
                if hip: a2, b2 = R.u0 + R.half, R.u1 - R.half
                else: a2, b2 = a, b
                dormers += [(sd, a2 + (b2 - a2) * (i + .5) / m) for i in range(m)]
    for sd, u in dormers: R.dormer(c, H, sd, u, st, tn)
    if chimneys is None:
        nc = 1 if r.rand() < .67 or R.L < 200 else 2; chimneys = [(a + (b - a) * (i + float(r.uniform(.12, .8))) / nc, float(r.choice([-1, 1])) * float(r.choice([13, 13, 34, min(62, R.half * .6)]))) for i in range(nc)] if not hip else [((R.u0 + R.u1) / 2, 12.0)]
        chimneys = [q for q in chimneys if all((abs(q[0] - u) > 48 or q[1] * sd < 0 or abs(q[1]) < 20) for sd, u in dormers)] or [((a + b) / 2 + 3, 13.0)]
    for u, y in chimneys: q = key_rng(r_seed, 'stack', round(u)); t = int(q.randint(5)) if 'stack' not in H else H['stack']; R.chimney(c, u, y, float([20, 24, 22, 34, 24][t]), float([18, 20, 20, 20, 20][t]), float(q.uniform(20, 46)) - 0 * abs(y), kind=('brick', 'lid', 'slate', 'pots', 'render')[t])
    if r.rand() < .6 or H.get('aerial'): R.aerial(c, (R.u0 + R.u1) / 2 + float(r.uniform(-30, 30)), 0)


def weld_t(m):
    """puts a corner of one face that lies on another face's edge into that edge, so the shell has no T-joints and closes"""
    from scipy.spatial import cKDTree
    V = np.vstack(m.P); K = np.unique(np.round(V, 3), axis=0); pr = cKDTree(K).query_pairs(.02, output_type='ndarray')
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    _, lab = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), shape=(len(K), len(K))), directed=False); first = np.full(lab.max() + 1, -1); first[lab[::-1]] = np.arange(len(K))[::-1]; to = first[lab]
    t = cKDTree(K); m.P = [K[to[t.query(p)[1]]] for p in m.P]; K = K[np.unique(to)]
    for i, p in enumerate(m.P):
        q, t = [], []
        for k in range(len(p)):
            a, b = p[k], p[(k + 1) % len(p)]; ta, tb = m.UV[i][k], m.UV[i][(k + 1) % len(p)]; q.append(a); t.append(ta); d = b - a; L2 = d @ d
            if L2 < 1e-9: continue
            f = (K - a) @ d / L2; e = np.linalg.norm(K - a - f[:, None] * d, axis=1); ok = (e < .02) & (f * math.sqrt(L2) > .019) & ((1 - f) * math.sqrt(L2) > .019)
            for x, y in sorted((f[j], j) for j in np.flatnonzero(ok)): q.append(K[y]); t.append(ta + (tb - ta) * x)
        m.P[i] = np.array(q); m.UV[i] = np.array(t)
    return m


def deform(H, L, W, eave, R, r, amt):
    """an old house: leans a little, the floors hang, the ridge sags. Linear in z on each wall, so frames stay on their plaster"""
    lx, ly = (r.uniform(-1, 1, 2) * .006 * amt); sg = 2.1 * amt; ph = r.uniform(-.3, .3, 2)
    def fn(V):
        V = V.copy(); x, y, z = V[:, 0] / (L / 2), V[:, 1] / (W / 2), V[:, 2]; k = np.clip((z - 100) / 200, 0, 1); hang = np.clip(1 - (x - ph[0]) ** 2, 0, 1) + np.clip(1 - (y - ph[1]) ** 2, 0, 1)
        dz = -sg * k * hang * .7
        if R is not None and R.sag:
            u = ((V[:, 0] if R.axis == 'x' else V[:, 1]) - (R.u0 + R.u1) / 2) / (R.L / 2); dz -= R.sag * amt * np.clip((z - eave) / R.ridge, 0, 1.3) * np.clip(1 - u ** 2, 0, 1)
        V[:, 2] += dz; g = np.maximum(z - 20, 0); V[:, 0] += lx * g; V[:, 1] += ly * g
        return V
    return fn


def make_hulls(H, R, L, W, z, top, eave):
    """the shell is a solid world mesh and does the colliding. Hulls: a ramp over a flight of steps, so that nobody catches on the stairs, and a box behind the
    pane of a shop and of the lit room, so that nobody crouches among the goods"""
    h = []
    for kind, fr, a, b, lo, n in H['c_hulls']:
        if kind != 'steps': h.append(dict(kind=kind, pts=[list(map(float, fr(s, zz, d))) for s in (a, b) for zz in (lo - 1, n[0]) for d in n[1:]])); continue
        if n < 1: continue
        d = 12 + 14.0 * (n - 1); h.append(dict(kind='steps_ramp', pts=[list(map(float, fr(*q))) for q in [(a - 6, 0, -8), (b + 6, 0, -8), (a - 6, lo, -8), (b + 6, lo, -8), (a - 6, lo, 12), (b + 6, lo, 12), (a - 9, 0, d + 12), (b + 9, 0, d + 12)]]))
    return h
