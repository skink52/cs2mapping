"""What mg_monsoon costs to draw, estimated from the generated map: triangles by LOD, scene objects, shadow casters, foliage cover, and what
walls and ground hide, for about 60 eye positions and 12 directions each. AI-generated (Claude) for skink52. Simulated: counts, not frame times.

usage: python mv_cost.py <map.vmap> [--json out.json] [--res 1080|1440] [--perf2] [--lods thresholds.json] [--plain] [--eyes N] [--vis cache.npz]
       python mv_cost.py --compare a.json b.json
  --perf2   apply mv_perf2 (its switches from the environment) to the entities in memory first
  --lods    {"model or file name": [[threshold, triangles], ...]}: LOD chains to use instead of the present ones (what-if)
  --vis     what is hidden, kept here: a second run on the same placement (other keys, other LODs) takes seconds instead of a minute
  --plain   also check_world 10's seven eyes, to compare with out/render_budget.json

The view model (what each number is):
- frustum: 1920 x 1080, CS2's fov 90 across 4:3 (106.3 x 73.7 deg), level from the ground, 15 deg down from the air.
- LOD: check_world's rule (threshold x 14.4 u at 1080p x scale, to the bounds centre). Fade: an object past fademaxdist is not drawn.
- hidden: the world meshes (terrain, karst, walls, temple; no tool materials, none marked visexclude) are drawn into a depth cube at each
  eye, each prop's bounds are tested against it. "pvs" = seen from any of 7 eyes 64 u around the eye (a stand-in for a vis cluster: CS2's
  real clusters are coarser, 4,096 for the whole map); "eye" = from the eye alone, the most any occlusion method could hide.
- objects: a prop_static with a fade is one object (measured on the compiled map, mv_perf.py); unfaded ones merge: one object per model in
  view; a func_water piece, a prop_dynamic: one each. World meshes are left out (merged, about the same in every variant).
- draws: objects times their materials; only when cloud_data.json carries each model's materials ("mats": export again on the PC).
- casters: props that cast, not faded, bounds centre within 4,000 u of the eye (check_world's radius), any direction, at their LOD.
- foliage cover: projected bounds area of leafy props in the frustum, clipped to it, in screens (1.0 = the whole screen once). Relative only.
"""
import argparse, json, math, os, re, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import dmx
import layout as L

FOG = 9000.0; CASTER_R = 4000.0; NYAW = 12; CELL = 64.0; RES = 256
TOOLS = ('tools/', 'briefing')
LEAFY = re.compile(r'foliage|fern|grass|reeds|bamboo|bush|dogwood|palm|taro|yucca|plant|ivy|vine|banyan|jungle_tree|mangrove|rice|weeds|flowers')


# ---------------------------------------------------------------- reading the map
def rot(a):
    p, y, r = [math.radians(v) for v in a]; cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy], [cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy], [-sp, sr * cp, cr * cp]])


def mesh_tris(m, node):
    """-> (triangles (n, 3, 3) in the world, face material index per triangle)"""
    md = m; pos = mi = None
    for s in md.get('vertexData').get('streams'):
        if s.name.startswith('position'): pos = np.asarray(s.get('data'), float)
    for s in md.get('faceData').get('streams'):
        if s.name.startswith('materialindex'): mi = np.asarray(s.get('data'), int)
    ev = np.asarray(md.get('edgeVertexIndices')); en = np.asarray(md.get('edgeNextIndices')); vdi = np.asarray(md.get('vertexDataIndices'))
    fe = np.asarray(md.get('faceEdgeIndices')); fd = np.asarray(md.get('faceDataIndices'))
    v0 = vdi[ev[fe]]; h1 = en[fe]; tri = []; tf = []; alive = np.arange(len(fe))
    for _ in range(256):
        h2 = en[h1[alive]]; go = h2 != fe[alive]; alive = alive[go]
        if not len(alive): break
        tri.append(np.stack([v0[alive], vdi[ev[h1[alive]]], vdi[ev[h2[go]]]], 1)); tf.append(alive.copy()); h1[alive] = h2[go]
    if not tri: return np.zeros((0, 3, 3)), np.zeros(0, int)
    tri = np.concatenate(tri); tf = np.concatenate(tf)
    P = pos * np.asarray(node.get('scales') or (1, 1, 1), float); a = node.get('angles') or (0, 0, 0)
    if any(a): P = P @ rot(a).T
    return (P + np.asarray(node.get('origin') or (0, 0, 0), float))[tri], (mi[fd[tf]] if mi is not None else np.zeros(len(tf), int))


