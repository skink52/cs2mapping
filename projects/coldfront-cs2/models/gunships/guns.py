"""The guns of the left side. Each is its own model: origin on the trunnion, barrel along +x (turned 90 degrees to the left on the aircraft).
Calibres are drawn about a quarter thicker than true so that the barrels read from the ground."""
from gs_air import *

BARREL = dict(sides=12, crease=50)


def rev(k, p, prof, mat, at=(0, 0, 0), axis=(1, 0, 0), sides=12, **kw):
    a = v3(*axis); k.lathe([(r, x) for x, r in prof], mat, p, p0=at, axis=axis, sides=sides, out=None, flip=_flip(prof), **dict(dict(crease=45), **kw))


def _flip(prof):
    """the outside lies to the left of a profile walked in +x with r above"""
    return False


def g25w(k, p, L=33.0):
    """five-barrel rotary cannon"""
    m = k.mark(); rev(k, p, [(2, .72), (L, .66), (L, .36), (L - 3, 0)], 'steel', at=(0, 1.75, 0), sides=6); k.inst(m, [(geo.rot('x', 72 * i + 10), (0, 0, 0)) for i in range(5)])
    for x, w in ((L - 3.4, 1.5), (L * .55, 1.3), (9, 1.6)): rev(k, p, [(x, 0), (x, 2.75), (x + w, 2.75), (x + w, 0)], 'steel', sides=14, lod=1)
    rev(k, p, [(-15, 0), (-15, 3.0), (-13.4, 3.6), (-4, 3.6), (-3.2, 4.2), (1.2, 4.2), (2.2, 3.1), (5, 2.9), (5, 0)], 'steel', sides=16)
    k.box((-12, -6.8, -2.6), (-4, -3, 2.8), 'gunpaint', p, bev=.4, lod=1); k.box((-10, 3.0, -2), (-5, 5.4, 2), 'gunpaint', p, bev=.4, lod=1)
    cradle(k, p, 5.4, -4, 3, 9); return (L, 0, 0)


def g23e(k, p, L=36.0):
    """twin 23 mm"""
    for s in (1, -1): rev(k, p, [(-2, 1.45), (6, 1.45), (7, 1.0), (L - 7, .9), (L - 7, 1.35), (L - 5.8, 1.35), (L, 1.75), (L, .8), (L - 3, 0)], 'steel', at=(0, s * 3.1, 0), sides=9)
    for s in (1, -1): rev(k, p, [(8, .9), (8, 1.95), (20, 1.95), (20, .8)], 'steel', at=(0, s * 3.1, 0), sides=9, lod=1)
    k.box((-15, -5.6, -2.9), (-1, 5.6, 3.1), 'gunpaint', p, bev=.6); k.box((-12, -4.6, 3), (-4, 4.6, 4.6), 'gunpaint', p, bev=.4, lod=1); k.box((22, -4.1, -.9), (24, 4.1, .9), 'steel', p, bev=.2, lod=1)
    cradle(k, p, 6.6, -4, 3, 9); return (L, 0, 0)


def g40w(k, p, L=52.0):
    """40 mm: long barrel, recuperator spring, flash cone"""
    rev(k, p, [(2, 2.9), (8, 2.9), (8, 1.2), (20.8, 1.2), (20.8, 1.62), (L - 8, 1.35), (L - 8, 1.7), (L - 6.6, 1.7), (L, 2.9), (L, 2.4), (L - 4, .8), (L - 5, 0)], 'steel', sides=12)
    m = k.mark(); n = 7
    pr = []
    for i in range(n): x = 8.2 + i * 1.75; pr += [(x, 1.9), (x + .5, 2.55), (x + 1.1, 2.55), (x + 1.6, 1.9)]
    rev(k, p, pr, 'steel', sides=10, lod=0); rev(k, p, [(20.4, 1.7), (20.4, 2.9), (22.6, 2.9), (22.6, 1.4)], 'steel', sides=12, lod=2)
    k.box((-16, -3.6, -4.4), (3, 3.6, 4.4), 'gunpaint', p, bev=.7); k.box((-11, -2.6, 4.2), (-3, 2.6, 9.5), 'gunpaint', p, bev=.5, lod=2); k.box((-14, -4.8, -2), (-5, -3.4, 2), 'steel', p, bev=.3, lod=0)
    cradle(k, p, 4.8, -5, 4, 10); return (L, 0, 0)


