"""The way from the last ladder to the wood and the wood itself (24 Dec 2026), as two guarded delta patches; the design is tools/woods_plan.py.
usage: python tools/patch_woods.py --in V --out V [--targets T] [--report R]                 chain stage 5w_woods, after 5_world_3 and before 5s_smooth
       python tools/patch_woods.py --in V --out V [--targets T] [--report R] --user          chain stage 9w_woods, right after 9_user
5w_woods  replaces 5t_trail and 8w_screens. Takes out the generated fence, scatter, track pieces, screens and the clip walls of the old 110-u corridor; fills the pits inside the new outline (the giant crater on the
          British side was up to 150 u deep right behind the fence) and digs the planned shell holes; writes the clip walls, wire, screens and set pieces. Heights only: no tile gets other faces.
9w_woods  what skink52 placed to close the gaps. Their fences and rolls of wire are all kept: each takes the place on the new line nearest to where they stood. The rock and the eight player clips in and round the two
          craters go: the craters they closed are filled and walkable.
Level: "simulated" (patch_guard --strict, check_play). AI-generated (Claude) for skink52."""
import math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS, look_lib as L, woods_plan as W      # noqa: E402
import numpy as np                                             # noqa: E402
CLIP = 'materials/tools/toolsplayerclip.vmat'
ROCK = ('cliff_wall001.vmdl', (264, 1612, -144))
BRUSH = [(-434, 1610), (-552, 1610), (-514, 1634), (-348, 1634), (-348, 1586), (-292, 1586), (-318, 1624), (-435, 1675)]      # skink52's clips round the German-side crater
stop = lambda s: sys.exit('patch_woods: TARGET MISMATCH, nothing written: ' + s)
vg = lambda m, n: (m.g(n, b'customVisGroup', b'') or b'').decode()


def world_meshes(m):
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData'); ms = [x.decode().lower() for x in m.g(md, b'materials') or []] if md is not None and md >= 0 else []
        if ms and list(m.g(n, b'origin')) == [0.0, 0.0, 0.0]: yield n, ms


def ground(K, f):
    """the tiles of the wood and the lane take the new heights; on a tile edge a 16-u tile's odd vertices follow the 32-u neighbour's straight edge"""
    m = K.m; cnt = [0, 0, 0.0, 0.0]
    for n, ms in list(world_meshes(m)):
        if vg(m, n) != 'tw_gen' or not all(any(k in x for k in L.GROUND_KEYS) for x in ms): continue
        mi = PS.mesh_info(m, n); P = mi['P'].copy()
        if P[:, 1].max() <= 1090 or P[:, 1].min() >= 2700 or P[:, 0].min() > 2048 or P[:, 0].max() < -2048: continue
        x, y = P[:, 0], P[:, 1]; d = f(x, y); odd = (np.abs(y % 512) < .01) & (np.abs(x % 32 - 16) < .01); d = np.where(odd, (f(x - 16, y) + f(x + 16, y)) / 2, d); ch = np.nonzero(np.abs(d) > .02)[0]
        if not len(ch): continue
        P[ch, 2] += d[ch]; PS.update_positions(m, mi, P, ch); K.T['modify'][str(m.g(n, b'nodeID'))] = dict(i=n, fields=['mesh'], why='ground of the lane and the wood (%d vertices)' % len(ch)); cnt[0] += 1; cnt[1] += len(ch); cnt[2] = max(cnt[2], float(d.max())); cnt[3] = min(cnt[3], float(d.min()))
    return cnt


