"""The skybox half of 5x_extend (its own file, not in the chain: tools/build_step28.py runs it on step 21's skybox): the trench is cut into the ring itself at its true depth (72 u; 4.5 at 1/16), so no second surface lies on the ring.
24 Dec 2026: the battlefield runs on (wire belts, wrecks, heaps, stumps, thinning out over some 8,000 u, a little of it in the north too), the telegraph line goes on both ways from the main map's last posts (tools/edge_plan.py),
and the two airfield strips end in valleys pressed into the ring. The props are tools/p_edge.py's and need out/step43 staged.
usage: python patch_extend_sky.py --in 3dskybox.vmap --out V          then tools/patch_guard.py. Works in world units, writes / 16. AI-generated (Claude) for skink52."""
import argparse, collections, json, math, os, sys, time, zlib
from patch_extend import *
import edge_plan as EP, patch_dress as D          # noqa: E402  patch_dress last
K = 16.0; W0 = 3584.0; Y1 = -5632.0; FINE = -14000.0

def far_rects(s):
    """past the full zig-zag: fire line only, 1024-u legs"""
    y = -14000.0 - 700; out = []; k = 0; w = LY.HW; xl = None
    while y > SKYEND - 1100:
        x = LY.XF + 60 + drift(y, s) + 64 * (k % 2)
        if xl is not None: out.append((min(x, xl) - w, y - w, max(x, xl) + w, y + w))
        out.append((x - w, y - 1024 - w, x + w, y + w)); xl = x; y -= 1024.0; k += 1
    return [snap(r) for r in out]

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True); a = ap.parse_args(); t0 = time.time()
    if not PT.safepath.inside(PT.OUT, os.path.abspath(a.out)): sys.exit('--out must be under out/')
    raw = open(a.inp, 'rb').read(); m = V.Map(a.inp, data=raw); V.random.seed('patch_extend_sky:%08x' % zlib.crc32(raw)); nid = [m.next_node_id()]; rep = collections.OrderedDict()
    T_ = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % zlib.crc32(raw), modify={}, remove={}, add=[], prefix=[], root=False); del raw
    def bump(): nid[0] += 1; return nid[0] - 1
    m.next_node_id = bump
    def mod(n, f, why): t = T_['modify'].setdefault(str(m.g(n, b'nodeID')), dict(i=n, fields=[], why=why)); t['fields'] = sorted(set(t['fields']) | set(f))
    ch = [(n, PS.mesh_info(m, n)) for n in m.children(m.world) if m.type(n) == b'CMapMesh' and node_vg(m, n) == 'tw_sky']; Z = {}; PB = {}; PTi = {}
    if len(ch) != 64: sys.exit('patch_extend_sky: TARGET MISMATCH: %d ring chunks (64 expected)' % len(ch))
    for n, mi in ch:
        Bv, Tv = PS.vertex_paint(m, mi)[:2]
        for p, b, t in zip(mi['P'] * K, Bv, Tv): k = (int(round(p[0] / 512)), int(round(p[1] / 512))); Z[k] = p[2]; PB[k] = b[0]; PTi[k] = t[0]
    strips = 0; ZO = dict(Z)                                 # the airfield strips' valleys: the ring's own corners lowered, before anything is planned on it
    for k in Z: Z[k] = EP.pressed(k[0] * 512., k[1] * 512., Z[k])
    low = {k for k in Z if ZO[k] - Z[k] > .01}
    if any(abs(k[0] * 512) <= W0 for k in low) or not low: sys.exit('patch_extend_sky: the strips\' valleys reach the corridor (or are missing)')
    def slope_n(k): g = lambda i, j: Z.get((k[0] + i, k[1] + j), Z[k]); v = np.array([g(-1, 0) - g(1, 0), g(0, -1) - g(0, 1), 1024.]); return v / np.linalg.norm(v)
    near = {(i + a, j + b) for i, j in low for a, b in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))}
    for n, mi in ch:
        ky = [(int(round(p[0] * K / 512)), int(round(p[1] * K / 512))) for p in mi['P']]
        if not any(k in near for k in ky): continue
        for i, k in enumerate(ky):
            if k in low: mi['P'][i, 2] = Z[k] / K
        PS.sdata(m, PS.streams(m, m.g(mi['md'], b'vertexData'))['position:0'])[2] = [list(map(float, v)) for v in mi['P']]; nr = PS.sdata(m, mi['fst']['normal:0'])[2]
        for h, vi in enumerate(mi['evi']):
            k = ky[mi['vdi'][vi]]
            if k in near: nr[mi['evd'][h]] = [float(v) for v in slope_n(k)]
        mod(n, ['mesh'], 'valley of an airfield strip'); strips += 1
    q = np.arange(-60, 61); grid = lambda D, f: np.array([[D.get((i, j), f) for j in q] for i in q], float)
    ZG = grid(Z, np.nan); gx, gy = np.meshgrid(q * 512., q * 512., indexing='ij'); ZG = np.where(np.isnan(ZG), LY.ground_low(gx, gy) - 6, ZG); TG = grid(PTi, .85)
    S_ = lambda A, x, y: ndimage.map_coordinates(A, [np.asarray(x, float) / 512 + 60, np.asarray(y, float) / 512 + 60], order=1, mode='nearest')
    RS = {}; g_ = {}
    for s in (1, -1): RS[s] = [r for r in trench_rects(s, FINE)[0] if r[1] < Y1 + 200 and r[3] > FINE - 700] + far_rects(s)
    def dn(x, y):
        x = np.asarray(x, float); d = np.full(len(x), 1e9); f = np.zeros(len(x))
        for s in (1, -1): k = x * s > 0; d[k], f[k] = dist(RS[s], np.abs(x[k]), np.asarray(y, float)[k])
        return d, f
    R = np.random.RandomState(1931); C = []
    while len(C) < 110:
        x, y, r = R.uniform(-1450, 1450), R.uniform(-15000, -6400), R.uniform(110, 210)
        if all(math.hypot(x - c[0], y - c[1]) > 1.35 * (r + c[2]) for c in C) and dn([x], [y])[0][0] > 1.35 * r + 60: C.append((x, y, r, R.uniform(.28, .4)))
    lift = lambda x, y: 5 * np.clip(1 - np.abs(np.asarray(y) - EDGE) / 512, 0, 1) * np.clip((W0 - np.abs(x)) / 512, 0, 1)
    def base(x, y): return S_(ZG, x, y) + lift(x, y)
    def top_z(x, y):
        d, f = dn(x, y); b = base(x, y); z = b + crater_h(C, x, y); fade = np.clip((np.asarray(y) - SKYEND) / 3000, .4, 1)
        return np.where(d < 114, b + LY.bank(np.maximum(d, 0), f) * (1 - .8 * ruin(x, y)) * np.where(y < FINE, 1.3, 1) * fade, z), d
    xs, ys = np.meshgrid(np.arange(-W0, W0 + 1, 256.), np.arange(SKYEND, Y1 + 1, 256.), indexing='ij'); L = np.stack([xs.ravel(), ys.ravel()], 1)
    L = L[((L[:, 0] % 512 == 0) & (L[:, 1] % 512 == 0)) | ((np.abs(L[:, 0]) < W0 - 1) & (L[:, 1] > SKYEND + 1) & (L[:, 1] < Y1 - 1) & (L[:, 1] > -17000))]; d, _ = dn(L[:, 0], L[:, 1]); on = np.abs(L[:, 0]) > W0 - 1
    if C: k = np.min([np.hypot(L[:, 0] - c[0], L[:, 1] - c[1]) / c[2] for c in C], 0) > 1.45
    L = L[((d > 4) & k) | on]; pts = [L]
    for x, y, r, dep in C:
        pts.append(np.array([[x, y]]))
        for f, n in ((.5, 6), (.95, 10), (1.4, 10)): an = np.arange(n) * 2 * np.pi / n + R.uniform(0, 1); pts.append(np.stack([x + f * r * np.cos(an), y + f * r * np.sin(an)], 1))
    segs = []; RG = (4.0, 26.0, 114.0)
    for s in (1, -1):
        for w in RG:
            for p, q_ in union_edges(RS[s], w, SKYEND, Y1): segs.append(((s * p[0], p[1]), (s * q_[0], q_[1]), 256. if min(p[1], q_[1]) > FINE else 512.))
            for a_, b_, c_, d_ in RS[s]:
                for yy in (SKYEND, Y1):
                    if b_ - w <= yy < d_ + w: pts.append(np.array([[s * (a_ - w), yy], [s * (c_ + w), yy]]))
    CHY = [Y1, -10240., -14336., -22528., SKYEND]; border = [((-W0, SKYEND), (-W0, Y1)), ((W0, SKYEND), (W0, Y1))] + [((-W0, y), (W0, y)) for y in CHY] + [((0., SKYEND), (0., Y1))]
    P2, TR, SG, rd = triangulate(np.unique(np.round(np.concatenate(pts), 3), axis=0), segs, border); cen = P2[TR].mean(1); fl = np.zeros(len(TR), bool); k = (np.abs(cen[:, 0]) < W0) & (cen[:, 1] < Y1) & (cen[:, 1] > SKYEND); TR, cen, fl = TR[k], cen[k], fl[k]
    for s in (1, -1): k = cen[:, 0] * s > 0; fl[k] = inside(RS[s], RG[0], np.abs(cen[k, 0]), cen[k, 1])
    zt, dv = top_z(P2[:, 0], P2[:, 1]); edge = np.abs(np.abs(P2[:, 0]) - W0) < .01; zt[edge] = S_(ZG, P2[edge, 0], P2[edge, 1]); nP = len(P2); P3 = np.concatenate([np.column_stack([P2, zt]), np.column_stack([P2, base(P2[:, 0], P2[:, 1]) - LY.DEPTH])])
    ed = {}
    for t, tri in enumerate(TR.tolist()):
        for k in range(3): ed[(tri[k], tri[(k + 1) % 3])] = t
    walls = [((j + nP, i + nP, i, j), ed[(j, i)]) for (i, j), t in ed.items() if (j, i) in ed and fl[t] and not fl[ed[(j, i)]]]
    x, y = P2[:, 0], P2[:, 1]; g, t = paint_new(x, y, dv); w = nml_new(x, y) * np.clip((y + 24000) / 14000, .35, 1); t = t * (1 - w * (NML_MUD * (1 - g) + NML_GRASS * g)); e = np.clip((W0 - np.abs(x)) / 330, 0, 1); t = S_(TG, x, y) * (1 - e) + t * e; g = g * e + 1 - e; fo = np.clip((y - SKYEND) / 9000, 0, 1); fo = np.where(dv < 40, 1, fo); g = g * fo + 1 - fo
    b3 = np.concatenate([g, 0 * g]); t3 = np.concatenate([t, np.clip(t, 0, .78) * .82])
    # normals: from the triangulation, area weighted, without the walls and floors
    N = np.zeros((nP, 3)); Tn = TR[~fl]; A, B_, C_ = (P3[Tn[:, i]] for i in range(3)); fn = np.cross(B_ - A, C_ - A)
    for i in range(3): np.add.at(N, Tn[:, i], fn)
    e_ = 256.; gn = np.column_stack([-(base(x + e_, y) - base(x - e_, y)) / 512, -(base(x, y + e_) - base(x, y - e_)) / 512, 0 * x + 1]); N[np.linalg.norm(N, axis=1) < 1e-9] = [0, 0, 1]; N /= np.linalg.norm(N, axis=1, keepdims=True); N[edge] = gn[edge]; gn /= np.linalg.norm(gn, axis=1, keepdims=True); N3 = np.concatenate([N, gn]); N3 /= np.linalg.norm(N3, axis=1, keepdims=True)
    st = [0, 0, 0]
    for sx in (-1, 1):
        for y1, y0 in zip(CHY[:-1], CHY[1:]):
            inn = (cen[:, 0] * sx > 0) & (cen[:, 1] > y0) & (cen[:, 1] < y1); ids = np.nonzero(inn)[0]; F = weld_quads(P2, TR[ids][~fl[ids]]); ng = len(F); Ff = weld_quads(P2, TR[ids][fl[ids]]); F = F + [[v + nP for v in f] for f in Ff] + [list(w_) for w_, u in walls if inn[u]]
            I, inv = np.unique(np.concatenate([np.array(f) for f in F]), return_inverse=True); out = []; c = 0
            for f in F: out.append(inv[c:c + len(f)].tolist()); c += len(f)
            wall = np.arange(len(F)) >= ng + len(Ff); e, md = PS.clone_mesh_node(m, ch[0][0], nid); r = write_mesh2(m, md, P3[I] / K, out, b3[I], t3[I], BB, lambda ff, vi, p, I=I: N3[I[vi]].copy(), k_uv=1 / 16.0, wall=wall)
            st[0] += 1; st[1] += r['faces']; st[2] += r['tris']; T_['add'].append(dict(type='CMapMesh', why='ring corridor with the trench cut in (%d faces)' % r['faces']))
    cutn = []
    for n, mi in ch:                                        # the ring's own cells there go; its border paint runs to grass
        Ls = loops(mi); cc = np.array([mi['P'][l].mean(0) * K for l in Ls]); out = (np.abs(cc[:, 0]) < W0) & (cc[:, 1] < Y1); bd = (np.abs(np.abs(mi['P'][:, 0] * K) - W0) < 1) & (mi['P'][:, 1] * K < Y1 + 1); Bv, Tv = PS.vertex_paint(m, mi)[:2]
        if not out.any() and not bd.any(): continue
        keep = [l for l, o in zip(Ls, out) if not o]; Bv[bd, 0] = 0
        if not keep: T_['remove'][str(m.g(n, b'nodeID'))] = dict(i=n, why='ring chunk wholly inside the corridor'); d_ = dmx.geta(m.E[m.world], b'children'); d_[2] = [c for c in d_[2] if c != n]; cutn.append((m.g(n, b'nodeID'), len(Ls), 0)); continue
        used = np.unique(np.concatenate([np.array(l) for l in keep])); re_ = {v: i for i, v in enumerate(used)}; G = np.zeros((len(mi['P']), 3))
        for l in Ls: G[l] += PS.newell(mi['P'][l])
        G /= np.linalg.norm(G, axis=1, keepdims=True); Gu = G[used]; write_mesh2(m, mi['md'], mi['P'][used], [[re_[v] for v in l[-1:] + l[:-1]] for l in keep], Bv[used, 0], Tv[used, 0], BF, lambda ff, vi, p, Gu=Gu: Gu[vi].copy(), k_uv=1 / 16.0); mod(n, ['mesh'], 'corridor cells cut out, border paint to grass'); cutn.append((m.g(n, b'nodeID'), len(Ls), len(keep)))
    # trees in the lane out, poles and dead trees in
    props = [(e, np.array(m.origin(e)) * K, m.P(e, 'model', '')) for e in m.entities() if m.cls(e) == 'prop_static']; O = np.array([p[1] for p in props]); y_ = O[:, 1]
    gone = (y_ < EDGE) & (np.abs(O[:, 0]) < 2700 + .06 * np.maximum(-y_ - 1600, 0) + 260 * fbm(O[:, 0] / 900., y_ / 900., 3.3, 2, seed=78)); dead = {p[0] for p, g in zip(props, gone) if g}; c_ = dmx.geta(m.E[m.world], b'children'); c_[2] = [c for c in c_[2] if c not in dead]
    for p in dead: T_['remove'][str(m.g(p, b'nodeID'))] = dict(i=p, why='tree in the lane')
    m.prune_refs(); new = []
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))      # patch_dress took it off
    import bare_grass as BG, bare_trees as BT; swapped = 0; oct_ = {**BT.SWAP, **BG.SWAP}      # the skybox has no grass today; what comes later is swapped too
    for e, _, mo in props:                                    # October: no summer-green trees (tools/bare_trees.py)
        if e not in dead and mo in oct_: m.setp(e, 'model', oct_[mo]); mod(e, ['kv:model'], 'October trees'); swapped += 1
    run = [e for e, o, _ in props if e not in dead and EP.in_strip(o[0], o[1], 60.)]; c_[2] = [c for c in c_[2] if c not in set(run)]; dead |= set(run)
    for p in run: T_['modify'].pop(str(m.g(p, b'nodeID')), None); T_['remove'][str(m.g(p, b'nodeID'))] = dict(i=p, why='tree on an airfield strip')
    shifted = 0; ZOG = grid(ZO, 0.)
    for e, o, _ in props:                                    # trees on the pressed slopes go down with them
        if e in dead or o[1] > -6144: continue
        dz = float(S_(ZG, [o[0]], [o[1]])[0] - S_(ZOG, [o[0]], [o[1]])[0]) if any((int(math.floor(o[0] / 512)) + a, int(math.floor(o[1] / 512)) + b) in low for a in (0, 1) for b in (0, 1)) else 0.
        if dz < -.5: q_ = m.origin(e); dmx.set_(m.E[e], b'origin', dmx.T_V3, [float(q_[0]), float(q_[1]), float(q_[2]) + dz / K]); mod(e, ['origin'], 'stands on the lowered slope'); shifted += 1
    gz = lambda x, y: float(top_z(np.array([x]), np.array([y]))[0][0]) if abs(x) < W0 and y < Y1 else float(S_(ZG, [x], [y])[0])
    TO = np.array([o[:2] for e, o, _ in props if e not in dead]); full = []
    for s in (1, -1):                                        # the telegraph line, south and north, from the main map's last posts on
        for ys in ([y for y in EP.STATIONS if EP.Y_SKY_S <= y <= -6272], [y for y in EP.STATIONS if 6272 <= y <= EP.Y_SKY_N]):
            def free(x, y):
                if abs(y) < 6300: return 0 if abs(x - s * EP.line_x(y, s)) < .01 else None
                if y < 0 and dn([x], [y])[0][0] < 60 or any(math.hypot(x - c[0], y - c[1]) < 1.1 * c[2] for c in C): return None
                r = np.hypot(*(TO - (x, y)).T).min(); return None if r < 45 else 1 if r < 80 else 0
            def cross(x0, y0, x1, y1): a, d = np.array([x0, y0]), np.array([x1 - x0, y1 - y0]); t = np.clip(((TO - a) @ d) / (d @ d), 0, 1); return 25. * int((np.hypot(*(TO - a - t[:, None] * d).T) < 26).sum())
            xs = EP.route(s, ys, free, cross); full += EP.line_props(s, [(x, y, 0. if x is None else gz(x, y)) for x, y in zip(xs, ys)], lambda y: abs(y) > 6144)
        for xw, gap in ((1390, .16), (1235, .30)):           # the wire belts of the main map, thinning out
            y = -6144.0 - 136
            while y > -13500:
                X = s * (xw + drift(y, s) + R.uniform(-22, 22)); far = (-6144 - y) / 7400.
                if R.rand() > gap + .62 * far ** 1.3 and all(math.hypot(X - c[0], y - c[1]) > .75 * c[2] for c in C): d_ = gz(X, y + 110) - gz(X, y - 110); full.append((('te_belt', 'te_belt_b')[int(R.rand() < .30 + .4 * far)], (X, y, gz(X, y) - 1.5), (-math.degrees(math.atan2(d_, 220.)), 90. + R.uniform(-7, 7), 0.), (1, 1, 1), 'wire belt'))
                y -= 256
    taken = [(o[0], o[1], 150.) for _, o, *_ in full]
    def scatter(names, n, north, xr, sc, clear, tilt=6.):
        k = t = 0
        while k < n and t < 6000:
            t += 1; u = 1 - (1 - R.rand()) ** (1 / 2.4); y = 6260 + 3600 * u if north else -6260 - 7600 * u; X = R.uniform(-xr, xr) * (1 - .25 * u)
            if not north and dn([X], [y])[0][0] < 70 + clear * .5 or any(math.hypot(X - a, y - b) < max(clear, r) for a, b, r in taken) or np.hypot(*(TO - (X, y)).T).min() < clear * .5: continue
            nm = names[R.randint(len(names))]; f = R.uniform(*sc); yw = R.uniform(0, 360); c, s_ = math.cos(math.radians(yw)) * 60, math.sin(math.radians(yw)) * 60; pt = -math.degrees(math.atan2(gz(X + c, y + s_) - gz(X - c, y - s_), 120)); rl = math.degrees(math.atan2(gz(X - s_, y + c) - gz(X + s_, y - c), 120)); lim = 90. if tilt > 5 else 4.
            full.append((nm, (X, y, gz(X, y) - (7 if 'stump' in nm or 'tree' in nm or 'tank' in nm else 1.5)), (max(-lim, min(lim, pt)) + R.uniform(-tilt, tilt) * .4, yw, max(-lim, min(lim, rl)) + R.uniform(-tilt, tilt) * .4), (f, f, f), nm)); taken.append((X, y, clear)); k += 1
    scatter(['wreck_tank'], 4, False, 1150, (1, 1), 700.); scatter(['wreck_fieldgun', 'te_limber'], 9, False, 2300, (1, 1), 420.); scatter(['te_litter_a', 'te_litter_b', 'te_litter_c'], 52, False, 2300, (.9, 1.25), 190.); scatter(['stump_a', 'stump_b', 'log_fallen'], 60, False, 2700, (.9, 1.3), 120.)
    scatter(['te_litter_c', 'te_litter_a', 'log_fallen'], 16, True, 2400, (.9, 1.2), 200.); scatter(['stump_a', 'stump_b'], 34, True, 2700, (.9, 1.3), 130.); scatter(['tree_shattered_a', 'tree_shattered_b', 'tree_shattered_c', 'tree_shattered_d'], 26, True, 2700, (.85, 1.15), 190., 4.)
    for k in range(70):
        while True:
            X, y = R.uniform(-2700, 2700), R.uniform(-13000, -6250)
            if dn([X], [y])[0][0] > 130: break
        new.append(('tree_shattered_' + 'abcd'[R.randint(4)], X, y, R.uniform(0, 360), R.uniform(.9, 1.25)))
    full += [(nm, (X, y, gz(X, y) - 4), (0., float(yw), 0.), (sc, sc, sc), nm) for nm, X, y, yw, sc in new]
    for nm, o, an, sc, why in full:
        e = m.new_entity('prop_static', tuple(float(v) / K for v in o), dict(model=TW(nm), rendercolor='255 255 255', skin='default', solid='0', bakelighting='1', disableshadows='1', lodlevel='-1', baketoworld='0', rendertocubemaps='1'), angles=[float(v) for v in an])      # baked: there is no probe volume in the 3D skybox, unbaked props are black (seen in CS2, 23 Dec 2026)
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, b'tw_sky'); dmx.geta(m.E[e], b'scales')[2] = [float(v) / K for v in sc]; T_['add'].append(dict(type='CMapEntity', **{'class': 'prop_static'}, why=why))
    # the strips: cut out of the ring's own (lowered) faces, so they lie on it exactly
    lay = []
    for n, mi in ch:
        if m.g(n, b'nodeID') in {c[0] for c in cutn if c[2] == 0}: continue
        for l in loops(mi):
            p = mi['P'][l] * K
            if p[:, 1].min() < -6143 and p[:, 1].max() > -9300 and 4000 < np.abs(p[:, 0]).max() < 5700: q_ = [0, 1, 2, 3] if len(p) != 4 or D.split02(p) else [1, 2, 3, 0]; p = p[q_]; lay += [p[[0, i, i + 1]] for i in range(1, len(p) - 1)]
    lay = np.array(lay); nl = np.array([[slope_n((int(round(v[0] / 512)), int(round(v[1] / 512)))) for v in t] for t in lay]); laid = []
    for s in (1, -1):
        for part, (P_, F_, U_, N_) in EP.sheet(lay, nl, s, EP.STRIP[s]['y0'], -6144., 2.5).items():
            e, md = PS.clone_mesh_node(m, ch[0][0], nid); D.write_overlay(m, md, P_ / K, F_, U_, EP.MAT % (EP.STRIP[s]['side'] + ('_end' if part == 'end' else '')), N_); laid.append((s, part, len(F_)))
            for k_, t_, v_ in ((b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'), (b'bakelighting', dmx.T_BOOL, True), (b'renderToCubemaps', dmx.T_BOOL, False)): D.setn(m, e, k_, t_, v_)
            T_['add'].append(dict(type='CMapMesh', why='airfield strip on the ring (%d faces)' % len(F_)))
    nb = m.save(os.path.abspath(a.out)); T_['output'] = os.path.abspath(a.out); b_ = os.path.splitext(os.path.abspath(a.out))[0]; json.dump(T_, open(b_ + '.targets.json', 'w'), indent=1)
    rep.update(new_meshes=st[0], faces=st[1], tris=st[2], ring_cells_cut=int(sum(a_ - c for _, a_, c in cutn)), chunks=cutn, rounds=rd, trees_removed=len(dead), trees_swapped=swapped, new_props=dict(collections.Counter(p[0] for p in full)), strip_chunks=strips, strip_sheets=laid, trees_lowered=shifted, trees_on_strips=len(run), craters=len(C)); json.dump(rep, open(b_ + '.report.json', 'w'), indent=1); print(json.dumps(rep), '%.0f s' % (time.time() - t0))
if __name__ == '__main__': main()
