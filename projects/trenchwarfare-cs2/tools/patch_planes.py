"""Chain stage 9v_planes, the LAST one (23 Dec 2026): the parked aircraft stand on wheels and tail skid, nose up.
usage: python tools/patch_planes.py --in V --out V [--stage out/addon] [--planes planes.json] [--targets T] [--report R]
The rebuilt SPAD and Dr.I (tools/build_planes.py) have the same origin and the same level flying pose as the old ones, so a parked one needs a pitch and a height: planes.json "parked" on flat ground, here
fitted to the ground under its two wheels and its skid. Changed, and nothing else:
 1 every aircraft (tw_plane_<t|ct>_N and the static ones in the hangars): angles pitch and origin z. x, y, yaw, roll and every key stay, skink52's own included (they are listed)
 2 its propeller (tw_prop_<tg>_N, static: the nearest one): on the new hub, pitch and yaw of the aircraft, its own roll kept
 3 tw_plane_smoke_<tg>_N (parented to the aircraft): the same place on the airframe
 4 two hidden props tw_prop_spin_t / _ct, which load the blurred propeller for the script (like tw_uniform_N), only when that model is staged
An aircraft that already stands within 4 degrees of the parked pitch (saved in Hammer after this stage has shipped) keeps its pose; only a propeller that is off its hub is put back.
Last, because 9_user and 9t_tint know skink52's objects by their place. Where things stood before goes to <out>.moves.json, which tools/user_edits.py reads for the next Hammer save; the moves of earlier runs stay in it (write_moves).
A build without out/step35 (the rebuilt aircraft) changes nothing here, an old aircraft would be wrong at this pitch; one with it and without planes.json or its models stops. AI-generated (Claude) for skink52."""
import glob, json, math, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np                            # noqa: E402
import look_lib as L                          # noqa: E402
# what touches the ground, in the level model: axle (x, z), tyre radius, skid (x, z), half the track (p_spad7.py / p_dr1.py)
FEET = {'plane_spad7': (85.2, 13.1, 13.1, -82.4, 49.2, 29.85), 'plane_dr1': (90.1, 14.2, 14.2, -80.0, 49.6, 32.5)}
OLD_HUB = {'plane_spad7': (120.409, -.671, 57.977), 'plane_dr1': (123.918, .026, 69.367)}      # of the models before: where the map has the propellers
SPIN = {'t': ('plane_dr1', (-960., 640., -3600.)), 'ct': ('plane_spad7', (-960., 480., -3600.))}
KEYS = dict(solid='0', rendercolor='255 255 255', skin='default', DefaultAnim='', disableshadows='1', fademindist='-1', fademaxdist='0', StartDisabled='0', HoldAnimation='0', RandomAnimation='0')      # as patch_uniforms.py
STEP = os.path.join(L.OUT, 'step35', 'deploy_files.txt')      # tools/build_step35.py
SINK, WORSE = .3, 3.0                         # wheels and skid this deep in the wet ground; an overlap this much deeper than before stops the stage
base = lambda s: s.replace('\\', '/').split('/')[-1][:-5]
M = lambda n, s='': 'models/tw/ext/%s/%s%s.vmdl' % (n, n, s)
def at(p, v): return np.array(p['o'], float) + L.rot(p['a']) @ np.array(v, float)


def fit(n, x, y, yaw, gz):
    """(pitch, z, ground under the wheels and the skid): both wheels' mean height (a little under it when they differ) and the skid on the ground"""
    xw, zw, R, xs, zs, hw = FEET[n]; c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); g = lambda u, v: gz(x + c * u - s * v, y + s * u + c * v); t = math.radians(16.5)
    for _ in range(6):
        ct, st = math.cos(t), math.sin(t); ux, us = xw * ct - zw * st, xs * ct - zs * st; a, b, d = g(ux, hw), g(ux, -hw), g(us, 0); gw = (a + b) / 2 - abs(a - b) / 4 - SINK; gs = d - SINK
        # height of a point over the origin: x sin t + z cos t; axle - R on gw, skid on gs
        A, B = xw - xs, zw - zs; t = math.asin((R + gw - gs) / math.hypot(A, B)) - math.atan2(B, A)
    return -math.degrees(t), gs - (xs * math.sin(t) + zs * math.cos(t)), (a, b, d)


