"""Test of tools/gen/banks2.py on the layout's own river and bridges and on made-up ramps.  python test/gen/test_banks2.py [-v] [--ramps N] [--one SEED]
 1  blown_site without the generator (site_blown.json)         2  bridge_ramps one by one on the map of today; table of the step at every bridge end, today and now
 3  plan + ground + build: the whole river, rim against the real sheet, paint on both sides of the rim        4  bank on all three reaches, face and collar    5  200 made-up ramps
Limits: edge 32 u, normals of neighbours 12 degrees (not across a declared edge), rim height .5 u, rim slope 3 degrees, step 2 u on foot and 4 u for a tank, bank within 6 u of the design and not over 40 degrees.
AI-generated for skink52"""
import contextlib, importlib.util as iu, io, math, os, sys, time
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(k, '1')
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, 'tools', 'gen'))
import banks2 as B
from scipy.spatial import cKDTree
LIM = dict(edge=32.0, turn=12.0, rim=.5, slope=3.0, walk=2.0, tank=4.0, off=6.0, steep=40.0); bad = []; VERB = '-v' in sys.argv


def need(ok, text):
    if not ok: bad.append(text)
    if not ok or VERB: print(('  FAIL ' if not ok else '  ok   ') + text)


def cliff(T, x, y, r=66.0):
    """places at a quay: the design height itself drops there like a wall (town_walls stands in front of it)"""
    k = np.zeros(np.shape(x), bool)
    for a in np.arange(8) * math.pi / 4:
        for q in (r * .33, r * .67, r): u, v = x + q * math.cos(a), y + q * math.sin(a); k |= np.hypot(T(u + 8, v) - T(u - 8, v), T(u, v + 8) - T(u, v - 8)) / 16 > 1.0
    return k


