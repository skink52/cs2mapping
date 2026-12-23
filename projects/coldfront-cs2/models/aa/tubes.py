"""Shoulder weapons of mg_coldfront, in hand scale (39.37 u/m, as CS2's own weapons): cf_at_w (Panzerfaust 44 "Lanze" class), cf_at_e (RPG-7 class),
cf_aa_msl_w (Stinger class), cf_aa_msl_e (Strela-2M class), their rounds, the empty tubes and the rack for four.
Launchers: +x forward, +z up, origin in the fist on the pistol grip, bore on y 0 at height BORE[name]. Rounds: +x forward, origin at their middle.
AI-generated (Claude) for skink52."""
import numpy as np
import gunkit as G
import geo
import gunmat
from aalib import R, cs, ringpts

BORE = dict(at_w=5.2, at_e=4.9, msl_w=4.8, msl_e=5.2)
FRONT = dict(at_w=13.7, at_e=5.8, msl_w=19.8, msl_e=18.2)          # muzzle x
REAR = dict(at_w=-23.0, at_e=-31.6, msl_w=-40.0, msl_e=-40.4)
SEAT = dict(at_w=14.0, at_e=5.9)          # x of the round's origin in the loaded tube
S = (1, -1)


def only(k, loaded, want):
    """pieces of one state: always registered (both states share one atlas), drawn when wanted; loaded None = both, for the bake"""
    return k.far(0 if loaded is None or bool(loaded) == want else 99)


def worn(k, loaded): return k.far(99 if loaded == 'racked' else 0)          # what is taken off or folded away in the rack: slings, aerial


def slung(k, loaded): return k.far(99 if loaded == 'racked' or k.par.get('bare') else 0)          # sling and buckle; 'bare' = the model in a player's hands, where they would run through his arms (handheld.py)


def polar(r, a): q = np.radians(a); return r * np.cos(q), r * np.sin(q)


def pistol_grip(k, top, bot, mat, w=0.62, d=0.80, rake=0.30, grooves=True):
    """hand grip from z top to z bot, raked back: finger swells on its front edge only, a rubber foot square to its axis, on each side a raised panel with
    three ribs (moulded grips) or a screw (wooden ones); its middle is the origin"""
    n = 6; zs = np.linspace(top, bot, n); sw = np.array([1.03, 0.96, 1.03, 0.95, 1.02, 1.08]); sec = G.rounded(G.rect(-d, -w, d, w), [w * 0.7] * 4, 3); X = lambda z: rake * z
    k.pipe([(X(z) + d * (f - 1), 0, z) for z, f in zip(zs, sw)], 0, mat, steps=1, sec=sec, up=(0, 1, 0), scale=sw, upto=3)
    k.pipe([(X(bot + 0.05), 0, bot + 0.05), (X(bot - 0.20), 0, bot - 0.20)], 0, 'black', steps=1, sec=sec, up=(0, 1, 0), scale=[1.12, 1.04], upto=1)
    if not grooves: return
    z0, z1 = bot + (top - bot) * 0.10, bot + (top - bot) * 0.70
    for s in S:
        if mat == 'polym':
            y = s * w; k.ext(G.rounded([(X(z0) - d * 0.55, z0), (X(z0) + d * 0.40, z0), (X(z1) + d * 0.40, z1), (X(z1) - d * 0.55, z1)], 0.18, 1), y * 0.88, y * 1.05, mat, 'y', 0.03, upto=0)
            for i in range(3): z = z0 + (z1 - z0) * (i + 1) / 4; k.box(X(z) - d * 0.42, min(y * 0.98, y * 1.09), z - 0.045, X(z) + d * 0.28, max(y * 0.98, y * 1.09), z + 0.045, mat, 0.0, 0, axis='x', upto=0)
        else:
            z = bot + (top - bot) * 0.45; k.turn([(0, 0.21), (0.05, 0.19), (0.05, 0)] if s > 0 else [(-0.05, 0), (-0.05, 0.19), (0, 0.21)], 'steel', 9, axis='y', c=(X(z), s * w * 0.97, z), upto=0)


def trigger(k, x, z, w=0.55, L=2.3, mat='park', back=0.1):
    """bow and trigger ahead of a grip whose front edge is at x; z = underside of the housing; back = how far behind x the bow runs into the grip"""
    k.pipe([(x - back, 0, z - 1.55 + (back - 0.1) * 0.25), (x + L * 0.45, 0, z - 1.72), (x + L * 0.88, 0, z - 1.35), (x + L, 0, z - 0.6), (x + L, 0, z + 0.1)], 0, mat, steps=4, sec=G.rect(-w / 2, -0.06, w / 2, 0.06), up=(0, 1, 0), upto=1)
    k.pipe([(x + L * 0.42, 0, z + 0.1), (x + L * 0.36, 0, z - 0.45), (x + L * 0.40, 0, z - 0.9), (x + L * 0.52, 0, z - 1.2)], 0, 'steel', steps=3, sec=G.rounded(G.rect(-0.2, -0.13, 0.2, 0.13), 0.08, 2), up=(0, 1, 0), upto=1)


def strap(k, pts, w=1.1, mat='sling', upto=2, steps=4):
    k.pipe(pts, 0, mat, steps=steps, sec=G.rect(-w / 2, -0.055, w / 2, 0.055), up=(0, 0.25, 1), upto=upto)


def buckle(k, c, d, w=1.1):
    """steel slide round a strap at c, the strap running along d"""
    d = np.asarray(d, float) / np.linalg.norm(d); c = np.asarray(c, float); k.pipe([c - d * 0.28, c + d * 0.28], 0, 'steel', steps=1, sec=G.rect(-w * 0.62, -0.12, w * 0.62, 0.12), up=(0, 0.25, 1), upto=0)


def swivel(k, c, d, mat='steel'):
    with k.at(c, geo.look_frame(d)): k.rod((-0.1, 0, 0), (0.35, 0, 0), 0.18, mat, n=5, upto=1); k.pipe([(0.25, -0.65, 0), (0.95, -0.65, 0), (0.95, 0.65, 0), (0.25, 0.65, 0), (0.25, -0.55, 0)], 0.075, mat, 5, steps=1, upto=1)


def band(k, x, r, w=0.7, h=0.12, mat='park', n=24, screw=True, z=0.0):
    k.turn([(x - w / 2, r - 0.05), (x - w / 2 + 0.03, r + h), (x + w / 2 - 0.03, r + h), (x + w / 2, r - 0.05)], mat, n - 2, c=(0, 0, z), upto=1)
    if screw: k.box(x - w / 2, -0.35, z - r - h - 0.38, x + w / 2, 0.35, z - r + 0.05, mat, 0.06, 0.1, axis='x', upto=0); k.bolt((x, 0.33, z - r - h - 0.18), (0, 1, 0), 0.13, 0.09, 'steel', 'screw')


def scope_tube(k, x0, x1, r, c, eye=1.5, mat='park'):
    """straight telescope: rubber eyecup, ocular, body with turrets, objective; the eye looks along +x"""
    with k.at(c):
        k.turn([(x0 - eye, r * 1.12), (x0 - eye, r * 1.30), (x0 - eye * 0.35, r * 1.12), (x0, r * 1.1)], 'rubber', 26, upto=2); k.turn([(x0 - eye * 0.3, r * 0.92), (x0 - eye, r * 1.12)], 'black', 26, upto=1)
        k.turn([(x0 - eye * 0.31, 0), (x0 - eye * 0.31, r * 0.94)], 'lens', 24, upto=1)
        L = x1 - x0; k.turn([(x0, r), (x0 + L * 0.10, r), (x0 + L * 0.13, r * 1.08), (x0 + L * 0.20, r * 1.08), (x0 + L * 0.23, r * 0.92), (x0 + L * 0.70, r * 0.92), (x0 + L * 0.74, r * 1.12), (x1 - 0.12, r * 1.12), (x1, r * 1.04), (x1, r * 0.88)], mat, 20)
        with k.far(2): k.turn([(x1 + 0.02, r * 1.1), (x1 + 0.02, 0)], 'black', 12, upto=2); k.turn([(x0 - eye - 0.02, 0), (x0 - eye - 0.02, r * 1.25)], 'black', 12, upto=2)
        k.turn([(x1, r * 0.90), (x1 - 0.5, r * 0.84), (x1 - 0.51, 0)], 'glass', 16, upto=1)


