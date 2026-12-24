"""The briefing room measured on a finished map (tools/patch_room.py, chain stage 8r_room). Exit 1 on a fault. Reads only.
usage: python tools/check_room.py <map.vmap> [--before the map before stage 8r_room] [--stage out/addon] [--json F]
 1 64 spawns, each hull (32 x 32 x 72) and each lane of room_plan.py free of every new timber and prop; nothing in the room is solid, no mesh has physics
 2 the big board: 560 points of it from every spawn, standing (eye 64) and crouched (46): nothing new hides a point that was free
 3 new props in no other prop and no new timber; every one on the floor or on what carries it (gap under 1.5 u), a lantern under what it hangs from
 4 lamps: at most 14 in the room, none with shadows
 5 with --before: the 64 spawns and everything else in the room but the lamps and lanterns the plan names are where they were
 6 no two faces of the new timber, or of it and the old frame, in one plane over each other (more than 8 square u: they would flicker)
 7 light from below: how much of what looks down on the men (new timber, frame, over 100 u) no lamp reaches. CS2 shows such a face black; more than 5 % is a fault
 What skink52 has moved or added since is listed only. AI-generated (Claude) for skink52."""
import argparse, json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L, look_room as RM, room_plan as R      # noqa: E402
SOFT = ('/revet_',); FLAT = ('floor board', 'straw', 'boot print', 'paper', 'mud', 'sacking'); LOOSE = FLAT[1:]      # thin things on the floor that a spawn or a prop's foot may stand on
inside = lambda o: abs(o[0]) < 768 and abs(o[1]) < 576 and R.Z - 20 < o[2] < R.Z + 352
key = lambda o: (round(o[0]), round(o[1]), round(o[2] - R.Z))
spawns = lambda m: [[float(v) for v in m.origin(e)] for e in m.entities() if (m.cls(e) or '').startswith('info_player_')]
cross = lambda a, b, p=.6: all(a[1][i] + p < b[2][i] and b[1][i] + p < a[2][i] for i in range(3))


PAIRS = (('rk_pack_', 'rk_bench_'), ('rk_blanket', 'rk_stretcher'), ('rk_rifle_', 'rk_screen_'), ('rk_papers', 'tk_'), ('rk_papers', 'tl_lantern'))      # one of these may be in the other's box: under a bench, on canvas, leant on boards, laid on a map
LINEUP, CAMERA = ("the team menu's line-up", [-106, 205, 1], [169, 313, 74]), (40.0, 130.0, 55.6)      # patch_start.py: where CS2 stands its figures, and its camera
def pair(a, b): return any((a.startswith(x) and b.startswith(y)) or (b.startswith(x) and a.startswith(y)) for x, y in PAIRS)


def apart(p, q, e=.6):
    """two props seen from above: is there a line between their (turned) boxes? (the boxes along the axes of two turned things may overlap where the things do not)"""
    a, b = L.Room.box(p), L.Room.box(q); d = np.array(b['c'][:2]) - np.array(a['c'][:2])
    for ax in (a['ax'], a['ay'], b['ax'], b['ay']):
        ax = np.array(ax[:2], float); r = sum(abs(np.dot(np.array(k[v][:2], float), ax)) * k['h'][i] for k in (a, b) for i, v in enumerate(('ax', 'ay')))
        if abs(d @ ax) > r - e: return True
    return False


def swap(p):
    """what an old prop of the room becomes (room_plan.swap): the row with its new model, place, angles and scale; None: it stays"""
    q = R.swap(p['model'].split('/')[-1][:-5], [p['o'][0], p['o'][1], p['o'][2]]); return None if q is None else dict(p, model=R.m(q[0]), s=list(q[1]), o=[q[2][0], q[2][1], q[2][2] + R.Z], a=[0.0, q[3], 0.0] if q[3] is not None else list(p['a']))


def own_bounds(m=None):
    """the staged models' own boxes for what the plan and the kit use (prop_bounds.json keeps old ones for the generators)"""
    names = {p[0] for p in R.props()} | ({q['model'] for q in L.prop_rows(m) if inside(q['o'])} if m else set())
    for mo in names:
        t = L.tris_of(mo)
        if t is not None and len(t): v = t.reshape(-1, 3); L.BOUNDS[mo] = [v.min(0).round(2).tolist(), v.max(0).round(2).tolist()]


def box(p):
    """(name, lo, hi) of a prop, heights over the floor"""
    b = L.Room.box(p); c = np.array([b['c'] + b['ax'] * i * b['h'][0] + b['ay'] * j * b['h'][1] for i in (-1, 1) for j in (-1, 1)]); return p['model'].split('/')[-1][:-5], [*c.min(0), b['z0'] - R.Z], [*c.max(0), b['z1'] - R.Z]


