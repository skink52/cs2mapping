"""gunner_station: the gun bay round the gunner. Origin = the gunner's eye, axes = the aircraft's (he looks along +y, the nose is to his right).
Hollow and one-sided: every face looks at the eye, nothing is drawn from outside. The opening is clear from 76 degrees forward to 76 aft and
down to 82 degrees. Two slim posts are a body group of their own ("struts")."""
from gs_air import *
from guns import rev, GUNS

X, YB, ZF, ZC = 86.0, -16.0, -36.0, 33.0                                   # end walls, back wall, floor, ceiling
SIDE = [(13, 33), (20.5, 27), (24.5, 19), (25.8, 12.5), (26, 6), (25.9, -1), (25, -8), (23.2, -14.5), (20.5, -20), (17.3, -24.9), (13.5, -29), (8.4, -32.8), (3.4, -35.4)]      # the curved ship's side (y, z), top to sill


PW = 8.6                                                                    # half width of a gun's platform
PADS = ((-79, -74.6), (-38.4, 41.4), (58.6, 79))                            # the sill's pad between the platforms (guns at x -66, -47 and 50)


def build(side):
    k = Kit(); w = side == 'w'; wall, fr, sh = k.part(room=1), k.part(frame=1), k.part(shiny=1); IN = lambda q: ('c', q)
    y, z = np.array(SIDE, float).T; xs = np.linspace(-X, X, 9)
    G = lambda x, a: np.stack([np.stack([np.full(len(a), q), a[:, 0], a[:, 1]], 1) for q in x])
    top = np.array(SIDE[:3], float); low = np.array(SIDE, float)
    inward = lambda P: dict(out=v3(0, 0, -10) - np.asarray(P).reshape(-1, 3).mean(0))
    P = G(np.linspace(-X, X, 8), top); k.grid(P, 'quilt', wall, dens=.9, **inward(P))                                  # header
    P = np.array([[(-X, YB, ZC), (-X, 13, ZC)], [(X, YB, ZC), (X, 13, ZC)]], float); k.grid(P, 'quilt', wall, dens=.5, out=(0, 0, -1))
    P = np.array([[(-X, YB, ZF), (-X, YB, ZC)], [(X, YB, ZF), (X, YB, ZC)]], float); k.grid(P, 'quilt', wall, dens=.5, out=(0, 1, 0))
    P = np.array([[(-X, YB, ZF), (-X, 4.0, ZF)], [(X, YB, ZF), (X, 4.0, ZF)]], float); k.grid(P, 'deck', wall, dens=.9, out=(0, 0, 1))
    for s in (1, -1):                                                              # end walls and the piece of ship's side beside the opening
        poly = np.array([(YB, ZF), (YB, ZC)] + SIDE + [(3.4, ZF)], float); V = np.column_stack([np.full(len(poly), s * X), poly]); q = poly if geo.poly_area(poly) > 0 else poly[::-1]
        V = np.column_stack([np.full(len(q), s * X), q]); lo = q.min(0); k.raw(V, np.array(geo.ear_clip(q)), (q - lo) / np.ptp(q, 0), 'quilt', wall, tuple(np.ptp(q, 0)), out=(-s, 0, 0), dens=.8)
        P = G([s * (X - 9), s * X], low); k.grid(P, 'quilt', wall, dens=.8, **inward(P))
        k.strap(np.column_stack([np.full(len(low), s * (X - 9)), low]), 3.4, 2.0, 'frame', fr, up=np.column_stack([0 * y, -y, -z - 6]), dens=1.3, hard_i=range(20))      # door frame of the opening
    k.strap([(-X + 8, 24.2, 19.4), (X - 8, 24.2, 19.4)], 3.0, 2.2, 'frame', fr, up=(0, -.96, -.28), dens=1.6)              # upper rail
    for x in np.linspace(-60, 60, 6): k.strap(np.array([(x, 14, 32), (x, 20.0, 26.4), (x, 23.4, 20.5)]), 2.2, 1.5, 'frame', fr, up=np.array([(0, -1, -1.6), (0, -1, -.7), (0, -1, -.3)]), lod=1)
    for x in np.linspace(-68, 68, 5): k.strap([(x, YB, ZF), (x, YB, ZC)], 2.6, 1.6, 'frame', fr, up=(0, 1, 0), lod=1, dens=.6)
    # sill: a thick padded coaming with a boot-worn step, tie-down rings
    for a, b in PADS: k.tube([(a, 3.0, -35.2), ((a + b) / 2, 3.0, -35.0), (b, 3.0, -35.2)], 1.5, 'pad', fr, sides=9, dens=1.5)      # broken where a gun's platform stands
    # hand rail and cable runs along the upper rail
    k.tube([(-70, 20.6, 16.2), (-68, 19.6, 15.2), (-44, 19.4, 15.0), (-42, 20.6, 16.2)], .7, 'steel', sh, sides=7, caps=False, lod=1, dens=1.5); k.tube([(42, 20.6, 16.2), (44, 19.4, 15.0), (68, 19.6, 15.2), (70, 20.6, 16.2)], .7, 'steel', sh, sides=7, caps=False, lod=1, dens=1.5)
    for o, r in ((0, .75), (1.9, .55), (3.4, .55)):
        k.tube([(x, 19.4 - o * .55 - (.5 if i % 2 else 0), 25.6 + o * .75 - (.35 if i % 2 else 0)) for i, x in enumerate(np.linspace(-X + 1, X - 1, 11))], r, 'cable', sh, sides=6, caps=False, lod=1)
    # posts: slim, only at the edge of an unzoomed picture
    k.tag = 'struts'
    for s in (1, -1): k.strap(np.column_stack([np.full(len(low) - 2, s * 30.0), low[2:]]), 1.1, 1.5, 'frame', fr, up=np.column_stack([np.full(len(low) - 2, -s * .9), -y[2:], -z[2:] - 5]), dens=2.0, hard_i=range(20))
    for s in (1, -1): k.box((s * 30 - 3, 1.0, -36.4), (s * 30 + 3, 6.6, -33.0), 'frame', fr, bev=.5, dens=1.6); k.box((s * 30 - 2.4, 21.6, 17.6), (s * 30 + 2.4, 25.4, 20.4), 'frame', fr, bev=.4, dens=1.4)
    k.tag = ''
    guns(k, side)
    # aft: ready rounds in a rack on the end wall; forward: the fire-control box, lamp, extinguisher
    rack(k, sh, -X + 1.2, w); console(k, sh, fr, X - 1.0, w)
    return k


