"""The close-up trench kit in the map (23 Dec 2026), as one guarded delta patch (chain stage 8t_kit, after 8l_look, before 9_user, so that skink52 can move or delete the pieces in Hammer and the capture finds them).
usage: python tools/patch_kit.py --in V --out V [--targets T] [--report R]
  The plan is kit_plan.py: small groups that tell something (a rum issue, a bombing post, a brew-up at the mine's foot), British kit on the British side, German on the German. Vis group tw_kit, all solid 0: nobody can catch
  on a piece and the nav mesh needs no change. Ways to set a piece down (every height and wall is read from the drawn triangles, mud banks and boards included):
    on     on the top of a named prop that is there already (crate, bench), du / dv in that prop's own frame. If the prop is gone or was moved more than 40 u, the piece is left out and listed
    foot   on the floor, its back (+y) against the wall that a ray in direction (dx, dy) finds
    hang   on the wall at a height over the floor (boards, cable hooks), against the nearest thing in its whole width: a board is nailed to the posts
    floor  just there, laid on the ground
    post   a board on its own posts, upright, the posts driven in
  The period telephones take the place of the ten generated ext/field_telephone, the two briefing tables under the banner become map tables, the room's eight helmets are set on their benches. The shell pile in a German pit (British
  18-pounder rounds since the rebuild) becomes a pile of Minenwerfer bombs. The life-size helmets are lower than the first ones: a generated one of which less than half looks out of the mud comes up until half does.
  Six small warm lamps without shadow at lanterns and braziers that had none.
Rules, measured on every piece before it is written (tools/check_kit.py measures them again on the final map): 40 u from a deploy post, out of the strip a man set down beside it needs (post +-170 u along y),
30 u from a ladder's foot, 48 from a crew seat, 40 from a dressing post, 40 from a spawn, 22 beside the crews' walks, in no other prop. A piece on a prop that stands there already takes no more floor than that prop.
Never touches what is skink52's (look_lib.Owner), nor one of those existing things that a recorded edit of his moves or removes: 9_user must find it where it was. Such ones are listed in the report. AI-generated (Claude) for skink52."""
import collections, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L      # noqa: E402
from kit_plan import GROUPS, LAMPS, PHONES, RZ, TW, VG      # noqa: E402
OLD_PHONE = TW('ext/field_telephone'); PLOT = TW('plotting_table'); PILE, BOMBS = TW('shell_pile'), TW('ammo_minenwerfer'); MAPT = TW('tk_map_table'); LAMP = TW('tl_lantern'); WARM = '255 184 110'
SOFT = ('/duckboard', '/revet_', '/firestep/', '/shelter/', '/tunnel_set/', 'weed', 'grass')      # walls, floors and what a piece may touch
DEEP = {'tl_bagpile': 9.0, 'tk_map_table': 5.5, 'stretcher': 6.0, 'ext/stretcher_ext': 6.0}      # how far below its box's top a thing's surface may lie: the canvas sags between a stretcher's poles
HELMETS = {}      # model -> underside of the first version, by which the generators seated them
corners = lambda b: [b['c'] + b['ax'] * i * b['h'][0] + b['ay'] * j * b['h'][1] for i, j in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


class Soup:
    """the drawn triangles (map meshes without tool materials, our props' first LOD): heights at a point, first hit of a level ray"""
    def __init__(s, m, P):
        T = []
        for n, _ in m.walk():
            if m.type(n) != b'CMapMesh': continue
            q = L.mesh_tris(m, n)
            if q: k = np.array(['tools/' not in x for x in q[1]]); T.append(q[0][k])
        s.T = np.concatenate(T); s.lo = s.T.min(1); s.hi = s.T.max(1); s.P = P; s.c = {}
    def cut(s, x, y, r=40.0):
        """triangles whose box touches the square of half width r round the 32-u cell of (x, y); only the last few cells are kept (all of them took 2 GB)"""
        k = (round(x / 32), round(y / 32), r)
        if k not in s.c:
            x, y = k[0] * 32.0, k[1] * 32.0; near = lambda lo, hi: (hi[:, 0] > x - r) & (lo[:, 0] < x + r) & (hi[:, 1] > y - r) & (lo[:, 1] < y + r); A = [s.T[near(s.lo, s.hi)]]
            for p in s.P:
                if abs(p['o'][0] - x) < r + 110 and abs(p['o'][1] - y) < r + 110:
                    t = L.placed(p)
                    if t is not None: A.append(t[near(t.min(1), t.max(1))])
            A = np.concatenate(A).astype('f8')
            while len(s.c) > 5: s.c.pop(next(iter(s.c)))
            s.c[k] = (A, A.min(1), A.max(1))
        return s.c[k]
    def zs(s, x, y):
        A, lo, hi = s.cut(x, y); t = A[(lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y)]
        if not len(t): return np.zeros(0)
        a, b, c = t[:, 0], t[:, 1], t[:, 2]; D = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); ok = np.abs(D) > 1e-7; D = np.where(ok, D, 1)
        u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / D; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / D; w = 1 - u - v
        return (u * a[:, 2] + v * b[:, 2] + w * c[:, 2])[ok & (u > -1e-4) & (v > -1e-4) & (w > -1e-4)]
    def top(s, x, y, under):
        z = s.zs(x, y); z = z[z <= under]; return float(z.max()) if len(z) else -1e9
    def floor(s, x, y, under):
        """top() without the slots between two boards"""
        return max(s.top(x + i, y + j, under) for i, j in ((0, 0), (1.3, 0), (-1.3, 0), (0, 1.3), (0, -1.3)))
    def ray(s, o, d, far=110.0):
        """distance to the first triangle along a level direction, None = nothing within far"""
        A, lo, hi = s.cut(o[0], o[1], 130.0); t = A[(lo[:, 2] <= o[2]) & (hi[:, 2] >= o[2])]
        if not len(t): return None
        d = np.array([d[0], d[1], 0.0]); e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]; h = np.cross(d, e2); a = (e1 * h).sum(1); ok = np.abs(a) > 1e-9; f = 1 / np.where(ok, a, 1); q = np.array(o) - t[:, 0]; u = f * (q * h).sum(1); k = np.cross(q, e1); v = f * (k @ d)
        r = f * (e2 * k).sum(1); r = r[ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (r > 0.05)]; return float(r.min()) if len(r) and r.min() < far else None


