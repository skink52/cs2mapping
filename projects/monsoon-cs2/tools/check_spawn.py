"""mg_monsoon spawn-safety check (PLAN_SPAWN 5.4): how exposed each base spawn ring is, with pass targets (offline, "simulated").

usage: check_spawn.py [map.vmap] [--out DIR] [--walls walls.json] [--baseline old.json] [--scene-cache scene.pkl] [--no-png] [--cpu]
                      [--play-json out/check_play.json]

The scene and the sight grids are check_play's own (load_scene, Grid, Sight: terrain, world meshes, solid prop hulls, trunks; foliage
taller than 60 u only in the soft grid), with the parked helicopters taken out (they leave; their hulls made a 2.5D column over the
pilot spots). Rules, the same as the gen 7a LOS study (scratch spawn/los, PLAN_SPAWN 1-3):
  eye 64 over the feet at both ends; threats = walkable cells (64-u grid, the CT spawn ring's walk component) outside the defender's own
  zone (the base's inside polygon when known: a walls json "inside", or the built T perimeter found in the grid along
  layout_perim.t_line; else the disc, CT: wire r + 48, T: plateau r) plus the karst crown cells (helicopter-inserted perches: every
  standable cell of each crown's top mass, rim included; "core" in the json = the gen 7a study's r < 0.75 r sample); lines longer than
  8,192 u (3D, CS2's bullet trace) are ignored. "Hard" = solids and terrain block; "soft" = foliage too.
Line of sight runs on the GPU (moderngl compute, the 2.5D march of check_play.Sight.los); --cpu only if the GPU path fails.

  S1a T ring: ground cells that see a spawn point hard, 3000-8192 u / 1000-3000 u / < 1000 u   pass 0 / <= 60 / <= 20
  S1b CT ring: ground cells hard, 1000-3000 u / < 1000 u                                  pass <= 40 / <= 20
  S1c karst crown cells that see the T ring / the CT ring, hard, camo nets count          pass 0 / 0
  S2  pilot spots and kit rack, ground cells hard, all bands (warn only)                   T <= 300 / <= 60, CT <= 60 / <= 20
  S3  walk-out: share of the cells walkable within 5 s of the ring, inside the base (SPAWNSAFE.BASE disc: past the gate he has left
      the base and B4 cover ends), seen hard by a ground threat 3000-8192 u away    pass <= 20 % each ("uncapped" column: every 5-s cell)
  S4a CT in-base cells (32-u grid, r < wire r 1090) with a hard line > 2500 u to ground outside                     pass <= 60
  S4b report only: T in-base share of the map seen > 2500 u; each flag disc seen from each base (hard / soft), with the B2 band
  S6  sanctuary geometry: every pad, pad steal circle, gun / rocket pit, FDC, ammo point, tunnel / sap portal outside SANCT.R of its
      own ring; SPAWNSAFE.BASE centres within 1 u of layout.py (read from src/08_cfg_spawn.js; the plan's values when it is missing)
  S5  is check_play / check_world / mv_placecheck / render_budget, run on their own; --play-json lists check_play's failed checks.

--walls adds what-if blockers to the grids before measuring (a harness for walls that are planned but not built yet):
  [{"pts": [[x, y], ...], "h": 130 | "top_z": 430, "t": 24, "soft": true, "closed": false, "name": "..."},   a wall polyline
   {"poly": [[x, y], ...], "z": 450, "net": true, "name": "..."},                                             a camo net (S1c only)
   {"inside": [[x, y], ...], "team": "t" | "ct"}]                       the base's inside for S3 (default the SPAWNSAFE.BASE disc)
  "h" is over the ground under each cell; "top_z" is absolute. A net only blocks in S1c (lines from above), like a stock camo_net.
"alt" beside a verdict: the same count without the 8,192-u cap and the nets (S1, S2, S4a: the plan's gen 7a figures are these),
or for S3 over every 5-s cell. --baseline prints each metric beside the same metric from an earlier check_spawn.json (the gen 7a run).

Caches: the scene comes from out/cache (read only) when check_play's file for this vmap is there and loads; a 0-byte or unreadable
file is a miss, never loaded. Misses rebuild into <out>/cache (atomic writes; bad files there are removed and rebuilt). The grids
(sight, walk graph) are cached there by the vmap, the model hulls and check_play.py.
Writes <out>/check_spawn.json, sightlines.txt, exposure_ct.png, exposure_t.png. Exit 1 when a pass target fails (S2 / S4b never fail).
Default out: out/spawn/<vmap name>. Default vmap: out/ov7/mg_monsoon_ov7e.vmap (gen 7a, the baseline).
"""
import os, sys, json, math, re, time, pickle, glob, shutil, argparse, hashlib
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.normpath(os.path.join(HERE, '..'))
sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True      # big maps as packed arrays: a tenth of the memory (dmx.COMPACT)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
import layout as L

EYE = 64.0
MAXD = 8192.0                 # CS2 bullet trace length: longer lines are no threat
RUN = 225.0                   # u/s, rifle run speed (AK 215, M4 225, SSG 230)
WALK_S = 5.0                  # S3: the first 5 s of walking out
LANE = 2500.0                 # S4: a sight lane longer than this
BANDS = ((0.0, 1000.0, 'close'), (1000.0, 3000.0, 'rifle'), (3000.0, MAXD, 'sniper'))
# PLAN_SPAWN 3 defaults (used when src/08_cfg_spawn.js is not there yet)
PLAN_CFG = dict(BASE={2: ((-3900.0, 2900.0), 1150.0), 3: ((3900.0, -2900.0), 1150.0)}, SANCT_R={2: 230.0, 3: 270.0},
                FALLOFF=dict(FULL=1800.0, FAR=3000.0, MIN=0.25))
TARGETS = dict(S1a=(0, 60, 20), S1b=(40, 20), S1c=(0, 0), S2_T=(300, 60), S2_CT=(60, 20), S3=20.0, S4a=60)
PLAN_BASE = dict(S1a=(603, 834), S1b=(233, 55), S1c=(118, 117), S2_T=(1481, 916), S2_CT=(325, 130), S3=(95.2, 15.1), S4a=432)   # PLAN_SPAWN 5.4 (uncapped)


def log(*a):
    print(*a, flush=True)


# ================================================================ scene + grids, with safe caches
def _try_pickle(path):
    """a cache file -> its object, or None when it is missing, 0 bytes or unreadable (never trust a 0-byte file)"""
    try:
        if not os.path.isfile(path) or os.path.getsize(path) == 0: return None
        with open(path, 'rb') as f: return pickle.load(f)
    except Exception as e:     # partial write, old format, another process mid-write
        log('  cache %s unreadable (%s): miss' % (os.path.basename(path), type(e).__name__))
        return None


def _atomic_pickle(obj, path):
    tmp = path + '.tmp%d' % os.getpid()
    with open(tmp, 'wb') as f: pickle.dump(obj, f, protocol=4)
    os.replace(tmp, path)


def _purge_bad(cdir, pattern):
    for f in glob.glob(os.path.join(cdir, pattern)):
        if os.path.getsize(f) == 0 or _try_pickle(f) is None:
            log('  removing bad cache file %s' % os.path.basename(f))
            try: os.remove(f)
            except OSError: pass


