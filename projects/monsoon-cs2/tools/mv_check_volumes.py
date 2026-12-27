"""Do the light probe boxes and exposure volumes of the tunnels and rooms stay inside them?  AI-generated (Claude) for skink52.

Why (playtest 14, 26 Dec 2026: "a really dark shadow spot" at the US base's west edge): the probe volume of the CT tunnel's first piece
(tunnel_probe_ct, level 2) had no room under the falling ground at the mouth, so tunnel_probes fell back to a box up to its highest roof:
z 355..701 over ground at 612. It flood-fills from an origin down in the tunnel, so its probes above the ground baked the tunnel's
darkness (0.007 against 0.187 of the volume it covers, sun fully shadowed), and everything lit by probes there (hands, guns, players,
grass) went black in full sun. The lightmap of the ground was right.

usage: python mv_check_volumes.py <map.vmap> [--baked <map.vpk>] [--all] [--boxes tunnels.json]
  Reads the .vmap, writes nothing to it. Exit 1 on any violation. About 10 s; processor only.
1 tunnel probe volumes (tunnel_probe*): no open ground (the topmost terrain, tunnel cut-outs included) inside the box with a standing
  man (TALL u) on it: the box must not reach the span from his feet to his head.
2 exposure volumes: the same for every post_processing_volume that is not the master, but on natural ground only: they begin in the
  open cut of a mouth on purpose (overhaul 5 Q2: no dark second at the lip), so ground dug more than DUG u under layout.height is let
  off. One that names an underwater .vpost is let off where a func_water covers the point.
  1 and 2 look at the play space (PLAY_X), not at the scenery past it.
3 room probe volumes (room_probe_*): the box ends at the bounds of its building, sideways (the bounds from out/props.json; TOL u).
  A temple library has no model of its own: its half size is mv_temple's 110.
4 level: an indoor volume is over the outdoor ones (indoor_outdoor_level 2), so 1-3 matter; any OTHER volume of level 2 fails until it
  is known here.
--baked: after a light bake, reads the probe atlas out of the .vpk and checks the light itself: at every open point (32 u apart, 40 u up,
  ground with no stone over it) the volume that wins must not carry under DARK of the light of the volume under it. Exit 1 when
  it is an indoor volume; an outdoor one is only listed (`look`: on 26 Dec all of those stood under a prop's roof: school, bridge, tent).
--boxes: tunnel boxes from a JSON file {"probe": [[lo, hi], ...], "post": [...] or none} (mv_places.tunnel_boxes) instead of the map's.
"""
import glob, json, math, os, re, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import vmap_digest as VD

TALL, TOL, STEP, DARK, LIB_H, DUG, PLAY_X = 72.0, 0.5, 8.0, 0.25, 110.0, 8.0, 6500.0
ROOMS = ('hooch_a', 'hooch_b', 'hooch_c', 'bunker_large', 'bunker_small', 'french_bunker')          # make_map.ROOM_MODELS
S2V = 'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe'
NOT_SOLID = ('materials/tools/', 'overlay', 'decal', '/water/', '/fx/', 'crane_wires')


