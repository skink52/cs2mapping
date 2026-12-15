"""Sculpted parts for the zombie views: textures (worley scales, wrinkles, veins), the imp arm and hand rig, the flesh
worm's lobes, gums and feelers, the deadflare's orb and legs, and fire/fireball emission fields."""
import math
import numpy as np
from engine import V, nrm, rot, sstep, noise, fbm, ridged, BG


# ------------------------------------------------------------------ textures
def _cellhash(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + (seed + 7) * 2246822519) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    a = ((h ^ (h >> 16)) & 0xFFFF) / 65535.0
    h2 = (h * 2654435761 + 12345) & 0xFFFFFFFF
    b = (((h2 ^ (h2 >> 15)) * 2246822519 & 0xFFFFFFFF) >> 16 & 0xFFFF) / 65535.0
    return a, b


def worley(u, v, seed=0, jitter=0.85):
    """returns (F1, F2-F1, cell id hash) for unit cells in (u, v)"""
    iu, iv = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    f1 = np.full(u.shape, 9.0); f2 = np.full(u.shape, 9.0); cid = np.zeros(u.shape)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            cx, cy = iu + dx, iv + dy
            a, b = _cellhash(cx, cy, seed)
            px = cx + 0.5 + (a - 0.5) * jitter; py = cy + 0.5 + (b - 0.5) * jitter
            d = np.hypot(u - px, v - py)
            closer = d < f1
            f2 = np.where(closer, f1, np.minimum(f2, d))
            cid = np.where(closer, a, cid)
            f1 = np.where(closer, d, f1)
    return f1, f2 - f1, cid


def mix(a, b, t):
    a = np.asarray(a, np.float32); b = np.asarray(b, np.float32)
    t = np.asarray(t, np.float32)
    if t.ndim and (a.ndim == 1 or a.ndim == t.ndim + 1 or b.ndim == t.ndim + 1) and t.shape[-1:] != (3,):
        t = t[..., None]
    return a * (1 - t) + b * t


# ------------------------------------------------------------------ materials
HIDE = np.array([0.28, 0.185, 0.11])        # TROO: near-black brown hide, warm
HIDE_HI = np.array([0.50, 0.39, 0.27])      # worn scale tops, knuckles
GOLD = np.array([0.80, 0.54, 0.13])         # TROO's chevrons
BONE = np.array([0.86, 0.79, 0.60])
BONE_ROOT = np.array([0.20, 0.12, 0.07])
HORN = np.array([0.62, 0.52, 0.36])


def hide_shade(f, seed, scale=1.0, ring=None, gold=None, knuckles=(), scales=0.5, sinew=1.0):
    """displacement + albedo for imp hide on a tube field f.
    The hide reads like a sculpted, photographed maquette at Doom size: broad sinew running along the limb (ridged
    noise stretched along the axis, in world space so caps do not swirl), dark cracks in the grooves, a slow muscle
    swell, low-frequency tonal mottling, and only patches of small scales (scales = how much). ring: kept for the
    call signature, now a faint irregular rib (count, depth). gold: (count, phase) TROO's rib markings, every band its
    own width, lean and breaks. knuckles: t positions of joints (wrinkle bands + paler worn skin)"""
    X, Y, t, u = f['X'], f['Y'], f['t'], f['u']
    L = f.get('len', 40.0); r = np.maximum(f['r'], 0.5)
    tx, ty = f['tx'], f['ty']
    al = X * tx + Y * ty                     # along the limb (px)
    ac = -X * ty + Y * tx                    # across it (px)
    rs = float(np.mean(r))
    au = np.abs(u)
    # sinew: long ridges along the limb, a little wavy, finer ones between
    wv = 2.0 * fbm(al / 30.0, ac / 30.0, seed + 21, 2)
    sn1 = ridged(al / (14.0 * scale + 4), (ac + wv) / (1.5 * scale + 0.9), seed + 22, 3)
    sn2 = ridged(al / 7.0, (ac - wv) / 0.8, seed + 23, 2)
    disp = sinew * scale * (0.42 * (sn1 - 0.55) + 0.12 * (sn2 - 0.55))
    # thin dark cracks/creases between the sinews (the ridge lines of a second, offset field)
    crack = sstep(0.90, 0.985, ridged(al / (10.0 * scale + 3), (ac - 0.5 * wv) / (1.1 * scale + 0.7), seed + 26, 2))
    disp -= 0.13 * scale * crack
    # slow swell of muscle under the hide
    disp += 0.9 * scale * fbm(al / 22.0, ac / 16.0, seed + 24, 2) * (1 - au)
    # patches of small scales (back of the hand, outer forearm)
    patch = sstep(0.05, 0.35, fbm(X / 18.0, Y / 18.0, seed + 25, 2) + 0.15) * scales
    F1, edge, cid = worley(al / (2.4 * scale + 0.6), ac / (2.0 * scale + 0.5), seed)
    groove = 1 - sstep(0.0, 0.2, edge)
    dome = np.clip(1 - F1 * 1.1, 0, 1)
    disp += patch * scale * (0.16 * dome - 0.14 * groove)
    disp += 0.04 * scale * fbm(X * 1.1, Y * 1.1, seed + 3, 2)
    # albedo: slow mottling (big), wear on ridges, dark cracks
    mott = fbm(X / 9.0, Y / 9.0, seed + 5, 3)
    mott2 = fbm(X / 3.0, Y / 3.0, seed + 6, 2)
    alb = HIDE * (0.86 + 0.42 * mott[..., None] + 0.10 * mott2[..., None])
    alb = mix(alb, HIDE * np.array([1.05, 0.85, 0.80]), sstep(-0.1, 0.5, fbm(X / 26.0, Y / 26.0, seed + 7, 2)) * 0.5)
    alb = mix(alb, HIDE_HI, np.clip(sstep(0.75, 1.0, sn1) * 0.45 + patch * dome * 0.25, 0, 1) * 0.6)
    alb = mix(alb, HIDE * 0.4, np.clip(crack * 0.35 + patch * groove * 0.3, 0, 1))
    ks = 0.26 + 0.18 * sstep(0.6, 1.0, sn1) + 0.1 * patch * dome
    for tj in knuckles:
        near = np.exp(-((t - tj) * L / 2.6) ** 2)
        cre = np.sin((t - tj) * L * 2.2 + 1.5 * fbm(X, Y, seed + 31, 1)) * near
        disp += -0.30 * scale * np.clip(cre, 0, 1) * (1 - au)
        disp += 0.35 * scale * near * (1 - au) ** 2               # the joint swells a little
        alb = mix(alb, HIDE_HI * 1.05, near * np.clip(1 - np.abs(u + 0.15) * 1.6, 0, 1) * 0.45)
        alb = mix(alb, HIDE * 0.4, np.clip(cre, 0, 1) * near * 0.5)
    if ring is not None:
        cnt, dep = ring
        jit = 0.18 * fbm(al / 12.0, ac / 12.0, seed + 33, 2)
        seg = np.mod(t * cnt - 0.22 * au + jit, 1.0)
        rg = sstep(0.0, 0.14, seg) * sstep(1.0, 0.82, seg)
        disp += 0.15 * dep * scale * (rg - 1) * sstep(0.2, 0.6, fbm(X / 20, Y / 20, seed + 34, 2) + 0.4)
    if gold is not None:
        cnt, ph = gold
        band = np.floor(t * cnt + ph)                              # which rib
        h1 = np.mod(np.sin(band * 12.9898 + seed * 0.37) * 43758.5453, 1.0)
        h2 = np.mod(np.sin(band * 78.233 + seed * 0.71) * 12543.23, 1.0)
        lean = 0.30 + 0.30 * h1
        wv2 = 0.06 * fbm(al / 8.0, ac / 6.0, seed + 9, 2)
        seg = np.mod(t * cnt + ph - lean * au + wv2, 1.0)
        w0 = 0.16 + 0.14 * h2
        rag = 0.035 * fbm(X * 0.9, Y * 0.9, seed + 10, 2)
        g = sstep(0.12 + rag, 0.17 + rag, seg) * sstep(0.12 + w0 + 0.05 - rag, 0.12 + w0 - rag, seg)
        g *= sstep(0.95 - 0.15 * h1, 0.7 - 0.15 * h1, au)
        g *= sstep(0.03, 0.10 + 0.06 * h2, au)                      # split at the ridge into paired marks
        g *= sstep(0.93, 0.82, t)                                   # none on the wrist end
        g *= sstep(-0.45, -0.25, fbm(X / 6.0, Y / 6.0, seed + 11, 2) - 0.3 * (h1 > 0.85))
        disp += 0.22 * scale * g
        gc = GOLD * (0.70 + 0.45 * fbm(X / 3, Y / 3, seed + 13, 2)[..., None]) * (0.85 + 0.2 * h2)[..., None]
        alb = mix(alb, gc, g * (0.75 + 0.25 * sstep(0.3, 0.8, sn1)))
        ks = ks + 0.25 * g
    return disp, alb, ks


