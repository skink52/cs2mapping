"""solid_audit.py: what on a finished mg_coldfront can a man walk through, and where does he stop in thin air?

  python tools/solid_audit.py <map.vmap> [--out folder] [--vpk mg_coldfront.vpk] [--game <game folder of the addon>] [--json]
Reads the map file, the compiled models (near mesh and PHYS block, tools/model_phys.mjs) and, with --vpk, the nav mesh of the built map (where men get to). For every placed model:
  through   the part of what one sees between 19 and 70 u over the floor (over a step, under a man's head) that no collision comes within NEAR of: not its own hull, no neighbour's, no wall, no clip
  air       the part of its own hull at the same heights that lies further than FAR from anything seen
A man must expect to bump into it (`bump`): more than 20 u wide in two directions and over 18 u high, or a pole over 40 u.
Collision = world meshes that are not physics none, clips, hulls and meshes of props that are solid and do not leave the player out.
Written: solid.json (one row a model: places, what is bare, what hull sticks out) and through.json (one row a place). AI-generated (Claude) for skink52."""
import argparse, collections, json, math, os, pickle, subprocess, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); REPO = os.path.abspath(HERE + '/../../..').replace('\\', '/'); sys.path[:0] = [REPO + '/tools', REPO + '/create']
import numpy as np
NEAR, FAR, LOW, HIGH = 5.0, 8.0, 19.0, 70.0
SOFTGROUP = ('debris', 'never', 'interactive_debris')


def rot(a):
    """Source: pitch about y, yaw about z, roll about x"""
    p, y, r = (math.radians(v) for v in a); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array(((cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy), (cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy), (-sp, sr * cp, cr * cp)))


def entities(path):
    import vmapedit as V
    m = V.Map(path); out = []; par = m.parent_of()
    for n in m.entities():
        d = {}
        for a in m.E[m.g(n, b'entity_properties')]['attrs']:
            if isinstance(a[2], bytes): d[a[0].decode()] = a[2].decode('utf8', 'replace')
        out.append((d, [float(v) for v in m.g(n, b'origin')], [float(v) for v in m.g(n, b'angles')], [float(v) for v in (m.g(n, b'scales') or (1, 1, 1))]))
    import geo; W = []
    for n in m.entities() and [q for q, _ in m.walk() if m.type(q) == b'CMapMesh']:
        md = m.E[m.g(n, b'meshData')]; g = lambda e, k: V.dmx.get(e, k); mats = [q.decode() for q in g(md, b'materials') or []]
        def st(part, name): return next((g(m.E[s], b'data') for s in g(m.E[g(md, part)], b'streams') if g(m.E[s], b'semanticName') == name), None)
        p = np.array(st(b'vertexData', b'position'), float).reshape(-1, 3) + np.array(m.g(n, b'origin') or (0, 0, 0), float); fm = st(b'faceData', b'materialindex'); vi, nx = g(md, b'edgeVertexIndices'), g(md, b'edgeNextIndices'); T = []; fmat = []
        for k, e0 in enumerate(g(md, b'faceEdgeIndices')):
            q, e = [vi[e0]], nx[e0]
            while e != e0: q.append(vi[e]); e = nx[e]
            if len(q) > 4:
                P = p[q]; nn = np.cross(P - P[0], np.roll(P, -1, 0) - P[0]).sum(0); ax = int(np.argmax(np.abs(nn))); f = P[:, [i for i in range(3) if i != ax]]; ar = float((f[:, 0] * np.roll(f[:, 1], -1) - np.roll(f[:, 0], -1) * f[:, 1]).sum())
                try: tri = geo.ear_clip([tuple(c) for c in f]) if ar > 0 else [tuple(len(f) - 1 - i for i in t)[::-1] for t in geo.ear_clip([tuple(c) for c in f][::-1])]
                except Exception: tri = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            else: tri = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            T += [[q[i] for i in t] for t in tri]; fmat += [int(fm[k]) if fm is not None else 0] * len(tri)
        up = par.get(n); own = m.cls(up) if up is not None and m.type(up) == b'CMapEntity' else ''
        W.append(dict(mats=mats, phys=(m.g(n, b'physicsType') or b'').decode(), tri=p[np.array(T, int)] if T else np.zeros((0, 3, 3)), fm=np.array(fmat, int), owner=own))
    return out, W


