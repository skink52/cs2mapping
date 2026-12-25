"""Rubber tree (two variants) and living bamboo clump with rebuilt crowns (round 7 R7-E; p_jungle.specs takes them from here,
MV_FOLIAGE_R7=0 gives the old models). Names: rubber_tree, rubber_tree_b, bamboo_clump.

Why new: the old crowns were a few plates 60-145 u wide, nearly level, each with its own small copy of a strip of 15-u leaves, and their
normals leaned to +z while the material drew both sides. A plate seen from its back took a normal that pointed down, so a crown was a
stack of level plates, some lime and some black: the cartoon leaf slab in r_path, n_gop_s_close and r_flag.
Here
  - the trunk, the tapping cut and cup, the collision hulls and the bounds are the old ones (the bounds to 0.1 u: the placer reads them,
    so no tree and no plant near one moves);
  - rubber: 7 lobes at different heights on forked limbs with sky between them; every lobe is ~18 leaf sprays of 40-56 u that grow out of
    its middle, a few darker ones inside. A leaflet is 6-8 u long, three on a stalk, whorled at the shoot ends as on Hevea;
  - bamboo: arching, hanging twigs along the upper half of each culm, thin leaves 8-13 u long, culms more straw than green;
  - every card is two single-sided quads back to back 0.7 u apart, both with the same soft normal (out from the lobe's middle, some from
    the tree's, some up). The shading does not depend on which side is seen or on how the game turns a back face's normal, and one pixel
    is still drawn once per card (the far quad is culled);
  - all cards of one strip share one atlas chart (p_grass' way), about 0.15 u a texel instead of 0.8 u;
  - LOD1 keeps ~55 % of the sprays, widened, LOD2 ~36 % and drops the tapping cup and the thin limbs.
Review of 23 Dec 2026: two sprays lie across the top of every rubber lobe (from the air each was a ring round a dark hole), leaves are duller (one
pale sun spot per lobe), and the bamboo has narrower leaves, more and lighter sprays, and culms that thin to a whip instead of ending as poles.
AI-generated (Claude) for skink52."""
import numpy as np
import geo
import modelio
import mv_geo as MG
import shaders as S
from noise import fbm, smoothstep
from p_grass import Strip, mix, strip_shader

GAP = 0.35                  # each quad of a card stands this far off the card's middle plane
_IMG = {}


# ---------------------------------------------------------------- painted sprays (world units, see p_grass.Strip)
def _ribbon(s, P, w, c, fold):
    """a broad leaf along P, widest at 40 %, pointed; one half lighter (folded along the midrib)"""
    t = np.linspace(0, 1, len(P)); hw = w * 0.5 * np.sin(np.pi * np.clip(t, 0, 1) ** 0.72) ** 0.75 + 0.05
    s.ribbon(P, hw, np.asarray(c) * 0.86, np.asarray(c) * 1.06, fold)


def _arc(p, a, l, droop, n=7):
    """a line from p at a (radians from straight up, + to the right), length l, falling over by droop radians toward straight down"""
    P = [np.asarray(p, float)]
    for i in range(n):
        q = (i + 0.5) / n; ang = a + droop * q ** 1.4 * (1.0 if np.sin(a) >= 0 else -1.0)
        P.append(P[-1] + l / n * np.array([np.sin(ang), np.cos(ang)]))
    return np.array(P)


# Hevea leaves: a dusty mid green, new growth yellower, a few old ones ochre. Mean of a strip about (0.33, 0.37, 0.20): next to the banyans'
# leaf (0.27, 0.31, 0.17) a lighter, slightly warmer green, not the old (0.22, 0.32, 0.10)
RB_DEEP, RB_MID, RB_NEW, RB_OLD = (0.195, 0.24, 0.125), (0.345, 0.40, 0.215), (0.45, 0.48, 0.275), (0.44, 0.38, 0.20)
BB_DEEP, BB_MID, BB_NEW, BB_OLD = (0.25, 0.31, 0.14), (0.41, 0.49, 0.25), (0.54, 0.60, 0.34), (0.58, 0.52, 0.31)
TWIG = (0.33, 0.28, 0.20)


def _tone(rng, d, pal, old):
    deep, mid_, new, dead = pal
    if rng.rand() < old: return np.asarray(dead) * rng.uniform(0.75, 1.1)
    c = mix(deep, mid_, min(1.0, 0.25 + d)); return mix(c, new, max(0.0, d - 0.55) * 1.3 * rng.rand()) * rng.uniform(0.90, 1.10)


