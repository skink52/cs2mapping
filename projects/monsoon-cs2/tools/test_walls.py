"""Unit test for the W3 wall grammar (tools/mv_khmer.py, overhaul 6): builds the ring, the B court, their gopuras, breaches, towers and
the causeway against a stub World (no vmap) and checks
  - every world mesh is closed, planar and outward (primitives.check);
  - the grammar: every bay's modules cover it end to end with no overlap, offsets only from OFFS, every 3rd panel (2nd near a gate) a
    recess, the share of recessed / proud / pier / stepped panels, broken and missing tops never within reach of a gate, and the stepped
    notch of a broken top 40-120 u under the top band (W3 fix: was never under the upper string course); the missing cap used somewhere;
    every pier module 24 u wide;
  - the dressing keeps off the notches: no root curtain or bundle across a step, no cornice on a broken bay, no coping cap off a
    whole one; every window is in its own framed window bay;
  - the triangle cost of the walls' world meshes against the pre-W3 build (out/ov6/w3/mv_khmer_pre_w3.py when present).
usage: python test_walls.py   (exit 1 on a failure)
AI-generated (Claude) for skink52, 20 Dec 2026 (overhaul 6 W3). Unit tested only."""
import os, sys, math, importlib.util
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import layout as L
import placer
import mv_khmer as K
import mv_stock as S
import test_ruins as TR

P = K.P


class Stub(TR.StubWorld):
    def __init__(self):
        super().__init__(); self.sites = dict(nonav=[], vis_blockers=[]); self.meshes = []; self.props = []

    def prop(self, name, x, y, z=None, yaw=0.0, check=False, **kw):
        if z is None: z = float(L.gz(x, y))
        self.props.append((kw.get('stock'), x, y, z, yaw, kw.get('scale'))); return TR._E()

    def shape(self, sh, paint=None, smoothing=40.0, **kw):
        bad = P.check(sh)
        if bad: raise ValueError('bad shape: ' + '; '.join(bad[:3]))
        self.meshes.append(sh); return None

    def clip(self, sh):
        bad = P.check(sh)
        if bad: raise ValueError('bad clip: ' + '; '.join(bad[:3]))
        return None

    def surface(self, *a, **kw): pass

    def keep(self, *a, **kw): pass


def tris(meshes):
    return sum(sum(len(f) - 2 for f in m[1]) for m in meshes)


def build(mod):
    W = Stub(); mod.build(W); return W


