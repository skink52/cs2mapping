"""Checks added after the design review of mg_coldfront (22 Dec 2026). Called by layout_eval; every finding that a machine can test has a row here.
Source V = review: hard. Everything is simulated on the grey boxes. Written by Claude (AI); not hand-written."""
import json, math
import numpy as np
from scipy import ndimage as ndi
import layout_core as C
from layout_core import EYE

LIMITS = {
    'twins': ('V', 0.35, 'share of buildings that have a copy on the other side, turned by 180 degrees'),
    'solid_overlap': ('V', 0, 'walls, cover, wagons and landmarks that stand inside another solid or an open house'),
    'door_clear': ('V', 0, 'doors without 64 u of free floor on both sides for a 32 u hull'),
    'gap_clear': ('V', 0, 'wall gaps with under 48 u free'),
    'foot_walkable': ('V', 0, 'points of the intended foot routes where nobody can walk'),
    'points_free': ('V', 0, 'racks, guns, repair, spawns without a free hull to stand on'),
    'kill_zone': ('V', 0, 'places outside the kill zone that see a spawn, inside or outside the walls'),
    'pad_seen': ('T', 2500, 'longest line from enemy tank ground to a tank on its pad (a fresh tank cannot be hurt until it has moved 300 u or 10 s have passed)'),
    'flag_spawns': ('V', (8, 0.20, 0.50), 'deploy points a side and flag; at most this share seen from tank ground; at most this share of the lap'),
    'aa_flags': ('V', 0.10, 'share of a flag circle an AA gun can shoot into'),
    'nav_cells': ('V', 53000, 'walkable 16 u cells inside the nav whitelist (8,000 areas at 0.15 a cell)'),
    'uniform_value': ('V', 10, 'smallest Lab distance of a coat to what stands behind it at 1,000 and 2,000 u, with the planned fog'),
    'fog_6500': ('V', 0.50, 'fog at 6,500 u'),
    'landmark_value': ('V', 10, 'lightness steps (L*) between the white mountain and the sky behind it, from both camera places'),
    'shell_room': ('V', 0, 'orbit with wing tips, ways in and out, crash places that leave the main map shell'),
    'lamps_seen': ('V', 0.80, 'share of open-air places that see a gunship lamp; in every flag circle at least half must'),
    'rail_line': ('V', 6, 'steepest grade of the railway in per cent, and no break'),
    'wall_same': ('V', 28000, 'u of field and garden wall of one height (124 u); it was 46,000'),
    'repeats': ('V', 3, 'uses of one cover shape along one tank road'),
    'stairs': ('V', 0, 'open houses with an upper floor whose stair, landing or inner walls do not fit'),
    'closed_edge': ('V', 1.0, 'share of the play line with a visible reason and a clip'),
    'gate_rooms': ('V', 0.35, 'share of the market circle seen from a gate room'),
    'cluster_vis': ('R', 0.25, 'mean share possibly drawn from a 460 u vis cluster near the ground'),
    'vehicles': ('V', 0, 'vehicle slots smaller than the stock model'),
    'bridges': ('V', 0, 'faults of a bridge: clear width (two-way 440, one-way 260, men 64), slope (tanks 22.8, men 35 deg), parapet, joined at both ends, the right traffic over it, men under it'),
    'crossings': ('V', 0, 'places where a quickest way, a lane or a route wades outside a declared ford, step or weir'),
    'no_traps': ('V', 0, 'walkable cells a man can get into but not out of (river, pits, ruins)'),
    'ruins': ('V', 0, 'ruins with fewer than two ways in, with a gap of 2-40 u (a man is 32 wide) beside a wall (pixel hole), or whose stub cannot be climbed'),
    'full_houses': ('V', 0.667, 'houses still to be detailed (whole or damaged) as a share of the 84 before layout change 1'),
    'town_shape': ('V', 0.62, 'share of the ring whose street front is a wall, a house or a ruin of 100 u or more: the town still reads as a town'),
}
MAXD = 1e9


def opacity(light, d):
    """how much of the picture is fog at distance d; both fogs one over the other"""
    t = 1.0
    for k in ('gradient_fog', 'cubemap_fog'):
        f = light[k]; t *= 1 - f['max'] * np.clip((d - f['start']) / (f['end'] - f['start']), 0, 1) ** f['exp']
    return 1 - t


def lin(h): v = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0; return np.where(v <= .04045, v / 12.92, ((v + .055) / 1.055) ** 2.4)


def lab(c):
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]]); x = m @ np.asarray(c) / np.array([.9505, 1, 1.089]); f = np.where(x > .008856, np.cbrt(x), 7.787 * x + 16 / 116); return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def mask(p, step=8.0):
    a, b = p.min(0), p.max(0); X, Y = np.meshgrid(np.arange(a[0] + step / 2, b[0], step), np.arange(a[1] + step / 2, b[1], step)); k = C.inside(X, Y, p); return np.stack([X[k], Y[k]], 1)


def shrink(p, d): c = C.centroid(p); r = np.hypot(*(p - c).T).min(); return c + (p - c) * max(0.0, 1 - d / max(r, 1))


