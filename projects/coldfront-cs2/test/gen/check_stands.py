"""check_stands.py: does every static prop of a generated .vmap touch what it should? Offline, on the processor. AI-generated (Claude) for skink52

  python test/gen/check_stands.py <map.vmap> [--kind float,hang,bury,inside,lean] [--near x,y,r] [--top 40] [--json out.json] [--all]
Real triangles of the world meshes, of the stock models (ground_view's cache) and of our own models (the .smd files tools/own_addon.py points to). For each prop_static:
  float   nothing touches it: its foot is more than 2 u over what lies under it and no wall, ceiling or neighbour comes within 2.5 u of its surface    (number: gap)
  lean    the same for a thing that stands on edge or is tilted more than 8 degrees: it leans on air
  hang    it stands, but a corner of its foot is over 4 u in the air (a kerb, a step, a slope)                                                      (number: worst gap)
  bury    more than 40 % of its height is under the ground (plants, rocks, snow and flat things excepted)                                          (number: share)
  inside  more than a third of its core box is inside a closed world mesh or another prop                                                          (number: share)
Limits: a prop is judged by its mesh, not by its hull; open shells (one-sided walls) cannot hold a thing "inside". KNOWN = places looked at and right, with the reason."""
import argparse, functools, json, math, os, re, sys, time
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [HERE, ROOT + '/tools/gen', ROOT + '/tools']
import numpy as np
import ctx as X, own_addon

STOCK = 'D:/work/warfare3/gen/ground/texcache/props2.json'
SOFT = re.compile(r'grass|weeds|reed|cattail|thorn|shrub|bramble|hedge|ivy|tree|poplar|cedar|spruce|cf_out_rock|_rose|thistle|_border|cf_g_|heap|snow|_salt_|_coal_|_ash_|rubble|track_straight|splinter')      # grown, heaped or bedded in: no foot, may be deep in the ground
HUNG = re.compile(r'houses/|/front/|cf/glass/|cable|wire|rope|curtain|ivy|clothes|cf_shop_|radiator|painting|picture|tire001')                                             # house trims are one model with many parts; cloth hangs from a line of its own, boards, tyres, pictures and radiators from the wall: these need a touch, not a foot
SHELL = re.compile(r'railcar|bus_01|truck_large|van|coach|shelter|glass|bookshelf|shelves|cf_in_shelf|cabinet|locker')                        # one stands in these
KNOWN = [  # (model pattern, x, y, radius or None = everywhere, kinds, reason)
    (r'railcar|train_car|cf_out_tub|loco|shunter', 0, 0, None, 'float hang inside', 'rolling stock: wheels on rail heads 8 u over the ballast, bodies on their springs, details inside the shell'),
    (r'wood_fruit_box|milk_crate', 0, 0, None, 'hang', 'open boxes stacked rim on rim: the floor of the upper one hangs over the hollow of the lower one'),
    (r'cf_rail_footing', 0, 0, None, 'bury', 'foundation block, meant to be in the ground'),
    (r'cf_rail_brace', 0, 0, None, 'hang', 'cross bars between two legs'),
    (r'concrete_fence_modular|cf_out_(logs|firewood|bales|sleepers|panels)|cf_rail_(leg|footing)', 0, 0, None, 'inside', 'a smooth wall for bullets and hulls stands in the middle of these on purpose; a leg stands in its footing, one goes down through the goods shed'),
    (r'cf_front_way_[we]_board', 0, 0, None, 'float', 'boards that fill a bay of the covered way, carried by its posts, 4 u of air at each side'),
    (r'cf_out_base(mill|hub)|couch_chair', 0, 0, None, 'inside', 'made for each other: the flag mast in its base, the cushion in the chair'),
    (r'electrical_box_01_large_door', 0, 0, None, 'hang', 'door on the hinges of its box'),
]


def smd(root_find, m):
    """triangles (n,3,3) of the nearest mesh of one of our own models"""
    f = root_find(m)
    if not f: return None
    names = re.findall(r'filename = "([^"]+\.smd)"', open(f, encoding='utf8').read()); out = []
    for n in [n for n in names if 'hull' not in n and 'phys' not in n and not re.search(r'lod[1-9]', n)][:1]:
        g = root_find(n)
        if not g: continue
        L = open(g).read().split('triangles\n', 1)[1].split('\n'); i = 0
        while i + 3 < len(L) and L[i] != 'end': out.append([q.split()[1:4] for q in L[i + 1:i + 4]]); i += 4
    a = np.array(out, float).reshape(-1, 3, 3); return np.stack([-a[..., 1], a[..., 0], a[..., 2]], -1)


