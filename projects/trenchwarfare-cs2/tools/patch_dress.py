"""Trench dressing from the old ideas list (11 Dec 2026, skink52: "telephone wire on posts, periscopes, wattle and hurdle revetments,
crater decals, distant gun flashes on the horizon at night"), as one guarded delta patch (chain stage 8d_dress, after 8p_float).
Periscopes were already in (make_map.py, 40 % of the fire bays). Reads the input map (never writes it); writes the patched copy, the
guard's target list, a report and the rig list for the script mock.

usage: python tools/patch_dress.py [--in V] [--out V] [--targets T] [--report R] [--stage out/addon] [--no-guard]

1. Wattle and hurdle revetments: about a third of the generated plank revetments (vis group tw_gen, revet_planks_a / _b, 64 and 128 u)
   become woven ones (tools/p_trench.py revet_wattle*, revet_hurdle*: the same footprint and trench face). Chosen per 384-u stretch of
   trench and side, so a run of trench is lined one way, not a patchwork. Model swap only (kv:model); broken planks and iron stay.
2. Telegraph line (laid anew 24 Dec 2026): field telegraph poles behind each support trench every 256 u, as ONE line from the terrain edge in the north to the one in the south; the skybox takes it on
   (tools/edge_plan.py is the plan of both). Posts stand upright on their own ground, the wires are a model of their own (tools/p_edge.py te_wires) laid from insulator to insulator, so they meet the next
   post on any slope. Some posts lean, a few are shot down, some spans are cut. The generated poles of 5x_extend are taken out; skink52's never. No collision outside play.
3. Crater scorch: csgo_static_overlay meshes (tools/p_craters.py materials) lying 0.75 u over the final ground in the larger shell holes
   (layout.CRATERS that are real holes in the built ground, dry ones only), in vis group tw_craters: no physics, no shadows, lightmapped.
   Grouped into one mesh per 2048-u cell. 24 Dec 2026: cut from the ground's own faces (crater_patch), not an 18-u grid of its own: the
   grid's flat pieces cut through the ground between its corners (14 % of its area lay under it), which showed as jagged mud.
4. Distant gun flashes: rigs far behind each side's lines (tw_gunflash_<ct|t>_N, info_particle_system tools/p_gunflash.py, start_active
   0) and one far rumble emitter per side (tw_gunflash_snd_<ct|t>, point_soundevent tw.gunflash_boom). src/modules/74_weather.js
   ripples them in the dark only.
skink52's own objects (vis group tw_user or none) are never touched.
Level: "simulated" (patch_guard --strict, check_float on the output); not seen in CS2 (docs/TESTING.md Y17). AI-generated (Claude) for skink52.
"""
import argparse, importlib.util, json, math, os, subprocess, sys, time, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
REPO = os.path.normpath(os.path.join(PROJ, '..', '..'))
OUT = os.path.join(PROJ, 'out')
sys.path.insert(0, HERE)
import layout as LY        # noqa: E402
sys.path.remove(HERE)


def _load(name, fn):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, fn))
    mod = importlib.util.module_from_spec(spec); sys.modules[name] = mod; spec.loader.exec_module(mod)
    return mod


CF = _load('tw_check_float', 'check_float.py')
PS = _load('tw_patch_seams', 'patch_seams.py')
sys.path[:] = [os.path.join(REPO, 'tools')] + [p for p in sys.path if os.path.normcase(os.path.abspath(p or '.')) != os.path.normcase(HERE)]
import vmapedit as V      # noqa: E402
import dmx                # noqa: E402
import safepath           # noqa: E402

MDL = lambda n: 'models/tw/%s/%s.vmdl' % (n, n)
KEYS = dict(rendercolor='255 255 255', skin='default', solid='6', bakelighting='1', disableshadows='0', lodlevel='-1', baketoworld='0',
            rendertocubemaps='1')
SND_KEYS = [('startOnSpawn', '0'), ('toLocalPlayer', '0'), ('stopOnNew', '0'), ('saveAndRestore', '0'), ('vscripts', ''), ('parentname', ''),
            ('sourceEntityName', ''), ('sourceEntityAttachment', ''), ('volume', '1'), ('pitch', '1')]
