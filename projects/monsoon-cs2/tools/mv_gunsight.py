"""Playtest 9b (lane camps_guns): what every gun on the map can really see and hit, traced against the generated map (hulls, world meshes,
terrain, tree trunks; leaves and nets are listed as "soft", they do not stop a round). Offline: nothing here is seen in game.

usage: mv_gunsight.py <map.vmap> [--json out.json] [--png dir] [--only 5,6,9] [--check]

Emplaced guns (mv_mount_N; kind and side from mv_mountinfo_N), as src/50_mounted.js uses them:
  muzzle    a ray from <muzzle> u in front of the pintle, over the gun's own yaw range (CONE, below) and pitch -20 .. +35 (MOUNT.DOWN / UP)
  eye       the camera: camUp over the pintle, camBack behind it, along the same view; the first 60 u past the pintle are skipped, as in the script
A direction is BLOCKED when the ray meets anything but open ground within NEAR u, or the ground itself within NEAR_GROUND u.
  arc       the yaw range round the rest direction in which the level shot (0 .. +4 deg) stays free, muzzle and eye
  sky       the same for +20 .. +35 deg (what an anti-air gun needs)
  dep       how far down the gun can shoot straight ahead before it meets something near
  cells     64-u ground cells (a man's chest, 40 u up) inside the cone and RANGE that the muzzle can hit
Artillery (mv_gun_<side>_<k> trunnion, layout models): the barrel line at rest and laid on each flag (elevation as 40_arty.js), followed
to the first thing it meets; "clear" = nothing within ARTY_CLEAR u of the muzzle.
--check: exit 1 when a mounted gun has less than MIN_ARC deg of free level arc or MIN_CELLS cells, an anti-air gun less than MIN_SKY deg of
sky, or a barrel line is not clear."""
import os, sys, json, math
sys.dont_write_bytecode = True
import numpy as np
from numba import njit, prange
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout as L
import mv_models as M

NEAR, NEAR_GROUND, RANGE, ARTY_CLEAR = 700.0, 220.0, 5200.0, 1500.0
UP, DOWN = 35.0, 20.0
CONE = dict(m2=60.0, dshk=60.0, quad50=180.0, zpu4=180.0)          # half yaw range the report looks at (the script's own cone may be less)
GEOM = dict(m2=(46.0, 16.0), dshk=(42.0, 14.0), quad50=(42.0, 14.0), zpu4=(42.0, 14.0))      # camBack, camUp: 03_cfg_game.js MOUNT_GEOM
AA = ('quad50', 'zpu4')
MIN_ARC, MIN_SKY, MIN_CELLS = 50.0, 240.0, 150
MIN_CELLS_TEMPLE = 90          # its old corner reached 58, the best corner about 110


# ---------------------------------------------------------------- rays (a median-split BVH, numba)
def build_bvh(T, leaf=8):
    n = len(T); lo = T.min(1); hi = T.max(1); c = (lo + hi) * 0.5; order = np.arange(n)
    nlo, nhi, a, b = [], [], [], []
    stack = [(0, n, -1, 0)]
    while stack:
        s, e, par, side = stack.pop(); k = len(a); ix = order[s:e]
        nlo.append(lo[ix].min(0)); nhi.append(hi[ix].max(0)); a.append(s); b.append(-(e - s))
        if par >= 0:
            if side == 0: a[par] = k
            else: b[par] = k
        if e - s > leaf:
            cc = c[ix]; ax = int(np.argmax(cc.max(0) - cc.min(0))); m = (e - s) // 2
            order[s:e] = ix[np.argpartition(cc[:, ax], m)]
            stack.append((s + m, e, k, 1)); stack.append((s, s + m, k, 0)); b[k] = 1
    return np.array(nlo), np.array(nhi), np.array(a, np.int64), np.array(b, np.int64), order


