"""LODs of our own heavy props, built by edge collapse and let in by a picture test (render budget, 22 Dec 2026). AI-generated (Claude) for
skink52. Measured on the meshes with a software renderer; not compiled, not seen in CS2.

usage: python mv_lodfar.py [--chains out.json] [name ...]    measure and print old and new chains (default: every own prop over MIN_TRIS)
       python mv_lodfar.py --write [name ...]                also write <name>_qN.smd and the .vmdl (PC; then compile the models)
--chains: the new chains as mv_cost.py --lods reads them. MV_LODFAR=0: nothing is written. Needs fast_simplification (as lod_banyan.py).

Why: lod_decimate.py's vertex clustering keeps the surface within half a pixel but blurs the normals, so the shading jumps: today's sandbag
wall changes 9 % of its pixels at its first switch (120) and 16 % at its second (240). Quadric edge collapse with normals made again from the
new faces (CREASE) changes 2 % at 60 with the same triangles. So the steps can come earlier and be less visible.
How: LOD0 stays. Each step of KEEP is collapsed from LOD0; every new face takes material and UV mapping from the LOD0 face it lies on (same
way up), UVs clamped to that material's LOD0 range. A step switches in at the first threshold of GRID where
  surface: p95 distance to LOD0 (both ways, sampled every 0.6 u) under a pixel, p99.5 under three (a guard: it also counts faces nobody
  sees, such as where two bags touch); and
  picture: at 1080p from 8 directions, lit, with a pattern painted along the UVs, after a 3-px blur, at most WORST % of its pixels differ by
  more than 24 / 255 in any view and MEAN % on average. A pixel is t / 50 u at threshold t at any resolution.
A step that saves under 30 % of the one before is left out; today's steps stay, at today's
distances, wherever they draw fewer triangles, so no distance costs more than now. Foliage, wire, airframes and rotors are not touched (SKIP), nor is
a prop whose spec brings its own three or more LODs (own_lods: the rebuilt guns, artillery, crates, vehicles). Run after
lod_decimate.py, which rewrites the chain; on its own output the tool writes nothing."""
import json, math, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import lod_decimate as LD, cloud_data
ADDON = os.path.normpath(os.path.join(HERE, '..', 'out', 'addon')); STEP = 0.6; CAP = 400000; MIN_TRIS = 1500; CREASE = 50.0
KEEP = (0.5, 0.25, 0.12, 0.05); GRID = (40, 50, 60, 75, 90, 110, 135, 165, 200, 240, 290, 350, 420, 500); WORST, MEAN = 5.0, 1.5
SKIP = re.compile(r'concertina|/(heli|rotor|tailrotor|flag)_|/(ext|stock_lod|foliage_banyan)/|bamboo_clump|elephant|reeds|rice_|rubber_tree|dead_tree|vine|root_(?!tangle)|helipad|psp_pad|camo_net')


def read(model):
    d = os.path.join(ADDON, os.path.dirname(model)); n = os.path.basename(model)[:-5]
    f = next((os.path.join(d, x) for x in (n + '_lod0.smd', n + '.smd') if os.path.exists(os.path.join(d, x))), None)
    if f is None: return None
    head, fn, X = LD.read_smd(f); mats = sorted(set(fn)); mi = {a: i for i, a in enumerate(mats)}; return f, head, mats, np.array([mi[a] for a in fn]), X


def own_lods(model):
    """does build_prop write this prop's third LOD itself (<name>_lod2)? lod_decimate.py's are called _lod2d"""
    n = os.path.basename(model)[:-5]; return 'mesh_name = "%s_lod2"' % n in open(os.path.join(ADDON, model), encoding='utf-8', errors='replace').read()


def fnormals(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); return n, n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)