def clips(K, z):
    """the old corridor's clip walls go; one 8-u wall behind every chord of the outline comes"""
    m = K.m; old = []
    for n, ms in world_meshes(m):
        if vg(m, n) != 'tw_gen' or set(ms) != {CLIP}: continue
        p = np.array(m.mesh_points(n), float)
        if p[:, 1].min() >= 995.5 and p[:, 1].max() < 2600 and abs(p[:, 0]).max() < 1800 and p[:, 2].max() > 90 and len(p) == 8: old.append(n)
    if len(old) != 56: stop('%d old clip walls between the trench end and the wood, expected 56' % len(old))
    src = old[0]; mi = PS.mesh_info(m, src); P0 = mi['P']; c = P0[:, :2].mean(0); q = P0[:, :2] - c; e = np.unique(np.round(q, 2), axis=0)
    if len(e) != 4: stop('the clip wall used as a pattern is not an upright box')
    far = q[np.argmax(np.linalg.norm(q, axis=1))]; o = min((v for v in e if np.linalg.norm(v - far) > .1), key=lambda v: np.linalg.norm(v - far)); u = q @ (far + o); v = q @ (far - o); zs = P0[:, 2] > P0[:, 2].mean(); flip = (far + o)[0] * (far - o)[1] - (far + o)[1] * (far - o)[0] < 0
    for ch in W.CH:
        n, md = PS.clone_mesh_node(m, src, K.nid); mi = PS.mesh_info(m, n); d = (ch['b'] - ch['a']) / ch['L']; out = ch['out']; s = 1 if (d[0] * out[1] - d[1] * out[0] < 0) == flip else -1          # keep the box right way out
        g = [z(*(ch['a'] + (ch['b'] - ch['a']) * t + out * k)) for t in np.linspace(0, 1, 9) for k in (-16, 0, 16)]; N = np.zeros_like(P0)
        for i in range(8): t = 1 if u[i] > 0 else -1; k = 8.0 if v[i] * s > 0 else 0.0; N[i, :2] = ch['mid'] + d * t * (ch['L'] / 2 + 3) + out * k; N[i, 2] = max(g) + 128 if zs[i] else min(g) - 80
        PS.update_positions(m, mi, N, range(8)); K.T['add'].append(dict(type='CMapMesh', why='clip wall behind the wire'))
    for n in old: K.remove(n, 'clip wall of the old 110-u corridor / clearing')
    return len(old), len(W.CH)


def build(K):
    m = K.m; G = L.ground(m); W.deep(G['grid']); own = L.Owner(); us = lambda p: own.users(p['model'], p['vg'], p['o']); rows = L.prop_rows(m); H, N = W.heights(G['z']); f = W.lift(H, N); z = lambda x, y: G['z'](x, y) + float(f(x, y))
    P = W.plan(L, L.user_rows(rows), z, us); cnt = ground(K, f); cl = clips(K, z); set_ = 0; warn = []
    if not 14 <= cnt[0] <= 40: stop('%d ground meshes changed, expected about 17' % cnt[0])
    gone = {p['e'] for p, _ in P['gone'] if p.get('e') is not None}
    for p, w in P['gone']:
        if p.get('e') is not None: K.remove(p['e'], w)
    for p in rows:          # what stays on changed ground goes up or down with it
        d = float(f(p['o'][0], p['o'][1]))
        if p['e'] in gone or abs(d) < .5: continue
        if us(p):
            if W.short(p) not in W.FENCE and not (p['model'].endswith(ROCK[0]) and math.dist(p['o'], ROCK[1]) < 80): warn.append('%s of skink52 at %s: the ground under it changed by %.0f' % (W.short(p), [round(v) for v in p['o']], d))
            continue
        K.place(p['e'], [p['o'][0], p['o'][1], p['o'][2] + d], None, 'stands on ground that changed'); set_ += 1
    for q in P['add']:
        kv = dict(solid=q['solid'], bakelighting='0', disableshadows='1' if q['solid'] == '0' and 'fence' in q['model'] else '0')
        if q.get('tint'): kv['rendercolor'] = q['tint']
        if q.get('fade'): kv['fademindist'], kv['fademaxdist'] = (str(v) for v in q['fade'])
        K.prop(q['model'], q['o'], q['a'], q['vg'], q['why'], scale=q['s'], **kv)
    ns = 0
    for e in m.entities():          # the nav seeds of the wood: a box that no longer cuts the ground finds none
        if m.cls(e) != 'func_nav_markup' or (m.P(e, 'targetname', '') or ''): continue
        for c in m.children(e):
            if m.type(c) != b'CMapMesh': continue
            mi = PS.mesh_info(m, c); q = mi['P'] + np.array(m.g(c, b'origin') or [0, 0, 0], float); x, y = q[:, :2].mean(0); d = float(f(x, y))
            if abs(d) < 1.5 or not W.inside(x, y, 0): continue
            NP = mi['P'].copy(); NP[:, 2] += d; PS.update_positions(m, mi, NP, range(len(NP))); K.T['modify'][str(m.g(c, b'nodeID'))] = dict(i=c, fields=['mesh'], why='nav seed on the new ground'); ns += 1
    K.rep.update(removed=[dict(model=W.short(p), at=[round(v) for v in p['o']], why=w) for p, w in P['gone']], placed=[dict(model=W.short(q), at=[round(v, 1) for v in q['o']], angles=[round(v, 1) for v in q['a']], solid=q['solid'], why=q['why'], moved=q.get('moved')) for q in P['add']], left_out=P['left'], warnings=warn, ground=dict(meshes=cnt[0], vertices=cnt[1], raised=cnt[2], lowered=cnt[3]), clips=cl, seeds=ns)
    for r in P['left']: print('  LEFT OUT %s' % r)
    for w in warn: print('  WARNING ' + w)
    K.save('ground: %d meshes, %d vertices, up to %.0f u up and %.0f u down; %d clip walls -> %d; %d pieces out, %d in, %d set on the new ground, %d left out' % (cnt[0], cnt[1], cnt[2], -cnt[3], cl[0], cl[1], len(P['gone']), len(P['add']), set_, len(P['left'])))