def put_hide(cv, f, seed, k=0.0, **kw):
    if f is None:
        return
    disp, alb, ks = hide_shade(f, seed, **kw)
    cv.put(f['win'], f['mask'], f['h'] + disp, alb, ks=ks, pw=22, sss=(0.05, 0.025, 0.005), wrap=0.25, k=k)


def bone_tube(cv, pts, seed, k=0.0, root=0.25, per=8, ridge=True, ks=0.85):
    f = cv.tube(pts, per=per)
    if f is None:
        return None
    t, u, X, Y = f['t'], f['u'], f['X'], f['Y']
    # growth ridges across the claw and fine lengthwise striation
    disp = 0.12 * np.sin(t * 40 + 3 * fbm(X, Y, seed, 2)) * (1 - t) * (0.6 if ridge else 0)
    disp += 0.08 * fbm(X * 4, Y * 0.8, seed + 2, 2)
    tt = sstep(0.0, root + 0.35, t)
    alb = mix(BONE_ROOT, BONE * (0.92 + 0.15 * fbm(X * 2, Y * 2, seed + 4, 2))[..., None], tt)
    alb = mix(alb, BONE * 1.05, sstep(0.75, 1.0, t) * 0.5)
    cv.put(f['win'], f['mask'], f['h'] + disp, alb, ks=ks, pw=48, sss=(0.06, 0.04, 0.0), wrap=0.1, k=k)
    return f


# ------------------------------------------------------------------ imp arm + hand rig
def persp(z):
    return 1 + z / 220.0


