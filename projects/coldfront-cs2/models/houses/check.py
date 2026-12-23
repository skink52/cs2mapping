"""Fails on: open or doubled edges in the shell (it may only be open on the ground), a shell turned inside out, visible back faces (needs trimesh and embreex, else
skipped), degenerate faces, parts out of bounds, UVs outside their strip or cell, faces in one plane closer than 0.5 u that overlap (z-fighting), budget; ruins also on what a player can do there (play, needs numba). python check.py [--random n]. AI-generated (Claude) for skink52."""
import sys, math
import numpy as np
from collections import defaultdict
from atlas import N, STRIPS, CELLS

LIMIT = dict(lod0=6000, lod1=4900, lod2=3600, body=2500)         # triangles of a whole house, shell included; the room behind the lit window is extra


def open_edges(m):
    E = defaultdict(int)
    for p in m.P:
        q = [tuple(np.round(v, 5) + 0.0) for v in p]
        for k in range(len(q)): E[q[k], q[(k + 1) % len(q)]] += 1
    return [(a, b, n) for (a, b), n in E.items() if (n != 1 or (b, a) not in E) and not (a[2] < 1 and b[2] < 1)]


def clip(P, Q):
    """area shared by two convex polygons in 2D"""
    out = P
    for i in range(len(Q)):
        a, b = Q[i], Q[(i + 1) % len(Q)]; e = b - a; r = []
        if len(out) < 3: return 0.0
        d = [e[0] * (p[1] - a[1]) - e[1] * (p[0] - a[0]) for p in out]
        for k in range(len(out)):
            j = (k + 1) % len(out)
            if d[k] >= 0: r.append(out[k])
            if (d[k] > 0) != (d[j] > 0) and abs(d[k] - d[j]) > 1e-12: t = d[k] / (d[k] - d[j]); r.append(out[k] + (out[j] - out[k]) * t)
        out = r
    if len(out) < 3: return 0.0
    q = np.array(out); return .5 * abs(np.dot(q[:, 0], np.roll(q[:, 1], -1)) - np.dot(q[:, 1], np.roll(q[:, 0], -1)))


def coplanar(meshes, gap=.49, minarea=3.0):
    """pairs of same-facing faces in nearly one plane, overlapping by more than minarea"""
    V, T, NN, tag = [], [], [], []
    for m in (m for m in meshes if m.P):
        v, _, _, idx = m.triangles(); n = np.cross(v[:, 1] - v[:, 0], v[:, 2] - v[:, 0]); a = np.linalg.norm(n, axis=1); ok = a > .5; V.append(v[ok]); NN.append(n[ok] / a[ok, None]); tag += [(m.tag[i] or m.layer[i], i) for i in idx[ok]]
    V, NN = np.concatenate(V), np.concatenate(NN); d = (V.mean(1) * NN).sum(1); lo, hi = V.min(1), V.max(1); order = np.lexsort((np.round(NN[:, 2], 1), np.round(NN[:, 1], 1), np.round(NN[:, 0], 1))); bad = []; B = defaultdict(list)
    for i in range(len(V)): B[tuple(np.round(NN[i] * 6).astype(int) + 0)].append(i)
    for k, ids in B.items():
        ids = np.array(ids); s = ids[np.argsort(d[ids])]
        for a in range(len(s)):
            i = s[a]; j = s[a + 1:a + 400]; j = j[d[j] - d[i] < gap + .8]
            if not len(j): continue
            j = j[(NN[j] @ NN[i] > .9995) & np.all(lo[j] < hi[i] - .05, 1) & np.all(hi[j] > lo[i] + .05, 1) | False]
            for q in j:
                if tag[i] == tag[q]: continue
                if abs((V[q].mean(0) - V[i].mean(0)) @ NN[i]) > gap: continue
                u = V[i][1] - V[i][0]; u /= np.linalg.norm(u); w = np.cross(NN[i], u); f = lambda P: np.stack([P @ u, P @ w], 1); ar = clip(list(f(V[i])), f(V[q]))
                if ar > minarea: bad.append((round(ar, 1), tag[i], tag[q], np.round(V[i].mean(0), 1).tolist()))
    return bad