def user(K):
    m = K.m; G = L.ground(m); own = L.Owner(); rows = L.prop_rows(m); us = lambda p: own.users(p['model'], p['vg'], p['o'])
    mv = W.user_wire([p for p in rows if us(p)], G['z'])[0]; out = []
    if not 20 <= len(mv) <= 40: stop('%d fences and rolls of wire of skink52 found, expected about 26' % len(mv))
    for p, q in mv: K.place(p['e'], q['o'], q['a'], 'wire of skink52, moved onto the new line'); out.append('%s %s -> %s' % (W.short(p), [round(v) for v in p['o']], [round(v) for v in q['o']]))
    rock = [p for p in rows if p['model'].endswith(ROCK[0]) and math.dist(p['o'], ROCK[1]) < 80]; br = [e for e in m.entities() if m.cls(e) == 'func_brush' and any(math.dist(m.origin(e)[:2], b) < 12 for b in BRUSH) and all(x == CLIP for c in m.children(e) if m.type(c) == b'CMapMesh' for x in [v.decode().lower() for v in m.g(m.g(c, b'meshData'), b'materials')])]
    if len(rock) != 1 or len(br) != 8: stop('%d rocks and %d player clips of skink52 at the craters, expected 1 and 8 (moved or removed in Hammer? then change ROCK / BRUSH here)' % (len(rock), len(br)))
    K.remove(rock[0]['e'], 'the crater it closed is filled')
    for e in br:
        for c in m.children(e): K.T['remove'][str(m.g(c, b'nodeID'))] = dict(i=c, why='mesh of a player clip that goes')
        K.remove(e, 'the crater it closed is filled')
    K.rep.update(moved=out, removed=['%s at %s' % (ROCK[0], ROCK[1])] + ['player clip at %s' % (b,) for b in BRUSH])
    for l in out: print('  ' + l)
    K.save('%d fences and rolls of wire of skink52 moved onto the new line, their rock and 8 player clips taken out' % len(mv))


if __name__ == '__main__':
    a = L.args(__doc__, ('--user', dict(action='store_true'))); K = L.Patch(a, 'patch_woods', PS.V, PS.dmx, PS.safepath); (user if a.user else build)(K)

# 24 Dec 2026, evening: woods_plan.py changed (outward side of the chords, log breastworks in the lane, bushes at the gun pits)
