"""nav_flood.py: do the paths left open to bots hang together in the finished map, solids included, and open them where they do not? AI-generated (Claude) for skink52.

  python tools/nav_flood.py <map.vmap>            check with data/nav_open.json as it is; exit 1 when a flag, a base, a deploy point or a strip is cut off
  python tools/nav_flood.py <map.vmap> --fix      writes data/nav_open.json: 64 u cells that get no NONAV box, along the shortest ways round what stands in a strip (play_nav.py reads it)

The compiler drops every nav piece no seed reaches ("IslandRemoval"): the first compile lost the whole path from the East base to flags D and E, because a NONAV box and a house
corner left no room for a man between them. The boxes alone looked fine. Here: a raster of 16 u, blocked where a solid face lies 20 to 70 u over the ground of the layout (12 u cells first,
then grown by the hull radius 16 and a margin of 8), deep water, and the NONAV boxes of play_nav.py grown by 16. Estimate: the compile confirms it."""
import argparse, json, os, sys, types
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path[:0] = [os.path.join(HERE, 'gen'), HERE, os.path.join(ROOT, '..', '..', 'tools')]
import numpy as np
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
import faceindex as FI, layout_core as core, play_nav as N

CELL, HULL, MARGIN = 8, 16, 8
OPEN = ROOT + '/data/nav_open.json'


LOW, HIGH, TOP = 20, 66, 71                                           # a step, what a man can jump on, a man crouched or standing


def solids(vmap, gz, x0, y0):
    """cells of 8 u where a solid lies over the ground gz: (more than a step: go round it; more than a jump: no way)"""
    sc = FI.load(vmap); T = sc.tris; nx, ny = gz.shape; lo, hi = T[:, :, 2].min(1), T[:, :, 2].max(1); block, wall = np.zeros((nx, ny), bool), np.zeros((nx, ny), bool)
    for t in T[(sc.flags & 1 > 0) & (hi - lo > 1) & (hi > -230) & (lo < 330)]:
        m = max(np.linalg.norm(t[1] - t[0]), np.linalg.norm(t[2] - t[0]), np.linalg.norm(t[2] - t[1])); s = min(500, max(1, int(m / 6)))
        a, b = np.meshgrid(np.arange(s + 1) / s, np.arange(s + 1) / s); q = a + b <= 1.0001; a, b = a[q], b[q]; p = t[0] + a[:, None] * (t[1] - t[0]) + b[:, None] * (t[2] - t[0])
        u, v = np.floor((p[:, 0] - x0) / CELL).astype(int), np.floor((p[:, 1] - y0) / CELL).astype(int); ok = (u >= 0) & (u < nx) & (v >= 0) & (v < ny); u, v = u[ok], v[ok]; h = p[ok, 2] - gz[u, v]
        q = (h > LOW) & (h < TOP); block[u[q], v[q]] = True; q = (h > HIGH - 6) & (h < TOP + 1); wall[u[q], v[q]] = True
    for p in sc.props:
        if str(p['solid']) == '0' or not p['foot']: continue
        lo, hi = p['foot']; a, b = [max(0, int((lo[n] - (x0, y0)[n]) / CELL)) for n in (0, 1)]; c, d = [int((hi[n] - (x0, y0)[n]) / CELL) + 1 for n in (0, 1)]; z = gz[a:c, b:d]; on = np.ones(z.shape, bool)
        f = (FI.fact(p['model']) or {}).get('phys', {}).get('bands', {}).get('foot')
        if f and z.size:                                                                     # `foot` is a box along the map's axes: turn the model's own footprint instead
            t = np.radians(p['angles'][1]); co, si = np.cos(t), np.sin(t); k = (hi[0] - lo[0]) / max(1, (f[2] - f[0]) * abs(co) + (f[3] - f[1]) * abs(si))
            u, v = np.meshgrid(x0 + (np.arange(a, a + z.shape[0]) + .5) * CELL - p['origin'][0], y0 + (np.arange(b, b + z.shape[1]) + .5) * CELL - p['origin'][1], indexing='ij'); q, w = (u * co + v * si) / k, (-u * si + v * co) / k
            on = (q > f[0] - 4) & (q < f[2] + 4) & (w > f[1] - 4) & (w < f[3] + 4)
        block[a:c, b:d] |= on & (lo[2] < z + TOP) & (hi[2] > z + LOW); wall[a:c, b:d] |= on & (lo[2] < z + TOP) & (hi[2] > z + HIGH)
    return block, wall


def grow(m, r):
    d = int(round(r / CELL)); return ndimage.binary_dilation(m, np.ones((2 * d + 1, 2 * d + 1))) if d else m