def uv_ok(m):
    bad = 0
    R = {'a': [], 'b': []}
    for a, y, h, _, _ in STRIPS.values(): R[a].append((-1e9, y, 1e9, y + h))
    for a, x, y, w, h in CELLS.values(): R[a].append((x, y, x + w, y + h))
    for i, t in enumerate(m.UV):
        q = t * N; lo, hi = q.min(0), q.max(0)
        if not any(x0 - .1 <= lo[0] and y0 - .1 <= lo[1] and hi[0] <= x1 + .1 and hi[1] <= y1 + .1 for x0, y0, x1, y1 in R[m.mat[i]]): bad += 1
    return bad


def play(h, size):
    """can players use this ruin as it looks? Every doorway and breach is open upright, nobody is stuck, nobody gets up where nothing was meant to be reached,
    windows give cover, nothing on the ground catches a foot. The ways need numba, else only the measures are checked"""
    err = []; I = h['info']; kind = I['ruin']; hp = h['heap']; L, W = size; C = [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]; from house import Frame; fr = [Frame(C[w], C[(w + 1) % 4]) for w in range(4)]
    ex = [p for p in h['parts'] if p['kind'] in ('exit', 'breach') or p['kind'] == 'gap' and p['s'][1] - p['s'][0] >= 44]; laid = kind == 'laid'
    if len([p for p in ex if p['kind'] == 'exit']) != I['doors']: err.append('%d of %d doors are open' % (len([p for p in ex if p['kind'] == 'exit']), I['doors']))
    low = [w for w in I['sills'] if w[2] < 34]
    if len(low) > .12 * len(I['sills']) + 1 and I['storeys'][1] >= 112:          # a low ground floor has low windows
        err.append('%d of %d windows give no cover' % (len(low), len(I['sills'])))
    i, j = (hp.d <= .01).any(1), (hp.d <= .01).any(0); q = hp.H[np.ix_(i, j)]; s = np.hypot(np.gradient(q, hp.X[i], axis=0), np.gradient(q, hp.Y[j], axis=1))
    if (s > 1.0).mean() > .01: err.append('rubble too steep at %.0f %% of the floor' % (100 * (s > 1.0).mean()))
    try: from walker import analyse
    except ImportError: return err
    P, walk, jump, stuck, _ = analyse(h, size); inside = (np.abs(P[:, 0]) < L / 2 - 14) & (np.abs(P[:, 1]) < W / 2 - 14)
    if (stuck).sum() > 3: err.append('%d places to get stuck in, e.g. %s' % (stuck.sum(), P[stuck][0].round()))
    if not (walk & inside & (P[:, 2] < 60)).any(): err.append('nobody can walk in')
    for p in ex + [dict(p, wall=None) for p in h['parts'] if p['kind'] == 'cross_door']:
        if p['kind'] == 'gap':                                   # anywhere along it
            f = fr[p['wall']]; q = np.c_[P[:, :2], np.zeros(len(P))] - f.a; u, d = q @ f.s, q @ f.n
            if not (walk & (u > p['s'][0] + 14) & (u < p['s'][1] - 14) & (np.abs(d + 10) < 8) & (P[:, 2] < 40)).any(): err.append('gap in wall %d at %.0f: no way through upright' % (p['wall'], sum(p['s']) / 2))
            continue
        m = np.array(p['at'][:2]) if p['wall'] is None else fr[p['wall']](sum(p['s']) / 2, 0, -6)[:2]
        if p.get('blocked_by') is None and not (walk & (np.linalg.norm(P[:, :2] - m, axis=1) < 14) & (P[:, 2] < 40)).any(): err.append('%s in wall %s: no way through upright' % (p['kind'], p['wall']))
    top = P[jump][:, 2].max(); up = I['storeys'][1] - 4
    if kind == 'cut': reach = (P[jump][:, 2] > up).any(); err += ['the upper floor %s' % ('can be reached' if reach else 'cannot be reached')] if reach != I['climb'] else []
    elif laid:
        for (x0, y0, x1, y1, z), in I['ways']:
            if not (walk & (P[:, 0] > x0) & (P[:, 0] < x1) & (P[:, 1] > y0) & (P[:, 1] < y1) & (np.abs(P[:, 2] - z) < 5)).any(): err.append('the floor at %.0f is not reached on foot' % z)
    if kind not in ('cut', 'laid') and top > 122: err.append('climbs to %.0f, e.g. %s' % (top, P[jump][np.argmax(P[jump][:, 2])].round()))
    return err


