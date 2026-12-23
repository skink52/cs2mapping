"""Shared by the look stages (patch_look.py, patch_life.py, patch_period.py, patch_trail.py): who owns a prop, the tint table, the ground as it is drawn (height,
vertex tint, grass blend) and our models' first LOD as triangles. Everything is read from an open map (vmapedit), nothing is cached on disk.
22 Dec 2026, from the overhaul's visuals and fog prototypes. AI-generated (Claude) for skink52."""
import glob, hashlib, json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); OUT = os.path.join(PROJ, 'out')
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
CONTENT = os.environ.get('TW_CONTENT', r'C:\source1\links\content_addons\mg_trenchwarfare')
ROOTS = [os.path.join(OUT, 'addon'), CONTENT]                      # staged models first (what a deploy will write), then the addon's
EDITS = os.path.join(PROJ, 'user_edits.json')
GMAT = 'materials/tw/ground/tw_blend_mud_grass.vmat'; MUD = 'materials/tw/ground/tw_mud_bank.vmat'
GROUND_KEYS = ('tw_blend_', 'ancient_blend_ground', 'groundmud03')


# ---------------------------------------------------------------- whose prop is it
class Owner:
    """vis group tw_user, no vis group, and everything user_edits.json added or edited before the look shipped (by its position after the edit). A generated prop that skink52
    moves in a map that has the look stays generated for the colour rules: it had the look's colour when it was moved, so it keeps it (seed() gives its first position)."""
    def __init__(s, path=EDITS):
        s.rec = []; s.moved = []                               # (model file, position); (model file, position now, first position, keys the edit set)
        b = lambda x: (x or '').replace('\\', '/').split('/')[-1]; near = lambda p, q, t=2.5: sum((u - v) ** 2 for u, v in zip(p, q)) < t * t
        for c in (json.load(open(path, encoding='utf-8'))['captures'] if os.path.isfile(path) else []):
            old = not c.get('look')                            # user_edits.py capture: was the look in the map he edited?
            for e in c['edits']:
                if e['op'] == 'add': s.rec.append((b(e['keys'].get('model')), list(e['at'])))
                elif e['op'] == 'edit':
                    n, at = b(e['match'].get('model')), e['match']['at']; to = list(e.get('to') or at); mine = [r for r in s.rec if r[0] == n and near(r[1], at)]
                    if old or mine: s.rec.append((n, to)); continue
                    q = next((m for m in s.moved if m[0] == n and near(m[1], at)), None)
                    if q: q[1] = to; q[3].update(e.get('keys') or {})
                    else: s.moved.append([n, to, list(at), dict(e.get('keys') or {})])
    def users(s, model, vg, o, tol=2.5):
        if (vg or '') in ('tw_user', ''): return True
        n = model.replace('\\', '/').split('/')[-1]; return any(m == n and sum((a - c) ** 2 for a, c in zip(at, o)) < tol * tol for m, at in s.rec)
    def seed(s, model, o):
        """(first position, keys skink52 set himself) of a generated prop he moved after the look shipped; else (o, {})"""
        n = model.replace('\\', '/').split('/')[-1]
        for m, at, first, keys in s.moved:
            if m == n and sum((a - c) ** 2 for a, c in zip(at, o)) < 6.25: return first, keys
        return o, {}


def user_rows(props, path=EDITS):
    """the props as they will stand AFTER stage 9_user (a stage that runs before it plans on these): recorded adds, moves and removals played onto the list. Edits that
    find nothing are left to 9_user, which stops the chain on them. """
    P = [dict(p) for p in props]; b = lambda x: (x or '').replace('\\', '/').split('/')[-1]
    for c in (json.load(open(path, encoding='utf-8'))['captures'] if os.path.isfile(path) else []):
        for e in c['edits']:
            if e['op'] == 'add':
                k = e['keys']
                if k.get('model'): P.append(dict(model=k['model'], cls=k.get('classname', ''), vg=e.get('vg') or '', o=list(e['at']), a=list(e['angles']), s=list(e.get('scales') or (1, 1, 1)), solid=k.get('solid', ''), e=None))
                continue
            if e['op'] not in ('edit', 'remove') or e.get('absorbed'): continue
            d = e['match']; n = b(d.get('model')); q = [p for p in P if b(p['model']) == n and math.dist(p['o'], d['at']) <= 2.0]
            if not q: continue
            q = min(q, key=lambda p: math.dist(p['o'], d['at']))
            if e['op'] == 'remove': P = [p for p in P if p is not q]
            elif 'to' in e: q.update(o=list(e['to']), a=list(e['to_angles']), s=list(e['to_scales']))
    return P


