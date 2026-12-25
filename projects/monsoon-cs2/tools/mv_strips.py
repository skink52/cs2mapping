"""mg_monsoon: the flat root-curtain strips on the walls (hr_aztec_roots_edge_01..05), laid on the real stone. (pt9, skink52's live test of 23 Dec:
"the root/top goes away from the wall, instead of into it ... they have a large gap"; "go past end of the ruined wall")

The model, measured on the compiled meshes (create/s2/prop_mesh.mjs, model frame): the sheet is x wide, its root line is the top edge at y +12.8 /
z +12.8, the strands swing out to y +1.6 .. +7 below it and every triangle faces -y. So the WALL is on local +Y and the strip looks toward local -Y.
(The raw glTF export shows it turned -90 degrees about z: do not read a direction off that.)

  yaw(n)      the one yaw convention: a strip on a face with outward normal n (mv_khmer.root_edge uses it, for the ring, the court and the ruins)
  build(W)    after every stone mesh is in: fits each placed strip to the face behind it (rays on W.view_solids). The root line goes INTO the stone
              (BURY), square to the stone found; the depth is scaled so that the strands hang SWING u off
              the face at most; every column of the sheet needs stone behind it at every height, so none passes a wall's end, an opening or a broken
              step: it is moved along the wall, lowered, made smaller or swapped for a narrower one, and left out when nothing fits.
  python mv_strips.py check <map.vmap> [--json out.json] [--list]     measures every strip-like plant of a finished map against the world meshes: which way
              its root side looks, the gap of the root line and of the sheet to the stone, the share of the sheet with no stone behind it.
MV_STRIPS=0: only the yaw / root side fixed where they are placed, no fit. AI-generated (Claude) for skink52, 23 Dec 2026. Measured and rendered offline; not
seen in CS2."""
import json, math, os, sys
import numpy as np

AZF = 'models/props/de_aztec/hr_aztec/aztec_foliage/'
PAT = AZF + 'hr_aztec_roots_edge_0%d.vmdl'
# model -> (x lo, x hi, y of the furthest strand, z lo, z hi); the root line is y ROOT_Y, z hi
BOX = {1: (-39.7, 32.7, 1.6, -87.7, 12.8), 2: (-22.2, 12.7, 3.0, -92.6, 12.8), 3: (-53.8, 53.5, 5.7, -27.4, 12.8), 4: (-39.4, 33.0, 3.5, -69.6, 12.8), 5: (-53.8, 53.5, 7.2, -13.6, 12.8)}
# the root bundles (hr_aztec_roots_bundle_01 / _02: four crossed sheets from one knot, made to hang under a ceiling) stood 18-30 u off the same walls,
# hanging from nothing: 6 and 7 here, their knot set into the face and flattened against it (local -y out, half of them in the stone)
BOX.update({6: (-39.7, 39.5, -42.5, -100.4, 0.5), 7: (-20.7, 18.4, -28.0, -107.9, 0.9)})
ROOT_Y = 12.8
BURY = 1.2                  # u the root line stands inside the stone at its most set-back column
SWING_B = (14.0, 18.0)
SWING = (7.0, 12.0)         # u the furthest strand stands off the root line (the stock depth at x1.6-2.6 was 15-29 u: a hoop off the wall)
FLAT = 5.0                  # u the stone behind the root line may step in or out across the strip
HOLE = 11.0                 # u the stone may lie behind the face plane under the strip (joints, set-back courses, a batter)
NARROWER = {1: (1, 4, 2), 2: (2,), 3: (3, 5, 4, 2), 4: (4, 2), 5: (5, 3, 4, 2), 6: (6, 7, 2), 7: (7, 2)}
STATS = {}


def st(k, n=1): STATS[k] = STATS.get(k, 0) + n


def yaw(n):
    """yaw (deg) that turns a strip's wall side (local +y) into a face with outward normal n: its strands look along n"""
    return math.degrees(math.atan2(n[1], n[0])) + 90.0


def root_y(k): return ROOT_Y if k < 6 else 1.0


def path(k): return PAT % k if k < 6 else AZF + 'hr_aztec_roots_bundle_0%d.vmdl' % (k - 5)


def key_of(model):
    b = os.path.basename(model or '')[:-5]
    return next((k for k in BOX if os.path.basename(path(k))[:-5] == b), None)


KIT = ('aztec_walls/aztec_wall_', 'aztec_trims/', 'stock_lod/aztec_wall_', 'stock_lod/aztec_decotrim')      # Valve's trims, copings, pilasters: stone proud of the walls' own faces


