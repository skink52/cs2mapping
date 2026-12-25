"""Looks at the rebuilt props without the game.   python tools/tv_check.py check|sheet|quick <module:name> ... [options]
  check   numbers per model: triangles per LOD, bounds against out/props.json, floating parts, z-fighting, back faces seen from outside,
          degenerate triangles, texel density
  quick   one picture (<out>/quick_<name>.png) of the NEW model alone: 3/4 left, 3/4 right, close, clay. --yaw a,b  --lod n
  sheet   the before / after sheet: close, 3/4, and 5 / 20 / 60 m as a 1080p screen shows it (true pixels, enlarged), with the LOD of that range
options: --out dir (default out/tv), --kit px (atlas size while working, 1024), --only 1 (pack just the named models: fast, sharper)
module = p_village, p_base, p_temple, p_bridge (old names; the _tv module is found through its switch). CS2 stock textures of the OLD models
are not here: they show as a flat stand-in colour. Needs numba. AI-generated (Claude) for skink52, 22 Dec 2026."""
import os, sys, json, importlib
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
os.environ.setdefault('MV_OUT', os.path.join(HERE, '..', 'out', 'tv', 'addon'))
import numpy as np
import tv_view as TV, tv_kit as K, stock, modelio

SW = {'p_village': 'MV_TV_VILLAGE', 'p_base': 'MV_TV_BASE', 'p_temple': 'MV_TV_TEMPLE', 'p_bridge': 'MV_TV_BRIDGE'}
KITS = {'p_village': ['p_village_tv', 'p_village_farm_tv'], 'p_base': ['p_base_tv'], 'p_temple': ['p_temple_tv'], 'p_bridge': ['p_bridge_tv']}
PROPS = json.load(open(os.path.join(HERE, '..', 'out', 'props.json')))


def old_spec(mod, name):
    M = importlib.import_module(mod); sp = M._specs()
    if name in sp: return sp[name]()
    return dict(M._spec(getattr(M, name)))                      # naga_balustrade: no longer in _specs


def new_kit(mod, name):
    for k in KITS[mod]:
        try: M = importlib.import_module(k)
        except ImportError as e:
            if e.name != k: raise
            continue
        if name in M.KIT.fn: return M, M.KIT
    raise SystemExit('%s: no rebuilt model %s' % (mod, name))


def tile_cache():
    """tiling materials already written by an earlier run and newer than their generators are not made again"""
    t = max(os.path.getmtime(os.path.join(HERE, f)) for f in os.listdir(HERE) if f.startswith(('tv_', 'mv_tiles')) or f.endswith('_tv.py'))
    for v in list(stock.GENERATORS):
        p = os.path.join(os.environ['MV_OUT'], v); c = p.replace('.vmat', '_color.png')
        if os.path.isfile(c) and os.path.getmtime(c) > t and not any(v == k.vmat for k in ALL): stock._GENERATED.add(v)


ALL = []


def new_tris(kit, name, lod):
    ms = kit.meshes(name); used = {c['mat'] for m in ms for c in m.charts}
    return TV.spec_tris(name, dict(lods=ms, stock={k: k for k in used}, shaders={}), os.environ['MV_OUT'], min(lod, len(ms) - 1))


def comps(F, V):
    """welded connected components: label per face"""
    q = np.round(V / 0.02).astype(np.int64); _, w = np.unique(q, axis=0, return_inverse=True); w = w.ravel(); p = np.arange(w.max() + 1)
    def find(i):
        while p[i] != i: p[i] = p[p[i]]; i = p[i]
        return i
    for a, b, c in w[F]:
        x, y, z = find(a), find(b), find(c); p[y] = x; p[find(z)] = x
    r = np.array([find(i) for i in w[F[:, 0]]]); return np.unique(r, return_inverse=True)[1]