# ---------------------------------------------------------------- rounds
def blades(k, n, x, r0, L, r1, w, th, ph=0.0, mat='park'):
    """folding knife blades hinged at x, swung out and back to radius r1 over their length L"""
    for i in range(n):
        with k.at((0, 0, 0), R('x', ph + 360.0 * i / n)), k.inst(('blade', x)): k.ext([(x + w * 0.5, r0 - 0.15), (x - L, r1), (x - L - w * 0.6, r1 - 0.1), (x - w * 0.8, r0 - 0.15)], -th / 2, th / 2, mat, 'y', 0.0, upto=2 if n < 5 else 0)


def fins(k, n, x0, x1, r0, span, th, ph=0.0, sweep=0.35, mat='park', upto=2):
    for i in range(n):
        with k.at((0, 0, 0), R('x', ph + 360.0 * i / n)), k.inst(('fin', x0)): k.ext([(x0, r0 - 0.1), (x1, r0 - 0.1), (x1 - (x1 - x0) * sweep, r0 + span), (x0 + 0.04, r0 + span)], -th / 2, th / 2, mat, 'y', 0.0, upto=upto)


def rocket_e(k, seated=False):
    """PG-7V class: 85 mm warhead with its fuze cap, motor with the ring of nozzles, folding tail fins and the small turbine"""
    u = 0.03937; T = 13.0; X = lambda mm: T - mm * u; k.par = dict(k.par, td=1.0 if seated else 0.6)
    n = 22 if seated else 14
    with k.use(wear=0.35, rust=0.0):
        k.turn([(X(332), 0.80), (X(322), 0.86), (X(216), 1.66), (X(209), 1.673), (X(188), 1.673), (X(182), 1.64), (X(150), 1.42), (X(100), 0.99), (X(48), 0.50)], 'round', n)
        k.turn([(X(214), 1.66), (X(213), 1.72), (X(207), 1.72), (X(206), 1.66)], 'round', n, upto=0)
        k.turn([(X(50), 0.52), (X(48), 0.56), (X(38), 0.54), (X(12), 0.40), (X(2), 0.26), (X(0), 0)], 'steel', 14 if seated else 10, upto=2)
    with k.use(wear=0.8):
        if not seated: k.turn([(X(372), 0.79), (X(370), 0.92), (X(338), 0.92), (X(330), 0.80)], 'park', n, upto=1)
        for i in range(0 if seated else 6): a, b = polar(0.9, i * 60); k.bolt((X(355), a, b), (-0.5, a, b), 0.17, 0.06, 'void', 'screw')
        if seated: k.turn([(X(470), 0.785), (X(328), 0.785)], 'park', 16, upto=2)
        else:
            k.turn([(X(612), 0), (X(612), 0.62), (X(606), 0.78), (X(368), 0.785)], 'round', 14)
            k.turn([(X(655), 0), (X(655), 0.42), (X(612), 0.42)], 'park', 8, upto=1)
            blades(k, 4, X(606), 0.72, 4.2, 2.35, 0.55, 0.09, 45)
            for i in range(4):
                with k.at((X(648), 0, 0), R('x', 90.0 * i)), k.inst('vane'): k.ext([(-0.35, 0.3), (0.35, 0.3), (0.2, 0.95), (-0.45, 0.95)], -0.04, 0.04, 'park', 'y', 0.0, upto=0)


def rocket_w(k, seated=False):
    """DM 32 class: 67 mm warhead with a stand-off nose, slim motor, six swing-out fins"""
    n = 22 if seated else 16; T = 11.3; k.par = dict(k.par, td=1.0 if seated else 0.6)
    with k.use(wear=0.7, rust=0.05):
        k.turn([(T - 11.6, 0.80), (T - 11.55, 0.90), (T - 10.9, 0.98), (T - 9.4, 1.30), (T - 9.2, 1.33), (T - 6.4, 1.33), (T - 6.0, 1.27), (T - 5.4, 1.20), (T - 1.0, 0.38)], 'black', n)
        k.turn([(T - 8.0, 1.32), (T - 7.96, 1.375), (T - 7.7, 1.375), (T - 7.66, 1.32)], 'yellow', n, upto=0)
        k.turn([(T - 1.05, 0.40), (T - 0.95, 0.42), (T - 0.15, 0.24), (T, 0.12), (T, 0)], 'steel', 12 if seated else 9, upto=2)
        k.turn([(T - 12.6 if seated else T - 21.2, 0.84), (T - 11.3, 0.84)], 'park', 16, upto=3)
        if not seated:
            k.turn([(T - 21.6, 0), (T - 21.6, 0.5), (T - 21.6, 0.70), (T - 21.1, 0.85)], 'park', 14); k.turn([(T - 21.66, 0), (T - 21.66, 0.45)], 'void', 10, upto=0)
            blades(k, 6, T - 18.6, 0.78, 3.0, 2.0, 0.7, 0.08)


def missile(k, r, L, west):
    """70 mm class guided missile in flight: seeker dome, control fins, body with joints, tail fins, nozzle"""
    a, b = L / 2, -L / 2; body = 'od' if west else 'mgrey'; k.par = dict(k.par, td=0.5)
    with k.use(wear=0.5, rust=0.0):
        k.turn([(a - 3.2, r * 0.80), (a - 2.4, r * 0.70), (a - 1.0, r * 0.52), (a - 0.3, r * 0.28), (a, 0)] if west else [(a - 2.2, r * 0.92), (a - 1.5, r * 0.80), (a - 0.7, r * 0.55), (a - 0.15, r * 0.22), (a, 0)], 'glass', 14)
        k.turn([(a - 6.4, r), (a - 3.6, r * 0.80), (a - 3.2, r * 0.80)] if west else [(a - 6.4, r), (a - 2.4, r * 0.95), (a - 2.2, r * 0.92)], 'steel', 14)
        k.turn([(b + 0.8, r * 0.985), (a - 26.0, r * 0.985), (a - 25.8, r), (a - 16.0, r), (a - 15.8, r * 0.98), (a - 15.4, r * 0.98), (a - 15.2, r), (a - 6.4, r)], body, 14)
        k.turn([(b, r * 0.62), (b, r * 0.92), (b + 0.8, r * 0.98)], 'park', 14); k.turn([(b + 2.4, 0), (b + 2.4, r * 0.30), (b, r * 0.62)], 'void', 14, upto=1)
        k.turn([(a - 17.6, r + 0.045), (a - 17.2, r + 0.045)], 'yellow', 14, upto=0)
        fins(k, 4 if west else 2, a - 10.0, a - 8.4, r, 1.15, 0.09, 45, 0.5, 'steel'); (fins(k, 4, b + 0.6, b + 4.4, r, 1.75, 0.10, 0, 0.6, 'steel') if west else blades(k, 4, b + 0.9, r * 0.9, 3.4, r + 2.1, 1.0, 0.10, 45, 'mgrey'))