@njit(cache=True, fastmath=True)
def _one(o, d, tmax, nlo, nhi, na, nb, V):
    best = tmax; bi = -1; st = np.empty(96, np.int64); sp = 0; st[0] = 0; sp = 1
    inv = np.empty(3)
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
            px = d[1] * e2z - d[2] * e2y; py = d[2] * e2x - d[0] * e2z; pz = d[0] * e2y - d[1] * e2x
            det = e1x * px + e1y * py + e1z * pz
            if abs(det) < 1e-12: continue
            f = 1.0 / det; tx, ty, tz = o[0] - ax, o[1] - ay, o[2] - az; u = (tx * px + ty * py + tz * pz) * f
            if u < 0.0 or u > 1.0: continue
            qx = ty * e1z - tz * e1y; qy = tz * e1x - tx * e1z; qz = tx * e1y - ty * e1x
            v = (d[0] * qx + d[1] * qy + d[2] * qz) * f
            if v < 0.0 or u + v > 1.0: continue
            t = (e2x * qx + e2y * qy + e2z * qz) * f
            if 1e-3 < t < best: best = t; bi = i
    return best, bi


@njit(cache=True, parallel=True)
def _many(O, D, tm, nlo, nhi, na, nb, V):
    n = len(O); t = np.empty(n); h = np.empty(n, np.int64)
    for i in prange(n): t[i], h[i] = _one(O[i], D[i], tm[i], nlo, nhi, na, nb, V)
    return t, h


def dirs(yaw, pitch):
    """unit vectors; pitch up is positive here"""
    y, p = np.radians(np.asarray(yaw, float)), np.radians(np.asarray(pitch, float))
    return np.stack([np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), np.sin(p) * np.ones_like(y)], -1)


class Scene:
    """check_play's scene of a vmap (or a dict of the same form), without the guns themselves and the clips"""
    def __init__(self, sc):
        import check_play as CP
        self.sc = sc; self.CP = CP; props = sc['props']
        gun = {i for i, p in enumerate(props) if any(k in p['model'] for k in ('m63_mount', 'm2_gun', 'm2_tripod', 'dshk_', 'quad50_', 'zpu4_gun', 'zpu4_mount', 'howitzer_m102', 'ext/m101', 'rocket_tripod', 'rocket_rail', 'rocket_122'))}
        gun |= {i for i, p in enumerate(props) if (p['name'] or '').startswith(('mv_heli_', 'mv_rotor_', 'mv_tail_'))}         # they leave
        keep = (sc['kinds'] != CP.K_CLIP) & (sc['kinds'] != CP.K_WATER) & ~np.isin(sc['srcs'], sorted(gun))
        T = sc['tris'][keep]; self.kind = sc['kinds'][keep]; self.src = sc['srcs'][keep]
        tr = []
        for (x, y, z0, z1, r, i) in sc['trunks']:
            P = [(x + r * math.cos(a), y + r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 7)[:-1]]
            for a, b in zip(P, P[1:] + P[:1]): tr += [((*a, z0), (*b, z0), (*b, z1), i), ((*a, z0), (*b, z1), (*a, z1), i)]
        if tr:
            T = np.concatenate([T, np.array([q[:3] for q in tr], float)]); self.kind = np.r_[self.kind, np.full(len(tr), CP.K_HULL)]; self.src = np.r_[self.src, [q[3] for q in tr]]
        self.nlo, self.nhi, self.na, self.nb, order = build_bvh(T)
        self.V = np.ascontiguousarray(T[order]); self.kind = self.kind[order]; self.src = self.src[order]

    def ray(self, O, D, tmax=20000.0):
        D = np.ascontiguousarray(np.asarray(D, float).reshape(-1, 3)); O = np.ascontiguousarray(np.broadcast_to(np.asarray(O, float), D.shape))
        return _many(O, D, np.broadcast_to(np.asarray(tmax, float), (len(D),)).copy(), self.nlo, self.nhi, self.na, self.nb, self.V)

    def what(self, i):
        """what triangle i belongs to"""
        if i < 0: return 'sky'
        if self.kind[i] == self.CP.K_TERRAIN: return 'ground'
        s = int(self.src[i])
        return self.sc['props'][s]['model'].split('/')[-1][:-5] if s >= 0 else self.sc['meshes'][-1 - s]['mat'].split('/')[-1].replace('.vmat', '')

    def ground(self, i): return self.kind[i] == self.CP.K_TERRAIN


def _blocked(S, t, h, off=0.0):
    g = (h >= 0) & (S.kind[np.maximum(h, 0)] == S.CP.K_TERRAIN)
    return (h >= 0) & np.where(g, t + off < NEAR_GROUND, t + off < NEAR)


