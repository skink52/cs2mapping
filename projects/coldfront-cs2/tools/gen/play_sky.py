"""play_sky.py: what lies beyond the edge of mg_coldfront, for the 3D sky file (called by light.build_sky): far ground, woods, hamlets, the white mountain with its conveyor.

DESIGN section 12: five benches, gullies every 500 to 900 u, grey rain streaks, a conveyor bridge to the crest with one lamp; without them a white cone looks like a paper hat.
Shapes are made in world units and written at `k` times that. Sky geometry is drawn behind the whole main map, so nothing anybody can reach may be here.
panorama() paints the overcast sky with the dark bank in the south-east. AI-generated (Claude) for skink52."""
import math
import numpy as np
import ctx as X
import shapes as S
from noise import fbm

RINGS = (-160, 0, 160, 420, 900, 1700, 2900, 4500, 6800, 10000, 14500, 21000, 29000)                  # u outside the shell; the first one lies under the main map's own ground
RAYS = 256.0                                                                                          # spacing of the points round the shell
FIELDS = ('field', 'far', 'stubble', 'far', 'meadow', 'field', 'furrow')
BANK = (-41.4, 66.0, 27.0)                                                                            # dark bank: yaw of its middle (the mountain), half width, height, degrees


def rim(C):
    """points round the shell, counter-clockwise"""
    if getattr(C, 'sky_pts', None): return C.sky_pts
    x0, y0, _, x1, y1, _ = C.shell; q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    C.sky_pts = [tuple(S.at_s(q, s)) for s in np.arange(0, 2 * (x1 - x0 + y1 - y0), RAYS)]; return C.sky_pts


def far(C, x, y, d):
    """height d units outside the shell: goes on from the main map's ground, then low hills, then a wooded ridge"""
    x0, y0, _, x1, y1, _ = C.shell; e = C.ground(np.clip(x, x0 + 24, x1 - 24), np.clip(y, y0 + 24, y1 - 24)); t = np.clip((d - 100) / 4200.0, 0, 1) ** 1.2
    hill = 150 + 330 * fbm(x / 6500.0, y / 6500.0, .7, 3, seed=61) + 90 * fbm(x / 1900.0, y / 1900.0, 2.1, 2, seed=62)
    ridge = np.clip((d - 9000) / 12000.0, 0, 1) ** 1.4 * (1000 + 700 * fbm(x / 8000.0, y / 8000.0, 3.3, 3, seed=63))
    m = heap(C); flat = np.clip((np.hypot(x - m['at'][0], y - m['at'][1]) - m['r']) / 2600.0, 0, 1); return e * (1 - t) + (hill * t + ridge) * flat - np.where(d < 10, 3 + 40 * (d < 0), 0)


def heap(C): return next(o for o in C.d['landmarks'] if o.get('shape') == 'cone')