SWAP_FROM = {'revet_planks_a': 64, 'revet_planks_b': 64, 'revet_planks_a_128': 128, 'revet_planks_b_128': 128}
P_WATTLE, P_HURDLE = 0.20, 0.15
CRATER_R = 62.0                      # smaller holes get no scorch
CRATER_MAX = 90
CRATER_GAP = 0.75                    # the scorch over the ground, at right angles to it
CRATER_STEP = 0.1                    # two scorches that overlap: the later one this much higher (cut from the same ground they would lie in one plane)
CRATER_NZ = 0.25                     # steeper ground (trench and pit walls, over 75 degrees) gets none
CRATER_RIM = 0.4655                  # the scorch textures are clear outside this radius (uv; measured 0.4615 on tools/p_craters.py's masks)
CRATER_MATS = ['materials/tw/craters/tw_crater_%s.vmat' % k for k in 'abc']
FLASH_X = 7400.0                     # far behind each side (the hangars stand at 6150); inside the map's bounds
FLASH_Y = (-3600.0, -2200.0, -800.0, 800.0, 2200.0, 3600.0)
FLASH_Z = 380.0
SND_Z = 300.0
GROUP_POLE, GROUP_CRATER, GROUP_FLASH = 'tw_dress', 'tw_craters', 'tw_gunflash'


def hsh(*v):
    return (zlib.crc32(('%s' % (v,)).encode()) & 0xffffffff) / 4294967296.0