def lod_backs(m, N=12000):
    """share of rays from outside that meet the back of a one-sided face, and where: the engine culls those, so the part has a hole"""
    lo, hi = m.bounds(); T = m.V[m.F]; n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    S = TV.Scene(T, T, np.zeros((len(T), 3, 2)), np.zeros(len(T), int), [dict()]); order = {tuple(np.round(x, 3)): i for i, x in enumerate(S.V.reshape(len(S.V), 9))}
    inv = np.full(len(T), -1)
    for j, x in enumerate(T.astype(np.float32).reshape(len(T), 9)):
        i = order.get(tuple(np.round(x, 3)), -1)
        if i >= 0: inv[i] = j
    rng = np.random.RandomState(2); d = rng.normal(size=(N, 3)); d[:, 2] = np.abs(d[:, 2]) * 0.6; d /= np.linalg.norm(d, axis=1, keepdims=True); O = lo + rng.rand(N, 3) * (hi - lo) + d * np.linalg.norm(hi - lo) * 2
    h = S.trace(O, -d)[0]; ok = h >= 0; H = inv[h[ok]]; bk = np.einsum('ij,ij->i', n[H], -d[ok]) > 0.02; mats = np.array([x['mat'] for x in m.charts], object)[m.FC]
    solid = np.array([stock.STOCK[x].get('alpha') is None and 'fringe' not in x and 'net' not in x for x in mats]); bad = H[bk & solid[H]]
    return 100 * len(bad) / max(ok.sum(), 1), [T[i].mean(0).round(1).tolist() for i in np.unique(bad)[:4]]


