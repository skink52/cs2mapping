"""Ray-traced review renders of a build_prop spec (mesh + our generated materials): sun shadow, sky AO, normal maps, alpha cut-outs,
anti-aliasing. For judging a prop here and for the design sheets; not part of the map build. Needs numba.
AI-generated (Claude) for skink52, 22 Dec 2026."""
import os, re
import numpy as np
from PIL import Image
from numba import njit, prange


# ---------------------------------------------------------------- BVH
@njit(cache=True)
def _build(lo, hi, cen, leaf=4):
    n = len(cen); order = np.arange(n)
    bmin = np.zeros((2 * n + 2, 3), np.float32); bmax = np.zeros((2 * n + 2, 3), np.float32)
    left = np.full(2 * n + 2, -1, np.int32); first = np.zeros(2 * n + 2, np.int32); count = np.zeros(2 * n + 2, np.int32)
    st = [(0, 0, n)]; nn = 1
    while st:
        k, a, b = st.pop()
        for d in range(3):
            mn = 1e30; mx = -1e30
            for i in range(a, b):
                mn = min(mn, lo[order[i], d]); mx = max(mx, hi[order[i], d])
            bmin[k, d] = mn; bmax[k, d] = mx
        if b - a <= leaf:
            first[k] = a; count[k] = b - a; continue
        c = cen[order[a:b]]
        ext = np.array([c[:, 0].max() - c[:, 0].min(), c[:, 1].max() - c[:, 1].min(), c[:, 2].max() - c[:, 2].min()])
        ax = int(np.argmax(ext)); s = np.argsort(c[:, ax]); order[a:b] = order[a:b][s]
        m = (a + b) // 2
        left[k] = nn; st.append((nn, a, m)); st.append((nn + 1, m, b)); nn += 2
    return order, bmin[:nn], bmax[:nn], left[:nn], first[:nn], count[:nn]


@njit(cache=True, fastmath=True)
def _hit(o, d, tmax, anyhit, T0, E1, E2, bmin, bmax, left, first, count, tuv, tmat, alpha, aoff, aw, ah):
    inv = np.empty(3, np.float64)
    for k in range(3): inv[k] = 1.0 / d[k] if abs(d[k]) > 1e-12 else 1e12
    stack = np.empty(96, np.int32); sp = 1; stack[0] = 0
    best = tmax; bf = -1; bu = 0.0; bv = 0.0
    while sp:
        sp -= 1; k = stack[sp]
        t0 = 0.0; t1 = best
        for a in range(3):
            x = (bmin[k, a] - o[a]) * inv[a]; y = (bmax[k, a] - o[a]) * inv[a]
            if x > y: x, y = y, x
            t0 = max(t0, x); t1 = min(t1, y)
        if t0 > t1: continue
        if left[k] >= 0:
            stack[sp] = left[k]; stack[sp + 1] = left[k] + 1; sp += 2; continue
        for i in range(first[k], first[k] + count[k]):
            e1x, e1y, e1z = E1[i, 0], E1[i, 1], E1[i, 2]; e2x, e2y, e2z = E2[i, 0], E2[i, 1], E2[i, 2]
            px = d[1] * e2z - d[2] * e2y; py = d[2] * e2x - d[0] * e2z; pz = d[0] * e2y - d[1] * e2x
            det = e1x * px + e1y * py + e1z * pz
            if abs(det) < 1e-12: continue
            iv = 1.0 / det
            sx = o[0] - T0[i, 0]; sy = o[1] - T0[i, 1]; sz = o[2] - T0[i, 2]
            u = (sx * px + sy * py + sz * pz) * iv
            if u < 0 or u > 1: continue
            qx = sy * e1z - sz * e1y; qy = sz * e1x - sx * e1z; qz = sx * e1y - sy * e1x
            v = (d[0] * qx + d[1] * qy + d[2] * qz) * iv
            if v < 0 or u + v > 1: continue
            t = (e2x * qx + e2y * qy + e2z * qz) * iv
            if t < 1e-3 or t >= best: continue
            m = tmat[i]
            if aoff[m] >= 0:
                uu = tuv[i, 0, 0] * (1 - u - v) + tuv[i, 1, 0] * u + tuv[i, 2, 0] * v
                vv = tuv[i, 0, 1] * (1 - u - v) + tuv[i, 1, 1] * u + tuv[i, 2, 1] * v
                px_ = int(np.floor((uu - np.floor(uu)) * aw[m])) % aw[m]; py_ = int(np.floor((vv - np.floor(vv)) * ah[m])) % ah[m]
                if alpha[aoff[m] + py_ * aw[m] + px_] < 0.5: continue
            best = t; bf = i; bu = u; bv = v
            if anyhit: return bf, best, bu, bv
    return bf, best, bu, bv


