"""Kit for the rebuilt temple / village / base props (p_*_tv.py): named charts, one shared atlas per kit, own tiling materials.

Why: the old specs bake one atlas per model, so 40 kinds of clutter were 40 materials. A Kit packs every model of its module into ONE
atlas (key '<kit>', stock.py mode 'uv', written once per run through stock.GENERATORS), so all of them draw with one material.
Charts carry a name: every LOD and every copy of a part that uses the same name shares its texels.

Height-field detail: hf_surface() moves the vertices by a height function but keeps the BASE surface's normals; the shader gives the
same function as height, so the normal map holds the whole relief and each LOD shades the same: only the silhouette loses detail.
AO, edge wear and cavities are ray traced with numba when it is installed, else the voxel masks of bake.py are used (softer).
Collision: old_hulls() fits / copies the hulls of the OLD mesh, so a rebuilt model never changes what a player walks into.
AI-generated (Claude) for skink52, 22 Dec 2026. Not compiled with resourcecompiler, not seen in game.
"""
import os, time
import numpy as np
from PIL import Image
import geo, bake, modelio, stock
import mv_geo as MG
from noise import fbm, smoothstep

REL = 'materials/models/%s/tv' % stock.PREFIX
rot, euler, frame = geo.rot, geo.euler, geo.frame


# ---------------------------------------------------------------- geometry
def named(m, name, **kw):
    """name a primitive's charts (name.0, name.1 ...); kw: dens = texel density factor, any shader parameter"""
    for i, c in enumerate(m.charts): c['name'] = '%s.%d' % (name, i); c.update(kw)
    return m


def bevel_box(x0, y0, z0, x1, y1, z1, r, mat, part=None, skip=(), taper=0.0):
    """box with one real chamfer per edge (44 tris) and face-weighted normals: faces shade flat, the chamfers catch the light. skip: faces
    left out ('-x', '+z' ...) where nothing sees them; taper: the top face pulled in by this much. One chart per side, each
    chamfer inside one of them, so the atlas has at most 6 rectangles."""
    x0, x1 = min(x0, x1), max(x0, x1); y0, y1 = min(y0, y1), max(y0, y1); z0, z1 = min(z0, z1), max(z0, z1)
    lo = np.array([x0, y0, z0], float); hi = np.array([x1, y1, z1], float); r = min(r, *(0.45 * (hi - lo)))
    part = part or frame(o=(lo + hi) / 2); m = geo.Mesh(); on = {(a, g): ('-' if g < 0 else '+') + 'xyz'[a] not in skip for a in range(3) for g in (-1, 1)}
    q = {k: (r if v else 0.0) for k, v in on.items()}                 # an edge next to a missing face stays square
    for ax in range(3):
        for sg in (-1, 1):
            if not on[(ax, sg)]: continue
            ua, va = [(1, 2), (2, 0), (0, 1)][ax]; own_u, own_v = [(False, False), (False, True), (True, True)][ax]     # z faces own all their chamfers, y faces the upright ones
            c = [[q[(a, -1)], q[(a, 1)]] for a in (ua, va)]; gu = [lo[ua] + c[0][0], hi[ua] - c[0][1]]; gv = [lo[va] + c[1][0], hi[va] - c[1][1]]; X = (lo if sg < 0 else hi)[ax]
            if own_u: gu = [lo[ua]] + gu + [hi[ua]]
            if own_v: gv = [lo[va]] + gv + [hi[va]]
            P = np.zeros((len(gu), len(gv), 3)); N = np.zeros_like(P); N[..., ax] = sg
            for i in range(len(gu)):
                for j in range(len(gv)):
                    eu = own_u and i in (0, 3); ev = own_v and j in (0, 3); P[i, j, ua] = gu[i]; P[i, j, va] = gv[j]; P[i, j, ax] = X - sg * (max(c[0][i > 0] if eu else 0, c[1][j > 0] if ev else 0))
                    if eu or ev: N[i, j] = 0
                    if eu: N[i, j, ua] = -1 if i == 0 else 1
                    if ev: N[i, j, va] = -1 if j == 0 else 1
            s = geo.surface(P, mat, part, N=N, flip=sg < 0)
            if own_u and own_v:                                            # corner cells: one triangle, not a quad
                nv = len(gv); keep = np.ones(len(s.F), bool); add = []
                for i, i1 in ((0, 1), (3, 2)):
                    for j, j1 in ((0, 1), (3, 2)):
                        k = i * nv + j; keep &= ~(s.F == k).any(1); cell = {i * nv + j, i1 * nv + j, i * nv + j1, i1 * nv + j1}; keep &= ~np.array([set(f) <= cell for f in s.F.tolist()])
                        t = [i1 * nv + j1, i * nv + j1, i1 * nv + j]; w = np.cross(s.V[t[1]] - s.V[t[0]], s.V[t[2]] - s.V[t[0]])
                        if np.linalg.norm(w) > 1e-9: add.append(t if w @ (s.V[t[0]] - (lo + hi) / 2) > 0 else t[::-1])
                s.F = np.vstack([s.F[keep], np.array(add, np.int64).reshape(-1, 3)]); s.FC = np.zeros(len(s.F), np.int64); s.FP = np.zeros(len(s.F), np.int64)
            m.add(s)
    m.parts = [part]; m.FP[:] = 0
    if taper:
        k = np.clip((m.V[:, 2] - lo[2]) / max(hi[2] - lo[2], 1e-6), 0, 1) * taper
        for a in (0, 1): m.V[:, a] -= np.sign(m.V[:, a] - (lo[a] + hi[a]) / 2) * k
    return m