def collapse(X, fm, keep, nm):
    """LOD0 corners (n, 3, 8) and face materials -> the same for about keep x its triangles"""
    import fast_simplification as fs
    from scipy.spatial import cKDTree
    V, inv = np.unique(np.round(X[:, :, :3].reshape(-1, 3), 3), axis=0, return_inverse=True); I = inv.reshape(-1, 3); I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    for agg in (5, 7, 9):
        NV, NI = fs.simplify(V, I.astype(np.int32), target_reduction=1 - keep, agg=agg)
        if len(NI) < 1.15 * keep * len(X): break
    T = np.asarray(NV)[NI]; n, u = fnormals(T); ok = np.linalg.norm(n, axis=1) > 1e-6; T, n, u, NI = T[ok], n[ok], u[ok], NI[ok]; F = len(T)
    # normals: faces round each vertex within CREASE of this one, by area
    v = NI.ravel(); o = np.argsort(v, kind='stable'); st = np.searchsorted(v[o], np.arange(len(NV) + 1)); cnt = (st[1:] - st[:-1])[v]; a = np.repeat(np.arange(3 * F), cnt)
    b = o[np.repeat(st[v], cnt) + np.arange(len(a)) - np.repeat(np.cumsum(cnt) - cnt, cnt)] // 3; g = (u[a // 3] * u[b]).sum(1) > math.cos(math.radians(CREASE)); N = np.zeros((3 * F, 3)); np.add.at(N, a[g], n[b[g]])
    N = (N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)).reshape(F, 3, 3)
    # material and UV: from the LOD0 face under this one's middle that looks the same way
    P = X[:, :, :3]; n0, u0 = fnormals(P); S = np.concatenate([P.mean(1), (P * [[[.6], [.2], [.2]]]).sum(1), (P * [[[.2], [.6], [.2]]]).sum(1), (P * [[[.2], [.2], [.6]]]).sum(1)]); sf = np.tile(np.arange(len(P)), 4)
    c = T.mean(1); k = sf[cKDTree(S).query(c, k=24)[1]]; p0 = P[k, 0]; pl = np.abs(((c[:, None] - p0) * u0[k]).sum(2)); near = np.linalg.norm(c[:, None] - P[k].mean(2), axis=2); good = (u0[k] * u[:, None]).sum(2) > 0.5
    s = k[np.arange(F), (np.where(good, 0, 1e6) + pl * 3 + near * 0.3).argmin(1)]
    e1, e2 = P[s, 1] - P[s, 0], P[s, 2] - P[s, 0]; d11, d12, d22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); den = d11 * d22 - d12 * d12; den = np.where(np.abs(den) < 1e-9, 1e9, den); UV = np.zeros((F, 3, 2)); uv = X[s, :, 6:8]
    for j in range(3):
        r = T[:, j] - P[s, 0]; r1, r2 = (r * e1).sum(1), (r * e2).sum(1); w1, w2 = (d22 * r1 - d12 * r2) / den, (d11 * r2 - d12 * r1) / den; UV[:, j] = uv[:, 0] + w1[:, None] * (uv[:, 1] - uv[:, 0]) + w2[:, None] * (uv[:, 2] - uv[:, 0])
    # one normal and UV per vertex and LOD0 chart: loose corners would give every triangle its own lightmap chart (lod_decimate.share_corners)
    N, UV = LD.share_corners(NI, LD.charts(X)[s], N, UV, np.linalg.norm(n, axis=1))
    # (map join) the mean of opposite faces round a thin part can vanish or point into the face (prop_lint: zero normals): those corners take the face's own
    u3 = np.repeat(u[:, None], 3, 1); bad = (np.linalg.norm(N, axis=2) < 0.6) | ~((N * u3).sum(2) >= 0.05); N = np.where(bad[..., None], u3, N)
    lo, hi = LD.uv_bounds(X, fm, nm); m = fm[s]; return np.concatenate([T, N, np.clip(UV, lo[m][:, None], hi[m][:, None])], 2), m


def samples(T):
    a = 0.5 * np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1); st = max(STEP, float(np.sqrt(a.sum() / CAP))); n = np.maximum(np.ceil(a / (st * st)), 1).astype(int); k = np.repeat(np.arange(len(T)), n)
    i = np.arange(len(k)) - np.repeat(np.cumsum(n) - n, n); s = np.sqrt((i + 0.5) / n[k]); v = (i * 0.6180339887) % 1.0; w = np.stack([1 - s, s * (1 - v), s * v], 1); return np.einsum('ij,ijk->ik', w, T[k]), a[k] / n[k]


def surface(A, B):
    """(p95, p99.5) of the distance between two surfaces, both ways, by area"""
    from scipy.spatial import cKDTree
    (a, wa), (b, wb) = samples(A), samples(B); r = []
    for p, w, q in ((a, wa, b), (b, wb, a)): d = cKDTree(q).query(p)[0]; o = np.argsort(d); c = np.cumsum(w[o]) / w.sum(); r.append([d[o][min(np.searchsorted(c, x), len(d) - 1)] for x in (0.95, 0.995)])
    return np.max(r, axis=0)