def imp_forearm(cv, pts, seed, spikes=True, gold=True, chev=7):
    """pts rows (x, y, z, r) from the elbow (off screen) to the wrist"""
    f = cv.tube(pts, per=14)
    if f is None:
        return
    P = np.asarray(pts, float)
    f['len'] = float(np.sum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)))
    put_hide(cv, f, seed, ring=(chev, 0.9), gold=(chev, 0.5) if gold else None, scale=1.4, scales=0.35)
    if spikes:
        # bony spikes along the outer (upper) edge of the forearm, swept back toward the elbow: no two alike,
        # unevenly spaced, a stub or two between the big ones
        from engine import spline
        Q = np.asarray(pts, float)
        S = spline(Q, 20)
        n = len(S)
        rng = np.random.default_rng(seed * 7 + 3)
        cnt = 4 + int(rng.integers(0, 2))
        ts = np.sort(np.clip(np.linspace(0.28, 0.86, cnt) + rng.uniform(-0.05, 0.05, cnt), 0.2, 0.9))
        for j, tt in enumerate(ts):
            i = int(tt * (n - 1))
            p = S[i]; q = S[min(n - 1, i + 1)]
            d = nrm(q[:2] - p[:2]); side = V(d[1], -d[0])
            if side[1] > 0:
                side = -side
            big = rng.uniform(0.75, 1.3) if j % 2 == 0 else rng.uniform(0.25, 0.6)
            off = rng.uniform(0.55, 0.85)
            sw = rng.uniform(0.35, 0.8)                          # sweep back
            side2 = nrm(side + d * rng.uniform(-0.15, 0.15))
            base = V(p[0] + side2[0] * p[3] * off, p[1] + side2[1] * p[3] * off, p[2] + p[3] * 0.55)
            ln = p[3] * big
            back = -d
            tip = base + V(*(side2 * ln * 0.9 + back * ln * sw), ln * rng.uniform(0.0, 0.3))
            mid = base * 0.5 + tip * 0.5 + V(*(side2 * ln * 0.10 - back * ln * 0.05), 0)
            rr = p[3] * (0.20 + 0.12 * big)
            bone_tube(cv, [[*base, rr], [*mid, rr * 0.55], [*tip, 0.05]], seed + 40 + j, k=1.4, root=0.55, ks=0.4)


def imp_hand(cv, wrist, F, U, s=1.0, curl=(0.5, 0.6, 0.5), spread=1.0, claw=1.0, seed=0, left=False,
             thumb_curl=0.5, fingers_len=1.0, finger_curls=None):
    """an imp hand: wrist (x, y, z), F toward the knuckles, U out of the back of the hand"""
    wrist = V(*wrist); F = nrm(F); U = nrm(np.asarray(U, float) - np.dot(U, F) * F)
    Sd = nrm(np.cross(U, F)) * (-1 if left else 1)        # index finger toward -Sd
    sc = s * persp(wrist[2])
    Lp = 17 * sc; hw = 9.0 * sc
    rf = 3.0 * sc
    rng = np.random.default_rng(seed + 17)
    offs = [-1.0, -0.36, 0.30, 0.94]
    flen = [22 * rng.uniform(0.94, 1.04), 25 * rng.uniform(0.96, 1.04), 23 * rng.uniform(0.94, 1.03),
            17 * rng.uniform(0.92, 1.05)]
    spreads = [-0.24 + rng.uniform(-0.04, 0.04), -0.07 + rng.uniform(-0.03, 0.03), 0.09 + rng.uniform(-0.03, 0.03),
               0.27 + rng.uniform(-0.05, 0.05)]
    # palm: a broad flattened slab under the metacarpal ridges
    c = wrist + F * Lp * 0.62 - U * 2.4 * sc
    fpalm = cv.tube([[*(c - Sd * hw * 0.72), 6.0 * sc], [*(c + Sd * hw * 0.72), 5.6 * sc]], per=6, zscale=0.35)
    if fpalm is not None:
        fpalm['len'] = 2 * hw
        put_hide(cv, fpalm, seed + 1, scale=0.8, scales=0.8)
    # wrist into the palm
    fw = cv.tube([[*(wrist - F * 8 * sc), 7.6 * sc], [*(wrist + F * Lp * 0.45), 7.4 * sc]], per=6, zscale=0.7)
    if fw is not None:
        fw['len'] = Lp
        put_hide(cv, fw, seed + 2, k=3.0 * sc, scale=0.9)
    knuck = []
    for i, o in enumerate(offs):
        arch = (1 - abs(o)) * 1.4 * sc
        K = wrist + F * (Lp + arch * 0.8) + Sd * o * hw + U * arch * 0.6
        B = wrist + F * 2 * sc + Sd * o * hw * 0.45
        fm = cv.tube([[*B, rf * 0.75], [*(B * 0.5 + K * 0.5 + U * 0.6 * sc), rf * 0.62], [*K, rf * 1.05]], per=6)
        if fm is not None:
            fm['len'] = Lp
            put_hide(cv, fm, seed + 10 + i, k=2.4 * sc, scale=0.7)
        knuck.append(K)
    # fingers: three phalanges curling toward the palm, claws carrying the curl on
    for i, K in enumerate(knuck):
        d = rot(F, U, spreads[i] * spread * (-1 if left else 1))
        cu = finger_curls[i] if finger_curls is not None else curl
        cu = [c + rng.uniform(-0.07, 0.07) for c in cu]
        segs = [0.42, 0.33, 0.25]
        L = flen[i] * sc * fingers_len
        J = [K]
        dirs = []
        for j in range(3):
            d = rot(d, Sd * (-1 if left else 1), cu[j])
            dirs.append(d)
            J.append(J[-1] + d * L * segs[j])
        rr = [1.16, 0.90, 1.0, 0.78, 0.86, 0.66, 0.60]
        pts = []
        for j in range(3):
            pts.append([*J[j], rf * rr[2 * j] * (1 - 0.06 * i)])
            pts.append([*(J[j] * 0.5 + J[j + 1] * 0.5), rf * rr[2 * j + 1] * (1 - 0.06 * i)])
        pts.append([*J[3], rf * rr[6] * (1 - 0.06 * i)])
        ff = cv.tube(pts, per=8)
        if ff is not None:
            ff['len'] = L
            put_hide(cv, ff, seed + 20 + i, k=1.6 * sc, scale=0.55, knuckles=(0.0, 1 / 3, 2 / 3), scales=0.3)
        # claw: thick hooked keratin growing out of the fingertip, each its own length and hook
        cd = dirs[-1]; p = J[3] - cd * rf * 0.75
        cl = 15 * sc * claw * (1.0 if i in (1, 2) else 0.84) * rng.uniform(0.88, 1.08)
        hk = (0.36 + rng.uniform(-0.05, 0.06)) * claw
        cpts = [[*p, rf * 0.78]]
        for j in range(1, 5):
            cd = rot(cd, Sd * (-1 if left else 1), hk)
            p = p + cd * cl / 4
            cpts.append([*p, rf * 0.78 * (1 - j / 4) ** 1.05 + 0.05])
        bone_tube(cv, cpts, seed + 30 + i, k=0.6, root=0.35)
    # thumb: off the index side, shorter, its own claw
    T0 = wrist + F * 4 * sc - Sd * hw * 0.95 - U * 1.0 * sc
    d = nrm(rot(F, U, -0.75 * (-1 if left else 1)) * 0.8 - U * 0.25)
    J = [T0]
    for j, ln in enumerate((9, 8, 6)):
        d = rot(d, F, (0.25 + thumb_curl * 0.3) * (-1 if left else 1))
        J.append(J[-1] + d * ln * sc)
    tp = [[*J[0], rf * 1.35], [*J[1], rf * 1.05], [*J[2], rf * 0.95], [*J[3], rf * 0.72]]
    ft = cv.tube(tp, per=8)
    if ft is not None:
        ft['len'] = 23 * sc
        put_hide(cv, ft, seed + 50, k=2.0 * sc, scale=0.6, knuckles=(1 / 3, 2 / 3))
    cd = d; p = J[3] - cd * rf * 0.5
    cpts = [[*p, rf * 0.62]]
    for j in range(1, 4):
        cd = rot(cd, F, 0.38 * (-1 if left else 1))
        p = p + cd * 8 * sc * claw / 3
        cpts.append([*p, rf * 0.62 * (1 - j / 3) ** 1.05 + 0.05])
    bone_tube(cv, cpts, seed + 51, k=0.4)