def pole(pts, r, sides=8, mat='wood', seed=0, caps=(True, True), rr=None, tone=0.5, **pk):
    """round timber / rope / pipe through points; radii list rr or r; its part frame has +x along the axis (wood grain)"""
    pts = np.asarray(pts, float); d = pts[-1] - pts[0]
    m = geo.tube(pts, rr if rr is not None else r, sides=sides, mat=mat, part=frame(R=geo.look_frame(d), o=pts[0], seed=seed, tone=tone, **pk), caps=False)
    T = geo.path_frames(pts)[0]; n = sides + 1
    for j, s, on in ((0, -1, caps[0]), (len(pts) - 1, 1, caps[1])):
        if on: m.add(geo.disk(pts[j], m.V.reshape(-1, 3)[:n * len(pts)].reshape(n, len(pts), 3)[:-1, j], T[j] * s, mat, m.parts[0]))
    m.parts = m.parts[:1]; m.FP[:] = 0
    return m


NODE = 16.0       # units between bamboo nodes: mv_tiles.bamboo has two per 32-u tile, at v 0.25 and 0.75


def culm(p0, p1, r, seed=0, sides=7, nodes=True, r1=None, sag=0.0, caps=True, bow=0.0):
    """a bamboo culm with its nodes as rings where the texture has them (key tv_bamboo: mv_bamboo with our own uv). nodes False = a
    plain tube for far LODs. v is laid from the seed so neighbours differ but ring and picture always agree"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float); L = np.linalg.norm(p1 - p0); d = (p1 - p0) / max(L, 1e-6)
    rng = np.random.RandomState(int(abs(seed)) % (2 ** 31)); off = rng.uniform(0, 2 * NODE); r1 = r * 0.88 if r1 is None else r1
    s = [0.0, L]; k = [1.0, 1.0]
    if nodes:
        q = NODE / 2 - off + NODE * np.arange(-1, int(L / NODE) + 4)
        for c in q[(q > 1.2) & (q < L - 1.2)]: s += [c - 0.55, c, c + 0.55]; k += [1.0, 1.13, 1.0]
    elif sag or bow or L > 90: s += [L * 0.33, L * 0.67]; k += [1.0, 1.0]
    o = np.argsort(s); s = np.array(s)[o]; k = np.array(k)[o]; t = s / L
    side = np.cross(d, [0, 0, 1.0] if abs(d[2]) < 0.9 else [1.0, 0, 0]); side /= np.linalg.norm(side)
    pts = p0 + t[:, None] * (p1 - p0) + side * (bow * np.sin(np.pi * t))[:, None] - np.array([0, 0, 1.0]) * (sag * np.sin(np.pi * t))[:, None]
    m = geo.tube(pts, (r + (r1 - r) * t) * k, sides=sides, mat='~tv_bamboo', part=frame(o=p0, seed=seed), caps=False, phase=rng.uniform(0, 6.28))
    u = m.T[:, 0] + rng.uniform(); m.T = np.stack([u, (np.tile(s, sides + 1) + off) / 32.0], 1)
    if caps:                                                        # cut ends: a dark hollow disc from the node's scar
        for j, sg in ((0, -1), (len(pts) - 1, 1)):
            c = geo.disk(pts[j], m.V[:(sides + 1) * len(pts)].reshape(sides + 1, len(pts), 3)[:-1, j], d * sg, '~tv_bamboo', m.parts[0]); c.T = np.tile([0.3, 0.297], (len(c.V), 1)) + (c.T - 0.5) * 0.02; m.add(c)
    m.parts = m.parts[:1]; m.FP[:] = 0
    return m


def lashing(c, axis, r, n=3, w=0.9, mat='rope', seed=0, sides=7, name='lash'):
    """a wrapped lashing round a pole crossing: one bulged band (the turns are in the height map)"""
    c = np.asarray(c, float); a = np.asarray(axis, float); a = a / np.linalg.norm(a); h = n * w / 2
    m = geo.tube([c - a * h, c - a * h * 0.5, c + a * h * 0.5, c + a * h], [r * 0.95, r * 1.12, r * 1.12, r * 0.95], sides=sides, mat=mat, part=frame(o=c, seed=seed), caps=False)
    return named(m, name, turns=n)


def hf_surface(P, N, h, mat, name, part=None, closed=False, flip=False, **kw):
    """displaced grid: P, N (nu+1, nv+1, 3) base points / normals; h(u, v) -> height in units at chart coordinates 0..1; vertex normals
    stay the base's. h None = flat (far LODs)"""
    s = geo.surface(P, mat, part or frame(), N=N, flip=flip)
    if h is not None:
        d = h(s.T[:, 0], s.T[:, 1]).reshape(P.shape[:2])
        if closed: d[-1] = d[0]
        s.V = (P + N * d[..., None]).reshape(-1, 3)
    return named(s, name, **kw)