def rot(an):
    c, a, r = (math.radians(v) for v in an); s = math.sin
    return np.array([[math.cos(a), -s(a), 0], [s(a), math.cos(a), 0], [0, 0, 1]]) @ np.array([[math.cos(c), 0, s(c)], [0, 1, 0], [-s(c), 0, math.cos(c)]]) @ np.array([[1, 0, 0], [0, math.cos(r), -s(r)], [0, s(r), math.cos(r)]])


class Tris:
    """triangles binned in 64 u columns; heights(x, y) = all surfaces over and under a point with the sign of their normal"""
    CELL = 64.0

    def __init__(self, T, tag=None):
        n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); k = np.linalg.norm(n, axis=1) > 1e-6; self.T = T = T[k]; self.n = n[k]; self.tag = tag[k] if tag is not None else None
        lo, hi = np.floor(T[:, :, :2].min(1) / self.CELL).astype(int), np.floor(T[:, :, :2].max(1) / self.CELL).astype(int); w = (hi - lo + 1); c = w[:, 0] * w[:, 1]; i = np.repeat(np.arange(len(T)), c)
        o = np.arange(len(i)) - np.repeat(np.cumsum(c) - c, c); key = (lo[i, 0] + o % w[i, 0] + 4096) * 8192 + lo[i, 1] + o // w[i, 0] + 4096; s = np.argsort(key, kind='stable'); self.idx = i[s].astype(np.int32); key = key[s]
        u, a = np.unique(key, return_index=True); self.at = dict(zip(u.tolist(), zip(a.tolist(), np.append(a[1:], len(key)).tolist())))
        self.lo, self.hi = T.min(1), T.max(1)

    def cell(self, i, j): a = self.at.get((i + 4096) * 8192 + j + 4096); return self.idx[a[0]:a[1]] if a else self.idx[:0]

    def heights(self, x, y):
        k = self.cell(int(x // self.CELL), int(y // self.CELL)); k = k[(self.lo[k, 0] <= x) & (self.hi[k, 0] >= x) & (self.lo[k, 1] <= y) & (self.hi[k, 1] >= y) & (np.abs(self.n[k, 2]) > 1e-6)]
        if not len(k): return np.empty(0), np.empty(0), k
        A, B, C = self.T[k, 0], self.T[k, 1], self.T[k, 2]; d = self.n[k, 2]
        u = ((B[:, 0] - x) * (C[:, 1] - y) - (B[:, 1] - y) * (C[:, 0] - x)) / d; v = ((C[:, 0] - x) * (A[:, 1] - y) - (C[:, 1] - y) * (A[:, 0] - x)) / d; w = 1 - u - v; q = (u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6)
        return (u * A[:, 2] + v * B[:, 2] + w * C[:, 2])[q], np.sign(d[q]), k[q]

    def box(self, lo, hi):
        r = [self.cell(i, j) for i in range(int(lo[0] // self.CELL), int(hi[0] // self.CELL) + 1) for j in range(int(lo[1] // self.CELL), int(hi[1] // self.CELL) + 1)]; k = np.unique(np.concatenate(r)) if r else self.idx[:0]
        return k[((self.lo[k] <= hi) & (self.hi[k] >= lo)).all(1)]


def three(T): return [Tris(np.roll(T, -r, 2)) for r in (0, 1, 2)]


def within(W3, q, least=3):
    """is a point inside something solid? Along each axis, both ways: the first surface met is left from behind (never seen from its front), three times at least (five for a model). Faces that nobody sees are often left out, so a missing one is no proof"""
    n = 0
    for r in (0, 1, 2):
        p = np.roll(q, -r); H, s, _ = W3[r].heights(p[0], p[1]); up, dn = H > p[2], H < p[2]
        if up.any():
            if s[up][np.argmin(H[up])] < 0: return False
            n += 1
        if dn.any():
            if s[dn][np.argmax(H[dn])] > 0: return False
            n += 1
    return n >= least


def gap3(P, T):
    """smallest distance from points to triangles (Ericson's regions, in blocks)"""
    best = 1e9
    for s in range(0, len(T), 400):
        A, B, C = (T[s:s + 400, i][None] for i in range(3)); p = P[:, None]; ab, ac, ap = B - A, C - A, p - A; dot = lambda a, b: (a * b).sum(-1)
        d1, d2 = dot(ab, ap), dot(ac, ap); a, b, c = dot(ab, ab), dot(ab, ac), dot(ac, ac); den = np.maximum(a * c - b * b, 1e-12); v, w = (c * d1 - b * d2) / den, (a * d2 - b * d1) / den; q = ap - v[..., None] * ab - w[..., None] * ac; D = np.where((v >= 0) & (w >= 0) & (v + w <= 1), dot(q, q), 1e18)
        for o, e in ((A, ab), (A, ac), (B, C - B)): f = p - o; t = np.clip(dot(f, e) / np.maximum(dot(e, e), 1e-12), 0, 1); g = f - t[..., None] * e; D = np.minimum(D, dot(g, g))
        best = min(best, float(D.min()))
        if best < 1e-3: break
    return math.sqrt(best)


def load(path, log=print):
    """(world triangles, tag of each = material number, materials, props [(class, model, at, angles, scale)])"""
    import ground_view as GV
    d = X.dmx.DMX.load(path); real = X.dmx.DMX.load; X.dmx.DMX.load = staticmethod(lambda p: d)
    try: G, _ = GV.load(path)
    finally: X.dmx.DMX.load = real
    props = []
    for c in X.G.walk_nodes(X.G.world_of(d)):
        if c.type != 'CMapEntity': continue
        q = X.G.props_of(c)
        if q.get('classname', '').startswith('prop_') and q.get('model'): props.append((q.get('classname'), q.get('model'), tuple(c.get('origin')), tuple(c.get('angles')), tuple(c.get('scales') or (1, 1, 1))))
    M = sorted(G); T = np.concatenate([G[m][:, :3].reshape(-1, 3, 3) for m in M]).astype('f4'); return T, np.repeat(np.arange(len(M)), [len(G[m]) // 3 for m in M]).astype('i2'), M, props


class Models:
    def __init__(self):
        r = [getattr(own_addon, 'OUT', '')] + [v[0] for v in own_addon.SOURCES.values() if isinstance(v, tuple)]; self.roots = [q for q in r if q and os.path.isdir(q)]; self.b = json.load(open(STOCK)); self.miss = set()

    def find(self, p): return next((r + '/' + p for r in self.roots[::-1] + self.roots[:1] if os.path.exists(r + '/' + p)), None)

    @functools.lru_cache(None)
    def tris(self, m):
        if m.startswith(('models/coldfront', 'models/cf/')): t = smd(self.find, m)
        else: t = None
        if t is None and m + '_c' in self.b: t = np.concatenate([np.array(g['P'], float).reshape(-1, 3)[np.array(g['I'], int)].reshape(-1, 3, 3) for g in self.b[m + '_c'] if len(g['I'])] or [np.zeros((0, 3, 3))])
        if t is None or not len(t): self.miss.add(m); return None
        return t


def sample(T, n=140):
    """points on a mesh: its extreme corners in 26 directions, then every k-th corner and middle"""
    P = T.reshape(-1, 3); D = np.array([(a, b, c) for a in (-1, 0, 1) for b in (-1, 0, 1) for c in (-1, 0, 1) if a or b or c], float); e = P[np.argmax(P @ D.T, 0)]; q = np.concatenate([P, T.mean(1)]); return np.concatenate([e, q[::max(1, len(q) // n)]])


def judge(W, M, props, T_all, B, i):
    """findings of one prop: [(kind, number, words)]"""
    m, at, an, sc = props[i][1:]; T = T_all(i); P = T.reshape(-1, 3); lo, hi = P.min(0), P.max(0); h = hi[2] - lo[2]; out = []
    near = [j for j in np.nonzero(((B[:, 0] <= hi + 3) & (B[:, 1] >= lo - 3)).all(1))[0] if j != i and T_all(j) is not None]
    def heights(x, y, skip=()):
        r = [W.heights(x, y)[:2]]
        for j in near:
            if j not in skip and B[j, 0, 0] <= x <= B[j, 1, 0] and B[j, 0, 1] <= y <= B[j, 1, 1]: r.append(TT(j).heights(x, y)[:2])
        return np.concatenate([a for a, _ in r]), np.concatenate([b for _, b in r])
    def TT(j):
        if j not in judge.bins:
            if len(judge.bins) > 300: judge.bins.clear()
            judge.bins[j] = Tris(T_all(j))
        return judge.bins[j]
    def T3(j):
        if j not in judge.three:
            if len(judge.three) > 300: judge.three.clear()
            judge.three[j] = three(T_all(j))
        return judge.three[j]
    foot = P[P[:, 2] < lo[2] + min(1.5, .1 * h + .05)]; a = np.arange(16) * math.pi / 8; e = np.unique(np.round(foot[np.argmax(foot[:, :2] @ np.stack([np.cos(a), np.sin(a)]), 0)], 1), axis=0); c = foot.mean(0); e = np.r_[e, [c]]
    g, deep = [], []
    for k, (x, y, z) in enumerate(e):
        q = .5 if k < len(e) - 1 else 0; x, y = x + (c[0] - x) * q * .1, y + (c[1] - y) * q * .1; H, s = heights(x, y); b = H[(H <= z + 2.0)]; g.append(z - b.max() if len(b) else 999.); u = H[(s > 0) & (H > z + 2.0) & (H < hi[2] + 200)]; deep.append(float(u.min() - z) if len(u) else 0.)
    g, deep = np.array(g), np.array(deep); held = (deep > 0) & (deep < max(h, 8.)); soft = SOFT.search(m); gap = float(np.where(held, 0, g).min())
    if gap > 2:
        S = sample(T); k = W.box(lo - 3, hi + 3); d = gap3(S, W.T[k]) if len(k) else 1e9
        if d > 2.5 and len(k): q = W.T[k].reshape(-1, 3); q = q[((q > lo - 3) & (q < hi + 3)).all(1)]; d = min(d, gap3(q[::max(1, len(q) // 200)], T)) if len(q) and len(T) < 20000 else d
        for j in near:
            if d <= 2.5: break
            t = T_all(j); d = min(d, gap3(S, t[::max(1, len(t) // 3000)]), gap3(sample(t), T[::max(1, len(T) // 3000)]))
        if d > 2.5: out.append(('lean' if max(abs(an[0]), abs(an[2])) > 8 else 'float', min(gap, d), 'foot %.1f u over what is under it, nearest thing %.1f u away' % (gap, d) if gap < 900 else 'nothing under it, nearest thing %.1f u away' % min(d, 999)))
    elif not soft and h > 5 and not HUNG.search(m) and max(abs(an[0]), abs(an[2])) < 8:
        f = np.where(held, 0, g)[:-1]; w = float(f.max()) if len(f) else 0
        if w > 4:                                                                      # 25 points of the foot: on the ground no corner may hang; on a table, a stack or a wall top a third may stand over
            c2 = foot[:, :2].mean(0); low = T[(T[:, :, 2] < lo[2] + min(1.5, .1 * h + .05)).all(1)]; q = foot[::max(1, len(foot) // 24), :2]; G = [q + (c2 - q) * .06]          # its real low corners and the middles of its under faces: a wheel, a leg and a slab each by its own shape
            if len(low): k = low[::max(1, len(low) // 24), :, :2]; G += [k.mean(1), (k * np.array([.7, .15, .15])[None, :, None]).sum(1), (k * np.array([.15, .15, .7])[None, :, None]).sum(1)]
            G = np.concatenate(G); air, low = 0, 0
            for x, y in G:
                q = 999.
                for dx, dy in ((0, 0), (4, 0), (-4, 0), (0, 4), (0, -4)):                  # slats of a pallet, joints between planks
                    H, s = heights(x + dx, y + dy); u = H[(H > lo[2] + 3) & (s > 0) & (H < hi[2])]; q = 0. if len(u) else min(q, lo[2] - H[H <= lo[2] + 3].max() if (H <= lo[2] + 3).any() else 999.)
                    if q <= 2: break
                air += q > 2; low = max(low, q)
            z0 = W.heights(*c2); t = [zz for zz, k in zip(z0[0], z0[2]) if judge.terrain[W.tag[k]]]; floor = bool(t) and abs(min(t) - lo[2]) < 14; share = air / len(G)
            if share > (.15 if floor else .5): out.append(('hang', min(low, 99) * share, '%.0f %% of the foot in the air, %.0f u over %s' % (share * 100, min(low, 999), 'the ground' if floor else 'what is under it')))
    R = rot(an); L = (P - np.array(at)) @ R; a0, a1 = L.min(0), L.max(0); q = np.array([(x, y, z) for x in (.2, .5, .8) for y in (.2, .5, .8) for z in (.25, .5, .75)]); Q = (a0 + (a1 - a0) * q) @ R.T + np.array(at); inside = 0; hl = max(a1[2] - a0[2], .1)
    if not soft and not HUNG.search(m) and hl > 6:
        tops = []; who = ''; J = [j for j in near if not SOFT.search(props[j][1]) and not SHELL.search(props[j][1]) and not HUNG.search(props[j][1]) and T_all(j).shape[0] < 60000]
        for q in Q:
            H, s, k = W.heights(q[0], q[1]); t = judge.terrain[W.tag[k]] if len(k) else np.empty(0, bool); g_ = H[t & (s > 0)]; g_ = g_[g_ < hi[2] + 60]; zb = float((R @ np.array([*(R.T @ (q - np.array(at)))[:2], a0[2]]) + np.array(at))[2]); tops.append(np.clip(((g_.min() if len(g_) else -1e9) - zb) / hl, 0, 1))
            n = within(judge.W3, q); who = 'the world' if n else who
            for j in J:
                if n: break
                if (B[j, 0] < q).all() and (B[j, 1] > q).all(): n = within(T3(j), q, 5); who = props[j][1].split('/')[-1][:-5] if n else who
            inside += n
        b = float(np.median(tops))
        if b > .4: out.append(('bury', b, '%.0f of %.0f u under the ground' % (b * hl, hl)))
        if inside / len(Q) > .3: out.append(('inside', inside / len(Q), 'core box inside ' + who))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('--kind', default=''); ap.add_argument('--near', default=''); ap.add_argument('--top', type=int, default=40); ap.add_argument('--json', default=''); ap.add_argument('--all', action='store_true', help='known places too')
    ap.add_argument('--cache', default='', help='keep the read map here (.npz), for a second look'); a = ap.parse_args(); X.polite(); t0 = time.time()
    if a.cache and os.path.exists(a.cache): z = np.load(a.cache, allow_pickle=True); T, tag, mats, props = z['T'], z['tag'], list(z['mats']), [tuple(p) for p in z['props']]
    else:
        T, tag, mats, props = load(a.map)
        if a.cache: np.savez(a.cache, T=T, tag=tag, mats=np.array(mats, object), props=np.array(props, object))
    keep = np.array([not re.search(r'overlay|decal|/water|_o_|marks?_|aztec_water', m) for m in mats])[tag]; W = Tris(T[keep].astype('f4'), tag[keep]); judge.bins, judge.three = {}, {}
    judge.terrain = np.array([bool(re.search(r'/cf_w_(asph|ballast|base|dirt|field|mud|plough|road|ruts|sett|slab|yard|leaves|far_\w+)\.vmat|/cf_g_salt', m)) for m in mats]); solid = ~judge.terrain[W.tag]; judge.W3 = three(W.T[solid]); D = Models(); props = [p for p in props if p[2][2] > -1000]
    @functools.lru_cache(1500)
    def tri(i): p = props[i]; t = D.tris(p[1]); return None if t is None else (t * np.array(p[4])) @ rot(p[3]).T + np.array(p[2])
    ext = {m: (lambda t: None if t is None else np.array(np.meshgrid(*zip(t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)))).reshape(3, -1).T)(D.tris(m)) for m in {p[1] for p in props}}
    B = np.zeros((len(props), 2, 3)) + 1e9
    for i, p in enumerate(props):
        if ext[p[1]] is not None: q = (ext[p[1]] * np.array(p[4])) @ rot(p[3]).T + np.array(p[2]); B[i] = q.min(0), q.max(0)
    print('%d world triangles, %d props, read in %.0f s; no mesh for %d models: %s' % (len(W.T), len(props), time.time() - t0, len(D.miss), ', '.join(sorted(D.miss))[:300]), flush=True); found, known = [], {}; near = [float(v) for v in a.near.split(',')] if a.near else None
    for i, p in enumerate(props):
        if p[0] != 'prop_static' or tri(i) is None or near and math.dist(p[2][:2], near[:2]) > near[2]: continue
        for k, v, w in judge(W, D, props, tri, B, i):
            why = next((r[5] for r in KNOWN if re.search(r[0], p[1]) and k in r[4] and (r[3] is None or math.dist(p[2][:2], r[1:3]) < r[3])), None)
            if why and not a.all: known[why] = known.get(why, 0) + 1
            else: found.append((k, round(float(v), 2), p[1].split('/')[-1][:-5], [round(float(q), 1) for q in p[2]], [round(float(q)) for q in p[3]], w))
    n = {}
    for f in found: n[f[0]] = n.get(f[0], 0) + 1
    for k in ('float', 'lean', 'hang', 'bury', 'inside'):
        if a.kind and k not in a.kind.split(','): continue
        q = sorted([f for f in found if f[0] == k], key=lambda f: -f[1]); print('\n%s: %d' % (k.upper(), len(q)))
        for f in q[:a.top]: print('  %7.2f  %-34s %-26s %-16s %s' % (f[1], f[2], f[3], f[4], f[5]))
    for w, c in sorted(known.items()): print('known: %3d  %s' % (c, w))
    if a.json: json.dump(found, open(a.json, 'w'), indent=0)
    print('\nstands: ' + ', '.join('%s %d' % (k, n.get(k, 0)) for k in ('float', 'lean', 'hang', 'bury', 'inside')) + ' (%.0f s)' % (time.time() - t0))


if __name__ == '__main__': main()
