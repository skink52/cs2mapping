"""Open edges and back faces of placed models (overhaul 6 track W1: "props having invisible faces showing").

usage: python -I tools/mv_open_edges.py models [vmap] [--json out/open_edges.json] [--all]
           per placed model: LOD0 triangles, single-sided triangles, open (boundary) edges, the share of the model's silhouette that is
           back faces from each of 26 directions (GPU), and the placed instances with the world directions they show back faces to
       python -I tools/mv_open_edges.py place [vmap] [--json out/open_faces_placed.json] [--only <model word> ...]
           check_world 11 on its own: each placed instance of a model above drawn from walkable eyes (see placement())
       python -I tools/mv_open_edges.py back <model> [<model> ...] --out <dir> [--yaw <deg>] [--label <text>]
           GPU review render of each model from its worst back-face direction and from three more round it: left as CS2 draws it
           (back faces of single-sided materials culled, so whatever is behind shows through), right with those faces in magenta
       (mv_asset_check.py --open-edges and check_world.py check 11 call the functions below)

Why: CS2 draws a face only from its front unless its material sets F_RENDER_BACKFACES. A single-sided shell seen from behind (an
open-backed wall piece turned the wrong way, a boat hull with an open top) shows nothing where the inside should be: the player sees
through it, the "invisible faces" of Playtest 7.

Meshes: ours from the LOD0 SMDs the .vmdl names (material remaps applied); stock models from the game's pak01 through sky_meshes.mjs
(LOD0, cached in out/sky_cache, the same cache check_world 10 uses). Our LOD'd copies of stock models (models/mv/foliage_banyan/,
models/mv/stock_lod/) are read as the stock model, which is their LOD0. Two-sided = the material's F_RENDER_BACKFACES (an addon .vmat
in text, a game .vmat_c by its compiled parameter name).
- open edges: positions welded at 0.05 u; an edge used by one single-sided triangle is open, by three or more non-manifold.
- exposure (GPU, moderngl, orthographic, 256 x 256 per direction): of the model's pixels seen from a direction, the share whose
  nearest face is the back of a single-sided triangle (what CS2 leaves out). 0 for a closed shell from every side.
Level: reads files and renders offscreen only. AI-generated (Claude) for skink52, 19 Dec 2026.
"""
import os, sys, re, json, glob, math, subprocess
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'out')
ADDON = os.path.join(OUT, 'addon')
CACHE = os.path.join(OUT, 'sky_cache')
sys.path.insert(0, HERE)

WELD = 0.05
RES = 256
# 26 view directions (unit vectors from the model toward the eye), the cube's faces, edges and corners
DIRS = np.array([(x, y, z) for x in (-1, 0, 1) for y in (-1, 0, 1) for z in (-1, 0, 1) if (x, y, z) != (0, 0, 0)], float)
DIRS /= np.linalg.norm(DIRS, axis=1, keepdims=True)
EXPOSED = 0.01            # a direction "shows back faces" when 1 % of the model's pixels from it are back faces