class Map:
    """entities (class, keys, origin, angles, their mesh boxes and triangles) and the world's drawn triangles"""
    def __init__(s, path):
        E = s.E = list(VD.elements(path)); s.c = {}
        par = {}
        for i, e in enumerate(E):
            for k, ty, v in e[3]:
                if k == b'children' and ty == 33:
                    for j in v: par[j] = i
        s.ents = []; ground = []; solid = []
        for i, e in enumerate(E):
            if e[0] == b'CMapEntity':
                a = s.at(i); kv = {k: v.decode('utf-8', 'replace') if isinstance(v, bytes) else v for k, v in s.at(a['entity_properties']).items()}
                x = dict(cls=kv.get('classname', ''), kv=kv, o=s.f3(a['origin'])[0], a=s.f3(a['angles'])[0], s=s.f3(a['scales'])[0], tri=None)
                if x['cls'] in ('post_processing_volume', 'func_water'):
                    m = [s.mesh(j)[0] for j in a['children'] if E[j][0] == b'CMapMesh']; x['tri'] = np.concatenate(m) if m else None
                s.ents.append(x)
            elif e[0] == b'CMapMesh' and E[par.get(i, 0)][0] != b'CMapEntity':
                T, mi, mats = s.mesh(i); g = np.array(['/mv/ground/' in m for m in mats]); d = np.array([not any(q in m for q in NOT_SOLID) for m in mats])
                if g.any(): ground.append(T[g[mi]])
                if (d & ~g).any(): solid.append(T[(d & ~g)[mi]])
        s.ground, s.solid = np.concatenate(ground), np.concatenate(solid)

    def at(s, i):
        if i not in s.c: s.c[i] = {k.decode(): v for k, _, v in s.E[i][3]}
        return s.c[i]

    @staticmethod
    def f3(v): return np.frombuffer(v, '<f4').reshape(-1, 3).astype(float)

    def mesh(s, i):
        """(triangles n x 3 x 3 in the world, material index of each, materials)"""
        a = s.at(i); m = s.at(a['meshData']); n4 = lambda v: np.frombuffer(v, '<i4')
        if np.abs(s.f3(a['angles'])).max() > 1e-4 or np.abs(s.f3(a['scales']) - 1).max() > 1e-4: raise ValueError('a turned or scaled mesh: not read')
        P = next(s.f3(s.at(j)['data']) for j in s.at(m['vertexData'])['streams'] if s.E[j][1].startswith(b'position'))[n4(m['vertexDataIndices'])]
        nx, vi, fe = n4(m['edgeNextIndices']), n4(m['edgeVertexIndices']), n4(m['faceEdgeIndices']); e0 = fe; ids = np.arange(len(fe)); e1 = nx[e0]; T = []; F = []
        while len(e0):                                       # fan every face, one step at a time
            e2 = nx[e1]; k = e2 != e0; T.append(np.c_[vi[e0[k]], vi[e1[k]], vi[e2[k]]]); F.append(ids[k]); e0, e1, ids = e0[k], e2[k], ids[k]
        T, F = np.concatenate(T), np.concatenate(F); mi = np.zeros(len(fe), int)
        for j in s.at(m['faceData'])['streams']:
            if s.E[j][1].startswith(b'materialindex'): mi = n4(s.at(j)['data'])[n4(m['faceDataIndices'])]
        return P[T] + s.f3(a['origin'])[0], mi[F], [x.decode() for x in m['materials']]


def top(T, x0, y0, nx, ny, st):
    """the highest surface of triangles T over each point of a grid, -1e9 where there is none (ny, nx)"""
    Z = np.full((ny, nx), -1e9); lo, hi = T.min(1), T.max(1)
    i0 = np.maximum(np.ceil((lo[:, 0] - x0) / st), 0).astype(int); i1 = np.minimum(np.floor((hi[:, 0] - x0) / st), nx - 1).astype(int)
    j0 = np.maximum(np.ceil((lo[:, 1] - y0) / st), 0).astype(int); j1 = np.minimum(np.floor((hi[:, 1] - y0) / st), ny - 1).astype(int)
    for q in np.nonzero((i1 >= i0) & (j1 >= j0))[0]:
        a, b, c = T[q]; den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-6: continue
        X = x0 + st * np.arange(i0[q], i1[q] + 1)[None]; Y = y0 + st * np.arange(j0[q], j1[q] + 1)[:, None]
        u = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den; v = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den; w = 1 - u - v
        s = Z[j0[q]:j1[q] + 1, i0[q]:i1[q] + 1]; np.maximum(s, np.where((u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6), u * a[2] + v * b[2] + w * c[2], -1e9), out=s)
    return Z


def standing(M, lo, hi, water=False, dug=False):
    """open ground points inside the box's plan where a man standing on them is in the box -> (count, area in u2, worst reach over the
    ground, its point, the lowest open ground minus the box's top)"""
    st = STEP if max(hi[0] - lo[0], hi[1] - lo[1]) < 1500 else 32.0
    if water: lo, hi = lo + [st / 2, st / 2, 0], hi - [st / 2, st / 2, 0]                         # the water ends at the map's edge, as the box does
    nx, ny = int((hi[0] - lo[0]) / st) + 1, int((hi[1] - lo[1]) / st) + 1; Z = top(M.ground, lo[0], lo[1], nx, ny, st)
    X, Y = np.meshgrid(lo[0] + st * np.arange(nx), lo[1] + st * np.arange(ny)); ok = Z > -1e8; bad = ok & (Z < hi[2]) & (Z + TALL > lo[2])
    ok &= np.abs(X) < PLAY_X
    if dug and ok.any():
        import layout as L
        ok &= Z > np.asarray(L.height(X, Y), float) - DUG
    bad &= ok
    if water and bad.any():
        for e in M.ents:
            if e['cls'] == 'func_water' and e['tri'] is not None: bad &= ~(top(e['tri'], lo[0], lo[1], nx, ny, st) > Z)
    n = int(bad.sum()); under = float(Z[ok].min() - hi[2]) if ok.any() else float('nan')
    if not n: return 0, 0, 0.0, None, under
    k = np.argmin(np.where(bad, Z, 1e9)); return n, int(n * st * st), float(hi[2] - Z.flat[k]), (round(X.flat[k]), round(Y.flat[k]), round(Z.flat[k])), under


