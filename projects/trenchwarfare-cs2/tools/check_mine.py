"""Checks of the new mines on the patched map itself (not on the plan): a standing player is walked through everything on a 4-u voxel grid of all solid triangles, prop hulls and clips; routes and times; lamps; how props sit; triangles.
usage: python check_mine.py <region.pkl of the patched map (mine_survey.py)> <out.json> [--quick]          about 3 minutes, 1.5 GB. AI-generated (Claude) for skink52."""
import collections, heapq, json, math, os, pickle, sys, time
import numpy as np
from numba import njit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths as MP                                    # noqa: E402
import mine_plan as P, look_lib as L                       # noqa: E402
L.ROOTS[:] = [MP.NEW, MP.ROOM] + L.ROOTS
S = 4.0; X0, X1, Y0, Y1, Z0, Z1 = -2340.0, 2340.0, -2000.0, -560.0, -412.0, 140.0
NX, NY, NZ = int((X1 - X0) / S), int((Y1 - Y0) / S), int((Z1 - Z0) / S)
SOLID = ('blend_mud', 'tw_mine_clay', 'tw_mine_roof')


@njit(cache=True)
def vox(G, T, s, x0, y0, z0):
    for t in range(len(T)):
        a, b, c = T[t, 0], T[t, 1], T[t, 2]; e1 = np.sqrt(((b - a) ** 2).sum()); e2 = np.sqrt(((c - a) ** 2).sum()); e3 = np.sqrt(((c - b) ** 2).sum()); n = int(max(e1, e2, e3) / 2.6) + 1
        for i in range(n + 1):
            for j in range(n + 1 - i):
                u, v = i / n, j / n; p = a + (b - a) * u + (c - a) * v; x, y, z = int((p[0] - x0) / s), int((p[1] - y0) / s), int(math.floor((p[2] - z0) / s))
                if 0 <= x < G.shape[0] and 0 <= y < G.shape[1] and 0 <= z < G.shape[2]: G[x, y, z] = 1


def fill(G, V_):
    """a convex body into the grid"""
    from scipy.spatial import ConvexHull
    try: h = ConvexHull(V_)
    except Exception: return
    lo, hi = V_.min(0), V_.max(0); i0 = np.maximum(((lo - [X0, Y0, Z0]) / S).astype(int), 0); i1 = np.minimum(((hi - [X0, Y0, Z0]) / S).astype(int) + 1, [NX, NY, NZ])
    if (i1 <= i0).any(): return
    g = np.stack(np.meshgrid(*[np.arange(a, b) for a, b in zip(i0, i1)], indexing='ij'), -1).reshape(-1, 3); c = (g + .5) * S + [X0, Y0, Z0]; k = (c @ h.equations[:, :3].T + h.equations[:, 3] < .4).all(1); g = g[k]; G[g[:, 0], g[:, 1], g[:, 2]] = 2


@njit(cache=True)
def stand(B, H, up):
    """for every column the cells where a man of H cells can stand: B solid under him, free above"""
    nx, ny, nz = B.shape; O = np.zeros((nx, ny, nz), np.uint8)
    for x in range(nx):
        for y in range(ny):
            f = 0
            for z in range(nz - 1, 0, -1):
                f = 0 if B[x, y, z] else f + 1
                if f >= H and B[x, y, z - 1]: O[x, y, z] = 1
    return O