# ---------------------------------------------------------------- colour
FAM = [('crate_', (.79, .71, .59), .10, .05), ('duckboard', (.72, .64, .53), .12, .04), ('firestep', (.77, .70, .60), .09, .04),
       ('tl_bench', (.76, .68, .57), .10, .04), ('tl_planks', (.75, .67, .56), .12, .04), ('ladder', (.78, .70, .59), .10, .04), ('revet_iron', (.88, .82, .76), .12, .05),
       ('revet_', (.79, .71, .61), .12, .05), ('sandbag', (.92, .88, .81), .13, .05), ('tl_bagpile', (.92, .88, .81), .13, .05), ('tree_shattered', (.86, .82, .78), .12, .03),
       ('stump_', (.80, .75, .70), .12, .03), ('log_fallen', (.80, .75, .70), .10, .03), ('mid_grass', (.82, .74, .58), .10, .05), ('tall_grass', (.82, .74, .58), .10, .05),
       ('weed', (.84, .78, .64), .10, .05), ('tl_barrel', (.77, .69, .57), .12, .04), ('screen_', (.84, .79, .70), .10, .04), ('debris_metal', (.56, .40, .30), .12, .06),
       ('cheval', (.78, .72, .66), .1, .04), ('tl_wirereel', (.76, .68, .57), .12, .04), ('tl_telepole', (.82, .76, .68), .1, .03), ('petrol_can', (.40, .42, .36), .08, .03)]
GRASS = ('weed', 'mid_grass', 'tall_grass')
def h01(*k): return int(hashlib.md5(repr(k).encode()).hexdigest()[:8], 16) / 0xffffffff
def key(o): return tuple(int(round(v / 4)) for v in o)
# tl_tins and tl_bucket are out of FAM since 23 Dec 2026: their rebuilt textures (tools/p_trenchkit.py) are brown and dark by themselves, tinted they were half as bright as the wood beside them; the tk_* props are painted the same way
def tint(model, o):
    """'r g b' of a generated prop (a hash of its place, so no two boards are the same brown), or None"""
    b = model.split('/')[-1]
    for f, c, dv, dw in FAM:
        if b.startswith(f) or (f in b and f in GRASS):
            if f in GRASS: return None          # stock foliage reads the colour as something else: tinted tufts are black, red and yellow in CS2 (seen 23 Dec 2026)
            k = key(o); v = 1 + dv * (2 * h01('v', k) - 1); w = dw * (2 * h01('w', k) - 1)
            return '%d %d %d' % tuple(int(round(255 * min(1, max(.3, x)))) for x in (c[0] * v * (1 + w), c[1] * v, c[2] * v * (1 - w)))
# stock models with ONE level of detail (read from the compiled models, 22 Dec 2026): a pin or a fade on them never hides a switch, so taking it off cannot pop
ONE_LOD = {'models/foliage/trees/maple/maple_01/maple_tree_01.vmdl', 'models/foliage/trees/maple/maple_01/maple_tree_02.vmdl', 'models/props/de_nuke/hr_nuke/foliage/bushes_viburnum_01.vmdl',
           'models/props/de_nuke/hr_nuke/foliage/tree_small_beech_01.vmdl', 'models/props/de_nuke/hr_nuke/foliage/tree_small_beech_03.vmdl', 'models/props/de_nuke/hr_nuke/foliage/tree_small_beech_05.vmdl'}