def rubber_spray(seed, w=62.0, h=62.0, shoots=6, dark=1.0, q=6.8):
    """a branch end: a twig from the bottom middle, side shoots, and at each shoot's end a whorl of long-stalked leaves of three leaflets"""
    key = ('rub', seed, w, h, shoots, dark, q)
    if key in _IMG: return _IMG[key]
    rng = np.random.RandomState(seed); s = Strip(w, h, q); todo = []
    main = _arc((0.0, -1.0), rng.normal(0, 0.06), h * 0.74, rng.uniform(0.05, 0.25), 8)
    ends = [(main[-1], np.arctan2(*(main[-1] - main[-2])))]; tw = [(main, 0.75)]
    for i in range(shoots):
        f = 0.16 + 0.70 * (i + rng.uniform(0.1, 0.9)) / shoots; p = main[int(f * 8)]; sg = 1 if i % 2 else -1
        a = sg * rng.uniform(0.65, 1.15); l = w * rng.uniform(0.26, 0.40) * (1.05 - 0.45 * f)
        P = _arc(p, a, l, -rng.uniform(0.1, 0.5), 5); tw.append((P, 0.5)); ends.append((P[-1], np.arctan2(*(P[-1] - P[-2]))))
    for (e, a0) in ends:
        for k in range(rng.randint(7, 10)):
            a = a0 + rng.uniform(-1.9, 1.9); stalk = _arc(e, a, rng.uniform(3.0, 7.0), rng.uniform(0.1, 0.6), 3); d = rng.rand()
            tip = stalk[-1]; b = np.arctan2(*(stalk[-1] - stalk[-2])); L = rng.uniform(6.2, 9.4)
            for j, off in enumerate((-0.62, 0.62, 0.0)):
                todo.append((d + 0.05 * j, tip, b + off * rng.uniform(0.75, 1.2), L * (1.0 if off == 0 else 0.86), rng.uniform(2.7, 3.5), rng.uniform(0.0, 0.7), stalk if j == 0 else None))
    for P, wd in tw: s.ribbon(P, np.linspace(wd, wd * 0.45, len(P)), np.asarray(TWIG) * dark, np.asarray(TWIG) * 1.1 * dark, 0.2)
    lim = np.array([w / 2 - 0.8, h - 0.8])
    for d, tip, a, L, wd, dr, stalk in sorted(todo, key=lambda t: t[0]):
        c = _tone(rng, d, (RB_DEEP, RB_MID, RB_NEW, RB_OLD), 0.010) * dark
        P = _arc(tip, a, L, dr, 6)
        if np.abs(P[:, 0]).max() > lim[0] or P[:, 1].max() > lim[1] or P[:, 1].min() < 0.5: continue
        if stalk is not None: s.ribbon(stalk, np.full(len(stalk), 0.22), np.asarray((0.36, 0.34, 0.18)) * dark, np.asarray((0.38, 0.38, 0.2)) * dark, 0.1)
        _ribbon(s, P, wd, c, 0.13)
    _IMG[key] = s.done(); return _IMG[key]


def bamboo_spray(seed, w=58.0, h=66.0, dark=1.0, q=6.8):
    """a hanging bamboo branch: thin twigs that arch out of the bottom middle and fall over, narrow leaves in fans of 3-5 along them"""
    key = ('bam', seed, w, h, dark, q)
    if key in _IMG: return _IMG[key]
    rng = np.random.RandomState(seed); s = Strip(w, h, q); todo = []; tw = []
    lim = np.array([w / 2 - 0.6, h - 0.6])
    for i in range(7):
        a = (i - 3) * 0.20 + rng.normal(0, 0.06); P = _arc((rng.normal(0, 0.6), -1.0), a, h * rng.uniform(0.60, 0.97), rng.uniform(0.2, 0.8), 12)
        ok = (np.abs(P[:, 0]) < lim[0]) & (P[:, 1] < lim[1]); P = P[:len(P) if ok.all() else max(3, int(np.argmin(ok)))]; tw.append(P)      # a twig ends inside the picture
        for k in range(2, len(P)):
            if k < len(P) - 1 and rng.rand() < 0.22: continue                                                                            # bare lengths: light comes through
            b = np.arctan2(*(P[k] - P[k - 1])); sg = 1 if k % 2 else -1
            for j in range(rng.randint(2, 4) + (2 if k == len(P) - 1 else 0)):                                                          # a fan at every other joint, a fuller one at the tip
                off = sg * rng.uniform(0.15, 1.15) if j else rng.uniform(-0.3, 0.3); todo.append((rng.rand(), P[k] + rng.normal(0, 0.3, 2), b + off, rng.uniform(8.0, 14.5), rng.uniform(1.0, 1.55), rng.uniform(0.2, 1.0)))
    for P in tw: s.ribbon(P, np.linspace(0.34, 0.14, len(P)), np.asarray((0.45, 0.42, 0.22)) * dark, np.asarray((0.50, 0.47, 0.25)) * dark, 0.1)
    for d, p, a, L, wd, dr in sorted(todo, key=lambda t: t[0]):
        P = _arc(p, a, L, dr, 6); c = _tone(rng, d, (BB_DEEP, BB_MID, BB_NEW, BB_OLD), 0.025) * dark
        if np.abs(P[:, 0]).max() > lim[0] or P[:, 1].max() > lim[1] or P[:, 1].min() < 0.3: continue
        _ribbon(s, P, wd, c, 0.12)
    _IMG[key] = s.done(); return _IMG[key]


# ---------------------------------------------------------------- cards
def cards_mesh(cards, strips):
    """cards: dicts img, p (foot middle), u (width), v (height), sag (z drop of the far edge), c (the middle its normals leave), ax (the
    tree's middle), k = (lobe, tree, up) normal weights -> one mesh: two quads per card, one facing each way, same normals"""
    m = geo.Mesh()
    m.charts = [dict(w=im.shape[1] / 10.0, h=im.shape[0] / 10.0, mat='card', atlas='cut') for im, _ in strips]; m.parts = [geo.frame(img=i) for i in range(len(strips))]
    V, N, T, F, C = [], [], [], [], []; nv = 0
    unit = lambda a: a / (np.linalg.norm(a, axis=-1, keepdims=True) + 1e-9)
    for c in cards:
        p, u, v = (np.asarray(c[k], float) for k in 'puv'); g = unit(np.cross(u, v)); top = p + v + np.array([0, 0, -c.get('sag', 0.0)])
        P = np.array([p - u / 2, p + u / 2, top + u / 2, top - u / 2]); P[[0, 2]] += g * c.get('twist', 0.0) * np.linalg.norm(u)       # opposite corners lifted: a folded, not a flat, spray
        k = c.get('k', (0.6, 0.25, 0.3)); n = unit(k[0] * unit(P - c['c']) + k[1] * unit(P - c['ax']) + np.array([0, 0, k[2]]))
        t = np.array([[0, 0], [1, 0], [1, 1], [0, 1]], float)
        if c.get('flip'): t[:, 0] = 1 - t[:, 0]
        for sg, f in ((1, [[0, 1, 2], [0, 2, 3]]), (-1, [[0, 2, 1], [0, 3, 2]])):
            V.append(P + g * GAP * sg); N.append(n); T.append(t); F.append(np.array(f) + nv); C.append(np.full(2, c['img'])); nv += 4
    m.V, m.N, m.T, m.F, m.FC = np.vstack(V), np.vstack(N), np.vstack(T), np.vstack(F), np.concatenate(C); m.FP = m.FC.copy()
    return m