# ---------------------------------------------------------------- cf_at_e
def at_e(k, loaded=True):
    """RPG-7 class: short front tube with the trigger group close behind the muzzle, optic block over the second grip, painted wooden guard with a
    fat front half, long plain bell with a big thin flange"""
    Z = BORE['at_e']; f, b = FRONT['at_e'], REAR['at_e']
    with k.at((0, 0, Z)):
        with k.use(wear=1.0, oil=0.45, rust=0.12, hand=0.12):
            k.turn([(-7.4, 1.2), (-2.7, 1.2), (-2.4, 0.97), (f - 0.35, 0.94), (f - 0.3, 1.0), (f - 0.05, 1.0), (f, 0.95), (f, 0.82)], 'blue', 24)
            with k.use(td=0.75): k.turn([(b, 1.86), (b, 2.58), (b + 0.12, 2.64), (b + 0.4, 2.60), (b + 0.5, 2.0), (b + 0.8, 1.94), (b + 7.3, 0.93), (b + 7.9, 0.90)], 'blue', 30)
            with k.use(td=0.3):
                k.turn([(b + 7.4, 0), (b + 7.4, 0.72), (b + 0.6, 1.76), (b, 1.86)], 'void', 24, upto=2)
                with only(k, loaded, False): k.turn([(f, 0.82), (f - 6.0, 0.80), (f - 6.0, 0)], 'void', 24, upto=2)
                with only(k, loaded, True): k.turn([(f, 0.82), (f - 1.2, 0.80), (f - 1.2, 0.7)], 'void', 24, upto=0)
        # the fat half of the guard fills the lower right of the holder's screen: its own chart, with twice the texels
        with k.use(gx=1.0, hand=0.4, seed=3.0, pore=0.30, td=0.8): k.turn([(-24.0, 0.86), (-23.85, 1.05), (-19.0, 1.08), (-17.6, 1.12), (-15.0, 1.42), (-13.8, 1.48), (-13.0, 1.48)], 'redwood', 30)
        with k.use(gx=1.0, hand=0.4, seed=3.0, pore=0.30, td=1.8): k.turn([(-13.0, 1.48), (-8.8, 1.48), (-7.6, 1.38), (-7.2, 1.16)], 'redwood', 30)
        for s in S: k.box(-23.0, s * 1.06 - 0.06, -0.04, -18.4, s * 1.06 + 0.055, 0.04, 'void', 0.0, 0, axis='x', upto=0)
        for x, r in ((-23.3, 1.07), (-17.9, 1.12), (-8.1, 1.44)): band(k, x, r, 0.45, 0.09, 'park', n=26)
        with k.use(td=1.5):          # folding open sights, both up
            band(k, f - 1.7, 0.95, 1.0, 0.12, 'park', screw=False); k.box(f - 2.3, -0.42, 0.95, f - 1.1, 0.42, 1.5, 'park', 0.08, 0, upto=1); k.box(f - 1.85, -0.14, 1.4, f - 1.55, 0.14, 2.6, 'park', 0.0, 0, axis='z', upto=1); k.rod((f - 1.7, 0, 2.5), (f - 1.7, 0, 3.0), 0.07, 'steel', n=5, upto=0)
            for s in S: k.pipe([(f - 1.7, s * 0.34, 2.3), (f - 1.7, s * 0.42, 2.85), (f - 1.7, s * 0.30, 3.2)], 0, 'park', steps=1, sec=G.rect(-0.16, -0.05, 0.16, 0.05), up=(1, 0, 0), upto=0)
            k.box(f - 1.88, -0.4, 2.2, f - 1.52, 0.4, 2.36, 'park', 0.0, 0, axis='y', upto=0)
            k.box(-3.9, -0.48, 1.1, -2.9, 0.48, 1.7, 'park', 0.08, 0, upto=1); k.ext([(-0.42, 1.6), (0.42, 1.6), (0.42, 3.1), (0.12, 3.1), (0.12, 2.85), (-0.12, 2.85), (-0.12, 3.1), (-0.42, 3.1)], -3.55, -3.38, 'park', 'x', 0.03, upto=1); k.box(-3.62, -0.6, 2.2, -3.25, 0.6, 2.5, 'steel', 0.0, 0, axis='y', upto=0)
    with k.use(wear=1.1, oil=0.4, rust=0.12):
        k.ext(G.rounded([(-1.9, 1.75), (1.3, 1.6), (2.0, 2.2), (2.0, 2.75), (3.6, 2.75), (3.6, 3.1), (2.0, 3.35), (2.0, Z - 0.75), (-1.7, Z - 0.75), (-2.2, 3.0)], 0.22, 2), -0.55, 0.55, 'parkm', 'y', 0.12)
        k.ext(G.rounded([(-2.9, 2.9), (-2.1, 2.7), (-2.1, 3.4), (-2.6, 3.5), (-3.1, 3.7), (-3.2, 3.4)], 0.1, 1), -0.17, 0.17, 'steel', 'y', 0.0, upto=1); k.rod((-1.2, -0.66, 2.5), (-1.2, 0.66, 2.5), 0.17, 'steel', n=7, upto=0)
        for x, z in ((0.4, 3.4), (1.4, 2.6), (-1.4, 3.5)): k.bolt((x, 0.53, z), (0, 1, 0), 0.2, 0.08, 'steel', 'screw'); k.bolt((x, -0.53, z), (0, -1, 0), 0.2, 0.08, 'steel', 'screw')
        k.ext(G.rounded([(-3.6, 2.45), (-2.15, 2.45), (-2.15, Z - 1.0), (-3.6, Z - 1.0)], 0.12, 1), -0.42, 0.42, 'park', 'y', 0.06, upto=2); k.ext(G.rounded([(-5.05, 3.12), (-3.42, 2.66), (-3.30, Z - 0.9), (-5.05, Z - 0.9)], 0.10, 1), -0.67, 0.67, 'park', 'y', 0.10, upto=2); trigger(k, -4.10, 2.55, 0.55, 1.9); band(k, 0.4, 0.95, 0.6, 0.14, 'park', z=Z, screw=False)
    with k.use(gx=0.3, gz=1.0, hand=0.7, seed=5.0, td=1.4): pistol_grip(k, 1.66, -2.2, 'redwood', 0.50, 0.65)
    with k.at((-4.80, 0, 1.00)), k.use(gx=0.3, gz=1.0, hand=0.7, seed=8.0, td=1.2): pistol_grip(k, 2.80, -2.3, 'redwood', 0.60, 0.80)
    # optic on its left side rail
    with k.at((-4.6, 0, 0)), k.use(td=1.7, wear=0.9, oil=0.15, rust=0.03):
        k.box(-2.4, 1.0, Z + 0.1, 2.0, 1.6, Z + 0.9, 'park', 0.1, 0.12, axis='x', upto=1); k.ext(G.rounded([(-1.6, Z + 0.3), (1.4, Z + 0.3), (1.2, Z + 2.0), (-1.2, Z + 2.0)], 0.25, 2), 1.5, 2.0, 'park', 'y', 0.1, upto=1)
        k.pipe([(0.6, 1.95, Z + 0.6), (0.6, 2.4, Z + 0.6), (-1.5, 2.45, Z + 0.4)], 0.13, 'steel', 5, steps=1, upto=0)
        c = (0, 2.25, Z + 2.55)
        k.ext(G.rounded([(-2.3, Z + 1.75), (0.7, Z + 1.75), (1.2, Z + 2.2), (1.2, Z + 3.2), (0.7, Z + 3.5), (-1.9, Z + 3.5), (-2.3, Z + 3.1)], 0.3, 2), 1.45, 3.05, 'park', 'y', 0.18)
        k.turn([(1.1, 0.62), (2.9, 0.62), (3.0, 0.70), (4.1, 0.70), (4.2, 0.62), (4.2, 0.54)], 'park', 18, c=c, upto=2); k.turn([(4.2, 0.55), (3.8, 0.5), (3.79, 0)], 'glass', 14, c=c, upto=1)
        k.turn([(-5.2, 0.74), (-5.2, 0.90), (-3.6, 0.72), (-2.2, 0.62)], 'rubber', 28, c=c, upto=2); k.turn([(-4.2, 0.56), (-5.2, 0.74)], 'black', 28, c=c, upto=1); k.turn([(-4.21, 0), (-4.21, 0.58)], 'lens', 24, c=c, upto=1)
        with k.far(2): k.turn([(4.22, 0.7), (4.22, 0)], 'black', 12, c=c, upto=2); k.turn([(-5.22, 0), (-5.22, 0.88)], 'black', 12, c=c, upto=2)
        k.turn([(Z + 3.4, 0.5), (Z + 3.9, 0.45), (Z + 3.9, 0)], 'black', 14, axis='z', c=(-0.6, 2.25, 0), upto=1); k.turn([(2.95, 0.42), (3.5, 0.38), (3.5, 0)], 'black', 12, axis='y', c=(-0.7, 0, Z + 2.6), upto=1); k.box(-1.95, 3.03, Z + 2.0, -1.25, 3.1, Z + 2.4, 'plate', 0, 0, axis='y', upto=0)
    swivel(k, (f - 1.2, -1.0, Z), (0, -1, -0.3)); swivel(k, (-24.3, -0.95, Z), (0, -1, -0.3))
    with slung(k, loaded), k.use(td=0.6): strap(k, [(f - 1.2, -1.8, Z - 0.3), (0.0, -2.0, Z - 3.6), (-9.0, -2.1, Z - 5.8), (-18.0, -2.0, Z - 3.8), (-24.3, -1.75, Z - 0.3)], steps=3); buckle(k, (0.0, -2.0, Z - 3.6), (1.0, 0.02, 0.27))
    with only(k, loaded, True):
        with k.at((SEAT['at_e'], 0, Z)): rocket_e(k, True)


