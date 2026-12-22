"""Builds both tanks of mg_coldfront from code: meshes with 4 LODs, textures, hulls, materials, model files and parts.json.

    python build.py                      both tanks, everything (run it under watchdog.py)
    python build.py w --mesh             geometry and parts.json only, 2 s: the loop while modelling (shots.py then draws in plain colours)
    python build.py e --quick            1024 textures, skin green only
    python build.py w --only turret      builds one part's budget table and stops: what costs the triangles
    --out DIR (default D:/work/warfare3/models/tanks/out, or $CF_TANK_OUT), --skins green,winter, --no-wreck

Output: <out>/<model>/ models/coldfront/<model>/*.smd *.vmdl and materials/models/coldfront/<model>/*.png *.vmat (addon content layout), and
<out>/<side>.pkl, the meshes that check.py and shots.py read. Rendered with our own renderer only, never compiled here. AI-generated (Claude) for skink52.
"""
import argparse, importlib, json, os, pickle, sys, time
import numpy as np
from PIL import Image
import tankkit as K
import tankmat as M
import modelio

OUT = os.environ.get('CF_TANK_OUT', 'D:/work/warfare3/models/tanks/out'); PREFIX = 'coldfront'
SKINS = ('green', 'winter', 'green_dmg', 'winter_dmg')          # skin 0..3 of hull, turret, barrel, roof_mg; tracks: 0..7 phases, 8 blur, then 9..17 the same with the winter gear
BUDGET = {'hull': (10500, 3000, 1150, 400), 'turret': (8000, 2700, 1050, 320), 'barrel': (2500, 900, 350, 120), 'roof_mg': (2500, 500, 150, 40),
          'track': (5250, 2450, 1150, 310), 'wreck': (14000, 6000, 2000)}
TOTAL_MAX = (34000, 12000, 5000, 1500)          # MODEL_SPEC: 28,000, up to 34,000 if it shows
LOD_T = [0.0, 30.0 / 16, 75.0 / 16, 170.0 / 16]           # modelio multiplies by 16; as mg_monsoon's guns but a little further out: a tank is 5 x their size
LOD_AT = (90, 700, 1700, 3600)                            # u: where shots.py shows each LOD (estimate from monsoon's measured switches at 1080p)


def load(side): return importlib.import_module('tank_' + side)


def pivots(T):
    r, t = np.array(K.RING), np.array(K.TRUNNION)
    return dict(hull=np.zeros(3), track_l=np.zeros(3), track_r=np.zeros(3), wreck=np.zeros(3), turret=r, barrel=r + t, roof_mg=np.array(T.MG))


def moved(m, t): q = m.copy(); q.ID, q.RW = m.ID, m.RW; q.V = q.V + t; return q


def tri3(m, t=(0, 0, 0)): return (m.V + np.asarray(t))[m.F]


# ---------------------------------------------------------------- geometry
def meshes(T, wreck=True):
    """{part: [mesh per LOD]}: hull turret barrel roof_mg gear (left running gear) belt (left belt) wreck"""
    P = {n: K.lods(f, drop=getattr(T, 'DROPS', {}).get(n)) for n, f in T.PARTS.items()}; P['gear'] = K.lods(T.gear); P['belt'] = [K.belt_mesh(T.BELT, T.TW, T.TY, l) for l in range(4)]
    if wreck:
        ms = []
        for l in (1, 2, 3):
            k = K.TankKit(l); k.min_sides = 7; T.wreck(k); ms.append(k.mesh()); ms[-1].charts = [dict(c) for c in ms[0].charts] if l > 1 else ms[-1].charts
        P['wreck'] = ms; bm = K.belt_mesh(T.BELT, T.TW, T.TY, 1); P['wreck_belt'] = [bm, K.belt_mesh(T.BELT, T.TW, T.TY, 2), K.belt_mesh(T.BELT, T.TW, T.TY, 3)]
    return P


def counts(P):
    """triangles per part and LOD as the game draws them (each track = gear + belt), and the total of a living tank"""
    c = {n: [len(m.F) for m in P[n]] for n in ('hull', 'turret', 'barrel', 'roof_mg')}
    c['track_l'] = c['track_r'] = [len(a.F) + len(b.F) for a, b in zip(P['gear'], P['belt'])]; tot = [sum(c[n][l] for n in c) for l in range(4)]
    if 'wreck' in P: c['wreck'] = [len(a.F) + 2 * len(b.F) for a, b in zip(P['wreck'], P['wreck_belt'])]
    return c, tot


