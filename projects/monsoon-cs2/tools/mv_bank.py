"""mg_monsoon: the earth bank under the PAVN palisade (playtest 10, skink52: "the dirt mound that leads to the bamboo fence around the PAVN base doesnt blend well to the
ground mesh outside of it").

    build(W, pts, crest, seed) -> reach (u from the wall's line to the bank's foot, per point)

Cause: one fixed section (a 30-degree plane, 30 u under the ground) was swept along the wall at the height of the ground UNDER the wall. Where the ground falls away outside,
the plane ran on for up to 141 u and met the terrain in a straight, hard line, in its own paint. The bank is laid over the real ground now: every row takes the terrain's
height where it lies, the slope runs out tangent to the ground at a foot that wanders, and towards the foot it takes the terrain's own paint, tint and texture place, so
nothing marks the join. Nowhere steeper than a man walks. AI-generated (Claude) for skink52.
"""
import math
import numpy as np
import layout as L

EDGE, REACH, SLOPE = 15.0, (78.0, 150.0), 0.86          # crest's outer edge; how far the slope runs out from it; its steepest (tan, terrain included)
INNER = 20.0
Q = np.array([0.0, 0.07, 0.17, 0.30, 0.45, 0.61, 0.78, 0.91, 1.0])
F = (1 - Q) ** 1.6 * (1 + 0.6 * Q)


def _h(x, y): return np.asarray(L.height(np.asarray(x, float), np.asarray(y, float)), float)