# ---------------------------------------------------------------- cf_at_w
def at_w(k, loaded=True):
    """Panzerfaust 44 class: slim tube, upright telescope well forward, wide trigger loop, fat black guard behind the grip, rod with a small shoulder
    pad, short flared rear end"""
    Z = BORE['at_w']; f, b = FRONT['at_w'], REAR['at_w']
    with k.at((0, 0, Z)):
        with k.use(wear=0.5, rust=0.0):
            k.turn([(-1.0, 1.0), (f - 0.6, 1.0), (f - 0.55, 1.34), (f - 0.2, 1.36), (f, 1.25), (f, 0.90)], 'od', 26)
            with k.use(td=2.1): k.turn([(-14.6, 1.0), (-6.6, 1.0)], 'od', 26)          # this stretch and its lettering lie 8 to 14 u from the holder's eye
            with k.use(td=0.8): k.turn([(b + 1.6, 1.0), (-14.6, 1.0)], 'od', 26); k.turn([(b, 1.55), (b, 1.95), (b + 0.15, 2.0), (b + 0.45, 1.95), (b + 1.45, 1.16), (b + 1.6, 1.0)], 'od', 28)
            with k.use(td=0.3):
                k.turn([(b + 3.5, 0), (b + 3.5, 0.86), (b + 1.5, 0.92), (b, 1.55)], 'void', 26, upto=2)
                with only(k, loaded, False): k.turn([(f, 0.90), (f - 6.0, 0.88), (f - 6.0, 0)], 'void', 24, upto=2)
                with only(k, loaded, True): k.turn([(f, 0.90), (f - 1.2, 0.88), (f - 1.2, 0.8)], 'void', 24, upto=0)
        with k.use(grain=0.2, hand=0.35, wear=0.45, dust=0.5, seam=0.9, td=1.4):          # moulded guard: a groove near either end, a parting line along the top
            k.turn([(-7.3, 0), (-7.3, 1.45), (-7.1, 1.62), (-6.35, 1.62), (-6.2, 1.55), (-6.05, 1.62), (-1.45, 1.62), (-1.3, 1.55), (-1.15, 1.62), (-0.4, 1.62), (-0.2, 1.45), (-0.2, 0)], 'polym', 26, c=(0, 0, -0.42))
        for x in (-7.0, -0.5): k.turn([(x - 0.2, 1.61), (x, 1.70), (x + 0.2, 1.61)], 'park', 26, c=(0, 0, -0.42), upto=0)
        band(k, 1.7, 1.0, 0.7, 0.12, 'park'); band(k, 5.2, 1.0, 1.3, 0.12, 'park', screw=False); band(k, b + 3.0, 1.0, 0.6, 0.1, 'park', screw=False)
    with k.use(wear=0.36, oil=0.3, rust=0.0, hand=0.15, td=1.3):
        # trigger housing, rod and shoulder pad
        k.ext(G.rounded([(-6.2, 1.9), (-4.6, 1.25), (0.8, 1.1), (1.9, 1.7), (1.9, 3.3), (2.2, 4.1), (0.4, 4.1), (-0.4, 3.2), (-6.2, 3.0)], 0.25, 2), -0.62, 0.62, 'od', 'y', 0.14)
        for s in S: k.ext(G.rounded([(-5.2, 2.0), (-0.8, 1.7), (-0.8, 2.6), (-5.2, 2.6)], 0.15, 1), s * 0.58, s * 0.70, 'od', 'y', 0.0, upto=0)
        k.rod((-6.0, 0, 2.45), (-8.7, 0, 2.45), 0.24, 'steel', n=10, upto=2); k.turn([(-7.1, 0.24), (-7.05, 0.40), (-6.3, 0.40), (-6.25, 0.24)], 'steel', 12, c=(0, 0, 2.45), upto=0)
        k.pipe([(0.7, 0, 0.0), (1.7, 0, -0.4), (3.2, 0, -0.4), (4.2, 0, 0.3), (4.5, 0, 1.7), (4.4, 0, 3.2), (3.4, 0, 4.05), (2.0, 0, 4.05)], 0, 'od', steps=3, sec=G.rect(-0.28, -0.07, 0.28, 0.07), up=(0, 1, 0), upto=2); k.pipe([(2.15, 0, 3.4), (2.05, 0, 2.2), (1.95, 0, 1.2), (2.0, 0, 0.4), (2.2, 0, -0.2)], 0, 'steel', steps=2, sec=G.rounded(G.rect(-0.2, -0.13, 0.2, 0.13), 0.08, 1), up=(0, 1, 0), upto=1)
        k.rod((0.6, -0.6, 3.5), (0.6, -1.5, 3.5), 0.22, 'steel', n=9, bev=0.05, upto=1); k.box(0.3, -1.45, 3.35, 2.2, -1.2, 3.65, 'steel', 0.05, 0, axis='x', upto=1); k.turn([(0.6, 0.36), (0.85, 0.34), (0.85, 0)], 'red', 12, axis='y', c=(-2.4, 0, 2.9), upto=0)
        for x, z in ((1.3, 2.4), (-5.6, 2.4)): k.bolt((x, 0.6, z), (0, 1, 0), 0.2, 0.07, 'steel', 'screw'); k.bolt((x, -0.6, z), (0, -1, 0), 0.2, 0.07, 'steel', 'screw')
    k.ext(G.rounded([(-8.5, 0.5), (-9.0, 0.4), (-9.35, 1.5), (-9.4, 2.5), (-9.1, 3.7), (-8.7, 4.1), (-8.3, 3.9), (-8.55, 2.9), (-8.6, 1.8)], 0.22, 1), -1.05, 1.05, 'rubber', 'y', 0.30, upto=2)
    with k.use(wear=0.9, hand=0.3, grain=0.35):
        pistol_grip(k, 1.08, -2.3, 'polym', 0.58, 0.80, 0.34)
        k.box(10.7, -0.62, Z - 1.9, 12.4, 0.62, Z - 0.8, 'park', 0.12, 0.2, axis='x', upto=1)
        with k.at((11.3, 0, 0)): k.ext(G.rounded(G.rect(-0.61, -0.49, 0.61, 0.49), 0.3, 3), -2.0, Z - 1.75, 'polym', 'z', 0.14, upto=2); [k.box(-0.42, s * 0.49 - 0.03, z, 0.42, s * 0.49 + 0.05, z + 0.1, 'polym', 0.0, 0, axis='x', upto=0) for s in S for z in (-1.4, -0.7, 0.0, 0.7)]
    with k.use(td=1.7, wear=0.9, rust=0.03, oil=0.1):
        k.ext(G.rounded([(4.5, Z + 0.4), (5.9, Z + 0.4), (6.1, Z + 1.4), (5.7, Z + 2.7), (4.3, Z + 2.7), (4.0, Z + 1.4)], 0.2, 2), 0.9, 1.55, 'park', 'y', 0.12, upto=2); k.turn([(1.5, 0.52), (1.95, 0.52), (2.05, 0.42), (2.05, 0)], 'black', 14, axis='y', c=(5.1, 0, Z + 1.35), upto=1)
        k.box(4.2, 0.95, Z + 0.7, 6.0, 1.3, Z + 1.0, 'steel', 0.05, 0, axis='x', upto=0)
        c = (0, 1.5, Z + 3.15); scope_tube(k, 2.9, 6.6, 0.58, c, 1.9)
        for x in (4.2, 5.8): k.turn([(x - 0.2, 0.52), (x - 0.2, 0.72), (x + 0.2, 0.72), (x + 0.2, 0.52)], 'steel', 14, c=c, upto=1)
        k.turn([(Z + 3.6, 0.36), (Z + 4.0, 0.34), (Z + 4.0, 0)], 'black', 12, axis='z', c=(5.0, 1.5, 0), upto=1)
        # open sights on the tube: ring post ahead, notch behind
        band(k, 10.6, 1.0, 0.6, 0.12, 'park', screw=False, z=Z); k.box(10.4, -0.13, Z + 1.05, 10.8, 0.13, Z + 1.9, 'park', 0.0, 0, axis='z', upto=1)
        with k.at((10.6, 0, Z + 2.35), R('z', 90)): k.torus(0.45, 0.07, 'park', 'y', n=16, m=(4, 3, 3, 3)[k.lod], upto=1)
        k.rod((10.6, 0, Z + 1.85), (10.6, 0, Z + 2.35), 0.05, 'steel', n=4, upto=0)
    swivel(k, (f - 1.2, -1.0, Z), (0, -1, -0.3)); swivel(k, (b + 3.0, -1.0, Z), (0, -1, -0.3))
    with slung(k, loaded), k.use(td=0.6): strap(k, [(f - 1.2, -1.8, Z - 0.3), (7.0, -2.1, Z - 3.8), (-3.0, -2.2, Z - 6.2), (-11.0, -2.1, Z - 4.6), (b + 3.0, -1.8, Z - 0.3)], steps=3); buckle(k, (7.0, -2.1, Z - 3.8), (1.0, 0.02, 0.33))
    with only(k, loaded, True):
        with k.at((SEAT['at_w'], 0, Z)): rocket_w(k, True)