def guns(k, side):
    """the two heavy guns aft (left of the picture), the light one forward (right)"""
    H = {}
    for key, at, dn in (('g105', (-47, 3.5, -21.5), 24), ('g40', (-66, 6, -13.5), 19), ('g25', (50, 7, -24), 22)):
        m = k.mark(); p = k.part(gun=1); mz = GUNS[side][key](k, p)
        for it in k.items[m:]: k.charts[it['chart']]['w'] *= 1.0
        R = geo.rot('z', 90) @ geo.rot('y', dn); k.xform(m, R, at); H[key] = (v3(*at) + R @ v3(*mz)).round(2).tolist()
        fp = k.part(frame=1); x, y, z = at; h = z - ZF
        # the platform the pedestal is bolted to: it reaches over the sill as far as the pedestal does, with a rim, two straps back onto the deck and eight bolts
        a, b, yo, zt = x - PW, x + PW, y - 1.5 + 8.2, ZF + 1.0; k.box((a, -5.0, ZF - 1.6), (b, yo, zt), 'gunpaint', fp, bev=.35, dens=1.3)
        k.box((a - .1, yo - 1.0, ZF - 2.6), (b + .1, yo + .2, zt + .9), 'frame', fp, bev=.3, dens=1.4)
        for q in (a + .1, b - 1.1): k.box((q, -13.0, ZF + .1), (q + 1.0, yo - .6, zt + .6), 'frame', fp, bev=.25, dens=1.3)
        k.lathe([(6.5, 0), (6.5, 1.2), (3.6, 2.2), (3.0, h * .45), (4.2, h * .5)], 'gunpaint', fp, p0=(x, y - 1.5, zt), axis=(0, 0, 1), sides=12, out=('a', (x, y - 1.5, 0), (x, y - 1.5, 1)), lod=1)      # pedestal
        for q in np.arange(8) * np.pi / 4 + .39: c = (x + 5.5 * np.cos(q), y - 1.5 + 5.5 * np.sin(q), zt + 1.2); k.lathe([(.55, 0), (.55, .5), (0, .55)], 'steel', fp, p0=c, axis=(0, 0, 1), sides=6, out=('a', c, (c[0], c[1], c[2] + 1)), lod=1)
    k.muz = H
    p, sh = k.part(frame=1), k.part(shiny=1); g = k.part(gun=1)                      # what crews touch: breech lever, elevating wheel, spent-case chute, feed belt
    x, y, z = -47, 3.5, -21.5; k.tube([(x + 5.6, y - 9, z + 4), (x + 8.0, y - 10, z + 6.5), (x + 8.2, y - 10.5, z + 11)], .55, 'steel', g, sides=7, dens=1.5); k.lathe([(0, 0), (1.0, .3), (1.25, 1.1), (1.0, 1.9), (0, 2.2)], 'pad', g, p0=(x + 8.2, y - 10.5, z + 10.4), axis=(0, 0, 1), sides=8, out=('a', (x + 8.2, y - 10.5, 0), (x + 8.2, y - 10.5, 1)))
    c = v3(x + 10.4, y - 4.5, z - 3); a = np.linspace(0, 2 * np.pi, 15); k.tube(np.stack([np.full(15, c[0]), c[1] + 3.8 * np.cos(a), c[2] + 3.8 * np.sin(a)], 1), .5, 'steel', g, sides=6, caps=False, dens=1.5)
    for q in (0, 2.1, 4.2): k.tube([c, c + [0, 3.7 * np.cos(q), 3.7 * np.sin(q)]], .35, 'steel', g, sides=5, caps=False)
    k.tube([c - [4, 0, 0], c + [.8, 0, 0]], .8, 'steel', g, sides=7)
    x, y, z = 50, 7, -24; b = [(x + 3 + t * 9, y - 7 - 3 * np.sin(t * 3.1), z + 3 + 5.5 * np.sin(t * 3.14) - 6 * t) for t in np.linspace(0, 1, 13)]; k.strap(b, 2.6, .8, 'brass', sh, up=(0, -.5, 1), hard_i=range(13), dens=1.6)
    k.box((x + 8, y - 17, ZF), (x + 19, y - 5, ZF + 9), 'gunpaint', p, bev=.6, dens=1.2)
    for i, yy in enumerate((-12, -8)): k.strap([(x + 7.6, yy, ZF + 1), (x + 7.6, yy, ZF + 9.4), (x + 19, yy, ZF + 9.4)], .9, .3, 'steel', p, up=np.array([(-1, 0, 0), (-1, 0, 1), (0, 0, 1)]), dens=1.4)
    k.tube([(x, -5 + 3.2 * np.sin(x / 9.0) - .004 * x * x, ZF + .6) for x in np.linspace(-24, 38, 15)], .55, 'cable', sh, sides=6, caps=False)


