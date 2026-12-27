"""Builds the two motorbikes: geometry at 3 LODs, one 2048 atlas a bike (default and burnt skin), smd + vmat + vmdl, parts.json.
  python build.py [w|e ...] [--mesh] [--size 2048] [--out DIR]       --mesh: geometry and budget only (5 s, grey pictures)
Pickles for shots.py and check.py go to <out>/../pk. Nothing is compiled here. AI-generated (Claude) for skink52. All computed: no downloaded model or picture."""
import argparse, importlib, importlib.util, json, os, pickle, sys, time
for k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS'): os.environ.setdefault(k, '2')
sys.dont_write_bytecode = True
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import bikekit as B, bikemat as BM
import tankmat as M, modelio
_s = importlib.util.spec_from_file_location('tankbuild', B.TANKS + '/build.py'); TB = importlib.util.module_from_spec(_s); _s.loader.exec_module(TB)
OUT = 'D:/work/warfare3/models/bikes/out/addon'; MD, MT = 'models/coldfront/bikes', 'materials/coldfront/bikes'; PARTS = ('body', 'fork', 'wheel', 'stand')
LOD_T = [0.0, 20.0 / 16, 52.0 / 16]          # modelio multiplies by 16: LOD1 from about 450 u, LOD2 from about 1,200 u (scaled from the tanks' estimate, not measured in CS2)
BUDGET = (15000, 5000, 1250)


def geometry(T):
    P = {}
    for n in PARTS:
        P[n] = []
        for l in range(3): k = B.BikeKit(l); getattr(T, n)(k); P[n].append(k.mesh())
        a = [c['mat'] for c in P[n][0].charts]
        for m in P[n][1:]: assert [c['mat'] for c in m.charts] == a, '%s: a LOD lists other charts (%d, %d)' % (n, len(m.charts), len(a))
    return P


def pivots(T): g = T.g; return dict(body=B.V3(0, 0, 0), fork=g.pivot, wheel=B.V3(0, 0, 0), stand=B.V3(0, 0, 0))
def moved(m, t): q = m.copy(); q.ID, q.RW = m.ID, m.RW; q.V = q.V + t; return q
def total(P, l): return sum(len(P[n][l].F) * (2 if n == 'wheel' else 1) for n in PARTS if n != 'stand')


def bake(T, P, size):
    g = T.g; L = [P['body'][0], P['fork'][0], moved(P['wheel'][0], g.front), P['stand'][0]]; J = M.join(L); nf = np.cumsum([0] + [len(m.F) for m in L]); fid = np.arange(len(J.F)); wh = (fid >= nf[2]) & (fid < nf[3])
    w0 = P['wheel'][0]; occ = np.vstack([m.V[m.F] for m in L[:3]] + [moved(w0, g.rear).V[w0.F]]); d, rects = M.pack_tight(J.charts, size)
    st = [M.number(t, o, u, v, color=(0.80, 0.80, 0.74), t=0.4) for t, o, u, v in T.STENCILS]
    tx = M.bake_atlas(J, T.SIDE, size, skins=('camo', 'burnt'), ao_tris=occ, ground=0.0, stencils=st, rects=(d, rects), alone=[(wh, L[2].V[L[2].F], None)], share=True); UV = {}; n = 0
    for name in PARTS: c = len(P[name][0].charts); UV[name] = [M.atlas_uv(m, rects[n:n + c], size) for m in P[name]]; n += c
    return tx, UV, d


def trim(P, UV=None, dirs=140, size=1000, least=(3, 5, 8)):
    """takes away the triangles nobody can see: each part is looked at alone (the fork turns, the wheels roll) from `dirs` directions all round. After the bake, so that copies still match"""
    import tankgl as G
    for n in PARTS:
        for l, m in enumerate(P[n]):
            see = G.backfaces([dict(V=m.V, F=m.F[:, ::-1])], dirs, size, None)[0][0]; tag = np.array([m.idtag.get(i, '') for i in m.ID]); on = see >= least[l] * (np.ptp(m.V, 0).max() / 40.0) ** -2 * 4
            for x in ('F', 'FC', 'FP', 'ID', 'RW'): setattr(m, x, getattr(m, x)[on])
            m.tris = {t: int((tag[on] == t).sum()) for t in m.tris}; u, iv = np.unique(m.F, return_inverse=True); m.F = iv.reshape(-1, 3)
            for x in 'VNT': setattr(m, x, getattr(m, x)[u])
            if UV: UV[n][l] = UV[n][l][u]
    G.free()


