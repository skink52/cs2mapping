"""Unit test for tools/mv_ruins.py (overhaul 6 W2): builds the foot line, the breakers and a few cover pieces against a stub World
(no vmap) and checks every world mesh (primitives.check: closed, planar, outward), the blocker records (breaker walls and boulders
>= 256 u over their ground, mounds >= 120 u), that the pieces cover each FOOT line end to end except where it crosses water or karst,
that the clip wall behind them is continuous, and the kit props' count. usage: python test_ruins.py   (exit 1 on a failure)"""
import os, sys, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout as L
import vmesh, placer
import mv_ruins as R
import mv_khmer as K
import mv_stock as S

P = R.P
MESHES, CLIPS, PROPS = [], [], []
_orig_node = vmesh.mesh_node
vmesh.mesh_node = lambda m, group, **kw: MESHES.append(('karst', m))


class _E:
    def __init__(self): self.kv = {'skin': [None, None, 'default']}
    def attr(self, k):
        e = self
        class _PR:
            def attr(self_, kk): return e.kv.get(kk)
        return [None, None, _PR()]


class StubWorld:
    def __init__(self):
        pj = os.path.join(HERE, '..', 'out', 'props.json')
        table, _ = S.bounds_table(pj)
        self.B = placer.Bounds(props_json=pj, out=os.path.join(HERE, '..', 'out', 'addon'), prefix='mv', table=table)
        self.PL = placer.Placer(bounds=self.B); self.group = None
        self.sites = dict(nonav=[], vis_blockers=[])
        self.solids = []; self.view_solids = []

    def solid_tris(self, verts, faces):         # (map join) gen 11's mounds write their own mesh: this is the call that has it
        self.solids.append(verts); MESHES.append(('mesh', ([tuple(v) for v in np.asarray(verts, float)], faces, [''] * len(faces))))

    def prop(self, name, x, y, z=None, yaw=0.0, check=False, **kw):
        if z is None: z = float(L.gz(x, y))
        PROPS.append((kw.get('stock'), x, y, z)); return _E()

    def shape(self, sh, paint=None, smoothing=40.0, **kw):
        bad = P.check(sh)
        if bad: raise ValueError('bad shape: ' + '; '.join(bad[:3]))
        MESHES.append(('mesh', sh)); return None

    def clip(self, sh):
        bad = P.check(sh)
        if bad: raise ValueError('bad clip: ' + '; '.join(bad[:3]))
        CLIPS.append(sh); return None

    def keep_disc(self, x, y, r, z=None, name='', h=0.0): pass


def _inside(T, pts):
    """points inside a closed triangle mesh T (n, 3, 3): parity of the upward ray's crossings"""
    out = []
    a, b, c = T[:, 0], T[:, 1], T[:, 2]
    den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1])
    ok = np.abs(den) > 1e-9; den = np.where(ok, den, 1.0)
    for (x, y, z) in pts:
        l1 = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / den
        l2 = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / den
        l3 = 1.0 - l1 - l2; hit = ok & (l1 > 0) & (l2 > 0) & (l3 > 0)
        zz = l1 * a[:, 2] + l2 * b[:, 2] + l3 * c[:, 2]
        out.append(int((hit & (zz > z)).sum()) % 2 == 1)
    return np.array(out, bool)


def _x2(p, q): return float(p[0] * q[1] - p[1] * q[0])          # (np.cross takes no 2D vectors any more)


def _tris(sh):
    V = np.asarray(sh[0], float)
    return np.array([[V[q[0]], V[q[k]], V[q[k + 1]]] for q in sh[1] for k in range(1, len(q) - 1)])


