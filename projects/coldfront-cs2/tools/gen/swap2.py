"""swap2.py: puts the new models of round 2 in the place of the old blocks and props of mg_coldfront, after the list D:/work/warfare4/reports/crude_list.json (tools/crude_list.py). Where a new model is not on this PC the old thing stays.

  in the generator     last part of extras.py: build(C). With no kit in KITS nothing happens and the map is the same as before, byte for byte
  on a finished map    python tools/gen/swap2.py map <in.vmap> <out.vmap> [--keys <its folder>/keys.json] [--dry]      a minute instead of a generation; the generator writes keys.json beside the map (names of its nodes)
  the kits             python tools/gen/swap2.py build street rail ... [--mesh] [--jobs N]     fetches branch cloud/cf2-<kit> and runs its build.py into KITS/<kit> (street and the like without embreex: tools/rayshim does the rays)
                       python tools/gen/swap2.py have            what of the list is there, row by row
KITS = $CF_KITS or F:/CS2Offload/coldfront_r2_20270101/kits/ready: one folder a kit, each in addon form (models/, materials/). tools/own_addon.py stages the same folders.

Which model: `round2` of the row when it is there, else all of `replace` (kits of December, stock props), else nothing. What a row takes out: the named nodes of the generator with everything under them (`keys`), or a prop (`model` near a place, `models` wherever they stand).
What is kept: the place as it is in THIS map (not the one in the list), the yaw, the slope, the player clip of the piece (so men slide along the same plain box), C.solid, name and class of things that break, lights. What is checked before: the new model has a hull
when the old thing stopped a man; as cover it is as high as the old one or a standing man's eye (6 u), made larger by 15 % at most; it does not stand out of the old box by more than 16 u. A row that fails stays old and says why. Report: <out>/swap2.json.
Snow: what winter.py had laid on the old thing goes with it; parts of December have none of their own and get a soft sheet on all that lies open to the sky. Parts of December's border kit bring world meshes of their own (<part>.json beside the model): they are written too. AI-generated (Claude) for skink52."""
import argparse, collections, fnmatch, glob, json, math, os, re, subprocess, sys, time
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.dirname(os.path.dirname(HERE)); REPO = os.path.dirname(os.path.dirname(ROOT))
if __name__ == '__main__': sys.path[:0] = [HERE, ROOT + '/tools', REPO + '/create', REPO + '/tools']
import numpy as np
LIST = os.environ.get('CF_CRUDE', 'D:/work/warfare4/reports/crude_list.json'); KITS = os.environ.get('CF_KITS', 'F:/CS2Offload/coldfront_r2_20270101/kits/ready').replace('\\', '/')
HIGH, WIDE, MOST, EYE = 6.0, 16.0, 1.15, 66.0                          # higher than EYE it hides a standing man whatever it is
GROUPS = ('cover', 'railcars', 'props', 'landmarks', 'canopy', 'wall')           # a prop that is a piece of one of these goes with the whole piece
ALSO = {'railcars': ('rail_extra/%s',)}                                  # what other passes hang on it
SNOW = 'materials/coldfront/winter/cf_w_snow.vmat'; FREE = re.compile(r'/(border|market|rail)/')                             # drawn in their place, for the layout's own box: no check of the box


def roots(): return sorted(d.replace('\\', '/') for d in glob.glob(KITS + '/*') if os.path.isdir(d + '/models'))


class Stock:
    """is a model there, how large is it, has it a hull"""
    def __init__(self, pak=None): self.R = roots(); self.pak = pak; self.f = {}

    def file(self, m): return next((r + '/' + m for r in self.R if os.path.exists(r + '/' + m)), None)

    def has(self, m):
        if self.file(m): return True
        if m.startswith(('models/coldfront/', 'models/cf/')): import solids; return any(os.path.exists(r + '/' + m[len(p):]) for r, p in solids._roots() if m.startswith(p))
        if self.pak is None: import ctx; self.pak = ctx.pak_listing()
        return m in self.pak

    def facts(self, m):
        import solids
        if m not in self.f: self.f[m] = solids.facts(m)
        return self.f[m]

    def world(self, m):
        """closed solids of a part that is partly world mesh"""
        p = self.file(m); p = p and p[:-5] + '.json'
        if not p or not os.path.exists(p): return []
        j = json.load(open(p)); return j if isinstance(j, list) else j.get('world', []) + [dict(q, layer='deco') for q in j.get('sheets', [])]


# ---------------------------------------------------------------- the map, while it is made or read again
class Map:
    """nodes = list of elements (changed in place), key = name of a node in the generator"""
    def __init__(self, nodes, keys, G, ground, d): self.at = {o['id']: o['at'] for k in ('cover', 'canopies', 'railcars', 'landmarks', 'props') for o in d.get(k, ()) if 'at' in o and 'id' in o}; self.nodes, self.keys, self.G, self.ground = nodes, keys, G, ground; self.by = {id(e): k for k, e in keys.items()}; self.gone = set(); self.new = []

    def props(self, e):
        try: return self.G.props_of(e) if e.type == 'CMapEntity' else None
        except Exception: return None

    def under(self, pat):
        """{key: node} of a name and all that hangs under it; * in the last word stands for several names"""
        if '*' in pat: return {k: e for k, e in self.keys.items() if id(e) not in self.gone and fnmatch.fnmatch('/'.join(k.split('/')[:pat.count('/') + 1]), pat)}
        return {k: e for k, e in self.keys.items() if id(e) not in self.gone and (k == pat or k.startswith((pat + '/', pat + '#')))}

    def drop(self, e): self.gone.add(id(e)); self.new = [q for q in self.new if q is not e]

    def finish(self): self.nodes[:] = [e for e in self.nodes if id(e) not in self.gone] + self.new