class Eyes:
    """does a man see the piece? Free line from its top to an eye over a duckboard, a post or a crew seat (62 u up), or to a lamp in the galleries: there are closed pockets between the revetment and the earth behind it"""
    def __init__(s, S, points, P, far=230.0):
        s.S, s.far = S, far; s.at = [[*p['o'][:2], p['o'][2] + 62] for p in P if '/duckboard' in p['model']] + [[*o[:2], o[2] + 60] for c, n, o in points if n.startswith(('trench_ct_', 'trench_t_', 'heal_', 'mortarcrew_'))] + [[o[0] + i, o[1] + j, o[2] + 60] for c, n, o in points if n.startswith('mortarpit_') for i, j in ((70, 0), (-70, 0), (0, 70), (0, -70))] + [[*p['o'][:2], p['o'][2] + 11] for p in P if p['model'] == LAMP] + [o for c, n, o in points if c.startswith('light_')]
    def free(s, a, b):
        a, b = np.array(a, float), np.array(b, float); lo, hi = np.minimum(a, b), np.maximum(a, b); A = [s.S.T[((s.S.hi > lo) & (s.S.lo < hi)).all(1)].astype('f8')]
        for p in s.S.P:
            if abs(p['o'][0] - (a[0] + b[0]) / 2) < s.far + 60 and abs(p['o'][1] - (a[1] + b[1]) / 2) < s.far + 60:
                t = L.placed(p)
                if t is not None: A.append(t[((t.max(1) > lo) & (t.min(1) < hi)).all(1)])
        t = np.concatenate(A)
        if not len(t): return True
        d = b - a; e1, e2 = t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]; h = np.cross(d, e2); k = (e1 * h).sum(1); ok = np.abs(k) > 1e-9; f = 1 / np.where(ok, k, 1); q = a - t[:, 0]; u = f * (q * h).sum(1); w = np.cross(q, e1); v = f * (w @ d); r = f * (e2 * w).sum(1); return not (ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (r > .02) & (r < .98)).any()
    def seen(s, q):
        """distance to the nearest eye that sees it, or None"""
        o = np.array(q['o'], float) + L.rot(q['a']) @ np.array([1.5 if L.BOUNDS[q['model']][0][0] == 0 else 0, 0, L.BOUNDS[q['model']][1][2] + .7]); E = sorted((math.dist(o, e), e) for e in s.at if math.dist(o, e) < s.far)
        return next((d for d, e in E[:14] if s.free(o, e)), None)


