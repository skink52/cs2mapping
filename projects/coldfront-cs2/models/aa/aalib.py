"""Shared pieces of the mg_coldfront anti-air guns: wheels, screw jacks, seats, handwheels, springs, toothed arcs. Units: 43.5 u/m.
AI-generated (Claude) for skink52. Rendered in software only."""
import numpy as np
import geo
import gunkit as G

R = geo.rot
cs = lambda a: (np.cos(np.radians(a)), np.sin(np.radians(a)))


def ringpts(n, r, ph=0.0):
    return [(r * np.cos(q), r * np.sin(q)) for q in np.radians(ph) + np.arange(n) * 2 * np.pi / n]


def wheel(k, R_=12.6, w=7.0, rim=7.4, lugs=10, nuts=5, road=False):
    """tyre with block tread, dished steel wheel, hub and nuts; axis y, outside +y"""
    h = w / 2
    if road:          # road tread: grooves round the running face, slots by the shader
        with k.use(wear=0.6): k.turn([(-h * 0.6, rim - 0.3), (-h * 0.86, rim + 0.6), (-h, rim + 2.4), (-h * 0.92, R_ - 1.1), (-h * 0.74, R_ - 0.15), (-h * 0.30, R_), (-h * 0.26, R_ - 0.17), (-h * 0.16, R_ - 0.17), (-h * 0.12, R_ + 0.03), (h * 0.12, R_ + 0.03), (h * 0.16, R_ - 0.17), (h * 0.26, R_ - 0.17), (h * 0.30, R_), (h * 0.74, R_ - 0.15), (h * 0.92, R_ - 1.1), (h, rim + 2.4), (h * 0.86, rim + 0.6), (h * 0.6, rim - 0.3)], 'rubber', 40 if k.lod == 0 else 22, axis='y', upto=3, fx=('road', R_, h))
    else:
        with k.use(wear=0.6): k.tyre(R_, w, rim, lugs=lugs, depth=0.7, n=20, lite=True)
    k.turn([(-h * 0.70, rim + 0.25), (-h * 0.50, rim - 0.55), (h * 0.50, rim - 0.55), (h * 0.70, rim + 0.3), (h * 0.66, rim - 0.45), (h * 0.20, rim * 0.80), (h * 0.44, rim * 0.56), (h * 0.46, rim * 0.28), (h * 0.88, rim * 0.22), (h * 0.88, 0)], 'od', 28 if road and k.lod == 0 else 20, axis='y', upto=1)
    with k.far(2): k.turn([(h * 0.45, rim + 0.5), (h * 0.35, 0)], 'od', 20, axis='y', upto=3)
    k.turn([(-h * 0.71, 0), (-h * 0.71, rim + 0.35)], 'od', 20, axis='y', upto=3)
    for i in range(nuts): x, z = cs(i * 360.0 / nuts + 18); k.bolt((rim * 0.44 * x, h * 0.42, rim * 0.44 * z), (0, 1, 0), 0.5, 0.45, 'steel', 'hex', upto=0)


def jack(k, x, y, z0, crank=0.0, r=2.1, pad=5.2):
    """vertical screw jack on a round ground plate: sleeve, thread, plate with a rim, crank handle"""
    c = (x, y, 0)
    k.turn([(0.0, 0), (0.0, pad), (0.7, pad - 0.1), (1.1, 2.4), (2.7, 1.5), (2.7, 0)], 'od', 14, axis='z', c=c, upto=3)
    k.turn([(2.5, 0.95), (z0 - 5.0, 0.95)], 'thread', 10, axis='z', c=c, upto=3)
    k.turn([(z0 - 5.4, 0.9), (z0 - 5.4, r + 0.2), (z0 + 3.2, r + 0.25), (z0 + 3.8, r - 0.2), (z0 + 3.8, 0)], 'od', 14, axis='z', c=c, upto=3)
    k.rod((x, y, z0 + 3.6), (x, y, z0 + 5.2), 0.6, 'steel', n=8, upto=1)
    a, b = cs(crank); k.pipe([(x, y, z0 + 4.8), (x + 4.6 * a, y + 4.6 * b, z0 + 4.8), (x + 5.0 * a, y + 5.0 * b, z0 + 4.4), (x + 5.0 * a, y + 5.0 * b, z0 + 1.8)], 0.36, 'steel', 6, steps=1, upto=1)


def handwheel(k, c, r, R_=None, spokes=3, mat='park', knob=0.6):
    """handwheel, axis y of the frame R_: polished rim, dished spokes, hub, turning knob on +y"""
    with k.at(c, R_):
        with k.use(hand=0.55, wear=1.4): k.torus(r, 0.42, mat, 'y', n=20, m=(4, 4, 4, 3)[k.lod], upto=2)
        k.turn([(-1.5, 0), (-1.5, 1.05), (0.75, 0.95), (0.75, 0)], mat, 10, axis='y', upto=1)
        for i in range(spokes):
            a, b = cs(360.0 * i / spokes + 30); k.pipe([(0.8 * a, -0.55, 0.8 * b), (r * 0.6 * a, -0.45, r * 0.6 * b), (r * a, 0, r * b)], 0, mat, steps=1, sec=G.rect(-0.5, -0.17, 0.5, 0.17), up=(0, 1, 0), upto=0)
        a, b = cs(75); k.turn([(0.2, 0.36), (1.6, 0.64), (3.0, 0.42), (3.0, 0)], 'bakelite', 8, axis='y', c=(r * a, 0, r * b), upto=1)


