"""Turns a layout JSON (tools/layout_schema.md) into house() calls: local doors, free ground in front of each wall, the front, and a mix of types in which near
neighbours differ. python town.py [layout.json] prints the list. AI-generated (Claude) for skink52."""
import os, sys, json, math
import numpy as np
from assemble import house, key_rng, FACADES, wall_tint, ROOFS, PAINTS, PAINTS_EAST

HERE = os.path.dirname(os.path.abspath(__file__)); LAYOUT = os.path.join(HERE, '..', '..', 'data', 'layout_blockout.json')
HEROES = {'church', 'church_tower', 'D_roundhouse', 'gate_w', 'gate_e', 'B_mill'}         # own models: the kit only gives them a plain body
MIX = {'west': dict(timber=.50, render=.28, slate=.12, brick=.06, sixties=.04), 'east': dict(timber=.30, east=.36, slate=.16, brick=.10, sixties=.08)}
SHED = {'west': dict(brick=.45, render=.55), 'east': dict(brick=.4, east=.6)}; FLAT = {'west': dict(sixties=.8, brick=.2), 'east': dict(east=.75, sixties=.25)}
# what a house is for, from words in its note -> the facades it may have (West, East) and its shop sign
KIND = [(('market house', 'cooper', 'inn', 'saddler', 'baker', 'smithy', 'tanner'), ('timber', 'slate'), ('timber', 'slate')), (('bailiff', 'parish hall', 'sexton', 'pharmacy', 'customs', 'grocer'), ('render', 'timber'), ('east', 'slate')),
        (('transformer', 'dairy', 'pump', 'goods', 'printing', 'bank'), ('brick', 'render'), ('brick', 'east')), (('garage', 'flats', 'kindergarten', 'school', 'machine'), ('sixties',), ('sixties', 'east'))]
SIGN = [('grocer', 4), ('baker', 1), ('saddler', 5), ('printing', 3)]; NO_SHOP = ('bank', 'inn', 'parish hall', 'sexton', 'transformer', 'garage', 'stables')
LIT = {'S2a', 'S2c', 'NE2', 'W2', 'S3b', 'O3b', 'N3', 'NW2'}          # closed houses with the warm room, if their front is wide enough


def lab(c):
    c = np.asarray(c, float); c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); X = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]) @ c / np.array([.9505, 1, 1.089]); f = np.where(X > .008856, np.cbrt(X), 7.787 * X + 16 / 116); return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


BASE = {'brick': (.55, .30, .21), 'slate': (.36, .36, .37)}


def look(f, tint, side):
    """the wall colour you see from the street"""
    t = wall_tint(f, tint, side); return lab(np.array(BASE.get(f, (.92, .91, .88))) * (t if f != 'slate' else 1))


def choose(at, near, side, allowed, seed_key, weights=None, roof_flat=False, sign=None, old=True):
    """facade, tint, roof tone, paint, sign and seed of one house, as unlike its neighbours as the types allow. near: dicts of houses already chosen"""
    r = key_rng(*seed_key); best = None; w = weights or {}; tot = sum(w.values()) or 1; D = [(math.hypot(q['at'][0] - at[0], q['at'][1] - at[1]), q) for q in near]; same = [q for _, q in D if q['side'] == side and not q.get('ruined')]          # ruins cannot be timber: the houses that stand make up for it
    for f in allowed:
        for t in range(5):
            for rf in range(4):
                p = 0.0; L = look(f, t, side)
                for d, q in D:
                    if d < 320: p += 1.0 * (q['facade'] == f)
                    p += (4.0 if d < 900 else 1.6) * (q['facade'] == f and q['tint'] == t)
                    if d < 420: p += 2.0 * (np.linalg.norm(q['look'] - L) < 10) + 1.0 * (q['roof'] == rf and q['side'] == side)
                if w: p += 5.0 * max(0.0, (sum(q['facade'] == f for q in same) + 1) / (len(same) + 1) - 1.25 * w.get(f, .02) / tot)          # keep the mix of the quarter
                if f == 'render' and t == 0: p += 1.5 * (sum(q['facade'] == 'render' and q['tint'] == 0 for q in same) >= 2)
                p += float(r.uniform(0, .9))
                if best is None or p < best[0]: best = (p, f, t, rf)
    _, f, t, rf = best; pool = PAINTS_EAST if side == 'east' else PAINTS; taken = {q['paint'] for d, q in D if d < 420}; ps = [i for i in range(5) if i not in taken] or list(range(5)); pi = ps[int(r.randint(len(ps)))]
    if sign is None: used = {q['sign'] for d, q in D if d < 3000}; S = [x for x in ([1, 2, 3] if side == 'west' else [4, 5, 2]) if x not in used] or [x for x in (1, 5, 4, 2) if x not in used]; sign = S[int(r.randint(len(S)))] if S else -1
    return dict(at=at, side=side, facade=f, tint=t, roof=rf, paint=pi, sign=sign, look=look(f, t, side), seed=int(r.randint(1, 99999)))