def rack(k, p, x, west):
    r = 1.55 if west else 1.9
    k.box((x, -13, ZF), (x + 3.4, 9, ZF + 40), 'gunpaint', p, bev=.5, skip='-x-z', dens=.8); m = k.mark()
    k.lathe([(0, .35), (r * .26, .35), (r * .32, 0), (r * .94, 0), (r, .5), (r * .93, 1.0), (r * .9, 7)], 'brass', p, p0=(10.6, 0, 0), axis=(-1, 0, 0), sides=10, out=('a', (0, 0, 0), (1, 0, 0)), crease=60, lod=1)
    pos = [(None, (x + 2.2, -9.6 + i * 5.0, ZF + 6 + j * 5.4)) for i in range(4) for j in range(6) if (i * 7 + j * 3) % 13 not in (4, 7)]; k.inst(m, [(geo.rot('y', 0), t) for _, t in pos])
    k.strap([(x + 13.2, -13, ZF + 14), (x + 13.2, 9, ZF + 14)], 1.4, .3, 'web', p, up=(1, 0, 0), lod=1); k.strap([(x + 13.2, -13, ZF + 28), (x + 13.2, 9, ZF + 28)], 1.4, .3, 'web', p, up=(1, 0, 0), lod=1)


def console(k, p, f, x, west):
    pn = k.part(dials=[(5, 5, 3.2), (13, 5, 3.2), (5, 13, 2.2), (11, 13, 2.2), (16.5, 13, 1.7), (4, 19, 1.4), (8.5, 19, 1.4), (13, 19, 1.4), (17, 19, 1.4)])
    k.box((x - 9, -13, -14), (x, 7, 10), 'gunpaint', p, bev=.6, skip='+x', dens=1.0); k.grid(np.array([[(x - 9.15, 6, -13), (x - 9.15, 6, 9)], [(x - 9.15, -12, -13), (x - 9.15, -12, 9)]], float), 'dials', pn, out=(-1, 0, 0), dens=2.0)
    for i, yy in enumerate((-9, -4, 1)): k.tube([(x - 6, yy, -14), (x - 5, yy - .6, -20), (x - 3, yy + 1.4, -28), (x - 1, yy + 1, ZF)], .7, 'cable', p, sides=6, caps=False, lod=1)
    k.lathe([(0, 0), (2.4, .4), (2.9, 1.6), (2.9, 13), (2.0, 15), (.9, 15.4), (.9, 17)], 'red', p, p0=(x - 4, 11.5, ZF + 2), axis=(0, 0, 1), sides=11, out=('a', (x - 4, 11.5, 0), (x - 4, 11.5, 1)), lod=1)
    k.lathe([(2.6, 0), (2.8, 2), (2.2, 3.4), (0, 3.5)], 'lamp', p, p0=(x - 3, 4, 20), axis=(-1, 0, 0), sides=10, out=(-1, 0, 0), lod=1)