def dir_name(d):
    """a model-space or world direction -> 'n', 'ne above', 'below' ... (x east, y north, z up)"""
    d = np.asarray(d, float); h = math.hypot(d[0], d[1])
    el = math.degrees(math.atan2(d[2], h))
    if h < 1e-6 or abs(el) > 67.5: return 'above' if d[2] > 0 else 'below'
    az = (math.degrees(math.atan2(d[0], d[1])) + 360.0) % 360.0          # 0 = north (+y), 90 = east (+x)
    c = ['n', 'ne', 'e', 'se', 's', 'sw', 'w', 'nw'][int((az + 22.5) // 45) % 8]
    return c + (' above' if el > 22.5 else ' below' if el < -22.5 else '')


# ---------------------------------------------------------------- materials
_TWO = {}


def two_sided(mat):
    mat = (mat or '').replace('\\', '/').lower()
    if mat in _TWO: return _TWO[mat]
    r = False
    f = os.path.join(ADDON, mat.replace('/', os.sep))
    if mat.startswith('materials/tools/'): r = True                       # tool faces are not drawn: never a fault
    elif os.path.isfile(f):
        r = bool(re.search(r'F_RENDER_BACKFACES"?\s+"?1', open(f, errors='replace').read()))
    else:
        try:
            import vtexread as V
            r = b'F_RENDER_BACKFACES' in V.vpk_read(mat + '_c')
        except Exception:
            r = False
    _TWO[mat] = r
    return r


# ---------------------------------------------------------------- meshes
def _stock_of(model):
    """our LOD'd copy of a stock model -> the stock model (its LOD0), else None"""
    if model.endswith('_2s.vmdl'): return None                              # fix round 23 Dec: a wrapper drawn from both sides (mv_lookfix.py roots): no open shell
    if model.startswith('models/mv/foliage_lod/'): return __import__('mv_foliage_lod').canon().get(model)      # round 8
    if model.startswith('models/mv/foliage_banyan/'):
        import lod_banyan
        for sm in lod_banyan.stock_models():
            if lod_banyan.our_model(sm) == model: return sm
    if model.startswith('models/mv/stock_lod/'):
        n = model.split('/')[-1][:-5]
        hit = glob.glob(os.path.join(CACHE, 'models__*__%s.vmdl.json' % n))
        if hit: return os.path.basename(hit[0])[:-5].replace('__', '/')
        try:
            import mv_khmer as K
            for v in K.KIT.values():
                if v[0].split('/')[-1] == n: return K.AZ + v[0] + '.vmdl'
        except Exception:
            pass
    return None


def _read_smd(path):
    import mv_mesh_audit as MA
    r = MA.read_smd(path)
    if r is None: return [], np.zeros((0, 3, 3))
    mats, rows = r
    # (overhaul 6 final fix) SMD axes are (y, -x, z): ModelDoc turns an SMD import 90 deg about Z, so our writers pre-rotate
    # (create/build_prop.py, gmod_assets, apache_setup; cs2-gotchas). Model space = (-sy, sx, sz), as hull_fit.read_smd_tris and
    # mv_shots.smd_parts read it. Before this fix every check built on model_mesh (check_world 11 open faces, 12 support, 15 z-fight
    # prop faces) turned our own models 90 deg off their placed yaw: the "aid B crate vs truss_span" z-fight pair was that.
    P = rows[:, :, :3]
    return mats, np.stack([-P[:, :, 1], P[:, :, 0], P[:, :, 2]], axis=2)


def stock_dump(models):
    """run sky_meshes.mjs for stock models not in the cache yet"""
    miss = [m for m in models if not os.path.exists(os.path.join(CACHE, m.replace('/', '__') + '.json'))]
    if not miss: return
    r = subprocess.run(['node', os.path.join(HERE, 'sky_meshes.mjs'), CACHE] + miss, capture_output=True, text=True)
    if r.returncode: print('  sky_meshes.mjs failed (%s)' % r.stderr.strip()[-200:])


_MESH = {}


def model_mesh(model):
    """-> (T (n, 3, 3) model-space LOD0 triangles, two (n,) bool two-sided, mats (n,) material per triangle), or None"""
    if model in _MESH: return _MESH[model]
    r = None
    src = _stock_of(model) or model
    fn = os.path.join(ADDON, src.replace('/', os.sep))
    if src.startswith('models/') and os.path.exists(fn) and not src.startswith(('models/props/', 'models/foliage/', 'models/de_', 'models/cs_')):
        txt = open(fn, encoding='utf-8', errors='replace').read()
        remap = {a.lower(): b for a, b in re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', txt)}
        meshes = dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', txt))
        groups = re.findall(r'_class = "LODGroup"\s*mesh_references =\s*\[(.*?)\]', txt, re.S)
        lod0 = re.findall(r'mesh_name = "([^"]+)"', groups[0]) if groups else list(meshes)
        Ts, Ms = [], []
        for nm in lod0:
            f = os.path.join(ADDON, meshes.get(nm, '').replace('/', os.sep))
            if not meshes.get(nm) or not os.path.exists(f) or not f.lower().endswith('.smd'): continue
            mats, T = _read_smd(f)
            Ts.append(T); Ms += [remap.get(m.lower(), remap.get(m.lower() + '.vmat', m)) for m in mats]
        if Ts:
            T = np.concatenate(Ts); r = (T, np.array([two_sided(m) for m in Ms], bool), np.array(Ms, object))
    else:
        stock_dump([src])
        f = os.path.join(CACHE, src.replace('/', '__') + '.json')
        if os.path.exists(f):
            j = json.load(open(f)); Ts, Ms = [], []
            for dw in j['draws']:
                P = np.array(dw['P'], float).reshape(-1, 3); I = np.array(dw['I'], np.int64).reshape(-1, 3)
                Ts.append(P[I]); Ms += [dw['material']] * len(I)
            if Ts:
                T = np.concatenate(Ts); r = (T, np.array([two_sided(m) for m in Ms], bool), np.array(Ms, object))
    _MESH[model] = r
    return r


def open_edges(T, two=None):
    """-> dict(tris, single, open, open_len, nonmanifold) for the single-sided triangles of T"""
    T = np.asarray(T, float)
    if two is not None: T = T[~np.asarray(two, bool)]
    n = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) if len(T) else np.zeros(0)
    T = T[n > 1e-6]
    if not len(T): return dict(single=0, open=0, open_len=0.0, nonmanifold=0)
    q = np.round(T.reshape(-1, 3) / WELD).astype(np.int64)
    _, vid = np.unique(q, axis=0, return_inverse=True); vid = vid.reshape(-1, 3)
    e = np.concatenate([vid[:, [0, 1]], vid[:, [1, 2]], vid[:, [2, 0]]]); e.sort(1)
    ue, inv, cnt = np.unique(e, axis=0, return_inverse=True, return_counts=True)
    P = T.reshape(-1, 3)
    pos = {}
    first = np.zeros(len(ue), np.int64); first[inv[::-1]] = np.arange(len(e))[::-1]
    fi = first % len(T); k = first // len(T)
    a = T[fi, k]; b = T[fi, (k + 1) % 3]
    ln = np.linalg.norm(a - b, axis=1)
    return dict(single=int(len(T)), open=int((cnt == 1).sum()), open_len=float(ln[cnt == 1].sum()), nonmanifold=int((cnt > 2).sum()))


# ---------------------------------------------------------------- GPU
_CTX = [None]
VS = '''#version 330
uniform mat4 mvp; uniform vec3 eye; uniform vec3 fwd; in vec3 p; in float k; flat out float vk; out float vd;
void main(){ gl_Position = mvp * vec4(p, 1); vk = k; vd = dot(p - eye, fwd); }'''
# k: 0 single-sided prop face, 1 two-sided prop face, 2 occluder (world, terrain, other props)
FS_ID = '''#version 330
flat in float vk; out vec4 o;
uniform float bias; uniform float far; in float vd;
void main(){ gl_FragDepth = clamp((vd + (gl_FrontFacing ? 0.0 : bias)) / far, 0.0, 1.0);
 if (vk > 1.5) o = gl_FrontFacing ? vec4(0, 0, 1, 1) : vec4(1, 1, 1, 1); else if (!gl_FrontFacing && vk < 0.5) o = vec4(0, 1, 0, 1); else o = vec4(1, 0, 0, 1); }'''
# depth = view depth (along the view axis: linear across a triangle, unlike the distance to the eye), linear (24-bit: 0.0003 u over 5,000 u); bias: a back face loses a depth tie to a front face within 0.1 u (a double-sided sheet built as two coincident, opposite
# shells, a decal on its surface): CS2 draws the front one there, so it is not a fault


def ctx():
    if _CTX[0] is None:
        import moderngl
        _CTX[0] = __import__("gl_ctx").context()
    return _CTX[0]


def look(eye, tgt, up=None):
    eye = np.asarray(eye, float); f = np.asarray(tgt, float) - eye; f /= np.linalg.norm(f)
    if up is None: up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.99 else np.array([0, 1.0, 0])
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[0, :3] = r; M[1, :3] = u; M[2, :3] = -f; M[:3, 3] = -M[:3, :3] @ eye
    return M


def ortho(hw, hh, n, f):
    return np.array([[1 / hw, 0, 0, 0], [0, 1 / hh, 0, 0], [0, 0, -2 / (f - n), -(f + n) / (f - n)], [0, 0, 0, 1]], float)


def persp(fov, asp, n, f):
    t = 1.0 / math.tan(math.radians(fov) / 2)
    return np.array([[t / asp, 0, 0, 0], [0, t, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]], float)


class IdRenderer:
    """renders triangle soups with a kind per triangle into a small id buffer and counts front / back / occluder pixels"""
    def __init__(self, res=RES):
        import moderngl
        c = ctx(); self.res = res; self.mgl = moderngl
        self.prog = c.program(vertex_shader=VS, fragment_shader=FS_ID)
        self.fbo = c.framebuffer(color_attachments=[c.renderbuffer((res, res))], depth_attachment=c.depth_renderbuffer((res, res)))
        self.vbo = None

    def load(self, T, K):
        c = ctx()
        V = np.concatenate([np.asarray(T, 'f4').reshape(-1, 3), np.repeat(np.asarray(K, 'f4'), 3)[:, None]], 1).astype('f4')
        if self.vbo is not None: self.vao.release(); self.vbo.release()
        self.vbo = c.buffer(V.tobytes()); self.vao = c.vertex_array(self.prog, [(self.vbo, '3f 1f', 'p', 'k')])

    def count(self, mvp, eye, far, tgt, bias=0.1):
        c = ctx(); self.fbo.use(); c.enable(self.mgl.DEPTH_TEST); c.disable(self.mgl.CULL_FACE)
        self.fbo.clear(0, 0, 0, 1.0)
        self.prog['mvp'].write(np.asarray(mvp, float).T.astype('f4').tobytes()); self.prog['bias'].value = bias
        self.prog['eye'].value = tuple(float(v) for v in eye); self.prog['far'].value = float(far)
        f = np.asarray(tgt, float) - np.asarray(eye, float); self.prog['fwd'].value = tuple(float(v) for v in f / np.linalg.norm(f))
        self.vao.render(self.mgl.TRIANGLES)
        a = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(-1, 3)
        r, g, b = a[:, 0] > 127, a[:, 1] > 127, a[:, 2] > 127
        self.occ_back = int((r & g & b).sum())                      # back faces of occluders: the eye is inside a closed world mesh
        return int((r & ~g).sum()), int((g & ~r).sum()), int((b & ~r).sum())


_R = [None]


def renderer():
    if _R[0] is None: _R[0] = IdRenderer()
    return _R[0]


def exposure(T, two):
    """-> (26,) share of the model's pixels that are single-sided back faces, per DIRS direction (orthographic)"""
    T = np.asarray(T, float)
    if not len(T): return np.zeros(len(DIRS))
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); c = (lo + hi) / 2; r = max(float(np.linalg.norm(hi - lo)) / 2, 1.0)
    R = renderer(); R.load(T, np.where(two, 1.0, 0.0))
    out = np.zeros(len(DIRS))
    for i, d in enumerate(DIRS):
        mvp = ortho(r, r, 0.1, 4 * r) @ look(c + d * 2 * r, c)
        f, b, _ = R.count(mvp, c + d * 2 * r, 4 * r, c)
        out[i] = b / max(f + b, 1)
    return out


# ---------------------------------------------------------------- the map
def placed(vmap):
    """prop_static / prop_dynamic instances of the vmap: dict(model, cls, name, o, a, s)"""
    import dmx
    d = dmx.DMX.load(vmap); rows = []

    def walk(n):
        for c in n.get('children') or []:
            if c.type == 'CMapEntity':
                ep = c.get('entity_properties'); m = ep.get('model') or ''
                if m.endswith('.vmdl') and ep.get('classname') in ('prop_static', 'prop_dynamic', 'prop_physics_override', 'prop_dynamic_override'):
                    rows.append(dict(model=m, cls=ep.get('classname'), name=ep.get('targetname') or '', o=tuple(float(v) for v in c.get('origin')),
                                     a=tuple(float(v) for v in (c.get('angles') or (0, 0, 0))), s=tuple(float(v) for v in (c.get('scales') or (1, 1, 1)))))
            walk(c)
    walk(d.root.get('world'))
    return rows


def rot(a):
    import check_play as CP
    return CP.rot_matrix(a)


def audit(models, verbose=True):
    """-> {model: dict(tris, single, open, open_len, nonmanifold, exposure (26,), worst, dirs [model-space dirs exposed])}"""
    rep = {}
    stock = sorted({(_stock_of(m) or m) for m in models if not os.path.exists(os.path.join(ADDON, (_stock_of(m) or m).replace('/', os.sep)))})
    stock_dump(stock)
    for m in sorted(models):
        mm = model_mesh(m)
        if mm is None:
            rep[m] = dict(tris=None); continue
        T, two, mats = mm
        oe = open_edges(T, two)
        ex = exposure(T, two) if oe['open'] or oe['nonmanifold'] else np.zeros(len(DIRS))
        rep[m] = dict(tris=int(len(T)), two_sided=int(two.sum()), **oe, exposure=[round(float(v), 4) for v in ex],
                      worst=round(float(ex.max()), 4), dirs=[i for i in range(len(DIRS)) if ex[i] >= EXPOSED])
    return rep


def main_models(argv):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd'); ap.add_argument('vmap', nargs='?', default=os.path.join(ADDON, 'maps', 'mg_monsoon.vmap'))
    ap.add_argument('--json', default=os.path.join(OUT, 'open_edges.json')); ap.add_argument('--all', action='store_true')
    a = ap.parse_args(argv)
    rows = placed(a.vmap)
    rep = audit({r['model'] for r in rows})
    by = {}
    for r in rows: by.setdefault(r['model'], []).append(r)
    bad = sorted((m for m, v in rep.items() if v.get('tris') and v['dirs']), key=lambda m: -rep[m]['worst'] * len(by[m]))
    print('%-86s %5s %7s %6s %6s %6s %s' % ('model (placed x)', 'n', 'tris', '1-side', 'open', 'worst', 'shows back faces from (model space)'))
    for m in (sorted(rep) if a.all else bad):
        v = rep[m]
        if not v.get('tris'): print('%-86s %5d  (no mesh read)' % (m, len(by[m]))); continue
        print('%-86s %5d %7d %6d %6d %5.1f%% %s' % (m, len(by[m]), v['tris'], v['single'], v['open'], 100 * v['worst'], ', '.join(dir_name(DIRS[i]) for i in v['dirs'][:8])))
    inst = []
    for m in bad:
        for r in by[m]:
            R = rot(r['a']); w = sorted({dir_name(R @ DIRS[i]) for i in rep[m]['dirs']})
            inst.append(dict(model=m, cls=r['cls'], name=r['name'], o=[round(v) for v in r['o']], a=[round(v, 1) for v in r['a']], from_=w))
    nread = sum(1 for v in rep.values() if v.get('tris'))
    print('mv_open_edges: %d placed models (%d read), %d show back faces from at least one side (%d instances)' % (len(rep), nread, len(bad), len(inst)))
    if a.json:
        json.dump(dict(models={m: dict(v, placed=len(by[m])) for m, v in rep.items()}, dirs=DIRS.round(4).tolist(), instances=inst), open(a.json, 'w'), indent=1)
    return rep, inst


# ---------------------------------------------------------------- placement: back faces seen from where players walk
EYE_H = 64.0              # standing eye over the walk node
NEAR = 1500.0             # eyes within this of the instance (further, a fault is a few pixels)
PAD = 256.0               # occluders (world meshes, terrain) taken exactly within this of the instance; the 2.5D sight grid beyond
SHOW = 0.05               # an eye "sees back faces" when 5 % of the instance's pixels are back faces and at least MIN_PX pixels of
MIN_PX = 20               # the VIEW-wide sphere view (2 % / 6 px first: that listed 1-3 px seams between bags and pilaster joints)
MIN_REAL = 12             # and at least this many pixels on a 1920 x 1080 screen at that distance (CS2 fov 90 at 4:3: the bounds
SCREEN_K = 1440.0         # sphere is rad / d x 1440 px across), so a speck far away does not count
VIEW = 96                 # pixels across the instance's bounds sphere
NB = 48.0                 # neighbouring props within this of the instance's bounds occlude it too


def walk_eyes(sc, G):
    """walkable nodes reachable from the spawns -> (P (n, 3) eye points, cell index per eye)"""
    import check_play as CP
    from scipy import sparse
    walkable = (G.exists & ~G.blocked).ravel()
    start = []
    for e in sc['ents']:
        if re.fullmatch(r'mv_(flag)?spawn_(ct|t|[a-e])_\d+', e['name'] or ''): start += G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 40.0, 40.0)
    start = sorted(set(i for i in start if walkable[i]))
    Dw = sparse.diags(walkable.astype(np.int8)); Wa = (Dw @ G.walk @ Dw).tocsr()
    seen = CP.reach((Wa + Wa.T).tocsr(), start) if start else walkable
    idx = np.nonzero(seen)[0]
    c = idx % CP.NC; k = idx // CP.NC
    x = CP.X0 + (c // CP.NY + 0.5) * CP.CELL; y = CP.Y0 + (c % CP.NY + 0.5) * CP.CELL
    return np.stack([x, y, G.Z[k, c] + EYE_H], 1), len(start)


class TriIndex:
    """world-mesh + terrain triangles bucketed on a 256-u grid, for the near occluders of an instance"""
    def __init__(self, T, B=256.0):
        self.T = T; self.B = B
        lo = T.min(1); hi = T.max(1)
        self.lo, self.hi = lo, hi
        i0 = np.floor(lo[:, 0] / B).astype(int); i1 = np.floor(hi[:, 0] / B).astype(int)
        j0 = np.floor(lo[:, 1] / B).astype(int); j1 = np.floor(hi[:, 1] / B).astype(int)
        self.b = {}
        for t in range(len(T)):
            for i in range(i0[t], min(i1[t], i0[t] + 40) + 1):
                for j in range(j0[t], min(j1[t], j0[t] + 40) + 1):
                    self.b.setdefault((i, j), []).append(t)

    def near(self, lo, hi):
        B = self.B; ids = set()
        for i in range(int(math.floor(lo[0] / B)), int(math.floor(hi[0] / B)) + 1):
            for j in range(int(math.floor(lo[1] / B)), int(math.floor(hi[1] / B)) + 1):
                ids.update(self.b.get((i, j), ()))
        if not ids: return np.zeros((0, 3, 3))
        ids = np.fromiter(ids, np.int64)
        ok = (self.lo[ids] <= hi).all(1) & (self.hi[ids] >= lo).all(1)
        return self.T[ids[ok]]


def placement(vmap, rep=None, verbose=True, only=None, shots=None):
    """check_world 11: every placed instance of a model that shows back faces from some side (audit), drawn on the GPU from up to 32
    walkable eyes within NEAR u that have a 2.5D line of sight to it, with the world meshes and terrain within PAD u and the props within NB u as exact occluders.
    -> dict(tested, eyes, visible [rows], per_model {model: [instances, visible]})"""
    import time
    import check_play as CP
    t0 = time.time()
    rows = placed(vmap)
    rows = [r for r in rows if r['o'][2] > -9000.0 and r['cls'] == 'prop_static' or (r['cls'] != 'prop_static' and r['o'][2] > -9000.0)]
    if rep is None: rep = audit({r['model'] for r in rows}, verbose=False)
    cand = [r for r in rows if rep.get(r['model'], {}).get('dirs')]
    if only: cand = [r for r in cand if any(k in r['model'] for k in only)]
    sc = CP.load_scene(vmap); G = CP.Grid(sc); S = CP.Sight(G, sc)
    import layout as L
    cand = [r for r in cand if r['o'][2] > L.LOBBY_Z + 1500]
    E, nstart = walk_eyes(sc, G)
    from scipy.spatial import cKDTree
    kd = cKDTree(E[:, :2])
    k_ = sc['kinds']; occ = sc['tris'][(k_ == CP.K_WORLD) | (k_ == CP.K_TERRAIN)]
    TI = TriIndex(occ)
    if verbose: print('  11 open faces: %d candidate instances of %d models; %d eye nodes (from %d spawn nodes); scene %.0f s' % (
        len(cand), len({r['model'] for r in cand}), len(E), nstart, time.time() - t0), flush=True)
    # props as occluders: every placed prop (not alpha-card foliage) whose bounds come within NB u of the instance (a post pair back to
    # back, stacked bag rows, a trim on a pilaster): drawn exactly, like the world
    allr = [x for x in rows if x['o'][2] > L.LOBBY_Z + 1500]
    box = np.zeros((len(allr), 2, 3)); okp = np.zeros(len(allr), bool)
    for i, x in enumerate(allr):
        mm = model_mesh(x['model'])
        if mm is None or not len(mm[0]) or mm[1].mean() > 0.5: continue
        P8 = np.array([(a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1)], float)
        lo_, hi_ = mm[0].reshape(-1, 3).min(0), mm[0].reshape(-1, 3).max(0)
        w8 = (lo_ + P8 * (hi_ - lo_)) * np.array(x['s']) @ CP.rot_matrix(x['a']).T + np.array(x['o'])
        box[i] = (w8.min(0), w8.max(0)); okp[i] = True
    self_ix = {id(x): i for i, x in enumerate(allr)}
    R = IdRenderer(VIEW + 32)
    rng = np.random.RandomState(611)
    out = []; per = {}
    for n_, r in enumerate(cand):
        T, two, _ = model_mesh(r['model'])
        A = CP.rot_matrix(r['a']); Tw = (T * np.array(r['s'])) @ A.T + np.array(r['o'])
        lo, hi = Tw.reshape(-1, 3).min(0), Tw.reshape(-1, 3).max(0); c = (lo + hi) / 2; rad = max(float(np.linalg.norm(hi - lo)) / 2, 4.0)
        near = TI.near(lo - PAD, hi + PAD)
        nb = np.nonzero(okp & (box[:, 0] <= hi + NB).all(1) & (box[:, 1] >= lo - NB).all(1))[0]
        nt = []
        for i in nb:
            x = allr[i]
            if self_ix.get(id(r)) == i: continue
            mm = model_mesh(x['model']); nt.append((mm[0] * np.array(x['s'])) @ CP.rot_matrix(x['a']).T + np.array(x['o']))
        if nt: near = np.concatenate([near] + nt)
        R.load(np.concatenate([Tw, near]), np.concatenate([np.where(two, 1.0, 0.0), np.full(len(near), 2.0)]))
        ids = kd.query_ball_point(c[:2], NEAR)
        pm = per.setdefault(r['model'], [0, 0]); pm[0] += 1
        if not ids: continue
        P = E[ids]; d = np.linalg.norm(P - c, axis=1); P = P[d > rad + 8.0]; d = d[d > rad + 8.0]
        if not len(P): continue
        # up to 32 eyes: 16 bearings x near / far, the eye in each nearest to its band's middle distance
        az = np.arctan2(P[:, 1] - c[1], P[:, 0] - c[0]); b = ((az + math.pi) / (2 * math.pi) * 16).astype(int) % 16
        band = (d > 400.0).astype(int); pick = []
        for key in set(zip(b.tolist(), band.tolist())):
            m = np.nonzero((b == key[0]) & (band == key[1]))[0]
            pick.append(m[rng.randint(len(m))])
        P = P[pick]
        vis = S.los(P, np.repeat(c[None], len(P), 0), skip=rad + PAD * 0.5)
        P = P[vis]
        worst = (0.0, None, 0, 0.0)
        for e in P:
            fov = 2 * math.degrees(math.asin(min(0.99, rad / max(np.linalg.norm(e - c), rad + 1)))) * 1.1
            mvp = persp(fov, 1.0, 1.0, np.linalg.norm(e - c) + rad * 2 + PAD) @ look(e, c)
            f, bk, ob = R.count(mvp, e, np.linalg.norm(e - c) + rad * 2 + PAD, c)
            if R.occ_back > 0.25 * (ob + R.occ_back + f + bk): continue          # an eye inside a karst tower or a wall: nobody stands there
            sh = bk / max(f + bk, 1)
            dd = float(np.linalg.norm(e - c)); real = bk * ((rad / dd * SCREEN_K) / ((VIEW + 32) / 1.1)) ** 2
            if bk >= MIN_PX and real >= MIN_REAL and sh > worst[0]: worst = (sh, e, bk, real)
        if worst[0] >= SHOW:
            pm[1] += 1
            e = worst[1]
            if shots is not None and len(out) < shots[1]:
                os.makedirs(shots[0], exist_ok=True)
                K = np.concatenate([np.where(two, 1.0, 0.0), np.full(len(near), 2.0)])
                im = context_shot(np.concatenate([Tw, near]), K, e, c, rad)
                im.save(os.path.join(shots[0], '%03d_%s_%d_%d.png' % (len(out), r['model'].split('/')[-1][:-5], r['o'][0], r['o'][1])))
            out.append(dict(model=r['model'], name=r['name'], o=[round(v) for v in r['o']], a=[round(v, 1) for v in r['a']], s=[round(v, 2) for v in r['s']],
                            share=round(worst[0], 3), px=int(worst[2]), px1080=int(worst[3]), eye=[round(v) for v in e], seen_from=dir_name(e - c), eyes=int(len(P))))
        if verbose and n_ % 200 == 199: print('    %d / %d instances, %d with back faces in view, %.0f s' % (n_ + 1, len(cand), len(out), time.time() - t0), flush=True)
    res = dict(tested=len(cand), eye_nodes=int(len(E)), visible=out, per_model={m: v for m, v in per.items()}, seconds=round(time.time() - t0))
    return res


# ---------------------------------------------------------------- review renders
FS_SHADE = '''#version 330
uniform int mode; uniform vec3 sun; uniform float far; in vec3 vn; flat in float vk; in float vd; out vec4 o;
void main(){ vec3 N = normalize(vn); bool back = !gl_FrontFacing; gl_FragDepth = clamp((vd + (back ? 0.1 : 0.0)) / far, 0.0, 1.0);
 if (back && vk < 0.5) { if (mode == 0) discard; o = vec4(1.0, 0.0, 1.0, 1.0); return; }
 if (back) N = -N;
 float d = max(dot(N, normalize(sun)), 0.0); float sky = 0.55 + 0.45 * N.z;
 vec3 base = vk > 1.5 ? vec3(0.33, 0.36, 0.30) : vec3(0.70, 0.66, 0.58);
 o = vec4(base * (0.75 * d + 0.40 * sky + 0.08), 1.0); }'''
VS_SHADE = '''#version 330
uniform mat4 mvp; uniform vec3 eye; uniform vec3 fwd; in vec3 p; in vec3 n; in float k; out vec3 vn; flat out float vk; out float vd;
void main(){ gl_Position = mvp * vec4(p, 1); vn = n; vk = k; vd = dot(p - eye, fwd); }'''


def shade(T, K, eye, tgt, mode, W=640, H=640, fov=50.0, ortho_r=None):
    """flat-lit render; mode 0 = as CS2 draws it (single-sided back faces discarded, checker shows through), 1 = those in magenta"""
    import moderngl
    from PIL import Image
    c = ctx()
    T = np.asarray(T, float); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nl = np.linalg.norm(n, axis=1); ok = nl > 1e-9
    T = T[ok]; n = n[ok] / nl[ok][:, None]; K = np.asarray(K, float)[ok]
    V = np.concatenate([T.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(K, 3)[:, None]], 1).astype('f4')
    prog = c.program(vertex_shader=VS_SHADE, fragment_shader=FS_SHADE)
    vbo = c.buffer(V.tobytes()); vao = c.vertex_array(prog, [(vbo, '3f 3f 1f', 'p', 'n', 'k')])
    S = 2
    fbo = c.framebuffer(color_attachments=[c.renderbuffer((W * S, H * S), 4)], depth_attachment=c.depth_renderbuffer((W * S, H * S)))
    fbo.use(); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE); fbo.clear(0, 0, 0, 0)
    d = np.linalg.norm(np.asarray(eye, float) - np.asarray(tgt, float))
    P = ortho(ortho_r * W / H, ortho_r, 0.1, d * 4) if ortho_r else persp(fov, W / H, max(1.0, d * 0.02), d * 6)
    prog['mvp'].write((P @ look(eye, tgt)).T.astype('f4').tobytes()); prog['mode'].value = mode; prog['sun'].value = (-0.45, -0.35, 0.82)
    prog['eye'].value = tuple(float(v) for v in eye); prog['far'].value = float(d * 6 + 10.0)
    fw = np.asarray(tgt, float) - np.asarray(eye, float); prog['fwd'].value = tuple(float(v) for v in fw / np.linalg.norm(fw))
    vao.render(moderngl.TRIANGLES)
    img = Image.frombytes('RGBA', (W * S, H * S), fbo.read(components=4)).transpose(Image.FLIP_TOP_BOTTOM).resize((W, H), Image.LANCZOS)
    vao.release(); vbo.release(); prog.release(); fbo.release()
    bg = checker(W, H)
    bg.alpha_composite(img)
    return bg.convert('RGB')