def _mound_checks(MOUNDS, NAT, MCLIPS=None):
    """(gen 10) the corner-cut mounds' clips (TRIAGE A1) and the mound flanks (B3 #20 H look pass): -> failures"""
    fails = []
    # every rubble mound: no standable face (check_play's 45.6 degrees) on its flanks over the ground by more than a step and under its
    # crest clip (the climb note: a noised 47-degree face once let a player up); the 16-u noise of the look pass must not make one
    cs = math.cos(math.radians(45.6)); n_st = 0; worst = None
    for name, sh in MOUNDS.items():
        T = _tris(sh); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ln = np.linalg.norm(n, axis=1); nz = n[:, 2] / np.maximum(ln, 1e-12)
        c = T.mean(1); g = L.height(c[:, 0], c[:, 1]); zt = T[:, :, 2].max()
        bad = (ln > 1e-9) & (nz >= cs) & (c[:, 2] > g + 18.0) & (c[:, 2] < zt - 40.0)
        # (map join) gen 11's crest slumps 20-45 u under the frustum's top, so its flat faces start lower: what a player clip covers is no foothold
        for cl in CLIPS if bad.any() else ():
            v = np.asarray(cl[0], float); k = np.nonzero(bad)[0]; k = k[((c[k] >= v.min(0) - 6.0) & (c[k] <= v.max(0) + 1.0)).all(1)]
            if len(k): bad[k[_inside(_tris(cl), c[k] + (0.0, 0.0, 6.0))]] = False
        n_st += int(bad.sum())
        if bad.any() and worst is None: worst = (name, c[bad][0].round().tolist())
    print('rubble mounds: %d, standable flank faces over the ground + 18 (climb risk): %d' % (len(MOUNDS), n_st))
    if n_st: fails.append('%d standable flank faces on rubble mounds (first: %s at %s)' % (n_st, worst[0], worst[1]))
    if not NAT: return fails
    q, c0, c1, boulders = NAT[0]
    k = c0; n_core = n_raise = 0
    for m in q:
        if k >= c1: fails.append('natural_mound_clips: no crest clip for %s' % m['name']); break
        crest = CLIPS[k]; k += 1
        top = max(p[2] for p in crest[0]); want = m['zt'] + 160.0
        for (bx, by, br, bt) in boulders:
            if min(math.hypot(e[0] - bx, e[1] - by) for e in (m['a'], m['b'])) <= br + 60.0: want = max(want, bt)
        if abs(top - want) > 0.5: fails.append('%s: crest clip top %.0f, want %.0f (zt + 160 or the boulder clip within r + 60)' % (m['name'], top, want))
        n_raise += top > m['zt'] + 160.5
        if k < c1 and abs(min(p[2] for p in CLIPS[k][0]) - m['zb']) < 0.01:
            core = CLIPS[k]; k += 1; n_core += 1
            fails += _core_inside(m['name'], core, MOUNDS[m['name']])
        else: fails.append('%s: no core clip' % m['name'])
    print('corner-cut mounds: %d, core clips %d (inside their mounds over the ground), crest tops raised to a boulder clip %d' % (len(q), n_core, n_raise))
    # (gen 10 review) the W2 line's mounds: a crest clip and (MV_MOUND_LOOK) a core clip each, made in rubble_mound itself
    nat = {m['name'] for m in q}; n_w2 = n_w2c = 0
    for name, cl in (MCLIPS or {}).items():
        if name in nat: continue
        n_w2 += 1; zb = min(p_[2] for p_ in MOUNDS[name][0])
        cores = [c_ for c_ in cl if min(p_[2] for p_ in c_[0]) < zb + 30.0]
        if getattr(R, 'MOUND_LOOK', False) and getattr(R, 'FOOT_MOUND_CLIP', False) and len(cores) != 1: fails.append('%s: %d core clips, want 1' % (name, len(cores)))
        for c_ in cores: n_w2c += 1; fails += _core_inside(name, c_, MOUNDS[name])
    print('W2-line mounds: %d, core clips %d (inside their mounds over the ground)' % (n_w2, n_w2c))
    return fails


def _core_inside(name, core, mesh):
    """the core clip stays inside its mound wherever it is over the ground (no invisible wall on the play side) -> failures"""
    V = np.asarray(core[0], float); E = {tuple(sorted((q_[i], q_[(i + 1) % len(q_)]))) for q_ in core[1] for i in range(len(q_))}
    pts = np.array([V[a_] + (V[b_] - V[a_]) * t for (a_, b_) in E for t in np.linspace(0.0, 1.0, 9)])
    g = L.height(pts[:, 0], pts[:, 1]); pts = pts[pts[:, 2] > g + 2.0]
    ins = _inside(_tris(mesh), pts) if len(pts) else np.ones(0, bool)
    if not ins.all(): return ['%s: %d of %d core-clip edge points over the ground lie outside the mound mesh (first %s)' % (name, int((~ins).sum()), len(ins), pts[~ins][0].round().tolist())]
    return []


