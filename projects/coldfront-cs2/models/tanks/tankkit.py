"""Armour kit for the two tanks of mg_coldfront: TankKit = the weapon kit (hardkit.Kit: ext, box, turn, rod, pipe, torus, bolt ...) plus
bevelled armour plates, cast lofts, weld beads, belts and links on a real path, wheels, sprockets, grilles, tools, cables, hatches, vision
blocks, lamps, smoke launchers, jerrycans, tarpaulins, skirts, aerials. KIT.md has the examples.

Rules of the kit (from the weapon kit): a part is a function f(k) that runs once per LOD; every call lists the same charts at every LOD; things
that repeat go in `with k.inst('name'):` and share texels; `with k.mirror():` flips to the right side; `with k.tag('lamps'):` groups triangles
in the budget table; `with k.use(mud=.., wear=.., cast=..)` sets material parameters.
Units, +x forward, +y left, +z up. AI-generated (Claude) for skink52. Rendered with our own renderer only.
"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
CREATE = os.environ.get('CF_CREATE', os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'create')))
for _p in (CREATE, HERE):
    if _p not in sys.path: sys.path.insert(0, _p)
import geo
import hardkit as H
from hardkit import Piece, rect, ring, slot, rounded, smooth_path, _simplify
from noise import fbm as nfbm

U = 43.5                                   # units per metre (MODEL_SPEC)
R = geo.rot
S = (-1, 1)
H.CHART = 300.0                            # hull plates are long: longest chart side (u)
DROP = (0.0, 5.0, 8.0, 34.0, 1.6)          # a piece smaller than this (bounding diagonal, u) is left out of that LOD; 5th: coarser profiles from LOD2


# ---------------------------------------------------------------- belt path
class BeltPath:
    """closed belt round circles [(x, z, r)], r measured to the belt's pin line, given front -> over the top -> rear -> along the ground -> front.
    n links share the length exactly: pitch = L / n. sag: list of drops (u) for the spans that leave circle i (0 = straight)"""
    def __init__(s, circles, n, sag=None, step=12.0):
        C = np.array([c[:3] for c in circles], float); m = len(C); s.circles = C; s.n = n; sag = sag or [0] * m; P = []; N = []; nrm = []
        for i in range(m):
            a, b = C[i], C[(i + 1) % m]; d = b[:2] - a[:2]; D = np.linalg.norm(d); d = d / D; q = np.clip((a[2] - b[2]) / D, -1, 1)
            nrm.append(d * q + np.array([d[1], -d[0]]) * np.sqrt(1 - q * q))
        for i in range(m):
            n0, n1 = nrm[i - 1], nrm[i]; a0, a1 = np.arctan2(n0[1], n0[0]), np.arctan2(n1[1], n1[0]); da = (a1 - a0 + np.pi) % (2 * np.pi) - np.pi
            if m > 2 and da < -0.02: da = 0.0; a0 = a1                                    # a roller the belt does not wrap
            k = max(1, int(np.ceil(np.degrees(da) / step))) if da > 0.02 else 0; c = C[i]
            for t in (np.arange(k + 1) / k if k else [0.5]): a = a0 + da * t; v = np.array([np.cos(a), np.sin(a)]); P.append(c[:2] + v * c[2]); N.append(v)
            if sag[i]:
                p0, p1 = P[-1], C[(i + 1) % m][:2] + nrm[i] * C[(i + 1) % m][2]
                for t in np.arange(1, 6) / 6:
                    P.append(p0 + (p1 - p0) * t - np.array([0, 4 * sag[i] * t * (1 - t)])); g = (p1 - p0) - np.array([0, 4 * sag[i] * (1 - 2 * t)]); g /= np.linalg.norm(g)
                    N.append(np.array([g[1], -g[0]]))
        s.P = np.array(P); s.N = np.array(N); seg = np.linalg.norm(np.roll(s.P, -1, 0) - s.P, axis=1); keep = seg > 1e-4; s.P, s.N = s.P[keep], s.N[keep]
        seg = np.linalg.norm(np.roll(s.P, -1, 0) - s.P, axis=1); s.S = np.r_[0, np.cumsum(seg)]; s.L = float(s.S[-1]); s.pitch = s.L / n

    def at(s, d):
        """point, outward normal, direction of travel (front over the top to the rear) at arc length d"""
        d = d % s.L; Q = np.vstack([s.P, s.P[:1]]); M = np.vstack([s.N, s.N[:1]]); p = np.array([np.interp(d, s.S, Q[:, i]) for i in (0, 1)])
        n = np.array([np.interp(d, s.S, M[:, i]) for i in (0, 1)]); n /= np.linalg.norm(n)
        return p, n, np.array([-n[1], n[0]])


# columns of the one-link belt texture (tankmat.belt_maps paints them): u range of each strip
BELT = dict(outer=(0.005, 0.300), pad=(0.310, 0.605), inner=(0.615, 0.840), horn=(0.850, 0.915), side=(0.925, 0.995))


def belt_mesh(path, w, y, lod=0, out=2.6, base=0.9, inn=1.5, horn=3.6, horn_w=1.3, side=True):
    """the moving belt: smooth strips along the path whose texture is one link repeated, so that all 8 phases and the blur fit the geometry.
    outer face at pin line + base, pad layer (cut out by alpha) at + out, inner face at - inn, guide horns as two cut-out fins, link ends as cut-out
    side walls. y: centre of the belt. Returns a geo.Mesh with .UV (v counts links) and no charts."""
    idx = _simplify(path.P, (0, 0.30, 0.9, 3.0)[lod], True, 6)
    P, N, Sx = path.P[idx], path.N[idx], path.S[idx]; n = len(P); P = np.vstack([P, P[:1]]); N = np.vstack([N, N[:1]]); Sx = np.r_[Sx, path.L + Sx[0]] / path.pitch; Sx -= np.floor(Sx[0])
    V, Nn, UV, F = [], [], [], []; h = w / 2
    def strip(o0, y0, o1, y1, u0, u1, nm=None):
        """quad strip from (offset, y) 0 to 1; it faces (1 - 0) x travel"""
        a = len(np.vstack(V)) if V else 0; q0 = np.column_stack([P[:, 0] + N[:, 0] * o0, np.full(n + 1, y0), P[:, 1] + N[:, 1] * o0])
        q1 = np.column_stack([P[:, 0] + N[:, 0] * o1, np.full(n + 1, y1), P[:, 1] + N[:, 1] * o1])
        V.append(np.vstack([q0, q1])); UV.append(np.vstack([np.column_stack([np.full(n + 1, u), Sx]) for u in (u0, u1)]))
        d3 = np.column_stack([-N[:, 1], np.zeros(n + 1), N[:, 0]]); nn = np.cross(q1 - q0, d3); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        Nn.append(np.vstack([nn, nn])); i = np.arange(n) + a
        F.append(np.vstack([np.column_stack([i, i + n + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + 1])]))
    c = BELT; fl = lod < 2                                        # LOD2+: one outer face at the pads' height
    if fl: strip(base, -h, base, h, *c['outer']); strip(out, -h, out, h, *c['pad'])
    else: strip(out * 0.8, -h, out * 0.8, h, *c['outer'])
    strip(-inn, h, -inn, -h, *c['inner'][::-1])
    if lod < 3:
        for e in S: strip(*((-inn, e * horn_w, -inn - horn, e * horn_w, *c['horn'][::-1]) if e > 0 else (-inn - horn, e * horn_w, -inn, e * horn_w, *c['horn'])))
    if side: strip(out, h, -inn, h, *c['side'][::-1]); strip(-inn, -h, out, -h, *c['side'])
    m = geo.Mesh(); m.V = np.vstack(V) + [0, y, 0]; m.N = np.vstack(Nn); m.UV = np.vstack(UV); m.F = np.vstack(F); m.T = m.UV % 1.0; m.FC = np.zeros(len(m.F), int)
    m.FP = np.zeros(len(m.F), int); m.charts = []; m.parts = [geo.frame()]
    m.ID = np.zeros(len(m.F), int); return m


# ---------------------------------------------------------------- the kit
class _Tag:
    def __init__(s, k, t): s.k, s.t = k, t
    def __enter__(s): s.k._tag.append(s.t); return s.k
    def __exit__(s, *a): s.k._tag.pop()


class _Warp:
    def __init__(s, k, fn): s.k, s.fn = k, fn
    def __enter__(s): s.k._warp.append(s.fn); return s.k
    def __exit__(s, *a): s.k._warp.pop()


RING, TRUNNION, MUZZLE = (5.0, 0.0, 62.0), (48.0, 0.0, 18.0), 232.0          # MODEL_SPEC: ring centre in the hull's frame, trunnion from the ring centre, muzzle ahead of the trunnion
BOX = (300.0, 146.0, 105.0)


class TankKit(H.Kit):
    DROP = DROP

    def __init__(s, lod=0, drop=None): super().__init__(lod, drop or DROP); s._tag = ['body']; s._warp = []; s.tris = {}; s.idtag = {}
    def tag(s, name): return _Tag(s, name)
    def inst(s, key): return H._Inst(s, (s._inst[-1][0] if s._inst else ()) + (key,))          # copies share texels; nested names are a path, so a name only has to be unique inside its block
    def warp(s, fn): return _Warp(s, fn)          # fn(V) -> V in the part's own frame, applied before the normals: dents, sag, droop

    def emit(s, pc, upto=None, share=None):
        n = len(s.F); q = s._inst[-1] if s._inst else None; ids = s._share.get(('i', q[0], q[1]) if q else share) if q or share is not None else None
        assert ids is None or [s.charts[i]['mat'] for i in ids] == [c['mat'] for c in pc.charts], 'inst / share %r is used for two different things' % ((q or [share])[0],)
        super().emit(pc, upto, share)
        if len(s.F) == n: return
        for fn in reversed(s._warp): s.V[-1] = np.asarray(fn(s.V[-1].copy()), float)
        t = s._tag[-1]; s.tris[t] = s.tris.get(t, 0) + len(s.F[-1]); s.idtag[s.nid] = t

    def mesh(s):
        assert s.V, 'nothing is left of this part at LOD%d: give its main body upto=3' % s.lod
        m = super().mesh(); m.tris = dict(s.tris); m.idtag = dict(s.idtag); return m

    # ------------------------------------------------------------ armour
    def armour(s, V, faces, mat='paint', bev=0.7, mats=None, upto=None, share=None, sa=48.0, td=None):
        """welded armour: a polyhedron of plates (vertex lists counter-clockwise from outside) with chamfered edges that carry the light. A face left
        out leaves that side open. mats / td: {face index: material / texel share}. Straight or sloped plates, any count of corners, concave too"""
        V = np.asarray(V, float); L = s.lod; b = bev if L == 0 or (L == 1 and bev >= 0.6) else 0.0; E = {}; c0 = V.mean(0)
        if sum(np.linalg.det(V[[f[0], f[j], f[j + 1]]] - c0) for f in faces for j in range(1, len(f) - 1)) < 0: faces = [list(f)[::-1] for f in faces]          # wound inside out
        for i, f in enumerate(faces):
            for a, c in zip(f, list(f[1:]) + [f[0]]): E[(a, c)] = i
        pc = Piece(); inn = {}; uvf = []; ch = []; nm = []
        for i, f in enumerate(faces):
            p = V[list(f)]; q = np.roll(p, -1, 0); n = np.cross(p, q).sum(0); n /= np.linalg.norm(n); m = len(f); e = q - p; el = np.linalg.norm(e, axis=1)
            e = e / el[:, None]; inw = np.cross(n, e)
            bb = np.array([min(b, 0.3 * el.min()) if (f[(j + 1) % m], f[j]) in E else 0.0 for j in range(m)])
            for j in range(m):               # inset corner: on both offset edge lines
                m0, m1 = inw[j - 1], inw[j]; A = np.array([m0, m1, n]); inn[(i, f[j])] = p[j] + (np.linalg.solve(A, [bb[j - 1], bb[j], 0]) if abs(np.linalg.det(A)) > 0.05 else m1 * bb[j])
            u = np.cross([0, 0, 1.0], n); u = u / np.linalg.norm(u) if np.linalg.norm(u) > 0.05 else np.array([1.0, 0, 0]); v = np.cross(n, u)
            w2 = np.column_stack([p @ u, p @ v]); lo = w2.min(0) - b; ex = w2.max(0) + b - lo
            t = (td or {}).get(i, 1.0); ch.append(pc.chart(ex[0] * t, ex[1] * t, (mats or {}).get(i, mat)))
            uvf.append(lambda x, u=u, v=v, lo=lo, ex=ex: np.clip((np.column_stack([x @ u, x @ v]) - lo) / ex, 0, 1)); nm.append(n)
            I = np.array([inn[(i, a)] for a in f]); tr = geo.ear_clip(np.column_stack([I @ u, I @ v])); pc.put(I, uvf[i](I), tr, ch[i], sa)
        if b:
            for (a, c), i in E.items():
                j = E.get((c, a))
                if j is None or j < i: continue
                Q = np.array([inn[(i, c)], inn[(i, a)], inn[(j, a)], inn[(j, c)]]); pc.put(Q, uvf[i](Q), [(0, 1, 2), (0, 2, 3)], ch[i], sa)
            nxt = {(i, f[j]): f[(j + 1) % len(f)] for i, f in enumerate(faces) for j in range(len(f))}
            for v in range(len(V)):
                fs = [i for i, f in enumerate(faces) if v in f]
                if len(fs) < 3: continue
                r = [fs[0]]
                while len(r) <= len(fs):
                    g = E.get((nxt[(r[-1], v)], v))
                    if g is None or g == r[0]: break
                    r.append(g)
                if g is None or len(r) < 3: continue
                Q = np.array([inn[(i, v)] for i in r[::-1]]); k = r[0]; pc.put(Q, uvf[k](Q), [(0, j, j + 1) for j in range(1, len(Q) - 1)], ch[k], sa)
        s.emit(pc, upto, share)

    def prism(s, lo_, hi_, z0, z1, mat='paint', bev=0.7, open_=(), **kw):
        """armour between two outlines (same corner count, counter-clockwise from above): lo_ at z0, hi_ at z1 (numbers or one per corner). open_: 'bottom', 'top'"""
        n = len(lo_); a, b = [np.column_stack([np.asarray(p, float), np.broadcast_to(np.asarray(z, float), (n,))]) for p, z in ((lo_, z0), (hi_, z1))]
        F = [[i, (i + 1) % n, n + (i + 1) % n, n + i] for i in range(n)]
        if 'top' not in open_: F.append([n + i for i in range(n)])
        if 'bottom' not in open_: F.append(list(range(n))[::-1])
        s.armour(np.vstack([a, b]), F, mat, bev, **kw)

    def loft(s, loops, mat='paint', caps=(0, 1), split=4, sa=70.0, upto=None, share=None, row_lod=True, hole=None):
        """cast armour: a skin through closed loops (r, n, 3), bottom to top, each counter-clockwise from above. n should be a multiple of 12 (LODs keep
        every 2nd, 3rd or 4th point). caps 1 = closed flat. split = how many charts round it. hole = (x, y, r): a round opening in the
        flat, convex top cap (a crew hatch one can look into); put a cupola() or a turned throat on it"""
        Q = np.asarray(loops, float); r, n = Q.shape[:2]; st = (1, 2, 3, 4)[s.lod] if n >= 36 else (1, 1, 2, 3)[s.lod]; pc = Piece()
        per = np.linalg.norm(np.roll(Q, -1, 1) - Q, axis=2); ro = np.linalg.norm(np.diff(Q, axis=0), axis=2).mean(1); hh = np.r_[0, np.cumsum(ro)]; hh = hh / hh[-1]
        rows = list(range(r)) if s.lod == 0 or not row_lod else _simplify(np.column_stack([np.linalg.norm(Q[:, :, :2] - Q[:, :, :2].mean(1, keepdims=True), axis=2).mean(1),
            Q[:, :, 2].mean(1)]), (0, 0.25, 0.9, 2.6)[s.lod], False, 2)
        cols = np.arange(0, n + 1, st); cols = cols if cols[-1] == n else np.r_[cols, n]
        cut = [int(round(n * i / split / 12.0)) * 12 if n >= 24 else int(round(n * i / split)) for i in range(split + 1)]
        for g in range(split):
            a, b = cut[g], cut[g + 1]; w = np.concatenate([[0], np.cumsum(per[:, a:b].mean(0))])
            c = pc.chart(w[-1] * per[:, a:b].sum(1).max() / max(w[-1], 1e-6), ro.sum(), mat); cc = [x for x in cols if a <= x <= b]
            cc = sorted(set([a, b] + cc)); G = Q[np.ix_(rows, [x % n for x in cc])]; m = len(cc); u = w[np.array(cc) - a] / w[-1]
            T = np.array([[ui, hh[k]] for k in rows for ui in u]); i = (np.arange(len(rows) - 1)[:, None] * m + np.arange(m - 1)).ravel()
            pc.put(G.reshape(-1, 3), T, np.vstack([np.column_stack([i, i + 1, i + m + 1]), np.column_stack([i, i + m + 1, i + m])]), c, sa)
        cs = [x for x in sorted(set(cols.tolist() + cut)) if x < n]
        for e, k in ((0, 0), (1, r - 1)):
            p = Q[k][:, :2]; lo = p.min(0); ex = np.ptp(p, axis=0); c = pc.chart(*(ex * (1 if caps[e] else 0.02)), mat)
            if caps[e] and e and hole:
                q = Q[k][cs]; h = np.column_stack([ring(hole[2], s.sides(hole[2], 20)) + np.array(hole[:2], float), np.full(s.sides(hole[2], 20), q[:, 2].mean())])
                pc.put(np.vstack([q, h]), np.clip((np.vstack([q, h])[:, :2] - lo) / ex, 0, 1), holed(q[:, :2], h[:, :2]), c, sa)
            elif caps[e]: q = Q[k][cs]; tr = np.array(geo.ear_clip(q[:, :2])); pc.put(q, (q[:, :2] - lo) / ex, tr if e else tr[:, ::-1], c, sa)
        s.emit(pc, upto, share)

    def weld(s, pts, r=0.42, up=None, steps=1, upto=0):
        """weld bead along pts (a flat half-round, ripples in the material); lay it in the corner of two plates or along a seam"""
        with s.use(wear=0.5): s.pipe(pts, r, 'weld', 5, steps=steps, caps=False, upto=upto)

    def seam(s, p0, p1, n, r=0.42, upto=0):
        """a straight bead on a plate with normal n: three sides showing, next to no triangles (6)"""
        p0, p1, n = [np.asarray(v, float) for v in (p0, p1, n)]; d = p1 - p0; L_ = np.linalg.norm(d); d /= L_; n = n / np.linalg.norm(n); t = np.cross(n, d); pc = Piece()
        c = pc.chart(r * 3.0, L_, 'weld'); a = np.array([(-1.0, -0.1), (-0.55, 0.55), (0.55, 0.55), (1.0, -0.1)]) * r
        Vv = np.array([q + t * -x + n * y for q in (p0, p1) for x, y in a]); T = np.array([(i / 3.0, j) for j in (0, 1) for i in range(4)])
        F = [f for i in range(3) for f in ((i, i + 1, i + 5), (i, i + 5, i + 4))]
        pc.put(Vv, T, F, c, 80.0); s.emit(pc, upto)

    # ------------------------------------------------------------ running gear
    def printed(s, pts, r=0.6, **kw):
        """bolt heads drawn by the material (height, dirt ring, worn top) instead of modelled: for parts that are many or small on screen. pts in the current
        frame; use as `with k.printed(pts): k.turn(...)`; works on paint, skirt and sleeve"""
        R_, t = s.stack[-1]; return s.use(dots=tuple(tuple(round(float(q), 2) for q in np.asarray(p, float) @ R_.T + t) for p in pts), dot_r=r, **kw)

    def tyre2(s, r, w, rim, c=(0, 0, 0), n=18, upto=None, inner=False):
        """solid rubber tyre on a road wheel, round y, centred on c: worn outer shoulder, flat towards the gap. inner: the far one of a pair, fewer sides"""
        h = w / 2
        s.turn([(-h, rim), (-h, r - 0.2), (h, r - 0.2), (h, rim)] if inner else [(-h, rim), (-h, r - 0.2), (h - 0.9, r - 0.1), (h, r - 0.9), (h, rim)], 'rubber', n,
            axis='y', c=c, upto=upto)

    def road_wheel(s, r, w=5.4, gap=4.6, style='w', n=18):
        """dual road wheel round y; outer face at +y, the guide horns run in the gap. style w: dished alloy disc with a bolted hub; e: cast disc with five
        deep ribs (the T-55's 'starfish'). About 21 n triangles; hub bolts are printed"""
        rim = r - 2.3; yo, yi = (gap + w) / 2, -(gap + w) / 2; o = yo + w / 2; pn = 'paint'
        ci = lambda q, k, y, f=0.0: [(q * np.cos(2 * np.pi * (i + f) / k), y, q * np.sin(2 * np.pi * (i + f) / k)) for i in range(k)]
        s.tyre2(r, w, rim, (0, yo, 0), n, upto=3)          # upto=3: a wheel must never lose its disc or tyre and show daylight
        s.tyre2(r, w, rim, (0, yi, 0), max(12, n * 2 // 3), upto=0, inner=True)
        if style == 'w':
            with s.printed(ci(r * 0.29, 10, o - 0.6) + ci(rim - 1.2, 16, o - 0.9), 0.62):
                s.turn([(o - 0.35, rim + 0.05), (o - 1.0, rim - 1.9), (o - 3.4, r * 0.52), (o - 0.7, r * 0.34), (o + 0.7, r * 0.17), (o + 0.9, 0)], pn, n, axis='y', upto=3)
        else:
            with s.printed(ci(r * 0.225, 6, o + 0.1), 0.6):
                s.turn([(o - 0.4, rim + 0.05), (o - 1.2, rim - 1.5), (o - 3.5, r * 0.62), (o - 1.2, r * 0.28), (o + 1.0, r * 0.16), (o + 1.3, 0)], pn, n, axis='y', upto=3)
            for i in range(5):
                with s.at((0, 0, 0), R('y', 72 * i + 18)), s.inst('rib'): s.armour([(r * 0.20, o - 3.8, -1.9), (rim - 1.0, o - 3.8, -3.0), (rim - 1.0, o - 3.8, 3.0), (r * 0.20, o - 3.8, 1.9),
                    (r * 0.20, o - 0.6, -1.2), (rim - 0.8, o - 0.9, -1.7), (rim - 0.8, o - 0.9, 1.7), (r * 0.20, o - 0.6, 1.2)],
                    [(0, 1, 5, 4), (2, 3, 7, 6), (7, 4, 5, 6)], pn, 0, upto=1)
        with s.use(td=0.4):
            s.turn([(yi + w / 2 - 0.5, rim + 0.7), (yi + w / 2 - 1.0, r * 0.45), (yo - w / 2 + 1.0, r * 0.45), (yo - w / 2 + 0.5, rim + 0.7)], pn, 10, axis='y', upto=0)
            s.turn([(yi - w / 2 + 1.2, 0), (yi - w / 2 + 0.6, rim + 0.7)], pn, 10, axis='y', upto=0)

    def sprocket(s, teeth, rp, w=4.0, span=19.0, tooth=1.7, mat='paint', y=0.0, n=18):
        """drive sprocket round y: two toothed rings `span` apart (centres), polished flanks, bolted to a dished drum. rp = pitch circle (n * pitch / 2 pi)"""
        a = 2 * np.pi / teeth; pr = [(-0.40, rp - 1.7), (-0.14, rp + tooth), (0.14, rp + tooth), (0.40, rp - 1.7)]
        q = [(rr * np.cos((i + f) * a), rr * np.sin((i + f) * a)) for i in range(teeth) for f, rr in pr]
        for e in (1, -1):
            with s.use(wear=2.4, polish=1.0):
                s.ext(q, y + e * span / 2 - w * 0.22, y + e * span / 2 + w * 0.22, 'track', 'y', 0, 0, caps=(1, 1) if e > 0 else (0, 1), upto=2 if e > 0 else 1,
                    lo=ring(rp + tooth * 0.4, 12))
        o = y + span / 2 + 0.6
        with s.printed([((rp - 3.6) * np.cos((i + 0.5) * a), o + 0.9, (rp - 3.6) * np.sin((i + 0.5) * a)) for i in range(teeth)], 0.7):
            s.turn([(o - 0.6, rp - 2.2), (o + 0.9, rp - 2.6), (o + 0.6, rp * 0.62), (o - 2.2, rp * 0.42), (o + 1.1, rp * 0.24), (o + 1.5, 0)], mat, n, axis='y', upto=3)
        with s.use(td=0.4): s.turn([(y - span / 2 - 1.0, 0), (y - span / 2 - 1.0, rp - 3.2), (y + span / 2 - 1.5, rp - 3.8)], mat, 12, axis='y', upto=2)

    def link(s, pitch, w, style='w', out=2.6, inn=1.5, mat='track'):
        """one real link, centred on its pin line, +x along the belt, +z outward: for the wreck's thrown track and spare links on the hull (about 70 triangles)"""
        g = pitch * 0.46
        if style == 'w':
            for e in S:
                s.box(-g, e * w * 0.02, -inn, g, e * w * 0.44, 0.9, mat, 0.25, axis='x', upto=2); s.box(-g * 0.8, e * w * 0.07, 0.8, g * 0.8, e * w * 0.38, out, 'rubber', 0.35, axis='x', upto=1)
                s.box(-pitch * 0.5, e * w * 0.445, -1.0, pitch * 0.2, e * w * 0.5, 1.0, mat, 0.3, axis='x', upto=1)
        else:
            s.box(-g, -w * 0.43, -inn, g, w * 0.43, 0.7, mat, 0.25, axis='y', upto=2)
            for x in (-g * 0.72, g * 0.55): s.box(x - 0.5, -w * 0.5, 0.5, x + 0.5, w * 0.5, out, mat, 0.2, axis='y', upto=1)
        s.armour([(-1.7, -1.2, -inn + 0.1), (1.7, -1.2, -inn + 0.1), (1.7, 1.2, -inn + 0.1), (-1.7, 1.2, -inn + 0.1),
            (-0.8, -0.8, -inn - 3.6), (0.8, -0.8, -inn - 3.6), (0.8, 0.8, -inn - 3.6), (-0.8, 0.8, -inn - 3.6)],
                 [(1, 0, 4, 5), (2, 1, 5, 6), (3, 2, 6, 7), (0, 3, 7, 4), (7, 6, 5, 4)], mat, 0.25, upto=1)

    def lay_links(s, path, w, y, i0, i1, style='w', **kw):
        """links i0..i1 of a BeltPath as real geometry (one set of texels)"""
        for i in range(i0, i1):
            p, n, d = path.at((i + 0.5) * path.pitch)
            d3, n3 = np.array([d[0], 0, d[1]]), np.array([n[0], 0, n[1]])
            with s.at((p[0], y, p[1]), np.stack([d3, np.cross(n3, d3), n3], 1)), s.inst('link' + style): s.link(path.pitch, w, style, **kw)

    # ------------------------------------------------------------ fittings
    def grille(s, x0, y0, x1, y1, z, n=10, along='y', frame=1.4, h=1.5, slat=0.42, tilt=0.5, mat='paint', mesh=False, upto=1):
        """engine-deck grille lying on a plate at height z: dark pit, frame, n slats across `along`. LOD2+: the pit's plate alone carries it"""
        s.ext(rect(x0 + 0.4, y0 + 0.4, x1 - 0.4, y1 - 0.4), z + 0.05, z + h * 0.36, 'pit', 'z', 0, 0, caps=(0, 1), upto=2)
        fr = [(x0, y0, x1, y0 + frame), (x0, y1 - frame, x1, y1), (x0, y0 + frame, x0 + frame, y1 - frame), (x1 - frame, y0 + frame, x1, y1 - frame)]
        for a in fr: s.ext(rect(*a), z, z + h * (1.0 if a[0] == x0 and a[2] == x1 else 0.96), mat, 'z', 0.2, 0, caps=(0, 1), upto=2)
        a0, a1, c0, c1 = (x0 + frame, x1 - frame, y0 + frame, y1 - frame) if along == 'y' else (y0 + frame, y1 - frame, x0 + frame, x1 - frame); p = (a1 - a0) / n
        for i in range(n):
            q = a0 + (i + 0.5) * p; t = p * slat; dz = h * tilt; prof = [(q - t, z + h * 0.38), (q + t * 0.4, z + h * 0.38), (q + t, z + h * 0.92), (q - t * 0.4, z + h * 0.92)]
            with s.inst('slat%d%s%.1f' % (n, along, z)): s.ext(prof, c0, c1, mat, 'y' if along == 'y' else 'x', 0, 0, caps=(0, 0), upto=upto)

    def louvre(s, c, w, h, n=6, R_=None, depth=1.2, mat='paint'):
        """upright louvred exhaust or air outlet: centre c, opens towards its own +x, w along y, h along z"""
        with s.at(c, R_):
            s.box(0.05, -w / 2 + 0.3, -h / 2 + 0.3, 0.55, w / 2 - 0.3, h / 2 - 0.3, 'pit', 0, 0, axis='x', upto=2)
            for a in ((-w / 2, -h / 2, w / 2, -h / 2 + 1), (-w / 2, h / 2 - 1, w / 2, h / 2), (-w / 2, -h / 2 + 1, -w / 2 + 1, h / 2 - 1), (w / 2 - 1, -h / 2 + 1, w / 2,
                h / 2 - 1)):
                s.ext(rect(*a), 0, depth, mat, 'x', 0.2, 0, caps=(0, 1), upto=2)
            for i in range(n):
                z = -h / 2 + 1 + (h - 2) * (i + 0.5) / n; p = (h - 2) / n
                with s.inst('louv%.1f' % w):
                    s.ext([(0.57, z + p * 0.1), (depth * 0.95, z - p * 0.45), (depth * 0.95, z - p * 0.2), (0.57, z + p * 0.35)], -w / 2 + 1, w / 2 - 1, mat, 'y', 0, 0,
                        caps=(0, 0), upto=1)

    def hatch(s, c, r, h=1.6, open_=0.0, yaw=0.0, shape=None, mat='paint', dome=0.9, handle=True, inside=True):
        """round (or `shape` = outline round 0, 0) hatch lid on its hinge at -x of the frame turned by yaw; open_ = degrees it stands open"""
        out = 0.995 * np.asarray(shape if shape is not None else ring(r, s.sides(r, 20) if s.lod else 20), float); back = -np.abs(out[:, 0]).max()
        with s.at(c, R('z', yaw)):
            for y in (-r * 0.35, r * 0.35):
                s.rod((back - 0.5, y - 1.5, 0.9), (back - 0.5, y + 1.5, 0.9), 0.75, mat, n=8, upto=1)
                s.box(back - 1.2, y - 0.9, 0.0, back + 0.9, y + 0.9, 0.9, mat, 0.15, axis='x', upto=0)
            with s.at((back - 0.5, 0, 0.9), R('y', -open_)), s.at((0.5 - back, 0, -0.9)):
                s.ext(out, 0.25, h, mat, 'z', 0.35, 0, caps=(1 if inside and open_ else 2, 1))
                if dome: s.ext(geo.offset_poly(out, -r * 0.22), h - 0.05, h + dome * 0.55, mat, 'z', 0.4, 0, caps=(0, 1), upto=1)
                if handle:
                    with s.at((r * 0.55, 0, h)): s.pipe([(0, -2.1, 0), (0, -2.0, 1.3), (0, 2.0, 1.3), (0, 2.1, 0)], 0.26, 'dark', 5, steps=1, upto=0)
                if open_: s.torus(r * 0.86, 0.5, 'rubber', 'z', (0, 0, 0.1), n=16, m=(4, 4, 3, 3)[s.lod], upto=1)

    def periscope(s, c, yaw=0.0, w=4.6, h=2.6, d=2.6, mat='paint', cowl=True):
        """vision block: cast housing with sloped roof, dark glass towards +x, thin cowl over it"""
        with s.at(c, R('z', yaw)), s.inst('peri%.1f%.1f' % (w, h)):
            s.ext([(-d / 2, -0.3), (d / 2, -0.3), (d / 2, h * 0.92), (d * 0.1, h), (-d / 2, h * 0.55)], -w / 2, w / 2, mat, 'y', 0.22, 0, caps=(1, 1), upto=2)
            s.box(d / 2 - 0.02, -w / 2 + 0.5, 0.35, d / 2 + 0.16, w / 2 - 0.5, h * 0.80, 'glass', 0, 0, axis='x', upto=2)
            if cowl: s.box(d / 2 - 0.2, -w / 2 + 0.1, h * 0.84, d / 2 + 0.75, w / 2 - 0.1, h * 0.96, mat, 0.08, 0, axis='y', upto=0)

    def cupola(s, c, r, h=4.0, blocks=8, ri=None, mat='paint', skip=()):
        """raised hatch ring with vision blocks all round and an open throat of radius ri (put a hatch() on it)"""
        ri = ri or r * 0.70
        s.turn([(0.0, r + 0.8), (0.5, r + 0.8), (0.9, r + 0.2), (h * 0.75, r * 0.94), (h, r * 0.86), (h, ri), (0.2, ri)], mat, 28, axis='z', c=c)
        for i in range(blocks):
            if i in skip: continue
            a = 360.0 * i / blocks; q = np.radians(a)
            s.periscope((c[0] + (r * 0.92) * np.cos(q), c[1] + (r * 0.92) * np.sin(q), c[2] + h * 0.35), a, min(4.4, 2 * np.pi * r / blocks * 0.72), h * 0.62, 2.2)

    def lamp(s, c, r=2.6, yaw=0.0, kind='head', guard=True, mat='paint'):
        """head lamp facing +x: bowl, rim, lens; kind 'cover' = black-out cap with a slit; guard = two bent bars"""
        with s.at(c, R('z', yaw)), s.inst('lamp%s%.1f' % (kind, r)):
            s.turn([(0.9, r * 0.84), (0.9, 0)], 'lens' if kind != 'cover' else 'dark', 14, upto=2)
            s.turn([(0.7, r * 0.84), (1.3, r * 0.90), (1.3, r), (0.5, r * 1.02), (-0.6, r * 0.96), (-2.2, r * 0.62), (-2.9, r * 0.25), (-2.9, 0)][::-1], mat, 14)
            if kind == 'cover': s.box(0.95, -r * 0.55, -0.35, 1.5, r * 0.55, 0.25, 'lens', 0.05, 0, axis='y', upto=0)
            s.rod((-0.9, 0, -r * 0.8), (-0.9, 0, -r - 1.6), 0.55, mat, n=7, upto=1)
            if guard:
                for a in (-0.55, 0.55):
                    s.pipe([(-2.4, a * r * 2.3, -r - 1.4), (1.6, a * r * 2.3, -r - 0.8), (2.3, a * r * 2.3, 0), (1.6, a * r * 2.0, r + 0.7), (-2.0, a * r * 1.6, r + 0.9)],
                        0.24, mat, 5, steps=2, upto=0)

    def marker(s, c, d=(-1, 0, 0), size=(1.2, 2.6, 1.6), mat='red'):
        """tail or marker lamp: box with a coloured lens towards d"""
        with s.at(c, geo.look_frame(d)):
            a, b, h = size; s.box(-a, -b / 2, -h / 2, 0.2, b / 2, h / 2, 'dark', 0.15, axis='x', upto=1)
            s.box(0.15, -b / 2 + 0.25, -h / 2 + 0.25, 0.5, b / 2 - 0.25, h / 2 - 0.25, mat, 0.1, 0, axis='x', upto=1)

    def smokes(s, base, tubes, r=1.75, L_=8.5, mat='paint', cap=True, bracket=True):
        """smoke launchers: tubes = [(x, y, z, yaw, pitch up)] from `base`; each a tube with a real bore end and a rubber cap or an open mouth"""
        with s.at(base):
            for x, y, z, yw, pt in tubes:
                with s.at((x, y, z), R('z', yw) @ R('y', -pt)), s.inst('smoke'):
                    s.turn([(L_, r * 0.98), (L_ + 0.3, r * 0.5), (L_ + 0.3, 0)] if cap else [(L_, r), (L_, r * 0.80), (L_ - 2.2, r * 0.80), (L_ - 2.2, 0)], 'dark', 12, upto=2)
                    s.turn([(L_ * 0.99, r * 0.98), (L_ * 0.9, r), (L_ * 0.88, r * 0.9), (L_ * 0.18, r * 0.9), (L_ * 0.16, r * 1.02), (0, r * 0.95), (0, 0)][::-1], mat, 12)
                    s.rod((1.2, 0, -r * 0.8), (1.2, 0, -r - 0.9), 0.5, 'dark', n=6, upto=0)
            if bracket and len(tubes) > 1:
                a = np.array([t[:3] for t in tubes], float); d = np.cos(np.radians([t[3] for t in tubes])), np.sin(np.radians([t[3] for t in tubes]))
                q = a + np.column_stack([d[0] * 1.4, d[1] * 1.4, np.full(len(a), -r - 0.6)]); s.pipe(q, 0, mat, steps=1, sec=rect(-1.0, -0.35, 1.0, 0.35), upto=1)

    def cable(s, pts, r=0.62, eyes=(1, 1), steps=6, clamps=(), up=(0, 0, 1)):
        """steel tow cable with thimble eyes, laid through pts; clamps = shares of its length where a strap holds it"""
        q = smooth_path(pts, steps); arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]; s.pipe(pts, r, 'cable', 6, steps=steps, caps=False, upto=1)
        for e, i, j in ((0, 0, 1), (1, -1, -2)):
            if not eyes[e]: continue
            d = q[i] - q[j]; d /= np.linalg.norm(d); c = q[i] + d * r * 2.6; f = geo.look_frame(d, up)
            with s.at(c, f), s.inst('eye'):
                s.torus(r * 2.7, r * 0.95, 'dark', 'z', n=12, m=(5, 4, 3, 3)[s.lod], upto=1)
                s.turn([(-r * 6.5, 0), (-r * 6.5, r * 1.1), (-r * 3.2, r * 1.5), (-r * 2.6, r * 1.2), (-r * 2.6, 0)][::1], 'dark', 7, upto=0)
        for t in clamps:
            p = np.array([np.interp(t * arc[-1], arc, q[:, i]) for i in range(3)]); b = np.array([np.interp(t * arc[-1] + 0.5, arc, q[:, i]) for i in range(3)]); d = b - p
            with s.at(p, geo.look_frame(d, up)), s.inst('clamp'): s.box(-0.9, -r * 2.1, -r - 0.3, 0.9, r * 2.1, r * 1.55, 'dark', 0.2, axis='x', upto=0)

    def shovel(s, p, d=(1, 0, 0), up=(0, 0, 1), L_=36.0, straps=True):
        """spade lying along d from p, blade first"""
        with s.at(p, geo.look_frame(d, up)):
            s.ext(rounded([(0, -4.0), (9.5, -4.2), (11.5, -1.2), (11.5, 1.2), (9.5, 4.2), (0, 4.0)], 0.8, 1), 0.15, 0.6, 'dark', 'z', 0.12, 0, upto=1)
            s.rod((10.5, 0, 0.8), (L_ - 4, 0, 0.8), 0.65, 'wood', n=7, upto=1); s.box(L_ - 4.5, -2.4, 0.3, L_ - 3.3, 2.4, 1.4, 'wood', 0.3, axis='y', upto=0)
            if straps:
                for x in (15, L_ - 9): s.box(x - 0.9, -1.4, -0.1, x + 0.9, 1.4, 1.75, 'dark', 0.2, axis='y', upto=0)

    def axe(s, p, d=(1, 0, 0), up=(0, 0, 1), L_=30.0):
        with s.at(p, geo.look_frame(d, up)):
            s.ext([(-1.0, -2.2), (1.2, -1.8), (1.4, 1.4), (2.2, 5.6), (-1.8, 5.6), (-1.0, 1.4)], 0.2, 1.5, 'dark', 'z', 0.25, 0, upto=1)
            s.pipe([(0, 0, 0.85), (L_ * 0.5, 0.3, 0.85), (L_ - 3, -0.3, 0.85), (L_, -0.9, 0.85)], 0.62, 'wood', 6, steps=1, upto=1)

    def sledge(s, p, d=(1, 0, 0), up=(0, 0, 1), L_=30.0):
        with s.at(p, geo.look_frame(d, up)): s.box(-1.3, -3.2, 0.0, 1.3, 3.2, 2.6, 'dark', 0.5, axis='y', upto=1); s.rod((1.0, 0, 1.3), (L_, 0, 1.3), 0.62, 'wood', n=7, upto=1)

    def crowbar(s, p, d=(1, 0, 0), up=(0, 0, 1), L_=50.0):
        with s.at(p, geo.look_frame(d, up)): s.pipe([(0, 0, 0.6), (L_ - 4, 0, 0.6), (L_, 0, 1.5)], 0.5, 'dark', 6, steps=1, upto=1)

    def jerrycan(s, c, yaw=0.0, mat='paint'):
        """20 litre can standing on c (20.4 high, 15 long along x, 7.2 wide): pressed cross on both sides, three handles, spout"""
        with s.at(c, R('z', yaw)), s.inst('jerry'):
            s.ext(rounded([(-7.5, 0.2), (7.5, 0.2), (7.5, 17.0), (4.6, 18.8), (-7.5, 18.8)], [1.4, 1.4, 1.2, 1.0, 1.6], 2), -3.6, 3.6, mat, 'y', 0.9, 0)
            for e in S:
                for a in (38, -38):
                    with s.at((-0.2, e * 3.55, 9.2), R('y', a)): s.box(-6.6, -0.35, -0.5, 6.6, 0.35, 0.5, mat, 0.25, 0, axis='x', upto=0)
            for y in (-2.1, 0, 2.1): s.pipe([(-5.4, y, 18.6), (-5.0, y, 20.4), (0.6, y, 20.4), (1.2, y, 18.6)], 0.38, mat, 5, steps=1, upto=1 if y == 0 else 0)
            s.turn([(17.2, 1.5), (19.4, 1.5), (19.6, 1.1), (19.6, 0)][::1], mat, 9, axis='z', c=(5.6, 0, 0), upto=1)

    def tarp_roll(s, p0, p1, r=3.6, straps=3, seed=1, mat='canvas'):
        """rolled tarpaulin between two points: uneven, folded ends, leather straps with buckles"""
        p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L_ = np.linalg.norm(p1 - p0); f = geo.look_frame(p1 - p0); rng = np.random.RandomState(seed); m = 13
        th = np.arange(12) * np.pi / 6; T = np.linspace(0, 1, m); a = rng.uniform(-1, 1, (m, 4)); LP = []
        for i, t in enumerate(T):
            e = min(t, 1 - t) * (m - 1); q = r * (1.0 + 0.05 * a[i, 0]) * (0.62 if e < 0.5 else 0.96 if e < 1.5 else 1.0)
            w = q * (1 + 0.06 * np.sin(2 * th + a[i, 1] * 3) + 0.035 * np.sin(5 * th + i)); w = np.where(np.sin(th) < -0.6, w * 0.93, w)
            LP.append(np.column_stack([np.full(12, t * L_), w * np.cos(th), w * np.sin(th)]) + [0, a[i, 2] * 0.2, 0])
        with s.at(p0, f):
            s.loft(np.array(LP), mat, caps=(0, 0), split=2, row_lod=False);
            for e in (0, -1): c = np.array(LP)[e]; s.ext(c[:, 1:], (0.02 if e == 0 else L_ - 0.5), (0.5 if e == 0 else L_ - 0.02), mat, 'x', 0, 0, caps=(1, 1), upto=1)
            for i in range(straps):
                x = L_ * (i + 0.6) / (straps + 0.2); s.turn([(x - 0.8, r * 0.9), (x - 0.8, r * 1.07), (x + 0.8, r * 1.07), (x + 0.8, r * 0.9)], 'strap', 12, upto=1)
                s.box(x - 1.1, -0.9, r * 1.03, x + 1.1, 0.9, r * 1.03 + 0.5, 'steel', 0.12, 0, axis='x', upto=0)

    def tarp(s, x0, y0, x1, y1, z0, z1, sag=1.0, seed=2, mat='canvas'):
        """tarpaulin tied over a load: rounded box with folds that hang down its sides"""
        o = rounded(rect(x0, y0, x1, y1), min(x1 - x0, y1 - y0) * 0.18, 2); per = H.geo.resample_loop(o, 1.0)[0]; n = 36
        q = per[np.linspace(0, len(per), n, endpoint=False).astype(int)]; c = q.mean(0); a = np.arange(n); rng = np.random.RandomState(seed)
        f = np.interp(a, np.arange(0, n + 1, 3), rng.uniform(-1, 1, 13)); fz = np.where(a % 3 == 0, 1.0, 0.0); LP = []
        for t in (0.0, 0.35, 0.75, 0.93, 1.0):
            z = z0 + (z1 - z0) * t; g = 1 + 0.05 * (1 - t) - 0.10 * max(0, t - 0.75) / 0.25
            LP.append(np.column_stack([c + (q - c) * g + (q - c) / np.linalg.norm(q - c, axis=1)[:, None] * (fz * 1.1 * (1 - t) + 0.5 * f * (1 - t))[:, None],
                z + sag * 0.5 * f * (t > 0.7)]))
        s.loft(LP, mat, caps=(0, 1), split=3)

    def stowbox(s, x0, y0, z0, x1, y1, z1, mat='paint', lid=1.6, latches=2, side=1, hinge=True):
        """steel stowage bin with an overlapping lid, latches on its `side` (y) and hinges behind"""
        s.box(x0, y0, z0, x1, y1, z1 - lid, mat, 0.35, axis='x'); s.box(x0 - 0.35, y0 - 0.35, z1 - lid - 0.05, x1 + 0.35, y1 + 0.35, z1, mat, 0.45, axis='x')
        yf = y1 if side > 0 else y0; yb = y0 if side > 0 else y1
        for i in range(latches):
            x = x0 + (x1 - x0) * (i + 0.5) / latches
            with s.at((x, yf, z1 - lid), R('z', 0 if side > 0 else 180)), s.inst('latch'): s.box(-1.0, 0.3, -2.6, 1.0, 0.95, 0.6, 'dark', 0.15, axis='x', upto=0)
        if hinge:
            for i in (0.2, 0.8): x = x0 + (x1 - x0) * i; s.rod((x - 1.6, yb - 0.45 * side, z1 - lid + 0.2), (x + 1.6, yb - 0.45 * side, z1 - lid + 0.2), 0.45, mat, n=6, upto=0)

    def rail(s, pts, r=0.42, feet=True, n=6, mat='paint', upto=1):
        """grab rail or basket bar: bent round bar; its ends sink into what they stand on"""
        s.pipe(pts, r, mat, n, steps=1, caps=not feet, upto=upto)

    def lifteye(s, c, d=(0, 1, 0), size=2.4, up=(0, 0, 1), mat='paint'):
        """cast lifting eye standing on c, its hole along d"""
        z = np.asarray(up, float); y = np.asarray(d, float); x = np.cross(y, z)
        with s.at(c, np.stack([x, y, z], 1)), s.inst('lift%.1f' % size):
            s.torus(size * 0.72, size * 0.26, mat, 'y', (0, 0, size * 0.72), n=8, m=(4, 4, 3, 3)[s.lod], upto=1)
            s.box(-size * 0.8, -size * 0.35, -0.3, size * 0.8, size * 0.35, 0.5, mat, 0.2, axis='x', upto=0)

    def towhook(s, c, yaw=0.0, size=1.0, mat='paint'):
        """tow shackle on its lug, sticking out along +x"""
        with s.at(c, R('z', yaw)), s.inst('hook'):
            s.ext(rounded([(-0.5, -2.6), (3.4, -1.7), (3.4, 1.7), (-0.5, 2.6)], [0, 1.5, 1.5, 0], 2), -1.0 * size, 1.0 * size, mat, 'y', 0.3, 0, upto=1)
            s.torus(2.3 * size, 0.62 * size, 'dark', 'z', (4.6, 0, -0.2), n=12, m=(5, 4, 3, 3)[s.lod], upto=1)

    def skirt(s, xs, z1, z0, y, th=0.9, mat='skirt', skip=(), flare=1.5, frame='paint', bolts=True, wave=0.0, lap=0.5):
        """side skirt of len(xs) - 1 panels (xs from front to rear or back) hanging at y (outer face): z0 = lower edge (number or one per panel), skip = panels lost. Each panel leans out by
        flare degrees, a little differently; a steel strip with bolts holds the top"""
        n = len(xs) - 1; z0 = np.broadcast_to(np.asarray(z0, float), (n,)); lo, hi = min(xs), max(xs)
        s.box(lo, y - th - 0.6, z1 - 2.6, hi, y - th + 0.1, z1 + 0.4, frame, 0.25, axis='x', upto=1)
        for i in range(n):
            if i in skip: s.box(min(xs[i:i + 2]) + 1, y - th, z1 - 2.8, max(xs[i:i + 2]) - 1, y - th + 0.5, z1 - 1.2, frame, 0.1, axis='x', upto=0); continue
            a = flare * (0.55 + 0.45 * np.sin(i * 2.4 + 1)); x0, x1 = min(xs[i:i + 2]) + 0.12, max(xs[i:i + 2]) - 0.12; x1 += lap * (x1 + 1 < hi)
            with s.at((0, y, z1), R('x', a)), s.at((0, -y, -z1)):
                s.ext(rounded([(x0, z0[i]), (x1, z0[i]), (x1, z1 - 0.4), (x0, z1 - 0.4)], [0.9, 0.9, 0, 0], 1), y - th - 0.12 * (i % 2), y - 0.12 * (i % 2), mat, 'y', 0.25,
                    0)
                with s.printed([(x, y + 0.42, z1 - 1.8) for x in np.arange(x0 + 2, x1 - 1, 6.5)] if bolts else [(0, 0, -99)], 0.55):
                    s.box(x0 + 0.4, y - 0.1, z1 - 2.6, x1 - 0.8, y + 0.42, z1 - 1.0, frame, 0.12, 0, axis='x', upto=0)

    def mudflap(s, x, y0, y1, z0, z1, side=1, lean=0.0, mat='skirt'):
        """rubber flap hanging across the track at x, side = 1 front, -1 rear"""
        with s.at((x, 0, z1), R('y', lean)):
            s.ext(rounded(rect(y0, z0 - z1, y1, 0), [0.8, 0.8, 0, 0], 1), -0.4, 0.4, mat, 'x', 0.2, 0, upto=2)
            s.box(-0.7 if side < 0 else 0.35, y0 + 0.3, -2.0, -0.35 if side < 0 else 0.7, y1 - 0.3, -0.4, 'paint', 0.1, axis='y', upto=0)

    def aerial(s, c, L_=88.0, lean=4.0, yaw=180.0, r=0.34, mat='dark'):
        """whip aerial on a spring foot and insulator"""
        with s.at(c, R('z', yaw)):
            s.turn([(-0.3, 2.0), (0.7, 2.0), (1.0, 1.3), (3.4, 1.1), (3.7, 1.5), (4.6, 1.5), (4.8, 0.8), (7.8, 0.6), (7.8, 0)], mat, 8, axis='z', upto=1)
            a = np.radians(lean)
            s.pipe([(0, 0, 7.6), (np.sin(a) * L_ * 0.4, 0, 7.6 + L_ * 0.4), (np.sin(a) * L_ * 1.25, 0, 7.6 + L_ * 0.97)], r, mat, 4, steps=2, caps=False, upto=2,
                scale=(1.0, 0.8, 0.55))

    def tube(s, x0, x1, r, rb=None, mat='paint', n=24, muzzle=True, c=(0, 0, 0)):
        """plain gun-tube length along x with a real bore of radius rb at its front end"""
        with s.at(c): s.turn([(x1 - 9, 0), (x1 - 9, rb), (x1 - 0.3, rb), (x1, rb + 0.3), (x1, r - 0.3), (x1 - 0.3, r), (x0, r)][::-1] if rb else [(x0, r), (x1, r)], mat, n)

    def sleeve(s, x0, x1, r, n=20, mat='sleeve', clamps=2, seam=True):
        """thermal sleeve: jacket a little fatter than the tube, clamp rings, a screwed joint along the top"""
        s.turn([(x0, r - 0.9), (x0 + 0.3, r), (x1 - 0.3, r), (x1, r - 0.9)], mat, n)
        for i in range(clamps):
            x = x0 + 1.6 + (x1 - x0 - 3.2) * (i / max(clamps - 1, 1))
            s.turn([(x - 0.8, r - 0.1), (x - 0.5, r + 0.35), (x + 0.5, r + 0.35), (x + 0.8, r - 0.1)], 'dark', n, upto=0)
            s.box(x - 0.6, -0.9, r + 0.1, x + 0.6, 0.9, r + 1.1, 'dark', 0.15, axis='y', upto=0)
        if seam: s.box(x0 + 1.5, -0.7, r - 0.25, x1 - 1.5, 0.7, r + 0.22, mat, 0.12, axis='x', upto=0)


# ---------------------------------------------------------------- outlines and deformation
def superloop(a, b, n=48, p=2.6, c=(0, 0), z=0.0, front=1.0):
    """superellipse loop (n, 3): half length a, half width b, p 2 = ellipse, 4 = box with round corners; front < 1 narrows the front half"""
    t = np.arange(n) * 2 * np.pi / n; x = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / p) * a; y = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / p) * b
    y = y * (1 + (front - 1) * np.clip(x / a, 0, 1) ** 1.5)
    return np.column_stack([x + c[0], y + c[1], np.broadcast_to(np.asarray(z, float), (n,))])