# ---------------------------------------------------------------- cf_aa_msl_w
def msl_w(k, loaded=True):
    """Stinger class: thick front end, deep gripstock box with the upright battery can behind it, pistol grip a third back, slim rear tube with a wide
    flange, raised sight, slotted aerial panel standing on the right"""
    Z = BORE['msl_w']; f, b = FRONT['msl_w'], REAR['msl_w']
    with k.at((0, 0, Z)):
        with k.use(wear=0.7, rust=0.0, hand=0.1):
            with k.use(td=0.8): k.turn([(b + 2.4, 1.46), (-14.0, 1.46)], 'alu', 26); k.turn([(b, 1.42), (b, 2.34), (b + 0.12, 2.44), (b + 0.6, 2.44), (b + 0.75, 2.3), (b + 1.0, 1.85), (b + 1.8, 1.62), (b + 2.4, 1.46)], 'alu', 30)
            with k.use(td=1.8): k.turn([(-14.0, 1.46), (-3.75, 1.46)], 'alu', 26)          # beside the holder's eye
            k.turn([(-3.75, 1.45), (-3.7, 1.68), (-3.55, 1.78), (f - 3.3, 1.78)], 'alu', 26)
            k.turn([(-13.5, 1.44), (-13.48, 1.50), (-13.0, 1.50), (-12.98, 1.44)], 'yellow', 26, upto=1)          # ring of a live round
            k.turn([(f - 3.3, 1.78), (f - 3.2, 1.97), (f - 0.25, 1.97), (f, 1.84), (f, 1.56)], 'alu', 28)
            for a in (30, 90, 150, 210, 270, 330): p = polar(1.95, a); k.bolt((f - 0.9, *p), (0, *p), 0.18, 0.07, 'steel', 'screw')
        with only(k, loaded, True): k.turn([(f, 1.56), (f - 0.4, 1.52), (f - 0.3, 0.9), (f - 0.25, 0)], 'seal', 24, upto=2); k.turn([(b + 0.5, 0), (b + 0.4, 1.2), (b, 1.42)], 'black', 24, upto=2)
        with only(k, loaded, False), k.use(td=0.3): k.turn([(f, 1.56), (f - 8.0, 1.5), (f - 8.0, 0)], 'void', 24, upto=2); k.turn([(b + 8.0, 0), (b + 8.0, 1.38), (b, 1.42)], 'void', 24, upto=2)
        for x in (f - 4.6, -34.8): band(k, x, 1.78 if x > 0 else 1.46, 0.8, 0.12, 'park', screw=False)
        band(k, -4.35, 1.46, 0.8, 0.12, 'park', screw=False)
        k.turn([(1.7, 0.5), (2.0, 0.5), (2.1, 0.4), (2.1, 0)], 'steel', 14, axis='y', c=(0.6, 0, 0.5), upto=1)
    with k.use(wear=0.85, rust=0.0, hand=0.12):
        # gripstock box, battery can
        k.ext(G.rounded([(15.6, 3.7), (15.6, 1.30), (7.4, 1.30), (6.9, 0.6), (3.3, 0.6), (3.3, 3.7)], [0.2, 0.4, 0.2, 0.2, 0.3, 0.2], 2), -0.95, 0.95, 'alu', 'y', 0.2)
        for s in S: k.ext(G.rounded([(14.8, 2.9), (14.8, 1.8), (12.9, 1.8), (12.9, 2.9)], 0.2, 1), s * 0.90, s * 1.04, 'polym', 'y', 0.0, upto=1); k.ext(G.rounded([(11.6, 2.9), (11.6, 1.8), (7.6, 1.8), (7.6, 2.9)], 0.2, 1), s * 0.90, s * 1.02, 'alu', 'y', 0.0, upto=0)
        k.turn([(-0.40, 0), (-0.40, 1.35), (-0.20, 1.6), (0.6, 1.6), (0.65, 1.5), (2.4, 1.5), (2.6, 1.3)], 'alu', 26, axis='z', c=(5.0, 0, 0)); k.turn([(1.2, 1.48), (1.22, 1.54), (1.5, 1.54), (1.52, 1.48)], 'red', 24, axis='z', c=(5.0, 0, 0), upto=0)
        for x, z in ((14.9, 3.2), (3.4, 3.2), (11.9, 3.2)): k.bolt((x, 0.93, z), (0, 1, 0), 0.2, 0.08, 'steel', 'screw'); k.bolt((x, -0.93, z), (0, -1, 0), 0.2, 0.08, 'steel', 'screw')
    with k.use(wear=0.8, hand=0.3, grain=0.35, rust=0.0):
        k.ext(G.rounded([(-3.2, 2.9), (-1.6, 1.7), (3.0, 1.6), (3.0, 3.7), (-3.2, 3.7)], 0.3, 2), -0.8, 0.8, 'polym', 'y', 0.16); trigger(k, 0.8, 1.7, 0.6, 2.3, 'polym'); pistol_grip(k, 1.8, -2.4, 'polym', 0.64, 0.84, 0.24)
        k.box(-1.6, 0.75, 2.2, 0.6, 1.1, 2.8, 'black', 0.1, 0, axis='x', upto=1); k.turn([(-1.1, 0), (-1.1, 0.34), (-0.8, 0.36)], 'red', 10, axis='y', c=(-2.0, 0, 3.1), upto=0)
    with k.use(td=1.6, wear=0.9, rust=0.0):
        # sight: long base on the tube, raised frame, range ring ahead, peep behind
        k.ext(G.rounded([(-2.4, Z + 1.2), (12.4, Z + 1.2), (12.4, Z + 1.9), (11.6, Z + 2.3), (-1.6, Z + 2.3), (-2.4, Z + 1.9)], 0.2, 1), 0.3, 1.75, 'polym', 'y', 0.15, upto=2); k.rod((2.0, 1.85, Z + 2.2), (5.6, 1.85, Z + 2.2), 0.24, 'steel', n=8, bev=0.05, upto=1)
        k.ext(G.rounded([(-3.0, Z + 2.65), (10.6, Z + 2.65), (10.6, Z + 3.0), (-3.0, Z + 3.1)], 0.1, 1), 1.55, 1.95, 'park', 'y', 0.06, upto=2); k.ext([(2.4, Z + 2.2), (5.2, Z + 2.2), (5.8, Z + 2.75), (1.8, Z + 2.75)], 1.6, 1.9, 'park', 'y', 0.0, upto=1)
        for z in (Z + 2.8, Z + 5.1): k.box(9.9, 0.55, z - 0.1, 10.4, 3.0, z + 0.1, 'park', 0.04, 0, axis='y', upto=1)
        for y in (0.6, 2.95): k.box(9.9, y - 0.09, Z + 2.75, 10.4, y + 0.09, Z + 5.15, 'park', 0.04, 0, axis='z', upto=1)
        with k.at((10.15, 1.78, Z + 3.95), R('z', 90)): k.torus(0.42, 0.06, 'park', 'y', n=18, m=(4, 3, 3, 3)[k.lod], upto=0)
        for y in (1.36, 2.2): k.rod((10.15, y, Z + 3.95), (10.15, 0.6 if y < 1.7 else 2.95, Z + 3.95), 0.05, 'park', n=4, upto=0)
        k.box(-2.9, 1.5, Z + 2.9, -2.5, 2.06, Z + 3.6, 'park', 0.05, 0, axis='z', upto=1); k.turn([(-3.0, 0.17), (-3.0, 0.42), (-2.7, 0.42), (-2.7, 0.17)], 'black', 24, c=(0, 1.78, Z + 3.95), upto=1); k.turn([(-2.7, 0.17), (-3.0, 0.17)], 'black', 24, c=(0, 1.78, Z + 3.95), upto=0)
        # friend-or-foe aerial: slotted panel standing on its hinge box
        k.box(3.6, -1.93, Z + 0.7, 14.0, -1.2, Z + 1.9, 'alu', 0.15, 0, axis='x', upto=2)
        with worn(k, loaded), k.use(td=0.6):
            k.box(3.3, -1.75, Z + 1.9, 14.3, -1.5, Z + 8.0, 'alu', 0.06, 0, axis='z', upto=2); k.box(3.2, -1.82, Z + 7.7, 14.4, -1.43, Z + 8.1, 'alu', 0.0, 0, axis='x', upto=0)
            for i in range(7):
                for s in (-1.79, -1.52): k.box(5.0 + i * 1.25, s, Z + 3.2, 5.45 + i * 1.25, s + 0.06, Z + 6.9, 'void', 0.0, 0, axis='z', upto=1)
    swivel(k, (f - 4.6, -0.9, Z - 1.7), (0, -0.4, -1)); swivel(k, (-34.8, -0.8, Z - 1.35), (0, -0.4, -1))
    with slung(k, loaded), k.use(td=0.5): strap(k, [(f - 4.6, -1.5, Z - 2.7), (6.0, -2.3, Z - 6.6), (-8.0, -2.5, Z - 9.0), (-22.0, -2.3, Z - 7.2), (-34.8, -1.2, Z - 2.3)], 1.2); buckle(k, (6.0, -2.3, Z - 6.6), (1.0, 0.03, 0.27), 1.2)


