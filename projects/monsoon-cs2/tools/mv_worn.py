"""mg_monsoon, playtest 10: worn stone for wall ends, roof edges and steps (mv_khmer: the ring, the B court, its gates; mv_temple: temple D).

skink52: "very square walls persist (similar to the river wall fixes you did, which are good)" at the breaches of the B court and of temple
D's outer wall, and "the visuals and collision up here [the temple roofs] needs to be updated, the meshes and edges are occasionally good and
softened, but occasionally super sharp". The water gates were laid stone by stone (mv_khmer.gate_side); these are the same idea for the rest:

  stone(F, ...)        one stone: mv_bevel.bbox with its own radius per corner and a rolled top edge
  slabs(F, ...)        a roof, coping or floor edge as stone slabs, each with worn edges and its own height (0 .. lift u)
  ring(F, ...)         the same as a strip round a storey that stands on the roof
  broken_end(F, ...)   the end of a collapsed wall, course by course on the wall texture's own mortar lines: long at the foot, ragged above
  steps(F, ...)        one row of step stones

F is a mv_khmer.Frame (t along, s across). The drawn mesh is the collision. Below a standing player's head the faces of one wall end lie
within 1 u of each other and their corners are rounded: nothing to snag on. MV_WORN=0: every caller builds what it built before.
AI-generated (Claude) for skink52. Rendered and measured offline, not compiled, not seen in game.
"""
import os, math, zlib
import numpy as np
import mv_bevel as BV

ON = BV.ON and os.environ.get('MV_WORN', '1') != '0'
STATS = dict(stones=0, ends=0, tris=0)
HEAD = 92.0                 # u over the ground: up to here a wall end is smooth to walk along


def rng(*key):
    """an own random stream for a place: no other draw of the build moves"""
    return np.random.RandomState(zlib.crc32(' '.join('%.0f' % k if isinstance(k, (int, float)) else str(k) for k in key).encode()) & 0x7fffffff)


def _count(sh):
    STATS['stones'] += 1; STATS['tris'] += sum(len(f) - 2 for f in sh[1])
    return sh


def stone(F, t0, t1, s0, s1, z0, z1, mat, r=(4.0, 4.0, 4.0, 4.0), rt=3.0, free=(True, True, True, True), bottom=None, cseg=1, seg=1):
    """r: the radius of the corners (t0 s0), (t1 s0), (t1 s1), (t0 s1); free: which sides (t0, t1, s0, s1) show"""
    return _count(BV.bbox(F, t0, t1, s0, s1, z0, z1, mat, r=tuple(r), rt=rt, seg=seg, cseg=cseg, free=free, bottom=bottom))


def cuts(a, b, ln, r, jit=0.22):
    """a .. b cut into pieces of about ln, the joints moved by up to jit of a piece"""
    n = max(1, int(round((b - a) / float(ln)))); c = np.linspace(a, b, n + 1)
    if n > 1: c[1:-1] += r.uniform(-jit, jit, n - 1) * (b - a) / n
    return [float(v) for v in c]