# ------------------------------------------------------------------ fire
def fire_ramp(I):
    """intensity 0..1 -> colour, like FIRE/BAL1: dark red rim, orange, gold, yellow, white core"""
    stops = np.array([0.0, 0.18, 0.38, 0.58, 0.78, 0.92, 1.0])
    cols = np.array([[0.30, 0.02, 0.0], [0.62, 0.10, 0.0], [0.90, 0.36, 0.03], [0.98, 0.62, 0.10],
                     [1.0, 0.90, 0.25], [1.0, 1.0, 0.62], [1.0, 1.0, 0.95]])
    I = np.clip(I, 0, 1)
    out = np.zeros(I.shape + (3,), np.float32)
    for c in range(3):
        out[..., c] = np.interp(I, stops, cols[:, c])
    return out


def fireball(cv, c, R, seed, hot=1.0, light=1.0):
    """BAL1-style ball of fire: white core, ragged turbulent rim, set in the z-buffer as a sphere"""
    f = cv.blob(c, R * 1.7, R * 1.7, R, pad=2)
    if f is None:
        return
    X, Y = f['X'], f['Y']
    dx, dy = X - c[0], Y - c[1]
    rad = np.hypot(dx, dy) / R
    ang = np.arctan2(dy, dx)
    turb = fbm(dx / R * 1.6 + seed * 7.0, dy / R * 1.6, seed, 4)
    lick = fbm(np.cos(ang) * 2.0 + seed, np.sin(ang) * 2.0 + rad * 0.8, seed + 3, 3)
    rr = rad * (1 + 0.13 * lick * sstep(0.5, 1.1, rad))
    I = 1.12 - 0.86 * rr ** 1.6 + 0.16 * turb
    I = I * hot
    mask = I > 0.18
    h = c[2] + R * np.sqrt(np.clip(1 - (rad / 1.6) ** 2, 0, 1))
    col = fire_ramp((I - 0.18) / 0.9)
    cv.put(f['win'], mask, h, col, emis=col, emit=1.0)
    if light:
        cv.lights.append(((c[0], c[1], c[2] + R * 0.8), (2.6 * light, 1.35 * light, 0.45 * light), R * 2.4))


def flame_field(U, Yv, v, seed, cell=5.0, lean=0.0, speed=0.0):
    """FIRE tongues: U runs across the flames, Yv along them (px), v = 0 at the root .. 1 at the nominal top.
    Domain-warped streaky noise cut by a height profile; returns intensity (fire where > ~0.32)"""
    warp = fbm(U / 18.0, Yv / 22.0 + speed, seed + 1, 2) * 9 + lean * np.clip(v, 0, 2) * 10
    streak = fbm((U + warp) / cell, Yv / (cell * 4.5) + speed, seed, 4)
    tongues = ridged((U + warp) / (cell * 1.8), Yv / (cell * 6.0) + speed * 0.5, seed + 5, 3)
    I = 1.0 - v * (1.05 - 0.55 * tongues) + 0.45 * streak
    return np.where(v < 0, 1.0 + v * 2.5, I)


def put_fire(cv, win, I, z, thr=0.32):
    mask = I > thr
    col = fire_ramp(np.clip((I - thr) / 0.75, 0, 1) ** 0.9)
    cv.put(win, mask, z + 2.0 * np.clip(I, 0, 1), col, emis=col, emit=1.0)


def flame_sheet(cv, win, base_y, height, seed, z, lean=0.0, cell=5.0, hot=1.0, wmask=None, speed=0.0):
    """rising tongues of FIRE from the root line base_y(X), local height height(X), at depth z"""
    sl, X, Y = win
    v = (base_y - Y) / np.maximum(height, 1e-3)
    I = flame_field(X, -Y, v, seed, cell, lean, speed) * hot
    if wmask is not None:
        I = I * wmask
    put_fire(cv, win, I, z)
    return I