class Map: pass


def load(path):
    dmx.COMPACT = True; d = dmx.DMX.load(path); return parse(list(walk(d.root.get('world'))), d)


def walk(node, parent=None):
    for c in node.get('children') or []:
        yield c, parent
        yield from walk(c, c if c.type == 'CMapEntity' else parent)


def fl(v, d=0.0):
    try: return float(v)
    except (TypeError, ValueError): return d


def parse(nodes, d=None):
    import check_world as CW
    M = Map(); M.doc = d; M.nodes = nodes; low = L.LOBBY_Z + 1000; occ = []; M.water = []; M.dyn = []; M.parts = []; props = []; M.world_tris = 0; oc_ = []
    for n, par in nodes:
        if n.type == 'CMapMesh':
            md = n.get('meshData')
            if md is None: continue
            T, mi = mesh_tris(md, n); mats = [x.lower() for x in (md.get('materials') or [])]
            if not len(T) or T[:, :, 2].max() < low: continue
            cls = par.get('entity_properties').get('classname') if par is not None else ''
            if cls == 'func_water': M.water.append((T.reshape(-1, 3).min(0), T.reshape(-1, 3).max(0), len(T))); continue
            if cls: continue
            ok = np.array([not any(k in m for k in TOOLS) for m in mats])[mi]
            M.world_tris += int(ok.sum())
            if n.get('visexclude') or not ok.any() or any(k in m for m in mats for k in ('water', 'overlay', 'decal', 'lightshaft', 'banyan_trunk')): continue
            occ.append(T[ok]); oc_.append(np.full(int(ok.sum()), int(n.get('disableShadows') or 0) == 0))
        else:
            p = n.get('entity_properties')
            if p is None: continue
            c = p.get('classname'); o = tuple(n.get('origin') or (0, 0, 0))
            if o[2] < low: continue
            if c == 'prop_static' and (p.get('model') or '').endswith('.vmdl'): props.append((n, p, o))
            elif c == 'prop_dynamic' and (p.get('model') or '').endswith('.vmdl') and p.get('startdisabled') != '1': M.dyn.append((p.get('model'), o))
            elif c == 'info_particle_system' and p.get('start_active') == '1': M.parts.append((p.get('effect_name') or '', o))
    M.occ = np.concatenate(occ).astype('f4'); M.occ_cast = np.concatenate(oc_); M.ents = [p[0] for p in props]
    M.model = np.array([p[1].get('model') for p in props]); M.O = np.array([p[2] for p in props], float)
    M.A = np.array([tuple(p[0].get('angles') or (0, 0, 0)) for p in props], float); M.S = np.array([tuple(p[0].get('scales') or (1, 1, 1)) for p in props], float)
    keys(M)
    n = len(props); M.lo = np.zeros((n, 3)); M.hi = np.zeros((n, 3)); M.C = np.zeros((n, 3)); M.ms = np.abs(M.S).max(1); M.R = np.stack([rot(a) for a in M.A]); M.rad = np.zeros(n)
    CW.model_centre(M.model[0])
    for m in sorted(set(M.model)):
        k = M.model == m; lo, hi = CW._BND(m); M.lo[k] = lo; M.hi[k] = hi
        M.rad[k] = 0.5 * np.linalg.norm((np.array(hi) - np.array(lo)) * np.abs(M.S[k]), axis=1); M.C[k], _ = CW.lod_centres(m, M.O[k], M.A[k], M.S[k])
    M.leafy = np.array([bool(LEAFY.search(m.lower())) and '_wall' not in m for m in M.model])
    return M


