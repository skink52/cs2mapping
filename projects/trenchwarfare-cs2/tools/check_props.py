"""Checks how the props of the map stand (skink52's test of 26 December 2026: beds and tables that are not solid, rifles that lean out from the wall, sandbag piles with invisible faces). Reads only. Exit 1 on a fault.
usage: python tools/check_props.py <map.vmap | survey.pkl> [--stage out/addon] [--json F] [--only solid,lean,back,earth] [--at x,y[,r]] [--zone mine,room,trench,field,far] [--room] [--save survey.pkl] [--base known.json] [--all]
 --stage   folder with models that go before out/addon and the content addon (again for more); a mended builder's folder proves its mend before the deploy
 --at      only props within r (default 200) of a place; --zone: only props of these parts; --all: every fault on its own line (else 60 a check); --save: the map as read, for a second run in 3 s; --base: a --json of an earlier run, its faults (check, model, place) are counted as known and do not fail
One line per fault: CHECK  model  [place]  angles: what is wrong, and what to do. Last line RESULT: clean, or FAILED with the count of every check. What skink52 placed himself is listed as a note, never counted.
 SOLID  a prop in the mines or trenches that stands 18 u (knee high) or more over the floor under it, with its body between 18 and 66 u, is held by a hull: its own (solid 6 AND a physics hull in the model: solid 6 without one does nothing in CS2),
        another solid prop's, or a player clip. Left out: flat things on a wall (a man's middle never gets within 4 u of its body), leaning ones (16), FREE (cloth, cable, wire, lamps, plants, timber sets), the wreckage of a blown mine (off until the blast, and not solid on purpose: nobody may be shut in). In the briefing room nothing is
        solid on purpose (64 spawns, tools/check_room.py): counted, a fault only with --room
 LEAN   every leaning piece of LEAN (rifles, spade and pick, ladders, a stretcher on edge): its foot within 1 u of a floor, its top within 1 u of a surface in the direction it leans, 8 to 22 degrees off the upright (the British rifle is modelled at 21; a ladder 0 to 32, its foot in the mud).
        A pair of tools is measured one by one (one touches, the other within 4 u). Says what the piece needs: the turn (yaw) towards the nearest surface, and how far to move it
 BACK   no player sees into a prop: from standing and crouching places round it (20, 60 and 130 u off) the first face the eye meets is never the back of one (CS2 does not draw it). Models closed all round are sorted out first. LEVEL: the coarser levels of detail, at the distance where CS2 takes them.
        A fault from 2000 pixels of a 1920 x 1080 screen and 2 % of the piece (or 20000, or 400 and a fifth of it); what is less is counted in one line
        Materials with F_RENDER_BACKFACES have two sides. A pile that is open at the back stands with the back to a wall; the German half is the mirror, where a piece that faces along y needs the yaw -a, not 180 - a
 EARTH  no piece of the mines stands inside the earth: of its body at least a sixth is on the room's side of the clay (a wall lining seven tenths, clay crumbs a fifth)
Level: computed on the map file and the models' own files (what the compiler reads). It does not see textures, lamps or CS2's own models' shapes (but for the four of mine_plan.STOCK). About 2 to 8 minutes at idle priority (BACK is most of it; the mines alone 90 s), 0.7 GB. AI-generated (Claude) for skink52."""
import argparse, collections, hashlib, json, math, os, pickle, re, sys, time
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look_lib as L, mine_plan                             # noqa: E402
mine_plan.stock(L)                                          # the real size and shape of skink52's barrels, crates and wheelbarrow in the mine
KNEE, HEAD = 17.5, 66.0
# the pieces that lean: name -> (long pieces in the model, least and greatest angle off the upright, how far it may go into what it leans on, how far its foot into the floor)
LEAN = {'rk_rifle_gb_stand': (1, 8, 22, 3, 2.5), 'rk_rifle_de_stand': (1, 8, 22, 3, 2.5), 'tl_tools': (2, 8, 22, 2, 3), 'tl_tools_dyn': (2, 8, 22, 2, 3), 'ladder': (1, 0, 32, 6, 12), 'stretcher': (1, 8, 22, 2, 2.5), 'stretcher_ext': (1, 8, 22, 2, 2.5), 'rk_stretcher': (1, 8, 22, 2, 2.5), 'tl_planks': (1, 8, 22, 2, 2.5)}
FREE = (('lantern', 'lamp'), ('mine_bulb', 'lamp'), ('mine_lamp', 'lamp'), ('mine_cable', 'cable'), ('mine_pipe', 'pipe on the wall'), ('mine_curtain', 'cloth'), ('wire_', 'wire'), ('te_wires', 'wire'), ('wd_cable', 'cable'), ('tk_wire', 'wire'), ('/bare/', 'plant'), ('foliage', 'plant'), ('weed', 'plant'), ('grass', 'plant'),
        ('mine_set_', 'timber set: its posts stand in the line of the wall'), ('mine_lag_', 'lining'), ('mine_head_', 'lining, player clips'), ('mine_crumbs', 'clay'), ('/fx/', 'effect'), ('players/', 'figure'), ('rain', 'effect'), ('gong', 'small'), ('sign', 'board'), ('tk_mine', 'board'), ('wd_abatis', 'branches'))
OPEN = .004                                                 # share of a model's picture that shows a back before the model counts as open


# ---------------------------------------------------------------- the map
def read_map(path):
    import vmap_np
    v = vmap_np.Vmap(path); par = v.parents(); E, M = [], []
    for e in v.of(b'CMapEntity'):
        r = v.attrs(e); p = v.props(e); E.append(dict(e=int(e), id=v.val(r, b'nodeID'), cls=p.get('classname', ''), o=list(v.val(r, b'origin', [0, 0, 0])), a=list(v.val(r, b'angles', [0, 0, 0])), s=list(v.val(r, b'scales', [1, 1, 1])), vg=(v.val(r, b'customVisGroup', b'') or b'').decode(), kv=p))
    at = {q['e']: i for i, q in enumerate(E)}
    for n in v.of(b'CMapMesh'):
        q = v.mesh(n)
        if q is None or not len(q['P']): continue
        T, _, F = v.tris(q); mi = q['fd'].get('materialindex:0'); mi = np.asarray(mi).ravel()[np.asarray(q['fdi'])[F]] if mi is not None else np.zeros(len(F), int); k = n
        while k in par and v.type(k) != b'CMapEntity': k = par[k]
        M.append(dict(n=int(n), vg=q['vg'], mats=q['mats'], phys=q['phys'], ent=at.get(k) if v.type(k) == b'CMapEntity' else None, T=q['P'][T].astype('f4'), M=mi.astype('i2')))
    return dict(mesh=M, ent=E)


