"""The wooden wrist of the four rifles, bent into the hand (25 Dec 2026, skink52: "hand intersects ... significantly" on both bolt rifles, the Mondragon and the Winchester). CS2's right hand holds a
pistol grip: the web and the ball of the thumb lie where a straight wrist passes. There is room lower down and a little to the left, so the stock dips into it and rises again behind the hand, as on a
half pistol grip. Bends the finished meshes (all four levels, normals with them); uvs, parts, bones, the metal in front of the trigger and everything above the wood stay as they are.
Its results are out/step33/thick (build_step33.py --necks thick): three rifles of 25 Dec 23:38, the Winchester of 26 Dec.
usage: python tools/bend_wrist.py [--src out/step33/straight] [--out out/step33/addon] [gun ..]      build_step33.py runs it at its end
  --src  the straight guns as they were built; build_step33.py keeps them there. Never bend a bent one again
PC only: the hand comes out of CS2's own clips (out/ov_warfare/gunfit/work). Level: computed; first person only in CS2. AI-generated (Claude) for skink52."""
import argparse, json, os, sys
import numpy as np
from numba import njit, prange
from scipy import ndimage as nd
from scipy.interpolate import PchipInterpolator as Pch
from scipy.optimize import minimize
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path[:0] = ['D:/work/twbig/guns/pc', os.path.join(PROJ, '..', '..', 'tools', 'weapons')]
GUNS = ('lee_enfield', 'gewehr98', 'mondragon_m1908', 'winchester_1907'); LOD = ('', '_lod1', '_lod2', '_lod3')
X0 = dict(lee_enfield=-1.9, gewehr98=-2.0, mondragon_m1908=-2.0, winchester_1907=-2.6)      # in front of this nothing moves
KN = np.array([0, -.5, -1.1, -1.7, -2.3, -3.0, -3.7, -4.5, -5.3, -6.1, -7.0, -8.0, -9.2, -12.5])          # knots behind X0; the last two hold the butt
HOLD = dict(mondragon_m1908=(-1.05, -3.5, -4.5), winchester_1907=(-1.6, -2.9, -3.9))      # z above which the wood stays, from x .. to x
BUTT = dict(lee_enfield=1.3, gewehr98=2.2, mondragon_m1908=2.0, winchester_1907=1.25)      # u: how far the butt comes down with it
SIDE = dict(winchester_1907=.6)      # how stiff the line is sideways (.02 for the others): the steel tang on top shows every swing. Seen in CS2 on 26 Dec 2026 without this and without HOLD: the tang a bent S, a dark hollow under the receiver
THICK, WIDE, HIDE = .95, .66, .12      # half height across the wood, half width, and how deep the skin may lie in the wood (unseen). 25 Dec 2026, skink52: "the thin wood used as the gun handle looks so silly"; before it was as little as .42
G = .08; LO = np.array([-9.6, -2.2, -7.2]); HI = np.array([-1.2, 2.6, .4])


@njit(parallel=True, fastmath=True)
def inside(X, A, B, C):
    o = np.zeros(len(X), np.float32)
    for i in prange(len(X)):
        s = 0.
        for k in range(len(A)):
            ax, ay, az = A[k, 0] - X[i, 0], A[k, 1] - X[i, 1], A[k, 2] - X[i, 2]; bx, by, bz = B[k, 0] - X[i, 0], B[k, 1] - X[i, 1], B[k, 2] - X[i, 2]; cx, cy, cz = C[k, 0] - X[i, 0], C[k, 1] - X[i, 1], C[k, 2] - X[i, 2]
            la, lb, lc = (ax * ax + ay * ay + az * az) ** .5, (bx * bx + by * by + bz * bz) ** .5, (cx * cx + cy * cy + cz * cz) ** .5
            s += np.arctan2(ax * (by * cz - bz * cy) + ay * (bz * cx - bx * cz) + az * (bx * cy - by * cx), la * lb * lc + (ax * bx + ay * by + az * bz) * lc + (bx * cx + by * cy + bz * cz) * la + (cx * ax + cy * ay + cz * az) * lb)
        o[i] = s / (2 * np.pi)
    return o


