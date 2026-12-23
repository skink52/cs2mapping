"""Mesh checker for the aircraft (p_spad7.py, p_dr1.py on tw_airkit.py): every LOD of the airframe and of the propeller.

usage: python tw_aircheck.py plane_spad7|plane_dr1 [-v]          exit code 1 when a real fault is found; -v lists every place, not only the largest
Faults (count for the exit code): faces folded over their neighbours or turned round in the texture, faces without area, the same face twice,
vertex normals pointing against their face, texture coordinates outside the chart, cracks between two sheets that should meet, a LOD whose
outline or bounds jump. For information: slivers, open edges with their place, shading seams (two flush sheets with different normals).
numpy and PIL only. AI-generated for skink52, 22 Dec 2026.
"""
import sys, importlib
import numpy as np
from PIL import Image, ImageDraw
import tw_airkit as A

MODS = {'plane_spad7': 'p_spad7', 'plane_dr1': 'p_dr1'}
WELD = 0.01                      # points nearer than this are the same point (u)
AREA = 1e-3                      # a turned face under this area is less than a pixel at arm's length (u2)
FOLD = 0.1                       # folded faces of one LOD count as a fault from this area on, together (u2)
OPEN = 3.0                       # open edges longer than this are listed (u)
GAP = (0.012, 0.03, 0.10, 0.20)  # width from which a gap between two edges counts as a crack, per LOD (u): a twentieth of a pixel where the LOD begins
HINGE = 0.30                     # wider gaps are meant (u)
SLIVER = 0.002                   # height / longest side
OUTLINE = (0, 1.5, 4.0, 10.0)    # outline difference from LOD0 allowed per LOD (% of the airframe's outline, the mean of the four views; the propeller too)
POP = (0, 1.6, 4.0, 10.0)        # thickest piece of outline that may come or go, and change of the bounds, per LOD (u): one pixel at 1080 lines where the LOD
                                 # switches, 1,150 / 2,900 / 6,900 u away with LOD_T [0, 5, 12.5, 30]
PX = 0.4                         # outline pictures: units per pixel


def edges(w):
    """(3 * faces) undirected edges as one key each, and the two ends"""
    a, b = w.ravel(), np.roll(w, -1, 1).ravel(); lo, hi = np.minimum(a, b), np.maximum(a, b); return lo.astype(np.int64) * (w.max() + 1) + hi, lo, hi


def pairs(key):
    """index pairs of equal keys (neighbours in the sorted order), and how often each key occurs"""
    o = np.argsort(key, kind='stable'); k = key[o]; p = np.flatnonzero(k[1:] == k[:-1]); _, inv, ct = np.unique(key, return_inverse=True, return_counts=True); return o[p], o[p + 1], ct[inv.ravel()]


def outline(m, view, box):
    """the mesh's outline straight from one side as a picture"""
    d = np.array(view, float); d /= np.linalg.norm(d); r = np.cross([0, 0, 1.0], d); r = np.array([0, 1.0, 0]) if np.linalg.norm(r) < 1e-6 else r / np.linalg.norm(r); q = np.column_stack([m.V @ r, m.V @ np.cross(d, r)]); q = (q + box) / PX
    im = Image.new('1', (int(2 * box / PX),) * 2); dr = ImageDraw.Draw(im); [dr.polygon(t, fill=1, outline=1) for t in q[m.F].reshape(-1, 6).tolist()]; return np.array(im)


def thick(x):
    """thickest spot of a mask in pixels"""
    n = 0
    while x.any() and n < 60:
        n += 1; y = np.zeros_like(x); y[1:-1, 1:-1] = x[1:-1, 1:-1] & x[:-2, 1:-1] & x[2:, 1:-1] & x[1:-1, :-2] & x[1:-1, 2:]; x = y
    return max(0, 2 * n - 1)


