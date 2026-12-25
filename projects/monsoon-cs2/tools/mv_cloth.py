"""mg_monsoon: a flag's motion in the wind, worked out once and kept as a looping bone animation (playtest 10, skink52: "flags aren't dynamic props, where they could be").

    simulate(W, H, ...) -> (frames, nu, nv, 3) positions of a cloth hung on its left edge, x = away from the pole, y = across, z = up; frame 0 follows the last one
    frames(P)           -> position and axes of every node (x along the fly, y the cloth's normal, z up the cloth)
    dump(P, ...)        -> bone nodes on a coarse grid as (positions, rotation matrices)

Why not CS2's own cloth: it runs on every player's PC for every flag in view, the wind of env_wind does not reach a prop in every build, and nobody here could test it before
the upload. A baked loop costs what the capture animation cost already (a prop_dynamic plays one sequence) and looks the same for everyone. Pure numpy: a sheet of mass
points with stretch, shear and bend limits (position based dynamics), air drag per face against a gusty wind, 240 steps a second. AI-generated (Claude) for skink52.
"""
import math
import numpy as np

G = 386.0                     # u/s2 (an u is an inch)


def _wind(t, T, base, gust, seed):
    """wind speed along +x, across and up at time t: slow gusts whose periods fit the loop T"""
    r = np.random.RandomState(seed); w = np.array([base, 0.0, 0.0])
    for k, a in ((1, 1.0), (2, 0.7), (3, 0.5), (5, 0.35)):
        p = r.uniform(0, 6.283, 3); s = 2 * math.pi * k * t / T; w = w + a * gust * np.array([math.sin(s + p[0]), 0.62 * math.sin(s + p[1]), 0.28 * math.sin(s + p[2])])
    return w


def simulate(W=140.0, H=90.0, nu=29, nv=19, T=5.0, fps=30, base=330.0, gust=76.0, seed=5, warm=6.0, sub=8, it=14, drag=0.075, damp=0.35, fade=1.2):
    U, V = np.meshgrid(np.linspace(0, W, nu), np.linspace(0, H, nv), indexing='ij'); X = np.stack([U, 1.5 * np.sin(U * 0.06), V], -1); X[..., 2] -= 0.10 * U; O = X.copy(); du, dv = W / (nu - 1), H / (nv - 1)
    pin = np.zeros((nu, nv), bool); pin[0, 0] = pin[0, -1] = True; pin[0, ::3] = True; hold = X[pin].copy(); hold[:, 0] = 0.0; hold[:, 1] = 0.0; hold[:, 2] = V[pin]
    im = np.where(pin, 0.0, 1.0)[..., None]; dt = 1.0 / (fps * sub); n = int((warm + T + fade) * fps); keep = []
    L = [((slice(0, -1), slice(None)), (slice(1, None), slice(None)), du, 1.0), ((slice(None), slice(0, -1)), (slice(None), slice(1, None)), dv, 1.0),
         ((slice(0, -1), slice(0, -1)), (slice(1, None), slice(1, None)), math.hypot(du, dv), 0.35), ((slice(1, None), slice(0, -1)), (slice(0, -1), slice(1, None)), math.hypot(du, dv), 0.35),
         ((slice(0, -2), slice(None)), (slice(2, None), slice(None)), 2 * du, 0.04), ((slice(None), slice(0, -2)), (slice(None), slice(2, None)), 2 * dv, 0.05)]
    r = np.random.RandomState(seed + 1); ph = r.uniform(0, 6.283, (4, 3))
    for f in range(n):
        for s in range(sub):
            t = (f + s / sub) / fps; w = _wind(t, T, base, gust, seed); v = (X - O) / dt
            # the wind over the sheet is not even: eddies shed at the pole run down it with the wind
            e = sum(a * np.sin(k * U - k * base * 0.92 * t + ph[i, 0]) * np.cos(q * V + ph[i, 1]) for i, (a, k, q) in enumerate(((40.0, 0.045, 0.012), (30.0, 0.083, 0.021), (18.0, 0.15, 0.035), (10.0, 0.24, 0.05))))
            air = np.broadcast_to(w, X.shape).copy(); air[..., 1] += e
            tu = np.gradient(X, axis=0); tv = np.gradient(X, axis=1); nn = np.cross(tu, tv); nn /= np.maximum(np.linalg.norm(nn, axis=-1, keepdims=True), 1e-6); rel = air - v
            a = nn * (rel * nn).sum(-1, keepdims=True) * np.abs((rel * nn).sum(-1, keepdims=True)) * drag + rel * 0.55; a[..., 2] -= G
            N = X + (X - O) * (1 - damp * dt) + a * dt * dt * im; O = X; X = N
            for _ in range(it):
                D = np.zeros_like(X); C = np.zeros(X.shape[:2] + (1,))
                for a_, b_, l0, k in L:
                    d = X[b_] - X[a_]; l = np.maximum(np.linalg.norm(d, axis=-1, keepdims=True), 1e-6); wa, wb = im[a_], im[b_]; q = d * (k * (l - l0) / l / np.maximum(wa + wb, 1e-6))
                    if k < 0.1: q = np.where(l < l0, q, 0.0)
                    D[a_] += q * wa; D[b_] -= q * wb; C[a_] += 1.0 * (k >= 0.1) + 0.15 * (k < 0.1); C[b_] += 1.0 * (k >= 0.1) + 0.15 * (k < 0.1)
                X = X + 1.7 * D / np.maximum(C, 1.0); X[pin] = hold
        if f >= warm * fps: keep.append(X.copy())
    P = np.array(keep); m = int(T * fps); k = len(P) - m; out = P[:m].copy()               # the loop: its first `fade` seconds come out of what followed the last frame
    for i in range(k): q = (i + 0.5) / k; q = q * q * (3 - 2 * q); out[i] = P[m + i] * (1 - q) + P[i] * q
    return out


