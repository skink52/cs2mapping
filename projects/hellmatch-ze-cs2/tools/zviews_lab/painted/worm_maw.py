"""Flesh worm (SARG) view frames: the inside of SARGF's star mouth, seen by the worm itself.

The mouth is a short tunnel of wet muscle seen from inside: its far end is the opening (an irregular ellipse centred
c, radii rx, ry, the world showing through), its walls come toward us and fill the screen edges. At the opening the
flesh rolls over into a fat lip (the rim); SARGF's star petals grow out of the rim as thick, pointed, curving tongues
whose inner faces look at us (flat-faced, palate-ridged, edges rolling over into pink hide). Behind the rim the walls
carry ridged gum, longitudinal throat folds, veins, slow lumps and saliva, and concentric rows of teeth (bigger in
each row toward us, the lamprey's oral disc), and darken into the gullet, lit only by what comes in through the
opening. Everything is a height field + material written into the shared engine Canvas, so it is lit, shadowed,
downsampled and quantised exactly like the imp frames.

Frames (all on the wide canvas, x -120..440: the lips, walls and petals run off every screen edge, nothing starts inside
the screen): A idle (the lower lip across the whole width, petals standing up, below the idle line), B open (the upper
jaw down from the top, the corners of the mouth just past the 16:9 edges, saliva-wet petals), C bite (clamped: free
petals hang and stand interleaved across a seam, slits of world between them, not aimed at one point), D lunge (peeled
back past the screen edges: only the toothed inner rim and petal tips show, the middle clear, feelers whipping forward).
Depth: the walls darken by their distance behind the rim (DEEP, DEEPER) and shadow_near darkens all the flesh nearer
than the rim (out of the light from the opening). Deterministic (fixed seeds).
"""
import math
import numpy as np
from scipy import ndimage
from engine import V, nrm, sstep, fbm, ridged
import parts as P

PINK = np.array([0.82, 0.50, 0.44])       # SARG's outer hide, where a lip rolls over
RED = np.array([0.44, 0.11, 0.10])        # SARGF's wet mouth red
RED_HI = np.array([0.66, 0.26, 0.22])     # crests, midribs
MAROON = np.array([0.22, 0.035, 0.045])    # folds, furrows
THROAT = np.array([0.06, 0.012, 0.014])   # the gullet
VEIN = np.array([0.28, 0.03, 0.11])
GUM = np.array([0.62, 0.17, 0.18])        # the swollen socket round a tooth
SALIVA = np.array([0.95, 0.72, 0.70])


DEEP = np.array([0.30, 0.05, 0.055])       # the walls past the teeth rows: deep maroon, not black
DEEPER = np.array([0.24, 0.035, 0.04])     # the nearest flesh, out of the light (still maroon: the palette has nothing darker)


def _pinch(pinch, cy):
    if not pinch:
        return lambda y: 1.0 if np.isscalar(y) else np.ones_like(y)
    k0, yw = pinch
    return lambda y: 1 - (1 - k0) * np.exp(-((y - cy) / yw) ** 2)


def _wrap(a):
    return (a + np.pi) % (2 * np.pi) - np.pi


def _ring(th, seed, amp):
    ct, st = np.cos(th), np.sin(th)
    r = 1 + amp * fbm(ct * 2.2 + 5, st * 2.2 + seed % 97, seed + 1, 3)
    return r + 0.010 * fbm(ct * 14, st * 14, seed + 2, 2)


