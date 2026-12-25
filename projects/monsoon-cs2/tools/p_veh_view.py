"""Review renderer for the vehicle models: back faces culled as CS2 does, mip-mapped textures, normal maps, sun with a shadow map,
sky light and reflection, translucent glass. Needs numba (pip install numba); nothing that builds a prop imports it.

usage: p_veh_view.py <prop> [--shots a,b,...] [--cam "name:ex,ey,ez:tx,ty,tz:fov"]... [--size 1024] [--lod 0] [--old] [--w 900 --h 560]
                      [--cols 2] [--out file.jpg] [--wire] [--rotors] [--info] [--night]
Known shots per prop are in SHOTS (--shots list prints them). The bake is cached in $VEH_CACHE (default: the temp folder) by the
sources' hash, so only the first call after a code change bakes. Coordinates are the prop's own (units = inches, +x nose, +z up)."""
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


def render(meshes, eye, target, W=960, H=600, fov=45, sun=(-.35, .55, .75), ss=2, gz=0.0, up=(0, 0, 1), near=1.0, bg=True):
    """meshes [(mesh, uv, baked)], baked['alpha_blend'] = translucent"""
    W, H = W * ss, H * ss; eye = np.asarray(eye, float); f = np.asarray(target, float) - eye; f /= np.linalg.norm(f); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f); Rm = np.stack([r, u, -f]); fpx = .5 * W / np.tan(np.radians(fov) / 2)
    ms = list(meshes)
    lo = np.min([m.V.min(0) for m, *_ in ms], 0); hi = np.max([m.V.max(0) for m, *_ in ms], 0)
    if gz is not None: ms.append(ground((lo + hi) / 2, max(4000, 3 * np.linalg.norm(hi - lo)), gz))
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