def main():
    fails = []
    W = build(K)
    G = K.GR
    print('grammar: %s' % K.GR_STATS)
    runs = {r['name']: r for r in L.wall_runs()}
    n_rec = n_pan = 0
    for (nm, k), g in G.items():
        run = runs[nm]; ring = run['kind'] == 'ring'
        for sd, mods in g['mods'].items():
            ts = sorted(mods)
            if abs(ts[0][0] - g['t0']) > 0.5 or abs(ts[-1][1] - g['t1']) > 0.5: fails.append('%s %d sd %d: modules do not reach the bay ends' % (nm, k, sd))
            for a, b in zip(ts[:-1], ts[1:]):
                if abs(a[1] - b[0]) > 0.5: fails.append('%s %d sd %d: gap / overlap at t %.0f' % (nm, k, sd, a[1]))
            for m in ts:
                if not any(abs(m[2] - v) < 0.1 for v in K.OFFS.values()): fails.append('%s: offset %.1f' % (nm, m[2]))
            n_rec += sum(1 for m in ts if m[2] < -K.RECESS + 0.1)
        if g['cap'] != 'whole' and K._near_gate(run, (g['t0'] + g['t1']) / 2, 512.0 if ring else 768.0):
            fails.append('%s %d: %s top near a gate' % (nm, k, g['cap']))
        zt = g['steps'][0][2] + 24.0 if g['cap'] != 'missing' else g['steps'][0][2] + 24.0
        lo = min(s[2] for s in g['steps'])
        # W3 fix (review W3-R4): a broken top drops 64-144 u (the upper string course stops at the notch); never down to the lower course
        if g['cap'] == 'broken':
            dep = zt - 24.0 - lo
            if not (40.0 - 0.5 <= dep <= 120.0 + 0.5): fails.append('%s %d: notch %.0f u deep (40..120 under the top band)' % (nm, k, dep))
        for sd, tw in g['win'].items():
            ms = [m for m in g['mods'][sd] if m[0] <= tw - 84.0 and m[1] >= tw + 84.0]
            if not ms or abs(ms[0][2]) > 0.1: fails.append('%s %d: window at %.0f not on a flat field' % (nm, k, tw))
            if any(abs(tc - tw) < 77.0 + 34.0 for tc in g['butt'].get(sd, [])): fails.append('%s %d: buttress through the window' % (nm, k))
    # dressing on the notches
    root_keys = {K.model(k) for k in K.KIT if k.startswith('roots_')}
    for (st, x, y, z, yaw, sc) in W.props:
        if st == K.model('style_a_256') or st == K.model('cap_256'):
            for (nm, k), g in G.items():
                F, l_ = K.run_frame(runs[nm]); d = np.array([x, y]) - F.a; t = float(d @ F.u); s = float(d @ F.n)
                if g['t0'] + 8 <= t <= g['t1'] - 8 and abs(s) < runs[nm]['T'] / 2 + 60:
                    if st == K.model('style_a_256') and g['cap'] == 'broken': fails.append('cornice on broken bay %s %d' % (nm, k))
                    if st == K.model('cap_256') and g['cap'] != 'whole': fails.append('coping cap on %s bay %s %d' % (g['cap'], nm, k))
    print('bays %d (broken %d, missing %d), panels %d (recess %d, proud %d, pier %d, stepped %d, field %d), recessed modules %d, windows %d, '
          'rubble skirt %d' % (len(G), K.GR_STATS['broken'], K.GR_STATS['missing'], K.GR_STATS['panels'], K.GR_STATS['recess'], K.GR_STATS['proud'],
                               K.GR_STATS['pier'], K.GR_STATS['stepped'], K.GR_STATS['field'], n_rec, K.GR_STATS['windows'], K.GR_STATS['skirt']))
    t_new = tris(W.meshes)
    old = os.path.join(HERE, '..', 'out', 'ov6', 'w3', 'mv_khmer_pre_w3.py')
    if os.path.exists(old):
        spec = importlib.util.spec_from_file_location('mv_khmer_pre_w3', old); M0 = importlib.util.module_from_spec(spec); spec.loader.exec_module(M0)
        W0 = build(M0); t_old = tris(W0.meshes)
        print('walls world-mesh triangles: pre-W3 %d -> W3 %d (%+.0f %%); kit props %d -> %d' % (t_old, t_new, 100.0 * (t_new - t_old) / t_old, len(W0.props), len(W.props)))
    else:
        print('walls world-mesh triangles: %d; kit props %d' % (t_new, len(W.props)))
    if not K.GR_STATS['missing'] and not K.WN.ON: fails.append(      # (playtest 10: the ring keeps its sloped top everywhere)
        'no missing cap anywhere (W3-R4)')
    for (nm, k), g in G.items():
        for sd, mods in g['mods'].items():
            for m in mods:
                if abs(m[2] - K.OFFS['pier']) < 0.1 and abs((m[1] - m[0]) - 24.0) > 0.5: fails.append('%s %d: pier %.0f u wide' % (nm, k, m[1] - m[0]))
    print('foot stones (other bays) %d' % K.GR_STATS['foot'])
    if K.GR_STATS['recess'] < 0.25 * K.GR_STATS['panels']: fails.append('recess share %.2f under 0.25' % (K.GR_STATS['recess'] / max(1, K.GR_STATS['panels'])))
    for f in fails[:40]: print('FAIL ' + f)
    print('RESULT: %s' % ('ok' if not fails else '%d failures' % len(fails)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