def plan(rows, named, P, gz):
    """rows: prop dicts of every aircraft and propeller; named: {name: point entity}. -> list of dict(kind, r, o, a, ...); raises ValueError"""
    air = [r for r in rows if base(r['model']) in [n + k for n in FEET for k in ('', '_dyn')]]; props = [r for r in rows if base(r['model']) in [n + '_prop' for n in FEET]]; used, out = set(), []
    for r in air:
        n = base(r['model']).replace('_dyn', ''); q = P[n]; pitch, z, g = fit(n, r['o'][0], r['o'][1], r['a'][1], gz)
        if abs(pitch - q['parked']['pitch']) > 4: raise ValueError('%s %s: the ground asks for pitch %.1f, planes.json says %.1f' % (n, r['name'], pitch, q['parked']['pitch']))
        kept = abs(r['a'][0] - q['parked']['pitch']) < 4; new = dict(r) if kept else dict(r, o=[r['o'][0], r['o'][1], round(z, 3)], a=[round(pitch, 3), r['a'][1], r['a'][2]])
        if r['name']:
            f = [p for p in props if p['name'] == r['name'].replace('tw_plane_', 'tw_prop_')]
        else: f = sorted((p for p in props if not p['name'] and base(p['model']) == n + '_prop' and id(p) not in used), key=lambda p: min(math.dist(p['o'], at(r, h)) for h in (OLD_HUB[n], q['hub'])))[:1]
        if len(f) != 1 or id(f[0]) in used: raise ValueError('%d propellers for %s %s' % (len(f), n, r['name'] or r['o']))
        f = f[0]; off = min(math.dist(f['o'], at(r, h)) for h in (OLD_HUB[n], q['hub'])); used.add(id(f))
        if off > 25 and not (kept or r['name']) or off > 200 and not r['name']: raise ValueError('the propeller of %s %s is %.0f u from its hub' % (n, r['name'] or r['o'], off))
        hub = at(new, q['hub']); pk = kept and math.dist(f['o'], hub) < 3; pn = dict(f) if pk else dict(f, o=[round(float(v), 3) for v in hub], a=[new['a'][0], new['a'][1], f['a'][2]]); sm = None
        if r['name']:
            e = named.get(r['name'].replace('tw_plane_', 'tw_plane_smoke_'))
            if e is None: raise ValueError('no smoke entity for ' + r['name'])
            local = L.rot(r['a']).T @ (np.array(e['o'], float) - np.array(r['o'], float)); w = at(new, (0, 0, 60) if kept or np.linalg.norm(local) > 90 else local)      # make_map.py puts it at (0, 0, 60)
            sm = None if math.dist(w, e['o']) < .05 else (e, [round(float(v), 3) for v in w])
        out.append(dict(n=n, r=r, new=new, kept=kept, prop=f, pnew=pn, pkept=pk, smoke=sm, ground=g))
    left = [p for p in props if id(p) not in used]
    if left: raise ValueError('%d propellers without an aircraft: %s' % (len(left), [p['name'] or p['o'] for p in left]))
    return out


def hulls3(p):
    """the collision hulls of a prop as point clouds; a stock model: its box; nothing for what needs no room"""
    L.hulls(p) if L.find(p['model']) or L.bounds(p['model']) else None
    return [(v * np.array(p['s'])) @ L.rot(p['a']).T + np.array(p['o']) for v in L._H.get(p['model'], [])]
def depth(A, B):
    """radius of the largest ball that fits into both convex clouds (0: they do not overlap)"""
    from scipy.spatial import ConvexHull
    from scipy.optimize import linprog
    if (A.min(0) >= B.max(0)).any() or (B.min(0) >= A.max(0)).any(): return 0.
    E = np.concatenate([ConvexHull(A).equations, ConvexHull(B).equations]); r = linprog([0, 0, 0, -1], A_ub=np.c_[E[:, :3], np.ones(len(E))], b_ub=-E[:, 3], bounds=[(None, None)] * 3 + [(0, None)]); return float(r.x[3]) if r.status == 0 else 0.
def overlap(p, q):
    A, B = hulls3(p), hulls3(q)
    if not A or not B: return 0.
    a, b = np.concatenate(A), np.concatenate(B); return 0. if (a.min(0) >= b.max(0)).any() or (b.min(0) >= a.max(0)).any() else max(depth(x, y) for x in A for y in B)