# ---------------------------------------------------------------- the open map as arrays
def rot(a):
    p, y, r = (math.radians(v) for v in a); cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


def prop_rows(m):
    R = []
    for e in m.entities():
        c = m.cls(e)
        if c not in ('prop_static', 'prop_dynamic'): continue
        mo = m.P(e, 'model', '') or ''
        if mo.endswith('.vmdl'): R.append(dict(e=e, model=mo, cls=c, vg=(m.g(e, b'customVisGroup', b'') or b'').decode(), o=[float(v) for v in m.origin(e)], a=[float(v) for v in m.g(e, b'angles', [0, 0, 0])],
                                               s=[float(v) for v in (m.g(e, b'scales', None) or (1, 1, 1))], solid=str(m.P(e, 'solid', '') or '')))
    return R


def mesh_tris(m, n, cols=False):
    """(P (k,3,3), mats per triangle, C (k,3,3) = vertex tint r, grass blend, wetness or None) of one mesh node in world space; quads and n-gons as fans"""
    md = m.g(n, b'meshData')
    if md is None or md < 0: return None
    mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
    if not mats: return None
    st = lambda a: {m.E[s]['name'].decode(): m.g(s, b'data') for s in m.g(m.g(md, a), b'streams') or []}
    vs, fv, fd = st(b'vertexData'), st(b'faceVertexData'), st(b'faceData'); pos = next((v for k, v in vs.items() if k.startswith('position')), None)
    fe, ev, nx, vd, fdi, evd = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices', b'faceDataIndices', b'edgeVertexDataIndices'))
    if pos is None or fe is None: return None
    o = np.array(m.g(n, b'origin', [0, 0, 0]), float); a = m.g(n, b'angles', [0, 0, 0]); sc = np.array(m.g(n, b'scales', [1, 1, 1]), float)
    P = (np.array(pos, float) * sc) @ (rot(a).T if any(a) else np.eye(3)) + o; mi = next((v for k, v in fd.items() if k.startswith('materialindex')), None); I, D, M = [], [], []
    for f, h0 in enumerate(fe):
        lp = [h0]; h = nx[h0]
        while h != h0 and len(lp) < 64: lp.append(h); h = nx[h]
        for j in range(1, len(lp) - 1): t = (lp[0], lp[j], lp[j + 1]); I.append([vd[ev[x]] for x in t]); D.append([evd[x] for x in t]); M.append(mats[mi[fdi[f]]] if mi is not None else mats[0])
    if not I: return None
    C = None
    if cols:
        k = lambda s: next((np.array(v, float) for q, v in fv.items() if q.startswith(s)), None); ti, bp = k('VertexPaintTintColor'), k('VertexPaintBlendParams'); D = np.array(D); C = np.zeros((len(D), 3, 3)); C[..., 0] = 1
        if ti is not None: C[..., 0] = ti[D][..., 0]
        if bp is not None: C[..., 1] = bp[D][..., 0]; C[..., 2] = bp[D][..., 2]
    return P[np.array(I)], M, C