def kit_tris(props, spots, reach=260.0):
    """the world triangles of the kit stones (dict model, o, a, s) near the spots [(x, y)]: the facade bands stand 8-20 u proud of the body, a strip fitted
    to the world meshes alone hung behind them"""
    import mv_open_edges as OE
    from check_play import rot_matrix
    S = np.asarray(spots, float).reshape(-1, 2); out = []
    if not len(S): return np.zeros((0, 3, 3))
    P = [p for p in props if any(k in p['model'] for k in KIT) and np.hypot(S[:, 0] - p['o'][0], S[:, 1] - p['o'][1]).min() < reach]
    OE.stock_dump(sorted({OE._stock_of(p['model']) or p['model'] for p in P}))
    for p in P:
        mm = OE.model_mesh(p['model'])
        if mm is None: st('kit stone with no mesh'); continue
        T = np.asarray(mm[0], float); out.append(((T.reshape(-1, 3) * np.asarray(p['s'], float)) @ rot_matrix(p['a']).T + np.asarray(p['o'], float)).reshape(-1, 3, 3))
    return np.concatenate(out) if out else np.zeros((0, 3, 3))


def face_map(FC, c, n, zs, ss, reach):
    """offsets along n of the stone face behind the points c + t s at the heights zs (rays along -n from reach[0] in front to reach[1] behind)
    -> (len(zs), len(ss)), nan = none. ss even and rising, zs even and falling. All rays are parallel, so the faces are drawn onto the grid"""
    t = np.array([-n[1], n[0], 0.0]); c = np.array([c[0], c[1], 0.0]); M = np.full((len(zs), len(ss)), -np.inf)
    I = FC.near([c + t * s + n * d for s in np.arange(ss[0], ss[-1] + 32.0, 32.0) for d in np.arange(-reach[1], reach[0] + 32.0, 32.0)])
    if not len(I): return np.full(M.shape, np.nan)
    T = FC.T[I] - c; N = FC.N[I]
    s_, z_, d_ = T @ t, T[:, :, 2], T @ n
    ok = (N @ n > 0.2) & (z_.max(1) >= zs[-1]) & (z_.min(1) <= zs[0]) & (s_.max(1) >= ss[0]) & (s_.min(1) <= ss[-1]) & (d_.min(1) < reach[0]) & (d_.max(1) > -reach[1])
    ds = ss[1] - ss[0]; dz = zs[0] - zs[1]
    s_, z_, d_ = s_[ok], z_[ok], d_[ok]; fine = (np.ptp(s_, axis=1) < 1.5 * ds) & (np.ptp(z_, axis=1) < 1.5 * dz)
    if fine.any():                                            # the kit's small triangles: corners and middles onto the nearest point of the grid
        a, b, w = (np.concatenate([q[fine].ravel(), q[fine].mean(1)]) for q in (s_, z_, d_)); j, i = np.rint((a - ss[0]) / ds).astype(int), np.rint((zs[0] - b) / dz).astype(int)
        q = (i >= 0) & (i < len(zs)) & (j >= 0) & (j < len(ss)) & (w <= reach[0]) & (w >= -reach[1]); np.maximum.at(M, (i[q], j[q]), w[q])
    for u, v, w in zip(s_[~fine], z_[~fine], d_[~fine]):
        j0, j1 = max(int(math.ceil((u.min() - ss[0]) / ds - 1e-6)), 0), min(int((u.max() - ss[0]) / ds + 1e-6), len(ss) - 1)
        i0, i1 = max(int(math.ceil((zs[0] - v.max()) / dz - 1e-6)), 0), min(int((zs[0] - v.min()) / dz + 1e-6), len(zs) - 1)
        if j1 < j0 or i1 < i0: continue
        U, V = np.meshgrid(ss[j0:j1 + 1], zs[i0:i1 + 1]); D = (v[1] - v[2]) * (u[0] - u[2]) + (u[2] - u[1]) * (v[0] - v[2])
        if abs(D) < 1e-9: continue
        a = ((v[1] - v[2]) * (U - u[2]) + (u[2] - u[1]) * (V - v[2])) / D; b = ((v[2] - v[0]) * (U - u[2]) + (u[0] - u[2]) * (V - v[2])) / D; g = 1.0 - a - b
        d = np.where((a >= -1e-4) & (b >= -1e-4) & (g >= -1e-4), a * w[0] + b * w[1] + g * w[2], -np.inf); d[(d > reach[0]) | (d < -reach[1])] = -np.inf
        q = M[i0:i1 + 1, j0:j1 + 1]; np.maximum(q, d, out=q)
    M = np.where(np.isfinite(M), M, np.nan); X = M.copy(); r_ = max(1, int(round(10.0 / dz)))      # rolled joints lie too flat for a ray: a slit of 10 u or less is stone
    for i, j in zip(*np.nonzero(np.isnan(M))):
        up, dn = M[max(i - r_, 0):i, j], M[i + 1:i + 1 + r_, j]; up, dn = up[np.isfinite(up)], dn[np.isfinite(dn)]
        if len(up) and len(dn): X[i, j] = min(up[-1], dn[0]); continue
        if 0 < j < len(ss) - 1 and np.isfinite(M[i, j - 1]) and np.isfinite(M[i, j + 1]): X[i, j] = min(M[i, j - 1], M[i, j + 1])
    return X


