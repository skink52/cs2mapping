"""mg_monsoon: the big views (design/monsoon_vistas/README.md). What stands beyond the sky shell, composed for 15 places in the map.
AI-generated (Claude) for skink52. Not compiled, not seen in game.

The 3D skybox only: the main map does not change by one node. make_sky.py calls it. Own random streams: with a part off, nothing else moves.
  MV_VISTA=0          all of it off: the skybox as before, node for node
  MV_VISTA_KARST=0    the random horizon towers and K5 / K7 / K8 as before, instead of the composed massifs below
  MV_VISTA_MIST=0     the mist rings and cloud cards of round 6 J2, instead of torn mist at the feet of the massifs
  MV_VISTA_PAINT=0    the second layer is lit rock like the first and there is no far ridge (else both are opaque with the haze painted in)
  MV_VISTA_FAR=1      brightness of the painted haze, if it does not meet the sky's horizon on the PC
  MV_VISTA_STORM=0    no storm front and rain curtains in the south-west
  MV_VISTA_LIGHT=0    no break in the cloud over the temple (north-east, where the sun stands)
  MV_VISTA_ROCK=0.7   how light the far rock is (a factor on its vertex tint; the one number to set after the first render on the PC). 0.7, not 1:
                      CS2 screenshots of the old karst (mean tint 0.71) are much paler than the sky; this rock has 0.24 at 1 and 0.17 at 0.7
  MV_VISTA_THIN=0     the small banyans of the middle band stay full trees (else cards: 8 triangles for about 4,800),
                      and the two grey smoke columns nobody notices stay (each is a stack of translucent sprites)
"""
import os, math
import numpy as np
import vmesh
from noise import fbm

ON = os.environ.get('MV_VISTA', '1') != '0'
def on(part): return ON and os.environ.get('MV_VISTA_' + part, '1') != '0'

K = 16.0
SEED = 7041
ROCK = 'materials/de_ancient/hr_ancient_blend_groundrock01-groundmoss02-wet-b.vmat'
FAR_V = float(os.environ.get('MV_VISTA_FAR', '1') or 1)               # painted haze against the sky picture's horizon: 1 = mv_env's measured horizon colour
ROCK_V = 0.62 * float(os.environ.get('MV_VISTA_ROCK', '0.7') or 0.7)      # the far rock must stay under the sky's value: judge with the game's texture, then set this once
# massifs: (bearing from the map's centre, distance of the main tower past the shell, its height, towers, why it stands there).
# Add new ones at the end: the place in the list is the random seed, so the others keep their shape. Tall enough to show over the 480-640 u walls and the canopy from the valley floor: about 17 deg up from the bridge.
MASSIFS = [
    (183.0, 3700.0, 5400.0, 5, 'west: the end of the river line (bridge, bend, falls, US road crest)'),
    (171.0, 9600.0, 6300.0, 4, 'its second layer, taller and fainter'), (199.0, 5600.0, 3200.0, 3, 'its shoulder toward the storm'),
    (147.0, 5000.0, 5700.0, 5, 'north-west: the highest, over the PAVN hill, from the US gate and climb'),
    (138.0, 11000.0, 7600.0, 4, 'its second layer, taller and fainter'), (121.0, 3000.0, 2300.0, 2, 'its low step'),
    (110.0, 4600.0, 4300.0, 3, 'north: paddies and the US north slope'), (98.0, 5000.0, 6500.0, 4, 'second layer'), (78.0, 3200.0, 2500.0, 2, 'low step'),
    (54.0, 4800.0, 5200.0, 4, 'left post of the gap the light comes through'), (5.0, 3700.0, 6500.0, 4, 'right post of the gap'),
    (31.0, 12500.0, 1500.0, 2, 'low and far inside the gap: depth, and the sky stays open over the temple'),
    (-11.0, 7200.0, 5000.0, 3, 'east, from the PAVN road crest'),
    (-31.0, 5200.0, 4800.0, 4, 'south-east: behind the firebase, from the PAVN gate and climb'), (-41.0, 10500.0, 6600.0, 4, 'second layer'), (-19.0, 3000.0, 2100.0, 2, 'low step'),
    (-91.5, 4300.0, 7000.0, 3, 'south: the tooth in the gap at the end of the PAVN paddy trail'), (-63.0, 9500.0, 3100.0, 2, 'second layer'), (-74.0, 3600.0, 2600.0, 2, 'low step'),
    (231.0, 4200.0, 3600.0, 3, 'south-west: pale rock in front of the storm'), (212.0, 8200.0, 3100.0, 2, 'second layer'), (251.0, 9200.0, 4200.0, 3, 'half inside the rain'),
    (160.0, 4100.0, 6400.0, 1, 'one tall rock in the slot of sky beside the falls gate, between the temple towers from the bridge'),
]
FORM = {16: 3, 3: 1, 13: 1, 12: 3, 10: 3, 22: 3}               # main tower's form where the view asks for one: 0, 1 a block; 2 a blade with a sloping crest; 3 a slim, leaning tooth
SHAPE = {22: 37, 12: 29}                    # another seed for a massif whose own one gives a poor shape from where it matters


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