def hidden(eyes, ez, Q):
    """per eye the board's points that a box of Q covers"""
    X, Y = np.meshgrid(np.linspace(-545, 545, 40), np.linspace(63, 317, 14)); T = np.c_[X.ravel(), np.full(X.size, 573.), Y.ravel()]; lo, hi = np.array([q[1] for q in Q], float), np.array([q[2] for q in Q], float); out = []
    for x, y in eyes:
        e = np.array([x, y, ez], float); d = (T - e)[None]
        with np.errstate(divide='ignore', invalid='ignore'): a, b = (lo - e)[:, None] / d, (hi - e)[:, None] / d
        t0, t1 = np.fmin(a, b).max(2), np.fmax(a, b).min(2); r = ((t0 < t1) & (t0 > .02) & (t0 < .995)).any(0)
        out.append(r)
    return np.array(out)


def faults(B, new, old, sp, stats=None):
    """B: room_plan.Build; new, old: prop rows (world heights); sp: spawn origins"""
    F = []; N = [box(p) for p in new]; O = [box(p) for p in old]; A = list(B.b) + N; ft = lambda q: '%s x %.0f..%.0f y %.0f..%.0f z %.0f..%.0f' % (q[0], q[1][0], q[2][0], q[1][1], q[2][1], q[1][2], q[2][2])
    if len(sp) != 64: return ['%d spawns (want 64)' % len(sp)]
    zones = [('spawn %d %d' % (x, y), [x - 16, y - 16, 0], [x + 16, y + 16, 72]) for x, y, _ in sp] + [('lane %s' % (l,), [l[0], l[1], 0], [l[2], l[3], 72]) for l in R.LANES]
    zones += [LINEUP]; F += ['%s in %s' % (ft(o), LINEUP[0]) for o in O if o[0] not in FLAT and cross(o, LINEUP)]
    F += ['%s in %s' % (ft(q), z[0]) for z in zones for q in A if q[0] not in FLAT and cross(q, z)]
    OO = [o for o, p in zip(O, old) if not any(k in p['model'] for k in SOFT)]
    P = [None] * len(B.b) + list(new)
    F += ['%s in old %s' % (ft(q), ft(o)) for q, u in zip(A, P) if q[0] not in LOOSE for o, v in zip(O, old) if cross(q, o) and not pair(q[0], o[0]) and not (u and apart(u, v))]
    F += ['%s in new %s' % (ft(q), ft(o)) for i, q in enumerate(N) for j, o in enumerate(N[:i]) if cross(q, o, 1.0) and not pair(q[0], o[0]) and not apart(new[i], new[j])] + ['%s in timber %s' % (ft(q), ft(o)) for q in N for o in B.b if o[0] not in LOOSE and True and cross(q, o, .8)]
    base = [('frame', [b[0], b[1], b[2] - R.Z], [b[3], b[4], b[5] - R.Z]) for b in RM.boxes() + RM.boxes3()]; eyes = [(x, y) for x, y, _ in sp]; slim = lambda K: [(q[0], q[1], [*q[2][:2], min(q[2][2], 37.0)]) if q[0].startswith('rk_rack') else q for q in K if not q[0].startswith('rk_rifle')]      # single barrels, a finger wide, do not count as walls
    for ez in (64, 46):
        h0, h1 = hidden(eyes, ez, slim(OO) + base), hidden(eyes, ez, slim(A)); k = h1 & ~h0
        if stats is not None: stats['board hidden, eye %d' % ez] = dict(before=round(float(h0.mean()), 4), after=round(float((h0 | h1).mean()), 4), worst_before=round(float(h0.mean(1).max()), 3), worst_after=round(float((h0 | h1).mean(1).max()), 3))
        if k.any(): F.append('eye %d: %d points of the board newly hidden, from %d spawns' % (ez, k.sum(), k.any(1).sum()))
    h = hidden([CAMERA[:2]], CAMERA[2], slim(A + OO) + base)
    if stats is not None: stats['board hidden from the team menu, furniture only'] = round(float(h.mean()), 3)
    if h.mean() > .12: F.append('%.0f %% of the board hidden from the team menu camera' % (100 * h.mean()))
    top = [q for q in A + OO if q[0] not in FLAT]
    for q in N:
        under = max([0.0] + [o[2][2] for o in top if o is not q and o[2][2] < q[1][2] + 1.5 and o[1][0] < q[2][0] and o[2][0] > q[1][0] and o[1][1] < q[2][1] and o[2][1] > q[1][1]])
        hung = min([999.0] + [o[1][2] - q[2][2] for o in top if o is not q and o[1][2] > q[2][2] - 1.5 and o[1][0] < q[2][0] and o[2][0] > q[1][0] and o[1][1] < q[2][1] and o[2][1] > q[1][1]]) if q[0] == 'tl_lantern' else 999.0
        if q[1][2] - under > 1.5 and hung > 1.5: F.append('%s hangs %.1f over what is under it' % (ft(q), q[1][2] - under))
    return F