def flip_u(m, ids, axis=1):
    """mirror the chart coordinates of charts ids (a stencil shared by two opposite sides reads the right way on both)"""
    vc = np.zeros(len(m.V), np.int64); vc[m.F.ravel()] = np.repeat(m.FC, 3); q = np.isin(vc, ids); m.T[q, axis] = 1 - m.T[q, axis]; return m


def pack(charts, size, fill):
    """skyline packer, charts laid on their long side: -> (px per unit, rects [x, y, w, h], turned). bake.pack's shelves left half empty"""
    G = bake.GUTTER; w = np.array([c['w'] for c in charts]); h = np.array([c['h'] for c in charts]); turn = h > w; a, b = np.maximum(w, h), np.minimum(w, h); d = np.sqrt(fill * size * size / (a * b).sum()); order = np.lexsort((-a, -b))
    while True:
        A = np.maximum(3, np.ceil(a * d)).astype(int) + 2 * G; B = np.maximum(3, np.ceil(b * d)).astype(int) + 2 * G; sky = np.zeros(size, int); R = [None] * len(a); ok = A.max() <= size
        for i in order if ok else ():
            if A[i] == size: xs = np.array([0]); top = np.array([sky.max()])
            else: xs = np.arange(0, size - A[i] + 1, 4); top = np.lib.stride_tricks.sliding_window_view(sky, A[i])[xs].max(1)
            k = int(np.argmin(top)); y = int(top[k])
            if y + B[i] > size: ok = False; break
            sky[xs[k]:xs[k] + A[i]] = y + B[i]; R[i] = (int(xs[k]) + G, y + G, int(A[i]) - 2 * G, int(B[i]) - 2 * G)
        if ok: return d, R, turn
        d *= 0.985


