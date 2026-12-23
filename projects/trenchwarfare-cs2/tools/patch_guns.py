"""The mortars of October 1917 and their ammunition (23 Dec 2026), as one guarded delta patch (chain stage 5g_guns, after 5p_period and before 6_sounds / 7_nav).
usage: python tools/patch_guns.py --in V --out V [--targets T] [--report R]
Stops when a staged gun model is an older step's (no fourth LOD): copy out/step31/addon over out/addon. BOMBS = 0: no single rounds.
  mortar_ct_K         the French 58 mm No. 2 -> the British 6-inch Newton (models/tw/mortar_british/mortar_british_dyn): same entity, name, origin and yaw. mortar_t_K keeps its path, its content is new
  ammo_box_mortar x4  -> ammo_newton (British pits) / ammo_minenwerfer (German pits): one each, same place and turn, inside the old model's outline
  bomb_newton / bomb_minenwerfer   up to three single rounds a pit laid beside the ammunition, not solid, clear of the crew's walks (seat to seat, seats to tube, 22 u each side) and of the duckboards
  duckboard           a board that the new tube's bed or the pile stands in is pushed out of it (2-4 u, turn kept)
  wreck_fieldgun x2   keeps its path, its content is new: set down on its two wheels and the trail's end, up to 120 u from where it hung over a crater wall (one wheel 30 u in the air), turned 30 degrees at most
  tw_launch_fx / snd_<tg>_K        to the muzzle. They stood over the middle of the pit, 50 / 30 u up: 23-29 u behind the barrel's mouth. The muzzle is read from the staged model (the vertices weighted to the barrel)
Only generated props (look_lib.Owner); a prop that skink52 moved, changed or took away in Hammer (user_edits.json) is left as it is and listed. AI-generated (Claude) for skink52."""
import json, math, os, random, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L      # noqa: E402
TW = lambda n: 'models/tw/%s/%s.vmdl' % (n.split('/')[0] if '/' in n else n, n.split('/')[-1])
OLD_TUBE = 'models/tw/ext/mortar_58mm/mortar_58mm_dyn.vmdl'; OLD_AMMO = TW('ammo_box_mortar'); WRECK = TW('wreck_fieldgun')
SIDE = {'ct': dict(tube=TW('mortar_british/mortar_british_dyn'), ammo=TW('ammo_newton'), bomb=TW('bomb_newton'), el=62.0, piv=(4.0, 0.0, 9.45), mouth=(29.4, 0.0, 57.3)),
        't': dict(tube=TW('minenwerfer/minenwerfer_dyn'), ammo=TW('ammo_minenwerfer'), bomb=TW('bomb_minenwerfer'), el=50.0, piv=(0.0, 0.0, 29.4), mouth=(22.9, 0.0, 56.7))}
BOMBS, LANE, AHEAD = 3, 22.0, 4.0      # rounds a pit (23 Dec 2026, skink52: "loose rounds are ok"; the Minenwerfer stays at 1.8 times life size; no higher bags at the pits); half width of a walk (make_map's own reserve); the puff this far in front of the mouth, along the bore


def muzzle(sd):
    """the mouth's middle in Hammer's model space: the barrel bone's vertices at the far end of the bore. Stops when it is not where the crew's gun should have it"""
    d = sd['tube'].rsplit('/', 1)[0]; p = L.find('%s/%s_lod0.smd' % (d, sd['tube'].rsplit('/', 1)[1][:-5]))
    if not p: sys.exit('patch_guns: %s has no staged dynamic mesh (tools/build_all_props.py, tools/dyn_models.py): nothing written' % sd['tube'])
    V = []
    for l in open(p, encoding='utf-8'):
        q = l.split()
        if len(q) >= 12 and q[-2] == '2': V.append((-float(q[2]), float(q[1]), float(q[3])))
    V = np.array(V); a = math.radians(sd['el']); D = np.array([math.cos(a), 0, math.sin(a)]); t = (V - sd['piv']) @ D; m = np.array(sd['piv']) + D * t.max()
    if len(V) < 100 or np.linalg.norm(m - sd['mouth']) > 1.5: sys.exit('patch_guns: the muzzle of %s is at %s, wanted %s: nothing written' % (sd['tube'], m.round(1), sd['mouth']))
    return m, D


def low_outline(model, p, top):
    """the drawn outline, seen from above, of what lies lower than top over the prop's origin, cut at that height"""
    from scipy.spatial import ConvexHull
    T = L.placed(dict(p, model=model)); z = p['o'][2] + top; A, B = T.reshape(-1, 3), np.roll(T, -1, 1).reshape(-1, 3); k = (A[:, 2] - z) * (B[:, 2] - z) < 0; A2, B2 = A[k], B[k]
    P = np.concatenate([A[A[:, 2] <= z][:, :2], (A2 + (B2 - A2) * ((z - A2[:, 2]) / (B2[:, 2] - A2[:, 2]))[:, None])[:, :2]]); return P[ConvexHull(P).vertices]