def kit_bounds():
    """the staged models' own boxes (prop_bounds.json has the first version's for the rebuilt ones, and the generators' places hang on those: it stays as it is)"""
    for n in ('helmet_brodie', 'helmet_stahl'): HELMETS.setdefault(TW(n), L.BOUNDS[TW(n)][0][2])
    for n in sorted({g[1] for g in GROUPS} | {'tk_phone_gb', 'tk_phone_de', 'tk_map_table', 'helmet_brodie', 'helmet_stahl', 'tl_tins', 'tl_lantern'}):
        t = L.tris_of(TW(n))
        if t is None: sys.exit('patch_kit: %s is not staged (tools/build_step32.py): nothing written' % n)
        v = t.reshape(-1, 3); L.BOUNDS[TW(n)] = [v.min(0).round(2).tolist(), v.max(0).round(2).tolist()]


class Rules:
    """where nothing may lie"""
    def __init__(s, points, P):
        """points: [(class, name, origin)] of the map's entities; P: props"""
        at = lambda pre: [o for c, n, o in points if n.startswith(pre)]
        s.posts = at('trench_ct_') + at('trench_t_'); s.seats = at('mortarcrew_'); s.heal = at('heal_'); s.pits = at('mortarpit_'); s.lad = [p['o'] for p in P if '/ladder/' in p['model']]; s.spawn = [o for c, n, o in points if c.startswith('info_player_')]
        s.walks = [(a, b) for i, a in enumerate(s.seats) for b in s.seats[:i] + s.pits if math.dist(a, b) < 260]; n = (len(s.posts), len(s.seats), len(s.heal), len(s.spawn))
        if n != (16, 8, 4, 64): sys.exit('kit rules: TARGET MISMATCH: %d deploy posts, %d crew seats, %d dressing posts, %d spawns (want 16, 8, 4, 64)' % n)
    @staticmethod
    def gap(c, o):
        """distance of the point o from the box with the corners c, seen from above"""
        return L.poly_gap(np.array(c), np.array([[o[0] - .01, o[1] - .01], [o[0] + .01, o[1] - .01], [o[0], o[1] + .01]]))
    def bad(s, c, z, onprop=False, hung=False):
        near = lambda o: abs(o[2] - z) < 130; c = np.array(c); lo, hi = c.min(0), c.max(0)
        if hung: return ['ladder' for o in s.lad if near(o) and s.gap(c, o) < 30]
        out = ['%s %.0f' % (t, s.gap(c, o)) for t, S, r in (('post', s.posts, 40), ('ladder', s.lad, 30), ('seat', s.seats, 48 if not onprop else 24), ('dressing post', s.heal, 40 if not onprop else 30), ('spawn', s.spawn, 40)) for o in S if near(o) and s.gap(c, o) < r]
        if onprop: return out
        out += ['free spot of a post' for o in s.posts if near(o) and lo[0] < o[0] + 16 and hi[0] > o[0] - 16 and lo[1] < o[1] + 186 and hi[1] > o[1] - 186]
        for a, b in s.walks:
            if not near(a): continue
            u = np.subtract(b[:2], a[:2]); u = u / np.linalg.norm(u); n = np.array([-u[1], u[0]]) * 22; a2, b2 = np.array(a[:2]), np.array(b[:2])
            if L.poly_gap(c, np.array([a2 - n, a2 + n, b2 + n, b2 - n])) <= 0: out.append('crew walk')
        return out