def _arc(yaws, free):
    """the free run of yaw steps round the rest direction (index of 0) -> (left, right) in degrees; full circle = 180, 180"""
    n = len(yaws); mid = int(np.argmin(np.abs(yaws)))
    if not free[mid]: return 0.0, 0.0
    if free.all(): return float(yaws[-1]), float(-yaws[0])
    i = mid
    while i + 1 < n and free[i + 1]: i += 1
    j = mid
    while j > 0 and free[j - 1]: j -= 1
    return float(yaws[i]), float(-yaws[j])


def mounts(sc):
    by = {e['name']: e for e in sc['ents'] if e['name']}; out = []
    for n in range(1, 33):
        g = by.get('mv_mount_%d' % n)
        if g is None: continue
        kind, team = (by.get('mv_mountinfo_%d' % n, {}).get('msg') or 'm2:any').split(':')
        s = by.get('mv_mountseat_%d' % n)
        out.append(dict(n=n, kind=kind, team=team, pos=tuple(g['o']), yaw=float(g['a'][1]), seat=tuple(s['o']) if s else None))
    return out


_CELLS = None


def cells():
    global _CELLS
    if _CELLS is None:
        xs, ys = np.meshgrid(np.arange(-6400.0, 6400.0, 64.0) + 32.0, np.arange(-5120.0, 5120.0, 64.0) + 32.0)
        ok = np.asarray(L.foot_dist(xs, ys)) < 0
        xs, ys = xs[ok], ys[ok]; z = np.maximum(np.asarray(L.height(xs, ys), float), L.WATER_Z)
        _CELLS = np.stack([xs, ys, z + 40.0], 1)
    return _CELLS


def mount_report(S, m):
    kind = m['kind']; g = M.pick(kind) if kind in M.GUNS else dict(muzzle=64.0); back, up = g.get('cam_back', GEOM.get(kind, (46.0, 16.0))[0]), GEOM.get(kind, (46.0, 16.0))[1]
    P = np.array(m['pos'], float); cone = 180.0 if m['team'] == 'any' else CONE.get(kind, 60.0); full = cone >= 180.0      # (24 Dec) a gun of either side turns all the way round: 00_config MOUNT.CONE_ANY
    yaws = np.arange(-cone, cone + (0.0 if full else 0.1), 2.0); pit = np.arange(-DOWN, UP + 0.1, 1.0)
    Y, Q = np.meshgrid(yaws, pit, indexing='ij'); D = dirs(m['yaw'] + Y.ravel(), Q.ravel())
    t, h = S.ray(P + D * g['muzzle'], D); bm = _blocked(S, t, h, g['muzzle']).reshape(Y.shape)
    eye = P + (0.0, 0.0, up); C = eye - D * back; te, he = S.ray(C + D * (back + 60.0), D); be = _blocked(S, te, he, 60.0).reshape(Y.shape)
    lvl = (pit >= 0) & (pit <= 4); sky = pit >= 20
    any_ = lambda b, sel: ~b[:, sel].any(1)
    r = dict(n=m['n'], kind=kind, team=m['team'], pos=[round(float(v), 1) for v in P], yaw=round(m['yaw'], 1))
    r['arc_muzzle'] = _arc(yaws, any_(bm, lvl)); r['arc_eye'] = _arc(yaws, any_(be, lvl)); r['sky'] = _arc(yaws, any_(bm | be, sky)); r['sky_free'] = round(2.0 * float(any_(bm | be, sky).sum()), 0)
    mid = int(np.argmin(np.abs(yaws))); dep = 0.0
    for p in range(int(np.argmin(np.abs(pit))), -1, -1):
        if bm[mid, p] or be[mid, p]: break
        dep = -pit[p]
    r['dep'] = float(dep)
    # what stands in the level arc, by how many directions it takes
    lv = np.repeat(lvl[None], len(yaws), 0).ravel(); cnt = {}
    for bb, hh, tt in ((bm, h, t), (be, he, te)):
        for i in np.nonzero(bb.ravel() & lv)[0]: k = S.what(int(hh[i])); q = cnt.setdefault(k, [0, 1e9]); q[0] += 1; q[1] = min(q[1], float(tt[i]))
    r['blockers'] = ['%s (%d, from %.0f u)' % (k, v[0], v[1]) for k, v in sorted(cnt.items(), key=lambda q: -q[1][0])[:5]]
    # ground cells it can hit
    c = cells(); v = c - P; d = np.linalg.norm(v, axis=1); ya = (np.degrees(np.arctan2(v[:, 1], v[:, 0])) - m['yaw'] + 180) % 360 - 180; pi_ = np.degrees(np.arcsin(v[:, 2] / np.maximum(d, 1)))
    ok = (d < RANGE) & (d > 200) & (np.abs(ya) <= min(cone, 60.0) if not full else True) & (pi_ > -DOWN) & (pi_ < UP); c, v, d = c[ok], v[ok] / d[ok, None], d[ok]
    if len(c):
        tt, hh = S.ray(P + v * g['muzzle'], v, np.maximum(d - g['muzzle'] - 24.0, 1.0)); vis = hh < 0
        r['cells'] = int(vis.sum()); r['cells_1500'] = int((vis & (d > 1500)).sum())
        fl = []
        for l, nm, (fx, fy) in L.FLAGS:
            if ((np.hypot(c[:, 0] - fx, c[:, 1] - fy) < L.FLAG_R) & vis).any(): fl.append(l.upper())
        r['flags'] = ''.join(fl)
    else: r['cells'] = r['cells_1500'] = 0; r['flags'] = ''
    # leaves and nets in the way, near
    soft = {}
    for p in S.sc['props']:
        if p['solid'] and p['hull'] != 'trunk': continue
        dx, dy = p['o'][0] - P[0], p['o'][1] - P[1]; dd = math.hypot(dx, dy)
        if not 20 < dd < 420 or p['hi'][2] < P[2] - 4 or p['lo'][2] > P[2] + 40: continue
        if abs((math.degrees(math.atan2(dy, dx)) - m['yaw'] + 180) % 360 - 180) < min(cone, 45): k = p['model'].split('/')[-1][:-5]; soft[k] = min(soft.get(k, 1e9), dd)
    r['soft'] = ['%s %.0f u' % kv for kv in sorted(soft.items(), key=lambda q: q[1])[:6]]
    r['_grid'] = (yaws, pit, bm, be)
    return r


