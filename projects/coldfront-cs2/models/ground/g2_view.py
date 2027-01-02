"""g2_view.py: pictures of the winter ground set on the processor, with the blend of the CS2 shader (g2_vmats.weight) and nothing the game would not have: flat faces, normal maps, no displacement.

  python g2_view.py board <layer or material> [...] [--tex folder] [--out folder]    six views: eye height, at the feet, wet, half under snow, from a roof, from the air
  python g2_view.py repeat <layer or material> [...]                                 measures the repeat (see repeat())
  S = Scene(tex); S.plane(...); S.mesh(...); S.box(...); S.man(...); S.shot(file, eye, yaw, pitch)     for scenes of your own; yaw, pitch as setang of CS2 (pitch down is positive)
Light: DESIGN's high overcast (sky B9C3C8, weak sun from pitch -38 yaw 130). `--tex` folders are looked through in order, out/addon always last.
AI-generated for skink52. Rendered in software, not seen in CS2."""
import os
os.environ.setdefault('NUMBA_NUM_THREADS', '2')
import math, sys
import numpy as np, cv2
from numba import njit, prange
import g2_table as TB, g2_vmats as VM
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, 'out', 'addon', VM.REL); PICS = os.path.join(HERE, 'out', 'pics')
LUT = np.array([(v / 255 / 12.92 if v / 255 <= .04045 else ((v / 255 + .055) / 1.055) ** 2.4) for v in range(256)], np.float32)
SKY, SUN = np.array((.485, .546, .578), np.float32), np.array((1.0, .88, .72), np.float32) * .55; SUND = np.array((math.cos(math.radians(38)) * math.cos(math.radians(310)), math.cos(math.radians(38)) * math.sin(math.radians(310)), math.sin(math.radians(38))), np.float32)


# ---------------------------------------------------------------- pictures with smaller copies
_C = {}
def load(name, dirs):
    """layer name -> (levels as one uint8 row store [n, 8], start of each level, size). Channels: colour (srgb), normal x y, rough, height, occlusion"""
    d = next((q for q in dirs if os.path.exists('%s/cf_g2_%s_height.png' % (q, name))), None)
    if d is None: raise SystemExit('g2_view: no pictures of layer %s in %s' % (name, dirs))
    if (d, name) in _C: return _C[d, name]
    r = lambda k, g=False: cv2.imread('%s/cf_g2_%s_%s.png' % (d, name, k), cv2.IMREAD_GRAYSCALE if g else cv2.IMREAD_COLOR); c, n = r('color')[..., ::-1], r('normal')[..., ::-1]; lin = LUT[c]; A = np.concatenate([lin, n[..., :2] / 255., r('rough', 1)[..., None] / 255., r('height', 1)[..., None] / 255., r('ao', 1)[..., None] / 255.], -1).astype(np.float32)
    if A.shape[:2] != (2048, 2048): A = cv2.resize(A, (2048, 2048), interpolation=cv2.INTER_LINEAR)          # the look-up counts on 2048
    L, at, k = [], [], 0
    while True:
        B = A.copy(); B[..., :3] = np.where(B[..., :3] <= .0031308, B[..., :3] * 12.92, 1.055 * np.maximum(B[..., :3], 1e-9) ** (1 / 2.4) - .055); L.append((B.reshape(-1, 8) * 255 + .5).astype(np.uint8)); at.append(k); k += len(L[-1])
        if len(A) == 1: break
        A = (A[::2, ::2] + A[1::2, ::2] + A[::2, 1::2] + A[1::2, 1::2]) / 4
    _C[d, name] = (np.concatenate(L), np.array(at), 2048); return _C[d, name]


@njit(cache=True, fastmath=True)
def _tap(D, at, N, u, v, lod, out):
    """one trilinear look-up, added to out[8] (colour linear)"""
    m = len(at) - 1; lod = min(max(lod, 0.0), m - 1e-3); l = int(lod); f = lod - l
    for k in range(2):
        w = f if k else 1 - f; n = max(N >> (l + k), 1); x, y = u * n - .5, v * n - .5; i, j = math.floor(x), math.floor(y); a, b = x - i, y - j; i0, i1, j0, j1 = int(i) % n, int(i + 1) % n, int(j) % n, int(j + 1) % n; s = at[l + k]
        for p, q in ((s + j0 * n + i0, (1 - a) * (1 - b) * w), (s + j0 * n + i1, a * (1 - b) * w), (s + j1 * n + i0, (1 - a) * b * w), (s + j1 * n + i1, a * b * w)):
            for c in range(3): out[c] += LUT[D[p, c]] * q
            for c in range(3, 8): out[c] += D[p, c] / 255. * q