# ---------------------------------------------------------------- karst
def towers(shell_dist, avoid):
    """[(x, y, r, h, seed, hero, form)]: every tower of every massif; feet r x 1.35 stay past the shell and off `avoid` [(x, y, r)] (the temples)"""
    out = []
    for m, (b, dist, H, n, _) in enumerate(MASSIFS):
        m0 = m; m = SHAPE.get(m, m); rs = np.random.RandomState(SEED + 13 * m); ux, uy = math.cos(math.radians(b)), math.sin(math.radians(b)); s = 4000.0
        while shell_dist(ux * s, uy * s) < dist: s += 50.0
        r0 = H * rs.uniform(0.29, 0.37); px, py = -uy, ux; side = 1.0 if rs.rand() < 0.5 else -1.0
        for k in range(n):
            if k == 0: x, y, r, h = ux * s, uy * s, r0, H
            else:                                                    # a stepped shoulder: one side runs out further, heights fall away from the main tower
                sd = side if k % 2 else -side; g = (k + 1) // 2; h = H * (0.80 - 0.20 * g) * rs.uniform(0.82, 1.12); r = max(h * rs.uniform(0.34, 0.52), 420.0)
                a = r0 * (0.35 + 0.90 * g * (1.0 if sd == side else 0.8)); x = ux * s + px * sd * a + ux * rs.uniform(-0.5, 0.7) * r0; y = uy * s + py * sd * a + uy * rs.uniform(-0.5, 0.7) * r0
            for _ in range(60):
                if shell_dist(x, y) >= r * 1.35 + 250.0 and all(math.hypot(x - p, y - q) > r * 1.3 + 0.7 * w for p, q, w in avoid): break
                x += ux * 100.0; y += uy * 100.0
            else: continue
            out.append((x, y, r, h, 500 + 17 * m + k, k == 0, FORM.get(m0, (17 * m + k) % 4) if k == 0 else (17 * m + k) % 4))
    return out


HAZE_TOP = 8800.0                           # u over the towers' feet: the painted picture's clear end (v 0); the tallest painted tower is ~8,300
def haze_v(z, t, z0):
    """the painted tower picture's v at height z. It was 1 - t, the share of the tower's OWN height, so a low tower's hazy foot (as bright as the sky) stood cut
    out in front of the clear dark flank of a taller one behind it: pale, hard-edged facets on the skyline (fix round 23 Dec 2026). Haze lies by height
    over the ground, the same for every tower. MV_VISTA_HAZEV=0: as before"""
    if os.environ.get('MV_VISTA_HAZEV', '1') == '0': return 1.0 - t
    return float(np.clip(1.0 - (z - z0) / HAZE_TOP, 0.0, 1.0))


def crossings(p, T):
    """where the upright line through p meets the triangles T: heights, and +1 where it leaves the solid going up, -1 where it enters"""
    a, b, c = T[:, 0, :2] - p[:2], T[:, 1, :2] - p[:2], T[:, 2, :2] - p[:2]; x = lambda q, w: q[:, 0] * w[:, 1] - q[:, 1] * w[:, 0]; u, v, w = x(b, c), x(c, a), x(a, b); A = u + v + w
    hit = ((u >= 0) & (v >= 0) & (w >= 0) | (u <= 0) & (v <= 0) & (w <= 0)) & (np.abs(A) > 1e-6); return (u[hit] * T[hit, 0, 2] + v[hit] * T[hit, 1, 2] + w[hit] * T[hit, 2, 2]) / A[hit], np.sign(A[hit])