def keys(M):
    """(again after a pass) the entity keys that matter"""
    P = [e.get('entity_properties') for e in M.ents]
    M.fade = np.array([max(fl(p.get('fademaxdist')), 0.0) for p in P]); M.cast = np.array([(p.get('disableshadows') or '0') != '1' for p in P])
    M.lodk = np.array([int(fl(p.get('lodlevel'), -1)) for p in P]); M.solid = np.array([(p.get('solid') or '6') != '0' for p in P]); M.bake = np.array([p.get('bakelighting') == '1' for p in P])


# ---------------------------------------------------------------- eyes
def gz(x, y): return float(L.height(np.array([x], float), np.array([y], float))[0])


def eyes():
    """[(name, kind, (x, y, z))]: flags, lanes, spawns and bases on the ground (64 u over it), helicopter heights"""
    E = []; g = lambda n, k, x, y: E.append((n, k, (float(x), float(y), max(gz(x, y), L.WATER_Z) + 64.0)))
    for i, _, (x, y) in L.FLAGS:
        for t, (dx, dy) in (('', (0, 0)), ('+n', (260, 330)), ('+s', (-330, -240))): g('flag_%s%s' % (i, t), 'flag', x + dx, y + dy)
    done = []
    for k, r in enumerate(L.ROADS):
        pts = np.array([(p[0], p[1]) for p in (r['pts'] if isinstance(r, dict) else r[0] if isinstance(r[0], (list, tuple)) and len(r[0]) and isinstance(r[0][0], (list, tuple)) else r[1])], float)
        s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
        for t in np.arange(500.0, s[-1], 1000.0):
            x, y = np.interp(t, s, pts[:, 0]), np.interp(t, s, pts[:, 1])
            if all(math.hypot(x - a, y - b) > 850 for a, b in done) and len(done) < 20: done.append((x, y)); g('lane_%d_%d' % (k, t), 'lane', x, y)
    for t, (bx, by) in (('ct', L.CT_BASE), ('t', L.T_BASE)):
        for n, (dx, dy) in (('centre', (0, 0)), ('front', (-600, 600) if t == 'ct' else (600, -600)), ('left', (500, 500)), ('right', (-500, -500))): g('%s_%s' % (t, n), 'base', bx + dx, by + dy)
    for x in (-4000.0, 0.0, 4000.0):
        for y in (-3000.0, 0.0, 3000.0): E.append(('heli_%d_%d' % (x, y), 'heli', (x, y, 1500.0)))
    for n, x, y, z in (('low_river', -2500, 0, 500), ('low_b', 700, -900, 450), ('low_d', 2600, 200, 700), ('low_ct', 3000, -2000, 1000), ('high_w', -5000, -2500, 2600), ('high_e', 5000, 2500, 2600), ('high_mid', 0, 0, 3500), ('low_c', -900, 1700, 600)):
        E.append(('heli_' + n, 'heli', (float(x), float(y), float(z))))
    return E


# ---------------------------------------------------------------- what the world hides
VS = '#version 430\nuniform mat4 P; in vec3 v; void main(){ gl_Position = P * vec4(v, 1); }'
FS0 = '#version 430\nvoid main(){}'
VB = '''#version 430
uniform mat4 P; in vec3 v; in vec3 lo; in vec3 hi; in vec3 r0; in vec3 r1; in vec3 r2; in vec3 o; flat out int id;
void main(){ vec3 q = mix(lo, hi, v); vec3 w = vec3(dot(r0, q), dot(r1, q), dot(r2, q)) + o; gl_Position = P * vec4(w, 1); id = gl_InstanceID; }'''
FB = '''#version 430
layout(early_fragment_tests) in; flat in int id; layout(std430, binding = 0) buffer B { uint s[]; }; uniform uint bit; void main(){ s[id] = 1u; }'''


