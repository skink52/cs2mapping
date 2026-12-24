"""What can a fixed gun really see and hit? Traces every emplaced gun and every artillery barrel of a map against the map's solids. For mappers whose
mounted guns stand behind walls, trusses or trees that nobody noticed on the plan: a gun placed by plan alone is often blind.

usage: python gunsight.py <map.vmap> --guns guns.json [--model-root DIR ...] [--terrain ground,mud] [--only 5,6] [--check] [--json out.json] [--png DIR]
       python gunsight.py --scene play_scene_x.pkl --guns guns.json          a scene check_play.py has already cached
       python gunsight.py --example > guns.json                              a description to fill in
       python gunsight.py --selftest                                         synthetic, under a minute
Needs numba (pip install numba). --check: exit 1 when a gun is under its limits or a barrel line isn't clear. --png: each gun's field as a chart.

A gun direction is BLOCKED when the ray meets anything but open ground within `near` u, or the ground within `near_ground` u; from the
  muzzle    a ray from `muzzle` u in front of the pivot, over the gun's yaw range and pitch -down .. +up
  eye       the player's camera: `cam_up` over the pivot and `cam_back` behind it, along the same view; the first 60 u past the pivot don't count
Printed: arc    the yaw range left / right of the rest direction in which the level shot (0 .. +4 deg) stays free, muzzle and eye
         sky    degrees of the circle free for both at +20 deg and more (what an anti-air gun needs)      down   how far down it can shoot ahead
         cells  64-u ground squares (a man's chest, 40 u up) inside the arc and `range` that the muzzle can hit, and the named points among them
         and what stands in the way, and leaves near the barrel (they stop no round)
Artillery: the barrel line at rest and laid on each point, followed to the first thing it meets; clear = nothing within `clear` u of the muzzle.

guns.json (all but "guns" may be left out; --example prints it filled in):
  guns       regex of the pivots' targetnames; group 1 is the number. The entity's yaw is the rest direction
  info       targetname of an entity whose message is "kind:team", {n} = the number; without it every gun is of kind "default"
  kinds      per kind: muzzle, cam_back, cam_up, cone (half yaw range), aa (true: only the sky limit counts)
  all_round  teams whose guns turn the whole circle whatever the cone
  limits     arc (deg), sky (deg), cells; "limits_of": {"7": {"arc": 0, "cells": 90}} for one gun with a good reason
  points     {"A": [x, y, radius]}: targets      area   [x0, y0, x1, y1]: where ground cells are counted (default: the terrain)      water_z  height of the water
  artillery  [{"guns": regex, "pivot": [forward, left, up] from the entity, "muzzle", "rest": elevation in deg, "lay": [deg at 0 u, deg more at the far
             distance, that distance]}]
  ignore     model name parts that are not in the way: the guns themselves, vehicles that leave; ignore_names: targetname starts
The script of the map must use the same numbers: a gun that the script lowers further than `down`, or lays flat at the start, is not what was traced.
Run it again after trees and dressing are placed, and look apart from this whether a gun can fire into a spawn (this tool doesn't).

How far checked: Unit tested, and Simulated on one generated map (11 guns, where it found blind guns; two of them had been reported from the
game). Props collide as check_play.py reads them. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import check_play as CP
try: from numba import njit, prange
except ImportError: njit = None

DEFAULT = dict(guns=r'gun_(\d+)', info=None, kinds=dict(default=dict(muzzle=48.0, cam_back=46.0, cam_up=16.0, cone=60.0, aa=False)), all_round=[], up=35.0, down=20.0, near=700.0, near_ground=220.0,
               range=5200.0, clear=1500.0, limits=dict(arc=50.0, sky=240.0, cells=150), limits_of={}, points={}, area=None, water_z=None, artillery=[], ignore=[], ignore_names=[])
EXAMPLE = dict(guns=r'mount_(\d+)', info='mountinfo_{n}', kinds=dict(m2=dict(muzzle=46, cam_back=46, cam_up=16, cone=60), quad50=dict(muzzle=60, cam_back=42, cam_up=14, cone=180, aa=True)), all_round=['any'], up=35, down=20,
               range=5200, limits=dict(arc=50, sky=240, cells=150), limits_of={'7': dict(arc=0, cells=90)}, points=dict(A=[-1200, 300, 260], B=[900, -40, 260]), area=[-4096, -4096, 4096, 4096], water_z=-32,
               artillery=[dict(guns=r'howitzer_\d+', pivot=[0, 0, 52], muzzle=90, rest=28, lay=[12, 50, 13000])], ignore=['m2_gun', 'quad50_', 'howitzer'], ignore_names=['heli_'])
CELL = 64.0


# ---------------------------------------------------------------- rays: a tree of boxes over the triangles, numba
def build_bvh(T, leaf=8):
    n = len(T); lo = T.min(1); hi = T.max(1); c = (lo + hi) * 0.5; order = np.arange(n); nlo, nhi, a, b = [], [], [], []; stack = [(0, n, -1, 0)]
    while stack:
        s, e, par, side = stack.pop(); k = len(a); ix = order[s:e]
        nlo.append(lo[ix].min(0)); nhi.append(hi[ix].max(0)); a.append(s); b.append(-(e - s))
        if par >= 0:
            if side == 0: a[par] = k
            else: b[par] = k
        if e - s > leaf:
            cc = c[ix]; ax = int(np.argmax(cc.max(0) - cc.min(0))); m = (e - s) // 2; order[s:e] = ix[np.argpartition(cc[:, ax], m)]
            stack.append((s + m, e, k, 1)); stack.append((s, s + m, k, 0)); b[k] = 1
    return np.array(nlo), np.array(nhi), np.array(a, np.int64), np.array(b, np.int64), order


def _jit():
    @njit(fastmath=True)
    def one(o, d, tmax, nlo, nhi, na, nb, V):
        best = tmax; bi = -1; st = np.empty(96, np.int64); st[0] = 0; sp = 1; inv = np.empty(3)
        for k in range(3): inv[k] = 1.0 / d[k] if abs(d[k]) > 1e-12 else 1e12
        while sp > 0:
            sp -= 1; q = st[sp]; t0 = 0.0; t1 = best
            for k in range(3):
                u = (nlo[q, k] - o[k]) * inv[k]; v = (nhi[q, k] - o[k]) * inv[k]
                if u > v: u, v = v, u
                if u > t0: t0 = u
                if v < t1: t1 = v
            if t0 > t1: continue
            if nb[q] > 0: st[sp] = na[q]; st[sp + 1] = nb[q]; sp += 2; continue
            for i in range(na[q], na[q] - nb[q]):
                ax, ay, az = V[i, 0, 0], V[i, 0, 1], V[i, 0, 2]
                e1x, e1y, e1z = V[i, 1, 0] - ax, V[i, 1, 1] - ay, V[i, 1, 2] - az; e2x, e2y, e2z = V[i, 2, 0] - ax, V[i, 2, 1] - ay, V[i, 2, 2] - az
                px = d[1] * e2z - d[2] * e2y; py = d[2] * e2x - d[0] * e2z; pz = d[0] * e2y - d[1] * e2x; det = e1x * px + e1y * py + e1z * pz
                if abs(det) < 1e-12: continue
                f = 1.0 / det; tx, ty, tz = o[0] - ax, o[1] - ay, o[2] - az; u = (tx * px + ty * py + tz * pz) * f
                if u < 0.0 or u > 1.0: continue
                qx = ty * e1z - tz * e1y; qy = tz * e1x - tx * e1z; qz = tx * e1y - ty * e1x; v = (d[0] * qx + d[1] * qy + d[2] * qz) * f
                if v < 0.0 or u + v > 1.0: continue
                t = (e2x * qx + e2y * qy + e2z * qz) * f
                if 1e-3 < t < best: best = t; bi = i
        return best, bi

    @njit(parallel=True)
    def many(O, D, tm, nlo, nhi, na, nb, V):
        n = len(O); t = np.empty(n); h = np.empty(n, np.int64)
        for i in prange(n): t[i], h[i] = one(O[i], D[i], tm[i], nlo, nhi, na, nb, V)
        return t, h
    return many


_MANY = None


class Rays:
    """rays against a set of triangles (n, 3, 3); also useful on its own: Rays(T).ray(origins, directions, tmax) -> (distance, triangle or -1)"""
    def __init__(self, T):
        global _MANY
        if njit is None: raise RuntimeError('gunsight.py needs numba: pip install numba')
        if _MANY is None: _MANY = _jit()
        self.nlo, self.nhi, self.na, self.nb, self.order = build_bvh(np.asarray(T, float)); self.V = np.ascontiguousarray(np.asarray(T, float)[self.order])

    def ray(self, O, D, tmax=20000.0):
        D = np.ascontiguousarray(np.asarray(D, float).reshape(-1, 3)); O = np.ascontiguousarray(np.broadcast_to(np.asarray(O, float), D.shape)); tm = np.broadcast_to(np.asarray(tmax, float), (len(D),)).copy()
        t, h = _MANY(O, D, tm, self.nlo, self.nhi, self.na, self.nb, self.V); return t, np.where(h >= 0, self.order[np.maximum(h, 0)], -1)


def dirs(yaw, pitch):
    """unit vectors; pitch up is positive here"""
    y, p = np.radians(np.asarray(yaw, float)), np.radians(np.asarray(pitch, float)); return np.stack([np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), np.sin(p) * np.ones_like(y)], -1)


class Scene:
    """a check_play scene without player clip, water, the guns themselves and whatever the description ignores; tree trunks as six-sided tubes"""
    def __init__(self, sc, conf):
        self.sc, self.conf = sc, conf; props = sc['props']
        off = [i for i, p in enumerate(props) if any(k in p['model'] for k in conf['ignore']) or any((p['name'] or '').startswith(k) for k in conf['ignore_names'])]
        keep = (sc['kinds'] != CP.K_CLIP) & (sc['kinds'] != CP.K_WATER) & ~np.isin(sc['srcs'], off); T = sc['tris'][keep]; self.kind = sc['kinds'][keep]; self.src = sc['srcs'][keep]; tr = []
        for x, y, z0, z1, r, i in sc['trunks']:
            if i in off: continue
            P = [(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
            for a, b in zip(P, P[1:] + P[:1]): tr += [((*a, z0), (*b, z0), (*b, z1), i), ((*a, z0), (*b, z1), (*a, z1), i)]
        if tr: T = np.concatenate([T, np.array([q[:3] for q in tr], float)]); self.kind = np.r_[self.kind, np.full(len(tr), CP.K_HULL)]; self.src = np.r_[self.src, [q[3] for q in tr]]
        self.R = Rays(T); g = self.kind == CP.K_TERRAIN; self.has_terrain = bool(g.any()); self.G = Rays(T[g]) if self.has_terrain else self.R
        q = T[g].reshape(-1, 3) if self.has_terrain else T.reshape(-1, 3); self.lo, self.hi = q.min(0), q.max(0); self._cells = None

    def ray(self, *a, **k): return self.R.ray(*a, **k)

    def what(self, i):
        """what triangle i belongs to"""
        if i < 0: return 'sky'
        if self.kind[i] == CP.K_TERRAIN: return 'ground'
        s = int(self.src[i])
        if s >= 0: return CP.short(self.sc['props'][s]['model'].split('/')[-1])
        m = self.sc['meshes'][-1 - s]; return (m.get('mat') or 'world').split('/')[-1].replace('.vmat', '')

    def cells(self, inside=None):
        """chest points over the ground of every 64-u square. inside(x, y) -> bool array: a map's own limits"""
        if self._cells is None:
            x0, y0, x1, y1 = self.conf['area'] or (self.lo[0], self.lo[1], self.hi[0], self.hi[1]); xs, ys = np.meshgrid(np.arange(x0, x1, CELL) + CELL / 2, np.arange(y0, y1, CELL) + CELL / 2); xs, ys = xs.ravel(), ys.ravel()
            if inside is not None: ok = np.asarray(inside(xs, ys), bool); xs, ys = xs[ok], ys[ok]
            top = float(self.hi[2]) + 64.0; t, h = self.G.ray(np.stack([xs, ys, np.full(len(xs), top)], 1), np.broadcast_to((0.0, 0.0, -1.0), (len(xs), 3))); z = top - t; ok = h >= 0
            if self.conf['water_z'] is not None: z = np.maximum(z, self.conf['water_z'])
            self._cells = np.stack([xs, ys, z + CP.MV.CHEST], 1)[ok]
        return self._cells