def tower_mesh(x, y, r, h, seed, hero, form, z0, group, back_cull, far=0.0):
    """one limestone tower. Outline: buttresses between deep wandering cracks, each with its own height; ledges that step the wall in over part of the way
    round (shoulders), undercut below; a leaning, bending axis; a broken crown. Values: pale scars, grey wall, dark cracks, overhangs and cave mouths, green
    on the ledges and down the cracks. far > 0.5: opaque and unlit, haze painted in (material `far`). -> (triangles, places for trees)"""
    rs = np.random.RandomState(seed); painted = far > 0.5 and on('PAINT'); n_th, n_t = (40, 15) if painted else (74, 29) if hero else (50, 22) if r > 950.0 else (34, 17)
    th = np.linspace(0, 2 * np.pi, n_th, endpoint=False); t = np.unique(np.round(np.r_[np.linspace(0, 0.93, n_t - 2), 0.965, 0.99], 4)); n_t = len(t) - 1; T = np.tile(t, (n_th, 1)); H = np.tile(th[:, None], (1, n_t + 1)); C, S = np.cos(H), np.sin(H)
    r = r * (1.0, 1.08, 1.12, 0.72)[form]; face = math.atan2(-y, -x)                                       # face: the side the map sees
    def dang(a): return np.abs((H - a + np.pi) % (2 * np.pi) - np.pi)
    lump = fbm(C * 1.2 + seed, S * 1.2, T * 1.5, 3, seed=11 + seed); fine = fbm(C * 8.0, S * 8.0 + seed, T * 9.0, 3, seed=13 + seed); wob = fbm(C * 0 + seed * 0.7, T * 3.1, 0 * T, 3, seed=14 + seed)
    # cracks part the tower into buttresses; every buttress has its own height
    nc = rs.randint(6, 10); ca = np.sort((np.arange(nc) + rs.uniform(-0.38, 0.38, nc)) * 2 * np.pi / nc + rs.uniform(0, 6.28)); crack = np.zeros_like(T); edge = []
    for a in ca:
        w = rs.uniform(0.07, 0.15); a_ = a + 0.30 * wob * rs.uniform(-1, 1); lo = rs.uniform(-0.2, 0.35); d = np.abs((H - a_ + np.pi) % (2 * np.pi) - np.pi)
        crack = np.maximum(crack, rs.uniform(0.55, 1.0) * np.exp(-(d / w) ** 2) * smooth(lo, lo + 0.15, T))
    sec = (np.searchsorted(ca, np.where(th < ca[0], th + 2 * np.pi, th) if ca[-1] > 2 * np.pi else th) % nc); off = rs.uniform(-0.24, 0.05, nc); off[rs.randint(nc)] = 0.02; bh = off[sec]; bh = (np.roll(bh, 1) + 2 * bh + np.roll(bh, -1)) / 4.0
    but = rs.uniform(-0.05, 0.09, nc)[sec][:, None]                                                         # some stand out, some lie back
    P = 1.0 + 0.24 * (1 - smooth(0.0, 0.10, T)) - 0.12 * T + 0.05 * np.sin(np.pi * smooth(0.1, 0.9, T)) + but * smooth(0.02, 0.2, T); green = 0.8 * (1 - smooth(0.02, 0.13, T)); dark = np.zeros_like(T)
    nl = rs.randint(3, 5) if hero else rs.randint(2, 4); at = np.sort(rs.uniform(0.18, 0.80, nl))
    for a in at:                                                                                            # shoulders: a step in, a dark undercut below it
        arc = smooth(rs.uniform(-0.6, 0.0), 0.55, np.cos(H - rs.uniform(0, 6.28))); k = rs.uniform(0.18, 0.40) * arc; aa = a + 0.07 * lump
        P = P * (1 - k * smooth(aa - 0.005, aa + 0.045, T)); green = np.maximum(green, arc * np.exp(-((T - aa - 0.03) / 0.028) ** 2)); u = arc * np.exp(-((T - aa + 0.055) / 0.030) ** 2); P = P * (1 - 0.07 * u); dark = np.maximum(dark, 0.85 * u)
    for _ in range(rs.randint(3, 6) if hero else rs.randint(1, 3)):                                         # cave mouths, on the side the map sees
        e = (dang(face + rs.uniform(-1.1, 1.1)) / rs.uniform(0.10, 0.22)) ** 2 + ((T - rs.uniform(0.14, 0.62)) / rs.uniform(0.030, 0.065)) ** 2; u = 1 - smooth(0.5, 1.5, e + 0.8 * fine); P = P * (1 - 0.13 * u); dark = np.maximum(dark, u)
    scar = np.zeros_like(T)
    for _ in range(rs.randint(3, 6) if hero else rs.randint(1, 4)):                                         # fresh rock where a slab fell: pale, hard-edged, no green
        e = (dang(face + rs.uniform(-1.2, 1.2)) / rs.uniform(0.14, 0.34)) ** 2 + ((T - rs.uniform(0.25, 0.80)) / rs.uniform(0.07, 0.17)) ** 2; scar = np.maximum(scar, 1 - smooth(0.75, 1.0, e + 1.3 * fine))
    dome = rs.uniform(0.70, 0.86); q = np.clip((T - dome) / (1 - dome), 0, 1); P = P * np.sqrt(np.clip(1 - q ** rs.uniform(1.8, 4.0), 0.012, 1)); green = np.maximum(green, 0.95 * smooth(0.25, 0.9, q + 0.6 * lump + 0.4 * fine))
    a1, a2 = rs.uniform(0, 3.14, 2); ea, eb = rs.uniform(1.1, 1.4) * (1.25 if form == 2 else 1.0), rs.uniform(0.76, 0.95) * (0.70 if form == 2 else 1.0)
    ell = 1.0 / np.sqrt((np.cos(th - a1) / ea) ** 2 + (np.sin(th - a1) / eb) ** 2); ell = ell * (1 + 0.08 * np.cos(3 * th + a2)); ell /= ell.mean()
    R = np.maximum(r * P * ell[:, None] * (1.0 + 0.32 * lump + 0.085 * fine - 0.20 * crack), r * 0.05)
    lz = fbm(C * 1.1 + 3.0, S * 1.1, 0 * T + seed, 2, seed=14 + seed); tl = (rs.uniform(0.20, 0.32) * np.cos(th - a1) if form == 2 else rs.uniform(0.04, 0.16) * np.cos(th - rs.uniform(0, 6.28)))[:, None]
    kn = fbm(R * C / r * 1.9 + seed, R * S / r * 1.9, 0 * T + 3.1, 3, seed=18 + seed)
    Z = z0 + h * (T * (1 + bh[:, None] * smooth(0.25, 0.85, T) * (1 - 0.55 * q)) + 0.10 * lz * np.sin(np.pi * T) + tl * smooth(0.35, 0.8, T) * (1 - 0.75 * q) + 0.11 * kn * smooth(0.0, 0.6, q) - 0.05 * crack * smooth(0.6, 0.9, T)); Z = np.maximum.accumulate(Z + np.arange(n_t + 1) * 1e-3 * h, 1)
    ld, b1, b2 = rs.uniform(0, 6.28, 3); lean = r * (rs.uniform(0.40, 0.70) if form == 3 else rs.uniform(0.05, 0.30)) * t ** 1.4; ax, ay = x + math.cos(ld) * lean + r * 0.10 * np.sin(t * 5 + b1) * t, y + math.sin(ld) * lean + r * 0.10 * np.sin(t * 6 + b2) * t
    X = ax + R * C; Y = ay + R * S
    V = np.stack([X.ravel(), Y.ravel(), Z.ravel()], 1); ix = np.arange(n_th * (n_t + 1)).reshape(n_th, n_t + 1); F = [[ix[i, j], ix[(i + 1) % n_th, j], ix[(i + 1) % n_th, j + 1], ix[i, j + 1]] for i in range(n_th) for j in range(n_t)]
    ci = len(V); V = np.vstack([V, [X[:, -1].mean(), Y[:, -1].mean(), Z[:, -1].mean() + 0.004 * h]]); F += [[ix[i, n_t], ix[(i + 1) % n_th, n_t], ci] for i in range(n_th)]
    F = back_cull(V, F, n_th, n_t); used = sorted({q for f in F for q in f}); re_ = {q: i for i, q in enumerate(used)}; G = [[re_[q] for q in f] for f in F]
    if painted:                                                                                             # u 0 looks at the sun, v 0 the top
        import mv_env
        u0 = math.radians(mv_env.env()['sun_bearing']) / (2 * np.pi); uv = []
        for f in F:
            i0 = f[0] // (n_t + 1) if f[0] != ci else f[1] // (n_t + 1); w_ = []
            for q in f:
                if q == ci: w_.append(((i0 + 0.5) / n_th - u0, haze_v(V[q, 2], 1.0, z0))); continue
                i_, j_ = divmod(q, n_t + 1); w_.append(((i_ + (n_th if i_ < i0 - n_th // 2 else -n_th if i_ > i0 + n_th // 2 else 0)) / n_th - u0, haze_v(V[q, 2], t[j_], z0)))
            uv.append(w_)
        vmesh.mesh_node(vmesh.polymesh_open(V[used] / K, G, [MATS['far']] * len(G), uvs=uv), group, bake=False, shadows=False, visexclude=True, physics='none'); return sum(len(f) - 2 for f in F), []
    moss = np.clip(green + 0.35 * lump * (green > 0.15) + 0.65 * np.clip(fine + 0.05, 0, 1) + 0.55 * crack * smooth(-0.3, 0.3, lump + 0.3) + 0.10, 0, 1) * (1 - 0.95 * scar) * (1 - 0.8 * dark)
    band = 0.09 * np.sin(T * rs.uniform(17, 27) + 7.0 * lump + 3.0 * wob); streak = np.clip(0.5 - 1.2 * fbm(C * 5.3 + 5, S * 5.3, T * 1.5, 3, seed=15 + seed), 0, 1)
    v = (0.36 + 0.10 * smooth(0.0, 0.5, T)) * (1 + band) * (1.0 - 0.45 * streak * (1 - moss)) * (1 + 0.40 * moss); v = v * (1 - scar) + (0.80 + 0.5 * band) * scar; v = v * (1 - 0.80 * np.clip(crack - 0.15, 0, 1) * (1 - 0.6 * scar)) * (1 - 0.86 * dark); v = np.clip(v * ROCK_V, 0.02, 1.0)
    warm = np.clip(0.3 + 1.2 * fbm(C * 2.0, S * 2.0 + 7, T * 2.5, 2, seed=16 + seed) + 0.5 * scar, 0, 1) * (1 - moss)
    ti = np.stack([v, v * (1 - 0.04 * warm), v * (1 - 0.12 * warm), np.ones_like(v)], -1).reshape(-1, 4); ti = np.vstack([ti, [0.4 * ROCK_V] * 3 + [1.0]]); pa = np.zeros((len(V), 4)); pa[:-1, 0] = moss.ravel(); pa[-1, 0] = 1.0
    vmesh.mesh_node(vmesh.polymesh_open(V[used] / K, G, [ROCK] * len(F), scale=0.5 / K, paint=pa[used], tint=ti[used]), group, bake=True, shadows=True, smoothing=52.0)
    # trees: the foot inside the rock, the wall steep enough behind it or the ledge wide enough to hide it. put_card gets (x, y, foot z, height)
    Tr = np.array([[V[f[0]], V[f[a]], V[f[a + 1]]] for f in F for a in range(1, len(f) - 1)])
    def inside(px, py, pz):
        z, sg = crossings((px, py), Tr); return sg[z > pz].sum() >= 1 and len(z) and z[z > pz].min() - pz > 20.0
    sh = [(i, j) for i in range(n_th) for j in range(3, n_t) if green[i, j] > 0.6 and math.cos(th[i] - face) > -0.3 and t[j] < 0.80]; out = []
    for q in (rs.choice(len(sh), min(len(sh), 40), replace=False) if sh else []):
        i, j = sh[q]; ht = rs.uniform(170.0, 310.0); k = 1 - min(0.30 * ht / R[i, j], 0.5); px, py = ax[j] + R[i, j] * k * C[i, j], ay[j] + R[i, j] * k * S[i, j]; pz = Z[i, j] - 0.22 * ht; w = 0.27 * ht
        if inside(px, py, pz) and all(inside(px + w * math.cos(a), py + w * math.sin(a), pz) for a in np.arange(16) * math.pi / 8): out.append((px, py, pz, ht))
        if len(out) >= (16 if hero else 4): break
    return sum(len(f) - 2 for f in F), out


def build_karst(tw, height, group, back_cull, put_card):
    """the massifs -> (towers, triangles, [(x, y, r, h, z0)]). put_card(x, y, z, drawn height): the trees on them"""
    tris = 0; out = []; nc = 0; np_ = 0
    for x, y, r, h, seed, hero, form in tw:
        th = np.linspace(0, 2 * np.pi, 20, endpoint=False); g = height(x + 1.3 * r * np.cos(th), y + 1.3 * r * np.sin(th)); z0 = float(np.min(g)) - 80.0; h_ = h + float(np.median(g)) - z0; far = float(np.clip((math.hypot(x, y) - 13500.0) / 5000.0, 0, 1))
        n, sh = tower_mesh(x, y, r, h_, seed, hero, form, z0, group, back_cull, far); tris += n; out.append((x, y, r, h_, z0)); np_ += far > 0.5
        for q in sh: put_card(*q); nc += 1
    print('vista karst: %d towers in %d massifs (%d painted), %d triangles, %d rooted trees' % (len(tw), len(MASSIFS), np_, tris, nc)); return len(tw), tris, out


def far_range(group):
    """the last ridge, all the way round: opaque, unlit, a jagged karst line a shade under the sky, sinking into haze. It closes the horizon behind everything
    (a bank of translucent cards did that before) and stays low where the light breaks through"""
    if not on('PAINT'): return 0
    n = 216; b = np.linspace(0, 2 * np.pi, n, endpoint=False); c, s = np.cos(b), np.sin(b); R = 29800.0
    big = np.clip(0.5 + 1.1 * fbm(c * 3.1, s * 3.1, 0.4 + 0 * b, 3, seed=91), 0, 1); jag = np.abs(fbm(c * 17.0, s * 17.0, 1.3 + 0 * b, 3, seed=92)); low = np.exp(-((np.degrees(b) - 28.0) / 17.0) ** 2)
    top = (1500.0 + 2700.0 * big ** 1.5 + 2200.0 * jag * big) * (1 - 0.62 * low); P = np.concatenate([np.stack([R * c, R * s, z], 1) for z in (0 * b - 600.0, top)]); F = []; uv = []
    for i in range(n):
        k = (i + 1) % n; F.append([k, i, n + i, n + k]); u = i / 24.0; uv.append([(u + 1 / 24.0, 1.0), (u, 1.0), (u, 0.0), (u + 1 / 24.0, 0.0)])
    a, b_, d = P[F[0][0]], P[F[0][1]], P[F[0][2]]
    if np.cross(b_ - a, d - a) @ -np.array([a[0], a[1], 0.0]) < 0: F = [f[::-1] for f in F]; uv = [q[::-1] for q in uv]
    vmesh.mesh_node(vmesh.polymesh_open(P / K, F, [MATS['ridge']] * n, uvs=uv), group, bake=False, shadows=False, visexclude=True, physics='none'); return 2 * n


# ---------------------------------------------------------------- air: textures, materials, cards
MATS = {k: 'materials/mv/sky/mv_vista_%s.vmat' % k for k in ('foot', 'drift', 'storm', 'rain', 'glow', 'far', 'ridge')}
ALPHA = {}                                                      # name -> its alpha picture: the cards are cut to it


def materials(addon, mist, sky):
    """our own pictures and unlit translucent materials (the form of make_sky.sky_materials)"""
    from PIL import Image
    d = os.path.join(addon, 'materials', 'mv', 'sky'); os.makedirs(d, exist_ok=True)
    def grid(w, h): return np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))                  # u across, v 0 at the top
    def fade(u, w): return smooth(0, w, u) * smooth(0, w, 1 - u)
    A = {}
    u, v = grid(1024, 256); n = fbm(u * 4.5, v * 1.2, 0.3, 5, seed=81); n2 = fbm(u * 15, v * 4.5, 1.3, 4, seed=82); tong = np.clip(fbm(u * 9.0, v * 0.6, 2.2, 3, seed=88), 0, 1)      # foot: dense below, tongues that climb, no level top
    A['foot'] = (np.clip(smooth(0.18, 0.95, v + 0.62 * n + 0.35 * tong + 0.10 * n2) * smooth(0.0, 0.35, v + 0.2 * tong) * fade(u, 0.42) * 0.85, 0, 1), None)
    n = fbm(u * 3.4, v * 1.5, 5.3, 5, seed=89); n2 = fbm(u * 11, v * 4.5, 7.3, 4, seed=90); A['drift'] = (np.clip(np.sin(np.pi * np.clip(v + 0.45 * n, 0, 1)) ** 2.4 * (0.55 + 1.0 * n2 + 0.9 * n), 0, 1) * fade(u, 0.40) * smooth(0, .12, v) * smooth(0, .12, 1 - v) * 0.75, None)      # a torn, drifting layer
    u, v = grid(1024, 512); n = fbm(u * 6, v * 3.2, 0.7, 6, seed=83); n2 = fbm(u * 17, v * 10, 1.9, 4, seed=84); edge = 0.80 + 0.13 * n + 0.05 * n2 + 0.05 * np.sin(u * 9.0)
    body = smooth(0.0, 0.70, v + 0.10 * n) * (1 - smooth(edge - 0.10, edge + 0.03, v)); k = np.clip(0.50 + 0.75 * n + 0.35 * n2 + 0.55 * smooth(0.45, 0.0, v) - 0.25 * smooth(0.45, 0.8, v), 0.15, 1.3)[..., None]
    A['storm'] = (np.clip(body, 0, 1) * fade(u, 0.46) * 0.92, np.clip(np.array([0.335, 0.358, 0.375]) * k ** 0.3 * 1.06, 0, 1))
    u, v = grid(512, 512); q = u + 0.16 * v; st = fbm(q * 34, v * 0.8, 0.2, 3, seed=85); bd = fbm(q * 4.0, v * 0.5, 2.2, 3, seed=86)
    A['rain'] = (np.clip(0.62 + 0.9 * bd + 0.35 * st, 0, 1) * fade(np.clip(q / 1.16, 0, 1), 0.24) * fade(u, 0.06) * smooth(0, 0.12, v) * (1 - 0.35 * v) * 0.72, None)
    u, v = grid(512, 256); n = fbm(u * 5, v * 3, 0.4, 5, seed=87); e = np.sqrt(((u - 0.5) / 0.5) ** 2 + ((v - 0.52) / 0.48) ** 2) + 0.35 * n * np.sin(np.pi * u) * np.sin(np.pi * v)
    A['glow'] = (np.clip(1 - e, 0, 1) ** 1.3 * np.clip(0.95 + 0.9 * n, 0, 1) * smooth(0, 0.1, v) * smooth(0, 0.1, 1 - v) * fade(u, 0.1) * 0.95, None)
    # painted haze: colours are the sky's own horizon (sky, linear), darker where it is rock. The picture is what the player sees: no fog, no light
    enc = lambda q: np.clip(q, 0, 1) ** (1 / 2.2); S_ = np.array(sky) * FAR_V; u, v = grid(1024, 512); c, s = np.cos(2 * np.pi * u), np.sin(2 * np.pi * u)
    fl = 1 - 2 * np.abs(fbm(c * 5, s * 5, v * 0.9, 4, seed=93)); fi = fbm(c * 16, s * 16, v * 11, 4, seed=94); br = fbm(c * 2.6, s * 2.6, v * 2.4, 3, seed=95); st = np.sin(v * 70 + 5 * br)
    k = 0.84 + 0.05 * c + 0.07 * (fl - 0.45) + 0.05 * fi + 0.012 * st + 0.07 * smooth(0.22, 0.34, br + 0.25 * fi) - 0.09 * smooth(0.24, 0.40, -br + 0.3 * fi); hz = smooth(0.25, 0.97, v + 0.22 * br)
    k = np.clip(k, 0.68, 0.95) * (1 - hz) + 0.98 * hz; gr = np.clip(0.4 + br, 0, 1) * (1 - hz) * 0.05; A['far'] = (None, enc(np.stack([S_[0] * k * (1 - gr), S_[1] * k * (1 + 0.3 * gr), S_[2] * k * (1 - gr)], -1)))
    fl = 1 - 2 * np.abs(fbm(c * 9, s * 9, v * 0.8, 4, seed=96)); hz = smooth(0.05, 0.80, v + 0.15 * fbm(c * 4, s * 4, v * 2, 3, seed=97)); k = (0.91 + 0.03 * (fl - 0.4)) * (1 - hz) + 1.02 * hz; A['ridge'] = (None, enc(S_ * k[..., None]))
    tint = dict(drift=tuple(0.30 * q for q in mist), foot=tuple(0.27 * q for q in mist), far=(1, 1, 1), ridge=(1, 1, 1), storm=(1, 1, 1), rain=(0.088, 0.104, 0.116), glow=(1.0, 0.90, 0.72)); files = []
    for k_, (a, col) in A.items():
        h, w = (a if a is not None else col).shape[:2]; b = 'materials/mv/sky/mv_vista_' + k_
        if a is not None: Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8), 'L').save(os.path.join(addon, b + '_trans.png')); ALPHA[k_] = a
        Image.fromarray((np.clip(np.ones((h, w, 3)) if col is None else col, 0, 1) * 255).astype(np.uint8), 'RGB').save(os.path.join(addon, b + '_color.png'))
        fog = 1 if k_ in ('foot', 'drift') else 0                              # the rest carry their own distance: haze would wash them out
        open(os.path.join(addon, MATS[k_]), 'w', newline='\n').write(
            '// mg_monsoon 3D skybox, %s (tools/mv_vista.py, AI-generated): unlit, no collision\nLayer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE %d\n\tg_bFogEnabled %d\n'
            '\tTextureColor "%s_color.png"\n%s\tg_vColorTint "[%.3f %.3f %.3f 0.000]"\n\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t}\n}\n' % ((k_, 0 if a is None else 1, fog, b, '' if a is None else '\tTextureTranslucency "%s_trans.png"\n' % b) + tuple(tint[k_])))
        files += [MATS[k_], b + '_color.png'] + ([] if a is None else [b + '_trans.png']); vmesh.TEX_SIZE[MATS[k_]] = (w, h)
    return files


