"""overhaul 6 W4: unit test of the stone footprint mask (mv_placecheck.StoneMask), the scatter core rule, the underside rule of
mv_places.World.undersides and the overlap area used by the z-fight scan. usage: python test_placecheck.py   (prints RESULT ok)
AI-generated (Claude) for skink52, 20 Dec 2026."""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mv_placecheck as PCK
import layout as L


def box_tris(lo, hi):
    x0, y0, z0 = lo; x1, y1, z1 = hi
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    f = [[3, 2, 1, 0], [4, 5, 6, 7], [0, 1, 5, 4], [2, 3, 7, 6], [1, 2, 6, 5], [3, 0, 4, 7]]
    return v, f, [np.array([v[q[0]], v[q[k]], v[q[k + 1]]]) for q in f for k in (1, 2)]


def main():
    bad = []
    # a 64-u thick wall 200 u long, standing on the ground at the B court's south side
    x, y = 0.0, -1500.0; g = float(L.height(np.array([x]), np.array([y]))[0])
    v, f, T = box_tris((x - 100, y - 32, g - 60), (x + 100, y + 32, g + 400))
    M = PCK.StoneMask(); M.add_tris(np.array(T))
    if not M.hit(x, y, 10, g, g + 40): bad.append('a point in the wall is not in the mask')
    if M.hit(x, y + 32 + 48, 10, g, g + 40): bad.append('a point 48 u off the face is in the mask')
    if not M.hit(x, y + 32 + 30, 10, g, g + 40, margin=PCK.STONE_MARGIN): bad.append('30 u off the face is not inside the 32-u margin')
    if M.hit(x, y, 10, g + 400, g + 440): bad.append('a plant on the wall top counts as inside the wall')
    if M.hit(x + 150, y, 10, g, g + 40, margin=PCK.STONE_MARGIN): bad.append("50 u past the end inside the margin")
    # core rule
    r, h = PCK.core('models/mv/rubber_tree/rubber_tree.vmdl', (-200, -200, 0), (200, 200, 600), (1, 1, 1))
    if not (40 <= r <= 60): bad.append('rubber tree core r %.0f' % r)
    r2, _ = PCK.core('models/x/fern.vmdl', (-40, -40, 0), (40, 40, 60), (1, 1, 1), trunk=None)
    if not (15 <= r2 <= 25): bad.append('fern core r %.0f' % r2)
    if PCK.is_scatter('models/props/de_aztec/hr_aztec/aztec_foliage/hr_aztec_roots_edge_01.vmdl'): bad.append('wall-top roots counted as scatter')
    if not PCK.is_scatter('models/mv/ext/rs_elephant_grass/rs_elephant_grass_t21.vmdl'): bad.append('elephant grass not scatter')
    if not PCK.is_stone('materials/de_ancient/hr_ancient_wall_stone_04_grey_wet.vmat') or PCK.is_stone('materials/tools/toolsnodraw.vmat'):
        bad.append('stone material test')
    # undersides: a lintel over a 224-u passage (bottom nodraw, 224 over the ground) and a buried footing bottom
    import mv_places as MP
    import mv_terrain as TER

    class Fake:
        undersides = MP.World.undersides
    W = Fake()
    WALL = 'materials/de_ancient/hr_ancient_wall_stone_04_grey_wet.vmat'
    v, f, _ = box_tris((x - 96, y - 96, g + 224), (x + 96, y + 96, g + 400))
    m = [TER.NODRAW] + [WALL] * 5
    v2, f2, m2 = W.undersides((v, f, m))
    if m2[0] != WALL: bad.append('lintel soffit stayed nodraw')
    v, f, _ = box_tris((x - 96, y - 96, g - 64), (x + 96, y + 96, g + 30))
    _, _, m3 = W.undersides((v, f, [TER.NODRAW] + [WALL] * 5))
    if m3[0] != TER.NODRAW: bad.append('buried footing bottom was given stone')
    # z-fight nudge: two wall runs meeting at a corner, each running half its thickness past the corner (the outer face of one and
    # the end face of the other share a plane), then a buttress whose side lies in a module's side
    class FakeZ:
        unfight = MP.World.unfight
        PCK = PCK
    Z = FakeZ()
    import primitives as PR
    A_ = PR.box((-500, -32, 0), (32, 32, 400), WALL)            # runs along x, ends 32 past the corner at x 0
    B_ = PR.box((-32, -32, 0), (32, 500, 400), WALL)            # runs along y from the corner, its outer face x -32 .. it starts at y -32
    Z.unfight(A_); B2 = Z.unfight(B_)
    # W4 fix pass: a partial overlap across meshes moves the later face 0.75 u OUT (the solid only grows, so no slit can open)
    b0 = np.array(B_[0], float); b2 = np.array(B2[0], float)
    # (a face moves back only when the other face covers it whole: then the slab it leaves lies inside the other solid, here A)
    a0 = np.array(A_[0], float); alo, ahi = a0.min(0), a0.max(0)
    for ax in range(3):
        for lo_side in (True, False):
            shr = (b2.min(0)[ax] > b0.min(0)[ax] + 1e-6) if lo_side else (b2.max(0)[ax] < b0.max(0)[ax] - 1e-6)
            if not shr: continue
            slab_lo = b0.min(0).copy(); slab_hi = b0.max(0).copy()
            if lo_side: slab_hi[ax] = b2.min(0)[ax]
            else: slab_lo[ax] = b2.max(0)[ax]
            if not ((slab_lo >= alo - 1e-6).all() and (slab_hi <= ahi + 1e-6).all()): bad.append('corner: B moved back where A does not cover it (a slit)')
    if np.allclose(b0, b2): bad.append('corner across meshes not resolved')
    # one shape (a bay): core x 0..1000, a module x 300..500 proud of it, a buttress x 400..500 prouder: the module's and the buttress's
    # +x sides share x 500 inside the bay's extent -> one of them moves; nothing at the bay's ends (x 0 / 1000) moves
    S_ = PR.merge(PR.box((0, 0, 0), (1000, 50, 300), WALL), PR.box((300, 50, 0), (500, 60, 300), WALL), PR.box((400, 50, 0), (500, 80, 300), WALL))
    S2 = Z.unfight(S_)
    xs2 = sorted({round(p[0], 2) for p in S2[0]})
    if PR.check(S2): bad.append('bay shape broken after the nudge')
    if 499.25 not in xs2: bad.append('module / buttress side not moved (x %s)' % xs2)
    if min(xs2) != 0.0 or max(xs2) != 1000.0: bad.append('a bay end moved')
    Z2 = FakeZ()
    E_ = PR.box((800, 0, 0), (900, 50, 100), WALL); F_ = PR.box((900, 0, 0), (950, 50, 100), WALL)       # flush neighbours, no overlap
    Z2.unfight(E_); F2 = Z2.unfight(F_)
    if F2[0] != F_[0]: bad.append('flush neighbours moved')
    # a later block whose top lies wholly inside an earlier slab's top: moved back (down) 0.75 u, its sides untouched
    Z3 = FakeZ()
    Z3.unfight(PR.box((0, 0, 0), (400, 400, 100), WALL)); G2 = Z3.unfight(PR.box((100, 100, 50), (200, 200, 100), WALL))
    if abs(max(p[2] for p in G2[0]) - 99.25) > 1e-6: bad.append('covered top not moved back (z %s)' % sorted({p[2] for p in G2[0]}))
    # two abutting bays (one mesh each) with a proud string course whose ends lie on the bay ends: no see-through slit between them
    Z4 = FakeZ()
    bay = lambda x0, x1: PR.merge(PR.box((x0, 0, 0), (x1, 64, 300), WALL), PR.box((x0, -8, 200), (x1, 72, 216), WALL))
    b1 = Z4.unfight(bay(0, 400)); b2_ = Z4.unfight(bay(400, 800))
    x1max = max(p[0] for p in b1[0]); x2min = min(p[0] for p in b2_[0])
    if x1max < 400.0 - 1e-6 or x2min > 400.0 + 1e-6: bad.append('abutting bays opened a gap (%.2f / %.2f)' % (x1max, x2min))
    # cascade: two later blocks over one earlier block's bottom, overlapping each other: the second moves on a step (no new coplanar pair)
    Z5 = FakeZ()
    Z5.unfight(PR.box((0, 0, 0), (300, 100, 50), WALL))
    A5 = Z5.unfight(PR.box((200, 0, 0), (400, 100, 40), WALL)); B5 = Z5.unfight(PR.box((250, 0, 0), (450, 100, 30), WALL))
    za, zb = min(p[2] for p in A5[0]), min(p[2] for p in B5[0])
    if abs(za - zb) < 0.5: bad.append('cascade: two outward moves met again (bottoms %.2f / %.2f)' % (za, zb))
    # W4 fix pass: the winding inside test counts a mesh of overlapping boxes as their union
    v1, f1, T1 = box_tris((0, 0, 0), (10, 10, 10)); v2, f2, T2 = box_tris((5, 5, 5), (20, 20, 20))
    TT = np.array(T1 + T2); FW = dict(T=TT, mesh=np.zeros(len(TT), np.int32), meshes=[dict(kind='world', lo=[0, 0, 0], hi=[20, 20, 20])])
    WN = PCK.Winding(FW)
    if not (WN.inside((1, 1, 1)) and WN.inside((7, 7, 7)) and WN.inside((15, 15, 15)) and not WN.inside((15, 1, 1)) and not WN.inside((-1, 1, 1))):
        bad.append('winding inside test')
    # overlap area (z-fight): two unit right triangles, one shifted half a unit
    A = np.array([[0, 0, 0], [10, 0, 0], [0, 10, 0]], float); B = A + [5, 0, 0.1]
    ar = PCK.tri_overlap(A, B, np.array([0, 0, 1.0]))
    if abs(ar - 12.5) > 0.01: bad.append('overlap area %.2f, want 12.5' % ar)
    for b in bad: print('FAIL ' + b)
    print('RESULT ' + ('ok' if not bad else 'FAILED (%d)' % len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