def push_out(A, B):
    """(how deep outline B stands in outline A, the direction that frees it soonest); < 0: free"""
    best = (1e9, None)
    for P in (A, B):
        e = np.roll(P, -1, 0) - P; n = np.stack([e[:, 1], -e[:, 0]], 1); n = n / np.linalg.norm(n, axis=1)[:, None]
        for v in np.concatenate([n, -n]): best = min(best, (float((A @ v).max() - (B @ v).min()), tuple(v)))
    return best


def fresh():
    """out/addon must hold the models this stage was made for: tools/build_step28.py used to copy the first version's .vmdl files back over them (two LODs, other hulls)"""
    old = [x for x in sorted({v[k] for v in SIDE.values() for k in ('tube', 'ammo', 'bomb')} | {WRECK} | {v['tube'].replace('_dyn.vmdl', '.vmdl') for v in SIDE.values()}) if not (lambda f: f and '_lod3.smd' in open(f, encoding='utf-8', errors='ignore').read())(L.find(x))]
    if old: sys.exit('patch_guns: not the models of deploy list 31: %s. Copy out/step31/addon over out/addon first: nothing written' % ', '.join(old))


def his_edits():
    """[(model file, position)] of every prop user_edits.json changes or removes: what stage 9_user must still find as it was"""
    b = lambda x: (x or '').replace('\\', '/').split('/')[-1]
    return [(b(e['match'].get('model')), e['match']['at']) for c in (json.load(open(L.EDITS, encoding='utf-8'))['captures'] if os.path.isfile(L.EDITS) else []) for e in c['edits'] if e['op'] in ('edit', 'remove') and e['match'].get('at')]


def seg_gap(P, a, b):
    """least distance of the points P (n,2) from the segment a-b"""
    a, b = np.array(a, float), np.array(b, float); d = b - a; t = np.clip(((P - a) @ d) / max(d @ d, 1e-9), 0, 1); return float(np.linalg.norm(P - a - t[:, None] * d, axis=1).min())


def seat_gun(G, p, V, low, room):
    """the best place near p for the field gun: the plane through the ground under both wheels and the trail's end; nothing solid closer than a player's width, the frame not under the mud"""
    foot = [(np.array(q[:2]), q[2]) for q in low]; best = None; yaw0 = p['a'][1]
    for dy in (0, 10, -10, 20, -20, 30, -30):
        for dx, dz in ((i, j) for i in range(-120, 121, 24) for j in range(-120, 121, 24)):
            y = math.radians(yaw0 + dy); c, s = math.cos(y), math.sin(y); at = lambda u: (p['o'][0] + dx + c * u[0] - s * u[1], p['o'][1] + dz + s * u[0] + c * u[1])
            g = [np.mean([G['z'](*at(f + d)) for d in ((0, 0), (7, 0), (-7, 0))]) - z for f, z in foot]; k = np.linalg.solve([[f[0], f[1], 1] for f, _ in foot], g); pitch, roll = -math.degrees(math.atan(k[0])), math.degrees(math.atan(k[1]))
            if abs(pitch) > 14 or abs(roll) > 12: continue
            q = dict(p, a=[pitch, (yaw0 + dy) % 360, roll], o=[p['o'][0] + dx, p['o'][1] + dz, k[2] - 1.5]); W = V @ L.rot(q['a']).T + q['o']; d = np.array([G['z'](v[0], v[1]) for v in W]) - W[:, 2]
            under = float((d > 6).mean()); cost = math.hypot(dx, dz) + abs(dy) + 600 * under + 2 * max(abs(pitch) - 6, 0) + 2 * max(abs(roll) - 6, 0)
            if best is not None and cost >= best[0]: continue
            H = [L.hull_gap(q, r) for r in room.hits(q, 40.0, 0.0) if r['solid'] not in ('0', '')]
            if H and min(H) < 34: continue
            best = (cost, q, under, [round(float(np.min(W[I, 2] - [G['z'](v[0], v[1]) for v in W[I]])), 1) for I in ((V[:, 1] > 20) & (abs(V[:, 0]) < 40), (V[:, 1] < -20) & (abs(V[:, 0]) < 40), V[:, 0] < -95)])
    return best