def as_laid_out(h, plan, size):
    """do the walls stand where the layout put them, as high as it says, and are its gaps open?"""
    from walker import voxels, C as cell
    S, heap, _, o = voxels(h, size); bad = []; at = lambda p: S[int((p[0] - o[0]) / cell), int((p[1] - o[1]) / cell)]; solid = lambda p: float(np.flatnonzero(np.r_[at(p), 0] == 0)[0]) * 2.0
    near = lambda x, p, q: np.linalg.norm(x - p - (q - p) * np.clip((x - p) @ (q - p) / ((q - p) @ (q - p)), 0, 1))
    for p, q, hh, fallen in plan['walls']:                       # empty windows may notch a wall from 150 u up; chimneys rise above it
        p, q = np.array(p, float), np.array(q, float); l = np.linalg.norm(q - p); t = np.linspace(min(14 / l, .4), 1 - min(14 / l, .4), 7)
        for x in (p + (q - p) * u for u in t):
            if any(np.linalg.norm(x - np.array(c)) < 32 for c in h['info']['stacks']): continue
            top, want = solid(x), [k[2] for k in plan['walls'] if near(x, np.array(k[0], float), np.array(k[1], float)) < 14]
            if top > max(want) + 8 or top < min(min(want), 150) - 11: bad.append('at %s %.0f u high, the layout says %s' % (x.round().tolist(), top, sorted(set(want)))); break
    return bad


def check_ruin(h, size, eave, ridge):
    err = []; b = h['body']
    for t in sorted(set(b.tag)):
        m_ = b.select(tag=t); z_ = m_.bounds()[0][2]; oe = [e for e in open_edges(m_) if not (abs(e[0][2] - z_) < .05 and abs(e[1][2] - z_) < .05)]          # a solid may be open where it stands
        if oe: err.append('%s: %d open edges, e.g. %s' % (t, len(oe), [tuple(float(round(v, 1)) for v in p) for p in oe[0][:2]]))
    for t in sorted(set(b.tag)):
        if volume(b.select(tag=t)) <= 0: err.append('%s inside out' % t)
    q = back_faces([b, h['extra'], h['trim'][0]], size, eave + 60)
    if q and q > .006: err.append('%.1f %% of the rays meet a back face' % (100 * q))
    lo, hi = b.bounds()
    if hi[2] > eave + (110 if h['info']['ruin'] == 'laid' else ridge + 6): err.append('too high %.0f' % hi[2])
    for i, m in enumerate(h['trim']):
        l2, h2 = m.bounds() if m.P else (lo, hi)
        if max(-l2[0] - size[0] / 2, h2[0] - size[0] / 2, -l2[1] - size[1] / 2, h2[1] - size[1] / 2) > 66: err.append('sticks out')
        if h['info']['party'] and any(p and q > 6 for p, q in zip(h['info']['party'], (-l2[1] - size[1] / 2, h2[0] - size[0] / 2, h2[1] - size[1] / 2, -l2[0] - size[0] / 2))): err.append('reaches into the neighbour')
        k = b.tris() + h['extra'].tris() + m.tris()
        if k > (4000, 3400, 3100)[i] * max(1.0, 2 * (size[0] + size[1]) * eave / 414000): err.append('lod%d %d triangles' % (i, k))
    err += [] if not (uv_ok(b) + uv_ok(h['extra'])) else ['uv']; z = coplanar([b, h['trim'][0].select(tag='')])
    if z: err.append('%d coplanar, worst %s' % (len(z), sorted(z, key=lambda t: -t[0])[:2]))
    return err + play(h, size)


def volume(m):
    V, _, _, _ = m.triangles(); return float(np.einsum('ij,ij->i', V[:, 0], np.cross(V[:, 1], V[:, 2])).sum() / 6)