def mesh_numbers(p, sheet=None, normals=None, T=None):
    """numbers of one patch: everything that can be wrong with a mesh"""
    sheet = sheet or p.sheet; T = T or (p.field.T if hasattr(p, 'field') else None); normals = normals or (lambda V: B.normals_of(T, V[:, :2])); V, F, N, K = p.V, p.F, p.N, p.K; cl = cliff(T, V[:, 0], V[:, 1]) if len(p.rim) else np.zeros(len(V), bool); A = V[F]; e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), axis=1); k3 = np.tile(K, 3); nv = len(V); u, inv, cnt = np.unique(e[:, 0].astype(np.int64) * nv + e[:, 1], return_inverse=True, return_counts=True); u = np.stack([u // nv, u % nv], 1); inv = inv.ravel(); d = V[u[:, 0]] - V[u[:, 1]]; L = np.linalg.norm(d, axis=1); ground = np.zeros(len(u), bool); ground[inv[k3 != B.WALL]] = True
    a = np.degrees(np.arccos(np.clip((N[u[:, 0]] * N[u[:, 1]]).sum(1), -1, 1))); n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); ar = np.linalg.norm(n, axis=1) / 2; fn = n / np.maximum(2 * ar[:, None], 1e-9); g = K != B.WALL
    up = (fn[g, 2] > 0).all(); alt = 2 * ar / np.maximum(np.linalg.norm(A - np.roll(A, 1, 1), axis=2).max(1), 1e-9)
    out = dict(faces=len(F), edge=L.max(), turn=a[ground & ~cl[u].any(1)].max(), cliff=int(cl.sum()), pairs=int((cnt > 2).sum()), up=bool(up), thin=alt.min(), unit=float(np.abs(np.linalg.norm(N, axis=1) - 1).max()), sum=float(np.abs(p.W[:, :3].sum(1) - 1).max()), wneg=float(-p.W.min()), nan=bool(np.isfinite(V).all() and np.isfinite(N).all()), facing=float((fn[g][:, None] * N[F[g]]).sum(-1)[~cl[F[g]].any(1)].min()))
    if len(p.rim): rk = {tuple(sorted(t)) for t in p.rim}; q = np.array([tuple(t) in rk for t in u.tolist()]); q2 = cl[u].any(1); out['edge'] = L[~q & ~q2].max(); out['edge_rim'] = L[q & ~q2].max(); rv = np.zeros(len(V), bool); rv[np.array(p.rim).ravel()] = True; q3 = rv[u].any(1); out['turn'] = a[ground & ~q3 & ~q2].max(); out['turn_rim'] = a[ground & q3 & ~q2].max(); out['edge_cliff'] = L[q2].max() if q2.any() else 0.0; out['long_cliff'] = int((L[q2] > LIM['edge']).sum())
    if len(p.rim):                                                                                     # open edges: only the rim; every one on the line of whole cells
        r = np.array(p.rim); open_ = u[cnt == 1]; rs = {tuple(sorted(t)) for t in r.tolist()}; lo = {tuple(t) for t in open_.tolist()} - rs; P = V.round(3)
        # an open edge that is no rim must have a fellow at the same place (the seam of a wall: doubled corners)
        q = np.array(sorted(lo), int).reshape(-1, 2); key = lambda q: np.sort(np.unique(P, axis=0, return_inverse=True)[1].ravel()[q], axis=1); w = key(q) if len(q) else np.zeros((0, 2), int); c = np.unique(w, axis=0, return_counts=True)[1] if len(w) else np.zeros(0); out['loose'] = int((c < 2).sum()); g32 = np.abs((V[r[:, 0], :2] + V[r[:, 1], :2]) / 64 - np.round((V[r[:, 0], :2] + V[r[:, 1], :2]) / 64)).min(1); out['loose'] += int((g32 > 1e-6).sum())
        i = np.unique(r); z = sheet(V[i, 0], V[i, 1]); out['rim'] = float(np.abs(V[i, 2] - z).max()); m = (V[r[:, 0]] + V[r[:, 1]]) / 2; cr = cl[r].any(1); out['rim_mid'] = float(np.abs(m[:, 2] - sheet(m[:, 0], m[:, 1]))[~cr].max()); nn = normals(V[i]); out['slope'] = float(np.degrees(np.arccos(np.clip((nn * N[i]).sum(1), -1, 1))).max())
        kd = cKDTree(V[i, :2]); l = V[r[:, 1], :2] - V[r[:, 0], :2]; f = [np.hypot(*(kd.query(V[r[:, 0], :2] + l * t)[0] * 0 + 1, 0)) for t in (.5,)]; h = np.hypot(*l.T); ids = kd.query_ball_point(m[:, :2], h / 2 - .05); out['tjoint'] = int(sum(len(v) > 0 for v in ids))
        sv, sf = p.skirt(); out['skirt'] = float((sv[0::2, 2] - sv[1::2, 2]).min())
        # slope of the surface itself 5 u inside the rim against the sheet there
        mm = V[r[:, 0], :2] * .5 + V[r[:, 1], :2] * .5; nl = np.stack([-l[:, 1], l[:, 0]], 1) / h[:, None]; z0, z1 = p.z(*(mm + nl * .5).T), p.z(*(mm + nl * 5.5).T); s0, s1 = sheet(*(mm + nl * .5).T), sheet(*(mm + nl * 5.5).T); dz = np.degrees(np.arctan((z1 - z0) / 5)) - np.degrees(np.arctan((s1 - s0) / 5)); fine = (z0 > -1e8) & (z1 > -1e8) & ~cr; out['slope_face'] = float(np.percentile(np.abs(dz[fine]), 99)); out['slope_max'] = float(np.abs(dz[fine]).max())
    return out


def judge(name, m, quay=False):
    need(m['edge'] <= LIM['edge'] + 1e-6 and m.get('edge_rim', 0) < 36.1, '%s: longest edge %.1f u, on the rim (cells of the sheet, 32 u in plan) %.1f' % (name, m['edge'], m.get('edge_rim', 0)) + (', %d at quay cliffs up to %.0f (the sheet has 86 there, behind the quay walls)' % (m['long_cliff'], m['edge_cliff']) if m.get('long_cliff') else '')); need(m['turn'] <= LIM['turn'], '%s: normals of neighbours turn %.1f degrees at most (at corners of the rim, which have the normals of the sheet: %.1f)' % (name, m['turn'], m.get('turn_rim', 0))); need(m['pairs'] == 0 and m.get('loose', 0) == 0 and m.get('tjoint', 0) == 0, '%s: %d edges with three faces, %d open inside, %d corners on an edge' % (name, m['pairs'], m.get('loose', 0), m.get('tjoint', 0)))
    need(m['up'] and m['thin'] > .05 and m['nan'] and m['facing'] > .5, '%s: all faces look up %s, thinnest face %.2f u, normal against face %.2f' % (name, m['up'], m['thin'], m['facing'])); need(m['unit'] < 1e-6 and m['sum'] < 1e-6 and m['wneg'] <= 0, '%s: normals of length 1, weights add up' % name)
    if 'rim' in m: need(m['rim'] < LIM['rim'] and m['rim_mid'] < LIM['rim'], '%s: rim %.3f u from the sheet (middle of edges %.3f)' % (name, m['rim'], m['rim_mid'])); need(m['slope'] < LIM['slope'] and m['slope_face'] < LIM['slope'], '%s: slope at the rim: normals %.2f, surface %.2f degrees (99 of 100), %.2f at most' % (name, m['slope'], m['slope_face'], m['slope_max'])); need(m['skirt'] > 2, '%s: skirt %.1f u under the sheet' % (name, m['skirt']))


def walk(p, f, r, n=40, low=()):
    """n random lines across a ramp, every 1 u: largest step; 5 tank tracks from the road on to the bridge: largest step under a track and largest bend of the way over 32 u"""
    b = f.rim; c = b.mean(0); R = np.hypot(*(b - c).T).max() + 60; a = r.uniform(0, 2 * math.pi, n); o = r.uniform(-.6, .6, n) * R; t = np.arange(-R, R, 1.0); d = np.stack([np.cos(a), np.sin(a)], 1); X = c + d[:, None] * t[:, None] + np.stack([-d[:, 1], d[:, 0]], 1)[:, None] * o[:, None, None]; z = p.z(X[..., 0], X[..., 1]); s = p.field.side(X[..., 0].ravel(), X[..., 1].ravel()).reshape(z.shape)
    for q, _ in p.field.low: k = B.project(X[..., 0], X[..., 1], q, None, True)[0].reshape(z.shape) < .05; z[k] = -1e9                     # on the very edge both heights are right
    c = cliff(p.field.T, X[..., 0], X[..., 1]) if p.field.ledges else np.zeros(z.shape, bool); ok = ~c[:, 1:] & (z[:, 1:] > -1e8) & (z[:, :-1] > -1e8) & (s[:, 1:] == s[:, :-1]); foot = float(np.abs(np.diff(z))[ok].max()); top = f.steep; step = bend = 0.0
    for u in np.linspace(-.8, .8, 5):
        half = max(f.A.w, 150) / 2 - 75; L = np.arange(0, f.len); v = L / f.len; w = np.clip(u * half / (f.width(v) / 2), -1, 1); q = f.place(v, w)
        for side in (-62, -42, 0, 42, 62):
            e = f.place(v, np.clip(w + side / (f.width(v) / 2), -1, 1)); e = e + B.unit(np.gradient(e, axis=0))[:1] * .5; z = p.z(e[:, 0], e[:, 1]); k = z > -1e8; z = z[k]
            if len(z) > 70: step = max(step, float(np.abs(np.diff(z)).max())); g = (z[32:] - z[:-32]) / 32; bend = max(bend, float(np.degrees(np.abs(np.arctan(g[32:]) - np.arctan(g[:-32]))).max()))
    return foot, step, bend


def joint(p, f, n=33):
    """step where the deck ends: height of the ramp .5 u outside against the deck"""
    t = np.linspace(-f.A.w / 2 + 1, f.A.w / 2 - 1, n); q = f.A.place(t) + f.A.d * .5; z = p.z(q[:, 0], q[:, 1]); return float(np.abs(z - f.A.z(t)).max())


def deck_top(b, z): return z + (.8 if b.get('tank') else 0.0)                                            # ground_bridge.stone lays its end .8 over the ground


# ------------------------------------------------------------------ made-up ramps
def made_up(seed):
    """one ramp between a bridge end and a road at a random height, angle, width and grade on rolling ground"""
    r = np.random.default_rng(seed); dz, ang, wb, wr, grade, turn = r.uniform(-60, 60), math.radians(r.uniform(0, 50)) * r.choice((-1, 1)), r.uniform(100, 500), r.uniform(100, 500), r.uniform(.09, .17), r.uniform(0, 2 * math.pi); p = r.uniform(-3000, 3000, 2); d = np.array((math.cos(turn), math.sin(turn))); e = np.array((math.cos(turn + ang), math.sin(turn + ang))); amp, wl, ph, tilt, a2 = r.uniform(0, 4), r.uniform(700, 1500), r.uniform(0, 6, 2), r.uniform(0, .02), r.uniform(0, 6)
    H = lambda x, y: amp * np.sin(x / wl * 6.28 + ph[0]) * np.cos(y / wl * 6.28 + ph[1]) + tilt * ((x - p[0]) * math.cos(a2) + (y - p[1]) * math.sin(a2)); z = float(H(*p)) + dz; A = B.End(p, d, wb, z, r.uniform(-.06, .06)); line = np.array([p, p + d * 90, p + d * 90 + e * 1400]); line = B.round_line(line, 24, 60); road = B.Road(line, wr, H, 'lane'); n = B.left(d) * wb / 2; deck = np.array([p - d * 300 - n, p - n, p + n, p - d * 300 + n]); t = time.time(); f = B.Ramp(A, road, H, grade=grade, longest=1100.0, low=[(deck, None if dz < 30 else z - 24)], most=260.0)
    F = B.Field(H, [f]); P = B.field_of(B.mesh(F, None), F)
    if not P: return None
    P = max(P, key=lambda q: len(q.F)); t = time.time() - t; m = mesh_numbers(P); foot, tank, bend = walk(P, f, r); m.update(foot=foot, tank=tank, bend=bend, joint=joint(P, f), steep=f.steep, grade=max(grade, abs(float(A.g(np.zeros(1))[0])), float(np.abs(f.B.g(np.linspace(-f.B.w / 2, f.B.w / 2, 13))).max())), seconds=t, seed=seed, len=f.len, dz=dz, ang=math.degrees(ang), capped=any('cut off' in q for q in f.notes), told=any('RED' in q for q in f.notes)); return m


def digest(P=None):
    import hashlib; h = hashlib.sha1(); [h.update(np.ascontiguousarray(a).tobytes()) for p in P or B.blown_site() for a in (p.V, p.F, p.N, p.UV, p.W, p.K)]; return h.hexdigest()


def ramps(n, job):
    M = [m for m in job.get() if m]
    M.sort(key=lambda m: m['seed']); print('\n%d made-up ramps: height -60..60, angle 0..50, widths 100..500, grade limit .09...17' % len(M)); w = lambda k, s=1: max(M, key=lambda m: s * m[k])
    for k, t, lim in (('edge', 'longest edge, u', 32), ('turn', 'normals of neighbours, degrees', 12), ('rim', 'rim against the ground, u', .5), ('slope', 'rim slope (normals), degrees', 3), ('slope_face', 'rim slope (surface), degrees', 3), ('joint', 'step at the bridge, u', 1.0), ('foot', 'step on 40 walking lines, u', 2), ('tank', 'step under 5 tank tracks, u', 4), ('bend', 'bend of a tank\'s way over 32 u, degrees', 12), ('tjoint', 'corners on an edge', 0), ('loose', 'open edges inside', 0), ('pairs', 'edges with three faces', 0)): m = w(k); need(m[k] <= lim + 1e-6, 'ramps: %s: worst %.3f (ramp %d), limit %s' % (t, m[k], m['seed'], lim)); print('  %-44s worst %7.3f  mean %7.3f  limit %s' % (t, m[k], np.mean([q[k] for q in M]), lim))
    over = [m for m in M if m['steep'] > m['grade'] * 1.03 + .002]; told = sum(m['told'] for m in over); print('  over their grade limit: %d, all at the longest length allowed (1100 u) and saying so in notes: %d' % (len(over), told)); over = [m for m in over if not m['told']]; need(len(over) == 0, 'ramps: %d over their grade limit without a word %s' % (len(over), [(m['seed'], round(m['steep'], 3), round(m['grade'], 3)) for m in over[:5]])); need(min(m['thin'] for m in M) > .05 and all(m['up'] and m['nan'] for m in M), 'ramps: thinnest face %.2f u' % min(m['thin'] for m in M)); print('  thinnest face %.2f u, mean %.0f faces, %.2f s each, longest %.0f u, shoulders cut off at 260 u: %d' % (min(m['thin'] for m in M), np.mean([m['faces'] for m in M]), np.mean([m['seconds'] for m in M]), max(m['len'] for m in M), sum(m['capped'] for m in M)))


def ends():
    """2: every bridge end, today and now (in its own process) -> rows of the table, faults"""
    bad.clear(); r = np.random.default_rng(7)
    site = load_site(); C = site.context(); C.note = lambda *a: None; rows = []; patches = B.bridge_ramps(C); H = B.many(C.ground); names = {}
    for p in patches: names.setdefault(p.key.rstrip('0123456789') if p.key[-1].isdigit() else p.key, p)
    for n, p in names.items():
        f = p.feature; b = next(q for q in C.d['bridges'] if n.startswith(q['id'])); t = np.linspace(-f.A.w / 2 + 1, f.A.w / 2 - 1, 33); q = f.A.place(t) + f.A.d; now = np.array([C.surf(*v) for v in q]); z = f.A.z(t); top = deck_top(b, B.deck_end(b, 'ab'.index(n[-1]))[2]); z1 = p.z(q[:, 0], q[:, 1]); foot, tank, bend = walk(p, f, r); low = p.field.side(*q.T) < 0; rows.append((n, np.abs(top - now).max(), np.abs(top - z1)[low].max(), 100 * (1 - low.mean()), f.len, f.steep, foot, tank, bend)); judge(n, mesh_numbers(p)); need(rows[-1][2] < 2 and foot < 2 and tank < 4, '%s: step %.2f u, on foot %.2f, tank %.2f' % (n, rows[-1][2], foot, tank))
    return rows, list(bad)


# ------------------------------------------------------------------ one patch by hand
def by_hand():
    """--cut: the way without plan() and build(): cut, lift, ground, write, for one bridge, with kerbs"""
    site = load_site(); C = site.context(); f = [f for n, f in B.ramp_features(C.d, B.Raster(C)) if n == 'farm_bridge_a'][0]
    F = B.Field(B.Raster(C), [f], B.water_level(C.d), B.near_roads(B.roads_of(C.d), [f.box])); p = B.field_of(B.mesh(F, None, None, 'hand'), F)[0]; c = f.place(np.linspace(0, 1, 9), np.full(9, .9)); p.kerbs = [np.column_stack([c, f.crown(np.linspace(0, 1, 9), np.full(9, .9))])]; n = len(C.holes); B.cut(C, p); B.lift(C, F); site.ground(C); need(len(C.holes) > n, 'cut: %d holes' % (len(C.holes) - n)); B.write(C, p, 'hand'); need(not any(h is q for h in C.holes for q in p.holes), 'write took the holes out again'); G = np.concatenate([v[0] for k, v in C.got.items() if k.startswith('ground')]); d, i = cKDTree(G[:, :2]).query(p.V[np.unique(p.rim), :2]); k = d < .01; need(k.mean() > .6 and np.abs(G[i, 2] - p.V[np.unique(p.rim), 2])[k].max() < .05, 'by hand: %d of %d corners of the rim are corners of the sheet, %.3f u apart at most' % (k.sum(), len(k), np.abs(G[i, 2] - p.V[np.unique(p.rim), 2])[k].max())); q = f.A.p + f.A.d * 20; need(abs(C.stand(*q) - p.z(*q)) < .6, 'C.stand finds the ramp: %.2f and %.2f' % (C.stand(*q), p.z(*q))); print(sorted(k for k in C.got if k.startswith('hand')))
    # the winter paint and cf_br_bank with stand-ins for what only the PC has (winter.json, the compiled vmat)
    import winter_mats as WM, ctx as X; B.register(); WM.paint_for = lambda k, s: np.asarray(s) * .5; C.gl.snow = type('Snow', (), dict(GROUND=(), paint=lambda self, c, x, y, g, tt, hh, w3, wet, tint: (w3, wet, tint)))(); B.write(C, p, 'hand2'); bl, ti, name = p.paint_; w = p.W[p.F]; k = name == B.BANK_MAT; need(k.any() and np.abs(bl[k][..., 0] - w[k][..., 1]).max() < 1e-9 and np.abs(bl[k][..., 1] - .5 * w[k][..., 2]).max() < 1e-9 and bl.min() >= 0 and bl.max() <= 1, 'bank material: %d faces, paint = (stone, snow, wet)' % k.sum())
    m = p.V[p.F]; g = (name == 'g_dirt') & (p.K == B.GROUND); near = p.rim and B.rim_distance(p, p.V)[p.F] > 62; q = g[:, None] & near; need(np.abs(bl[q][:, 1] - .5 * w[q][:, 2]).max() < 1e-6, 'ground material: snow paint follows the weights away from the rim (%d corners)' % q.sum()); return 1 if bad else 0


# ------------------------------------------------------------------ the layout
def load_site():
    s = iu.spec_from_file_location('bsite', os.path.join(ROOT, 'models', 'bridge', 'site.py')); m = iu.module_from_spec(s); s.loader.exec_module(m); return m


def main():
    t0 = time.time(); tick = lambda n: print('[%5.1f s] %s' % (time.time() - t0, n)); r = np.random.default_rng(7)
    if '--cut' in sys.argv: return by_hand()
    if '--one' in sys.argv: print(made_up(int(sys.argv[sys.argv.index('--one') + 1]))); return
    import multiprocessing as mp; n = int(sys.argv[sys.argv.index('--ramps') + 1]) if '--ramps' in sys.argv else 200; pool = mp.get_context('fork').Pool(3); two = pool.apply_async(ends); job = pool.map_async(made_up, range(n), 4)          # the made-up ramps run beside the rest
    # 1 blown bridge without the generator
    again = pool.apply_async(digest); P = B.blown_site(); same = digest(P); S = B.Site()
    for p in P: judge('blown_site', mesh_numbers(p))
    p = P[0]
    for f in p.field.feats[2:4]: foot, tank, bend = walk(p, f, r); need(foot < LIM['walk'] and tank < LIM['tank'] and joint(p, f) < 1, 'blown_site ramp: on foot %.2f, tank %.2f u, bend %.1f degrees, step at the deck %.2f u' % (foot, tank, bend, joint(p, f)))
    tick('blown_site: %d patch, %d faces' % (len(P), sum(len(p.F) for p in P)))
    site = load_site(); C = site.context(); C.note = lambda *a: None
    # 3 the whole map: lifted raster, sheet with its holes, patches
    T0 = B.Raster(C); T0.g.Z = T0.g.Z.copy(); blown = [(n, B.deck_end(next(b for b in C.d['bridges'] if b['id'] == n), e)) for n, e in (('blown_w', 0), ('blown_e', 1))]; was = {n: np.abs(q[2] - np.array([C.surf(*v) for v in B.End(q[0], q[1], 280).place(np.linspace(-139, 139, 33)) + q[1]])).max() for n, q in blown}
    import ground_mesh as M; rec = {}; old = M.write
    def write(C_, v, f, cls, uv, paint, key, *a, **k): rec[key] = (np.asarray(v, float), f, cls, paint); return old(C_, v, f, cls, uv, paint, key, *a, **k)
    M.write = write; holes0 = len(C.holes)
    with contextlib.redirect_stdout(io.StringIO()): PL = B.plan(C); site.ground(C); P = B.build(C)
    need(not any(h is q for h in C.holes for q in PL.holes), 'the holes are out of C.holes again (%d before, %d now)' % (holes0, len(C.holes))); tick('plan, ground and build: %d patches, %d faces, %d cells of the raster lifted' % (len(P), sum(len(p.F) for p in P), PL.lifted)); hs = B.many(C.surf)
    for p in P: judge('map', mesh_numbers(p, hs, C.T.normals, T0))
    rows, more = two.get(); bad.extend(more); [print('  FAIL ' + q) for q in more]
    for n, q in blown:
        f = next(f for f in PL.field.feats if isinstance(f, B.Ramp) and np.allclose(f.A.p, q[0])); foot, tank, bend = walk(P[0], f, r); v = f.A.place(np.linspace(-139, 139, 33)) + f.A.d; rows.append((n + ' (land)', was[n], np.abs(P[0].z(v[:, 0], v[:, 1]) - q[2]).max(), 0, f.len, f.steep, foot, tank, bend)); need(rows[-1][2] < 2 and foot < 2 and tank < 4, '%s: step %.2f, on foot %.2f, tank %.2f' % (n, rows[-1][2], foot, tank))
    for f in PL.field.feats:
        if isinstance(f, B.Ramp): q = f.A.place(np.linspace(-f.A.w / 2 + 2, f.A.w / 2 - 2, 33)) + f.A.d * .5; k = PL.field.side(*q.T) < 0; d = np.abs(P[0].z(*q.T) - f.A.z(np.zeros(33)))[k].max(); need(d < 1.0, 'map: step at the bridge end (%.0f, %.0f) with banks and ramps together: %.2f u' % (*f.A.p, d))
    q = r.uniform(P[0].box[:2], P[0].box[2:], (60000, 2)); z = P[0].z(*q.T); k = (z > -1e8) & ~cliff(T0, *q.T); d = np.abs(z - PL.field.z(*q.T))[k]; need(np.percentile(d, 99) < 1.5, 'map: mesh against the field it was made from: mean %.2f, 99 of 100 under %.2f u' % (d.mean(), np.percentile(d, 99)))
    # rim against the sheet that was really made: every corner of the sheet on the rim is one of ours, and the other way round
    G = [(k, v) for k, v in rec.items() if k.startswith('ground')]; gv = np.concatenate([v[0] for _, v in G]); gu = np.unique(gv.round(3), axis=0); rim = np.unique(np.concatenate([p.V[np.unique(p.rim)] for p in P]).round(3), axis=0); d, i = cKDTree(gu[:, :2]).query(rim[:, :2]); miss = d > .01; dz = np.abs(gu[i, 2] - rim[:, 2])[~miss]; need(miss.mean() < .35, 'rim: %d of %d corners are corners of the sheet' % ((~miss).sum(), len(rim))); need(dz.max() < .05, 'rim: heights of shared corners differ by %.3f u at most' % dz.max())
    a = np.concatenate([p.V[np.array(p.rim)[:, 0]] for p in P]); b = np.concatenate([p.V[np.array(p.rim)[:, 1]] for p in P]); T = cKDTree((a[:, :2] + b[:, :2]) / 2); dd, j = T.query(gu[:, :2], k=4); best = np.full(len(gu), 9.0)
    for k in range(4): ab = b[j[:, k]] - a[j[:, k]]; t = np.clip(((gu[:, :2] - a[j[:, k], :2]) * ab[:, :2]).sum(1) / (ab[:, :2] ** 2).sum(1), 0, 1); q = a[j[:, k]] + ab * t[:, None]; on = np.hypot(*(q[:, :2] - gu[:, :2]).T) < .02; best = np.where(on, np.minimum(best, np.abs(q[:, 2] - gu[:, 2])), best)
    need((best[best < 9] < .5).all(), 'rim: %d corners of the sheet lie on it, largest gap %.3f u (skirt goes 5 u under)' % ((best < 9).sum(), best[best < 9].max()))
    inside = np.zeros(len(gu), bool)
    for p in P:
        for q in p.rects: inside |= (gu[:, 0] > q[0][0] + .1) & (gu[:, 0] < q[2][0] - .1) & (gu[:, 1] > q[0][1] + .1) & (gu[:, 1] < q[2][1] - .1)
    need(not inside.any(), 'no piece of the sheet is left under the patches (%d corners)' % inside.sum())
    # paint on both sides of the rim
    def paints(keys):
        D = {}
        for k in keys:
            v, f, cls, pt = rec[k]; n = 0; row = np.asarray(pt[0], float)
            for q, c in zip(f, cls):
                for c_ in q: D.setdefault((round(v[c_][0], 1), round(v[c_][1], 1)), {}).setdefault(c, []).append(row[n]); n += 1
        return D
    a, b = paints([k for k, _ in G]), paints([k for k in rec if k.startswith('banks2') and 'skirt' not in k and 'wall' not in k]); rs = {(round(x, 1), round(y, 1)) for x, y, _ in rim.tolist()}; diff = [np.abs(np.mean(a[q][c], 0) - np.mean(b[q][c], 0)).max() for q in rs if q in a and q in b for c in a[q] if c in b[q]]; other = np.mean([not (set(a[q]) & set(b[q])) for q in rs if q in a and q in b]); need(np.percentile(diff, 99) < .05, 'paint at the rim: same on both sides within %.3f (99 of 100), %.3f at most, %d corners; %.1f %% of the corners have no common material' % (np.percentile(diff, 99), np.max(diff), len(diff), 100 * other)); tick('rim and paint')
    # 4 the banks
    f0 = PL.field; banks = [f for f in f0.feats if isinstance(f, B.Bank)]; V = P[0].V; x, y = V[:, 0], V[:, 1]; other = np.zeros(len(V), bool)
    for f in f0.feats:
        if not isinstance(f, B.Bank): b_ = f.box; other |= (x > b_[0]) & (x < b_[2]) & (y > b_[1]) & (y < b_[3])
    k = ~other; off = np.abs(V[:, 2] - T0(x, y))[k]; A = V[P[0].F]; c = A.mean(1); n = np.cross(A[:, 1] - A[:, 0], A[:, 2] - A[:, 0]); st = np.degrees(np.arccos(n[:, 2] / np.linalg.norm(n, axis=1))); kf = k[P[0].F].all(1) & (P[0].K != B.WALL); wl = B.water_level(C.d)(c[:, 0], c[:, 1]); kf &= c[:, 2] > wl - 40; need(off.max() < LIM['off'], 'banks: %.2f u from the design height at most, %.2f in the mean' % (off.max(), off.mean())); need(st[kf].max() < LIM['steep'], 'banks: steepest face %.1f degrees, 99 of 100 under %.1f' % (st[kf].max(), np.percentile(st[kf], 99)))
    W = P[0].W; ab = (V[:, 2] > B.water_level(C.d)(x, y) + 2); print('  weights over the water: earth %.0f, stone %.0f, snow %.0f %%; within 8 u of the water line: stone %.0f %%' % (*(100 * W[ab, :3].mean(0)), 100 * W[np.abs(V[:, 2] - B.water_level(C.d)(x, y)) < 8, 1].mean()))
    for n, sd in (('river_upper', 1), ('river_upper', -1), ('river_lower', 1), ('river_lower', -1)):
        w = next(q for q in C.d['water'] if q['id'] == n); fo = w['fords'][0]; s = float(B.project([fo[0]], [fo[1]], w['line'])[1][0]); q = B.bank(w['line'], sd, T0, w['z'], w['z'] - w['depth'], w['w'] / 2, slope=w['bank_slope'], start=s - 300, end=s + 300, calm=[(np.array([fo[:2], (fo[0] + 1, fo[1])], float), fo[2] / 2)]); judge('bank at the ford of %s, side %+d' % (n, sd), mesh_numbers(q, None, None, T0)); X = np.array([B.at_arc(w['line'], s + o)[0] + B.left(B.at_arc(w['line'], s + o)[1]) * sd * np.arange(20, 460, 1.0)[:, None] for o in range(-240, 241, 40)]); z = q.z(X[..., 0], X[..., 1]); z = np.where(z < -1e8, T0(X[..., 0], X[..., 1]), z); need(np.abs(np.diff(z, axis=1)).max() < LIM['walk'], 'bank at the ford of %s, side %+d: 13 ways out of the water, largest step %.2f u' % (n, sd, np.abs(np.diff(z, axis=1)).max()))
    faces = []
    for g in C.d['river_parts']:
        if g['kind'] == 'quay': L = np.asarray(g['line'], float); w = next(q for q in C.d['water'] if q['id'] == 'river_town'); mid = np.asarray(w['line'][1], float); sd = 1 if B.left(L[-1] - L[0]) @ (mid - L[0]) > 0 else -1; faces.append((g.get('id', 'quay'), B.face(L, sd, 0.0, lambda x, y, L=L, sd=sd: np.where(B.project(x, y, L)[2] * sd > 0, -80.0, 0.0).reshape(np.shape(x)), batter=.06, back=16, ends='open', water=-30.0)))
    wall = [[-3956, -695], [-3925, -501], [-3845, -300], [-3720, -123], [-3581, 18], [-3458, 139]]; faces.append(('field bank l_w2l_1', B.face(wall, 1, lambda s: T0(*np.array([B.at_arc(wall, v)[0] for v in np.ravel(s)]).T) + 70, T0))); faces.append(('collar', B.collar(wall, T0, side=1))); faces.append(('collar round a pier', B.collar([(0, 0), (96, 0), (96, 200), (0, 200)], lambda x, y: .1 * np.asarray(x), closed=True)))
    for n, q in faces:
        m = mesh_numbers(q, T0, None); need(m['edge'] <= LIM['edge'] and m['pairs'] == 0 and m['thin'] > .05 and m['facing'] > .2, '%s: %d faces, longest edge %.1f, thinnest face %.2f, normal against face %.2f' % (n, m['faces'], m['edge'], m['thin'], m['facing']))
    tick('banks, faces and collars'); print('\n  %-22s %10s %10s %8s %8s %8s %8s %8s %8s' % ('bridge end', 'step today', 'step now', 'quay %', 'length', 'grade', 'on foot', 'tank', 'bend')); [print('  %-22s %10.1f %10.2f %8.0f %8.0f %8.3f %8.2f %8.2f %8.1f' % q) for q in rows]
    need(again.get() == same, 'blown_site gives the same in another process'); ramps(n, job); pool.close(); t = time.time() - t0; tick('made-up ramps'); need(t < 60, 'run time %.0f s' % t); print('\n%s' % ('FAILED: %d' % len(bad) if bad else 'all passed')); [print('  ' + b) for b in bad]; return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
