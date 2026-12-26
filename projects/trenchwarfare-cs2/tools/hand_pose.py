"""NOT usable for a map (seen in CS2 on 26 Dec 2026): CS2 loads its first-person clips at the main menu and ignores the ones in an addon. Kept for the measuring.
The right hand on the straight necks of the four rifles (26 Dec 2026, skink52: "the original, history-accurate stocks ... and the hand be positioned to use it correctly without clipping"). CS2's hand holds a pistol grip; here it is
turned and moved onto the neck and its fingers are laid round the wood: least squares on the distance to the gun, finger joints that only bend the way fingers do, an arm that stays an arm.
usage: python tools/hand_pose.py [gun ..]   -> <work>/<gun>.json: the hand and finger turns of the grip in the gun's frame, for hand_clips.py
PC only: reads CS2's own clips and hand model out of the installed game. Level: computed. AI-generated (Claude) for skink52."""
import json, os, sys
import numpy as np
from scipy import ndimage as nd
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Ro
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path[:0] = [HERE, 'D:/work/twbig/guns/pc']
WORK = os.environ.get('HAND_WORK', 'D:/work/trench_pt25/hand'); SRC = PROJ + '/out/step33/original'
GUNS = ('lee_enfield', 'gewehr98', 'mondragon_m1908', 'winchester_1907'); G = .08; LO = np.array([-12., -3.2, -8.]); HI = np.array([4., 3.2, 2.2])
F4 = ('index', 'middle', 'ring', 'pinky')


def field(n, body=False):
    """distance to the gun on a grid, negative inside; everything of it at rest, or only what never moves (body)"""
    f = '%s/field_%s%s.npy' % (WORK, n, '_body' if body else '')
    if os.path.isfile(f): return np.load(f)
    from bend_wrist import inside
    import rig as R
    g = R.Gun('%s/models/weapons/ww1/%s/%s_body_lod1.dmx' % (SRC, n, n)); c = R.Clip(R.KEY[n], 'idle'); P, _ = g.pose(c, 0); T = P[g.p.F[(g.bone == 'weapon_offset')[g.p.F].all(1)] if body else g.p.F]; T = T[(T[..., 0].max(1) > LO[0] - 1) & (T[..., 0].min(1) < HI[0] + 1)]
    k = np.ceil((HI - LO) / G).astype(int); X = np.stack(np.meshgrid(*[LO[i] + G * np.arange(k[i]) for i in range(3)], indexing='ij'), -1).reshape(-1, 3)
    # solid along each pair of axes: the mesh is cut at the front of the box, so rays across the gun (y) and down (z) vote with the winding number
    I = (inside(X, T[:, 0].copy(), T[:, 1].copy(), T[:, 2].copy()) > .4).reshape(k)
    V = np.zeros(k, bool); a, b, d = T[:, 0], T[:, 1], T[:, 2]; m = np.clip(np.ceil(np.maximum(np.linalg.norm(b - a, axis=1), np.linalg.norm(d - a, axis=1)) / (G * .6)).astype(int), 1, 260)
    for t in range(len(T)):      # the skin itself: thin sheets count too
        u, v = np.meshgrid(np.linspace(0, 1, m[t] + 1), np.linspace(0, 1, m[t] + 1)); q = u + v <= 1.0001; p = a[t] + (b[t] - a[t]) * u[q][:, None] + (d[t] - a[t]) * v[q][:, None]; i = np.round((p - LO) / G).astype(int); i = i[((i >= 0) & (i < k)).all(1)]; V[i[:, 0], i[:, 1], i[:, 2]] = True
    I |= V & nd.binary_erosion(nd.binary_dilation(I)); S = (nd.distance_transform_edt(~I) - nd.distance_transform_edt(I)) * G; S = S.astype(np.float32); np.save(f, S); return S