def air(tw, height, shell_dist, addon, mist, sky, group):
    """the cards, far to near. Each is a strip round the map's centre, facing it, cut to where its picture is not empty: empty glass costs as much as cloud. -> stats"""
    st = dict(cards=0, quads=0, files=materials(addon, mist, sky)); rs = np.random.RandomState(SEED + 900); D = math.radians
    def card(R, b, span, z0, z1, kind, n):
        A = ALPHA[kind] > 0.018; w = A.shape[1]; h = A.shape[0]; lim = []
        for i in range(n):
            q = np.nonzero(A[:, int(i * w / n):max(int((i + 1) * w / n), int(i * w / n) + 1)].any(1))[0]; lim.append((q[0] / h, (q[-1] + 1) / h) if len(q) else None)
        P = []; F = []; UV = []; a = [D(b - span / 2 + span * i / n) for i in range(n + 1)]; ix = {}
        def vert(i, v):
            if (i, v) not in ix: ix[(i, v)] = len(P); P.append((R * math.cos(a[i]), R * math.sin(a[i]), z1 + (z0 - z1) * v))
            return ix[(i, v)]
        for i, l in enumerate(lim):
            if l is None: continue
            side_ = lambda q: lim[q] if 0 <= q < n and lim[q] is not None else l; side = lambda q: (min(l[0], side_(q)[0]), max(l[1], side_(q)[1]))      # both quads at a joint share its corners
            (t0, b0), (t1, b1) = side(i - 1), side(i + 1); F.append([vert(i, b0), vert(i, t0), vert(i + 1, t1), vert(i + 1, b1)]); UV.append([(i / n, b0), (i / n, t0), ((i + 1) / n, t1), ((i + 1) / n, b1)])
        if not F: return
        P = np.array(P, float); q = P[F[0]]
        if np.cross(q[1] - q[0], q[2] - q[0]) @ -np.array([q[0][0], q[0][1], 0.0]) < 0: F = [f[::-1] for f in F]; UV = [u[::-1] for u in UV]
        vmesh.mesh_node(vmesh.polymesh_open(P / K, F, [MATS[kind]] * len(F), uvs=UV), group, bake=False, shadows=False, visexclude=True, physics='none'); st['cards'] += 1; st['quads'] += len(F)
    if on('STORM'):
        card(33500.0, 250.0, 146.0, 1200.0, 13500.0, 'storm', 14)
        for b, sp, R, top in ((251.0, 16.0, 32000.0, 5200.0), (274.0, 10.0, 31500.0, 5600.0), (225.0, 11.0, 31000.0, 5000.0)): card(R, b, sp, 300.0, top, 'rain', 4)
    if on('LIGHT'): card(34000.0, 27.0, 44.0, 500.0, 17500.0, 'glow', 10)
    st['far_tris'] = far_range(group)
    if on('MIST'):                                                    # only at the feet of the lit massifs, uneven, wider than the rock; the painted ones carry their own
        for m, (b, dist, H, n, _) in enumerate(MASSIFS):
            q = [t for t in tw if abs((math.degrees(math.atan2(t[1], t[0])) - b + 180.0) % 360.0 - 180.0) < 14.0 and abs(math.hypot(t[0], t[1]) - math.hypot(*min(tw, key=lambda t: abs(t[3] - H) + 60.0 * abs((math.degrees(math.atan2(t[1], t[0])) - b + 180.0) % 360.0 - 180.0))[:2])) < 4000.0]
            if dist > 7000.0 or H < 3000.0 or not q: continue
            t = max(q, key=lambda t: t[3]); R = math.hypot(t[0], t[1]) - 1.55 * t[2]
            while shell_dist(R * math.cos(D(b)), R * math.sin(D(b))) < 120.0: R += 60.0
            g = float(height(np.array([R * math.cos(D(b))]), np.array([R * math.sin(D(b))]))[0]); h_ = H * rs.uniform(0.15, 0.25); card(R, b + rs.uniform(-3, 3), min(math.degrees(t[2] / R) * rs.uniform(3.2, 4.3), 40.0), g - 0.04 * h_, g + 0.96 * h_, 'foot', 10)
            if m in (0, 3, 10, 13, 16): h_ = H * rs.uniform(0.09, 0.14); zc = g + H * rs.uniform(0.30, 0.46); card(R + 60.0, b + rs.uniform(-4, 4), min(math.degrees(t[2] / R) * rs.uniform(2.6, 3.8), 34.0), zc - h_ / 2, zc + h_ / 2, 'drift', 8)
    print('vista air: %d cards cut to their pictures, %d quads; far ridge %d triangles' % (st['cards'], st['quads'], st['far_tris'])); return st