def sat(x): return min(max(x, 0.0), 1.0)
sat = njit(cache=True, inline='always')(sat)


@njit(cache=True, fastmath=True)
def _weight(p, h, under, soft, infl):
    p = sat(1.1 * p - .05); d = (h - .5) + 2 * p - 1 - infl * under; s = max(soft, 1e-4); a = s * .25; b = .02 + a; w = sat(.5 + d / (2 * s)); hi = sat((sat(p + d * .1 + .2) - (.98 - a)) / b); w = w + (1 - w) * hi; lo = sat((b - sat(p + d * .05 - .05)) / b); return sat(w * (1 - lo))


@njit(parallel=True, cache=True, fastmath=True)
def _layers(pix, P, V, UV, G, Tu, Tv, NG, PA, TI, D1, a1, D2, a2, D3, a3, par, ang, OUT):
    """shades the pixels of one material -> albedo, normal, rough, ao. par: scale, cos, sin of each layer, soft b c, infl b c, macro on"""
    for q in prange(len(pix)):
        d = V[q]; t = math.sqrt(P[q, 0] ** 2 + P[q, 1] ** 2 + P[q, 2] ** 2); n = NG[q]; cs = max(abs(d[0] * n[0] + d[1] * n[1] + d[2] * n[2]), .02); foot = t * ang; e = d - n * (d[0] * n[0] + d[1] * n[1] + d[2] * n[2]); el = math.sqrt(e[0] ** 2 + e[1] ** 2 + e[2] ** 2) + 1e-9; e = e / el
        du = (G[q, 0, 0] * e[0] + G[q, 0, 1] * e[1] + G[q, 0, 2] * e[2]) * foot / cs; dv = (G[q, 1, 0] * e[0] + G[q, 1, 1] * e[1] + G[q, 1, 2] * e[2]) * foot / cs; gu = math.sqrt(G[q, 0, 0] ** 2 + G[q, 0, 1] ** 2 + G[q, 0, 2] ** 2); gv = math.sqrt(G[q, 1, 0] ** 2 + G[q, 1, 1] ** 2 + G[q, 1, 2] ** 2); k = min(10, max(1, int(1 / cs + .5))); mn = max(max(gu, gv) * foot, math.sqrt(du * du + dv * dv) / k * .9); S = np.zeros((3, 8))
        for i in range(3):
            sc, c, s = par[i * 3], par[i * 3 + 1], par[i * 3 + 2]; D, at = (D1, a1) if i == 0 else (D2, a2) if i == 1 else (D3, a3); lod = math.log2(max(mn * sc * 2048, 1e-6))
            for j in range(k):
                f = (j + .5) / k - .5; u, v = (UV[q, 0] + du * f) * sc, (UV[q, 1] + dv * f) * sc; _tap(D, at, 2048, u * c - v * s, u * s + v * c, lod, S[i])
            S[i] /= k; x, y = S[i, 3] * 2 - 1, S[i, 4] * 2 - 1; mu, mv = x * c - y * s, -x * s - y * c; S[i, 3], S[i, 4] = mu, -mv
        w2 = _weight(PA[q, 0], S[1, 6], S[0, 6] - .5, par[9], par[11]); A = S[0] + (S[1] - S[0]) * w2; w3 = _weight(PA[q, 1], S[2, 6], A[6] - .5, par[10], par[12]); A = A + (S[2] - A) * w3
        w = PA[q, 2] * .85 * (1 - .8 * w3); w = sat(w * (1.35 - .7 * A[6]) if w > 0 else 0.0); pud = sat((w - .45 - .5 * A[6]) / .15) * .6; ro = A[5] + (.10 - A[5]) * w; ro = ro + (.05 - ro) * pud; x, y = A[3] * (1 - pud), A[4] * (1 - pud); z = math.sqrt(max(1 - x * x - y * y, .05)); m = Tu[q] * x + Tv[q] * y + n * z; m = m / math.sqrt(m[0] ** 2 + m[1] ** 2 + m[2] ** 2)
        dark = 1 - .45 * w
        for c in range(3): OUT[q, c] = min(A[c] * TI[q, c] * dark, 1.0)
        OUT[q, 3], OUT[q, 4], OUT[q, 5], OUT[q, 6], OUT[q, 7], OUT[q, 8] = m[0], m[1], m[2], ro, A[7], w3


