"""Pictures of the briefing room (tools/room_plan.py on top of a map) drawn on the processor: the room's own lamps without shadows, probe-like bounce, colour / normal / roughness / occlusion maps. AI-generated (Claude) for skink52.
usage: python tools/room_view.py <map.vmap or room.json> <out dir> [--now] [--addon folder ..] [--shots name,name | --eye x,y,z,yaw,pitch,fov,name ..] [--size 1600x900] [--board picture.png]
  the map gives what stands in the room beside the plan (props of vis groups tw_room and tw_kit); it is read once and kept as <out dir>/room.json. --now: the map already holds the plan (a finished map): draw its props, take only the timber from the plan
  heights are over the floor (z -2900). --addon: folders that are looked in before out/addon (new models that are not staged yet).
A preview, not CS2: light, bounce and exposure are fitted to two CS2 pictures of 23 Dec 2026."""
import argparse, json, math, os, re, sys, time
import numpy as np
from numba import njit, prange
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.environ.setdefault('TW_CPU', '1')
TEX = 1024; Z = -2900.0; EXPO = np.array([4.4, 3.44, 2.22])
SHOTS = {'spawn_rear': (-120, -420, 64, 90, -2, 90), 'spawn_left': (-600, -260, 64, 62, 2, 90), 'spawn_front': (40, 160, 64, 60, 0, 90), 'look_back': (200, 230, 64, -115, 0, 90), 'front': (-230, 180, 64, 28, 4, 90), 'side_gb': (-590, -140, 64, 168, 4, 90), 'side_de': (590, -140, 64, 12, 4, 90),
         'corner': (590, -420, 64, 150, 3, 90), 'brief1': (-600, -480, 240, 40, 8, 106.26), 'brief2': (600, 480, 240, -140, 8, 106.26), 'select': (40, 130, 62.6, 90, 0, 106)}


@njit(cache=True, parallel=True)
def raster(S, W, H, fid, zb, bc, NB):
    n = S.shape[0]
    for b in prange(NB):
        y0b = H * b // NB; y1b = H * (b + 1) // NB
        for f in range(n):
            y0 = min(S[f, 0, 1], S[f, 1, 1], S[f, 2, 1]); y1 = max(S[f, 0, 1], S[f, 1, 1], S[f, 2, 1])
            if y1 < y0b or y0 > y1b: continue
            ax, ay, aw = S[f, 0]; bx, by, bw = S[f, 1]; cx, cy, cw = S[f, 2]; den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
            if abs(den) < 1e-9: continue
            xa = max(int(min(ax, bx, cx)), 0); xb = min(int(max(ax, bx, cx)) + 1, W - 1); ya = max(int(y0), y0b); yb = min(int(y1) + 1, y1b - 1)
            for y in range(ya, yb + 1):
                for x in range(xa, xb + 1):
                    X, Y = x + .5, y + .5; l0 = ((by - cy) * (X - cx) + (cx - bx) * (Y - cy)) / den; l1 = ((cy - ay) * (X - cx) + (ax - cx) * (Y - cy)) / den; l2 = 1 - l0 - l1
                    if l0 < 0 or l1 < 0 or l2 < 0: continue
                    w = l0 * aw + l1 * bw + l2 * cw
                    if w > zb[y, x]: zb[y, x] = w; fid[y, x] = f; bc[y, x, 0] = l0 * aw / w; bc[y, x, 1] = l1 * bw / w; bc[y, x, 2] = l2 * cw / w