# ---------------------------------------------------------------- props
def prepare(spec, size=1024, ids=None, lod=0, _c={}):
    """bake a build_prop spec at `size` for viewing: a list of (mesh, uv, baked) per LOD"""
    import build_prop
    lods = spec['lods']; m0 = lods[0]; groups = {k: dict(v) for k, v in (spec.get('atlases') or {'main': dict(size=spec.get('size', 1024))}).items()}; sh = dict(spec['shaders'])
    if any(c['mat'] == 'decal' for c in m0.charts): groups['decal'] = dict(size=256, alpha=1, metal=False, fill=.92); sh['decal'] = build_prop.decal_shader(spec['decal_imgs'])
    at = [c.get('atlas', 'main') for c in m0.charts]; res = [[] for _ in lods]
    for key, g in groups.items():
        I = [i for i, a in enumerate(at) if a == key]
        if not I: continue
        sz = min(size, g.get('size', 2048)); sub = build_prop.submesh(m0, I); bk = bake.bake(sub, sh, size=sz, res=spec.get('res'), ground=spec.get('ground'), fill=g.get('fill', .8), normal_strength=spec.get('normal_strength', 1.), verbose=False)
        if g.get('translucent'): bk['alpha_blend'] = bk['metal']; bk['metal'] = np.zeros_like(bk['metal'])
        elif g.get('alpha') is not None: bk['alpha_blend'] = (bk['metal'] > .5).astype(np.float32); bk['metal'] = np.zeros_like(bk['metal'])
        print('  atlas %s %d px: %d charts, %.2f px/u, %.0f %% filled' % (key, sz, len(I), bk['density'], 100 * bk['mask'].mean()), flush=True)
        d, rects = bake.pack([m0.charts[i] for i in I], sz, g.get('fill', .8))
        for l, m in enumerate(lods):
            if len(m.charts) != len(m0.charts): continue        # (the old LOD1s do not share LOD0's chart list)
            s = build_prop.submesh(m, I)
            if len(s.F): res[l].append((s, bake.atlas_uv(s, rects, sz), bk))
    return res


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
    import mv_geo; f = mv_geo.font(mv_geo.SANS, max(13, W // 52))
    for k, (t, a) in enumerate(tiles):
        r, c = divmod(k, cols); im.paste(Image.fromarray(a).resize((W, H)), (c * W, r * H)); d.rectangle([c * W, r * H, c * W + d.textlength(t, font=f) + 12, r * H + W // 40 + 6], fill=(0, 0, 0)); d.text((c * W + 6, r * H + 3), t, fill=(240, 240, 235), font=f)
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True); im.save(path, quality=88)


SHOTS = {
    'hip': dict(q=((520, 430, 190), (-40, 0, 95), 50), side=((-130, 1100, 110), (-130, 0, 95), 46), front=((640, 60, 120), (250, 0, 95), 40), back=((-520, -330, 150), (-60, 0, 90), 50), eye=((217, 22, 114), (330, 22, 100), 90), eyeL=((217, 22, 114), (250, 90, 92), 90),
                eyeR=((217, 22, 114), (265, -60, 90), 90), eyeB=((217, 22, 114), (100, 0, 100), 90), eyeD=((217, 22, 114), (262, 22, 82), 90), gunner=((128, 40, 96), (131, 120, 84), 90), rider=((40, 22, 110), (140, 10, 90), 90), riderb=((40, -22, 110), (-140, 20, 80), 90), door=((190, 190, 80), (120, 30, 85), 60),
                cowl=((210, 150, 215), (0, 0, 150), 50), tail=((-420, 190, 190), (-530, 0, 150), 50), under=((120, 200, 14), (-20, 0, 60), 60), nose=((420, 110, 130), (260, 0, 85), 45), gear=((40, 190, 60), (-40, 60, 40), 50), right=((330, -420, 120), (0, 0, 90), 50), top=((60, 20, 620), (-60, 0, 100), 60), walk=((230, 120, 64), (150, 20, 80), 75)),
    'c123_fuselage': dict(q=((560, -430, 250), (0, 0, 50), 48), rearq=((-560, 420, 170), (-60, 0, 55), 48), rin=((-300, 10, 76), (100, -8, 60), 80), infront=((230, 20, 76), (-200, 0, 60), 85), mid=((-20, -10, 76), (140, -70, 40), 80), door=((-195, 190, 75), (-195, 0, 60), 70), tear=((400, -150, 120), (300, -20, 80), 60), stub=((60, 250, 210), (86, 90, 140), 50), side=((0, -700, 120), (0, 0, 60), 55), win=((-40, -20, 76), (-60, -70, 74), 60)),
    'c123_wing': dict(q=((-430, -330, 170), (-120, -10, 20), 50), root=((-400, 60, 60), (-290, 0, 10), 50), top=((100, -260, 210), (40, 0, 20), 60), tip=((380, 150, 90), (200, 0, 30), 55)),
    'm113_hulk': dict(q=((210, -190, 120), (-5, 0, 36), 50), rear=((-280, 150, 110), (-20, 10, 36), 50), inside=((-150, 0, 62), (20, 0, 38), 62), left=((60, 230, 60), (-20, 60, 30), 62), top=((-70, -120, 190), (10, -5, 70), 50), gear=((70, -140, 34), (20, -50, 26), 60)),
    'truck_wreck': dict(q=((230, 210, 130), (0, 0, 50), 48), rear=((-280, -180, 150), (-20, 0, 50), 48), cab=((120, 120, 125), (35, 0, 68), 55), front=((230, -60, 80), (80, 0, 50), 50), side=((0, -290, 70), (0, 0, 55), 52), wheel=((150, 110, 40), (92, 40, 20), 55)),
    'pbr_wreck': dict(q=((330, 250, 170), (0, 0, 40), 48), port=((0, 380, 90), (0, 0, 40), 60), stern=((-330, -190, 150), (-60, 0, 40), 50), well=((-60, 30, 98), (40, -10, 50), 80), tub=((210, -90, 130), (118, 0, 70), 50), bow=((330, -60, 60), (140, 0, 40), 50)),
    'wreck_huey': dict(q=((420, 330, 170), (0, 0, 70), 48), side=((-90, 720, 90), (-90, 0, 75), 50), cabin=((90, 170, 90), (-20, 0, 80), 60), nose=((360, -110, 100), (170, 0, 70), 50), tail=((-330, 190, 150), (-440, 0, 110), 50), back=((-420, -330, 180), (0, 0, 70), 48)),
    'rotor': dict(hub=((75, -60, 38), (4, 0, -2), 50), blade=((360, -150, 60), (250, 0, -5), 50), disc=((500, 300, 330), (0, 0, 0), 50), under=((70, 60, -40), (0, 0, 0), 55)),
    'tailrotor': dict(q=((45, -110, 40), (0, 0, 0), 55), hub=((20, 28, 14), (4, 0, 0), 50), flat=((30, 150, 10), (0, 0, 0), 60))}
SHOTS['heli_hip'] = SHOTS['heli_hip_gun'] = SHOTS['hip']; SHOTS['wreck_hip'] = dict(q=((470, 400, 200), (-30, 0, 70), 50), side=((-130, 950, 100), (-130, 0, 75), 50), cabin=((90, 200, 90), (30, 0, 75), 65), inside=((-90, 10, 95), (120, 0, 75), 85), nose=((480, -120, 110), (240, 0, 80), 50), tail=((-400, 230, 160), (-520, 0, 110), 50), back=((-480, -400, 200), (-40, 0, 75), 50), right=((250, -380, 120), (20, 0, 75), 55))
SHOTS['c123_engine'] = dict(q=((190, 190, 120), (25, 25, 45), 50), back=((-170, -120, 100), (20, 25, 40), 50), front=((210, 40, 60), (30, 30, 45), 50), close=((90, 100, 70), (30, 35, 45), 55), top=((60, -60, 240), (25, 30, 40), 45))
for _k in ('hip', 'huey'): SHOTS['rotor_' + _k] = SHOTS['rotor']; SHOTS['tailrotor_' + _k] = SHOTS['tailrotor']


def get_spec(name, old=False):
    import p_veh_lib
    p_veh_lib.OLD = old; import p_heli, p_wreck
    s = {**p_heli.specs(), **p_wreck.specs()}[name]; return s() if callable(s) else s


def cached(name, size=1024, old=False):
    """-> per LOD [(mesh, uv, baked)], from the cache when no source changed"""
    import hashlib, glob, pickle, tempfile
    here = os.path.dirname(os.path.abspath(__file__)); h = hashlib.md5()
    mod = {'heli_hip': 'hip', 'heli_hip_gun': 'hip', 'c123_fuselage': 'c123', 'c123_wing': 'c123', 'm113_hulk': 'land', 'truck_wreck': 'land', 'pbr_wreck': 'boat', 'wreck_huey': 'huey', 'wreck_hip': 'hipwreck', 'c123_engine': 'engine'}.get(name, 'rotor')
    use = ['p_veh_%s.py' % mod, 'p_veh_lib.py', 'p_veh_mat.py'] + (['p_veh_c123.py'] if mod in ('land', 'boat', 'huey', 'hipwreck', 'engine') else []) + (['p_veh_hip.py', 'p_veh_huey.py'] if name == 'wreck_hip' else []) if not old else ['p_heli.py', 'p_wreck.py']
    for f in use + ['bake.py', 'shaders.py', 'mv_shaders.py', 'geo.py', 'mv_geo.py']: h.update(open(os.path.join(here, f), 'rb').read())
    d = os.environ.get('VEH_CACHE', os.path.join(tempfile.gettempdir(), 'veh_cache')); os.makedirs(d, exist_ok=True); stem = '%s_%s_%d_' % (name, 'old' if old else 'new', size); p = os.path.join(d, stem + h.hexdigest()[:12] + '.pkl')
    if os.path.exists(p): return pickle.load(open(p, 'rb'))
    s = get_spec(name, old); r = prepare(s, size); out = dict(lods=r, tris=[len(m.F) for m in s['lods']], bounds=[b.tolist() for b in s['lods'][0].bounds()])
    for q in glob.glob(os.path.join(d, stem + '*.pkl')): os.remove(q)
    pickle.dump(out, open(p + '.%d' % os.getpid(), 'wb')); os.replace(p + '.%d' % os.getpid(), p); return out


def with_rotors(ms, size=1024, lod=0, old=False):
    """the flying Mi-8: body parts of cached() plus its rotors on the hubs of mv_models.py"""
    import copy
    for n, t, R in (('rotor_hip', (-30., 0., 173.84), geo.rot('z', 20)), ('tailrotor_hip', (-541.2, 16., 160.72), geo.rot('x', -90) @ geo.rot('z', 35))):
        l = cached(n, size, old)['lods']
        for m, *q in l[min(lod, len(l) - 1)]: m = copy.deepcopy(m); m.V = m.V @ np.asarray(R).T + t; m.N = m.N @ np.asarray(R).T; ms = ms + [(m, *q)]
    return ms


def main(a):
    def opt(k, d=None): return a[a.index(k) + 1] if k in a else d
    name = a[0]; old = '--old' in a; sh = SHOTS.get(name, {}); views = []
    if opt('--shots') == 'list': print(name, list(sh)); return
    for k in (opt('--shots') or '').split(','):
        if k: views.append((k,) + tuple(sh[k]))
    for i, x in enumerate(a):
        if x == '--cam': n, e, t, f = a[i + 1].split(':'); views.append((n, [float(q) for q in e.split(',')], [float(q) for q in t.split(',')], float(f)))
    r = cached(name, int(opt('--size', 1024)), old); print(name, 'old' if old else 'new', 'tris', r['tris'], 'bounds', np.round(r['bounds'], 1).tolist())
    if '--info' in a or not views: return
    ms = r['lods'][int(opt('--lod', 0))]; W, H = int(opt('--w', 900)), int(opt('--h', 560)); kw = dict(gz=None if 'rotor' in name else 0.0)
    if '--rotors' in a: ms = with_rotors(ms, int(opt('--size', 1024)), int(opt('--lod', 0)), old)
    if '--night' in a: kw['sun'] = (.6, .3, .25)
    if '--wire' in a: t = [(v[0], wire(m, v[1], v[2], W, H, v[3])) for v in views for m in [_joined(ms)]]
    else: t = shots(ms, views, W=W, H=H, **kw)
    out = opt('--out', name + '.jpg'); sheet(t, out, int(opt('--cols', 2))); print('wrote', out)


def _joined(ms): m = geo.Mesh(); [m.add(q) for q, *_ in ms]; return m


if __name__ == '__main__': main(sys.argv[1:])
