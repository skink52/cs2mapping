"""Seat generated props that float or are buried (11 Dec 2026, skink52: "remaining model sweeps"), as one guarded delta patch (chain
stage 8p_float, after 8w_screens). Since 15 Dec 2026 it also lays our stock grass / weed / leaf cards on the final ground (seat_card).

tools/check_float.py's measure (the prop's underside in 5-u columns against the ground, sheets, world meshes and other props' hulls)
on every prop of ours in vis group tw_gen or tw_screens. Each one it calls floating is lowered and each buried one raised, in 1-u steps
(floating: down to its median gap + 6, at most 64 u; buried: up to 80 % of its height) to the first height at which it is neither; one
that has no such height (wire draped over a shell-hole rim, a thin plank on a slope) is removed: it is loose debris. skink52's own
objects (tw_user, no vis group) are never touched. Entities only: an entity build is enough, but the deploy runs a full compile anyway.

usage: python tools/patch_float.py [--in V] [--out V] [--targets T] [--report R] [--stage out/addon] [--no-guard] [--eps 2.0]
Level: "simulated" (patch_guard --strict, check_float on the output); not seen in CS2 (docs/TESTING.md Y17). AI-generated (Claude) for skink52.
"""
import argparse, importlib.util, json, math, os, subprocess, sys, time, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
_spec = importlib.util.spec_from_file_location('tw_check_float', os.path.join(HERE, 'check_float.py'))
CF = importlib.util.module_from_spec(_spec); sys.modules['tw_check_float'] = CF; _spec.loader.exec_module(CF)
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import safepath           # noqa: E402


def seat(ctx, pi, p, eps):
    """(dz, measure) of the first height at which the prop neither floats nor is buried, or (None, first measure)"""
    r0 = CF.measure(ctx, pi, p, p['o'], eps)
    if r0 is None or not r0['state']: return 0.0, r0
    o = p['o']
    if r0['state'] == 'floating':
        steps = [-float(k) for k in range(1, int(min(64.0, max(r0['median'], r0['least'], 0.0) + 6.0)) + 1)]
    else:
        steps = [float(k) for k in range(1, int(max(2.0, 0.8 * r0['height'])) + 1)]
    for dz in steps:
        r = CF.measure(ctx, pi, p, (o[0], o[1], o[2] + dz), eps)
        if r is not None and not r['state']: return dz, r
    return None, r0


GRASS_CARDS = ('weed_cluster_', 'ground_mid_grass', 'ground_tall_grass', 'tall_weeds_', 'ground_leaves_')   # stock foliage cards (patch_terrain)
CARD_TILT = 25.0          # degrees: a card follows the slope up to this
CARD_SINK = 1.0           # u: the card's base sits this far under the lowest ground point of its footprint


def ground_z(ctx, x, y, zref):
    """the top of the world (terrain, sheets, world meshes; not props, water or clips) at x, y, at most 48 u over zref; nan when none"""
    T, S, cell, G = ctx['T'], ctx['S'], ctx['cell'], ctx['G']
    ids = np.array(cell.get((int(math.floor(x / G)), int(math.floor(y / G))), ()), int)
    if not len(ids): return np.nan
    ids = ids[S[ids] < 0]
    zs = CF.tops(T[ids], x, y); zs = zs[np.isfinite(zs) & (zs <= zref + 48.0)]
    return float(zs.max()) if len(zs) else np.nan