@njit(parallel=True, cache=True)
def _trace(O, D, tmax, anyhit, T0, E1, E2, bmin, bmax, left, first, count, tuv, tmat, alpha, aoff, aw, ah):
    n = len(O); f = np.empty(n, np.int32); t = np.empty(n, np.float32); u = np.empty(n, np.float32); v = np.empty(n, np.float32)
    for i in prange(n):
        a, b, c, e = _hit(O[i], D[i], tmax, anyhit, T0, E1, E2, bmin, bmax, left, first, count, tuv, tmat, alpha, aoff, aw, ah)
        f[i] = a; t[i] = b; u[i] = c; v[i] = e
    return f, t, u, v


class Scene:
    """tris: V (n,3,3), N (n,3,3), UV (n,3,2) image convention, M (n,) material index; mats: list of dicts of arrays"""
    def __init__(self, V, N, UV, M, mats):
        V = V.astype(np.float32); lo = V.min(1); hi = V.max(1)
        od, *b = _build(lo, hi, V.mean(1))
        self.V, self.N, self.UV, self.M = V[od], N[od].astype(np.float32), UV[od].astype(np.float32), M[od].astype(np.int32)
        self.mats = mats
        aoff = np.full(len(mats), -1, np.int64); aw = np.ones(len(mats), np.int64); ah = np.ones(len(mats), np.int64); buf = [np.zeros(1, np.float32)]; n = 1
        for k, m in enumerate(mats):
            if m.get('alpha') is not None:
                a = np.asarray(m['alpha'], np.float32); aoff[k] = n; ah[k], aw[k] = a.shape; buf.append(a.ravel()); n += a.size
        self.args = (self.V[:, 0], self.V[:, 1] - self.V[:, 0], self.V[:, 2] - self.V[:, 0], *b, self.UV, self.M, np.concatenate(buf), aoff, aw, ah)

    def trace(self, O, D, tmax=1e9, anyhit=False):
        return _trace(O.astype(np.float64), D.astype(np.float64), float(tmax), anyhit, *self.args)


def cosine_dirs(N, rng):
    a = rng.rand(len(N)) * 2 * np.pi; r = np.sqrt(rng.rand(len(N)))
    t = np.where(np.abs(N[:, :1]) > 0.7, [[0.0, 1, 0]], [[1.0, 0, 0]]); X = np.cross(N, t); X /= np.linalg.norm(X, axis=1, keepdims=True); Y = np.cross(N, X)
    return X * (r * np.cos(a))[:, None] + Y * (r * np.sin(a))[:, None] + N * np.sqrt(1 - r * r)[:, None]


def ground_mat(res=512):
    from mv_tiles import tnoise
    n = tnoise(res, 6, 6, 6, 3)[..., None]; g = tnoise(res, 60, 60, 3, 4)[..., None]
    c = np.clip(np.array([0.36, 0.31, 0.23]) * (1 + 0.08 * n + 0.05 * g), 0, 1)
    return dict(color=c, normal=np.tile([0, 0, 1.0], (res, res, 1)), rough=np.full((res, res), 0.95), ao=np.ones((res, res)), metal=np.zeros((res, res)))