def slabs(F, t0, t1, s0, s1, top, h, mat, seed, ln=92.0, wd=130.0, out=2.0, lift=1.2, r=5.0, rt=3.5, free=(True, True, True, True), bottom=None, skip=()):
    """stone slabs over t0 .. t1 x s0 .. s1, h thick, their tops 0 .. lift u over `top`, `out` u past the free sides. ln / wd: about how
    long and wide a slab is (longer side first, whichever way the strip runs). skip: [(t0, t1)] left open (a flight comes up there)"""
    R = rng('slabs', seed, t0, t1, s0, s1, top); out_ = []
    if (t1 - t0) < (s1 - s0): la, lb = wd, ln
    else: la, lb = ln, wd
    o = [out if q else 0.0 for q in free]
    rows = cuts(s0 - o[2], s1 + o[3], lb, R, 0.1)
    for j in range(len(rows) - 1):
        a, b = rows[j], rows[j + 1]; f2 = free[2] if j == 0 else True; f3 = free[3] if j == len(rows) - 2 else True
        spans = []; p = t0 - o[0]
        for (g0, g1) in sorted(skip):
            if g0 > p + 6.0: spans.append((p, g0))
            p = max(p, g1)
        if t1 + o[1] > p + 6.0: spans.append((p, t1 + o[1]))
        for (p0, p1) in spans:
            cs = cuts(p0, p1, la, R)
            for i in range(len(cs) - 1):
                e0 = abs(cs[i] - (t0 - o[0])) < 0.1; e1 = abs(cs[i + 1] - (t1 + o[1])) < 0.1
                f0 = free[0] if e0 else True; f1 = free[1] if e1 else True
                k = lambda edge, side: float(R.uniform(0.7, 1.5)) * r if edge and side else 1.2      # only the roof's own corners are worn round
                rr = (k(e0, j == 0), k(e1, j == 0), k(e1, j == len(rows) - 2), k(e0, j == len(rows) - 2))
                out_.append(stone(F, cs[i], cs[i + 1], a, b, top - h, top + float(R.uniform(0.0, lift)), mat, r=rr, rt=rt * float(R.uniform(0.8, 1.25)), free=(f0, f1, f2, f3), bottom=bottom))
    return out_


def ring(F, outer, inner, top, h, mat, seed, **kw):
    """slabs on the part of a roof that shows round the storey standing on it. outer / inner = (t0, t1, s0, s1); inner None: the whole roof"""
    if inner is None: return slabs(F, *outer, top, h, mat, seed, **kw)
    t0, t1, s0, s1 = outer; a0, a1, b0, b1 = inner[0] + 3.0, inner[1] - 3.0, inner[2] + 3.0, inner[3] - 3.0       # 3 u under the storey
    out = []; n = 0
    if b0 - s0 > 6.0: out += slabs(F, t0, t1, s0, b0, top, h, mat, '%s 1' % seed, free=(True, True, True, False), **kw)
    if s1 - b1 > 6.0: out += slabs(F, t0, t1, b1, s1, top, h, mat, '%s 2' % seed, free=(True, True, False, True), **kw)
    if a0 - t0 > 6.0: out += slabs(F, t0, a0, b0, b1, top, h, mat, '%s 3' % seed, free=(True, False, False, False), **kw)
    if t1 - a1 > 6.0: out += slabs(F, a1, t1, b0, b1, top, h, mat, '%s 4' % seed, free=(False, True, False, False), **kw)
    return out


def broken_end(F, te, sd, hs, zf, g, ztop, prof, seed, zs, mat, split=1.18):
    """a collapsed wall's end at t = te, the gap toward sd (+1: larger t). hs: half thickness; zf: the foot (in the ground), g: the ground
    beside it, ztop: up to where; prof = [(height over g, reach)]: how far the courses reach out from te up to that height, linear between the
    last two; zs: the course lines (mv_khmer.course_lines). -> shapes"""
    R = rng('end', seed, te, F.a[0], F.a[1]); out = []; STATS['ends'] += 1
    hh = [p[0] for p in prof]; ee = [p[1] for p in prof]
    def reach(h):
        if h <= hh[0]: return ee[0]
        for k in range(1, len(hh)):
            if h <= hh[k]: return ee[k] if k < len(hh) - 1 else ee[k - 1] + (ee[k] - ee[k - 1]) * (h - hh[k - 1]) / max(1.0, hh[k] - hh[k - 1])
        return ee[-1]
    def put(x0, x1, s0, s1, z0, z1, end, rs, rt, both=(True, True)):
        """x from te toward the gap"""
        t0, t1 = sorted((te + sd * x0, te + sd * x1)); a, b = rs if end else (0.0, 0.0)
        r_ = (0.0, a, b, 0.0) if sd > 0 else (a, 0.0, 0.0, b)
        fr = ((False, end) if sd > 0 else (end, False)) + both
        out.append(stone(F, t0, t1, s0, s1, z0, z1, mat, r=r_, rt=rt, free=fr))
    last = None
    for k in range(len(zs) - 1):
        z0, z1 = zs[k], zs[k + 1]; hz = (z0 + z1) / 2.0 - g; low = z0 - g < HEAD
        e0 = reach(hz)
        n = 1 if low or hs < 14.0 or R.rand() < 0.35 else 2                     # above the head some courses are two stones across
        m = float(R.uniform(-0.22, 0.22)) * hs; js = [(-hs, hs)] if n == 1 else [(-hs, m), (m, hs)]
        for q, (a, b) in enumerate(js):
            jit = float(R.uniform(-1.0, 0.0)) if low else float(R.uniform(-0.38, 0.2)) * min(e0, 40.0)
            e = max(4.0, e0 + jit); face = lambda: float(R.uniform(1.4, 2.2) if low else R.choice((-1.0, 1.0)) * R.uniform(0.6, 2.4))
            sa = a - face() if q == 0 else a; sb = b + face() if q == n - 1 else b
            w = lambda: float(R.uniform(12.0, 17.0) if R.rand() < 0.22 else R.uniform(5.0, 11.0))
            rs = (w() if q == 0 else 2.0, w() if q == n - 1 else 2.0); rt = float(R.uniform(2.2, 4.2))
            if e > 52.0:                                                    # an inner stone and a corner stone, the joint moving course by course
                L = float(R.uniform(26.0, 44.0)) if k % 2 else float(R.uniform(40.0, 0.62 * e + 10.0)); L = min(L, e - 14.0)
                put(-4.0, e - L, sa, sb, z0, z1, False, None, rt, (q == 0, q == n - 1)); put(e - L, e, sa, sb, z0, z1, True, rs, rt)
            else: put(-4.0, e, sa, sb, z0, z1, True, rs, rt)
    return out