def clear(jobs, solids, starts, gz):
    """what the new pose runs into, against the old pose: (lines, faults)"""
    lines, bad = [], []
    for j in jobs:
        r, new, nm = j['r'], j['new'], j['r']['name'] or '%s at (%.0f %.0f)' % (j['n'], j['r']['o'][0], j['r']['o'][1])
        for q in solids + [k['new'] for k in jobs if k is not j]:
            if abs(q['o'][0] - r['o'][0]) > 700 or abs(q['o'][1] - r['o'][1]) > 700: continue
            b, a = overlap(r, q), overlap(new, q)
            if a > .5 or b > .5: lines.append('%s and %s at (%.0f %.0f): %.1f u into each other, level it was %.1f' % (nm, base(q['model']), q['o'][0], q['o'][1], a, b))
            if a > b + WORSE and not j['kept'] and not any(k['kept'] for k in jobs if k['new'] is q): bad.append(lines[-1])      # a pose saved in Hammer is his to choose: listed only
        H = hulls3(new)
        for s in starts:
            if abs(s[0] - r['o'][0]) > 250 or abs(s[1] - r['o'][1]) > 250: continue
            B = np.array([[s[0] + x, s[1] + y, s[2] + z] for x in (-16, 16) for y in (-16, 16) for z in (1, 72)], float); d = max(depth(h, B) for h in H); d0 = max(depth(h, B) for h in hulls3(r))
            if d > 0: (bad if d > d0 + .5 else lines).append('%s: a player start at (%.0f %.0f %.0f) stands %.1f u inside, level it was %.1f' % (nm, *s, d, d0))
        t = L.tris_of(new['model']).reshape(-1, 3); t = t[(t[:, 2] < 62)]; w = t @ L.rot(new['a']).T + np.array(new['o']); k = np.argsort(w[:, 2])[:4000]; low = np.array([p[2] - gz(p[0], p[1]) for p in w[k]]); body = np.abs(t[k, 0] - FEET[j['n']][0]) > 16
        j['low'] = (float(low.min()), float(low[body].min()) if body.any() else 9.)
        if low.min() < -5: bad.append('%s: %.1f u into the ground' % (nm, -low.min()))
    return lines, bad


def data(a):
    """planes.json and proof that the models of this build are the rebuilt ones -> (dict, where from) or (None, why not). Whether they are in the build is said by out/step35/deploy_files.txt"""
    if not a.planes and not os.path.isfile(STEP): return None, 'the rebuilt aircraft are not in this build (no out/step35/deploy_files.txt)'
    c = [a.planes] if a.planes else [p for p in [os.path.join(L.OUT, 'planes.json')] + sorted(glob.glob(os.path.join(L.OUT, 'step*', 'planes.json')), key=os.path.getmtime, reverse=True) if os.path.isfile(p)]
    if not c: return None, 'no planes.json in out/ or out/step*/'
    P = json.load(open(c[0], encoding='utf-8'))
    for n in FEET:
        if n not in P: return None, '%s has no %s' % (c[0], n)
        flat = fit(n, 0, 0, 0, lambda x, y: 0.); q = P[n]['parked']
        if abs(flat[0] - q['pitch']) > .3 or abs(flat[1] + SINK - q['lift']) > .6: sys.exit('patch_planes: %s on flat ground: %.2f / %.2f here, planes.json %.2f / %.2f: the wheels or the skid have moved, see FEET: nothing written' % (n, flat[0], flat[1] + SINK, q['pitch'], q['lift']))
        for s in ('', '_dyn'):
            t = L.tris_of(M(n, s)); b = P[n]['bounds']
            if t is None: return None, 'no model %s' % M(n, s)
            v = t.reshape(-1, 3)
            if max(np.abs(v.min(0) - b[0]).max(), np.abs(v.max(0) - b[1]).max()) > 1.5: return None, '%s in the staged addon is not the rebuilt model (its size is not that of %s)' % (M(n, s), c[0])
    return P, c[0]


def write_moves(path, moves):
    """<out>.moves.json: this run's moves first, then every move of the file that was there and is not among them. 9_user reads it BEFORE this stage writes it, and an aircraft skink52 moved in Hammer is no
    longer a move of this stage once 9_user has set it: without the older entries its edit would be found in the first chain run after his save only and stop 9_user in the next one"""
    try: old = json.load(open(path, encoding='utf-8')).get('moves', []) if os.path.isfile(path) else []
    except ValueError: old = []; print('  WARNING %s cannot be read: older moves lost' % path)
    same = lambda p, q: p['model'] == q['model'] and p['name'] == q['name'] and math.dist(p['old'], q['old']) < 2 and math.dist(p['new'], q['new']) < 2; out = list(moves)
    for q in old:
        if not any(same(p, q) for p in out): out.append(dict(q, earlier=True))
    with open(path + '.tmp', 'w', encoding='utf-8') as f: json.dump(dict(tool='tools/patch_planes.py', moves=out), f, indent=1)
    os.replace(path + '.tmp', path); print('  moves for user_edits.py: %d of this run, %d of earlier runs' % (len(moves), len(out) - len(moves)))


