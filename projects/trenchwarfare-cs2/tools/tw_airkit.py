"""Airframe kit on top of tw_gunkit.Kit: lofted skins with automatic LODs, ribbed wings with a scalloped trailing edge, streamlined struts,
bracing wires with turnbuckles, spoked-and-covered wheels, laminated propellers. Used by p_spad7.py and p_dr1.py.

A skin is one grid of points (rows along the body, columns round the section). LODs drop whole rows and columns whose removal moves the
surface less than the LOD's tolerance, so neighbouring sheets keep common edges and the outline does not jump. Units: game units, +x nose,
+y left (port), +z up. numpy only. AI-generated for skink52, 22 Dec 2026.
"""
import numpy as np
import geo
import tw_gunkit as G

STOL = (0.065, 0.16, 0.45, 1.3)            # how far a skin may move when a row or column goes, per LOD (u)
ROUND = (5, 5, 4, 3)                       # sides a closed section keeps at least, per LOD: with two it is a sheet without thickness that vanishes edge-on
SOFT = (0, 4, 12, 20)                      # added to a sheet's smoothing angle per LOD: fewer facets meet at larger angles, but it is the same round skin
FLUSH = 40.0                               # sheets of different pieces that meet at under this angle share their normals along the joint (degrees)
WIRE = ((0.085, 0.16, 0.30, 0.30), (0.15, 0.30, 0.50, 0.50))          # radius of a bracing wire per LOD: near the cockpit / in the outer bays (u)
FAR = 16.0                                 # a wire whose middle lies further than this from the centre line is an outer one


def thin(P, tol, keep=(), least=2):
    """row indices of P (n, m, 3) kept, at least `least`: a row goes while it lies within tol of the straight run between its neighbours"""
    idx = list(range(len(P))); keep = {k % len(P) for k in keep} | {0, len(P) - 1}
    if tol <= 0: return idx
    def cost(a, b, c):
        d = P[c] - P[a]; L = np.maximum((d * d).sum(1), 1e-12); t = np.clip(((P[b] - P[a]) * d).sum(1) / L, 0, 1); return np.linalg.norm(P[b] - P[a] - d * t[:, None], axis=1).max()
    # every dropped row between two kept ones must stay inside the tolerance, not only the last one
    while len(idx) > max(2, least):
        best, bi = tol, None
        for j in range(1, len(idx) - 1):
            if idx[j] in keep: continue
            e = max(cost(idx[j - 1], q, idx[j + 1]) for q in range(idx[j - 1] + 1, idx[j + 1]))
            if e < best: best, bi = e, j
        if bi is None: break
        idx.pop(bi)
    return idx


class AirKit(G.Kit):
    q = 0.84                          # an aeroplane has hundreds of small round parts: fewer sides each than on a gun

    def __init__(s, *a, **kw): super().__init__(*a, **kw); s.smooth = []          # smooth: ids of the pieces made by Sheets

    def turn(s, prof, mat, *a, **kw):
        """as Kit.turn, but a profile written from the front to the back is turned round (the kit wants the outside walked towards +axis)"""
        p = np.asarray(prof, float); d = np.diff(p[:, 0]) * (p[1:, 1] + p[:-1, 1]); return super().turn(p[::-1] if d.sum() < -1e-6 else p, mat, *a, **kw)


def weld(P, tol=0.01):
    """index of the welded point for each row of P, points within tol being one: rounding on eight shifted grids, so that no pair is parted by a cell border"""
    lab = np.arange(len(P)); G = []
    for i in range(8): _, v = np.unique(np.floor(P / (2 * tol) + 0.5 * np.array([i & 1, i >> 1 & 1, i >> 2])).astype(np.int64), axis=0, return_inverse=True); G.append(v.ravel())
    while True:
        old = lab
        for v in G: m = np.full(v.max() + 1, len(P)); np.minimum.at(m, v, lab); lab = m[v]
        if (lab == old).all(): return np.unique(lab, return_inverse=True)[1].ravel()


