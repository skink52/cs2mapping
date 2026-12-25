"""mg_monsoon readability and fairness audit (round 5, R11). REPORT ONLY: it reads the vmap, check_play's scene and mv_shots' PNGs and
changes nothing. Everything it says is simulated (an offline height grid and offline renders), not seen in game.

usage: mv_readability.py <map.vmap> [--shots <dir>[,<dir>...]] [--json out.json] [--sheet out.png] [--cache <dir>] [--only a,b,c]
                         [--top N]
defaults: --shots out/ov7/gen8 if it exists, else out/ov7/gen7a_r4, else out/ov7/gen7a; --json out/ov7/readability_gen8.json;
          --sheet next to the json (<json stem>_squint.png); --cache next to the json (<json stem>_cache)

 a squint     (Blendo's squint test) every shot_*.png is turned to luma, Gaussian blurred at SIGMA_FRAC (1/40) of its width on the
              GPU (moderngl compute; scipy only when no GL 4.3 context can be made, and the report says so), then the blob-against-
              surround contrast |blur(s) - blur(4 s)| is taken and its local peaks (one per 2 s x 2 s window) over both PEAK_FLOOR and
              PEAK_REL x the frame's strongest are counted as focal points. A view with more than FOCAL_MAX (3) is flagged: the eye
              has no single place to go. Writes a contact sheet (the squinted frame, peaks ringed and numbered, flagged views framed
              red; with two or more --shots dirs a side-by-side sheet of the views they share)
 b band       (Riot's player-height band) along every lane (layout.ROADS, sampled every LANE_STEP u at eye height, both directions)
              the farthest lane point a viewer still sees (check_play's soft sight grid: solids, tree crowns, tall grass) is a sightline
              end when it is LANE_MIN u or more away; the strip BAND_BACK (600) u long and 2 x BAND_HW wide behind it (seen from that
              viewer) is where a target's silhouette is read against. Counts the high-contrast detail props (DETAIL: litter, debris
              and loose stone, flowering ivy and flowers, crates and kit) standing in the 0-72 u band over the ground there. Ends
              closer than END_MERGE are merged (the worst count kept). Flags an end with BAND_MAX or more
 c conceal    (the concealment-draw rule) every prop 40 u or taller that has a fademaxdist and stands within reach of the walkable
              world (a walkable cell within its radius + 32 u): from the prop, CONC_AZ directions, viewers on walkable ground in the ring
              at eye height 64 u from its fademindist out to CONC_MAX u: the longest distance with a clear solid-only line (check_play's
              hard grid; a far viewer sees through faded plants: the upper bound) and, traced again, with tree crowns and foliage over
              60 u in the way (check_play's soft grid: the likelier case) to a crouched target in it (min(0.8 h, 46) u over its base).
              Props that hang (their foot HANG_DZ over the floor under them: wall vines, ledge ferns) are left out. Past
              fademaxdist the prop is not drawn for that viewer while it still hides the target from near viewers (foliage: the
              classic sniper unfairness) or still stops him (solid props: an invisible wall). Listed worst first, with the viewer spot.
              Nothing is changed: raising or lowering a fade changes who sees whom, so the list goes to skink52

Switches (default on): MV_READABILITY=0 (exit at once, nothing written), MV_READ_SQUINT=0, MV_READ_BAND=0, MV_READ_CONCEAL=0,
MV_READ_GPU=0 (scipy blur; only for a GPU failure), MV_READ_SOFT=0 (c: skip the second, soft-grid trace),
MV_READ_HALO=0 (a: the old per-peak count, which scores a region's corners and its opposite-sign surround lobes as separate points).
The scene: the play_scene_<vmap size>_<vmap mtime>_*.pkl check_play has cached in out/cache is read as it is (never rebuilt or
deleted here); when there is none, check_play.load_scene builds it (which, as check_play does, replaces older play_scene caches).
The walk grid, sight grids and the vmap's fade keys are cached in --cache (keyed by the scene key), the only other thing written.
"""
import os, sys, json, math, glob, re, time, pickle
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); import dmx; dmx.COMPACT = True      # big maps as packed arrays: a tenth of the memory (dmx.COMPACT)
sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
import layout as L

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
ON = lambda k: os.environ.get(k, '1') != '0'