# ---------------------------------------------------------------- the models
CACHE = os.path.join(L.OUT, 'props', 'cache')
def smd(path):
    """(P (n,3,3), N (n,3,3), material per triangle) in Hammer's model space (an SMD is turned by 90 degrees, look_lib.smd). Text is slow to read: numbers are kept in out/props/cache, by path, size and date"""
    q = os.stat(path); key = os.path.join(CACHE, hashlib.md5(('%s %d %d' % (os.path.normcase(os.path.realpath(path)), q.st_size, q.st_mtime_ns)).encode()).hexdigest() + '.npz')
    if os.path.isfile(key): z = np.load(key); return z['P'].astype(float), z['N'].astype(float), z['names'][z['m']].tolist()
    b = open(path, 'rb').read().replace(b'\r', b''); i = b.find(b'\ntriangles\n')
    if i < 0: return np.zeros((0, 3, 3)), np.zeros((0, 3, 3)), []
    R = b[i + 11:].split(b'\n'); k = next((j for j in range(0, len(R), 4) if R[j].strip() == b'end'), len(R) // 4 * 4); m = [x.strip().decode() for x in R[0:k:4]]; n = len(m)
    V = np.array([x.split()[1:7] for j in range(0, k, 4) for x in R[j + 1:j + 4]], dtype='S16').astype('f4').reshape(n, 3, 6); P, N = np.stack([-V[..., 1], V[..., 0], V[..., 2]], -1), np.stack([-V[..., 4], V[..., 3], V[..., 5]], -1); names, mi = np.unique(np.array(m), return_inverse=True)
    os.makedirs(CACHE, exist_ok=True); np.savez(key + '.%d.npz' % os.getpid(), P=P, N=N, names=names, m=mi.astype('i2')); os.replace(key + '.%d.npz' % os.getpid(), key); return P.astype(float), N.astype(float), m


_MOD, _TWO = {}, {}
def two_sided(vmat):
    if vmat not in _TWO: f = L.find(vmat); _TWO[vmat] = bool(f) and bool(re.search(r'F_RENDER_BACKFACES"?\s+"?1', open(f, errors='ignore').read()))
    return _TWO[vmat]


class Model:
    """lods [(P, N, two-sided per triangle)], hulls [(k,3)], phys True / False / None (one of CS2's own: not known)"""
    def __init__(s, rel):
        f = L.find(rel); s.rel = rel; s.name = rel.split('/')[-1][:-5]; s.lods, s.hulls, s.phys, s.file = [], list(L._H.get(rel, [])) if not f else [], None, f
        if not f: return
        t = open(f, encoding='utf-8', errors='ignore').read(); re_ = lambda c: re.findall(r'_class = "%s".*?filename = "([^"]+)"' % c, t, re.S); s.meshes = [x for x in re_('RenderMeshFile') if x.endswith('.smd')]
        hs = [x for c in ('PhysicsHullFile', 'PhysicsMeshFile') for x in re_(c)]; s.phys = 'PhysicsHullFile' in t or 'PhysicsMeshFile' in t or 'PhysicsShape' in t.replace('PhysicsShapeList', ''); s.map = dict(re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', t))
        for x in hs:
            q = L.find(x)
            if q and q.endswith('.smd'): s.hulls.append(np.unique(smd(q)[0].reshape(-1, 3).round(3), axis=0))
        s.b = None
    def lod(s, i=0):
        while len(s.lods) <= i:
            q = L.find(s.meshes[len(s.lods)]); P, N, m = smd(q) if q else (np.zeros((0, 3, 3)),) * 2 + ([],); d = {x: two_sided(s.map.get(x, s.map.get(x + '.vmat', x))) for x in set(m)}; s.lods.append((P, N, np.array([d[x] for x in m], bool)))
        return s.lods[i]
    def bounds(s):
        if s.b is None: P = s.lod(0)[0].reshape(-1, 3); s.b = (P.min(0), P.max(0)) if len(P) else (np.zeros(3), np.zeros(3))
        return s.b


def model(rel):
    if rel not in _MOD: _MOD[rel] = Model(rel)
    return _MOD[rel]


def put(p, X):
    """points of a model in the map"""
    return (X * np.array(p['s'], float)) @ L.rot(p['a']).T + np.array(p['o'], float)


# ---------------------------------------------------------------- rays and pictures
@njit(cache=True)
def ray(T, o, d, far):
    """nearest hit of a ray with triangles, both sides"""
    b = far
    for i in range(len(T)):
        a0, a1, a2 = T[i, 0, 0], T[i, 0, 1], T[i, 0, 2]; ux, uy, uz = T[i, 1, 0] - a0, T[i, 1, 1] - a1, T[i, 1, 2] - a2; vx, vy, vz = T[i, 2, 0] - a0, T[i, 2, 1] - a1, T[i, 2, 2] - a2
        px, py, pz = d[1] * vz - d[2] * vy, d[2] * vx - d[0] * vz, d[0] * vy - d[1] * vx; q = ux * px + uy * py + uz * pz
        if abs(q) < 1e-9: continue
        q = 1 / q; tx, ty, tz = o[0] - a0, o[1] - a1, o[2] - a2; u = (tx * px + ty * py + tz * pz) * q
        if u < -1e-6 or u > 1 + 1e-6: continue
        qx, qy, qz = ty * uz - tz * uy, tz * ux - tx * uz, tx * uy - ty * ux; v = (d[0] * qx + d[1] * qy + d[2] * qz) * q
        if v < -1e-6 or u + v > 1 + 1e-6: continue
        t = (vx * qx + vy * qy + vz * qz) * q
        if 0 <= t < b: b = t
    return b


@njit(cache=True)
def buried(T, x, y, z):
    """the first surface over a point shows its underside from above: the point is in the earth or in a solid"""
    b = 1e9; up = 0.0
    for i in range(len(T)):
        ax, ay, bx, by, cx, cy = T[i, 0, 0] - x, T[i, 0, 1] - y, T[i, 1, 0] - x, T[i, 1, 1] - y, T[i, 2, 0] - x, T[i, 2, 1] - y; q = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(q) < 1e-6: continue
        u, v = (bx * cy - cx * by) / q, (cx * ay - ax * cy) / q; w = 1 - u - v
        if u < -1e-6 or v < -1e-6 or w < -1e-6: continue
        h = u * T[i, 0, 2] + v * T[i, 1, 2] + w * T[i, 2, 2] - z
        if 0 <= h < b: b = h; up = q
    return up > 0


@njit(cache=True)
def picture(T, I, eye, R, f, res, Z, B):
    """triangles into a depth picture Z and an index picture B: camera at eye, rows of R = right, down, forward; ortho when f < 0 (then -f = half width).
    Of two faces in the same place the first in the list stays: thin splinters and labels have a face each way in one plane, CS2 draws the one that looks at the eye, so callers put those first"""
    c = np.empty((4, 3)); w = np.empty((3, 3)); near = 1.5; h = res / 2
    for i in range(len(T)):
        for k in range(3):
            for j in range(3): w[k, j] = R[j, 0] * (T[i, k, 0] - eye[0]) + R[j, 1] * (T[i, k, 1] - eye[1]) + R[j, 2] * (T[i, k, 2] - eye[2])
        n = 0
        if f < 0:
            for k in range(3): c[k, 0] = h + h * w[k, 0] / -f; c[k, 1] = h + h * w[k, 1] / -f; c[k, 2] = -w[k, 2]
            n = 3
        else:
            for k in range(3):
                a, b = w[k], w[(k + 1) % 3]
                if a[2] >= near and n < 4: c[n, 0] = h + h * f * a[0] / a[2]; c[n, 1] = h + h * f * a[1] / a[2]; c[n, 2] = 1 / a[2]; n += 1
                if (a[2] >= near) != (b[2] >= near) and n < 4: t = (near - a[2]) / (b[2] - a[2]); c[n, 0] = h + h * f * (a[0] + (b[0] - a[0]) * t) / near; c[n, 1] = h + h * f * (a[1] + (b[1] - a[1]) * t) / near; c[n, 2] = 1 / near; n += 1
        for m in range(1, n - 1):
            x0, y0, z0, x1, y1, z1, x2, y2, z2 = c[0, 0], c[0, 1], c[0, 2], c[m, 0], c[m, 1], c[m, 2], c[m + 1, 0], c[m + 1, 1], c[m + 1, 2]; d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(d) < 1e-12: continue
            u0, u1 = max(0, int(math.ceil(min(x0, x1, x2) - .5))), min(res - 1, int(math.floor(max(x0, x1, x2) - .5))); v0, v1 = max(0, int(math.ceil(min(y0, y1, y2) - .5))), min(res - 1, int(math.floor(max(y0, y1, y2) - .5)))
            for y in range(v0, v1 + 1):
                for x in range(u0, u1 + 1):
                    px, py = x + .5, y + .5; a = ((x1 - px) * (y2 - py) - (x2 - px) * (y1 - py)) / d; b = ((x2 - px) * (y0 - py) - (x0 - px) * (y2 - py)) / d; e = 1 - a - b
                    if a < -1e-9 or b < -1e-9 or e < -1e-9: continue
                    z = a * z0 + b * z1 + e * z2
                    if z > Z[y, x] + 1e-6 * abs(Z[y, x]): Z[y, x] = z; B[y, x] = I[i]


def camera(fw):
    fw = np.asarray(fw, float) / np.linalg.norm(fw); r = np.cross(fw, (0, 0, 1.0)); r = r / np.linalg.norm(r) if np.linalg.norm(r) > 1e-6 else np.array([1.0, 0, 0]); return np.array([r, np.cross(fw, r), fw])
def normals(T): n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); return n / np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]