class Hand:
    """the idle grip of CS2's clip in the gun's frame, and the same with other joint turns"""
    def __init__(s, n):
        import rig as R
        s.n, s.clip = n, R.Clip(R.KEY[n], 'idle'); c = s.clip; s.b = c.bones; s.R0, s.T0 = c.hR[0], c.hT[0]; s.par = R.get(R.fpview.SKEL)['m_parentIndices']; s.h = s.b.index('hand_R'); s.e = s.b.index('arm_lower_R'); s.sh = s.b.index('armUpperShoulder_R')
        s.hand = [i for i, b in enumerate(s.b) if i == s.h or ('finger' in b and b.endswith('_R'))]; s.meshes = R.pose_arms(R.arms()[:2], c, 0); V, W, D = [], [], []
        for Q, _, _, _, p in s.meshes:      # vertices of the hand and glove, with their weights on the hand's joints; the rest hangs on the forearm
            w = np.zeros((len(Q), len(s.b))); [np.add.at(w, (np.arange(len(Q)), [s.b.index(p.jl[i]) if p.jl[i] in s.b else s.e for i in p.ids[:, k]]), p.w[:, k]) for k in range(p.ids.shape[1])]
            m = np.array([p.jl[i] in s.b and s.b.index(p.jl[i]) in s.hand for i in p.dom]); V.append(Q[m]); W.append(w[m]); D.append(w[m].argmax(1))
        s.V, s.W, s.D = np.concatenate(V), np.concatenate(W), np.concatenate(D); s.W[:, s.h] += 1 - s.W[:, s.hand].sum(1); s.W = s.W[:, s.hand]
        r = np.random.default_rng(0).permutation(len(s.V))[:2600]; s.v, s.w, s.d = s.V[r], s.W[r], s.D[r]
        j = s.b.index; s.ax = {}
        for f in F4 + ('thumb',):      # the axis a finger bends about: across the plane its bones lie in
            q = [s.T0[j('finger_%s_%d_R' % (f, i))] for i in range(3)]; a = np.cross(q[1] - q[0], q[2] - q[1]); a /= np.linalg.norm(a); u = (q[1] - q[0]) / np.linalg.norm(q[1] - q[0]); s.ax[f] = (a, np.cross(u, a), u)
        s.tip0 = s.point('index', s.R0, s.T0)
    def point(s, f, R, T): i = s.b.index('finger_%s_2_R' % f); p = s.b.index('finger_%s_1_R' % f); return T[i] + R[i] @ s.R0[i].T @ (s.T0[i] - s.T0[p]) * .8
    N = 6 + 16 + 5
    def pose(s, x):
        """joint turns and places in the gun's frame"""
        j = s.b.index; R, T = s.R0.copy(), s.T0.copy(); H = Ro.from_rotvec(x[3:6]).as_matrix(); R[s.h] = H @ s.R0[s.h]; T[s.h] = s.T0[s.h] + x[:3]; L = {}
        for k, f in enumerate(F4): a, b, _ = s.ax[f]; q = x[6 + 4 * k:]; L[j('finger_%s_0_R' % f)] = a * q[0] + b * q[1]; L[j('finger_%s_1_R' % f)] = a * q[2]; L[j('finger_%s_2_R' % f)] = a * q[3]
        a, b, u = s.ax['thumb']; q = x[22:]; L[j('finger_thumb_0_R')] = a * q[0] + b * q[1] + u * q[2]; L[j('finger_thumb_1_R')] = a * q[3]; L[j('finger_thumb_2_R')] = a * q[4]
        for i in s.hand:
            if i == s.h: continue
            p = s.par[i]; D = R[p] @ s.R0[p].T; T[i] = T[p] + D @ (s.T0[i] - s.T0[p]); R[i] = D @ (Ro.from_rotvec(L[i]).as_matrix() if i in L else np.eye(3)) @ s.R0[i]
        return R, T
    def skin(s, R, T, v=None, w=None):
        v = s.v if v is None else v; w = s.w if w is None else w; D = np.einsum('jab,jcb->jac', R[s.hand], s.R0[s.hand]); t = T[s.hand] - np.einsum('jab,jb->ja', D, s.T0[s.hand]); return np.einsum('vj,jab,vb->va', w, D, v) + w @ t
    def arm(s, R, T, el=0.):
        """shoulder stays, elbow follows; -> turns of upper and lower arm (from the old ones), the elbow, the bend of the wrist"""
        S, E, H0, H = s.T0[s.sh], s.T0[s.e], s.T0[s.h], T[s.h]; a, b = np.linalg.norm(E - S), np.linalg.norm(H0 - E); d = H - S; l = min(np.linalg.norm(d), (a + b) * .9995); u = d / np.linalg.norm(d); k = (a * a - b * b + l * l) / (2 * l); r = np.sqrt(max(a * a - k * k, 0)); q = E - S; q = q - u * (q @ u); q /= np.linalg.norm(q)
        q = Ro.from_rotvec(u * el).apply(q); E2 = S + u * k + q * r; turn = lambda p, q: Ro.align_vectors([q / np.linalg.norm(q)], [p / np.linalg.norm(p)])[0].as_matrix(); U = turn2(E - S, E2 - S); B = turn2(H0 - E, H - E2); return U, B, E2, Ro.from_matrix(R[s.h] @ s.R0[s.h].T @ B.T).as_rotvec()


def turn2(p, q):
    p, q = p / np.linalg.norm(p), q / np.linalg.norm(q); c = np.cross(p, q); d = p @ q; K = np.array([[0, -c[2], c[1]], [c[2], 0, -c[0]], [-c[1], c[0], 0]]); return np.eye(3) + K + K @ K / (1 + d)