def run(e):
    L, R, W, S = e.L, e.R, e.W, e.S; D = L.d; P2 = lambda q: [int(round(float(q[0]))), int(round(float(q[1])))]; m = e.m
    clear = ndi.distance_transform_edt(~(R.foot_block | ~R.inb)) * R.cell - R.cell / 2; at = lambda A, x, y: R.at(A, x, y)
    # ---- twins
    B = [(b, C.poly_of(b)) for b in L['buildings']]; tw = []
    for b, p in B:
        q = -p; Mq = mask(q); best = 0
        for b2, p2 in B:
            if b2 is b or np.hypot(*(C.centroid(p2) - C.centroid(q))) > 250: continue
            i = C.inside(Mq[:, 0], Mq[:, 1], p2).sum() * 64.0; best = max(best, i / (abs(C.area(p)) + abs(C.area(p2)) - i))
        if best > .7: tw.append(b['id'])
    e.check('twins', len(tw) / max(1, len(B)) <= e.lim('twins'), round(len(tw) / max(1, len(B)), 3), '%d of %d: %s' % (len(tw), len(B), ', '.join(tw)))
    # ---- solids in solids
    sol = [('building', b['id'], p, bool(b.get('enter'))) for b, p in B if not C.is_ruin(b)] + [(k, o['id'], C.poly_of(o), False) for k in ('railcars', 'cover', 'props', 'landmarks') for o in L[k] if 'line' not in o]; bad = []
    for k in ('walls', 'fences'):
        for o in L[k]:
            q, s = C.resample(o['line'], 8); ok = np.ones(len(q), bool)
            for g in o.get('gaps', []): a, _ = C.arc_at(o['line'], g); ok &= np.abs(s - a) > g[2] / 2
            for kk, i, p, en in sol:
                n = int((C.inside(q[:, 0], q[:, 1], shrink(p, 28)) & ok).sum()) * 8
                if n > 16: bad.append(dict(item=o['id'], inside=i, u=n, at=P2(C.centroid(p))))
    for a in range(len(sol)):
        for b in range(a + 1, len(sol)):
            if sol[b][0] == 'landmarks' or sol[b][1] in ('tithe_vane', 'mill_chimney', 'pump_chimney', 'flats_mast') or sol[a][0] == 'building' and sol[b][0] == 'building': continue
            p, q = sol[a][2], sol[b][2]
            if np.any(p.min(0) > q.max(0)) or np.any(q.min(0) > p.max(0)): continue
            M = mask(q); f = C.inside(M[:, 0], M[:, 1], p).mean() if len(M) else 0
            if f > .06: bad.append(dict(item=sol[b][1], inside=sol[a][1], share=round(float(f), 2), at=P2(C.centroid(q))))
    bad += [dict(item=a, inside=b) for a, b in R.overlaps]; e.check('solid_overlap', not bad, len(bad), '', bad)
    # ---- doors
    bad = []
    for b, p in B:
        ring = np.vstack([p, p[:1]])
        for d in b.get('doors') or []:
            a, _ = C.arc_at(ring, d); per = np.r_[0, np.cumsum(np.hypot(*np.diff(ring, axis=0).T))]; i = min(len(p) - 1, int(np.searchsorted(per, a, 'right') - 1)); u = ring[i + 1] - ring[i]; u = u / np.hypot(*u); n = np.array([u[1], -u[0]])
            for sg in (1, -1):
                v = [max(at(clear, d[0] + n[0] * sg * r + u[0] * o, d[1] + n[1] * sg * r + u[1] * o) for o in (-12, -4, 4, 12)) for r in (24, 40, 56, 72)]
                if min(v) < 14: bad.append(dict(house=b['id'], door=P2(d), side='out' if (C.inside(np.array([d[0] + n[0] * sg * 30]), np.array([d[1] + n[1] * sg * 30]), p)[0]) == False else 'in', free=int(2 * min(v))))
    e.check('door_clear', not bad, len(bad), '', bad)
    # ---- gaps
    bad = []
    for o in L['walls']:
        for g in o.get('gaps', []):
            if not at(R.inb, g[0], g[1]): continue
            q = np.array(g[:2]) + np.array([(x, y) for x in range(-48, 49, 8) for y in range(-48, 49, 8)]); d = C.line_dist(q[:, 0], q[:, 1], o['line'])[0]; q = q[d < 10]
            if not len(q) or max(at(clear, q[:, 0], q[:, 1])) < 24: bad.append(dict(wall=o['id'], gap=P2(g)))
    e.check('gap_clear', not bad, len(bad), '', bad)
    # ---- foot routes, points
    reach = np.zeros((W.ny, W.nx), bool)
    for l in (0, 1): i = W.ids[l]; ok = i >= 0; reach[ok] |= np.isfinite(e.tmin[i[ok]])
    near = ndi.distance_transform_edt(~reach) * C.FC; f = lambda x, y: near[np.clip(((np.asarray(y) - R.y0) / 16).astype(int), 0, W.ny - 1), np.clip(((np.asarray(x) - R.x0) / 16).astype(int), 0, W.nx - 1)]
    bad = []
    for r in L['foot_routes']:
        q, _ = C.resample(r['line'], 16); k = np.flatnonzero(f(q[:, 0], q[:, 1]) > 17); bad += [dict(route=r['id'], at=P2(q[i])) for i in k[::4]]
    e.check('foot_walkable', not bad, len(bad), '', bad); bad = []
    pts = [(o['id'], o['at'], 40) for k in ('racks', 'aa', 'repair') for o in L[k]] + [('spawn_' + s, q, 12) for s in e.sides for q in L.bases[s]['spawns']] + [('%s_%s' % (g['id'], q['side']), q['at'], 12) for g in L.flags for q in g.get('spawns', [])]
    for i, q, r in pts:
        if at(clear, *q[:2]) < 14 or f(*q[:2]) > r: bad.append(dict(what=i, at=P2(q)))
    e.check('points_free', not bad, len(bad), '', bad)
    # ---- bases: every place that sees a spawn, also inside the walls
    n = np.flatnonzero((W.layer < 2) & np.isfinite(e.tmin)); P = W.P[n]; out = {}; bad = []
    for s in e.sides:
        b = L.bases[s]; poly = e.base_poly(s); sp = np.array(b['spawns'], float)[:, :2]; T = np.c_[sp, at(R.ground, sp[:, 0], sp[:, 1])]; T = np.vstack([T + (0, 0, 40), T + (0, 0, 60)]); d = np.hypot(*(P[:, :2] - sp.mean(0)).T); q = P[d < 2600][::7]; grow = C.line_dist(q[:, 0], q[:, 1], poly, True)[0]; kz = b.get('kill_zone') or {}; inz = C.inside(q[:, 0], q[:, 1], poly) if kz else np.hypot(*(q[:, :2] - np.array(b['at'])).T) <= 700
        for g in kz.get('gaps', []): inz |= np.hypot(q[:, 0] - g[0], q[:, 1] - g[1]) <= g[2]
        K = S.matrix(q[~inz] + (0, 0, EYE), T).any(1); out[s] = {'places_checked': int((~inz).sum()), 'see_a_spawn': int(K.sum())}; bad += [dict(side=s, at=P2(v)) for v in q[~inz][K][:6]]
    e.check('kill_zone', not bad, {s: v['see_a_spawn'] for s, v in out.items()}, '', bad); m['kill_zone'] = out
    te = e.tpts + (0, 0, 95.0); far = []; lst = {}
    for t in L['tank_parks']:
        o = 'east' if t['side'] == 'west' else 'west'; z = float(at(R.ground, *t['at'])); A = te[~C.inside(te[:, 0], te[:, 1], e.base_poly(t['side'])) & (np.hypot(*(te[:, :2] - np.array(t['at'])).T) > 450)]; k = S.matrix(A, [[*t['at'], z + 60], [*t['at'], z + 100]]).any(1); d = np.hypot(*(A[k][:, :2] - np.array(t['at'])).T); lst[t['id']] = {'places': int(k.sum()), 'longest': int(d.max()) if len(d) else 0}
    m['pad_seen'] = lst; e.check('pad_seen', max(v['longest'] for v in lst.values()) <= e.lim('pad_seen'), {k: v['longest'] for k, v in lst.items()})
    # ---- deploy points at the flags
    need, tk, air = e.lim('flag_spawns'); O = L.orbit_points(60); bad = []; out = {}
    for g in L.flags:
        for s in ('w', 'e'):
            q = [v for v in g.get('spawns', []) if v['side'] == s]; k = '%s_%s' % (g['id'], s)
            if len(q) < need: bad.append(dict(flag=k, points=len(q))); out[k] = {'points': len(q)}; continue
            T = np.array([[*v['at'][:2], float(R.height(*v['at'][:2]))] for v in q]); d = np.hypot(*(te[:, None, :2] - T[None, :, :2]).transpose(2, 0, 1)); K = (S.matrix(te, T + (0, 0, 50)) & (d < 2500)).any(0).mean(); G = (S.matrix(O, T + (0, 0, 60))).mean(); r = min(math.dist(v['at'][:2], g['at']) for v in q) - g['r']; a = max((S.matrix([[*o['at'], float(at(R.ground, *o['at'])) + 60]], T + (0, 0, 50)).mean() for o in L['aa']))
            n1 = {v['group'] for v in q}; out[k] = {'points': len(q), 'groups': len(n1), 'seen_by_tanks': round(float(K), 2), 'seen_from_lap': round(float(G), 2), 'seen_by_aa': round(float(a), 2), 'outside_circle_by': int(r)}
            near_ = all(min(L.flags, key=lambda h: math.dist(h['at'], v['at'][:2]))['id'] == g['id'] for v in q); out[k]['own_flag_nearest'] = near_
            if K > tk or G > air or r < 0 or len(n1) < 2 or not near_: bad.append(dict(flag=k, **out[k]))
    m['flag_spawns'] = out; e.check('flag_spawns', not bad, {k: v.get('seen_by_tanks') for k, v in out.items()}, '', bad)
    # ---- AA guns against flags
    out = {}
    for o in L['aa']:
        z = float(at(R.ground, *o['at'])) + 60; lo = float(o.get('min_deg', -8))
        for g in L.flags:
            n = e.flag_pts[g['id']]; q = W.P[n][W.layer[n] < 2] + (0, 0, 45); el = np.degrees(np.arctan2(q[:, 2] - z, np.hypot(q[:, 0] - o['at'][0], q[:, 1] - o['at'][1]))); d = np.hypot(q[:, 0] - o['at'][0], q[:, 1] - o['at'][1]); k = S.matrix([[*o['at'], z]], q)[0]; out['%s>%s' % (o['id'], g['id'])] = round(float((k & (el >= lo) & (d < 3000)).mean()), 3)
    e.check('aa_flags', max(out.values(), default=0) <= e.lim('aa_flags'), max(out.values(), default=0), json.dumps(out)); m['aa_flags'] = out
    # ---- nav
    nv = D.get('nav')
    if nv:
        g = (W.layer == 0) & np.isfinite(e.tmin); q = W.P[g]; k = np.zeros(len(q), bool)
        for s in nv['strips']: k |= C.line_dist(q[:, 0], q[:, 1], s['line'])[0] <= s['w'] / 2
        for s in nv['discs']: k |= np.hypot(q[:, 0] - s['at'][0], q[:, 1] - s['at'][1]) <= s['r']
        for s in nv['areas']: k |= C.inside(q[:, 0], q[:, 1], np.array(s['poly'], float))
        for s in nv.get('cut', []): k &= ~C.inside(q[:, 0], q[:, 1], np.array(s['poly'], float))
        G = np.zeros((W.ny, W.nx), bool); w = q[k]; G[((w[:, 1] - R.y0) / 16).astype(int), ((w[:, 0] - R.x0) / 16).astype(int)] = True; lab_, c = ndi.label(G, np.ones((3, 3))); sz = np.sort(ndi.sum(G, lab_, range(1, c + 1)))[::-1] if c else [0]; e.arr['nav'] = w[:, :2]
        isl = [dict(cells=int((lab_ == i).sum()), at=[int(R.x0 + np.argwhere(lab_ == i)[0][1] * 16), int(R.y0 + np.argwhere(lab_ == i)[0][0] * 16)]) for i in np.argsort(-ndi.sum(G, lab_, range(1, c + 1)))[1:9] + 1] if c else []
        m['nav'] = {'cells': int(k.sum()), 'all_walkable_cells': int(len(q)), 'areas_at_0.15': int(k.sum() * .15), 'areas_at_0.09': int(k.sum() * .09), 'largest_connected_share': round(float(sz[0] / max(1, k.sum())), 3)}
        e.check('nav_cells', k.sum() <= e.lim('nav_cells') and sz[0] > .97 * k.sum(), int(k.sum()), json.dumps(m['nav']), isl)
    else: e.check('nav_cells', False, int((W.layer == 0).sum()), 'no nav whitelist')
    # ---- light
    li = D.get('light')
    if li:
        f65 = float(opacity(li, 6500.0)); m['fog'] = {str(d): round(float(opacity(li, float(d))), 3) for d in (1000, 2000, 3000, 4525, 5550, 6500, 8000, 10000)}; e.check('fog_6500', f65 <= e.lim('fog_6500'), round(f65, 3), json.dumps(m['fog']))
        out = {}; hz = li['heap']; fg = lin(li['fog_colour'])
        for c in hz['cameras']:
            v = {}
            for part in ('lit', 'shade'): v[part] = lab(lin(hz[part]) * (1 - hz['haze']) + fg * hz['haze'])
            sky = lab(lin(hz['sky_behind'])); out[c['id']] = {'lit_minus_sky': round(float(v['lit'][0] - sky[0]), 1), 'lit_minus_shade': round(float(v['lit'][0] - v['shade'][0]), 1), 'shade_minus_sky': round(float(v['shade'][0] - sky[0]), 1)}
        m['landmark'] = out; e.check('landmark_value', all(v['lit_minus_sky'] >= e.lim('landmark_value') for v in out.values()), {k: v['lit_minus_sky'] for k, v in out.items()}, json.dumps(out))
        U = D.get('uniforms')
        if U:
            fc = lin(li['fog_colour']); tab = {}
            for s in ('west', 'east'):
                for k, c in U['behind'].items():
                    v = []
                    for dd in U['distances']:
                        o_ = float(opacity(li, float(dd))); v.append(float(np.linalg.norm(lab(lin(U[s]) * (1 - o_) + fc * o_) - lab(lin(c) * (1 - o_) + fc * o_))))
                    tab[s + '/' + k] = round(min(v), 1)
            m['uniforms'] = tab; e.check('uniform_value', min(tab.values()) >= e.lim('uniform_value'), min(tab.values()), json.dumps(tab))
        else: e.check('uniform_value', False, None, 'no uniforms key')
    else: e.check('fog_6500', False, None, 'no light key'); e.check('landmark_value', False, None, 'no light key')
    # ---- shell
    sh = D.get('shell'); bad = []
    if sh:
        x0, y0, x1, y1 = sh['box']; wing = 477 * math.cos(math.radians(12)) + 10; r = L.orbit['r'] + wing; c = L.orbit['c']; room = min(c[0] + r <= x1 and x1 - c[0] - r, x1) if False else min(x1 - c[0], c[0] - x0, y1 - c[1], c[1] - y0) - r
        if room < 0: bad.append(dict(what='wing tips', room=int(room)))
        for w in sh.get('air_ways', []):
            q, _ = C.resample([p[:2] for p in w['line']], 64); k = np.minimum.reduce([q[:, 0] - x0, x1 - q[:, 0], q[:, 1] - y0, y1 - q[:, 1]]).min(); k < 520 and bad.append(dict(what=w['id'], room=int(k)))
        for o in D.get('crash', []):
            p = np.array(o['at'], float); k = min(p[0] - x0, x1 - p[0], p[1] - y0, y1 - p[1]); d = C.line_dist(p[:1], p[1:2], L.boundary, True)[0][0]; o_ = (k < 450) or not 250 <= d <= 620 or C.inside(p[:1], p[1:2], L.boundary)[0]; o_ and bad.append(dict(what=o['note'], to_shell=int(k), to_play_line=int(d)))
        m['shell'] = {'box': sh['box'], 'top': sh['top'], 'wing_tip_room': int(room), 'ground_outside_play_m_u2': round((x1 - x0) * (y1 - y0) / 1e6 - abs(C.area(L.boundary)) / 1e6, 1)}; sh['top'] < 3900 and bad.append(dict(what='top'))
        e.check('shell_room', not bad, len(bad), json.dumps(m['shell']), bad)
    else: e.check('shell_room', False, None, 'no shell')
    # ---- lamps
    la = D.get('lamps') or []; main = [o for o in la if o.get('shows') == 'gunship']
    if main:
        faces = []; own = []
        for i, o in enumerate(main):
            for f_ in o.get('faces') or [o['at']]: faces.append([*f_, float(at(R.ground, *o['at'])) + o['z']]); own.append(i)
        g = e.grid_nodes(160); q = W.P[g] + (0, 0, EYE); q = q[S.pairs(q, q + (0, 0, 900.0))]; K = S.matrix(q, faces); d = np.hypot(q[:, None, 0] - np.array(faces)[None, :, 0], q[:, None, 1] - np.array(faces)[None, :, 1]); K &= d < 7000; see = K.any(1); fl = {}
        for gg in L.flags: k = e.in_flag(gg, q[:, 0], q[:, 1]); fl[gg['id']] = round(float(see[k].mean()), 2) if k.any() else None
        m['lamps'] = {'places': round(float(see.mean()), 3), 'flags': fl, 'each': {o['id']: round(float(K[:, np.array(own) == i].any(1).mean()), 2) for i, o in enumerate(main)}}; e.check('lamps_seen', see.mean() >= e.lim('lamps_seen') and all((v or 0) >= .5 for v in fl.values()), m['lamps']['places'], json.dumps(m['lamps']))
    else: e.check('lamps_seen', False, 0, 'no lamps')
    # ---- railway
    for b in L['embankments']:
        q, s = C.resample(b['line'], 32); z = at(R.ground, q[:, 0], q[:, 1]).astype(float); z = ndi.uniform_filter1d(z, 9); g = np.abs(np.gradient(z, s)) * 100; k = R.x0 + 60 < q[:, 0]; k &= (q[:, 0] < R.xs[-1] - 60) & (q[:, 1] > R.y0 + 60) & (q[:, 1] < R.ys[-1] - 60); terr = g[k].max(); i = np.flatnonzero(k)[g[k].argmax()]
        e.check('rail_line', terr <= e.lim('rail_line'), round(float(terr), 1), 'steepest at %s' % P2(q[i]))
    # ---- sameness
    same = {}
    for o in L['walls']:
        q, s = C.resample(o['line'], 16); ln = float(np.hypot(*np.diff(np.array(o['line'], float)[:, :2], axis=0).T).sum()) - sum(g[2] for g in o.get('gaps', [])); same[int(o['h'])] = same.get(int(o['h']), 0) + ln
    m['wall_lengths'] = {str(k): int(v) for k, v in sorted(same.items())}; e.check('wall_same', max(same.values()) <= e.lim('wall_same'), int(max(same.values())), 'all walls %d u: %s' % (sum(same.values()), json.dumps(m['wall_lengths'])))
    rep = {}
    for r in L['roads']:
        if not r.get('tank'): continue
        for o in L['cover']:
            p = C.centroid(C.poly_of(o))
            if o.get('kind') == 'column': continue
            if C.line_dist(p[:1], p[1:2], r['line'])[0][0] < 320 and max(o.get('size', [999])) < 130: k = (r['id'], o.get('kind')); rep[k] = rep.get(k, 0) + 1
    bad = [dict(road=a, shape=b, uses=v) for (a, b), v in rep.items() if v > e.lim('repeats')]; e.check('repeats', not bad, max(rep.values(), default=0), '', bad)
    # ---- insides
    bad = []; ns = 0
    for b, p in B:
        if not b.get('enter'): continue
        it = b.get('inside') or {}; st = it.get('stair')
        if b.get('upper') and not st: bad.append(dict(house=b['id'], why='upper floor, no stair')); continue
        if st:
            ns += 1; q = C.rot_box(st['at'], st['size'], st['yaw'])
            if not st.get('outside'):
                if not C.inside(q[:, 0], q[:, 1], shrink(p, 6)).all(): bad.append(dict(house=b['id'], why='stair does not fit', at=st['at']))
                for d in b['doors']:
                    if C.line_dist(np.array([d[0]], float), np.array([d[1]], float), q, True)[0][0] < 52: bad.append(dict(house=b['id'], why='stair blocks a door', at=P2(d)))
            elif min(at(clear, *v) for v in (st['foot'],)) < 14: bad.append(dict(house=b['id'], why='foot of the outer stair blocked', at=st['foot']))
        if len(b['doors']) < 2: bad.append(dict(house=b['id'], why='one way out'))
        if min(d[2] for d in b['doors']) < 64: bad.append(dict(house=b['id'], why='door under 64'))
    e.check('stairs', not bad, len(bad), '%d stairs' % ns, bad)
    # ---- edge
    ed = D.get('edge') or []; tot = float(np.hypot(*(L.boundary - np.roll(L.boundary, 1, 0)).T).sum()); have = sum(math.dist(o['a'], o['b']) for o in ed if o.get('looks') and o.get('clip')); e.check('closed_edge', have / tot >= .995, round(have / tot, 3))
    # ---- gate rooms
    out = {}
    for r in D.get('rooms') or []:
        if not r.get('windows') or 'gate' not in r['id']: continue
        z = r['floor'] + EYE; n = e.flag_pts['C']; q = W.P[n][W.layer[n] < 2] + (0, 0, 45); A = [[w[0], w[1], z] for w in r['windows']]; k = S.matrix(A, q); ray = np.array([[w[3], w[2]] for w in r['windows']]); dx = q[None, :, :2] - np.array(A)[:, None, :2]; yaw = np.degrees(np.arctan2(dx[..., 1], dx[..., 0])); k &= np.abs((yaw - ray[:, :1] + 180) % 360 - 180) <= np.array([w[4] for w in r['windows']])[:, None]; t = np.array([W.P[i] + (0, 0, 60) for i in e.grid_nodes(160)]); k2 = S.matrix(A, t); d = np.hypot(*(t[None, :, :2] - np.array(A)[:, None, :2]).transpose(2, 0, 1)); y2 = np.degrees(np.arctan2(t[None, :, 1] - np.array(A)[:, None, 1], t[None, :, 0] - np.array(A)[:, None, 0])); k2 &= np.abs((y2 - ray[:, :1] + 180) % 360 - 180) <= np.array([w[4] for w in r['windows']])[:, None]
        out[r['id']] = {'market_circle': round(float(k.any(0).mean()), 2), 'longest': int((d * k2).max()), 'exits': len(r.get('exits', []))}
    m['gate_rooms'] = out; e.check('gate_rooms', bool(out) and all(v['market_circle'] <= e.lim('gate_rooms') and v['exits'] > 1 for v in out.values()), {k: v['market_circle'] for k, v in out.items()}, json.dumps(out))
    change1(e, clear)
    b = m.get('budget', {}); e.check('cluster_vis', b.get('cluster_share', {}).get('mean', 1) <= e.lim('cluster_vis'), b.get('cluster_share', {}).get('mean'), json.dumps(b.get('cluster_mtris')))
    bad = []; need = {'bus': (404, 110), 'coach': (404, 110), 'lorry': (270, 94), 'car': (168, 77), 'van': (211, 78)}
    for o in L['cover']:
        k = o.get('kind', '')
        for w, (a, c_) in need.items():
            if w in k.replace("'", ' ').replace(',', ' ').split() and 'coach step' not in k and (o['size'][0] < a - 2 or o['size'][1] < c_ - 2): bad.append(dict(item=o['id'], kind=k, size=o['size'], need=[a, c_]))
    for o in L['railcars']:
        w = (540, 126) if 'freight' in o.get('note', '') or 'salt wagon' in o.get('note', '') else (688, 146) if 'coach' in o.get('note', '') else None
        if w and (o['size'][0] < w[0] - 2 or o['size'][1] < w[1] - 2): bad.append(dict(item=o['id'], size=o['size'], need=w))
    e.check('vehicles', not bad, len(bad), '', bad)