def only(m, fn):
    """the faces of a mesh whose chart passes fn(chart index, chart); charts and parts keep their numbers (every LOD needs the same list)"""
    ok = np.array([bool(fn(i, c)) for i, c in enumerate(m.charts)])[m.FC]; o = m.copy(); o.F, o.FC, o.FP = m.F[ok], m.FC[ok], m.FP[ok]
    use = np.unique(o.F); r = np.full(len(m.V), -1); r[use] = np.arange(len(use)); o.V, o.N, o.T, o.F = m.V[use], m.N[use], m.T[use], r[o.F]
    return o


def compact(lods):
    """charts and parts no face of any LOD uses are dropped (the old crown's), with the same numbering in every LOD"""
    use = np.unique(np.concatenate([m.FC for m in lods])); up = np.unique(np.concatenate([m.FP for m in lods])); n = len(lods[0].charts); assert all(len(m.charts) == n and len(m.parts) == len(lods[0].parts) for m in lods)
    rc = np.full(n, -1); rc[use] = np.arange(len(use)); rp = np.full(len(lods[0].parts), -1); rp[up] = np.arange(len(up))
    for m in lods: m.FC, m.FP = rc[m.FC], rp[m.FP]; m.charts = [m.charts[i] for i in use]; m.parts = [m.parts[i] for i in up]
    return lods


def corners(c):
    """the 8 vertices of a card (two quads), as cards_mesh places them"""
    return cards_mesh([dict(c, img=0)], [(np.zeros((1, 1, 4)), 0.0)]).V


def inside(cards, lo, hi):
    """cards that would leave the box are drawn back along their length until they fit"""
    out = []
    for c in cards:
        for _ in range(40):
            V = corners(c)
            if (V.min(0) >= lo - 1e-6).all() and (V.max(0) <= hi + 1e-6).all(): break
            c = dict(c, v=np.asarray(c['v']) * 0.96, u=np.asarray(c['u']) * 0.985)
        else: continue
        out.append(c)
    return out


def reach(cards, lo, hi):
    """LOD0: on every side but the bottom the card that is nearest to the box and points at it is made longer until it touches, so the
    model's bounds stay the old ones (the placer reads them) without moving any spray off its twig"""
    cards = inside(cards, lo, hi); used = set()
    for ax, sg, lim in ((0, -1, lo[0]), (0, 1, hi[0]), (1, -1, lo[1]), (1, 1, hi[1]), (2, 1, hi[2])):
        ext = lambda c: (corners(c)[:, ax] * sg).max()
        todo = []
        for i, c in enumerate(cards):
            d = np.asarray(c['v'])[ax] * sg
            if i not in used and not c.get('inner') and d > 0.35 * np.linalg.norm(c['v']): todo.append(((lim * sg - ext(c)) / d, i))
        for f, i in sorted(todo):
            c = dict(cards[i], u=np.asarray(cards[i]['u']) * min(1 + f, 1.25) ** 0.5, v=np.asarray(cards[i]['v']))
            for _ in range(12): c['v'] = c['v'] * (1 + (lim * sg - ext(c)) / (c['v'][ax] * sg))
            V = corners(c)
            if (V.min(0) >= lo - 0.02).all() and (V.max(0) <= hi + 0.02).all(): cards[i] = c; used.add(i); STRETCH.append(round(1 + f, 2)); break
        else: raise RuntimeError('no spray reaches side %d %d' % (ax, sg))
    return cards


STRETCH = []


# ---------------------------------------------------------------- rubber tree
RT_LO, RT_HI = np.array([-181.7, -199.9, -6.9]), np.array([202.8, 200.1, 489.9])       # the old model's bounds (props.json)
# lobes: x, y, z of the middle, radius, half height, height on the trunk where its limb leaves (0-1 of the last 90 u)
LOBES = dict(a=[(14, -6, 440, 64, 46, 1.0), (88, 34, 408, 60, 44, 0.80), (-6, 112, 380, 56, 44, 0.45), (-92, 50, 422, 58, 42, 0.90), (-80, -70, 372, 60, 42, 0.25),
                (30, -114, 400, 58, 44, 0.65), (118, -62, 366, 50, 38, 0.10)],
             b=[(-10, 22, 444, 58, 44, 1.0), (54, -44, 420, 62, 42, 0.95), (106, 60, 376, 58, 42, 0.35), (10, 120, 406, 54, 42, 0.70), (-106, 72, 366, 56, 38, 0.05),
                (-98, -38, 404, 60, 46, 0.75), (-28, -116, 374, 60, 40, 0.30)])
KEEP1, KEEP2 = 0.55, 0.36