class Occ:
    """which boxes can be seen past the world meshes from a point (all directions)"""
    def __init__(self, tris, res=RES):
        import moderngl, gl_ctx
        self.gl = moderngl; c = self.c = gl_ctx.context(require=430); self.res = res
        self.p0 = c.program(vertex_shader=VS, fragment_shader=FS0); self.pb = c.program(vertex_shader=VB, fragment_shader=FB)
        cen = tris.mean(1); key = np.floor(cen[:, 0] / 1024).astype(int) * 1000 + np.floor(cen[:, 1] / 1024).astype(int); od = np.argsort(key, kind='stable'); tris = tris[od]; key = key[od]
        cut = np.concatenate([[0], np.nonzero(np.diff(key))[0] + 1, [len(key)]]); self.ch = [(a, b, tris[a:b].reshape(-1, 3).min(0), tris[a:b].reshape(-1, 3).max(0)) for a, b in zip(cut[:-1], cut[1:])]
        self.va = c.vertex_array(self.p0, [(c.buffer(tris.astype('f4').tobytes()), '3f', 'v')]); self.fb = c.framebuffer(depth_attachment=c.depth_texture((res, res)))
        cube = np.array([[(k >> 0) & 1, (k >> 1) & 1, (k >> 2) & 1] for k in (0, 2, 1, 1, 2, 3, 4, 5, 6, 5, 7, 6, 0, 1, 4, 1, 5, 4, 2, 6, 3, 3, 6, 7, 0, 4, 2, 2, 4, 6, 1, 3, 5, 3, 7, 5)], 'f4')
        self.cube = c.buffer(cube.tobytes()); self.n = -1

    def boxes(self, lo, hi, S, R, O):
        a = lo * S; b = hi * S; lo, hi = np.minimum(a, b) - 1.0, np.maximum(a, b) + 1.0
        self.n = len(lo); self.inst = np.concatenate([lo, hi, R.reshape(-1, 9), O], 1).astype('f4')
        c = self.c; self.vb = c.vertex_array(self.pb, [(self.cube, '3f', 'v'), (c.buffer(self.inst.tobytes()), '3f 3f 3f 3f 3f 3f/i', 'lo', 'hi', 'r0', 'r1', 'r2', 'o')]); self.ss = c.buffer(reserve=4 * self.n)

    def seen(self, pts):
        """True per box when any of the points sees it"""
        c = self.c; self.ss.clear(); self.fb.use(); c.enable(c.DEPTH_TEST); c.disable(c.CULL_FACE); self.ss.bind_to_storage_buffer(0)
        n, f = 4.0, 20000.0; pr = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)], [0, 0, -1, 0]], float)
        for e in np.atleast_2d(pts):
            for fw, up in (((1, 0, 0), (0, 0, 1)), ((-1, 0, 0), (0, 0, 1)), ((0, 1, 0), (0, 0, 1)), ((0, -1, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0)), ((0, 0, -1), (1, 0, 0))):
                fw = np.array(fw, float); up = np.array(up, float); rt = np.cross(fw, up); V = np.eye(4); V[0, :3] = rt; V[1, :3] = up; V[2, :3] = -fw; V[:3, 3] = -V[:3, :3] @ e
                m = (pr @ V).T.astype('f4').tobytes(); self.p0['P'].write(m); self.pb['P'].write(m); self.fb.clear(depth=1.0); self.fb.depth_mask = True
                for a, b, lo, hi in self.ch:
                    q = np.where(fw > 0.5, hi, lo) if fw.max() > 0.5 else np.where(fw < -0.5, lo, hi)
                    cen = (lo + hi) / 2 - e; h = (hi - lo) / 2; d = cen @ fw; r = np.abs(fw) @ h
                    if d + r < n: continue
                    if any(abs(cen @ ax) - np.abs(ax) @ h > d + r for ax in (rt, up)): continue
                    self.va.render(self.gl.TRIANGLES, vertices=(b - a) * 3, first=a * 3)
                self.fb.depth_mask = False; self.vb.render(self.gl.TRIANGLES, instances=self.n); self.fb.depth_mask = True
        return np.frombuffer(self.ss.read(), 'u4') > 0