def fit_one(FC, k, c, n, z0, sc, seed=0, avoid=(), tried=None):
    """fit strip k (scale sc, root line wanted at z0) to the stone behind c, outward normal n -> dict(k, o, yaw, s, z, gap) or a reason"""
    why = 'no stone'
    n0 = np.array([n[0], n[1], 0.0], float); n0 /= np.linalg.norm(n0); r = np.random.RandomState(seed)
    # the stone behind the spot as one map of offsets (columns every 6 u along the wall, rows every 5 u down): every candidate is read off it
    S = np.arange(-216.0, 216.1, 6.0); t0 = np.array([-n0[1], n0[0], 0.0]); c0 = np.array([c[0], c[1], 0.0])
    Z = z0 - 2.0 - np.arange(0.0, 340.0, 5.0); M = face_map(FC, c, n0, Z, S, (30.0, 40.0)); best = None
    for q in (1.0, 0.8, 0.62, 0.48):
        for kk in NARROWER[k]:
            x0, x1, yf, zl, zh = BOX[kk]; s = max(sc * q, 0.75); w = (x1 - x0) * s; H = (zh - zl) * s
            for dz in (0.0, 5.0, 10.0, 15.0, 20.0, 30.0, 40.0, 50.0, 65.0, 80.0, 100.0, 120.0):
                zt = z0 - dz - 2.5; i0 = int(round(dz / 5.0)); i1 = min(len(Z), i0 + max(3, int((H - 5.0) / 5.0)))
                for sh in (0.0, 0.18, -0.18, 0.38, -0.38, 0.62, -0.62, 0.9, -0.9, 1.25, -1.25):
                    if tried and (kk, q, dz, sh) in tried: continue
                    cost = (1.0 - q) * 2.2 + (0.35 if kk != k else 0.0) + dz / 60.0 + abs(sh) * w / 160.0
                    if best is not None and cost >= best[0]: continue
                    j = np.nonzero((S >= sh * w - w / 2 - 3.0) & (S <= sh * w + w / 2 + 3.0))[0]
                    if S[0] > sh * w - w / 2 or S[-1] < sh * w + w / 2: continue
                    B = M[i0:i1][:, j]; top = B[:2]
                    if not np.isfinite(top).all(): why = 'top past the wall'; continue
                    if not np.isfinite(B).all(): why = 'past the wall'; continue
                    a = float(np.polyfit(S[j], np.median(top, 0), 1)[0])                # the face's own direction along the strip
                    if abs(a) > 0.36: why = 'corner'; continue
                    B = B - a * (S[j] - sh * w)[None]; top = B[:2]
                    if float(top.max() - top.min()) > FLAT: why = 'stepped face'; continue
                    face = float(top.min())
                    if float((face - B).max()) > HOLE + 0.10 * H: why = 'over a hole'; continue
                    if float(np.mean(B[2:] > face + 6.0)) > 0.12 or float(np.mean(B[2:] > face + 3.5)) > 0.25: why = 'stone in front'; continue
                    if float(np.mean(face - B)) > 10.0: why = 'over a hole'; continue
                    cost += 0.06 * max(float(np.mean(face - B)) - 3.0, 0.0)                # rather close to the stone than off a ledge or across a niche
                    if best is not None and cost >= best[0]: continue
                    rp = c0 + t0 * sh * w + n0 * face
                    if any(g['k'] == kk and abs(g['root'][2] - zt) < 20.0 and math.hypot(g['root'][0] - rp[0], g['root'][1] - rp[1]) < 26.0 for g in avoid): why = 'taken'; continue
                    nn = n0 - a * t0; L_ = float(np.linalg.norm(nn)); nn = nn / L_
                    best = (cost, kk, s, sh, zt, nn, c0 + t0 * sh * w + n0 * face, 0.0, float(np.median(face - B)), (kk, q, dz, sh))
    if best is None: return why
    _, kk, s, sh, zt, nn, cc, face, back, me = best
    x0, x1, yf, zl, zh = BOX[kk]
    ry = root_y(kk); sw = float(np.clip((ry - yf) * s, *(SWING if kk < 6 else SWING_B))) + float(r.uniform(-0.8, 0.8)); sy = sw / (ry - yf)      # (uneven: two strips over each other never share a plane)
    y_ = yaw(nn); c_, s_ = math.cos(math.radians(y_)), math.sin(math.radians(y_))
    lx, ly = (x0 + x1) / 2.0 * s, ry * sy
    px, py = cc[0] + nn[0] * (face - BURY), cc[1] + nn[1] * (face - BURY)
    # the map is a grid; the last word have rays from the root line and the sheet themselves
    t = np.array([-nn[1], nn[0], 0.0]); hw = (x1 - x0) * s * 0.42; H = (zh - zl) * s; q0 = np.array([px, py, zt])
    q = measure(FC, None, np.array([q0 + t * a * hw + nn * sw * 0.6 - np.array([0.0, 0.0, b * H]) for a in (-1.0, -0.5, 0.0, 0.5, 1.0) for b in (0.12, 0.3, 0.5, 0.7, 0.88)]), np.array([q0 + t * a * hw - np.array([0.0, 0.0, 0.2]) for a in (-1.0, -0.5, 0.0, 0.5, 1.0)]), nn)
    if q['turned'] or q['root'] is None or q['root'] > 5.0 or q['sheet'] > 15.0 or q['bare'] > 0.12:
        tried = (tried or set()) | {me}
        return fit_one(FC, k, c, n, z0, sc, seed, avoid, tried) if len(tried) < 40 else 'rays say no'
    return dict(k=kk, o=(px - (c_ * lx - s_ * ly), py - (s_ * lx + c_ * ly), zt - zh * s), yaw=y_, s=(s, sy, s), root=(px, py, zt), n=nn, back=back)