def radial_fire(cv, c, r0, r1, seed, z, hot=1.0, cell=5.0):
    """the dash: tongues of FIRE rooted beyond the view edge (r1) licking in toward the centre, to r0 at most"""
    win = cv.window(0, 0, 320, 200)
    sl, X, Y = win
    dx, dy = X - c[0], Y - c[1]
    # radius in 'view frame' units: 100 at the oval's sides and at the screen's top and bottom, so the roots of the
    # tongues sit just outside what is visible and their bodies (not just their shredded tips) show
    rad = np.hypot(dx / 157.0, dy / 100.0) * 100.0
    ang = np.arctan2(dy / 100.0, dx / 157.0)
    reach = 0.6 + 0.4 * (0.5 + 0.5 * fbm(ang * 2.2, 0.0 * ang + 5, seed + 9, 2))
    v = (r1 - rad) / ((r1 - r0) * reach)
    I = flame_field(ang * 80.0, rad * 1.2, v, seed, cell, lean=0.25) * hot
    # the streams come in bursts round the edge, strongest at the sides, with gaps where the world shows through
    burst = sstep(-0.15, 0.35, fbm(ang * 3.5, 0.0 * ang + 11, seed + 12, 2) + 0.25 * np.abs(np.cos(ang)) - 0.1)
    I = I * (0.45 + 0.6 * burst)
    put_fire(cv, win, I, z, thr=0.46)


# ------------------------------------------------------------------ flesh worm (SARG)
FLESH = np.array([0.86, 0.44, 0.40])        # SARG's pink hide
MOUTH = np.array([0.55, 0.11, 0.10])        # SARGF's wet mouth reds
DEEP = np.array([0.24, 0.02, 0.03])


def flesh_put(cv, f, seed, k=0.0, inner=1.0, rugae=3.2, groove=0.7, wet=0.9, deep_root=True, pink_edge=0.62,
              inner_side=0.0):
    """wet mouth flesh on a tube field. inner_side: -1/+1 = which edge (sign of u) faces into the mouth (that side is
    all red mouth lining with palate ridges; the other edge shows the pink outer skin rolling over the rim); 0 = both
    edges pink (the old symmetric look, kept for the gum)"""
    X, Y, t, u = f['X'], f['Y'], f['t'], f['u']
    L = f.get('len', 60.0)
    au = np.abs(u)
    wob = fbm(X / 14.0, Y / 14.0, seed, 3)
    # palate ridges: chevrons across the lobe, irregular spacing and depth, fading toward the outer rim
    ph = t * L / rugae * 2 * np.pi + 5.0 * wob + 2.2 * au + 2.0 * fbm(X / 7.0, Y / 7.0, seed + 15, 2)
    rug = np.sin(ph)
    rdep = 0.5 + 0.5 * sstep(-0.3, 0.3, fbm(X / 16.0, Y / 16.0, seed + 16, 2))
    disp = 0.42 * np.maximum(rug, -0.4) * rdep * (1 - au) ** 0.5 * f['r'] / 12
    disp += -groove * np.exp(-(u / 0.14) ** 2) * (f['r'] / 10) * (1 - t * 0.6)
    disp += 1.8 * fbm(X / 13.0, Y / 13.0, seed + 14, 2) * f['r'] / 14        # slow lumps
    disp += 0.35 * fbm(X / 5.0, Y / 5.0, seed + 2, 2)
    vein = sstep(0.93, 0.985, ridged(X / 13.0, Y / 13.0, seed + 4, 3))
    disp += 0.25 * vein
    lin = MOUTH * (0.80 + 0.35 * fbm(X / 12, Y / 12, seed + 6, 3))[..., None]
    lin = mix(lin, MOUTH * 1.35 + np.array([0.06, 0.02, 0.02]), sstep(0.3, 0.95, rug) * rdep * 0.45)   # ridge crests
    lin = mix(lin, DEEP, sstep(-0.2, -0.9, rug) * rdep * 0.5)                                        # furrows
    if inner_side:
        outer = sstep(0.25, 0.85, -u * inner_side) * sstep(pink_edge - 0.25, pink_edge + 0.3, au)
    else:
        outer = sstep(pink_edge - 0.2, pink_edge + 0.25, au)
    skin = FLESH * (0.85 + 0.2 * wob[..., None])
    skin = mix(skin, np.array([0.62, 0.20, 0.20]), vein * 0.5)
    alb = mix(lin, skin, outer * inner)
    alb = mix(alb, FLESH * 1.02, (1 - inner))
    alb = mix(alb, np.array([0.34, 0.04, 0.10]), vein * 0.5 * (1 - outer))
    if deep_root:
        alb = mix(alb, DEEP, sstep(0.3, 0.0, t) * 0.7)
    ks = wet * (0.55 + 0.6 * sstep(0.0, 0.5, fbm(X / 7.0, Y / 7.0, seed + 8, 2))) * (1 - 0.5 * outer)
    cv.put(f['win'], f['mask'], f['h'] + disp, alb, ks=ks, pw=60, sss=(0.30, 0.04, 0.03), wrap=0.45, k=k)