def holed(q, h):
    """triangles of the outline q with the round opening h cut out; numbers run through q, then h. Both counter-clockwise from above"""
    n, m = len(q), len(h); D = np.linalg.norm(q[:, None] - h[None], axis=2); i, j = np.unravel_index(np.argmin(D), D.shape)
    ix = np.r_[np.arange(i + 1), n + (j - np.arange(m + 1)) % m, np.arange(i, n)]          # out along a bridge, round the hole the other way, back
    p = np.vstack([q, h])[ix]; e = q[(i + 1) % n] - q[i]; e = e / np.linalg.norm(e) * 1e-3; p[i + 1 + m] = p[i + 1 + m] + e; p[i + 2 + m] = p[i + 2 + m] + e
    t = ix[np.array(geo.ear_clip(p))]; P = np.vstack([q, h]); a, b, c = P[t[:, 0]], P[t[:, 1]], P[t[:, 2]]
    area = ((b - a)[:, 0] * (c - a)[:, 1] - (b - a)[:, 1] * (c - a)[:, 0]).sum() / 2; want = geo.poly_area(q) - geo.poly_area(h)
    assert abs(area - want) < 0.01 * abs(want), 'the opening does not lie inside the flat roof (area %.1f, should be %.1f)' % (area, want)
    return t


