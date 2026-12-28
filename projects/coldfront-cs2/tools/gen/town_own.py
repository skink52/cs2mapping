"""town_own.py: with --own the town's plain bodies are replaced by the house kit's shells: one world mesh a house, dormer roofs as detail, everything that stands proud as one model.

  use(C, b)      is this building made by the kit?       closed / opened / ruin(C, i)   the three kinds, called from town_house.py
  finish(C)      writes models and materials in addon form into OUT and the list of what resourcecompiler has to make
What men, hulls and bots meet is what town_house.py says: same C.solid, same clips, floors, stairs, inner walls, furniture and ceilings; the kit gets the map's doors and
windows and may not add any. Ruins stand on the layout's own walls (20 u on the line), their rubble is a thin cover on the ground mesh, which already has the layout's steps.
Kit: models/houses (COLDFRONT_HOUSES names another folder); its pictures are built once by its build.py. AI-generated (Claude) for skink52."""
import glob, hashlib, json, math, os, pickle, sys
import shapes as S
import town_parts as T
import ctx as X
from ctx import P, vmesh

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); WORK = os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/houses'
KIT = os.environ.get('COLDFRONT_HOUSES') or next((k for k in (ROOT + '/models/houses', WORK + '/src/projects/coldfront-cs2/models/houses') if os.path.exists(k + '/assemble.py')), '')
OUT, CACHE = WORK + '/out', WORK + '/cache'
STAY = {'gate_w', 'gate_e'}                                     # as built by town_house.py; church, its tower and the roundhouse never get here (town_marks.SPECIAL)
WALL, LID_GAP = 12.0, 9.0
FACADE = {'B_mill': 'timber', 'A_house': 'timber', 'A_barn': 'brick', 'A_stable': 'brick', 'A_shed': 'render', 'forge': 'brick'}      # what the design says; the others are the kit's choice
JETTY = 6.0                                                     # most a storey leans out over the one below
SHADES = 16.0                                                   # wall colours are rounded to this many steps, so that houses share materials


def kit():
    """the kit's modules, loaded once, with the map's wall thickness"""
    if not hasattr(kit, 'm'):
        assert KIT, 'no house kit: set COLDFRONT_HOUSES'
        have = set(sys.modules); sys.path.insert(0, KIT)
        try: import assemble, export, laid, mesh, town as kit_town
        finally: sys.path.remove(KIT)
        kit.m = dict(assemble=assemble, export=export, plan=kit_town.plan, Mesh=mesh.Mesh)
    return kit.m


def load():
    """the kit has a town.py of its own: import it beside ours"""
    if hasattr(kit, 'm'): return kit.m
    ours = {k: sys.modules.pop(k) for k in ('town', 'mesh', 'check', 'build', 'scene', 'parts') if k in sys.modules}
    try: kit()
    finally:
        for k in ('town', 'mesh', 'check', 'build', 'scene', 'parts'): sys.modules.pop(k, None)
        sys.modules.update(ours)
    kit.m['assemble'].WALL = WALL; return kit.m


def use(C, b): return C.own and b['id'] not in STAY


def state(C):
    if not hasattr(C, '_own'):
        by = {}; d = dict(C.d, buildings=[dict(b, facade=FACADE[b['id']]) if b['id'] in FACADE and not b.get('facade') else b for b in C.d['buildings']])
        for p in load()['plan'](d): by.setdefault(p['id'].rsplit('_', 1)[0] if p['id'] not in {b['id'] for b in C.d['buildings']} else p['id'], []).append(p)
        C._own = dict(plan=by, used={}, models=[], rows=[])
        src = hashlib.sha1(b''.join(open(f, 'rb').read() for f in sorted(glob.glob(KIT + '/*.py')))).hexdigest(); C._own['src'] = src
    return C._own


# ---------------------------------------------------------------- one house of the kit
class Place:
    """from the kit's own frame (middle of the footprint, on its base) into the map and back"""
    def __init__(self, q, z): self.at, self.z, self.yaw = q['at'], z, q['yaw']; a = math.radians(q['yaw']); self.c, self.s = math.cos(a), math.sin(a)

    def out(self, x, y): return self.at[0] + self.c * x - self.s * y, self.at[1] + self.s * x + self.c * y