def build(W, pts, crest, seed, caps=(True, True)):
    """pts: the wall's line (outside to the right), about 16 u apart; crest(i) -> the bank's height over the ground at point i"""
    import mv_terrain as TER, mv_spoil, vmesh
    P = np.asarray(pts, float); n = len(P); k = np.arange(n)
    t = np.array([P[min(i + 3, n - 1)] - P[max(i - 3, 0)] for i in k]); t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9); N = np.stack([t[:, 1], -t[:, 0]], 1)       # outwards
    g = _h(P[:, 0], P[:, 1]); H = np.array([crest(i) for i in range(n)], float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))])
    rg = np.random.RandomState(seed); ph = rg.uniform(0, 6.28, 6); sw = lambda a, l: math.sin(1) * 0 + np.sin(s / l * 2 * math.pi + ph[a])
    fall = np.max([(_h(*(P + N * a).T) - _h(*(P + N * (a + 60.0)).T)) / 60.0 for a in (EDGE, 45.0, 75.0)], axis=0)
    reach = np.clip(H * 1.15 / np.maximum(SLOPE - np.maximum(fall, 0.0), 0.25), *REACH) * (1.0 + 0.07 * sw(0, 210.0) + 0.05 * sw(1, 83.0)) + 4.0 * sw(2, 37.0)
    off = lambda r: np.concatenate([np.tile([[-INNER, -INNER, -6.0, 6.0]], (n, 1)), EDGE + r[:, None] * Q[None]], 1)
    # inside a bend two rows would cross: a row ends where another part of the wall is nearer. The height goes by the distance to the wall, so what comes from both sides meets
    seg = P[1:] - P[:-1]; ll = (seg ** 2).sum(1); cut = np.full(n, 1e9)
    for a in np.arange(EDGE + 6.0, EDGE + REACH[1] * 1.2, 6.0):
        q = P + N * a; w = np.clip(((q[:, None] - P[None, :-1]) * seg[None]).sum(-1) / ll[None], 0, 1); d = np.linalg.norm(q[:, None] - P[None, :-1] - seg[None] * w[..., None], axis=-1).min(1); near = d < a * 0.985 - 1.0
        cut = np.minimum(cut, np.where(near, a - 4.0 - EDGE, 1e9))
    run = np.minimum(reach, np.maximum(cut, 6.0)); o = off(run); X = P[:, None, 0] + N[:, None, 0] * o; Y = P[:, None, 1] + N[:, None, 1] * o; Fr = np.interp(run[:, None] * Q[None] / reach[:, None], Q, F)
    G = _h(X, Y); m = X.shape[1]; Z = np.empty_like(X); top = g + H
    bump = lambda sd, lam: mv_spoil._n(X, Y, sd, lam)
    Z[:, 0] = np.minimum(g, G[:, 0]) - 12.0; Z[:, 1] = top - 1.0; Z[:, 2] = top; Z[:, 3] = top
    Z[:, 4:] = G[:, 4:] + (top[:, None] - 1.5 - G[:, 4:5]) * Fr
    Z[:, 4:] += (1.7 * bump(seed % 91, 52.0) + 0.8 * bump(seed % 83 + 5, 23.0))[:, 4:] * np.sin(math.pi * np.minimum(Q * 1.02, 1.0))[None]; Z[:, 4:] = np.maximum(Z[:, 4:], G[:, 4:] - 1.0); Z[:, -1] = np.where(run < reach - 1.0, Z[:, -1] - 0.4, G[:, -1] - 1.4)
    pa, ti = TER.paint(X, Y, G, cell=32.0); pa = np.array(pa, float); ti = np.array(ti, float)
    u = np.concatenate([[0, 0, 0, 0], Q]); mix = np.clip((np.concatenate([np.zeros((n, 4)), run[:, None] * Q[None] / reach[:, None]], 1) - 0.35) / 0.55, 0, 1); mix = mix * mix * (3 - 2 * mix)
    own = np.clip(0.34 + 0.24 * np.sin(X * 0.021 + ph[3]) * np.sin(Y * 0.017 + ph[4]) + 0.16 * bump(seed % 71 + 9, 40.0) - 0.22 * (u > 0) * (u < 0.35), 0.04, 0.85); pa[..., 0] = own * (1 - mix) + pa[..., 0] * mix; pa[..., 1] *= mix
    v = [(float(a), float(b), float(c)) for a, b, c in zip(X.ravel(), Y.ravel(), Z.ravel())]; f = []; ix = lambda i, j: i * m + j
    for i in range(n - 1):
        for j in range(m - 1):
            a, b, c, d = ix(i, j), ix(i, j + 1), ix(i + 1, j + 1), ix(i + 1, j)              # along = forward, j to the right: a b c d is ccw from above
            f += [[a, b, c], [a, c, d]] if abs(Z[i, j] - Z[i + 1, j + 1]) <= abs(Z[i, j + 1] - Z[i + 1, j]) else [[a, b, d], [b, c, d]]
    pv = [np.array(q) for q in v]
    for e, on, rev in ((0, caps[0], False), (n - 1, caps[1], True)):                        # the cut face at a gate
        if on:
            row = [ix(e, j) for j in range(m)]; row = row if rev else row[::-1]; f.append(row)
    uv = []
    for fc in f:
        q = np.array([v[i] for i in fc]); nn = np.cross(q[1] - q[0], q[2] - q[0]) if len(fc) == 3 else np.array([1.0, 0, 0]); nn = nn / max(np.linalg.norm(nn), 1e-9)
        uv.append([(p[0] / 256.0, -p[1] / 256.0) for p in q] if abs(nn[2]) > 0.35 else [((p[0] + p[1]) / 256.0, -p[2] / 256.0) for p in q])
    mesh = vmesh.polymesh_open(v, f, [TER.BLEND_VALLEY] * len(f), paint=pa.reshape(-1, 4), tint=ti.reshape(-1, 4), uvs=uv, smooth=50.0)
    W.solid_tris(v, f); W.view_solids.append(W.solids[-1]); W.bank_solids = getattr(W, 'bank_solids', []) + [W.solids[-1]];      # (bank_solids: mv_nearfield lays no trodden soil along its foot)
    vmesh.mesh_node(mesh, W.group, bake=True, shadows=True, smoothing=50.0)
    tri = np.array([[v[i] for i in fc] for fc in f if len(fc) == 3]); c = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]); j_ = np.tile(np.repeat(np.arange(m - 1), 2), n - 1) >= 4; nz = c[j_, 2] / np.linalg.norm(c[j_], axis=1)
    build.stats = dict(steepest=float(np.degrees(np.arccos(np.clip(nz.min(), -1, 1)))), over45=int((nz < 0.7).sum()), tris=len(tri)); return EDGE + reach


def width_at(reach, H, z):
    """u from the wall's line at which the slope stands z over the ground"""
    return EDGE + (reach - EDGE) * float(np.interp(-z / max(H, 1e-6), -F, Q))