def _arc(yaws, free):
    """the free run of yaw steps round the rest direction -> (left, right) in degrees; the whole circle = 180, 180"""
    n = len(yaws); mid = int(np.argmin(np.abs(yaws)))
    if not free[mid]: return 0.0, 0.0
    if free.all(): return float(-yaws[0]), float(-yaws[0])
    i = j = mid
    while i + 1 < n and free[i + 1]: i += 1
    while j > 0 and free[j - 1]: j -= 1
    return float(yaws[i]), float(-yaws[j])


def guns(sc, conf):
    by = {e['name']: e for e in sc['ents'] if e['name']}; out = []; rx = re.compile(conf['guns'])
    for nm, e in by.items():
        m = rx.fullmatch(nm)
        if not m: continue
        n = m.group(1) if rx.groups else nm; info = by.get(conf['info'].replace('{n}', n)) if conf['info'] else None; kind, _, team = ((info or {}).get('msg') or 'default').partition(':')
        out.append(dict(n=n, kind=kind, team=team, pos=tuple(e['o']), yaw=float(e['a'][1])))
    return sorted(out, key=lambda g: (len(g['n']), g['n']))


def gun_report(S, g, inside=None):
    c = S.conf; k = dict(DEFAULT['kinds']['default'], **(c['kinds'].get(g['kind']) or c['kinds'].get('default') or {})); P = np.array(g['pos'], float); cone = 180.0 if g['team'] in c['all_round'] else float(k['cone']); full = cone >= 180.0
    yaws = np.arange(-cone, cone + (0.0 if full else 0.1), 2.0); pit = np.arange(-c['down'], c['up'] + 0.1, 1.0); Y, Q = np.meshgrid(yaws, pit, indexing='ij'); D = dirs(g['yaw'] + Y.ravel(), Q.ravel())
    def blocked(t, h, off):
        ground = (h >= 0) & (S.kind[np.maximum(h, 0)] == CP.K_TERRAIN); return ((h >= 0) & (t + off < np.where(ground, c['near_ground'], c['near']))).reshape(Y.shape)
    t, h = S.ray(P + D * k['muzzle'], D); bm = blocked(t, h, k['muzzle']); eye = P + (0.0, 0.0, k['cam_up']); te, he = S.ray(eye + D * 60.0, D); be = blocked(te, he, 60.0)
    level = (pit >= 0) & (pit <= 4); sky = pit >= 20; free = lambda b, sel: ~b[:, sel].any(1)
    r = dict(n=g['n'], kind=g['kind'], team=g['team'], pos=[round(float(v), 1) for v in P], yaw=round(g['yaw'], 1), aa=bool(k.get('aa')), arc_muzzle=_arc(yaws, free(bm, level)), arc_eye=_arc(yaws, free(be, level)),
             sky=2.0 * float(free(bm | be, sky).sum()) if sky.any() else 0.0)
    mid = int(np.argmin(np.abs(yaws))); down = 0.0
    for p in range(int(np.argmin(np.abs(pit))), -1, -1):
        if bm[mid, p] or be[mid, p]: break
        down = -pit[p]
    r['down'] = float(down); lv = np.repeat(level[None], len(yaws), 0).ravel(); cnt = {}
    for bb, hh, tt in ((bm, h, t), (be, he, te)):
        for i in np.nonzero(bb.ravel() & lv)[0]: q = cnt.setdefault(S.what(int(hh[i])), [0, 1e9]); q[0] += 1; q[1] = min(q[1], float(tt[i]))
    r['blockers'] = ['%s (%d, from %.0f u)' % (nm, v[0], v[1]) for nm, v in sorted(cnt.items(), key=lambda q: -q[1][0])[:5]]
    C = S.cells(inside); v = C - P; d = np.linalg.norm(v, axis=1); ya = (np.degrees(np.arctan2(v[:, 1], v[:, 0])) - g['yaw'] + 180) % 360 - 180; pi_ = np.degrees(np.arcsin(v[:, 2] / np.maximum(d, 1)))
    ok = (d < c['range']) & (d > 200) & (full | (np.abs(ya) <= cone)) & (pi_ > -c['down']) & (pi_ < c['up']); C, d = C[ok], d[ok]; v = v[ok] / d[:, None]; r.update(cells=0, cells_far=0, points='')
    if len(C):
        _, hh = S.ray(P + v * k['muzzle'], v, np.maximum(d - k['muzzle'] - 24.0, 1.0)); vis = hh < 0; r['cells'] = int(vis.sum()); r['cells_far'] = int((vis & (d > 1500)).sum())
        r['points'] = ' '.join(nm for nm, (x, y, rr) in c['points'].items() if ((np.hypot(C[:, 0] - x, C[:, 1] - y) < rr) & vis).any())
    soft = {}
    for p in S.sc['props']:
        if p['solid'] and p['hull'] != 'trunk': continue
        dx, dy = p['o'][0] - P[0], p['o'][1] - P[1]; dd = math.hypot(dx, dy)
        if 20 < dd < 420 and p['hi'][2] >= P[2] - 4 and p['lo'][2] <= P[2] + 40 and abs((math.degrees(math.atan2(dy, dx)) - g['yaw'] + 180) % 360 - 180) < min(cone, 45): nm = CP.short(p['model'].split('/')[-1]); soft[nm] = min(soft.get(nm, 1e9), dd)
    r['leaves'] = ['%s %.0f u' % kv for kv in sorted(soft.items(), key=lambda q: q[1])[:6]]; r['_grid'] = (yaws, pit, bm, be)
    lim = dict(DEFAULT['limits'], **c['limits']); lim.update(c['limits_of'].get(g['n'], {})); bad = []
    if r['aa']: bad += ['sky %.0f deg' % r['sky']] if r['sky'] < lim['sky'] else []
    else:
        a = min(r['arc_muzzle'][0], r['arc_eye'][0]) + min(r['arc_muzzle'][1], r['arc_eye'][1])
        if a < lim['arc']: bad.append('level arc %.0f deg' % a)
        if r['cells'] < lim['cells']: bad.append('%d cells' % r['cells'])
    r['bad'] = bad; return r