def hand_field(key):
    """signed distance into the right hand on a grid (positive inside), idle"""
    import rig as R
    c = R.Clip(key, 'idle'); T = []
    for Q, _, F, col, p in R.pose_arms([x for x in R.arms() if x[1] != (90, 90, 120)], c, 0):
        m = np.array([x.endswith('_R') for x in np.array(p.jl)[p.dom]]); T.append(Q[F[m[F].all(1)]])
    T = np.concatenate(T); T = T[(T[..., 0].max(1) > -14)]; n = np.ceil((HI - LO) / G).astype(int); g = np.stack(np.meshgrid(*[LO[i] + G * np.arange(n[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    I = (inside(g, T[:, 0].copy(), T[:, 1].copy(), T[:, 2].copy()) > .5).reshape(n); return nd.distance_transform_edt(I) * G - nd.distance_transform_edt(~I) * G


def depth(S, P): return nd.map_coordinates(S, ((P - LO) / G).T, order=1, mode='nearest')


def comps(P, F):
    n = len(P); k = np.unique(np.round(P, 3), axis=0, return_inverse=True)[1].ravel(); e = k[F]; m = k.max() + 1
    c = connected_components(coo_matrix((np.ones(len(F) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 2]])), shape=(m, m)), directed=False)[1]; return c[k]


def stock_of(P, F, x0):
    """vertices of the pieces that go with the wood: the big pieces of the stock behind x0, and every small piece that lies on them"""
    c = comps(P, F); lo = np.full((c.max() + 1, 3), 9e9); hi = -lo; np.minimum.at(lo, c, P); np.maximum.at(hi, c, P)
    wood = np.where((hi[:, 0] - lo[:, 0] > 6) & (lo[:, 0] < x0 - 8) & (hi[:, 2] - lo[:, 2] > 2.5))[0]; W = np.isin(c, wood)
    near = (lo[:, 0] < x0) & (hi[:, 0] < x0 + .5) & (lo[:, 2] + hi[:, 2] < -1.4)      # screws, plates, tangs; the metal over the wood stays
    near |= (lo[:, 0] < x0) & (hi[:, 0] < x0 + 2) & (hi[:, 0] > x0 + 1.5) & (hi[:, 2] < -.2) & (lo[:, 2] > -1.7) & (hi[:, 1] - lo[:, 1] < .8)      # the tang of the Gewehr 98
    return W, W | near[c], wood


def sections(P, F):
    """centre and half size of the wood at stations behind x0"""
    xs = np.arange(-14, -.9, .2); R = []
    A = P[F]
    for x in xs:
        d = A[:, :, 0] - x; k = (d.min(1) < 0) & (d.max(1) > 0); q = []
        for i, j in ((0, 1), (1, 2), (2, 0)):
            a, b = d[k][:, i], d[k][:, j]; s = (a < 0) != (b < 0); t = (a[s] / (a[s] - b[s]))[:, None]; q.append(A[k][s][:, i] * (1 - t) + A[k][s][:, j] * t)
        q = np.concatenate(q); R.append([np.nan] * 4 if len(q) < 6 else [(q[:, 1].min() + q[:, 1].max()) / 2, (q[:, 2].min() + q[:, 2].max()) / 2, (q[:, 1].max() - q[:, 1].min()) / 2, (q[:, 2].max() - q[:, 2].min()) / 2])
    R = np.array(R); ok = ~np.isnan(R[:, 0]); return lambda x: np.stack([np.interp(x, xs[ok], R[ok, i]) for i in range(4)], -1)


class Bend:
    hold = None
    def __init__(s, x0, sec, v): s.x0, s.sec = x0, sec; s.k = x0 + KN; s.v = np.asarray(v).reshape(4, -1); s.f = [Pch(s.k[::-1], np.r_[0 if i < 2 else 1, s.v[i]][::-1]) for i in range(4)]
    def at(s, x): x = np.clip(x, s.k[-1], s.x0); return np.stack([f(x) for f in s.f], -1)
    def __call__(s, P):
        b = s.at(P[:, 0]); c = s.sec(np.minimum(P[:, 0], s.x0)); Q = P.copy(); Q[:, 1] = c[:, 0] + b[:, 0] + (P[:, 1] - c[:, 0]) * b[:, 2]; Q[:, 2] = c[:, 1] + b[:, 1] + (P[:, 2] - c[:, 1]) * b[:, 3]
        if s.hold:        # the wood that carries the receiver stays where it touches it; the bend grows downwards, and to the full behind the receiver
            st = lambda t: (lambda u: u * u * (3 - 2 * u))(np.clip(t, 0, 1)); z, x1, x2 = s.hold; k = st((x1 - P[:, 0]) / (x1 - x2)); w = k + (1 - k) * st((z - P[:, 2]) / 1.3); Q = P + (Q - P) * w[:, None]
        return Q


def solve(S, sec, x0, n):
    """the wrist keeps its real thickness, measured across the wood and not straight down: the top line passes under the web of the hand, the bottom line fills the hollow the pistol grip leaves"""
    xs = np.arange(-9, x0 - .05, .15); r = np.sqrt((np.arange(6) + .5) / 6); t = np.linspace(0, 2 * np.pi, 24, endpoint=False); e = 2 / 2.6; sg = lambda a: np.sign(a) * np.abs(a) ** e
    U = np.stack([(r[:, None] * sg(np.cos(t))).ravel(), (r[:, None] * sg(np.sin(t))).ravel()], -1); C = sec(xs); m = len(KN) - 1; X = np.repeat(xs, len(U)); xx = np.linspace(x0 - 13, x0, 90); CC = sec(xx); g = lambda a: np.gradient(a, xx)
    k = (S > 0).any(1)[int((-6.5 - LO[0]) / G):int((-4 - LO[0]) / G)].any(0); FLOOR = LO[2] + G * np.argmax(k) + .1      # the lower edge of the hand
    def cost(v, full=False):
        b = Bend(x0, sec, v).at(xs); w, h = C[:, 2] * b[:, 2], C[:, 3] * b[:, 3]; y = (C[:, 0] + b[:, 0])[:, None] + U[None, :, 0] * w[:, None]; z = (C[:, 1] + b[:, 1])[:, None] + U[None, :, 1] * h[:, None]
        d = np.maximum(depth(S, np.stack([X, y.ravel(), z.ravel()], -1)) - HIDE, 0).reshape(y.shape)
        if full: return d.max(1) + HIDE * (d.max(1) > 0)
        a = Bend(x0, sec, v).at(xx); w, h = CC[:, 2] * a[:, 2], CC[:, 3] * a[:, 3]; mid = CC[:, 1] + a[:, 1]; top, low = mid + h, mid - h; real = h / np.sqrt(1 + g(mid) ** 2)
        return (100 * (d ** 1.5 * (C[:, 2] * C[:, 3])[:, None]).mean() + ((.02 + .25 * (xx < x0 - 3)) * (g(g(top)) ** 2 + g(g(low)) ** 2)).mean() + SIDE.get(n, .02) * (g(g(CC[:, 0] + a[:, 0])) ** 2).mean() + 60 * (np.maximum(WIDE - w, 0) ** 2).mean() + 40 * (np.maximum(THICK - real, 0) ** 2).mean()
                + 1.5 * (np.maximum(g(top) - 1.1, 0) ** 2).mean() + 3 * (np.maximum(np.abs(g(mid)) - 1.25, 0) ** 2).mean() + .03 * (np.maximum(real - 1.35 * np.maximum(CC[:, 3], THICK), 0) ** 2).mean() + .06 * (a[:, 0] ** 2).mean() + .02 * ((a[:, 2] - 1) ** 2).mean()
                + 60 * (np.maximum(top - CC[:, 1] - CC[:, 3], 0) ** 2).mean() + .3 * ((a[:, 3] - 1) ** 2 * (xx < x0 - 6)).mean() + 8 * (np.maximum(FLOOR - low, 0) ** 2 * (xx > x0 - 6)).mean() + 3 * (np.maximum(-g(low), 0) ** 2 * (xx > x0 - 10)).mean() + 6 * (np.maximum(-g(top) - .06, 0) ** 2).mean())      # not above the old line, not below the hand, no belly and no hump behind it
    z0 = BUTT[n]; z = np.r_[np.zeros(m), np.interp(KN[1:], [-12.5, -5, -3, -1, 0], [-z0, -1.2, -1.3, -.5, 0]), np.ones(m), np.interp(KN[1:], [-12.5, -5, -3, -1, 0], [1, 1.1, 1.4, 1.1, 1])]; z[m - 2:m] = 0
    bd = [(-.5, .5)] * (m - 2) + [(0, 0)] * 2 + [(-3.0, .1)] * (m - 2) + [(-z0 - .9, -z0 * .85), (-z0 - .02, -z0 + .02)] + [(.8, 1.3)] * m + [(.8, 2.2)] * (m - 2) + [(.95, 1.05)] * 2
    q = minimize(cost, z, method='L-BFGS-B', bounds=bd, options=dict(maxiter=900, maxfun=150000)); f0 = cost(np.r_[np.zeros(2 * m), np.ones(2 * m)], True); f1 = cost(q.x, True)
    a = Bend(x0, sec, q.x).at(xx); h = CC[:, 3] * a[:, 3] / np.sqrt(1 + g(CC[:, 1] + a[:, 1]) ** 2); print('  %s: hand in the wood at most %.2f -> %.2f (section model), wrist %.2f high (at x %.1f), %.2f wide at its thinnest, cost %.4f' % (n, f0.max(), f1.max(), 2 * h.min(), xx[h.argmin()], 2 * (CC[:, 2] * a[:, 2]).min(), q.fun)); return q.x


def bend_file(src, dst, B, x0, wo):
    import dmx
    d = dmx.DMX.load(src); vd = [e for e in d.elements if e.type == 'DmeVertexData'][0]; P = np.array(vd.get('position$0'), float); Pi = np.array(vd.get('position$0Indices')); N = np.array(vd.get('normal$0'), float); Ni = np.array(vd.get('normal$0Indices'))
    F = Pi[np.concatenate([np.array(e.get('faces'), np.int64).reshape(-1, 4)[:, :3] for e in d.elements if e.type == 'DmeFaceSet'])]; R = P - wo; _, mv, _ = stock_of(R, F, x0)
    jt = [e for e in d.elements if e.type == 'DmeJoint']; names = [e.name for e in jt]; Q = R.copy(); Q[mv] = B(R[mv])
    # normals: the inverse transpose of the bend's own slope at each corner; a normal is written once per position and old normal
    k = mv[Pi]; key = np.unique(np.stack([Ni, np.where(k, Pi, -1)], -1), axis=0, return_inverse=True); u, inv = key[0], key[1].ravel(); M = N[u[:, 0]].copy(); a = u[:, 1] >= 0; p = R[u[a, 1]]; h = 1e-3
    J = np.stack([(B(p + h * np.eye(3)[i]) - B(p - h * np.eye(3)[i])) / (2 * h) for i in range(3)], -1); m = np.einsum('vji,vj->vi', np.linalg.inv(J), M[a]); M[a] = m / np.linalg.norm(m, axis=1, keepdims=True)
    vd.set('position$0', vd.attr('position$0')[1], [tuple(map(float, v)) for v in Q + wo]); vd.set('normal$0', vd.attr('normal$0')[1], [tuple(map(float, v)) for v in M]); vd.set('normal$0Indices', vd.attr('normal$0Indices')[1], [int(v) for v in inv])
    os.makedirs(os.path.dirname(dst), exist_ok=True); d.save(dst); return int(mv.sum()), len(P), float(np.abs(Q - R).max())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('guns', nargs='*'); ap.add_argument('--src', default=PROJ + '/out/step33/straight'); ap.add_argument('--out', default=PROJ + '/out/step33/addon'); a = ap.parse_args()
    import rig as R
    J = {}
    for n in a.guns or GUNS:
        rel = 'models/weapons/ww1/%s/%s_body' % (n, n); g = R.Gun('%s/%s.dmx' % (a.src, rel)); wo = np.asarray(g.wo, float); P = np.asarray(g.rest, float); x0 = X0[n]; W, mv, wood = stock_of(P, g.p.F, x0); sec = sections(P, g.p.F[W[g.p.F].all(1)])
        moved = set(g.bone[mv]); print(n, 'wood pieces', len(wood), 'moving corners', int(mv.sum()), 'bones', moved); S = hand_field(R.KEY[n]); v = solve(S, sec, x0, n); B = Bend(x0, sec, v); B.hold = HOLD.get(n); J[n] = dict(x0=x0, knots=(x0 + KN[1:]).tolist(), left=B.v[0].round(3).tolist(), down=B.v[1].round(3).tolist(), width=B.v[2].round(3).tolist(), height=B.v[3].round(3).tolist())
        for l in LOD: print('   %s%s: %d of %d corners moved, at most %.2f' % ((n, l) + bend_file('%s/%s%s.dmx' % (a.src, rel, l), '%s/%s%s.dmx' % (a.out, rel, l), B, x0, wo)))
        print('   ', J[n])
    f = os.path.join(a.out, '..', 'bend.json'); old = json.load(open(f)) if os.path.isfile(f) else {}; json.dump({**old, **J}, open(f, 'w'), indent=1)


if __name__ == '__main__': main()