def cross2(a, b): return a[0] * b[1] - a[1] * b[0]


def side_of(at, L):
    """West lies south-west of the border line of the layout"""
    line = (L.get('border') or {}).get('line')
    if not line: return 'west' if at[0] <= 60 else 'east'
    p = np.array(at, float); best = None
    for a, b in zip(line[:-1], line[1:]):
        a, b = np.array(a, float), np.array(b, float); e = b - a; t = np.clip((p - a) @ e / (e @ e), 0, 1); d = np.linalg.norm(p - a - e * t)
        if best is None or d < best[0] - 1e-6: best = (d, e[0] * (p - a)[1] - e[1] * (p - a)[0])
    return 'west' if best[1] < 0 else 'east'


def state_args(b, L, at, C, loc, i):
    """state of a building. damage: 0..1, or {'holes': [[x, y, radius]], 'scorch': 'north side'}; ruin: a kind, or the layout's own walls and rubble; holes and walls in world units"""
    st, dm, ru = b.get('state', 'whole'), b.get('damage', 0), b.get('ruin'); out = dict(state=st); nrm = [(q - p)[::-1] * (1, -1) / np.linalg.norm(q - p) for p, q in zip(C, np.roll(C, -1, 0))]; war = L.get('war') or {}; d = math.radians(float(war.get('direction', 270)) + 180); wind = np.array([math.cos(d), math.sin(d)])
    if isinstance(dm, dict): out.update(damage=.45 if dm.get('holes') else .25, holes=[(*loc(x, y), float(rad)) for x, y, rad in dm.get('holes', [])] if i == 0 else []); burnt = bool(dm.get('scorch'))
    else: out['damage'] = float(dm or 0); burnt = False
    if burnt or st == 'ruin': out['scorch'] = tuple(k for k in range(4) if nrm[k] @ wind > .6)          # the walls that face where the fire came from
    if isinstance(ru, dict): out['ruin_plan'] = dict(walls=[(loc(*w['line'][k]), loc(*w['line'][k + 1]), float(w['h']), 'fallen' in (w.get('note') or '')) for w in ru.get('walls', []) for k in range(len(w['line']) - 1)], rubble=[([loc(*p) for p in q['poly']], float(q['h'])) for q in ru.get('rubble', [])]); out['chimney'] = True if 'chimney' in (b.get('note') or '') else None
    elif ru: out['ruin_kind'] = ru
    return out


def rects(b):
    """[(centre, size, yaw)] of a footprint: one rectangle, or the pieces of a rectilinear polygon"""
    if 'box' in b: x0, y0, x1, y1 = b['box']; return [(((x0 + x1) / 2, (y0 + y1) / 2), (x1 - x0, y1 - y0), 0.0)]
    if 'at' in b: return [(tuple(b['at']), tuple(b['size']), float(b.get('yaw', 0)))]
    P = np.array(b['poly'], float); e = P[1] - P[0]; a = math.atan2(e[1], e[0]); R = np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]]); Q = P @ R.T; xs, ys = np.unique(Q[:, 0].round(1)), np.unique(Q[:, 1].round(1)); out = []
    if len(P) == 6 and len(xs) == 3 and len(ys) == 3:
        ins = lambda x, y: sum(((q[1] > y) != (p[1] > y)) and x < (p[0] - q[0]) * (y - q[1]) / (p[1] - q[1]) + q[0] for p, q in zip(Q, np.roll(Q, -1, 0))) % 2 == 1
        for j in range(2):
            k = [i for i in range(2) if ins((xs[i] + xs[i + 1]) / 2, (ys[j] + ys[j + 1]) / 2)]
            if k: x0, x1 = xs[k[0]], xs[k[-1] + 1]; c = np.array([(x0 + x1) / 2, (ys[j] + ys[j + 1]) / 2]) @ R; out.append((tuple(c), (x1 - x0, ys[j + 1] - ys[j]), math.degrees(a)))
        return out
    lo, hi = Q.min(0), Q.max(0); return [(tuple((lo + hi) / 2 @ R), tuple(hi - lo), math.degrees(a))]