def lobe(cv, root, tip, w, bend, seed, teeth=True, fang=True, zs=0.42, k=6.0, pink=0.42, centre=(160, 100)):
    """a lip/jaw lobe of the star mouth (SARGF's petals) seen from inside the mouth: a broad, flattened, lumpy flap
    of flesh from root (off screen) to a curled tip, red palate ridges on the side facing into the mouth, pink skin
    over the outer rim, a ragged row of teeth of every size along the inner edge and a hooked fang near the tip"""
    rng = np.random.default_rng(seed + 5)
    root = V(*root); tip = V(*tip)
    d = tip - root; L = np.linalg.norm(d[:2])
    perp = V(-d[1], d[0], 0) / max(L, 1e-6)
    mid = root * 0.5 + tip * 0.5 + perp * bend
    q1 = root * 0.72 + mid * 0.28 + perp * bend * 0.35
    q3 = mid * 0.45 + tip * 0.55 + perp * bend * 0.5
    wj = rng.uniform(0.85, 1.15, 5)
    pts = [[*root, w * 1.05 * wj[0]], [*q1, w * 1.0 * wj[1]], [*mid, w * 0.80 * wj[2]], [*q3, w * 0.50 * wj[3]],
           [*tip, w * 0.16 * wj[4]]]
    for p in pts[1:4]:
        p[0] += rng.uniform(-2.5, 2.5); p[1] += rng.uniform(-2.5, 2.5)
    f = cv.tube(pts, per=12, zscale=zs)
    if f is None:
        return
    f['len'] = L
    # which edge faces the middle of the mouth
    mc = (root[:2] + tip[:2]) * 0.5
    cdir = np.asarray(centre, float) - mc
    # tube.u sign: + on the side where (X-a) x d > 0 ... measure it on a probe point
    probe = mc + perp[:2] * 3
    sgn = np.sign((probe[0] - root[0]) * d[1] - (probe[1] - root[1]) * d[0])
    inner_side = sgn * (1 if np.dot(perp[:2], cdir) > 0 else -1)
    # ragged inner edge: scallops where the teeth sit
    sc = 0.10 * np.maximum(np.sin(f['t'] * L / 5.5 * 2 * np.pi + rng.uniform(0, 6)), 0) * sstep(0.3, 0.9, f['u'] * inner_side)
    f['mask'] = f['mask'] & (f['d'] < f['r'] * (1 - sc))
    flesh_put(cv, f, seed, k=k, pink_edge=pink, inner_side=inner_side)
    from engine import spline
    S = spline(np.array(pts), 12)
    n = len(S)
    if teeth:
        cnt = max(3, int(L / 6.5))
        for i, tt in enumerate(np.linspace(0.28, 0.88, cnt) + rng.uniform(-0.03, 0.03, cnt)):
            if rng.random() < 0.18:
                continue                                    # a gap where a tooth broke off
            j = int(np.clip(tt, 0, 1) * (n - 1)); p = S[j]; q = S[min(n - 1, j + 2)]
            dd = nrm(q[:2] - p[:2]); side = V(-dd[1], dd[0])
            if np.dot(side, cdir) < 0:
                side = -side
            e = p[:2] + side * p[3] * rng.uniform(0.62, 0.8)
            ln = (3.0 + 4.0 * (1 - tt)) * rng.uniform(0.6, 1.35)
            tipd = nrm(side * rng.uniform(0.5, 0.9) + dd * rng.uniform(0.4, 0.9))
            base = V(e[0], e[1], p[2] + p[3] * zs * 0.5)
            t2 = base + V(*(tipd * ln), rng.uniform(0.3, 1.2))
            m2 = base * 0.5 + t2 * 0.5 + V(*(dd * 0.4), 0.3)
            rr = (0.9 + 0.7 * (1 - tt)) * rng.uniform(0.75, 1.25)
            bone_tube(cv, [[*base, rr], [*m2, rr * 0.6], [*t2, 0.05]], seed + 70 + i, k=0.5, root=0.3, ks=0.75)
    if fang:
        p = S[-4]; dd = nrm(S[-1][:2] - S[-5][:2])
        base = V(*p[:3]) + V(0, 0, p[3] * 0.25)
        ln = max(6.0, w * 0.42) * rng.uniform(0.85, 1.2)
        hook = V(-dd[1], dd[0])
        if np.dot(hook, cdir) < 0:
            hook = -hook
        pts2 = [[*base, p[3] * 0.85]]
        cur = base.copy(); dcur = V(*dd, 0)
        for j in range(1, 4):
            dcur = nrm(dcur + V(*(hook * 0.4), 0))
            cur = cur + dcur * ln / 3
            pts2.append([*cur, p[3] * 0.85 * (1 - j / 3) ** 1.1 + 0.05])
        bone_tube(cv, pts2, seed + 90, k=0.8, root=0.3)


def gum(cv, pts, seed):
    """the rolled lip of flesh the lobes grow from"""
    f = cv.tube(pts, per=14, zscale=0.8)
    if f is None:
        return
    P = np.asarray(pts, float)
    f['len'] = float(np.sum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)))
    flesh_put(cv, f, seed, k=5.0, inner=0.75, rugae=5.0, groove=0.0, wet=0.7, deep_root=False, pink_edge=0.2)


def feeler(cv, pts, seed, twigs=()):
    """SARG's thin pink feelers with ring wrinkles and small branching twigs; twigs: (t, side, length)"""
    f = cv.tube(pts, per=14)
    if f is None:
        return
    X, Y, t, u = f['X'], f['Y'], f['t'], f['u']
    P = np.asarray(pts, float)
    L = float(np.sum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)))
    ring = np.sin(t * L / 2.2 * 2 * np.pi)
    disp = 0.25 * ring * f['r'] / 3 + 0.1 * fbm(X * 2, Y * 2, seed, 2)
    alb = FLESH * (0.85 + 0.25 * fbm(X / 3, Y / 3, seed + 1, 2))[..., None]
    alb = mix(alb, np.array([0.62, 0.18, 0.2]), sstep(0.2, 1.0, ring) * 0.3 + sstep(0.6, 1.0, t) * 0.25)
    cv.put(f['win'], f['mask'], f['h'] + disp, alb, ks=0.6, pw=40, sss=(0.25, 0.05, 0.04), wrap=0.45, k=1.0)
    from engine import spline
    S = spline(P, 14); n = len(S)
    for i, (tt, sg, ln) in enumerate(twigs):
        j = int(tt * (n - 1)); p = S[j]; q = S[min(n - 1, j + 2)]
        dd = nrm(q[:2] - p[:2]); side = V(-dd[1], dd[0]) * sg
        a = V(*p[:3]); b = a + V(*((side * 0.8 + dd * 0.6) * ln), 1.0)
        c2 = b + V(*((dd * 0.8 - side * 0.3) * ln * 0.5), 0.5)
        feeler(cv, [[*a, p[3] * 0.65], [*b, p[3] * 0.4], [*c2, 0.25]], seed + 20 + i)