def seat_card(ctx, p):
    """15 Dec 2026 (skink52: "some 2d sprites like grass float sometimes, mostly because they're on top of a spike of terrain"): a flat
    or low foliage card laid on the final ground. Its footprint (model bounds x scale) is sampled 5 x 3; the card is tilted to the
    plane through the samples (at most CARD_TILT) and dropped until no part of its base hangs (CARD_SINK under the lowest point). When
    that buries too much of it (bumpy ground: a shell-hole rim), it is turned (45 / 90 / 135 deg) or shrunk (0.8 .. 0.5) to fit, else
    removed, after trying it up to 28 u aside (a card on a shell-hole or pit lip); one standing on a prop (6 u over the world) is left. -> (angles, origin, scale), 'kept' or None"""
    o = np.array(p['o'], float); s0 = float(p['s'][0]); yaw0 = float(p['a'][1])
    gc = ground_z(ctx, o[0], o[1], o[2])
    if not np.isfinite(gc) or gc < o[2] - 6.0: return 'kept'                 # on a prop (sandbags, a bank of props) or over a hole: not ours to move
    lo, hi = np.array(p['mlo'], float), np.array(p['mhi'], float)
    height = max((hi[2] - lo[2]) * s0, 1.0)
    allow = height * 0.5 + 2.0 if height < 12 else min(14.0, height * 0.3)
    best = None
    shifts = [(0.0, 0.0)] + [(r * math.cos(a), r * math.sin(a)) for r in (16.0, 28.0) for a in np.radians(np.arange(0, 360, 45))]
    for k_s in (1.0, 0.8, 0.65, 0.5):
        for sh in shifts:
            if best is not None and best[1] <= allow: break
            for dyaw in (0.0, 45.0, 90.0, 135.0):
                s = s0 * k_s; yaw = yaw0 + dyaw
                o = np.array([p['o'][0] + sh[0], p['o'][1] + sh[1], p['o'][2]])
                lx, ly = np.meshgrid(np.linspace(lo[0], hi[0], 5) * s, np.linspace(lo[1], hi[1], 3) * s, indexing='ij')
                lx, ly = lx.ravel(), ly.ravel()
                cy, sy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                wx, wy = o[0] + lx * cy - ly * sy, o[1] + lx * sy + ly * cy
                g = np.array([ground_z(ctx, x, y, o[2]) for x, y in zip(wx, wy)])
                if np.isnan(g).any(): continue
                A = np.stack([np.ones_like(lx), lx, ly], 1)
                coef = np.linalg.lstsq(A, g, rcond=None)[0]
                lim = math.tan(math.radians(CARD_TILT))
                b, c = float(np.clip(coef[1], -lim, lim)), float(np.clip(coef[2], -lim, lim))
                pitch = -math.degrees(math.atan(b)); roll = math.degrees(math.atan(c))
                R = CF.CP.rot_matrix((pitch, yaw, roll))
                base = np.stack([lx / s, ly / s, np.full(len(lx), lo[2])], 1) * s @ R.T      # the base's corners, relative to the origin
                z0 = float(np.min(g - base[:, 2])) - CARD_SINK
                buried = float(np.max(g - base[:, 2]) - z0)
                score = buried / allow + (0.15 if dyaw else 0.0) + (1.0 - k_s) + 0.01 * math.hypot(*sh)
                if best is None or score < best[0]: best = (score, buried, (pitch, yaw, roll), (o[0], o[1], z0), s)
                if buried <= allow and dyaw == 0.0: break
        if best is not None and best[1] <= allow: break
    if best is None or best[1] > allow: return None
    return best[2], best[3], best[4]