# ---------------------------------------------------------------- a squint
SIGMA_FRAC = 1.0 / 40.0       # blur sigma as a share of the frame width (Blendo: squint until the detail goes)
SURROUND = 2.5                # the surround a blob is judged against: SURROUND x sigma (a blob detector: DoG 1 : 2.5)
PEAK_FLOOR = 0.045            # a focal point stands at least this far (luma 0-1) off its surround
PEAK_REL = 0.55               # ... and at least this share of the frame's strongest
EDGE = 1.0                    # peaks closer than EDGE x sigma to the frame edge are left out (a half-seen blob is no focal point)
MERGE = 3.0                   # one point per blob: a weaker peak within MERGE x sigma of a stronger one is the same blob
FOCAL_MAX = 3
# ---------------------------------------------------------------- b player band
LANE_STEP, LANE_MIN, LANE_MAX = 128.0, 512.0, 6000.0
EYE, CHEST = 64.0, 48.0
BAND_BACK, BAND_HW, BAND_Z = 600.0, 128.0, 72.0
END_MERGE = 256.0
BAND_MAX = 5
DETAIL = {   # category: model name keys (high-contrast small dressing that breaks up a silhouette behind a target)
    'litter': ('debris_leaves', 'ground_leaves', 'trash', 'paper', 'cardboard', 'bottle'),
    'debris': ('debris', 'rubble', 'loose_rock', 'river_rock', 'rock_cluster', 'collapsed', 'shell_105', 'pebble'),
    'flowers': ('flowers', 'ivy02', 'lily.vmdl', 'tall_plant_flowers'),
    'kit': ('crate', 'ammo_can', 'jerry_can', 'drum_', 'rucksack', 'rice_basket', 'water_jar', 'ammo_case', 'healthshot', 'cargo_pallet',
            'radio_', 'cot.vmdl', 'sign.vmdl', 'cook_fire', 'supply'),
}
# ---------------------------------------------------------------- c concealment
CONC_H = 40.0
CONC_AZ = 32
CONC_STEP, CONC_MAX = 96.0, 7000.0
CONC_NEAR = 1200.0            # near viewers looked for from 160 u to min(fademindist, this)
CHUNK_RAYS = 400000
HANG_DZ = 24.0                # a prop whose foot is this far over the walkable floor (or ground) under it hangs: not a hiding place


# ================================================================ a squint (GPU blur)
_GL = {}
_CS = """
#version 430
layout(local_size_x = 16, local_size_y = 16) in;
layout(r32f, binding = 0) uniform readonly image2D src;
layout(r32f, binding = 1) uniform writeonly image2D dst;
uniform int radius; uniform float sigma; uniform ivec2 dir; uniform ivec2 size;
void main() {
    ivec2 p = ivec2(gl_GlobalInvocationID.xy);
    if (p.x >= size.x || p.y >= size.y) return;
    float s = 0.0, w = 0.0;
    for (int k = -radius; k <= radius; k++) {
        ivec2 q = clamp(p + dir * k, ivec2(0), size - 1);
        float g = exp(-0.5 * float(k * k) / (sigma * sigma));
        s += g * imageLoad(src, q).r; w += g;
    }
    imageStore(dst, p, vec4(s / w, 0.0, 0.0, 0.0));
}
"""


def _gl():
    if 'ctx' not in _GL:
        import moderngl
        ctx = __import__("gl_ctx").context(require=430)
        _GL['ctx'] = ctx; _GL['prog'] = ctx.compute_shader(_CS)
        _GL['renderer'] = ctx.info.get('GL_RENDERER', '?')
    return _GL['ctx'], _GL['prog']


def blur(img, sigmas):
    """img (H, W) float32 -> [blurred at each sigma] and the backend used ('gpu: <renderer>' or 'cpu (why)')"""
    if ON('MV_READ_GPU'):
        try:
            ctx, prog = _gl()
            H, W = img.shape
            a = ctx.texture((W, H), 1, np.ascontiguousarray(img, np.float32).tobytes(), dtype='f4')
            b = ctx.texture((W, H), 1, dtype='f4'); c = ctx.texture((W, H), 1, dtype='f4')
            out = []
            prog['size'].value = (W, H)
            gx, gy = (W + 15) // 16, (H + 15) // 16
            for s in sigmas:
                prog['sigma'].value = float(s); prog['radius'].value = int(math.ceil(3 * s))
                a.bind_to_image(0, read=True, write=False); b.bind_to_image(1, read=False, write=True)
                prog['dir'].value = (1, 0); prog.run(gx, gy); ctx.memory_barrier()
                b.bind_to_image(0, read=True, write=False); c.bind_to_image(1, read=False, write=True)
                prog['dir'].value = (0, 1); prog.run(gx, gy); ctx.memory_barrier()
                out.append(np.frombuffer(c.read(), np.float32).reshape(H, W).copy())
            for t in (a, b, c): t.release()
            return out, 'gpu: ' + _GL['renderer']
        except Exception as ex:                      # noqa: BLE001 - reported, then the CPU path
            why = 'cpu (GPU failed: %s)' % (str(ex).splitlines()[0][:120] if str(ex) else type(ex).__name__)
    else:
        why = 'cpu (MV_READ_GPU=0)'
    from scipy import ndimage
    return [ndimage.gaussian_filter(img, s, mode='nearest') for s in sigmas], why