@njit(cache=True)
def walk(B, O, H, up, sx, sy, sz, D):
    """Dijkstra over standing places: D = way in units from the start; a step up of `up` cells, any drop"""
    nx, ny, nz = B.shape; heap = [(0.0, sx, sy, sz)]; D[sx, sy, sz] = 0.0
    while heap:
        d, x, y, z = heapq.heappop(heap)
        if d > D[x, y, z] + 1e-3: continue
        for i in range(-1, 2):
            for j in range(-1, 2):
                if i == 0 and j == 0: continue
                a, b = x + i, y + j
                if a < 0 or b < 0 or a >= nx or b >= ny: continue
                c = -1
                for k in range(min(z + up, nz - H - 1), 0, -1):                # highest place he can step on
                    if O[a, b, k]: c = k; break
                    if k <= z and B[a, b, k]: break
                if c < 0: continue
                ok = True
                for k in range(z, max(z, c) + H):
                    if k < nz and B[x, y, k] : ok = False; break
                if not ok: continue
                for k in range(c, max(z, c) + H):
                    if k < nz and B[a, b, k]: ok = False; break
                if not ok: continue
                n = d + S * math.sqrt(i * i + j * j)
                if n < D[a, b, c] - 1e-3: D[a, b, c] = n; heapq.heappush(heap, (n, a, b, c))


def load(path):
    d = pickle.load(open(path, 'rb')); G = np.zeros((NX, NY, NZ), np.uint8); n = collections.Counter(); T = []
    for m in d['mesh']:
        if m['P'] is None: continue
        ms = ' '.join(m['mats']); lo, hi = m['lo'], m['hi']
        if hi[0] < X0 or lo[0] > X1 or hi[1] < Y0 or lo[1] > Y1: continue
        if m['ent'] is not None or m['vg'] in ('tw_mud', 'tw_craters') or m['phys'] == 'none': continue
        if 'playerclip' in ms: fill(G, m['P'].astype(float)); n['clips'] += 1
        elif any(k in ms for k in SOLID): q = m['P'][m['T']].astype(float); k = (q[..., 0].max(1) > X0) & (q[..., 0].min(1) < X1) & (q[..., 1].max(1) > Y0) & (q[..., 1].min(1) < Y1) & (q[..., 2].min(1) < Z1); T.append(q[k]); n['world triangles'] += int(k.sum())
    vox(G, np.concatenate(T), S, X0, Y0, Z0); blk = []
    for e in d['ent']:
        o = e['o']; mo = e['kv'].get('model') or ''
        if e['cls'] not in ('prop_static', 'prop_dynamic') or e['kv'].get('solid') in ('0', 'SOLID_NONE') or not (X0 < o[0] < X1 and Y0 < o[1] < Y1 and Z0 - 40 < o[2] < Z1): continue
        if e['kv'].get('targetname') == 'undergroundopen': blk.append(o); continue
        if e['vg'] == 'tw_start': continue
        R = L.rot(e['a']); sc = np.array(e['s'], float); f = L.find(mo); hs = []
        if f:
            import re
            for x in re.findall(r'filename\s*=\s*"([^"]+\.smd)"', open(f, encoding='utf-8', errors='ignore').read()):
                if 'hull' in x or 'phys' in x: q = L.find(x); hs += [L.smd(q).reshape(-1, 3)] if q else []
        else:
            b = L.bounds(mo)
            if b: hs = [np.array([[x, y, z] for x in (b[0][0], b[1][0]) for y in (b[0][1], b[1][1]) for z in (b[0][2], b[1][2])], float)]
        for h in hs: fill(G, (h * sc) @ R.T + o); n['prop hulls'] += 1
    return d, G, n, blk