def g57e(k, p, L=57.0):
    """57 mm: slimmer, longer, slotted muzzle brake"""
    rev(k, p, [(2, 2.9), (13, 2.9), (13, 2.2), (15, 1.9), (L - 10, 1.45), (L - 10, 2.3), (L - 8.4, 2.3), (L - 8.2, 1.7), (L - 6.4, 1.7), (L - 6.2, 2.3), (L - 5, 2.3), (L - 4.8, 1.7), (L - 3, 1.7), (L - 2.8, 2.3), (L, 2.3), (L, 1.0), (L - 3, 0)], 'steel', sides=12)
    for s in (1, -1): rev(k, p, [(-2, 0), (-2, 1.2), (12, 1.2), (12, 0)], 'gunpaint', at=(0, s * 3.6, 1.2), sides=8, lod=1)
    k.box((-16, -3.9, -4.4), (3, 3.9, 4.6), 'gunpaint', p, bev=.7); k.box((-12, 3.7, -2.6), (-4, 6.4, 2.6), 'gunpaint', p, bev=.4, lod=1)
    cradle(k, p, 5.0, -5, 4, 10); return (L, 0, 0)


def g105w(k, p, L=47.0):
    """105 mm howitzer: short thick tube, plain muzzle, recoil cylinders over and under"""
    rev(k, p, [(4, 4.6), (12, 4.6), (12.6, 4.0), (24, 3.7), (24, 3.35), (L - 2.4, 3.0), (L - 2.4, 3.4), (L, 3.4), (L, 2.0), (L - 5, 0)], 'steel', sides=16)
    for z, r, x in ((6.2, 2.0, 21), (-6.2, 2.3, 18)): rev(k, p, [(-8, 0), (-8, r), (x, r), (x + .8, r * .75), (x + .8, 0)], 'gunpaint', at=(0, 0, z), sides=10, lod=2)
    k.box((-17, -5.2, -5.4), (-6, 5.2, 5.4), 'steel', p, bev=.8); k.box((-7, -4.8, -4.8), (5, 4.8, 4.8), 'gunpaint', p, bev=.6); k.box((12, -2.6, -7), (15, 2.6, 7), 'gunpaint', p, bev=.4, lod=1)
    cradle(k, p, 6.4, -4, 5, 12); return (L, 0, 0)


def g100e(k, p, L=54.0):
    """100 mm class: bore evacuator and a double-baffle brake"""
    rev(k, p, [(4, 4.4), (10, 4.4), (10.6, 3.4), (26, 3.1), (26.6, 4.2), (34, 4.2), (34.6, 2.8), (L - 9, 2.6), (L - 9, 4.1), (L - 6.4, 4.3), (L - 6.2, 2.9), (L - 4.4, 2.9), (L - 4.2, 4.3), (L, 4.1), (L, 1.9), (L - 4, 0)], 'steel', sides=16)
    for s in (1, -1): rev(k, p, [(-8, 0), (-8, 1.9), (17, 1.9), (17.8, 1.4), (17.8, 0)], 'gunpaint', at=(0, s * 4.4, 4.2), sides=10, lod=1)
    k.box((-17, -5, -5), (-6, 5, 5), 'steel', p, bev=.8); k.box((-7, -5, -4.6), (5, 5, 4.6), 'gunpaint', p, bev=.6)
    cradle(k, p, 6.4, -4, 5, 11); return (L, 0, 0)


def cradle(k, p, y, x0, x1, h):
    """trunnion cheeks"""
    for s in (1, -1):
        k.prism([(x0, -h * .55), (x1, -h * .55), (x1 - 1, 1.6), (x1 - 2.6, 2.6), (x0 + 2.6, 2.6), (x0 + 1, 1.6)], s * y - .7, s * y + .7, 'gunpaint', p, lod=2)
        rev(k, p, [(0, 1.5), (1.0, 1.5), (1.4, 1.1), (1.4, 0)], 'steel', at=((x0 + x1) / 2, s * (y + .7), .2), axis=(0, s, 0), sides=8, lod=0)


GUNS = dict(w=dict(g25=g25w, g40=g40w, g105=g105w), e=dict(g25=g23e, g40=g57e, g105=g100e))
SWEEP = dict(yaw=8.0, up=6.0, down=12.0)          # degrees each way that stay clear of the port


def gun(side, key):
    k = Kit(); p = k.part(); mz = GUNS[side][key](k, p); return k, mz