def main():
    a = L.args(__doc__); fresh(); K = L.Patch(a, 'patch_guns', PS.V, PS.dmx, PS.safepath); m = K.m; own = L.Owner(); G = L.ground(m); P = L.prop_rows(m); H = his_edits(); left, rep, n = [], {}, dict(tubes=0, ammo=0, bombs=0, launch=0, guns=0, boards=0)
    his = lambda p: own.users(p['model'], p['vg'], p['o']) or any(q == p['model'].split('/')[-1] and math.dist(at, p['o']) < 2.5 for q, at in H)
    N = {}
    for e in m.entities(): N.setdefault(m.P(e, 'targetname', '') or '', []).append(e)
    at = lambda e: [float(v) for v in m.origin(e)]
    pits = sorted(k for k in N if re.fullmatch(r'mortarpit_(t|ct)_\d+', k))
    if not pits: sys.exit('patch_guns: TARGET MISMATCH, nothing written: no mortar pit')
    for pit in pits:                                                             # the props first: the scatter is planned on what stands there afterwards
        tg, k = pit.split('_')[1:]; S = SIDE[tg]; c = at(N[pit][0]); tubes = [p for p in P if (p['model'] in (OLD_TUBE, S['tube'])) and math.dist(p['o'][:2], c[:2]) < 40]; am = [p for p in P if p['model'] == OLD_AMMO and math.dist(p['o'][:2], c[:2]) < 140]
        name = lambda p: m.P(p['e'], 'targetname', '') or ''
        if len(N[pit]) != 1 or len(tubes) != 1 or name(tubes[0]) != 'mortar_%s_%s' % (tg, k) or tubes[0]['cls'] != 'prop_dynamic' or len(am) != 1 or (tg == 't') != (tubes[0]['model'] == S['tube']):
            sys.exit('patch_guns: TARGET MISMATCH, nothing written: %s has tubes %s, ammunition %s' % (pit, [(p['model'], name(p), p['cls']) for p in tubes], len(am)))
        t = tubes[0]; r = rep[pit] = dict(tube=S['tube'], at=t['o'], yaw=t['a'][1], bombs=[])
        if t['model'] != S['tube']:
            if his(t): left.append('%s %s' % (t['model'], t['o'])); r['tube'] = t['model']
            else: K.key(t['e'], 'model', S['tube'], 'British 6-inch Newton for the French 58 mm'); K.assets.add(S['tube']); t['model'] = S['tube']; n['tubes'] += 1
        q = am[0]
        if his(q): left.append('%s %s' % (q['model'], q['o'])); r['ammo'] = q['model']
        else: K.key(q['e'], 'model', S['ammo'], 'the ammunition of this pit\'s mortar'); K.assets.add(S['ammo']); q['model'] = S['ammo']; n['ammo'] += 1; r['ammo'] = q['model']
        r['ammo_row'] = q; r['tube_row'] = t
    room = L.Room(L.user_rows(P))                                                # as it will stand after skink52's edits
    guns = [p for p in P if p['model'] == WRECK]
    if len(guns) != 2: sys.exit('patch_guns: TARGET MISMATCH, nothing written: %d field guns, wanted 2' % len(guns))
    V = L.tris_of(WRECK).reshape(-1, 3); V = V[np.unique(np.round(V / 3), axis=0, return_index=True)[1]]; lo = lambda I: min(V[I].tolist(), key=lambda v: v[2]); low = [lo((V[:, 1] > 20) & (abs(V[:, 0]) < 40)), lo((V[:, 1] < -20) & (abs(V[:, 0]) < 40)), [-108.0, 0.0, 0.0]]
    for p in guns:
        if his(p): left.append('%s %s' % (p['model'], p['o'])); continue
        room.B = [b for b in room.B if not (b['p']['model'] == WRECK and math.dist(b['p']['o'], p['o']) < 1)]; b = seat_gun(G, p, V, low, room)
        if not b: sys.exit('patch_guns: no place for the field gun at %s: nothing written' % p['o'])
        q = b[1]; K.place(p['e'], [round(float(v), 2) for v in q['o']], [round(float(v), 2) for v in q['a']], 'the field gun on the ground'); room.add(q); n['guns'] += 1
        rep.setdefault('field guns', []).append(dict(was=[p['o'], p['a']], now=[[round(float(v), 1) for v in q[x]] for x in 'oa'], under_the_ground=round(b[2], 3), wheels_and_trail_above_ground=b[3])); print('  field gun %s' % rep['field guns'][-1])
    for pit in pits:
        tg, k = pit.split('_')[1:]; S = SIDE[tg]; r = rep[pit]; q, t = r.pop('ammo_row'), r.pop('tube_row'); rng = random.Random('guns %s_%s' % (tg, k)); c = t['o']
        seat = [at(N['mortarcrew_%s_%s_%s' % (tg, k, s)][0])[:2] for s in 'ab']; walks = [(seat[0], c[:2]), (seat[1], c[:2]), (seat[0], seat[1])]
        if r['tube'] == S['tube']:                                               # smoke and sound at the barrel's mouth
            mu, D = muzzle(S); R = L.rot(t['a']); w = np.array(t['o']) + R @ (mu + AHEAD * D)
            for nm, o in (('tw_launch_fx_', w), ('tw_launch_snd_', w)):
                e = N.get('%s%s_%s' % (nm, tg, k), [])
                if len(e) != 1: sys.exit('patch_guns: TARGET MISMATCH, nothing written: %d of %s%s_%s' % (len(e), nm, tg, k))
                r[nm + 'was'] = at(e[0]); r[nm + 'now'] = [round(float(v), 2) for v in o]; K.place(e[0], r[nm + 'now'], None, 'at the muzzle'); n['launch'] += 1
        for d in [x for x in P if x['model'].split('/')[-1].startswith('duckboard') and math.dist(x['o'][:2], c[:2]) < 190 and not his(x)]:      # the boards lie flat, 4 u high: no gun and no pile stands in one
            was = list(d['o']); same = lambda z: z['model'] == d['model'] and math.dist(z['o'], was) < .1
            for x in (t, q):
                if x['model'] not in (S['tube'], S['ammo']): continue
                g, v = push_out(low_outline(x['model'], x, 5.0), low_outline(d['model'], d, 9.0))
                if g > 0: d['o'] = [d['o'][0] + v[0] * (g + .4), d['o'][1] + v[1] * (g + .4), d['o'][2]]
            if d['o'] == was: continue
            old = [id(z) for z in room.hits(dict(d, o=was), -.5, .5)]; new = [z['model'] for z in room.hits(d, -.5, .5, skip=same) if id(z) not in old]      # boards may butt
            if new: d['o'] = was; r.setdefault('boards left', []).append([was, new]); continue
            room.B = [b for b in room.B if not same(b['p'])]; room.add(d); K.place(d['e'], [round(v, 2) for v in d['o']], None, 'duckboard clear of the gun and the ammunition'); n['boards'] += 1; r.setdefault('boards', []).append(dict(was=[round(v, 1) for v in was], now=[round(v, 1) for v in d['o']]))
        ab = room.box(q); C = []
        for i in range(-60, 61, 3):
            for j in range(-60, 61, 3):
                for yaw in range(0, 180, 15):
                    b = dict(model=S['bomb'], o=[q['o'][0] + i, q['o'][1] + j, G['z'](q['o'][0] + i, q['o'][1] + j) + .2], a=[0, yaw + q['a'][1], 0], s=[1, 1, 1]); x = room.box(b); g = L.Room.gap(x, ab)
                    if not 2.0 < g < 16: continue                                # beside the pile: nobody would walk between them
                    E = np.array([x['c'] + x['ax'] * u * x['h'][0] + x['ay'] * v * x['h'][1] for u in (-1, 0, 1) for v in (-1, 1)]); w = min(seg_gap(E, *s) for s in walks)
                    if w < LANE + 1: continue
                    C.append((b, g))
        rng.shuffle(C); C.sort(key=lambda z: round(z[1] / 5))                    # near the pile first, else as thrown down
        for b, g in C:
            if len(r['bombs']) >= BOMBS: break
            if room.hits(b, 1.5, 0.0) or any(abs((b['a'][1] - o['angles'][1] + 90) % 180 - 90) < 20 for o in r['bombs']): continue
            b = L.seat(G, dict(b, a=[0, b['a'][1] + (180 if rng.random() < .5 else 0), 0]), lean=6.0, sink=.2); b['a'][1] %= 360; room.add(b)
            K.prop(b['model'], [round(v, 2) for v in b['o']], [round(v, 1) for v in b['a']], 'tw_gen', 'single round beside the ammunition of %s' % pit); n['bombs'] += 1
            r['bombs'].append(dict(at=[round(v, 1) for v in b['o']], angles=[round(v, 1) for v in b['a']], from_pile=round(g, 1)))
        print('  %s: %s, %s, %d single rounds of %d places; boards %s; launch %s -> %s' % (pit, r['tube'].split('/')[-1], r['ammo'].split('/')[-1], len(r['bombs']), len(C), [(b['was'][:2], b['now'][:2]) for b in r.get('boards', [])] + r.get('boards left', []), r.get('tw_launch_fx_was'), r.get('tw_launch_fx_now')))
    K.rep.update(counts=n, pits=rep, skink52_left_alone=left); print("  skink52's own, left alone: %s" % (left or 'none here')); K.save('guns: %s' % n)


if __name__ == '__main__': main()