def check_roots(vmap):
    """are the trees on the towers rooted? Read from the finished skybox map, not from the generator: at the foot of each card (and 0.22 x its height to either
    side) a ray goes up; it must leave the rock once more than it enters it (signed crossings), so the foot is inside. A tree that is not is measured: the
    distance from its foot to the nearest rock vertex. -> number not rooted"""
    import mv_shots as MS
    s = MS.load_scene(vmap, 'all'); T = np.concatenate([v[..., :3] for k, v in s['groups'].items() if 'groundrock' in k or 'mv_vista_far' in k]).astype(float) * K; G = np.concatenate([v[..., :3] for k, v in s['groups'].items() if 'groundgrass' in k]).astype(float) * K
    n = bad = 0; worst = 0.0
    for p in s['props']:
        if 'tree_card' not in p['model']: continue
        o = np.array(p['o'], float) * K; g, _ = crossings(o, G)
        if not len(g) or o[2] < g.max() + 150.0: continue                     # stands on the ground
        n += 1; ht = 959.0 * p['s'][0] * K; yaw = math.radians(p['a'][1]); ok = True
        for a in (-1.0, 0.0, 1.0):
            q = o + np.array([math.cos(yaw), math.sin(yaw), 0]) * a * 0.22 * ht; z, sg = crossings(q, T); ok &= sg[z > q[2]].sum() >= 1
        if not ok: bad += 1; worst = max(worst, float(np.linalg.norm(T.reshape(-1, 3) - o, axis=1).min()))
    print('trees on the towers: %d, rooted %d, not rooted %d%s' % (n, n - bad, bad, ' (the worst %.0f u from a rock corner)' % worst if bad else '')); return bad


if __name__ == '__main__':
    import sys
    sys.exit(1 if check_roots(sys.argv[1]) else 0)