# ------------------------------------------------------------------ deadflare (SKUL)
PEACH = np.array([0.96, 0.70, 0.55])


def orb(cv, c, R, seed, glow=0.0):
    """the deadflare's own crown: SKUL's peach flesh orb with its wavy parallel folds (SKULA5), brown furrows between
    rounded crests, a few veins and pores; the outline is not a perfect circle"""
    f = cv.blob(c, R * 1.04, R, R * 0.8, pad=4)
    if f is None:
        return
    X, Y = f['X'], f['Y']
    dx, dy = X - c[0], Y - c[1]
    ang = np.arctan2(dy, dx)
    rr = np.hypot(dx / 1.04, dy) / R
    rr = rr * (1 + 0.025 * fbm(np.cos(ang) * 3 + seed, np.sin(ang) * 3, seed + 7, 3))
    mask = rr < 1
    h = c[2] + R * 0.8 * np.sqrt(np.clip(1 - rr * rr, 0, 1))
    warp = 9.0 * fbm(X / 45.0, Y / 45.0, seed, 2) + 3.0 * fbm(X / 16.0, Y / 16.0, seed + 1, 2)
    ph = (dx * 0.55 + dy + warp * 2.2) / 15.0 * 2 * np.pi
    crest = (0.5 + 0.5 * np.sin(ph)) ** 0.55
    split = sstep(0.2, 0.6, fbm(X / 30.0, Y / 30.0, seed + 6, 2) + 0.2)     # folds fork and fade here and there
    disp = 4.2 * (crest - 0.5) * (0.55 + 0.45 * split)
    disp += 0.9 * fbm(X / 9.0, Y / 9.0, seed + 2, 2) + 0.15 * fbm(X / 2.5, Y / 2.5, seed + 3, 2)
    vein = sstep(0.95, 0.99, ridged(X / 18.0, Y / 18.0, seed + 3, 3)) * (crest > 0.5)
    disp += 0.35 * vein
    alb = PEACH * (0.90 + 0.14 * fbm(X / 20, Y / 20, seed + 4, 3))[..., None]
    alb = mix(alb, np.array([0.58, 0.32, 0.20]), sstep(0.45, 0.05, crest) * (0.5 + 0.4 * split))   # brown furrows
    alb = mix(alb, PEACH * 1.06, sstep(0.75, 1.0, crest) * 0.4)
    alb = mix(alb, np.array([0.70, 0.30, 0.22]), vein * 0.5)
    pore = sstep(0.55, 0.85, fbm(X * 0.9, Y * 0.9, seed + 5, 2))
    alb = alb * (1 - 0.06 * pore[..., None])
    alb = alb * (0.70 + 0.30 * (1 - rr ** 3))[..., None] * (1 - 0.28 * sstep(c[1] - R * 0.25, c[1] + R * 0.4, Y))[..., None]
    cv.put(f['win'], mask, h + disp, alb, ks=0.28, pw=16,
           sss=(0.34 + glow * 0.3, 0.09 + glow * 0.08, 0.03), wrap=0.45)


def leg(cv, pts, seed):
    """SKUL's hooked legs: thick dark red, glossy, with joint rings, tapering to a hook"""
    f = cv.tube(pts, per=12)
    if f is None:
        return
    X, Y, t = f['X'], f['Y'], f['t']
    P = np.asarray(pts, float)
    L = float(np.sum(np.linalg.norm(np.diff(P[:, :2], axis=0), axis=1)))
    ring = np.sin(t * L / 7.0 * 2 * np.pi + 1.5 * fbm(X / 5, Y / 5, seed + 2, 2))
    disp = 0.35 * np.maximum(ring, 0) * f['r'] / 3 + 0.12 * fbm(X * 1.5, Y * 1.5, seed, 2)
    alb = mix(np.array([0.72, 0.26, 0.26]), np.array([0.40, 0.06, 0.08]), sstep(0.15, 0.9, t))
    alb = mix(alb, alb * 0.6, sstep(-0.2, -0.8, ring) * 0.5)
    cv.put(f['win'], f['mask'], f['h'] + disp, alb, ks=0.6, pw=36, sss=(0.25, 0.05, 0.04), wrap=0.4, k=0.8)


