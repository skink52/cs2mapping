"""Review renderer (needs numba; build.py and check.py do not): back faces culled, mip-mapped textures, normal maps, sun with a shadow map,
sky light, translucency. From this project's mg_monsoon tools/p_veh_view.py."""
import os, sys, math
import numpy as np
from numba import njit, prange
from PIL import Image, ImageDraw
import geo, bake


@njit(cache=True, fastmath=True, nogil=True)
def _raster(px, py, pz, F, cull, H, W, zb, fid, bar):
    for f in range(len(F)):
        a, b, c = F[f]; za, zb_, zc = pz[a], pz[b], pz[c]
        if za < 1 or zb_ < 1 or zc < 1: continue
        xa, ya, xb, yb, xc, yc = px[a], py[a], px[b], py[b], px[c], py[c]
        ar = (xb - xa) * (yc - ya) - (xc - xa) * (yb - ya)
        if (cull and ar >= 0) or abs(ar) < 1e-12: continue
        x0 = max(int(min(xa, xb, xc) - .5), 0); x1 = min(int(max(xa, xb, xc) + .5), W - 1); y0 = max(int(min(ya, yb, yc) - .5), 0); y1 = min(int(max(ya, yb, yc) + .5), H - 1)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                X, Y = x + .5, y + .5
                l1 = ((X - xa) * (yc - ya) - (xc - xa) * (Y - ya)) / ar; l2 = ((xb - xa) * (Y - ya) - (X - xa) * (yb - ya)) / ar; l0 = 1 - l1 - l2
                if l0 < -1e-6 or l1 < -1e-6 or l2 < -1e-6: continue
                iz = l0 / za + l1 / zb_ + l2 / zc; z = 1 / iz
                if z < zb[y, x]:
                    zb[y, x] = z; fid[y, x] = f; bar[y, x, 0] = l0 / za * z; bar[y, x, 1] = l1 / zb_ * z; bar[y, x, 2] = l2 / zc * z


@njit(cache=True, fastmath=True, nogil=True)
def _shadow(sx, sy, sz, F, n, zb):
    for f in range(len(F)):
        a, b, c = F[f]; xa, ya, xb, yb, xc, yc = sx[a], sy[a], sx[b], sy[b], sx[c], sy[c]
        ar = (xb - xa) * (yc - ya) - (xc - xa) * (yb - ya)
        if abs(ar) < 1e-9: continue
        for y in range(max(int(min(ya, yb, yc)), 0), min(int(max(ya, yb, yc)) + 1, n - 1) + 1):
            for x in range(max(int(min(xa, xb, xc)), 0), min(int(max(xa, xb, xc)) + 1, n - 1) + 1):
                X, Y = x + .5, y + .5
                l1 = ((X - xa) * (yc - ya) - (xc - xa) * (Y - ya)) / ar; l2 = ((xb - xa) * (Y - ya) - (X - xa) * (yb - ya)) / ar; l0 = 1 - l1 - l2
                if l0 < 0 or l1 < 0 or l2 < 0: continue
                z = l0 * sz[a] + l1 * sz[b] + l2 * sz[c]
                if z > zb[y, x]: zb[y, x] = z


@njit(cache=True, fastmath=True)
def _tex(tex, off, dim, m, u, v):
    s = dim[m]; o = off[m]; x = (u % 1.0) * s - .5; y = (v % 1.0) * s - .5; x0 = int(np.floor(x)); y0 = int(np.floor(y)); fx = x - x0; fy = y - y0
    r = np.zeros(tex.shape[1], np.float64)
    for dy in range(2):
        for dx in range(2):
            w = (fx if dx else 1 - fx) * (fy if dy else 1 - fy); i = o + ((y0 + dy) % s) * s + (x0 + dx) % s
            for k in range(tex.shape[1]): r[k] += w * tex[i, k]
    return r