def stream(d, part, name): return next((np.array(s.get('data')) for s in d.get(part).get('streams') if s.get('semanticName') == name), None)


def bounds(M, e):
    """corners of a mesh node, None for an entity"""
    d = e.get('meshData') if e.type == 'CMapMesh' else None; v = stream(d, 'vertexData', 'position') if d is not None else None; return v.astype(float).reshape(-1, 3) + np.array(e.get('origin'), float) if v is not None and len(v) else None


def tris(e):
    """triangles of a mesh node (fans: the ground's faces are convex)"""
    d = e.get('meshData'); p = bounds(None, e); vi, nx, T = d.get('edgeVertexIndices'), d.get('edgeNextIndices'), []
    for e0 in d.get('faceEdgeIndices'):
        q, k = [vi[e0]], nx[e0]
        while k != e0: q.append(vi[k]); k = nx[k]
        T += [p[[q[0], q[i], q[i + 1]]] for i in range(1, len(q) - 1)]
    return T


def mats(e):
    d = e.get('meshData') if e.type == 'CMapMesh' else None; return [m.split('/')[-1][:-5] for m in (d.get('materials') if d is not None else None) or ()]


def clip(e): m = mats(e); return bool(m) and all(q.startswith('tools') for q in m)


def turned(p, yaw): a = math.radians(yaw); c, s = math.cos(a), math.sin(a); return p[0] * c - p[1] * s, p[0] * s + p[1] * c


def slope(M, at, yaw, L, W):
    """ground under a footprint: (pitch, roll, height at its middle). Steeper than 14 degrees or broken: it stands upright on the lowest corner"""
    h = [M.ground(*(np.array(at[:2]) + turned(q, yaw))) for q in ((L / 2, 0), (-L / 2, 0), (0, W / 2), (0, -W / 2), (0, 0))]
    if max(h) - min(h) < 1.5: return 0.0, 0.0, min(h)
    u, v = (h[0] - h[1]) / max(L, 1), (h[2] - h[3]) / max(W, 1)
    if max(abs(u), abs(v)) > .25 or abs((h[0] + h[1]) / 2 - h[4]) > 5 or abs((h[2] + h[3]) / 2 - h[4]) > 5: return 0.0, 0.0, min(h)
    return -math.degrees(math.atan(u)), math.degrees(math.atan(v)), (h[0] + h[1] + h[2] + h[3]) / 4


# ---------------------------------------------------------------- snow: the old thing's goes with it, what has none gets its own
SNOWY = ('winter/town/', 'winter/cap/')                                  # winter.py keeps the snow of many things in one mesh a tile


def islands(d):
    """[(faces, corners)] of a mesh: pieces that hang together"""
    vi, nx = d.get('edgeVertexIndices'), d.get('edgeNextIndices'); F = []
    for e0 in d.get('faceEdgeIndices'):
        q, k = [vi[e0]], nx[e0]
        while k != e0: q.append(vi[k]); k = nx[k]
        F.append(q)
    p = list(range(len(d.get('vertexEdgeIndices'))))
    def root(a):
        while p[a] != a: p[a] = p[p[a]]; a = p[a]
        return a
    for q in F:
        for a in q[1:]: p[root(a)] = root(q[0])
    C = collections.defaultdict(lambda: ([], set()))
    for i, q in enumerate(F): c = C[root(q[0])]; c[0].append(i); c[1].update(q)
    return list(C.values())