def main(argv=None):
    ap = argparse.ArgumentParser(description='seat floating / buried generated props')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8w_screens.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'float', 'mg_trenchwarfare_float.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    ap.add_argument('--stage', default=os.path.join(OUT, 'addon')); ap.add_argument('--eps', type=float, default=2.0)
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_float: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    ctx = CF.load(a.inp, a.stage)
    moved, removed, user = [], [], []
    removed_ids = set()
    ids = set(m.entities())
    for pi, p in CF.candidates(ctx):
        if (p.get('vg') or '') not in CF.GENERATED:
            r = CF.measure(ctx, pi, p, p['o'], a.eps)
            if r and r['state']: user.append(dict(model=p['model'], at=[round(v, 1) for v in p['o']], state=r['state'], vg=p.get('vg') or ''))
            continue
        dz, r = seat(ctx, pi, p, a.eps)
        if dz == 0.0: continue
        e = ctx['sc']['ents'][p['i']]['i']                     # p['i'] indexes the scene's entity list; its 'i' is the map's entity
        if e not in ids: sys.exit('patch_float: TARGET MISMATCH, nothing written: entity %s of the scene is not in the map' % e)
        if (m.P(e, 'model', '') or '') != p['model']: sys.exit('patch_float: TARGET MISMATCH, nothing written: entity %s is not %s' % (e, p['model']))
        nid = str(m.g(e, b'nodeID'))
        rec = dict(model=p['model'].rsplit('/', 1)[-1][:-5], at=[round(v, 1) for v in p['o']], vg=p['vg'], where=CF.where_of(p['o']))
        if dz is None:
            m.remove_node(e); removed_ids.add(e)
            T['remove'][nid] = dict(i=e, why='%s %s: no height seats it (least gap %s, buried %s): loose debris removed' % (r['state'], rec['model'], r['least'], r['buried']))
            removed.append(dict(rec, state=r['state'], least=r['least'], median=r['median'], buried=r['buried']))
        else:
            o = list(m.origin(e))
            o[2] = float(o[2]) + dz
            for at in m.E[e]['attrs']:
                if at[0] == b'origin': at[2] = [float(o[0]), float(o[1]), o[2]]
            T['modify'][nid] = dict(i=e, fields=['origin'], why='seated: %+.0f u (%s)' % (dz, 'was floating' if dz < 0 else 'was buried'))
            moved.append(dict(rec, dz=dz))
    # 15 Dec 2026: grass cards (stock foliage) seated and tilted on the final ground
    cards = dict(seated=0, tilted=0, turned=0, shrunk=0, removed=0, kept=0)
    for pi, p in enumerate(ctx['sc']['props']):
        mdl = p['model']
        if (p.get('vg') or '') != 'tw_gen' or not any(k in mdl for k in GRASS_CARDS) or p.get('cls') != 'prop_static': continue
        e = ctx['sc']['ents'][p['i']]['i']
        if e not in ids or e in removed_ids: continue
        if (m.P(e, 'model', '') or '') != mdl: sys.exit('patch_float: TARGET MISMATCH, nothing written: entity %s is not %s' % (e, mdl))
        nid = str(m.g(e, b'nodeID'))
        r = seat_card(ctx, p)
        if r == 'kept': cards['kept'] += 1; continue
        rec = dict(model=mdl.rsplit('/', 1)[-1][:-5], at=[round(v, 1) for v in p['o']])
        if r is None:
            m.remove_node(e); removed_ids.add(e); cards['removed'] += 1
            T['remove'][nid] = dict(i=e, why='grass card %s: no lie on this ground (bumpier than the card): removed' % rec['model'])
            removed.append(dict(rec, state='card', least=0, median=0, buried=0))
            continue
        ang, org, sc_ = r
        fields = []
        old_o = list(m.origin(e)); old_a = list(m.g(e, b'angles', [0, 0, 0])); old_s = list(m.g(e, b'scales', [1, 1, 1]))
        if max(abs(float(old_o[k]) - org[k]) for k in range(3)) > 0.05: fields.append('origin')
        if max(abs(float(old_a[k]) - ang[k]) for k in range(3)) > 0.05: fields.append('angles')
        if abs(float(old_s[0]) - sc_) > 1e-4: fields.append('scales')
        if not fields: cards['kept'] += 1; continue
        for at in m.E[e]['attrs']:
            if at[0] == b'origin' and 'origin' in fields: at[2] = [float(org[0]), float(org[1]), float(org[2])]
            if at[0] == b'angles' and 'angles' in fields: at[2] = [float(ang[0]), float(ang[1]), float(ang[2])]
            if at[0] == b'scales' and 'scales' in fields: at[2] = [float(sc_)] * 3
        T['modify'][nid] = dict(i=e, fields=fields, why='grass card laid on the ground: %+.1f u, tilt %.0f / %.0f deg%s%s' % (
            org[2] - float(old_o[2]), ang[0], ang[2], ', turned' if abs(ang[1] - float(old_a[1])) > 0.05 else '', ', shrunk' if 'scales' in fields else ''))
        cards['seated'] += 1
        cards['tilted'] += int(abs(ang[0]) > 1 or abs(ang[2]) > 1); cards['turned'] += int(abs(ang[1] - float(old_a[1])) > 0.05); cards['shrunk'] += int('scales' in fields)
    print('  grass cards: %s' % ', '.join('%s %d' % kv for kv in cards.items()))
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    if removed:
        counts = {}
        for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
        for attrs in m.doc.prefix:
            pre = {x[0]: x for x in attrs}
            if b'map_subasset_reference_names' in pre:
                names = sorted(counts)
                pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
                pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
                pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
                T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    json.dump(dict(tool='tools/patch_float.py', moved=moved, removed=removed, grass_cards=cards, users_own_listed_only=user), open(rp, 'w'), indent=1)
    print('  moved: %s' % ', '.join('%s %+.0f' % (x['model'], x['dz']) for x in moved))
    print('  removed: %s' % ', '.join('%s %s' % (x['model'], x['at']) for x in removed))
    if user: print("  skink52's own, not touched: %d (%s)" % (len(user), ', '.join(sorted({x['model'].rsplit('/', 1)[-1][:-5] for x in user}))))
    print('patched map: %s (%d bytes); %d seated, %d removed; %.1f s' % (outp, n, len(moved), len(removed), time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_float: GUARD FAILED')


if __name__ == '__main__':
    main()