VS = """#version 330
uniform mat4 mvp; in vec3 p; in vec3 c; out vec3 vc; out float vz; void main(){ vc = c; vz = p.z; gl_Position = mvp * vec4(p, 1.0); }"""
FS = """#version 330
in vec3 vc; in float vz; layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1; void main(){ o0 = vec4(vc, 1.0); o1 = vec4(vz, 0.0, 0.0, 1.0); }"""
def top_raster_cpu(T, C, box, W, H):
    """top_raster without the graphics card (environment TW_CPU=1, for when another program needs the card): same cells, same rule (highest wins, the first of two in one plane)"""
    n = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-9; T, C = T[n].astype('f4').astype(float), C[n]; x0, y0, x1, y1 = box
    X = np.round((T[..., 0] - x0) * W / (x1 - x0) * 256) / 256 - .5; Y = np.round((T[..., 1] - y0) * H / (y1 - y0) * 256) / 256 - .5; Z = T[..., 2]
    ax, ay = X[:, 1] - X[:, 0], Y[:, 1] - Y[:, 0]; bx, by = X[:, 2] - X[:, 0], Y[:, 2] - Y[:, 0]; det = ax * by - bx * ay
    i0, i1 = np.clip(np.ceil(X.min(1)), 0, W).astype(int), np.clip(np.floor(X.max(1)), -1, W - 1).astype(int); j0, j1 = np.clip(np.ceil(Y.min(1)), 0, H).astype(int), np.clip(np.floor(Y.max(1)), -1, H - 1).astype(int)
    w, h = np.maximum(i1 - i0 + 1, 0), np.maximum(j1 - j0 + 1, 0); ids = np.where((det != 0) & (w * h > 0))[0]; best = np.full(W * H, -1e9); who = np.full(W * H, -1, int); cs = np.cumsum((w * h)[ids]); k0 = 0
    while k0 < len(ids):
        k1 = max(k0 + 1, int(np.searchsorted(cs, (cs[k0 - 1] if k0 else 0) + 4000000, 'right'))); t = ids[k0:k1]; k0 = k1; num = (w * h)[t]; r = np.repeat(t, num); q = np.arange(len(r)) - np.repeat(np.cumsum(num) - num, num)
        i, j = i0[r] + q % w[r], j0[r] + q // w[r]; dx, dy = i - X[r, 0], j - Y[r, 0]; u = (dx * by[r] - bx[r] * dy) / det[r]; v = (ax[r] * dy - dx * ay[r]) / det[r]; s = (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
        r, i, j, u, v = r[s], i[s], j[s], u[s], v[s]; z = Z[r, 0] + u * (Z[r, 1] - Z[r, 0]) + v * (Z[r, 2] - Z[r, 0]); cell = j * W + i
        d = np.round(z * 420).astype(np.int64); o = np.lexsort((-r, d, cell)); last = o[np.r_[cell[o][1:] != cell[o][:-1], True]] if len(o) else o        # 420 steps a unit = the card's 24-bit depth
        g = last[np.round(z[last] * 420) > np.round(best[cell[last]] * 420)]; best[cell[g]] = z[g]; who[cell[g]] = r[g]
    cov = who >= 0; col = np.zeros((W * H, 3), np.float32); col[cov] = C[who[cov]]; f = lambda a: a.reshape(H, W, *a.shape[1:])[::-1].copy()
    return f(col), f(np.where(cov, best, 0).astype(np.float32)), f(cov)


def top_raster(T, C, box, W, H):
    """the highest surface under every cell of a top-down grid, drawn on the GPU: colours (H,W,3), height (H,W), covered. Row 0 = north"""
    if os.environ.get('TW_CPU'): return top_raster_cpu(T, C, box, W, H)
    import moderngl
    c = moderngl.create_standalone_context(); n = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) > 1e-9; T, C = T[n], C[n]
    p = c.program(vertex_shader=VS, fragment_shader=FS); vb = c.buffer(np.concatenate([T.reshape(-1, 3), np.repeat(C, 3, 0)], 1).astype('f4').tobytes()); va = c.vertex_array(p, [(vb, '3f 3f', 'p', 'c')])
    x0, y0, x1, y1 = box; M = np.eye(4); M[0, 0] = 2 / (x1 - x0); M[1, 1] = 2 / (y1 - y0); M[2, 2] = -1 / 20000.; M[0, 3] = -(x1 + x0) / (x1 - x0); M[1, 3] = -(y1 + y0) / (y1 - y0); p['mvp'].write(M.T.astype('f4').tobytes())
    a0, a1 = (c.renderbuffer((W, H), 4, dtype='f4') for _ in 'ab'); f = c.framebuffer(color_attachments=[a0, a1], depth_attachment=c.depth_renderbuffer((W, H)))
    f.use(); f.clear(0, 0, 0, 0, depth=1.0); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE); va.render(moderngl.TRIANGLES)
    r = [np.frombuffer(f.read(components=4, dtype='f4', attachment=k), np.float32).reshape(H, W, 4)[::-1] for k in (0, 1)]; out = r[0][..., :3].copy(), r[1][..., 0].copy(), r[0][..., 3] > .5
    va.release(); vb.release(); f.release(); c.release(); return out