def write(T, P, UV, tx, out):
    n0 = T.NAME; mt = os.path.join(out, MT); md = os.path.join(out, MD); os.makedirs(mt, exist_ok=True); os.makedirs(md, exist_ok=True); a, b = tx['camo'], tx['burnt']; bn = M.shrink(b, 2)
    for f in os.listdir(mt) + os.listdir(md):
        p = os.path.join(mt if f in os.listdir(mt) else md, f)
        if f.startswith(n0): os.remove(p)
    sets = {n0: dict(color=a['color'], normal=M.shrink(dict(density=1, normal=a['normal']), 2)['normal'], rough=M.shrink(dict(density=1, x=a['rough']), 2)['x'], metal=M.shrink(dict(density=1, x=a['metal']), 2)['x'], ao=M.shrink(dict(density=1, x=a['ao']), 2)['x']), n0 + '_burnt': dict(color=bn['color'], rough=bn['rough'], metal=bn['metal'])}
    share = {k: '%s/%s_%s.png' % (MT, n0, k) for k in ('normal', 'ao')}; mb = 0
    for name, q in sets.items():
        t = {} if name == n0 else dict(share)
        for k, v in q.items(): v = v[..., 0] if v.ndim == 3 and v.shape[2] == 1 else v; TB.save(os.path.join(mt, '%s_%s.png' % (name, k)), v); t[k] = '%s/%s_%s.png' % (MT, name, k); mb += v.shape[0] * v.shape[1] * 4 / 3 * (1 if k in ('color', 'normal') else 0.5) / 1e6
        modelio.write_vmat(out, '%s/%s.vmat' % (MT, name), t, comment='%s (motorbike of mg_coldfront, all computed, AI-generated)' % name)
    vm, vb = '%s/%s.vmat' % (MT, n0), '%s/%s_burnt.vmat' % (MT, n0); piv = pivots(T); tx['ship'] = {k: dict({q: (v[..., 0] if v.ndim == 3 and v.shape[2] == 1 else v) for q, v in dict(sets[n0], **sets[m]).items()}, density=1) for k, m in (('camo', n0), ('burnt', n0 + '_burnt'))}
    for part in PARTS:
        nm = '%s_%s' % (n0, part); ms = []; hn = []
        for l, (m, uv) in enumerate(zip(P[part], UV[part])): ms.append('%s_lod%d' % (nm, l)); TB.smd(os.path.join(md, ms[-1] + '.smd'), [(m.V - piv[part], m.N, m.F, uv, n0)])
        if part in T.HULLS: hn = [nm + '_hull']; modelio.write_hull_smd(os.path.join(md, hn[0] + '.smd'), [np.array(T.HULLS[part], float) - piv[part]])
        txt = modelio.vmdl_text(nm, MD, ms, [(n0 + '.vmat', vm)], hn, surface='metal', lod_thresholds=LOD_T, archetype='', entity='prop_dynamic')
        open(os.path.join(md, nm + '.vmdl'), 'w', newline='\n').write(TB.groups(txt, vm, [('burnt', {vm: vb})]))
    return mb