def outline(poly, n=48, r=6.0, z=0.0):
    """(n, 3) loop with even spacing round a polygon with rounded corners: the raw material of a cast turret's loft"""
    p = rounded(poly, r, 5); p = p[::-1] if geo.poly_area(p) < 0 else p; q = np.vstack([p, p[:1]]); a = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    t = np.arange(n) * a[-1] / n
    return np.column_stack([np.interp(t, a, q[:, 0]), np.interp(t, a, q[:, 1]), np.full(n, float(z))])


def castskin(V, amp=0.25, freq=0.12, seed=7):
    """warp for `with k.warp(castskin)`: the slow unevenness of a sand-cast turret"""
    n = nfbm(V[:, 0] * freq, V[:, 1] * freq, V[:, 2] * freq, 3, seed=seed); c = V - V.mean(0); c /= np.maximum(np.linalg.norm(c, axis=1, keepdims=True), 1e-6); return V + c * (amp * n)[:, None]


def dent(c, r, depth, d=(0, -1, 0)):
    """warp: a dent of radius r and depth at c, pushed along d"""
    c, d = np.asarray(c, float), np.asarray(d, float) / np.linalg.norm(d)
    def fn(V): q = np.linalg.norm(V - c, axis=1) / r; return V + d * (depth * np.exp(-q * q * 2.2))[:, None]
    return fn