@njit(cache=True, fastmath=True, nogil=True)
def _shade(fid, bar, zb, V, N, UV, F, tex, off, dim, nm, eye, L, Rs, sc, so, shn, shz, fpx, img, alpha_out):
    H, W = fid.shape
    for y in prange(H):
        for x in range(W):
            f = fid[y, x]
            if f < 0: continue
            a, b, c = F[f]; w = bar[y, x]
            P = V[a] * w[0] + V[b] * w[1] + V[c] * w[2]; n = N[a] * w[0] + N[b] * w[1] + N[c] * w[2]; n /= np.sqrt((n * n).sum()) + 1e-12
            uv = UV[a] * w[0] + UV[b] * w[1] + UV[c] * w[2]
            e1, e2 = V[b] - V[a], V[c] - V[a]; d1, d2 = UV[b] - UV[a], UV[c] - UV[a]; r = d1[0] * d2[1] - d2[0] * d1[1]
            if abs(r) < 1e-14: r = 1e-14
            T = (e1 * d2[1] - e2 * d1[1]) / r; B = -(e2 * d1[0] - e1 * d2[0]) / r
            gn = np.cross(e1, e2); A = np.sqrt((gn * gn).sum()); gn = gn / (A + 1e-12)
            Vw = eye - P; dist = np.sqrt((Vw * Vw).sum()); Vw /= dist
            texpu = np.sqrt(abs(r) / (A + 1e-12)) * dim[0]; mip = np.log2(max(texpu * dist / fpx / max(abs((Vw * gn).sum()), .25) ** .5, 1e-6)) ; m = int(min(max(mip, 0), nm - 1))
            t = _tex(tex, off, dim, m, uv[0], uv[1])
            T -= n * (T * n).sum(); T /= np.sqrt((T * T).sum()) + 1e-12; B -= n * (B * n).sum(); B /= np.sqrt((B * B).sum()) + 1e-12
            nn = T * t[3] + B * t[4] + n * t[5]; nn /= np.sqrt((nn * nn).sum()) + 1e-12
            nl = max((nn * L).sum(), 0.); 
            if (n * L).sum() <= 0: nl *= max(0., 1 + 4 * (n * L).sum())
            sh = 1.0
            if nl > 0:
                q = Rs @ (P + gn * 1.4); sx = q[0] * sc + so[0]; sy = q[1] * sc + so[1]; k = 0; s = 0.
                for dy in range(-1, 2):
                    for dx in range(-1, 2):
                        ix, iy = int(sx + dx), int(sy + dy)
                        if 0 <= ix < shn and 0 <= iy < shn: s += 1. if shz[iy, ix] <= q[2] + 1.6 else 0.; k += 1
                if k: sh = s / k
            ro = min(max(t[6], .06), 1.); me = t[7]; ao = t[8]
            hv = L + Vw; hv /= np.sqrt((hv * hv).sum()); nh = max((nn * hv).sum(), 0.); nv = max((nn * Vw).sum(), 1e-3); vh = max((Vw * hv).sum(), 0.)
            al = ro * ro; D = al * al / (np.pi * (nh * nh * (al * al - 1) + 1) ** 2 + 1e-7); g = .25 / ((nl * (1 - al / 2) + al / 2) * (nv * (1 - al / 2) + al / 2) + 1e-6)
            R = 2 * (nn * Vw).sum() * nn - Vw; up = R[2]
            fr = (1 - vh) ** 5; fe = (1 - nv) ** 5 * (1 - ro) ** 1.5
            hz = 1 / (1 + math.exp(-up / (.06 + .5 * ro))); upn = .5 + .5 * nn[2]
            for k in range(3):
                base = t[k] ** 2.2; F0 = .04 * (1 - me) + base * me
                sky = (.62, .72, .86)[k]; gnd = (.20, .19, .15)[k]; sun = (3.3, 3.05, 2.65)[k]
                env = gnd + (sky - gnd) * hz; amb = (gnd + (sky - gnd) * upn) * .95
                col = base * (1 - me) * (sun * nl * sh / 3.14159 * 1.25 + amb * ao) + (F0 + (1 - F0) * fr) * D * g * nl * sh * sun + (F0 + (1 - F0) * fe) * env * ao * (1 - .55 * ro)
                img[y, x, k] = col
            alpha_out[y, x] = min(1., t[9] + .75 * fe)


def _pack_tex(bk):
    c = np.asarray(bk['color'], np.float32); s = c.shape[0]
    al = bk.get('alpha_blend'); al = np.ones((s, s), np.float32) if al is None else al
    t = np.concatenate([c, bk['normal'], np.stack([bk['rough'], bk['metal'], bk['ao'], al], -1)], -1).astype(np.float32); lv = [t]
    while lv[-1].shape[0] > 4:
        q = lv[-1]; lv.append((q[::2, ::2] + q[1::2, ::2] + q[::2, 1::2] + q[1::2, 1::2]) / 4)
    off = np.cumsum([0] + [q.shape[0] ** 2 for q in lv[:-1]]); return np.concatenate([q.reshape(-1, 10) for q in lv]), off.astype(np.int64), np.array([q.shape[0] for q in lv])