def cracks(P0, P1, I, n0):
    """for the first n0 of the edges P0-P1 (the open ones; the others are sharp edges of closed bodies), I the third corner of each edge's face: the
    distance of its middle from the nearest edge that runs along it (inf: none), counted where both faces lie on their own side of the gap: a
    sheet that reaches over another one is no crack"""
    A, B = P0, P1; n = len(A); M = (A + B) / 2; D = B - A; L = np.linalg.norm(D, axis=1); d = D / np.maximum(L, 1e-9)[:, None]; w = I - A; w -= d * (w * d).sum(1)[:, None]; w /= np.maximum(np.linalg.norm(w, axis=1), 1e-9)[:, None]; out = np.full(n0, np.inf); who = np.zeros(n0, int)
    o = np.argsort(M[:n0, 0]); mx = np.maximum(A[:, 0], B[:, 0]); mn = np.minimum(A[:, 0], B[:, 0])
    for i0 in range(0, n0, 100):
        i = o[i0:i0 + 100]; j = np.flatnonzero((mx > M[i, 0].min() - 0.5) & (mn < M[i, 0].max() + 0.5)); v = M[i][:, None] - A[j][None]; t = (v * d[j][None]).sum(2); x = v - d[j][None] * t[..., None]; g = np.linalg.norm(x, axis=2); s = np.maximum(g, 1e-9)          # x: from the other edge to this one
        no = (np.abs(d[i] @ d[j].T) < 0.9) | (i[:, None] == j[None]) | (t <= 0) | (t >= L[j][None]); no |= (((x * w[i][:, None]).sum(2) < 0.5 * s) | ((x * w[j][None]).sum(2) > -0.5 * s)) & (g > WELD); g[no] = np.inf
        if len(j): q = g.argmin(1); out[i] = g[np.arange(len(i)), q]; who[i] = j[q]
    return out, who


def places(P, w, n=4, r=8.0):
    """the n heaviest clusters of points as text: weight and place"""
    P, w = np.asarray(P, float).reshape(-1, 3), np.asarray(w, float); left = np.ones(len(P), bool); s = []
    while left.any() and len(s) < n: i = np.flatnonzero(left)[np.argmax(w[left])]; c = left & (np.linalg.norm(P - P[i], axis=1) < r); s.append((w[c].sum(), int(c.sum()), P[i])); left &= ~c
    return ', '.join('%d (%.2f) at (%.1f %.1f %.1f)' % (c, a, *p) for a, c, p in sorted(s, key=lambda q: -q[0])) + (' ...' if left.any() else '')