# ------------------------------------------------------------------ flesh worm maw (SARG), one continuous mass
def maw(cv, base, petals, seed, up=False, z0=40.0, rim=9.0, teeth=1.0, body=26.0):
    """one jaw of the star mouth seen from inside: a single continuous mass of wet flesh filling the screen below
    (up=False) or above (up=True) an irregular edge, rising into petal lobes (SARGF's star). base: [(x, y)] the edge
    between petals; petals: [(cx, height, halfwidth, lean)] bumps of the edge toward the opening. Each petal is a thick
    rounded bulge (body = its radius of curvature); the rim is a rolled lip of pink skin, the lining inside it red
    with a few gum ridges along the rim, and teeth of every size crowd the petal tips, pointing into the opening."""
    from scipy import ndimage
    rng = np.random.default_rng(seed)
    S = cv.S
    win = cv.window(-2, -2, 322, 202)
    sl, X, Y = win
    xs = X[0]
    B = np.asarray(base, float)
    e = np.interp(xs, B[:, 0], B[:, 1])
    e = e + 3.0 * fbm(xs / 22.0, np.zeros_like(xs) + seed, seed + 1, 2)
    sgn = -1 if not up else 1                      # direction toward the opening (screen y)
    tips = []
    for (cx, hgt, hw, lean) in petals:
        q = (xs - cx) / hw
        q = q + lean * (1 - q * q) * 0.35 * (np.abs(q) < 1)
        bump = np.clip(1 - q * q, 0, 1) ** 0.75
        bump *= 1 + 0.08 * fbm(xs / 6.0, np.zeros_like(xs) + cx, seed + 2, 2)
        e = e + sgn * hgt * bump
        tips.append(cx + lean * hw * 0.18)
    edge = np.broadcast_to(e[None, :], X.shape)
    mask = (Y > edge) if not up else (Y < edge)
    d = ndimage.distance_transform_edt(mask) / S                   # px into the mass from its edge
    # a big rounded body (each petal a thick bulge of flesh) with a rolled lip at the rim
    db = np.minimum(d, body)
    h = z0 + body * 0.8 * np.sqrt(np.clip(1 - (1 - db / body) ** 2, 0, 1))
    dr = np.minimum(d, rim)
    h += 2.0 * np.sin(np.pi * dr / rim) * (d < rim)                  # the lip rolls over before the lining starts
    # beyond the petal's curve the mass keeps swelling toward us in big soft lumps, so no part of it is a flat sheet
    far = np.maximum(d - body * 0.6, 0)
    h += 0.22 * far + 7.0 * fbm(X / 34.0, Y / 30.0, seed + 13, 2) * sstep(body * 0.5, body * 1.5, d)
    # slow lumps + gum ridges parallel to the rim, irregular, only in a band inside the lip
    wob = fbm(X / 15.0, Y / 15.0, seed + 3, 3)
    ph = d / 5.5 * 2 * np.pi + 3.0 * wob + 1.2 * fbm(X / 9.0, Y / 9.0, seed + 4, 2)
    rug = np.sin(ph)
    rdep = sstep(rim * 1.0, rim * 1.8, d) * sstep(rim * 4.0, rim * 2.4, d) * sstep(-0.1, 0.35, fbm(X / 22.0, Y / 22.0, seed + 5, 2))
    disp = 0.55 * np.maximum(rug, -0.5) * rdep + 3.0 * fbm(X / 16.0, Y / 16.0, seed + 6, 2) * sstep(2, 12, d)
    disp += 0.12 * fbm(X / 4.0, Y / 4.0, seed + 7, 2)
    vein = sstep(0.93, 0.985, ridged(X / 14.0, Y / 14.0, seed + 8, 3))
    disp += 0.25 * vein
    lin = MOUTH * (0.72 + 0.30 * fbm(X / 14, Y / 14, seed + 9, 3))[..., None]
    lin = mix(lin, np.array([0.30, 0.06, 0.10]), sstep(-0.1, 0.4, fbm(X / 20, Y / 20, seed + 12, 2)) * 0.5)
    lin = mix(lin, MOUTH * 1.4 + np.array([0.08, 0.02, 0.02]), sstep(0.35, 0.95, rug) * rdep * 0.5)
    lin = mix(lin, DEEP, sstep(-0.2, -0.9, rug) * rdep * 0.55)
    lin = mix(lin, DEEP * 0.8, sstep(rim * 1.5, rim * 5.0, d) * 0.45)            # deeper in the mouth, darker
    lip = FLESH * (0.82 + 0.22 * wob[..., None])
    lip = mix(lip, np.array([0.70, 0.26, 0.24]), sstep(0.2, 1.0, d / max(rim * 0.55, 1e-3)))
    lipw = rim * (1.05 + 0.4 * fbm(X / 9.0, Y / 9.0, seed + 10, 2))
    alb = mix(lip, lin, sstep(lipw * 0.6, lipw * 1.3, d))
    alb = mix(alb, np.array([0.34, 0.04, 0.10]), vein * 0.5)
    ks = 0.55 * (0.35 + 0.7 * sstep(0.0, 0.5, fbm(X / 9.0, Y / 9.0, seed + 11, 2))) * (0.5 + 0.5 * sstep(lipw * 0.5, lipw * 1.2, d))
    cv.put(win, mask, h + disp, alb, ks=ks, pw=34, sss=(0.30, 0.04, 0.03), wrap=0.45)
    # teeth along the edge, pointing into the opening
    if teeth:
        ex = 2.0
        while ex < 318:
            x = ex + rng.uniform(-1.5, 1.5)
            ex += rng.uniform(5.5, 9.0)
            i = int(np.clip(np.searchsorted(xs, x), 1, len(xs) - 2))
            y = e[i]
            near = min([abs(x - tx) for tx in tips] + [99])
            # teeth crowd the petal tips and thin out into the gaps between them, where a few stand alone
            if x < 2 or x > 318 or rng.random() < 0.25 + 0.55 * (1 - math.exp(-(near / 18.0) ** 2)):
                continue
            j0, j1 = max(0, i - S), min(len(xs) - 1, i + S)
            slope = (e[j1] - e[j0]) / ((xs[j1] - xs[j0]) + 1e-6)
            n = nrm(V(-slope, 1.0)) * (1 if up else -1)      # edge normal toward the opening
            big = 1.0 + 1.6 * math.exp(-(near / 8.0) ** 2)
            ln = rng.uniform(4.0, 8.5) * big
            rr = rng.uniform(1.2, 1.9) * (0.8 + 0.4 * big)
            dcur = nrm(V(n[0] + rng.uniform(-0.35, 0.35), n[1], 0))
            base3 = V(x - n[0] * rim * 0.25, y - n[1] * rim * 0.25, z0 + rim * 0.75)
            pts = [[*base3, rr]]
            cur = base3.copy()
            bend = rng.uniform(-0.25, 0.25)
            for j in range(1, 4):
                dcur = nrm(rot(dcur, V(0, 0, 1), bend))
                cur = cur + dcur * ln / 3 + V(0, 0, 0.5)
                pts.append([*cur, rr * (1 - j / 3) ** 1.1 + 0.05])
            bone_tube(cv, pts, seed + 100 + int(x), k=0.5, root=0.25, ks=0.75)