def mouth(cv, c, rx, ry, petals, seed, ring_amp=0.05, lip=10.0, slope=0.62, gullet=None, rows=(0.3, 2.3, 4.4, 6.8),
          ridges=(), hw_px=False, tubes=True, web=(0.7, 1.9), tooth_scale=1.0, petal_teeth=1.0, ylim=None, light=1.0,
          clip=None, tooth_gap=1.0, petal_tt=(0.32, 0.6), pinch=None, depth=None, free=(), tooth_ymin=-1e9):
    """petals: [(angle_deg, length, halfwidth_deg, bend, lift)]: angle in screen terms (0 = right, 90 = down), length
    as a fraction of the opening radius, bend = how far the petal's axis curls (radians at its tip), lift = how far its
    tip curls toward us (px). rows: the teeth rows, in lips behind the rim. ylim: (y0, y1) rows to build.
    pinch: (k0, yw): the mouth is laid out in a space squeezed sideways near its seam (y = cy): screen x - cx = (x' - cx)
    / k(y), k = 1 - (1 - k0) exp(-((y - cy) / yw)^2). The opening's corners run out sideways (off the screen) and the
    petals hang straight down / stand straight up and spread along the seam instead of all aiming at one point.
    depth: (far, near): the walls' albedo toward us: deep maroon by the gullet distance, darker still past it (the
    nearer flesh larger, darker, out of the light from the opening)."""
    rng = np.random.default_rng(seed)
    S = cv.S
    R = lip
    gullet = gullet or R * 3.6
    y0, y1 = ylim if ylim else (-2, 202)
    win = cv.window(cv.x0 - 2, y0, cv.x1 + 2, y1)        # the whole canvas (wide frames: off every screen edge)
    sl, X, Y = win
    cx, cy = c
    kq = _pinch(pinch, cy)
    dx = (X - cx) * kq(Y) / rx; dy = (Y - cy) / ry
    rho = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    ct, st = np.cos(th), np.sin(th)
    rloc = np.hypot(rx * ct, ry * st)                          # px per unit rho along the ray
    ring = _ring(th, seed, ring_amp)
    inside_ring = ring - rho                                   # > 0 inside the opening
    u = -inside_ring * rloc                                    # px behind the rim, toward us (< 0: in the opening)
    ua = np.maximum(u, 0)
    # ---------------------------------------------------------- the rim and the walls
    roll = R * np.sqrt(np.clip(1 - ((u - R) / R) ** 2, 0, 1))                     # the fat rolled lip
    wall = R * 0.45 + slope * (u - R) + 0.004 * np.maximum(u - R, 0) ** 2     # the walls coming toward us
    kk = R * 0.5
    w_ = np.clip(0.5 + 0.5 * (roll - wall) / kk, 0, 1)
    hr = roll * w_ + wall * (1 - w_) + kk * w_ * (1 - w_)
    hr = np.where(u < R, np.where(u >= 0, roll, -1e3), hr)
    # longitudinal throat folds: muscular ridges running from the rim back toward us, growing with the walls
    fold_n = fbm(th * 8.0 + 2.5 * fbm(ct * 2, st * 2, seed + 3, 2), ua / 70.0, seed + 4, 3)
    groove = np.clip(0.42 - np.abs(fold_n) * 2.2, 0, 1)
    deep = sstep(R * 1.2, R * 3.0, u)
    hr += -(2.0 + 0.10 * ua) * groove * deep
    # the roll swells and pinches along its length
    hr += R * 0.35 * fbm(ct * 5 + seed % 13, st * 5, seed + 5, 2) * sstep(-R, R * 0.5, u) * sstep(R * 3, R * 1.4, u)
    # muscular rings round the walls (each carries a row of teeth): (position, height, width) in lips
    for (rc, rh, rw_) in ridges:
        hr += rh * R * np.exp(-((u - rc * R) / (rw_ * R)) ** 2) * (u > 0)
    hall = hr
    # ---------------------------------------------------------- petals: thick, flat-faced, pointed tongues
    pid = np.full(X.shape, -1); pc = np.zeros(X.shape); ps = np.zeros(X.shape)
    webs = ([(a_, l_ * web[0], h_ * web[1], b_, 0.0) for (a_, l_, h_, b_, _) in petals] if web else []) if tubes else petals
    for i, (ang, ln, hw, bend, lift) in enumerate(webs if (web or not tubes) else []):
        a0 = math.radians(ang)
        hwr = hw / math.hypot(rx * math.sin(a0), ry * math.cos(a0)) if hw_px else math.radians(hw)
        if hw_px:
            bend = bend * hwr                                  # bend given in half widths
        s = inside_ring / ln                                   # 0 at the rim, 1 at the tip, < 0 back in the roll
        sc = np.clip(s, 0, 1)
        q = _wrap(th - a0 - bend * sc ** 1.6) / hwr
        w = np.where(s < 0, 1.0 + 0.5 * np.clip(-s, 0, 1) ** 0.7, np.clip(1 - sc, 0, 1) ** 0.85)
        w = w * (1 + 0.09 * fbm(q * 2 + i * 7, s * 5, seed + 30 + i, 2) - 0.16 * np.maximum(fbm(q * 0.5 + i * 3, s * 9, seed + 40 + i, 2), 0))
        w = np.maximum(w, 1e-3)
        cq = q / w
        inp = (np.abs(cq) < 1) & (s < 1.0) & (s > -1.2)
        hwpx = hwr * ring * rloc                               # half width at the root, px
        T = np.minimum(hwpx * 0.3, 5.0) if tubes else np.minimum(hwpx * 1.0, 18.0)
        ac = np.minimum(np.abs(cq), 1)
        face = 0.6 * (1 - ac) ** 0.9 + 0.4 * np.sqrt(1 - ac * ac)   # folded along a ridge, like SARGF's star
        hp = R * (0.55 if tubes else 0.95) + T * face * (1 - 0.35 * sc) + lift * sc ** 2 * face
        hp += -np.maximum(-s, 0) * ln * rloc * 0.5             # sinking back into the roll
        hp = np.where(inp, hp, -1e3)
        k2 = 2.5
        wgt = np.clip(0.5 + 0.5 * (hp - hall) / k2, 0, 1)
        newh = hp * wgt + hall * (1 - wgt) + k2 * wgt * (1 - wgt)
        newh = np.where(hall < -900, hp, np.where(hp < -900, hall, newh))
        own = inp & (hp > hall - 0.3)
        pid = np.where(own, i, pid); pc = np.where(own, cq, pc); ps = np.where(own, s, ps)
        hall = newh
    mask = hall > -900
    if clip is not None:                                   # the jaw's own silhouette (a mass, not a cut)
        mask &= clip(X, Y)
    h = np.where(mask, hall, 0)
    d = ndimage.distance_transform_edt(mask) / S
    h += 1.5 * np.sqrt(np.clip(d / 2.2, 0, 1)) - 1.5                          # round off every cut edge
    in_petal = pid >= 0
    sp = np.clip(ps, -1, 1)
    # texture coordinates: finer at the far rim, coarser toward us
    tsc = 1.0 / (1.0 + ua / 45.0)
    TX, TY = (X - cx) * tsc, (Y - cy) * tsc
    wob = fbm(TX / 16, TY / 16, seed + 6, 3)
    # ridged gum: ridges parallel to the rim in a band behind the roll, broken and irregular
    ph = u / (6.0 + 0.06 * ua) * 2 * np.pi + 3.5 * wob + 1.6 * fbm(TX / 8, TY / 8, seed + 7, 2)
    rug = np.sin(ph)
    rband = sstep(R * 1.5, R * 2.2, u) * sstep(R * 5.0, R * 3.0, u)
    rband *= sstep(-0.35, 0.25, fbm(TX / 14, TY / 14, seed + 8, 2)) * (1 - groove)
    h += 0.8 * np.maximum(rug, -0.3) * rband
    # palate ridges across each petal face
    pr = np.sin(sp * 14 + 2.4 * np.abs(pc) + 2.0 * wob)
    h += np.where(in_petal & (sp > 0), 0.5 * np.maximum(pr, -0.3) * (1 - np.abs(pc) ** 2) * (1 - sp), 0)
    # slow lumps and fine skin
    h += 1.1 * fbm(TX / 12, TY / 12, seed + 9, 3) + 0.08 * fbm(X / 2.5, Y / 2.5, seed + 10, 2)
    if depth is not None:                                  # the near walls: big slow swellings that catch the light
        h += 4.0 * fbm(TX / 7, TY / 7, seed + 18, 3) * sstep(gullet * 0.5, gullet * 1.5, u)
    # veins: branching, mostly along the rays
    vr = ridged(th * 11.0, ua / 16.0 + 0.3 * wob, seed + 11, 3)
    vr2 = ridged(TX / 9.0, TY / 9.0, seed + 12, 3)
    vein = np.maximum(sstep(0.93, 0.985, vr) * sstep(R * 1.2, R * 2.2, u), sstep(0.965, 0.995, vr2) * 0.5)
    vein *= sstep(1.0, 3.0, d)
    h += 0.25 * vein
    # ---------------------------------------------------------- material
    alb = RED * (0.82 + 0.30 * fbm(TX / 11, TY / 11, seed + 13, 3))[..., None]
    alb = P.mix(alb, np.array([0.36, 0.07, 0.11]), sstep(0.0, 0.6, fbm(TX / 18, TY / 18, seed + 16, 2)) * 0.55)
    crest = np.exp(-((u - R) / (R * 0.7)) ** 2)
    alb = P.mix(alb, RED_HI, crest * 0.4 * (~in_petal) + np.where(in_petal, (1 - np.abs(pc)) * 0.25, 0))
    pinkw = 1.0 + 1.0 * sstep(-0.2, 0.6, fbm(TX / 6, TY / 6, seed + 14, 2))
    edge_pink = sstep(pinkw, 0.0, d) * (0.25 + 0.5 * sstep(-0.3, 0.4, fbm(TX / 9, TY / 9, seed + 17, 2)))
    alb = P.mix(alb, PINK * (0.85 + 0.2 * wob[..., None]), edge_pink)
    alb = P.mix(alb, PINK * 0.75, np.where(in_petal, sstep(0.8, 1.0, np.abs(pc)) * 0.18, 0))
    alb = P.mix(alb, PINK * 0.72, np.where(in_petal, sstep(0.15, 0.95, sp) * 0.38, 0))     # paler toward the tips
    # the gullet: the walls darken toward us, out of the light from the opening (before the folds, gum ridges and
    # veins, which stay drawn over it so the near walls keep their form)
    if depth is None:
        alb = P.mix(alb, MAROON * 0.8, sstep(R * 1.4, gullet * 0.6, u) * 0.7)
        alb = P.mix(alb, THROAT, sstep(gullet * 0.45, gullet, u) * 0.92)
    else:
        far, near = depth
        dfar = sstep(R * 1.4, gullet, u)
        alb = P.mix(alb, DEEP * (0.85 + 0.3 * wob[..., None]), dfar * far)
        alb = P.mix(alb, DEEPER, sstep(gullet * 0.8, gullet * 2.4, u) * near)
    alb = P.mix(alb, RED_HI, sstep(0.3, 0.9, rug) * rband * 0.4)
    alb = P.mix(alb, MAROON, sstep(-0.1, -0.9, rug) * rband * 0.5)
    alb = P.mix(alb, MAROON * 0.6, groove * deep * 0.95)
    alb = P.mix(alb, VEIN, vein * 0.4)
    wet = sstep(-0.25, 0.5, fbm(TX / 14, TY / 14, seed + 15, 2))
    ks = (0.35 + 0.85 * wet) * (1 - 0.3 * sstep(gullet * 0.5, gullet, u)) * (1 - 0.5 * edge_pink)
    cv.put(win, mask, h, alb, ks=ks * 0.7, pw=32, sss=(0.22, 0.03, 0.025), wrap=0.28)
    # light: what comes in through the opening (a broad warm point light at the mouth), a weaker key, a red bounce
    if depth is None:
        cv.lights.append(((cx, cy, R * 3.0), (0.55 * light, 0.42 * light, 0.34 * light), (rx + ry) * 0.5))
        cv.shade_kw = dict(key_col=(1.25, 1.1, 0.96), fill_col=(0.16, 0.04, 0.035), amb=0.07, ao_str=1.7)
    else:
        # inside the mouth: the light is what comes in through the opening; the key is weaker, the shadows deeper
        cv.lights.append(((cx, cy, R * 4.0), (0.85 * light, 0.62 * light, 0.48 * light), (rx + ry) * 0.62))
        cv.shade_kw = dict(key_col=(1.0, 0.86, 0.74), fill_col=(0.30, 0.07, 0.06), amb=0.11, ao_str=1.6)
    cv._maw = (cx, cy, rx, ry, kq)

    # ---------------------------------------------------------- teeth
    def zat(x, y):
        iy, ix = cv.index(x, y)
        return float(cv.Z[iy, ix])

    def on_flesh(x, y):
        iy = int(y * S) - sl[0].start; ix = int((x - cv.x0) * S) - sl[1].start
        return 0 <= iy < mask.shape[0] and 0 <= ix < mask.shape[1] and bool(mask[iy, ix])

    def tooth(x, y, dirx, diry, ln, rr, sd, z_up=0.2, hook=0.5):
        zb = zat(x, y)
        if zb < -1e3:
            return
        dv = nrm(V(dirx, diry, z_up))
        side = nrm(V(-diry, dirx, 0))
        base = V(x, y, zb - rr * 0.5)
        hk = hook * (1 if sd % 2 else -1)
        pts = [[*(base - dv * rr * 0.5), rr * 1.05]]
        cur = base.copy(); dcur = dv.copy()
        for j in range(1, 5):
            dcur = nrm(dcur + side * hk * 0.22 + V(0, 0, -0.07))
            cur = cur + dcur * ln / 4
            pts.append([*cur, rr * (1 - j / 4) ** 1.1 + 0.04])
        gb = cv.blob((x, y, zb - rr * 0.3), rr * 1.5, rr * 1.25, rr * 0.55, ang=math.atan2(diry, dirx))
        if gb is not None:
            cv.put(gb['win'], gb['mask'], gb['h'], RED * 1.1, ks=0.5, pw=60, sss=(0.3, 0.05, 0.04), wrap=0.5, k=2.0)
        P.bone_tube(cv, pts, sd, k=0.4, root=0.08, ks=0.8)

    angs = [math.radians(p[0]) for p in petals]
    hws = [p[2] / math.hypot(rx * math.sin(math.radians(p[0])), ry * math.cos(math.radians(p[0]))) if hw_px
           else p[2] * math.radians(1) * math.hypot(rx * math.cos(math.radians(p[0])), ry * math.sin(math.radians(p[0])))
           / math.hypot(rx * math.sin(math.radians(p[0])), ry * math.cos(math.radians(p[0]))) for p in petals]
    for k, rw in enumerate(rows):
        ub = rw * R
        grow = 1 + ub / 38.0                                   # nearer rows are bigger
        a = rng.uniform(0, 0.2)
        while a < 2 * math.pi:
            ang = a
            rl = math.hypot(rx * math.cos(ang), ry * math.sin(ang))
            al = math.hypot(rx * math.sin(ang), ry * math.cos(ang)) * float(_ring(np.array([ang]), seed, ring_amp)[0])
            a += rng.uniform(7.0, 19.0) * grow * tooth_scale * tooth_gap / al
            gnear = min([abs(_wrap(ang - pa)) / ph_ for pa, ph_ in zip(angs, hws)] + [9])
            if k == 0 and gnear < 0.8:
                continue                                       # the petal edges carry their own teeth
            if rng.random() < (0.3 if k == 0 else 0.4):
                continue
            r0 = float(_ring(np.array([ang]), seed, ring_amp)[0]) + ub / rl
            y = cy + r0 * ry * math.sin(ang); x = cx + r0 * rx * math.cos(ang) / float(kq(y))
            if not (cv.x0 + 3 < x < cv.x1 - 3 and y0 + 1 < y < y1 - 1) or not on_flesh(x, y):
                continue
            if not cv.wide and math.hypot((x - 160) / 157.0, (y - 100) / 175.0) > 0.97:
                continue                                       # narrow (idle) frame: inside its legacy oval
            j = rng.uniform(-0.3, 0.3)
            dxx, dyy = -math.cos(ang + j), -math.sin(ang + j) * (ry / rx) ** 0.25
            big = rng.lognormal(0.0, 0.45) * (1.25 if (k == 0 and gnear > 1.4) else 1.0)
            ln = 9.0 * big * grow * tooth_scale * (1.0 if k == 0 else 0.7)
            if y - ln * abs(dyy) - 3 < tooth_ymin:
                continue                                       # an idle frame: no tooth crosses the idle line
            tooth(x, y, dxx, dyy, ln, 2.7 * big ** 0.8 * (grow ** 0.7 if k == 0 else 0.85) * tooth_scale, seed + 200 + k * 1000 + int(a * 300),
                  z_up=0.08)
    # petals: thick, curving, pointed horns of flesh rooted in the roll, each with hooked teeth along its edges
    from engine import spline
    jobs = []
    for i, (ang, ln_, hw, bend, lift) in enumerate(petals):
        a0 = math.radians(ang)
        rl0 = math.hypot(rx * math.cos(a0), ry * math.sin(a0))
        rg = float(_ring(np.array([a0]), seed, ring_amp)[0])
        hwpx = hw if hw_px else math.radians(hw) * rg * rl0
        boff = bend * hws[i] if hw_px else bend
        pts = []
        for sv, rf in ((-0.35, 1.2), (0.12, 1.0), (0.45, 0.76), (0.72, 0.48), (0.9, 0.22), (1.0, 0.03)):
            aa = a0 + boff * max(sv, 0) ** 1.5
            rr_ = rg - sv * ln_ + (0.6 * R / rl0 if sv < 0 else 0)
            y = cy + rr_ * ry * math.sin(aa); kk_ = float(kq(y)); x = cx + rr_ * rx * math.cos(aa) / kk_
            z = (R * 0.1 if sv < 0 else R * 0.5) + (R * 0.5 + lift * 0.4) * min(1, max(sv, 0) * 2.5) + lift * max(sv, 0) ** 2
            pts.append([x, y, z, max(hwpx * rf / kk_ ** 0.6, 0.25)])
        jobs.append((pts, seed + 60 + i, ln_ * rl0, i))
    # free petals: (root x, root y, tip x, tip y, half width px, bend px, lift px), rooted in the walls past the rim
    for m, (rx_, ry_, tx_, ty_, hw, bend, lift) in enumerate(free):
        L = math.hypot(tx_ - rx_, ty_ - ry_)
        ax, ay = (tx_ - rx_) / L, (ty_ - ry_) / L
        pts = []
        for sv, rf in ((-0.18, 1.2), (0.12, 1.0), (0.45, 0.76), (0.72, 0.48), (0.9, 0.22), (1.0, 0.03)):
            b = bend * max(sv, 0) ** 1.6
            x = rx_ + ax * sv * L - ay * b; y = ry_ + ay * sv * L + ax * b
            z = (R * 0.1 if sv < 0 else R * 0.5) + (R * 0.5 + lift * 0.4) * min(1, max(sv, 0) * 2.5) + lift * max(sv, 0) ** 2
            pts.append([x, y, z, max(hw * rf, 0.25)])
        jobs.append((pts, seed + 900 + m * 7, L, 40 + m))
    for pts, psd, L, i in jobs:
        f = cv.tube(pts, per=10, zscale=0.6)
        if f is None:
            continue
        petal_put(cv, f, psd, L)
        if petal_teeth <= 0:
            continue
        Q = spline(np.array(pts), 10); n = len(Q)
        for sgn in (-1, 1):
            for k_, tt in enumerate(petal_tt):
                if rng.random() < 0.6:
                    continue
                j = int(tt * (n - 1)); p0 = Q[j]; p1 = Q[min(n - 1, j + 2)]
                fwd = nrm(p1[:2] - p0[:2]); side = V(-fwd[1], fwd[0]) * sgn
                ex, ey = p0[:2] + side * p0[3] * 0.78
                if not (cv.x0 + 3 < ex < cv.x1 - 3 and y0 + 1 < ey < y1 - 1):
                    continue
                dvec = side * 0.75 + fwd * 0.7
                sz = rng.lognormal(0.0, 0.35) * (1.15 - 0.5 * tt) * petal_teeth
                if ey - 8.5 * sz * tooth_scale - 3 < tooth_ymin:
                    continue
                tooth(ex, ey, dvec[0], dvec[1], 8.5 * sz * tooth_scale, 2.5 * sz * tooth_scale,
                      seed + 500 + i * 17 + k_ * 2 + (sgn > 0), z_up=0.15)
    return mask