def squint_view(path):
    from PIL import Image
    from scipy import ndimage
    im = np.asarray(Image.open(path).convert('RGB'), np.float32) / 255.0
    luma = 0.2126 * im[..., 0] + 0.7152 * im[..., 1] + 0.0722 * im[..., 2]
    H, W = luma.shape
    s = W * SIGMA_FRAC
    (b1, b2), backend = blur(luma, (s, SURROUND * s))
    C = np.abs(b1 - b2)
    cmax = float(C.max())
    thr = max(PEAK_FLOOR, PEAK_REL * cmax)
    mx = ndimage.maximum_filter(C, size=int(2 * s) | 1, mode='nearest')
    pk = (C >= mx - 1e-7) & (C >= thr)
    e_ = int(EDGE * s); pk[:e_] = False; pk[-e_:] = False; pk[:, :e_] = False; pk[:, -e_:] = False
    lab, n = ndimage.label(pk)
    peaks = []
    if n:
        com = ndimage.center_of_mass(C, lab, range(1, n + 1)); val = ndimage.maximum(C, lab, range(1, n + 1))
        for (y, x), v in zip(com, val):
            sign = 'bright' if b1[int(y), int(x)] > b2[int(y), int(x)] else 'dark'
            peaks.append(dict(x=round(x / W, 3), y=round(y / H, 3), c=round(float(v), 3), kind=sign))
        # one point per blob: drop a weaker peak within MERGE s of a stronger one (a plateau split by the window)
        peaks.sort(key=lambda p: -p['c']); keep = []
        if ON('MV_READ_HALO'):
            # (review fix) one point per contrast REGION, not per lobe: a uniform bright patch (a sky gap) gives |DoG| peaks at its
            # corners and opposite-sign lobes in its surround (a 400 x 300 rect scored 8, a blob under a sky band 7). A weaker peak
            # in the same thresholded region as a kept one, or of the other sign within MERGE s of a kept one's region (its halo),
            # is the same focal point
            D = b1 - b2
            lp, _ = ndimage.label(D >= thr); ln, _ = ndimage.label(-D >= thr)
            reg = lambda p: ((lp if p['kind'] == 'bright' else ln), int(round(p['y'] * H)), int(round(p['x'] * W)))
            dist_cache = {}
            for p in peaks:
                lab_p, py, px = reg(p)
                rid = (p['kind'], int(lab_p[min(py, H - 1), min(px, W - 1)]))
                same = False
                for q in keep:
                    if math.hypot((p['x'] - q['x']) * W, (p['y'] - q['y']) * H) <= MERGE * s: same = True; break
                    if q['_rid'] == rid and rid[1] > 0: same = True; break
                    if q['kind'] != p['kind'] and q['_rid'][1] > 0:
                        if q['_rid'] not in dist_cache:
                            lab_q = lp if q['kind'] == 'bright' else ln
                            dist_cache[q['_rid']] = ndimage.distance_transform_edt(lab_q != q['_rid'][1])
                        if dist_cache[q['_rid']][min(py, H - 1), min(px, W - 1)] <= MERGE * s: same = True; break
                if not same: p['_rid'] = rid; keep.append(p)
            for p in keep: p.pop('_rid', None)
        else:
            for p in peaks:
                if all(math.hypot((p['x'] - q['x']) * W, (p['y'] - q['y']) * H) > MERGE * s for q in keep): keep.append(p)
        peaks = keep
    busy = float((C >= PEAK_FLOOR).mean())
    return dict(focal=len(peaks), flag=len(peaks) > FOCAL_MAX, cmax=round(cmax, 3), thr=round(thr, 3), busy=round(busy, 3),
                mean_luma=round(float(luma.mean()), 3), peaks=peaks, backend=backend), b1


def squint_sets(dirs):
    res = {}; imgs = {}
    for d in dirs:
        lbl = os.path.basename(os.path.normpath(d))
        res[lbl] = {}; imgs[lbl] = {}
        for f in sorted(glob.glob(os.path.join(d, 'shot_*.png'))):
            v = os.path.basename(f)[5:-4]
            r, b1 = squint_view(f)
            res[lbl][v] = r; imgs[lbl][v] = b1
            print('  squint %s/%s: %d focal point(s)%s (strongest %.3f, threshold %.3f, %s)' % (lbl, v, r['focal'], '  FLAG' if r['flag'] else '', r['cmax'], r['thr'], r['backend']))
    return res, imgs