def points_of(m): return [(m.cls(e), m.P(e, 'targetname', '') or '', [float(v) for v in m.origin(e)]) for e in m.entities() if (m.cls(e) or '').startswith(('info_', 'light_'))]


def his_edits():
    """[(model file, position)] of every prop that a recorded edit of skink52 changes or removes (tools/patch_guns.py has the same)"""
    b = lambda x: (x or '').replace('\\', '/').split('/')[-1]
    return [(b(e['match'].get('model')), e['match']['at']) for c in (json.load(open(L.EDITS, encoding='utf-8'))['captures'] if os.path.isfile(L.EDITS) else []) for e in c['edits'] if e['op'] in ('edit', 'remove') and e['match'].get('at')]


class Old:
    """the things that are in the map already and change with the kit. rows: the props as the map has them; P: the same as they will stand after 9_user (L.user_rows)"""
    def __init__(s, K, rows, P, own, H=()): s.K, s.rows, s.own, s.H = K, rows, own, H; s.now = {p['e']: p for p in P if p['e'] is not None}; s.left = []
    def his(s, p, o=None):
        """moved, changed or removed by skink52? An edit that fits the place the thing is about to get better than the one it has was made in a map that has the kit: then the thing must go there first"""
        q = s.now.get(p['e']); n = p['model'].split('/')[-1]
        if q is None or s.own.users(p['model'], p['vg'], p['o']) or any(b == n and math.dist(at, p['o']) < 2.5 and not (o is not None and math.dist(at, o) < math.dist(at, p['o'])) for b, at in s.H): s.left.append('%s at %s: skink52 has changed or removed it, left as it is' % (n, [round(v) for v in p['o']])); return True
    def put(s, p, why, o=None, a=None, model=None):
        if s.his(p, o if model is None else None): return
        q = s.now[p['e']]
        if model: s.K.key(p['e'], 'model', model, why); s.K.assets.add(model); q['model'] = model
        if o is not None or a is not None: s.K.place(p['e'], o, a, why); q.update(o=list(o or q['o']), a=list(a or q['a']))


def swaps(T):
    """period telephones and map tables for the generated ones, the room's lanterns and helmets set down. Counts what is there, skink52's included"""
    cnt = collections.Counter(); bench = [q for q in T.now.values() if q['model'] == TW('tl_bench')]
    for p in T.rows:
        if p['model'] not in (OLD_PHONE, PLOT, LAMP, *HELMETS) or p['vg'] in ('tw_user', ''): continue
        room = p['o'][2] < -2400; brit = (p['o'][0] > 0) != room; front = room and p['o'][1] > 300
        if p['model'] == OLD_PHONE:
            n = TW('tk_phone_gb' if brit else 'tk_phone_de'); lo = L.BOUNDS[n][0][2]; key = (round(p['o'][0]), round(p['o'][1]))
            if key in PHONES: x, y, z, yaw = PHONES[key]; T.put(p, 'period telephone', [x, y, (p['o'][2] if z is None else z) - lo], [0.0, float(yaw), 0.0], n); cnt['telephones'] += 1
        elif p['model'] == PLOT and front: T.put(p, 'map table', [p['o'][0], p['o'][1], RZ], None, MAPT); cnt['map tables'] += 1
        elif p['model'] == LAMP and front and p['vg'] == 'tw_room' and p['o'][2] < -2850: T.put(p, 'on the map table, between its mug and its book', [p['o'][0], 329.5, RZ + 30.7]); cnt['lanterns set down'] += 1
        elif p['model'] in HELMETS and p['vg'] == 'tw_room':         # they lay past the end of their benches (12 u beside one of them), the German ones 3 u deep in the board
            b = min(bench, key=lambda q: math.dist(q['o'], p['o'])); T.put(p, 'on the bench', [b['o'][0], b['o'][1] + 20.0, b['o'][2] + L.BOUNDS[b['model']][1][2] - L.BOUNDS[p['model']][0][2]]); cnt['helmets'] += 1
    want = {'telephones': 10, 'map tables': 2, 'lanterns set down': 2, 'helmets': 8}
    if dict(cnt) != want: sys.exit('patch_kit: TARGET MISMATCH, nothing written: %s (want %s)' % (dict(cnt), want))
    return cnt