def check(mod, name):
    from scipy.spatial import cKDTree
    M, kit = new_kit(mod, name); ms = kit.meshes(name); m = ms[0]; b = PROPS.get(name); lo, hi = m.bounds(); rng = np.random.RandomState(1); T = m.V[m.F]
    print('== %s  tris %s  (was %s)' % (name, [len(x.F) for x in ms], b['tris'] if b else '?'))
    if b: d = np.concatenate([lo - b['mins'], hi - b['maxs']]); print('   bounds %s .. %s, off by at most %.2f u%s' % (lo.round(1).tolist(), hi.round(1).tolist(), abs(d).max(), '' if abs(d).max() < 1.01 else '   <-- TOO MUCH'))
    A = np.linalg.norm(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]), axis=1) / 2; print('   degenerate triangles %d' % (A < 1e-5).sum(), end='')
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]) / (2 * A[:, None] + 1e-12); k = np.clip((A * 1.5).astype(int), 1, 40); f = np.repeat(np.arange(len(T)), k); r = rng.rand(len(f), 2); fl = r.sum(1) > 1; r[fl] = 1 - r[fl]
    P = T[f, 0] + (T[f, 1] - T[f, 0]) * r[:, :1] + (T[f, 2] - T[f, 0]) * r[:, 1:]; S = TV.Scene(T, T, np.zeros((len(T), 3, 2)), np.zeros(len(T), int), [dict()])
    c = comps(m.F, m.V)[f]; t = cKDTree(P); float_ = []
    for q in np.unique(c):
        s = c == q; o = ~s
        if P[s][:, 2].min() < 0.8 or not o.any(): continue
        g = cKDTree(P[o]).query(P[s])[0].min()
        hit = S.trace(P[s] - n[f[s]] * 0.02, -n[f[s]], 2.5)[1].min() if s.any() else 9
        if min(g, hit) > 0.9: float_.append((float(min(g, hit)), P[s].mean(0).round(0).tolist(), int(s.sum())))
    print(' | floating parts %d %s' % (len(float_), float_[:4] if float_ else ''))
    # z-fighting: a face with the same facing within 0.05 u over or under this one, from another component
    order = {tuple(np.round(x, 3)): i for i, x in enumerate(S.V.reshape(len(S.V), 9))}; back = np.array([order.get(tuple(np.round(x, 3)), -1) for x in T.astype(np.float32).reshape(len(T), 9)]); inv = np.full(len(T), -1); inv[back[back >= 0]] = np.nonzero(back >= 0)[0]
    h, dist, _, _ = S.trace(P + n[f] * 0.06, -n[f], 0.12); hf = np.where(h >= 0, inv[h], -1); z = (hf >= 0) & (hf != f) & (np.abs(dist - 0.06) < 0.05); z &= np.einsum('ij,ij->i', n[np.maximum(hf, 0)], n[f]) > 0.98; z &= comps(m.F, m.V)[np.maximum(hf, 0)] != c
    if z.any(): w = np.unique(f[z]); print('   z-fighting suspects: %.1f u2 at %s' % (A[f][z].sum() / 40 if False else (A[f] / k[f])[z].sum(), [T[i].mean(0).round(1).tolist() for i in w[:5]]))
    # rays from outside: do we see the back of anything that is not a two-sided card
    ce = (lo + hi) / 2; R = np.linalg.norm(hi - lo); d = rng.normal(size=(20000, 3)); d[:, 2] = np.abs(d[:, 2]) * 0.6; d /= np.linalg.norm(d, axis=1, keepdims=True); tg = lo + rng.rand(20000, 3) * (hi - lo); O = tg + d * R * 2; h, _, _, _ = S.trace(O, -d); ok = h >= 0; H = inv[h[ok]]; bk = np.einsum('ij,ij->i', n[H], -d[ok]) > 0.02
    mats = np.array([x['mat'] for x in m.charts], object)[m.FC]; solid = np.array([stock.STOCK[x].get('alpha') is None and 'fringe' not in x and 'net' not in x for x in mats]); bad = H[bk & solid[H]]
    print('   back faces seen from outside %.2f %% of rays%s' % (100 * len(bad) / max(ok.sum(), 1), '' if not len(bad) else '  at %s' % [T[i].mean(0).round(1).tolist() for i in np.unique(bad)[:5]]))
    for l, x in enumerate(ms[1:], 1):
        w = lod_backs(x)
        if w[0] > 0.25: print('   LOD%d: back faces %.2f %% of rays at %s%s' % (l, w[0], w[1], '   <-- OPEN PARTS' if w[0] > 1 else ''))
        lo1, hi1 = x.bounds(); e = np.abs(np.concatenate([lo1 - lo, hi1 - hi])).max()
        if e > 2 + 0.01 * R * l: print('   LOD%d: outline off by %.1f u against LOD0 (%s .. %s)' % (l, e, lo1.round(1).tolist(), hi1.round(1).tolist()))
    uv = m.T[m.F]; e1, e2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]; ua = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]) / 2 * kit.size ** 2; at = mats == kit.key; q = at & (A > 0.05)
    if q.any(): e = np.sqrt(ua[q] / A[q]); print('   atlas texels per unit: 5 %% %.1f, median %.1f, 95 %% %.1f (at %d px, %s)   materials %d' % (*np.percentile(e, (5, 50, 95)), kit.size, 'working pack' if len(kit.fn) < 3 else 'full pack', len(set(mats))))


def floor(lo, hi):
    """the ground a prop is shown on: its origin plane, or its foot when it hangs below that (the bridge pier)"""
    return lo[2] if hi[2] < 30 and lo[2] < -60 else max(lo[2], 0.0)


def view(tr, name, W, H, yaw, pitch, dist=1.25, **k):
    lo, hi = tr[0].min((0, 1)), tr[0].max((0, 1)); c = (lo + hi) / 2; return TV.render(tr, TV.orbit(c, np.linalg.norm(hi - lo) * dist, yaw, pitch), c, W, H, ground=floor(lo, hi), **k)