# ------------------------------------------------------------------ layout change 1: bridges, water, ruins
def change1(e, clear):
    L, R, W, T = e.L, e.R, e.W, e.T; m = e.m; at = R.at; P2 = lambda q: [int(round(float(q[0]))), int(round(float(q[1])))]; HOUSES_BEFORE = 84
    node = lambda p, l, r=72: (lambda d: int(d.argmin()) if d.min() <= r else -1)(np.where(W.layer == l, np.hypot(W.P[:, 0] - p[0], W.P[:, 1] - p[1]), 1e9)); rg = lambda x, y: e.rg[np.clip(((np.asarray(y) - R.y0) / C.TC).astype(int), 0, T.ny - 1), np.clip(((np.asarray(x) - R.x0) / C.TC).astype(int), 0, T.nx - 1)]
    out = {}; bad = []
    for b in L['bridges']:
        ln = np.array(b['line'], float)[:, :2]; q, s = C.resample(ln, 16); g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; n = np.stack([-g[:, 1], g[:, 0]], 1); hw = b['w'] / 2; k = np.arange(-hw + 2, hw, 4.0); X, Y = (q[2:-2, a:a + 1] + n[2:-2, a:a + 1] * k[None] for a in (0, 1)); free = at(R.deck_foot, X, Y).astype(bool) & ~np.isnan(at(R.deck, X, Y)); wide = int(free.sum(1).min() * 4)
        z = b.get('z'); z = np.array(z if isinstance(z, list) else [z, z], float); zz = np.interp(s, np.linspace(0, s[-1], len(z)), z); sl = float(np.degrees(np.arctan(np.abs(np.gradient(zz, s)).max()))); tank = bool(b.get('tank')); thick = b.get('thick', 24); gz = at(R.ground, q[:, 0], q[:, 1]); head = zz - thick - gz
        ends = [node(p, 1, 64) for p in (q[1], q[-2])]; ok_ends = all(i >= 0 and np.isfinite(e.tmin[i]) for i in ends); over = None
        if ok_ends: over = float(W.field([ends[0]], 3 * s[-1])[0][ends[1]])
        i = int(np.argmax(ndi.uniform_filter1d(head, 5))); u = [node(q[i] + g[i] * 0 + sg * n[i] * (hw + 40), 0, 120) for sg in (1, -1)]; under = float(W.field([u[0]], 3 * b['w'] + 700)[0][u[1]]) if min(u) >= 0 else np.inf; hulls = float(rg(q[2:-2, 0], q[2:-2, 1]).mean())
        r = dict(kind=b.get('kind'), length=int(s[-1]), clear=wide, slope_deg=round(sl, 1), deck_z=[int(zz.min()), int(zz.max())], parapet=b.get('parapet', 44), headroom=int(head.max()), men_over=ok_ends and over is not None and over < 1.25 * s[-1], men_under=bool(under < 3 * b['w'] + 700), tanks_over=hulls > .95, oneway=bool(b.get('oneway'))); out[b['id']] = r; w_ = []
        if wide < ((256 if b.get('oneway') else 436) if tank else 64): w_.append('clear width %d' % wide)
        if sl > (22.8 if tank else 35): w_.append('slope %.1f' % sl)
        if tank and b.get('parapet', 44) < 44 or not tank and b.get('parapet', 44) < 30 and b.get('kind') != 'blown' and zz.max() - gz.min() > 60 and not b.get('rail'): w_.append('parapet %s' % b.get('parapet'))
        if not r['men_over']: w_.append('men cannot walk over it: ends %s, way %s' % (ok_ends, over))
        if b.get('under', True) and not r['men_under']: w_.append('no way under it, headroom %d' % r['headroom'])
        if tank and hulls <= .95 or not tank and hulls > 0: w_.append('hulls on %d %% of it' % (100 * hulls))
        if tank and head.max() + 0 < 73: w_.append('headroom %d' % head.max())
        if w_: bad.append(dict(bridge=b['id'], faults=w_, at=P2(q[len(q) // 2])))
    m['bridges'] = out; e.check('bridges', bool(out) and not bad, len(bad), json.dumps({k: [v['clear'], v['slope_deg'], v['headroom']] for k, v in out.items()}), bad)
    # ---- who wades where
    wet = lambda x, y: at(R.water, x, y) - at(R.ground, x, y); ways = [('%s>%s' % k, p) for k, p in e.paths.items()] + [(r['id'], np.array(r['line'], float)) for r in L['foot_routes'] if not r.get('wade')] + [(l['id'], np.array([q[:2] for q in l['line']], float)) for l in e.lanes]; bad = []; tab = {}
    parts = [(r['id'], np.array(r['line'], float), 130) for r in L['river_parts'] if r['kind'] in ('steps', 'weir') and 'line' in r]
    for name, p in ways:
        q, s = C.resample(p, 12); dk = ~np.isnan(at(R.deck, q[:, 0], q[:, 1])); w = (wet(q[:, 0], q[:, 1]) > 18) & ~dk; lab_, c = ndi.label(w)
        for b in L['bridges']:
            if C.line_dist(q[:, 0], q[:, 1], b['line'])[0].min() < 24 and dk.any(): tab.setdefault(b['id'], []).append(name)
        for i in range(1, c + 1):
            k = np.flatnonzero(lab_ == i); mid = q[k[len(k) // 2]]
            if len(k) < 3: continue
            hit = next((w_['id'] + ' ford' for w_ in L['water'] for f in w_.get('fords', []) if math.dist(mid, f[:2]) <= f[2] / 2 + 60), None) or next((i_ for i_, l_, r_ in parts if C.line_dist(mid[:1], mid[1:], l_)[0][0] < r_), None)
            if hit: tab.setdefault(hit, []).append(name)
            else: bad.append(dict(way=name, at=P2(mid), wet_u=int(12 * len(k)), depth=int(wet(q[k, 0], q[k, 1]).max())))
    m['crossings'] = tab; e.check('crossings', not bad, len(bad), json.dumps({k: len(v) for k, v in tab.items()}), bad)
    # ---- nobody gets stuck
    d = C.dijkstra(W.G.T.tocsr(), directed=True, indices=[e.fnode['C']], min_only=True); k = np.isfinite(e.tmin) & ~np.isfinite(d) & (W.layer < 2); G = np.zeros((W.ny, W.nx), bool); p = W.P[k]; G[((p[:, 1] - R.y0) / 16).astype(int), ((p[:, 0] - R.x0) / 16).astype(int)] = True; lab_, c = ndi.label(G, np.ones((3, 3)))
    bad = [dict(cells=int((lab_ == i).sum()), at=P2((R.x0 + 16 * np.argwhere(lab_ == i)[:, 1].mean(), R.y0 + 16 * np.argwhere(lab_ == i)[:, 0].mean()))) for i in range(1, c + 1)]; bad.sort(key=lambda v: -v['cells']); e.check('no_traps', not bad, int(k.sum()), '', bad)
    # ---- ruins
    bad = []; out = {}; ru = [(b, C.poly_of(b)) for b in L['buildings'] if C.is_ruin(b)]; fin = np.zeros((W.ny, W.nx), bool); i0 = W.ids[0]; o_ = i0 >= 0; fin[o_] = np.isfinite(e.tmin[i0[o_]]) & np.isfinite(d[i0[o_]])
    solid = [np.vstack([p, p[:1]]) for b, p in ((b, C.poly_of(b)) for b in L['buildings']) if not C.is_ruin(b)]; walls = [(b['id'], np.array(w['line'], float), float(w['h']), w.get('t', C.RUIN_T)) for b, _ in ru for w in b['ruin']['walls']]
    for w in L['walls']:
        q, s = C.resample(w['line'], 12); ok = np.ones(len(q), bool)
        for g in w.get('gaps', []): a, _ = C.arc_at(w['line'], g); ok &= np.abs(s - a) > g[2] / 2
        solid += [q[r] for r in np.split(np.arange(len(q)), np.flatnonzero(np.diff(ok.astype(int))) + 1) if ok[r[0]] and len(r) > 1]
    for b, p in ru:
        a, c_ = p.min(0) - 24, p.max(0) + 24; X, Y = W.P[:, 0], W.P[:, 1]; k = np.flatnonzero((X > a[0]) & (X < c_[0]) & (Y > a[1]) & (Y < c_[1]) & (W.layer == 0)); ins = C.inside(X[k], Y[k], p); edge = C.line_dist(X[k], Y[k], p, True)[0] < 30; kk = k[ins & edge & np.isfinite(e.tmin[k]) & np.isfinite(d[k])]; H = np.zeros((W.ny, W.nx), bool); H[((Y[kk] - R.y0) / 16).astype(int), ((X[kk] - R.x0) / 16).astype(int)] = True
        l2, nc = ndi.label(H, np.ones((3, 3))); doors = sum(int((l2 == i).sum()) >= 2 for i in range(1, nc + 1)); inn = k[ins & np.isfinite(e.tmin[k])]; z0 = R.bz[[x['id'] for x in L['buildings']].index(b['id'])]; top = float((W.P[inn, 2] - z0).max()) if len(inn) else 0; w_ = []
        if doors < 2 and not b['ruin'].get('closed'): w_.append('%d way(s) in' % doors)
        want = max([float(r['h']) for r in b['ruin'].get('rubble', [])] + [0])
        if top < want - 2: w_.append('rubble of %d cannot be climbed, a man reaches %d' % (want, top))
        for w in b['ruin']['walls']:
            for v in (np.array(w['line'][0], float), np.array(w['line'][-1], float)):
                o_ = np.array(w['line'][-1] if v is not None and np.allclose(v, w['line'][0]) else w['line'][0], float) - v; o_ /= max(1, np.hypot(*o_)); t = 1e9          # a wall met along the piece itself is a corner, not a slit
                for l, t_ in [(l, t_) for i_, l, h_, t_ in walls if not (l.shape == np.array(w['line']).shape and np.allclose(l, np.array(w['line'], float)))] + [(l, 20) for l in solid]:
                    q, _s = C.resample(l, 4); d_ = q - v; j = int(np.hypot(*d_.T).argmin()); r_ = float(np.hypot(*d_[j]))
                    if r_ - t_ / 2 <= 1.5 or d_[j] @ o_ < .5 * r_: t = min(t, r_ - t_ / 2)
                if 1.5 < t < 40: w_.append('slit of %d u at %s' % (t, P2(v)))
        out[b['id']] = dict(ways_in=doors, highest_stand=int(top), highest_wall=int(max([w['h'] for w in b['ruin']['walls']] + [0])), walls_u=int(sum(np.hypot(*np.diff(np.array(w['line'], float), axis=0).T).sum() for w in b['ruin']['walls'])))
        if w_: bad.append(dict(ruin=b['id'], faults=w_))
    m['ruins'] = out; e.check('ruins', bool(out) and not bad, len(bad), '%d ruins' % len(out), bad)
    st = {s: [b['id'] for b in L['buildings'] if b.get('state', 'whole') == s] for s in ('whole', 'damaged', 'ruin')}; full = len(st['whole']) + len(st['damaged']); m['house_states'] = {k: len(v) for k, v in st.items()}; m['house_states'].update(before=HOUSES_BEFORE, enterable=sum(bool(b.get('enter')) for b in L['buildings']), lists=st)
    e.check('full_houses', full <= e.lim('full_houses') * HOUSES_BEFORE + .01, round(full / HOUSES_BEFORE, 3), '%d whole, %d damaged, %d ruins; %d open to players' % (len(st['whole']), len(st['damaged']), len(st['ruin']), m['house_states']['enterable']))
    r = next((r for r in L['tank_routes'] if r.get('loop')), None)
    if r:
        q, s = C.resample(r['line'] + [r['line'][0]], 24); g = np.gradient(q, axis=0); g /= np.hypot(*g.T)[:, None]; v = []
        for sg in (1, -1): D = np.arange(130, 420, 8.0); X, Y = (q[:, a:a + 1] + sg * [-g[:, 1:2], g[:, 0:1]][a] * D[None] for a in (0, 1)); v.append(((at(R.lo, X, Y) - at(R.ground, q[:, 0], q[:, 1])[:, None]).max(1) >= 100).mean())
        m['ring_front'] = [round(float(x), 3) for x in v]; e.check('town_shape', min(v) >= e.lim('town_shape'), m['ring_front'], 'left and right of the loop')