def ground(m):
    """dict(z, tint, blend) = functions of (x, y) over the drawn ground (the blend materials above the galleries), on a 4-u grid, bilinear where it is smooth"""
    T, K = [], []
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData'); ms = [x.decode().lower() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []
        if not any(k in x for x in ms for k in GROUND_KEYS): continue
        q = mesh_tris(m, n, True)
        if q is None: continue
        P, M, C = q; k = np.array([any(g in x for g in GROUND_KEYS) for x in M]) & (P[..., 2].min(1) > -190); T.append(P[k]); K.append(C[k].mean(1))
    c, z, cov = top_raster(np.concatenate(T), np.concatenate(K), (-7424, -6400, 7424, 6400), 3712, 3200); z = np.where(cov, z, 0).astype(float); c = np.where(cov[..., None], c, [.6, 0, .35]).astype(float)
    ij = lambda x, y: (int(np.clip((6400 - y) / 4, 0, 3199)), int(np.clip((x + 7424) / 4, 0, 3711)))
    def zb(x, y):
        u = (x + 7424) / 4 - .5; v = (6400 - y) / 4 - .5; a = int(np.clip(math.floor(u), 0, 3710)); b = int(np.clip(math.floor(v), 0, 3198)); fu = u - a; fv = v - b; q = z[b:b + 2, a:a + 2]
        if q.max() - q.min() > 14: return float(z[ij(x, y)])
        return float((q[0, 0] * (1 - fu) + q[0, 1] * fu) * (1 - fv) + (q[1, 0] * (1 - fu) + q[1, 1] * fu) * fv)
    return dict(z=zb, tint=lambda x, y: float(c[ij(x, y)][0]), blend=lambda x, y: float(c[ij(x, y)][1]), grid=z)


# ---------------------------------------------------------------- our models
def find(rel, roots=None): return next((p for p in (os.path.join(r, *rel.split('/')) for r in (roots or ROOTS)) if os.path.isfile(p)), None)
def smd(path):
    """(n,3,3) in model space: compiled models turn an SMD by 90 degrees (-y, x, z)"""
    T = []; b = []; on = False
    for l in open(path, errors='ignore'):
        if not on: on = l.strip() == 'triangles'; continue
        q = l.split()
        if len(q) >= 9 and q[0].isdigit():
            b.append((-float(q[2]), float(q[1]), float(q[3])))
            if len(b) == 3: T.append(b); b = []
    return np.array(T, float).reshape(-1, 3, 3)
def unhammer(v): return (float(v[1]), -float(v[0]), float(v[2]))      # what an SMD must hold so that the compiled model has v in Hammer (the inverse of smd())
_M = {}
def tris_of(model, hull=False):
    """triangles of a tw model's first LOD (or of its hulls), None for a stock model"""
    k = (model, hull)
    if k not in _M:
        p = find(model); t = open(p, encoding='utf-8', errors='ignore').read() if p else ''; F = re.findall(r'filename\s*=\s*"([^"]+\.smd)"', t); h = [f for f in F if 'hull' in f or 'phys' in f]; F = h if hull else [f for f in F if f not in h][:1]
        A = [smd(q) for q in (find(f) for f in F) if q]; _M[k] = np.concatenate(A) if A else None
    return _M[k]
def placed(p, hull=False):
    t = tris_of(p['model'], hull); return None if t is None else (t * np.array(p['s'])) @ rot(p['a']).T + np.array(p['o'])