def clip_near(P, A, near=2.0):
    """cut triangles at the near plane; P (n,3,3) with depth in [...,2], A (n,3,k) what goes with the corners"""
    d = P[..., 2]; inn = d > near; c = inn.sum(1); keep = c == 3; oP, oA, src = [P[keep]], [A[keep]], [np.where(keep)[0]]
    for i in np.where((c > 0) & (c < 3))[0]:
        p, a = [], []
        for j in range(3):
            k = (j + 1) % 3
            if inn[i, j]: p.append(P[i, j]); a.append(A[i, j])
            if inn[i, j] != inn[i, k]: t = (near - d[i, j]) / (d[i, k] - d[i, j]); p.append(P[i, j] + t * (P[i, k] - P[i, j])); a.append(A[i, j] + t * (A[i, k] - A[i, j]))
        for q in range(1, len(p) - 1): oP.append(np.array([[p[0], p[q], p[q + 1]]])); oA.append(np.array([[a[0], a[q], a[q + 1]]])); src.append([i])
    return np.concatenate(oP), np.concatenate(oA), np.concatenate(src).astype(int)


class View:
    def __init__(s, roots): s.roots = roots; s.P, s.A, s.M = [], [], []; s.mats = []; s.key = {}; s.models = {}; s.tx = {}
    def find(s, rel): return next((p for p in (os.path.join(r, *rel.split('/')) for r in s.roots) if os.path.isfile(p)), None)
    def tex(s, rel, mode='RGB'):
        if rel not in s.tx:
            f = rel if os.path.isfile(rel) else s.find(rel); im = Image.open(f).convert(mode) if f else None
            if im and max(im.size) > 1024: im.thumbnail((1024, 1024))     # (2048 took 16 GB for the whole room)
            if im is None: s.tx[rel] = None
            else:
                pyr = [np.asarray(im, np.uint8)]
                while min(pyr[-1].shape[:2]) > 8: a = pyr[-1]; h, w = a.shape[0] // 2 * 2, a.shape[1] // 2 * 2; a = a[:h, :w].astype(np.uint16); pyr.append(((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4).astype(np.uint8))
                s.tx[rel] = pyr
        return s.tx[rel]
    def mat(s, v, unlit=False, amb=.05):
        k = (v, unlit, amb)
        if k in s.key: return s.key[k]
        r = dict(c=None, n=None, r=None, a=None, m=None, col=(.45, .40, .33), rv=.8, mv=0., tint=(1, 1, 1), unlit=unlit, amb=amb, name=v); f = s.find(v[:-5] + '_room.vmat') or s.find(v)
        if f:
            t = open(f, encoding='utf-8', errors='replace').read()
            def g(*ks):
                for q in ks:
                    m = re.search(r'"?\b%s"?\s+"([^"]+)"' % q, t)
                    if m: return m[1]
            for k_, ks in (('c', ('TextureColor', 'TextureColor1', 'TextureColorA')), ('n', ('TextureNormal', 'TextureNormal1')), ('r', ('TextureRoughness', 'TextureRoughness1')), ('a', ('TextureAmbientOcclusion', 'TextureAmbientOcclusion1')), ('m', ('TextureMetalness', 'TextureMetalness1'))):
                x = g(*ks)
                if x and not x.startswith('['): r[k_] = s.tex(x)
                elif x:
                    y = [float(q) for q in x.strip('[]').split()]
                    if k_ == 'c': r['col'] = y[:3]
                    elif k_ == 'r': r['rv'] = y[0]
                    elif k_ == 'm': r['mv'] = y[0]
            x = g('g_vColorTint')
            if x: r['tint'] = [float(q) for q in x.strip('[]').split()][:3]
        s.mats.append(r); s.key[k] = len(s.mats) - 1; return s.key[k]
    def add(s, P, N, UV, mat, tint=(1, 1, 1), cull=False):
        P = np.asarray(P, float).reshape(-1, 3, 3); n = len(P); A = np.concatenate([np.asarray(N, float).reshape(-1, 3, 3), np.asarray(UV, float).reshape(-1, 3, 2), np.broadcast_to(np.asarray(tint, float), (n, 3, 3)), np.full((n, 3, 1), float(cull))], 2); s.P.append(P.astype(np.float32)); s.A.append(A.astype(np.float32)); s.M.append(np.full(n, mat, np.int32))
    def model(s, mdl, skin=None):
        if mdl not in s.models:
            f = s.find(mdl); out = []
            if f:
                t = open(f, encoding='utf-8', errors='replace').read(); k = t.find('"DefaultMaterialGroup"'); rm = dict((a.split('/')[-1].replace('.vmat', ''), b) for a, b in re.findall(r'from\s*=\s*"([^"]+)"\s*to\s*=\s*"([^"]+)"', t[k:t.find('use_global', k)]))
                fs = [x for x in re.findall(r'filename\s*=\s*"([^"]+\.smd)"', t) if 'hull' not in x and 'phys' not in x][:1]; q = s.find(fs[0]) if fs else None
                if q:
                    G = {}; L_ = open(q, errors='replace').read().split('\n'); i = L_.index('triangles') + 1
                    while i < len(L_) and L_[i].strip() != 'end':
                        g = G.setdefault(L_[i].strip().replace('.vmat', '').split('/')[-1], [])
                        for j in (1, 2, 3): x = L_[i + j].split(); g.append((-float(x[2]), float(x[1]), float(x[3]), -float(x[5]), float(x[4]), float(x[6]), float(x[7]), 1 - float(x[8])))
                        i += 4
                    for m, a in G.items(): a = np.array(a, float); out.append((a[:, :3], a[:, 3:6], a[:, 6:8], rm.get(m) or m))
            s.models[mdl] = out
            if not out: print('not drawn:', mdl)
        return s.models[mdl]
    def prop(s, model, o, a, sc=(1, 1, 1), tint=(1, 1, 1)):
        import look_lib as L
        R = L.rot(a)
        for P, N, UV, v in s.model(model): s.add((P * sc) @ R.T + np.asarray(o, float), N @ R.T, UV, s.mat(v), tint)
    def shot(s, eye, yaw, pitch, fov, W=1600, H=900, lamps=(), ss=2):
        P = np.concatenate(s.P); A = np.concatenate(s.A); M = np.concatenate(s.M); W2, H2 = W * ss, H * ss; e = np.array(eye, float); y, p = math.radians(yaw), math.radians(pitch); f = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), -math.sin(p)]); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f)
        d = P - e; C = np.stack([d @ r, d @ u, d @ f], -1); C, A, src = clip_near(C, np.concatenate([A, P], 2)); M = M[src]; k = W2 / 2 / math.tan(math.radians(fov) / 2); S = np.stack([W2 / 2 + k * C[..., 0] / C[..., 2], H2 / 2 - k * C[..., 1] / C[..., 2], 1 / C[..., 2]], -1)
        ar = (S[:, 1, 0] - S[:, 0, 0]) * (S[:, 2, 1] - S[:, 0, 1]) - (S[:, 2, 0] - S[:, 0, 0]) * (S[:, 1, 1] - S[:, 0, 1]); on = (S[..., 0].max(1) > 0) & (S[..., 0].min(1) < W2) & (S[..., 1].max(1) > 0) & (S[..., 1].min(1) < H2) & ~((A[:, 0, 8] > .5) & (ar > 0)); S, A, M, ar = S[on], A[on], M[on], ar[on]
        del C, P, d; fid_ = np.full((H2, W2), -1, np.int32); zb_ = np.zeros((H2, W2), np.float32); bc_ = np.zeros((H2, W2, 3), np.float32); raster(S.astype(np.float32), W2, H2, fid_, zb_, bc_, 24); out = np.zeros((H, W, 3), np.uint8); st_ = 40 * ss
        for y0_ in range(0, H2, st_):
            fid, zb, bc = fid_[y0_:y0_ + st_], zb_[y0_:y0_ + st_], bc_[y0_:y0_ + st_]; img = np.zeros((*fid.shape, 3), np.float32)
            if (fid >= 0).any(): s.shade(fid, zb, bc, S, A, M, e, lamps, img)
            out[y0_ // ss:y0_ // ss + len(img) // ss] = np.clip(img, 0, 1).reshape(len(img) // ss, ss, W, ss, 3).mean((1, 3)) * 255 + .5
        return Image.fromarray(out)
    def shade(s, fid, zb, bc, S, A, M, e, lamps, img):
        hit = fid >= 0; F = fid[hit]; B = bc[hit][..., None]; X = (A[F][:, :, 9:12] * B).sum(1); N = (A[F][:, :, :3] * B).sum(1); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; UV = (A[F][:, :, 3:5] * B).sum(1)
        TI = A[F][:, 0, 5:8]; Vv = e - X; Vv /= np.linalg.norm(Vv, axis=1, keepdims=True); fl = (N * Vv).sum(1) < -.15; N[fl] = -N[fl]
        a, b, c = A[F, 0], A[F, 1], A[F, 2]; e1, e2 = b[:, 9:12] - a[:, 9:12], c[:, 9:12] - a[:, 9:12]; d1, d2 = b[:, 3:5] - a[:, 3:5], c[:, 3:5] - a[:, 3:5]; det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; det = np.where(np.abs(det) < 1e-12, 1e-12, det)[:, None]; T = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det; Bt = -(e2 * d1[:, :1] - e1 * d2[:, :1]) / det
        for q in (T, Bt): q -= N * (q * N).sum(1)[:, None]; q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-9
        # texels per pixel, for the right step of the picture's pyramid
        st = S[F]; pa = np.abs((st[:, 1, 0] - st[:, 0, 0]) * (st[:, 2, 1] - st[:, 0, 1]) - (st[:, 2, 0] - st[:, 0, 0]) * (st[:, 1, 1] - st[:, 0, 1])) + 1e-9; ta = np.abs(det[:, 0]); w0 = 1 / st[:, :, 2]; zz = 1 / zb[hit]; per = ta / pa * (zz ** 3 / w0.prod(1)); mi = M[F]; col = np.zeros((len(F), 3), np.float32)
        for i in np.unique(mi):
            m = s.mats[i]; q = np.where(mi == i)[0]; uv = UV[q]
            def smp(t):
                size = t[0].shape[0] * t[0].shape[1]; lv = np.clip(np.floor(.5 * np.log2(np.maximum(per[q] * size, 1e-9)) + .35), 0, len(t) - 1).astype(int); o = np.zeros((len(q), 3), np.float32)
                for l in np.unique(lv):
                    j = lv == l; a_ = t[l]; h, w = a_.shape[:2]; x, y_ = uv[j, 0] * w - .5, uv[j, 1] * h - .5; x0, y0 = np.floor(x).astype(int), np.floor(y_).astype(int); fx, fy = (x - x0)[:, None], (y_ - y0)[:, None]
                    o[j] = a_[y0 % h, x0 % w] * (1 - fx) * (1 - fy) + a_[y0 % h, (x0 + 1) % w] * fx * (1 - fy) + a_[(y0 + 1) % h, x0 % w] * (1 - fx) * fy + a_[(y0 + 1) % h, (x0 + 1) % w] * fx * fy
                return o / 255
            al = smp(m['c']) if m['c'] else np.tile(np.asarray(m['col'], np.float32), (len(q), 1)); al = np.clip(al, 0, 1) ** 2.2 * np.asarray(m['tint']) * TI[q]
            if m['unlit']: col[q] = al * .55 / EXPO; continue
            n = N[q]; ro = np.clip(smp(m['r'])[:, 0] if m['r'] else m['rv'], .12, 1) * np.ones(len(q)); me = (smp(m['m'])[:, 0] if m['m'] else m['mv']) * np.ones(len(q)); ao = (smp(m['a'])[:, 0] if m['a'] else 1.) * np.ones(len(q))
            if m['n']: x = smp(m['n']) * 2 - 1; n = T[q] * x[:, :1] + Bt[q] * x[:, 1:2] + n * np.maximum(x[:, 2:], .05); n /= np.linalg.norm(n, axis=1, keepdims=True)
            V = Vv[q]; nv = np.clip((n * V).sum(1), .05, 1); F0 = .04 * (1 - me[:, None]) + al * me[:, None]; D = al * (1 - me[:, None]); L0 = np.zeros((len(q), 3))
            for (lx, ly, lz), rg, lm, lc in lamps:
                v = np.array([lx, ly, lz]) - X[q]; dist = np.linalg.norm(v, axis=1); v /= dist[:, None]; w = np.clip(1 - (dist / rg) ** 4, 0, 1); I = lm / 9000. * w * w / dist ** 2 * 10000.; nl = np.clip((n * v).sum(1), 0, 1); h = v + V; h /= np.linalg.norm(h, axis=1, keepdims=True); nh = np.clip((n * h).sum(1), 0, 1); a2 = ro ** 4; t = nh * nh * (a2 - 1) + 1
                L0 += (D * nl[:, None] + F0 * (np.minimum(a2 / (t * t), 30) * nl / (4 * np.maximum(nl * .5 + .5, .2) * np.maximum(nv, .3)) * .32)[:, None]) * I[:, None] * np.asarray(lc)
            up = .72 + .28 * n[:, 2]; L0 += (D + F0 * .9) * (m['amb'] * up * ao)[:, None] * np.array([1., .86, .68]); col[q] = L0
        img[hit] = (col * EXPO / (col * EXPO * .6 + .7)) ** (1 / 2.2)


def read_room(src, out):
    if src.endswith('.json'): return json.load(open(src))
    import patch_seams as PS, look_lib as L
    m = PS.V.Map(src); R = []; vg = lambda e: (m.g(e, b'customVisGroup', b'') or b'').decode()
    for p in L.prop_rows(m):
        if abs(p['o'][0]) < 900 and abs(p['o'][1]) < 700 and -3000 < p['o'][2] < -2400: R.append(dict(model=p['model'], o=[float(v) for v in p['o']], a=[float(v) for v in p['a']], s=[float(v) for v in p['s']], vg=p['vg'], rc=m.P(p['e'], 'rendercolor', '') or ''))
    json.dump(R, open(os.path.join(out, 'room.json'), 'w')); return R


def scene(room, roots, now=False, board=None):
    import look_lib as L, room_plan as R, look_room as RM, patch_look as PK, check_room as CR
    L.ROOTS[:] = roots + [q for q in L.ROOTS if q not in roots]; v = View(L.ROOTS); tint = lambda t: [(int(x) / 255) ** 2.2 for x in t.split()[:3]] if t else (1, 1, 1); dk = v.mat(RM.DARK, amb=.03)
    def quads(P, U, mat, cull=True): P, U = np.array(P, float), np.array(U, float); n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9); I = [0, 1, 2, 0, 2, 3]; v.add(P[:, I], np.repeat(n, 6, 0), U[:, I], mat, cull=cull)
    x, y, h, s = 768, 576, 352, 128.
    for c, f in (([(-x, -y, 0), (x, -y, 0), (x, y, 0), (-x, y, 0)], lambda p: (p[0] / 160, p[1] / 160)), ([(-x, -y, h), (-x, y, h), (x, y, h), (x, -y, h)], lambda p: (p[1] / s, p[0] / s)), ([(-x, -y, 0), (-x, -y, h), (x, -y, h), (x, -y, 0)], lambda p: (p[0] / s, p[2] / s)), ([(-x, y, 0), (x, y, 0), (x, y, h), (-x, y, h)], lambda p: (p[0] / s, p[2] / s)),
                 ([(-x, -y, 0), (-x, y, 0), (-x, y, h), (-x, -y, h)], lambda p: (p[1] / s, p[2] / s)), ([(x, -y, 0), (x, -y, h), (x, y, h), (x, y, 0)], lambda p: (p[1] / s, p[2] / s))):
        P = np.array(c, float); n = np.cross(P[1] - P[0], P[2] - P[0]); P = P[::-1] if n @ (P.mean(0) - [0, 0, 176]) > 0 else P; quads([P + [0, 0, Z]], [[f(p) for p in P]], dk)
    P, F, U = PK.frame_quads(RM.boxes() + RM.boxes3()); quads(np.array(P)[np.array(F)], np.array(U)[np.array(F)] * 2, dk)
    plan = {(mo, round(o[0]), round(o[1])) for mo, o, _ in R.props()}
    for e in room:
        o = list(e['o']); k = (round(o[0]), round(o[1]), round(o[2] - Z))
        if not now and e['model'].endswith('tl_lantern.vmdl') and k in R.LANTERNS: t = R.LANTERNS[k]; o = [*t[:2], t[2] + Z]
        q = None if now else CR.swap(dict(e, o=o)); e, o = (q, q['o']) if q else (e, o)
        if e: v.prop(e['model'], o, e['a'], e['s'], tint(e.get('rc') or L.tint(e['model'], [o[0], o[1], 0])))
    B = R.build()
    for mat, f in B.f.items():
        P, U, F, N = R.weld(f); I = np.array(F)[:, [0, 1, 2, 0, 2, 3]]; mi = v.mat(mat, mat == R.BOARD, .03)
        if mat == R.BOARD and board: v.mats[mi].update(c=v.tex(board))
        v.add((np.array(P) + [0, 0, Z])[I].reshape(-1, 3), np.asarray(N)[I].reshape(-1, 3), np.array(U)[I].reshape(-1, 2), mi, cull=True)
    if not now:
        for mo, o, yaw in R.props(): v.prop(mo, np.array(o) + [0, 0, Z], [0, yaw, 0] if np.isscalar(yaw) else yaw, tint=tint(L.tint(mo, [o[0], o[1], 0])))
    W = (1, 214 / 255, 160 / 255); C = lambda k: [int(q) / 255 for q in k['color'].split()]
    v.lamps = [((x, 250, 312), 1100, 9000, W) for x in (-400, 400)] + [(b, 1100, 9000, W) for b in R.LAMPS_FROM_TO.values()] + [((*q, 112), float(R.SIDE_LAMP['range']), float(R.SIDE_LAMP['brightness_lumens']), C(R.SIDE_LAMP)) for q in R.SIDE_LAMPS] + [((*q, 236), float(R.LOFT_LAMP['range']), float(R.LOFT_LAMP['brightness_lumens']), C(R.LOFT_LAMP)) for q in R.LOFT_LAMPS]
    v.lamps = [((a[0], a[1], a[2] + Z), r, l, c) for a, r, l, c in v.lamps]; return v


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('out'); ap.add_argument('--now', action='store_true'); ap.add_argument('--addon', nargs='*', default=[]); ap.add_argument('--shots'); ap.add_argument('--eye', nargs='*', default=[]); ap.add_argument('--size', default='1600x900'); ap.add_argument('--board'); ap.add_argument('--ss', type=int, default=2); a = ap.parse_args()
    t = time.time(); os.makedirs(a.out, exist_ok=True); room = read_room(a.map, a.out); v = scene(room, [os.path.abspath(p) for p in a.addon], a.now, a.board); W, H = map(int, a.size.split('x')); print('%d triangles, %.0f s' % (sum(map(len, v.P)), time.time() - t), flush=True)
    S = [(n, *SHOTS[n]) for n in (a.shots.split(',') if a.shots else [] if a.eye else SHOTS)] + [(q.split(',')[6], *map(float, q.split(',')[:6])) for q in a.eye]
    for n, x, y, z, yaw, pi, fov in S: v.shot((x, y, z + Z), yaw, pi, fov, W, H, v.lamps, a.ss).save(os.path.join(a.out, n + '.jpg'), quality=88); print(n, '%.0f s' % (time.time() - t), flush=True)


if __name__ == '__main__': main()