# ---------------------------------------------------------------- counting
def chains(models, over):
    import check_world as CW
    out = {}
    for m in models:
        s = m.split('/')[-1][:-5]; out[m] = sorted((float(a), float(b)) for a, b in (over.get(m) or over.get(s) or CW.model_lods(m)))
    return out


def materials(models):
    """{model: its materials} from the exported data ("mats", export_cloud_data.py), or None while the export has none"""
    import cloud_data
    t = cloud_data.table() or {}; q = {m: (t.get('models', {}).get(m) or t.get('stock', {}).get(m) or {}).get('mats') for m in models}
    return {m: [x[0] for x in v or [['?', 0]]] for m, v in q.items()} if sum(v is not None for v in q.values()) > 0.8 * len(q) else None


def tris_at(M, ch, e, unit):
    """(triangles, LOD index) of every prop from eye e"""
    d = np.linalg.norm(M.C - e, axis=1); t = np.zeros(len(d)); lv = np.zeros(len(d), int)
    for m, k in M.by.items():
        c = ch[m]; q = np.zeros(len(k), int)
        for j in range(1, len(c)): q[d[k] >= c[j][0] * unit * M.ms[k]] = j
        f = M.lodk[k]; q = np.where(f >= 0, np.minimum(f, len(c) - 1), q); lv[k] = q; t[k] = np.array([x[1] for x in c])[q]
    return t, lv, d


def planes(yaw, pitch):
    y, p = math.radians(yaw), math.radians(pitch); fw = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)]); rt = np.array([math.sin(y), -math.cos(y), 0.0]); up = np.cross(rt, fw)
    tx, ty = 4 / 3.0, 0.75; return fw, rt, up, tx, ty


def in_view(D, r, fr):
    fw, rt, up, tx, ty = fr; z = D @ fw; ok = z > -r
    for a, t in ((D @ rt, tx), (D @ up, ty)): ok &= (np.abs(a) - t * z) / math.hypot(1, t) < r
    return ok


def cover(D, r, fr):
    """screens of projected bounds, clipped to the screen (a square of the radius' size, 60 % filled)"""
    fw, rt, up, tx, ty = fr; z = np.maximum(D @ fw, r * 0.6 + 16.0); s = r / z * 0.7; x, y = D @ rt / z, D @ up / z
    w = np.clip(np.minimum(x + s, tx) - np.maximum(x - s, -tx), 0, None); h = np.clip(np.minimum(y + s, ty) - np.maximum(y - s, -ty), 0, None); return w * h / (4 * tx * ty) * 0.6


