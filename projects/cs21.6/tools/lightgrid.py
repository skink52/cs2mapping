"""The brightness 1.6 baked on every cell of the floor players can reach, and what CS2 baked there.

usage: python -I tools/lightgrid.py <1.6 map .bsp> <_gen/maps.json> [--vpk <compiled map .vpk>] [--out cells.json]
Floor: a 32 u grid walked from the spawns (step or jump up to 64 u, any drop, ladders). 1.6: the lightmap (0-255, what the engine
multiplies the texture with) of the face under the cell. CS2: the up-facing light of the probe 40 u over the floor, from the
compiled probe atlas (tools/probecheck.py), linear. AI-generated (Claude) for skink52, 27 Dec 2026.
"""
import argparse, glob, json, math, os, subprocess, sys, tempfile
from collections import deque
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'goldsrc'))
from bsp import BSP   # noqa: E402
STEP, UP = 32.0, 64.0


def floors(b, seeds):
    """(n,3) feet positions (1.6 coordinates) reachable on foot from the seeds (1.6 spawn origins, 36 u over the floor)"""
    lo = np.floor(np.array(b.models[0]['mins'], float) / STEP) * STEP; hi = np.array(b.models[0]['maxs'], float)
    nx, ny = (int(math.ceil((hi[k] - lo[k]) / STEP)) for k in (0, 1)); zs = np.arange(lo[2] - 8, hi[2] + 80, 4.0)
    X, Y = np.meshgrid(lo[0] + (np.arange(nx) + .5) * STEP, lo[1] + (np.arange(ny) + .5) * STEP, indexing='ij')
    air = np.stack([(b.point_contents(np.stack([X, Y, np.full_like(X, z)], -1), 1) == -1) for z in zs], -1)     # hull 1: a standing player's middle
    cell = {}
    for i in range(nx):
        for j in range(ny):
            a = air[i, j]; k = np.where(a[1:] & ~a[:-1])[0] + 1
            if len(k): cell[i, j] = k
    lad = [(np.array(b.models[int(e['model'][1:])]['mins'], float) - 40, np.array(b.models[int(e['model'][1:])]['maxs'], float) + 40)
           for e in b.entities if e.get('classname') == 'func_ladder' and e.get('model', '').startswith('*')]
    seen = set(); q = deque()
    for s in seeds:
        i, j = int((s[0] - lo[0]) // STEP), int((s[1] - lo[1]) // STEP)
        for k in cell.get((i, j), ()):
            if abs(zs[k] - s[2]) < 40 and (i, j, k) not in seen: seen.add((i, j, k)); q.append((i, j, k))
    while q:
        i, j, k = q.popleft(); p = np.array([lo[0] + (i + .5) * STEP, lo[1] + (j + .5) * STEP, zs[k]])
        onlad = any(np.all(p >= a) and np.all(p <= c) for a, c in lad)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for k2 in cell.get((i + di, j + dj), ()):
                n = (i + di, j + dj, k2)
                if n in seen: continue
                dz = zs[k2] - zs[k]
                if dz > UP and not onlad: continue
                a, c = min(k, k2), max(k, k2) + 1
                col = air[i, j, k:c] if dz > 0 else air[i + di, j + dj, k2:k + 1]       # clear way up here, or down there
                if not col.all() and not (onlad and dz > 0): continue
                seen.add(n); q.append(n)
    return np.array([[lo[0] + (i + .5) * STEP, lo[1] + (j + .5) * STEP, zs[k] - 36] for i, j, k in sorted(seen)])


class Lightmap:
    """lightmap colour (0-255) of the world or brush-entity face under a point"""
    def __init__(self, b):
        self.b = b; self.up = []; self.all = []
        for m in range(len(b.models)):
            f0, n = int(b.models[m]['firstface']), int(b.models[m]['numfaces']); o = np.array(b.models[m]['origin'], float)
            for fi in range(f0, f0 + n):
                nn = b.face_normal(fi); s = b.light_samples(fi)
                if s is None: continue
                r = (fi, b.face_verts(fi), nn, s)
                self.all.append(r)
                if nn[2] > .6: self.up.append(r)
        self.box = np.array([[*r[1].min(0), *r[1].max(0)] for r in self.up])

    def at(self, r, p):
        """light on face r at a point on it"""
        ti = self.b.texinfo[self.b.faces[r[0]]['texinfo']]; arr, (s0, t0) = r[3]
        s = (p @ ti['s'][:3].astype(float) + ti['s'][3]) / 16 - s0; t = (p @ ti['t'][:3].astype(float) + ti['t'][3]) / 16 - t0
        h, w = arr.shape[:2]; return arr[int(np.clip(round(t), 0, h - 1)), int(np.clip(round(s), 0, w - 1))].astype(float)

    def under(self, p):
        B = self.box; best = None
        for k in np.where((B[:, 0] <= p[0]) & (B[:, 3] >= p[0]) & (B[:, 1] <= p[1]) & (B[:, 4] >= p[1]) & (B[:, 2] <= p[2] + 24) & (B[:, 5] >= p[2] - 80))[0]:
            fi, V, n, s = self.up[k]; e = np.roll(V, -1, 0) - V; c = e[:, 0] * (p[1] - V[:, 1]) - e[:, 1] * (p[0] - V[:, 0])
            if not ((c >= -1e-3).all() or (c <= 1e-3).all()): continue
            z = V[0][2] - ((p[0] - V[0][0]) * n[0] + (p[1] - V[0][1]) * n[1]) / n[2]
            if z <= p[2] + 24 and (best is None or z > best[0]): best = (z, self.at(self.up[k], np.array([p[0], p[1], z])))
        return None if best is None else best[1]


class Probes:
    """light from a compiled map's probe atlas: at(points, direction) linear rgb; directions +x +y +z -x -y -z (2: light from above)"""
    def __init__(self, vpk, name):
        import probecheck as PC
        self.PC = PC; tmp = tempfile.mkdtemp(prefix='lightgrid_')
        subprocess.run([PC.S2V, '-i', vpk, '-f', 'maps/%s/lightmaps/env_light_probe_volume_atlas,maps/%s/entities/default_ents' % (name, name), '-o', tmp, '-d', '-q'], check=True, capture_output=True)
        D = os.path.join(tmp, 'maps', name); self.D = D; self.V, self.sun = PC.volumes(os.path.join(D, 'entities', 'default_ents.vents'))
        self.Z = len(glob.glob(os.path.join(D, 'lightmaps', 'env_light_probe_volume_atlas_dlshd_z*.png'))); self.c = {}

    def slice(self, z):
        if z not in self.c:
            e = self.PC.read_exr(os.path.join(self.D, 'lightmaps', 'env_light_probe_volume_atlas_z%03d.exr' % z)); self.c[z] = np.stack([e[c] for c in 'RGB'], -1)
        return self.c[z]

    def at(self, P, d=2):
        out = np.full((len(P), 3), np.nan)
        for i, p in enumerate(P):
            for v in self.V:
                k = np.floor((p - v['o'] - v['mn']) / v['vs']).astype(int)
                if (k >= 0).all() and (k < v['n']).all():
                    a = k + v['at']; out[i] = self.slice(d * self.Z + a[2])[a[1], a[0]]; break
        return out


def lum(c): return np.asarray(c) @ (.299, .587, .114)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('bsp'); ap.add_argument('mapsjson'); ap.add_argument('--vpk'); ap.add_argument('--out'); a = ap.parse_args()
    b = BSP(a.bsp); md = json.load(open(a.mapsjson))['maps'][0]; off = np.array(md['offset'], float)
    F = floors(b, [np.array(p[:3]) - off + (0, 0, 36) for t in ('T', 'CT') for p in md['spawns'][t]]); lm = Lightmap(b)
    L = np.array([(-1, -1, -1) if (c := lm.under(p)) is None else c for p in F]); ok = L[:, 0] >= 0
    r = dict(feet=(F + off).round(1).tolist(), gold=L.round(1).tolist()); l = lum(L)
    print('%s: %d floor cells, 1.6 light under %d; percentiles 5/25/50/75/95: %s' % (md['key'], len(F), ok.sum(), np.percentile(l[ok], (5, 25, 50, 75, 95)).round()))
    if a.vpk:
        pr = Probes(a.vpk, 'cs16_' + md['key']); c = pr.at(F + off + (0, 0, 40)); r['cs2'] = np.nan_to_num(c, nan=-1).round(5).tolist(); s = lum(c)
        print('  CS2 up light percentiles:', np.nanpercentile(s, (5, 25, 50, 75, 95)).round(4))
        for lo, hi in ((0, 10), (10, 25), (25, 50), (50, 100), (100, 256)):
            m = ok & (l >= lo) & (l < hi)
            if m.any(): print('  1.6 %3d-%3d: %5d cells, CS2 median %.4f, 10 %% %.4f, 90 %% %.4f' % (lo, hi, m.sum(), *np.nanpercentile(s[m], (50, 10, 90))))
    if a.out: json.dump(r, open(a.out, 'w'))


if __name__ == '__main__': sys.exit(main())