def crown_cards(rng, L, ax, n=18, inner=3, size=(42.0, 57.0), imgs=(0, 1, 2), dark=3):
    """sprays of one lobe: outer ones grow out of the middle to the outline on a Fibonacci sphere, their faces turned mostly up; the inner
    ones are dark and small. Ordered so that any first part of the list covers the lobe evenly"""
    c = np.array(L[:3], float); R, H = L[3], L[4]; ga = np.pi * (3 - 5 ** 0.5); t0 = rng.uniform(0, 6.28); out = []
    for k in range(n):
        z = 1 - 2 * (k + 0.5) / n; z = z * 0.92 + 0.06; r = np.sqrt(max(0.0, 1 - z * z)); th = t0 + k * ga + rng.normal(0, 0.15); d = np.array([r * np.cos(th), r * np.sin(th), z])
        w = rng.uniform(*size); reach = np.array([R, R, H]) * rng.uniform(0.86, 1.16)
        tip = c + d * reach; v = d * w * 0.55 + np.array([d[0], d[1], 0.25 + 0.25 * z]) * w * 0.45      # sprays reach out, less up and down
        v = v / np.linalg.norm(v) * w; p = tip - v * rng.uniform(0.84, 0.98)
        up = np.array([0, 0, 1.0]) if abs(v[2]) < 0.9 * w else np.array([np.cos(th), np.sin(th), 0.0]); u = np.cross(v, up); u /= np.linalg.norm(u)
        ro = rng.choice((-1, 1)) * rng.uniform(0.15, 1.15); e = np.cross(v / w, u); u = u * np.cos(ro) + e * np.sin(ro)             # rolled round its own axis: 10-65 degrees off level
        out.append(dict(img=imgs[rng.randint(len(imgs))], p=p, u=u * w * rng.uniform(0.92, 1.08), v=v, sag=w * rng.uniform(0.04, 0.20), twist=rng.uniform(-0.10, 0.10), flip=rng.rand() < 0.5, c=c - np.array([0, 0, H * 1.0]), ax=ax, k=(0.6, 0.2, 0.5)))
    out = [out[i] for i in rng.permutation(n)]
    cr = np.random.RandomState(int(abs(L[0] * 7 + L[1] * 13 + L[2])) + 5)       # (review) from the air every lobe was a ring of sprays round a dark hole: two lie across its top, their feet to one side
    for k in range(2):
        th = t0 + 2.2 * k + cr.uniform(-0.5, 0.5); d = np.array([np.cos(th), np.sin(th), 0.0]); w = cr.uniform(46, 56); v = -d * w + np.array([0, 0, w * cr.uniform(-0.12, 0.10)]); ro = cr.uniform(-0.4, 0.4)
        u = np.array([d[1], -d[0], 0.0]) * np.cos(ro) + np.array([0, 0, np.sin(ro)])
        out.insert(1 + 6 * k, dict(img=imgs[cr.randint(len(imgs))], p=c + d * w * cr.uniform(0.45, 0.70) + np.array([cr.uniform(-6, 6), cr.uniform(-6, 6), H * cr.uniform(0.48, 0.70)]), u=u * w, v=v, sag=w * 0.12, twist=cr.uniform(-0.08, 0.08), flip=cr.rand() < 0.5,
                                 c=c - np.array([0, 0, H]), ax=ax, k=(0.6, 0.2, 0.5), cap=True))
    for k in range(inner):
        th = t0 + k * 2 * np.pi / inner; d = np.array([np.cos(th), np.sin(th), rng.uniform(-0.2, 0.3)]); w = rng.uniform(40, 50); u = np.cross(d, (0, 0, 1.0)); u /= np.linalg.norm(u)
        ro = rng.uniform(-0.9, 0.9); e = np.cross(d, u); u = u * np.cos(ro) + e * np.sin(ro)
        out.append(dict(img=dark, p=c - d * w * 0.25, u=u * w, v=d * w, sag=2.0, twist=0.05, flip=bool(k % 2), c=c - np.array([0, 0, H]), ax=ax, inner=True))
    return out


def thin(cards, keep, grow):
    """a coarser LOD: the first part of each lobe's sprays, larger, so the crown keeps its outline and cover"""
    o = []
    for L in cards:
        a = [c for c in L if not c.get('inner')]; b = [c for c in L if c.get('inner')]
        for c in a[:max(3, int(round(len(a) * keep)))] + b[:max(1, int(round(len(b) * keep)))]:
            if c.get('cap'): o.append(dict(c, p=np.asarray(c['p']) - np.array([0, 0, 7.0]))); continue          # not grown: they would stand over the crown as loose plates
            v = np.asarray(c['v']); o.append(dict(c, u=np.asarray(c['u']) * grow, v=v * (1 + (grow - 1) * 0.6), p=np.asarray(c['p']) - v * (grow - 1) * 0.35))
    return o


def pale_bark(ctx):
    """smooth grey rubber bark: blotches of lichen, faint uneven growth rings, fine upright cracks, a damp green foot. (The old one had a
    dark ring every 12 u all the way up, which read as stripes)"""
    P = ctx.P; f = lambda x, y, z, o, s: fbm(P[:, 0] * x, P[:, 1] * y, P[:, 2] * z, o, seed=s) * 0.5 + 0.5
    blot = smoothstep(0.38, 0.66, f(0.10, 0.10, 0.040, 4, 511)); c = mix3(S._c(0.50, 0.47, 0.40), S._c(0.37, 0.365, 0.31), blot)
    pale = smoothstep(0.60, 0.70, f(0.16, 0.16, 0.085, 3, 512)); c = mix3(c, S._c(0.60, 0.60, 0.53), pale * 0.45)
    lich = smoothstep(0.62, 0.72, f(0.22, 0.22, 0.13, 3, 513)); c = mix3(c, S._c(0.40, 0.45, 0.33), lich * 0.45)
    zz = P[:, 2] + 9.0 * (f(0.06, 0.06, 0.02, 2, 514) - 0.5); ring = smoothstep(0.90, 1.0, np.sin(zz * 0.21 + 4.0 * np.sin(zz * 0.033)) * 0.5 + 0.5) * smoothstep(0.45, 0.65, f(0.05, 0.05, 0.03, 2, 515))
    crack = smoothstep(0.66, 0.78, f(0.85, 0.85, 0.045, 3, 516)); c = c * (1 - 0.08 * ring - 0.22 * crack)[:, None]
    foot = smoothstep(90.0, 0.0, P[:, 2] - 30.0 * (f(0.09, 0.09, 0.05, 3, 517) - 0.5)); c = mix3(c, S._c(0.21, 0.24, 0.13), foot * 0.42)
    c = c * (0.55 + 0.45 * ctx.ao[:, None])
    return dict(color=np.clip(c, 0, 1), rough=np.full(ctx.n, 0.86, np.float32), height=(0.05 * ring - 0.16 * crack - 0.05 * blot).astype(np.float32))


def mix3(a, b, t):
    t = np.asarray(t, np.float32); t = t[:, None] if t.ndim == 1 else t
    return np.asarray(a, np.float32) * (1 - t) + np.asarray(b, np.float32) * t