@njit(parallel=True, cache=True, fastmath=True)
def _raster(T, W, H, Z, I, B):
    """T [n, 3, 3] screen x*w, y*w, w, all in front of the eye"""
    bands = 16
    for b in prange(bands):
        y0, y1 = b * H // bands, (b + 1) * H // bands
        for k in range(len(T)):
            wa, wb, wc = T[k, 0, 2], T[k, 1, 2], T[k, 2, 2]; ax, ay, bx, by, cx, cy = T[k, 0, 0] / wa, T[k, 0, 1] / wa, T[k, 1, 0] / wb, T[k, 1, 1] / wb, T[k, 2, 0] / wc, T[k, 2, 1] / wc; ar = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
            if abs(ar) < 1e-9: continue
            for y in range(max(y0, int(min(ay, by, cy))), min(y1 - 1, int(max(ay, by, cy)) + 1) + 1):
                for x in range(max(0, int(min(ax, bx, cx))), min(W - 1, int(max(ax, bx, cx)) + 1) + 1):
                    X, Y = x + .5, y + .5; e0 = ((bx - X) * (cy - Y) - (by - Y) * (cx - X)) / ar; e1 = ((cx - X) * (ay - Y) - (cy - Y) * (ax - X)) / ar; e2 = 1 - e0 - e1
                    if e0 < 0 or e1 < 0 or e2 < 0: continue
                    d = 1 / (e0 / wa + e1 / wb + e2 / wc)
                    if d < Z[y, x]: Z[y, x] = d; I[y, x] = k; B[y, x, 0] = e0 / wa * d; B[y, x, 1] = e1 / wb * d


def _near(T, A, z=2.0):
    """triangles cut at the near plane. T clip corners [n, 3, 3], A anything that goes with each corner [n, 3, k]"""
    m = (T[..., 2] >= z).sum(1); out, att, idx = [T[m == 3]], [A[m == 3]], [np.nonzero(m == 3)[0]]
    for i in np.nonzero((m > 0) & (m < 3))[0]:
        p = []
        for a in range(3):
            b = (a + 1) % 3; u, v = np.concatenate([T[i, a], A[i, a]]), np.concatenate([T[i, b], A[i, b]])
            if u[2] >= z: p.append(u)
            if (u[2] >= z) != (v[2] >= z): f = (z - u[2]) / (v[2] - u[2]); p.append(u + (v - u) * f)
        for j in range(1, len(p) - 1): q = np.array([p[0], p[j], p[j + 1]]); out.append(q[None, :, :3]); att.append(q[None, :, 3:]); idx.append([i])
    return np.concatenate(out), np.concatenate(att), np.concatenate(idx)


