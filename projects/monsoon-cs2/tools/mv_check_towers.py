"""Does the collision of the rock towers and boulders follow the rock you see, and can anybody stand on their tops?  AI-generated (Claude) for skink52.

Why (playtest 14, 26 Dec 2026, skink52: "the large pillars of stone have clips that go quite high ... have the tops be convex, so that it's hard for players
to stand on them"): a flat, invisible player clip stood 200-260 u over every tower nobody lands on and over every boulder. A man let out of a helicopter
stood in the air on it, or was stuck inside it. What the helicopters fly against is another matter: the script moves them and feels ahead with
Instance.TraceLine, which goes through player clips (docs/reference/cs_script-notes.md, IRONFRAME's playtest of 10 Nov 2026), so for them only the rock counts.

usage: python mv_check_towers.py <map.vmap>      the rocks and clips of a map (read only, about 1 minute, processor only)
       python mv_check_towers.py --build         the same from the generator's own functions, without writing a map
       [--json out.json] [--lids]                --lids: every other player clip of the map too, how far its lid stands over what is drawn under it
One line a rock. FAIL (exit 1) = one of these limits is broken:
  heli   u the solid a helicopter's trace meets stands outside the drawn rock (invisible solid world mesh or prop near it)     <= 24
  lid    u the player clip's surface is away from the nearest rock, most, over the top 30 % of the rock                          <= 24
  side   the same below that: p95 / most. There the clip slopes from the outer edge of a ledge up to the wall (nobody stands on a ledge), and it holds the
         map's edge near the ground (mv_rockclip edge): meant to stand off, so it is told, not judged
  facet  the shallowest face (degrees) a player can touch on the upper half, clip and rock together                              >= 50
  stand  u2 where a 32 x 32 box dropped on it comes to rest: no way down steeper than 45.6 degrees (ledges, rims, flats, saddles, pockets)    = 0
         but for the knobs: any shape has a highest point, and a flat-bottomed box can balance on it. Whoever rests there touches a trigger_push (mv_tip_*)
  knobs  how many of those there are; stay: u2 on them from where the push does not lead down and off within 64 u                              = 0
Crowns meant for landing (layout.KARST_LANDABLE) are flat on purpose, and their clip ends below the crown: lid (the slopes over the ledges
under it), facet and stand are told, not judged."""
import json, math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ROCK = 'hr_ancient_blend_groundrock04-groundmoss02-wet-b'
WALK, HALF, ST, FACET, GAP = 45.6, 16.0, 2.0, 50.0, 24.0


# ---------------------------------------------------------------- the solids
def raster(T, x0, y0, nx, ny, ST=ST):
    """the highest surface of triangles T over a grid ST apart (nx, ny), -1e9 where there is none"""
    Z = np.full((nx, ny), -1e9); lo, hi = T.min(1), T.max(1)
    i0 = np.maximum(np.ceil((lo[:, 0] - x0) / ST), 0).astype(int); i1 = np.minimum(np.floor((hi[:, 0] - x0) / ST), nx - 1).astype(int)
    j0 = np.maximum(np.ceil((lo[:, 1] - y0) / ST), 0).astype(int); j1 = np.minimum(np.floor((hi[:, 1] - y0) / ST), ny - 1).astype(int)
    for q in np.nonzero((i1 >= i0) & (j1 >= j0))[0]:
        a, b, c = T[q]; den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-6: continue
        X = x0 + ST * np.arange(i0[q], i1[q] + 1)[:, None]; Y = y0 + ST * np.arange(j0[q], j1[q] + 1)[None]
        u = ((b[1] - c[1]) * (X - c[0]) + (c[0] - b[0]) * (Y - c[1])) / den; v = ((c[1] - a[1]) * (X - c[0]) + (a[0] - c[0]) * (Y - c[1])) / den; w = 1 - u - v
        s = Z[i0[q]:i1[q] + 1, j0[q]:j1[q] + 1]; np.maximum(s, np.where((u >= -1e-6) & (v >= -1e-6) & (w >= -1e-6), u * a[2] + v * b[2] + w * c[2], -1e9), out=s)
    return Z