def petal_put(cv, f, seed, L):
    """wet star-petal flesh on a tube field: muscle running lengthwise (a raised midrib between two soft furrows, slow
    lumps, a few irregular creases near the root), dark red face, the edges rolling over into pink hide, paler toward
    the tip, darker where it grows out of the roll"""
    X, Y, t, u = f['X'], f['Y'], f['t'], f['u']
    au = np.abs(u)
    r = f['r']
    wob = fbm(X / 12.0, Y / 12.0, seed, 3)
    rib = np.exp(-((u + 0.15 * wob) / 0.22) ** 2)
    furrow = np.exp(-((au - 0.45 + 0.1 * wob) / 0.13) ** 2)
    disp = (0.55 * rib - 0.45 * furrow) * r / 8 * (1 - 0.6 * t)
    crease = np.sin(t * L / 11.0 * 2 * np.pi + 9.0 * fbm(X / 6.0, Y / 6.0, seed + 1, 2))
    cdep = sstep(0.35, 0.05, t) * sstep(0.1, 0.5, fbm(X / 9.0, Y / 9.0, seed + 7, 2))
    disp += -0.35 * np.maximum(crease - 0.6, 0) * cdep * r / 8
    disp += 1.0 * fbm(X / 11.0, Y / 11.0, seed + 2, 2) * r / 18
    vein = sstep(0.955, 0.99, ridged(X / 13.0 + 3 * t, Y / 13.0, seed + 3, 2))
    disp += 0.3 * vein
    tone = np.random.default_rng(seed).uniform(0.78, 1.08)      # no two petals the same red
    alb = RED * tone * (0.82 + 0.3 * fbm(X / 9, Y / 9, seed + 4, 3))[..., None]
    alb = P.mix(alb, np.array([0.36, 0.07, 0.11]), sstep(0.0, 0.6, fbm(X / 14, Y / 14, seed + 6, 2)) * 0.5)
    alb = P.mix(alb, RED_HI, rib * 0.35)
    alb = P.mix(alb, MAROON, furrow * 0.45 + np.maximum(crease - 0.6, 0) * cdep * 0.8)
    # the edge rolls over into pink hide on the lit side only, broken along its length (no even outline); the shadow
    # side rolls into maroon
    lit = np.sign(f['u']) * (f['ty'] * -0.66 + -f['tx'] * -0.75)
    brk = sstep(-0.35, 0.35, fbm(X / 7.0, Y / 7.0, seed + 8, 2))
    rimw = sstep(0.62, 0.97, au)
    alb = P.mix(alb, PINK * (0.82 + 0.2 * wob[..., None]), rimw * sstep(-0.1, 0.5, lit) * (0.35 + 0.5 * brk))
    alb = P.mix(alb, MAROON * 0.8, rimw * sstep(0.1, -0.5, lit) * 0.6)
    alb = P.mix(alb, PINK * 0.75, sstep(0.55, 1.0, t) * 0.35)
    alb = P.mix(alb, VEIN, vein * 0.4)
    alb = P.mix(alb, MAROON, sstep(0.18, 0.0, t) * 0.6)
    ks = 0.35 + 0.6 * sstep(-0.2, 0.5, fbm(X / 16, Y / 16, seed + 5, 2))
    # the tube is built from short cone segments whose joints leave fine ridges across the petal: smooth them out
    m = f['mask'].astype(np.float32); sg = cv.S * 0.9
    hs = ndimage.gaussian_filter(f['h'] * m, sg) / np.maximum(ndimage.gaussian_filter(m, sg), 1e-3)
    hs = np.where(f['mask'], hs, f['h'])
    cv.put(f['win'], f['mask'], hs + disp, alb, ks=ks * 0.8, pw=32, sss=(0.25, 0.035, 0.03), wrap=0.3, k=4.0)