def frames(P):
    """(F, a, b, 3) nodes -> rotation matrices (F, a, b, 3, 3), columns x (fly), y (normal), z"""
    x = np.gradient(P, axis=1); x /= np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-6); z = np.gradient(P, axis=2); y = np.cross(z, x); y /= np.maximum(np.linalg.norm(y, axis=-1, keepdims=True), 1e-6)
    return np.stack([x, y, np.cross(x, y)], -1)


def grid(P, bu, bv):
    """the bone nodes: every ((nu-1)/(bu-1))-th column and row, with the axes of the smoothed full sheet"""
    iu = np.round(np.linspace(0, P.shape[1] - 1, bu)).astype(int); iv = np.round(np.linspace(0, P.shape[2] - 1, bv)).astype(int); R = frames(P)
    return P[:, iu][:, :, iv], R[:, iu][:, :, iv], iu, iv


def euler(R):
    """rotation matrices (..., 3, 3) -> SMD angles (rx, ry, rz) in radians, R = Rz Ry Rx"""
    ry = -np.arcsin(np.clip(R[..., 2, 0], -1, 1)); return np.stack([np.arctan2(R[..., 2, 1], R[..., 2, 2]), ry, np.arctan2(R[..., 1, 0], R[..., 0, 0])], -1)


if __name__ == '__main__':
    import sys, time
    t = time.time(); P = simulate(); print('%d frames in %.0f s; stretch of the head %.3f, fly droop %.1f..%.1f, across %.1f..%.1f' % (len(P), time.time() - t, np.linalg.norm(np.diff(P[:, :, -1], axis=1), axis=-1).sum(1).max() / 140.0,
        (P[:, -1, -1, 2] - 90).min(), (P[:, -1, -1, 2] - 90).max(), P[..., 1].min(), P[..., 1].max())); v = np.linalg.norm(np.diff(P, axis=0), axis=-1); j = np.linalg.norm(P[0] - P[-1], axis=-1); print('step per frame max %.2f mean %.2f, over the seam max %.2f mean %.2f' % (v.max(), v.mean(), j.max(), j.mean()))
    if len(sys.argv) > 1: np.save(sys.argv[1], P)