def num(v): return np.array([float(q) for q in v.split()])


def volumes(M):
    P = []; Q = []
    for e in M.ents:
        if e['cls'] in ('env_combined_light_probe_volume', 'env_light_probe_volume'):
            P.append(dict(name=e['kv'].get('targetname', ''), lvl=int(float(e['kv'].get('indoor_outdoor_level') or 0)), o=e['o'], yaw=e['a'][1], mn=num(e['kv']['box_mins']), mx=num(e['kv']['box_maxs'])))
        elif e['cls'] == 'post_processing_volume' and e['kv'].get('master', '0') != '1':
            if e['tri'] is None: Q.append(dict(name='no mesh', post=e['kv'].get('postprocessing', ''), lo=None, hi=None)); continue
            p = e['tri'].reshape(-1, 3); Q.append(dict(name='post %d %d %d' % tuple(np.round((p.min(0) + p.max(0)) / 2)), post=e['kv'].get('postprocessing', ''), lo=p.min(0), hi=p.max(0)))
    return P, Q


def room_reach(M, v, props):
    """how far a room volume passes its building's bounds sideways (u), and the building"""
    c = v['o'][:2] + rot(((v['mn'] + v['mx']) / 2)[:2], v['yaw']); half = (v['mx'] - v['mn'])[:2] / 2; best = None
    for e in M.ents:
        m = e['kv'].get('model', '').split('/')[-1][:-5]
        if m not in ROOMS or not e['cls'].startswith('prop'): continue
        mn, mx = np.array(props[m]['mins'], float) * e['s'], np.array(props[m]['maxs'], float) * e['s']; pc = e['o'][:2] + rot(((mn + mx) / 2)[:2], e['a'][1]); d = float(np.hypot(*(pc - c)))
        if abs((e['a'][1] - v['yaw'] + 180) % 360 - 180) < 1 and (best is None or d < best[0]): best = (d, m, (mx - mn)[:2] / 2)
    if best is None or best[0] > 48.0: return float((half - LIB_H).max()), 'temple library'
    return float((half - best[2]).max() + (best[0] if best[0] > 1.0 else 0.0)), best[1]


def rot(p, yaw):
    a = math.radians(yaw); return np.array([p[0] * math.cos(a) - p[1] * math.sin(a), p[0] * math.sin(a) + p[1] * math.cos(a)])


def check(M, props, boxes=None, all_=False):
    P, Q = volumes(M); bad = []; seen = [0, 0, 0]
    tun = [(v['name'], v['o'] + v['mn'], v['o'] + v['mx']) for v in P if v['name'].startswith('tunnel_probe')]
    post = [(v['name'], v['lo'], v['hi'], v['post']) for v in Q]
    if boxes:
        tun = [('new tunnel box %d' % k, np.array(b[0]), np.array(b[1])) for k, b in enumerate(boxes['probe'])]
        if boxes.get('post') is not None: post = [p for p in post if 'underwater' in p[3]] + [('new exposure box %d' % k, np.array(b[0]), np.array(b[1]), '') for k, b in enumerate(boxes['post'])]
    for i, (rows, what) in enumerate(((tun, 'probe'), (post, 'exposure'))):
        for r in rows:
            seen[i] += 1
            if r[1] is None: bad.append(r[0]); print('  FAIL %s: no mesh, the compiler drops it' % r[0]); continue
            n, area, reach, at, under = standing(M, r[1], r[2], len(r) > 3 and 'underwater' in r[3], i == 1)
            if n: bad.append(r[0])
            if n or all_: print('  %s %-8s %-24s z %4.0f..%4.0f  %s' % ('FAIL' if n else 'ok  ', what, r[0], r[1][2], r[2][2], 'stands %.0f u over open ground at %s; %d u2 of open ground inside' % (reach, at, area)
                                                                       if n else 'top %.0f u under the lowest open ground' % under))
    for v in P:
        if v['name'].startswith('room_probe'):
            seen[2] += 1; d, m = room_reach(M, v, props)
            if d > TOL: bad.append(v['name'])
            if d > TOL or all_: print('  %s room     %-24s %s: passes its walls by %.1f u' % ('FAIL' if d > TOL else 'ok  ', v['name'], m, d))
        elif v['lvl'] >= 2 and not v['name'].startswith(('tunnel_probe', 'lobby_probe')): bad.append(v['name']); print('  FAIL %s: an indoor volume (level %d) this check does not know' % (v['name'], v['lvl']))
    print('volumes: %d tunnel probe boxes, %d exposure volumes, %d rooms: %d outside their room' % (*seen, len(bad))); return bad