def main():
    import patch_seams as PS
    a = L.args(__doc__, ('--stage', dict(default=os.path.join(L.OUT, 'addon'))), ('--planes', {})); L.ROOTS[:1] = [os.path.abspath(a.stage)] + ([] if a.planes else [os.path.join(os.path.dirname(STEP), 'addon')]); P, why = data(a)
    if P is None and not a.planes and os.path.isfile(STEP): sys.exit('patch_planes: the build has out/step35 (the rebuilt aircraft), but %s. They would be parked level, tails in the air: nothing written' % why)
    K = L.Patch(a, 'patch_planes', PS.V, PS.dmx, PS.safepath); m = K.m; moves = []
    mv = os.path.splitext(K.outp)[0] + '.moves.json'
    if P is None:
        print('AIRCRAFT NOT CHANGED: %s' % why); K.rep['not_changed'] = why; write_moves(mv, []); K.save('aircraft left level: %s' % why); return 0
    rows = L.prop_rows(m); named, starts = {}, []
    for r in rows: r['name'] = m.name(r['e']) or ''
    for e in m.entities():
        n, c = m.name(e) or '', m.cls(e)
        if n.startswith('tw_plane_smoke_'): named[n] = dict(e=e, name=n, o=[float(v) for v in m.origin(e)])
        if c.startswith('info_player'): starts.append([float(v) for v in m.origin(e)])      # not the plane_<tg>_N posts: a pilot's own place, always inside the hulls of his aircraft
    gz = L.ground(m)['z']
    try: J = plan(rows, named, P, gz)
    except ValueError as x: sys.exit('patch_planes: %s: nothing written' % x)
    mine = {id(j[k]) for j in J for k in ('r', 'prop')}; solids = [r for r in rows if id(r) not in mine and r['solid'] != '0' and r['cls'] == 'prop_static' and min(math.dist(r['o'][:2], j['r']['o'][:2]) for j in J) < 700]
    lines, bad = clear(J, solids, starts, gz); own = L.Owner(); his = []
    for x in lines: print('  ' + x)
    if bad: sys.exit('patch_planes: ' + '; '.join(bad) + ': nothing written')
    rep = []
    for j in J:
        for r, new, k in ((j['r'], j['new'], j['kept']), (j['prop'], j['pnew'], j['pkept'])):
            if own.users(r['model'], r['vg'], r['o']) or own.seed(r['model'], r['o'])[0] is not r['o']: his.append(dict(model=base(r['model']), name=r['name'], at=r['o'], angles=r['a'], now=new['o'], now_angles=new['a']))
            if k: continue
            K.place(r['e'], None if new['o'] == r['o'] else new['o'], new['a'], 'parked on wheels and skid'); moves.append(dict(cls=r['cls'], name=r['name'], model=r['model'], old=r['o'], new=new['o']))
        if j['smoke']: e, o = j['smoke']; K.place(e['e'], o, None, 'smoke, on the parked aircraft'); moves.append(dict(cls='info_particle_system', name=e['name'], model='', old=e['o'], new=o))
        rep.append(dict(model=j['n'], name=j['r']['name'], kept=j['kept'], pitch=j['new']['a'][0], z=[round(j['r']['o'][2], 2), j['new']['o'][2]], ground=[round(v, 2) for v in j['ground']], lowest=[round(v, 2) for v in j['low']]))
    have = {r['name'] for r in rows}; spin = []
    for tg, (n, o) in SPIN.items():
        nm = 'tw_prop_spin_' + tg
        if nm in have or not L.find(M(n, '_prop_spin')): continue
        if any(math.dist(m.origin(e), o) < 100 for e in m.entities()): sys.exit('patch_planes: %s has no room at %s: nothing written' % (nm, o))
        e = K.prop(M(n, '_prop_spin'), o, (0, 0, 0), 'tw_gen', 'hidden precache prop of the blurred propeller', cls='prop_dynamic', **dict(KEYS, targetname=nm)); spin.append(nm)
        for k in ('bakelighting', 'lodlevel', 'baketoworld', 'rendertocubemaps'): m.delp(e, k)
    K.rep.update(planes=why, aircraft=rep, skink52=his, clearance=lines, blurred=spin); write_moves(mv, moves)
    for h in his: print('  skink52\'s (place and heading kept): %s %s %s %s -> %s %s' % (h['model'], h['name'], [round(v, 2) for v in h['at']], [round(v, 2) for v in h['angles']], h['now'], h['now_angles']))
    n = [j for j in J if not j['kept']]; K.save('%d of %d aircraft parked at pitch %.1f to %.1f, %d blurred propellers' % (len(n), len(J), min([j['new']['a'][0] for j in n] or [0]), max([j['new']['a'][0] for j in n] or [0]), len(spin)))
    return 0


if __name__ == '__main__': sys.exit(main())