def contact_sheet(res, imgs, path, tw=480):
    from PIL import Image, ImageDraw
    sets = list(res)
    th = int(tw * 9 / 16)
    def tile(lbl, v):
        b = imgs[lbl][v]; r = res[lbl][v]
        g = (np.clip(b, 0, 1) * 255).astype(np.uint8)
        t = Image.fromarray(g).convert('RGB').resize((tw, th), Image.BILINEAR)
        d = ImageDraw.Draw(t)
        for k, p in enumerate(r['peaks']):
            x, y = p['x'] * tw, p['y'] * th; rr = tw * SIGMA_FRAC * 1.6
            col = (255, 60, 40) if p['kind'] == 'bright' else (40, 160, 255)
            d.ellipse((x - rr, y - rr, x + rr, y + rr), outline=col, width=3); d.text((x + rr + 2, y - 6), str(k + 1), fill=col)
        d.rectangle((0, 0, tw, 16), fill=(0, 0, 0))
        d.text((4, 2), '%s / %s: %d focal%s' % (lbl, v, r['focal'], '  > %d FLAG' % FOCAL_MAX if r['flag'] else ''), fill=(255, 255, 255))
        if r['flag']: d.rectangle((0, 0, tw - 1, th - 1), outline=(255, 0, 0), width=4)
        return t
    out = []
    # one sheet per set, 4 across
    for lbl in sets:
        vs = list(res[lbl]); cols = 4; rows = max(1, (len(vs) + cols - 1) // cols)
        S = Image.new('RGB', (cols * tw, rows * th + 24), (24, 24, 24)); dd = ImageDraw.Draw(S)
        dd.text((6, 6), 'squint sheet %s: luma blurred at 1/40 width (GPU), red = bright focal point, blue = dark; simulated renders, not seen in game' % lbl, fill=(255, 255, 255))
        for k, v in enumerate(vs): S.paste(tile(lbl, v), ((k % cols) * tw, 24 + (k // cols) * th))
        p = path if len(sets) == 1 else path.replace('.png', '_%s.png' % lbl)
        S.save(p); out.append(p)
    if len(sets) >= 2:
        a, b = sets[0], sets[-1]; vs = [v for v in res[a] if v in res[b]]
        if vs:
            S = Image.new('RGB', (2 * tw, len(vs) * th + 24), (24, 24, 24)); dd = ImageDraw.Draw(S)
            dd.text((6, 6), 'squint before / after: left %s, right %s' % (a, b), fill=(255, 255, 255))
            for k, v in enumerate(vs):
                S.paste(tile(a, v), (0, 24 + k * th)); S.paste(tile(b, v), (tw, 24 + k * th))
            p = path.replace('.png', '_pairs.png'); S.save(p); out.append(p)
    return out


# ================================================================ scene, grids, fades
def scene(vmap):
    st = os.stat(vmap)
    hits = sorted(glob.glob(os.path.join(OUT, 'cache', 'play_scene_%d_%d_*.pkl' % (st.st_size, int(st.st_mtime)))), key=os.path.getmtime)
    if hits:
        print('  scene: %s (check_play cache, read only)' % os.path.basename(hits[-1]))
        return pickle.load(open(hits[-1], 'rb'))
    import check_play as CP
    print('  scene: no check_play cache for this vmap; check_play.load_scene builds it')
    return CP.load_scene(vmap, True)


def grids(sc, cache):
    """the walkable world (check_play's walk graph, strongly connected with the CT spawn ring), the highest walkable floor per cell and
    check_play's sight grids, cached"""
    cp = os.path.join(cache, 'grids_%s.npz' % sc['key'][-60:].replace('/', '_'))
    if os.path.exists(cp):
        z = np.load(cp); return {k: z[k] for k in z.files}
    import check_play as CP
    from scipy.sparse import csgraph
    from collections import Counter
    t0 = time.time()
    G = CP.Grid(sc, False)
    ct_sp = [e for e in sc['ents'] if re.fullmatch(r'mv_spawn_ct_\d+', e['name'])]
    start = sorted(set(sum((G.nodes_near(e['o'][0], e['o'][1], e['o'][2] - 8.0, 40.0, 40.0) for e in ct_sp), [])))
    ncomp, lab = csgraph.connected_components(G.walk, directed=True, connection='strong')
    home = Counter(lab[start].tolist()).most_common(1)[0][0]
    R = lab == home; G.R = R
    foot = CP._foot(G, R)
    SG = CP.Sight(G, sc)
    d = dict(foot=foot.reshape(CP.NX, CP.NY).astype(np.float32), hard=SG.hard.astype(np.float32), soft=SG.soft.astype(np.float32),
             terr=G.terr.reshape(CP.NX, CP.NY).astype(np.float32))
    os.makedirs(cache, exist_ok=True); np.savez_compressed(cp, **d)
    print('  grids: walk graph, floors and sight grids built in %.0f s (cached %s)' % (time.time() - t0, os.path.basename(cp)))
    return d


def fades(vmap, n_ents, cache):
    """per entity, in the order check_play's scene lists them: (fademindist, fademaxdist, disableshadows); cached"""
    st = os.stat(vmap)
    cp = os.path.join(cache, 'fades_%d_%d.json' % (st.st_size, int(st.st_mtime)))
    if os.path.exists(cp): return json.load(open(cp))
    import vmapedit as V
    t0 = time.time()
    m = V.Map(vmap)
    out = []
    for e in m.entities():
        f0 = m.P(e, 'fademindist', '') or ''; f1 = m.P(e, 'fademaxdist', '') or ''; sh = m.P(e, 'disableshadows', '') or ''
        def fl(v):
            try: return float(v)
            except ValueError: return None
        out.append((fl(f0), fl(f1), sh))
    if len(out) != n_ents: print('  WARNING: the vmap has %d entities, the scene %d: fades may not line up' % (len(out), n_ents))
    os.makedirs(cache, exist_ok=True); json.dump(out, open(cp, 'w'))
    print('  fades: read from the vmap in %.0f s (%d entities)' % (time.time() - t0, len(out)))
    return out


class Sight:
    """check_play's 2.5D line of sight on cached grids"""
    def __init__(self, g):
        import check_play as CP
        self.CP = CP; self.g = g
        self.NX, self.NY, self.X0, self.Y0, self.CELL = CP.NX, CP.NY, CP.X0, CP.Y0, CP.CELL

    def cell(self, x, y):
        i = np.clip(((np.asarray(x) - self.X0) // self.CELL).astype(np.int64), 0, self.NX - 1)
        j = np.clip(((np.asarray(y) - self.Y0) // self.CELL).astype(np.int64), 0, self.NY - 1)
        return i, j

    def foot(self, x, y):
        i, j = self.cell(x, y); return self.g['foot'][i, j]

    def los(self, A, B, soft=False, skip=48.0, skip_b=None):
        """skip_b: (N,) free distance at the B end (the target's own plant), default skip"""
        H = self.g['soft'] if soft else self.g['hard']
        A = np.asarray(A, float); B = np.asarray(B, float)
        sb = skip if skip_b is None else np.asarray(skip_b, float)
        vis = np.ones(len(A), bool)
        if not len(A): return vis
        d = np.hypot(B[:, 0] - A[:, 0], B[:, 1] - A[:, 1]); n = int(max(2, d.max() / self.CELL))
        for s in range(1, n):
            t = s / n; dd = d * t
            x = A[:, 0] + (B[:, 0] - A[:, 0]) * t; y = A[:, 1] + (B[:, 1] - A[:, 1]) * t; z = A[:, 2] + (B[:, 2] - A[:, 2]) * t
            i, j = self.cell(x, y)
            vis &= (H[i, j] <= z) | (dd < skip) | (d - dd < sb)
        return vis


def detail_cat(model):
    m = model.lower()
    for c, ks in DETAIL.items():
        if any(k in m for k in ks): return c
    return None


# ================================================================ b player band
def _resample(pts, step):
    P = np.array(pts, float); out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, int(math.ceil(np.hypot(*(b - a)) / step)))
        for k in range(1, n + 1): out.append(a + (b - a) * k / n)
    return np.array(out)


def band(sc, SG):
    props = sc['props']
    det = [(p, detail_cat(p['model'])) for p in props]
    det = [(p, c) for p, c in det if c]
    DX = np.array([((p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2, p['lo'][2], p['hi'][2]) for p, _ in det]) if det else np.zeros((0, 4))
    if len(DX):
        g_ = SG.foot(DX[:, 0], DX[:, 1]); i, j = SG.cell(DX[:, 0], DX[:, 1]); g_ = np.where(np.isfinite(g_), g_, SG.g['terr'][i, j])
        inband = (DX[:, 2] <= g_ + BAND_Z) & (DX[:, 3] >= g_ - 8.0)
    else: inband = np.zeros(0, bool)
    ends = []
    for li, (hw, pts) in enumerate(L.ROADS):
        P = _resample(pts, LANE_STEP)
        z = SG.foot(P[:, 0], P[:, 1]); ii, jj = SG.cell(P[:, 0], P[:, 1]); z = np.where(np.isfinite(z), z, SG.g['terr'][ii, jj])
        n = len(P)
        for direction in (1, -1):
            idx = list(range(n)) if direction == 1 else list(range(n - 1, -1, -1))
            for a_ in range(n):
                va = idx[a_]
                tg = idx[a_ + 1:]
                if not tg: continue
                tg = np.array(tg)
                dist = np.hypot(P[tg, 0] - P[va, 0], P[tg, 1] - P[va, 1])
                ok = (dist >= LANE_MIN) & (dist <= LANE_MAX)
                if not ok.any(): continue
                tg = tg[ok]; dist = dist[ok]
                A = np.repeat([[P[va, 0], P[va, 1], z[va] + EYE]], len(tg), 0)
                Bq = np.c_[P[tg, 0], P[tg, 1], z[tg] + CHEST]
                v = SG.los(A, Bq, soft=True, skip=96.0)
                if not v.any(): continue
                k = int(np.nonzero(v)[0][np.argmax(dist[v])])
                e = tg[k]
                dv = np.array([P[e, 0] - P[va, 0], P[e, 1] - P[va, 1]]); L_ = float(np.hypot(*dv)); dv /= max(L_, 1e-6)
                ends.append(dict(lane=li, dir=direction, viewer=(float(P[va, 0]), float(P[va, 1]), float(z[va])), end=(float(P[e, 0]), float(P[e, 1]), float(z[e])),
                                 dist=L_, d=dv))
    # the strip behind each end
    rows = []
    for e in ends:
        ex, ey = e['end'][0], e['end'][1]; dx, dy = e['d']
        if len(DX):
            rx = DX[:, 0] - ex; ry = DX[:, 1] - ey
            along = rx * dx + ry * dy; lat = -rx * dy + ry * dx
            m = (along >= 0) & (along <= BAND_BACK) & (np.abs(lat) <= BAND_HW) & inband
            ids = np.nonzero(m)[0]
        else: ids = []
        cats = {}
        for i in ids: cats[det[i][1]] = cats.get(det[i][1], 0) + 1
        mods = {}
        for i in ids:
            k = det[i][0]['model'].split('/')[-1].replace('.vmdl', ''); mods[k] = mods.get(k, 0) + 1
        rows.append(dict(lane=e['lane'], dir=e['dir'], viewer=[round(v) for v in e['viewer']], end=[round(v) for v in e['end']], sight=round(e['dist']),
                         detail=int(len(ids)), cats=cats, models=dict(sorted(mods.items(), key=lambda t: -t[1])[:6])))
    # merge ends that land on the same spot (keep the worst, remember how many viewers see it)
    rows.sort(key=lambda r: -r['detail']); merged = []
    for r in rows:
        for q in merged:
            if q['lane'] == r['lane'] and math.hypot(q['end'][0] - r['end'][0], q['end'][1] - r['end'][1]) < END_MERGE: q['viewers'] += 1; break
        else: r['viewers'] = 1; merged.append(r)
    for r in merged: r['flag'] = r['detail'] >= BAND_MAX
    totals = {}
    for (p, c), b in zip(det, inband):
        if b: totals[c] = totals.get(c, 0) + 1
    return dict(rule=dict(back=BAND_BACK, half_width=BAND_HW, band_z=BAND_Z, lane_min=LANE_MIN, flag_at=BAND_MAX, step=LANE_STEP),
                detail_props=len(det), detail_in_band=totals, sightlines=len(rows), ends=len(merged), flagged=sum(r['flag'] for r in merged), list=merged)


# ================================================================ c concealment fade
def conceal(sc, SG, fd):
    from scipy import ndimage
    import check_play as CP
    walk = np.isfinite(SG.g['foot'])
    dwalk = ndimage.distance_transform_edt(~walk) * SG.CELL
    cand = []; n_tall = 0; n_nofade = 0; n_far = 0; n_hang = 0
    for p in sc['props']:
        h = p['hi'][2] - p['lo'][2]
        if h < CONC_H or 'lightshaft' in p['model']: continue
        fol = any(k in p['model'] for k in CP.FOLIAGE)
        if not fol and not p['solid']: continue
        cx, cy = (p['lo'][0] + p['hi'][0]) / 2, (p['lo'][1] + p['hi'][1]) / 2
        ex = max(p['hi'][0] - p['lo'][0], p['hi'][1] - p['lo'][1]); r = ex * (0.30 if any(k in p['model'] for k in CP.TREES) else 0.42)
        i, j = SG.cell(cx, cy)
        if dwalk[i, j] > r + 32.0: n_far += 1; continue
        fz_ = SG.foot(cx, cy); fz_ = float(fz_) if np.isfinite(fz_) else float(SG.g['terr'][i, j])
        if p['lo'][2] > fz_ + HANG_DZ: n_hang += 1; continue          # hangs off a wall or ledge: nobody stands in it
        n_tall += 1
        f0, f1, sh = fd[p['i']] if p['i'] < len(fd) else (None, None, '')
        if not f1 or f1 <= 0: n_nofade += 1; continue
        g = float(p['o'][2])
        cand.append(dict(p=p, x=cx, y=cy, g=g, h=h, r=r, f0=float(f0 or f1), f1=float(f1), fol=fol, tz=g + min(0.8 * h, 46.0)))
    print('  conceal: %d props >= %d u in reach (%d with no fade, %d out of reach, %d hanging); %d faded ones to trace' % (n_tall, CONC_H, n_nofade, n_far, n_hang, len(cand)))
    TX = np.array([[c['x'], c['y'], c['tz']] for c in cand]) if cand else np.zeros((0, 3))
    F0 = np.array([c['f0'] for c in cand]); F1 = np.array([c['f1'] for c in cand]); RR = np.array([c['r'] for c in cand])
    best, bestv, near = _trace(SG, TX, F0, soft=False)                 # solid only: the upper bound (every crown and bush looked through)
    if ON('MV_READ_SOFT'): bests, bestvs, _ = _trace(SG, TX, F0, soft=True, need=best > 0, rad=RR)   # crowns and tall grass block too
    else: bests, bestvs = best.copy(), list(bestv)
    found = best > 0
    rows = []
    for k, c in enumerate(cand):
        if not found[k]: continue
        p = c['p']
        state = 'gone' if best[k] > c['f1'] else 'fading'
        state_s = 'gone' if bests[k] > c['f1'] else 'fading' if bests[k] > 0 else 'unseen'
        rows.append(dict(model=p['model'].split('/')[-1].replace('.vmdl', ''), at=[round(c['x']), round(c['y']), round(c['g'])], h=round(c['h']),
                         solid=bool(p['solid']), foliage=bool(c['fol']), fade=[round(c['f0']), round(c['f1'])], longest=int(best[k]), past=int(best[k] - c['f1']),
                         state=state, viewer=bestv[k], near_viewer=bool(near[k]),
                         longest_soft=int(bests[k]), past_soft=int(bests[k] - c['f1']) if bests[k] > 0 else None, state_soft=state_s, viewer_soft=bestvs[k],
                         kind=('invisible solid' if p['solid'] else 'unfair concealment') if state == 'gone' else ('solid fading' if p['solid'] else 'concealment fading')))
    rows.sort(key=lambda r: (r['state'] != 'gone', r['state_soft'] != 'gone', not r['near_viewer'], -(r['past_soft'] if r['past_soft'] is not None else -99999), -r['past']))
    by = {}
    for r in rows:
        k_ = '%s/%s' % (r['kind'], 'near seen' if r['near_viewer'] else 'no near viewer')
        by[k_] = by.get(k_, 0) + 1
    fades_used = {}
    for c in cand: k_ = '%d-%d' % (c['f0'], c['f1']); fades_used[k_] = fades_used.get(k_, 0) + 1
    by_s = {}
    for r in rows:
        if r['state_soft'] == 'gone': by_s[r['kind']] = by_s.get(r['kind'], 0) + 1
    return dict(rule=dict(height=CONC_H, az=CONC_AZ, step=CONC_STEP, max=CONC_MAX, eye=EYE, sight='check_play hard grid (solid only: upper bound) and soft grid '
                          '(solids, tree crowns, foliage over 60 u: what a far viewer more likely sees)', target='min(0.8 h, 46) u over the base'),
                props_tall_in_reach=n_tall, no_fade=n_nofade, hanging=n_hang, faded=len(cand), fades=fades_used, seen_past_fade_start=len(rows),
                gone=sum(r['state'] == 'gone' for r in rows), gone_soft=sum(r['state_soft'] == 'gone' for r in rows), by_kind=by, by_kind_soft=by_s, list=rows)


def _trace(SG, TX, F0, soft=False, need=None, rad=None):
    """per target: the longest distance (CONC_STEP steps, CONC_AZ directions) from which a viewer on walkable ground in the ring, past
    the target's fade start, has a clear line to it; and whether a near viewer (160 u .. min(fade start, CONC_NEAR)) has one"""
    n = len(TX)
    az = np.radians(np.arange(CONC_AZ) * 360.0 / CONC_AZ); ca, sa = np.cos(az), np.sin(az)
    best = np.zeros(n); bestv = [None] * n; near = np.zeros(n, bool)
    found = np.zeros(n, bool) if need is None else ~need
    ds_all = np.arange(CONC_MAX, 159.0, -CONC_STEP)
    t0 = time.time(); per = max(1, CHUNK_RAYS // CONC_AZ)
    for k, d in enumerate(ds_all):
        far_m = (d >= F0) & ~found                      # longest first: a target drops out once found
        near_m = (d <= np.minimum(F0, CONC_NEAR)) & ~near & (need is None)
        sel = np.nonzero(far_m | near_m)[0]
        if not len(sel): continue
        for c0 in range(0, len(sel), per):
            s_ = sel[c0:c0 + per]
            vx = TX[s_, 0][:, None] + ca[None] * d; vy = TX[s_, 1][:, None] + sa[None] * d
            fz = SG.foot(vx, vy)
            ok = np.isfinite(fz) & L.in_ring(vx, vy, 160.0)
            pi, ai = np.nonzero(ok)
            if not len(pi): continue
            A = np.c_[vx[pi, ai], vy[pi, ai], fz[pi, ai] + EYE]; B = TX[s_[pi]]
            # soft: the target's own plant is not in the way (a far viewer past its fade does not draw it): free for its radius + 24
            v = SG.los(A, B, soft=soft, skip=96.0 if soft else 48.0, skip_b=None if rad is None else np.maximum(96.0, rad[s_[pi]] + 24.0))
            for q in np.nonzero(v)[0]:
                c = s_[pi[q]]
                if far_m[c] and not found[c]:
                    found[c] = True; best[c] = d; bestv[c] = [round(float(A[q, 0])), round(float(A[q, 1])), round(float(A[q, 2] - EYE))]
                if near_m[c]: near[c] = True
        if k % 10 == 0: print('    conceal trace (%s): %.0f u (%d of %d steps, %.0f s, %d seen past their fade start so far)' % ('soft' if soft else 'hard', d, k + 1, len(ds_all), time.time() - t0, int((best > 0).sum())))
    return best, bestv, near


# ================================================================ main
def main(argv):
    if not ON('MV_READABILITY'):
        print('mv_readability: MV_READABILITY=0, nothing done'); return 0
    vmap = argv[0]
    arg = lambda k, d=None: argv[argv.index(k) + 1] if k in argv else d
    dflt = [os.path.join(OUT, 'ov7', d) for d in ('gen8', 'gen7a_r4', 'gen7a')]
    shots = arg('--shots'); shots = shots.split(',') if shots else [next((d for d in dflt if os.path.isdir(d)), dflt[-1])]
    oj = arg('--json', os.path.join(OUT, 'ov7', 'readability_gen8.json'))
    sheet = arg('--sheet', oj[:-5] + '_squint.png')
    cache = arg('--cache', oj[:-5] + '_cache')
    only = set((arg('--only') or 'a,b,c').split(','))
    top = int(arg('--top', '40'))
    t0 = time.time()
    res = dict(vmap=vmap, simulated=True, note='offline height grid and offline renders: simulated, not seen in game', shots=shots)
    if 'a' in only and ON('MV_READ_SQUINT'):
        sq, imgs = squint_sets(shots)
        res['squint'] = dict(rule=dict(sigma=SIGMA_FRAC, surround=SURROUND, floor=PEAK_FLOOR, rel=PEAK_REL, flag_over=FOCAL_MAX), sets=sq,
                             flagged={k: [v for v, r in s.items() if r['flag']] for k, s in sq.items()})
        res['squint']['sheets'] = contact_sheet(sq, imgs, sheet)
    if ('b' in only and ON('MV_READ_BAND')) or ('c' in only and ON('MV_READ_CONCEAL')):
        sc = scene(vmap)
        SG = Sight(grids(sc, cache))
        if 'b' in only and ON('MV_READ_BAND'):
            b = band(sc, SG); res['band'] = b
            print('  band: %d lane sightlines, %d ends, %d with >= %d detail props in the 0-%d u band behind' % (b['sightlines'], b['ends'], b['flagged'], BAND_MAX, BAND_Z))
        if 'c' in only and ON('MV_READ_CONCEAL'):
            c = conceal(sc, SG, fades(vmap, len(sc['ents']), cache)); res['conceal'] = c
            print('  conceal: %d of %d faded props seen past their fade start, %d past their fade end (gone) on the solid-only grid %s; %d with crowns and tall grass in the way %s' % (c['seen_past_fade_start'], c['faded'], c['gone'], c['by_kind'], c['gone_soft'], c['by_kind_soft']))
    res['seconds'] = round(time.time() - t0)
    os.makedirs(os.path.dirname(os.path.abspath(oj)), exist_ok=True)
    json.dump(res, open(oj, 'w'), indent=1)
    # the short version
    print('\nreadability audit (report only; simulated, not seen in game) -> %s' % oj)
    if 'squint' in res:
        for k, v in res['squint']['flagged'].items(): print('  squint %s: %d views, flagged (> %d focal points): %s' % (k, len(res['squint']['sets'][k]), FOCAL_MAX, ', '.join(v) or 'none'))
    if 'band' in res:
        for r in [r for r in res['band']['list'] if r['flag']][:top]:
            print('  band lane %d end %s (seen from %s, %d u, %d viewer(s)): %d detail %s' % (r['lane'], r['end'][:2], r['viewer'][:2], r['sight'], r['viewers'], r['detail'], r['cats']))
    if 'conceal' in res:
        for r in res['conceal']['list'][:top]:
            print('  conceal %-34s at %s h %3d fade %s: seen from %s u (%+d past the end) at %s; soft %s u (%s); near viewer %s: %s' % (r['model'], r['at'], r['h'], r['fade'], r['longest'], r['past'], r['viewer'], r['longest_soft'], r['state_soft'], 'yes' if r['near_viewer'] else 'no', r['kind']))
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 2: print(__doc__); sys.exit(2)
    sys.exit(main(sys.argv[1:]))