def corners(at, size, yaw):
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a); return np.array([(at[0] + x * c - y * s, at[1] + x * s + y * c) for x, y in [(-size[0] / 2, -size[1] / 2), (size[0] / 2, -size[1] / 2), (size[0] / 2, size[1] / 2), (-size[0] / 2, size[1] / 2)]])


def ray(o, d, segs):
    a, e = segs[:, 0], segs[:, 1] - segs[:, 0]; den = d[0] * e[:, 1] - d[1] * e[:, 0]; w = a - o
    with np.errstate(all='ignore'): t = (w[:, 0] * e[:, 1] - w[:, 1] * e[:, 0]) / den; u = (w[:, 0] * d[1] - w[:, 1] * d[0]) / den
    ok = (np.abs(den) > 1e-9) & (t > -4) & (u >= 0) & (u <= 1); return max(0.0, float(t[ok].min())) if ok.any() else 2000.0


def plan(L, seed=1):
    """-> [dict(id, at, yaw, args)] for every building of the layout that the kit covers"""
    B = []
    for b in L['buildings']:
        for i, (at, size, yaw) in enumerate(rects(b)): B.append((b, i, at, size, yaw, corners(at, size, yaw)))
    out = []; done = []; roads = [np.array(r['line'], float) for r in L.get('roads', []) if r.get('surface') not in ('rail', 'path')]
    def road_at(m, nn):
        """does this wall look onto a street close by?"""
        for ln in roads:
            a, e = ln[:-1], np.diff(ln, axis=0); dist = lambda p: float(np.min(np.linalg.norm(p - a - e * np.clip(((p - a) * e).sum(1) / np.maximum((e * e).sum(1), 1e-9), 0, 1)[:, None], axis=1))); d = dist(m)
            if d < 230 and dist(m + nn * 60) < d - 42: return True
        return False
    for n, (b, i, at, size, yaw, C) in enumerate(B):
        segs = np.array([[q[5][k], q[5][(k + 1) % 4]] for m, q in enumerate(B) if m != n for k in range(4)]); free = []; far = []; blocked = {}; score = []; street = []
        for k in range(4):
            p, q = C[k], C[(k + 1) % 4]; W_ = np.linalg.norm(q - p); d = (q - p) / W_; nn = np.array([d[1], -d[0]]); t = [ray(p + (q - p) * f + nn * .5, nn, segs) for f in (.03, .25, .5, .75, .97)]; free.append(min(t) if min(t) > 12 or sorted(t)[2] < 12 else 14.0); far.append(sorted(t)[2])
            hit = [s_ for s_ in np.arange(8, W_, 16) if ray(p + d * s_ + nn * .5, nn, segs) < 45]; blocked[k] = [(s_ - 10, s_ + 10) for s_ in hit] if free[-1] >= 12 else []
            m = (p + q) / 2; to = -m / (np.linalg.norm(m) + 1e-6); market = np.linalg.norm(m) < 800 and nn @ to > .7; rd = road_at(m, nn); street.append((rd or market) and far[-1] >= 100); score.append(min(far[-1], 300) / 300 + rd + 2 * market - (9 if far[-1] < 100 else 0) + .2 * float(nn @ to))
        a = math.radians(yaw); c, s = math.cos(a), math.sin(a); loc = lambda x, y: ((x - at[0]) * c + (y - at[1]) * s, -(x - at[0]) * s + (y - at[1]) * c); doors = [(*loc(x, y), w, h) for x, y, w, h in (b.get('doors') or []) if i == 0]
        front = int(b.get('front', int(np.argmax(score)))); fronts = [k for k in range(4) if k != front and street[k] and free[k] >= 100]; side = b.get('side') or side_of(at, L); ruined = b.get('state') == 'ruin'; h = float(b.get('h_before') or b.get('h', 260)) if ruined else float(b.get('h', 260)); roof = b.get('roof', 'gable'); roof = 'flat' if roof == 'none' else roof; old = math.hypot(*at) < 1750 and h >= 250; note = (b.get('note') or '').lower(); ent = bool(b.get('enter')); market = old and math.hypot(*at) < 800
        flats = any(w in note for w in ('flats', 'garage')); W = FLAT[side] if roof == 'flat' and not (ruined and not flats and b.get('h_before')) else SHED[side] if h < 235 or not old and not ruined else MIX[side]; al = [b['facade']] if b.get('facade') else list(W)
        if not b.get('facade') and old and roof != 'flat':
            for words, we, ea in KIND:
                if any(w in note for w in words): al = list(we if side == 'west' else ea); break
        if ruined and not b.get('facade'): W = {k: v for k, v in W.items() if k != 'timber'}; al = [f for f in al if f != 'timber'] or ['render', 'brick']; al = al + ['render'] if al == ['slate'] else al          # what burnt down to walls this high was built of stone
        if old and math.hypot(*at) < 1300 and roof != 'flat' and not b.get('facade') and 'sixties' in al and len(al) > 1: al = [f for f in al if f != 'sixties']          # no concrete with a pitched roof on the ring
        if market and roof != 'flat' and len(al) > 1: al = [f for f in al if f != 'sixties'] or al
        if b['id'] in HEROES and not b.get('facade'): al = ['render' if side == 'west' or 'church' in b['id'] else 'east']
        sg = next((v for w, v in SIGN if w in note), None); q = choose(at, done, side, al, (seed, 'type', b['id'], i), W, sign=sg); q['ruined'] = ruined; done.append(q)
        shop = (market or (old and street[front] and key_rng(seed, 'shop', b['id']).rand() < .35)) and not ent and q['sign'] >= 0 and not any(w in note for w in NO_SHOP); q['sign'] = q['sign'] if shop else -1
        if b['id'] == 'S2a' and not b.get('facade') and size[0] == 230 and size[1] == 330 and front == 2: q.update(facade='timber', tint=0, roof=0, sign=0, look=look('timber', 0, side)); hero = dict(seed=16, dormers=[(1, -72), (1, 58)], chimneys=[(28, 14)], red=False, figure='cx', carve=True, floors='even', mix=False, plinth=14.0, kept=True, shop_plain=False, shop_w=100.0, stack=1, door_cell='door1')          # the finished market house
        else: hero = {}
        args = dict(footprint=tuple(map(float, size)), eave=h, roof=roof, seed=q['seed'], side=side, doors=doors, enterable=ent, ridge=b.get('ridge'), facade=q['facade'], tint=q['tint'], front=front, fronts=tuple(fronts), free=tuple(free), blocked=blocked, shop_front=shop, lit=b['id'] in LIT and not ent,
                    roof_tint=ROOFS[side][q['roof']], paint=(PAINTS_EAST if side == 'east' else PAINTS)[q['paint']], sign=max(q['sign'], 0), **state_args(b, L, at, C, loc, i)); args.update(hero)
        gw = b.get('windows', 'auto')
        if ent and isinstance(gw, list) and i == 0:
            R_ = []
            for x, y, w in gw:
                P = np.array([x, y], float); k = min(range(4), key=lambda k: abs(cross2(C[(k + 1) % 4] - C[k], P - C[k])) / np.linalg.norm(C[(k + 1) % 4] - C[k])); d = (C[(k + 1) % 4] - C[k]); R_.append((k, float((P - C[k]) @ d / np.linalg.norm(d)), float(w)))
            args['ground_windows'] = R_
        if ent:
            ins = b.get('inside') or {}; st = ins.get('stair'); up = bool(b.get('upper')) and st is not None; tall = max([d[3] for d in doors] + [0]); args.update(upper=up, first_floor=float(ins.get('first_floor', 144)) if up else max(144.0, float(b.get('ceil') or 0), tall + 14.0))
            if up: q_ = corners(st['at'], st['size'], st.get('yaw', 0)) - np.array(at); q_ = np.stack([q_[:, 0] * c + q_[:, 1] * s, -q_[:, 0] * s + q_[:, 1] * c], 1); args['stair'] = [float(v) for v in (*q_.min(0), *q_.max(0))]
        if h < 200: args.update(dormers=[], chimneys=[] if h < 165 else None)
        out.append(dict(id=b['id'] + ('' if i == 0 else '_%d' % i), hero=b['id'] in HEROES, at=at, yaw=yaw, z=float(b.get('z', 0) or 0), inside=b.get('inside'), upper=bool(b.get('upper')), args=args))
    return out


if __name__ == '__main__':
    L = json.load(open(sys.argv[1] if len(sys.argv) > 1 else LAYOUT)); P = plan(L)
    for p in P: a = p['args']; print('%-16s %-7s tint %d %-5s %-5s front %d free %s %s' % (p['id'], a['facade'], a['tint'], a['side'], a['roof'], a['front'], [round(q) for q in a['free']], 'HERO' if p['hero'] else ''))
