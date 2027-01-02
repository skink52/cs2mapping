"""ground_check.py: measures the ground of a finished mg_coldfront.vmap: the step and the gap at every joint, the size of its faces, the borders of its materials. checks.py calls it in every full run.

  python tools/gen/ground_check.py <map.vmap> [--layout file]     joints, faces and counts of any map, also an old one
  joints(C, W)   every place where one thing to walk or drive on ends and another begins: bridge ends, the fallen slabs of the blown bridge, level crossings, fords, river stairs. Lines across the joint, a sample every
                 3 u on the real triangles of the file (what stops a man only) -> [dict(id, step, gap, low, angle, width, ok)]
  faces(C, W)    faces of the terrain near ways: longest side, how many over 64 u; vertices and meshes of the whole map
  seams(C)       in a run of the generator: borders of two hard pavings that got no course, and how far the snow jumps at corners two materials share
Checked offline, on the file. AI-generated (Claude) for skink52."""
import json, math, os, sys
if __name__ == '__main__': sys.dont_write_bytecode = True; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy import ndimage as ndi
import ctx as X
import shapes as S

LIMIT = dict(tank=4.0, foot=8.0, way=12.0, rail=9.0, ford=6.0, steps=17.5); SIDE, NEAR = 64.5, 400.0


class World:
    """triangles of the file: T (n, 3, 3), solid, sheet (terrain), and what is in it"""
    def __init__(self, path):
        d = X.dmx.DMX.load(path); T, so, sh, gl = [], [], [], []; self.meshes = self.verts = self.tris = 0; self.side = []
        for c in X.G.walk_nodes(X.G.world_of(d)):
            if c.type != 'CMapMesh': continue
            md = c.get('meshData'); mats = list(md.get('materials') or [])
            if any(m.startswith(X.T) for m in mats): continue
            p = np.array(next(s for s in md.get('vertexData').get('streams') if s.get('semanticName') == 'position').get('data'), float).reshape(-1, 3) + np.array(c.get('origin') or (0, 0, 0), float); vi, nx = np.array(md.get('edgeVertexIndices')), np.array(md.get('edgeNextIndices')); solid = c.get('physicsType') != 'none'
            self.meshes += 1; self.verts += len(p); ground = solid and all('/cf_w_' in m and '_m_' not in m or '/ground/' in m for m in mats) and len(p) > 40; out = []
            for e0 in md.get('faceEdgeIndices'):
                q, e = [vi[e0]], nx[e0]
                while e != e0: q.append(vi[e]); e = nx[e]
                P = p[q]; self.tris += len(q) - 2
                if ground: self.side.append((*P.mean(0)[:2], float(np.linalg.norm((P - np.roll(P, 1, 0))[:, :2], axis=1).max())))
                out += [(P[0], P[i], P[i + 1]) for i in range(1, len(q) - 1)] if solid else []
            if out: T.append(np.array(out)); so.append(np.full(len(out), solid))
        self.T = np.vstack(T); self.lo, self.hi = self.T[:, :, :2].min(1), self.T[:, :, :2].max(1); self.side = np.array(self.side).reshape(-1, 3)

    def near(self, a, b):
        k = (self.lo[:, 0] < b[0]) & (self.hi[:, 0] > a[0]) & (self.lo[:, 1] < b[1]) & (self.hi[:, 1] > a[1]); return self.T[k]

    def heights(self, P, top):
        """highest surface under `top` at the points (n, 2); nan where there is none. Steep faces count too: a step is a step"""
        P = np.asarray(P, float); T = self.near(P.min(0) - 2, P.max(0) + 2); out = np.full(len(P), np.nan); top = np.broadcast_to(top, (len(P),))
        a, b, c = T[:, 0], T[:, 1], T[:, 2]; D = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); k = np.abs(D) > 1e-3; a, b, c, D = a[k], b[k], c[k], D[k]
        for i, p in enumerate(P):
            u = ((b[:, 1] - c[:, 1]) * (p[0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (p[1] - c[:, 1])) / D; v = ((c[:, 1] - a[:, 1]) * (p[0] - c[:, 0]) + (a[:, 0] - c[:, 0]) * (p[1] - c[:, 1])) / D; m = (u > -1e-4) & (v > -1e-4) & (u + v < 1.0001)
            z = u[m] * a[m, 2] + v[m] * b[m, 2] + (1 - u[m] - v[m]) * c[m, 2]; z = z[z < top[i]]
            if len(z): out[i] = z.max()
        return out


def profile(z):
    """largest jump between two samples (holes bridged), widest hole in samples, deepest short dip"""
    ok = ~np.isnan(z); gap = best = 0
    for v in ok: gap = 0 if v else gap + 1; best = max(best, gap)
    if ok.sum() < 3: return 99.0, best, 99.0
    q = np.interp(np.arange(len(z)), np.nonzero(ok)[0], z[ok]); d = np.abs(np.diff(q)); dip = max((min(q[max(0, i - 5)], q[min(len(q) - 1, i + 5)]) - q[i] for i in range(5, len(q) - 5)), default=0.0); return float(d.max()), best, float(max(0, dip))


def lines(C):
    """[(id, kind, points of the lines across the joint [(k, 2)], roof over each point, info)]"""
    d = C.d; out = []; STEP = 3.0; roads = {r['id']: [tuple(map(float, q[:2])) for q in r['line']] for r in d['roads']}
    import approach as AP
    for b in d['bridges']:
        ln = [tuple(map(float, q[:2])) for q in b['line']]; z = b['z'] if isinstance(b['z'], list) else [b['z']] * 2; w = b['w'] / 2.0
        for k in (0, 1):
            p, q = (ln[0], ln[1]) if k == 0 else (ln[-1], ln[-2]); L = math.dist(p, q); u = ((p[0] - q[0]) / L, (p[1] - q[1]) / L); n = (-u[1], u[0]); zz = float(z[0 if k == 0 else -1]); way = b['id'].endswith('_way')
            if b.get('kind') == 'blown' and not way and (k == 1) == b['id'].endswith('_w'): continue
            e = w - (34 if b.get('tank') else 14); a = np.arange(-45, 76, STEP); info = {}
            r = min(d['roads'], key=lambda r: S.arc(roads[r['id']], p)[1]) if not b.get('kind') == 'foot' else None
            if r and not way and S.arc(roads[r['id']], p)[1] < 60: s = S.arc(roads[r['id']], p)[0]; T = S.cum(roads[r['id']])[-1]; c0, c1 = S.at_s(roads[r['id']], max(0, s - 40)), S.at_s(roads[r['id']], min(T, s + 40)); v = np.subtract(c1, c0) / math.dist(c0, c1); info = dict(angle=round(math.degrees(math.acos(min(1, abs(float(v @ np.array(u))))))), off=round(S.arc(roads[r['id']], p)[1]), width='%d / %d' % (b['w'], r['w']), road=r['id'])
            out.append(('%s/%s' % (b['id'], ('start', 'end')[k]), 'tank' if b.get('tank') else 'way' if way else 'foot', [[(p[0] + u[0] * s + n[0] * t, p[1] + u[1] * s + n[1] * t) for s in a] for t in np.linspace(-e, e, 9)], zz + 24, info))
    for i, e in enumerate(d['embankments']):
        for j, g in enumerate(e.get('crossings', [])):
            ln = [tuple(map(float, q[:2])) for q in g['line']]; T = S.cum(ln)[-1]
            for o in (-110, -60, 0, 60, 110): s = np.arange(30, T - 30, STEP); P = [S.at_s(ln, v) for v in s]; A = S.offsets(P, 1.0)[0]; m = [(p[0] + (a[0] - p[0]) * o, p[1] + (a[1] - p[1]) * o) for p, a in zip(P, A)]; out.append(('crossing%d/%d' % (i, j), 'rail', [m], None, {}))
    for w in d['water']:
        for f in w.get('fords') or ():
            r = min((r for r in d['roads'] if r.get('surface') != 'x'), key=lambda r: S.arc(roads[r['id']], tuple(f[:2]))[1]); ln = roads[r['id']]; s0, o = S.arc(ln, tuple(f[:2]))
            if o > r['w'] / 2: continue
            T = S.cum(ln)[-1]; s = np.arange(max(5, s0 - w['w'] / 2 - 150), min(T - 5, s0 + w['w'] / 2 + 150), STEP); P = [S.at_s(ln, v) for v in s]; A = S.offsets(P, 1.0)[0]; out.append(('ford/%s' % r['id'], 'ford', [[(p[0] + (a[0] - p[0]) * t, p[1] + (a[1] - p[1]) * t) for p, a in zip(P, A)] for t in (-90, -45, 0, 45, 90)], None, {}))
    for r in d['river_parts']:
        if r['kind'] == 'steps': ln = [tuple(map(float, q)) for q in r['line']]; L = math.dist(*ln); u = np.subtract(ln[1], ln[0]) / L; n = np.array((-u[1], u[0])); out.append((r['id'], 'steps', [[tuple(np.array(ln[0]) + u * s + n * t) for s in np.arange(4, L + 40, STEP)] for t in (-18, 0, 18)], None, {}))
    return out


def joints(C, W):
    out = {}
    for i, kind, LL, top, info in lines(C):
        for m in LL:
            z = W.heights(m, top if top is not None else np.array([max(C.ground(*p), float(C._bil(C.R.ground, *p))) + 26 for p in m]))
            if kind in ('foot', 'way'): z = ndi.generic_filter1d(z, lambda a, o: o.__setitem__(slice(None), np.fmax(np.fmax(a[:-2], a[1:-1]), a[2:])), 3, mode='nearest')      # boards lie 1 u apart: a boot does not fall between them
            st, gap, dip = profile(z); q = out.setdefault(i, dict(id=i, kind=kind, step=0.0, gap=0.0, dip=0.0, at=[round(v) for v in m[len(m) // 2]], **info)); q['step'], q['gap'], q['dip'] = max(q['step'], round(st, 1)), max(q['gap'], gap * 3.0), max(q['dip'], round(dip, 1))
    for q in out.values(): q['limit'] = LIMIT[q['kind']]; q['ok'] = q['step'] <= q['limit'] and q['gap'] <= 3
    return list(out.values())


def faces(C, W):
    d = C.d; ways = [[k[:2] for k in q['line']] for q in d['roads'] + d['foot_routes'] + d['tank_routes']]; Q = W.side
    if hasattr(getattr(C, 'sheet', None), 'kept'): V = C.sheet.V; Q = np.array([(*S.centre([V[i] for i in k]), max(math.dist(V[a], V[b]) for a, b in zip(k, k[1:] + k[:1]))) for _, k in C.sheet.kept])      # in a run of the generator: the terrain sheet itself
    D = np.min([C.core.line_dist(Q[:, 0], Q[:, 1], np.array(w, float))[0] for w in ways], 0); m = (D < NEAR) & C.core.inside(Q[:, 0], Q[:, 1], np.array(d['boundary'], float))
    return dict(faces=len(Q), near=int(m.sum()), over=int((Q[m, 2] > SIDE).sum()), longest=round(float(Q[m, 2].max()), 1), middle=round(float(np.median(Q[m, 2])), 1), meshes=W.meshes, vertices=W.verts, triangles=W.tris)


def seams(C):
    import ground_seam as SM
    sh = C.sheet; L = SM.score(C, SM.kerbed(C, SM.borders(C, sh.V, sh.kept), [q for _, _, q in getattr(C, 'kerb_plan', ())])); bare = [q for q in L if q['kind'] in ('hard', 'turn') and q['inside'] and q['length'] >= SM.LEAST]; jump = np.zeros(len(sh.V)); lo, hi = np.full(len(sh.V), 9.0), np.full(len(sh.V), -9.0)
    vi = np.array([i for _, k in sh.kept for i in k]); m = ~np.isnan(sh.W); np.minimum.at(lo, vi[m], sh.W[m]); np.maximum.at(hi, vi[m], sh.W[m]); jump = np.maximum(0, hi - lo)[hi > -1]; SM.report(C, L, 'seams_after.json'); return bare, jump


def main():
    import argparse; ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map'); ap.add_argument('--layout', default=X.LAYOUT); a = ap.parse_args(); C = X.Ctx(a.layout, os.environ.get('TEMP', '.') + '/cf_ground_check', log=lambda s: None); X.polite(); W = World(a.map)
    for q in joints(C, W): print('%-4s %-22s step %5.1f (limit %4.1f)  gap %4.1f  dip %4.1f  at %s  %s' % ('ok' if q['ok'] else 'RED', q['id'], q['step'], q['limit'], q['gap'], q['dip'], q['at'], ' '.join('%s %s' % (k, q[k]) for k in ('angle', 'off', 'width', 'road') if k in q)))
    print(faces(C, W))


if __name__ == '__main__': main()