def verdict(r):
    out = []
    if r['kind'] in AA:
        if r['sky_free'] < MIN_SKY: out.append('sky %d deg' % r['sky_free'])
        return out
    if math.hypot(r['pos'][0] - L.TEMPLE[0], r['pos'][1] - L.TEMPLE[1]) < 230.0:           # the DShK on the temple's terrace fires DOWN into walled courts: no level arc and few 64-u cells by nature (layout.mounted_guns)
        if r['cells'] < MIN_CELLS_TEMPLE: out.append('%d cells' % r['cells'])
        return out
    a = min(r['arc_muzzle'][0], r['arc_eye'][0]) + min(r['arc_muzzle'][1], r['arc_eye'][1])
    if a < MIN_ARC: out.append('level arc %.0f deg' % a)
    if r['cells'] < MIN_CELLS: out.append('%d cells' % r['cells'])
    return out


def arty(S):
    by = {e['name']: e for e in S.sc['ents'] if e['name']}; out = []
    for side, key in (('ct', 'howitzer'), ('t', 'rocket')):
        g = M.pick(key)
        for k in range(1, 7):
            e = by.get('mv_gun_%s_%d' % (side, k)) or by.get('mv_guntube_%s_%d' % (side, k))
            if e is None: continue
            y0 = float(e['a'][1]); a = math.radians(y0); tr = g['trunnion']
            base = np.array([e['o'][0] + math.cos(a) * tr[0], e['o'][1] + math.sin(a) * tr[0], e['o'][2] + tr[2]]) if e['name'].startswith('mv_gun_') and 'gun' not in e['model'].split('/')[-1] else np.array(e['o'], float)
            shots = [('rest', y0, -g['rest_pitch'])]
            for l, nm, (fx, fy) in L.FLAGS:
                d = math.hypot(fx - e['o'][0], fy - e['o'][1]); shots.append((l.upper(), math.degrees(math.atan2(fy - e['o'][1], fx - e['o'][0])), 12.0 + 50.0 * min(d / 13000.0, 1.0)))
            row = dict(gun='%s_%d' % (side, k), pos=[round(float(v), 1) for v in e['o']], yaw=round(y0, 1), lines=[])
            for nm, yw, el in shots:
                D = dirs([yw], [el]); t, h = S.ray(base + D * 6.0, D)
                row['lines'].append(dict(to=nm, yaw=round(yw % 360, 1), elev=round(el, 1), hit=S.what(int(h[0])), dist=None if h[0] < 0 else round(float(t[0]) - g['muzzle'] + 6.0), clear=bool(h[0] < 0 or t[0] - g['muzzle'] + 6.0 >= ARTY_CLEAR)))
            out.append(row)
    return out