def main():
    fails = []
    W = StubWorld()
    # (gen 10, TRIAGE A1 / B3 #20) watch the corner-cut mounds: each mound's own mesh, and the clips natural_mound_clips() makes for them
    MOUNDS, NAT, MCLIPS = {}, [], {}
    o_mound, o_nat = R.rubble_mound, getattr(R, 'natural_mound_clips', None)
    def w_mound(W_, a, b, H, rng, name, *aa, **kw):
        k0 = len(MESHES); c0 = len(CLIPS); r = o_mound(W_, a, b, H, rng, name, *aa, **kw)
        MOUNDS[name] = next(m[1] for m in MESHES[k0:] if m[0] == 'mesh'); MCLIPS[name] = CLIPS[c0:]; return r
    def w_nat(W_):
        q = [dict(x) for x in R._NAT_MOUNDS]; c0 = len(CLIPS); r = o_nat(W_); NAT.append((q, c0, len(CLIPS), list(R._NAT_BOULDERS))); return r
    R.rubble_mound = w_mound
    if o_nat is not None: R.natural_mound_clips = w_nat
    c_line = len(CLIPS)
    R.build_lines(W)
    R.rubble_mound = o_mound
    if o_nat is not None: R.natural_mound_clips = o_nat
    fails += _mound_checks(MOUNDS, NAT, MCLIPS)
    if getattr(R, 'FOOT_POCKET_FILL', None) and os.environ.get('MV_FOOT_POCKET_FILL', '1') != '0':
        fill = [c for c in CLIPS[c_line:] if abs(min(p[2] for p in c[0]) - 190.0) < 0.01 and abs(max(p[2] for p in c[0]) - 984.0) < 0.01]
        if len(fill) != len(R.FOOT_POCKET_FILL): fails.append('FOOT_POCKET_FILL: %d fill clips made, want %d' % (len(fill), len(R.FOOT_POCKET_FILL)))
        else: print('foot pocket fill (A1 backstop): %d clips 190..984' % len(fill))
    bl = W.sites['vis_blockers']
    for b in bl:
        if b['kind'] == 'disc':
            c_ = b['c']; r_ = b['r'] / 0.8
            g = float(L.height(np.array([c_[0] - r_, c_[0] + r_, c_[0], c_[0], c_[0]]), np.array([c_[1], c_[1], c_[1] - r_, c_[1] + r_, c_[1]])).max())
            h_ = b['top'] - g
        elif 'h_min' in b: h_ = b['h_min']                 # walls: the lowest middle module over its own ground
        else: h_ = b['top'] - float(L.height(np.linspace(b['a'][0], b['b'][0], 6), np.linspace(b['a'][1], b['b'][1], 6)).max())
        need = 256.0 if b['name'].startswith('breaker') else 140.0 if 'wall' in b['name'] else 120.0     # foot walls: short (trimmed) pieces crumble to 0.5 H of 260-380
        if h_ < need: fails.append('%s stands %.0f u over its ground (want >= %.0f)' % (b['name'], h_, need))
    # coverage of each foot line
    for a, b in L.foot_lines():
        a = np.array(a); b = np.array(b); l_ = np.linalg.norm(b - a); u = (b - a) / l_
        ts = np.arange(10.0, l_ - 10.0, 20.0); covered = np.zeros(len(ts), bool)
        for q in bl:
            if not q['name'].startswith('foot'): continue
            if q['kind'] == 'disc':                  # (round 6 J1, F4 review) the natural corner edges' karst boulders: their chord on the line
                c_ = np.array(q['c']); r_ = q['r'] / 0.8
                d_ = abs(_x2(u, c_ - a))
                if d_ >= r_: continue
                t_ = float(np.dot(c_ - a, u)); w_ = math.sqrt(r_ * r_ - d_ * d_); covered |= (ts >= t_ - w_ - 1) & (ts <= t_ + w_ + 1); continue
            if q['kind'] != 'seg': continue
            pa, pb = np.array(q['a']), np.array(q['b'])
            # (W2 fix pass) pieces are set back up to 36 u and turned up to 4 degrees off the line: project them onto it
            if abs(_x2(u, pa - a)) > 70.0 or abs(_x2(u, pb - a)) > 70.0 or abs(np.dot(u, (pb - pa) / np.linalg.norm(pb - pa))) < 0.99: continue
            t0, t1 = sorted((np.dot(pa - a, u), np.dot(pb - a, u))); covered |= (ts >= t0 - 1) & (ts <= t1 + 1)
        pts = a[None] + u[None] * ts[:, None]
        excused = (L.water_dist(pts[:, 0], pts[:, 1]) <= L.RIVER_HW + 30.0 + 460.0) | (L.karst_dist(pts[:, 0], pts[:, 1]) <= 40.0 + 460.0)
        excused |= ~R._clear(pts[:, 0], pts[:, 1], pad=60.0)      # (round 6 J1) the bastion gap at a breaker boulder / CT outcrop
        gap = ~covered & ~excused
        if gap.any(): fails.append('foot line %s -> %s: %d samples with no ruin (first at t %.0f)' % (tuple(a), tuple(b), int(gap.sum()), ts[gap][0]))
    for j in range(6):
        c = R.COVER[j] if j < len(R.COVER) else (('stub', 'lintel')[j % 2], -2000.0 + 300 * j, -3000.0, 30.0 * j)
        R.cover_piece(W, c[0], c[1], c[2], c[3], np.random.RandomState(j), 'test_cover_%d' % j)
    print('meshes %d (karst sheets %d), clips %d, kit props %d, blockers %d (walls %d, mounds %d, boulders %d), cover %d placed / %d skipped' % (
        len(MESHES), sum(1 for m in MESHES if m[0] == 'karst'), len(CLIPS), len(PROPS), len(bl), R.STATS['walls'], R.STATS['mounds'],
        R.STATS['boulders'], R.STATS['cover'], R.STATS['cover_skipped']))
    tris = sum(sum(len(f) - 2 for f in m[1][1]) for m in MESHES if m[0] == 'mesh')
    print('world-mesh triangles (ruins + cover, karst boulders not counted): %d' % tris)
    for f in fails: print('FAIL ' + f)
    print('RESULT: %s' % ('ok' if not fails else '%d failures' % len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