def look(S, P): return nd.map_coordinates(S, ((P - LO) / G).T, order=1, mode='nearest')


def fit(h, S, x0):
    j = h.b.index; seg = [h.d == j('finger_%s_%d_R' % (f, i)) for f in ('middle', 'ring', 'pinky', 'thumb') for i in (1, 2)] + [h.d == h.h] + [np.isin(h.d, [j('finger_%s_0_R' % f), j('finger_%s_meta_R' % f)]) for f in ('middle', 'ring')]
    k = np.array([2.2 if i in (6, 7) else 1. for i, m in enumerate(seg) if m.sum() > 5]); seg = [np.where(m)[0] for m in seg if m.sum() > 5]; n = np.sqrt(len(h.v))
    # the thumb lies over the neck: its tip on the left of the wood, a little under the top edge there
    xs = np.arange(-6.5, -2.4, .1); up = [LO[2] + G * np.where(S[int((q - LO[0]) / G), int((0 - LO[1]) / G)] < 0)[0].max() for q in xs]; side = lambda q, z: LO[1] + G * np.where(S[int((q - LO[0]) / G), :, int((z - LO[2]) / G)] < 0)[0].max()
    k_ = int(np.argmin(np.array(up) + .12 * np.abs(xs + 4.4))); goal = np.array([xs[k_] + .4, side(xs[k_], up[k_] - .5) + .28, up[k_] - .35])
    def res(x):
        R, T = h.pose(x[:-1]); P = h.skin(R, T); d = look(S, P); _, _, E, wr = h.arm(R, T, x[-1]); a = np.linalg.norm(wr); tip = h.point('index', R, T)
        near = np.array([max(np.partition(d[m], len(m) // 12)[len(m) // 12] - .02, 0) for m in seg]); f = x[6:22].reshape(4, 4)
        th = h.point('thumb', R, T) - goal; return np.r_[th * [.12, .45, .45], np.minimum(d - .01, 0) * 40 / n * 2.2, near * k * 1.1, (tip - h.tip0) * [.35, .7, .5], wr * .25 * max(a - .45, 0) / max(a, 1e-6) * 6, x[:3] * .05, x[3:6] * .06, f[:, 0] * .10, f[:, 1] * .5, f[:, 2] * .10, f[:, 3] * .14, (f[:, 3] - .6 * f[:, 2]) * .15, np.diff(f[1:, 0]) * .35, np.diff(f[1:, 2]) * .35, x[22:25] * .10, x[25:27] * .10, x[-1] * .25]
    lim = np.r_[[4.] * 3, [1.6] * 3, np.tile([1.5, .3, 1.5, 1.1], 4), [1.3, 1.3, .8, 1.2, 1.2], .9]; q = least_squares(res, np.clip(x0, -lim * .99, lim * .99), bounds=(-lim, lim), x_scale=np.r_[[.5] * 3, [.3] * 22, [.3] * 3], diff_step=2e-3, max_nfev=70); return q.x, q.cost, res


def main():
    os.makedirs(WORK, exist_ok=True)
    for n in sys.argv[1:] or GUNS:
        S = field(n); h = Hand(n); d0 = look(S, h.skin(h.R0, h.T0)); print('%s: before, hand %.2f deep, %.1f %% of its skin inside' % (n, -d0.min(), 100 * (d0 < -.05).mean()), flush=True); best = None
        for pitch in (.1, .4, .8):
            for roll in (-.4, 0, .4):
                x = np.zeros(h.N + 1); H = Ro.from_euler('yx', [pitch, roll]).as_rotvec(); x[3:6] = H; x[:3] = (0, -.3, 1.6); r = fit(h, S, x); R, T = h.pose(r[0][:-1]); d = look(S, h.skin(R, T)); print('   start %.1f %5.1f  cost %.3f  %.2f deep  move %s  turn %s  wrist %.0f deg' % (pitch, roll, r[1], -d.min(), r[0][:3].round(2), np.degrees(r[0][3:6]).round(0), np.degrees(np.linalg.norm(h.arm(R, T, r[0][-1])[3]))), flush=True)
                if best is None or r[1] < best[1]: best = r
        x = best[0]; R, T = h.pose(x[:-1]); d = look(S, h.skin(R, T, h.V, h.W)); print('  %s: cost %.3f, %.2f deep, %.1f %% inside' % (n, best[1], -d.min(), 100 * (d < -.05).mean()), flush=True); json.dump(dict(x=x.tolist()), open('%s/%s.json' % (WORK, n), 'w'))


if __name__ == '__main__': main()