def cut(e, gone):
    """takes whole islands (corner numbers) out of a mesh node; False when nothing is left"""
    d = e.get('meshData'); n = len(d.get('vertexEdgeIndices')); keep = np.ones(n, bool); keep[list(gone)] = False
    if not keep.any(): return False
    A = {k: np.array(d.get(k), int) for k in ('vertexEdgeIndices', 'vertexDataIndices', 'edgeVertexIndices', 'edgeOppositeIndices', 'edgeNextIndices', 'edgeFaceIndices', 'edgeDataIndices', 'edgeVertexDataIndices', 'faceEdgeIndices', 'faceDataIndices')}
    he = keep[A['edgeVertexIndices']]; fc = he[A['faceEdgeIndices']]; new = lambda m: np.where(m, np.cumsum(m) - 1, -1); nv, ne, nf = new(keep), new(he), new(fc); put = lambda k, v: d.attr(k).__setitem__(2, [int(x) for x in v])
    def data(part, used):
        """rows of a table that are still named, and their new numbers"""
        s = d.get(part); m = np.zeros(int(s.get('size')), bool); m[used[used >= 0]] = True; i = np.nonzero(m)[0]; s.attr('size')[2] = int(len(i))
        for q in s.get('streams'): v = q.get('data'); q.attr('data')[2] = [v[j] for j in i]
        return new(m)
    vd, ed, cd, fd = A['vertexDataIndices'][keep], A['edgeDataIndices'][he], A['edgeVertexDataIndices'][he], A['faceDataIndices'][fc]; sub = d.get('subdivisionData'); lv = sub.get('subdivisionLevels') if sub is not None else None
    if lv is not None and len(lv) == len(he): sub.attr('subdivisionLevels')[2] = [lv[j] for j in np.nonzero(he)[0]]
    put('vertexEdgeIndices', ne[A['vertexEdgeIndices'][keep]]); put('edgeVertexIndices', nv[A['edgeVertexIndices'][he]]); put('edgeOppositeIndices', ne[A['edgeOppositeIndices'][he]]); put('edgeNextIndices', ne[A['edgeNextIndices'][he]]); f = A['edgeFaceIndices'][he]; put('edgeFaceIndices', np.where(f < 0, -1, nf[np.maximum(f, 0)])); put('faceEdgeIndices', ne[A['faceEdgeIndices'][fc]])
    put('vertexDataIndices', data('vertexData', vd)[vd]); put('edgeDataIndices', data('edgeData', ed)[ed]); put('edgeVertexDataIndices', np.where(cd < 0, -1, data('faceVertexData', cd)[np.maximum(cd, 0)])); put('faceDataIndices', data('faceData', fd)[fd]); return True


def unsnow(M, go):
    """the snow that winter.py laid on these nodes. -> number of islands"""
    import solid_audit as SA
    B = [(q, bounds(M, q)) for q in go if q.type == 'CMapMesh']; B = [(q, v) for q, v in B if v is not None]; n = 0
    if not B: return 0
    lo, hi = np.min([v.min(0) for _, v in B], 0) - 6, np.max([v.max(0) for _, v in B], 0) + (6, 6, 16); T = None
    for k, e in M.keys.items():
        if not k.startswith(SNOWY) or id(e) in M.gone: continue
        V = bounds(M, e)
        if V is None or (V.min(0) > hi).any() or (V.max(0) < lo).any(): continue
        out = set()
        for F, c in islands(e.get('meshData')):
            p = V[list(c)]
            if (p < lo).any() or (p > hi).any(): continue
            if T is None: T = np.array([t for q, _ in B for t in tris(q)], float)
            if (SA.tri_dist(p, T) < 11).mean() > (.6 if len(p) < 9 else .35): out |= c; n += 1
        if out and not cut(e, out): M.drop(e)
    return n


def skin(T, m):
    """triangles of the finest mesh of one of our models, from its source"""
    p = T.file(m); t = open(p, encoding='utf8', errors='replace').read() if p else ''; f = re.search(r'filename = "([^"]+?_lod0\.smd)"', t); P = []
    if not f: return None
    for l in open(os.path.dirname(p) + '/' + f[1].split('/')[-1], encoding='utf8', errors='replace'):
        q = l.split()
        if len(q) >= 9:
            try: P.append((-float(q[2]), float(q[1]), float(q[3])))
            except ValueError: pass
    return np.array(P).reshape(-1, 3, 3)


def snow(M, T, name, m, at, ang, scale):
    """a part of December has no snow: a soft sheet over all that lies open to the sky, 3 to 4 u thick, thin at its rim"""
    import ctx as X, vmesh, solids
    if not FREE.search(m) or 'snow' in open(T.file(m), encoding='utf8', errors='replace').read() or re.search(r'tt_|crossing_hut', m): return 0
    sys.path.append(ROOT + '/tools/rayshim'); from embreex.rtcore_scene import EmbreeScene
    W = [(np.array([q['verts'][i] for i in (f[0], f[j], f[j + 1])], float)) for q in T.world(m) for f in q['faces'] for j in range(1, len(f) - 1)]; S = skin(T, m); S = [s for s in (S, np.array(W).reshape(-1, 3, 3) if W else None) if s is not None and len(s)]
    if not S: return 0
    S = np.concatenate(S); s = EmbreeScene(); s.add(S); lo, hi = S.min((0, 1)), S.max((0, 1)); w = hi[:2] - lo[:2]; c = 7.0 if w.min() < 70 else 11.0; n = [max(3, int(math.ceil(v / c)) + 1) for v in w]; x, y = (np.linspace(lo[i] + .6, hi[i] - .6, n[i]) for i in (0, 1)); X_, Y_ = np.meshgrid(x, y, indexing='ij')
    O = np.c_[X_.ravel(), Y_.ravel(), np.full(X_.size, hi[2] + 50)]; r = s.run(O, np.broadcast_to(np.array((0, 0, -1.0)), O.shape), output=1); g = np.cross(S[:, 1] - S[:, 0], S[:, 2] - S[:, 0]); g = np.abs(g[:, 2]) / np.maximum(np.linalg.norm(g, axis=1), 1e-9); k = r['primID']; Z = (hi[2] + 50 - r['tfar']).reshape(X_.shape); ok = ((k >= 0) & (g[np.maximum(k, 0)] > .55)).reshape(X_.shape) & (Z > max(24, lo[2] + .45 * (hi[2] - lo[2])))
    from scipy import ndimage as ndi
    q = ok[:-1, :-1] & ok[1:, :-1] & ok[:-1, 1:] & ok[1:, 1:]; z = np.stack([Z[:-1, :-1], Z[1:, :-1], Z[1:, 1:], Z[:-1, 1:]]); q &= np.ptp(z, 0) < 1.15 * c; L, N = ndi.label(q); size = ndi.sum(q, L, range(1, N + 1)) if N else []; q &= np.isin(L, [i + 1 for i, v in enumerate(size) if v >= 5])
    if not q.any(): return 0
    u = np.zeros(ok.shape, bool); deep = np.ones(ok.shape, bool)
    for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)): u[a:a + q.shape[0], b:b + q.shape[1]] |= q
    for a, b in ((0, 0), (1, 0), (1, 1), (0, 1)): t_ = np.zeros(ok.shape, bool); t_[a:a + q.shape[0], b:b + q.shape[1]] = q; deep &= t_
    R = solids.rot(ang); ix = np.cumsum(u.ravel()).reshape(u.shape) - 1; i, j = np.nonzero(u); h = np.where(deep[i, j], 3.2 + .7 * np.sin(x[i] * .061 + at[0]) + .6 * np.sin(y[j] * .083 + at[1] + x[i] * .03), .45); P = (np.c_[x[i], y[j], Z[i, j] + h] * scale) @ R.T + np.array(at, float); F = [[int(ix[a, b]), int(ix[a + 1, b]), int(ix[a + 1, b + 1]), int(ix[a, b + 1])] for a, b in zip(*np.nonzero(q))]
    uv = lambda p: (p[0] / 192, p[1] / 192); V = P.round(3).tolist(); e = vmesh.mesh_node(vmesh.polymesh_open(V, F, [SNOW] * len(F), uvs=[[uv(V[a]) for a in f] for f in F], smooth=80.0), X.GROUP, key='swap2/%s/snow' % name, attach=False, **X.LAYERS['deco']); M.new.append(e); return len(F)


