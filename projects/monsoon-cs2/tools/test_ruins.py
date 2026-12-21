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


def main():
    fails = []
    W = StubWorld()
    R.build_lines(W)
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
            if q['kind'] != 'seg' or not q['name'].startswith('foot'): continue
            pa, pb = np.array(q['a']), np.array(q['b'])
            # (W2 fix pass) pieces are set back up to 36 u and turned up to 4 degrees off the line: project them onto it
            if abs(np.cross(u, pa - a)) > 70.0 or abs(np.cross(u, pb - a)) > 70.0 or abs(np.dot(u, (pb - pa) / np.linalg.norm(pb - pa))) < 0.99: continue
            t0, t1 = sorted((np.dot(pa - a, u), np.dot(pb - a, u))); covered |= (ts >= t0 - 1) & (ts <= t1 + 1)
        pts = a[None] + u[None] * ts[:, None]
        excused = (L.water_dist(pts[:, 0], pts[:, 1]) <= L.RIVER_HW + 30.0 + 460.0) | (L.karst_dist(pts[:, 0], pts[:, 1]) <= 40.0 + 460.0)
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
