"""house() on every footprint of the layout and on random ones: python testall.py [n random] [--layout[=file] | --random | --ruins] [--fast] [--part=k/n]. AI-generated (Claude) for skink52."""
import sys, json, time
import numpy as np
from concurrent.futures import ProcessPoolExecutor
from town import plan, LAYOUT, HEROES
from assemble import house, FACADES, key_rng
from check import check


def one(t):
    name, a, zf = t
    try:
        h = house(**a); more = extra_checks(name, a, h); tr = [m.tris() for m in h['trim']]; return name, a, h['body'].tris() + h['extra'].tris(), tr, h['info']['eco'], check(h, a['footprint'], a['eave'], h['info']['ridge'], zfight=zf) + more, h['trim'][0].select(tag='inside').tris(), h['glass'].tris(), len({round(sum(x), 2) for x in h['body'].tint})
    except Exception as e:
        import traceback; return name, a, 0, [0, 0, 0], 0, ['CRASH ' + traceback.format_exc()[-300:]], 0, 0, 0


def extra_checks(name, a, h):
    """what the first quality pass found: rooms that vanish, doorways nobody asked for, hulls in a passage, edges used twice"""
    e = []; P = h['parts']; k = [p['kind'] for p in P]; op = [p for p in P if p['kind'] == 'door' and p.get('open')]
    if a.get('ruin_plan'): from check import as_laid_out; return as_laid_out(h, a['ruin_plan'], a['footprint'])
    if a.get('state', 'whole') == 'ruin': return e
    if a.get('lit') is True and not a.get('enterable') and a['footprint'][0 if a['front'] % 2 == 0 else 1] >= 214 and not a.get('doors') and (k.count('light') != 1 or k.count('cat_seat') != 1): e.append('no lit room')
    if a.get('enterable') and len(op) != len(a['doors']): e.append('%d doorways for %d doors' % (len(op), len(a['doors'])))
    for p in op:
        if p['s'][1] - p['s'][0] < 56 and min(d[2] for d in a['doors']) >= 56: e.append('doorway %.0f wide' % (p['s'][1] - p['s'][0]))
    if a.get('passage'):                                       # nothing may stand in the way through
        w, s_, pw = a['passage']; L, W = a['footprint']; C = np.array([(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]); d = (C[(w + 1) % 4] - C[w]) / np.linalg.norm(C[(w + 1) % 4] - C[w])
        for q in h['body'].P + h['trim'][0].P: c_ = q.mean(0); t = (c_[:2] - C[w]) @ d; dp = abs((c_[:2] - C[w]) @ np.array([-d[1], d[0]])); e += ['something in the passage at %s' % c_.round()] if abs(t - s_) < pw / 2 - 6 and 4 < c_[2] < 80 and 12 < dp < (W if w % 2 == 0 else L) - 12 and not e else []
    gw = a.get('ground_windows'); n = len([p for p in P if p['kind'] == 'window' and p['storey'] == 0])
    if gw:                                                       # a few of the layout's windows lie in its own doors: those cannot be built
        L, W = a['footprint']; C = [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]; pt = lambda w, s: np.array(C[w]) + (np.array(C[(w + 1) % 4]) - C[w]) / np.linalg.norm(np.array(C[(w + 1) % 4]) - C[w]) * s
        gw = [g for g in gw if all(np.linalg.norm(pt(g[0], g[1]) - d[:2]) > d[2] / 2 + 4 for d in a['doors'])]
    if gw is not None and not len(gw) <= n <= len(a['ground_windows']): e.append('%d ground windows, the layout has %d' % (n, len(gw)))
    if a.get('passage') and any(q['kind'] not in ('steps_ramp', 'shop_fill', 'lit_fill') for q in h['hulls']): e.append('hull in a passage')
    if sum(k.count(x) for x in ('shop', 'light')) and len([q for q in h['hulls'] if q['kind'][-4:] == 'fill']) < k.count('light'): e.append('room to crouch in behind a pane')
    from house import Frame
    L, W = a['footprint']; C = [(-L / 2, -W / 2), (L / 2, -W / 2), (L / 2, W / 2), (-L / 2, W / 2)]; T0 = h['trim'][0]; cen = np.array([q.mean(0) for q in T0.P])
    for p in P:                                                 # a window of an open room needs its frame on the inside too
        if p['kind'] == 'window' and p.get('cell') == 'open':
            fr = Frame(C[p['wall']], C[(p['wall'] + 1) % 4]); s, d = (cen - fr.a) @ fr.s, (cen - fr.a) @ fr.n; bare = not ((s > p['s'][0] - 6) & (s < p['s'][1] + 6) & (d < -4.5 + 0) & (cen[:, 2] > p['z'][0]) & (cen[:, 2] < p['z'][1]) & (T0.normals() @ fr.n < -.8)).any(); e += ['window without a frame inside'] if bare and 'window without a frame inside' not in e else []
    for q in h['trim'][0].P:                                    # nothing may hang beside the house near the ground
        lo, hi = q.min(0), q.max(0)
        if hi[2] < 100 and (lo[0] > a['footprint'][0] / 2 + 3 or hi[0] < -a['footprint'][0] / 2 - 3) and (lo[1] > a['footprint'][1] / 2 + 3 or hi[1] < -a['footprint'][1] / 2 - 3): e.append('trim beside a corner %s' % lo.round()); break
    return e


def ruins(n, seed=9):
    """every kind of ruin on random footprints, and on every closed town house of the layout"""
    from ruin import KINDS
    out = []
    for i in range(n):
        r = key_rng(seed, 'rr', i); L, W = float(r.uniform(140, 440)), float(r.uniform(130, 340)); e = float(r.uniform(150, 470)); roof = ['gable', 'gable', 'gable', 'flat'][r.randint(4)]; w = int(r.randint(4)); f = FACADES[r.randint(6)]; d = [(0, -W / 2), (L / 2, 0), (0, W / 2), (-L / 2, 0)][w]
        out.append(('ruin%d_%s' % (i, KINDS[i % 4]), dict(footprint=(L, W), eave=e, roof=roof, seed=i + 50, climb=bool(i % 8 == 2), side=['west', 'east'][r.randint(2)], doors=[(d[0], d[1], 64.0, 104.0)] if r.rand() < .5 else [], facade=f, tint=int(r.randint(5)), front=w, free=tuple(float(q) for q in np.where(np.arange(4) == w, 300, r.choice([4, 60, 200, 300], 4))), state='ruin', ruin_kind=KINDS[i % 4])))
    for p in plan(json.load(open(LAYOUT))):
        if p['id'] not in HEROES and p['args']['eave'] > 240 and min(p['args']['footprint']) > 125: out.append(('ruin_' + p['id'], dict(p['args'], state='ruin')))
    return out


def randoms(n, seed=5):
    out = []
    for i in range(n):
        r = key_rng(seed, 'rnd', i); L, W = float(r.uniform(110, 520)), float(r.uniform(100, 340)); e = float(r.uniform(130, 480)); roof = ['gable', 'gable', 'hip', 'flat'][r.randint(4)]; ent = r.rand() < .3; f = ('sixties', 'east', 'brick')[r.randint(3)] if roof == 'flat' else FACADES[r.randint(6)]
        w = int(r.randint(4)); q = (L if w % 2 == 0 else W) * float(r.uniform(-.25, .25)); d = [(q, -W / 2), (L / 2, q), (q, W / 2), (-L / 2, q)][w]; doors = [(d[0], d[1], 64.0, 104.0)] if ent or r.rand() < .3 else []
        out.append(('rnd%d' % i, dict(footprint=(L, W), eave=max(e, 150) if ent else e, roof=roof, seed=int(r.randint(99999)), side=['west', 'east'][r.randint(2)], doors=doors, enterable=ent, upper=ent and e > 260 and r.rand() < .5, stair=[-L / 2 + 20, -W / 2 + 20, -L / 2 + 90, -W / 2 + 76],
                                      facade=f, tint=int(r.randint(5)), damage=float(r.choice([0, 0, .5, .9])), passage=(w, (L if w % 2 == 0 else W) / 2 + 0.0, 96.0) if not ent and not doors and r.rand() < .5 and min(L, W) > 150 and e > 200 else None, front=w if doors else int(r.randint(4)), free=tuple(float(q) for q in r.choice([4, 14, 40, 150, 600], 4)), ridge_axis=[None, 'x', 'y'][r.randint(3)] if roof == 'gable' and max(L, W) < 340 else None)))
    return out


LAY = next((x[9:] for x in sys.argv if x[:9] == '--layout='), LAYOUT)


if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if a[0] != '-']; n = int(A[0]) if A else 40; zf = '--fast' not in sys.argv; J = [(p['id'], p['args'], zf) for p in plan(json.load(open(LAY)))] * ('--random' not in sys.argv) + [(k, a, zf) for k, a in randoms(n)] * (not any(x[:8] == '--layout' for x in sys.argv)) if '--ruins' not in sys.argv else [(k, a, zf) for k, a in ruins(n)]; t = time.time(); pt = next((x[7:] for x in sys.argv if x[:7] == '--part='), '0/1').split('/'); J = J[int(pt[0])::int(pt[1])]; bad = 0; S = np.zeros(5)
    with ProcessPoolExecutor(4) as ex:
        R_ = []
        for name, a, b, tr, eco, e, ins, gl, nt in ex.map(one, J, chunksize=4):
            R_.append(b + tr[0])
            if name[:3] != 'rnd': S += [b, *tr, 1]
            if e: bad += name not in HEROES or any('open edges' in x for x in e); print('HERO' if name in HEROES else '', name, tuple(round(q) for q in a['footprint']), round(a['eave']), a['roof'], a['facade'], b, tr, 'eco', eco, '; '.join(e)[:420])
    print('%d houses, %d with faults, %.0f s. Town: shell %d, trim LOD0 %d, LOD1 %d, LOD2 %d triangles in %d houses' % (len(J), bad, time.time() - t, *S))
    if '--ruins' not in sys.argv:                              # the brief's own test: ten in a row, no two alike
        from street import ten
        for sd in ('west', 'east'):
            T = ten(sd); k = [t['key'] for t in T]; g = [t['sign'] for t in T if t['sign'] >= 0]; d = len(k) - len(set(k)) + len(g) - len(set(g)); bad += d > 0; print('ten in a row, %s: %d different facades and colours, %d shops, %s' % (sd, len(set(k)), len(g), 'repeats: %d' % d if d else 'none alike'))
    try: import trimesh.ray.ray_pyembree
    except Exception: print('BACK FACES NOT CHECKED: pip install trimesh embreex')
    if '--ruins' in sys.argv: print('ruins: %.0f triangles at LOD0 on average, %d at most' % (np.mean(R_), max(R_)))
    sys.exit(bad > 0)