_H = {}
def hulls(p):
    """what players walk into, seen from above: [(outline (n,2), underside z, top z)] of each collision hull (the box for a model without one)"""
    from scipy.spatial import ConvexHull
    if p['model'] not in _H:
        f = find(p['model']); F = [x for x in re.findall(r'filename\s*=\s*"([^"]+\.smd)"', open(f, encoding='utf-8', errors='ignore').read()) if 'hull' in x or 'phys' in x] if f else []; V = [smd(q).reshape(-1, 3) for q in map(find, F) if q]
        if not V: b = bounds(p['model']); V = [np.array([[x, y, z] for x in (b[0][0], b[1][0]) for y in (b[0][1], b[1][1]) for z in (b[0][2], b[1][2])], float)] if b else []
        _H[p['model']] = V
    out = []
    for v in _H[p['model']]: w = (v * np.array(p['s'])) @ rot(p['a']).T + np.array(p['o']); q = w[:, :2]; out.append((q[ConvexHull(q).vertices], float(w[:, 2].min()), float(w[:, 2].max())))
    return out
def poly_gap(A, B):
    """free distance between two convex outlines, 0 when they touch or overlap"""
    apart = False
    for P in (A, B):
        e = np.roll(P, -1, 0) - P; n = np.stack([e[:, 1], -e[:, 0]], 1); a, b = n @ A.T, n @ B.T; apart |= bool(((a.max(1) < b.min(1)) | (b.max(1) < a.min(1))).any())
    if not apart: return 0.0
    def d(P, Q): q1 = np.roll(Q, -1, 0) - Q; w = P[:, None] - Q[None]; t = np.clip((w * q1).sum(2) / np.maximum((q1 ** 2).sum(1), 1e-9), 0, 1); return float(np.linalg.norm(w - t[..., None] * q1, axis=2).min())
    return min(d(A, B), d(B, A))
def hull_gap(p, q): return min((poly_gap(a[0], b[0]) for a in hulls(p) for b in hulls(q) if a[1] < b[2] and b[1] < a[2]), default=1e9)