def root_of(k, o, y_, s):
    """the middle of the root line of a placed strip, and its outward normal"""
    x0, x1, yf, zl, zh = BOX[k]; c_, s_ = math.cos(math.radians(y_)), math.sin(math.radians(y_)); lx, ly = (x0 + x1) / 2.0 * s[0], root_y(k) * s[1]
    return (o[0] + c_ * lx - s_ * ly, o[1] + s_ * lx + c_ * ly, o[2] + zh * s[2]), np.array([s_, -c_, 0.0])


def wall_side(FC, o, sc):
    """the outward normal of the nearest stone face round a bundle's knot (it hangs with any yaw)"""
    best = None
    for a in np.arange(0.0, 360.0, 15.0):
        d = np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
        t, N = FC.cast(np.array([(o[0] - 12.0 * d[0], o[1] - 12.0 * d[1], o[2] - h * sc) for h in (12.0, 30.0, 50.0)]), d, reach=80.0)
        for u, m in zip(t, N):
            if np.isfinite(u) and (best is None or u < best[0]) and np.hypot(m[0], m[1]) > 0.5: best = (float(u), np.array([m[0], m[1], 0.0]) / float(np.hypot(m[0], m[1])))
    return None if best is None else best[1]


def fit_all(FC, items):
    """items: [(k, o, yaw, scales)] -> [dict or reason]"""
    out = []; kept = []
    for i, (k, o, y_, s) in enumerate(items):
        r, n = root_of(k, o, y_, s)
        if k >= 6: n = wall_side(FC, o, float(s[2])); r = tuple(o[j] + (n[j] * 2.0 if n is not None and j < 2 else 0.0) for j in range(3))
        if n is None: out.append('no wall near'); continue
        # (never the same strip twice on one spot: they would lie in one plane)
        f = fit_one(FC, k, r, n, r[2], float(s[0]), seed=int(abs(r[0] * 7.3 + r[1] * 3.1 + r[2])) % (1 << 30), avoid=kept)
        if not isinstance(f, str): kept.append(f)
        out.append(f)
    return out