def parts_json(T, P, extra):
    g = T.g; r = lambda v, n=2: [round(float(x), n) for x in v]; w0 = P['wheel'][0]; A = np.vstack([P['body'][0].V, P['fork'][0].V, w0.V + g.front, w0.V + g.rear]); m = lambda p, s: r(p * B.V3(1, s, 1)); Q = T.POINTS; h = np.array(T.HULLS['body'])
    d = dict(wheelbase=2 * g.hub, wheel_radius=g.r, hub_front=r(g.front), hub_rear=r(g.rear), steer_pivot=r(g.pivot), steer_axis=dict(rake_deg=g.rake, dir=r(g.dir, 5)), pose_shift=[g.dx, 0, 0], seat_driver=r(g.seat1), seat_passenger=r(g.seat2),
             grip_l=m(g.grip, 1), grip_r=m(g.grip, -1), foot_driver_l=m(g.peg1, 1), foot_driver_r=m(g.peg1, -1), foot_passenger_l=m(g.peg2, 1), foot_passenger_r=m(g.peg2, -1),
             exhaust=dict(tip=r(Q['exhaust']['tip']), direction=r(Q['exhaust']['direction'], 4)), smoke=r(Q['smoke']), headlamp=r(Q['headlamp']), stand_lean=T.LEAN, skins=dict(default=0, burnt=1), bounds=[r(A.min(0)), r(A.max(0))],
             hull_half_width=round(float(np.abs(h[:, 1]).max()), 1), bar_half_width=round(float(np.abs(P['fork'][0].V[:, 1]).max()), 1), models={n: '%s/%s_%s.vmdl' % (MD, T.NAME, n) for n in PARTS}, triangles=dict({n: [len(q.F) for q in P[n]] for n in PARTS}, bike=[total(P, l) for l in range(3)]), **extra)
    p = HERE + '/parts.json'; j = json.load(open(p, encoding='utf8')); j['models'][T.NAME] = d
    j['_note'] = ('body space: origin on the ground under the middle between the wheels, +x forward, +y left, +z up, units = inches. The fork model has its origin at steer_pivot and its axes parallel to the body when the bar is straight: turn it about steer_axis.dir '
                  '(positive = to the left). One wheel model for both wheels, origin at the hub, turns about y (rolling forward: +x goes down). stand: the folded-out side stand in body space, shown only when parked, leaning stand_lean degrees to the left about the ground line. '
                  'pose_shift: add to the riding poses (their own frame has seat 1 at -7, 0, 31.5) so that they sit on this bike. seat = top of the saddle, foot = middle of the peg, grip = middle of the grip.')
    open(p, 'w', encoding='utf8', newline='\n').write(json.dumps(j, indent=1) + '\n')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('side', nargs='*', default=['w', 'e']); ap.add_argument('--mesh', action='store_true'); ap.add_argument('--size', type=int, default=2048); ap.add_argument('--out', default=OUT); a = ap.parse_args(); BM.install(); pk = os.path.join(os.path.dirname(a.out), 'pk'); os.makedirs(pk, exist_ok=True)
    for s in a.side or ['w', 'e']:
        t0 = time.time(); T = importlib.import_module('bike_' + s); P = geometry(T); print('%s: %s triangles (budget %s), %.0f s' % (T.NAME, [total(P, l) for l in range(3)], BUDGET, time.time() - t0), flush=True)
        tx = UV = None
        if not a.mesh: tx, UV, d = bake(T, P, a.size)
        trim(P, UV); print('  without what nobody can see: %s' % [total(P, l) for l in range(3)], flush=True)
        for n in PARTS: print('  %-6s %s  %s' % (n, [len(m.F) for m in P[n]], ', '.join('%s %d/%d/%d' % (t, c, *[P[n][l].tris.get(t, 0) for l in (1, 2)]) for t, c in sorted(P[n][0].tris.items(), key=lambda x: -x[1]))), flush=True)
        q = dict(side=s, P=P, UV=None, tex=None, piv=pivots(T))
        if not a.mesh:
            mb = write(T, P, UV, tx, a.out); q.update(UV=UV, tex=tx['ship']); print('  %.1f texels a unit, %.1f MB of textures once compiled (estimate); %.0f s' % (d, mb, time.time() - t0), flush=True); parts_json(T, P, dict(texture_mb=round(mb, 1), texels_per_unit=round(d, 1)))
        else: parts_json(T, P, {})
        pickle.dump(q, open(os.path.join(pk, s + '.pkl'), 'wb'))


if __name__ == '__main__': main()