# ---------------------------------------------------------------- 2D relief drawing (carved ornament as a height image)
class Relief:
    """a height image drawn with rounded strokes, blobs and leaves: x right, y up, in units; height = max over shapes (a carver's
    layers), so ornament keeps crisp valleys. get(): function (u, v) -> height; every carving here is drawn by this class"""
    def __init__(s, w, h, ppu=8.0):
        s.w, s.h, s.p = float(w), float(h), ppu; s.H = np.zeros((int(h * ppu), int(w * ppu)), np.float32)
        s.y, s.x = np.mgrid[0:s.H.shape[0], 0:s.H.shape[1]].astype(np.float32); s.x = (s.x + 0.5) / ppu; s.y = s.h - (s.y + 0.5) / ppu

    def _win(s, x0, x1, y0, y1):
        a = max(0, int((x0) * s.p) - 1); b = min(s.H.shape[1], int(x1 * s.p) + 2); c = max(0, int((s.h - y1) * s.p) - 1); d = min(s.H.shape[0], int((s.h - y0) * s.p) + 2)
        return (slice(c, d), slice(a, b)) if b > a and d > c else None

    def _put(s, w, h, mask, op):
        H = s.H[w]; s.H[w] = np.where(mask, np.maximum(H, h) if op == 'max' else (H + h if op == 'add' else np.minimum(H, h)), H)

    def blob(s, x, y, rx, ry, z, base=0.0, a=0.0, p=0.5, op='max'):
        """dome: ellipse rx, ry turned a degrees; z the height over base; p 0.5 = round, lower = flatter top"""
        r = max(rx, ry); w = s._win(x - r, x + r, y - r, y + r)
        if w is None: return s
        c, q = np.cos(np.radians(a)), np.sin(np.radians(a)); X, Y = s.x[w] - x, s.y[w] - y
        d = ((X * c + Y * q) / rx) ** 2 + ((-X * q + Y * c) / ry) ** 2
        s._put(w, (base + z * np.clip(1 - d, 0, 1) ** p) if op != 'add' else z * np.clip(1 - d, 0, 1) ** p, d < 1, op); return s

    def stroke(s, pts, r, z, base=0.0, p=0.5, r1=None, op='max'):
        """rounded ridge along a polyline, radius r -> r1"""
        pts = np.asarray(pts, float); n = len(pts); R = np.linspace(r, r if r1 is None else r1, n); m = R.max()
        w = s._win(pts[:, 0].min() - m, pts[:, 0].max() + m, pts[:, 1].min() - m, pts[:, 1].max() + m)
        if w is None: return s
        X, Y = s.x[w], s.y[w]; best = np.full(X.shape, 9.0, np.float32)
        for i in range(n - 1):
            a, b = pts[i], pts[i + 1]; d = b - a; l = max(float(d @ d), 1e-9); t = np.clip(((X - a[0]) * d[0] + (Y - a[1]) * d[1]) / l, 0, 1)
            best = np.minimum(best, np.hypot(X - a[0] - t * d[0], Y - a[1] - t * d[1]) / (R[i] + (R[i + 1] - R[i]) * t))
        f = np.clip(1 - best ** 2, 0, 1) ** p * z
        s._put(w, f if op == 'add' else base + f, best < 1, op); return s

    def scroll(s, x, y, r, turns, a0, rr, z, base=0.0, cw=1, n=26):
        """a spiral volute ending at its centre with a bud"""
        t = np.linspace(0, 1, n); a = np.radians(a0) + cw * t * turns * 2 * np.pi; q = r * (1 - 0.86 * t)
        s.stroke(np.stack([x + q * np.cos(a), y + q * np.sin(a)], 1), rr, z, base, r1=rr * 0.6); return s.blob(x, y, rr * 1.25, rr * 1.25, z * 1.1, base)

    def leaf(s, x, y, L, W, a, z, base=0.0, vein=True):
        """a flame leaf: pointed oval leaning along a, a raised rim and a midrib"""
        r = L; w = s._win(x - r, x + r, y - r, y + r)
        if w is None: return s
        c, q = np.cos(np.radians(a)), np.sin(np.radians(a)); X, Y = s.x[w] - x, s.y[w] - y; l = (X * c + Y * q) / L; k = (-X * q + Y * c)
        hw = W / 2 * np.sin(np.pi * np.clip(l, 0, 1) ** 0.75) ** 0.8 + 1e-6; e = np.abs(k) / hw; m = (l > 0) & (l < 1) & (e < 1)
        f = z * (0.55 + 0.45 * np.clip(1 - np.abs(e - 0.62) / 0.38, 0, 1)) * np.clip((1 - e) * 5, 0, 1) ** 0.5
        if vein: f = np.maximum(f, z * 0.95 * np.clip(1 - (e / 0.18) ** 2, 0, 1) ** 0.5)
        s._put(w, base + f, m, 'max'); return s

    def rect(s, x0, y0, x1, y1, z, soft=0.4, op='max'):
        w = s._win(x0 - soft, x1 + soft, y0 - soft, y1 + soft)
        if w is None: return s
        X, Y = s.x[w], s.y[w]; d = np.minimum(np.minimum(X - x0, x1 - X), np.minimum(Y - y0, y1 - Y)); s._put(w, z * np.clip(d / soft, 0, 1), d > 0, op); return s

    def weather(s, amt, seed=0, chips=0.5):
        """rain-worn: the crests go first; chips break the edges off; then a fine sandy grain"""
        from scipy import ndimage
        n = fbm(s.x * 0.12, s.y * 0.12, seed * 1.7, 4, seed=seed % 97); w = np.clip(0.5 + n, 0, 1) * amt
        B = ndimage.gaussian_filter(s.H, 0.55 * s.p); s.H = s.H * (1 - w) + np.minimum(B, s.H * 1.02) * w
        c = smoothstep(1.0 - chips * 0.5, 1.05 - chips * 0.45, fbm(s.x * 0.16, s.y * 0.16, seed * 2.3 + 9, 3, seed=(seed + 31) % 97) * 0.5 + 0.62)
        s.H = s.H * (1 - 0.75 * c); return s

    def get(s):
        from scipy import ndimage
        def f(u, v): return ndimage.map_coordinates(s.H, [np.clip((1 - v), 0, 1) * (s.H.shape[0] - 1), np.clip(u, 0, 1) * (s.H.shape[1] - 1)], order=1, mode='nearest')
        return f