def corners(q): L, W = q['args']['footprint']; return [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]


def edges(q, pl, p):
    """{edge of the map's outline (p[k-1] -> p[k]): the kit's wall}"""
    c = [pl.out(*v) for v in corners(q)]; out = {}
    for w in range(4):
        k = min(range(len(p)), key=lambda k: math.dist(p[k - 1], c[w]) + math.dist(p[k], c[(w + 1) % 4]))
        if math.dist(p[k - 1], c[w]) + math.dist(p[k], c[(w + 1) % 4]) < 4: out[k] = w
    return out


def ground(C, q, pl, z):
    """highest ground in front of each of the kit's walls over z, away from the corners"""
    c = [pl.out(*v) for v in corners(q)]; out = []
    for w in range(4):
        sd = T.Side(c[w], c[(w + 1) % 4], z); out.append(max(C.surf(*sd.at(sd.L * t, 12)) for t in (.15, .3, .5, .7, .85)) - z)
    return out


def thaw(d): m = load()['Mesh'](); vars(m).update(d); return m


def make(C, name, args, sample=''):
    """house() of the kit, kept in a cache by everything that goes into it"""
    k = hashlib.sha1((state(C)['src'] + repr(sorted((a, repr(b)) for a, b in args.items() if not callable(b))) + repr(sample) + repr((WALL, SHADES))).encode()).hexdigest(); f = '%s/%s.pkl' % (CACHE, k)
    if os.path.exists(f):
        r = pickle.load(open(f, 'rb'))
        for n in ('trim', 'glass'): r[n] = [thaw(m) for m in r[n]] if n == 'trim' else thaw(r[n]); r['key'] = k
        return r
    ex = load()['export']; h = load()['assemble'].house(**args)
    for m in [h['body'], h['extra'], h['glass']]: m.tint = [tuple(min(1.0, round(v * SHADES) / SHADES) for v in t) for t in m.tint]
    used = {}; up = lambda m: ex.world(m, used); B, E = h['body'], h['extra']; keep = B.select(tag='nothing')
    low = args.get('foot') or 0.0; N = B.normals()
    for i in range(len(B.P)):                                   # nobody sees the underside of a house
        if N[i][2] < -.99 and B.P[i][:, 2].max() < .5: continue
        keep.add(B.P[i], B.UV[i], B.mat[i], B.layer[i], B.tint[i], B.sm[i], B.tag[i])
    h['body'] = keep; paint = next((t for t, m in zip(h['trim'][0].tint, h['trim'][0].mat) if t != (1, 1, 1)), (1, 1, 1))
    r = dict(shell=ex.solids(h, used), extra=[(t or 'extra', up(E.select(tag=t))) for t in sorted(set(E.tag))], trim=h['trim'], glass=h['glass'], used=used, parts=h['parts'], info=h['info'],
        paint=[int(round(v * 255)) for v in paint], key=k)
    os.makedirs(CACHE, exist_ok=True); pickle.dump(dict(r, trim=[vars(m) for m in r['trim']], glass=vars(r['glass'])), open(f, 'wb')); return r


def split(v, f, uv, m, most=512.0):
    """town_parts.fine for faces with their own texture places: cut by planes through the whole mesh, so that neighbours keep common corners"""
    for x in range(3):
        while True:
            q = max(f, key=lambda q: max(v[i][x] for i in q) - min(v[i][x] for i in q)); a, b = min(v[i][x] for i in q), max(v[i][x] for i in q)
            if b - a <= most: break
            at = a + (b - a) / math.ceil((b - a) / most); new = {}; F, U, M = [], [], []
            for q, u, mm in zip(f, uv, m):
                side = [0 if abs(v[i][x] - at) < 1e-3 else 1 if v[i][x] > at else -1 for i in q]
                if min(side) >= 0 or max(side) <= 0: F.append(q); U.append(u); M.append(mm); continue
                for s in (-1, 1):
                    r, t = [], []
                    for i in range(len(q)):
                        j = (i + 1) % len(q)
                        if side[i] in (0, s): r.append(q[i]); t.append(u[i])
                        if side[i] * side[j] < 0:
                            k = (min(q[i], q[j]), max(q[i], q[j])); w = (at - v[q[i]][x]) / (v[q[j]][x] - v[q[i]][x])
                            if k not in new: g, h = v[k[0]], v[k[1]]; e = (at - g[x]) / (h[x] - g[x]); new[k] = len(v); v.append(tuple(at if c == x else g[c] + (h[c] - g[c]) * e for c in range(3)))
                            r.append(new[k]); t.append((u[i][0] + (u[j][0] - u[i][0]) * w, u[i][1] + (u[j][1] - u[i][1]) * w))
                    if len(r) > 2: F.append(r); U.append(t); M.append(mm)
            f, uv, m = F, U, M
    return v, f, uv, m