# ---------------------------------------------------------------- a row
def choose(T, e):
    """('round2', models) or ('now', pieces) or (None, why)"""
    r = e.get('round2') or {}; L = [m for m in r.get('models') or [r.get('model') or ''] if m.endswith('.vmdl') and T.has(m)]
    miss = [q['model'] for q in e.get('replace') or () if not T.has(q['model'])]
    if e.get('replace') and not miss and (not L or L[0] in [q['model'] for q in e['replace']]): return 'now', e['replace']          # the same part of the depot or the crossing: `replace` has its exact place
    if L: return 'round2', L
    if miss:
        return None, 'not here: ' + ', '.join(sorted({m.split('/')[-1][:-5] for m in miss} | ({r['model'].split('/')[-1][:-5]} if r.get('model') else set())))
    return None, 'no model yet (%s)' % (r.get('model') or e.get('note') or '?').split('/')[-1][:60]


def entity(M, name, model, at, ang, scale, solid, like=None, **kv):
    """prop_static as ctx.prop makes it, or the same class, name and keys as the thing `like` it stands for"""
    import ctx as X, vmaplib
    q = M.props(like) if like is not None else None; k = dict(model=model, solid='6' if solid else '0', bakelighting='0', skin='default'); cls = 'prop_static'
    if q is not None:
        k.update({n: q.get(n) for n in ('disableshadows', 'fademindist', 'fademaxdist', 'targetname') if q.get(n)})
        if q.get('targetname'): cls = 'prop_dynamic'; k = {n: v for n, v in k.items() if n != 'bakelighting'}; k.update(spawnflags='0', PerformanceMode='PM_NORMAL', BreakableContentsType='BC_DEFAULT', interactExclude='' if solid else 'player,npc')
    k.update(kv); e = X.P.entity(cls, tuple(round(float(v), 3) for v in at), tuple(round(float(v), 3) for v in ang), group=X.GROUP, strict=True, **{a: str(v) for a, v in k.items()}); vmaplib.set_key(e, 'ent/swap2/' + name, X.GROUP); vmaplib.new_children.remove(e) if e in vmaplib.new_children[-3:] else None
    if np.ndim(scale) or abs(scale - 1) > 1e-4: e.attr('scales')[2] = tuple(map(float, scale)) if np.ndim(scale) else (float(scale),) * 3
    M.new.append(e); return e


def shell(M, name, L, at, yaw):
    """the world meshes of a December part"""
    import ctx as X, vmesh, vmaplib
    R = np.array(((math.cos(math.radians(yaw)), -math.sin(math.radians(yaw)), 0), (math.sin(math.radians(yaw)), math.cos(math.radians(yaw)), 0), (0, 0, 1)))
    for i, q in enumerate(L):
        m = vmesh.polymesh_open((np.array(q['verts'], float) @ R.T + np.array(at, float)).round(4).tolist(), q['faces'], q['mats'], uvs=q.get('uvs')); n = vmesh.mesh_node(m, X.GROUP, key='swap2/%s/w%d' % (name, i), attach=False, **X.LAYERS[q.get('layer') if q.get('layer') in X.LAYERS else 'world']); M.new.append(n)


def stands(T, m, s=1.0): f = T.facts(m); k = np.broadcast_to(np.array(s, float), 3); return (None, None) if not f else (np.array(f['lo']) * k, np.array(f['hi']) * k)