class Zs:
    """all surface heights of a triangle soup at a point"""
    def __init__(s, A):
        s.A = A; s.g = {}; lo = (A[:, :, :2].min(1) // 32).astype(int); hi = (A[:, :, :2].max(1) // 32).astype(int)
        for q in range(len(A)):
            if (hi[q] - lo[q]).max() > 40: continue
            for u in range(lo[q, 0], hi[q, 0] + 1):
                for v in range(lo[q, 1], hi[q, 1] + 1): s.g.setdefault((u, v), []).append(q)
        s.g = {k: np.array(v) for k, v in s.g.items()}
    def at(s, x, y):
        I = s.g.get((int(x // 32), int(y // 32)))
        if I is None: return np.zeros(0), I
        t = s.A[I]; a, b, c = t[:, 0], t[:, 1], t[:, 2]; D = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); ok = abs(D) > 1e-7; D = np.where(ok, D, 1)
        u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / D; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / D; w = 1 - u - v; k = ok & (u > -1e-4) & (v > -1e-4) & (w > -1e-4)
        return (u * a[:, 2] + v * b[:, 2] + w * c[:, 2])[k], I[k]


# ---------------------------------------------------------------- patch plumbing
class Patch:
    """a guarded delta patch: opens the map, keeps the target list, saves map + targets + report"""
    def __init__(s, a, tool, V, dmx, safepath):
        import time, zlib
        s.t0 = time.time(); s.tool = tool; s.V, s.dmx = V, dmx; s.outp = os.path.abspath(a.out); s.tp = a.targets or os.path.splitext(s.outp)[0] + '.targets.json'; s.rp = a.report or os.path.splitext(s.outp)[0] + '.report.json'
        if not safepath.inside(OUT, s.outp) or os.path.normcase(s.outp) == os.path.normcase(os.path.abspath(a.inp)): sys.exit('%s: --out must be under %s and not the input' % (tool, OUT))
        raw = open(a.inp, 'rb').read(); c = zlib.crc32(raw) & 0xffffffff; s.m = V.Map(a.inp, data=raw); s.m.path = a.inp; V.random.seed('%s:%08x:%d' % (tool, c, len(raw)))
        s.T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % c, modify={}, remove={}, add=[], prefix=[], root=False); s.rep = dict(tool='tools/%s.py' % tool); s.nid = [s.m.next_node_id()]
        def bump(): s.nid[0] += 1; return s.nid[0] - 1
        s.m.next_node_id = bump; s.assets = set()
    def mod(s, e, fields, why):
        t = s.T['modify'].setdefault(str(s.m.g(e, b'nodeID')), dict(i=e, fields=[], why=why)); t['fields'] = sorted(set(t['fields'] + fields))
    def key(s, e, k, v, why):
        if (s.m.P(e, k, '') or '') == v: return False
        s.m.setp(e, k, v); s.mod(e, ['kv:' + k], why); return True
    def place(s, e, o=None, a=None, why=''):
        d = s.dmx
        if o is not None: d.set_(s.m.E[e], b'origin', d.T_V3, [float(v) for v in o]); s.mod(e, ['origin'], why)
        if a is not None: d.set_(s.m.E[e], b'angles', d.T_QANG, [float(v) for v in a]); s.mod(e, ['angles'], why)
    def write_place(s, e, p, why): s.place(e, p['o'], p['a'], why)
    def prop(s, model, o, a, vg, why, scale=(1, 1, 1), cls='prop_static', **kv):
        k = dict(model=model, rendercolor='255 255 255', skin='default', solid='0', bakelighting='0', disableshadows='1', lodlevel='-1', baketoworld='0', rendertocubemaps='0'); k.update(kv); d = s.dmx
        e = s.m.new_entity(cls, [float(v) for v in o], k, angles=[float(v) for v in a]); d.set_(s.m.E[e], b'scales', d.T_V3, [float(v) for v in scale]); d.set_(s.m.E[e], b'customVisGroup', d.T_STR, vg.encode())
        t = {'type': 'CMapEntity', 'class': cls, 'why': why}
        if k.get('targetname'): t['name'] = k['targetname']
        s.T['add'].append(t); s.assets.add(model); return e
    def remove(s, e, why): s.T['remove'][str(s.m.g(e, b'nodeID'))] = dict(i=e, why=why); s.m.remove_node(e)
    def save(s, line):
        m, d = s.m, s.dmx; cn = {}
        for x in m.entities(): cn[m.cls(x)] = cn.get(m.cls(x), 0) + 1
        for at in m.doc.prefix:
            pre = {x[0]: x for x in at}
            if b'map_asset_references' in pre:
                have = {v.decode() if isinstance(v, bytes) else v for v in pre[b'map_asset_references'][2]}; new = [x.encode() for x in sorted(s.assets) if x not in have]
                if new: pre[b'map_asset_references'][2] = list(pre[b'map_asset_references'][2]) + new; s.T['prefix'].append('map_asset_references')
            if (s.T['add'] or s.T['remove']) and b'map_subasset_reference_names' in pre:
                ns = sorted(cn); val = ([b'entity'] * len(ns), [x.encode() for x in ns], [cn[x] for x in ns])
                for k, v in zip(('types', 'names', 'counts'), val):
                    k = 'map_subasset_reference_' + k; pre[k.encode()][2] = v; s.T['prefix'].append(k)
        if s.T['remove']: m.prune()
        os.makedirs(os.path.dirname(s.outp), exist_ok=True); n = m.save(s.outp); s.T['output'] = s.outp; json.dump(s.T, open(s.tp, 'w'), indent=1); json.dump(s.rep, open(s.rp, 'w'), indent=1)
        import time
        print('patched map: %s (%d bytes); %s; %d changed, %d removed, %d added; %.0f s' % (s.outp, n, line, len(s.T['modify']), len(s.T['remove']), len(s.T['add']), time.time() - s.t0), flush=True)


def args(doc, *more):
    import argparse
    ap = argparse.ArgumentParser(description=doc.split('\n')[0]); ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True); ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true', help='accepted for the chain (it runs patch_guard itself)')
    for n, kw in more: ap.add_argument(n, **kw)
    return ap.parse_args()


# ---------------------------------------------------------------- where a new prop may stand
BOUNDS = json.load(open(os.path.join(HERE, 'prop_bounds.json'))); BOUNDS['models/tw/ammo_niche/ammo_niche.vmdl'] = [[-17.2, -.5, -.6], [17.2, 8.5, 17.8]]
def bounds(model):
    """(lo, hi) of a model, or None for what needs no room (grass, weeds, leaves)"""
    if model in BOUNDS: return BOUNDS[model]
    import placer
    if model in placer.STOCK: return placer.STOCK[model]
    r = next((v for k, v in placer.TREE_R.items() if k in model.split('/')[-1] or '/' + k in model), 12)
    return ((-r, -r, -10), (r, r, 120)) if r else None


class Room:
    """every prop's oriented box, for "does this new piece stand in something?" """
    def __init__(s, props): s.B = [b for b in (s.box(p) for p in props) if b]
    @staticmethod
    def box(p):
        b = bounds(p['model'])
        if b is None: return None
        lo, hi = np.array(b[0], float) * p['s'], np.array(b[1], float) * p['s']; R = rot(p['a']); c = np.array(p['o']) + R @ ((lo + hi) / 2); h = (hi - lo) / 2; K = np.array([[i, j, k] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)], float) * h @ R.T + c
        ax = R[:2, 0] / (np.linalg.norm(R[:2, 0]) or 1); ay = np.array([-ax[1], ax[0]]); u, v = (K[:, :2] - c[:2]) @ ax, (K[:, :2] - c[:2]) @ ay
        return dict(p=p, c=c[:2], ax=ax, ay=ay, h=(float(np.abs(u).max()), float(np.abs(v).max())), z0=float(K[:, 2].min()), z1=float(K[:, 2].max()))
    @staticmethod
    def gap(a, b):
        """free distance between two boxes seen from above (< 0: they overlap by that much)"""
        d = b['c'] - a['c']; g = -1e9
        for q in (a['ax'], a['ay'], b['ax'], b['ay']): g = max(g, abs(d @ q) - sum(x['h'][0] * abs(x['ax'] @ q) + x['h'][1] * abs(x['ay'] @ q) for x in (a, b)))
        return g
    def hits(s, p, pad=0.0, zpad=1.0, skip=lambda q: False):
        """the props whose box is closer than pad (heights must overlap by more than zpad)"""
        a = s.box(p); return [b['p'] for b in s.B if not skip(b['p']) and b['z0'] < a['z1'] - zpad and b['z1'] > a['z0'] + zpad and np.abs(b['c'] - a['c']).max() < sum(a['h']) + sum(b['h']) + pad and s.gap(a, b) < pad]
    def add(s, p): s.B.append(s.box(p))