def put(C, shapes, pl, layer, key):
    """kit meshes with their texture places, moved into the map and written as one mesh"""
    V, F, U, M = [], [], [], []
    for j in shapes:
        o = len(V); V += [(*pl.out(x, y), z + pl.z) for x, y, z in j['verts']]; F += [[i + o for i in q] for q in j['faces']]; U += j['uvs']; M += j['mats']
    if not F: return None
    V, F, U, M = split(V, F, U, M); V = [tuple(round(float(c), 4) for c in q) for q in V]; seen, G = {}, ([], [], [])
    for q, u, m in zip(F, U, M):
        if len(set(q)) != len(q) or math.sqrt(sum(c * c for c in P.newell(V, q))) < 1e-3: continue
        if any((a, b) in seen for a, b in zip(q, q[1:] + q[:1])): C.bad.append('%s: edge used twice' % key); continue
        for a, b in zip(q, q[1:] + q[:1]): seen[a, b] = 1
        G[0].append(q); G[1].append(u); G[2].append(m)
    F, U, M = G; use_ = {i: k for k, i in enumerate(sorted({i for q in F for i in q}))}; V = [V[i] for i in use_]; F = [[use_[i] for i in q] for q in F]
    for m in set(M): vmesh.TEX_SIZE[m] = (4096, 4096)
    node = vmesh.mesh_node(vmesh.polymesh_open(V, F, M, uvs=U), X.GROUP, key=C.key(key), **X.LAYERS[layer]); C._count('mesh/' + layer); C._count('faces/' + layer, len(F))
    C._count('triangles/town', sum(len(q) - 2 for q in F)); C._count('kit/draws', len(set(M))); return node


def under(j):
    """the underside of roof faces that hang over, with corners of its own: the kit draws them from above only"""
    F = [i for i, f in enumerate(j['faces']) if P.newell(j['verts'], f)[2] > 1e-3]; keep = sorted({k for i in F for k in j['faces'][i]}); to = {k: n for n, k in enumerate(keep)}
    return dict(verts=[j['verts'][k] for k in keep], faces=[[to[k] for k in reversed(j['faces'][i])] for i in F], uvs=[list(reversed(j['uvs'][i])) for i in F], mats=[j['mats'][i] for i in F])


def write(C, b, n, q, r, pl, key, main='shell'):
    """shell, dormer roofs and model of one piece"""
    st = state(C); name = ('cf_house_%s%s' % (b['id'], '_%d' % n if n else '')).lower(); r = __import__('town_front').tones(name, r); st['used'].update(r['used']); k = '' if not n else str(n)
    put(C, r['shell'], pl, 'world', '%s/%s%s' % (key, main, k))
    put(C, [g for t, j in r['extra'] if t != 'heap' for g in (j, under(j))], pl, 'detail', key + '/dormers' + k); put(C, [j for t, j in r['extra'] if t == 'heap'], pl, 'deco', key + '/rubble' + k)
    tr = [m.tris() + r['glass'].tris() for m in r['trim']]; row = dict(id=name, kind=r['info']['facade'], shell=sum(len(f) - 2 for j in r['shell'] for f in j['faces']), extra=sum(len(f) - 2 for t, j in r['extra'] for f in j['faces']), trim=tr,
        materials=len({m for j in r['shell'] for m in j['mats']})); st['rows'].append(row)
    if not tr[0]: return
    path = '%s/%s_trim.vmdl' % (load()['export'].REL, name); st['models'].append((name, r)); C.model_of = getattr(C, 'model_of', {})
    C.prop(path, (*q['at'], pl.z), q['yaw'], key=key + '/trim' + k, solid='0', rendercolor='%d %d %d' % tuple(r['paint'])); C._count('kit/props'); C._count('kit/trim triangles', tr[0]); C._count('kit/draws', 1 + bool(r['glass'].P))