def ground(ctx, x, y, zmax=600.0):
    """highest world surface (sheets, terrain) under x, y below zmax, or None"""
    G = ctx['G']; T, S = ctx['T'], ctx['S']
    ids = np.array(ctx['cell'].get((int(x // G), int(y // G)), ()), int)
    if not len(ids): return None
    ids = ids[S[ids] < 0]
    if not len(ids): return None
    zs = CF.tops(T[ids], x, y)
    zs = zs[np.isfinite(zs) & (zs < zmax)]
    return float(zs.max()) if len(zs) else None


def prop_near(ctx, x, y, r):
    for p in ctx['sc']['props']:
        o = p['o']
        if abs(o[0] - x) < r and abs(o[1] - y) < r and math.hypot(o[0] - x, o[1] - y) < r: return p
    return None


def plan_revet(m):
    out = []
    for e in m.entities():
        if m.cls(e) != 'prop_static' or (m.g(e, b'customVisGroup') or b'') != b'tw_gen': continue
        mdl = m.P(e, 'model', '') or ''
        n = mdl.rsplit('/', 1)[-1][:-5] if mdl.endswith('.vmdl') else ''
        if n not in SWAP_FROM: continue
        o = m.origin(e)
        h = hsh('revet', int(math.floor(o[1] / 384.0)), int(math.copysign(1, o[0])), int(abs(o[0]) > 1800))
        kind = 'wattle' if h < P_WATTLE else 'hurdle' if h < P_WATTLE + P_HURDLE else None
        if kind is None: continue
        to = 'revet_%s%s' % (kind, '_128' if SWAP_FROM[n] == 128 else '')
        out.append(dict(e=e, frm=n, to=to, at=[round(float(v), 1) for v in o]))
    return out


def plan_poles(ctx, m):
    """the whole telegraph line, from the terrain edge in the north to the one in the south (24 Dec 2026; it used to be two lines of posts with gaps, and nothing in the north). tools/edge_plan.py holds the
    plan, patch_extend_sky.py takes it on in the 3D skybox. -> props to add, the generated poles of 5x_extend to take out, spots without a post"""
    sys.path.append(HERE)                                        # taken off above; at the end, so the repo's vmapedit and dmx stay first
    import edge_plan as EP
    from ext2 import dist, trench_rects
    from look_lib import Owner
    own = Owner(); old = []
    for e in m.entities():
        mo = (m.P(e, 'model', '') or '') if m.cls(e) == 'prop_static' else ''
        if '/tl_telepole' in mo and not own.users(mo, (m.g(e, b'customVisGroup') or b'').decode(), [float(v) for v in m.origin(e)]): old.append(e)
    pr = [p for p in ctx['sc']['props'] if '/tl_telepole' not in p['model'] and '/ground/' not in p['model'] and 'weed' not in p['model'] and 'grass' not in p['model']]
    XY = np.array([p['o'][:2] for p in pr], float); trunk = np.array(['tree' in p['model'] for p in pr]); south = {s: trench_rects(s, EP.EDGE - 700)[0] for s in (1, -1)}
    out, skipped = [], []
    for s in (1, -1):
        ys = [y for y in EP.STATIONS if abs(y) <= 6272.0]

        def free(x, y):
            if abs(y) > 6144: return 0 if abs(x - s * EP.line_x(y, s)) < .01 else None                  # the skybox's first post
            ax = abs(x); d = float(LY.trench_dist(np.array([ax]), np.array([y]))[0][0])
            if y < -900: d = min(d, float(dist(south[s], np.array([ax]), np.array([y]))[0][0]))
            if d < 52 or 2000 < ax < 2240 and -1470 < y < -850: return None                               # trenches, the mine mouths
            if any(math.hypot(x - c[0], y - c[1]) < c[2] * 1.15 for c in LY.CRATERS) or any(math.hypot(ax - LY.station_x(sy), y - sy) < 200 for sy in LY.SHELTER_Y): return None
            z = [ground(ctx, x + u, y + v) for u, v in ((0, 0), (22, 0), (-22, 0), (0, 22), (0, -22))]
            if any(q is None for q in z) or max(z) - min(z) > 22 or z[0] < -40: return None
            r = float(np.hypot(*(XY - (x, y)).T).min()); return None if r < 40 else 1 if r < 60 else 0

        def cross(x0, y0, x1, y1):
            a, d = np.array([x0, y0]), np.array([x1 - x0, y1 - y0]); t = np.clip(((XY - a) @ d) / (d @ d), 0, 1); return 25. * int((trunk & (np.hypot(*(XY - a - t[:, None] * d).T) < 20)).sum())
        xs = EP.route(s, ys, free, cross)
        posts = [(x, y, 0. if x is None else EP.Z_SKY[s, y > 0] if abs(y) > 6144 else ground(ctx, x, y)) for x, y in zip(xs, ys)]
        skipped += [dict(side=s, y=round(y), why='no clear ground within 96 u') for x, y in zip(xs, ys) if x is None]
        for mo, o, an, sc, why in EP.line_props(s, posts, lambda y: abs(y) <= 6144):
            play = -1100 < o[1] < 2600; post = 'wires' not in mo
            out.append(dict(model=EP.TW(mo), origin=list(o), angles=list(an), scale=list(sc), why=why, keys=dict(solid='6' if play and post else '0', bakelighting='1' if post and abs(o[1]) < 1000 else '0', disableshadows='0' if post and play else '1', rendertocubemaps='0')))
    return out, old, skipped


def plan_craters(ctx, water):
    picks, skipped = [], []
    cand = sorted([c for c in LY.CRATERS if c[2] >= CRATER_R], key=lambda c: -c[2])
    for (cx, cy, r, dep) in cand:
        if len(picks) >= CRATER_MAX: break
        if any(math.hypot(cx - p[0], cy - p[1]) < (r + p[2]) * 0.9 for p in picks): continue
        zc = ground(ctx, cx, cy);
        rim = [ground(ctx, cx + r * math.cos(a), cy + r * math.sin(a)) for a in np.linspace(0, 2 * np.pi, 8, endpoint=False)]
        rim = [z for z in rim if z is not None]
        if zc is None or len(rim) < 6: skipped.append(dict(at=[round(cx), round(cy)], why='no ground')); continue
        if np.median(rim) - zc < 0.12 * r: skipped.append(dict(at=[round(cx), round(cy)], why='not a hole in the built ground')); continue
        if any(abs(w[0] - cx) < r * 1.6 and abs(w[1] - cy) < r * 1.6 and w[2] > zc - 2 for w in water):
            skipped.append(dict(at=[round(cx), round(cy)], why='water in it')); continue
        d, _ = LY.trench_dist(np.array([abs(cx)]), np.array([cy]))
        if float(d[0]) < r * 1.7 + 24: skipped.append(dict(at=[round(cx), round(cy)], why='too near a trench')); continue
        picks.append((float(cx), float(cy), float(r)))
    return picks, skipped


def split02(q):
    """CS2's own cut of a quad (measured on the compiled map, 24 Dec 2026, all 140,291 ground quads): corner 0 to 2, unless the other
    diagonal is shorter by more than 0.5 % (1.01 in squares)"""
    return 1.01 * ((q[1] - q[3]) ** 2).sum() >= ((q[0] - q[2]) ** 2).sum()


def ground_faces(m, picks):
    """the drawn ground (terrain and sheets) round the picked holes: [(corners, corner normals)], and their boxes in x and y (least, most)"""
    out = []; R = np.array([(cx, cy, r / 0.6) for cx, cy, r in picks])
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh' or (m.g(n, b'customVisGroup') or b'') != b'tw_gen': continue
        ms = m.g(m.g(n, b'meshData'), b'materials') or []
        if len(ms) != 1 or not any(t in ms[0].decode() for t in CF.TP.A.terrain_mats): continue
        if any(m.g(n, b'origin')) or any(m.g(n, b'angles')): sys.exit('patch_dress: a ground mesh is not at the origin; nothing written')
        mi = PS.mesh_info(m, n); P = mi['P']; lo, hi = P.min(0), P.max(0)
        if not ((R[:, 0] + R[:, 2] > lo[0]) & (R[:, 0] - R[:, 2] < hi[0]) & (R[:, 1] + R[:, 2] > lo[1]) & (R[:, 1] - R[:, 2] < hi[1])).any(): continue
        N = np.array(PS.sdata(m, mi['fst']['normal:0'])[2], float)
        for h0 in mi['fei']:
            v, d, h = [], [], h0
            while True:
                v.append(mi['vdi'][mi['evi'][h]]); d.append(mi['evd'][h]); h = mi['nxt'][h]
                if h == h0: break
            out.append((P[v], N[d]))
    return out, np.array([f[0][:, :2].min(0) for f in out]), np.array([f[0][:, :2].max(0) for f in out])


def halves(poly, a, b):
    """a convex polygon (rows x, y ...) cut by the line a -> b: (its part on the left, its part on the right)"""
    s = (b[0] - a[0]) * (poly[:, 1] - a[1]) - (b[1] - a[1]) * (poly[:, 0] - a[0]); return part(poly, s), part(poly, -s)


def part(poly, s):
    """the part of a convex polygon where s (one value per corner) is not negative; None when nothing is left"""
    s = np.where(np.abs(s) < 1e-9, 0.0, s)
    if (s >= 0).all(): return poly
    if (s <= 0).all(): return None
    out = []; n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        if s[i] >= 0: out.append(poly[i])
        if s[i] * s[j] < 0:                                      # from the same end for both faces of an edge: the same point
            p, q, u, v = (poly[i], poly[j], s[i], s[j]) if tuple(poly[i][:2]) < tuple(poly[j][:2]) else (poly[j], poly[i], s[j], s[i])
            out.append(p + (q - p) * (u / (u - v)))
    return np.array(out) if len(out) > 2 else None


def area(poly):
    x, y = poly[:, 0], poly[:, 1]; return 0.5 * float(x @ np.roll(y, -1) - y @ np.roll(x, -1))


def over_each_other(t, U):
    """which triangles U (n, 3, 2) overlap the triangle t (3, 2) by more than a touch of 0.001 u (all counter-clockwise)"""
    def apart(a, b, p):                                          # p outside the edge a -> b, all three corners
        e = b - a; s = (e[..., 0:1] * (p[..., 1] - a[..., 1:2]) - e[..., 1:2] * (p[..., 0] - a[..., 0:1])) / np.linalg.norm(e, axis=-1)[..., None]
        return (s < 1e-3).all(-1)
    off = np.zeros(len(U), bool)
    for k in range(3):
        off |= apart(np.broadcast_to(t[k], (len(U), 2)), np.broadcast_to(t[(k + 1) % 3], (len(U), 2)), U)
        off |= apart(U[:, k], U[:, (k + 1) % 3], np.broadcast_to(t, U.shape))
    return ~off


def crater_patch(ground_, cx, cy, r, k, gap=CRATER_GAP):
    """vertices, faces, per-vertex uv and per-corner normals of one crater's overlay: the texture's rim ring (0.6 of its half size) on the
    hole's rim. It is the ground's own faces, cut round where the texture ends; where two sheets of ground lie over each other only the
    upper one counts. Every corner goes straight up, so far that no face there is nearer than gap at right angles."""
    half = r / 0.6
    rot = hsh('crater', k) * 2 * math.pi
    ca, sa = math.cos(rot), math.sin(rot)
    faces, lo, hi = ground_; near = [faces[i] for i in np.nonzero(((hi > (cx - half, cy - half)) & (lo < (cx + half, cy + half))).all(1))[0]]
    tri = []                                                     # corners (x y z, normal), slope, the quad it is half of, its corners there
    for i, (P, N) in enumerate(near):
        C = np.hstack([P, N]); cut = [(j, j + 1) for j in range(1, len(P) - 1)]
        loops = [(0, a, b) for a, b in cut] if len(P) != 4 or split02(P) else [(1, 2, 3), (1, 3, 0)]
        for l in loops:
            n = PS.newell(P[list(l)]); q = C[list(l)]
            if area(q) > 1e-6: tri.append((q, float(n[2]), i))
    key = lambda p: (round(p[0], 2), round(p[1], 2), round(p[2], 2))
    lift = {}
    for q, nz, _ in tri:
        if nz < CRATER_NZ: continue
        for p in q: lift[key(p)] = max(lift.get(key(p), 0.0), gap / nz)
    ring = [(cx + half * 2 * CRATER_RIM / math.cos(math.pi / 20) * math.cos(a), cy + half * 2 * CRATER_RIM / math.cos(math.pi / 20) * math.sin(a))
            for a in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
    lo = np.array([q[:, :2].min(0) for q, _, _ in tri]); hi = np.array([q[:, :2].max(0) for q, _, _ in tri])
    flat = np.array([q[:, :2] for q, _, _ in tri])
    pl = np.array([np.linalg.solve(np.column_stack([q[:, :2], np.ones(3)]), q[:, 2]) for q, _, _ in tri])      # z = a x + b y + c
    P, F, NF, idx, whole = [], [], [], {}, {}

    def put(rows, up):
        """one face: rows x, y, z, normal; up = the lift of each corner; corners closer than 0.02 u to the line between their neighbours go"""
        keep = list(range(len(rows))); i = 0
        while i < len(keep) and len(keep) > 2:
            a, b, c = (rows[keep[t % len(keep)]][:2] for t in (i - 1, i, i + 1)); e = c - a
            if abs(e[0] * (b[1] - a[1]) - e[1] * (b[0] - a[0])) < 0.02 * max(math.hypot(*e), 1e-9): del keep[i]; i = 0
            else: i += 1
        if len(keep) < 3: return
        l = []; c = []
        for p, u in ((rows[t], up[t]) for t in keep):
            v = idx.setdefault(key((p[0], p[1], p[2] + u)), len(P))
            if v == len(P): P.append((p[0], p[1], p[2] + u))
            if v not in l: l.append(v); c.append(p[3:6] / np.linalg.norm(p[3:6]))
        if len(l) > 2: F.append(l); NF.append(c)

    for i, (q, nz, src) in enumerate(tri):
        if nz < CRATER_NZ: continue
        q = np.hstack([q, [[lift[key(p)]] for p in q]]); left = [q]
        if np.hypot(q[:, 0] - cx, q[:, 1] - cy).max() > half * 2 * CRATER_RIM:
            for a, b in zip(ring, ring[1:] + ring[:1]):
                left = [x for x in (halves(p, a, b)[0] for p in left) if x is not None]
            left = [p for p in left if area(p) > 1.0]            # crumbs on the rim, where the texture is clear
        js = np.nonzero((lo < hi[i] - 1e-3).all(1) & (hi > lo[i] + 1e-3).all(1))[0]
        for j in js[over_each_other(q[:, :2], flat[js])]:
            if j == i or not left: continue
            t = tri[j][0]; new = []
            for p in left:
                rest, off = p, []
                for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                    rest, o = halves(rest, a, b)
                    if o is not None: off.append(o)
                    if rest is None: break
                if rest is None or area(rest) < 1e-3: new.append(p); continue      # not one over the other
                over = part(rest, rest[:, 2] - np.column_stack([rest[:, :2], np.ones(len(rest))]) @ pl[j] - (0.0 if i < j else 1e-6))
                new += off + ([over] if over is not None else [])
            left = new
        left = [p for p in left if area(p) > 0.05]
        if len(left) == 1 and len(left[0]) == 3 and abs(area(left[0]) - area(q)) < 1e-6 and len(near[src][0]) == 4:      # nothing cut off: the quad again?
            whole.setdefault(src, []).append(left[0])
        else:
            for p in left: put(p, p[:, 6])
    for src, t in whole.items():
        C = near[src][0]; up = [lift.get(key(p), 0.0) for p in C]; T = C + np.array([[0, 0, u] for u in up])
        a, b = ((T[0] - T[2]) ** 2).sum(), ((T[1] - T[3]) ** 2).sum()
        if len(t) == 2 and split02(T) == split02(C) and not 0.98 < b / a < 1.02: put(np.hstack(near[src]), up)      # CS2 cuts it as it cuts the ground, whichever corner is its first
        else:
            for p in t: put(p, p[:, 6])
    if not F: return np.zeros((0, 3)), [], np.zeros((0, 2)), []
    P = np.array(P); d = P[:, :2] - (cx, cy)
    UV = np.stack([(ca * d[:, 0] + sa * d[:, 1]) / (2 * half) + 0.5, (-sa * d[:, 0] + ca * d[:, 1]) / (2 * half) + 0.5], 1)
    return P, F, UV, NF


def write_overlay(m, md, P, faces, UV, mat, normals=None):
    """PS.write_mesh with a per-vertex uv instead of the planar fit, one material, no paint; normals: per face, one for each corner (else flat)"""
    P = np.asarray(P, float)
    P, faces, at = PS.split_pinches(P, faces, dict(UV=np.asarray(UV, float)))
    UV = at['UV']
    G = PS.halfedges(faces, len(P))
    nhe, nf, nvx = G['nhe'], len(faces), G['nv']
    fn = np.array([PS.newell(P[f]) for f in faces])
    fh = G['E_face'] >= 0
    dv = G['E_dest'][fh]; ff = G['E_face'][fh]
    tex = np.zeros((nhe, 2)); nrm = np.zeros((nhe, 3)); tan = np.zeros((nhe, 4))
    tex[fh] = np.stack([UV[dv, 0], 1.0 - UV[dv, 1]], 1)
    nrm[fh] = fn[ff]; tan[fh] = [1.0, 0.0, 0.0, -1.0]
    if normals is not None:                                      # split_pinches kept the order of every face's corners
        at_ = {(f, v): n for f, (l, c) in enumerate(zip(faces, normals)) for v, n in zip(l, c)}
        nrm[fh] = [at_[f, v] for f, v in zip(ff.tolist(), dv.tolist())]
        t_ = np.array([1.0, 0.0, 0.0]) - nrm[fh] * nrm[fh][:, :1]; tan[fh, :3] = t_ / np.linalg.norm(t_, axis=1)[:, None]
    L = lambda a: [list(map(float, v)) for v in a]
    S = PS.set_arr
    S(m, md, b'vertexEdgeIndices', G['v_edge'].tolist()); S(m, md, b'vertexDataIndices', list(range(nvx)))
    S(m, md, b'edgeVertexIndices', G['E_dest'].tolist()); S(m, md, b'edgeOppositeIndices', G['E_opp'].tolist())
    S(m, md, b'edgeNextIndices', G['E_next'].tolist()); S(m, md, b'edgeFaceIndices', G['E_face'].tolist())
    S(m, md, b'edgeDataIndices', (np.arange(nhe) >> 1).tolist()); S(m, md, b'edgeVertexDataIndices', list(range(nhe)))
    S(m, md, b'faceEdgeIndices', G['f_edge'].tolist()); S(m, md, b'faceDataIndices', list(range(nf)))
    S(m, md, b'materials', [mat.encode()])

    def fill(arr, n_, values):
        dmx.set_(m.E[arr], b'size', dmx.T_INT, int(n_))
        for nm, s in PS.streams(m, arr).items():
            dd = PS.sdata(m, s)
            if nm in values: dd[2] = values[nm]
            else:
                first = dd[2][0] if dd[2] else 0
                dd[2] = [list(first) if isinstance(first, list) else first for _ in range(n_)]
    fill(m.g(md, b'vertexData'), nvx, {'position:0': L(P)})
    fill(m.g(md, b'faceVertexData'), nhe, {'texcoord:0': L(tex), 'texcoord:1': [[0.0, 0.0]] * nhe, 'normal:0': L(nrm), 'tangent:0': L(tan),
                                         'VertexPaintTintColor:0': [[1.0, 1.0, 1.0, 1.0]] * nhe, 'VertexPaintBlendParams:0': [[0.0, 0.0, 0.0, 0.0]] * nhe})
    fill(m.g(md, b'edgeData'), nhe // 2, {'flags:0': [0] * (nhe // 2)})
    fill(m.g(md, b'faceData'), nf, {'materialindex:0': [0] * nf, 'flags:0': [0] * nf, 'lightmapScaleBias:0': [0] * nf})
    sd = m.g(md, b'subdivisionData')
    if sd is not None and sd >= 0: PS.set_arr(m, sd, b'subdivisionLevels', [0] * nhe)
    return nf


def setn(m, e, k, t, v):
    for at in m.E[e]['attrs']:
        if at[0] == k: at[1] = t; at[2] = v; return
    m.E[e]['attrs'].append([k, t, v])


def main(argv=None):
    ap = argparse.ArgumentParser(description='trench dressing: woven revetments, telegraph line, crater scorch, distant gun flashes')
    ap.add_argument('--in', dest='inp', default=os.path.join(OUT, 'step9', 'chain', '8p_float.vmap'))
    ap.add_argument('--out', default=os.path.join(OUT, 'dress', 'mg_trenchwarfare_dress.vmap'))
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-guard', action='store_true')
    ap.add_argument('--stage', default=os.path.join(OUT, 'addon'))
    a = ap.parse_args(argv)
    outp = os.path.abspath(a.out)
    if not safepath.inside(OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_dress: --out must be under %s and not the input' % OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'
    rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    V.random.seed('patch_dress:%08x:%d' % (zlib.crc32(raw) & 0xffffffff, len(raw)))
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=['map_asset_references'], root=False)
    for g in (GROUP_POLE, GROUP_CRATER, GROUP_FLASH):
        if any((m.g(e, b'customVisGroup') or b'') == g.encode() for e in range(len(m.E)) if m.E[e]['type'] in (b'CMapEntity', b'CMapMesh')):
            sys.exit('patch_dress: the input already has %s objects (run it on a chain stage); nothing written' % g)
    ctx = CF.load(a.inp, a.stage)
    sc = ctx['sc']
    WT = sc['tris'][sc['kinds'] == CF.CP.K_WATER]
    water = [(float(t[:, 0].mean()), float(t[:, 1].mean()), float(t[:, 2].max())) for t in WT]
    rep = dict(tool='tools/patch_dress.py')
    # 1. revetments
    rv = plan_revet(m)
    for x in rv:
        m.setp(x['e'], 'model', MDL(x['to']))
        T['modify'][str(m.g(x['e'], b'nodeID'))] = dict(i=x['e'], fields=['kv:model'], why='%s -> %s (woven revetment run)' % (x['frm'], x['to']))
    rep['revetments'] = [dict(frm=x['frm'], to=x['to'], at=x['at']) for x in rv]
    # 2. telegraph line
    poles, old, pskip = plan_poles(ctx, m)
    for e in old: T['remove'][str(m.g(e, b'nodeID'))] = dict(i=e, why='telegraph pole of the south extension: the line is laid as one now'); m.remove_node(e)
    for p in poles:
        e = m.new_entity('prop_static', p['origin'], dict(KEYS, model=p['model'], **p['keys']), angles=p['angles'])
        setn(m, e, b'scales', dmx.T_V3, [float(v) for v in p['scale']])
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_POLE.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': 'prop_static'}, why=p['why']))
    rep['poles'] = poles; rep['poles_removed'] = len(old); rep['poles_skipped'] = pskip
    # 3. crater scorch
    picks, cskip = plan_craters(ctx, water)
    src = next(e for e in range(len(m.E)) if m.E[e]['type'] == b'CMapMesh' and (m.g(e, b'customVisGroup') or b'') == b'tw_gen')
    cells = {}; ground_ = ground_faces(m, picks); level = []
    for k, (cx, cy, r) in enumerate(picks):
        under = {l for p, l in zip(picks, level) if math.hypot(cx - p[0], cy - p[1]) < (r + p[2]) / 0.6}; level.append(next(l for l in range(len(picks)) if l not in under))
        P, F, UV, NF = crater_patch(ground_, cx, cy, r, k, CRATER_GAP + CRATER_STEP * level[k])
        if not F: cskip.append(dict(at=[round(cx), round(cy)], why='no faces')); continue
        mat = CRATER_MATS[int(hsh('cmat', k) * 3) % 3]
        cells.setdefault((int(cx // 2048), int(cy // 2048), mat), []).append((P, F, UV, NF, (cx, cy, r)))
    node_id = [max(m.g(e, b'nodeID') or 0 for e in range(len(m.E)) if m.g(e, b'nodeID') is not None) + 1]
    rep['craters'] = []
    for (gx, gy, mat), items in sorted(cells.items()):
        P, F, UV, NF, off = [], [], [], [], 0
        for p_, f_, uv_, n_, c in items:
            P.append(p_); UV.append(uv_); NF += n_; F += [[v + off for v in f] for f in f_]; off += len(p_)
            rep['craters'].append(dict(at=[round(c[0]), round(c[1])], r=round(c[2]), mat=mat.rsplit('/', 1)[-1], gap=round(CRATER_GAP + CRATER_STEP * level[picks.index(c)], 2)))
        e, md = PS.clone_mesh_node(m, src, node_id)
        nf = write_overlay(m, md, np.concatenate(P), F, np.concatenate(UV), mat, NF)
        for k_, t_, v_ in ((b'customVisGroup', dmx.T_STR, GROUP_CRATER.encode()), (b'disableShadows', dmx.T_INT, 1), (b'physicsType', dmx.T_STR, b'none'),
                           (b'bakelighting', dmx.T_BOOL, True), (b'smoothingAngle', dmx.T_FLOAT, 60.0), (b'renderToCubemaps', dmx.T_BOOL, False)):
            setn(m, e, k_, t_, v_)
        T['add'].append(dict(type='CMapMesh', why='crater scorch overlays, %d holes in cell %d,%d (%d faces)' % (len(items), gx, gy, nf)))
    rep['craters_skipped'] = cskip
    # 4. distant gun flash rigs
    ents = []
    for tg, s in (('ct', 1), ('t', -1)):
        for k, y in enumerate(FLASH_Y, 1):
            o = (s * FLASH_X, y, FLASH_Z)
            e = m.new_entity('info_particle_system', o, dict(targetname='tw_gunflash_%s_%d' % (tg, k), effect_name='particles/tw/tw_gunflash.vpcf', start_active='0'))
            dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_FLASH.encode())
            T['add'].append(dict(type='CMapEntity', **{'class': 'info_particle_system'}, name='tw_gunflash_%s_%d' % (tg, k), why='distant gun flash'))
            ents.append(dict(name='tw_gunflash_%s_%d' % (tg, k), cls='info_particle_system', origin=list(o), angles=[0, 0, 0]))
        o = (s * (FLASH_X - 600.0), 0.0, SND_Z)
        nm = 'tw_gunflash_snd_%s' % tg
        e = m.new_entity('point_soundevent', o, dict([('targetname', nm), ('soundName', 'tw.gunflash_boom')] + SND_KEYS))
        dmx.set_(m.E[e], b'customVisGroup', dmx.T_STR, GROUP_FLASH.encode())
        T['add'].append(dict(type='CMapEntity', **{'class': 'point_soundevent'}, name=nm, why='distant gun rumble'))
        ents.append(dict(name=nm, cls='point_soundevent', origin=list(o), angles=[0, 0, 0], soundName='tw.gunflash_boom'))
    # prefix: subasset counts and the new assets
    counts = {}
    for x in m.entities(): counts[m.cls(x)] = counts.get(m.cls(x), 0) + 1
    used = {m.P(e, 'model', '') for e in m.entities()} - {''}
    for attrs in m.doc.prefix:
        pre = {x[0]: x for x in attrs}
        if b'map_asset_references' in pre:
            have = [v.decode() if isinstance(v, bytes) else v for v in pre[b'map_asset_references'][2]]
            new = [x for x in sorted(used) + CRATER_MATS if x not in have and ('/tw/' in x)]
            pre[b'map_asset_references'][2] = list(pre[b'map_asset_references'][2]) + [x.encode() for x in new]
        if b'map_subasset_reference_names' in pre:
            names = sorted(counts)
            pre[b'map_subasset_reference_types'][2] = [b'entity'] * len(names)
            pre[b'map_subasset_reference_names'][2] = [nm.encode() for nm in names]
            pre[b'map_subasset_reference_counts'][2] = [counts[nm] for nm in names]
            T['prefix'] += ['map_subasset_reference_counts', 'map_subasset_reference_names', 'map_subasset_reference_types']
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    if T['remove']: m.prune()
    n = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1)
    rep['gunflash'] = ents
    json.dump(rep, open(rp, 'w'), indent=1)
    ej = os.path.join(OUT, 'step25', 'patch_dress.entities.json'); os.makedirs(os.path.dirname(ej), exist_ok=True)
    json.dump(dict(tool='tools/patch_dress.py', entities=ents), open(ej, 'w'), indent=1)
    nw = sum(1 for x in rv if 'wattle' in x['to'])
    print('  revetments: %d woven (%d wattle, %d hurdle)' % (len(rv), nw, len(rv) - nw))
    print('  telegraph line: %d posts, %d whole spans, %d shot through, %d old poles out (%d spots without a post)' % (sum('pole' in p['model'] for p in poles), sum('te_wires.' in p['model'] for p in poles), sum('te_wires_end' in p['model'] for p in poles), len(old), len(pskip)))
    print('  crater scorch: %d holes in %d meshes (%d skipped: %s)' % (len(rep['craters']), len(cells), len(cskip),
          ', '.join('%s %d' % (w, sum(1 for s in cskip if s['why'] == w)) for w in sorted({s['why'] for s in cskip}))))
    print('  gun flash rigs: %d' % len(ents))
    print('patched map: %s (%d bytes); %.1f s' % (outp, n, time.time() - t0))
    if not a.no_guard:
        r = subprocess.run([sys.executable, os.path.join(HERE, 'patch_guard.py'), a.inp, outp, tp, '--strict', '--report',
                            os.path.splitext(outp)[0] + '.guard.json'], capture_output=True, text=True)
        print(r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr[-400:])
        if r.returncode: sys.exit('patch_dress: GUARD FAILED')


if __name__ == '__main__':
    main()