def table(P, c, tot, tags=None):
    print('%-9s %s' % ('part', ' '.join('%14s' % ('LOD%d' % l) for l in range(4))))
    for n, v in c.items(): b = BUDGET['track' if n.startswith('track') else n]; print('%-9s %s' % (n, ' '.join('%6d /%6d%s' % (x, y, '!' if x > y else ' ') for x, y in zip(v, b))))
    print('%-9s %s' % ('all', ' '.join('%6d /%6d%s' % (x, y, '!' if x > y else ' ') for x, y in zip(tot, TOTAL_MAX))))
    for n in (['hull', 'turret', 'barrel', 'roof_mg', 'gear'] if tags is None else tags):
        t = [m.tris for m in P[n]]; print('  %s: %s' % (n, ', '.join('%s %s' % (k, '/'.join(str(x.get(k, 0)) for x in t)) for k in t[0])))


# ---------------------------------------------------------------- files
def smd(path, sets):
    """sets: [(vertices, normals, faces, uv (nv, 2), material name)]; uv v counts from the top of the image, SMD wants it from the bottom; ModelDoc turns 90 degrees"""
    L = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for V, N, F, uv, mat in sets:
        a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2; F = F[a >= 1e-6]
        T = np.column_stack([V[:, 1], -V[:, 0], V[:, 2], N[:, 1], -N[:, 0], N[:, 2], uv[:, 0], 1 - uv[:, 1]])
        s = ['0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f' % tuple(t) for t in T]
        for f in F: L.append(mat); L += [s[i] for i in f]
    L.append('end'); open(path, 'w', newline='\n').write('\n'.join(L) + '\n')