class Flood:
    def __init__(self, vmap):
        self.C = C = types.SimpleNamespace(d=json.load(open(ROOT + '/data/layout_blockout.json', encoding='utf8')), core=core); R = self.R = core.Raster(core.Layout(ROOT + '/data/layout_blockout.json'))
        self.x0, self.y0, _, _, keep, _ = N.grid(C); m = int(N.CELL // CELL); self.nx, self.ny = keep.shape[0] * m, keep.shape[1] * m
        self.X, self.Y = np.meshgrid(self.x0 + (np.arange(self.nx) + .5) * CELL, self.y0 + (np.arange(self.ny) + .5) * CELL, indexing='ij')
        i = np.clip(((self.X - R.x0) / R.cell).astype(int), 0, R.nx - 1); j = np.clip(((self.Y - R.y0) / R.cell).astype(int), 0, R.ny - 1); gz, wet = R.ground[j, i], R.water[j, i] - R.ground[j, i] > 60
        self.block, self.wall = solids(vmap, gz, self.x0, self.y0); self.field = core.inside(self.X, self.Y, np.array(C.d['boundary'], float)) & ~wet
        self.men = self.field & ~grow(self.block, HULL + MARGIN)                                                                     # where a man fits, boxes or not
        lab, n = ndimage.label(self.men); self.men = lab == int(np.argmax(ndimage.sum(self.men, lab, range(1, n + 1)))) + 1                 # no closed-in corners
        self.points = [('flag ' + f['id'], f['at']) for f in C.d['flags']] + [('base ' + k, b['at']) for k, b in C.d['bases'].items()] + [('deploy %s %s %d' % (f['id'], s['side'], n), s['at']) for f in C.d['flags'] for n, s in enumerate(f['spawns'])]

    def open(self):
        """(cells open to bots now, NONAV boxes)"""
        x0, y0, _, _, keep, play = N.grid(self.C); no, may = N.closed(keep, play); B = N.boxes(no, may); nonav = np.zeros((self.nx, self.ny), bool); m = int(N.CELL // CELL)
        for i, j, a, b in B: nonav[i * m:a * m, j * m:b * m] = True
        return self.field & ~grow(self.wall, HULL) & ~grow(nonav, HULL), len(B)

    def near(self, mask, at, r=200):
        d = np.where(mask, np.hypot(self.X - at[0], self.Y - at[1]), 1e9); k = int(d.argmin()); return np.unravel_index(k, d.shape) if d.flat[k] < r else None

    def report(self):
        ok, boxes = self.open(); lab, n = ndimage.label(ok); size = ndimage.sum(ok, lab, range(1, n + 1)); big = int(np.argmax(size)) + 1; far = []
        for tag, at in self.points:
            r = 48 if tag.startswith('deploy') else 260
            if not (lab[np.hypot(self.X - at[0], self.Y - at[1]) < r] == big).any(): far.append(tag)
        for s in self.C.d['nav']['strips']:
            L = [q for q in s['line']]; miss = [q for q in L if not (lab[np.hypot(self.X - q[0], self.Y - q[1]) < 110] == big).any()]
            if len(miss) > len(L) / 5: far.append('strip %s: %d of %d points, first %s' % (s['why'], len(miss), len(L), miss[0]))
        print('%d boxes; open ground %d cells of 16 u in %d pieces, the biggest %.0f %%' % (boxes, ok.sum() / 4, (size > 60).sum(), 100 * size.max() / ok.sum())); print('cut off: %s' % ('; '.join(far) or 'none')); return far

    def fix(self):
        """the shortest way a man fits through for each strip and from each deploy point to its flag; ground outside the open cells costs four times as much"""
        ok, _ = self.open(); nx, ny = self.nx, self.ny; idx = -np.ones((nx, ny), int); idx[self.men] = np.arange(self.men.sum()); cost = np.where(ok, 1.0, 4.0); I, J, W = [], [], []
        for di, dj, w in ((1, 0, 1.0), (0, 1, 1.0), (1, 1, 1.414), (1, -1, 1.414)):
            a = (slice(0, nx - di), slice(max(0, -dj), ny - max(0, dj))); b = (slice(di, nx), slice(max(0, dj), ny - max(0, -dj))); q = self.men[a] & self.men[b]; I.append(idx[a][q]); J.append(idx[b][q]); W.append(w * (cost[a][q] + cost[b][q]) / 2)
        G = coo_matrix((np.concatenate(W), (np.concatenate(I), np.concatenate(J))), (self.men.sum(),) * 2).tocsr(); where = np.argwhere(self.men); want = np.zeros((nx, ny), bool); lost = []; F = {f['id']: f['at'] for f in self.C.d['flags']}
        jobs = [(s['why'], s['line'][0], s['line'][len(s['line']) // 2]) for s in self.C.d['nav']['strips']] + [(s['why'], s['line'][-1], s['line'][len(s['line']) // 2]) for s in self.C.d['nav']['strips']] + [(t, at, F[t.split()[1]]) for t, at in self.points if t.startswith('deploy')]
        jobs += [('flag ' + k, at, F['C']) for k, at in F.items()] + [('base ' + k, b['at'], F['C']) for k, b in self.C.d['bases'].items()]
        for tag, a, b in jobs:
            p, q = self.near(self.men, a, 260), self.near(self.men, b, 260)
            if p is None or q is None: lost.append(tag); continue
            d, pre = dijkstra(G, directed=False, indices=idx[p], return_predecessors=True, limit=1e6); k = idx[q]
            if not np.isfinite(d[k]): lost.append(tag); continue
            while k >= 0: want[tuple(where[k])] = True; k = pre[k]
        m = int(N.CELL // CELL); w = grow(want, HULL + MARGIN); cells = w.reshape(nx // m, m, ny // m, m).any((1, 3)); keep = N.grid(self.C)[4]; new = np.argwhere(cells & ~keep)
        old = json.load(open(OPEN, encoding='utf8'))['cells'] if os.path.exists(OPEN) else []; new = sorted({tuple(q) for q in old} | {(float(self.x0 + (i + .5) * N.CELL), float(self.y0 + (j + .5) * N.CELL)) for i, j in new})
        open(OPEN, 'w', encoding='utf8', newline='\n').write(json.dumps({'note': 'centres of 64 u cells left open to bots so that they get round what stands in a strip; written by tools/nav_flood.py --fix', 'cells': new}) + '\n'); print('opened %d cells (%d in all); no way at all for: %s' % (len(new) - len(old), len(new), lost or 'none'))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('vmap'); ap.add_argument('--fix', action='store_true'); a = ap.parse_args(argv); F = Flood(a.vmap); far = F.report()
    if a.fix:
        F.fix(); far = F.report()
    return int(bool(far))


if __name__ == '__main__': sys.exit(main())