def check(m, lod, say, more=4):
    """faults of one mesh; say(is_fault, text)"""
    P = m.V[m.F]; fn = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2; fn = fn / np.maximum(2 * ar, 1e-12)[:, None]; cen = P.mean(1); mat = np.array([c['mat'] for c in m.charts]); sh = lambda q: ('chart %d %s: ' % (q, mat[q]))
    long_ = np.linalg.norm(np.roll(P, -1, 1) - P, axis=2).max(1); w = A.weld(P.reshape(-1, 3), WELD).reshape(-1, 3); say(not np.isfinite(m.V).all() or not np.isfinite(m.N).all() or not np.isfinite(m.T).all(), 'numbers that are not finite')
    bad = ar < 1e-6; say(bad.any(), 'faces without area: %d  %s' % (bad.sum(), places(cen[bad], long_[bad], more)))
    sl = ~bad & (2 * ar / long_ ** 2 < SLIVER); say(None if sl.any() else 0, 'slivers: %d, longest %.1f u  %s' % (sl.sum(), long_[sl].max() if sl.any() else 0, places(cen[sl], long_[sl], more)))
    # folded: against the other faces of the same chart in the same piece
    _, g = np.unique(m.ID.astype(np.int64) * len(m.charts) + m.FC, return_inverse=True); g = g.ravel(); ng = g.max() + 1; T = m.T[m.F]; ua = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])
    maj = np.sign(np.bincount(g, ua, ng)); tf = (np.sign(ua) == -maj[g]) & (np.abs(ua) > 1e-7) & (ar > AREA); S = np.stack([np.bincount(g, ar * fn[:, k], ng) for k in range(3)], 1); A_ = np.bincount(g, ar, ng); coh = np.linalg.norm(S, axis=1) > 0.6 * A_; mn = S / np.maximum(np.linalg.norm(S, axis=1, keepdims=True), 1e-9)
    f3 = coh[g] & ((fn * mn[g]).sum(1) < -0.3) & (ar > AREA); key, lo, hi = edges(w); gk = key * 0 + np.repeat(g, 3); _, ek = np.unique(np.column_stack([key, gk]), axis=0, return_inverse=True); i, j, _ = pairs(ek.ravel()); fi, fj = i // 3, j // 3
    du = np.abs(T - np.roll(T, -1, 1)).reshape(-1, 2)[i]; op = ((fn[fi] * fn[fj]).sum(1) < -0.3) & (du.min(1) > 1e-4) & ~coh[g[fi]] & (np.minimum(ar[fi], ar[fj]) > AREA); f3[np.where(ar[fi] < ar[fj], fi, fj)[op]] = True          # round pieces: the two halves of one grid cell look apart
    for q, name in ((f3, 'folded faces'), (tf & ~f3, 'faces turned round in the texture')):
        f = ar[q].sum() > FOLD; say(f or (None if q.any() else 0), '%s: %d, %.2f u2' % (name, q.sum(), ar[q].sum()))
        for c in sorted(np.unique(m.FC[q]), key=lambda c: -ar[q & (m.FC == c)].sum())[:more * 2]: k = q & (m.FC == c); say(f or None, '    ' + sh(c) + places(cen[k], ar[k], 2, 30))
    # the same three points twice: same side = z-fighting, both sides = a sheet without thickness
    s = np.sort(A.weld(P.reshape(-1, 3), WELD / 10).reshape(-1, 3), 1); _, q = np.unique(s, axis=0, return_inverse=True); i, j, _ = pairs(q.ravel()); same = (fn[i] * fn[j]).sum(1) > 0; k = i[same & ~bad[i] & (ar[i] > AREA)]; say(len(k) > 0, 'faces that exist twice: %d  %s' % (len(k), places(cen[k], ar[k], more))); k = i[~same & ~bad[i]]; say(None if len(k) else 0, 'faces back to back: %d  %s' % (len(k), places(cen[k], ar[k], more)))
    d = (m.N[m.F] * fn[:, None]).sum(2).min(1); q = (d < 0.05) & (ar > AREA); say(q.any(), 'vertex normals against their face: %d  %s' % (q.sum(), places(cen[q], ar[q], more)))
    out = np.maximum(-m.T.min(), m.T.max() - 1); say(out > 1e-5, 'texture coordinates outside the chart by %.4f' % out)
    # open edges: over the whole model, so that sheets of different pieces close each other
    _, _, ct = pairs(key); X = P.reshape(-1, 3); Y = np.roll(P, -1, 1).reshape(-1, 3); L = np.linalg.norm(Y - X, axis=1); o = np.flatnonzero((ct == 1) & (L > 0.25)); i, j, _ = pairs(key); q = ((fn[i // 3] * fn[j // 3]).sum(1) < 0.7) & (L[i] > 0.25); e = np.r_[o, i[q], j[q]]; gap, who = cracks(X[e], Y[e], X[e // 3 * 3 + (e + 2) % 3], len(o)); who = e[who]; c = (gap > GAP[lod]) & (gap < HINGE) & (L[o] > 0.5)
    c &= (fn[o // 3] * fn[who // 3]).sum(1) > 0.6          # both sheets lie flush: the rim of a thin plate and a lining under its skin are no cracks
    say(c.sum() > 0, 'cracks: %d edges, up to %.3f u wide' % (c.sum(), gap[c].max() if c.any() else 0))
    for a in (np.unique(m.FC[o[c] // 3])[:more * 3] if c.any() else ()): k = c & (m.FC[o // 3] == a); q = np.flatnonzero(k)[np.argmax(gap[k])]; say(1, '    ' + sh(a) + 'against ' + sh(m.FC[who[q] // 3]) + '%d edges, %.3f u at (%.1f %.1f %.1f)' % (k.sum(), gap[q], *((X[o[q]] + Y[o[q]]) / 2)))
    k = o[(gap < GAP[0]) & (L[o] > 0.5)]; say(None if len(k) else 0, 'open edges that lie on another edge with other corners (T-junctions): %d  %s' % (len(k), places((X[k] + Y[k]) / 2, L[k], more)))
    k = o[(L[o] > OPEN) & ~(gap < GAP[0])]; mk = m.FC[k // 3]; say(None if len(k) else 0, 'open edges over %g u: %d in %d charts' % (OPEN, len(k), len(np.unique(mk))))
    for a in sorted(np.unique(mk), key=lambda a: -L[k[mk == a]].sum())[:more * 3]: q = k[mk == a]; b = q[np.argmax(L[q])]; say(None, '    ' + sh(a) + '%d, %.0f u together, longest %.1f u at (%.1f %.1f %.1f)' % (len(q), L[q].sum(), L[b], *((X[b] + Y[b]) / 2)))
    # shading seams: two faces almost flush, yet their common corner has two normals
    i, j, _ = pairs(key); n0 = m.N[m.F].reshape(-1, 3); en = lambda e: np.where((w.ravel()[e] == lo[e])[:, None, None], np.stack([n0[e], n0[e // 3 * 3 + (e + 1) % 3]], 1), np.stack([n0[e // 3 * 3 + (e + 1) % 3], n0[e]], 1)); a = np.degrees(np.arccos(np.clip((en(i) * en(j)).sum(2).min(1), -1, 1))); q = ((fn[i // 3] * fn[j // 3]).sum(1) > 0.82) & (a > 8) & (mat[m.FC[i // 3]] != 'void')
    _, pc = np.unique(np.sort(np.column_stack([m.FC[i // 3], m.FC[j // 3]]), 1), axis=0, return_inverse=True); pc = pc.ravel(); tot = np.bincount(pc, L[i] * q); say(None if q.any() else 0, 'shading seams between flush faces: %.0f u' % L[i][q].sum())
    for p in np.argsort(-tot)[:more * 2]:
        if tot[p] > 3: k = np.flatnonzero(q & (pc == p)); b = k[np.argmax(L[i][k] * a[k])]; say(None, '    ' + sh(m.FC[i[b] // 3]) + 'to ' + sh(m.FC[j[b] // 3]) + '%.0f u, up to %.0f degrees, (%.1f %.1f %.1f)' % (tot[p], a[k].max(), *((X[i[b]] + Y[i[b]]) / 2)))


def main():
    names = [q for q in sys.argv[1:] if not q.startswith('-')]; more = 40 if '-v' in sys.argv else 3; bad = 0
    if not names or names[0] not in MODS: print(__doc__); return 2
    mod = importlib.import_module(MODS[names[0]]); sp = mod.specs()
    for name in (names[0], names[0] + '_prop'):
        ms = sp[name]['lods']; ref = ref if name.endswith('_prop') else 0; V = [(1, 0.02, 0.01), (0.02, 1, 0.01), (0.01, 0, 1), (0.6, 0.6, 0.5)]; box = np.abs(ms[0].V).max() * 1.25 + 4; F = []
        for l, m in enumerate(ms):
            print('\n%s LOD%d: %d triangles, %d vertices, bounds %s .. %s' % (name, l, len(m.F), len(m.V), m.V.min(0).round(1), m.V.max(0).round(1))); n = [0]
            def say(f, t):
                if f is None: print('      ' + t)
                elif f: print('  !!  ' + t); n[0] += 1
            check(m, l, say, more); F.append([outline(m, v, box) for v in V])
            ref = ref or np.mean([q.sum() for q in F[0]])          # the airframe's
            if l:
                x = [100.0 * (a ^ b).sum() / ref for a, b in zip(F[0], F[l])]; t = [thick(a ^ b) * PX for a, b in zip(F[l - 1], F[l])]; b = np.abs(np.array([m.V.min(0) - ms[0].V.min(0), m.V.max(0) - ms[0].V.max(0)])).max()
                f = max(x) > OUTLINE[l] or max(t) > POP[l] or b > POP[l]; say(f or None, 'outline against LOD0: %s %% (front, side, above, oblique); thickest change from LOD%d %.1f u; bounds %.2f u' % (' '.join('%.2f' % q for q in x), l - 1, max(t), b))
            bad += n[0]; print('      ' + ('%d faults' % n[0] if n[0] else 'no faults'))
    print('\n%s: %s' % (names[0], '%d lines of faults' % bad if bad else 'clean')); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