def fit(T, e, m, size):
    """scale and quarter turn for a new model that takes the box of a piece of cover, or why not"""
    lo, hi = stands(T, m)
    if lo is None: return None, 'size of %s is not known' % m.split('/')[-1]
    f = T.facts(m); L, W, H = size; n = hi - lo; turn = 90 if (n[0] > n[1] * 1.15) != (L > W * 1.15) and abs(n[0] - n[1]) > 12 and abs(L - W) > 12 else 0
    if FREE.search(m): return (1.0, turn), None
    if not f['hulls'] and not T.world(m): return None, 'it has no hull'
    top = f['hhi'][2] if f.get('hhi') else hi[2]; need = min(H, EYE) - HIGH; k = 1.0 if top >= need else (need + 1) / top
    if k > MOST: return None, 'too low for this cover: %d u, was %d' % (top, H)
    a, b = (n[1], n[0]) if turn else (n[0], n[1]); o = max(a * k - L, b * k - W) / 2
    if o > WIDE: return None, 'too large: %d x %d, the place is %d x %d' % (a * k, b * k, L, W)
    return (round(k, 3), turn), None


def hides(T, L, box):
    """do these pieces together still hide a man behind this piece of cover? None or why not"""
    if any(FREE.search(q['model']) for q in L): return None
    P = []; yaw = box.get('yaw') or 0
    for q in L:
        lo, hi = stands(T, q['model'], q['scale'])
        if lo is None: return 'size of %s is not known' % q['model'].split('/')[-1]
        P += [(*turned(np.array(turned((x, y), q['yaw'])) + np.array(q['at'][:2]) - np.array(box['at'][:2]), -yaw), z + q['at'][2]) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    P = np.array(P); z0 = min(q['at'][2] for q in L); top, l = P[:, 2].max() - z0, np.ptp(P[:, 0])
    if top < min(box['h'], EYE) - HIGH: return 'too low for this cover: %d u, was %d' % (top, box['h'])
    return 'too short for this cover: %d u, was %d' % (l, box['size'][0]) if l < .66 * box['size'][0] else None


def group_of(M, k):
    p = k.split('/')
    if p[0] == 'ent': p = p[1:]
    return '/'.join(p[:2]) if p[0] in GROUPS and len(p) > 1 else None


def row(M, T, e, n, log):
    """one row of the list. -> number of things swapped"""
    t = e['take']; what, L = choose(T, e); out = 0
    if not what: log(e, 'old', L); return 0
    # the old things: [(name, [nodes that go], at, yaw, size or None, prop)]
    olds = []
    if 'keys' in t:
        K = {k: q for p in t['keys'] for k, q in {**M.under(p), **{k[4:]: q for k, q in M.under('ent/' + p).items()}}.items()}
        if t['keys'][0].endswith('*'): S = collections.defaultdict(dict); [S['/'.join(k.split('/')[:2])].update({k: q}) for k, q in K.items()]
        else: S = {t['keys'][0]: K}
        for k, N in S.items():
            go = [q for q in N.values() if not clip(q)]
            for p in ALSO.get(k.split('/')[0], ()): go += list({**M.under(p % k.split('/')[1]), **M.under('ent/' + p % k.split('/')[1])}.values())
            if go: olds.append((k, go, None))
    else:
        want = {m.lower() for m in t.get('models') or [t['model']]}; P = [(k, q, M.props(q)) for k, q in M.keys.items() if id(q) not in M.gone and q.type == 'CMapEntity']; P = [(k, q, p) for k, q, p in P if p is not None and (p.get('model') or '').lower() in want and (p.get('classname') or '').startswith('prop_')]
        if 'near' in t: P = sorted((math.dist(q.get('origin')[:2], t['near'][:2]) + abs(q.get('origin')[2] - t['near'][2]), k, q, p) for k, q, p in P)[:1]; P = [(k, q, p) for d, k, q, p in P if d < 90]
        for k, q, p in sorted(P, key=lambda v: v[0]):
            g = group_of(M, k); go = [q]
            if g and t.get('whole'): go = [v for p_ in [g] + [a % g.split('/')[1] for a in ALSO.get(g.split('/')[0], ())] for v in {**M.under(p_), **M.under('ent/' + p_)}.values() if not clip(v)]
            olds.append((g if t.get('whole') and g else k, go, q))
    if not olds: log(e, 'gone', 'the old thing is not in this map (moved, or taken by another pass)'); return 0
    for i, (k, go, prop) in enumerate(olds):
        if prop is not None: at, ang, sc = tuple(prop.get('origin')), tuple(prop.get('angles')), tuple(prop.get('scales'))
        elif e.get('box') and e['box'].get('at'): at, ang, sc = (*M.at.get(e['id'].split('/')[-1], e['box']['at']), None), (0, e['box'].get('yaw') or 0, 0), (1, 1, 1)
        else:
            V = [v for v in (bounds(M, q) for q in go) if v is not None]; V = np.concatenate(V) if V else None; c = (V.min(0) + V.max(0)) / 2 if V is not None else e.get('at'); at, ang, sc = (float(c[0]), float(c[1]), None), (0, e.get('yaw') or 0, 0), (1, 1, 1)
        nm = re.sub(r'^ent/', '', k); made = []
        if what == 'now':                                                                  # December kit and stock: places of their own, moved with the thing when it has moved
            was = (e.get('at') if prop is not None else (e.get('box') or {}).get('at')) or at; d = (at[0] - was[0], at[1] - was[1])
            d = d if math.hypot(*d) > .6 else (0, 0)
            if k.startswith('railcars/') and 'shunter' not in k: zs = [M.ground(*at[:2])] * len(L)                     # the list knows a flat bank only
            elif any(FREE.search(q['model']) for q in L): zs = [q['at'][2] if e.get('drawn', True) else M.ground(*q['at'][:2]) for q in L]
            else: g = M.ground(*at[:2]) if prop is None else at[2]; b = e['at'][2]; zs = [q['at'][2] - b + g for q in L]
            bad = next((q['model'] for q in L if not (T.facts(q['model']) or {}).get('hulls') and not T.world(q['model']) and '/interior' not in q['model']), None) if e['what'] != 'prop' and len(L) == 1 else None
            if bad: log(e, 'old', '%s has no hull' % bad.split('/')[-1]); continue
            bad = hides(T, L, e['box']) if e.get('box') and e['box'].get('h') and e['what'] == 'mesh' and not k.startswith('canopy') else None
            if bad: log(e, 'old', '%s: %s' % (L[0]['model'].split('/')[-1][:-5], bad)); continue
            for j, (q, z) in enumerate(zip(L, zs)):
                f = T.facts(q['model']) or {}; p = (q['at'][0] + d[0], q['at'][1] + d[1], z); made.append(entity(M, '%s_%d' % (nm, j), q['model'], p, (q.get('pitch', 0), q['yaw'], q.get('roll', 0)), q['scale'], bool(f.get('hulls')))); shell(M, '%s_%d' % (nm, j), T.world(q['model']), p, q['yaw']); snow(M, T, '%s_%d' % (nm, j), q['model'], p, (0, q['yaw'], 0), q['scale'])
            new = [q['model'] for q in L]
        else:
            m = L[i % len(L)]; f = T.facts(m) or {}; r = e['round2']; s, turn, tilt = r.get('scale', 1.0), r.get('turn', 0), (ang[0], ang[2]); yaw = ang[1]
            if r.get('anchor') == 'nest':                                                  # the arm of the lamp looks the way the old one did: from the pole to the bulb
                V = {q: np.concatenate([bounds(M, v) for k2, v in M.under(k).items() if k2.endswith('/' + q)]) for q in ('pole', 'glass')}; a, b = ((v.min(0) + v.max(0)) / 2 for v in (V['pole'], V['glass'])); at = (float(a[0]), float(a[1]), M.ground(*a[:2])); yaw = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + 90
            elif r.get('anchor') == 'back' and prop is not None:                           # from a cabinet that looks along +x to one whose back edge is y = 0
                of = T.facts(M.props(prop).get('model'))
                if not of: log(e, 'old', 'size of the old model is not known'); continue
                n0 = T.facts(m); dx, dy = turned((of['lo'][0] * sc[0], (of['lo'][1] + of['hi'][1]) / 2 * sc[1]), yaw); at = (at[0] + dx, at[1] + dy, at[2] + of['lo'][2] * sc[2]); w = (n0['hi'][0] - n0['lo'][0]) - (of['hi'][1] - of['lo'][1]) * sc[1]
                if w > 2 * WIDE: log(e, 'old', 'too wide by %d u for the place at the wall' % w); continue
            elif e.get('box') and e['box'].get('h'):
                ok, why = fit(T, e, m, (*e['box']['size'], e['box']['h']))
                if why: log(e, 'old', '%s: %s' % (m.split('/')[-1][:-5], why)); continue
                s, turn = ok[0], r.get('turn', ok[1]); here = r.get('yaw'); yaw = here if here is not None else ang[1] + turn; turn = 0; lo, hi = stands(T, m, s); a, b, z = (0, 0, 0) if FREE.search(m) else slope(M, at, yaw, hi[0] - lo[0], hi[1] - lo[1]); tilt = (a, b); z = M.ground(*at[:2]) if FREE.search(m) else z
                c = (lo + hi) / 2; off = turned(c[:2], yaw) if max(abs(c[:2])) > 10 and not FREE.search(m) else (0, 0); at = (at[0] - off[0], at[1] - off[1], z)          # a model whose origin is not its middle
            elif prop is None: at = (at[0], at[1], M.ground(*at[:2]))
            else: s = float(np.mean(sc)) * s if max(sc) - min(sc) < .02 and abs(np.mean(sc) - 1) < .12 else s                                 # a stand-in was stretched to its slot; the new one has its real size
            solid = bool(f.get('hulls')); old = M.props(prop) if prop is not None else None
            if not solid and old is not None and old.get('solid') == '6' and 'player' not in (old.get('interactExclude') or ''): log(e, 'old', '%s has no hull, the old one stopped a man' % m.split('/')[-1][:-5]); continue
            made.append(entity(M, nm, m, at, (tilt[0], (yaw + turn) % 360, tilt[1]), s, solid, like=prop)); shell(M, nm, T.world(m), at, yaw + turn); snow(M, T, nm, m, at, (tilt[0], yaw + turn, tilt[1]), s); new = [m]
        off = unsnow(M, go)
        for q in go: M.drop(q)
        out += 1; log(e, 'new', k, what=what, models=new, at=[round(float(v), 1) for v in made[0].get('origin')], yaw=round(float(made[0].get('angles')[1]), 1), scale=[round(float(v), 3) for v in made[0].get('scales')], out=len(go), snow_off=off)
    return out


def run(M, T, rows, say=print):
    """every row; -> report"""
    R = []; done = set()
    def log(e, state, text, **k): R.append(dict(group=e['group'], id=e['id'], kind=e['kind'], state=state, text=text, **k))
    for n, e in enumerate(rows):
        if e['do'] == 'keep' or e['do'].startswith('with ') or 'take' not in e: continue
        try: row(M, T, e, n, log)
        except Exception as x: log(e, 'old', 'FAILED %s: %s' % (type(x).__name__, x)); (sys.exc_info()[2] and os.environ.get('SWAP2_DEBUG')) and __import__('traceback').print_exc()
    M.finish(); c = collections.Counter(r['state'] for r in R); say('swap2: %d things have their new model, %d rows stay old, %d were not in the map' % (c['new'], c['old'], c['gone'])); why = collections.Counter(re.sub(r'\d+', '#', r['text'])[:70] for r in R if r['state'] == 'old' and not r['text'].startswith(('not here', 'no model')))
    if why: say('swap2: kept for a reason: ' + '; '.join('%s%s' % (k, ' x%d' % v if v > 1 else '') for k, v in why.most_common(12)))
    return R


# ---------------------------------------------------------------- in the generator
def build(C):
    import vmaplib
    G = C.G; pre = C.group + '/'; keys = {k[len(pre):]: e for k, e in vmaplib.keys_used.items() if k.startswith(pre)}
    with open(C.out + '/keys.json', 'w', encoding='utf8') as f: json.dump(sorted(keys), f)
    if not (getattr(C, 'own', False) and C.look == 'full' and roots() and os.path.exists(LIST)): C.note('swap2: no kit in %s, every old thing stays' % KITS); return
    M = Map(vmaplib.new_children, keys, G, C.surf, C.d); R = run(M, Stock(C.pak), json.load(open(LIST, encoding='utf8'))['rows'], C.note)
    for k, v in collections.Counter(M.props(e).get('classname') if e.type == 'CMapEntity' else 'mesh' for e in M.new).items(): C._count('swap2/' + k, v)
    with open(C.out + '/swap2.json', 'w', encoding='utf8') as f: json.dump(R, f, indent=1)


def check(C, vmaps):
    """swap2_*: for checks.py"""
    p = C.out + '/swap2.json'
    if not os.path.exists(p): return
    R = json.load(open(p, encoding='utf8')); bad = [r for r in R if r['text'].startswith('FAILED')]; yield 'swap2_rows: every row ran', not bad, '%d new, %d failed' % (sum(r['state'] == 'new' for r in R), len(bad)), '; '.join('%s %s' % (r['id'] or r['kind'], r['text'][:80]) for r in bad[:8])


# ---------------------------------------------------------------- on a finished map
def again(a):
    import ctx as X, vmaplib, dmx
    t = time.time(); d = dmx.DMX.load(a.src); w = X.G.world_of(d); kids = w.attr('children')[2]; names = json.load(open(a.keys or os.path.dirname(a.src) + '/keys.json')); vmaplib.new_children.clear(); vmaplib.keys_used.clear()
    by = {e.guid: e for e in X.G.walk_nodes(w)}; keys = {k: by[g] for k in names for g in [vmaplib.stable_id(X.GROUP, k)[0]] if g in by}; print('%d of %d names found in the map, %.0f s' % (len(keys), len(names), time.time() - t)); ids = [e.get('nodeID', 0) for e in X.G.walk_nodes(w)]; vmaplib.next_node[0] = max(ids) + 1
    # ground: the terrain's own triangles, from above
    T = []
    for k, e in keys.items():
        if k.startswith(('ground/', 'terrain')) and e.type == 'CMapMesh': T += tris(e)
    T = np.array(T, float).reshape(-1, 3, 3); lo, hi = T[:, :, :2].min(1), T[:, :, :2].max(1); print('%d triangles of ground' % len(T))
    def ground(x, y):
        i = np.nonzero((lo[:, 0] <= x) & (hi[:, 0] >= x) & (lo[:, 1] <= y) & (hi[:, 1] >= y))[0]; best = None
        for p, q, r in T[i]:
            n = np.cross(q - p, r - p)
            if n[2] <= 1e-6: continue
            b = [((v[0] - u[0]) * (y - u[1]) - (v[1] - u[1]) * (x - u[0])) for u, v in ((p, q), (q, r), (r, p))]
            if min(b) < -1e-3: continue
            z = p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) / n[2]; best = z if best is None else max(best, z)
        return 0.0 if best is None else float(best)
    M = Map(kids, keys, X.G, ground, json.load(open(X.LAYOUT, encoding='utf8'))); R = run(M, Stock(), json.load(open(a.list, encoding='utf8'))['rows']); json.dump(R, open((a.out or a.src) + '.swap2.json', 'w'), indent=1)
    for r in R:
        if a.verbose or r['state'] == 'new' or not r['text'].startswith(('not here', 'no model')): print('%-4s %3d %-24s %-26s %s %s' % (r['state'], r['group'], r['id'][:24], r['kind'][:26], r['text'][:90], ' '.join(m.split('/')[-1][:-5] for m in r.get('models', [])) + (' at %s yaw %s x%s' % (r['at'], r['yaw'], r['scale'][0]) if 'at' in r else '')))
    if not a.dry: X.G.rewrite_refs(d, (), ()); X.G.prune_refs(d.root); d.elements = [d.root]; d.save(a.out); print('written', a.out, '%.0f s' % (time.time() - t))