def context_shot(T, K, eye, c, rad, W=560, H=420):
    """an instance in its surroundings from an eye, two panels: as CS2 draws it / single-sided back faces magenta"""
    from PIL import Image, ImageDraw
    d = float(np.linalg.norm(np.asarray(eye) - c)); fov = min(100.0, 2 * math.degrees(math.atan2(rad * 1.6, d)))
    img = Image.new('RGB', (W * 2, H + 18), (0, 0, 0))
    for mode in (0, 1): img.paste(shade(T, K, eye, c, mode, W, H, fov=fov), (mode * W, 18))
    ImageDraw.Draw(img).text((4, 3), 'eye %s -> %s  (GPU; left as CS2 draws it, right back faces magenta; world/terrain within 256 u dark)' % (
        [round(v) for v in eye], [round(v) for v in c]), fill=(255, 255, 255))
    return img


def checker(W, H, k=24):
    from PIL import Image
    y, x = np.mgrid[0:H, 0:W]
    a = (((x // k) + (y // k)) % 2).astype(np.uint8)
    rgb = np.where(a[..., None] > 0, np.array([58, 62, 70], np.uint8), np.array([84, 90, 100], np.uint8))
    return Image.fromarray(rgb.astype(np.uint8)).convert('RGBA')


def back_sheet(model, out, label='', T=None, two=None, views=None):
    """2 x 4 sheet: four eyes round the model (its worst back-face direction first); row 1 as CS2 draws it, row 2 back faces magenta"""
    from PIL import Image, ImageDraw
    if T is None:
        mm = model_mesh(model)
        if mm is None: print('no mesh for', model); return None
        T, two, _ = mm
    ex = exposure(T, two)
    lo, hi = T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0); c = (lo + hi) / 2; r = float(np.linalg.norm(hi - lo)) / 2
    if views is None:
        w = DIRS[int(np.argmax(ex))] if ex.max() > 0 else np.array([-0.6, -0.6, 0.5])
        az = math.atan2(w[1], w[0]); el = max(-0.2, min(0.9, w[2]))
        views = [(az + k * math.pi / 2, el if k == 0 else 0.35) for k in range(4)]
    W = 420; img = Image.new('RGB', (W * len(views), W * 2 + 40), (20, 20, 20)); dr = ImageDraw.Draw(img)
    for i, (az, el) in enumerate(views):
        h = math.sqrt(max(0.0, 1 - el * el)); d = np.array([h * math.cos(az), h * math.sin(az), el])
        eye = c + d * r * 2.6
        for mode in (0, 1):
            im = shade(T, np.where(two, 1.0, 0.0), eye, c, mode, W, W, fov=45.0)
            img.paste(im, (i * W, 40 + mode * W))
        dr.text((i * W + 6, 44), 'from %s' % dir_name(d), fill=(255, 255, 0))
    oe = open_edges(T, two)
    dr.text((6, 4), '%s  %s' % (model, label), fill=(255, 255, 255))
    dr.text((6, 20), 'GPU (moderngl). Top: as CS2 draws it (checker = seen through). Bottom: single-sided back faces magenta. '
                     '%d tris, %d open edges, worst back-face share %.1f %%' % (len(T), oe['open'], 100 * ex.max()), fill=(200, 200, 160))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    img.save(out); print('%s -> %s (worst %.1f %%)' % (model, out, 100 * ex.max()))
    return float(ex.max())


def report(res, n=40):
    from collections import Counter
    vm = Counter(v['model'] for v in res['visible'])
    for m, k in vm.most_common(n): print('    %-90s %3d of %3d placed show back faces' % (m, k, res['per_model'][m][0]))
    for v in sorted(res['visible'], key=lambda v: -v['share'])[:n]:
        print('    %5.1f %% %4d px (%4d at 1080p)  %s at %s (angles %s) from %s, eye %s' % (100 * v['share'], v['px'], v.get('px1080', 0), v['model'].split('/')[-1], v['o'], v['a'], v['seen_from'], v['eye']))
    print('11 open faces: %d instances of models with open shells tested from walkable eyes, %d show back faces (%d models); %d s' % (
        res['tested'], len(res['visible']), len(vm), res['seconds']))


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if not argv: print(__doc__); return 2
    if argv[0] == 'models':
        rep, inst = main_models(argv); return 0
    if argv[0] == 'place':
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('vmap', nargs='?', default=os.path.join(ADDON, 'maps', 'mg_monsoon.vmap'))
        ap.add_argument('--json', default=os.path.join(OUT, 'open_faces_placed.json')); ap.add_argument('--only', nargs='*')
        ap.add_argument('--shots', default=None, help='dir: context renders of the first --nshots faults'); ap.add_argument('--nshots', type=int, default=60)
        a = ap.parse_args(argv)
        res = placement(a.vmap, only=a.only, shots=(a.shots, a.nshots) if a.shots else None)
        report(res)
        if a.json: json.dump(res, open(a.json, 'w'), indent=1)
        return 1 if res['visible'] else 0
    if argv[0] == 'back':
        import argparse
        ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('models', nargs='+'); ap.add_argument('--out', required=True)
        ap.add_argument('--label', default='')
        a = ap.parse_args(argv)
        for m in a.models:
            back_sheet(m, os.path.join(a.out, m.split('/')[-1][:-5] + '_back.png'), a.label)
        return 0
    print(__doc__); return 2


if __name__ == '__main__':
    sys.exit(main())