def openness(m, i, az=16, el=(-8, 6, 30), res=96):
    """{(azimuth, height): share of the model's picture where the first face is seen from behind} for one level of detail, alone in the air"""
    P, N, two = m.lod(i)
    if not len(P): return {}
    c = (P.reshape(-1, 3).min(0) + P.reshape(-1, 3).max(0)) / 2; r = np.linalg.norm(P.reshape(-1, 3) - c, axis=1).max() * 1.02; n = normals(P); I = np.arange(len(P)); o = {}
    for e in el:
        for k in range(az):
            a = 2 * math.pi * k / az; d = np.array([math.cos(a) * math.cos(math.radians(e)), math.sin(a) * math.cos(math.radians(e)), math.sin(math.radians(e))]); Z = np.full((res, res), -1e30); B = np.full((res, res), -1); q = np.argsort(n @ d < 0, kind='stable'); picture(P[q], I[q], c + d * r * 2, camera(-d), -r, res, Z, B); h = B[B >= 0]; o[(round(math.degrees(a)), e)] = float(((n[h] @ d < 0) & ~two[h]).mean()) if len(h) else 0.0
    return o


# ---------------------------------------------------------------- the scene
@njit(cache=True)
def box_hits(T, c, h):
    """does a box (centre c, half sizes h) touch one of the triangles (separating axes)"""
    v = np.empty((3, 3)); e = np.empty((3, 3))
    for i in range(len(T)):
        out = False
        for j in range(3):
            for k in range(3): v[k, j] = T[i, k, j] - c[j]
            if min(v[0, j], v[1, j], v[2, j]) > h[j] or max(v[0, j], v[1, j], v[2, j]) < -h[j]: out = True; break
        if out: continue
        for k in range(3):
            for j in range(3): e[k, j] = v[(k + 1) % 3, j] - v[k, j]
        n0, n1, n2 = e[0, 1] * e[1, 2] - e[0, 2] * e[1, 1], e[0, 2] * e[1, 0] - e[0, 0] * e[1, 2], e[0, 0] * e[1, 1] - e[0, 1] * e[1, 0]
        if abs(n0 * v[0, 0] + n1 * v[0, 1] + n2 * v[0, 2]) > h[0] * abs(n0) + h[1] * abs(n1) + h[2] * abs(n2): continue
        for k in range(3):
            for a in range(3):
                b, d = (a + 1) % 3, (a + 2) % 3; x, y = -e[k, d], e[k, b]; r = h[b] * abs(x) + h[d] * abs(y); q0, q1, q2 = x * v[0, b] + y * v[0, d], x * v[1, b] + y * v[1, d], x * v[2, b] + y * v[2, d]
                if min(q0, q1, q2) > r or max(q0, q1, q2) < -r: out = True; break
            if out: break
        if not out: return True
    return False