# ---------------------------------------------------------------- the three kinds
def closed(C, i, H):
    """a house nobody enters. The kit's base stands at the street in front of it, the wall goes on down to the lowest ground"""
    b, p, z = H.house(C, i); key = 'town/' + b['id']; h = float(b['h']); lo, hi = C.low(p)
    C.solid(p, lo - 16, z + h, b['id']); T.mesh(C, S.prisms(S.convex_parts(p), lo - 16, z + h + (16 if H.flat(b) else 0), 'clip'), 'clip', key + '/clip')
    for n, q in enumerate(state(C)['plan'][b['id']]):
        g = ground(C, q, Place(q, z), z); up = g[q['args']['front']]; up = 0.0 if abs(up) < 3 else min(70.0, max(-30.0, up)); pl = Place(q, z + up); g = [v - up for v in g]
        a = dict(q['args'], eave=h - up, step=8.0, jetty_max=JETTY, gnd=g, foot=z + up - lo + 16); a['fronts'] = tuple(w for w in a['fronts'] if abs(g[w]) < 8)
        if not H.flat(b): a['ridge'] = C.core.roof_ridge(b, C.core.np.array(p))
        if up or min(g) < -12: a['shop_front'] = a['shop_front'] and max(abs(v) for v in g) < 24
        write(C, b, n, q, make(C, b['id'], a), pl, key, 'body')
    C._count('mesh/houses of the kit')


def opened(C, i, H, extra=None):
    """walls of the kit with exactly the map's openings; the rest as town_house.opened"""
    lk = H.look(C, i); b, p, z = H.house(C, i); key = 'town/' + b['id']; h = float(b['h']); K, none = H.Kit(C, key, T.Side(p[0], p[1]).u), H.Kit(C, key); sds = H.sides(C, i, p, z); q0 = S.grow(p, -WALL)
    lid = H.lid_of(b); by = H.given(C, i, b, p); fl = [0.0] + ([H.STOREY] if b.get('upper') else []) + ([H.UP_LID + 12] if b.get('upper') and h > H.UP_LID + 60 else []) + [h]
    inner = lk['base'] if lk['typ'] in ('barn', 'brick') else 'inside'
    for sd in sds:                                                  # what the wall is made of for everybody else: worked out, not drawn
        o = by.get(sd.k, []); ops, kinds = [t[:4] for t in o], [t[4] for t in o]
        if not sd.blind and lk['typ'] != 'barn': H.more_windows(C, i, sd, lk, fl, h, lid, ops, kinds)
        for c, u, v in H.skin(C, none, sd, lk, fl, h, -24.0, WALL, ops, kinds, inner, q0[sd.k - 1], q0[sd.k], 'world'): C.solid(c, u, v, b['id'])
    deck = 14.0 if h - lid >= 20 else max(2.0, h - lid - 5); top = h - deck - 1 if H.flat(b) else h - 1
    ceil = 'boards' if lk['typ'] in ('timber', 'barn', 'brick') else inner; K.add('world', *[S.prism(t, z + lid, z + top, 'pane', 'r_felt', ceil) for t in S.convex_parts(q0)])
    if ceil == 'boards': H.beams(K, p, q0, z + lid)
    H.floors(C, K, b, p, q0, z, by, key, lk)
    n1 = lid + LID_GAP if h - lid - LID_GAP >= 100 else h; m = max(1, round((h - n1) / 130)) if n1 < h else 0
    st = [0.0] + ([H.STOREY] if b.get('upper') else []) + [n1 + (h - n1) * k / m for k in range(m)] + [h] if m else [0.0] + ([H.STOREY] if b.get('upper') else []) + [h]
    for n, q in enumerate(state(C)['plan'][b['id']]):
        pl = Place(q, z); at = edges(q, pl, p); ex = {w: [tuple(map(float, t[:4])) + (t[4],) for t in by.get(k, [])] for k, w in at.items()}; lost = [k for k in by if k not in at]
        if lost: C.bad.append('%s: openings on a wall the kit does not have' % key)
        a = dict(q['args'], eave=h, exact=ex, storeys=st, inner=[(1.0, H.STOREY - H.SLAB), (H.STOREY, lid)] if b.get('upper') else [(1.0, lid)], upper=bool(b.get('upper')), enterable=True, bare=True, ground_windows=None, step=8.0,
            jetty_max=JETTY, wonk=0.0, foot=24.0, deck=deck, no_blind=lk['typ'] == 'barn')
        hide = getattr(C, 'stair_hides', {}).get(b['id'], {})
        if any(k in hide for k in at): a['clear'] = {w: hide[k] for k, w in at.items() if k in hide}
        if not H.flat(b): a['ridge'] = C.core.roof_ridge(b, C.core.np.array(p))
        write(C, b, n, q, make(C, b['id'], a), pl, key)
    if lk.get('sign') and not __import__('town_front').signed(b['id']):      # the trade signs of town_front.py hang there already
        sd = max((s for s in sds if any(t[4] == 'way' for t in by.get(s.k, []))), key=lambda s: s.wide); d = next(t for t in by[sd.k] if t[4] == 'way')
        H.hanging_sign(K, sd, min(max(d[0] + d[1] / 2 + 26, 12), sd.L - 12), 122.0, lk['rng'])
    if extra: extra(C, K, b, p, z, h, lk, sds, by)
    K.write({'world': 'walls', 'detail': 'inside'}); C._count('mesh/houses of the kit'); return K