class finer:
    """`with finer(k, 0): ...`: these pieces are drawn at another level than the rest (a wreck's shell at full detail, its small parts coarse). Only for
    tanks with OWN_LODS (build.py)"""
    def __init__(s, k, lod): s.k, s.lod = k, lod
    def __enter__(s): k = s.k; s.old = k.lod, k.tol; k.lod = s.lod; k.tol = H.TOL[s.lod]; return k
    def __exit__(s, *a): s.k.lod, s.k.tol = s.old


def lods(fn, n=4, drop=None):
    """the LOD meshes of f(k) on one chart list; m.tris = triangles per tag"""
    ms = []
    for l in range(n):
        k = TankKit(l, drop); fn(k); m = k.mesh(); ms.append(m); a, b = [c['mat'] for c in m.charts], [c['mat'] for c in ms[0].charts]
        assert a == b, 'LOD %d lists other charts than LOD0 (%d against %d): a call was skipped or its share key changed; use upto= instead of `if k.lod`' % (l, len(a), len(b))
        m.charts = [dict(c) for c in ms[0].charts]; assert m.T.min() > -1e-6 and m.T.max() < 1 + 1e-6, 'LOD %d: uv outside its chart' % l
    return ms


def mirrored(m):
    """the same mesh on the other side (y -> -y), same texels"""
    q = m.copy(); q.V[:, 1] *= -1; q.N[:, 1] *= -1; q.F = q.F[:, ::-1]
    for a in ('ID', 'RW', 'UV', 'tris', 'idtag'):
        if hasattr(m, a): setattr(q, a, getattr(m, a))
    return q