def artillery(S):
    c = S.conf; out = []
    for g in c['artillery']:
        rx = re.compile(g['guns'])
        for e in sorted((e for e in S.sc['ents'] if e['name'] and rx.fullmatch(e['name'])), key=lambda e: e['name']):
            y0 = float(e['a'][1]); a = math.radians(y0); f, l, u = g.get('pivot', (0, 0, 0)); base = np.array([e['o'][0] + math.cos(a) * f - math.sin(a) * l, e['o'][1] + math.sin(a) * f + math.cos(a) * l, e['o'][2] + u]); shots = [('rest', y0, g.get('rest', 0.0))]
            for nm, (x, y, _) in c['points'].items():
                d = math.hypot(x - e['o'][0], y - e['o'][1])
                if 'lay' in g: shots.append((nm, math.degrees(math.atan2(y - e['o'][1], x - e['o'][0])), g['lay'][0] + g['lay'][1] * min(d / g['lay'][2], 1.0)))
            row = dict(gun=e['name'], pos=[round(float(v), 1) for v in e['o']], yaw=round(y0, 1), lines=[])
            for nm, yw, el in shots:
                D = dirs([yw], [el]); t, h = S.ray(base + D * 6.0, D); far = float(t[0]) - g.get('muzzle', 0.0) + 6.0
                row['lines'].append(dict(to=nm, yaw=round(yw % 360, 1), elev=round(el, 1), hit=S.what(int(h[0])), dist=None if h[0] < 0 else round(far), clear=bool(h[0] < 0 or far >= c['clear'])))
            out.append(row)
    return out