def strand(cv, a, b, sag, r, seed):
    """a saliva strand from a to b (x, y, z), sagging by sag px, radius r (thickest at the ends)"""
    a = V(*a); b = V(*b)
    pts = []
    for t in np.linspace(0, 1, 7):
        p = a * (1 - t) + b * t + V(sag * 4 * t * (1 - t), 0, 0)
        pts.append([*p, r * (0.6 + 1.2 * (2 * t - 1) ** 4)])
    f = cv.tube(pts, per=8)
    if f is None:
        return
    alb = P.mix(SALIVA * 0.8, RED * 1.4, 0.35 + 0.4 * np.abs(f['u']))
    cv.put(f['win'], f['mask'], f['h'], alb, ks=1.4, pw=90, sss=(0.25, 0.08, 0.07), wrap=0.6)


def feelers(cv, f):
    """SARG's pink feelers at the corners of the mouth, rising from below the screen near its side edges"""
    if f == 'A':
        P.feeler(cv, [[-14, 214, 26, 4.2], [-22, 188, 24, 3.4], [-8, 164, 22, 2.4], [-18, 146, 20, 1.5],
                      [-6, 137, 18, 0.5]], 520, twigs=((0.35, 1, 9), (0.62, -1, 6)))
        P.feeler(cv, [[338, 214, 26, 3.8], [346, 190, 24, 3.0], [334, 168, 22, 2.2], [342, 151, 20, 1.3],
                      [330, 145, 18, 0.5]], 530, twigs=((0.42, -1, 7),))
    elif f == 'B':
        P.feeler(cv, [[-20, 214, 60, 4.2], [-28, 176, 58, 3.4], [-12, 140, 56, 2.4], [-24, 112, 54, 1.5],
                      [-8, 98, 52, 0.5]], 620, twigs=((0.3, 1, 10), (0.55, -1, 8), (0.78, 1, 5)))
        P.feeler(cv, [[342, 214, 60, 3.8], [350, 180, 58, 3.0], [336, 146, 56, 2.2], [346, 120, 54, 1.3],
                      [334, 110, 52, 0.5]], 630, twigs=((0.34, -1, 8), (0.62, 1, 7)))
    elif f == 'D':
        P.feeler(cv, [[-30, 214, 80, 4.4], [-30, 166, 72, 3.4], [-6, 128, 64, 2.4], [24, 108, 58, 1.5],
                      [50, 110, 54, 0.5]], 820, twigs=((0.35, 1, 9), (0.6, -1, 8)))
        P.feeler(cv, [[350, 214, 80, 4.0], [352, 170, 72, 3.1], [328, 132, 64, 2.2], [298, 104, 58, 1.3],
                      [274, 100, 54, 0.5]], 830, twigs=((0.4, -1, 8),))