# ---------------------------------------------------------------- the rubber tree's trunk (pt9, skink52: "the trunks of the trees near E look super low quality")
# Before: a straight 12-sided pipe that met the ground in a hard circle, its bark a blurred noise picture (6 px a unit, no fissure, a nearly flat normal map
# with bright rings) in an atlas shared by both ends of the tree. Now: the foot spreads into buttress roots that go under the ground, 18 sides, slight swellings,
# and the bark is CS2's own smooth grey poplar bark (colour and normal, Valve) as a tile, 1,024 px once round the trunk, about 14 px a unit; the lowest 75 u use the same picture
# with moss, damp and soil grown up over it (rubber_foot), so the two meet with no seam. Both tree models share the two materials. Bounds, hulls, the tapping
# cut's radius and every limb stay as they were. MV_RUBBER_TRUNK=0: the old trunk
import os as _os
TRUNK9 = _os.environ.get('MV_RUBBER_TRUNK', '1') != '0'
BARK, FOOT = 'materials/models/mv/stock/rubber_bark.vmat', 'materials/models/mv/stock/rubber_foot.vmat'
Z0, Z_FOOT, V_REP = -6.0, 69.0, 150.0                    # u: the trunk's lower end, where the mossy foot's picture ends, the height of one picture (2,048 px)


def _poplar():
    import vtexread as V
    refs = V.refs(V.vpk_read('models/foliage/trees/poplar/tree_poplar_bark.vmat_c')); got = {k: r for r in refs for k in ('color', 'normal') if '_%s_' % k in r}
    c = V.decode_vtex(V.vpk_read(got['color'] + '_c')).convert('RGB').resize((1024, 2048), 1); n = V.decode_vtex(V.vpk_read(got['normal'] + '_c')).convert('RGB').resize((1024, 2048), 1)
    c = (np.asarray(c, np.float32) / 255.0) ** 2.2; n = np.asarray(n, np.float32) / 127.5 - 1.0
    return c, n[..., :2]