def samples(T, d):
    """points on triangles T, about d apart"""
    n = np.ceil(np.sqrt((np.linalg.norm(T - np.roll(T, 1, 1), axis=2) ** 2).max(1)) / d).astype(int); out = []
    for m in np.unique(n):
        m_ = max(1, m); ab = np.array([(i / m_, j / m_) for i in range(m_ + 1) for j in range(m_ + 1 - i)]); t = T[n == m]
        out.append((t[:, None, 0] + ab[None, :, :1] * (t[:, None, 1] - t[:, None, 0]) + ab[None, :, 1:] * (t[:, None, 2] - t[:, None, 0])).reshape(-1, 3))
    return np.concatenate(out)


def inside(T, P):
    """points in a solid of T (outward faces; solids may overlap and be open at the bottom): the faces over it, up-facing + 1, down-facing - 1"""
    a, b, c = T[:, 0], T[:, 1], T[:, 2]; den = (b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]); k = np.abs(den) > 1e-6
    a, b, c, den = a[k], b[k], c[k], den[k]; sg = np.sign((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])); out = np.zeros(len(P), bool)
    for s in range(0, len(P), 2000):
        p = P[s:s + 2000] + (0.013, 0.017, 0.0); x, y = p[:, :1], p[:, 1:2]
        u = ((b[:, 1] - c[:, 1]) * (x - c[:, 0]) + (c[:, 0] - b[:, 0]) * (y - c[:, 1])) / den; v = ((c[:, 1] - a[:, 1]) * (x - c[:, 0]) + (a[:, 0] - c[:, 0]) * (y - c[:, 1])) / den; w = 1 - u - v
        out[s:s + 2000] = (((u > 0) & (v > 0) & (w > 0) & (u * a[:, 2] + v * b[:, 2] + w * c[:, 2] > p[:, 2:])) * sg).sum(1) > 0
    return out


def tilt(T):
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); l = np.linalg.norm(n, axis=1); return np.degrees(np.arccos(np.clip(n[:, 2] / np.maximum(l, 1e-9), -1, 1))), l / 2


