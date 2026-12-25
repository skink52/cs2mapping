"""Stems, trunks and roots for far LODs. AI-generated (Claude) for skink52. A shell becomes a tube round its skeleton (lod_remesh.tubes) when
that keeps its width and length; else its edges are collapsed (fast_simplification, attributes from the nearest old face)."""
import numpy as np
import lod_banyan as LB, lod_remesh as LR
import fol_core as FC
from fol_core import area, charts, join, unit


def proj(P, F):
    """mean projected area over 6 side directions / 1 from above, half the sum of |n . d| (a closed shell counts once)"""
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]) / 2; D = [np.array([np.cos(a), np.sin(a), 0]) for a in np.arange(0, np.pi, np.pi / 6)] + [np.array([0, 0, 1.])]; return np.mean([abs(n @ d).sum() / 2 for d in D])


def lean(V, F, px, tol):
    """fewest triangles by edge collapse with every old vertex within 2 x tol and 95 % within tol of the surface"""
    import fast_simplification as fs
    Pw, w = LB.weld(V['position$0'][:, :3]); G = w[F]; G = G[(G[:, 0] != G[:, 1]) & (G[:, 1] != G[:, 2]) & (G[:, 2] != G[:, 0])]; best = None
    for agg in (5, 7):
        lo, hi = 0., 1.
        for _ in range(6):
            m = (lo + hi) / 2; NP, NF = fs.simplify(Pw.astype(np.float64), G.astype(np.int32), target_reduction=float(m), agg=agg)
            if len(NF) < 2: hi = m; continue
            d95, dm = LB.surface_dev(Pw, NP, NF, full=True)[:2]
            if d95 <= tol * px and dm <= 2.5 * tol * px and proj(NP, NF) > .85 * proj(Pw, G):
                lo = m
                if best is None or len(NF) < len(best[1]): best = (NP, NF)
            else: hi = m
    if best is None or len(best[1]) > .9 * len(F): return V, F
    old = LB.WOUND; LB.WOUND = 'flip'
    try: return LB.transfer(V, F, *best)
    finally: LB.WOUND = old


def tube(V, F, px, tol):
    P = V['position$0'][:, :3]; L = np.ptp(P, 0).max(); A = proj(P, F); best = None; sd = LR.SD; top = 2.1 if LB.open_edges(P, F) > .3 * len(F) else 1.3      # half pipes: proj() counts one side
    for h in (min(8., max(L / 8, 1.)), min(8., max(L / 14, 1.))):
        for SD in ((2., 4., 8.),):
            LR.SD = SD
            try: a, f = LR.tubes(V, F, px, h, tol, 0.)
            except Exception: continue
            finally: LR.SD = sd
            p = a['position$0'][:, :3]; k = area(p, f) > 1e-4; f = f[k]
            if len(f) < 4: continue
            r = proj(p, f) / max(A, 1e-9); e = np.abs(np.r_[p.min(0) - P.min(0), p.max(0) - P.max(0)]).max()
            if .8 < r < top and e < 2.5 * px and (best is None or len(f) < len(best[1])): best = (a, f)
    return best


def swell(V, F, g):
    """a stem or root moved out along its normals by (g - 1) of its mean radius"""
    if g == 1: return V, F
    P = V['position$0'][:, :3]; q = P[F]; r = np.clip(2 * abs(np.einsum('ij,ij->i', q[:, 0], np.cross(q[:, 1], q[:, 2])).sum() / 6) / max(area(P, F).sum(), 1e-9), .2, 6); o = {k: v.copy() for k, v in V.items()}; o['position$0'][:, :3] = P + unit(V['normal$0'][:, :3]) * r * (g - 1); return o, F


def wood(V, F, px, tol=.5):
    """shell by shell -> (V, F)"""
    P = V['position$0'][:, :3]; c = charts(LB.weld(P)[1][F], len(P)); out = []
    for k in range(c.max() + 1):
        v, f = LR.own(V, F[c == k])
        if len(f) <= 6: out.append((v, f)); continue
        t = min((x for x in (tube(v, f, px / d, tol) for d in (1, 3)) if x is not None), key=lambda x: len(x[1]), default=None); q = lean(v, f, px, tol) if t is None or len(t[1]) > max(12, .3 * len(f)) else (v, f)
        best = t if t is not None and len(t[1]) < len(q[1]) else q
        if len(f) <= 60 and len(best[1]) > 4:                          # a thin stem far away: a folded card of 2-4 triangles does
            R = FC.Reducer(v, f, None, .5)
            if len(R.L) <= 2: R.ladder([tol * px]); s = join(R.all(R.tols[0])); best = s if len(s[1]) < len(best[1]) else best
        out.append(best)
    return join(out)