def load_scene_safe(CP, vm, cdir, explicit=None):
    """check_play's scene for vm: an explicit pickle, else out/cache (read only), else rebuilt into cdir"""
    if explicit:
        sc = _try_pickle(explicit)
        if sc is None or 'tris' not in sc: raise SystemExit('--scene-cache %s is missing, 0 bytes or not a scene' % explicit)
        log('  scene from --scene-cache %s' % explicit); return sc, 'explicit'
    st = os.stat(vm)
    key = '%d_%d_%s_%s' % (st.st_size, int(st.st_mtime), '-'.join(CP.TERRAIN_MATS)[-40:].replace('/', '_'), CP.hull_sig()) + '_bc1_fx1'
    proj = os.path.join(CP.OUT, 'cache', 'play_scene_%s.pkl' % key)
    sc = _try_pickle(proj)
    if sc is not None and 'tris' in sc:
        log('  scene from out/cache (read only)'); return sc, 'out/cache'
    if os.path.exists(proj): log('  out/cache file for this vmap is %d bytes / unreadable: treated as a miss' % os.path.getsize(proj))
    # rebuild with check_play's loader, its cache redirected into cdir (props.json copied: the bounds table is read from OUT)
    own = os.path.dirname(cdir)
    os.makedirs(os.path.join(own, 'cache'), exist_ok=True)
    pj = os.path.join(CP.OUT, 'props.json'); pj2 = os.path.join(own, 'props.json')
    if not os.path.exists(pj2) or os.path.getmtime(pj2) < os.path.getmtime(pj): shutil.copy2(pj, pj2)
    _purge_bad(os.path.join(own, 'cache'), 'play_scene_*.pkl')
    old = CP.OUT; CP.OUT = own
    try:
        for attempt in (0, 1):
            try:
                sc = CP.load_scene(vm, True); break
            except (EOFError, pickle.UnpicklingError, AttributeError, ValueError) as e:
                if attempt: raise
                log('  own scene cache unreadable (%s): rebuilding' % type(e).__name__)
                for f in glob.glob(os.path.join(own, 'cache', 'play_scene_*.pkl')): os.remove(f)
    finally:
        CP.OUT = old
    return sc, 'check_play.load_scene into %s' % os.path.join(own, 'cache')


def grids_key(CP, vm, explicit):
    st = os.stat(vm); cs = os.stat(CP.__file__)
    src = 'x%s' % hashlib.md5(os.path.abspath(explicit).encode()).hexdigest()[:8] if explicit else CP.hull_sig()
    return 'spawn_grids_%d_%d_%s_cp%d_%d_noheli' % (st.st_size, int(st.st_mtime), src, cs.st_size, int(cs.st_mtime) % 100000000)


def build_grids(CP, vm, cdir, explicit=None):
    """-> dict(hard, soft, foot, Z, terr, water, R, K, walk, ents, props): cached in cdir"""
    os.makedirs(cdir, exist_ok=True)
    key = grids_key(CP, vm, explicit)
    gp = os.path.join(cdir, key + '.pkl')
    g = _try_pickle(gp)
    if g is not None and 'hard' in g:
        log('  grids from cache %s' % os.path.basename(gp)); return g
    if os.path.exists(gp): os.remove(gp)
    from collections import Counter
    from scipy.sparse import csgraph
    t0 = time.time()
    sc, src = load_scene_safe(CP, vm, cdir, explicit)
    log('  scene (%s) %.0fs: %d tris, %d props' % (src, time.time() - t0, len(sc['tris']), len(sc['props'])))
    heli = [i for i, p in enumerate(sc['props']) if re.match(r'mv_(heli|rotor|tail|dgun)_(ct|t)_\d+$', p['name'] or '')]
    keep = ~np.isin(sc['srcs'], heli)
    sc = dict(sc, tris=sc['tris'][keep], kinds=sc['kinds'][keep], srcs=sc['srcs'][keep], trunks=[t for t in sc['trunks'] if t[5] not in heli])
    log('  parked helicopters out: %d props, %d tris' % (len(heli), int((~keep).sum())))
    G = CP.Grid(sc, True)
    ents = sc['ents']
    ct_sp = [e for e in ents if re.fullmatch(r'mv_spawn_ct_\d+', e['name'] or '')]
    start = sorted(set(sum((G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8, 40, 40) for e in ct_sp), [])))
    if not start: raise SystemExit('no walk nodes at the CT spawn ring (mv_spawn_ct_*)')
    ncomp, lab = csgraph.connected_components(G.walk, directed=True, connection='strong')
    home = Counter(lab[start].tolist()).most_common(1)[0][0]
    R = lab == home
    SG = CP.Sight(G, sc)
    foot = CP._foot(G, R)
    props = [dict(model=p['model'], name=p['name'], o=p['o'], lo=p['lo'], hi=p['hi'], poly=p['poly'], solid=p['solid']) for p in sc['props']]
    g = dict(hard=SG.hard.astype(np.float32), soft=SG.soft.astype(np.float32), foot=foot.astype(np.float32), Z=G.Z.astype(np.float32),
             terr=G.terr.astype(np.float32), water=G.water.astype(np.float32), R=R, K=int(G.K), walk=G.walk.tocsr(),
             ents=ents, props=props, scene_src=src)
    _atomic_pickle(g, gp)
    for f in glob.glob(os.path.join(cdir, 'spawn_grids_*.pkl')):
        if os.path.abspath(f) != os.path.abspath(gp):
            try: os.remove(f)
            except OSError: pass
    log('  grids %.0fs (walk nodes in the CT component %d)' % (time.time() - t0, int(R.sum())))
    return g


# ================================================================ line of sight (GPU compute, CPU fallback)
_CS = """
#version 430
layout(local_size_x = 256) in;
layout(std430, binding = 0) readonly buffer Obs { vec4 obs[]; };
layout(std430, binding = 1) readonly buffer Tgt { vec4 tgt[]; };
layout(std430, binding = 2) writeonly buffer Res { uint res[]; };
layout(r32f, binding = 0) uniform readonly image2D H;
layout(r32f, binding = 1) uniform readonly image2D S;
uniform uint nobs; uniform uint ntgt; uniform uint o0; uniform vec2 org; uniform float cell; uniform ivec2 size;
uniform float skip_h; uniform float skip_s;
void main() {
    uint gid = gl_GlobalInvocationID.x;
    if (gid >= nobs * ntgt) return;
    uint oi = o0 + gid / ntgt; uint ti = gid % ntgt;
    vec3 A = obs[oi].xyz; vec3 B = tgt[ti].xyz;
    float d = length(B.xy - A.xy);
    if (d < 1.0) { res[gid] = 0u; return; }
    int n = max(2, int(d / cell));
    bool vh = true, vs = true;
    for (int s = 1; s < n; s++) {
        float t = float(s) / float(n); float dd = d * t; vec3 P = mix(A, B, t);
        ivec2 ij = clamp(ivec2(floor((P.xy - org) / cell)), ivec2(0), size - 1);
        if (vh && !(dd < skip_h || d - dd < skip_h) && imageLoad(H, ij).r > P.z) vh = false;
        if (vs && !(dd < skip_s || d - dd < skip_s) && imageLoad(S, ij).r > P.z) vs = false;
        if (!vh && !vs) break;
    }
    res[gid] = (vh ? 1u : 0u) | (vs ? 2u : 0u);
}
"""