def coplanar(B, most=8.0):
    """[(square u, material, material, place)] of quads that lie in one plane, look the same way and overlap"""
    import patch_look as PK
    Q = [(mat.split('/')[-1][:-10], np.array(c)) for mat, f in B.f.items() for c, _ in f]; k = len(Q); P, F, _ = PK.frame_quads(RM.boxes() + RM.boxes3()); P = np.array(P, float) - [0, 0, R.Z]; Q += [('old frame', P[f]) for f in F]
    N = np.array([np.cross(c[2] - c[0], c[3] - c[1]) for _, c in Q]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12; mid = np.array([c.mean(0) for _, c in Q]); D = (N * mid).sum(1); lo, hi = np.array([c.min(0) for _, c in Q]), np.array([c.max(0) for _, c in Q]); out = []
    turn = lambda p: 1 if sum(p[a][0] * p[(a + 1) % len(p)][1] - p[(a + 1) % len(p)][0] * p[a][1] for a in range(len(p))) > 0 else -1; area = lambda p: .5 * abs(sum(p[a][0] * p[(a + 1) % len(p)][1] - p[(a + 1) % len(p)][0] * p[a][1] for a in range(len(p)))) if len(p) > 2 else 0.0
    def clip(p, q):
        p = [tuple(v) for v in p]
        for a, b in zip(q, np.roll(q, -1, 0)):
            f = lambda v: (b[0] - a[0]) * (v[1] - a[1]) - (b[1] - a[1]) * (v[0] - a[0]); s, p = p, []
            for u, v in zip(s, s[1:] + s[:1]):
                fu, fv = f(u), f(v)
                if fu >= 0: p.append(u)
                if (fu >= 0) != (fv >= 0): w = fu / (fu - fv); p.append((u[0] + (v[0] - u[0]) * w, u[1] + (v[1] - u[1]) * w))
        return p
    for i in range(k):
        for j in np.where((np.abs(D[i + 1:] - D[i]) < .04) & (N[i + 1:] @ N[i] > .9999) & (lo[i + 1:] < hi[i] + .01).all(1) & (hi[i + 1:] > lo[i] - .01).all(1))[0] + i + 1:
            uv = [a for a in range(3) if a != int(np.argmax(np.abs(N[i])))]; p, q = Q[i][1][:, uv], Q[j][1][:, uv]; s = area(clip(p[::turn(p)], q[::turn(q)]))
            if s > most: out.append((round(s), Q[i][0], Q[j][0], np.maximum(lo[i], lo[j]).round().tolist()))
    return sorted(out, reverse=True)


DARK = .002      # lumens over square units, slanting counted in: under this a brown board is black on the screen (a lamp of 9000 straight above the floor gives .27)
def unlit_from_below(B, lamps):
    """share of the area that looks down on the men and gets no lamp's light (no lamp casts shadows, so it is a matter of place alone). lamps: (x, y, height over the floor, range, lumens)"""
    import patch_look as PK
    P, F, _ = PK.frame_quads(RM.boxes() + RM.boxes3()); P = np.array(P, float) - [0, 0, R.Z]; Q = np.array([c for f in B.f.values() for c, _ in f] + [P[f] for f in F]); g = (np.arange(6) + .5) / 6; a = tot = 0.0
    n = np.cross(Q[:, 2] - Q[:, 0], Q[:, 3] - Q[:, 1]); A = np.linalg.norm(n, axis=1) / 2; n /= 2 * A[:, None] + 1e-12; k = (n[:, 2] < -.7) & (Q[:, :, 2].min(1) > 100) & (np.abs(Q[:, :, 0].mean(1)) < 760)
    for c, m, s in zip(Q[k], n[k], A[k]):
        X = np.array([(c[0] * (1 - u) + c[1] * u) * (1 - v) + (c[3] * (1 - u) + c[2] * u) * v for u in g for v in g]); X = X[(np.abs(X[:, 0]) < 632) & (X[:, 1] > -436) & (X[:, 1] < 250)]; w = s * len(X) / 36
        if len(X): d = np.array([l[:3] for l in lamps])[None] - X[:, None]; q = np.linalg.norm(d, axis=2); lit = (np.maximum(d @ m / q, 0) * np.maximum(1 - (q / np.array([l[3] for l in lamps])) ** 4, 0) ** 2 * np.array([l[4] for l in lamps]) / q ** 2).sum(1) > DARK; tot += w; a += w * (1 - lit.mean())
    return a / tot


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('map'); ap.add_argument('--before'); ap.add_argument('--stage', default=os.path.join(L.OUT, 'addon')); ap.add_argument('--json'); a = ap.parse_args(); L.ROOTS.insert(0, os.path.abspath(a.stage))
    m = PS.V.Map(a.map); own_bounds(m); own = L.Owner(); vg = lambda e, q=m: (q.g(e, b'customVisGroup', b'') or b'').decode(); F, note, st = [], [], {}; B = R.build(); P = [p for p in L.prop_rows(m) if inside(p['o'])]; want = [(mo, *(round(v, 1) for v in o)) for mo, o, _ in R.props()]; new, old = [], []
    for p in P:
        k = (p['model'], *(round(v, 1) for v in (p['o'][0], p['o'][1], p['o'][2] - R.Z))); his = own.users(p['model'], p['vg'], p['o'])
        if k in want and p['vg'] == 'tw_room' and not his: want.remove(k); new.append(p)
        elif his: note.append('%s at %s' % (p['model'], [round(v) for v in p['o']]))
        else: old.append(p)
        if p['solid'] not in ('0', '') and not his: F.append('%s at %s is solid' % (p['model'], [round(v) for v in p['o']]))
    if want: (note if any(e.get('look') for e in json.load(open(L.EDITS, encoding='utf-8'))['captures']) else F).append('%d planned props are not where the plan has them: %s' % (len(want), want[:4]))
    F += faults(B, new, old, spawns(m), st); n = 0
    for e, _ in m.walk():
        if m.type(e) == b'CMapMesh' and vg(e) == 'tw_room': n += 1; F += ['room mesh %s has physics' % m.g(e, b'nodeID')] if m.g(e, b'physicsType') != b'none' else []
    if n != 1 + len(B.f): F.append('%d room meshes (want %d)' % (n, 1 + len(B.f)))
    la = [e for e in m.entities() if m.cls(e) == 'light_omni2' and inside([float(v) for v in m.origin(e)])]; F += ['%d lamps' % len(la)] if len(la) > 14 else []; F += ['a lamp with shadows' for e in la if (m.P(e, 'castshadows', '0') or '0') != '0']
    lp = [(*(np.array([float(v) for v in m.origin(e)]) - [0, 0, R.Z]), float(m.P(e, 'range', '0') or 0), float(m.P(e, 'brightness_lumens', '0') or 0)) for e in la]; st['seen from below without light'] = round(float(unlit_from_below(B, lp)), 3); F += ['%.0f %% of what looks down on the men gets no light' % (100 * st['seen from below without light'])] if st['seen from below without light'] > .05 else []; F += ['faces in one plane: %s' % (c,) for c in coplanar(B)]
    if a.before:
        rows = lambda q: {q.g(e, b'nodeID'): (q.cls(e), [round(float(v), 3) for v in q.origin(e)], q.P(e, 'model', '')) for e in q.entities() if inside([float(v) for v in q.origin(e)])}; now = rows(m); del m; b = PS.V.Map(a.before); was = rows(b); mv = 0
        for i, r in was.items():
            if now.get(i) == r: continue
            t = {**R.LANTERNS, **R.LAMPS_FROM_TO}.get(key(r[1]))
            w = swap(dict(model=r[2], o=r[1], a=[0, 0, 0])) if r[2] else None
            if t and i in now and key(now[i][1]) == tuple(round(v) for v in t): mv += 1
            elif w and i in now and now[i][2] == w['model'] and all(abs(u - v) < .1 for u, v in zip(now[i][1], w['o'])): st['better models in old places'] = st.get('better models in old places', 0) + 1
            else: F.append('%s %s at %s changed or gone' % (r[0], r[2], r[1]))
        st['moved as planned'] = mv; st['entities in the room before / after'] = [len(was), len(now)]
    st.update(props=len(new), meshes=n, lamps=len(la), triangles=2 * sum(map(len, B.f.values()))); print(json.dumps(st)); print(*['skink52\'s, listed only: ' + x for x in note] + F[:40], sep='\n'); print('RESULT:', 'FAILED %d' % len(F) if F else 'clean')
    if a.json: json.dump(dict(stats=st, faults=F, users=note), open(a.json, 'w'), indent=1)
    return bool(F)


if __name__ == '__main__': sys.exit(main())