class Eye:
    """a mesh as 1080p shows it at a distance (4 x 4 samples a pixel)"""
    Z = 160
    def __init__(self, X):
        import gl_ctx; c = self.c = gl_ctx.context(require=330); Z = self.Z
        self.p = c.program(vertex_shader='#version 330\nuniform mat4 M;in vec3 v;in vec3 n;in vec2 t;out vec3 N;out vec2 T;void main(){N=n;T=t;gl_Position=M*vec4(v,1);}', fragment_shader='''#version 330
in vec3 N;in vec2 T;out vec4 f;uniform vec3 e;uniform float q;void main(){vec3 n=normalize(N);if(dot(n,e)<0)n=-n;float k=.25+.2*n.z+.55*max(dot(n,vec3(-.36,.79,.46)),0);f=vec4(vec3(k*(.85+.15*sin(T.x*q)*sin(T.y*q))),1);}''')
        self.fb = c.simple_framebuffer((Z * 4, Z * 4), 4); P = X[:, :, :3]; ar = np.linalg.norm(fnormals(P)[0], axis=1).sum(); d1, d2 = X[:, 1, 6:] - X[:, 0, 6:], X[:, 2, 6:] - X[:, 0, 6:]
        self.p['q'].value = float(2 * math.pi / 24.0 * math.sqrt(ar / max(np.abs(d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]).sum(), 1e-9)))          # one wave of the pattern: about 24 u
        lo, hi = P.reshape(-1, 3).min(0), P.reshape(-1, 3).max(0); self.C = (lo + hi) / 2; self.R = np.linalg.norm(hi - lo) / 2; self.a = self.mesh(X); self.mem = {}
    def mesh(self, X): return self.c.vertex_array(self.p, [(self.c.buffer(X.reshape(-1, 8).astype('f4').tobytes()), '3f 3f 2f', 'v', 'n', 't')])
    def shot(self, va, d, yaw, pit):
        Z = self.Z; y, p = math.radians(yaw), math.radians(pit); fw = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), -math.sin(p)]); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); u = np.cross(r, fw); e = self.C - fw * d; V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -fw; V[:3, 3] = -V[:3, :3] @ e
        h = Z / 1080 * 0.75; n, f = max(d - self.R * 1.5, 4), d + self.R * 1.5; pr = np.array([[1 / h, 0, 0, 0], [0, 1 / h, 0, 0], [0, 0, -(f + n) / (f - n), -2 * f * n / (f - n)], [0, 0, -1, 0]]); self.p['M'].write((pr @ V).T.astype('f4').tobytes()); self.p['e'].value = tuple(-fw)
        self.fb.use(); self.c.enable(self.c.DEPTH_TEST); self.fb.clear(0, 0, 0, 0); va.render(); a = np.frombuffer(self.fb.read(components=4), 'u1').reshape(Z, 4, Z, 4, 4).mean((1, 3)); return a[..., :3] + (1 - a[..., 3:] / 255) * np.array([90.0, 100, 80]), max(int((a[..., 3] > 0).sum()), 1)
    def change(self, vb, t):
        """(worst, mean) % of the prop's pixels that change at threshold t"""
        from scipy.ndimage import uniform_filter
        d = max(t * 14.4, self.R / (self.Z / 1080 * 0.75)); w = []            # not nearer than it fits the picture
        for q in ((20, 4), (110, 4), (200, 4), (290, 4), (65, 30), (155, 30), (245, 30), (335, 30)):
            if (d, q) not in self.mem: self.mem[d, q] = self.shot(self.a, d, *q)
            a, n = self.mem[d, q]; b, _ = self.shot(vb, d, *q); w.append(100.0 * (np.abs(uniform_filter(a - b, (3, 3, 1))).max(2) > 24).sum() / n)
        return max(w), float(np.mean(w))