HF = {}        # chart 'hf' name -> h(u, v): geometry and shader read the same height function


def hf_of(ctx):
    """height of the chart's own height function at each texel (0 where a chart has none)"""
    h = np.zeros(ctx.n, np.float32)
    for c in np.unique(ctx.chart):
        k = ctx.chart_info[c].get('hf')
        if k: s = ctx.chart == c; h[s] = HF[k](ctx.T[s, 0], ctx.T[s, 1])
    return h


def cparam(ctx, key, default=0.0):
    return np.array([float(c.get(key, default)) for c in ctx.chart_info])[ctx.chart]


# ---------------------------------------------------------------- the atlas
class Kit:
    def __init__(s, key, size, shaders, metal=False, fill=0.88, normal=1.0, ground=True):
        s.key, s.size, s.shaders, s.metal, s.fill, s.normal, s.ground = key, size, shaders, metal, fill, normal, ground
        s.fn = {}; s.cache = {}; s.lay = None; s.vmat = '%s/%s.vmat' % (REL, key)
        stock.STOCK[key] = dict(vmat=s.vmat, mode='uv'); stock.GENERATORS[s.vmat] = s.write

    def add(s, name, fn, nlod): s.fn[name] = (fn, nlod)

    def lods(s, name):
        if name not in s.cache:
            f, n = s.fn[name]; s.cache[name] = [f(l) for l in range(n)]
            for l, m in enumerate(s.cache[name]):
                for c in m.charts:
                    if not np.isfinite([c['w'], c['h']]).all(): raise ValueError('%s lod%d: %s has no finite size' % (name, l, c.get('name')))
                    if c['mat'][0] != '~' and 'name' not in c: raise ValueError('%s lod%d: a chart without a name (%s)' % (name, l, c['mat']))
        return s.cache[name]

    def layout(s):
        """one rectangle per chart name over all models; the first LOD that has the name bakes it"""
        if s.lay is None:
            own = {}
            for n in s.fn:
                for l, m in enumerate(s.lods(n)):
                    for i, c in enumerate(m.charts):
                        if c['mat'][0] != '~' and c['name'] not in own: own[c['name']] = (n, l, i, dict(w=c['w'] * c.get('dens', 1.0), h=c['h'] * c.get('dens', 1.0)))
            names = list(own); d, rects, turn = pack([own[k][3] for k in names], s.size, s.fill); s.turn = dict(zip(names, turn))
            s.lay = (own, dict(zip(names, rects)), d)
        return s.lay

    def meshes(s, name):
        """the model's LODs ready for build_prop: atlas charts -> mat key with atlas uv in T; '~key' charts -> stock key, T kept"""
        own, rects, d = s.layout(); out = []
        for m in s.lods(name):
            m = m.copy(); vc = np.zeros(len(m.V), np.int64); vc[m.F.ravel()] = np.repeat(m.FC, 3)
            for i, c in enumerate(m.charts):
                if c['mat'][0] == '~': c['mat'] = c['mat'][1:]; continue
                R = np.array(rects[c['name']], float); q = vc == i; t = m.T[q]; m.T[q] = (R[:2] + (t[:, ::-1] if s.turn[c['name']] else t) * R[2:]) / s.size; c['mat'] = s.key
            out.append(m)
        return out

    def bake(s, verbose=True):
        own, rects, d = s.layout(); t0 = time.time(); Z = s.size
        col = np.zeros((Z, Z, 3), np.float32); ro = np.full((Z, Z), 0.8, np.float32); me = np.zeros((Z, Z), np.float32); hg = np.zeros((Z, Z), np.float32); ao = np.ones((Z, Z), np.float32); mask = np.zeros((Z, Z), bool)
        jobs = {}
        for k, (n, l, i, _) in own.items(): jobs.setdefault((n, l), []).append((k, i))
        for (n, l), items in jobs.items():
            m = s.cache[n][l]; ids = [i for _, i in items]; import build_prop as BP
            sub = BP.submesh(m, ids); sub.charts = [dict(c) for c in sub.charts]
            uv = np.zeros((len(sub.V), 2)); vc = np.zeros(len(sub.V), np.int64); vc[sub.F.ravel()] = np.repeat(sub.FC, 3)
            for j, (k, _) in enumerate(items): q = vc == j; t = sub.T[q]; R = np.array(rects[k], float); uv[q] = (R[:2] + (t[:, ::-1] if s.turn[k] else t) * R[2:]) / Z
            face, b = rasterise(sub, uv, Z); mk = face >= 0; fi = face[mk]; b = b[mk]; Fv = sub.F[fi]
            P = (sub.V[Fv] * b[..., None]).sum(1); N = (sub.N[Fv] * b[..., None]).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; T = (sub.T[Fv] * b[..., None]).sum(1)
            ch = sub.FC[fi]; pt = sub.FP[fi]; W = np.array([[c['w'], c['h']] for c in sub.charts]); L = np.zeros_like(P)
            for q in np.unique(pt): z = pt == q; L[z] = (P[z] - sub.parts[q]['o']) @ sub.parts[q]['R']
            a, e, c_ = masks(m, P, N, sub.face_normals()[fi], ground=0.0 if s.ground else None)
            C = np.zeros((len(P), 3), np.float32); R_ = np.zeros(len(P), np.float32); M_ = np.zeros(len(P), np.float32); H_ = np.zeros(len(P), np.float32); lo, hi = m.bounds()
            mats = np.array([c['mat'] for c in sub.charts], object)[ch]
            for mt in np.unique(mats.astype(str)):
                z = np.nonzero(mats == mt)[0]
                ctx = bake.Ctx(P=P[z], N=N[z], S=(T * W[ch])[z], T=T[z], L=L[z], part=pt[z], chart=ch[z], ao=a[z], edge=e[z], cav=c_[z], parts=sub.parts, lo=lo, hi=hi, n=len(z), d=d, chart_info=sub.charts, A=None)
                o = s.shaders[mt](ctx); C[z] = o['color']; R_[z] = o.get('rough', 0.8); M_[z] = o.get('metal', 0.0); H_[z] = o.get('height', 0.0); a[z] = o.get('ao', a[z])
            dn = np.array([c.get('dens', 1.0) for c in sub.charts])[ch]
            col[mk] = C; ro[mk] = R_; me[mk] = M_; hg[mk] = H_ * dn; ao[mk] = a; mask |= mk
            if verbose: print('  %s: baked %s lod%d, %d charts, %.1fs' % (s.key, n, l, len(items), time.time() - t0))
        col, ro, me, hg, ao = bake.dilate(mask, col, ro, me, hg, ao)
        from scipy import ndimage
        nrm = bake.height_to_normal(ndimage.gaussian_filter(hg, 0.45), d, s.normal)
        print('  %s: %d charts in %d px, %.1f px per unit, %.0f %% filled' % (s.key, len(own), Z, d, 100 * mask.mean()))
        return dict(color=col, rough=ro, metal=me, normal=nrm, ao=ao)

    def write(s, outdir):
        b = s.bake(verbose=False); tex = modelio.write_textures(outdir, REL, s.key, b, metal=s.metal)
        modelio.write_vmat(outdir, s.vmat, tex, comment='mg_monsoon %s (shared atlas of tools/p_*_tv.py, procedural, AI-generated)' % s.key)

    def specs(s, old, thr):
        """{name: callable spec} for every model of this kit that the old module has too. old: its finished specs() (hull options in);
        thr: {name: [0, t1, t2 ...]}, None = the default"""
        old = dict(old)
        return {n: (lambda n=n: s.spec(n, old[n], thr.get(n) or thr[None])) for n in s.fn if n in old}

    def spec(s, name, old, thr):
        """a build_prop spec; old: the old spec (a callable), read for its hulls only; thr: the LOD switch values as they shall
        stand in the vmdl (screen-size metric of docs/OVERHAUL_5_LODS.md: 14.4 u per unit at 1080p, one pixel = value / 50 u)"""
        o = old(); ms = s.meshes(name); used = {c['mat'] for m in ms for c in m.charts}
        m0 = ms[0]
        for k in used - {c['mat'] for c in m0.charts}: raise ValueError('%s: %s only used by a far LOD' % (name, k))
        return dict(lods=ms, lod_thresholds=[t / modelio.LOD_SCALE for t in thr[:len(ms)]], single_lod=False, size=s.size, ground=0.0, surface=o.get('surface', 'default'), metal=False, shaders={}, stock={k: k for k in used}, hulls=old_hulls(o))