# ---------------------------------------------------------------- cf_aa_msl_e
def msl_e(k, loaded=True):
    """Strela-2M class: flared nose, battery can lying forward under the tube, trigger group at its rear end, big electronics body behind the grip,
    two flip-up sights on the left"""
    Z = BORE['msl_e']; f, b = FRONT['msl_e'], REAR['msl_e']
    with k.at((0, 0, Z)):
        with k.use(wear=0.45, rust=0.0, hand=0.1):
            with k.use(td=0.8): k.turn([(b + 1.5, 1.50), (-14.0, 1.50)], 'od', 28)
            with k.use(td=1.7): k.turn([(-14.0, 1.50), (0.4, 1.50)], 'od', 28)          # beside the holder's eye
            with k.use(wear=0.16): k.turn([(0.4, 1.49), (0.45, 1.60), (0.6, 1.68), (f - 7.4, 1.68), (f - 5.6, 2.08), (f - 1.0, 2.12)], 'od', 28)
            k.turn([(f - 1.0, 2.10), (f - 0.9, 2.26), (f - 0.25, 2.26), (f, 2.1), (f, 1.72)], 'black', 28); k.turn([(b, 1.40), (b, 1.80), (b + 0.2, 1.88), (b + 1.3, 1.88), (b + 1.5, 1.50)], 'park', 26)
        with only(k, loaded, True): k.turn([(f, 1.72), (f - 0.3, 1.66), (f - 0.15, 0.9), (f - 0.1, 0)], 'fibre', 24, upto=2); k.turn([(b + 0.4, 0), (b + 0.25, 1.1), (b, 1.40)], 'black', 24, upto=2)
        with only(k, loaded, False), k.use(td=0.3): k.turn([(f, 1.72), (f - 8.0, 1.44), (f - 8.0, 0)], 'void', 24, upto=2); k.turn([(b + 9.0, 0), (b + 9.0, 1.38), (b, 1.40)], 'void', 24, upto=2)
        for x, r in ((f - 7.9, 1.69), (-3.2, 1.51), (-15.0, 1.51), (-33.0, 1.51)): band(k, x, r, 0.7, 0.10, 'park')
    with k.use(wear=0.32, hand=0.12, rust=0.0):
        # battery can with its forward plug, saddle to the tube
        c = (0, 0, Z - 2.75); k.turn([(8.6, 0), (8.6, 0.8), (9.0, 0.85), (9.1, 1.05), (9.4, 1.16), (13.2, 1.16), (13.5, 1.0), (13.6, 0.62), (14.0, 0.45), (15.6, 0.42), (15.7, 0.66), (16.3, 0.66), (16.4, 0.3), (16.4, 0)], 'od', 26, c=c)
        k.turn([(14.3, 0.40), (14.32, 0.50), (14.8, 0.50), (14.82, 0.40)], 'black', 16, c=c, upto=0); k.torus(0.55, 0.07, 'steel', 'y', (9.4, -0.2, Z - 4.45), n=14, m=(4, 3, 3, 3)[k.lod], upto=0)
        k.ext(G.rounded([(1.8, 2.1), (9.0, 0.9), (9.0, 2.9), (7.4, 3.7), (1.8, 3.7)], 0.25, 2), -0.85, 0.85, 'od', 'y', 0.18, upto=2); k.box(9.4, -0.6, Z - 1.9, 12.6, 0.6, Z - 1.5, 'od', 0.12, 0, axis='x', upto=1)
        # trigger group and the electronics body behind it
        k.ext(G.rounded([(-2.6, 2.4), (-1.6, 1.7), (0.9, 1.4), (1.4, 1.0), (3.1, 1.0), (3.1, 3.8), (-2.6, 3.8)], 0.2, 2), -0.62, 0.62, 'park', 'y', 0.12); trigger(k, 1.2, 1.25, 0.55, 2.0, back=0.75)
        k.ext(G.rounded([(-2.2, 3.9), (-2.4, 2.9), (-5.2, 0.0), (-10.0, 0.15), (-11.9, 3.9)], [0.2, 0.3, 0.4, 0.4, 0.2], 2), -1.05, 1.05, 'od', 'y', 0.2)
        for s in S:
            k.turn([(0, 0.85), (0.12, 0.85), (0.16, 0.7), (0.16, 0)] if s > 0 else [(-0.16, 0), (-0.16, 0.7), (-0.12, 0.85), (0, 0.85)], 'od', 18, axis='y', c=(-8.3, s * 1.03, 2.6), upto=1); [k.box(-8.9, s * 1.17 - (0.03 if s > 0 else 0.09), 2.1 + 0.32 * i, -7.7, s * 1.17 + (0.09 if s > 0 else 0.03), 2.24 + 0.32 * i, 'void', 0, 0, axis='x', upto=0) for i in range(4)]
            k.bolt((-10.0, s * 1.03, 2.9), (0, s, 0), 0.42, 0.18, 'black', 'screw'); k.bolt((-3.6, s * 1.03, 3.3), (0, s, 0), 0.2, 0.08, 'steel', 'screw'); k.bolt((-10.9, s * 1.03, 3.5), (0, s, 0), 0.2, 0.08, 'steel', 'screw')
        k.box(-6.6, 1.0, 1.0, -4.9, 1.1, 2.0, 'plate', 0.02, 0, axis='y', upto=0)
        k.pipe([(-2.8, -0.9, 3.4), (-1.4, -1.5, 3.2), (2.4, -1.4, 2.7), (4.4, -0.8, 2.6)], 0.2, 'black', 6, steps=2, upto=1)
    with k.use(hand=0.4, wear=0.22, rust=0.0): pistol_grip(k, 1.52, -2.3, 'od', 0.60, 0.80, 0.26)
    with k.use(td=1.6):
        for x in (f - 5.0, 0.8): zb = Z + (1.55 if x > 5 else 1.0); k.box(x - 0.7, 1.0, zb - 0.3, x + 0.7, 1.9, zb + 0.5, 'park', 0.1, 0, axis='x', upto=1); k.ext([(1.36, zb + 0.4), (1.94, zb + 0.4), (1.80, Z + (2.95 if x > 5 else 3.2)), (1.50, Z + (2.95 if x > 5 else 3.2))], x - 0.13, x + 0.13, 'park', 'x', 0.05, upto=1); k.box(x - 0.24, 1.56, zb + 0.3, x + 0.24, 1.74, Z + (2.5 if x > 5 else 2.75), 'steel', 0.06, 0, axis='z', upto=0); k.bolt((x - 0.7, 1.45, zb + 0.1), (-1, 0, 0), 0.17, 0.07, 'steel', 'screw'); k.rod((x - 0.8, 1.7, zb + 0.4), (x + 0.8, 1.7, zb + 0.4), 0.13, 'steel', n=6, upto=0)
        with k.at((f - 5.0, 1.65, Z + 3.6), R('z', 90)): k.torus(0.75, 0.09, 'park', 'y', n=20, m=(5, 4, 3, 3)[k.lod], upto=1)
        k.rod((f - 5.0, 1.65, Z + 2.9), (f - 5.0, 1.65, Z + 3.6), 0.06, 'park', n=5, upto=0)
        k.turn([(0.6, 0.17), (0.6, 0.48), (0.85, 0.48), (0.85, 0.17)], 'park', 24, c=(0, 1.65, Z + 3.6), upto=1); k.turn([(0.85, 0.17), (0.6, 0.17)], 'black', 24, c=(0, 1.65, Z + 3.6), upto=0)
        k.box(f - 6.6, 1.35, Z + 1.35, f - 5.8, 1.85, Z + 1.95, 'red', 0.1, 0, axis='x', upto=0)          # lock lamp
    swivel(k, (-3.2, -1.0, Z - 1.2), (0, -0.5, -1)); swivel(k, (-33.0, -1.0, Z - 1.2), (0, -0.5, -1))
    with slung(k, loaded), k.use(td=0.5): strap(k, [(-3.2, -1.5, Z - 2.1), (-9.0, -2.2, Z - 5.6), (-18.0, -2.4, Z - 7.4), (-26.0, -2.1, Z - 5.4), (-33.0, -1.5, Z - 2.1)], 1.2); buckle(k, (-9.0, -2.2, Z - 5.6), (1.0, 0.08, 0.36), 1.2)