GREY = {'v_thatch': (0.50, 0.42, 0.27), 'v_thatch_cyl': (0.50, 0.42, 0.27), 'v_reed': (0.52, 0.44, 0.28), 'v_bamboo': (0.55, 0.47, 0.30), 'v_plaster': (0.66, 0.60, 0.50),
        'v_hay': (0.6, 0.5, 0.28), 'v_basket': (0.5, 0.38, 0.22), 'v_stone_moss3': (0.38, 0.38, 0.30), 'v_stone_grey3': (0.44, 0.43, 0.38), 'v_thatch_edge': (0.50, 0.42, 0.27)}
_CACHE = {}


def load_vmat(out, rel, key=''):
    """a generated vmat's textures (float arrays); a CS2 stock material that is not here -> a flat stand-in of about its colour"""
    if rel in _CACHE: return _CACHE[rel]
    p = os.path.join(out, rel)
    if not os.path.isfile(p):
        c = np.array(GREY.get(key, (0.5, 0.45, 0.38)), float)
        d = dict(color=np.tile(c, (4, 4, 1)), normal=np.tile([0, 0, 1.0], (4, 4, 1)), rough=np.full((4, 4), 0.85), ao=np.ones((4, 4)), metal=np.zeros((4, 4)))
        if key == 'v_thatch_edge':      # a stand-in straw fringe so the cards do not read as solid boards
            x = np.arange(512); tip = 0.55 + 0.4 * np.random.RandomState(1).rand(512); y = np.linspace(0, 1, 128)[:, None]; d['alpha'] = (y < tip[None]).astype(np.float32); del x
        _CACHE[rel] = d; return d
    t = open(p).read()
    def im(k, conv):
        m = re.search(r'%s "([^"]+\.png)"' % k, t)
        return None if not m else np.asarray(Image.open(os.path.join(out, m.group(1))).convert(conv), np.float32) / 255
    c = im('TextureColor', 'RGB'); h, w = c.shape[:2]
    one = lambda v, a: np.full((4, 4), a, np.float32) if v is None else v
    d = dict(color=c, normal=im('TextureNormal', 'RGB') * 2 - 1, rough=one(im('TextureRoughness', 'L'), 0.8), ao=one(im('TextureAmbientOcclusion', 'L'), 1.0), metal=one(im('TextureMetalness', 'L'), 0.0))
    a = im('TextureTranslucency', 'L')
    if a is not None: d['alpha'] = a
    _CACHE[rel] = d
    return d