def measure(rock, clip, pushes=()):
    """rock, clip: triangles (clip may be None) -> the numbers of one rock"""
    from scipy import ndimage
    from scipy.spatial import cKDTree
    lo, hi = rock.min((0, 1)), rock.max((0, 1)); ST = 2.0; al = rock if clip is None else np.concatenate([rock, clip]); g0, g1 = al.min((0, 1))[:2] - 24, al.max((0, 1))[:2] + 24
    nx, ny = (int((g1[k] - g0[k]) / ST) + 1 for k in (0, 1)); Zr = raster(rock, g0[0], g0[1], nx, ny, ST); Zc = Zr * 0 - 1e9 if clip is None else raster(clip, g0[0], g0[1], nx, ny, ST)
    half = (lo[2] + hi[2]) / 2 + 35.0; r = dict(top=float(hi[2]), clip_top=float(clip[..., 2].max()) if clip is not None else None)
    # the clip's surface to the rock's
    r['lid'] = r['side'] = r['side95'] = 0.0
    if clip is not None:
        P = samples(clip, 14.0); P = P[P[:, 2] > clip[..., 2].min() + 1]; P = P[::1 + len(P) // 15000]; P = P[~inside(rock, P)]; d = cKDTree(samples(rock, 8.0)).query(P)[0]; u_ = P[:, 2] > hi[2] - 0.3 * (hi[2] - lo[2])
        if u_.any(): r['lid'] = float(d[u_].max())
        if (~u_).any(): r['side'], r['side95'] = float(d[~u_].max()), float(np.percentile(d[~u_], 95))
    # what a player's box rests on: the highest solid under its 32 x 32 u
    Z = np.maximum(Zr, Zc); H = ndimage.maximum_filter(Z, size=int(2 * HALF / ST) + 1, mode='constant', cval=-1e9); d = 8.0; best = np.full(H.shape, -1e9)
    for a in np.arange(16) * math.pi / 8:
        i, j = int(round(d * math.cos(a) / ST)), int(round(d * math.sin(a) / ST)); S = np.full(H.shape, -1e9); sx, sy = slice(max(0, -i), H.shape[0] - max(0, i)), slice(max(0, -j), H.shape[1] - max(0, j))
        S[sx, sy] = H[slice(max(0, i), H.shape[0] - max(0, -i)), slice(max(0, j), H.shape[1] - max(0, -j))]; best = np.maximum(best, (H - S) / (ST * math.hypot(i, j)))
    up = H > half; flat = up & (best < math.tan(math.radians(WALK))); gx = g0[0] + ST * np.arange(nx)[:, None]; gy = g0[1] + ST * np.arange(ny)[None]; r['knobs'] = r['stay'] = 0
    # a peak's or pinnacle's knob: who rests there touches its trigger_push; along the push the way must lead down and off it ("stay": u2 from where it does not)
    for (a, b, yaw) in pushes:
        if not (g0[0] < (a[0] + b[0]) / 2 < g1[0] and g0[1] < (a[1] + b[1]) / 2 < g1[1]): continue
        m = flat & (gx > a[0] - HALF + 1) & (gx < b[0] + HALF - 1) & (gy > a[1] - HALF + 1) & (gy < b[1] + HALF - 1) & (H < b[2]) & (H > a[2] - 4); r['knobs'] += bool(m.any()); flat &= ~m; q = np.argwhere(m); hs = H[m]; lo_ = hs.copy(); stuck = np.zeros(len(q), bool)
        for d_ in np.arange(ST, 64.0, ST):
            w = (q + np.round(d_ / ST * np.array([math.cos(math.radians(yaw)), math.sin(math.radians(yaw))])).astype(int)).clip(0, [nx - 1, ny - 1]); h_ = H[w[:, 0], w[:, 1]]; stuck |= h_ > lo_ + 4.0; lo_ = np.minimum(lo_, h_)
        r['stay'] += float((stuck | (lo_ > hs - 20.0)).sum() * ST * ST)
    lab, n = ndimage.label(flat, np.ones((3, 3))); spots = []
    for k, s in enumerate(ndimage.find_objects(lab), 1):
        m = lab[s] == k; q = np.argwhere(m).mean(0); c = (float(g0[0] + ST * (s[0].start + q[0])), float(g0[1] + ST * (s[1].start + q[1])), float(H[s][m].max())); area = float(m.sum() * ST * ST)
        ij = tuple(int(round((c[w] - g0[w]) / ST)) for w in (0, 1)); air = c[2] - float(Zr[max(0, ij[0] - 4):ij[0] + 5, max(0, ij[1] - 4):ij[1] + 5].max())
        spots.append(dict(at=[round(v) for v in c], area=round(area), air=round(air) if air < 1e6 else None))
    r['spots'] = sorted(spots, key=lambda s: -s['area']); r['stand'] = sum(s['area'] for s in spots); r['in_air'] = max([s['air'] or 0 for s in spots] or [0])
    # faces open to a player on the upper half
    r['facet'] = 90.0
    for A, B in ((rock, clip), (clip, rock)):
        if A is None: continue
        t, ar = tilt(A); c = A.mean(1); k = (t < 80) & (ar > 8.0) & (c[:, 2] > half)
        for (a, b, _) in pushes: k &= ~((c[:, 0] > a[0]) & (c[:, 0] < b[0]) & (c[:, 1] > a[1]) & (c[:, 1] < b[1]) & (c[:, 2] > a[2] - 1) & (c[:, 2] < b[2]))      # the knobs' own tops
        if B is not None and k.any(): k[np.nonzero(k)[0][inside(B, c[k] + (0, 0, 0.5))]] = False
        if k.any(): r['facet'] = min(r['facet'], float(t[k].min()))
    return r


# ---------------------------------------------------------------- where they come from
def name_of(x, y):
    import layout as L, mv_ruins as R
    for (kx, ky, kr, kh, ks) in L.KARST:
        if math.hypot(x - kx, y - ky) < 60: return 'K%d%s' % (ks, ' landing' if ks in L.KARST_LANDABLE else ''), ks in L.KARST_LANDABLE
    for j, (a, b, r, h) in enumerate(L.CT_OUTCROPS):
        if math.hypot(x - a, y - b) < 60: return 'outcrop %d' % j, False
    for j, (k, a, b, r) in enumerate(R.BREAKERS):
        if k == 'boulder' and math.hypot(x - a, y - b) < 60: return 'breaker %d' % j, False
    return 'edge rock', False


def from_map(path):
    import mv_check_volumes as CV, vmap_digest as VD
    class M(CV.Map):
        def __init__(s, path):
            s.E = list(VD.elements(path)); s.c = {}; s.m = []; s.push = []; par = {}
            for i, e in enumerate(s.E):
                for k, ty, v in e[3]:
                    if k == b'children' and ty == 33:
                        for j in v: par[j] = i
            for i, e in enumerate(s.E):
                if e[0] != b'CMapMesh': continue
                p = par.get(i, 0); kv = {}
                if s.E[p][0] == b'CMapEntity': kv = {k: v.decode('utf-8', 'replace') if isinstance(v, bytes) else v for k, v in s.at(s.at(p)['entity_properties']).items()}
                if kv and kv.get('classname') != 'trigger_push': continue
                T, mi, mats = s.mesh(i)
                if kv: s.push.append((T.min((0, 1)), T.max((0, 1)), float((kv.get('pushdir') or '0 0 0').split()[1]))); continue
                s.m.append((T, mi, [x.lower() for x in mats], s.at(i).get('physicsType')))
    m = M(path); rocks, clips, hid, drawn = [], [], [], []
    for T, mi, mats, phys in m.m:
        ph = b'none' not in (phys if isinstance(phys, bytes) else str(phys).encode())
        if any('toolsplayerclip' in x for x in mats): clips.append(T); continue
        if any(ROCK in x for x in mats) and 300 < np.ptp(T[..., 2]) and max(np.ptp(T[..., 0]), np.ptp(T[..., 1])) < 1000 and len(T) in range(400, 5000) and len(T) not in (1184, 1192): rocks.append(T); continue
        inv = np.array([any(q in x for q in ('toolsnodraw', 'toolsinvisible', 'toolsclip')) for x in mats])
        if ph and inv.all(): hid.append(T)
        if ph and not inv.all() and not any('materials/tools/' in x for x in mats): drawn.append(T[~inv[mi]])
    out = []
    for T in rocks:
        c = (T.min((0, 1)) + T.max((0, 1))) / 2; k = [q for q in clips if len(q) > 200 and np.hypot(*((q.min((0, 1)) + q.max((0, 1))) / 2 - c)[:2]) < 60]
        lo, hi = T.min((0, 1)) - 24, T.max((0, 1)) + 24; h = [q for q in hid if (q.max((0, 1)) > lo).all() and (q.min((0, 1)) < hi).all()]
        nm, land = name_of(float(np.median(T[..., 0])), float(np.median(T[..., 1])))
        out.append((nm, land, T, np.concatenate(k) if k else None, len(h)))
    return out, m.push, clips, drawn


class _W:
    """a World that keeps the clips and drops the rest"""
    def __init__(s, karst): s.karst, s.clips, s.sites = karst, [], dict(nonav=[], landing=[], vis_blockers=[])
    def clip(s, sh): V = np.asarray(sh[0], float); s.clips.append(np.array([[V[f[0]], V[f[k]], V[f[k + 1]]] for f in sh[1] for k in range(1, len(f) - 1)]))
    def __getattr__(s, k): return lambda *a, **kw: None


def from_generator():
    import vmesh; vmesh.mesh_node = lambda *a, **k: None; vmesh.polymesh_open = lambda *a, **k: None
    import layout as L, mv_terrain as TER, mv_karst as KA, mv_places as PL, mv_ruins as R
    tri = lambda q: np.array([[q['V'][f[0]], q['V'][f[k]], q['V'][f[k + 1]]] for f in q['F'] for k in range(1, len(f) - 1)]); out = []
    W = PL.W = _W([]); W.group = None
    for k in L.KARST: W.karst.append(TER.karst_mesh(k[0], k[1], k[2], k[3], k[4], k[4] in L.KARST_LANDABLE, None))
    PL.karst_dressing()
    for k, c in zip(L.KARST, W.clips): out.append(name_of(k[0], k[1]) + (tri(KA._SPOTS[k[4]]), c, 0))
    o = R.karst_boulder; push = []
    def bould(W_, x, y, r, H, seed, name):
        n = len(W.clips); W.group = None; kk = o(W, x, y, r, H, seed, name); out.append((name.replace('foot_boulder_', 'edge rock ').replace('breaker_boulder_', 'breaker ').replace('ct_outcrop_', 'outcrop '), False, tri(KA.finish.last), W.clips[n], 0)); return kk
    R.karst_boulder = bould
    for q in ('dress_boulder', 'rubble_mound', 'ruin_wall'): setattr(R, q, lambda *a, **k: None)
    rng = np.random.RandomState(1)
    for (a, b) in L.foot_lines():
        if (tuple(map(float, a)), tuple(map(float, b))) in getattr(L, 'FOOT_NATURAL', set()):
            a, b = np.asarray(a, float), np.asarray(b, float); ek = R._edge_key(a, b); R.foot_natural(W, a, b, np.random.RandomState(ek), ek, '%08x' % ek)
    for j, (kind, x, y, a) in enumerate(R.BREAKERS):
        if kind != 'wall': bould(W, x, y, a, R.BOULDER_H, 31 + j, 'breaker_boulder_%d' % j)
    for j, (x, y, r, H) in enumerate(R.CT_OUTCROPS): bould(W, x, y, r, H, 61 + j, 'ct_outcrop_%d' % j)
    push = [(np.array(p[:3]) - (KA.TIP_HALF, KA.TIP_HALF, 6.0), np.array(p[:3]) + (KA.TIP_HALF, KA.TIP_HALF, KA.TIP_UP), p[3]) for p in KA.TIPS]
    return out, push, [], []


def lids(rocks, clips, drawn):
    """every other clip: its lid over the highest drawn solid under it, by what it stands on"""
    D = np.concatenate(drawn + [q[2] for q in rocks]); lo, hi = D.min(1), D.max(1); own = [q[3] for q in rocks if q[3] is not None]; out = []
    for c in clips:
        a, b = c.min((0, 1)), c.max((0, 1))
        if b[2] < -2000 or any(np.abs(a - o.min((0, 1))).max() < 1 and np.abs(b - o.max((0, 1))).max() < 1 for o in own): continue
        s = (lo[:, 0] < b[0]) & (hi[:, 0] > a[0]) & (lo[:, 1] < b[1]) & (hi[:, 1] > a[1])
        z = raster(D[s], a[0] + 0.5, a[1] + 0.5, max(1, int((b[0] - a[0]) / ST)), max(1, int((b[1] - a[1]) / ST))).max() if s.any() else -1e9
        thin = min(b[0] - a[0], b[1] - a[1]); out.append((float(b[2] - z), a.round().tolist(), b.round().tolist(), len(c), thin))
    return sorted(out, key=lambda q: -q[0])


def main(a):
    js = a[a.index('--json') + 1] if '--json' in a else None; rocks, push, clips, drawn = from_generator() if '--build' in a else from_map(next(q for q in a if q.lower().endswith('.vmap')))
    bad = 0; rec = []; print('%-26s %6s %6s | %5s %5s %11s %6s %7s %6s %5s %5s' % ('rock', 'top z', 'clip z', 'heli', 'lid', 'side p95/mx', 'facet', 'stand', 'air u', 'knobs', 'stay'))
    for nm, land, T, c, hid in sorted(rocks, key=lambda q: (q[0][0] != 'K', q[0])):
        r = measure(T, c, push); f = []
        if hid: f.append('heli')
        if not land and r['lid'] > GAP: f.append('lid')
        if not land and r['facet'] < FACET: f.append('facet')
        if not land and r['stand']: f.append('stand')
        if not land and r['stay']: f.append('stay')
        bad += bool(f); rec.append(dict(r, name=nm, landing=land, fails=f))
        print('%-26s %6.0f %6s | %5s %5.0f %5.0f /%4.0f %6.1f %7.0f %6.0f %5d %5.0f  %s' % (nm, r['top'], '-' if r['clip_top'] is None else '%.0f' % r['clip_top'], '%d inv' % hid if hid else '0', r['lid'], r['side95'], r['side'], r['facet'], r['stand'], r['in_air'], r['knobs'], r['stay'], 'FAIL ' + ' '.join(f) if f else 'ok'), flush=True)
    print('%d rocks, %d fail' % (len(rocks), bad))
    if '--lids' in a and clips:
        q = lids(rocks, clips, drawn); print('other player clips: %d. Lid over the highest drawn solid under it: ' % len(q) + ', '.join('%d over %d u' % (sum(x[0] > g for x in q), g) for g in (400, 200, 100, 24)))
        for x in q: print('   %5.0f  %s .. %s' % (x[0], x[1], x[2]))
    if js: json.dump(rec, open(js, 'w'), indent=1)
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