def rasterise(mesh, uv, size):
    """bake.rasterise, compiled when numba is there"""
    try: from numba import njit
    except ImportError: return bake.rasterise(mesh, uv, size)
    global _RAST
    if '_RAST' not in globals():
        @njit(cache=False)
        def _r(tri, size):
            face = np.full((size, size), -1, np.int64); ba = np.zeros((size, size, 3), np.float32)
            for strict in (True, False):
                for f in range(len(tri)):
                    ax, ay, bx, by, cx, cy = tri[f, 0, 0], tri[f, 0, 1], tri[f, 1, 0], tri[f, 1, 1], tri[f, 2, 0], tri[f, 2, 1]
                    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
                    if abs(den) < 1e-12: continue
                    e = 0.0 if strict else 0.6 / max(np.sqrt(abs(den)), 1e-6)
                    for y in range(max(0, int(min(ay, by, cy) - 1.5)), min(size, int(max(ay, by, cy) + 2.5))):
                        for x in range(max(0, int(min(ax, bx, cx) - 1.5)), min(size, int(max(ax, bx, cx) + 2.5))):
                            if face[y, x] >= 0: continue
                            l0 = ((by - cy) * (x + .5 - cx) + (cx - bx) * (y + .5 - cy)) / den; l1 = ((cy - ay) * (x + .5 - cx) + (ax - cx) * (y + .5 - cy)) / den; l2 = 1 - l0 - l1
                            if l0 >= -e and l1 >= -e and l2 >= -e:
                                l0 = max(l0, 0.0); l1 = max(l1, 0.0); l2 = max(l2, 0.0); q = l0 + l1 + l2
                                face[y, x] = f; ba[y, x, 0] = l0 / q; ba[y, x, 1] = l1 / q; ba[y, x, 2] = l2 / q
            return face, ba
        _RAST = _r
    return _RAST((uv * size)[mesh.F], size)