def ground(C):
    P = np.array(rim(C)); r = np.hypot(P[:, 0], P[:, 1]); U = P / r[:, None]; n = len(P); D = np.array(RINGS, float); Q = P[None] + U[None] * D[:, None, None]
    Z = far(C, Q[..., 0], Q[..., 1], np.repeat(D[:, None], n, 1)); C.sky_rim = (Q, Z); v = [(*Q[i, j], Z[i, j]) for i in range(len(D)) for j in range(n)]; f, m = [], []
    W = C.R.water; wet = np.array([W[int(np.clip((y - C.R.y0) / 8, 4, C.R.ny - 5)), int(np.clip((x - C.R.x0) / 8, 4, C.R.nx - 5))] > C.ground(x, y) for x, y in P * .995])
    for i in range(len(D) - 1):
        for j in range(n):
            a, b = i * n + j, i * n + (j + 1) % n; f.append([a, a + n, b + n, b]); wood = fbm(*(Q[i, j] / 2100.0), 4.4, 3, seed=64) > .08
            # the river goes on for a while as a dark band; fields are plots a few rays wide
            m.append('asphalt' if wet[j] and wet[(j + 1) % n] and D[i] < 6000 else 'spruce' if wood and D[i] > 2500
                    else FIELDS[(i * 7 + (j + 2 * i) // (2 + i % 3) * 5 + (j + i) // 11) % len(FIELDS)])
    return v, f, m


# ---------------------------------------------------------------- the mountain
def mountain(C, n=288, benches=5):
    """heap as a sheet of rings: a slope and a berm for every bench, gullies cut by rain, a slumped crest with its high end at the conveyor. -> shape, top point"""
    o = heap(C); (cx, cy), R, H = o['at'], float(o['r']), float(o['h']); base = -60.0; th = np.arange(n) * 2 * np.pi / n; c, s = np.cos(th), np.sin(th); K, V, G = [], [], []
    up = [0, .19, .37, .53, .69, .84, 1.0][:benches + 1] + [1.0]; out = 1.0                       # benches get lower towards the top, as dumping does it
    for b in range(benches + 1):
        a, e = up[b], up[b + 1]; run = (e - a) * .74; K += [(out - run * t, a + (e - a) * t, t) for t in (0, .22, .48, .74, .97)]; out -= run + (.044 if b < benches else 0)
    r_ = C.rng('sky mountain'); q = 0.0; gul = []                                              # gullies: 600 to 2,600 u apart, 45 to 120 u half width, each with a depth of its own and a height where it begins
    while q < 2 * math.pi - .1: q += r_.uniform(600, 2600) / R; gul.append((q, r_.uniform(45, 120), r_.uniform(.3, 1.0), r_.choice((.35, .55, .75, 1.1)) + r_.uniform(-.08, .08)))
    big = fbm(c * 1.1, s * 1.1 + 9, .3, 2, seed=72)
    r1 = K[-1][0]
    for k_, (rr, h, t) in enumerate(K):
        wob = fbm(c * 4 + 5, s * 4, h * 2.2, 3, seed=71); cut = np.zeros(n)
        for a, w_, dp, top_ in gul: e = (th - a + .09 * wob + np.pi) % (2 * np.pi) - np.pi; cut = np.maximum(cut, dp * np.exp(-(e * R * max(rr, .12) / (w_ * (1.5 - .8 * h))) ** 2) * np.clip((top_ - h) * 7, 0, 1))
        g = 1 - cut; deep = np.ones(n); keep = np.clip(.62 + 1.7 * fbm(c * 2.6, s * 2.6, (k_ // 5) * 2.7, 2, seed=77), 0, 1)                             # a bench slumps and breaks off in places
        rr = keep * rr + (1 - keep) * (1 - h * (1 - r1)); berm = fbm(c * 3, s * 3, round(h * 6) * 3.1, 2, seed=75)
        r = R * rr * (1 + .13 * big) - 130 * cut * np.minimum(1, 2.2 * rr) + 90 * berm * (.15 < h < .95)
        z = base + (H - base) * h + (46 * berm * (h > .1) - 34 * cut * (0 < t < .9)) * np.minimum(1, 3 * rr)
        V += [(cx + a * i, cy + a * j, q) for a, i, j, q in zip(np.maximum(r, 118), c, s, z)]; G.append((g, keep, fbm(c * 21, s * 21, h * .9, 2, seed=78), berm))
    crest = fbm(c * 2, s * 2, 8.0, 2, seed=76); V += [(cx + i * 105 + 10, cy + j * 105, H + 20 * float(q)) for i, j, q in zip(c, s, crest)]; f, m = [], []; rows = len(K) + 1
    for i in range(rows - 1):
        g, kp, streak, berm = G[i]; flat = i % 5 == 4 and i < len(K) - 1
        for j in range(n):
            # grey: berms that still stand, gullies, streaks where rain ran down; earth and wash at the foot
            a, b = i * n + j, i * n + (j + 1) % n; f += [[a, b, b + n], [a, b + n, a + n]]; m += ['earth' if i < 2 and streak[j] + .5 * berm[j] > -.12 + .2 * i else 'gully' if flat and kp[j] > .55 or g[j] < .62 or streak[j] > .30 - .12 * (i % 5 == 0) else 'salt'] * 2
    f.append([(rows - 1) * n + j for j in range(n)]); m.append('salt'); return ([tuple(map(float, q)) for q in V], f, m), (cx, cy, H)


def beam(a, b, w, h, mat):
    """box beam between two points in space, w wide and h high"""
    a, b = np.array(a, float), np.array(b, float); u = (b - a)[:2] / np.hypot(*(b - a)[:2]); n = np.array([u[1], -u[0]]) * w / 2
    v = [(*(p[:2] + s * n), p[2] + t) for t in (0, h) for p, s in ((a, 1), (b, 1), (b, -1), (a, -1))]
    return v, [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]], [mat] * 6


def conveyor(C, top):
    """bridge from the shafts up to the crest, on trestles"""
    s = next(o for o in C.d['landmarks'] if o['id'] == 'shaft2')['at']; o = heap(C); cx, cy = o['at']; L = math.dist(s, (cx, cy)); u = ((s[0] - cx) / L, (s[1] - cy) / L); R, H = o['r'], o['h']
    lo = (cx + u[0] * (R + 500), cy + u[1] * (R + 500), 210.0); hi = (cx + u[0] * 60, cy + u[1] * 60, H + 90.0); out = [beam(lo, hi, 74, 84, 'iron')]
    for t in np.arange(.06, .95, .115):
        p = [lo[k] + (hi[k] - lo[k]) * t for k in range(3)]; d = math.dist(p[:2], (cx, cy)); g = max(-20.0, H * (1 - d / R) - 260)
        for w in (-44, 44): out.append(S.prism(S.rect((p[0] - u[1] * w, p[1] + u[0] * w), (16, 16), 0), g, p[2] + 6, 'iron'))
    out += [S.prism(S.rect(lo[:2], (300, 200), math.degrees(math.atan2(u[1], u[0]))), -40, 330, 'panel'), S.prism(S.rect(hi[:2], (110, 130), 40), H - 60, H + 210, 'iron')]
    return out, S.prism(S.ngon(hi[:2], 26, 8), H + 214, H + 262, 'glow')


# ---------------------------------------------------------------- woods, hamlets, masts
def at_ring(C, s, d):
    """(x, y) d units outside the shell at the fraction s of its outline, and the height there; numbers or arrays"""
    P = np.array(rim(C)); k = (np.asarray(s, float) % 1) * len(P); i = k.astype(int) % len(P); a, b = P[i], P[(i + 1) % len(P)]; t = (k - np.floor(k))[..., None]; q = a + (b - a) * t
    q = q * (1 + np.asarray(d, float) / np.hypot(q[..., 0], q[..., 1]))[..., None]; x, y = q[..., 0], q[..., 1]; z = far(C, x, y, np.asarray(d, float))
    return (x, y, z) if x.ndim else (float(x), float(y), float(z))


def woods(C):
    """single spruces near the edge, saw-toothed fronts of forest farther out"""
    r = C.rng('sky woods'); near, fronts = [], []; o = heap(C); n = 2600; s, d = np.array([r.random() for _ in range(n)]), np.array([60 + 3400 * r.random() ** 1.5 for _ in range(n)])
    x, y, z = at_ring(C, s, d); ok = (fbm(x / 1500.0, y / 1500.0, 7.7, 3, seed=66) > .06) & (np.hypot(x - o['at'][0], y - o['at'][1]) > o['r'] + 300)
    for u, v, w in zip(x[ok], y[ok], z[ok]): h = r.uniform(230, 430); near.append(S.cone((float(u), float(v)), h * r.uniform(.17, .24), float(w) - 20, float(w) + h, 5, 'spruce'))
    for d in (1900, 3000, 4300, 6100, 8300, 11500, 15500, 21000):
        ds = 78.0 * (1 + d / 9000) / (4 * 10240 + 6 * d); m = int(1 / ds); x, y, z = at_ring(C, np.arange(2 * m) * ds / 2, d + 60 * np.sin(np.arange(2 * m) * .7))
        clump = fbm(x / 520.0, y / 520.0, 6.6, 2, seed=68); away = np.hypot(x - o['at'][0], y - o['at'][1]) > o['r'] + 500
        wood = (fbm(x / 3000.0, y / 3000.0, 5.5, 3, seed=67) > -.05) | (d > 11000); i = r.randint(0, 9)
        while i < m - 12:
            n = min(r.randint(14, 60), m - 1 - i); j = np.arange(2 * i, 2 * (i + n) + 1)
            if wood[2 * i] and away[j].all():
                v, f = [], []
                for k, e in enumerate(j):
                    h = (r.triangular(210, 430, 330) * (1 + d / 26000) if k % 2 else r.uniform(110, 260)) * min(1, .3 + k / 4, .3 + (2 * n - k) / 4) * (1 + .3 * float(clump[e])); u = r.uniform(-.38, .38) if 0 < k < 2 * n else 0.0; o_ = e + (1 if u > 0 else -1)           # uneven teeth
                    px, py = float(x[e] + (x[o_] - x[e]) * abs(u)), float(y[e] + (y[o_] - y[e]) * abs(u)); v += [(px, py, float(z[e]) - 40), (px, py, float(z[e]) + h)]
                for k in range(2 * n): a = 2 * k; f += [[a, a + 1, a + 2], [a + 1, a + 3, a + 2]]                       # seen from inside the map
                fronts.append((v, f, ['spruce'] * len(f)))
            i += n + r.randint(4, 40)
    return near, fronts


def hamlets(C):
    r = C.rng('sky houses'); out = []; o = heap(C)
    for s, d, n, church in ((.03, 1500, 7, 0), (.29, 2100, 8, 0), (.43, 1300, 6, 1), (.55, 2600, 9, 1), (.68, 1500, 7, 0), (.81, 2300, 8, 1), (.93, 1200, 6, 0)):
        for i in range(n):
            x, y, z = at_ring(C, s + r.uniform(-.012, .012), d + r.uniform(-420, 420)); yaw = r.uniform(0, 180); h = r.uniform(140, 210)
            if math.dist((x, y), o['at']) < o['r'] + 500: continue
            p = S.rect((x, y), (r.uniform(240, 380), r.uniform(170, 230)), yaw); w = 'plaster' if x < 0 else 'plaster_b'
            out += [S.prism(p, z - 60, z + h, w), S.roof(p, z + h, 'gable', 120, 'tile', w)]
        if church: x, y, z = at_ring(C, s, d); p = S.rect((x, y), (110, 110), 20); out += [S.prism(p, z - 60, z + 520, 'plaster'), S.cone((x, y), 84, z + 520, z + 860, 4, 'iron')]
    return out


def masts(C):
    """power line that comes over the eastern hills and leaves in the north"""
    out = []
    for i in range(9):
        t = i / 8; x, y = 6300 + 5200 * t, 4200 * (1 - t) - 600 + 7000 * t * t; z = far(C, np.array(x), np.array(y), np.array(max(abs(x) - 5632, abs(y) - 4608))); z = float(z)
        out += [S.cone((x, y), 46, z - 30, z + 640, 4, 'iron')] + [S.prism(S.rect((x, y), (10, w), 30), z + a, z + a + 12, 'iron') for w, a in ((330, 470), (240, 560))]
    return out


def works(C):
    """potash works at the foot of the mountain"""
    o = heap(C); out = []; cx, cy = o['at']
    for dx, dy, l, w, h in ((-4300, 900, 620, 260, 380), (-4500, 1500, 380, 300, 560), (-3900, 1900, 760, 220, 260), (-4700, 300, 300, 240, 300)):
        out.append(S.prism(S.rect((cx + dx, cy + dy), (l, w), 38), -40, h, 'panel'))
    return out + [S.prism(S.ngon((cx - 4150 + 210 * k, cy + 1250), 34, 10), -40, 900 + 120 * k, 'brick') for k in (0, 1)]


def build(C, k):
    def put(shape, key, closed=True, smooth=None): v, f, m = shape; C.mesh(([tuple(c * k for c in q) for q in v], f, m), 'world', 'sky/' + key, closed=closed, smooth=smooth)
    g = ground(C); n = len(rim(C))
    for i in range(0, len(RINGS) - 1, 3):                                             # one sheet for three rings
        sel = range(i * n, min(i + 3, len(RINGS) - 1) * n); ids = sorted({q for a in sel for q in g[1][a]}); to = {q: j for j, q in enumerate(ids)}
        put(([g[0][q] for q in ids], [[to[q] for q in g[1][a]] for a in sel], [g[2][a] for a in sel]), 'ground%d' % (i // 3), False)
    m, top = mountain(C); put(m, 'white_mountain', False, 50); parts, glow = conveyor(C, top); put(X.P.merge(*parts), 'conveyor'); put(glow, 'crest_lamp'); near, fronts = woods(C)
    for i in range(0, len(near), 120): put(X.P.merge(*near[i:i + 120]), 'spruce%d' % (i // 120))
    for i in range(0, len(fronts), 24): put(X.P.merge(*fronts[i:i + 24]), 'forest%d' % (i // 24), False)
    put(X.P.merge(*hamlets(C)), 'hamlets'); put(X.P.merge(*masts(C)), 'masts'); put(X.P.merge(*works(C)), 'works')
    C.note('3D sky: %d spruces, %d forest fronts' % (len(near), len(fronts)))


# ---------------------------------------------------------------- the sky picture
def shade(yaw, pitch, C):
    """colour (0..1) of the overcast sky in a direction, arrays of degrees: light grey, brighter round the hidden sun, the dark bank low in the south-east"""
    L = C.d['light']; h = lambda c: np.array([int(c.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)], float) / 255; day, bank = h(L['sky']['colour']), h(L['heap']['sky_behind'])
    y, p = np.radians(yaw), np.radians(pitch); X_, Y, Z = np.cos(y) * np.cos(p), np.sin(y) * np.cos(p), np.sin(p); s = 1 / np.maximum(Z + .18, .12)
    n = fbm(X_ * s * 1.1, Y * s * 1.1, 3.0, 5, seed=81)
    sun = L['sun']; sy, sp = math.radians(sun['yaw']), math.radians(abs(sun['pitch'])); dot = X_ * math.cos(sy) * math.cos(sp) + Y * math.sin(sy) * math.cos(sp) + Z * math.sin(sp)
    v = 1.02 + .10 * n + .16 * np.clip(dot, 0, 1) ** 6 + .05 * np.clip(1 - pitch / 14.0, 0, 1); d = np.abs((yaw - BANK[0] + 180) % 360 - 180); e = fbm(yaw / 26.0, pitch / 5.0, 1.0, 4, seed=82)
    f = fbm(yaw / 60.0, pitch / 3.0, 2.0, 5, seed=83); side = np.clip((BANK[1] * 1.9 + 40 * (f - .5) - d) / (BANK[1] * 1.7), 0, 1); side = side * side * (3 - 2 * side)      # the bank thins out into streaks: with one height it stood there with an upright edge
    up = 1 - np.clip((pitch - BANK[2] * (.25 + .6 * e + .5 * f) * (.35 + .65 * side)) / 16.0, 0, 1); w = up * up * (3 - 2 * up) * np.clip(side * 1.5, 0, 1) * (.8 + .2 * f)
    c = day * v[..., None]; return np.clip(c * (1 - w[..., None]) + bank * (.90 + .12 * n[..., None]) * w[..., None], 0, 1)


def panorama(C, w=2048):
    """equirect picture: yaw 180 .. -180 from left to right, straight up at the top"""
    yaw, pitch = np.meshgrid(180 - (np.arange(w) + .5) * 360 / w, 90 - (np.arange(w // 2) + .5) * 360 / w); c = shade(yaw, np.abs(pitch) * np.where(pitch < 0, .15, 1), C)
    return (c * 255).astype(np.uint8)


def own_sky(C):
    from PIL import Image
    if not getattr(C, 'sky_vmat', None): C.sky_vmat = X.G.sky_vmat(C.out + '/addon', Image.fromarray(panorama(C)), 'cf_overcast', 'materials/coldfront/sky')
    return C.sky_vmat