def back_faces(meshes, size, top, n=26, where=False):
    """share of rays from outside, at eye height, on roofs and from the gunship, that first meet the back of a face: the game would show a hole there"""
    try: import trimesh; from trimesh.ray.ray_pyembree import RayMeshIntersector
    except Exception: return None
    V = np.concatenate([m.triangles()[0] for m in meshes if m.P]); t = trimesh.Trimesh(V.reshape(-1, 3), np.arange(len(V) * 3).reshape(-1, 3), process=False); R = RayMeshIntersector(t); O, D = [], []; rg = np.random.RandomState(4)
    for k in range(10):
        a = k * .628 + .2; r = (.75 * max(size) + 160) if k % 2 else .62 * max(size) + 60; z = (64, 64, 260, 900, 64)[k % 5]; e = np.array([math.cos(a) * r, math.sin(a) * r, z]); tg = np.stack([rg.uniform(-size[0] / 2, size[0] / 2, n * n), rg.uniform(-size[1] / 2, size[1] / 2, n * n), rg.uniform(2, top, n * n)], 1); O.append(np.repeat(e[None], n * n, 0)); D.append(tg - e)
    O, D = np.concatenate(O), np.concatenate(D); D /= np.linalg.norm(D, axis=1, keepdims=True); f = R.intersects_first(O, D); h = f >= 0; N_ = np.cross(V[:, 1] - V[:, 0], V[:, 2] - V[:, 0]); bk = f[h][(N_[f[h]] * D[h]).sum(1) > 0]
    kq = [tuple(sorted(map(tuple, np.round(v, 2)))) for v in V]; from collections import Counter; cn = Counter(kq); bk = np.array([i for i in bk if cn[kq[i]] < 2], int)          # both sides drawn: fine
    if where: return bk, V
    return float(len(bk) / max(h.sum(), 1))


def check(h, size, eave, ridge, name='', zfight=True):
    if h['info'].get('state') == 'ruin': return check_ruin(h, size, eave, ridge)
    err = []; b = h['body']; oe = open_edges(b)
    if oe: err.append('%d open edges, e.g. %s' % (len(oe), oe[0]))
    v = volume(b) / (size[0] * size[1] * eave)
    if v < (.2 if h['info'].get('rooms') else .6): err.append('shell inside out or hollow: volume %.2f of the box' % v)
    for i, m in enumerate(h['trim'] if zfight else []):
        q = back_faces([b, h['extra'], m], size, eave + 60)
        if q and q > (.006, .01, .01)[i]:          # undersides that LOD1 and LOD2 leave off are a hair's breadth at their distance
            err.append('lod%d: %.1f %% of the rays meet a back face' % (i, 100 * q))
    lo, hi = b.bounds(); top = eave + (ridge if h['info']['roof'] != 'flat' else 0)
    if hi[2] > top + 3 or hi[2] < top - 8: err.append('height %.0f, wanted %.0f' % (hi[2], top))
    for m in [b] + [x for x in [h['extra']] + h['trim'] if x.P]:
        l2, h2 = m.bounds()
        if max(-l2[0] - size[0] / 2, h2[0] - size[0] / 2, -l2[1] - size[1] / 2, h2[1] - size[1] / 2) > 48: err.append('sticks out %s %s' % (l2.round(), h2.round()))
        A = [np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) if len(p) == 3 else 1 for p in m.P]
        if min(A) < 1e-4: err.append('%d degenerate faces' % sum(a < 1e-4 for a in A))
        if not np.isfinite(np.vstack(m.P)).all(): err.append('not finite')
        u = uv_ok(m)
        if u: err.append('%d faces leave their strip' % u)
    out = h['trim'][0].tris() - h['trim'][0].select(tag='inside').tris() + b.tris() + h['extra'].tris()
    for k, v in (('lod0', out), ('lod1', h['trim'][1].tris() + b.tris() if len(h['trim']) > 1 else 0), ('lod2', h['trim'][2].tris() + b.tris() if len(h['trim']) > 2 else 0), ('body', b.tris())):
        if v > LIMIT[k]: err.append('%s %d triangles' % (k, v))
    if zfight:
        for i, m in enumerate(h['trim']):
            z = coplanar([x for x in (b, h['extra'], m) if x.P])
            if z: err.append('lod%d: %d overlapping coplanar pairs, worst %s' % (i, len(z), sorted(z, key=lambda t: -t[0])[:3]))
    return err


if __name__ == '__main__':
    import hero; h = hero.market_house(); e = check(h, (230, 330), 390, 127); print('market house', e or 'ok')