class Scene:
    def __init__(s, tex=()): s.dirs = [*([tex] if isinstance(tex, str) else tex), TEX]; s.M, s.V, s.R = [], [], []; s.mats = []

    def mat(s, m):
        if m not in s.mats: s.mats.append(m)
        return s.mats.index(m)

    def mesh(s, v, f, mat, uv=None, paint=None, tint=None, smooth=None):
        """v [n, 3]; f lists of corners (counter-clockwise from outside); mat a material key, a layer name or a colour '#rrggbb'; uv, paint (x, y, z), tint one row for each vertex or for each face corner (in the order of f); smooth = normals [n, 3]"""
        v = np.asarray(v, float); tri, cor, k = [], [], 0
        for q in f:
            for j in range(1, len(q) - 1): tri.append((q[0], q[j], q[j + 1])); cor.append((k, k + j, k + j + 1))
            k += len(q)
        tri, cor = np.array(tri), np.array(cor)
        def at(a, n, d):
            if a is None: return np.broadcast_to(np.array(d, float), (len(tri), 3, n))
            a = np.asarray(a, float); a = np.broadcast_to(a, (len(v), n)) if a.ndim == 1 else a[:, :n]
            if len(a) not in (len(v), k): raise ValueError('uv, paint, tint: %d rows for %d vertices and %d corners' % (len(a), len(v), k))
            return a[tri] if len(a) == len(v) else a[cor]
        fn = np.cross(v[tri[:, 1]] - v[tri[:, 0]], v[tri[:, 2]] - v[tri[:, 0]]); nn = np.asarray(smooth, float)[tri] if smooth is not None else np.repeat(fn[:, None], 3, 1); nn = nn / (np.linalg.norm(nn, axis=-1, keepdims=True) + 1e-12)
        s.V.append(np.concatenate([v[tri], at(uv, 2, (0, 0)), at(paint, 3, (0, 0, 0)), at(tint, 3, (TB.GREY,) * 3 if mat[0] != '#' else (1, 1, 1)), nn], -1)); s.M.append(np.full(len(tri), s.mat(mat))); return s

    def plane(s, mat, box=(-3000, -3000, 3000, 3000), z=0.0, step=32.0, paint=None, tint=None, unit=None, yaw=0.0):
        """a level ground, corners every `step` units as the map has them (32 to 64); paint(x, y) -> (n, 3), z a number or z(x, y)"""
        x, y = np.meshgrid(np.arange(box[0], box[2] + .1, step), np.arange(box[1], box[3] + .1, step)); h, w = x.shape; x, y = x.ravel(), y.ravel(); i = np.arange(h * w).reshape(h, w); f = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
        return s.mesh(np.stack([x, y, z(x, y) if callable(z) else np.full(len(x), z)], 1), f, mat, worlduv(x, y, unit or (TB.unit(mat) if mat in TB.MAT else TB.LAYER[mat][1]), yaw), None if paint is None else paint(x, y), tint)

    def box(s, at, size, yaw=0.0, colour='#9a958a'):
        """a plain house, wall or crate: at = middle of its foot"""
        c, n = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); v = [(at[0] + c * a * size[0] / 2 - n * b * size[1] / 2, at[1] + n * a * size[0] / 2 + c * b * size[1] / 2, at[2] + h * size[2]) for h in (0, 1) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        return s.mesh(v, [[0, 1, 5, 4], [1, 2, 6, 5], [2, 3, 7, 6], [3, 0, 4, 7], [4, 5, 6, 7]], colour)

    def man(s, x, y, z=0.0, colour='#5c5f45'):
        """a man of 72 u for the size"""
        for cx, cy, cz, a, b, c, col in ((0, 6, 17, 5, 5, 19, '#34352e'), (0, -6, 17, 5, 5, 19, '#34352e'), (0, 0, 46, 8, 12, 15, colour), (0, 14, 44, 4, 4, 14, colour), (0, -14, 44, 4, 4, 14, colour), (0, 0, 66, 5.5, 5.5, 6.5, '#8a6f5c')):
            t, p = np.meshgrid(np.linspace(0, 2 * np.pi, 17), np.linspace(-np.pi / 2, np.pi / 2, 9)); n = np.stack([np.cos(p) * np.cos(t), np.cos(p) * np.sin(t), np.sin(p)], -1).reshape(-1, 3); i = np.arange(9 * 17).reshape(9, 17); s.mesh(n * (a, b, c) + (x + cx, y + cy, z + cz), np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4), col, smooth=n / np.array((a, b, c)))
        return s

    def shot(s, file, eye, yaw, pitch, fov=90.0, size=(1280, 720), ss=2, exposure=1.0, text=None, up=None):
        """eye = place of the eye (setpos + 64 when standing); yaw, pitch as setang; fov across at 4:3 as in CS2 (90)"""
        W, H = size[0] * ss, size[1] * ss; A = np.concatenate(s.V); mid = np.concatenate(s.M); a, b = math.radians(yaw), math.radians(-pitch); F = np.array((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b))); R = np.array((math.sin(a), -math.cos(a), 0)); U = np.cross(R, F)
        f = (size[1] * 4 / 3 / 2) / math.tan(math.radians(fov / 2)) * ss; eye = np.asarray(eye, float); p = A[..., :3] - eye; cx, cy, cw = p @ R, p @ U, p @ F; T = np.stack([cx * f + cw * W / 2, -cy * f + cw * H / 2, cw], -1); T, B_, idx = _near(T, A); mid = mid[idx]
        v = B_[..., :3]; e1, e2 = v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]; n = np.cross(e1, e2); L = np.linalg.norm(n, axis=1, keepdims=True); ok = L[:, 0] > 1e-9; T, B_, mid, v, e1, e2, n = [q[ok] for q in (T, B_, mid, v, e1, e2, n)]; n = n / L[ok]
        g11, g12, g22 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1); de = np.maximum(g11 * g22 - g12 ** 2, 1e-9)[:, None]; b1, b2 = (e1 * g22[:, None] - e2 * g12[:, None]) / de, (e2 * g11[:, None] - e1 * g12[:, None]) / de; duv = B_[:, 1:, 3:5] - B_[:, :1, 3:5]; G = duv[:, 0, :, None] * b1[:, None] + duv[:, 1, :, None] * b2[:, None]
        Z = np.full((H, W), 1e9, np.float32); I = np.full((H, W), -1, np.int32); B = np.zeros((H, W, 2), np.float32); _raster(T.astype(np.float64), W, H, Z, I, B)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); D = (F[None, None] * f + R[None, None] * (xx[..., None] + .5 - W / 2) - U[None, None] * (yy[..., None] + .5 - H / 2)).astype(np.float32); D /= np.linalg.norm(D, axis=-1, keepdims=True)
        up_ = np.clip(D[..., 2], 0, 1)[..., None]; img = SKY * 1.55 * (1 - .28 * up_ ** .6); fog = SKY * 1.45
        for m in range(len(s.mats)):
            pix = np.nonzero((I >= 0).ravel() & (mid[np.maximum(I, 0)] == m).ravel())[0]
            for part in np.array_split(pix, max(1, len(pix) // 900000)) if len(pix) else ():
                k = I.ravel()[part]; w1, w2 = B.reshape(-1, 2)[part].T; w = np.stack([w1, w2, 1 - w1 - w2], 1).astype(np.float64); q = (B_[k] * w[..., None]).sum(1); d = D.reshape(-1, 3)[part].astype(np.float64); nv = q[:, 11:14]; nv /= np.linalg.norm(nv, axis=1, keepdims=True);
                name = s.mats[m]
                if name[0] == '#': alb = np.broadcast_to(LUT[[int(name[i:i + 2], 16) for i in (1, 3, 5)]], (len(part), 3)); O = np.concatenate([alb, nv, np.full((len(part), 1), .8), np.ones((len(part), 1)), np.zeros((len(part), 1))], 1)
                else:
                    g = G[k]; tu = g[:, 0] - nv * (g[:, 0] * nv).sum(1, keepdims=True); tu /= np.linalg.norm(tu, axis=1, keepdims=True) + 1e-12; tv = -(g[:, 1] - nv * (g[:, 1] * nv).sum(1, keepdims=True)); tv /= np.linalg.norm(tv, axis=1, keepdims=True) + 1e-12
                    if name in TB.MAT: L3, uu, tr, (s2, s3), (i2, i3) = TB.MAT[name]['L'], TB.unit(name), [TB.turn(name, i) for i in range(3)], TB.soft(name), TB.infl(name)
                    else: L3, uu, tr, (s2, s3), (i2, i3) = (name,) * 3, TB.LAYER[name][1], (0, 0, 0), (.2, .1), (1, 2)
                    T_ = [load(x, s.dirs) for x in L3]; par = np.array([w_ for x, r in zip(L3, tr) for w_ in (uu / TB.LAYER[x][1], math.cos(math.radians(r)), math.sin(math.radians(r)))] + [s2, s3, i2, i3], float); O = np.zeros((len(part), 9)); pa = q[:, 5:8].copy()
                    if name not in TB.MAT: pa[:, :2] = 0
                    _layers(part, q[:, :3] - eye, d, q[:, 3:5], g, tu, tv, nv, pa, q[:, 8:11], T_[0][0], T_[0][1], T_[1][0], T_[1][1], T_[2][0], T_[2][1], par, 1 / f, O); mc = macro(s.dirs, q[:, 3:5] * uu); O[:, :3] *= mc
                N = O[:, 3:6]; alb, ro, ao = O[:, :3], O[:, 6:7], O[:, 7:8]; nz = N[:, 2:3]; amb = SKY * 1.25 * (.55 + .45 * nz) * ao + SKY * .28 * (.5 - .5 * nz) * ao; nl = np.clip(N @ SUND, 0, 1)[:, None]; col = alb * (amb + SUN * nl * 1.3 * np.clip(ao * 1.4, 0, 1))
                nvw = np.clip(-(N * d).sum(1), .02, 1)[:, None]; r = d + 2 * nvw * N; Fr = .04 + (np.maximum(1 - ro, .04) - .04) * (1 - nvw) ** 5; env = SKY * (1.0 + .55 * np.clip(1 - np.abs(r[:, 2:3]), 0, 1)) * np.where(r[:, 2:3] > 0, 1, .4); col = col + env * Fr * ao * np.clip(1.15 - ro, 0, 1) ** 1.3 * 1.6
                h = SUND - d; h /= np.linalg.norm(h, axis=1, keepdims=True); al = np.maximum(ro, .06) ** 2; nh = np.clip((N * h).sum(1), 0, 1)[:, None]; col = col + SUN * nl * np.minimum(al ** 2 / (math.pi * (nh ** 2 * (al ** 2 - 1) + 1) ** 2), 12) * .04 / np.maximum(nvw * 2, .3)
                t = np.linalg.norm(q[:, :3] - eye, axis=1)[:, None]; fg = 1 - np.exp(-np.maximum(t - 300, 0) / 14000); img.reshape(-1, 3)[part] = (col * (1 - fg) + fog * fg).astype(np.float32)
        img = np.asarray(img, np.float32); img = cv2.resize(img, size, interpolation=cv2.INTER_AREA) if ss > 1 else img; x = img * 1.08 * exposure; x = np.where(x < .55, x, .55 + .45 * (1 - np.exp(-(x - .55) / .45))); x = np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055); o = (np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)[..., ::-1].copy()
        if text: cv2.rectangle(o, (0, size[1] - 26), (size[0], size[1]), (24, 24, 24), -1); cv2.putText(o, text, (8, size[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, .5, (235, 235, 235), 1, cv2.LINE_AA)
        if file: os.makedirs(os.path.dirname(os.path.abspath(file)), exist_ok=True); cv2.imwrite(file, o, [cv2.IMWRITE_JPEG_QUALITY, 88])
        return o


def worlduv(x, y, unit=TB.UNIT, yaw=0.0):
    """texture places of free ground, as ground_look.uv: the world's axes, or turned by yaw; v counts down"""
    a = math.radians(yaw); c, s = math.cos(a), math.sin(a); x, y = np.asarray(x, float), np.asarray(y, float); return np.stack([(x * c + y * s) / unit, (x * s - y * c) / unit], -1)


_MAC = {}
def macro(dirs, xy):
    """the macro picture (mode 0: twice the picture times the colour), turned 23 degrees, 4,096 u"""
    d = next((q for q in dirs if os.path.exists(q + '/cf_g2_macro.png')), None)
    if d is None: return 1.0
    if d not in _MAC: _MAC[d] = cv2.imread(d + '/cf_g2_macro.png')[..., ::-1].astype(np.float32) / 127.5
    a = math.radians(23); u, v = (xy[:, 0] * math.cos(a) - xy[:, 1] * math.sin(a)) / 4096, (xy[:, 0] * math.sin(a) + xy[:, 1] * math.cos(a)) / 4096; M = _MAC[d]; n = len(M); w = 16384; m = -len(u) % w; g = lambda a: np.pad((a % 1) * n - .5, (0, m)).astype(np.float32).reshape(-1, w)      # rows of 16,384: remap takes no longer ones
    return cv2.remap(M, g(u), g(v), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).reshape(-1, 3)[:len(u)]


def soft_noise(seed, L, n=256, box=8192.0):
    """smooth noise of about L units, -1..1, as a function of x, y (repeats after 8,192 u)"""
    from scipy import ndimage as ndi
    a = ndi.gaussian_filter(np.random.default_rng(seed).standard_normal((n, n)), max(L / (box / n) / 2.5, .6), mode='wrap'); a /= a.std() * 2; return lambda x, y: ndi.map_coordinates(a, [np.asarray(y, float) / box * n, np.asarray(x, float) / box * n], order=1, mode='grid-wrap').clip(-1, 1)


# ---------------------------------------------------------------- the board of one material
def board(name, tex=(), out=PICS, tag=''):
    n1, n2, n3 = soft_noise(1, 380), soft_noise(2, 700), soft_noise(3, 300); P = lambda b, y, z: (lambda x, q: np.stack([np.clip(b + .55 * n1(x, q), 0, 1), np.clip(y + (.34 * n2(x, q) + .12 * n3(x, q)) * (y > 0), 0, 1), np.clip(z * (.7 + .8 * n3(x, q)), 0, 1)], -1)); v = []
    for t, pa, eye, yaw, pit, fov in (('eye height 64 u, layer B in patches', P(.45, 0, 0), (0, 0, 64), 31, 14, 90), ('at the feet', P(.45, 0, 0), (0, 0, 64), 31, 58, 70), ('wet (paint z .7)', P(.45, 0, .7), (0, 0, 64), 31, 14, 90), ('snow, paint y about .5', P(.35, .5, .15), (0, 0, 64), 31, 18, 90), ('from a roof, 330 u', P(.45, 0, 0), (0, 0, 330), 31, 34, 90), ('from the air, 1600 u: 2,000 u of ground', P(.45, 0, 0), (0, 0, 1600), 0, 89.9, 64)):
        S = Scene(tex); S.plane(name, paint=pa, step=48); S.man(150, 60); S.man(420, 330, colour='#8a7a5e'); v.append(S.shot(None, eye, yaw, pit, fov, (960, 540), text='%s%s: %s' % (name, tag, t)))
    f = '%s/board_%s%s.jpg' % (out, name, tag); os.makedirs(out, exist_ok=True); cv2.imwrite(f, np.concatenate([np.concatenate(v[:2], 1), np.concatenate(v[2:4], 1), np.concatenate(v[4:], 1)]), [cv2.IMWRITE_JPEG_QUALITY, 86]); print(f, flush=True); return f


# ---------------------------------------------------------------- the repeat
def repeat(name, tex=()):
    """does a picture show itself again within 512 u? Two numbers for each layer: 'inside' = highest likeness (-1..1) of the picture with itself moved by 24 u or more but not a whole period, after everything finer than 5 u is smoothed away and rows and arcs
    (what every place shares with every other) are taken out; over .35 means that a group of stones or a stain was used twice. 'spots' = spread in Lab L of what is larger than 24 u: over 1.2 the eye finds the period of 512 u from a roof. Period under 512 u: fails"""
    from scipy import ndimage as ndi
    out = []
    for n in (TB.MAT[name]['L'] if name in TB.MAT else (name,)):
        D, at, _ = load(n, [*([tex] if isinstance(tex, str) else tex), TEX]); u = TB.LAYER[n][1]; a = D[at[2]:at[3]].reshape(512, 512, 8).astype(float); s = 512 / u; lum = LUT[a[..., :3].astype(int)] @ np.array([.2126, .7152, .0722]); Lb = 116 * np.cbrt(np.maximum(lum, 1e-4)) - 16; g = ndi.gaussian_filter(Lb, 5 * s, mode='wrap'); g -= ndi.gaussian_filter(Lb, 90 * s, mode='wrap'); F = np.fft.fft2(g); P = np.abs(F) ** 2; top = np.quantile(P, .9995); P = np.minimum(P, top); c = np.fft.ifft2(P).real; c /= c[0, 0]
        i, j = np.mgrid[0:512, 0:512]; r = np.hypot(np.minimum(i, 512 - i), np.minimum(j, 512 - j)) / s; far = float(c[r > 24].max()); spots = float(ndi.gaussian_filter(Lb, 24 * s / 2, mode='wrap').std()); out.append((n, u, round(far, 2), round(spots, 2), u >= 512 and far < .35 and spots < 1.2))
    return out


if __name__ == '__main__':
    a = sys.argv[1:]; opt = {k: a[a.index(k) + 1] for k in ('--tex', '--out', '--tag') if k in a}; names = [q for i, q in enumerate(a[1:], 1) if q[:2] != '--' and a[i - 1][:2] != '--']; tex = [t + '/' + VM.REL if os.path.isdir(t + '/' + VM.REL) else t for t in opt.get('--tex', '').split(',') if t]
    if a and a[0] == 'board': [board(n, tex, opt.get('--out', PICS), opt.get('--tag', '')) for n in names]
    elif a and a[0] == 'repeat':
        ok = True
        for n in names or list(TB.LAYER):
            for q in repeat(n, tex): print('%-12s %4d u  inside %5.2f  spots %5.2f  %s' % (*q[:4], 'ok' if q[4] else 'SHOWS')); ok &= q[4]
        sys.exit(0 if ok else 1)
    else: print(__doc__)
