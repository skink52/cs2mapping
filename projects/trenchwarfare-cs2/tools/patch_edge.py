"""Chain stage 8e_edge, after 8t_kit / 8r_room and before 9_user (24 Dec 2026): the battlefield, the airfields and the sky go on past the edge of play.
usage: python tools/patch_edge.py --in V --out V [--targets T] [--report R] [--no-sky]        then tools/patch_guard.py <in> <out> <targets> --strict
 1 scatter   wire belts, heaps of planks, stakes, bags and iron, limbers, wrecks, stumps and splintered timber from y -1100 to the southern terrain edge and from y 2600 to the northern one, thinning out; tools/patch_extend_sky.py
             carries it on in the 3D skybox. No collision, no shadows, no fades (few triangles instead: the far levels have 100 to 500), probe lit. Scorched shell holes in the ones the south extension dug and on the wood's floor
 2 strips    one dirt landing strip a side (tools/edge_plan.py STRIP) from beside the parked machines to the southern terrain edge, |y| parallel to the trenches, cut from the ground's own faces .75 u up; the generated trees on them go;
             markers, flares, a wind sock, drums, a roller, a filled-in shell hole each. The British one is broad, rolled, with whitewashed boards, the German one narrower, rutted, with pennants. Nothing over 12 u stands in |y| < 900 before the
             parked machines
 3 sky       the sky brush goes out from +-7424 x +-6400 x 6400 to +-10240 x +-9472 x 7680 and the big visibility hint with it, so that aircraft may fly further (D:/work/twpt/edge/AIR_LIMITS.md); --no-sky leaves both
skink52's objects are never changed: a tree of theirs on a strip stops the stage. Needs out/step43 staged (tools/build_step43.py). Seeded. AI-generated (Claude) for skink52."""
import collections, math, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import patch_seams as PS                      # noqa: E402  the chain's mesh writer; puts the repo's vmapedit / dmx first
import numpy as np                            # noqa: E402
from scipy import ndimage as nd               # noqa: E402
import look_lib as L, edge_plan as EP, ext2, patch_dress as D      # noqa: E402  patch_dress last: it takes this folder off the path
V, dmx, safepath, LY, TW = PS.V, PS.dmx, PS.safepath, EP.LY, EP.TW
VG = 'tw_edge'; NEW_SKY = (10240., 9472., 7680.); OLD_SKY = (7424., 6400., 6400.); LIFT = .75
BARREL = ['models/generic/barrel_kit_01/barrel_0%d_a.vmdl' % k for k in (1, 2, 3)]
Z_EDGE_S, Z_EDGE_N = -6060., 6060.