def measure(M, E, over={}, unit=14.4, vis=None, nyaw=NYAW):
    """-> dict(views=[...], eyes=[...]). vis: {name: (seen pvs, seen eye)} from an earlier measure of the same placement"""
    M.by = {m: np.nonzero(M.model == m)[0] for m in sorted(set(M.model))}; ch = chains(M.by, over); fam = np.array([re.sub(r'_0?\d$', '', m.split('/')[-1][:-5]) for m in M.model])
    mid = np.unique(M.model, return_inverse=True)[1]; n = len(M.model); W = np.array([((a + b) / 2, (b - a)) for a, b, _ in M.water]).reshape(-1, 2, 3); Dy = np.array([o for _, o in M.dyn]).reshape(-1, 3)
    mt = materials(M.by); nm_ = np.array([len(mt[m]) for m in sorted(M.by)]) if mt else None
    if vis is None:
        vis = {}; oc = Occ(M.occ); wl = W[:, 0] - W[:, 1] / 2; wh = W[:, 0] + W[:, 1] / 2; k = len(W); I = np.tile(np.eye(3), (k, 1, 1)); Z = np.zeros((k, 3))
        oc.boxes(np.concatenate([M.lo, wl]), np.concatenate([M.hi, wh]), np.concatenate([M.S, Z + 1]), np.concatenate([M.R, I]), np.concatenate([M.O, Z]))
        for nm, kd, e in E:
            e = np.array(e); one = oc.seen(e); off = np.array([(0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, -.5)]) * CELL
            vis[nm] = (one | oc.seen(e + off), one)
    V = []; ey = []; famt = {}
    for nm, kd, e in E:
        e = np.array(e); t, lv, dc = tris_at(M, ch, e, unit); d0 = np.linalg.norm(M.O - e, axis=1); drawn = (d0 < FOG * 2) & ((M.fade <= 0) | (d0 < M.fade)); pv, one = vis[nm]; pw = pv[n:]; pv = pv[:n]; one = one[:n]
        D = M.C - e; cs = drawn & M.cast & (dc < CASTER_R)
        ey.append(dict(eye=nm, kind=kd, tris=int(t[drawn & pv].sum()), tris_open=int(t[drawn].sum()), casters=int(cs.sum()), caster_tris=int(t[cs].sum())))
        for q in range(nyaw):
            fr = planes(q * 360.0 / nyaw, -15.0 if kd == 'heli' else 0.0); f = in_view(D, M.rad, fr) & drawn; g = f & pv
            wv = in_view(W[:, 0] - e, np.linalg.norm(W[:, 1], axis=1) / 2, fr) if len(W) else np.zeros(0, bool); dyn = int(in_view(Dy - e, 60.0, fr).sum()) if len(Dy) else 0
            own = int((g & (M.fade > 0)).sum()); mer = len(np.unique(mid[g & (M.fade <= 0)])); wat = int((wv & pw).sum()); lf = g & M.leafy
            V.append(dict(eye=nm, kind=kd, yaw=int(q * 360 / nyaw), tris=int(t[g].sum()), tris_open=int(t[f].sum()), tris_eye=int(t[f & one].sum()), own=own, merged=mer, water=wat, dyn=dyn, objects=own + mer + wat + dyn,
                          props=int(g.sum()), lod=[int(t[g & (lv == j)].sum()) for j in range(5)], cover=round(float(cover(D[lf], M.rad[lf], fr).sum()), 2)))
            if mt: V[-1]['draws'] = int(nm_[mid[g & (M.fade > 0)]].sum() + nm_[np.unique(mid[g & (M.fade <= 0)])].sum()) + wat + dyn
            np_ = np.bincount(mid[g], t[g], len(M.by)); famt['t'] = famt.get('t', 0) + np_; famt['o'] = famt.get('o', 0) + np.bincount(mid[g & (M.fade > 0)], minlength=len(M.by))
    ms = sorted(M.by); nv = len(V); top = sorted(((m, int(a / nv), round(float(b) / nv, 1)) for m, a, b in zip(ms, famt['t'], famt['o'])), key=lambda r: -r[1])
    return dict(views=V, eyes=ey, models=top, props=n, faded=int((M.fade > 0).sum()), casters=int(M.cast.sum()), water=len(M.water), dyn=len(M.dyn), particles=len(M.parts), world_tris=M.world_tris, unit=unit), vis


def summary(r):
    V = r['views']; o = {}
    for k in ('tris', 'objects', 'tris_open', 'tris_eye', 'own', 'merged', 'water', 'cover', 'props') + (('draws',) if 'draws' in V[0] else ()):
        a = np.array([v[k] for v in V], float); o[k] = dict(avg=float(a.mean()), p90=float(np.percentile(a, 90)), max=float(a.max()), worst10=float(np.sort(a)[-10:].mean()))
    for k in ('tris', 'casters', 'caster_tris'): a = np.array([v[k] for v in r['eyes']], float); o['eye_' + k] = dict(avg=float(a.mean()), max=float(a.max()), worst10=float(np.sort(a)[-10:].mean()))
    return o


def show(r, name=''):
    s = summary(r); print('%s: %d props, %d with a fade, %d cast shadows, %d water pieces, %d views' % (name, r['props'], r['faded'], r['casters'], r['water'], len(r['views'])))
    for k, u in (('tris', 1e6), ('objects', 1), ('tris_open', 1e6), ('tris_eye', 1e6), ('own', 1), ('merged', 1), ('water', 1), ('cover', 1), ('eye_casters', 1), ('eye_caster_tris', 1e6)):
        print('  %-16s ' % k + '  '.join('%s %.2f' % (a, b / u) for a, b in s[k].items()))
    return s