def burnt_inside(r, name):
    """the inside of a ruin's walls. The kit gives it one dark render (tint .20), flat black in CS2. Here: sooty brick, and what is left of the lime render on it as torn sheets
    .9 u thick, the high and the small ones grey with smoke, the others paler. Same pictures and tints as the ruins outside, so no new material. -> (walls, sheets, level tops of the walls [(corners, z)])"""
    import random, re
    import numpy as np, shapely
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    A = sys.modules['atlas']; ST, N_, PAD = A.STRIPS, A.N, A.PAD; ex = load()['export']; rnd = lambda t: tuple(min(1.0, round(v * SHADES) / SHADES) for v in t); dark = {ex.hexc(rnd(t)) for t in sys.modules['ruin'].BURNT}
    def mat(strip, tint, uv): at = ST[strip][0]; sf, _ = ex.surface_at(at, np.array(uv)); t = rnd(tint); m = 'cf_house_%s_%s_%s' % (at, sf, ex.hexc(t)); r['used'][m] = (at, t, sf, False); return '%s/%s.vmat' % (ex.MREL, m)
    out, sheets, tops = [], [], []; y1, h1, pu, pv = ST['plaster'][1:]
    for n, j in enumerate(r['shell']):
        V = np.array(j['verts'], float); mats, uvs, wall = list(j['mats']), list(j['uvs']), {}; rn = random.Random('%s/%d' % (name, n))
        for i, f in enumerate(j['faces']):
            a = V[f]; nn = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); nn = nn / max(1e-9, np.linalg.norm(nn))
            if nn[2] > .985 and a[:, 2].min() > 30: tops.append((a[:, :2].tolist(), float(a[:, 2].mean())))
            q = re.search(r'cf_house_a_plaster_([0-9a-f]{6})\.', mats[i])
            if not q or q[1] not in dark or abs(nn[2]) > .1: continue
            uv = np.array(uvs[i], float); u, v = uv[:, 0] * N_ / pu, (y1 + h1 - PAD - uv[:, 1] * N_) / pv; uv = [A.suv('brick', x, y) for x, y in zip(u, v)]; uvs[i] = uv; mats[i] = mat('brick', (.62, .58, .56), uv)
            t = (-nn[1], nn[0]); wall.setdefault((round(nn[0], 2), round(nn[1], 2), round(float(a[0] @ nn) * 2)), []).append((np.array(t), nn, a))
        out.append(dict(j, mats=mats, uvs=uvs))
        for L in wall.values():
            t, nn, a = L[0]; t = t / np.linalg.norm(t); d = float(a[0] @ nn); F = unary_union([Polygon([(q[:2] @ t, q[2]) for q in b]).buffer(.05) for _, _, b in L]).buffer(-.05)
            if F.area < 1500: continue
            x0, z0, x1, z1 = F.bounds
            def blob(x, z, w, h, k=29):
                e = [rn.uniform(.74, 1.1) + .16 * math.sin(3 * i / k * 6.28 + w) for i in range(k)]; return Polygon([(x + w * q * math.cos(6.2832 * i / k), z + h * q * math.sin(6.2832 * i / k)) for i, q in enumerate(e)]).buffer(0)
            on, off = [], []; m = max(2, int(F.area / 5200))
            for _ in range(m + 1): on.append(blob(rn.uniform(x0, x1), z0 + (z1 - z0) * rn.random() ** 1.5 * .8, rn.uniform(34, 74), rn.uniform(26, 58)))
            for _ in range(2 * m + 2): off.append(blob(rn.uniform(x0, x1), rn.uniform(z0, z1), rn.uniform(8, 26), rn.uniform(6, 20), 15))
            R = unary_union(on).difference(unary_union(off)).intersection(F.buffer(-2.5)).buffer(-1.2).buffer(1.2).simplify(.5)
            for area, tint in [(g, (.44, .44, .44) if g.centroid.y > z0 + 92 or g.area < 420 else tone) for tone in [(.62, .62, .56) if rn.random() < .7 else (.56, .56, .50)] for g in shapely.get_parts(R)]:       # the small and the high pieces are black with smoke
                H = A.strip_h('plaster') - 1
                for b in range(int(z0 // H), int(z1 // H) + 1):
                    for g in shapely.get_parts(shapely.get_parts(area.intersection(box(x0 - 9, b * H, x1 + 9, b * H + H)))):
                        if g.geom_type != 'Polygon' or g.area < 45: continue
                        g = shapely.geometry.polygon.orient(g, 1.0); v, fs, us, ms, ids = [], [], [], [], {}
                        def at(q, e):
                            q = (round(q[0], 2), round(q[1], 2)); k_ = (q, e)
                            if k_ not in ids: ids[k_] = len(v); w = t * q[0] + nn[:2] * (d + e); v.append((round(float(w[0]), 3), round(float(w[1]), 3), q[1]))
                            return ids[k_]
                        uv = lambda q, e=0: A.suv('plaster', q[0] + 3000 + e, q[1] - b * H)
                        for c in shapely.constrained_delaunay_triangles(g).geoms:
                            c = shapely.geometry.polygon.orient(c, 1.0).exterior.coords[:-1]; f = [at(q, .9) for q in c]
                            if len(set(f)) == 3: fs.append(f); us.append([uv(q) for q in c])
                        for ring in [g.exterior, *g.interiors]:                     # the broken edge of the render
                            c = ring.coords
                            for p_, q in zip(c, c[1:]):
                                f = [at(p_, -.1), at(q, -.1), at(q, .9), at(p_, .9)]
                                if len(set(f)) == 4: fs.append(f); us.append([uv(p_, 1), uv(q, 1), uv(q), uv(p_)])
                        if fs: sheets.append(dict(verts=v, faces=fs, uvs=us, mats=[mat('plaster', tint, us[0])] * len(fs)))
    return out, sheets, tops


def ruin(C, i, H):
    """standing walls exactly where layout_core.py has them (20 u on the line, no hole at eye height), a thin cover of rubble on the ground mesh, which has the layout's steps in it"""
    import winter
    b, p, z = H.house(C, i); key = 'town/' + b['id']; lo, hi = C.low(p)
    for w in b['ruin']['walls']:
        for a, c in zip(w['line'], w['line'][1:]): C.solid(S.ccw(S.strip(a[:2], c[:2], float(w.get('t', C.core.RUIN_T)))), min(C.surf(*a[:2]), C.surf(*c[:2])) - 24, z + float(w['h']), b['id'] + ' ruin')
    T.mesh(C, S.prisms(S.convex_parts(S.grow(p, -2.0)), z - 14, z + .4, 'debris'), 'world', key + '/floor'); C.floor(p, z + 1, b['id'])
    for n, q in enumerate(state(C)['plan'][b['id']]):
        pl = Place(q, z); L, W = q['args']['footprint']; g = lambda x, y: max(C.surf(*pl.out(x, y)) - z, 1.0 if abs(x) <= L / 2 and abs(y) <= W / 2 else -1e9)
        s = [round(g(x, y), 2) for x in C.core.np.arange(-L / 2 - 16, L / 2 + 17, 16) for y in C.core.np.arange(-W / 2 - 16, W / 2 + 17, 16)]
        e = (.4, .8, -.4)[i % 3]; q = dict(q, at=[q['at'][0] + e, q['at'][1] + e])            # two ruins share the line of a wall: not one plane for both
        r = make(C, b['id'], dict(q['args'], ground=g), s); pl = Place(q, z); walls, sheets, tops = burnt_inside(r, '%s/%d' % (b['id'], n)); r = dict(r, shell=walls); write(C, b, n, q, r, pl, key); put(C, sheets, pl, 'deco', key + '/render%s' % (n or ''))
        for p_, h in tops:                                    # snow lies on what is level up there
            p_ = S.ccw([pl.out(*c) for c in p_]); b_ = S.bounds(p_)
            if abs(S.area(p_)) > 150 and min(b_[2] - b_[0], b_[3] - b_[1]) > 5: winter.top(C, p_, h + z, 3.4)
    C._count('mesh/houses of the kit')


# ---------------------------------------------------------------- the files
def finish(C):
    """models, materials and pictures in addon form (tools/own_addon.py collects them), compile_list.txt and houses.json"""
    st = state(C); ex = load()['export']; mdl = '%s/%s' % (OUT, ex.REL); os.makedirs(mdl, exist_ok=True); want = set()
    for name, r in st['models']: want |= {name + '_trim.vmdl'} | {'%s_trim_lod%d.smd' % (name, k) for k in range(len(r['trim']))}
    C._count('kit/materials', len(st['used'])); C._count('kit/models', len(st['models'])); tex = sorted((f, os.path.getsize(f), int(os.path.getmtime(f))) for f in glob.glob(OUT + '/textures/*'))
    sig, note = hashlib.sha1(repr((st['src'], sorted((n, r['key']) for n, r in st['models']), sorted(st['used']), tex)).encode()).hexdigest(), OUT + '/signature.txt'
    if os.path.exists(note) and open(note).read() == sig and all(os.path.exists('%s/%s' % (mdl, f)) for f in want) and all(os.path.exists('%s/%s/%s.vmat' % (OUT, ex.MREL, m)) for m in st['used']): return    # nothing new: another run may be reading the files
    if os.path.exists(note): os.remove(note)
    for f in os.listdir(mdl):
        if f.startswith('cf_house_') and f not in want: os.remove(mdl + '/' + f)                        # only the kit's own old ones, before the new ones: file names here know no capitals
    for name, r in st['models']: ex.write_model(OUT, ex.REL, name + '_trim', r['trim'], r['glass'], [])
    if os.path.isdir(OUT + '/textures'): ex.materials(OUT, st['used']); __import__('town_front').tones_out(OUT, ex.MREL)      # four kinds of light behind the lit windows
    else: C.note('RED house pictures are missing: run the build.py of the kit once (out folder %s)' % OUT)
    L = sorted('%s/%s' % (ex.MREL, f) for f in os.listdir('%s/%s' % (OUT, ex.MREL)) if f.endswith('.vmat')) + sorted('%s/%s' % (ex.REL, f) for f in want if f.endswith('.vmdl'))
    open(OUT + '/compile_list.txt', 'w', newline='\n').write('\n'.join(L) + '\n'); json.dump(st['rows'], open(OUT + '/houses.json', 'w'), indent=0)
    open(note, 'w').write(sig)