class Bins:
    """triangles or boxes by 128 u columns"""
    def __init__(s, lo, hi, c=128.0):
        s.c = c; s.H = collections.defaultdict(list); a, b = np.floor(lo[:, :2] / c).astype(int), np.floor(hi[:, :2] / c).astype(int)
        for i in range(len(a)):
            for x in range(a[i, 0], b[i, 0] + 1):
                for y in range(a[i, 1], b[i, 1] + 1): s.H[x, y].append(i)
    def near(s, lo, hi): return sorted({i for x in range(int(lo[0] // s.c), int(hi[0] // s.c) + 1) for y in range(int(lo[1] // s.c), int(hi[1] // s.c) + 1) for i in s.H.get((x, y), ())})


def tri_dist(P, T):
    """distance of every point to the nearest triangle (points n x 3, triangles m x 3 x 3)"""
    best = np.full(len(P), 1e9)
    for k in range(0, len(T), 64):
        t = T[k:k + 64]; a, b, c = t[:, 0], t[:, 1], t[:, 2]; ab, ac = b - a, c - a; ap = P[:, None] - a; d1, d2 = (ab * ap).sum(-1), (ac * ap).sum(-1); d00, d01, d11 = (ab * ab).sum(-1), (ab * ac).sum(-1), (ac * ac).sum(-1); den = np.maximum(d00 * d11 - d01 * d01, 1e-9)
        v, w = (d11 * d1 - d01 * d2) / den, (d00 * d2 - d01 * d1) / den; ok = (v >= 0) & (w >= 0) & (v + w <= 1); n = np.cross(ab, ac); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); D = np.where(ok, np.abs((ap * n).sum(-1)), 1e9)
        for p, q in ((a, b), (b, c), (c, a)): e = q - p; h = np.clip(((P[:, None] - p) * e).sum(-1) / np.maximum((e * e).sum(-1), 1e-9), 0, 1); D = np.minimum(D, np.linalg.norm(P[:, None] - p - h[..., None] * e, axis=-1))
        best = np.minimum(best, D.min(1))
    return best


def samples(T, step, most=700, seed=1):
    """points spread over triangles, about one every step x step"""
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); A = np.linalg.norm(n, axis=1) / 2; tot = A.sum()
    if tot < 1e-6: return np.zeros((0, 3))
    k = int(min(most, max(60, tot / step ** 2))); r = np.random.default_rng(seed); i = r.choice(len(T), k, p=A / tot); u, v = r.random(k), r.random(k); f = u + v > 1; u[f], v[f] = 1 - u[f], 1 - v[f]
    return T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, None] + (T[i, 2] - T[i, 0]) * v[:, None]


def planes(v):
    from scipy.spatial import ConvexHull
    v = np.array(v, float)
    try: h = ConvexHull(v)
    except Exception: return None
    return h.equations, v, v[h.simplices]


def passes(attr):
    """does this collision attribute let a player through?"""
    g = (attr or {}).get('group') or ''; a = [q.lower() for q in (attr or {}).get('as') or []]; x = [q.lower() for q in (attr or {}).get('exclude') or []]
    return any(q in g.lower() for q in SOFTGROUP) or 'player' in x or (a and all(q in ('csgo_grenadeclip', 'csgo_droneclip', 'npcclip', 'blocklight', 'sky', 'blocklos') for q in a))


class Audit:
    def __init__(s, vmap, work, vpk=None, game=None, say=print, edge=None):
        s.say = say; os.makedirs(work, exist_ok=True); s.work = work; sig = '%s/scene_%d_%d.pkl' % (work, os.path.getsize(vmap), int(os.path.getmtime(vmap)))
        if os.path.exists(sig): s.E, s.W = pickle.load(open(sig, 'rb'))
        else: s.E, s.W = entities(vmap); pickle.dump((s.E, s.W), open(sig, 'wb'), 4)
        L = sorted({q[0].get('model', '').lower() for q in s.E} - {''}); json.dump(L, open(work + '/models.json', 'w'))
        subprocess.run(['node', HERE + '/model_phys.mjs', work + '/models.json', work + '/phys'] + ([game] if game else []), check=True, stdout=subprocess.DEVNULL); s.I = json.load(open(work + '/phys/index.json')); s.M = {}
        # the world: what is solid
        T, tag = [], []
        for k, w in enumerate(s.W):
            if w['phys'] == 'none' or w['owner'] and w['owner'] not in ('func_brush', 'func_wall'): continue
            m = [q.split('/')[-1] for q in w['mats']]; soft = np.array([bool(q.startswith(('toolstrigger', 'toolsskybox', 'toolshint', 'toolsskip', 'toolslightmapres', 'toolsblocklight', 'toolsgrenadeclip', 'toolsnpcclip', 'toolsblock_los', 'toolsnav'))) for q in m]) if m else np.zeros(1, bool); q = w['tri'][~soft[w['fm']]] if len(w['tri']) else w['tri']
            T.append(q); tag += [k] * len(q)
        s.T = np.concatenate(T); s.TB = Bins(s.T.min(1), s.T.max(1)); n = np.cross(s.T[:, 1] - s.T[:, 0], s.T[:, 2] - s.T[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); s.up = n[:, 2] > .6
        s.P = []                                                                     # every prop: (entity number, its triangles seen, hulls [(planes, corners, triangles)], solid for a man?)
        for i, (d, o, a, k) in enumerate(s.E):
            m = d.get('model', '').lower()
            if m and 'error' not in s.I.get(m, {'error': 1}): s.P.append(s.placed(i, m, d, o, a, k))
        H = [(j, h) for j, p in enumerate(s.P) if p['solid'] for h in p['H']]; s.H = H; s.HB = Bins(np.array([h[1].min(0) for _, h in H]) - 8, np.array([h[1].max(0) for _, h in H]) + 8)
        MT = [(j, t) for j, p in enumerate(s.P) if p['solid'] for t in p['MT']]; s.MT = np.concatenate([t[None] for _, t in MT]) if MT else np.zeros((0, 3, 3)); s.MJ = np.array([j for j, _ in MT], int); s.MB = Bins(s.MT.min(1), s.MT.max(1))
        s.nav = None; s.edge = edge
        if vpk:
            import navradar as NR
            s.navA = [np.asarray(c['corners'], float) for c in NR.read_nav(NR.load(vpk)[1])['areas']]; s.nav = True
            lo, hi = np.array([c.min(0) for c in s.navA]), np.array([c.max(0) for c in s.navA]); s.nlo, s.nhi = lo, hi
        say('scene: %d entities, %d models placed, %d world triangles that stop a man, %d hulls' % (len(s.E), len(s.P), len(s.T), len(H)))

    def model(s, m):
        if m not in s.M:
            q = json.load(open('%s/phys/%s' % (s.work, s.I[m]['file']))); at = s.I[m]['attrs']; hard = lambda h: not passes(at[h['a']] if h.get('a', 0) < len(at) else None)
            s.M[m] = dict(T=np.array(q['T'], float).reshape(-1, 3, 3), H=[planes(h['v']) for h in q['H'] if hard(h) and len(h['v']) > 3], MT=np.concatenate([np.array(h['v'], float)[np.array(h['i'], int).reshape(-1, 3)] for h in q['M'] if hard(h) and h['i']] or [np.zeros((0, 3, 3))])); s.M[m]['H'] = [h for h in s.M[m]['H'] if h]
        return s.M[m]

    def placed(s, i, m, d, o, a, k):
        q = s.model(m); R, k, o = rot(a), np.array(k), np.array(o); f = lambda v: (v * k) @ R.T + o; H = []
        solid = d.get('solid', '6') != '0' and 'player' not in (d.get('interactExclude') or '')
        for e, v, t in q['H']:
            v2 = f(v); t2 = f(t.reshape(-1, 3)).reshape(-1, 3, 3); n = e[:, :3] / k @ R.T; L = np.linalg.norm(n, axis=1, keepdims=True); n = n / L; H.append((np.c_[n, -(n * f(-e[:, :3] * e[:, 3:])).sum(1)], v2, t2))
        T = f(q['T'].reshape(-1, 3)).reshape(-1, 3, 3); lo, hi = (T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0)) if len(T) else (o, o)
        return dict(i=i, m=m, d=d, o=o, a=a, k=k, T=T, H=H, MT=f(q['MT'].reshape(-1, 3)).reshape(-1, 3, 3), solid=solid, lo=lo, hi=hi)

    def floor(s, x, y, z):
        """the highest floor under z + 30 at x, y"""
        best = -1e9
        for T, B in ((s.T, s.TB), (s.MT, s.MB)):
            i = B.near((x, y), (x, y))
            if not i: continue
            t = T[i]; a, b, c = t[:, 0], t[:, 1], t[:, 2]; den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); den = np.where(np.abs(den) < 1e-6, 1e9, den); u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / den; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / den; w = 1 - u - v
            ok = (u >= 0) & (v >= 0) & (w >= 0) & (np.abs(den) < 1e8); zz = (u * a[:, 2] + v * b[:, 2] + w * c[:, 2])[ok]; zz = zz[zz < z + 30]; best = max(best, zz.max()) if len(zz) else best
        return best

    def cover(s, P, skip=-1, near=NEAR):
        """True for every point that something stops a man at"""
        lo, hi = P.min(0) - near, P.max(0) + near; d = np.full(len(P), 1e9)
        for k in s.HB.near(lo, hi):
            j, h = s.H[k]
            if j != skip: d = np.minimum(d, (P @ h[0][:, :3].T + h[0][:, 3]).max(1))
        for T, B in ((s.T, s.TB), (s.MT, s.MB)):
            i = np.array(B.near(lo, hi), int)
            if len(i): t = T[i]; i = i[(t.max(1) >= lo).all(1) & (t.min(1) <= hi).all(1)]; w = d > near; w.any() and len(i) and d.__setitem__(w, np.minimum(d[w], tri_dist(P[w], T[i])))
        return d <= near

    def reach(s, P, z):
        """may a man stand where he would cut into these points? His box (32 x 32, 54 high when he ducks) is tried round them: inside the play line, on a floor at about this height, in nothing solid. The nav mesh knows only where bots go, so it is a yes but never a no"""
        c = P.mean(0)
        if s.edge is not None and not s.inside(c[0], c[1]): return False
        if s.nav:
            lo, hi = P[:, :2].min(0) - 26, P[:, :2].max(0) + 26; k = (s.nlo[:, 0] < hi[0]) & (s.nhi[:, 0] > lo[0]) & (s.nlo[:, 1] < hi[1]) & (s.nhi[:, 1] > lo[1]) & (s.nlo[:, 2] < z + 40) & (s.nhi[:, 2] > z - 40)
            if k.any(): return True
        g = np.array([(x, y, h) for x in (-13, 0, 13) for y in (-13, 0, 13) for h in (22, 38, 54)], float)
        for q in P[:: max(1, len(P) // 8)]:
            for a in np.arange(8) * math.pi / 4:
                x, y = q[0] + 14 * math.cos(a), q[1] + 14 * math.sin(a); f = s.floor(x, y, z)
                if abs(f - z) < 30 and not s.cover(g + (x, y, f), near=1.5).any(): return True
        return False

    def inside(s, x, y):
        n = len(s.edge); c = False
        for i in range(n):
            (x1, y1), (x2, y2) = s.edge[i], s.edge[i - 1]
            if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1: c = not c
        return c

    def through(s, p):
        """what of this prop a man walks through: None, or dict(...)"""
        T = p['T']
        if not len(T): return None
        c = (p['lo'] + p['hi']) / 2; z = s.floor(c[0], c[1], p['lo'][2]); z = z if z > -1e8 and p['lo'][2] - z < 200 else min((s.floor(p['lo'][0] if a else p['hi'][0], p['lo'][1] if b else p['hi'][1], p['lo'][2]) for a in (0, 1) for b in (0, 1)), key=lambda v: abs(v - p['lo'][2]))
        if z < -1e8 or p['lo'][2] > z + 60 or p['hi'][2] < z + LOW: return None
        k = (T[:, :, 2].max(1) > z + LOW) & (T[:, :, 2].min(1) < z + HIGH); P = samples(T[k], 4.0) if k.any() else np.zeros((0, 3)); P = P[(P[:, 2] > z + LOW) & (P[:, 2] < z + HIGH)]
        if len(P) < 4: return None
        c = s.cover(P); q = P[~c]
        if len(q) < 3: return dict(z=z, share=0.0)
        R = rot((0, -p['a'][1], 0)); w = (q @ R.T); a, b = np.percentile(w, 3, axis=0), np.percentile(w, 97, axis=0); s_ = b - a; top = float(q[:, 2].max() - z); full = (p['hi'] - p['lo'])[2]
        return dict(z=float(z), share=round(float((~c).mean()), 3), size=[round(float(v), 1) for v in s_], top=round(top, 1), reach=s.reach(q, z), bump=bool((min(s_[0], s_[1]) > 14 and max(s_[0], s_[1]) > 20 and s_[2] > 5) or (s_[2] > 36 and top > 40) or (max(s_[0], s_[1]) > 30 and top > 28 and s_[2] > 8)))

    def air(s, p):
        """how far its hulls stand off what one sees, at a man's heights, from outside: [(depth 95 %, share of the hull faces)]"""
        if not p['H'] or not len(p['T']): return None
        z = p['lo'][2]; out = []; far = 0; n = 0
        for e, v, t in p['H']:
            P = samples(t, 5.0, 160); P = P[(P[:, 2] > z + 4) & (P[:, 2] < z + 76)]
            if not len(P): continue
            T = p['T']; k = (T.max(1) > P.min(0) - 40).all(1) & (T.min(1) < P.max(0) + 40).all(1); d = tri_dist(P, T[k]) if k.any() else np.full(len(P), 99.0); far += (d > FAR).sum(); n += len(P); out.append(d)
        if not n: return None
        d = np.minimum(np.concatenate(out), 99); return dict(deep=round(float(np.percentile(d, 95)), 1), share=round(far / n, 3))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('vmap'); ap.add_argument('--out', default='F:/CS2Offload/coldfront_r2_20270101/solid/audit'); ap.add_argument('--vpk'); ap.add_argument('--game'); a = ap.parse_args()
    A = Audit(a.vmap, a.out, a.vpk, a.game, edge=json.load(open(HERE + '/../data/layout_blockout.json', encoding='utf8'))['boundary']); rows = []; seen = {}; import time; t0 = time.time()
    for n, p in enumerate(A.P):
        if n % 500 == 0: print('%5d of %d, %.0f s' % (n, len(A.P), time.time() - t0), flush=True)
        q = A.through(p)
        if q and q.get('bump'): rows.append(dict(model=p['m'], cls=p['d']['classname'], name=p['d'].get('targetname', ''), at=[round(float(v), 1) for v in p['o']], yaw=round(p['a'][1], 1), scale=[round(float(v), 3) for v in p['k']], solid=p['d'].get('solid'), exclude=p['d'].get('interactExclude', ''), hulls=len(p['H']) + (1 if len(p['MT']) else 0), **q))
        if p['solid'] and p['m'] not in seen: seen[p['m']] = A.air(p)
    json.dump(rows, open(a.out + '/through.json', 'w'), indent=0); G = collections.defaultdict(list); [G[r['model']].append(r) for r in rows if r['reach']]
    S = [dict(model=m, places=len(v), solid=sorted({r['solid'] for r in v}), hulls=v[0]['hulls'], bare=round(float(np.mean([r['share'] for r in v])), 2), size=np.median([r['size'] for r in v], 0).round(0).tolist(), top=round(float(np.median([r['top'] for r in v])))) for m, v in sorted(G.items())]
    json.dump(dict(through=S, air={m: q for m, q in sorted(seen.items()) if q and q['share'] > .1}), open(a.out + '/solid.json', 'w'), indent=0)
    print('%d places a man walks through (%d out of reach), %d models; %d models with hulls in the air' % (sum(r['reach'] for r in rows), sum(not r['reach'] for r in rows), len(S), sum(1 for q in seen.values() if q and q['share'] > .1)))
    for r in S: print('%-86s %4d  solid %-6s hulls %2d  bare %.2f  %s top %d' % (r['model'][7:], r['places'], ','.join(r['solid']), r['hulls'], r['bare'], 'x'.join('%d' % v for v in r['size']), r['top']))


if __name__ == '__main__': main()