class Cells:
    """triangles by 128-u squares"""
    G = 128.0
    def __init__(s, T):
        s.T = T.astype(float); lo = np.floor(s.T[..., :2].min(1) / s.G).astype(int); hi = np.floor(s.T[..., :2].max(1) / s.G).astype(int); s.big = np.nonzero(((hi - lo) > 24).any(1))[0]; ok = np.nonzero(~((hi - lo) > 24).any(1))[0]; I, X, Y = [ok], [lo[ok, 0]], [lo[ok, 1]]
        m = ok[((hi - lo)[ok] > 0).any(1)]
        for i in m:
            for x in range(lo[i, 0], hi[i, 0] + 1):
                for y in range(lo[i, 1], hi[i, 1] + 1):
                    if x != lo[i, 0] or y != lo[i, 1]: I.append([i]); X.append([x]); Y.append([y])
        I, X, Y = (np.concatenate(v) for v in (I, X, Y)); o = np.lexsort((Y, X)); I, X, Y = I[o], X[o], Y[o]; c = np.nonzero(np.r_[True, (np.diff(X) != 0) | (np.diff(Y) != 0)])[0]; e = np.r_[c[1:], len(I)]; s.d = {(int(X[a]), int(Y[a])): I[a:b] for a, b in zip(c, e)}
        s.lo, s.hi = s.T.min(1), s.T.max(1)
    def near(s, lo, hi):
        """the triangles whose box meets lo..hi"""
        q = [s.d[k] for x in range(int(lo[0] // s.G), int(hi[0] // s.G) + 1) for y in range(int(lo[1] // s.G), int(hi[1] // s.G) + 1) if (k := (x, y)) in s.d] + [s.big]; i = np.unique(np.concatenate(q)); return s.T[i[(s.lo[i] <= hi).all(1) & (s.hi[i] >= lo).all(1)]]


class Scene:
    def __init__(s, d, own):
        from scipy.spatial import ConvexHull
        s.CH = ConvexHull; W, S = [], []; s.solid = []                                               # drawn, solid, convex solids: dict(lo, hi, T triangles, E equations, p prop index or -1, what)
        for m in d['mesh']:
            if m['ent'] is not None and 'prop' not in d['ent'][m['ent']]['cls'] and d['ent'][m['ent']]['cls'] not in ('func_brush',): continue
            tool = np.array(['/tools' in x or 'tools/' in x for x in m['mats']] or [False])[np.minimum(m['M'], max(len(m['mats']) - 1, 0))]; clip = any('playerclip' in x for x in m['mats']); wet = any('water' in x for x in m['mats'])
            if clip: s.convexes(m['T'].astype(float), 'player clip'); continue
            if not tool.all() and not wet: W.append(m['T'][~tool])
            if m['phys'] != 'none' and not wet and not any('lightmapres' in x or 'navattr' in x or 'skybox' in x or 'invisibleladder' in x for x in m['mats']): S.append(m['T'])
        s.W, s.S = Cells(np.concatenate(W)), Cells(np.concatenate(S)); s.P = []
        for e in d['ent']:
            if e['cls'] not in ('prop_static', 'prop_dynamic') or not (e['kv'].get('model') or '').endswith('.vmdl'): continue
            p = dict(e, model=e['kv']['model'], solid=e['kv'].get('solid', '6'), name=e['kv']['model'].split('/')[-1][:-5], away=e['kv'].get('targetname') == 'undergroundopen'); p['his'] = own.users(p['model'], p['vg'], p['o']); s.P.append(p); m = model(p['model'])
            if m.file and m.meshes: lo, hi = m.bounds(); c = put(p, np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])); p['lo'], p['hi'] = c.min(0), c.max(0)
            else: b = L.BOUNDS.get(p['model']) if hasattr(L, 'BOUNDS') else None; b = b or ([-16, -16, 0], [16, 16, 32]); c = put(p, np.array([[x, y, z] for x in (b[0][0], b[1][0]) for y in (b[0][1], b[1][1]) for z in (b[0][2], b[1][2])], float)); p['lo'], p['hi'] = c.min(0), c.max(0)
            if p['solid'] not in ('0', 'SOLID_NONE') and not p['away']:
                for h in m.hulls or ([c] if not m.file else []): s.convex(put(p, h) if h is not c else h, p['name'], len(s.P) - 1)
        s.plo, s.phi = np.array([p['lo'] for p in s.P]), np.array([p['hi'] for p in s.P]); s.slo, s.shi = np.array([q['lo'] for q in s.solid]), np.array([q['hi'] for q in s.solid])
    def convex(s, V, what, p=-1):
        try: h = s.CH(V)
        except Exception: return
        s.solid.append(dict(lo=V.min(0), hi=V.max(0), T=V[h.simplices], E=h.equations, what=what, p=p))
    def convexes(s, T, what):
        """the closed bodies of one clip mesh"""
        import scipy.sparse as sp; from scipy.sparse.csgraph import connected_components
        u, i = np.unique(T.reshape(-1, 3).round(1), axis=0, return_inverse=True); i = i.reshape(-1, 3); g = sp.coo_matrix((np.ones(2 * len(i)), (np.r_[i[:, 0], i[:, 1]], np.r_[i[:, 1], i[:, 2]])), shape=(len(u),) * 2); k = connected_components(g, directed=False)[1]
        for c in range(k.max() + 1): s.convex(u[k == c], what)
    def props(s, lo, hi, skip=()): return [i for i in np.nonzero((s.plo <= hi).all(1) & (s.phi >= lo).all(1))[0] if i not in skip]
    def drawn(s, lo, hi, skip=(), level=0):
        """drawn triangles in a box: the world's and the props'"""
        o = [s.W.near(lo, hi)]
        for i in s.props(lo, hi, skip):
            m = model(s.P[i]['model'])
            if m.file and m.meshes: T = put(s.P[i], m.lod(min(level, len(m.meshes) - 1))[0].reshape(-1, 3)).reshape(-1, 3, 3); o.append(T[(T.min(1) <= hi).all(1) & (T.max(1) >= lo).all(1)])
        return np.concatenate(o)
    def body(s, lo, hi, skip=()):
        """(triangles, convex bodies) that stop a player in a box"""
        q = [s.solid[i] for i in np.nonzero((s.slo <= hi).all(1) & (s.shi >= lo).all(1))[0] if s.solid[i]['p'] not in skip]; return np.concatenate([s.S.near(lo, hi)] + [x['T'] for x in q]), q
    @staticmethod
    def stands(x, y, z, T, Q, step=18.0):
        """the floor under a man at (x, y) near height z, or None when he can't stand there (32 x 32 x 72; what is lower than a step he walks over)"""
        z0 = z + step + 6; f = [z0 - t for a in (-13., 0., 13.) for b in (-13., 0., 13.) for t in (ray(T, np.array([x + a, y + b, z0]), np.array([0, 0, -1.0]), 80.0),) if t < 80]
        if not f: return None
        g = max(f)
        if g > z + step + .5: return None
        c = np.array([x, y, g + step + 26.75]); h = np.array([15.5, 15.5, 26.25])
        if box_hits(T, c, h) or buried(T[:len(T) - sum(len(q['T']) for q in Q)], x + .13, y + .17, g + 40.0) or any((q['E'][:, :3] @ c + q['E'][:, 3] < 0).all() for q in Q): return None
        return g


def free(n): return next((w for k, w in FREE if k in n), None)
def zone(o):
    if o[2] < -2000: return 'room'
    if o[2] < -100: return 'mine'
    return 'trench' if 1480 < abs(o[0]) < 2420 and abs(o[1]) < 1200 else 'field' if abs(o[0]) < 3900 and abs(o[1]) < 2300 else 'far'
def spread(T, n, seed=1):
    """n points spread over triangles by area"""
    r = np.random.RandomState(seed); a = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); i = r.choice(len(T), n, p=a / a.sum()); u, v = r.rand(2, n); k = u + v > 1; u[k], v[k] = 1 - u[k], 1 - v[k]; return T[i, 0] + (T[i, 1] - T[i, 0]) * u[:, None] + (T[i, 2] - T[i, 0]) * v[:, None]