def one(model):
    q = read(model)
    if q is None or len(q[4]) < MIN_TRIS: return model, None
    _, _, mats, fm, X = q; old = cloud_data.lods(model)
    if old is None: import check_world as CW; old = CW.model_lods(model)
    E = Eye(X); out = [(0.0, len(X), 0.0, 0.0, 0.0, None)]
    for keep in KEEP:
        Y, m = collapse(X, fm, keep, len(mats))
        if len(Y) > 0.7 * out[-1][1] or len(Y) < 12: continue
        p95, p995 = surface(X[:, :, :3], Y[:, :, :3]); vb = E.mesh(Y)
        for t in GRID:
            if t < out[-1][0] * 1.4 or p95 > t / 50 or p995 > 3 * t / 50: continue
            w, me = E.change(vb, t)
            if w <= WORST and me <= MEAN: out.append((float(t), len(Y), float(p95), w, me, keep)); break
        else: break
    old = [list(x) for x in sorted(old)]; ch = [out[0]]                      # today's steps stay, at today's distances, where they draw less
    for x in sorted(out[1:] + [(float(t), int(n), 0.0, 0.0, 0.0, 'old%d' % i) for i, (t, n) in enumerate(old) if i], key=lambda x: (x[0], x[1])):
        if x[1] < 0.9 * ch[-1][1]: ch.append(x)
    return model, dict(old=old, new=ch) if any(not isinstance(x[5], str) for x in ch[1:]) else None


def write(model, r):
    f, head, mats, fm, X = read(model); d = os.path.dirname(f); n = os.path.basename(model)[:-5]; rel = os.path.dirname(model); vp = os.path.join(d, n + '.vmdl'); txt = open(vp).read(); names = [os.path.basename(f)[:-4]]
    if '"%s/%s.smd"' % (rel, names[0]) not in txt: return 'left alone: its vmdl names other files'
    files = dict(re.findall(r'_class = "RenderMeshFile"\s*name = "([^"]+)"\s*filename = "([^"]+)"', txt)); G = sorted((float(t), x) for x, t in re.findall(r'mesh_name = "([^"]+)"[^\]]*\]\s*switch_threshold = ([\d.]+)', txt))
    if len(G) != len(r['old']) or any(files.get(x) != '%s/%s.smd' % (rel, x) for _, x in G): return 'left alone: its vmdl is not in the usual form'
    if any('_q' in x for _, x in G): return 'left alone: has this tool\'s LODs already (run lod_decimate.py first to start again)'
    for k, s in enumerate(r['new'][1:], 1):
        if isinstance(s[5], str): names.append(G[int(s[5][3:])][1]); continue
        Y, m = collapse(X, fm, s[5], len(mats)); names.append('%s_q%d' % (n, k)); LD.write_smd(os.path.join(d, names[-1] + '.smd'), head, mats, Y[:, :, :3], Y[:, :, 3:6], Y[:, :, 6:8], m, LD.uv_bounds(X, fm, len(mats)))
    with open(vp + '.tmp', 'w', newline='\n') as o: o.write(LD.vmdl_rewrite(txt, n, rel, names, [s[0] for s in r['new']]))
    os.replace(vp + '.tmp', vp); return 'written'


def main(argv):
    from multiprocessing import get_context
    a = list(argv); js = None; wr = '--write' in a and os.environ.get('MV_LODFAR', '1') != '0'; a = [x for x in a if x != '--write']
    if '--chains' in a: i = a.index('--chains'); js = a[i + 1]; del a[i:i + 2]
    if wr and cloud_data.table(): sys.exit('mv_lodfar: --write is for the PC (this addon holds stand-ins)')
    ms = [os.path.relpath(os.path.join(d, f), ADDON).replace(os.sep, '/') for d, _, ff in os.walk(os.path.join(ADDON, 'models', 'mv')) for f in ff if f.endswith('.vmdl') and (not a or f[:-5] in a)]
    ms = [m for m in ms if not SKIP.search(m)]; own = [m for m in ms if own_lods(m)]; ms = [m for m in ms if m not in own]
    if own: print('left alone, their own LODs: %s' % ' '.join(sorted(os.path.basename(m)[:-5] for m in own)))
    with get_context('spawn').Pool(min(4, os.cpu_count() or 1)) as p: R = {m: r for m, r in p.imap_unordered(one, sorted(ms)) if r}
    for m in sorted(R): print('%-22s %s  ->  %s%s' % (os.path.basename(m)[:-5], ' '.join('%d@%g' % (n, t) for t, n in R[m]['old']), ' '.join('%d@%g%s' % (s[1], s[0], '' if isinstance(s[5], str) else '(%.0f %%)' % s[3]) if s[0] else str(s[1]) for s in R[m]['new']), '  ' + write(m, R[m]) if wr else ''))
    if js: json.dump({m: [[s[0], r['old'][0][1] if i == 0 else s[1]] for i, s in enumerate(r['new'])] for m, r in R.items()}, open(js, 'w'), indent=0, sort_keys=True)
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