def shows(S, P, p):
    """(how far the piece looks out of what is round it, gap under the lowest quarter of its foot)"""
    keep = S.P; S.P = [q for q in P if q is not p]; S.c.clear(); t = L.placed(p).reshape(-1, 3); foot = (t - p['o']) @ L.rot(p['a']); foot = foot[:, 2] < foot[:, 2].min() + .7; h = []
    for v, n in ((t, 160), (t[foot], 40)): v = np.unique(v.round(1), axis=0); v = v[np.linspace(0, len(v) - 1, min(n, len(v))).astype(int)]; h.append(np.array([z - S.floor(x, y, z + 14) for x, y, z in v]))
    S.P = keep; S.c.clear(); return float(max(h[0].max(), h[1].max())), float(np.percentile(h[1], 25))


def dig_out(T, S, P):
    """the generated helmets outside the room: down (or up) by the difference of the two models' undersides, then up until half of the shell shows, but never so far that it stands clear of the ground"""
    out = []
    for p in T.rows:
        if p['model'] not in HELMETS or p['vg'] in ('tw_room', 'tw_user', ''): continue
        q = T.now.get(p['e']); o = np.array(p['o'], float); dz = HELMETS[p['model']] - L.BOUNDS[p['model']][0][2]
        if q is None or T.his(p, o + L.rot(p['a']) @ np.array([0, 0, dz * p['s'][2]])): continue
        if abs(dz) > .1: o = o + L.rot(p['a']) @ np.array([0, 0, dz * p['s'][2]])
        q['o'] = o.tolist(); see, gap = shows(S, P, q); up = max(0.0, min(.5 * (L.BOUNDS[p['model']][1][2] - L.BOUNDS[p['model']][0][2]) * p['s'][2] - see, .8 - gap)); o[2] += up if up > .3 else 0; q['o'] = o.tolist()
        if math.dist(o, p['o']) > .05: T.K.place(p['e'], q['o'], None, 'the life-size helmet, half out of the mud')
        out.append(dict(model=p['model'].split('/')[-1][:-5], at=[round(v, 1) for v in q['o']], shown=round(see, 1), raised=round(float(up if up > .3 else 0), 1), gap=round(gap + (up if up > .3 else 0), 1)))
    return out


def german_pile(T, S):
    """the generated pile of British 18-pounder rounds in a German mortar pit becomes the Minenwerfer's own ammunition (tools/patch_guns.py brings the model)"""
    c = [p for p in T.rows if p['model'] == PILE and p['vg'] not in ('tw_user', '') and p['o'][0] < -1450]
    if len(c) != 1: sys.exit('patch_kit: TARGET MISMATCH, nothing written: %d shell piles behind the German front trench (want 1)' % len(c))
    if T.his(c[0]): return
    if L.tris_of(BOMBS) is None: sys.exit('patch_kit: %s is not staged (deploy list 31 of the mortar stage): nothing written' % BOMBS)
    p = c[0]; q = T.now[p['e']]; v = L.tris_of(BOMBS).reshape(-1, 3); L.BOUNDS[BOMBS] = [v.min(0).tolist(), v.max(0).tolist()]; mid = lambda m: np.array([*np.add(*np.array(L.BOUNDS[m])[:, :2]) / 2, 0]); o = np.array(p['o']) + L.rot([0, p['a'][1], 0]) @ (mid(PILE) - mid(BOMBS))
    keep = S.P; S.P = [r for r in S.P if r is not q]; S.c.clear(); r = L.seat(dict(z=lambda X, Y: S.floor(X, Y, p['o'][2] + 12)), dict(q, model=BOMBS, o=o.tolist(), a=[0, p['a'][1], 0]), grid=4.0, lean=6.0); S.P = keep; S.c.clear()
    T.K.key(p['e'], 'model', BOMBS, 'German rounds in the German pit'); T.K.assets.add(BOMBS); T.K.place(p['e'], r['o'], r['a'], 'German rounds in the German pit'); q.update(model=BOMBS, o=r['o'], a=r['a']); return dict(at=[round(float(x), 1) for x in r['o']], rough=round(r['rough'], 1))