# ---------------------------------------------------------------- the checks: each yields (text, fix)
def s_0(p): return p['solid'] not in ('0', 'SOLID_NONE')
def solid(S, i):
    p = S.P[i]; m = model(p['model']); z = zone(p['o'])
    if z in ('field', 'far') or free(p['model']) or (p['kv'].get('targetname') or '').startswith('tw_mine_wreck') or p['name'] in LEAN and p['name'] != 'rk_stretcher' and p['name'][:9] != 'stretcher' or not m.file or not m.meshes or p['away']: return
    V = put(p, spread(m.lod(min(1, len(m.meshes) - 1))[0], 500)); lo, hi = p['lo'] - 24, p['hi'] + 24; T, Q = S.body(lo - [0, 0, 40], hi + [0, 0, 80]); c = (p['lo'] + p['hi']) / 2; f = ray(T, np.array([c[0], c[1], p['lo'][2] + 6]), np.array([0, 0, -1.0]), 200.0); base = p['lo'][2] + 6 - f if f < 200 else p['lo'][2]
    if p['hi'][2] - base < KNEE or p['lo'][2] - base > HEAD or p['hi'][2] - p['lo'][2] < 15 and (p['hi'] - p['lo'])[:2].max() < 40 and not (s_0(p) and m.hulls): return      # small kit on a table
    B = V[(V[:, 2] > base + KNEE - 4) & (V[:, 2] < base + HEAD)]
    if len(B) < 5: return
    best = 99.0; hits = 0; s_ = s_0(p); need = 3 if s_ and m.hulls else 1
    for x in np.arange(p['lo'][0] - 6, p['hi'][0] + 7, 6):
        for y in np.arange(p['lo'][1] - 6, p['hi'][1] + 7, 6):
            q = np.maximum(np.abs(B[:, 0] - x), np.abs(B[:, 1] - y)).min()
            g = S.stands(x, y, base, T, Q) if q < best or q < 2 else None
            if g is None: continue
            k = B[:, 2] > g + (19 if s_ and m.hulls else 3)                                                                   # what is under his feet carries him, and he steps on to a solid thing up to 18 u
            if k.any(): q = np.maximum(np.abs(B[k, 0] - x), np.abs(B[k, 1] - y)).min(); best = min(q, best); hits += q < 2
            if hits >= need: break
        if hits >= need: break
    if best > 4 or s_ and m.hulls and hits < 3: return
    size = (p['hi'] - p['lo']).round().astype(int); say = '%d x %d x %d u, top %d u over the floor, a man walks %s' % (*size, round(p['hi'][2] - base), 'right through it' if best < 2 else 'into it')
    yield say, ('solid 6 is set but the model has no hull: give it one in its builder' if s_ and not m.hulls else 'solid 0, and the model has no hull: hull in its builder, then solid 6' if not m.hulls else 'the model has a hull: solid 6' if not s_ else 'its hull is smaller than what is seen')


def members(P, n):
    """a pair of tools as separate point clouds: the long pieces, and to each what lies nearest"""
    if n == 1: return [P.reshape(-1, 3)]
    import scipy.sparse as sp; from scipy.sparse.csgraph import connected_components
    u, i = np.unique(P.reshape(-1, 3).round(2), axis=0, return_inverse=True); i = i.reshape(-1, 3); g = sp.coo_matrix((np.ones(2 * len(i)), (np.r_[i[:, 0], i[:, 1]], np.r_[i[:, 1], i[:, 2]])), shape=(len(u),) * 2); k = connected_components(g, directed=False)[1]
    from scipy.spatial import cKDTree
    C = sorted((u[k == c] for c in range(k.max() + 1)), key=lambda v: -np.ptp(v[:, 2])); o, rest = [[v] for v in C[:n]], C[n:]; D = [[cKDTree(q[0]).query(v)[0].min() for q in o] for v in rest]
    while rest:                                                                                    # the piece that lies nearest to what a tool has already goes to that tool
        j = min(range(len(rest)), key=lambda j: min(D[j])); m_ = int(np.argmin(D[j])); v = rest.pop(j); D.pop(j); o[m_].append(v); t = cKDTree(v)
        for w, q in zip(rest, D): q[m_] = min(q[m_], t.query(w)[0].min())
    return [np.concatenate(v) for v in o]