def picture(r, path):
    """the gun's field as a small chart: across = yaw, up = pitch; white free, orange blocked for the muzzle, blue for the eye, red both"""
    from PIL import Image, ImageDraw
    yaws, pit, bm, be = r['_grid']; im = np.full((len(pit), len(yaws), 3), 245, np.uint8)
    im[(bm & ~be).T] = (240, 160, 60); im[(be & ~bm).T] = (110, 150, 230); im[(be & bm).T] = (200, 50, 40); im = Image.fromarray(im[::-1]).resize((900, 420), 0)
    d = ImageDraw.Draw(im); x = 450; d.line((x, 0, x, 420), fill=(0, 0, 0)); y = 420 * (1 - (DOWN + 0.5) / (UP + DOWN + 1)); d.line((0, y, 900, y), fill=(0, 0, 0))
    d.text((6, 4), 'mount %d %s:%s at %s yaw %.0f, view +-%.0f deg yaw (left = the gunner\'s right), %d..+%d deg pitch' % (r['n'], r['kind'], r['team'], r['pos'], r['yaw'], abs(yaws[0]), -DOWN, UP), fill=(0, 0, 0)); im.save(path)


def run(sc, only=None, png=None, verbose=True):
    S = Scene(sc); rows = [mount_report(S, m) for m in mounts(sc) if only is None or m['n'] in only]; ar = arty(S)
    for r in rows:
        if png: os.makedirs(png, exist_ok=True); picture(r, os.path.join(png, 'mount_%d_%s.png' % (r['n'], r['kind'])))
        r['bad'] = verdict(r); del r['_grid']
        if verbose:
            print('mount %d %s:%s (%.0f, %.0f, %.0f) yaw %.0f: %s' % (r['n'], r['kind'], r['team'], *r['pos'], r['yaw'], 'BAD: ' + ', '.join(r['bad']) if r['bad'] else 'ok'))
            print('    level arc left/right: muzzle %.0f/%.0f, eye %.0f/%.0f; sky %.0f deg free; down %.0f; %d cells (%d past 1,500 u), flags %s' % (*r['arc_muzzle'], *r['arc_eye'], r['sky_free'], r['dep'], r['cells'], r['cells_1500'], r['flags'] or '-'))
            if r['blockers']: print('    in the level arc: ' + '; '.join(r['blockers']))
            if r['soft']: print('    leaves near: ' + ', '.join(r['soft']))
    for a in ar:
        if verbose: print('gun %s (%.0f, %.0f) yaw %.0f: %s' % (a['gun'], *a['pos'][:2], a['yaw'], '; '.join('%s %.0f/%.0f %s%s' % (q['to'], q['yaw'], q['elev'], 'clear' if q['clear'] else 'BLOCKED', '' if q['dist'] is None else ' (%s at %d u)' % (q['hit'], q['dist'])) for q in a['lines'])))
    return dict(mounts=rows, arty=ar)


def main():
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('vmap'); ap.add_argument('--json'); ap.add_argument('--png'); ap.add_argument('--only'); ap.add_argument('--check', action='store_true'); ap.add_argument('--scene'); ap.add_argument('--cache')
    a = ap.parse_args()
    if a.scene: import pickle; sc = pickle.load(open(a.scene, 'rb'))
    else:
        import dmx; dmx.COMPACT = True
        import check_play as CP
        if a.cache: CP.OUT = os.path.abspath(a.cache)          # (a scratch map: its scene is not written into out/cache; the folder needs props.json)
        sc = CP.load_scene(a.vmap)
    r = run(sc, set(int(v) for v in a.only.split(',')) if a.only else None, a.png)
    if a.json: json.dump(r, open(a.json, 'w'), indent=1)
    bad = [m['n'] for m in r['mounts'] if m['bad']]; barrels = ['%s %s' % (g['gun'], q['to']) for g in r['arty'] for q in g['lines'] if not q['clear']]
    print('gun sight: %d of %d mounted guns bad (%s); %d barrel lines blocked (%s)' % (len(bad), len(r['mounts']), ', '.join(map(str, bad)) or '-', len(barrels), ', '.join(barrels) or '-'))
    if a.check and (bad or barrels): sys.exit(1)


if __name__ == '__main__': main()