# ---------------------------------------------------------------- the rack
LEAN = 9.0; SLOTS = (-18.0, -6.0, 6.0, 18.0); CUP = (5.0, 0.0, 6.2)          # a slot's foot in the leaning frame: x, y, z of the tube's rear end


def rack(k):
    """open stand for four tubes, muzzles up: angle-iron frame leaning back on two struts, a foot tray with cups, a notched rest"""
    with k.use(wear=1.1, rust=0.7, mud=3.5):
        for y in (-25.0, 25.0):
            k.box(-9.5, y - 1.0, 0.0, 12.5, y + 1.0, 0.45, 'od', 0.1, 0, axis='x', upto=2); k.box(-9.45, y + (0.65 if y > 0 else -1.08), 0.3, 12.45, y + (1.08 if y > 0 else -0.65), 2.4, 'od', 0.08, 0, axis='x', upto=1)
            for x in (-7.5, 10.5): k.bolt((x, y, 0.4), (0, 0, 1), 0.55, 0.4, 'steel', 'hex')
    with k.at((0, 0, 0), R('y', -LEAN)):
        with k.use(wear=1.1, rust=0.6):
            for y in (-25.0, 25.0):
                s = np.sign(y); k.box(-1.2, y - 1.0, 1.0, -0.8, y + 1.0, 45.0, 'od', 0.06, 0, axis='z', upto=3); k.box(-1.14, y + (0.6 if s > 0 else -1.12), 1.1, 1.0, y + (1.12 if s > 0 else -0.6), 44.9, 'od', 0.06, 0, axis='z', upto=2)
                for z in (4.6, 36.2, 43.4): k.bolt((-0.8, y - 0.1 * s, z), (1, 0, 0), 0.42, 0.3, 'steel', 'hex')
            k.box(-1.26, -25.9, 43.6, -0.74, 25.9, 45.6, 'od', 0.06, 0, axis='y', upto=2); k.box(-1.1, -25.8, 45.2, 0.8, 25.8, 45.7, 'od', 0.06, 0, axis='y', upto=2)
        with k.use(gx=0.0, gy=1.0, seed=2.0, wear=1.0): k.box(-0.8, -24.8, 3.0, 9.8, 24.8, 4.2, 'crate', 0.15, 0.2, axis='y', upto=3)
        with k.use(gx=0.0, gy=1.0, seed=4.0): k.box(9.0, -24.8, 4.1, 9.9, 24.8, 7.0, 'crate', 0.15, 0.2, axis='y', upto=2)
        # notched rest: one board, four half-round notches lined with felt
        p = [(-0.8, -24.8), (3.0, -24.8)]; r = 2.55
        for y in SLOTS: p += [(3.0, y - r)] + [(3.0 - r * np.cos(q) * 0.9, y + r * np.sin(q)) for q in np.radians(np.linspace(-90, 90, 7))[1:-1]] + [(3.0, y + r)]
        p += [(3.0, 24.8), (-0.8, 24.8)]
        with k.use(gx=0.0, gy=1.0, seed=6.0): k.ext(p, 35.2, 37.2, 'crate', 'z', 0.12, upto=2, lo=[(-0.8, -24.8), (2.0, -24.8), (2.0, 24.8), (-0.8, 24.8)])
        for y in SLOTS:
            with k.at((0, y, 0)), k.inst('slot'):
                k.turn([(4.1, 3.4), (4.3, 3.5), (6.6, 3.5), (6.8, 3.4), (6.8, 3.1), (5.4, 3.0), (5.4, 0)], 'rubber', 18, axis='z', c=(CUP[0], 0, 0), upto=1)
                k.pipe([(3.0, -2.5, 36.2), (4.6, -2.3, 36.1), (6.5, -1.6, 35.9), (7.15, 0, 35.8), (6.5, 1.6, 35.9), (4.6, 2.3, 36.1), (3.0, 2.5, 36.2)], 0, 'sling', steps=3, sec=G.rect(-0.55, -0.06, 0.55, 0.06), up=(0, 0, 1), upto=1)
                k.box(6.9, -0.8, 35.1, 7.4, 0.8, 36.5, 'steel', 0.08, 0.1, axis='y', upto=0)
                for s in S: k.bolt((3.0, s * 3.2, 36.2), (1, 0, 0), 0.3, 0.2, 'steel', 'screw')
        # number board
        with k.use(gx=0.0, gy=1.0, seed=9.0): k.box(-0.8, -10.0, 39.9, 0.1, 10.0, 44.4, 'crate', 0.1, 0.1, axis='y', upto=1)
    with k.use(wear=1.1, rust=0.7):
        for y in (-25.0, 25.0): k.rod((-9.0, y * 0.985, 1.2), (-6.4, y * 0.985, 34.0), 0.65, 'od', n=8, upto=2)
        k.rod((-7.9, -24.6, 15.0), (-7.9, 24.6, 15.0), 0.5, 'od', n=7, caps=False, upto=2)