def lean_of(V):
    """(foot, top, direction it leans to, degrees off the upright) of points in the map: the line through its shaft (the heights where it is slender), so a pick's head or a butt does not count"""
    z = V[:, 2]; H = np.ptp(z); b = np.minimum(((z - z.min()) / H * 14).astype(int), 13); q = [V[b == k] for k in range(14) if (b == k).sum() > 2]; w = np.array([np.ptp(v[:, :2], axis=0).max() for v in q]); c = np.array([(v.min(0) + v.max(0)) / 2 for v in q]); k = w <= max(1.6 * np.percentile(w, 20), 1.0)
    if k.sum() < 3 or np.ptp(c[k, 2]) < .25 * H: k[:] = True
    g = np.polyfit(c[k, 2], c[k, :2], 1); at = lambda h: np.array([*(g[0] * h + g[1]), h]); n = np.linalg.norm(g[0]); return at(z.min()), at(z.max()), g[0] / max(n, 1e-9), math.degrees(math.atan(n))


def touch(V, u, T):
    """how far a piece is from what it leans on, in the direction u (less than 0: it goes in): the foremost points of every height over its lower third, and every 4 u of a long edge between them"""
    z = V[:, 2]; o = []; w = V[:, :2] @ u; b = np.floor((z - z.min() - .35 * np.ptp(z)) / 1.5).astype(int); d = np.r_[u, 0.0]
    for k in range(b.max() + 1):
        q = np.nonzero(b == k)[0]; o += V[q[np.argsort(-w[q])[:4]]].tolist()
        if len(q): q = q[w[q] > w[q].max() - .3]; s = V[q, :2] @ np.array([-u[1], u[0]]); o += np.linspace(V[q[s.argmin()]], V[q[s.argmax()]], int(np.ptp(s) // 4) + 1).tolist() if np.ptp(s) > 12 else []          # a long pole lies on a post between its ends
    return min((ray(T, np.array(x) - d * 9, d, 90.0) - 9 for x in o), default=81.0)
def footing(v, F):
    """how far its lowest points are over the floor"""
    q = v[v[:, 2] < v[:, 2].min() + 1.0]; return min(ray(F, x + [0, 0, 12.0], np.array([0, 0, -1.0]), 90.0) - 12 for x in q[np.linspace(0, len(q) - 1, min(30, len(q))).astype(int)])


def lean(S, i):
    p = S.P[i]; m = model(p['model']); L_ = LEAN.get(p['name'])
    if not L_ or not m.file or not m.meshes: return
    n, amin, amax, into, deep = L_; P = m.lod(0)[0]; M = [put(p, q) for q in members(P, n)]
    if max(np.ptp(v[:, 2]) for v in M) < 20: return                                               # lies flat
    T = S.drawn(p['lo'] - 70, p['hi'] + [70, 70, 30], skip=(i,)); K = S.body(p['lo'] - 70, p['hi'] + [70, 70, 30], skip=(i,))[0]; F = np.concatenate([T, K]); bad = []; tx = []; us = []
    for v in M: q = lean_of(v); us.append((*q, touch(v, q[2], T), footing(v, F)))
    for a, b, u, ang, d, gap in us:
        t = []; free_ = 1.0 if d == min(q[4] for q in us) else 4.0                               # of a pair one touches, the other may hang back a little on an uneven wall
        if d > free_: t.append('leans on nothing (%s)' % ('surface %.1f u from its top' % d if d < 80 else 'no surface within 80 u that way'))
        if d < -into: t.append('goes %.1f u into what it leans on' % -d)
        if not -deep < gap < 1.0: t.append('foot %.1f u %s the floor' % (abs(gap), 'over' if gap > 0 else 'under'))
        if not amin <= ang <= amax: t.append('%.0f degrees off the upright' % ang)
        tx.append(', '.join(t))
    if not any(tx): return
    a, b, u, ang, d, gap = us[0]; near = []; yaw_ = lambda w: math.degrees(math.atan2(w[1], w[0])); half = lambda x: ((x + 180) % 360) - 180; spread_ = max(abs(half(yaw_(q[2]) - yaw_(u))) for q in us)
    for t in range(0, 360, 5):                                                                    # a wall: hit beside the piece as well, a little under its top
        w = np.array([math.cos(math.radians(t)), math.sin(math.radians(t))]); s_ = np.array([-w[1], w[0]]); near.append((float(np.percentile([ray(T, np.array([a[0] + s_[0] * k - w[0] * 3, a[1] + s_[1] * k - w[1] * 3, a[2] + h * (b[2] - a[2])]), np.array([*w, 0.0]), 90.0) - 3 for k in (-6, 0, 6) for h in (.6, .75, .9)], 70)), t, w))
    fix = 'no wall within 80 u: lay it down, or stand it where there is one'
    for r, t, w in sorted(near, key=lambda q: q[0])[:12]:
        if r > 80: break
        if spread_ > 25: fix = 'its pieces lean %d degrees apart, no turn puts both on one wall: mend the model (both towards one side), then that side to yaw %d, foot %.0f u from the wall there' % (spread_, t % 360, r); break
        q = dict(p, a=[p['a'][0], p['a'][1] + half(t - yaw_(u)), p['a'][2]]) if not (p['a'][0] or p['a'][2]) or abs(half(t - yaw_(u))) > 30 else dict(p); w = w if q['a'] != p['a'] else u; X = np.concatenate([put(q, x) for x in members(P, n)]); lo, hi = p['lo'] - 90, p['hi'] + 90; e = touch(X, w, S.drawn(lo, hi, skip=(i,)))
        if e > 60: continue
        X[:, :2] += w * (e - .3); g = footing(X, F); g = g if -13 < g < 30 else 0; o = [p['o'][0] + w[0] * (e - .3), p['o'][1] + w[1] * (e - .3), p['o'][2] - g - .2]; X[:, 2] -= g + .2
        fix = 'yaw %d (turn %+d), origin (%.1f, %.1f, %.1f)' % (round(q['a'][1]) % 360, round(half(q['a'][1] - p['a'][1])), *o); break
    yield '; '.join('%s%s' % (('piece %d ' % (j + 1)) if n > 1 else '', t) for j, t in enumerate(tx) if t), fix


OPEN_ = {}
SMALL = collections.Counter()
def opens(name, rel, i):
    if (rel, i) not in OPEN_: OPEN_[rel, i] = openness(model(rel), i)
    return OPEN_[rel, i]


RES = 200
BIG = (2000, .02), (20000, .005), (400, .2)                                # a fault: so many pixels of a 1920 x 1080 screen (fov 90) and that share of the model's picture; what is less is counted as small
def back(S, i, detail=None):
    """the worst eye: how much of the prop's picture is a back (in pixels of a 1920 x 1080 screen, fov 90)"""
    p = S.P[i]; m = model(p['model']); z = zone(p['o'])
    if z in ('far',) or z == 'field' and p['vg'] not in ('tw_mine',) or not m.file or not m.meshes or any(k in p['model'] for k in ('/bare/', 'players/', '/fx/', 'wire_', 'te_wires')): return
    o = opens(p['name'], p['model'], 0); lo, hi = p['lo'], p['hi']; T, Q = S.body(lo - 170, hi + 170); c = (lo + hi) / 2; f = ray(T, np.array([c[0], c[1], lo[2] + 8]), np.array([0, 0, -1.0]), 260.0); base = lo[2] + 8 - f if f < 260 else lo[2]; high = hi[2] - base > 44
    if max(v for (a, e), v in o.items() if e > 0 or high) < OPEN: return
    P, _, two = m.lod(0); W = put(p, P.reshape(-1, 3)).reshape(-1, 3, 3); n = normals(W); D = S.drawn(lo - 150, hi + 150, skip=(i,), level=1); A = np.concatenate([W, D]); I = np.r_[np.arange(len(W)), np.full(len(D), -2)]; best = (0, 0, None, 0); half = (hi - lo)[:2] / 2
    for dist in (20, 60, 130):
        if best[0] > 20000 and best[1] > .05: break
        for k in range(16):
            a = 2 * math.pi * k / 16; u = np.array([math.cos(a), math.sin(a)]); r = min(half[j] / abs(u[j]) if abs(u[j]) > 1e-6 else 1e9 for j in (0, 1)) + dist; x, y = c[:2] + u * r; g = S.stands(x, y, base, T, Q)
            if g is None: continue
            for eh in (64.0, 46.0) if dist < 100 else (64.0,):
                e = np.array([x, y, g + eh]); aim = np.array([c[0], c[1], min(max(e[2], lo[2]), hi[2])]) - e; R = camera(aim); q = (W.reshape(-1, 3) - e) @ R.T; q = q[q[:, 2] > 2]; fv = 1 / min(2.5, max(.12, np.percentile(np.abs(q[:, :2] / q[:, 2:]).max(1), 99) * 1.05)) if len(q) else 1.0; w = (A - e) @ R[2]; mn = w.max(1) > 1.5; bk = (((e - W[:, 0]) * n).sum(1) < 0) & ~two; q = np.argsort(np.r_[bk, np.zeros(len(D), bool)], kind='stable'); q = q[mn[q]]; q_ = q[q < len(W)]
                for step in (0, 1):                                                             # the model alone first; what stands before it only when there is something to hide
                    Z = np.zeros((RES, RES)); B = np.full((RES, RES), -1); picture(*((A[q], I[q]) if step else (W[q_], I[q_])), e, R, fv, RES, Z, B); h = B[B >= 0]; b_ = bk[h]; px = min(b_.sum() * (960 / (RES / 2 * fv)) ** 2, b_.mean() * 2073600 if len(h) else 0)
                    if px < 150 or b_.mean() < .006: break
                if px < 150: continue
                if px > best[0]: best = (px, float(b_.mean()), e, h[b_])
    if best[0] >= 150 and best[1] >= .006:
        if not any(best[0] >= x and best[1] >= y for x, y in BIG): SMALL['BACK ' + p['name']] += 1; return
        e = best[2]; to = np.degrees(math.atan2(*(c[:2] - e[:2])[::-1])); t = W[best[3]]; nz = n[best[3]][:, 2]; low = float((nz < -.6).mean())
        full = np.mean([v for (a, x), v in o.items() if x == 6]); loc = max(((a, v) for (a, x), v in o.items() if x == 6), key=lambda q: q[1])
        yield '%d pixels (%.0f %% of it) show a back that is not drawn, from (%d, %d) at eye height %d looking to %d' % (best[0], 100 * best[1], e[0], e[1], round(e[2]), round(to) % 360), ('the whole model is inside out: turn its triangles and normals' if full > .8 else 'its undersides are left out: close them in the builder' if low > .7 else 'the open side (local yaw %d) must face a wall' % loc[0] if loc[1] > .3 else 'close the holes in the builder')


def far_levels(S, use):
    """holes of the coarser levels of detail, at the distance where CS2 takes them (switch threshold x 14.8 u at 1080p, tools/build_room.py)"""
    for rel, i in use.items():
        m = model(rel)
        if not m.file or len(m.meshes) < 2 or any(k in rel for k in ('/bare/', 'players/', '/fx/', 'wire_', 'te_wires')): continue
        th = [float(x) for x in re.findall(r'switch_threshold = ([\d.]+)', open(m.file, encoding='utf-8', errors='ignore').read())]; o = opens(m.name, rel, 0); lo, hi = m.bounds(); size = np.linalg.norm(hi - lo)
        for k in range(1, min(len(m.meshes), len(th))):
            q = opens(m.name, rel, k); a, w = max(((v - o[x], x) for x, v in q.items() if x[1] > 0)); d = max(th[k] * 14.8, 60); px = a * (size * .6 * 960 / d) ** 2
            if a > .02 and px > 60 and not (a > .08 and px > 400): SMALL['LEVEL ' + m.name] += 1
            elif a > .08 and px > 400: yield i, 'level %d (from about %d u on) has holes: %.0f %% of its picture at local yaw %d, %d pixels' % (k, d, a * 100, w[0], px), 'simplify it without losing faces, or switch later'
        if len(m.lods) > 1: m.lods = m.lods[:1]


def earth(S, d):
    from scipy.spatial import cKDTree
    C = [m['T'].astype(float) for m in d['mesh'] if m['vg'] == 'tw_mine' and m['ent'] is None and any('clay' in x or 'roof' in x for x in m['mats'])]
    if not C: return
    T = np.concatenate(C); n = normals(T); k = np.arange(len(T)); X = np.concatenate([T.mean(1)] + [(T * np.array(w)[None, :, None]).sum(1) for w in ((.7, .15, .15), (.15, .7, .15), (.15, .15, .7))]); k = np.tile(k, 4); tr = cKDTree(X)
    for i, p in enumerate(S.P):
        m = model(p['model'])
        if p['vg'] != 'tw_mine' or zone(p['o']) != 'mine' or not m.file or not m.meshes or 'head' in p['name']: continue
        V = put(p, spread(m.lod(len(m.meshes) - 1)[0], 160)); r, j = tr.query(V, k=3); j = k[j]; a = ((V[:, None] - T[j, 0]) * n[j]).sum(2); inside = np.median(a, 1); s = float((inside > .3).mean())
        if s < (.7 if 'mine_lag' in p['name'] else .2 if 'mine_crumbs' in p['name'] else 1 / 6): yield i, 'stands in the earth behind the clay (%.0f %% of it is in the room)' % (100 * s), 'mirrored wrongly: yaw %d' % (round(180 + p['a'][1]) % 360) if p['o'][0] < 0 else 'turn it to the room'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('--stage', action='append', default=[]); ap.add_argument('--json'); ap.add_argument('--base'); ap.add_argument('--only', default='solid,lean,back,earth'); ap.add_argument('--at'); ap.add_argument('--zone'); ap.add_argument('--room', action='store_true'); ap.add_argument('--save'); ap.add_argument('--all', action='store_true'); a = ap.parse_args(argv); t = time.time()
    L.ROOTS[:0] = [os.path.abspath(x) for x in a.stage]; d = pickle.load(open(a.map, 'rb')) if a.map.endswith('.pkl') else read_map(a.map)
    if a.save: pickle.dump(d, open(a.save, 'wb'), 4)
    S = Scene(d, L.Owner()); print('%d props, %d models, %d solid bodies, %.0f s' % (len(S.P), len({p['model'] for p in S.P}), len(S.solid), time.time() - t), flush=True); only = a.only.split(','); F, N = [], []; room = collections.Counter(); at = [float(x) for x in a.at.split(',')] if a.at else None
    near = lambda p: (not a.zone or zone(p['o']) in a.zone.split(',')) and (at is None or math.hypot(p['o'][0] - at[0], p['o'][1] - at[1]) < (at[2] if len(at) > 2 else 200))
    def add(c, p, x, fix):
        z = zone(p['o']); r = dict(check=c, model=p['name'], at=[round(float(v), 1) for v in p['o']], angles=[round(float(v), 1) for v in p['a']], scale=[round(float(v), 3) for v in p['s']], vg=p['vg'], solid=p['solid'], zone=z, fault=x, fix=fix)
        if c == 'SOLID' and z == 'room' and not a.room: room[p['name']] += 1; return
        (N if p['his'] else F).append(r)
    for c, fn in (('SOLID', solid), ('LEAN', lean), ('BACK', back)):
        if c.lower() not in only: continue
        for i, p in enumerate(S.P):
            if near(p):
                for x, fix in fn(S, i) or (): add(c, p, x, fix)
        print('%s done, %.0f s' % (c, time.time() - t), flush=True)
    if 'back' in only:
        use = {}
        for i, p in enumerate(S.P):
            if near(p) and zone(p['o']) in ('mine', 'trench', 'room'): use.setdefault(p['model'], i)
        for i, x, fix in far_levels(S, use): add('LEVEL', S.P[i], x, fix)
    if 'earth' in only:
        for i, x, fix in earth(S, d):
            if near(S.P[i]): add('EARTH', S.P[i], x, fix)
    if a.base:                                                                                    # what is known and stays: same check, model and place (2 u)
        B_ = collections.defaultdict(list)
        for q in json.load(open(a.base, encoding='utf-8'))['faults']: B_[q['check'], q['model']].append(q['at'])
        kn = [any(max(abs(x - y) for x, y in zip(q['at'], w)) < 2 for w in B_[q['check'], q['model']]) for q in F]; print('known and left as they are (%s): %d' % (os.path.basename(a.base), sum(kn))); F = [q for q, k in zip(F, kn) if not k]
    n = collections.Counter()
    for q in F:
        n[q['check']] += 1
        if a.all or n[q['check']] <= 60: print('%-5s %-20s %s yaw %s: %s -> %s' % (q['check'], q['model'], q['at'], q['angles'][1] if not (q['angles'][0] or q['angles'][2]) else q['angles'], q['fault'], q['fix']))
    if N: print("skink52's own, listed only:", *['%s %s %s: %s' % (q['check'], q['model'], q['at'], q['fault']) for q in N], sep='\n  ')
    if SMALL: print('small ones, not counted (under %s px and share):' % (BIG,), ', '.join('%s x%d' % q for q in sorted(SMALL.items())))
    if room: print('briefing room, not solid on purpose:', dict(room))
    if a.json and os.path.dirname(a.json): os.makedirs(os.path.dirname(a.json), exist_ok=True)
    if a.json: json.dump(dict(map=a.map, faults=F, users=N, room=dict(room)), open(a.json, 'w'), indent=1)
    print('RESULT:', 'FAILED %d (%s)' % (len(F), ', '.join('%s %d' % k for k in sorted(n.items()))) if F else 'clean (%d props)' % len(S.P), '%.0f s' % (time.time() - t)); return bool(F)


if __name__ == '__main__': sys.exit(main())