def baked(M, vpk, all_=False):
    """the light of the winning volume against the volume under it, from the baked atlas (cell layout: tools/probebake.py)"""
    sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
    if not os.path.isfile(os.path.join(HERE, '..', '..', '..', 'tools', 'probebake.py')): sys.path.insert(0, 'C:/source1/cs2mapping/tools')
    import probebake as PB
    name = os.path.basename(glob.glob(vpk)[0]); tmp = tempfile.mkdtemp(prefix='mv_volumes_')
    subprocess.run([S2V, '-i', vpk, '-f', 'maps/mg_monsoon/lightmaps/env_light_probe_volume_atlas,maps/mg_monsoon/entities/default_ents', '-o', tmp, '-d', '-q'], check=True, capture_output=True)
    D = os.path.join(tmp, 'maps', 'mg_monsoon'); f = sorted(q for q in glob.glob(os.path.join(D, 'lightmaps', '*atlas_z*.exr'))); nz = len(f) // 6
    A = np.stack([sum(w * e[c] for c, w in zip('RGB', (.2126, .7152, .0722))) for e in (PB.read_exr(q) for q in f)]).reshape(6, nz, *PB.read_exr(f[0])['R'].shape).mean(0)
    V = []; vec = lambda t: np.array([float(q) for q in re.findall(r'-?\d+\.?\d*(?:e[+-]?\d+)?', t)])
    for b in open(os.path.join(D, 'entities', 'default_ents.vents'), encoding='utf-8', errors='replace').read().split('===='):
        if '"env_combined_light_probe_volume"' not in b: continue
        g = lambda k: re.search(r'\n%s\s+(.+)' % k, b).group(1).strip().strip('"').replace('[PR#]', '')
        V.append(dict(name=g('targetname'), lvl=int(g('indoor_outdoor_level')), o=vec(g('origin')), yaw=vec(g('angles'))[1], mn=vec(g('box_mins')), mx=vec(g('box_maxs')),
                      n=np.array([int(g('light_probe_size_' + c)) for c in 'xyz']), at=np.array([int(g('light_probe_atlas_' + c)) for c in 'xYZ'])))
    V.sort(key=lambda v: -v['lvl']); st = 32.0; nx, ny = 401, 213; Z = top(M.ground, -6400.0, -3400.0, nx, ny, st); S = top(M.solid, -6400.0, -3400.0, nx, ny, st)
    X, Y = np.meshgrid(-6400 + st * np.arange(nx), -3400 + st * np.arange(ny)); k = (Z > -1e8) & (S < Z); P = np.c_[X[k], Y[k], Z[k] + 40.0]
    inroom = np.zeros(len(P), bool); L = np.full((2, len(P)), np.nan); who = np.full(len(P), -1); cnt = np.zeros(len(P), int)
    for q, v in enumerate(V):
        a = math.radians(-v['yaw']); d = P - v['o']; d = np.c_[d[:, 0] * math.cos(a) - d[:, 1] * math.sin(a), d[:, 0] * math.sin(a) + d[:, 1] * math.cos(a), d[:, 2]]
        i = ((d >= v['mn']) & (d <= v['mx'])).all(1); c = np.clip(((d - v['mn']) / (v['mx'] - v['mn']) * v['n']).astype(int), 0, v['n'] - 1) + v['at']; l = A[c[:, 2], c[:, 1], c[:, 0]]
        if v['name'].startswith('room_probe'): inroom |= i
        for r in (0, 1): w = i & (cnt == r); L[r][w] = l[w]
        who[i & (cnt == 0)] = q; cnt += i
    ok = ~inroom & (cnt > 1); dark = ok & (L[0] < DARK * L[1]); bad = 0
    for q, v in enumerate(V):
        w = dark & (who == q); n = int(w.sum())
        if n: bad += n if v['lvl'] >= 2 else 0; j = np.argmin(np.where(w, L[0], 9)); print('  ' + ('DARK' if v['lvl'] >= 2 else 'look') + ' %-24s %4d of %d open points (%d u2), e.g. %s: light %.3f, the volume under it %.3f' % (v['name'], n, (ok & (who == q)).sum(), n * st * st, tuple(int(c) for c in P[j].round()), L[0][j], L[1][j]))
    print('baked light (%s): %d open points in two or more volumes, %d too dark in an indoor volume' % (name, ok.sum(), bad)); return bad


def main():
    a = sys.argv[1:]; opt = {k: a[a.index(k) + 1] for k in ('--baked', '--boxes') if k in a}; M = Map(a[0]); props = json.load(open(os.path.join(HERE, '..', 'out', 'props.json')))
    r = len(check(M, props, json.load(open(opt['--boxes'])) if '--boxes' in opt else None, '--all' in a))
    if '--baked' in opt: r += baked(M, opt['--baked'], '--all' in a)
    return 1 if r else 0


if __name__ == '__main__':
    sys.exit(main())