def picture(r, path, conf):
    """the gun's field: across = yaw, up = pitch; white free, orange blocked for the muzzle, blue for the eye, red both"""
    from PIL import Image, ImageDraw
    yaws, pit, bm, be = r['_grid']; im = np.full((len(pit), len(yaws), 3), 245, np.uint8); im[(bm & ~be).T] = (240, 160, 60); im[(be & ~bm).T] = (110, 150, 230); im[(be & bm).T] = (200, 50, 40)
    im = Image.fromarray(im[::-1, ::-1]).resize((900, 420), 0); d = ImageDraw.Draw(im); y = 420 * (1 - (conf['down'] + 0.5) / (conf['up'] + conf['down'] + 1)); d.line((450, 0, 450, 420), fill=(0, 0, 0)); d.line((0, y, 900, y), fill=(0, 0, 0))
    d.text((6, 4), 'gun %s %s at %s yaw %.0f, +-%.0f deg yaw, %d..+%d deg pitch' % (r['n'], r['kind'], r['pos'], r['yaw'], abs(yaws[0]), -conf['down'], conf['up']), fill=(0, 0, 0)); im.save(path)


def configured(conf): return dict(DEFAULT, **conf)


def run(sc, conf, only=None, png=None, verbose=True, inside=None):
    """-> dict(guns=[...], artillery=[...]); a gun's 'bad' lists the limits it misses"""
    conf = configured(conf); S = Scene(sc, conf); rows = [gun_report(S, g, inside) for g in guns(sc, conf) if only is None or g['n'] in only]; ar = artillery(S)
    for r in rows:
        if png: os.makedirs(png, exist_ok=True); picture(r, os.path.join(png, 'gun_%s_%s.png' % (r['n'], r['kind'])), conf)
        del r['_grid']
        if not verbose: continue
        print('gun %s %s%s (%.0f, %.0f, %.0f) yaw %.0f: %s' % (r['n'], r['kind'], ':' + r['team'] if r['team'] else '', *r['pos'], r['yaw'], 'BAD: ' + ', '.join(r['bad']) if r['bad'] else 'ok'))
        print('    level arc left/right: muzzle %.0f/%.0f, eye %.0f/%.0f; sky %.0f deg free; down %.0f; %d cells (%d past 1,500 u), points %s' % (*r['arc_muzzle'], *r['arc_eye'], r['sky'], r['down'], r['cells'], r['cells_far'], r['points'] or '-'))
        if r['blockers']: print('    in the level arc: ' + '; '.join(r['blockers']))
        if r['leaves']: print('    leaves near: ' + ', '.join(r['leaves']))
    for a in ar:
        if verbose: print('artillery %s (%.0f, %.0f) yaw %.0f: %s' % (a['gun'], *a['pos'][:2], a['yaw'], '; '.join('%s %.0f/%.0f %s%s' % (q['to'], q['yaw'], q['elev'], 'clear' if q['clear'] else 'BLOCKED', '' if q['dist'] is None else ' (%s at %d u)' % (q['hit'], q['dist'])) for q in a['lines'])))
    return dict(guns=rows, artillery=ar)