def write_bark(outdir):
    """rubber_bark + rubber_foot: Valve's poplar bark, darker and greener (Hevea in the wet season), with pale lichen; the foot with moss"""
    from PIL import Image
    c, n = _poplar(); H, W = c.shape[:2]; u, v = np.meshgrid((np.arange(W) + 0.5) / W, (np.arange(H) + 0.5) / H); a = 2 * np.pi * u; b = 2 * np.pi * v; X = np.stack([np.cos(a), np.sin(a), np.cos(b) * 2, np.sin(b) * 2], -1).reshape(-1, 4)
    f = lambda k, o, sd: ((fbm(X[:, 0] * k + X[:, 2] * k * 0.7 + 3.1 * sd, X[:, 1] * k + X[:, 3] * k * 0.7, (X[:, 0] - X[:, 3]) * k * 0.4, o, seed=sd)) * 0.5 + 0.5).reshape(H, W)      # it tiles both ways
    lum = c.mean(-1); c = c * np.array([0.56, 0.56, 0.47]) * (0.80 + 0.35 * f(1.3, 3, 71))[..., None]
    lich = smoothstep(0.58, 0.70, f(4.2, 4, 72)) * smoothstep(0.30, 0.60, lum / lum.mean() * 0.5); c = c * (1 - 0.42 * lich[..., None]) + np.array([0.205, 0.235, 0.165]) * 0.42 * lich[..., None]
    alg = smoothstep(0.50, 0.75, f(1.1, 4, 73)); c = c * (1 - 0.35 * alg[..., None]) + c * np.array([0.70, 0.86, 0.48]) * 0.35 * alg[..., None]
    n = n * 1.35; to = lambda q: (np.clip(q, 0, 1) ** (1 / 2.2) * 255).round().astype(np.uint8)
    def norm(q): z = np.sqrt(np.clip(1 - (q ** 2).sum(-1, keepdims=True), 0.05, 1)); return ((np.concatenate([q, z], -1) / np.sqrt((q ** 2).sum(-1, keepdims=True) + z ** 2)) * 127.5 + 127.5).clip(0, 255).astype(np.uint8)
    rel = 'materials/models/mv/stock'; d = _os.path.join(outdir, rel); _os.makedirs(d, exist_ok=True)
    save = lambda q, nm: Image.fromarray(q).save(_os.path.join(d, nm))
    save(to(c), 'rubber_bark_color.png'); save(norm(n), 'rubber_bark_normal.png'); save((np.clip(0.80 + 0.12 * (1 - lum / lum.max()), 0, 1) * 255).astype(np.uint8), 'rubber_bark_rough.png')
    # the foot: the lower half of the same picture (rows 1024 ..), moss from the ground up, thickest in the hollows and between the roots, soil splashed over the lowest 14 u
    q = slice(H // 2, H); cf, nf = c[q].copy(), n[q].copy(); z = (1.0 - v[q]) * V_REP + Z0; hi = f(2.0, 4, 74)[q]; mic = f(9.0, 4, 75)[q]; lf = lum[q] / lum.mean()
    m = np.clip(smoothstep(0.0, 1.0, (46.0 * hi + 8.0 - z) / 22.0) * smoothstep(0.30, 0.62, mic * 0.65 + 0.35 * (1.6 - lf)), 0, 1) * smoothstep(Z_FOOT, Z_FOOT - 14.0, z)
    tip = fbm(X[:, 0] * 30, X[:, 1] * 30, X[:, 2] * 46, 3, seed=76).reshape(H, W)[q] * 0.5 + 0.5; moss = np.array([0.050, 0.068, 0.018]) * (0.55 + 1.1 * tip)[..., None] + np.array([0.030, 0.026, 0.0]) * mic[..., None]
    cf = cf * (1 - m[..., None]) + moss * m[..., None]; gy, gx = np.gradient(tip * m * 5.0); nf = nf * (1 - 0.7 * m[..., None]) + np.stack([-gx, gy], -1) * 0.8
    soil = smoothstep(15.0, 1.0, z - 9.0 * (mic - 0.5)) * 0.72; cf = cf * (1 - soil[..., None]) + np.array([0.060, 0.045, 0.030]) * (0.7 + 0.6 * tip)[..., None] * soil[..., None]
    save(to(cf), 'rubber_foot_color.png'); save(norm(np.clip(nf, -0.85, 0.85)), 'rubber_foot_normal.png'); save((np.clip(0.84 + 0.10 * m, 0, 1) * 255).astype(np.uint8), 'rubber_foot_rough.png')
    for nm in ('rubber_bark', 'rubber_foot'):
        open(_os.path.join(d, nm + '.vmat'), 'w', newline='\n').write('\n'.join(['// CS2 poplar bark (Valve) reworked for the mg_monsoon rubber trees', '', 'Layer0', '{', '\tshader "csgo_complex.vfx"', '\tF_SPECULAR 1',
            '\tTextureColor "%s/%s_color.png"' % (rel, nm), '\tTextureNormal "%s/%s_normal.png"' % (rel, nm), '\tTextureRoughness "%s/%s_rough.png"' % (rel, nm), '\tg_flMetalness "0.000"', '\tg_flModelTintAmount "1.000"',
            '\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"', '\tg_bFogEnabled "1"', '}']) + '\n')


def _stock9():
    import stock
    for k, v in (('rubber_bark', BARK), ('rubber_foot', FOOT)): stock.STOCK[k] = dict(vmat=v, mode='uv'); stock.GENERATORS[v] = write_bark
    return {'rbark': 'rubber_bark', 'rfoot': 'rubber_foot'}


def trunk9(var, lod):
    """the trunk in two tubes that share a ring at Z_FOOT, once round = one picture; the same middle line and the same radius at the tapping cut as before"""
    ph = dict(a=0.4, b=2.1)[var]; nb = dict(a=5, b=6)[var]; r = np.random.RandomState(dict(a=91, b=97)[var]); arms = [(ph + 2 * np.pi * (k + r.uniform(-0.22, 0.22)) / nb, r.uniform(0.65, 1.15), r.uniform(2.4, 3.6)) for k in range(nb)]
    top = np.array([10.0, -6.0, 330.0]); t_ = lambda z: np.clip((z + 6.0) / 336.0, 0, 1)
    line = lambda z: np.array([0, 0, z]) + np.array([10.0, -6.0, 0]) * t_(z) + np.sin(t_(z) * np.pi) * np.array([4.0, 3.0, 0])
    core = lambda z: float(np.interp(z, [-6, 20, 80, 330, 338], [11.6, 11.1, 10.75, 6.1, 4.0]))
    def rad(th, z):
        q = np.asarray(th, float); w = 9.5 * np.exp(-max(z + 3.0, 0.0) / 12.0) + 11.0 * np.exp(-max(z + 3.0, 0.0) / 3.6) + max(-3.0 - z, 0.0) * 1.2; o = np.zeros_like(q)
        for a, h, p in arms: o = np.maximum(o, h * np.maximum(np.cos((q - a + np.pi) % (2 * np.pi) - np.pi), 0.0) ** (p * 2.2))
        lump = 0.0 if lod == 2 else 0.42 * smoothstep(80.0, 120.0, z) + 0.25 * smoothstep(30.0, 12.0, z)
        return core(z) + w * (0.16 + 0.84 * o) + lump * (np.sin(2 * q + z * 0.021 + ph) + 0.7 * np.sin(3 * q - z * 0.034 + 2 * ph))
    sides = (22, 11, 7)[lod]
    zf = ([-6, -1.5, 2, 6, 11, 18, 30, Z_FOOT], [-6, 0, 6, 16, 34, Z_FOOT], [-6, 3, 18, Z_FOOT])[lod]; zt = ([Z_FOOT, 110, 155, 205, 255, 300, 330, 337], [Z_FOOT, 120, 185, 255, 330], [Z_FOOT, 190, 330])[lod]
    out = geo.Mesh(); fr = geo.frame(seed=22)
    for zs, mat, k in ((zf, 'rfoot', V_REP / 2), (zt, 'rbark', V_REP)):
        P = np.zeros((sides + 1, len(zs), 3)); th = np.linspace(0, 2 * np.pi, sides + 1)
        for j, z in enumerate(zs): c = line(z); q = rad(th, z); P[:, j] = np.stack([c[0] + q * np.cos(th), c[1] + q * np.sin(th), np.full(sides + 1, float(z))], 1)
        P[-1] = P[0]; m = geo.surface(P, mat, fr, w=75.0, h=float(zs[-1] - zs[0])); fn = m.face_normals(); mid = m.V[m.F].mean(1); ax = np.array([line(z)[:2] for z in mid[:, 2]])
        if (fn[:, :2] * (mid[:, :2] - ax)).sum(1).mean() < 0: m.F = m.F[:, ::-1]
        A = np.arctan2(m.V[:, 1] - np.array([line(z)[1] for z in m.V[:, 2]]), m.V[:, 0] - np.array([line(z)[0] for z in m.V[:, 2]])); u = np.array([np.argmin(np.linalg.norm(P[:, j] - v, axis=1)) for v, j in zip(m.V, [int(np.argmin(np.abs(np.asarray(zs) - z))) for z in m.V[:, 2]])], float) / sides
        i1 = m.T[:, 0] > 1.0 - 0.5 / sides; u[i1] = 1.0; m.T = np.stack([u, 1.0 - (m.V[:, 2] - Z0) / k], 1); m.recompute_normals(angle=75)
        out.add(m)
    # one normal over the ring the two tubes share: central differences of the shape itself
    e = 1.0
    for i, v in enumerate(out.V):
        z = float(v[2]); c = line(z); a = np.arctan2(v[1] - c[1], v[0] - c[0]); g = lambda aa, zz: np.append(line(zz)[:2] + rad(np.array([aa]), zz)[0] * np.array([np.cos(aa), np.sin(aa)]), zz)
        q = np.cross(g(a + 0.06, z) - g(a - 0.06, z), g(a, min(z + e, 337.0)) - g(a, max(z - e, Z0))); out.N[i] = q / np.linalg.norm(q)
    return out


def bark_uv(m, c0):
    """the limbs from chart c0 on: once round = one picture, its length at the same scale"""
    for c in range(c0, len(m.charts)):
        q = m.charts[c]
        if q['mat'] != 'rbark': continue
        i = np.unique(m.F[m.FC == c])
        if len(i): m.T[i] = np.stack([m.T[i, 0] + 0.37 * (c % 7), m.T[i, 1] * q['h'] / (2.0 * max(q['w'], 6.0)) + 0.13 * (c % 11)], 1)


def rubber_parts(var):
    """-> [LOD0, LOD1, LOD2] meshes, strips. The tapping cut, latex and cup (MV_RUBBER_TRUNK=0: the trunk too) are taken from p_jungle.rubber_tree"""
    import p_jungle as J
    rng = np.random.RandomState(dict(a=722, b=755)[var]); top = np.array([10.0, -6.0, 330.0]); ax = np.array([4.0, 0.0, 372.0]); L = LOBES[var]
    woods = []
    for lod in range(3):
        old = J.rubber_tree(0 if lod == 0 else 1); k_r = [i for i, c in enumerate(old.charts) if c['mat'] == 'rbark'][:3]                      # the trunk tube and its two caps
        m = only(old, lambda i, c: (i in k_r and not TRUNK9) or (c['mat'] not in ('rbark', 'card') and lod < 2))
        if TRUNK9: m.add(trunk9(var, lod))
        c_limb = len(m.charts)
        lr = np.random.RandomState(dict(a=31, b=47)[var])       # the same limbs in every LOD
        for i, (x, y, z, R, H, f) in enumerate(L):
            c = np.array([x, y, z], float); p0 = top + np.array([-0.8, 0.5, -90.0]) * (1 - f); far = np.hypot(x, y) > 40; p1 = c + np.array([0, 0, -H * 0.1]); sag = 0.07 if far else 0.0
            r0 = (4.9 if far else 5.8) * (1.0 - 0.12 * i / 6); sd = 6 if lod == 0 else 4
            m.add(MG.limb(p0, p1, r0, 1.3, 'rbark', 100 + i, sides=sd, n=5 if lod == 0 else 3 if lod == 1 else 2, sag=sag, caps=False))
            for j in range(2):                                              # two forks into the lobe
                a = lr.uniform(0, 6.28); t = 0.60 + 0.14 * j; q0 = p0 + (p1 - p0) * t - np.array([0, 0, sag * np.linalg.norm(p1 - p0) * np.sin(np.pi * t)]);        # on the limb
                q1 = c + np.array([np.cos(a) * R * 0.62, np.sin(a) * R * 0.62, H * lr.uniform(-0.1, 0.45)])
                fk = MG.limb(q0, q1, 2.1, 0.7, 'rbark', 200 + 10 * i + j, sides=4 if lod == 0 else 3, n=2 if lod == 0 else 1, wob=1.5 if lod == 0 else 0.0, caps=False)
                if lod < 2: m.add(fk)
                else: m.charts += [dict(ch) for ch in fk.charts]; m.parts += [dict(p) for p in fk.parts]
        if TRUNK9: bark_uv(m, c_limb)
        woods.append(m)
    strips = [(rubber_spray(11 + (0 if var == 'a' else 40)), 0.22), (rubber_spray(23 + (0 if var == 'a' else 40), shoots=7), 0.22), (rubber_spray(35 + (0 if var == 'a' else 40), shoots=5), 0.22), (rubber_spray(47, dark=0.68), 0.25)]
    lob = [crown_cards(rng, l, ax, n=18 if i else 20) for i, l in enumerate(L)]
    for i in range(5):                                                      # single sprays that leave a lobe outward break the round outlines; their foot is inside it
        x, y, z, R, H, _ = L[1 + i]; a = np.arctan2(y, x) + rng.uniform(-0.9, 0.9); w = rng.uniform(44, 56); d = np.array([np.cos(a), np.sin(a), rng.uniform(-0.25, 0.25)]); u = np.array([-np.sin(a), np.cos(a), rng.uniform(-0.6, 0.6)])
        lob[1 + i].insert(2, dict(img=i % 3, p=np.array([x, y, z]) + d * np.array([R, R, H]) * 0.62, u=u / np.linalg.norm(u) * w, v=d / np.linalg.norm(d) * w, sag=w * 0.18, twist=0.08, c=np.array([x, y, z - H]), ax=ax, k=(0.6, 0.2, 0.5)))
    sets = [[c for l in lob for c in l], thin(lob, KEEP1, 1.26), thin(lob, KEEP2, 1.70)]
    out = []
    for w, cs in zip(woods, sets):
        w.add(cards_mesh(reach(cs, RT_LO, RT_HI) if w is woods[0] else inside(cs, RT_LO, RT_HI), strips)); out.append(w)
    return compact(out), strips


# ---------------------------------------------------------------- bamboo clump
BC_LO, BC_HI = np.array([-83.5, -144.0, -4.1]), np.array([118.1, 110.7, 296.2])


def bamboo_parts():
    import p_jungle as J
    rng = np.random.RandomState(821); old0, old1 = J.bamboo_clump(0), J.bamboo_clump(1); lob = []; woods = []
    for o in (old0, old1):
        m = only(o, lambda i, c: c['mat'] == 'culm')
        for p in m.parts:
            if p.get('live', 0) > 0: p['r7culm'] = 1; p['live'] = 0.15 + 0.40 * (p['seed'] * 0.618 % 1.0); p['tone'] = 0.15
        woods.append(m)
    # the culms' middle lines: the ring centres of each old tube (sides + 1 points per ring)
    r2 = np.random.RandomState(21)
    for k in range(11):                                                     # p_jungle.bamboo_clump's own numbers for the culms, its card draws skipped over
        a = r2.uniform(0, 2 * np.pi); r = 20 * np.sqrt(r2.rand()); base = np.array([r * np.cos(a), r * np.sin(a), -4.0]); H = r2.uniform(190, 300) if k else 300.0
        off = np.array([np.cos(a), np.sin(a), 0.0]) * r2.uniform(20, 70) * (H / 300.0); r2.uniform(2.2, 3.4); r2.uniform(0.75, 1.0)
        for j in range(6): r2.uniform(0.45, 1.0); r2.uniform(0, 1); r2.uniform(58, 80); r2.uniform(60, 84); r2.uniform(0.15, 0.5); r2.rand(); r2.randint(2); r2.uniform(0.3, 0.7)
        at = lambda t: base + t * np.array([0, 0, H]) + t ** 2.2 * off
        for m in woods:                                                     # (review) the culms ended as blunt poles over the leaves: the top third thins to a whip
            pi = [i for i, q in enumerate(m.parts) if q.get('r7culm')][k]; vi = np.unique(m.F[m.FP == pi]); t = np.clip((m.V[vi, 2] + 4.0) / H, 0, 1); f = 1 - 0.68 * smoothstep(0.62, 1.0, t); q = np.array([at(x) for x in t]); m.V[vi] = q + (m.V[vi] - q) * f[:, None]
        cs = []; n = 7; t0 = rng.uniform(0, 6.28)
        for j in range(n):
            t = 0.57 + 0.43 * ((j + rng.uniform(0.1, 0.9)) / n) ** 0.9 if j < n - 1 else 0.985; p = at(t); th = t0 + j * 2.4 + rng.normal(0, 0.35); out_ = a + rng.normal(0, 1.0)
            th = th if j % 3 and j < n - 1 else out_; d = np.array([np.cos(th), np.sin(th), 0.0]); l = rng.uniform(36, 54) * (1.0 - 0.30 * smoothstep(0.75, 1.0, t)); w = l * rng.uniform(0.62, 0.86)
            rise = rng.uniform(-0.45, 0.45) if t < 0.90 else rng.uniform(0.5, 1.2); v = d * l + np.array([0, 0, rise * l]); v = v / np.linalg.norm(v) * l
            ro = rng.choice((-1, 1)) * rng.uniform(0.30, 1.45); u0 = np.array([-d[1], d[0], 0.0]); e = np.cross(v / l, u0); u = u0 * np.cos(ro) + e * np.sin(ro)
            sag = l * rng.uniform(0.30, 0.65); low = p[2] + v[2] - sag - 0.5 * w * abs(u[2]); v[2] += max(0.0, 106.0 - low)              # no leaf in a standing player's view line (the old lowest: 67 u)
            q = dict(img=int(rng.randint(3)), p=p - v * 0.04, u=u * w, v=v, sag=sag, twist=rng.uniform(-0.14, 0.14), flip=rng.rand() < 0.5, c=np.array([p[0] * 0.6, p[1] * 0.6, p[2] - 30.0]), ax=np.array([10.0, -10.0, 130.0]), k=(0.5, 0.3, 0.5))
            for _ in range(60):                                          # no corner of a leaf card under 108: over a standing player's eyes
                if corners(q)[:, 2].min() >= 108.0: break
                q['v'] = q['v'] + np.array([0, 0, 2.0]); q['sag'] *= 0.97
            cs.append(q)
        cs = [cs[-1]] + cs[:-1]; tip = cs[0]
        lob.append([tip] + [cs[1 + i] for i in rng.permutation(n - 1)])
    strips = [(bamboo_spray(61), 0.10), (bamboo_spray(73), 0.10), (bamboo_spray(85), 0.10)]
    sets = [[c for l in lob for c in l], thin(lob, 0.55, 1.30)]              # the culms are most of it: a third LOD would save nothing
    out = []
    for w, cs in zip(woods, sets):
        w.add(cards_mesh(reach(cs, BC_LO, BC_HI) if w is woods[0] else inside(cs, BC_LO, BC_HI), strips)); out.append(w)
    return compact(out), strips


# ---------------------------------------------------------------- specs
LOD_T = (75.0, 190.0)        # switch at 1,080 u and 2,740 u from the bounds' middle at 1080p (check_world.LOD_UNIT 14.4)


def _spec(parts, hulls, cut=1024, stock_map=None, size=1024):
    import p_jungle as J
    lods, strips = parts; sh = J._sh(); st = strip_shader(strips); sh['card'] = lambda c: dict(st(c), rough=np.full(c.n, 0.93, np.float32)); sh['rbark'] = pale_bark
    return dict(lods=lods, lod_thresholds=[0.0] + [t / modelio.LOD_SCALE for t in LOD_T[:len(lods) - 1]], size=size, decal_size=256, ground=0.0, surface='wood', metal=False, shaders=sh, decal_imgs={}, stock=stock_map or {},
                hulls=hulls, normal_strength=1.0, atlases={'main': dict(size=size, fixed=size != 1024), 'cut': dict(size=cut, alpha=lambda b: b['metal'], metal=False, fill=0.94, backfaces=False)})


def specs():
    B = MG.pts_box; rh = lambda: [B(-9, -9, 0, 11, 9, 170), B(-3, -10, 170, 16, 4, 330)]          # the old hulls, unchanged
    kw = dict(stock_map=_stock9(), size=256) if TRUNK9 else {}       # what is left in the atlas: the cut, the latex, the spout and the cup
    return {'rubber_tree': lambda: _spec(rubber_parts('a'), rh(), **kw), 'rubber_tree_b': lambda: _spec(rubber_parts('b'), rh(), **kw),
            'bamboo_clump': lambda: _spec(bamboo_parts(), [B(-20, -20, 0, 20, 20, 150)])}