def flat(color, rough=.9, metal=0.):
    return dict(color=np.tile(np.array(color, np.float32), (8, 8, 1)), normal=np.tile(np.array([0, 0, 1.], np.float32), (8, 8, 1)), rough=np.full((8, 8), rough, np.float32), metal=np.full((8, 8), metal, np.float32), ao=np.ones((8, 8), np.float32))


def ground(c, r, z):
    k = 48; t = np.sign(np.linspace(-1, 1, k + 1)) * np.abs(np.linspace(-1, 1, k + 1)) ** 2.2 * r; X, Y = np.meshgrid(c[0] + t, c[1] + t, indexing='ij')
    m = geo.surface(np.stack([X, Y, np.full_like(X, z)], -1), 'g'); m.N = np.tile([0, 0, 1.], (len(m.V), 1))
    rng = np.random.RandomState(1); s = 256; from scipy.ndimage import gaussian_filter as g
    n = sum(g(rng.normal(size=(s, s)), q, mode='wrap') * q for q in (1, 3, 9, 27)); n = (n - n.mean()) / n.std(); b = flat((.4, .4, .4)); b = {k: (np.repeat(np.repeat(v, 32, 0), 32, 1)) for k, v in b.items()}
    b['color'] = np.clip(np.array([.36, .35, .25])[None, None] * (1 + .12 * n[..., None]), 0, 1).astype(np.float32); return m, m.V[:, :2] / 500., b