def wall_rays(S, x, y, z, d, lo, hi):
    """(9 heights, 17 places across) distances from a level start line to the wall behind a hung piece; 999 = nothing there. Dense: wattle and corrugated iron stand out between two samples"""
    w = np.array([-d[1], d[0]]); return np.array([[S.ray((x + w[0] * j, y + w[1] * j, z + k), d) or 999.0 for j in np.linspace(lo[1] + .3, hi[1] - .3, 17)] for k in np.linspace(max(lo[2], 0) + .3, hi[2] - .3, 9)])
def hold(M, n):
    """how far the piece's fixing (the rail of the hooks: the two upper rows; a board: all of it) is from what holds it: a post behind its middle, or something behind either half"""
    r = (M[-2:] if 'hooks' in n else M).min(0) - M.min(); return float(min(r[5:12].min(), max(r[:8].min(), r[9:].min())))


def seat_piece(S, P, n, way, v):
    """(piece, the prop it stands on or None) or a string: why not"""
    mo = TW(n); lo, hi = L.BOUNDS[mo]; q = dict(model=mo, s=[1, 1, 1], solid='0')
    if way == 'on':
        nm, x, y, du, dv, yaw = v; c = [p for p in P if p['model'] == TW(nm) and math.dist(p['o'][:2], (x, y)) < 40]
        if not c: return 'no %s at %s' % (nm, (x, y))
        sup = min(c, key=lambda p: math.dist(p['o'][:2], (x, y)) - p['o'][2] / 100); r = math.radians(sup['a'][1]); o = [sup['o'][0] + du * math.cos(r) - dv * math.sin(r), sup['o'][1] + du * math.sin(r) + dv * math.cos(r)]      # of two crates one on the other: the upper one
        t = sup['o'][2] + L.BOUNDS[TW(nm)][1][2] + 1.5; q.update(o=[*o, 0], a=[0, sup['a'][1] + yaw, 0]); return L.seat(dict(z=lambda X, Y: max(S.floor(X, Y, t), t - DEEP.get(nm, 1.7))), q, grid=3.0, lean=14.0 if nm == 'tl_bagpile' else 4.0), sup
    if way == 'hang':
        x, y, h, dx, dy, un = v; d = np.array([dx, dy]) / math.hypot(dx, dy); z = S.top(x, y, un) + h; M = wall_rays(S, x, y, z, d, lo, hi)
        if (M < 900).sum() < 90: return 'no wall at %s' % (v[:2],)
        if hold(M, n) > 1: return 'nothing to hang it on at %s: %.1f u' % (v[:2], hold(M, n))
        q.update(o=[x + d[0] * (M.min() - .15), y + d[1] * (M.min() - .15), z], a=[0, math.degrees(math.atan2(-d[1], -d[0])), 0], reach=float(np.percentile(M, 80) - M.min())); return q, None
    if way == 'post': x, y, un, yaw, bury = v; q.update(o=[x, y, S.floor(x, y, un) - bury], a=[0, yaw, 0]); return q, None
    if way == 'floor': x, y, un, yaw = v; q.update(o=[x, y, 0], a=[0, yaw, 0])
    else:
        x, y, un, dx, dy, dyaw = v; d = np.array([dx, dy], float); d /= np.linalg.norm(d); w = np.array([-d[1], d[0]]); f = S.top(x, y, un); q.update(o=[x, y, 0], a=[0, math.degrees(math.atan2(dy, dx)) - 90 + dyaw, 0]); c = np.array(corners(L.Room.box(q))) - [x, y]
        t = [S.ray((x + w[0] * j, y + w[1] * j, f + k), d) for j in np.linspace((c @ w).min(), (c @ w).max(), 5) for k in (2.5, 5, 8)]; t = [i for i in t if i]
        if not t: return 'no wall at %s' % (v[:2],)
        k = min(t) - (c @ d).max() - 1.5; q['o'] = [x + d[0] * k, y + d[1] * k, 0]
    return L.seat(dict(z=lambda X, Y: S.floor(X, Y, un)), q, grid=3.0, lean=9.0), None