DEPTH = (0.85, 0.8)
NEAR = {'A': (0.4, 1.03, 1.35), 'B': (0.45, 1.05, 2.2), 'C': (0.4, 1.1, 2.6), 'D': (0.45, 1.05, 2.0)}


def shadow_near(cv, strength=0.6, r0=1.0, r1=2.4):
    """the flesh nearer than the mouth's rim (screen edges) is out of the light from the opening: darken its albedo
    (everything drawn: walls, petals, teeth, feelers) by its distance from the opening, in rim radii"""
    cx, cy, rx, ry, kq = cv._maw
    win = cv.window(cv.x0, 0, cv.x1, 200)
    sl, X, Y = win
    rho = np.hypot((X - cx) * kq(Y) / rx, (Y - cy) / ry)
    f = 1 - strength * sstep(r0, r1, rho) * (0.85 + 0.3 * fbm(X / 30, Y / 30, 77, 2))
    cv.alb[sl] *= f[..., None]
    cv.sss[sl] *= f[..., None]


C_MOUTH = ((160, 100), 250, 50)


def c_petals():
    """ZDMNC's interleaved petals: upper ones from the upper lip, lower ones between them from the lower lip, every
    one a little different (length, width, lean toward the middle, curl, how far its tip crosses the seam)"""
    (cx, cy), rx, ry = C_MOUTH
    rng = np.random.default_rng(7207)
    out = []
    for upper, x in ((True, -138.0), (False, -118.0)):
        while x < 460:
            d = min(abs(x - cx) / rx, 0.97)
            rim = ry * math.sqrt(1 - d * d)
            sg = -1 if upper else 1
            root_y = cy + sg * (rim + 7)
            tip_y = cy - sg * rng.uniform(1, 8) + rng.uniform(-3, 3)
            lean = (cx - x) * rng.uniform(0.05, 0.14)
            out.append((x, root_y, x + lean + rng.uniform(-6, 6), tip_y, rng.uniform(19, 27), rng.uniform(-14, 14),
                        rng.uniform(7, 13)))
            x += rng.uniform(36, 50)
    # draw the upper and lower petals alternately (left to right) so neither jaw is wholly on top
    out.sort(key=lambda p: p[0])
    return out