def main():
    a = L.args(__doc__, ('--no-sky', dict(action='store_true', help='leave the sky brush as it is'))); K = L.Patch(a, 'patch_edge', V, dmx, safepath); m, T, own = K.m, K.T, L.Owner(); R = np.random.RandomState(4311); L.BOUNDS.update(EP.BOX)
    stop = lambda s: sys.exit('patch_edge: %s: nothing written' % s)
    rows = L.prop_rows(m)
    if any(r['vg'] == VG for r in rows): stop('the stage has already run on this map')
    miss = [n for n in ('te_belt', 'te_belt_b', 'te_litter_a', 'te_litter_b', 'te_litter_c', 'te_limber', 'te_sock_gb', 'te_sock_de', 'te_mark_gb', 'te_mark_de', 'te_flare', 'te_roller') if not L.find(TW(n))] + [q for q in ('gb', 'gb_end', 'de', 'de_end', 'fill') if not L.find(EP.MAT % q)]
    if miss: stop('not staged, run tools/build_step43.py: %s' % miss)
    # ---------------- the strips' trees go
    G = L.ground(m); gone = []; keep = []
    for r in rows:
        x, y, z = r['o']; b = r['model'].split('/')[-1]; veg = '/foliage/' in r['model'] or 'tree' in b or 'stump' in b or 'log_' in b
        if EP.in_strip(x, y, 40. if 'tree' in b else 0.) and z > -120 and veg and '/ground/' not in r['model']:
            if own.users(r['model'], r['vg'], r['o']): stop('%s at %s on a strip is skink52\'s' % (b, [round(v) for v in r['o']]))
            gone.append(r); continue
        keep.append(r)
    for r in gone: K.remove(r['e'], 'stood on an airfield strip')
    rows = keep; room = L.Room([r for r in L.user_rows([{k: v for k, v in r.items() if k != 'e'} for r in rows]) if L.bounds(r['model'])]); XY = np.array([r['o'][:2] for r in rows]); tall = np.array(['tree' in r['model'] for r in rows]); line = [r['o'][:2] for r in rows if 'telepole' in r['model']]
    south = {s: ext2.trench_rects(s, EP.EDGE - 700)[0] for s in (1, -1)}
    def trench(x, y): d = float(LY.trench_dist(np.array([abs(x)]), np.array([y]))[0][0]) if y > -1100 else 1e9; return min(d, float(ext2.dist(south[1 if x > 0 else -1], np.array([abs(x)]), np.array([y]))[0][0])) if y < -900 else d
    # ponds: the drawn water, so that nothing lies in or over it
    W = []
    for n in range(len(m.E)):
        if m.E[n]['type'] == b'CMapMesh' and any(b'water' in x for x in (m.g(m.g(n, b'meshData'), b'materials') or [])): P = PS.mesh_info(m, n)['P'] + np.array(m.g(n, b'origin')); W.append((P[:, 0].min(), P[:, 1].min(), P[:, 0].max(), P[:, 1].max()))
    W = np.array(W); wet = lambda x, y, r: bool(((W[:, 0] - r < x) & (x < W[:, 2] + r) & (W[:, 1] - r < y) & (y < W[:, 3] + r)).any())
    count = collections.Counter(); tri = 0
    def put(n, x, y, yaw, why, k=1., sink=1.0, pad=6., seat=True, lean=9., force=False, tilt=0., **kv):
        """on the ground, clear of everything -> bool"""
        mo = n if n.endswith('.vmdl') else TW(n); p = dict(model=mo, o=[x, y, G['z'](x, y)], a=[0., yaw, 0.], s=[k, k, k], solid='0')
        lo = L.bounds(mo)[0][2] if L.bounds(mo) else 0.; under = -lo * k if -20 < lo < 0 else 0.      # roots, feet: what is modelled below the origin belongs in the earth
        q = L.seat(G, p, 12., sink + under, lean) if seat else dict(p, o=[x, y, p['o'][2] - sink])
        if seat and q['rough'] > (14 if n.startswith('te_') else 20): return False
        if tilt: q['a'] = [q['a'][0] + R.uniform(-tilt, tilt), q['a'][1], q['a'][2] + R.uniform(-tilt, tilt)]
        if not force and room.hits(q, pad): return False
        K.prop(mo, q['o'], q['a'], VG, why, (k, k, k), **kv); room.add(q); count[n.split('/')[-1]] += 1; return True
    # ---------------- strips: ground sheet, markers
    faces, normals = [], []
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh' or (m.g(n, b'customVisGroup') or b'') != b'tw_gen': continue
        ms = m.g(m.g(n, b'meshData'), b'materials') or []
        if len(ms) != 1 or not any(k in ms[0].decode().lower() for k in L.GROUND_KEYS): continue
        mi = PS.mesh_info(m, n); P = mi['P']; ax = np.abs(P[:, 0])
        if ax.max() < 4300 or ax.min() > 5400 or P[:, 1].min() > 600: continue
        N = np.array(PS.sdata(m, mi['fst']['normal:0'])[2], float)
        for h0 in mi['fei']:
            v, d, h = [], [], h0
            while True:
                v.append(mi['vdi'][mi['evi'][h]]); d.append(mi['evd'][h]); h = mi['nxt'][h]
                if h == h0: break
            if len(v) == 4 and not D.split02(P[v]): v, d = v[1:] + v[:1], d[1:] + d[:1]
            for i in range(1, len(v) - 1): faces.append(P[[v[0], v[i], v[i + 1]]]); normals.append(N[[d[0], d[i], d[i + 1]]])
    faces, normals = np.array(faces), np.array(normals); src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen'); sheets = []
    def overlay(P, F, U, N, mat, why):
        e, md = PS.clone_mesh_node(m, src, K.nid); D.write_overlay(m, md, P, F, U, mat, N); K.assets.add(mat); T['add'].append(dict(type='CMapMesh', why=why)); sheets.append(dict(why=why, faces=len(F), tris=sum(len(f) - 2 for f in F)))
        for k, t, v in ((b'customVisGroup', dmx.T_STR, b'tw_craters'), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'), (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)): D.setn(m, e, k, t, v)
    for s in (1, -1):
        q = EP.STRIP[s]
        for part, (P, F, U, N) in EP.sheet(faces, normals, s, -6144., q['y1'], LIFT).items(): overlay(P, F, U, N, EP.MAT % (q['side'] + ('_end' if part == 'end' else '')), '%s landing strip' % ('British' if s > 0 else 'German'))
        got = sum(abs(D.area(P[f][:, :2])) for P, F in [(v[0], v[1]) for v in EP.sheet(faces, normals, s, -6144., q['y1'], LIFT).values()] for f in F); want = q['w'] * (q['y1'] + 6144)
        if abs(got / want - 1) > .02: stop('the strip sheet covers %.0f of %.0f square units' % (got, want))
        gb = s > 0; X = lambda y, off: s * (EP.strip_x(y, s) + off)
        # a filled-in shell hole, a little off the middle, with what was used on it at its edge
        cy = -1480. if gb else -2060.; cx = X(cy, 62 if gb else -48); D.CRATER_RIM, r0 = .49, D.CRATER_RIM; P, F, U, N = D.crater_patch((list(zip(faces, normals)), faces[:, :, :2].min(1), faces[:, :, :2].max(1)), cx, cy, 78. if gb else 66., 900 + s, LIFT + .35); D.CRATER_RIM = r0
        overlay(P, F, U, N, EP.MAT % 'fill', 'filled-in shell hole on the strip')
        # the ground's own shell holes under the strip, 12 to 20 u deep: filled in too (review of 24 Dec 2026)
        for i, (hx, hy) in enumerate(((4736, 0), (4741, -1153), (5072, -1759), (4575, -1487)) if gb else ((-4696, -652), (-4978, -902), (-4735, -1280))):
            D.CRATER_RIM, r0 = .49, D.CRATER_RIM; P, F, U, N = D.crater_patch((list(zip(faces, normals)), faces[:, :, :2].min(1), faces[:, :, :2].max(1)), float(hx), float(hy), 70., 920 + 10 * i + s, LIFT + .35); D.CRATER_RIM = r0
            overlay(P, F, U, N, EP.MAT % 'fill', 'filled-in shell hole on the strip')
        put('tl_planks', X(cy - 60, 250 if gb else -232), cy - 60, 70, 'boards for the strip', seat=True); put('tl_bagpile', X(cy + 10, 262 if gb else -240), cy + 10, 130, 'bags for the strip'); put('te_roller', X(cy + 190, 268 if gb else 262), cy + 190, 96 if gb else 250, 'roller') if gb else put('tl_planks', X(cy + 60, -246), cy + 60, 15, 'boards for the strip')
        for y in np.arange(-980. if gb else -940., -6100., -384. if gb else -512.):
            for e in (-1, 1): put('te_mark_gb' if gb else 'te_mark_de', X(y, e * (q['w'] / 2 + 8) + R.uniform(-5, 5)), y + R.uniform(-9, 9), 90 + R.uniform(-7, 7) if gb else R.uniform(-25, 25) + 190, 'strip marker', pad=2.)
        for k, y in enumerate(np.arange(-1160. if gb else -1180., -4600., -768.)):
            for e in (-1, 1): put('te_flare', X(y, e * (q['w'] / 2 - 6)), y, R.uniform(0, 360), 'landing flare', pad=1., sink=.6)
        y0, d0 = (-1010, 392) if gb else (-1130, 392)      # the first free place near the wished one: generated trees stand about
        spot = next(((y0 + a, d0 + b) for a, b in sorted(((a, b) for a in range(-600, 420, 30) for b in range(-50, 81, 26)), key=lambda q: math.hypot(*q)) if not wet(X(y0 + a, d0 + b), y0 + a, 40) and put('te_sock_gb' if gb else 'te_sock_de', X(y0 + a, d0 + b), y0 + a, 205 if gb else 208, 'wind sock', seat=False, sink=0., pad=4.)), None)
        if spot is None: stop('no room for the wind sock')
        dy, dd = spot[0] - y0, spot[1] - d0
        for k, (dx, y) in enumerate(((352, -1240), (378, -1262), (347, -1277), (396, -1231)) if gb else ((346, -1392), (369, -1376), (352, -1418))): any(put(BARREL[k % 3], X(y + dy + v, dx + dd), y + dy + v, 40. * k + v, 'fuel drum', seat=False, sink=.6, pad=0.) for v in range(0, 700, 35))
        put('crate_long' if gb else 'crate_german', X(-1330 if gb else -1470, 366), -1330 if gb else -1470, 24, 'stores by the strip'); put('te_litter_b' if gb else 'te_litter_a', X(-3300 if gb else -3760, 356), -3300 if gb else -3760, 40, 'scrap by the strip')
    # ---------------- shell holes: scorch in the ones the extension dug, and where shells fell in the wood behind the paths
    g = G['grid'][::4, ::4]; hollow = nd.gaussian_filter(g, 9) - nd.gaussian_filter(g, 2.6); mx = nd.maximum_filter(hollow, 11); at = np.argwhere((hollow == mx) & (hollow > 6.0)); C = []
    for j, i in sorted(at.tolist(), key=lambda p: -hollow[p[0], p[1]]):
        x, y = i * 16. - 7416, 6392 - j * 16.
        if y > -1500 or y < -5900 or abs(x) > 3000 or trench(x, y) < 190 or wet(x, y, 30) or any(math.hypot(x - c[0], y - c[1]) < 230 for c in C) or len(C) >= 26: continue
        C.append((x, y, float(R.uniform(66, 100))))
    k = 0
    while k < 4000 and sum(c[1] > 0 for c in C) < 20:
        k += 1; u = R.rand() ** 1.5; x, y, r = R.uniform(-2500, 2500), 2640 + 3300 * u, R.uniform(56, 104)
        if wet(x, y, r) or any(math.hypot(x - c[0], y - c[1]) < 1.2 * (r + c[2]) for c in C) or np.hypot(*(XY[tall] - (x, y)).T).min() < .5 * r: continue
        C.append((x, y, r))
    ground_ = D.ground_faces(m, C)      # battlefield tiles; the wood's floor has the forest blend
    ff = [];
    cells = {}
    for k, (x, y, r) in enumerate(C):
        P, F, U, N = D.crater_patch(ground_, x, y, r, 500 + k, LIFT + .1 * (k % 3))
        if F: cells.setdefault((int(x // 3072), int(y // 2560), k % 3), []).append((P, F, U, N))
    for (i, j, k), it in sorted(cells.items()):
        P, F, U, N, o = [], [], [], [], 0
        for p, f, u, n in it: P.append(p); U.append(u); N += n; F += [[v + o for v in q] for q in f]; o += len(p)
        overlay(np.concatenate(P), F, np.concatenate(U), N, D.CRATER_MATS[k], 'crater scorch past the edge of play, %d holes' % len(it))
    ncr = sum(len(v) for v in cells.values())
    # ---------------- the battlefield thins out: sites by weight, dense at the edge of play
    def scatter(names, n, y0, y1, xr, clear, why, ks=(.92, 1.18), fall=1.7, xmin=0., tries=5000, tr=1., **kw):
        got = t = 0
        while got < n and t < tries:
            t += 1; u = 1 - (1 - R.rand()) ** (1 / fall); y = y0 + (y1 - y0) * u; x = R.uniform(-xr, xr) * (1 - .2 * u)
            if abs(x) < xmin or trench(x, y) < clear * .5 + 46 or wet(x, y, clear * .4) or EP.in_strip(x, y, clear) or 2000 < abs(x) < 2240 and -1500 < y < -850 or any(math.hypot(x - p[0], y - p[1]) < clear * .5 + 24 for p in line) or any(math.hypot(x - q[0], y - q[1]) < clear for q in placed): continue
            if put(names[R.randint(len(names))], x, y, R.uniform(0, 360), why, R.uniform(*ks), **kw): placed.append((x, y)); got += 1
        if got < .7 * n: print('  WARNING: %d of %d placed: %s' % (got, n, why))
        return got
    placed = []; S0, S1, N0, N1 = -1180., Z_EDGE_S, 2660., Z_EDGE_N
    for s in (1, -1):                                 # the belts of the extension carried on: its inner row stops at y -3072
        y = -3072. - 140
        while y > S1:
            x = s * (1235 + ext2.drift(y, s) + R.uniform(-22, 22))
            if R.rand() > .22 and trench(x, y) > 60 and not wet(x, y, 20): put(('te_belt', 'te_belt_b')[int(R.rand() < .38)], x, y, 90 + R.uniform(-6, 6), 'wire belt', sink=2., pad=-6.)
            y -= 262
    scatter(['wreck_tank'], 2, -1700., -4700., 1050, 900., 'wrecked tank', (1, 1), 1.2, sink=7., pad=30., lean=14.); scatter(['wreck_fieldgun'], 3, -1500., -5200., 2500, 700., 'wrecked field gun', (1, 1), 1.2, sink=2., pad=16., lean=14.); scatter(['te_limber'], 6, -1300., S1, 2700, 560., 'broken limber', (1, 1), 1.3, sink=2., pad=12.)
    scatter(['te_belt', 'te_belt_b', 'te_belt_b'], 13, -1400., S1, 1050, 330., 'tangled wire', (.8, 1.), 1.3, sink=2.); scatter(['te_litter_a', 'te_litter_b', 'te_litter_c', 'te_litter_a'], 62, S0, S1, 2750, 170., 'battlefield litter'); scatter(['stump_a', 'stump_b', 'stump_a', 'stump_b', 'log_fallen'], 44, S0, S1, 3000, 130., 'stump', (.85, 1.3), sink=2., tilt=4.)
    scatter(['te_litter_c', 'te_litter_c', 'te_litter_a', 'te_litter_b'], 30, N0, N1, 2700, 190., 'litter in the shelled wood', fall=1.9); scatter(['stump_a', 'stump_b', 'stump_b', 'log_fallen'], 46, N0, N1, 2900, 130., 'stump in the shelled wood', (.85, 1.3), fall=1.9, sink=2., tilt=4.); scatter(['tree_shattered_a', 'tree_shattered_b', 'tree_shattered_c', 'tree_shattered_d'], 26, N0, N1, 2700, 220., 'shell-torn tree', (.85, 1.15), fall=1.9, seat=False, sink=9., tilt=3.); scatter(['te_belt_b'], 7, N0, 4600., 2200, 200., 'old wire in the wood', (.5, .7), fall=1.5, sink=2.); scatter(['te_limber'], 2, N0, 4600., 2400, 350., 'broken limber', (1, 1), 1.5, sink=2., pad=2.)
    scatter(['te_litter_a', 'te_litter_b', 'te_litter_c'], 16, -1300., -5600., 4200, 420., 'litter behind the lines', xmin=2750.)
    # a dense band right behind the edge of play, so that the battlefield does not stop there (review of 24 Dec 2026)
    scatter(['te_litter_a', 'te_litter_b', 'te_litter_c'], 26, -1460., -2900., 1150, 105., 'litter past the edge of play', fall=1.5); scatter(['stump_a', 'stump_b'], 14, -1460., -2900., 1150, 95., 'stump past the edge of play', (.85, 1.3), fall=1.5, sink=2., tilt=4.); scatter(['te_belt', 'te_belt_b'], 6, -1460., -2900., 1150, 220., 'wire past the edge of play', (.8, 1.), fall=1.5, sink=2.)
    # ---------------- the sky
    if not a.no_sky:
        sk = [n for n in m.children(m.world) if m.type(n) == b'CMapMesh' and b'materials/tools/toolsskybox.vmat' in (m.g(m.g(n, b'meshData'), b'materials') or [])]; hint = [e for e in m.entities() if m.cls(e) == 'visibility_hint' and str(m.P(e, 'hintType', '')) == '9']
        if len(sk) != 1 or len(hint) != 1 or any(m.g(sk[0], b'origin')): stop('%d sky brushes and %d big hints, expected one each' % (len(sk), len(hint)))
        mi = PS.mesh_info(m, sk[0]); P = mi['P']
        if [round(v) for v in np.abs(P).max(0)[:2]] != [round(v) for v in OLD_SKY[:2]] or round(P[:, 2].max()) != OLD_SKY[2]: stop('the sky brush is %s' % P.max(0))
        Q = P.copy(); Q[:, 0] = np.sign(P[:, 0]) * NEW_SKY[0]; Q[:, 1] = np.sign(P[:, 1]) * NEW_SKY[1]; Q[:, 2] = np.where(P[:, 2] > 0, NEW_SKY[2], P[:, 2]); PS.sdata(m, mi['vst']['position:0'])[2] = [list(map(float, v)) for v in Q]; K.mod(sk[0], ['mesh'], 'more air for the aircraft')
        lo, hi = (np.array([float(v) for v in m.P(hint[0], k).split()]) for k in ('box_mins', 'box_maxs')); o = np.array(m.origin(hint[0]), float); d = np.array([NEW_SKY[i] - OLD_SKY[i] for i in range(3)]); lo[:2] -= d[:2]; hi[:2] += d[:2]; hi[2] += d[2]
        for k, v in (('box_mins', lo), ('box_maxs', hi)): K.key(hint[0], k, '%g %g %g' % tuple(v), 'the hint covers the larger sky')
        K.rep['sky'] = dict(brush=[Q.min(0).tolist(), Q.max(0).tolist()], hint=[(o + lo).tolist(), (o + hi).tolist()])
    K.rep.update(props=dict(count), trees_removed=len(gone), craters=ncr, sheets=sheets); room = rows = None; G.clear()
    K.save('%d props (%s), %d trees off the strips, %d ground sheets of %d triangles, %d scorched holes%s' % (sum(count.values()), ', '.join('%s %d' % (k.replace('.vmdl', ''), v) for k, v in count.most_common()), len(gone), len(sheets), sum(q['tris'] for q in sheets), ncr, '' if a.no_sky else ', sky brush out to %g x %g x %g' % NEW_SKY))


if __name__ == '__main__': sys.exit(main() or 0)
# 24 Dec 2026, evening: edge_plan.py changed (the British strip starts at y 380)