def main():
    a = L.args(__doc__); K = L.Patch(a, 'patch_kit', PS.V, PS.dmx, PS.safepath); m = K.m; kit_bounds(); own = L.Owner()
    if any((m.g(e, b'customVisGroup', b'') or b'') == VG.encode() for e in m.entities()): sys.exit('patch_kit: the kit is in this map already: nothing written')
    rows = L.prop_rows(m); P = L.user_rows(rows); T = Old(K, rows, P, own, his_edits()); cnt = swaps(T); S = Soup(m, P); pile = german_pile(T, S); hel = dig_out(T, S, P); R = Rules(points_of(m), P); room = L.Room(P); eyes = Eyes(S, points_of(m), P); out, left = [], []
    for g, n, way, v in GROUPS:
        q = seat_piece(S, P, n, way, v)
        if isinstance(q, str): left.append('%s: %s, %s' % (g, n, q)); continue
        q, sup = q; bad = R.bad(corners(L.Room.box(q)), q['o'][2], onprop=sup is not None, hung=way == 'hang')
        bad += ['in %s' % r['model'].split('/')[-1] for r in room.hits(q, 0.0, .8) if r is not sup and not any(k in r['model'] for k in SOFT)]
        if q['o'][2] < -1e8 or q.get('rough', 0) > 5: bad.append('ground uneven by %.0f' % q.get('rough', 0))
        see = None if bad else 1 if q['o'][2] < -2400 else eyes.seen(q)      # the briefing room is one open hall
        if not bad and see is None: bad.append('nobody sees it')
        if bad: left.append('%s: %s at %s: %s' % (g, n, [round(i) for i in q['o']], ', '.join(bad))); continue
        q['a'] = [round((i + 180) % 360 - 180, 2) for i in q['a']]; room.add(q); K.prop(TW(n), q['o'], q['a'], VG, g, skin='room' if q['o'][2] < -2400 else 'default')
        out.append(dict(group=g, model=n, at=[round(i, 1) for i in q['o']], angles=q['a'], way=way, on=sup and sup['model'].split('/')[-1][:-5], rough=round(q.get('rough', 0), 1), reach=round(q.get('reach', 0), 1), seen_from=round(see)))
    for n, x, y, dz, lm, rg in LAMPS:                      # the galleries' own kind of lamp (tun_lamp in make_map.py), no shadow
        c = [r for r in out if r['model'] == n and math.dist(r['at'][:2], (x, y)) < 14] or [dict(at=p['o']) for p in P if p['model'] == TW(n) and math.dist(p['o'][:2], (x, y)) < 14]
        if not c: left.append('lamp: no %s at %s' % (n, (x, y))); continue
        o = [float(i) for i in c[0]['at']]; o[2] += dz
        e = m.new_entity('light_omni2', o, dict(brightness_units='1', brightness_lumens=str(lm), brightness='1', color=WARM, range=str(rg), directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0'), angles=[90.0, 0.0, 0.0])
        PS.dmx.set_(m.E[e], b'customVisGroup', PS.dmx.T_STR, VG.encode()); K.T['add'].append({'type': 'CMapEntity', 'class': 'light_omni2', 'why': 'lamp at the %s' % n}); cnt['lamps'] += 1
    K.rep.update(placed=out, left_out=left, skink52s=T.left, counts=cnt, helmets=hel, german_pile=pile); print('  helmets outside the room: %d, raised: %d, least shown %.1f u' % (len(hel), sum(h['raised'] > 0 for h in hel), min([h['shown'] + h['raised'] for h in hel] or [0])))
    if T.left: print('  skink52\'s, untouched: ' + '; '.join(T.left))
    print('  models: %s' % dict(collections.Counter(r['model'] for r in out))); print('  left out: %s' % (''.join('\n    ' + i for i in left) or 'nothing'))
    K.save('trench kit: %d pieces in %d groups, %s' % (len(out), len({r['group'] for r in out}), ', '.join('%d %s' % (v, k) for k, v in cnt.items())))


if __name__ == '__main__': main()