def render(meshes, eye, target, W=960, H=600, fov=45, sun=(-.35, .55, .75), ss=2, gz=0.0, up=(0, 0, 1), near=1.0, bg=True, groundr=None):
    """meshes [(mesh, uv, baked)], baked['alpha_blend'] = translucent"""
    W, H = W * ss, H * ss; eye = np.asarray(eye, float); f = np.asarray(target, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); Rm = np.stack([r, u, -f]); fpx = .5 * W / np.tan(np.radians(fov) / 2)
    ms = list(meshes)
    lo = np.min([m.V.min(0) for m, *_ in ms], 0); hi = np.max([m.V.max(0) for m, *_ in ms], 0)
    if gz is not None: ms.append(ground((lo + hi) / 2, groundr or max(4000, 3 * np.linalg.norm(hi - lo)), gz))
    L = np.asarray(sun, float); L /= np.linalg.norm(L); a = np.cross(L, [0, 0, 1.]); a /= np.linalg.norm(a); Rs = np.stack([a, np.cross(L, a), L]); n = 2048; q = np.concatenate([m.V for m, *_ in meshes]) @ Rs.T; sc = (n - 8) / max(np.ptp(q[:, 0]), np.ptp(q[:, 1])); so = 4 - q[:, :2].min(0) * sc
    shz = np.full((n, n), -1e9)
    for m, uv, bk in meshes:
        if 'alpha_blend' in bk: continue
        p = m.V @ Rs.T; _shadow(p[:, 0] * sc + so[0], p[:, 1] * sc + so[1], p[:, 2], m.F, n, shz)
    ys = (np.arange(H) + .5 - H / 2) / fpx; elev = u[2] * -ys + f[2]; t = np.clip(elev * 2.2, 0, 1)[:, None]; img = np.repeat((np.array([.80, .84, .86]) * (1 - t) + np.array([.42, .56, .76]) * t)[:, None], W, 1).astype(float) * .95
    zb = np.full((H, W), np.inf); 
    if near > 1: pass
    for pas in (0, 1):
        for m, uv, bk in ms:
            tr = 'alpha_blend' in bk
            if tr != bool(pas) or not len(m.F): continue
            cam = (m.V - eye) @ Rm.T; z = -cam[:, 2]; zz = np.maximum(z, 1e-3); fid = np.full((H, W), -1, np.int64); bar = np.zeros((H, W, 3)); z0 = zb.copy() if tr else zb
            mV, mN, mU, F, cam = _clip_near(m, uv, cam, near); z = -cam[:, 2]; zz = np.maximum(z, 1e-3)
            _raster(W / 2 + fpx * cam[:, 0] / zz, H / 2 - fpx * cam[:, 1] / zz, z, F.astype(np.int64), True, H, W, z0, fid, bar)
            tex, off, dim = bk['_mip'] if '_mip' in bk else bk.setdefault('_mip', _pack_tex(bk)); out = np.zeros((H, W, 3)); al = np.ones((H, W))
            _shade(fid, bar, z0, mV, mN, mU, F.astype(np.int64), tex, off, dim, len(dim), eye, L, Rs, sc, so, n, shz, fpx, out, al)
            s = fid >= 0
            if tr: k = al[s][:, None]; img[s] = img[s] * (1 - k) + out[s] * k + 0
            else: img[s] = out[s]
    img = img * .92; img = img * (2.51 * img + .03) / (img * (2.43 * img + .59) + .14); img = np.clip(img, 0, 1) ** (1 / 2.2)
    img = img.reshape(H // ss, ss, W // ss, ss, 3).mean((1, 3)); return (np.clip(img, 0, 1) * 255 + .5).astype(np.uint8)


def shots(meshes, views, W=960, H=600, **kw):
    """views [(label, eye, target, fov)] rendered side by side in threads"""
    from concurrent.futures import ThreadPoolExecutor
    for *_, bk in meshes: bk['_mip'] if '_mip' in bk else bk.setdefault('_mip', _pack_tex(bk))
    with ThreadPoolExecutor(4) as ex: return list(ex.map(lambda v: (v[0], render(meshes, v[1], v[2], W, H, v[3], **kw)), views))


def _clip_near(m, uv, cam, near):
    """triangles through the near plane are cut there"""
    near = max(near, 1.0) + 1e-6; z = -cam[:, 2]; n = (z[m.F] > near).sum(1); V, N, U, C = m.V, m.N, np.asarray(uv, float), cam; F = [m.F[n == 3]]; A = [[], [], [], []]; k0 = len(V); X = []
    for f in m.F[(n > 0) & (n < 3)]:
        p = []
        for i in range(3):
            a, b = f[i], f[(i + 1) % 3]
            if z[a] > near: p.append(a)
            if (z[a] > near) != (z[b] > near):
                t = (near - z[a]) / (z[b] - z[a])
                for L, Q in zip(A, (V, N, U, C)): L.append(Q[a] + t * (Q[b] - Q[a]))
                p.append(k0 + len(A[0]) - 1)
        X += [(p[0], p[i], p[i + 1]) for i in range(1, len(p) - 1)]
    if X: F.append(np.array(X)); V, N, U, C = [np.vstack([Q, np.array(L)]) for Q, L in zip((V, N, U, C), A)]
    return V, N, U, np.concatenate(F), C + [0, 0, -2e-6]


def wire(m, eye, target, W=960, H=600, fov=45):
    """culled wireframe"""
    eye = np.asarray(eye, float); f = np.asarray(target, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); q = (m.V - eye) @ np.stack([r, u, -f]).T; fp = .5 * W / np.tan(np.radians(fov) / 2)
    b = flat((.75, .76, .78)); im = Image.fromarray(render([(m, np.zeros((len(m.V), 2)), b)], eye, target, W, H, fov, ss=1)); d = ImageDraw.Draw(im); z = -q[:, 2]; X = W / 2 + fp * q[:, 0] / z; Y = H / 2 - fp * q[:, 1] / z
    fn = m.face_normals(); vis = np.einsum('ij,ij->i', fn, eye - m.V[m.F[:, 0]]) > 0
    for a, b_, c in m.F[vis]:
        if min(z[a], z[b_], z[c]) > 1: d.line([(X[a], Y[a]), (X[b_], Y[b_]), (X[c], Y[c]), (X[a], Y[a])], fill=(20, 40, 90))
    return np.asarray(im)


def sheet(tiles, path, cols=2, title=None):
    """tiles [(label, image)]"""
    H, W = tiles[0][1].shape[:2]; n = len(tiles); rows = (n + cols - 1) // cols; top = 0; im = Image.new('RGB', (W * cols, (H + 0) * rows + top), (24, 24, 24)); d = ImageDraw.Draw(im)
    from PIL import ImageFont; f = ImageFont.load_default(max(13, W // 52))
    for k, (t, a) in enumerate(tiles):
        r, c = divmod(k, cols); im.paste(Image.fromarray(a).resize((W, H)), (c * W, r * H)); d.rectangle([c * W, r * H, c * W + d.textlength(t, font=f) + 12, r * H + W // 40 + 6], fill=(0, 0, 0)); d.text((c * W + 6, r * H + 3), t, fill=(240, 240, 235), font=f)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True); im.save(path, quality=88)