def seven(M, unit=14.4, over={}):
    """check_world 10's figure: the 7 ground eyes, all directions, nothing hidden, fog end 9,000"""
    M.by = {m: np.nonzero(M.model == m)[0] for m in sorted(set(M.model))}; ch = chains(M.by, over); r = []
    for x, y in [c for _, _, c in L.FLAGS] + [L.CT_BASE, L.T_BASE]:
        e = np.array((x, y, float(L.gz(x, y)) + 64.0)); t, _, _ = tris_at(M, ch, e, unit); d = np.linalg.norm(M.O - e, axis=1); r.append(int(t[(d < FOG) & ((M.fade <= 0) | (d < M.fade))].sum()))
    return r


def compare(a, b, na='before', nb='after'):
    A, B = summary(a), summary(b); print('%-18s %12s %12s %8s   %12s %12s %8s' % ('', 'worst10 ' + na, nb, '', 'avg ' + na, nb, ''))
    pc = lambda x, y: '%+.1f %%' % (100 * (y / x - 1)) if x else ''
    for k in A: print('%-18s %12.0f %12.0f %8s   %12.0f %12.0f %8s' % (k, A[k]['worst10'], B[k]['worst10'], pc(A[k]['worst10'], B[k]['worst10']), A[k]['avg'], B[k]['avg'], pc(A[k]['avg'], B[k]['avg'])))
    ix = {(v['eye'], v['yaw']): v for v in b['views']}
    for k in ('tris', 'objects'):
        w = sorted(a['views'], key=lambda v: -v[k])[:10]; q = [ix[v['eye'], v['yaw']] for v in w]; x, y = sum(v[k] for v in w), sum(v[k] for v in q)
        print('the ten worst views before, by %s: %.0f -> %.0f (%s)' % (k, x / 10, y / 10, pc(x, y)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('maps', nargs='+'); ap.add_argument('--json'); ap.add_argument('--res', type=int, default=1080); ap.add_argument('--perf2', action='store_true'); ap.add_argument('--lods'); ap.add_argument('--plain', action='store_true'); ap.add_argument('--compare', action='store_true'); ap.add_argument('--eyes', type=int, default=0); ap.add_argument('--vis')
    a = ap.parse_args()
    if a.compare: compare(*[json.load(open(p)) for p in a.maps[:2]]); return 0
    t0 = time.time(); M = load(a.maps[0]); print('read: %.0f s, %d props, %d occluding triangles' % (time.time() - t0, len(M.model), len(M.occ))); over = json.load(open(a.lods)) if a.lods else {}
    if a.perf2:
        import mv_perf2; print('mv_perf2: %s' % mv_perf2.apply(M)); keys(M)
    unit = a.res * 4 / 300.0
    if a.plain: s = seven(M, unit, over); print('check_world 10 eyes: avg %.2f M, max %.2f M' % (np.mean(s) / 1e6, max(s) / 1e6))
    E = eyes(); E = E[:a.eyes] if a.eyes else E; vis = None
    if a.vis and os.path.exists(a.vis): z = np.load(a.vis); vis = {k[2:]: (z['p_' + k[2:]], z['e_' + k[2:]]) for k in z.files if k[0] == 'p'}
    if vis and len(next(iter(vis.values()))[0]) != len(M.model) + len(M.water): print('%s is of another placement: measured again' % a.vis); vis = None
    r, v = measure(M, E, over, unit, vis)
    if a.vis and not vis: np.savez_compressed(a.vis, **{c + '_' + k: q[i] for k, q in v.items() for i, c in enumerate('pe')}); show(r, os.path.basename(a.maps[0])); print('%.0f s' % (time.time() - t0))
    if a.json: json.dump(r, open(a.json, 'w'))
    return 0


if __name__ == '__main__': sys.exit(main())
