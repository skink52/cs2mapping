"""The trench kit measured again on the finished map (tools/patch_kit.py placed it, vis group tw_kit). Exit 1 on a fault. Reads only.
usage: python tools/check_kit.py <map.vmap> [--stage out/addon] [--json F]
 every piece: solid 0; on what is under it (the gap under the lowest quarter of its foot: at most 1 u on a crate, bench or stretcher, 2 u on the ground, read from the drawn triangles), with no more than a twentieth of its foot in the
 air past the edge; a hung one nailed to something (its rail or board within 1.2 u of a post or wall); in no other prop but what carries it; the distances of kit_plan.py's rules (deploy posts, ladders, seats,
 dressing posts, spawns, crew walks); seen from a duckboard, post or lamp; the "room" skin in the briefing room and nowhere else; British pieces on the British side. The generated helmets outside the room show at least two fifths of their shell. At most 12 lamps, none with shadows.
 What skink52 has moved or added since is listed only. AI-generated (Claude) for skink52."""
import argparse, collections, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import look_lib as L, patch_kit as K, patch_seams as PS      # noqa: E402
from kit_plan import TW, VG                                  # noqa: E402
GB = ('_gb', 'bombs_mills', 'rumjar', 'cutters'); DE = ('_de', 'grenades_de', 'club'); CARRY = ('/crate_', 'tl_bench', 'rk_bench_', 'tl_barrel', 'rk_barrel', '_map_table', '/stretcher')


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('map'); ap.add_argument('--stage', default=os.path.join(L.OUT, 'addon')); ap.add_argument('--json'); a = ap.parse_args(); L.ROOTS.insert(0, os.path.abspath(a.stage)); m = PS.V.Map(a.map); K.kit_bounds(); own = L.Owner()
    P = L.prop_rows(m)
    for q in {p['model'] for p in P if (p['vg'] == VG or any(x in p['model'] for x in CARRY)) and p['model'] not in L.BOUNDS and L.find(p['model'])}: v = L.tris_of(q).reshape(-1, 3); L.BOUNDS[q] = [v.min(0).tolist(), v.max(0).tolist()]      # kit models that kit_plan.py does not name (signs' second boards, the room's rk_*)
    pts = [q for q in K.points_of(m) if not (q[1].startswith('heal_') and q[2][2] < -150)]; S = K.Soup(m, P); R = K.Rules(pts, P); room = L.Room(P); eyes = K.Eyes(S, pts, P); F, note, rows, n = [], [], [], collections.Counter()
    for p in P:
        if p['vg'] != VG: continue
        k = p['model'].split('/')[-1][:-5]; n[k] += 1; f = note if own.users(p['model'], p['vg'], p['o']) else F; say = lambda t: f.append('%s at %s: %s' % (k, [round(v) for v in p['o']], t)); deep = p['o'][2] < -2400; hung = '_sign_' in k or 'wire_hooks' in k; skin = m.P(p['e'], 'skin', '') or 'default'
        if (m.P(p['e'], 'solid', '6') or '6') != '0': say('solid')
        if (skin == 'room') != deep: say('skin %s' % skin)
        brit = (p['o'][0] > 0) != deep
        if any(x in k for x in (DE if brit else GB)): say('on the wrong side')
        t = L.placed(p).reshape(-1, 3); c = K.corners(L.Room.box(p)); hits = [r for r in room.hits(p, 0.0, .8) if r is not p and not any(x in r['model'] for x in K.SOFT)]; below = [r for r in P if r is not p and r['model'] in L.BOUNDS and math.dist(r['o'], p['o']) < 45 and any(x in r['model'] for x in CARRY) and abs(r['o'][2] + L.BOUNDS[r['model']][1][2] - p['o'][2]) < 7 and R.gap(K.corners(L.Room.box(r)), p['o']) <= 0]
        S.P = [r for r in P if r is not p]; S.c.clear()
        A = L.rot(p['a']); lo, hi = L.BOUNDS[p['model']]; gap = None
        if hung:
            o = np.array(p['o']) + A @ np.array([6.0, 0, 0]); g = K.hold(K.wall_rays(S, *o, tuple(-A[:2, 0]), lo, hi), k); near = K.wall_rays(S, *o, tuple(-A[:2, 0]), lo, hi).min() - 6
            if g > 1.2 or abs(near) > 1: say('hangs on nothing: %.1f u, wall %.1f' % (g, near))
        elif not k.startswith('sign_'):
            q = {}
            for v, l in zip(t, (t - p['o']) @ A):      # the lowest point of every 1.5-u cell of its foot
                i = (round(l[0] / 1.5), round(l[1] / 1.5))
                if l[2] < lo[2] + .7 and (i not in q or v[2] < q[i][2]): q[i] = v
            v = np.array(list(q.values())); v = v[np.linspace(0, len(v) - 1, min(60, len(v))).astype(int)]; g = np.array([z - S.floor(x, y, z + 6) for x, y, z in v]); gap = float(np.percentile(g, 25))
            if gap > (1 if below else 2): say('hangs %.1f u over what is under it' % gap)
            if below and (g > 3).mean() > .05: say('sticks out into the air, %.0f %% of its foot' % (100 * (g > 3).mean()))
        S.P = P; S.c.clear(); bad = R.bad(c, p['o'][2], onprop=bool(below), hung=hung) + ['in %s' % r['model'].split('/')[-1] for r in hits if not any(r is q for q in below)]
        if bad: say(', '.join(bad))
        see = 1 if deep else eyes.seen(p)
        if see is None: say('nobody sees it')
        rows.append(dict(model=k, at=[round(v, 1) for v in p['o']], gap=gap, seen=see))
    H = [p for p in P if p['model'] in K.HELMETS and p['vg'] not in ('tw_room', 'tw_user', '') and not own.users(p['model'], p['vg'], p['o']) and own.seed(p['model'], p['o'])[0] is p['o']]; low = []
    for p in H:
        see, h = K.shows(S, P, p)[0], (L.BOUNDS[p['model']][1][2] - L.BOUNDS[p['model']][0][2]) * p['s'][2]; low.append(round(see / h, 2))
        if see < .4 * h: F.append('%s at %s: only %.1f of %.1f u look out' % (p['model'].split('/')[-1], [round(v) for v in p['o']], see, h))
    lamps = [e for e in m.entities() if m.cls(e) == 'light_omni2' and (m.g(e, b'customVisGroup', b'') or b'') == VG.encode()]
    if len(lamps) > 12: F.append('%d lamps' % len(lamps))
    F += ['a lamp with shadows' for e in lamps if m.P(e, 'castshadows', '0') != '0']
    if a.json: json.dump(dict(rows=rows, faults=F, users=note, lamps=len(lamps)), open(a.json, 'w'), indent=1)
    print(dict(n), '%d lamps' % len(lamps)); print('%d generated helmets outside the room, the lowest shows %.0f %% of its height' % (len(H), 100 * min(low or [1]))); print(*['skink52\'s, listed only: ' + x for x in note] + F[:60], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean (%d pieces)' % sum(n.values())); return bool(F) or not n


if __name__ == '__main__': sys.exit(main())