def strip(out):
    """a file that another source of ours holds already (December's border kit brings the house kit's pictures) goes: two different files of one name stop own_addon.py"""
    import own_addon as O
    for n, (d, *form) in O.SOURCES.items():
        if n == 'kits' or not os.path.isdir(d): continue
        gone = [os.remove(out + '/' + q) for q, _ in O.listing(n, d, *form)[0] if os.path.isfile(out + '/' + q)]
        if gone: print('  %d files left to the source `%s`' % (len(gone), n))


def kit(a):
    """branch -> KITS/<kit>"""
    src = os.path.dirname(KITS) + '/src'; ok = True
    for k in a.kits:
        branch, mod, env, form = {'street': ('cloud/cf2-street', 'street', 'CF_STREET_OUT', '{o}'), 'farm': ('cloud/cf2-farm', 'farm', 'CF_FARM_OUT', '{o}'), 'rail': ('cloud/cf2-rail', 'rail', 'RAIL_OUT', '{o}'), 'interiors': ('cloud/cf2-interiors', 'interiors', 'CF_INT_OUT', '{o}'), 'border': ('main', 'border', None, 'out'), 'market': ('main', 'market', None, 'out')}[k]
        d = '%s/%s' % (src, k); os.makedirs(d, exist_ok=True); subprocess.run(['git', 'fetch', '-q', '--all'], cwd=a.repo); z = subprocess.run(['git', 'archive', 'origin/' + branch, 'projects/coldfront-cs2/models', 'projects/coldfront-cs2/data'], cwd=a.repo, capture_output=True, check=True).stdout
        import io, tarfile; tarfile.open(fileobj=io.BytesIO(z)).extractall(d, filter='data'); m = '%s/projects/coldfront-cs2/models/%s' % (d, mod); out = '%s/%s' % (KITS, k)
        E = dict(os.environ, PYTHONPATH=ROOT + '/tools/rayshim', OMP_NUM_THREADS='2', CF_LAYOUT=ROOT + '/data/layout_blockout.json', CS2MAPPING=REPO, PYTHONDONTWRITEBYTECODE='1')
        if env: E[env] = out
        c = [sys.executable, 'build.py'] + (['--mesh'] if a.mesh and k == 'street' else []) + (['--jobs', str(a.jobs)] if k in ('street', 'farm') else []) + (['--layout', E['CF_LAYOUT']] if k == 'border' else []); print(k, ' '.join(c), flush=True); r = subprocess.run(c, cwd=m, env=E).returncode; ok &= r == 0
        if not env and r == 0:
            import shutil; [shutil.copytree('%s/out/%s' % (m, q), '%s/%s' % (out, q), dirs_exist_ok=True) for q in ('models', 'materials') if os.path.isdir('%s/out/%s' % (m, q))]
        if os.path.isdir(out): strip(out)
        print(k, 'built' if r == 0 else 'FAILED %d' % r, len(glob.glob(out + '/models/**/*.vmdl', recursive=True)), 'models in', out, flush=True)
    return 0 if ok else 1