def steps(F, t0, t1, s_in, s_out, zb, zt, mat, seed, ln=62.0):
    """one worn step: a row of stones along t from s_in (4 u under the step above) to s_out, its top at zt, dented by up to 1 u"""
    R = rng('steps', seed, t0, t1, s_out, zt); sg = 1.0 if s_out > s_in else -1.0; out = []; cs = cuts(t0, t1, ln, R)
    e_ = 0.9 * (int(round(zt / 8.0)) % 3); cs[0] -= e_; cs[-1] += e_                 # no two steps of a flight end in one plane
    for i in range(len(cs) - 1):
        a, b = sorted((s_in - sg * 4.0, s_out + sg * float(R.uniform(-1.4, 0.8)))); w = [float(v) for v in R.uniform(1.5, 5.0, 2)]
        rr = (0.0, 0.0, w[0], w[1]) if sg > 0 else (w[0], w[1], 0.0, 0.0)
        out.append(stone(F, cs[i], cs[i + 1], a, b, zb, zt - float(R.uniform(0.0, 0.9)), mat, r=rr, rt=float(R.uniform(1.6, 2.8)), free=(True, True, sg < 0, sg > 0)))
    return out


def frame_of(f2):
    """mv_temple's frame function (s, u) -> (x, y) as a mv_khmer.Frame with t = s, s = u"""
    import mv_khmer as KH
    a = np.asarray(f2(0.0, 0.0), float); return KH.Frame(a, np.asarray(f2(1.0, 0.0), float) - a, np.asarray(f2(0.0, 1.0), float) - a)


def selftest():
    import mv_khmer as KH, primitives as P
    F = KH.Frame((0.0, 0.0), (0.0, 1.0), (-1.0, 0.0)); bad = 0
    sh = slabs(F, 0, 400, 0, 90, 100, 20, 'm', 1) + ring(F, (0, 300, 0, 200), (40, 260, 30, 170), 50, 18, 'm', 2) + steps(F, 0, 152, 30, 44, 0, 20, 'm', 3)
    for sd in (1, -1): sh += broken_end(F, 100.0, sd, 32.0, -64.0, 0.0, 456.0, [(128, 84), (264, 44), (456, 7)], 5, [float(z) for z in np.arange(-64, 457, 26)], 'm')
    for s in sh:
        q = P.check(s)
        if q or P.volume(s) <= 0: bad += 1; print(q[:2])
    print('mv_worn: %d stones, %d bad, %s' % (len(sh), bad, STATS)); return bad


if __name__ == '__main__': raise SystemExit(1 if selftest() else 0)