def masks(m, P, N, G, ground=0.0, rays=20):
    """(ao, edge, cavity) 0..1 per texel. AO over 30 u, edge = how near a convex edge (0.5 u), cavity = how closed in within 1.5 u"""
    try: import tv_view as TV
    except ImportError:
        return bake.masks(m, P, N, res=max(0.4, float((m.bounds()[1] - m.bounds()[0]).max()) / 160), ground=ground)
    V = m.V[m.F]; G = G / (np.linalg.norm(G, axis=1, keepdims=True) + 1e-12); rng = np.random.RandomState(5)
    if ground is not None:
        c = V.reshape(-1, 3).mean(0); r = 500.0; q = np.array([[c[0] - r, c[1] - r, ground - 0.05], [c[0] + r, c[1] - r, ground - 0.05], [c[0] + r, c[1] + r, ground - 0.05], [c[0] - r, c[1] + r, ground - 0.05]]); V = np.concatenate([V, [q[[0, 1, 2]], q[[0, 2, 3]]]])
    n = len(V); S = TV.Scene(V, np.zeros((n, 3, 3)), np.zeros((n, 3, 2)), np.zeros(n, int), [dict()]); ao = np.zeros(len(P)); ed = np.zeros(len(P)); cv = np.zeros(len(P))
    Ns = N + G; Ns /= np.linalg.norm(Ns, axis=1, keepdims=True) + 1e-9
    for k in range(rays):
        D = TV.cosine_dirs(Ns, rng); f, t, _, _ = S.trace(P + G * 0.06, D, 30.0); h = f >= 0
        ao += np.where(h, 1 - np.clip(t / 30.0, 0, 1) ** 0.6, 0); cv += np.where(h & (t < 1.5), 1 - t / 1.5, 0)
        if k < 10: f, t, _, _ = S.trace(P - G * 0.05, TV.cosine_dirs(-G, rng), 0.7, True); ed += f >= 0
    return np.clip(1 - 1.15 * ao / rays, 0.05, 1).astype(np.float32), np.clip(ed / 10 * 1.6 - 0.15, 0, 1).astype(np.float32), np.clip(cv / rays * 2.0, 0, 1).astype(np.float32)