def quick(mod, name, out, yaws, lod):
    M, kit = new_kit(mod, name); tr = new_tris(kit, name, lod); lo, hi = tr[0].min((0, 1)), tr[0].max((0, 1)); r = [TV.label(view(tr, name, 520, 420, y, 14), '%s lod%d %d tris' % (name, lod, len(tr[0]))) for y in yaws]
    r += [view(tr, name, 520, 420, yaws[0], 8, 0.7), view(tr, name, 520, 420, yaws[0], 14, mode='clay')]; TV.sheet([r[:2], r[2:]] if len(r) == 4 else [r], os.path.join(out, 'quick_%s.png' % name)); print(os.path.join(out, 'quick_%s.png' % name))


def far(trs, thr, metres, W, H, yaw):
    """the prop at `metres` as 1920 x 1080 shows it (fov 90), cut out and enlarged without smoothing"""
    from PIL import Image
    D = metres * 40.0; l = sum(D / 14.4 > t for t in thr[1:]); tr = trs(l); lo, hi = tr[0].min((0, 1)), tr[0].max((0, 1)); c = (lo + hi) / 2; e = TV.orbit(c, D, yaw, 6); w = int(np.clip(np.linalg.norm(hi - lo) / D * 960 * 1.25, 20, W)); h = max(8, int(w * H / W))
    im = TV.render(tr, e, c, w, h, fov=2 * np.degrees(np.arctan(w / 2 / 960)), spp=4, ao=6, ground=floor(lo, hi)); return TV.label(np.asarray(Image.fromarray(im).resize((W, H), Image.NEAREST)), '%d m, lod%d, %d tris' % (metres, l, len(tr[0])), 12)


def sheet(mod, name, out, W=440, H=340):
    M, kit = new_kit(mod, name); thr = M.THR.get(name) or M.THR[None]; old = old_spec(mod, name); rows = []; yaw = 35; memo = {}
    ot = old.get('lod_thresholds') or [0]; ot = [t * modelio.LOD_SCALE for t in ot][:len(old['lods'])] if not old.get('single_lod') else [0]
    def nt(l): return memo.setdefault(('n', l), None) or memo.__setitem__(('n', l), new_tris(kit, name, l)) or memo[('n', l)]
    def od(l): return memo.setdefault(('o', l), None) or memo.__setitem__(('o', l), TV.spec_tris(name, old, os.environ['MV_OUT'], l)) or memo[('o', l)]
    for what, f, th in (('before', od, ot), ('after', nt, thr)):
        t = f(0); rows.append([TV.label(view(t, name, W, H, yaw, 9, 0.72, spp=9, ao=10), '%s %s: %d tris' % (name, what, len(t[0]))), view(t, name, W, H, yaw - 80, 16, 1.2, spp=9, ao=10)] + [far(f, th, d, W, H, yaw) for d in (5, 20, 60)])
    os.makedirs(out, exist_ok=True); im = TV.sheet(rows); from PIL import Image; p = os.path.join(out, name + '.jpg'); Image.fromarray(im).save(p, quality=86); print(p)


if __name__ == '__main__':
    a = sys.argv[1:]; o = {}; names = []
    cmd = a.pop(0) if a else ''
    while a: x = a.pop(0); (o.__setitem__(x[2:], a.pop(0)) if x[:2] == '--' else names.append(x))
    if cmd not in ('check', 'sheet', 'quick'): raise SystemExit(__doc__)
    out = o.get('out', os.path.join(HERE, '..', 'out', 'tv')); os.makedirs(out, exist_ok=True); names = [n.split(':') for n in names]
    for mod, n in names:
        M, kit = new_kit(mod, n)
        if kit not in ALL: ALL.append(kit); kit.size = int(o.get('kit', 1024 if cmd != 'sheet' else kit.size))
    if o.get('only', '0' if cmd == 'sheet' else '1') == '1':
        for k in ALL: k.fn = {n: v for n, v in k.fn.items() if n in [x[1] for x in names]}
    tile_cache()
    for mod, n in names:
        if cmd == 'check': check(mod, n)
        elif cmd == 'quick': quick(mod, n, out, [float(y) for y in o.get('yaw', '35,-50').split(',')], int(o.get('lod', 0)))
        else: sheet(mod, n, out)