def spec_tris(name, spec, out, lod=0):
    """-> (V, N, UV, M, mats) of one LOD, as build_prop would write it; bakes the prop's own atlas (LOD0 packing) when it has one"""
    import stock, bake, build_prop as BP, geo
    m = spec['lods'][min(lod, len(spec['lods']) - 1)]; smap = spec.get('stock') or {}
    m0 = spec['lods'][0]
    keys = [BP._skey(smap[m.charts[c]['mat']], p) if m.charts[c]['mat'] in smap else '' for c, p in zip(m.FC, m.FP)]
    keys = np.array(keys, object); uv = np.zeros((len(m.F), 3, 2)); mats = []; M = np.zeros(len(m.F), int)
    gen = [stock.STOCK[k]['vmat'] for k in set(keys) if k and stock.STOCK[k]['vmat'] in stock.GENERATORS]
    if gen: stock.ensure(out, gen)
    for k in sorted(set(keys)):
        sel = keys == k
        if k:
            uv[sel] = stock.uv_for(m, sel, k); mats.append(load_vmat(out, stock.STOCK[k]['vmat'], k))
        else:
            ck = ('atlas', name)
            sh = dict(spec['shaders'])
            groups = {'main': [i for i, c in enumerate(m0.charts) if c['mat'] not in smap and c['mat'] != 'decal'], 'decal': [i for i, c in enumerate(m0.charts) if c['mat'] == 'decal']}
            for g, ids in groups.items():
                if not ids: continue
                if (ck, g) not in _CACHE:
                    if g == 'decal': sh['decal'] = BP.decal_shader(spec['decal_imgs'])
                    sz = 512 if g == 'decal' else BP.atlas_size([m0.charts[i] for i in ids], dict(size=spec.get('size', 1024)), spec)
                    b = bake.bake(BP.submesh(m0, ids), sh, size=sz, ground=spec.get('ground'), fill=0.92 if g == 'decal' else 0.8, verbose=False)
                    if g == 'decal': b['alpha'] = b['metal']; b['metal'] = b['metal'] * 0
                    _CACHE[(ck, g)] = (b, bake.pack([m0.charts[i] for i in ids], sz, 0.92 if g == 'decal' else 0.8)[1], sz)
                b, rects, sz = _CACHE[(ck, g)]
                for j, i in enumerate(ids):
                    f = sel & (m.FC == i)
                    if f.any(): R = rects[j]; uv[f] = (np.array(R[:2]) + m.T[m.F[f]] * np.array(R[2:])) / sz; M[f] = len(mats)
                mats.append(b)
            continue
        M[sel] = len(mats) - 1
    return m.V[m.F], m.N[m.F], uv, M, mats


def _tex(a, uv):
    """bilinear, wrapping"""
    h, w = a.shape[:2]; x = uv[:, 0] * w - 0.5; y = uv[:, 1] * h - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); fx = (x - x0); fy = (y - y0)
    if a.ndim == 3: fx = fx[:, None]; fy = fy[:, None]
    g = lambda i, j: a[(y0 + j) % h, (x0 + i) % w]
    return (g(0, 0) * (1 - fx) + g(1, 0) * fx) * (1 - fy) + (g(0, 1) * (1 - fx) + g(1, 1) * fx) * fy