def main():
    t = time.time(); d, G, n, blk = load(sys.argv[1]); print(dict(n), 'blockers taken away: %d' % len(blk), '%.0f s' % (time.time() - t), flush=True); out = dict(solid=dict(n)); w = int(16 / S)
    from scipy import ndimage as nd
    B = nd.maximum_filter(G > 0, size=(2 * w, 2 * w, 1)).astype(np.uint8); H = 18; O = stand(B, H, 4); Oc = stand(B, 14, 4); ix = lambda x, y: (int((x - X0) / S), int((y - Y0) / S))
    def place(x, y, z, r=6, O=O):
        i, j = ix(x, y); best = None
        for a in range(i - r, i + r + 1):
            for b in range(j - r, j + r + 1):
                if not (0 <= a < NX and 0 <= b < NY): continue
                for k in np.nonzero(O[a, b])[0]:
                    q = (abs(Z0 + k * S - z) > 14, math.hypot(a - i, b - j), abs(Z0 + k * S - z))
                    if best is None or q < best[0]: best = (q, (a, b, int(k)))
        return best[1] if best and not best[0][0] else None
    zt = {s: {k: None for k in P.HEADS} for s in (1, -1)}; W = {}; T = {}
    goals = {'own dugout': (2040, -1700, P.UPPER), 'own charge room': (1200, -1210, P.DEEP), 'own bomb store': (1140, -1770, P.UPPER), 'own listening post': (504, -1080, P.DEEP), 'hall floor': (150, -1420, P.DEEP), 'balcony': (150, -1880, P.DECK), 'break-in': (90, -1100, P.DEEP),
             "enemy charge room": (-1200, -1210, P.DEEP), "enemy mouth A": (-2148, -870, -72), "enemy mouth B": (-1932, -806, -72)}
    for s, sn in ((1, 'British'), (-1, 'German')):
        for hn, (x0, x1, yt, yp, t0, t1) in P.HEADS.items():
            st = place(s * (t0 + t1) / 2, yt + 26, -72, 8)
            if st is None: print('NO STANDING PLACE before mouth', sn, hn); T['%s %s' % (sn, hn)] = None; continue
            D = np.full(O.shape, 1e9, np.float32); walk(B, O, H, 4, *st, D); W[(s, hn)] = D; r = {}
            for g, (x, y, z) in goals.items(): p = place(s * x, y, z, 8); r[g] = None if p is None or D[p] > 1e8 else [round(float(D[p])), round(float(D[p]) / P.SPEED, 1)]
            T['%s, mouth %s' % (sn, 'A' if hn == 'E1' else 'B')] = r; print('%s mouth %s:' % (sn, hn), {k: v and '%d u, %.1f s' % tuple(v) for k, v in r.items()}, flush=True)
    out['routes'] = T
    # how much of every room is reached standing, and what is not
    cov = {}; D = np.minimum.reduce(list(W.values())) if W else None; gone = []
    for nm, r in P.rooms().items():
        i0, j0 = ix(r[0], r[1]); i1, j1 = ix(r[2], r[3]); fz = np.array([[P.floor_at(r, X0 + (i + .5) * S, Y0 + (j + .5) * S, -70) for j in range(j0, j1)] for i in range(i0, i1)]); near = np.abs(Z0 + np.arange(NZ) * S - fz[..., None] - 4) < 15; a = ((O[i0:i1, j0:j1] > 0) & near).any(2); b = ((D[i0:i1, j0:j1] < 1e8) & near).any(2); cov[nm] = dict(standing=int(a.sum() * 16), reached=int((a & b).sum() * 16), of_floor=round(float(b.mean()), 2)); q = np.argwhere(a & ~b)
        if len(q) > 30: gone.append((nm, len(q) * 16, [round(X0 + (i0 + q[:, 0].mean()) * S), round(Y0 + (j0 + q[:, 1].mean()) * S)]))
    out['rooms'] = cov; out['pockets'] = gone; bad = [k for k, v in cov.items() if v['reached'] < .5 * v['standing']]; print('rooms not reached standing:', bad or 'none', '; standing room nobody reaches:', gone or 'none'); print('share of the floor a standing man can use:', {k: v['of_floor'] for k, v in cov.items() if "'" not in k})
    # ---- lamps: is every place where a man can stand lit, how many lamps reach it, does one reach the grass
    E = [e for e in d['ent'] if e['cls'] == 'light_omni2' and e['vg'] == 'tw_mine']; Lp = np.array([[*e['o'], float(e['kv']['range'])] for e in E]); shw = np.array([e['kv'].get('castshadows') == '1' for e in E]); q = np.argwhere(D[..., :80] < 1e8)[::23]; Q = q * S + [X0 + 2, Y0 + 2, Z0]; Q = Q[(Q[:, 1] < -1040) & (Q[:, 2] < -100)]; dark, many, shm, tot, worst = 0, 0, 0, 0, []
    for p in Q:
        e = p + [0, 0, 40]; v = Lp[:, :3] - e; r = np.linalg.norm(v, axis=1); k = np.nonzero(r < Lp[:, 3])[0]; hit = 0; many = max(many, len(k)); shm = max(shm, int(shw[k].sum()))
        for i in k:
            n_ = int(r[i] / 6) + 1; pts = e + v[i] * np.linspace(.05, .94, n_)[:, None]; g = np.floor((pts - [X0, Y0, Z0]) / S).astype(int); g = g[(g >= 0).all(1) & (g < [NX, NY, NZ]).all(1)]
            if not (G[g[:, 0], g[:, 1], g[:, 2]] == 1).any(): hit = 1; break
        tot += 1; dark += 1 - hit
        if not hit: worst.append(p[:2])
    top = [m for m in d['mesh'] if m['P'] is not None and m['ent'] is None and any('blend_mud' in x for x in m['mats']) and m['vg'] == 'tw_gen']; Tp = np.concatenate([m['P'][m['T']] for m in top]).reshape(-1, 3); Tp = Tp[(np.abs(Tp[:, 0]) < 2400) & (Tp[:, 1] < -800) & (Tp[:, 1] > -2200)]; leak = []
    cuts = [((x0 + x1) / 2 * sg, (yt + yp) / 2) for x0, x1, yt, yp, _, _ in P.HEADS.values() for sg in (1, -1)] + [(0, -1632)]
    for l, e in zip(Lp, E):
        if min(math.hypot(l[0] - a, l[1] - b) for a, b in cuts) < 230: continue
        if e['kv'].get('castshadows') == '1': continue
        k = Tp[:, 2] > l[2] + 40; m_ = np.linalg.norm(Tp[k] - l[:3], axis=1).min(); leak += [[round(v) for v in l]] if m_ < l[3] else []
    out['lamps'] = dict(n=len(E), with_shadow=int(shw.sum()), dark_share=round(dark / max(tot, 1), 3), most_in_one_place=many, most_with_shadow=shm, reaching_the_grass=leak); print('lamps:', out['lamps'])
    if worst: w_ = np.array(worst); h_, xe, ye = np.histogram2d(np.abs(w_[:, 0]), w_[:, 1], bins=(24, 12)); i_ = np.dstack(np.unravel_index(np.argsort(-h_.ravel())[:5], h_.shape))[0]; print('  darkest places:', [(round(xe[a]), round(ye[b]), int(h_[a, b])) for a, b in i_])
    # ---- props: does everything on the floor sit on it
    import mine_dress as MD; fl = [m for m in d['mesh'] if m['vg'] == 'tw_mine' and any('clay' in x for x in m['mats'])]; T_ = np.concatenate([m['P'][m['T']] for m in fl]).astype(float); n_ = np.cross(T_[:, 1] - T_[:, 0], T_[:, 2] - T_[:, 0]); T_ = T_[n_[:, 2] > .6 * np.linalg.norm(n_, axis=1)]; Zf = L.Zs(T_); rows = []; hang = ('mine_lag', 'mine_crumbs', 'mine_cable', 'mine_pipe', 'tl_lantern', 'mine_bulb', 'tk_mine', 'mine_frame', 'mine_head', 'mine_deck', 'mine_hall', 'mine_set', 'mine_blocker', 'revet')
    for e in d['ent']:
        if e['vg'] != 'tw_mine' or not e['cls'].startswith('prop_'): continue
        n0 = (e['kv'].get('model') or '').split('/')[-1][:-5]; t_ = L.tris_of(e['kv']['model']); 
        if t_ is None: rows.append((n0, e, None, None)); continue
        v = (t_.reshape(-1, 3) * e['s']) @ L.rot(e['a']).T + e['o']; rows.append((n0, e, v.min(0), v.max(0)))
    bad, nofile, cnt = [], [], 0
    for n0, e, lo, hi in rows:
        if lo is None: nofile.append(n0); continue
        if n0.startswith(hang): continue
        cnt += 1; c = (lo + hi) / 2; z_ = [Zf.at(x, y)[0] for x in np.linspace(lo[0] * .8 + c[0] * .2, hi[0] * .8 + c[0] * .2, 3) for y in np.linspace(lo[1] * .8 + c[1] * .2, hi[1] * .8 + c[1] * .2, 3)]; z_ = [float(v[np.abs(v - lo[2]).argmin()]) for v in z_ if len(v)]; gap = lo[2] - (min(z_, key=lambda v: abs(v - lo[2])) if z_ else -9999)
        if -9 < gap < 1.6: continue
        on = [q for q in rows if q[1] is not e and q[2] is not None and (q[2][:2] < c[:2] + 4).all() and (q[3][:2] > c[:2] - 4).all() and (q[2][2] - 2 < lo[2] < q[3][2] + 1.5)]
        if not on: bad.append((n0, [round(v) for v in e['o']], round(gap, 1)))
    out['props'] = dict(checked=cnt, floating_or_buried=bad, no_model_file=sorted(set(nofile))); print('props on floors and on each other: %d looked at, %d wrong %s; no file: %s' % (cnt, len(bad), bad[:20], sorted(set(nofile))))
    J = json.load(open(os.path.join(os.path.dirname(MP.NEW), 'models.json'))); tr = collections.Counter(); tl = collections.Counter()
    for n0, e, lo, hi in rows: t_ = J[n0]['tris'] if n0 in J else [len(L.tris_of(e['kv']['model']))] if lo is not None else [0]; tr[n0] += t_[0]; tl[n0] += t_[-1]
    wt = sum(len(m['T']) for m in d['mesh'] if m['vg'] == 'tw_mine' and any('tw_mine' in x or 'water' in x for x in m['mats'])); out['triangles'] = dict(world=int(wt), props_nearest=int(sum(tr.values())), props_far=int(sum(tl.values())), props=len(rows), biggest=tr.most_common(8)); print('triangles:', out['triangles'])
    # narrowest place on the way, per route pair of mouths: the widest box that still gets through
    wid = {}
    for half in (18, 22, 26, 30, 34, 38, 44):
        Bw = nd.maximum_filter(G > 0, size=(int(2 * half / S), int(2 * half / S), 1)).astype(np.uint8); Ow = stand(Bw, H, 4); st = place(2148, -870, -72, 10, Ow)
        if st is None: break
        Dw = np.full(O.shape, 1e9, np.float32); walk(Bw, Ow, H, 4, *st, Dw); ok = {}
        for g, (x, y, z) in (('hall floor', goals['hall floor']), ('balcony', goals['balcony']), ('break-in', goals['break-in']), ('own charge room', goals['own charge room']), ('enemy mouth A', goals['enemy mouth A']), ('own listening post', goals['own listening post'])): p = place(x, y, z, 10, Ow); ok[g] = bool(p is not None and Dw[p] < 1e8)
        wid[2 * half] = ok; print('a box %d wide, 72 high from British mouth A:' % (2 * half), [k for k, v in ok.items() if v])
    out['width'] = wid
    json.dump(out, open(sys.argv[2], 'w'), indent=1); np.savez_compressed(os.path.splitext(sys.argv[2])[0] + '.npz', D=(D[..., :80] if D is not None else 0), G=np.packbits(G > 0), shape=G.shape); print('%.0f s' % (time.time() - t))


if __name__ == '__main__': main()