class LOS:
    """los(O, T, grid) -> uint8 (n, m): bit 1 = hard line of sight (grid: 'hard' or 'net'), bit 2 = soft (foliage too)"""

    def __init__(self, grids, geo, cpu=False):
        self.grids = grids; self.X0, self.Y0, self.CELL, self.NX, self.NY = geo
        self.gpu = None; self.renderer = 'cpu (numpy)'
        if not cpu:
            try:
                import moderngl
                ctx = __import__("gl_ctx").context(require=430)
                prog = ctx.compute_shader(_CS)
                tex = {k: ctx.texture((self.NX, self.NY), 1, np.ascontiguousarray(v.T.astype(np.float32)).tobytes(), dtype='f4') for k, v in grids.items()}
                self.gpu = dict(ctx=ctx, prog=prog, tex=tex); self.renderer = 'gpu ' + ctx.info.get('GL_RENDERER', '?')
            except Exception as e:
                log('  GPU path failed (%s: %s): CPU fallback (slow)' % (type(e).__name__, e))

    def __call__(self, O, T, grid='hard', skip_h=48.0, skip_s=96.0):
        O = np.asarray(O, np.float32).reshape(-1, 3); T = np.asarray(T, np.float32).reshape(-1, 3)
        if not len(O) or not len(T): return np.zeros((len(O), len(T)), np.uint8)
        return self._gpu(O, T, grid, skip_h, skip_s) if self.gpu else self._cpu(O, T, grid, skip_h, skip_s)

    def _gpu(self, O, T, grid, skip_h, skip_s, pairs_per=1 << 21):
        G = self.gpu; ctx, prog = G['ctx'], G['prog']
        n, m = len(O), len(T)
        ob = ctx.buffer(np.c_[O, np.zeros(n, np.float32)].astype(np.float32).tobytes())
        tb = ctx.buffer(np.c_[T, np.zeros(m, np.float32)].astype(np.float32).tobytes())
        per = max(1, pairs_per // m)
        rb = ctx.buffer(reserve=min(per, n) * m * 4)
        ob.bind_to_storage_buffer(0); tb.bind_to_storage_buffer(1); rb.bind_to_storage_buffer(2)
        G['tex'][grid].bind_to_image(0, read=True, write=False); G['tex']['soft'].bind_to_image(1, read=True, write=False)
        prog['ntgt'].value = m; prog['org'].value = (self.X0, self.Y0); prog['cell'].value = self.CELL; prog['size'].value = (self.NX, self.NY)
        prog['skip_h'].value = skip_h; prog['skip_s'].value = skip_s
        out = np.zeros((n, m), np.uint8)
        for o0 in range(0, n, per):
            k = min(per, n - o0)
            prog['nobs'].value = k; prog['o0'].value = o0
            prog.run((k * m + 255) // 256); ctx.finish()
            out[o0:o0 + k] = np.frombuffer(rb.read(size=k * m * 4), np.uint32).reshape(k, m).astype(np.uint8)
        for b in (ob, tb, rb): b.release()
        return out

    def march(self, A, B, H, skip):
        """per pair (A[i], B[i]): check_play.Sight.los"""
        d = np.hypot(B[:, 0] - A[:, 0], B[:, 1] - A[:, 1]); n = int(max(2, d.max() / self.CELL)) if len(d) else 2
        ns = np.maximum(2, (d / self.CELL).astype(np.int64))
        vis = np.ones(len(A), bool)
        for s in range(1, n):
            act = s < ns
            if not act.any(): break
            t = s / ns; dd = d * t
            P = A + (B - A) * t[:, None]
            i = np.clip(np.floor((P[:, 0] - self.X0) / self.CELL).astype(np.int64), 0, self.NX - 1); j = np.clip(np.floor((P[:, 1] - self.Y0) / self.CELL).astype(np.int64), 0, self.NY - 1)
            vis &= ~act | (H[i, j] <= P[:, 2]) | (dd < skip) | (d - dd < skip)
        return vis

    def _cpu(self, O, T, grid, skip_h, skip_s, chunk=200000):
        n, m = len(O), len(T); out = np.zeros((n, m), np.uint8)
        per = max(1, chunk // m)
        for o0 in range(0, n, per):
            A = np.repeat(O[o0:o0 + per], m, 0); B = np.tile(T, (min(per, n - o0), 1))
            h = self.march(A, B, self.grids[grid], skip_h); s = self.march(A, B, self.grids['soft'], skip_s)
            out[o0:o0 + per] = (h.astype(np.uint8) | (s.astype(np.uint8) << 1)).reshape(-1, m)
        return out


# ================================================================ the check
class World:
    def __init__(self, g, CP, walls=None, cpu=False):
        self.CP = CP
        self.X0, self.Y0, self.CELL, self.NX, self.NY = CP.X0, CP.Y0, CP.CELL, CP.NX, CP.NY
        self.NC = self.NX * self.NY
        self.hard = np.array(g['hard'], np.float32); self.soft = np.array(g['soft'], np.float32)
        self.foot = np.asarray(g['foot']).reshape(self.NX, self.NY); self.Z = g['Z']; self.terr = np.asarray(g['terr']).reshape(self.NX, self.NY)
        self.water = np.asarray(g['water']).reshape(self.NX, self.NY)
        self.R = g['R']; self.K = g['K']; self.walk = g['walk']; self.ents = g['ents']; self.props = g['props']
        self.BY = {e['name']: e for e in self.ents if e['name']}
        CX = self.X0 + (np.arange(self.NX) + 0.5) * self.CELL; CY = self.Y0 + (np.arange(self.NY) + 0.5) * self.CELL
        self.XX, self.YY = np.meshgrid(CX, CY, indexing='ij')
        self.gnd = np.where(np.isfinite(self.foot), self.foot, np.where(self.terr > -1e8, self.terr, 0.0))
        self.net = self.hard.copy(); self.nets = []
        for p in self.props:
            if 'camo_net' in (p['model'] or ''):
                self._net(p['poly'], p['hi'][2] - 0.15 * (p['hi'][2] - p['lo'][2]), p['name'] or p['model'].split('/')[-1])
        self.walls = []; self.inside = {}; self.inside_src = {}; self.wall_lines = []
        for w in (walls or []): self._wall(w)
        self.los = LOS(dict(hard=self.hard, soft=self.soft, net=np.maximum(self.net, self.hard)), (self.X0, self.Y0, self.CELL, self.NX, self.NY), cpu)

    # ---- what-if blockers
    def _cells_poly(self, poly):
        P = np.asarray(poly, float)
        i0, j0 = self.ij(P[:, 0].min(), P[:, 1].min()); i1, j1 = self.ij(P[:, 0].max(), P[:, 1].max())
        i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, self.NX - 1), min(j1, self.NY - 1)
        if i1 < i0 or j1 < j0: return np.zeros((0,), np.int64), np.zeros((0,), np.int64)
        xs, ys = self.XX[i0:i1 + 1, j0:j1 + 1], self.YY[i0:i1 + 1, j0:j1 + 1]
        inside = np.zeros(xs.shape, bool)
        for k in range(len(P)):
            (ax, ay), (bx, by) = P[k], P[(k + 1) % len(P)]
            c = ((ay > ys) != (by > ys)) & (xs < (bx - ax) * (ys - ay) / np.where(by - ay == 0, 1e-9, by - ay) + ax)
            inside ^= c
        ii, jj = np.nonzero(inside)
        return ii + i0, jj + j0

    def _net(self, poly, z, name):
        ii, jj = self._cells_poly(poly)
        self.net[ii, jj] = np.maximum(self.net[ii, jj], z)
        self.nets.append(dict(name=name, z=round(float(z)), cells=int(len(ii))))

    def _wall(self, w):
        if 'inside' in w:      # the base's inside for S3 (a polygon; default: the SPAWNSAFE.BASE disc)
            ii, jj = self._cells_poly(w['inside']); m = np.zeros((self.NX, self.NY), bool); m[ii, jj] = True
            self.inside[w['team']] = m; self.inside_src[w['team']] = 'walls json polygon'; return
        if w.get('net') or ('poly' in w and 'pts' not in w):
            self._net(w['poly'], float(w['z']), w.get('name', 'net')); return
        P = np.asarray(w['pts'], float); t = float(w.get('t', 24.0))
        if w.get('closed'): P = np.r_[P, P[:1]]
        m = np.zeros((self.NX, self.NY), bool)
        for a, b in zip(P[:-1], P[1:]):
            lo = np.minimum(a, b) - t; hi = np.maximum(a, b) + t
            i0, j0 = self.ij(*lo); i1, j1 = self.ij(*hi)
            i0, j0 = max(i0, 0), max(j0, 0); i1, j1 = min(i1, self.NX - 1), min(j1, self.NY - 1)
            if i1 < i0 or j1 < j0: continue
            xs, ys = self.XX[i0:i1 + 1, j0:j1 + 1], self.YY[i0:i1 + 1, j0:j1 + 1]
            ab = b - a; L2 = max(float(ab @ ab), 1e-9)
            u = np.clip(((xs - a[0]) * ab[0] + (ys - a[1]) * ab[1]) / L2, 0, 1)
            dd = np.hypot(xs - (a[0] + u * ab[0]), ys - (a[1] + u * ab[1]))
            m[i0:i1 + 1, j0:j1 + 1] |= dd <= t / 2 + self.CELL / 2
        top = np.full((self.NX, self.NY), float(w['top_z'])) if 'top_z' in w else self.gnd + float(w['h'])
        self.hard[m] = np.maximum(self.hard[m], top[m])
        if w.get('soft', True): self.soft[m] = np.maximum(self.soft[m], top[m])
        self.net[m] = np.maximum(self.net[m], top[m])
        self.walls.append(dict(name=w.get('name', 'wall'), cells=int(m.sum()), top=w.get('top_z', 'gnd+%s' % w.get('h'))))
        self.wall_lines.append(P.tolist())

    def perim_inside(self):
        """the built T perimeter (tools/layout_perim.py, SP3) as the T inside polygon, when the grid shows it: >= 70 % of the wall
        line's non-karst points stand at least T_TOP - 30 high in the hard grid. -> a note for the log"""
        if 't' in self.inside: return 'T inside: walls json polygon'
        try:
            import layout_perim as LP
            line = LP.t_line()
        except Exception as e:
            return 'T inside: SPAWNSAFE.BASE disc (layout_perim not usable: %s)' % type(e).__name__
        pts = [(q[2], q[3]) for q in line]; wall = [(q[2], q[3]) for q in line if q[4] != 'karst']
        hi = []
        for x, y in wall:
            i, j = self.ij(x, y)
            if 0 <= i < self.NX and 0 <= j < self.NY: hi.append(float(self.hard[max(i - 1, 0):i + 2, max(j - 1, 0):j + 2].max()) >= LP.T_TOP - 30.0)
        share = float(np.mean(hi)) if hi else 0.0
        if share < 0.7:
            return 'T inside: SPAWNSAFE.BASE disc (the layout_perim wall line is not in this map: %.0f %% of it stands)' % (share * 100)
        ii, jj = self._cells_poly(pts); m = np.zeros((self.NX, self.NY), bool); m[ii, jj] = True
        self.inside['t'] = m; self.inside_src['t'] = 'built perimeter (layout_perim.t_line, %.0f %% standing)' % (share * 100)
        return 'T inside: ' + self.inside_src['t']

    # ---- helpers
    def ij(self, x, y):
        return int((x - self.X0) // self.CELL), int((y - self.Y0) // self.CELL)

    def walk_cells(self, step=4):
        m = np.isfinite(self.foot) & L.in_ring(self.XX, self.YY, 160.0)
        sub = np.zeros_like(m); sub[::step, ::step] = True
        ii, jj = np.nonzero(m & sub)
        return np.c_[self.XX[ii, jj], self.YY[ii, jj], self.foot[ii, jj] + EYE], ii, jj

    def karst_crowns(self, step=4, core_only=False):
        """the crown perches: every standable (<= 45 deg) cell of the crown mass (top surface over base + 0.8 h, within 1.5 r, connected
        to the r < 0.75 r core). The gen 7a study took the core only; its flat top runs out to ~1.1 r, so the rim (where a sniper lies
        and where the A5 lip boulders go) was never sampled (review 22 Dec: K1 rim cells see the T ring past the plan's net).
        core_only=True gives the old sample (the 'core' figures in the json)."""
        from scipy import ndimage
        out = []; lab = []
        Zs = np.asarray(self.Z).reshape(-1, self.NX, self.NY)
        Z0 = np.where(np.isfinite(Zs), Zs, -np.inf).max(0)          # the top surface of every layer
        Zf = np.where(np.isfinite(Z0), Z0, -1e4)
        flat = np.hypot(np.gradient(Zf, axis=0), np.gradient(Zf, axis=1)) / self.CELL <= 1.0
        for (kx, ky, r, h, sd) in L.KARST:
            base = float(L.gz(kx, ky)); d = np.hypot(self.XX - kx, self.YY - ky)
            top = np.isfinite(Z0) & (Z0 > base + 0.8 * h)
            core = top & (d < r * 0.75)
            if core_only: m = core
            else:
                lb, _ = ndimage.label(top & (d < 1.5 * r))
                ids = np.unique(lb[core]); ids = ids[ids > 0]
                m = (np.isin(lb, ids) & flat) | core
            sub = np.zeros_like(m); sub[::step, ::step] = True
            ii, jj = np.nonzero(m & sub)
            if not len(ii): ii, jj = np.nonzero(m)
            out.append(np.c_[self.XX[ii, jj], self.YY[ii, jj], Z0[ii, jj] + EYE]); lab += ['K%d%s' % (sd, '*' if sd in L.KARST_LANDABLE else '')] * len(ii)
        return (np.concatenate(out) if out else np.zeros((0, 3))), np.array(lab)

    def spawn_pts(self, tag):
        es = sorted((e for e in self.ents if re.fullmatch(r'mv_spawn_%s_\d+' % tag, e['name'] or '')), key=lambda e: e['name'])
        return np.array([(e['o'][0], e['o'][1], e['o'][2] - 8.0 + EYE) for e in es]).reshape(-1, 3), [e['name'] for e in es]

    def pads(self, tag):
        return [e for e in self.ents if re.fullmatch(r'mv_pad_%s_\d+' % tag, e['name'] or '')]

    def pilot_pts(self, tag):
        out = []
        for e in self.pads(tag):
            yaw = math.radians(e['a'][1]); px_, py_, pz = e['o']
            out.append((px_ - 190 * math.sin(yaw), py_ + 190 * math.cos(yaw), pz + 8 + EYE))   # 20_players.js deploy: 190 u along the pad's left
        return np.array(out).reshape(-1, 3)

    def kit_pt(self, tag):
        e = self.BY.get('mv_kit_' + tag)
        return None if e is None else np.array([[e['o'][0] - 40.0, e['o'][1], e['o'][2] - 30.0 + EYE]])

    def walk_dist(self, sources, limit):
        """walking distance from the spawn points to every cell (16-u walk graph), inf past limit"""
        from scipy import sparse
        from scipy.sparse import csgraph
        W = self.walk.tocoo(); R = self.R; NC = self.NC; NY = self.NY
        r, c = W.row, W.col; ok = R[r] & R[c]; r, c = r[ok], c[ok]
        cr, cc = r % NC, c % NC
        w = np.maximum(self.CELL * np.hypot(cr // NY - cc // NY, cr % NY - cc % NY), 1.0)
        M = sparse.csr_matrix((w, (r, c)), shape=W.shape)
        src = set()
        for (x, y, z) in sources:
            i, j = self.ij(x, y); zf = z - EYE
            for k in range(self.K):
                zz = self.Z[k, i * NY + j]
                if np.isfinite(zz) and abs(zz - zf) < 40 and R[k * NC + i * NY + j]: src.add(k * NC + i * NY + j)
        dc = np.full(NC, np.inf)
        if not src: return dc.reshape(self.NX, self.NY)
        dist = csgraph.dijkstra(M, indices=sorted(src), min_only=True, limit=limit)
        fin = np.isfinite(dist)
        np.minimum.at(dc, np.nonzero(fin)[0] % NC, dist[fin])
        return dc.reshape(self.NX, self.NY)


def d2(A, B):
    return np.hypot(B[None, :, 0] - A[:, None, 0], B[None, :, 1] - A[:, None, 1]).astype(np.float32)


def d3(A, B):
    return np.sqrt((B[None, :, 0] - A[:, None, 0]) ** 2 + (B[None, :, 1] - A[:, None, 1]) ** 2 + (B[None, :, 2] - A[:, None, 2]) ** 2).astype(np.float32)


def place_name(x, y):
    best = [(math.hypot(x - fx, y - fy), 'flag %s %s' % (l.upper(), nm)) for l, nm, (fx, fy) in L.FLAGS]
    best.append((math.hypot(x - L.CT_BASE[0], y - L.CT_BASE[1]), 'CT firebase')); best.append((math.hypot(x - L.T_BASE[0], y - L.T_BASE[1]), 'T camp'))
    for (kx, ky, r, h, sd) in L.KARST: best.append((math.hypot(x - kx, y - ky) - r, 'karst K%d' % sd))
    d, nm = min(best)
    return nm if d < 600 else '%s +%d u' % (nm, int(d))


def bearing(c, x, y):
    return math.degrees(math.atan2(y - c[1], x - c[0])) % 360.0


def read_cfg():
    """CONFIG.SPAWNSAFE from src/08_cfg_spawn.js (regex; SP1's file), else the plan's values"""
    p = os.path.join(PROJ, 'src', '08_cfg_spawn.js')
    cfg = json.loads(json.dumps(PLAN_CFG)); cfg['BASE'] = dict(PLAN_CFG['BASE']); cfg['SANCT_R'] = dict(PLAN_CFG['SANCT_R'])
    cfg['src'] = 'PLAN_SPAWN 3 defaults (src/08_cfg_spawn.js not found)'
    if not os.path.exists(p): return cfg
    s = re.sub(r'//[^\n]*', '', open(p, encoding='utf-8').read())
    num = r'(-?\d+(?:\.\d+)?)'
    ok = True
    for t in (2, 3):
        m = re.search(r'BASE\s*:\s*\{.*?\b%d\s*:\s*\{\s*c\s*:\s*\[\s*%s\s*,\s*%s\s*\]\s*,\s*r\s*:\s*%s' % (t, num, num, num), s, re.S)
        if m: cfg['BASE'][t] = ((float(m.group(1)), float(m.group(2))), float(m.group(3)))
        else: ok = False
    m = re.search(r'SANCT\s*:\s*\{.*?R\s*:\s*\{\s*2\s*:\s*%s\s*,\s*3\s*:\s*%s' % (num, num), s, re.S)
    if m: cfg['SANCT_R'] = {2: float(m.group(1)), 3: float(m.group(2))}
    else: ok = False
    m = re.search(r'FALLOFF\s*:\s*\{[^}]*?FULL\s*:\s*%s[^}]*?FAR\s*:\s*%s[^}]*?MIN\s*:\s*%s' % (num, num, num), s, re.S)
    if m: cfg['FALLOFF'] = dict(FULL=float(m.group(1)), FAR=float(m.group(2)), MIN=float(m.group(3)))
    cfg['src'] = 'src/08_cfg_spawn.js' + ('' if ok else ' (partly parsed: plan defaults filled in)')
    return cfg


def falloff(d, F):
    if d <= F['FULL']: return 1.0
    if d >= F['FAR']: return F['MIN']
    return 1.0 - (1.0 - F['MIN']) * (d - F['FULL']) / (F['FAR'] - F['FULL'])


def clusters(W, TH, mask, ti, tj, sel_pts, M, dist, C, label, step=4):
    """threat cells in mask grouped 64-u-connected -> rows (biggest first) with the nearest seeing pair and the pinch on that line"""
    from scipy import ndimage
    ix = np.nonzero(mask)[0]
    if not len(ix): return []
    img = np.zeros((W.NX // step + 2, W.NY // step + 2), bool)
    gi, gj = ti[ix] // step, tj[ix] // step
    img[gi, gj] = True
    lab, n = ndimage.label(img, structure=np.ones((3, 3)))
    rows = []
    for cid in range(1, n + 1):
        mem = ix[lab[gi, gj] == cid]
        sub = (M[:, mem] & 1) > 0
        ds = np.where(sub, dist[:, mem], np.inf)
        a, b = np.unravel_index(np.argmin(ds), ds.shape)
        P = sel_pts[a]; Q = TH[mem[b]]
        # pinch: least clearance on the line (outside 48 u of the ends)
        dd_ = math.hypot(P[0] - Q[0], P[1] - Q[1]); k = int(max(2, dd_ / W.CELL)); t = np.arange(1, k) / k
        X = Q[None] + (P - Q)[None] * t[:, None]
        i = np.clip(((X[:, 0] - W.X0) // W.CELL).astype(int), 0, W.NX - 1); j = np.clip(((X[:, 1] - W.Y0) // W.CELL).astype(int), 0, W.NY - 1)
        cl = X[:, 2] - W.hard[i, j]; cl[(t * dd_ < 48) | ((1 - t) * dd_ < 48)] = 1e9
        q = int(np.argmin(cl)) if len(cl) else 0
        pin = (float(X[q, 0]), float(X[q, 1]), float(cl[q]) if len(cl) else 0.0, float(W.hard[i[q], j[q]]) if len(cl) else 0.0)
        rows.append(dict(src=label(TH[mem].mean(0)), cells=int(len(mem)), len_min=int(ds[a, b]), from_xyz=[int(Q[0]), int(Q[1]), int(Q[2] - EYE)],
                         to_xyz=[int(P[0]), int(P[1]), int(P[2] - EYE)], bearing_from_base=int(bearing(C, Q[0], Q[1])),
                         pinch=dict(xy=[int(pin[0]), int(pin[1])], r=int(math.hypot(pin[0] - C[0], pin[1] - C[1])), brg=int(bearing(C, pin[0], pin[1])),
                                    clearance=round(pin[2], 1), obstacle_z=int(pin[3]))))
    rows.sort(key=lambda r: -r['cells'])
    return rows


def run(args):
    t_all = time.time()
    vm = os.path.abspath(args.vmap)
    if not os.path.exists(vm): raise SystemExit('no vmap %s' % vm)
    out = os.path.abspath(args.out or os.path.join(PROJ, 'out', 'spawn', os.path.splitext(os.path.basename(vm))[0]))
    os.makedirs(out, exist_ok=True)
    cbase = args.cache or os.environ.get('MV_SPAWN_CACHE') or os.path.join(PROJ, 'out', 'spawn')     # C: short of space: --cache / MV_SPAWN_CACHE on another drive
    cdir = os.path.join(os.path.abspath(cbase), 'cache')
    walls = json.load(open(args.walls)) if args.walls else []
    log('check_spawn: %s -> %s%s' % (vm, out, ('  (what-if walls: %s, %d items)' % (args.walls, len(walls))) if walls else ''))
    log('[1/8] scene + grids (warm cache ~20 s, cold ~2-4 min)')
    import check_play as CP
    g = build_grids(CP, vm, cdir, args.scene_cache)
    W = World(g, CP, walls, cpu=args.cpu)
    log('  ' + W.perim_inside())
    log('  line of sight: %s; nets: %s; what-if walls: %d' % (W.los.renderer, [(n['name'], n['z']) for n in W.nets], len(W.walls)))
    # GPU vs CPU spot check (the CPU march is check_play.Sight.los)
    T_all, ti_, tj_ = W.walk_cells(4)
    KC, KL = W.karst_crowns(4)
    KC0, _ = W.karst_crowns(4, core_only=True)      # the gen 7a study's crown sample (core < 0.75 r), for the 'core' figures
    ring_ct, _ = W.spawn_pts('ct')
    rng = np.random.default_rng(1); idx = rng.integers(0, len(T_all), 400)
    Mg = W.los(ring_ct[:1], T_all[idx])[0]
    ch = W.los.march(np.repeat(ring_ct[:1], 400, 0).astype(np.float64), T_all[idx].astype(np.float64), W.hard, 48.0)
    agree = float((ch == ((Mg & 1) > 0)).mean())
    log('  GPU/CPU agreement on 400 lines: %.3f (threat cells %d, karst crown cells %d)' % (agree, len(T_all), len(KC)))
    cfg = read_cfg()
    RES = dict(vmap=vm, time=time.strftime('%Y-%m-%d %H:%M'), los=W.los.renderer, los_agreement=agree, walls=W.walls, nets=W.nets, cfg_src=cfg['src'],
               rules=dict(eye=EYE, maxd=MAXD, run=RUN, walk_s=WALK_S, threat_step=64, scene=g.get('scene_src')), teams={}, metrics={})
    lines_txt = []; png_data = {}
    FB = L.firebase(); CPm = L.camp()
    for team, tag, C, zone_r, enemy_c in (('CT', 'ct', np.array(L.CT_BASE), FB['wire_r'] + 48.0, np.array(L.T_BASE)),
                                          ('T', 't', np.array(L.T_BASE), float(L.T_PLATEAU_R), np.array(L.CT_BASE))):
        t0 = time.time(); R_ = {}
        # the defender's own zone (threat cells inside it are left out): the base's inside polygon when there is one (walls json, or
        # the built T perimeter), else the disc. With a perimeter, ground outside the wall but inside the disc (the T pads beyond the
        # scallops, 330-1000 u from the ring) is enemy ground and must count (review 22 Dec: the disc hid it).
        if tag in W.inside:
            keep = ~W.inside[tag][ti_, tj_]; zone_src = W.inside_src.get(tag, 'walls json polygon')
        else:
            keep = np.hypot(T_all[:, 0] - C[0], T_all[:, 1] - C[1]) > zone_r; zone_src = 'disc r %d' % zone_r
        TG = T_all[keep]; gi, gj = ti_[keep], tj_[keep]
        ring, rn = W.spawn_pts(tag)
        if not len(ring): raise SystemExit('no mv_spawn_%s_* entities' % tag)
        log('[%d/8] %s S1 ring (%d points x %d ground cells + %d crown cells)' % (2 if tag == 'ct' else 5, team, len(ring), len(TG), len(KC)))
        M = W.los(ring, TG); D2 = d2(ring, TG); D3 = d3(ring, TG)
        h = (M & 1) > 0; s = (M & 2) > 0; inr = D3 <= MAXD
        R_['zone'] = dict(src=zone_src, threat_cells=int(len(TG)))
        R_['ring'] = dict(points=len(ring), centre=[round(float(ring[:, 0].mean()), 1), round(float(ring[:, 1].mean()), 1)],
                          hard={b[2]: int((h & inr & (D2 >= b[0]) & (D2 < b[1])).any(0).sum()) for b in BANDS},
                          soft={b[2]: int((s & inr & (D2 >= b[0]) & (D2 < b[1])).any(0).sum()) for b in BANDS},
                          hard_uncapped_sniper=int((h & (D2 >= 3000)).any(0).sum()), hard_cells_any=int((h & inr).any(0).sum()))
        Mk = W.los(ring, KC, 'net'); Mk0 = W.los(ring, KC, 'hard'); Dk = d3(ring, KC)
        hk = ((Mk & 1) > 0) & (Dk <= MAXD)
        seen_k = hk.any(0)
        Mk1 = W.los(ring, KC0, 'net'); core_seen = int((((Mk1 & 1) > 0) & (d3(ring, KC0) <= MAXD)).any(0).sum())
        R_['karst'] = dict(cells=int(seen_k.sum()), by_crown={k: int(seen_k[KL == k].sum()) for k in sorted(set(KL[seen_k].tolist()))},
                           core_only=core_seen, crown_cells=int(len(KC)), without_nets=int((((Mk0 & 1) > 0) & (Dk <= MAXD)).any(0).sum()), uncapped=int(((Mk & 1) > 0).any(0).sum()),
                           uncapped_without_nets=int(((Mk0 & 1) > 0).any(0).sum()))
        # S2: pilot spots and kit
        pil = W.pilot_pts(tag); kit = W.kit_pt(tag)
        Mp = W.los(pil, TG); Dp = d3(pil, TG)
        R_['pilot'] = dict(points=len(pil), hard=int((((Mp & 1) > 0) & (Dp <= MAXD)).any(0).sum()), hard_uncapped=int(((Mp & 1) > 0).any(0).sum()))
        if kit is not None:
            Mq = W.los(kit, TG); Dq = d3(kit, TG)
            R_['kit'] = dict(hard=int((((Mq & 1) > 0) & (Dq <= MAXD)).any(0).sum()), hard_uncapped=int(((Mq & 1) > 0).any(0).sum()))
        else: R_['kit'] = dict(hard=None, hard_uncapped=None)
        # sightline clusters into the ring (ground, 1000 u and over, the bands the targets count) and from the crowns
        far = (h & inr & (D2 >= 1000)).any(0)
        rows = clusters(W, TG, far, gi, gj, ring, np.where(inr & (D2 >= 1000), M, 0).astype(np.uint8), np.where(inr, D2, np.inf), C, lambda p: place_name(p[0], p[1]))
        R_['ring_clusters'] = rows[:25]
        lines_txt.append('==== %s spawn ring: ground threat clusters (hard, 1000-8192 u), biggest first' % team)
        for r in rows[:25]:
            lines_txt.append('  %-28s %4d cells  %5d u  from %s brg %3d -> %s   pinch r %d brg %d clearance %.0f over z %d'
                             % (r['src'][:28], r['cells'], r['len_min'], r['from_xyz'], r['bearing_from_base'], r['to_xyz'], r['pinch']['r'], r['pinch']['brg'],
                                r['pinch']['clearance'], r['pinch']['obstacle_z']))
        lines_txt.append('  crowns (nets count): %s' % R_['karst']['by_crown'])
        # ---- S3 walk-out
        log('[%d/8] %s S3 walk-out (%.0f s, %d u)' % (3 if tag == 'ct' else 6, team, WALK_S, RUN * WALK_S))
        wd = W.walk_dist(ring, RUN * WALK_S)
        m5 = np.isfinite(wd) & np.isfinite(W.foot)
        sub = np.zeros_like(m5); sub[::2, ::2] = True
        wi, wj = np.nonzero(m5 & sub)
        WP = np.c_[W.XX[wi, wj], W.YY[wi, wj], W.foot[wi, wj] + EYE]
        sn = np.zeros(len(WP), bool); rf = np.zeros(len(WP), bool); kk = np.zeros(len(WP), bool); sns = np.zeros(len(WP), bool)
        for c0 in range(0, len(WP), 800):
            Wc = WP[c0:c0 + 800]
            Mw = W.los(Wc, TG); dw = d2(Wc, TG); dw3 = d3(Wc, TG)
            hw = (Mw & 1) > 0; sw = (Mw & 2) > 0
            sn[c0:c0 + 800] = (hw & (dw >= 3000) & (dw3 <= MAXD)).any(1); sns[c0:c0 + 800] = (sw & (dw >= 3000) & (dw3 <= MAXD)).any(1)
            rf[c0:c0 + 800] = (hw & (dw >= 1000) & (dw < 3000)).any(1)
            if len(KC):
                Mwk = W.los(Wc, KC, 'net'); kk[c0:c0 + 800] = (((Mwk & 1) > 0) & (d3(Wc, KC) <= MAXD)).any(1)
        inside = np.hypot(WP[:, 0] - C[0], WP[:, 1] - C[1]) < zone_r
        pc = lambda v, m: round(float(v[m].mean()) * 100, 1) if m.any() else None
        bc, br = cfg['BASE'][3 if tag == 'ct' else 2]
        rb = np.hypot(WP[:, 0] - bc[0], WP[:, 1] - bc[1]); inb = rb < br
        if tag in W.inside: inb = W.inside[tag][wi, wj]
        R_['walkout'] = dict(cells_32u=int(len(WP)), inside_zone=int(inside.sum()), inside_base=int(inb.sum()), base_r=br,
                             inside_from=W.inside_src.get(tag, 'walls json polygon') if tag in W.inside else 'SPAWNSAFE.BASE disc', sniper_base_pct=pc(sn, inb), sniper_pct=pc(sn, np.ones(len(WP), bool)), sniper_inside_pct=pc(sn, inside),
                             sniper_soft_pct=pc(sns, np.ones(len(WP), bool)), rifle_pct=pc(rf, np.ones(len(WP), bool)), karst_pct=pc(kk, np.ones(len(WP), bool)),
                             by_r={'%d-%d' % (a, b): [int(((rb >= a) & (rb < b)).sum()), pc(sn, (rb >= a) & (rb < b))]
                                   for a, b in ((0, 400), (400, 700), (700, 1000), (1000, 1150), (1150, 1300), (1300, 99999))})
        # ---- S4: in-base sight lanes
        log('[%d/8] %s S4 in-base lanes' % (4 if tag == 'ct' else 7, team))
        rin = FB['wire_r'] if tag == 'ct' else float(L.T_PLATEAU_R)      # (the gen 7a study's observer discs)
        mo = np.isfinite(W.foot) & (np.hypot(W.XX - C[0], W.YY - C[1]) < rin)
        sub = np.zeros_like(mo); sub[::2, ::2] = True
        oi, oj = np.nonzero(mo & sub)
        O = np.c_[W.XX[oi, oj], W.YY[oi, oj], W.foot[oi, oj] + EYE]
        seen = np.zeros(len(TG), bool); lane = np.zeros(len(O), bool); lane_unc = np.zeros(len(O), bool)
        for c0 in range(0, len(O), 600):
            Oc = O[c0:c0 + 600]
            Mc = W.los(Oc, TG); dd = d2(Oc, TG); dd3 = d3(Oc, TG)
            hh = (Mc & 1) > 0
            x = hh & (dd > LANE) & (dd3 <= MAXD)
            seen |= x.any(0); lane[c0:c0 + 600] = x.any(1); lane_unc[c0:c0 + 600] = (hh & (dd > LANE)).any(1)
        R_['in_base'] = dict(observers=int(len(O)), with_lane=int(lane.sum()), with_lane_uncapped=int(lane_unc.sum()),
                             map_seen_gt2500_pct=round(float(seen.mean()) * 100, 1) if len(seen) else None)
        fl = {}
        for l, nm, (fx, fy) in L.FLAGS:
            mf = (np.hypot(W.XX - fx, W.YY - fy) < L.FLAG_R) & np.isfinite(W.foot)
            sub = np.zeros_like(mf); sub[::2, ::2] = True
            ii, jj = np.nonzero(mf & sub)
            FP = np.c_[W.XX[ii, jj], W.YY[ii, jj], W.foot[ii, jj] + EYE]
            if not len(FP): continue
            Mf = W.los(O, FP); Df = d3(O, FP)
            hf = ((Mf & 1) > 0) & (Df <= MAXD); sf = ((Mf & 2) > 0) & (Df <= MAXD)
            near = np.where(hf, Df, np.inf).min(0)
            seen_f = np.isfinite(near)
            F = cfg['FALLOFF']
            band = dict(full=int((seen_f & (near <= F['FULL'])).sum()), falloff=int((seen_f & (near > F['FULL']) & (near < F['FAR'])).sum()), min=int((seen_f & (near >= F['FAR'])).sum()))
            fl[l] = dict(dist=int(math.hypot(fx - C[0], fy - C[1])), hard_pct=round(float(hf.any(0).mean()) * 100, 1), soft_pct=round(float(sf.any(0).mean()) * 100, 1),
                         b2_cells=band, b2_factor_at_nearest=round(falloff(float(near[seen_f].min()), F), 2) if seen_f.any() else None)
        R_['flags_from_base'] = fl
        RES['teams'][team] = R_
        png_data[tag] = dict(C=C, zone_r=zone_r, TG=TG, gi=gi, gj=gj, far=(h & inr & (D2 >= 3000)).any(0), rif=(h & inr & (D2 >= 1000) & (D2 < 3000)).any(0),
                             close=(h & inr & (D2 < 1000)).any(0), wi=wi, wj=wj, wsn=sn, rows=rows[:12], ring=ring, pil=pil)
        log('  %s done %.0fs: ring %s, crowns %d, pilot %d, kit %s, walk-out %s %%, in-base lanes %d / %d'
            % (team, time.time() - t0, R_['ring']['hard'], R_['karst']['cells'], R_['pilot']['hard'], R_['kit']['hard'], R_['walkout']['sniper_pct'],
               R_['in_base']['with_lane'], R_['in_base']['observers']))
    # ---- S6 sanctuary geometry
    log('[8/8] S6 sanctuary geometry, verdicts, files')
    s6 = dict(cfg=cfg['src'], items=[], centres=[], fail=False)
    STEAL_R = 300.0
    try:
        m = re.search(r'STEAL\s*:\s*\{[^}]*RADIUS\s*:\s*(\d+(?:\.\d+)?)', open(os.path.join(PROJ, 'src', '00_config.js'), encoding='utf-8').read())
        if m: STEAL_R = float(m.group(1))
    except OSError: pass
    for team, tag, tn, C, base_xy in (('CT', 'ct', 3, RES['teams']['CT']['ring']['centre'], L.CT_BASE), ('T', 't', 2, RES['teams']['T']['ring']['centre'], L.T_BASE)):
        Rs = cfg['SANCT_R'][tn]
        items = []
        for e in W.pads(tag):
            items.append(('pad ' + e['name'], e['o'][:2], 0.0)); items.append(('steal circle ' + e['name'], e['o'][:2], STEAL_R))
        if tag == 'ct':
            for k, gp in enumerate(FB['guns']): items.append(('gun pit %d' % (k + 1), gp, 0.0))
            items += [('FDC', FB['fdc'], 0.0), ('ammo point', FB['ammo'], 0.0)] + [('sap portal %d' % (k + 1), p, 0.0) for k, p in enumerate(L.CT_SAP_PORTALS)]
        else:
            for k, rp in enumerate(CPm['rockets']): items.append(('rocket pit %d' % (k + 1), rp, 0.0))
            items += [('FDC', CPm['fdc'], 0.0), ('ammo point', CPm['ammo'], 0.0), ('tunnel portal', CPm['tunnel'], 0.0)]
        for e in W.ents:
            if re.fullmatch(r'mv_(gun|tube|rack|board|boardseat|gunseat)_%s(_\d+)?' % tag, e['name'] or '') and math.hypot(e['o'][0] - base_xy[0], e['o'][1] - base_xy[1]) < 1600:
                items.append(('entity ' + e['name'], e['o'][:2], 0.0))
            # a base gun's stand point: 62_spawnsafe exempts a man on a mount (p.mount >= 0) from the sanctuary, so a mount inside
            # SANCT.R would be a safe seat for a raider (review 22 Dec; the names carry no team, so any mount near this base counts)
            elif re.fullmatch(r'mv_mountseat_\d+', e['name'] or '') and math.hypot(e['o'][0] - base_xy[0], e['o'][1] - base_xy[1]) < 1600:
                items.append(('mount stand ' + e['name'], e['o'][:2], 0.0))
        for nm, p, rad in items:
            d = math.hypot(p[0] - C[0], p[1] - C[1])
            inside = (d - rad) < Rs if rad else d < Rs
            # the kit rack and the ring's own seats stand inside by design: only raid targets fail
            exempt = nm.startswith('entity mv_rack') or nm.startswith('entity mv_board')
            s6['items'].append(dict(team=team, item=nm, dist=round(d), edge=round(d - rad) if rad else None, sanct_r=Rs, inside=bool(inside), exempt=exempt))
            if inside and not exempt: s6['fail'] = True
        bc, br = cfg['BASE'][tn]
        dc = math.hypot(bc[0] - base_xy[0], bc[1] - base_xy[1])
        s6['centres'].append(dict(team=team, cfg=list(bc), layout=list(base_xy), off=round(dc, 2), r=br))
        if dc > 1.0: s6['fail'] = True
    RES['S6'] = s6
    # ---- verdicts
    T_, CT_ = RES['teams']['T'], RES['teams']['CT']
    met = RES['metrics']

    def put(k, val, tgt, fail_mode='fail', unc=None):
        ok = all(v is not None and v <= t for v, t in zip(val, tgt)) if isinstance(val, (list, tuple)) else (val is not None and val <= tgt)
        met[k] = dict(value=val, target=tgt, ok=bool(ok), mode=fail_mode, plan_gen7a=PLAN_BASE.get(k), alt=unc)
    # (the third figure, T ground under 1000 u, is 0 by construction with the disc zone; with a perimeter it is the pad ground outside
    #  the scallops: review 22 Dec, target as CT's S1b close band)
    put('S1a', [T_['ring']['hard']['sniper'], T_['ring']['hard']['rifle'], T_['ring']['hard']['close']], list(TARGETS['S1a']),
        unc=[T_['ring']['hard_uncapped_sniper'], T_['ring']['hard']['rifle'], T_['ring']['hard']['close']])
    put('S1b', [CT_['ring']['hard']['rifle'], CT_['ring']['hard']['close']], list(TARGETS['S1b']))
    put('S1c', [T_['karst']['cells'], CT_['karst']['cells']], list(TARGETS['S1c']), unc=[T_['karst']['uncapped_without_nets'], CT_['karst']['uncapped_without_nets']])
    put('S2_T', [T_['pilot']['hard'], T_['kit']['hard']], list(TARGETS['S2_T']), 'warn', unc=[T_['pilot']['hard_uncapped'], T_['kit']['hard_uncapped']])
    put('S2_CT', [CT_['pilot']['hard'], CT_['kit']['hard']], list(TARGETS['S2_CT']), 'warn', unc=[CT_['pilot']['hard_uncapped'], CT_['kit']['hard_uncapped']])
    put('S3', [T_['walkout']['sniper_base_pct'], CT_['walkout']['sniper_base_pct']], [TARGETS['S3'], TARGETS['S3']], unc=[T_['walkout']['sniper_pct'], CT_['walkout']['sniper_pct']])
    put('S4a', CT_['in_base']['with_lane'], TARGETS['S4a'], unc=CT_['in_base']['with_lane_uncapped'])
    met['S4b'] = dict(value=dict(T_map_seen_gt2500_pct=T_['in_base']['map_seen_gt2500_pct'], CT_map_seen_gt2500_pct=CT_['in_base']['map_seen_gt2500_pct'],
                                 flags_T={k: (v['hard_pct'], v['soft_pct']) for k, v in T_['flags_from_base'].items()},
                                 flags_CT={k: (v['hard_pct'], v['soft_pct']) for k, v in CT_['flags_from_base'].items()}), ok=True, mode='report')
    met['S6'] = dict(value='%d items, %d inside' % (len(s6['items']), sum(1 for i in s6['items'] if i['inside'] and not i['exempt'])), ok=not s6['fail'], mode='fail')
    if args.play_json:
        try:
            pj = json.load(open(args.play_json)); bad = []
            def walk(o, path):
                if isinstance(o, dict):
                    if o.get('fail') is True: bad.append(path)
                    for k, v in o.items(): walk(v, path + '/' + str(k))
                elif isinstance(o, list):
                    for k, v in enumerate(o): walk(v, path + '[%d]' % k)
            walk(pj, '')
            met['S5_check_play'] = dict(value=bad[:40], ok=not bad, mode='fail', src=args.play_json)
        except Exception as e:
            met['S5_check_play'] = dict(value='unreadable: %s' % e, ok=False, mode='fail', src=args.play_json)
    base = None
    if args.baseline:
        base = json.load(open(args.baseline))
    # ---- print
    log('\n==== check_spawn verdicts (%s; simulated: 2.5D sight grids, not the game)' % os.path.basename(vm))
    for k, v in met.items():
        if v['mode'] == 'report':
            log('  %-6s report  %s' % (k, json.dumps(v['value']))); continue
        bl = ''
        if base and k in base.get('metrics', {}): bl = '   baseline %s' % json.dumps(base['metrics'][k]['value'])
        tag = 'PASS' if v['ok'] else ('WARN' if v['mode'] == 'warn' else 'FAIL')
        log('  %-6s %-4s  %-22s target %-14s%s%s' % (k, tag, json.dumps(v['value']), json.dumps(v.get('target', '')),
                                                    ('  plan gen7a %s' % json.dumps(v['plan_gen7a'])) if v.get('plan_gen7a') else '',
                                                    ('  alt %s' % json.dumps(v['alt'])) if v.get('alt') is not None else '') + bl)
    for it in s6['items']:
        if it['inside']: log('  S6 %s: %s %s u from the ring centre (R %d)%s' % (it['team'], it['item'], it['dist'], it['sanct_r'], ' (exempt)' if it['exempt'] else ''))
    for c in s6['centres']: log('  S6 %s: SPAWNSAFE.BASE %s vs layout %s: %.2f u' % (c['team'], c['cfg'], c['layout'], c['off']))
    failed = [k for k, v in met.items() if not v['ok'] and v['mode'] == 'fail']
    RES['failed'] = failed; RES['seconds'] = round(time.time() - t_all)
    json.dump(RES, open(os.path.join(out, 'check_spawn.json'), 'w'), indent=1, default=lambda o: o.tolist() if hasattr(o, 'tolist') else str(o))
    open(os.path.join(out, 'sightlines.txt'), 'w').write('\n'.join(lines_txt) + '\n')
    if not args.no_png:
        try: pngs(W, png_data, out)
        except Exception as e: log('  PNG failed: %s' % e)
    log('\n%s in %.0fs; wrote %s' % ('FAILED: ' + ', '.join(failed) if failed else 'all pass targets met', time.time() - t_all, out))
    return 1 if failed else 0


def pngs(W, data, out):
    from PIL import Image, ImageDraw, ImageFont
    SC = 2
    h = np.where(np.isfinite(W.hard), W.hard, 0.0)
    gx = np.gradient(h, axis=0) / W.CELL; gy = np.gradient(h, axis=1) / W.CELL
    sh = np.clip((math.sin(math.radians(40)) - math.cos(math.radians(40)) * (gx * math.cos(math.radians(315)) + gy * math.sin(math.radians(315)))) / np.sqrt(1 + gx ** 2 + gy ** 2), 0, 1)
    zc = np.clip((h + 100) / 900.0, 0, 1)
    rgb = np.stack([0.35 + 0.45 * zc, 0.42 + 0.35 * zc, 0.30 + 0.25 * zc], -1) * (0.45 + 0.55 * sh[..., None])
    rgb[~np.isfinite(W.foot)] *= 0.6
    try: font = ImageFont.truetype('arial.ttf', 15)
    except Exception: font = ImageFont.load_default()
    px = lambda x, y: ((x - W.X0) / W.CELL * SC, (W.NY - (y - W.Y0) / W.CELL) * SC)
    for tag, d in data.items():
        a = rgb.copy()
        def paint(mask_ij, col, al, blk):
            for i, j in mask_ij: a[i:i + blk, j:j + blk] = a[i:i + blk, j:j + blk] * (1 - al) + np.array(col) * al
        paint([(i, j) for i, j, v in zip(d['gi'], d['gj'], d['close']) if v], (0.94, 0.90, 0.31), 0.6, 4)
        paint([(i, j) for i, j, v in zip(d['gi'], d['gj'], d['rif']) if v], (1.0, 0.59, 0.16), 0.65, 4)
        paint([(i, j) for i, j, v in zip(d['gi'], d['gj'], d['far']) if v], (0.90, 0.12, 0.12), 0.75, 4)
        paint([(i, j) for i, j, v in zip(d['wi'], d['wj'], d['wsn']) if not v], (0.24, 0.78, 0.35), 0.5, 2)
        paint([(i, j) for i, j, v in zip(d['wi'], d['wj'], d['wsn']) if v], (0.85, 0.20, 0.85), 0.7, 2)
        img = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8).transpose(1, 0, 2)[::-1]).resize((W.NX * SC, W.NY * SC), Image.NEAREST)
        dr = ImageDraw.Draw(img)
        for l, nm, (fx, fy) in L.FLAGS:
            x, y = px(fx, fy); r = L.FLAG_R / W.CELL * SC; dr.ellipse([x - r, y - r, x + r, y + r], outline=(255, 255, 255)); dr.text((x - 5, y - 8), l.upper(), fill=(255, 255, 255), font=font)
        for (kx, ky, r, hh, sd) in L.KARST:
            x, y = px(kx, ky); dr.text((x - 8, y - 6), 'K%d' % sd, fill=(230, 230, 255), font=font)
        x, y = px(*d['C']); r = d['zone_r'] / W.CELL * SC; dr.ellipse([x - r, y - r, x + r, y + r], outline=(80, 160, 255), width=2)
        for row in d['rows']:
            dr.line([px(*row['from_xyz'][:2]), px(*row['to_xyz'][:2])], fill=(255, 255, 255), width=1)
            q = px(*row['pinch']['xy']); dr.ellipse([q[0] - 3, q[1] - 3, q[0] + 3, q[1] + 3], outline=(0, 255, 255))
        for wl in W.wall_lines: dr.line([px(*q) for q in wl], fill=(255, 230, 0), width=2)
        for p in np.r_[d['ring'], d['pil']]:
            x, y = px(p[0], p[1]); dr.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(0, 0, 0))
        dr.rectangle([4, 4, 900, 72], fill=(0, 0, 0))
        dr.text((10, 8), '%s spawn ring exposure (check_spawn, hard LOS, eye 64, <= 8192 u; simulated)' % tag.upper(), fill=(255, 255, 255), font=font)
        dr.text((10, 28), 'ground cells seeing the ring: red 3000+ u, orange 1000-3000, yellow < 1000. 5-s walk-out: magenta = seen from 3000+ u, green = not', fill=(255, 255, 255), font=font)
        dr.text((10, 48), 'white = nearest line of each big threat cluster, cyan ring = its pinch (where a wall would cut it); blue circle = own zone, yellow = what-if walls', fill=(255, 255, 255), font=font)
        img.save(os.path.join(out, 'exposure_%s.png' % tag))
        x, y = px(*d['C']); r = 2800 / W.CELL * SC
        img.crop((int(max(0, x - r)), int(max(0, y - r)), int(min(img.width, x + r)), int(min(img.height, y + r)))).save(os.path.join(out, 'exposure_%s_zoom.png' % tag))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('vmap', nargs='?', default=os.path.join(PROJ, 'out', 'ov7', 'mg_monsoon_ov7e.vmap'))
    ap.add_argument('--out'); ap.add_argument('--cache', help='folder for the cache dir (default $MV_SPAWN_CACHE, else out/spawn); about 0.3 GB')
    ap.add_argument('--walls'); ap.add_argument('--baseline'); ap.add_argument('--scene-cache', dest='scene_cache')
    ap.add_argument('--play-json', dest='play_json'); ap.add_argument('--no-png', dest='no_png', action='store_true')
    ap.add_argument('--cpu', action='store_true', help='CPU line of sight (only when the GPU path fails)')
    sys.exit(run(ap.parse_args()))