def slot_pose(name, i):
    """place of launcher `name` in slot i of the rack: (origin, 3 x 3 matrix with its forward, left and up as columns)"""
    A = R('y', -LEAN); f = A @ np.array([0, 0, 1.0]); up = A @ np.array([-1.0, 0, 0]); M = np.stack([f, np.cross(up, f), up], 1)
    foot = A @ np.array([CUP[0], SLOTS[i], 5.5]); return foot - M @ np.array([REAR[name], 0, BORE[name]]), M


# ---------------------------------------------------------------- lettering (all invented)
WHITE = (0.70, 0.69, 0.62); YELL = (0.70, 0.56, 0.16); BLACK = (0.05, 0.05, 0.045)


def around_text(r, z, el, x0, x1, hs, lines, color, sides=(-1, 1)):
    """lines on a round body of radius r (axis at height z), el degrees above the horizontal, on both flanks"""
    v = sum(hs) * 1.45; out = []
    for s in sides:
        q = np.radians(el); n = np.array([0, s * np.cos(q), np.sin(q)]); up = np.array([0, -s * np.sin(q), np.cos(q)]); a, b = (x0, x1) if s < 0 else (x1, x0); o = n * r + up * (-v / 2)
        out.append(dict(o=(a, float(o[1]), float(o[2]) + z), u=(b - a, 0, 0), v=tuple((up * v).tolist()), lines=lines, hs=hs, color=color, t=0.5, bridge=False, px=130))
    return out


def _crisp(q, bridge=True, px=40, _s=gunmat.stencil):
    """gunmat.stencil with an edge of 0.011 u instead of 0.045 for the launchers' small letters (px 130): they are read from 12 u, on 80 to 100 texels a unit"""
    if px < 100: return _s(q, bridge, px)
    return _s(dict(q, u=tuple(4 * np.asarray(q['u'])), v=tuple(4 * np.asarray(q['v'])), hs=[4 * h for h in q['hs']]), bridge, px / 4)


gunmat.stencil = _crisp          # core.py calls it by this name
LETTERS = {
    'at_e': around_text(1.35, 4.9, 25, 6.9, 10.1, (0.42, 0.34), ['7-83-12', 'ОКФ'], BLACK) + [dict(o=(s * 0.93, s * 0.55, 2.76), u=(-1.86 * s, 0, 0), v=(0, 0, 0.34), lines=['К 4172'], eng=1, color=(0.62, 0.61, 0.56)) for s in S],
    'at_w': around_text(1.0, 5.2, 35, 6.6, 10.2, (0.34, 0.30), ['PATR 44 MM', 'LOS 7-84'], YELL) + around_text(1.0, 5.2, 34, -14.2, -7.7, (0.30, 0.30), ['HINTEN 20 M', 'FREIHALTEN'], WHITE),
    'msl_w': around_text(1.46, 4.8, 36, -12.7, -5.2, (0.36, 0.36), ['BATTERIE EINSETZEN', 'ZIEL AUFSCHALTEN'], YELL) + around_text(1.46, 4.8, 28, -25.0, -14.6, (0.60, 0.40, 0.40), ['FLIEGERFAUST', 'LOS 3-86   NR 0417', 'TROCKEN LAGERN'], YELL) + around_text(1.46, 4.8, 28, -33.8, -26.0, (0.42, 0.42), ['ACHTUNG RÜCKSTRAHL', 'HINTEN 15 M FREIHALTEN'], WHITE),
    'msl_e': around_text(1.50, 5.2, 36, -12.9, -5.0, (0.44, 0.34), ['ИЗД. 32  № 2046', 'ГОДЕН ДО 11-92'], WHITE) + around_text(1.50, 5.2, 28, -25.4, -16.2, (0.60, 0.42), ['ИЗД. 32', 'ПАРТИЯ 11-82  № 2046'], WHITE) + around_text(1.50, 5.2, 28, -32.2, -26.2, (0.42, 0.42), ['СЗАДИ 20 М', 'НЕ СТОЯТЬ'], WHITE),
}


def rack_letters():
    """slot numbers on the front board of the rack and a plain board number"""
    A = R('y', -LEAN); out = []; w = lambda p: (A @ np.array(p, float)).round(3).tolist()
    for i, y in enumerate(SLOTS): out.append(dict(o=w((9.9, y - 1.2, 4.35)), u=w((0, 2.4, 0)), v=w((0, 0, 2.4)), lines=[str(i + 1)], hs=(1.7,), color=(0.66, 0.65, 0.58), t=0.4))
    return out + [dict(o=w((0.1, -8.0, 40.3)), u=w((0, 16.0, 0)), v=w((0, 0, 3.7)), lines=['ROHR  R 07'], hs=(2.3,), color=(0.66, 0.65, 0.58), t=0.4)]