def build(W):
    if os.environ.get('MV_STRIPS', '1') == '0': return STATS
    import vmaplib as VL, mv_overlay as OV
    STATS.clear(); E = []
    for e in VL.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        try: ep = e.attr('entity_properties')[2]; m = ep.attr('model')[2]
        except Exception: continue
        k = key_of(m)
        if k and not any(abs(a) > 0.5 for a in (e.attr('angles')[2][0], e.attr('angles')[2][2])): E.append((e, ep, m, k))
    P = []
    for e in VL.new_children:
        if getattr(e, 'type', None) != 'CMapEntity': continue
        try: m = e.attr('entity_properties')[2].attr('model')[2]
        except Exception: continue
        if isinstance(m, str) and any(k in m for k in KIT): P.append(dict(model=m, o=e.attr('origin')[2], a=e.attr('angles')[2], s=e.attr('scales')[2]))
    FC = OV.Faces([np.asarray(q, float).reshape(-1, 3, 3) for q in getattr(W, 'view_solids', None) or []] + [kit_tris(P, [e.attr('origin')[2][:2] for e, _, _, _ in E])])
    F = fit_all(FC, [(k, tuple(e.attr('origin')[2]), float(e.attr('angles')[2][1]), tuple(e.attr('scales')[2])) for e, ep, m, k in E])
    ex = {}
    for i, q in enumerate(W.exc): ex.setdefault(q[0], []).append(i)
    gone = set(); dead = set(); used = set()
    for (e, ep, m, k), f in zip(E, F):
        o = e.attr('origin')[2]
        # its own entry only: two strips can stand 0.3 u apart, and the second one's must not go with the first
        ix = [i for i in ex.get(m, ()) if i not in used and all(abs(W.exc[i][j + 1] - o[j]) <= 0.6 for j in range(3))]; ix = sorted(ix, key=lambda i: sum(abs(W.exc[i][j + 1] - o[j]) for j in range(3)))[:1]; used.update(ix)
        if isinstance(f, str):
            st('left out: ' + f); gone.add(id(e)); dead.update(ix); W.count[m] = W.count.get(m, 1) - 1
            VL.counts['prop_static'] = VL.counts.get('prop_static', 1) - 1; continue
        m2 = path(f['k'])
        e.attr('origin')[2] = tuple(float(v) for v in f['o']); e.attr('angles')[2] = (0.0, float(f['yaw']), 0.0); e.attr('scales')[2] = tuple(float(v) for v in f['s'])
        if m2 != m: ep.attr('model')[2] = m2; W.count[m] = W.count.get(m, 1) - 1; W.count[m2] = W.count.get(m2, 0) + 1; st('narrower model')
        for i in ix: W.exc[i][:4] = [m2] + [round(float(v), 1) for v in f['o']]
        st('fitted')
    if gone: VL.new_children[:] = [c for c in VL.new_children if id(c) not in gone]
    if dead: W.exc[:] = [q for i, q in enumerate(W.exc) if i not in dead]
    print('  root strips and bundles (pt9): %d on the walls, %s' % (len(E), STATS)); return STATS


# ---------------------------------------------------------------- the check
# model name part -> its outward direction in the model frame (measured the same way: the mean triangle normal, and the side the root line is on)
OUT = (('roots_edge', (0.0, -1.0)), ('roots_bundle', (0.0, -1.0)), ('foliage2_edge_hanging', (-1.0, 0.0)), ('foliage2_single_vine', (-1.0, 0.0)), ('ivy02', (1.0, 0.0)), ('creeper_curtain', (0.0, 1.0)), ('vine_drape', (0.0, 1.0)))
NOT_STONE = ('overlay', 'decal', 'trunk', 'water', 'wires', 'nearfield', 'grime', 'tiretracks', 'scorch', 'paver')


def measure(FC, k_out, P, root, n):
    """P: points over the sheet, root: points on its root line (world), n: its outward normal -> dict(turned, root gap, sheet gap, share with no stone behind, share inside the stone)"""
    res = []
    for sg in (1.0, -1.0):
        t = np.full(len(P) + len(root), np.nan)
        for dz in (0.0, -5.0, 5.0, -10.0):               # a rolled joint lies too flat for the ray: look just under and over it
            i = np.nonzero(np.isnan(t))[0]
            if len(i): t[i] = FC.cast(np.r_[P, root][i] + sg * n * 30.0 + np.array([0.0, 0.0, dz]), -sg * n, reach=75.0)[0]
        res.append(t - 30.0)
    h = [float(np.isfinite(r[:len(P)]).mean()) for r in res]; b = 0 if h[0] >= h[1] else 1; g = res[b]
    med = lambda v: float(np.nanmedian(v)) if np.isfinite(v).any() else None
    return dict(turned=bool(b), hits=h[b], root=med(g[len(P):]), sheet=med(g[:len(P)]), bare=1.0 - h[b], hidden=float(np.mean(g[:len(P)] < -0.3)))