def _mip(m, k):
    if k <= 0: return m
    key = '_m%d' % k
    if key not in m:
        o = {}
        for n_, a in m.items():
            if n_.startswith('_') or not isinstance(a, np.ndarray) or a.ndim < 2: continue
            f = min(2 ** k, a.shape[0], a.shape[1]); o[n_] = a[:a.shape[0] // f * f, :a.shape[1] // f * f].reshape(a.shape[0] // f, f, a.shape[1] // f, f, *a.shape[2:]).mean((1, 3))
        m[key] = o
    return m[key]


def render(tris, eye, target, W=640, H=480, fov=45, spp=4, ao=8, sun=(-0.45, 0.62, 0.64), ground=0.0, mode='full', aorad=60.0, seed=1):
    """tris: spec_tris() tuples (merged). mode 'full' | 'clay' (geometry only) | 'uv' (texel density checker)"""
    V, N, UV, M, mats = tris
    mats = list(mats)
    if ground is not None:
        r = 4000.0; c = np.array(target, float); q = np.array([[c[0] - r, c[1] - r, ground], [c[0] + r, c[1] - r, ground], [c[0] + r, c[1] + r, ground], [c[0] - r, c[1] + r, ground]])
        gv = np.array([[q[0], q[1], q[2]], [q[0], q[2], q[3]]]); V = np.concatenate([V, gv]); N = np.concatenate([N, np.tile([0, 0, 1.0], (2, 3, 1))])
        UV = np.concatenate([UV, gv[..., :2] / 128.0]); M = np.concatenate([M, [len(mats)] * 2]); mats.append(ground_mat())
    S = Scene(V, N, UV, M, mats); rng = np.random.RandomState(seed)
    eye = np.asarray(eye, float); f = np.asarray(target, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    L = np.asarray(sun, float); L /= np.linalg.norm(L); k = np.tan(np.radians(fov) / 2)
    acc = np.zeros((H * W, 3)); g = int(np.ceil(np.sqrt(spp)))
    yy, xx = np.mgrid[0:H, 0:W]
    for s in range(spp):
        jx, jy = (s % g + 0.5) / g, (s // g + 0.5) / g
        px = ((xx.ravel() + jx) / W * 2 - 1) * k; py = (1 - (yy.ravel() + jy) / H * 2) * k * H / W
        D = f + px[:, None] * r + py[:, None] * u; dl = np.linalg.norm(D, axis=1, keepdims=True); D /= dl
        fi, t, bu, bv = S.trace(np.broadcast_to(eye, D.shape), D)
        h = fi >= 0
        c = np.zeros((H * W, 3)); sk = np.clip(D[:, 2:3], 0, 1); c[:] = (1 - sk) * np.array([0.62, 0.66, 0.66]) + sk * np.array([0.42, 0.52, 0.62])
        if h.any():
            i = fi[h]; b = np.stack([1 - bu[h] - bv[h], bu[h], bv[h]], 1)[..., None]
            P = eye + D[h] * t[h][:, None]; n = (S.N[i] * b).sum(1); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; uv = (S.UV[i] * b).sum(1)
            gn = np.cross(S.V[i, 1] - S.V[i, 0], S.V[i, 2] - S.V[i, 0]); gn /= np.linalg.norm(gn, axis=1, keepdims=True) + 1e-12
            back = np.einsum('ij,ij->i', gn, D[h]) > 0
            col = np.zeros((len(i), 3)); ro = np.zeros(len(i)); me = np.zeros(len(i)); ta = np.ones(len(i)); nn = n.copy()
            e1, e2 = S.V[i, 1] - S.V[i, 0], S.V[i, 2] - S.V[i, 0]; d1, d2 = S.UV[i, 1] - S.UV[i, 0], S.UV[i, 2] - S.UV[i, 0]
            det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]
            Tg = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det; Bg = -(e2 * d1[:, 0:1] - e1 * d2[:, 0:1]) / det
            upx = np.sqrt(np.linalg.norm(np.cross(e1, e2), axis=1) / np.maximum(np.abs(det[:, 0]), 1e-12))      # world units per uv unit
            foot = t[h] * k * 2 / W                                                                              # world units per pixel
            for mk in np.unique(S.M[i]):
                q = S.M[i] == mk; m = S.mats[mk]; w = m['color'].shape[1]
                lv = np.clip(np.round(np.log2(np.maximum(foot[q] / np.maximum(upx[q], 1e-9) * w, 1e-6))), 0, 8).astype(int)
                iq = np.nonzero(q)[0]
                for l in np.unique(lv):
                    z = iq[lv == l]; mm = _mip(m, int(l)); col[z] = _tex(mm['color'], uv[z]); ro[z] = _tex(mm['rough'], uv[z]); me[z] = _tex(mm['metal'], uv[z]); ta[z] = _tex(mm['ao'], uv[z])
                    nm = _tex(mm['normal'], uv[z]); nz = n[z]
                    tt = Tg[z] - nz * np.einsum('ij,ij->i', Tg[z], nz)[:, None]; tt /= np.linalg.norm(tt, axis=1, keepdims=True) + 1e-9
                    bb = Bg[z] - nz * np.einsum('ij,ij->i', Bg[z], nz)[:, None]; bb /= np.linalg.norm(bb, axis=1, keepdims=True) + 1e-9
                    nn[z] = tt * nm[:, :1] + bb * nm[:, 1:2] + nz * nm[:, 2:3]
            if mode == 'clay': col[:] = 0.55; nn = n; ro[:] = 0.9; me[:] = 0; ta[:] = 1
            if mode == 'uv': ck = ((np.floor(uv * 32).sum(1)) % 2)[:, None]; col = ck * [0.85, 0.85, 0.8] + (1 - ck) * [0.25, 0.4, 0.55]; nn = n; ro[:] = 0.9; me[:] = 0; ta[:] = 1
            nn[back] *= -1; gn[back] *= -1; nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9
            if mode == 'back': col[back] = [1.0, 0.0, 0.8]
            Po = P + gn * 0.05
            ndl = np.clip(nn @ L, 0, 1); lit = ndl > 0; sh = np.zeros(len(P))
            if lit.any(): sh[lit] = S.trace(Po[lit], np.broadcast_to(L, (lit.sum(), 3)), 1e5, True)[0] < 0
            occ = np.zeros(len(P))
            for _ in range(ao):
                dd = cosine_dirs(nn, rng); ff, tt_, _, _ = S.trace(Po, dd, aorad, True); occ += np.where(ff >= 0, 0.0, 1.0)
            vis = (occ / max(ao, 1) if ao else 1.0)
            lin = col ** 2.2; v = -D[h]; hv = L + v; hv /= np.linalg.norm(hv, axis=1, keepdims=True); ndh = np.clip(np.einsum('ij,ij->i', nn, hv), 0, 1); a = np.clip(ro, 0.08, 1) ** 2
            Dg = a * a / (np.pi * (ndh * ndh * (a * a - 1) + 1) ** 2 + 1e-6); F0 = 0.04 * (1 - me[:, None]) + lin * me[:, None]
            amb = (0.75 + 0.35 * nn[:, 2:3]) * np.array([0.62, 0.68, 0.74]) * (vis * ta)[:, None]
            cc = lin * (1 - 0.85 * me[:, None]) * ((ndl * sh)[:, None] * np.array([2.9, 2.6, 2.1]) + amb) + F0 * (Dg * 0.25 * ndl * sh)[:, None] * 3.0 + F0 * amb * (1 - ro[:, None]) * 1.5
            cc = cc * 0.95; cc = (cc * (2.51 * cc + 0.03)) / (cc * (2.43 * cc + 0.59) + 0.14); c[h] = np.clip(cc, 0, 1) ** (1 / 2.2)
            fog = 1 - np.exp(-t[h] / 9000.0); c[h] = c[h] * (1 - fog[:, None]) + np.array([0.62, 0.66, 0.66]) * fog[:, None]
        acc += c
    return (np.clip(acc / spp, 0, 1).reshape(H, W, 3) * 255 + 0.5).astype(np.uint8)


def orbit(c, r, yaw, pitch):
    y, p = np.radians(yaw), np.radians(pitch); return np.asarray(c, float) + r * np.array([np.cos(y) * np.cos(p), np.sin(y) * np.cos(p), np.sin(p)])


def merge(a, b, t=(0, 0, 0)):
    return np.concatenate([a[0], b[0] + np.asarray(t, float)]), np.concatenate([a[1], b[1]]), np.concatenate([a[2], b[2]]), np.concatenate([a[3], b[3] + len(a[4])]), list(a[4]) + list(b[4])


def sheet(rows, path=None, pad=4):
    """rows of images (same size per row) -> one picture"""
    rr = [np.concatenate([np.pad(i, ((0, 0), (0, pad), (0, 0))) for i in r], 1) for r in rows]; w = max(r.shape[1] for r in rr)
    im = np.concatenate([np.pad(r, ((0, pad), (0, w - r.shape[1]), (0, 0))) for r in rr])
    if path: os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); Image.fromarray(im).save(path, optimize=True)
    return im


def label(im, text, size=13):
    from PIL import ImageDraw, ImageFont
    p = Image.fromarray(im); d = ImageDraw.Draw(p); f = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    ft = ImageFont.truetype(f, size) if os.path.exists(f) else ImageFont.load_default()
    b = d.textbbox((5, 4), text, font=ft); d.rectangle((b[0] - 4, b[1] - 3, b[2] + 4, b[3] + 3), fill=(20, 22, 20)); d.text((5, 4), text, fill=(235, 235, 225), font=ft)
    return np.asarray(p)