def have(a):
    T = Stock(); rows = json.load(open(a.list, encoding='utf8'))['rows']; seen = set(); n = collections.Counter(); print('kits:', ', '.join(d.split('/')[-1] for d in T.R) or 'none in ' + KITS)
    for e in rows:
        if e['do'] == 'keep' or e['do'].startswith('with '): continue
        what, L = choose(T, e); n[what or 'old'] += 1
        if e['group'] not in seen: seen.add(e['group']); print('%3d %-24s %-28s %-7s %s' % (e['group'], e['id'][:24], e['kind'][:28], what or 'old', ' '.join(m.split('/')[-1][:-5] for m in (L if what == 'round2' else [q['model'] for q in L] if what else [])) or L))
    print(dict(n))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); s = p.add_subparsers(dest='do', required=True); m = s.add_parser('map'); m.add_argument('src'); m.add_argument('out', nargs='?'); m.add_argument('--keys'); m.add_argument('--dry', action='store_true'); m.add_argument('--verbose', action='store_true')
    b = s.add_parser('build'); b.add_argument('kits', nargs='+'); b.add_argument('--repo', default='D:/work/warfare-cloud'); b.add_argument('--mesh', action='store_true'); b.add_argument('--jobs', type=int, default=2); h = s.add_parser('have')
    for q in (m, h): q.add_argument('--list', default=LIST)
    a = p.parse_args(); return dict(map=again, build=kit, have=have)[a.do](a)


if __name__ == '__main__': sys.exit(main())