def check(vmap, out_json=None, listing=False, scene=None):
    import mv_overlay as OV, mv_shots as SH, mv_open_edges as OE
    sc = scene or SH.load_scene(vmap)
    T = np.concatenate([np.asarray(v, float).reshape(-1, 3, np.shape(v)[-1])[:, :, :3] for k, v in sc['groups'].items() if not any(q in k for q in NOT_STONE)])
    FC = OV.Faces([T, kit_tris(sc['props'], [p['o'][:2] for p in sc['props'] if key_of(p['model'])])]); models = sorted({p['model'] for p in sc['props'] if any(k in p['model'] for k, _ in OUT)}); OE.stock_dump([m for m in models if not m.startswith('models/mv/')]); G = {}
    for m in models:
        mm = OE.model_mesh(m)
        if mm is None: print('  no mesh for %s' % m); continue
        t = np.asarray(mm[0], float); a = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1); r = np.random.RandomState(1); i = r.choice(len(t), 60, p=a / a.sum()); u = r.rand(60, 2)
        u = np.where(u.sum(1, keepdims=True) > 1, 1 - u, u); V = t.reshape(-1, 3)
        top = V[V[:, 2] > V[:, 2].max() - (1.0 if 'roots_' in m else 6.0)]; top = top[np.linspace(0, len(top) - 1, 14).astype(int)]
        G[m] = (t[i, 0] + u[:, :1] * (t[i, 1] - t[i, 0]) + u[:, 1:] * (t[i, 2] - t[i, 0]), top)
    rows = []
    for p in sc['props']:
        if p['model'] not in G: continue
        S, top = G[p['model']]; R = SH.rot_matrix(p['a']); s = np.array(p['s']); o = np.array(p['o']); d = next(v for k, v in OUT if k in p['model'])
        n = R @ np.array([d[0], d[1], 0.0]); n[2] = 0.0; n /= np.linalg.norm(n)
        rows.append(dict(model=os.path.basename(p['model'])[:-5], o=[round(v, 1) for v in p['o']], yaw=round(p['a'][1], 1), s=[round(v, 2) for v in p['s']], **measure(FC, None, (S * s) @ R.T + o, (top * s) @ R.T + o, n)))
    bad = 0
    print('%-42s %4s %7s %10s %10s %10s %10s %9s %7s' % ('model', 'n', 'turned', 'root med', 'root p90', 'sheet med', 'sheet p90', 'bare>15%', 'hidden'))
    for m in sorted({r['model'] for r in rows}):
        q = [r for r in rows if r['model'] == m]; g = lambda k, f: f([r[k] for r in q if r[k] is not None] or [float('nan')])
        tn = sum(r['turned'] for r in q); br = sum(r['bare'] > 0.15 for r in q)
        print('%-42s %4d %7d %10.1f %10.1f %10.1f %10.1f %9d %6.0f%%' % (m, len(q), tn, g('root', np.median), g('root', lambda v: np.percentile(v, 90)), g('sheet', np.median), g('sheet', lambda v: np.percentile(v, 90)), br, 100.0 * g('hidden', np.mean)))
    for r in rows:
        if 'roots_' in r['model'] and (r['turned'] or r['bare'] > 0.15 or r['root'] is None or r['root'] > 6.0 or r['sheet'] > 16.0):
            bad += 1
            if listing: print('  %s at (%.0f, %.0f, %.0f): turned %s, root %s, sheet %s, bare %.2f' % (r['model'], *r['o'], r['turned'], r['root'], r['sheet'], r['bare']))
    print('mv_strips: %d root strips, %d not on their wall' % (sum('roots_' in r['model'] for r in rows), bad))
    if out_json: json.dump(rows, open(out_json, 'w'), indent=0)
    return rows


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2 or a[0] != 'check': print(__doc__); sys.exit(2)
    check(a[1], a[a.index('--json') + 1] if '--json' in a else None, '--list' in a)
