"""Which displacements must not get disprestore's closed body (AI-generated). Library, used by disprestore.py.

disprestore closes a displacement with toolsnodraw sides and a flat toolsnodraw back behind its lowest point. Nodraw is solid in CS2. Where another
face of the same CS:GO brush is displaced the other way, that back or a side stands in the open air in front of the other face: on mg_kohztec_course
the underside of a 340 u deep pit got its back 4 u above its own highest point, an invisible lid over the pit. Such a displacement is built as an open
sheet instead (the way Valve's importer makes displacements).
"""
import numpy as np

THICK = 4.0
DEEP = 24.0        # u a sample of the body must stand in front of another displaced face (cliff corners overlap by up to 20)
SHARE = 0.02       # part of the body's samples doing so that makes it a lid


def body(d):
    """sample points on the flat back and the sides disprestore would build for displacement d"""
    n, P, N = d['n'], d['pos'], -d['fnormal']
    top = P.reshape(-1, 3); dmin = (top @ N).min() - THICK
    flat = lambda v: v - N * ((v @ N) - dmin)
    out = [flat((P[r, c] + P[r + 1, c + 1]) / 2) for r in range(n - 1) for c in range(n - 1)]
    ring = list(P[0]) + list(P[1:, -1]) + list(P[-1, -2::-1]) + list(P[-2:0:-1, 0])
    for a in ring: out += [a + (flat(a) - a) * t for t in (0.25, 0.5, 0.75)]
    return np.array(out)


def in_front(pts, e, d):
    """how far each point stands in front of displacement e's surface, inside e's outline; -inf elsewhere. Points in front of e's undisplaced face count only
    when e is the opposite side of d's brush (d's base lies behind e's base): elsewhere that is somebody else's air."""
    C, N, n = e['corners'], -e['fnormal'], e['n']
    M = np.stack([C[1] - C[0], C[3] - C[0], N], 1)
    if abs(np.linalg.det(M)) < 1e-6: return np.full(len(pts), -np.inf)
    inv = np.linalg.inv(M); s = (pts - C[0]) @ inv.T
    r = np.clip(np.round(s[:, 0] * (n - 1)), 0, n - 1).astype(int); c = np.clip(np.round(s[:, 1] * (n - 1)), 0, n - 1).astype(int)
    g = s[:, 2] - (e['pos'][r, c] - C[0]) @ N
    ok = (s[:, :2] > 0.01).all(1) & (s[:, :2] < 0.99).all(1)
    b = inv @ (d['corners'].mean(0) - C[0])
    opposite = N @ -d['fnormal'] < -0.7 and 0 < b[0] < 1 and 0 < b[1] < 1 and b[2] < 0
    if not opposite: ok &= s[:, 2] < -0.5
    return np.where(ok, g, -np.inf)


def lids(D):
    """indices of the displacements to build as open sheets -> {index: (part of the body in the open, deepest in u)}"""
    out = {}
    for i, d in enumerate(D):
        pts = body(d); g = np.full(len(pts), -np.inf)
        lo, hi = pts.min(0) - 64, pts.max(0) + 64
        for j, e in enumerate(D):
            q = e['pos'].reshape(-1, 3)
            if i != j and (q.max(0) >= lo).all() and (q.min(0) <= hi).all(): g = np.maximum(g, in_front(pts, e, d))
        bad = g > DEEP
        if bad.mean() > SHARE: out[i] = (float(bad.mean()), float(g.max()))
    return out