def groups(txt, default, others):
    """adds MaterialGroups (skins 1..) to a modelio vmdl: others = [(name, {default vmat: vmat})]; the order is the index of the Skin input"""
    g = ''
    for name, mp in others:
        g += '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "%s"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n%s\t\t\t\t\t\t]\n\t\t\t\t\t},\n' % (name,
            ''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n' % (a, b) for a, b in mp.items()))
    k = 'global_default_material = ""\n\t\t\t\t\t},\n'; assert txt.count(k) == 1; return txt.replace(k, k + g)


def save(p, a): Image.fromarray(a).save(p, compress_level=3)


def write_set(out, rel, name, m, shared=None, alpha=False):
    """one map set as PNG + vmat; shared: names of maps another set already wrote (normal, ao)"""
    d = os.path.join(out, rel); os.makedirs(d, exist_ok=True); t = dict(shared or {})
    for k in ('color', 'normal', 'rough', 'metal', 'ao'):
        if k in t: continue
        save(os.path.join(d, '%s_%s.png' % (name, k)), m[k]); t[k] = '%s/%s_%s.png' % (rel, name, k)
    if alpha: save(os.path.join(d, name + '_trans.png'), m['alpha'])
    vm = '%s/%s.vmat' % (rel, name)
    modelio.write_vmat(out, vm, t, comment='%s (mg_coldfront tank, all computed, AI-generated)' % name, alpha='%s/%s_trans.png' % (rel, name) if alpha else None)
    return vm, t


def build(side, args):
    t0 = time.time(); T = load(side); P = meshes(T, not args.no_wreck); c, tot = counts(P); piv = pivots(T)
    print('\n%s: meshes in %.1f s, belt %.1f u, %d links, pitch %.3f u' % (T.NAME, time.time() - t0, T.BELT.L, T.BELT.n, T.BELT.pitch)); table(P, c, tot)
    out = os.path.join(args.out, T.NAME); mr, rr = 'models/%s/%s' % (PREFIX, T.NAME), 'materials/models/%s/%s' % (PREFIX, T.NAME); os.makedirs(os.path.join(out, mr), exist_ok=True)
    A = M.join([P['hull'][0], P['gear'][0]]); Bm = M.join([moved(P[n][0], piv[n]) for n in ('turret', 'barrel', 'roof_mg')]); size = 1024 if args.quick else 2048
    skins = tuple(args.skins.split(',')) if args.skins else ('green',) if args.quick else SKINS
    tx = {}; dens = {}; rects = {}; atl = {'a': A, 'b': Bm}
    for a, m in atl.items(): rects[a] = M.pack(m.charts, size); dens[a] = rects[a][0] * (2048 / size)
    nh = len(P['hull'][0].charts); nt, nb = len(P['turret'][0].charts), len(P['barrel'][0].charts)
    sl = dict(hull=('a', 0, nh), gear=('a', nh, None), turret=('b', 0, nt), barrel=('b', nt, nt + nb), roof_mg=('b', nt + nb, None))
    UV = {n: [M.atlas_uv(m, rects[a][1][i:j], size) for m in P[n]] for n, (a, i, j) in sl.items()}
    if 'wreck' in P: rects['w'] = M.pack(P['wreck'][0].charts, size); dens['w'] = rects['w'][0] * (2048 / size); UV['wreck'] = [M.atlas_uv(m, rects['w'][1], size) for m in P['wreck']]
    print('texels per unit at 2048: ' + ', '.join('%s %.2f' % x for x in dens.items()))
    belt = M.phases(M.belt_maps(T.SIDE, T.TW, T.BELT.pitch))
    if not args.mesh:
        both = [tri3(P['gear'][0]), tri3(K.mirrored(P['gear'][0])), tri3(P['belt'][3]), tri3(K.mirrored(P['belt'][3]))]
        st = {a: [M.number(q.pop('text'), **q) for q in [dict(x) for x in T.STENCILS.get(a, [])]] for a in 'ab'}
        occ = {'a': np.vstack([tri3(P['hull'][0]), tri3(P['turret'][1], piv['turret'])] + both), 'b': np.vstack([tri3(P[n][0], piv[n]) for n in ('turret', 'barrel')] + [tri3(P['hull'][1])])}
        for a, m in atl.items(): tx[a] = M.bake_atlas(m, side, size, skins, occ[a], stencils=st[a], hits=T.HITS, rects=rects[a])
        if 'wreck' in P:
            w = P['wreck'][0]
            tx['w'] = M.bake_atlas(w, side, size, ('burnt',), np.vstack([tri3(w), tri3(P['belt'][3]), tri3(K.mirrored(P['belt'][3]))]), hits=T.HITS, rects=rects['w'])
        vm = {}
        for a in tx:
            first = None
            for sk, m in tx[a].items():
                sh = {k: first[k] for k in (('normal', 'ao') if 'dmg' not in sk else ('ao',))} if first else None
                vm[(a, sk)], t = write_set(out, rr, '%s_%s_%s' % (T.NAME, a, sk), m, sh); first = first or t
        for i, m in enumerate(belt): vm[('belt', i)], _ = write_set(out, rr, '%s_belt_%s' % (T.NAME, 'blur' if i == 8 else 'phase%d' % i), m, alpha=True)
        write_models(T, P, UV, vm, out, mr, skins)
    info = parts_json(T, P, c, tot, piv, dens, skins); print('%s done in %.0f s -> %s' % (T.NAME, time.time() - t0, out))
    pickle.dump(dict(side=side, name=T.NAME, P=P, UV=UV, tex=tx, belt=[{k: v for k, v in b.items()} for b in belt], piv=piv, info=info, size=size),
        open(os.path.join(args.out, side + '.pkl'), 'wb'), protocol=4)
    return info


def write_models(T, P, UV, vm, out, mr, skins):
    n0 = T.NAME; bn = '%s_belt' % n0; S = lambda m, uv, mat: (m.V, m.N, m.F, uv, mat); Bv = lambda m: S(m, m.UV, bn)
    def model(part, sets, remaps, gr, hulls, surf='metal', th=LOD_T):
        nm = '%s_%s' % (n0, part); ms = []; hn = []
        for l, s in enumerate(sets): ms.append('%s_lod%d' % (nm, l)); smd(os.path.join(out, mr, ms[-1] + '.smd'), s)
        for i, h in enumerate(hulls): hn.append('%s_hull%d' % (nm, i)); modelio.write_hull_smd(os.path.join(out, mr, hn[-1] + '.smd'), [np.array(h, float)])
        txt = modelio.vmdl_text(nm, mr, ms, [(k + '.vmat', v) for k, v in remaps.items()], hn, surface=surf, lod_thresholds=th[:len(ms)], archetype='',
            entity='prop_dynamic')
        open(os.path.join(out, mr, nm + '.vmdl'), 'w', newline='\n').write(groups(txt, remaps, gr))
    k0 = skins[0]
    for part, a in (('hull', 'a'), ('turret', 'b'), ('barrel', 'b'), ('roof_mg', 'b')):
        mt = '%s_%s' % (n0, a); model(part, [[S(m, uv, mt)] for m, uv in zip(P[part], UV[part])], {mt: vm[(a, k0)]}, [(s_, {vm[(a, k0)]: vm[(a, s_)]}) for s_ in skins[1:]], T.HULLS.get(part, []))
    gm = '%s_a' % n0; mir = K.mirrored; ph = [('phase%d' % i if i < 8 else 'blur', {vm[('belt', 0)]: vm[('belt', i)]}) for i in range(1, 9)]
    if 'winter' in skins: ph += [(('phase%d_w' % i if i < 8 else 'blur_w'), {vm[('belt', 0)]: vm[('belt', i)], vm[('a', k0)]: vm[('a', 'winter')]}) for i in range(9)]
    for part, f in (('track_l', lambda m: m), ('track_r', mir)):
        model(part, [[S(f(g), uv, gm), Bv(f(b))] for g, uv, b in zip(P['gear'], UV['gear'], P['belt'])], {gm: vm[('a', k0)], bn: vm[('belt', 0)]}, ph,
            T.HULLS.get(part, []))
    if 'wreck' in P:
        mt = '%s_w' % n0
        model('wreck', [[S(m, uv, mt), Bv(b), Bv(mir(b))] for m, uv, b in zip(P['wreck'], UV['wreck'], P['wreck_belt'])], {mt: vm[('w', 'burnt')], bn: vm[('belt', 0)]}, [],
            T.HULLS['hull'] + T.HULLS['track_l'] + T.HULLS['track_r'] + [[tuple(np.array(p) + K.RING) for p in h] for h in T.HULLS['turret']])


def parts_json(T, P, c, tot, piv, dens, skins):
    par = dict(turret='hull', barrel='turret', roof_mg='turret'); r = lambda v: [round(float(x), 2) for x in v]; parts = {}
    tr = {n: [np.vstack([P['gear'][0].V, P['belt'][0].V])] for n in ('track_l',)}
    for n in ('hull', 'turret', 'barrel', 'roof_mg', 'track_l', 'track_r') + (('wreck',) if 'wreck' in P else ()):
        V = tr['track_l'][0] * [1, -1 if n == 'track_r' else 1, 1] if n.startswith('track') else np.vstack([P[n][0].V] + ([P['wreck_belt'][0].V] if n == 'wreck' else [])); p = par.get(n)
        parts[n] = dict(model='models/%s/%s/%s_%s.vmdl' % (PREFIX, T.NAME, T.NAME, n), parent=p, pivot_hull=r(piv[n]),
                        pivot_parent=r(piv[n] - (piv[p] if p else 0)), tris=c[n], bounds=[r(V.min(0)), r(V.max(0))],
                        materials=['a', 'belt'] if n.startswith('track') else ['w', 'belt'] if n == 'wreck' else ['a'] if n == 'hull' else ['b'],
                        skins=['phase%d' % i for i in range(8)] + ['blur'] + (['phase%d_w' % i for i in range(8)] + ['blur_w']) * ('winter' in skins)
                        if n.startswith('track') else ['burnt'] if n == 'wreck' else list(skins), hulls=[[r(q) for q in h] for h in T.HULLS.get(n, [])])
    b = T.BELT
    w = [dict(kind='road', x=x, z=T.WZ, r=T.WR) for x in T.WX] + [dict(kind='roller', x=x, z=z, r=T.RR) for x, z in getattr(T, 'ROLL', [])] + [dict(kind='idler',
        x=T.IDLER[0], z=T.IDLER[1], r=T.IR), dict(kind='sprocket', x=T.SPROCKET[0], z=T.SPROCKET[1], r=T.PR, teeth=T.TEETH)]
    pts = {k: ([r(q) for q in v] if np.ndim(v) == 2 else r(v)) for k, v in T.POINTS.items()}; pts.update(muzzle=r(piv['barrel'] + [K.MUZZLE, 0, 0]), mg=r(T.MG))
    d = dict(name=T.NAME, units='Source units, +x forward, +y left, +z up; points and pivots in the hull frame unless _parent', box=list(K.BOX),
             ring=list(K.RING), trunnion=list(K.TRUNNION), muzzle=K.MUZZLE, elevation=[-8, 18], tris_total=tot, texels_per_unit={k: round(v, 2) for k, v in dens.items()},
             belt=dict(links=b.n, length=round(b.L, 2), pitch=round(b.pitch, 4), width=T.TW, y=T.TY, phase_step=round(b.pitch / 8, 4),
             forward='phase + 1 = belt pitch / 8 further on with the tank driving forward, both sides'), wheels=w, points=pts, parts=parts, lod_at=list(LOD_AT))
    f = os.path.join(K.HERE, 'parts.json'); o = json.load(open(f)) if os.path.exists(f) else {}; o[T.NAME] = d; txt = json.dumps(o, indent=1); import re
    txt = re.sub(r'\[\s+(-?[\d.]+(?:,\s+-?[\d.]+)*)\s+\]', lambda m: '[' + re.sub(r'\s+', ' ', m.group(1)) + ']', txt)
    open(f, 'w', newline='\n').write(txt + '\n'); return d


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('side', nargs='?', choices=('w', 'e'))
    ap.add_argument('--mesh', action='store_true'); ap.add_argument('--quick', action='store_true'); ap.add_argument('--only'); ap.add_argument('--out', default=OUT)
    ap.add_argument('--skins'); ap.add_argument('--no-wreck', action='store_true'); a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if a.only:
        for sd in a.side or 'we':
            T = load(sd); f = T.gear if a.only == 'gear' else T.PARTS[a.only]; ms = K.lods(f); print(T.NAME, a.only, [len(m.F) for m in ms])
            [print('  %-10s %s' % (t, ' / '.join(str(m.tris.get(t, 0)) for m in ms))) for t in ms[0].tris]
        sys.exit()
    for sd in a.side or 'we': build(sd, a)