def a_petals():
    """ZDMNA's petals standing up from the lower lip (centre (160, 68), radii 440 x 100), leaning a little toward the
    middle, unequal; tips at y >= 128 (the idle line is 122)"""
    out = []
    for x, h, hw, lean, bend, lift in ((-34, 20, 15, 7, 4, 4.0), (22, 27, 18, 8, -5, 5.0), (79, 23, 16, 3, 6, 4.0),
                                       (131, 33, 22, 2, -4, 6.0), (188, 25, 17, -3, 5, 5.0), (242, 31, 21, -6, -6, 6.0),
                                       (300, 22, 16, -8, 4, 4.0), (352, 17, 14, -9, -3, 3.0)):
        d = (x - 160) / 440.0
        rim = 68 + 100 * math.sqrt(1 - d * d)
        out.append((x, rim + 6, x + lean, rim - h, hw, bend, lift))
    return out


def zdmn(cv, f):
    """the four flesh-worm frames (called from frames.FRAMES['ZDMN']), all on the wide canvas (x -120..440): the
    mouth's walls, lip and petals come in from beyond every screen edge (16:9 shows x -53..373, 21:9 all of it), so
    nowhere does the flesh start inside the screen. One motion: A the lower jaw at rest, B the jaws part (upper jaw down
    from the top, the corners of the mouth off the sides), C clamped (petals hanging / standing across a seam, slits of
    world between them), D peeled back past the screen edges (only the toothed inner rim and petal tips show)"""
    cv.oval = False
    if f == 'A':
        # idle: the lower lip crossing the whole width low (behind the status bar in the middle, rising toward the
        # sides, never above the idle line), petals leaning up into the opening, the first teeth rows on the wall
        mouth(cv, (160, 68), 440, 100, [],
              700, lip=12.0, ylim=(100, 202), tooth_scale=1.6, tooth_gap=0.8, ring_amp=0.04, petal_teeth=0.9,
              ridges=((2.2, 1.0, 0.65),), rows=(0.3, 1.0, 2.4), hw_px=True, web=(0.55, 1.5), gullet=12.0 * 3.2, tooth_ymin=124, free=a_petals(),
              depth=DEPTH)
        feelers(cv, 'A')
        cv.idle = True
    elif f == 'B':
        # open: the upper jaw comes down from the top, the lower jaw drops; the corners of the mouth run off the sides
        mouth(cv, (160, 104), 232, 74,
              [(52.0, 0.30, 11, 1.2, 5.0), (63.0, 0.46, 19, 0.6, 8.0), (78.5, 0.40, 13, 0.4, 7.0),
               (93.0, 0.52, 20, -0.3, 9.0), (110.0, 0.44, 16, -1.0, 7.0), (124.0, 0.30, 10, -0.6, 5.0),
               (-54.0, 0.42, 15, -1.1, 6.0), (-69.5, 0.58, 19, -0.4, 8.0), (-84.0, 0.40, 12, 0.3, 6.0),
               (-98.0, 0.56, 18, 0.7, 8.0), (-116.0, 0.38, 13, 1.2, 5.0), (-131.0, 0.26, 10, 0.8, 4.0)],
              710, lip=11.0, hw_px=True, web=(0.6, 1.6), tooth_scale=1.2, gullet=11.0 * 5.0, pinch=(0.88, 30),
              depth=DEPTH)
        feelers(cv, 'B')
    elif f == 'C':
        # bite: clamped. The jaws' petals (free petals, not aimed at one point) hang from the upper lip and stand from
        # the lower one, interleaved, their tips crossing a jagged seam: slits of the world between them; the lips run
        # off every screen edge
        mouth(cv, C_MOUTH[0], C_MOUTH[1], C_MOUTH[2], [], 720, lip=12.0, hw_px=True, tooth_scale=1.4, petal_teeth=0.8,
              pinch=(0.7, 40), depth=DEPTH, free=c_petals(), rows=(0.3, 2.3, 4.4))
    else:
        # lunge (held 14 tics): peeled back past the screen edges, the middle clear, feelers whipping forward
        mouth(cv, (160, 100), 210, 94,
              [(47, 0.20, 19, 0.6, 5.0), (96, 0.13, 13, -0.2, 3.0), (131, 0.20, 21, -0.6, 6.0),
               (-44, 0.17, 15, -0.5, 4.0), (-83, 0.13, 22, 0.1, 3.0), (-131, 0.19, 18, 0.5, 5.0),
               (8, 0.10, 12, 0.3, 3.0), (172, 0.10, 17, -0.4, 4.0), (-104, 0.10, 14, 0.4, 3.0), (68, 0.12, 15, 0.2, 3.0)],
              730, lip=13.0, rows=(0.3, 2.2, 4.2), hw_px=True, web=(0.7, 1.8), tooth_scale=1.5, ring_amp=0.08,
              pinch=(0.85, 40), depth=DEPTH)
        feelers(cv, 'D')
    shadow_near(cv, *NEAR[f])