def folded(m):
    """which faces of the open sheets marked `lift` (wings, tail, ailerons) are turned over: more than 107 degrees off their sheet's mean normal"""
    P = m.V[m.F]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) / 2; ar = np.linalg.norm(fn, axis=1); _, g = np.unique(m.ID.astype(np.int64) * len(m.charts) + m.FC, return_inverse=True); g = g.ravel()
    S = np.stack([np.bincount(g, fn[:, k]) for k in range(3)], 1); S /= np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9); return np.array([bool(c.get('lift')) for c in m.charts])[m.FC] & (ar > 1e-3) & ((fn * S[g]).sum(1) < -0.29 * ar)


def join(m, ids):
    """one normal where two smooth pieces (ids: those made by Sheets) meet flush: port and starboard half on the ridge, deck on side, panel on panel"""
    v, f = np.unique(m.F.ravel(), return_index=True); w = np.isin(m.ID[f // 3], ids); v, f = v[w], f[w]
    if not len(v): return          # turned and boxed parts only (a propeller hub, a wire)
    P = m.V[m.F]; c = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); a = np.bincount(m.F.ravel(), np.repeat(np.linalg.norm(c, axis=1), 3), len(m.V))[v]
    i, j = G._corner_pairs(weld(m.V[v])); N = m.N[v]; own = m.ID[f // 3]
    ok = (N[i] * N[j]).sum(1) > np.cos(np.radians(FLUSH)); i, j = i[ok], j[ok]; mix = np.bincount(i, own[i] != own[j], len(v)) > 0          # a corner that only meets its own piece stays as it is
    M = np.stack([np.bincount(i, a[j] * N[j, k], len(v)) for k in range(3)], 1); M /= np.maximum(np.linalg.norm(M, axis=1, keepdims=True), 1e-12); m.N[v[mix]] = M[mix]


def lods(build, n=4, drop=None):
    """as tw_gunkit.lods with the AirKit"""
    ms = []
    for l in range(n):
        k = AirKit(l, drop); build(k); m = k.mesh(); join(m, k.smooth); ms.append(m); assert [c['mat'] for c in m.charts] == [c['mat'] for c in ms[0].charts], 'LOD %d registers other charts than LOD0' % l
        m.charts = [dict(c) for c in ms[0].charts]; assert m.T.min() > -1e-6 and m.T.max() < 1 + 1e-6
        b = folded(m); assert not b.any(), 'LOD %d: %d faces of a wing or tail sheet are folded over, the first at %s' % (l, b.sum(), m.V[m.F[b][0]].mean(0).round(1))
    return ms


class Sheets:
    """one smooth piece made of several textured sheets; add() sheets, then emit()"""
    def __init__(s, k): s.k, s.pc = k, G.Piece()

    def add(s, P, mat, flip=False, tol=1.0, keep_i=(), keep_j=(), wm=1.0, hm=1.0, sa=50.0, rows=None, cols=None, row=1, mids=None, lift=False, even=False):
        """P (ni, nj, 3): i runs along v, j along u. rows / cols: kept indices worked out elsewhere (sheets that share an edge). mids: (ni - 1,
        n, 3) points of the last column's edge between the rows, for a scalloped edge. lift: an open sheet that lods() checks for folds.
        even: a closed section written out along the top and back along the bottom keeps the same stations on both (its end rows may be middle())"""
        P = np.asarray(P, float); t = STOL[s.k.lod] * tol; sa = max(sa, min(80.0, sa + SOFT[s.k.lod]))
        di = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1); dj = np.linalg.norm(np.diff(P, axis=1), axis=2).max(0)
        v = np.concatenate([[0], np.cumsum(di)]); u = np.concatenate([[0], np.cumsum(dj)]); c = s.pc.chart(max(u[-1], 0.05) * wm, max(v[-1], 0.05) * hm, mat, **({'lift': 1} if lift or mids is not None else {})); v /= max(v[-1], 1e-9); u /= max(u[-1], 1e-9)
        ring = np.abs(P[:, 0] - P[:, -1]).max() < 1e-6; I = rows if rows is not None else thin(P, t, keep_i); J = cols if cols is not None else thin(P.transpose(1, 0, 2), t, keep_j, ROUND[s.k.lod] + 1 if ring else 2)
        if even: J = sorted(set(J) | {P.shape[1] - 1 - j for j in J})
        Q = P[np.ix_(I, J)]; n, m = len(I), len(J); T = np.stack(np.meshgrid(u[J], v[I]), -1)
        a = (np.arange(n - 1)[:, None] * m + np.arange(m - 1)).ravel(); F = np.vstack([np.column_stack([a, a + 1, a + m + 1]), np.column_stack([a, a + m + 1, a + m])])
        # the shorter diagonal of every quad follows the surface better
        q = Q.reshape(-1, 3); d1 = np.linalg.norm(q[a] - q[a + m + 1], axis=1); d2 = np.linalg.norm(q[a + 1] - q[a + m], axis=1); sw = d2 < d1 - 1e-6; k_ = len(a)
        F[:k_][sw] = np.column_stack([a, a + 1, a + m])[sw]; F[k_:][sw] = np.column_stack([a + 1, a + m + 1, a + m])[sw]
        T = T.reshape(-1, 2)
        if mids is not None and s.k.lod < 2:          # a scalloped edge: the last strip is built rib by rib, also where whole rib rows were dropped
            e = np.arange(n - 1) * (m - 1) + m - 2; e = np.concatenate([e, e - 1]) if m > 2 else e; F = np.delete(F, np.concatenate([e, e + k_]), 0); q = [q]; T = [T]; F = [F]; nq = n * m; N = len(P); a_ = np.zeros(N, int); b_ = np.zeros(N, int); a_[I] = np.arange(n) * m + m - 2; b_[I] = a_[I] + 1
            def new(p, uu, vv): nonlocal nq; p = np.reshape(p, (-1, 3)); q.append(p); T.append(np.column_stack([np.full(len(p), uu), vv])); nq += len(p); return np.arange(nq - len(p), nq)
            def fan(a, c_, d): h = len(c_) // 2; F.append(np.column_stack([np.full(h, a), c_[:h], c_[1:h + 1]])); F.append([(a, c_[h], d)]); F.append(np.column_stack([np.full(len(c_) - 1 - h, d), c_[h:-1], c_[h + 1:]]))
            for i in np.setdiff1d(np.arange(N), I): a_[i], b_[i] = new(P[i, J[-2]], u[J[-2]], v[i])[0], new(P[i, -1], 1.0, v[i])[0]          # the dropped ribs, on the edge and on the column before it
            def bad(a, c_, d):          # a point of the edge on the wrong side (a cut-out ahead of the station, the corner of a tip) would turn its triangle over
                n_ = np.cross(c_[0] - a, c_[-1] - a) + np.cross(c_[-1] - a, d - a); h = len(c_) // 2; t = np.vstack([n_[None], np.cross(c_[:h] - a, c_[1:h + 1] - a), np.cross(c_[h] - a, d - a)[None], np.cross(c_[h:-1] - d, c_[h + 1:] - d)]); l_ = np.linalg.norm(t, axis=1); return l_[0] < 0.01 or ((t @ n_) < 0.3 * l_ * l_[0] - 1e-9).any()
            for i in range(N - 1):
                M_ = mids[i].reshape(-1, 3); M_ = M_ if s.k.lod == 0 else M_[len(M_) // 2:len(M_) // 2 + 1]; M_ = M_[:0] if bad(P[i, J[-2]], np.vstack([P[i, -1:], M_, P[i + 1, -1:]]), P[i + 1, J[-2]]) else M_
                fan(a_[i], np.concatenate([b_[i:i + 1], new(M_, 1.0, v[i] + (v[i + 1] - v[i]) * np.arange(1, len(M_) + 1) / (len(M_) + 1)), b_[i + 1:i + 2]]), a_[i + 1])
            if m > 2: [fan(i * m + m - 3, a_[I[i]:I[i + 1] + 1], (i + 1) * m + m - 3) for i in range(n - 1)]          # the strip before it takes the same points: no T-junctions
            q, T, F = np.vstack(q), np.vstack(T), np.vstack(F)
        s.pc.put(q, T, F[:, ::-1] if flip else F, c, sa, row=row); return I, J

    def emit(s, upto=None, share=None): s.k.emit(s.pc, upto, share); s.k.smooth.append(s.k.nid)


def skin(k, P, mat, **kw):
    e = {q: kw.pop(q) for q in ('upto', 'share') if q in kw}; s = Sheets(k); s.add(P, mat, **kw); s.emit(**e)


def middle(P):
    """a closed section (points along the top and back along the bottom, the same stations) pressed flat on its middle line: the first and last row of a
    skin that closes its own ends, with skin(even=True)"""
    P = np.asarray(P, float); return (P + P[::-1]) / 2


def curve(xs, ys):
    """smooth interpolation through (xs, ys): monotone cubic, no overshoot"""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    if xs[0] > xs[-1]: xs, ys = xs[::-1], ys[::-1]
    h = np.diff(xs); d = np.diff(ys) / h; m = np.zeros(len(xs)); m[1:-1] = np.where(d[:-1] * d[1:] > 0, 3 * (h[:-1] + h[1:]) / ((2 * h[1:] + h[:-1]) / np.where(d[:-1] == 0, 1, d[:-1]) + (h[1:] + 2 * h[:-1]) / np.where(d[1:] == 0, 1, d[1:])), 0)
    m[0], m[-1] = d[0], d[-1]
    def f(x):
        x = np.clip(np.asarray(x, float), xs[0], xs[-1]); i = np.clip(np.searchsorted(xs, x) - 1, 0, len(h) - 1); t = (x - xs[i]) / h[i]
        return ys[i] * (1 + 2 * t) * (1 - t) ** 2 + h[i] * m[i] * t * (1 - t) ** 2 + ys[i + 1] * t * t * (3 - 2 * t) + h[i] * m[i + 1] * t * t * (t - 1)
    return f


# ---------------------------------------------------------------- wings
def foil(c, th=0.058, camber=0.062):
    """thin cambered WW1 section: height above the chord line (upper, lower) at chord fractions c (0 = leading edge), in chords"""
    c = np.clip(np.asarray(c, float), 0, 1); t = 5 * th * (0.2969 * np.sqrt(c) - 0.1260 * c - 0.3516 * c ** 2 + 0.2843 * c ** 3 - 0.1000 * c ** 4)          # closed trailing edge
    p = 0.36; m = camber * np.where(c < p, (2 * p * c - c * c) / p ** 2, (1 - 2 * p + 2 * p * c - c * c) / (1 - p) ** 2)
    return m + t, m - t * 0.92 + 0.10 * camber * np.sin(np.pi * c)


CH = (0, 0.006, 0.025, 0.06, 0.12, 0.20, 0.30, 0.42, 0.51, 0.593, 0.643, 0.6475, 0.70, 0.76, 0.88, 1.0)          # chord stations every panel shares: no cracks between panels


def wing(k, ys, te, z, mat, full, tip=None, inc=0.0, th=0.058, camber=0.062, c0=0, c1=len(CH) - 1, close=None, caps=(0, 0), share=None, upto=None, edge=None, mids=False, wm=1.0, prof=None, thick=None):
    """a wing panel between span stations ys (one side, y rising outward) on the chord full = (x_le, x_te). c0, c1: first and last station of
    CH (a hinge or a cut); te(y): x of the trailing edge, stations behind it fold onto it. close = (y0, y1): the edge is blunt up to y0 and a
    wire from y1 (None: blunt). tip = (y1, f(c) -> y at the tip): the last stations bend to that outline and thin out. inc: incidence in
    degrees about the leading edge. caps: rib faces at the inner / outer end. mids: scallops, te(y) also read half way between two stations"""
    # prof(c) -> (upper, lower) in chords: another section than foil(); thick(y): its depth along the span, the top staying level
    prof = prof or (lambda c: foil(c, th, camber)); ys = np.asarray(ys, float); C = np.array(CH[c0:c1 + 1], float); xl, xt = full; ch = xl - xt
    def section(y):
        e1 = float(te(y)); c = np.minimum(C, (xl - e1) / ch); c[-1] = (xl - e1) / ch; x = xl - c * ch; up, lo = prof(c); f = 1.0; yy = np.full(len(C), y)
        if thick is not None: lo = up - (up - lo) * float(thick(y))
        if tip is not None:          # a rounded corner that starts inboard of tip[0]: its stations leave the rib before the others do, or the sheet would run back
            y1 = tip[1](C); y0 = np.minimum(tip[0], y1 - 1.5); yy = np.where(y > y0, y0 + (y1 - y0) * (y - y0) / (ys[-1] - y0), y)
        if tip is not None and y > tip[0]:
            q = (y - tip[0]) / (ys[-1] - tip[0]); f = np.sqrt(max(0.0, 1 - q ** 3)) * 0.94 + 0.06
        if close is not None: w = np.clip((y - close[0]) / max(close[1] - close[0], 1e-6), 0, 1); f = f * (1 - w * (1 - np.clip((x - e1) / 5.0, 0, 1) ** 0.5))
        mid = (up + lo) / 2; hf = (up - lo) / 2 * f; b = -(x - xl) * np.tan(np.radians(inc)); return np.column_stack([x, yy, z + (mid + hf) * ch - b]), np.column_stack([x, yy, z + (mid - hf) * ch - b])
    U, L = (np.stack(q) for q in zip(*(section(y) for y in ys))); mu = ml = None
    if mids:
        e = [[section(p + (q - p) * t) for t in (0.2, 0.5, 0.8)] for p, q in zip(ys[:-1], ys[1:])]; mu, ml = (np.array([[t[h][-1] for t in b] for b in e]) for h in (0, 1))
    s = Sheets(k); t = STOL[k.lod]; I = thin(np.concatenate([U, L], 1), t); fc = np.array(CH); u, l = prof(fc); ref = [np.column_stack([fc * ch, 0 * fc, q * ch]) for q in (u, l)] + ([np.column_stack([fc * ch, tip[1](fc), 0 * fc])] if tip is not None else []); ref = np.stack(ref, 1)          # the tip's outline asks for stations too
    J = [j - c0 for j in thin(ref, t, keep=(9, 10, 11)) if c0 <= j <= c1]; J = spare(set(J) | {0, c1 - c0}, mids and k.lod < 2)
    s.add(U, mat, rows=I, cols=J, hm=wm, flip=True, sa=60, mids=mu, lift=True); s.add(L, mat, rows=I, cols=J, hm=wm, flip=False, sa=60, mids=ml, lift=True)
    st = lambda A, B, fl, **q: s.add(np.stack([A, B], 1), edge or mat, flip=fl, sa=30, **q)
    if close is None or close[1] > ys[0]: st(U[:, -1], L[:, -1], True, rows=I)
    if c0 > 0: st(U[:, 0], L[:, 0], False, rows=I)
    if tip is not None: st(U[-1], L[-1], False, rows=J)
    if caps[0]: st(U[0], L[0], True, rows=J)
    if caps[1]: st(U[-1], L[-1], False, rows=J)
    s.emit(upto, share)


def spare(J, on):
    """columns J of a sheet; with a scalloped edge (on) at least three, so that the ribs' extra points stay inside the sheet"""
    J = sorted(J); return J if len(J) > 2 or not on or J[-1] < 2 else [J[0], (J[0] + J[-1] + 1) // 2, J[-1]]


def scallop(edge, pitch, y0, depth, sign=1.0):
    """a trailing edge wire pulled in between the ribs: edge(y) moved forward by up to depth half way between two ribs"""
    return lambda y: edge(y) + sign * depth * np.abs(np.sin(np.pi * (np.asarray(y, float) - y0) / pitch))


# ---------------------------------------------------------------- struts, wires, fittings
def strut(k, a, b, ch, th, mat, fwd=(1, 0, 0), taper=0.62, ends=0.0, n=9, st=5, upto=None, share=None, end_mat='black', sock=0.0, ct=None):
    """streamlined strut from a to b: chord ch along fwd, thickness th, thinned to `taper` at both ends; sock: length of the metal sockets.
    ct: share of the chord left at the ends, where it tapers otherwise than the thickness (at least 7 rows at LOD0, 5 at LOD1)"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); d /= L; f = np.asarray(fwd, float); f = f - d * (f @ d); f /= np.linalg.norm(f); s = np.cross(d, f)
    t = np.linspace(0, 2 * np.pi, n + 1); cs, sn = np.cos(t), np.sin(t); X = cs * 0.5 + 0.06 * (1 - cs * cs); Y = 0.5 * sn * (1 - 0.18 * cs)           # blunt nose, finer tail
    def sec(u): e = (1 - (2 * u - 1) ** 2) ** 0.8; q = taper + (1 - taper) * e; return a + d * (u * L) + (f * (X * ch * (0.35 + 0.65 * q if ct is None else ct + (1 - ct) * e))[:, None]) + s * (Y * th * q)[:, None]
    st = st if ct is None else max(st, 7); P = np.stack([sec(u) for u in np.linspace(0, 1, st)]); skin(k, P, mat, flip=False, tol=1.0 if ct is None else 0.35, sa=70, upto=upto, share=share, keep_i=() if ct is None or k.lod > 1 else np.linspace(0, st - 1, (st, 5)[k.lod]).round().astype(int))
    if sock:
        for e, u0, u1 in ((0, -0.004, sock / L), (1, 1 - sock / L, 1.004)):
            c = lambda u: (a + d * (u * L))[None] + (sec(np.clip(u, 0, 1)) - (a + d * (np.clip(u, 0, 1) * L))) * 1.12
            skin(k, np.stack([np.repeat((a + d * L * u0)[None], n + 1, 0), c(u0), c(u1), np.repeat((a + d * L * u1)[None], n + 1, 0)]), end_mat, sa=40, upto=upto if upto is not None else 1, share=None if share is None else (share, 'sock', e))


def wire(k, a, b, r=0.085, mat='cable', upto=2, turn=1, r2=None, far=None, lod0=False):
    """bracing wire (three-sided) with a turnbuckle near a and an eye fitting at both ends. r is the wire at LOD0 beside the cockpit; far wires
    are drawn thicker, WIRE says how much per LOD: at the chase camera's 400 u the true 0.19 u are a third of a pixel and break into dashes.
    far: None = by the place of its middle (FAR). lod0: drawn at LOD0 only (the second of two wires side by side)"""
    a, b = np.asarray(a, float), np.asarray(b, float); d = b - a; L = np.linalg.norm(d); R = geo.look_frame(d); n = 3; M, o = k.stack[-1]
    far = abs((M @ ((a + b) / 2) + o)[1]) > FAR if far is None else far; r = r / 0.085 * WIRE[bool(far)][k.lod]; upto = 0 if lod0 else upto; e = max(0.09, r * 0.95)
    with k.at(a, R):
        pc = G.Piece(); c = pc.chart(2 * np.pi * 0.1, min(L, 24.0), mat); t = np.linspace(0, 2 * np.pi, n + 1); V = np.vstack([np.column_stack([np.full(n + 1, x), r * np.cos(t), r * np.sin(t)]) for x in (0, L)]); u = t / (2 * np.pi); i = np.arange(n)
        pc.put(V, np.vstack([np.column_stack([u, 0 * u]), np.column_stack([u, 0 * u + 1])]), np.vstack([np.column_stack([i, i + 1, i + n + 2]), np.column_stack([i, i + n + 2, i + n + 1])]), c, 130.0, row=1); k.emit(pc, upto, ('wire', mat))
        q = max(0.2, r * 1.45)          # the fittings stay thicker than their wire
        if turn:
            k.turn([(1.2, e), (1.8, q), (3.6, q), (4.2, e)], 'brassy', 5, upto=0, share='tbk')
            k.turn([(0.0, q), (0.9, q), (1.1, e)], 'black', 4, upto=0, share='eye')
        k.turn([(L - 1.5, e), (L - 1.3, q), (L, q)], 'black', 4, upto=0, share='eye2')


def band(k, A_, B_, w, mat, t=0.14, **kw):
    """flat sheet strip along the curve A_, its width w pointing towards the curve B_ (same number of points): window and windscreen frames"""
    A_, B_ = np.asarray(A_, float), np.asarray(B_, float); d = B_ - A_; d /= np.linalg.norm(d, axis=1, keepdims=True); T = np.gradient(A_, axis=0); n = np.cross(T, d); n /= np.linalg.norm(n, axis=1, keepdims=True); d = d * np.asarray(w, float).reshape(-1, 1)
    P = np.stack([A_ - n * t / 2, A_ + d - n * t / 2, A_ + d + n * t / 2, A_ + n * t / 2, A_ - n * t / 2], 1); end = lambda i: np.stack([A_[i], A_[i] + d[i], A_[i] + d[i], A_[i], A_[i]])[None]; skin(k, np.vstack([end(0), P, end(-1)]), mat, sa=30, tol=0.6, keep_i=(1, -2) if k.lod < 2 else (), **kw)          # the first and last row close the ends


def fitting(k, p, n, x, w=2.6, h=1.5, t=0.35, mat='black', bolts=4, upto=1):
    """flat strut plate on a surface: p centre, n outward normal, x long direction"""
    n = np.asarray(n, float); n /= np.linalg.norm(n); x = np.asarray(x, float); x = x - n * (x @ n); x /= np.linalg.norm(x)
    with k.at(p, np.stack([x, np.cross(n, x), n], 1)):
        k.box(-w / 2, -h / 2, -0.1, w / 2, h / 2, t, mat, bev=0.08, corner=0.35, axis='z', upto=upto, share=('fit', w, h, t))
        if bolts:
            for a in (-1, 1): k.bolt((a * (w / 2 - 0.45), a * (h / 2 - 0.4), t), (0, 0, 1), r=0.24, h=0.22, mat='steel')


def body_section(w, zb, zl, zh, zt, nb, nt, hw=0.0, n1=8, n2=3, n3=10):
    """half section of a fuselage from the keel (0, zb) round the side at y = w (flat between zl and zh) up to the ridge (0, zt), or to the
    cockpit edge at y = hw. nb, nt: superellipse exponents of the bottom and top curves (2 = round, more = squarer)"""
    a = np.linspace(-np.pi / 2, 0, n1); yb = w * np.abs(np.cos(a)) ** (2 / nb); zb_ = zl + (zl - zb) * -np.abs(np.sin(a)) ** (2 / nb)
    s = np.linspace(0, 1, n2 + 2)[1:-1]; ys, zs = np.full(n2, w), zl + (zh - zl) * s
    e = np.arccos(np.clip(hw / w, 0, 1) ** (nt / 2)); a = np.linspace(0, e, n3); yt = w * np.abs(np.cos(a)) ** (2 / nt); zt_ = zh + (zt - zh) * np.abs(np.sin(a)) ** (2 / nt)
    return np.column_stack([np.concatenate([yb, ys, yt]), np.concatenate([zb_, zs, zt_])])


def wheel(k, y, R, w, x=0.0, z=0.0, cover='cover', tyre='tyre', hub='black', cone=(1.9, 2.6), side=1, share='wheel', n=64):
    """wheel on the y axis at (x, y, z): round-section tyre, fabric cone over the spokes on both sides, hub, valve opening. n: sides at LOD0 (before
    AirKit.q), the same for tyre and cover: with two counts the far LODs open slits between them"""
    q = R - w * 0.95; r = w / 2; t = np.linspace(-2.75, 2.75, 12)
    with k.at((x, y, z)):
        k.turn([(r * np.sin(a) * -1.0 * -1, R - r + r * np.cos(a)) for a in t], tyre, n, axis='y', share=(share, 0), sa=80)
        for sd in (1, -1):
            o = cone[0] if sd == side else cone[1]; P = [(sd * r * 0.62, q + 0.5), (sd * r * 0.80, q - 0.35), (sd * (r * 0.8 + 0.12 * o), q * 0.82), (sd * o * 0.86, 3.2), (sd * o, 0.6)]          # it starts inside the tyre and ends behind the hub, whose far LODs have four or five sides
            k.turn(P if sd > 0 else P[::-1], cover, n, axis='y', share=(share, 1, sd), sa=50)
            k.turn([(sd * (o - 0.3), 1.7), (sd * (o + 0.35), 1.6), (sd * (o + 0.45), 1.1), (sd * (o + 1.0), 1.0), (sd * (o + 1.05), 0)] if sd > 0 else [(sd * (o + 1.05), 0), (sd * (o + 1.0), 1.0), (sd * (o + 0.45), 1.1), (sd * (o + 0.35), 1.6), (sd * (o - 0.3), 1.7)], hub, 14, axis='y', upto=2, share=(share, 2, sd))


def parked(wheel, skid):
    """how to stand the aircraft on wheels and tail skid: wheel = (x, z, radius), skid = (x, z) of its lowest point. Returns the entity
    pitch (Source: negative = nose up) and how far to lift the origin above the ground"""
    (xw, zw, R), (xs, zs) = wheel, skid; a = np.linspace(0, 0.6, 60001); f = (xw - xs) * np.sin(a) + (zw - zs) * np.cos(a) - R; t = a[np.argmin(np.abs(f))]; return dict(pitch=round(-float(np.degrees(t)), 2), lift=round(float(-(xs * np.sin(t) + zs * np.cos(t))), 2))


def slab(k, ys, a, b, z, t0, t1, mat, axis=1, n=7, r0=0.0, rp=7.0, mids=False, share=None, upto=None, **par):
    """thin symmetrical surface (tail, aileron): rows at ys (axis 1: spanwise y, axis 2: height z), from edge a(y) to edge b(y) in x, half thickness
    t0(c) x t1(u) with c along x and u = 0..1 along the rows; z: number or function of x (axis 1), the middle plane. mids: b is scalloped"""
    c = np.linspace(0, 1, n); up = []; lo = []; zf = z if callable(z) else (lambda x: z + 0 * np.asarray(x, float)); pt = lambda x, y, h: np.column_stack([x, np.full(np.shape(x), y), zf(x) + h]) if axis == 1 else np.column_stack([x, h, np.full(np.shape(x), y)])
    for i, y in enumerate(ys): x = a(y) + (b(y) - a(y)) * c; t = t0(c) * t1(i / (len(ys) - 1)); up.append(pt(x, y, t)); lo.append(pt(x, y, -t))
    U, L = np.stack(up), np.stack(lo); s = Sheets(k); tl = STOL[k.lod]; I = thin(np.concatenate([U, L], 1), tl); J = spare(thin(np.concatenate([U, L], 0).transpose(1, 0, 2), tl), mids and k.lod < 2); md = None; fl = axis == 1
    if mids: md = np.array([[pt(np.array([float(b(p + (q - p) * t))]), p + (q - p) * t, np.zeros(1))[0] for t in (0.2, 0.4, 0.6, 0.8)] for p, q in zip(ys[:-1], ys[1:])])
    with k.use(ra=axis, rp=rp, r0=r0, **par):
        for P, w, d in ((U, fl, md), (L, not fl, md)): s.add(P, mat, rows=I, cols=J, flip=w, sa=60, mids=d, lift=True)
        for j, w in ((0, not fl), (-1, fl)): s.add(np.stack([U[:, j], L[:, j]], 1), mat, rows=I, flip=w, sa=60)
        for i, w in ((-1, not fl), (0, fl)):
            if i or axis == 2 or abs(ys[0]) > 1e-6: s.add(          # no wall on the centre line, where the two halves meet
                np.stack([U[i], L[i]], 1), mat, rows=J, flip=w, sa=60)
        s.emit(upto, share)


def airscrew(k, rs, chord, thick, sweep, pitch, mat='prop', hub=5.5):
    """two-blade wooden propeller round +x, origin on the hub, turning clockwise seen from the cockpit (the script's growing roll)"""
    ch, tk, sw = curve(rs, chord), curve(rs, thick), curve(rs, sweep); t = np.linspace(0, 2 * np.pi, 15); X, Y = np.cos(t), np.sin(t)
    for i in (0, 1):
        with k.at((0, 0, 0), geo.rot('x', 180.0 * i)), k.use(gx=0, gz=1.0, seed=4.0, wear=1.3):
            P = []
            for r in rs:
                w = np.clip((r - hub) / 9, 0, 1); w = w * w * (3 - 2 * w); be = np.arctan2(pitch, 2 * np.pi * max(r, 9.0)) * w; c, h = float(ch(r)), float(tk(r)); yb = Y * 0.5 * h; ya = np.where(Y > 0, Y * 0.92, Y * 0.22) * h * 0.72
                q = c * 0.5 * np.sign(X) * np.abs(X) ** (1 - 0.35 * (1 - w)); e = np.sign(yb) * np.abs(Y) ** (1 - 0.45 * (1 - w)) * 0.5 * h * (1 - w) + ya * w; P.append(np.column_stack([q * np.sin(be) + e * np.cos(be), -(q * np.cos(be) - e * np.sin(be) + float(sw(r))), np.full(15, r)]))
            P.append(P[-1].mean(0) + (P[-1] - P[-1].mean(0)) * [0.0, 0.7, 1.0] + [0, 0, 0.02]); P = np.stack(P); J = set(thin(P.transpose(1, 0, 2), STOL[k.lod] * 0.8, (), ROUND[k.lod] + 1))          # last row: the tip closes to a line
            J |= {(7 - j) % 14 for j in J} | {14}; skin(k, P, mat, flip=False, sa=62, tol=0.8, cols=sorted(J))          # the same corners on both halves of the hub, or they do not meet