def seat(G, p, grid=5.0, sink=0.0, lean=12.0):
    """pitch, roll and height that lay a prop on the ground: the plane through the ground under its footprint; the origin so that the prop's own underside touches (its highest contact, minus sink)"""
    lo, hi = (np.array(v, float) * p['s'] for v in bounds(p['model'])); y = math.radians(p['a'][1]); c, s = math.cos(y), math.sin(y); U = np.linspace(lo[0], hi[0], max(3, int((hi[0] - lo[0]) / grid) + 1)); W = np.linspace(lo[1], hi[1], max(3, int((hi[1] - lo[1]) / grid) + 1))
    P = np.array([(u, w, G['z'](p['o'][0] + c * u - s * w, p['o'][1] + s * u + c * w)) for u in U for w in W]); k, *_ = np.linalg.lstsq(np.c_[P[:, :2], np.ones(len(P))], P[:, 2], rcond=None)
    pitch, roll = -math.degrees(math.atan(k[0])), math.degrees(math.atan(k[1])); q = dict(p, a=[max(-lean, min(lean, pitch)), p['a'][1], max(-lean, min(lean, roll))]); R = rot(q['a']); base = np.array([R @ np.array([u, w, lo[2]]) for u in U for w in W])
    g = np.array([G['z'](p['o'][0] + b[0], p['o'][1] + b[1]) for b in base]); d = g - base[:, 2]; z = float(np.percentile(d, 60)) - sink; q['o'] = [p['o'][0], p['o'][1], z]; q['rough'] = float(np.percentile(d, 95) - np.percentile(d, 5)); return q