def dished_seat(k, c, w=15.0, d=13.0, back=True, mat='od', pad='canvas'):
    """pressed steel seat with a canvas cushion and a sprung back rest; c = middle of the cushion's top"""
    with k.at(c):
        k.ext(G.rounded(G.rect(-d / 2, -w / 2, d / 2, w / 2), [3.0, 4.5, 4.5, 3.0], 2), -2.6, -1.9, mat, 'z', 0.0, upto=3)
        with k.far(99 if k.burnt else 0): k.ext(G.rounded(G.rect(-d / 2 + 0.6, -w / 2 + 0.6, d / 2 - 0.6, w / 2 - 0.6), [2.6, 4.0, 4.0, 2.6], 2), -2.0, 0.0, pad, 'z', 0.7, upto=2)
        if back:
            for y in (-w * 0.27, w * 0.27): k.pipe([(-d * 0.15, y, -2.9), (-d / 2 - 0.4, y, -2.8), (-d / 2 - 2.0, y, -1.2), (-d / 2 - 2.9, y, 4.0), (-d / 2 - 3.3, y, 8.6)], 0, 'park', steps=1, sec=G.rect(-0.75, -0.18, 0.75, 0.18), up=(0, 1, 0), upto=1)
            with k.at((-d / 2 - 2.6, 0, 7.6), R('y', -7)):
                k.ext(G.rounded(G.rect(-w * 0.43, -3.2, w * 0.43, 3.4), 2.4, 2), -0.6, 0.0, mat, 'x', 0.0, upto=2)
                with k.far(99 if k.burnt else 0): k.ext(G.rounded(G.rect(-w * 0.40, -2.8, w * 0.40, 3.0), 2.1, 2), 0.0, 1.5, pad, 'x', 0.6, upto=2)


def spring(k, x0, x1, r, wire, turns, mat='steel', seg=8):
    """coil spring round the x axis; from LOD1 on a plain tube"""
    n = turns * seg; t = np.arange(n + 1) / n; a = t * turns * 2 * np.pi
    k.pipe(np.column_stack([x0 + (x1 - x0) * t, r * np.cos(a), r * np.sin(a)]), wire, mat, 4, steps=1, upto=0)
    with k.far(1): k.turn([(x0, r), (x1, r)], mat, 12, upto=2)


def arc_plate(r0, r1, a0, a1, n=10):
    """outline (x, z) of a flat ring segment"""
    o = [(r1 * cs(a)[0], r1 * cs(a)[1]) for a in np.linspace(a0, a1, n)]; i = [(r0 * cs(a)[0], r0 * cs(a)[1]) for a in np.linspace(a1, a0, n)]
    return o + i


def tooth_arc(r0, rt, r1, a0, a1, step):
    """toothed quadrant outline: teeth from rt to r1 between the angles a0, a1"""
    o = []; n = int((a1 - a0) / step)
    for i in range(n):
        a = a0 + (i + 0.5) * (a1 - a0) / n; s = (a1 - a0) / n
        for f, r in ((-0.36, rt), (-0.17, r1), (0.17, r1), (0.36, rt)): c, d = cs(a + f * s); o.append((r * c, r * d))
    return o + [(r0 * cs(a)[0], r0 * cs(a)[1]) for a in np.linspace(a1, a0, 9)], arc_plate(r0, (rt + r1) / 2, a0, a1, 7)


def weld_ring(k, r, z, mat='od', c=(0, 0), n=20): k.torus(r, 0.32, mat, 'z', (c[0], c[1], z), n=n, m=(4, 3, 3, 3)[k.lod], upto=0)


def ring_sight(k, x, z, r, mat='black'):
    """speed-ring sight across the x axis: outer ring, inner ring, cross wires, bead; its middle at (x, 0, z)"""
    with k.at((x, 0, z)):
        ax = R('z', 90)
        with k.at((0, 0, 0), ax):
            k.torus(r, 0.20, mat, 'y', n=32, m=(4, 4, 3, 3)[k.lod], upto=2); k.torus(r * 0.48, 0.12, mat, 'y', n=22, m=(3, 3, 3, 3)[k.lod], upto=1); k.torus(0.42, 0.10, mat, 'y', n=9, m=(3, 3, 3, 3)[k.lod], upto=0)
        for q in (45, 135, 225, 315): a, b = cs(q); k.rod((0, 0.4 * a, 0.4 * b), (0, r * a, r * b), 0.085, mat, n=4, caps=False, upto=1)