# ---------------------------------------------------------------- collision and LODs
def old_hulls(o):
    """the hulls the OLD model has: its explicit list, or hull_fit run on the OLD LOD0 with the old options: same walls, same doorways"""
    h = o.get('hulls', [])
    if isinstance(h, list): return h
    import hull_fit
    k = h if isinstance(h, dict) else {}; T = np.asarray(o['lods'][0].V[o['lods'][0].F], float)
    g = hull_fit.model_ground(T) if k.get('ground') is None else k['ground']
    return list(hull_fit.fit(T, g, k.get('tol', hull_fit.TOL), k.get('max', hull_fit.MAX_HULLS))[0])


def fit_bounds(ms, lo, hi):
    """scale / shift all LODs a hair so LOD0 has the old model's bounds exactly (called with small differences only)"""
    a, b = ms[0].bounds(); lo, hi = np.asarray(lo, float), np.asarray(hi, float); k = (hi - lo) / (b - a)
    if (abs(k - 1) > 0.06).any(): raise ValueError('fit_bounds: scale %s' % k)
    for m in ms: m.V = (m.V - a) * k + lo
    return ms


def fit0(m, lod, lo, hi):
    """LOD0 to the old model's bounds; the far LODs are left as built (their chamfers and handles differ)"""
    return fit_bounds([m], lo, hi)[0] if lod == 0 else m


# ---------------------------------------------------------------- tiling materials
def tile(key, fn, mode='uv', alpha=False, backfaces=False, **kw):
    """register our own tiling material: fn() -> dict(color, rough, height, ao[, alpha], d = px per unit, strength)"""
    vm = '%s/%s.vmat' % (REL, key); stock.STOCK[key] = dict(vmat=vm, mode=mode, **kw)
    def write(outdir):
        o = fn(); n = bake.height_to_normal(o['height'], o['d'], o.get('strength', 1.0))
        t = modelio.write_textures(outdir, REL, key, dict(color=o['color'], normal=n, rough=o['rough'], ao=o['ao'])); al = None
        if alpha: al = '%s/%s_trans.png' % (REL, key); Image.fromarray(modelio.to8(o['alpha'])).save(os.path.join(outdir, al))
        modelio.write_vmat(outdir, vm, t, comment='mg_monsoon %s (procedural tiling material, AI-generated)' % key, alpha=al, backfaces=backfaces)
    stock.GENERATORS[vm] = write


import mv_tiles  # noqa: E402  (registers mv_bamboo, mv_sandstone_*)
stock.STOCK['tv_bamboo'] = dict(vmat=stock.STOCK['mv_bamboo']['vmat'], mode='uv')