class _Map(CP.Adapter):
    name = 'gunsight'


def selftest():
    bad = 0
    def check(name, ok):
        nonlocal bad
        print('%-4s %s' % ('ok' if ok else 'FAIL', name)); bad += not ok
    W, T_ = CP.K_WORLD, CP.K_TERRAIN
    B = [((-3000, -3000, -16), (3000, 3000, 0), T_), ((200, -400, 0), (216, 40, 200), W), ((-2100, -900, 0), (-2084, 900, 300), W), ((-1700, -900, 0), (-1684, 900, 300), W), ((2000, 1500, 0), (2016, 1700, 400), W)]
    tr = [CP.box_tris(np.array(a, float), np.array(b, float)) for a, b, k in B]; ent = lambda n, o, yaw=0.0, msg='': dict(name=n, cls='info_target', model='', o=tuple(map(float, o)), a=(0.0, yaw, 0.0), msg=msg)
    sc = dict(tris=np.concatenate(tr), kinds=np.concatenate([np.full(len(t), b[2], np.int8) for t, b in zip(tr, B)]), srcs=np.concatenate([np.full(len(t), -1 - i) for i, t in enumerate(tr)]), meshes=[dict(mat='m/wall%d.vmat' % i) for i in range(len(B))], props=[], trunks=[(0.0, 1300.0, 0.0, 300.0, 12.0, 0)],
              ents=[ent('g_1', (0, 0, 40)), ent('g_2', (-1900, 0, 40)), ent('g_3', (0, 1000, 40), 90.0), ent('i_3', (0, 0, 0), msg='flak:any'), ent('how_1', (1000, 1600, 0))])
    sc['props'] = [dict(model='trees/oak.vmdl', name='', solid=True, hull='trunk', o=(0.0, 1300.0, 0.0), lo=[-80, 1220, 0], hi=[80, 1380, 300])]
    conf = dict(guns=r'g_(\d+)', info='i_{n}', kinds=dict(default=dict(muzzle=40), flak=dict(muzzle=40, cone=180, aa=True)), all_round=['any'], points=dict(A=[1500, 400, 200], B=[1500, -900, 200]), artillery=[dict(guns=r'how_\d+', pivot=[0, 0, 50], muzzle=80, rest=5, lay=[30, 20, 5000])])
    r = run(sc, conf); a, b, c = r['guns']
    check('gun 1: blind to its right behind the wall (free from 12 deg left on), free arc 0 ahead', a['arc_muzzle'] == (0.0, 0.0) and a['bad'] and 'wall1' in a['blockers'][0] and a['cells'] > 300 and a['points'] == 'A')
    check('gun 2: between two walls, hardly anything to hit', b['bad'] and b['cells'] < 30 and b['arc_eye'] == (0.0, 0.0)); check('gun 3: anti-air, the trunk takes a few degrees', 330 <= c['sky'] < 360 and not c['bad'] and 'oak' in ' '.join(c['blockers'] + c['leaves']))
    l = r['artillery'][0]['lines']; check('howitzer: at rest it points into the wall 1,000 u ahead, laid on the points it is clear', [q['clear'] for q in l] == [False, True, True] and l[0]['hit'] == 'wall4' and abs(l[0]['dist'] - 924) < 6)
    sc['ents'][0]['o'] = (0.0, 200.0, 40.0); a = run(sc, conf, {'1'}, verbose=False)['guns'][0]; check('gun 1 moved beside the wall: free', a['arc_muzzle'][0] == 60.0 and a['arc_muzzle'][1] > 30 and not a['bad'])
    f = np.isin(np.arange(11), (0, 3, 4, 5, 6, 8)); check('the arc ends at the first blocked step on each side', _arc(np.arange(-10.0, 11.0, 2.0), f) == (2.0, 4.0))
    rng = np.random.default_rng(1); T = rng.uniform(-100, 100, (400, 1, 3)) + rng.uniform(-12, 12, (400, 3, 3)); D = rng.normal(size=(200, 3)); D /= np.linalg.norm(D, axis=1)[:, None]; t, h = Rays(T).ray((0.0, 0.0, 0.0), D, 1e4); brute = np.full(200, 1e4)
    for q in T:
        e1, e2 = q[1] - q[0], q[2] - q[0]; p = np.cross(D, e2); det = p @ e1; u = -(p @ q[0]) / det; w = np.cross(-q[0], e1); v = D @ w / det; s = e2 @ w / det; m = (u >= 0) & (v >= 0) & (u + v <= 1) & (s > 1e-3); brute[m] = np.minimum(brute[m], s[m])
    check('200 random rays against 400 triangles: as by brute force (%d hits)' % (h >= 0).sum(), np.allclose(t, brute)); print('%d failed' % bad); return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('vmap', nargs='?'); ap.add_argument('--guns'); ap.add_argument('--scene'); ap.add_argument('--model-root', action='append', default=[]); ap.add_argument('--terrain', default='')
    ap.add_argument('--only'); ap.add_argument('--json'); ap.add_argument('--png'); ap.add_argument('--check', action='store_true'); ap.add_argument('--example', action='store_true'); ap.add_argument('--selftest', action='store_true'); a = ap.parse_args(argv)
    if a.example: print(json.dumps(EXAMPLE, indent=1)); return 0
    if njit is None: print('gunsight.py needs numba: pip install numba', file=sys.stderr); return 2
    if a.selftest: return selftest()
    if not a.guns or not (a.vmap or a.scene): ap.print_usage(); return 2
    try:
        with open(a.guns, encoding='utf-8') as f: conf = json.load(f)
        unknown = set(conf) - set(DEFAULT)
        if unknown: raise ValueError('%s: unknown keys %s' % (a.guns, ', '.join(sorted(unknown))))
        if a.scene:
            import pickle
            with open(a.scene, 'rb') as f: sc = pickle.load(f)
        else: A = _Map(); A.model_roots = a.model_root; A.terrain_mats = tuple(t for t in a.terrain.split(',') if t); sc = CP.load_scene(a.vmap, A)
    except (OSError, ValueError) as e: print('cannot read: %s' % e, file=sys.stderr); return 2
    r = run(sc, conf, set(a.only.split(',')) if a.only else None, a.png)
    if a.json:
        with open(a.json, 'w') as f: json.dump(r, f, indent=1)
    if not r['guns'] and not r['artillery']: print('no gun matches %r' % conf.get('guns', DEFAULT['guns'])); return 2
    bad = [g['n'] for g in r['guns'] if g['bad']]; lines = ['%s %s' % (g['gun'], q['to']) for g in r['artillery'] for q in g['lines'] if not q['clear']]
    print('gun sight: %d of %d guns bad (%s); %d barrel lines blocked (%s)' % (len(bad), len(r['guns']), ', '.join(bad) or '-', len(lines), ', '.join(lines) or '-')); return 1 if a.check and (bad or lines) else 0


if __name__ == '__main__': sys.exit(main())
