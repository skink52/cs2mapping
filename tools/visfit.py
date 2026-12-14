"""Vis compile time: hint boxes fitted to the play space, and sky shells out of vis where nothing needs them.

The CS2 vis compile (VIS3) spends most of its time clustering, sampling line of sight and merging clusters down to the 4,096 cap.
How many clusters it starts with depends on the visibility_hint that governs each part of the map (where hints overlap, the
highest resolution wins). So hints should only be fine where players can actually stand.

1. Playable air: empty space at VS-unit voxels (world meshes that block players, incl. clips, detail and sky shells) connected
   to a spawn or teleport destination, plus sealed compartments that hold gameplay entities (buttons, doors, triggers, trains,
   weapons). The open void around the map never counts.
2. Walkable band: playable air up to BAND units above something to stand on (world or entity meshes).
3. Hints, on a 256-unit grid so they line up with the Lowest regions, Low and Lower never overlapping:
     Low    (hintType 3, 64-unit grid)                         cells holding walkable band
     Lower  (hintType 8, 64-unit grid, fewer initial clusters)  other playable air next to geometry (high ceilings, shafts)
     Lowest (hintType 9, 256-unit grid)                         one box over the whole map: void, sealed-off rooms, open sky
   Open sky far above an outdoor area gets no box of its own, so it falls to Lowest. Each box is then shrunk to the playable air inside it
   (64-unit grid), so no box hangs over the void outside a wall. all_lower=True makes the Low cells Lower too
   (for maps whose vis merge stalls, e.g. mg_egypt_course). lean=True (stage D visfit_lean) goes further: only the walkable band gets a
   box, as Lower, and all other playable air (high ceilings, shafts) falls to Lowest (mg_n64_goldeneye: 620k initial clusters). Boxes are merged while at least 75% (then 60%, 50%) of a box is its
   own cells, aiming for at most 100 boxes.
4. Sky shells (all-moondome / all-toolsskybox meshes) get Exclude from Vis unless they border playable air that is open once
   every sky shell is gone. That test uses only vis-relevant geometry: Valve's docs say toolsnodraw is ignored by vis and by
   its inside/outside test, and clips, triggers and meshes already excluded from vis don't count either.
5. Optional extra_visex_box (world box): every world mesh entirely inside it is excluded from vis too (an unreachable
   ex-3D-skybox, for example).
6. Sight corridors (within one playable compartment: never across the void between sealed arenas): where two walkable places see each other across a long gap with nothing to stand on (ba_jail_keimusho: the water slide
   entrance and the platform jump), props at the far end pop out of view because the air between them falls to coarse clusters. Every clear
   sight line between walkable cells (up to SIGHT_RANGE) that crosses MIN_GAP_CELLS or more cells with no Low/Medium hint counts those gap cells;
   within each connected stretch of gap the most used become Medium (at least CORRIDOR_SHARE of that stretch's busiest cell, MAX_CORRIDOR_CELLS
   in total), a thin stretch through the middle of each crossing. With detail, walkable cells holding props or gameplay entities never fall to Lowest.
   Not with all_lower / lean, which are for maps whose vis is too slow.
Only faces players can see count as somewhere to stand or as geometry worth a hint: clip, nodraw and trigger meshes still block the flood fill
(players can't walk through clips) but never earn a box of their own (ba_jail_keimusho had Low boxes over them). Props, weapons, buttons, spawns and
teleport targets mark a place to stand too, so prop walkways over nodraw keep theirs. Triggers don't mark a sealed room as play space.
Existing visibility_hint entities are replaced.
"""
import collections
import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree
import dmx
from lighting import mesh_polys

PLAY = ('info_player_counterterrorist', 'info_player_terrorist', 'info_player_start', 'info_teleport_destination')
ACTIVE = ('func_button', 'func_rot_button', 'func_door', 'func_door_rotating', 'func_movelinear', 'game_player_equip', 'point_teleport',
          'func_tracktrain', 'func_rotating', 'func_physbox')
NOT_SCENERY = ('trigger_', 'func_clip', 'func_ladder', 'func_buyzone', 'func_bomb_target', 'func_hostage_rescue', 'func_viscluster', 'func_areaportal', 'func_occluder', 'func_nav')
PHYS_PASS = ('materials/tools/toolstrigger', 'materials/tools/toolshint', 'materials/tools/toolsskip', 'materials/tools/toolsfog',
             'materials/tools/toolslight', 'materials/tools/toolsblocklight', 'materials/tools/toolsblock_los', 'materials/tools/toolsbuyzone',
             'materials/tools/toolsbombsite', 'materials/tools/toolsareaportal', 'materials/tools/toolsoccluder', 'materials/tools/toolsvisblocker')
CELL = 256.0
BAND = 160.0
MED_FACES = 150
PROP_WEIGHT = 10
OPEN_FILL = 0.004
SIGHT_RANGE = 4096.0        # longest sight line worth a corridor
MIN_GAP_CELLS = 2           # cells of air in a row with nothing to stand on before it counts as a gap
CORRIDOR_SHARE = 0.3        # a gap cell needs at least this share of the sight lines through the busiest cell of its own stretch
MAX_CORRIDOR_CELLS = 200    # about 3.5 x keimusho's hand-placed box per map, so vis time stays bounded
CODE = {'Medium': '2', 'Low': '3', 'Lower': '8', 'Lowest': '9'}

def is_shell(mats):
    return bool(mats) and all('moondome' in x or x == 'materials/tools/toolsskybox.vmat' for x in mats)

def vis_relevant(mat):
    if 'moondome' in mat: return True
    if mat.startswith('materials/tools/'):
        return mat.startswith(('materials/tools/toolsskybox', 'materials/tools/toolssolidblocklight', 'materials/tools/toolsvisblocker'))
    return True

def meshes(m):
    par = {n: p for n, p in m.walk()}
    def in_ent(n):
        p = par.get(n)
        while p is not None:
            if m.type(p) == b'CMapEntity': return p
            p = par.get(p)
        return None
    out = []
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        pl = mesh_polys(m, n); mats = {x for x, _ in pl}
        a = dmx.geta(m.E[n], b'visexclude')
        en = in_ent(n)
        out.append(dict(n=n, ent=en, polys=pl, mats=mats, shell=is_shell(mats), visex=bool(a and a[2]), scenery=en is None or not m.cls(en).startswith(NOT_SCENERY)))
    return out

def seen_faces(ms):
    """faces a player can see: no tool materials, sky shells or trigger-like entities"""
    return [l for x in ms if x['scenery'] and not x['shell'] for mt, l in x['polys'] if not mt.startswith('materials/tools/')]

def sight_corridors(band, visg, lo, vs, shape, hinted, comp=None):
    """Cells crossed by clear sight lines between walkable places where the line runs through MIN_GAP_CELLS or more cells with no hint
    (Lowest: air with nothing to stand on, or open walkable cells _detail_split left to Lowest, as between keimusho's slide and platform).
    comp: playable-air compartment label per voxel. Lines only join places in the same compartment: separate arenas sealed by walls
    that don't count for vis (toolsnodraw hulls) "saw" each other across the void, and the corridor cells between them became Medium
    boxes over the void (mg_damons_headshot, 13 Dec 2026: 78 Medium, e.g. at 4480 3584 -2176 between the spawn shaft and the rooftop arena).
    Returns (cells, stats)."""
    idx = np.argwhere(band)
    if not len(idx): return set(), dict(lines=0, cells=0, cut=0)
    pos = lo + (idx + 0.5) * vs
    cid = comp[tuple(idx.T)] if comp is not None else np.zeros(len(idx), int)
    keys, inv = np.unique(np.column_stack([np.floor(pos / CELL).astype(int), cid]), axis=0, return_inverse=True)
    inv = inv.ravel()
    eye = np.stack([np.bincount(inv, pos[:, k]) / np.bincount(inv) for k in range(3)], 1)   # the middle of the walkable air in each cell
    pairs = cKDTree(eye).query_pairs(SIGHT_RANGE, output_type='ndarray')
    if len(pairs): pairs = pairs[keys[pairs[:, 0], 3] == keys[pairs[:, 1], 3]]
    if not len(pairs): return set(), dict(lines=0, cells=0, cut=0)
    pairs = pairs[np.linalg.norm(eye[pairs[:, 0]] - eye[pairs[:, 1]], axis=1) >= MIN_GAP_CELLS * CELL]
    step = max(vs, 32.0); S = int(SIGHT_RANGE / step) + 1; t = np.linspace(0, 1, S)[None, :, None]
    found = []
    for st in range(0, len(pairs), 20000):
        P = pairs[st:st + 20000]; a = eye[P[:, 0]][:, None, :]; d = eye[P[:, 1]][:, None, :] - a
        q = a + d * t
        v = np.floor((q - lo) / vs).astype(int)
        inb = ((v >= 0) & (v < shape)).all(2)
        hit = np.zeros(inb.shape, bool); w = np.where(inb); hit[w] = visg[v[w][:, 0], v[w][:, 1], v[w][:, 2]]
        clear = ~hit.any(1)
        for i in np.flatnonzero(clear):
            cs = [tuple(x) for x in np.floor(q[i] / CELL).astype(int)]
            run = []; best = []
            for c in dict.fromkeys(cs):
                if c in hinted:
                    if len(run) > len(best): best = run
                    run = []
                else: run.append(c)
            if len(run) > len(best): best = run
            if len(best) >= MIN_GAP_CELLS: found.append(best)   # the longest stretch of gap this line crosses
    if not found: return set(), dict(lines=0, cells=0, cut=0)
    # group the lines by where their gap is (4-cell blocks around its middle); each group's corridor is the cells most of its lines pass
    # through (its thin middle). Groups take turns at the budget, busiest first, so one big open area can't use it all.
    groups = collections.defaultdict(list)
    for run in found: groups[tuple(np.array(run[len(run) // 2]) // 4)].append(run)
    spines = []
    for runs in sorted(groups.values(), key=len, reverse=True):
        use = collections.Counter(c for r in runs for c in r); top = max(use.values())
        spines.append([c for c, n in use.most_common() if n >= max(2, top * CORRIDOR_SHARE)])
    cells = set(); k = 0; cut = 0
    while any(k < len(sp) for sp in spines):
        for sp in spines:
            if k < len(sp) and sp[k] not in cells:
                if len(cells) >= MAX_CORRIDOR_CELLS: cut += 1
                else: cells.add(sp[k])
        k += 1
    return cells, dict(lines=len(found), cells=len(cells), crossings=sum(1 for sp in spines if set(sp) & cells), cut=cut)

def raster(polys, lo, shape, vs, grid):
    for L in polys:
        L = np.asarray(L, np.float64)
        if (np.floor((L.max(0) - lo) / vs) < 0).any() or (np.floor((L.min(0) - lo) / vs) >= shape).any(): continue
        for i in range(1, len(L) - 1):
            a, b, c = L[0], L[i], L[i + 1]
            k = int(max(np.linalg.norm(b - a), np.linalg.norm(c - a), np.linalg.norm(c - b)) / (vs * 0.4)) + 2
            u, w = np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, k)); s = (u + w) <= 1
            q = a + np.outer(u[s], b - a) + np.outer(w[s], c - a)
            idx = np.floor((q - lo) / vs).astype(int)
            idx = idx[((idx >= 0) & (idx < shape)).all(1)]
            grid[idx[:, 0], idx[:, 1], idx[:, 2]] = True

def _border(lab):
    return set(np.unique(np.concatenate([lab[0].ravel(), lab[-1].ravel(), lab[:, 0].ravel(), lab[:, -1].ravel(),
                                         lab[:, :, 0].ravel(), lab[:, :, -1].ravel()]))) - {0}

def boxes_from_cells(cells):
    left = set(cells); out = []
    while left:
        i, j, k = min(left)
        x1 = i
        while (x1 + 1, j, k) in left: x1 += 1
        y1 = j
        while all((x, y1 + 1, k) in left for x in range(i, x1 + 1)): y1 += 1
        z1 = k
        while all((x, y, z1 + 1) in left for x in range(i, x1 + 1) for y in range(j, y1 + 1)): z1 += 1
        for x in range(i, x1 + 1):
            for y in range(j, y1 + 1):
                for z in range(k, z1 + 1): left.discard((x, y, z))
        out.append(((i, j, k), (x1 + 1, y1 + 1, z1 + 1)))
    return out

def merge_boxes(boxes, own, other, fill=0.75):
    """join boxes whose union is mostly own cells and holds none of the other hint type's cells (boxes stay disjoint)"""
    boxes = [(tuple(a), tuple(b)) for a, b in boxes]
    if len(boxes) < 2: return boxes
    allc = np.array(list(own | other))
    o = allc.min(0); sz = allc.max(0) - o + 1
    def cum(cs):
        g = np.zeros(sz + 1, np.int32)
        for c in cs: g[tuple(np.array(c) - o + 1)] = 1
        return g.cumsum(0).cumsum(1).cumsum(2)
    O, T = cum(own), cum(other)
    def cnt(S, a, b):
        x0, y0, z0 = np.array(a) - o; x1, y1, z1 = np.array(b) - o
        return int(S[x1, y1, z1] - S[x0, y1, z1] - S[x1, y0, z1] - S[x1, y1, z0] + S[x0, y0, z1] + S[x0, y1, z0] + S[x1, y0, z0] - S[x0, y0, z0])
    while len(boxes) > 1:
        A = np.array([bx[0] for bx in boxes]); B = np.array([bx[1] for bx in boxes])
        best = None
        for i in range(len(boxes)):
            ua = np.minimum(A[i], A[i + 1:]); ub = np.maximum(B[i], B[i + 1:])
            for a, b in zip(ua, ub):
                v = int(np.prod(b - a))
                if v > 4096: continue
                n = cnt(O, a, b)
                if n / v < fill or (best and n / v <= best[0]) or cnt(T, a, b): continue
                ins = np.all((A >= a) & (B <= b), 1); ovl = np.all((A < b) & (B > a), 1)
                if (ovl & ~ins).any(): continue
                best = (n / v, tuple(a), tuple(b), ins)
        if not best: break
        _, a, b, ins = best
        boxes = [bx for k, bx in enumerate(boxes) if not ins[k]] + [(a, b)]
    return boxes

CLIP_GRID = 64.0

def clip_hints(hints, P, lo, vs, grid=CLIP_GRID):
    """Shrink each hint box to the playable air inside it, snapped outward to `grid`. Boxes are built from whole 256-unit cells, so
    a cell holding a few units of an arena's edge put up to 255 units of box over the void outside its walls (mg_damons_headshot: 29 of
    the Low/Lower boxes were mostly outside the arenas). Shrinking never makes boxes overlap; a box with no playable air is dropped."""
    out = []
    for t, a, b in hints:
        i0 = np.clip(np.floor((a - lo) / vs).astype(int), 0, P.shape); i1 = np.clip(np.ceil((b - lo) / vs).astype(int), 0, P.shape)
        sub = P[i0[0]:i1[0], i0[1]:i1[1], i0[2]:i1[2]]
        if not sub.any(): continue
        mn = []; mx = []
        for k in range(3):
            ax = tuple(j for j in range(3) if j != k)
            w = np.flatnonzero(sub.any(axis=ax))
            mn.append(lo[k] + (i0[k] + w[0]) * vs); mx.append(lo[k] + (i0[k] + w[-1] + 1) * vs)
        mn = np.maximum(np.floor(np.array(mn) / grid) * grid, a); mx = np.minimum(np.ceil(np.array(mx) / grid) * grid, b)
        out.append((t, mn, mx))
    return out

def plan(m, all_lower=False, extra_visex_box=None, vs=None, margin=256.0, lean=False, detail=False):
    ms = meshes(m)
    world = [x for x in ms if x['ent'] is None]
    allp = np.array([p for x in world for _, l in x['polys'] for p in l])
    lo = allp.min(0) - margin; hi = allp.max(0) + margin
    if vs is None:     # keep the grids within the cloud workspace's memory
        vs = next(v for v in (16.0, 24.0, 32.0, 48.0) if np.prod(np.ceil((hi - lo) / v)) < 1.2e8)
    shape = np.array([int(v) for v in np.ceil((hi - lo) / vs)])
    phys = np.zeros(shape, bool); visg = np.zeros(shape, bool); ent = np.zeros(shape, bool); sh = np.zeros(shape, np.int32)
    raster([l for x in world for mt, l in x['polys'] if not mt.startswith(PHYS_PASS)], lo, shape, vs, phys)
    raster([l for x in world if not x['visex'] and not x['shell'] for mt, l in x['polys'] if vis_relevant(mt)], lo, shape, vs, visg)
    raster([l for x in ms if x['ent'] is not None for mt, l in x['polys'] if not mt.startswith(PHYS_PASS)], lo, shape, vs, ent)
    stand = np.zeros(shape, bool); raster(seen_faces(ms), lo, shape, vs, stand)
    # props, buttons, weapons, spawns and teleport targets mark somewhere players are too, even on a nodraw or clip floor (prop walkways, obby platforms)
    for e in m.entities():
        if m.cls(e).startswith(('prop_', 'weapon_')) or m.cls(e) in PLAY or m.cls(e) in ACTIVE:
            i = np.floor((np.array(m.origin(e), float) - lo) / vs).astype(int)
            if ((i >= 0) & (i < shape)).all(): stand[tuple(i)] = True
    shells = [x for x in world if x['shell']]
    for si, x in enumerate(shells, 1):
        g = np.zeros(shape, bool); raster([l for _, l in x['polys']], lo, shape, vs, g); sh[g] = si
    lab, _ = ndimage.label(~(phys | (sh > 0)))
    def comp_at(p, r=3):
        i = np.floor((np.array(p, float) - lo) / vs).astype(int)
        for rr in range(r + 1):
            v = lab[tuple(slice(max(0, i[k] - rr), i[k] + rr + 1) for k in range(3))]; v = v[v > 0]
            if v.size: return int(np.bincount(v).argmax())
        return 0
    seeds = {comp_at(np.array(m.origin(e), float) + [0, 0, 36]) for e in m.by_class(*PLAY)} - {0}
    act = {comp_at(m.origin(e), 2) for e in m.entities() if m.cls(e) in ACTIVE or m.cls(e).startswith('weapon_')} - {0}
    border = _border(lab)
    comps = (seeds | act) - border
    leak = (seeds | act) & border
    if detail and leak:
        # map open to the void (no sky shells): keep the leaking play components, but only the air that has geometry above it
        # (rooms, under roofs) or lies within 2 x BAND above a floor in its column (open yards), inside the map's footprint
        comps |= leak
    P = np.isin(lab, list(comps))
    del lab
    if detail and leak:
        above = np.flip(np.cumsum(np.flip(phys & (sh == 0), 2), 2), 2) > 0
        nb = int(2 * BAND / vs); near = np.zeros(shape, bool)
        for k in range(1, nb + 1): near[:, :, k:] |= stand[:, :, :-k]
        P &= (above | near)
        del above, near
    band = np.zeros(shape, bool)
    for k in range(1, int(BAND / vs) + 1):
        band[:, :, k:] |= stand[:, :, :-k]
    band &= P
    def cells_of(mask):
        idx = np.argwhere(mask)
        return set(map(tuple, np.floor((lo + (idx + 0.5) * vs) / CELL).astype(int)))
    pc, bc = cells_of(P), cells_of(band)
    geo = cells_of(stand | visg)
    del stand
    low = set(bc); lower = (pc - low) & geo; medium = set(); dstats = {}; cstats = {}
    if all_lower: lower |= low; low = set()
    if lean: lower = set(low) | (lower & bc); low = set()      # only the walkable band gets a box (Lower); all other air falls to Lowest
    if detail and low:
        props = [m.origin(e) for e in m.entities() if m.cls(e).startswith(('prop_', 'weapon_')) or m.cls(e) in PLAY or m.cls(e) in ACTIVE]
        medium, low, lower, dstats = _detail_split(ms, props, low, lower, band, visg, phys, sh, lo, vs, shape)
    if not (all_lower or lean):
        plab, _ = ndimage.label(P)
        cor, cstats = sight_corridors(band, visg, lo, vs, shape, medium | low, plab)   # Lower and Lowest air both count as gap
        del plab
        medium = medium | cor; low = low - cor; lower = lower - cor
    sets = [('Medium', medium), ('Low', low), ('Lower', lower)]
    for fill in (0.75, 0.6, 0.5):
        hints = [(t, a, b) for t, own in sets if own for a, b in merge_boxes(boxes_from_cells(own), own, set().union(*[o for tt, o in sets if tt != t]), fill)]
        if len(hints) <= 120: break
    hints = [(t, np.array(a) * CELL, np.array(b) * CELL) for t, a, b in hints]
    hints = clip_hints(hints, P, lo, vs)
    hints.append(('Lowest', np.floor(allp.min(0) / 256) * 256 - 256, np.ceil(allp.max(0) / 256) * 256 + 256))
    # sky shells: keep the ones bordering playable air that is open once all sky shells are gone
    vl, _ = ndimage.label(~visg)
    leaky = P & np.isin(vl, list(_border(vl)))
    del vl
    near_leak = ndimage.binary_dilation(leaky, iterations=2)
    keep_ids = set(np.unique(sh[near_leak & (sh > 0)])) - {0}
    exclude = [x for si, x in enumerate(shells, 1) if si not in keep_ids and not x['visex']]
    extra = []
    if extra_visex_box is not None:
        a, b = np.array(extra_visex_box[0], float), np.array(extra_visex_box[1], float)
        for x in world:
            if x['visex'] or x['shell']: continue
            bb = m.bounds(x['n'])
            if bb and (np.array(bb[0]) >= a).all() and (np.array(bb[1]) <= b).all(): extra.append(x)
    stats = dict(vs=vs, play=P.sum() * vs ** 3 / 1e9, band=band.sum() * vs ** 3 / 1e9, shells=len(shells), kept=len(shells) - len(exclude),
                 hints=dict(collections.Counter(h[0] for h in hints)), detail=dstats, corridors=cstats)
    return dict(hints=hints, exclude=exclude, extra=extra, stats=stats)

def _detail_split(meshes_all, props, low, lower, band, visg, phys, sh, lo, vs, shape):
    """detail=True (stage D visfit_detail): split the walkable-band cells three ways.
    Medium: roofed cells that are busy to draw: mesh faces (world + brush entities) + PROP_WEIGHT per prop, per 256 cell, in the top 8%
    of the band cells and >= MED_FACES. Finer clusters there let the engine cull more of that detail behind walls.
    Lowest (no box): open-sky cells with almost nothing standing in them or around them (vertical vis geometry < OPEN_FILL of the
    3x3 cell column neighbourhood): nothing there can hide anything, so finer clusters only cost compile time.
    Lower: the rest of the open-sky cells. Low: everything else (enclosed play space)."""
    n = int(CELL / vs)
    faces = collections.Counter()
    for p in props: faces[tuple(np.floor(np.array(p, float) / CELL).astype(int))] += PROP_WEIGHT
    for x in meshes_all:
        if x['shell']: continue
        for mt, l in x['polys']:
            if not vis_relevant(mt) or mt.startswith('materials/tools/'): continue
            c0 = np.asarray(l, float).mean(0)
            faces[tuple(np.floor(c0 / CELL).astype(int))] += 1
    roofed = np.zeros(shape, bool); seen = np.zeros(shape[:2], bool)
    for z in range(shape[2] - 1, -1, -1):
        roofed[:, :, z] = seen; seen |= (phys[:, :, z] & (sh[:, :, z] == 0))
    # vertical geometry: vis voxels with empty space beside them horizontally (walls, pillars), not floors/ceilings
    vert = visg & (~np.roll(visg, 1, 0) | ~np.roll(visg, -1, 0) | ~np.roll(visg, 1, 1) | ~np.roll(visg, -1, 1))
    vert &= np.roll(visg, 1, 2) | np.roll(visg, -1, 2)
    def cell_slices(c):
        a = (np.array(c) * CELL - lo) / vs
        return tuple(slice(max(0, int(a[k])), max(0, min(shape[k], int(a[k]) + n))) for k in range(3))
    cnt = sorted(faces.get(c, 0) for c in low)
    thr = max(MED_FACES, cnt[int(len(cnt) * 0.92)] if cnt else MED_FACES)
    med, opn, lowest = set(), set(), set()
    for c in low:
        sl = cell_slices(c)
        b = band[sl]
        if not b.any(): continue
        rf = roofed[sl][b].mean()
        if rf >= 0.5:
            if faces.get(c, 0) >= thr: med.add(c)
            continue
        # open sky: how much vertical vis geometry stands in the 3x3 neighbourhood around this cell's band height
        zs = sl[2]; tot = 0; vv = 0
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                s2 = cell_slices((c[0] + dx, c[1] + dy, c[2]))
                tot += np.prod([q.stop - q.start for q in s2]); vv += int(vert[s2].sum())
        # a prop or gameplay entity standing there keeps a hint: in a Lowest cell it pops out of view from far away (ba_jail_keimusho)
        if tot and vv / tot < OPEN_FILL and faces.get(c, 0) < PROP_WEIGHT: lowest.add(c)
        elif rf < 0.1: opn.add(c)
    low = low - med - opn - lowest
    lower = (lower | opn) - lowest
    rc = sorted(faces.get(c, 0) for c in low | med)
    return med, low, lower, dict(medium=len(med), open_lower=len(opn), open_lowest=len(lowest), face_threshold=thr,
                                 faces_pct=[rc[int(len(rc) * q)] for q in (0.5, 0.9, 0.97, 0.99)] if rc else [])

def apply(m, pl):
    for e in m.by_class('visibility_hint'): m.remove_node(e)
    for t, mn, mx in pl['hints']:
        o = (mn + mx) / 2
        m.new_entity('visibility_hint', o, {'box_mins': ' '.join('%g' % v for v in mn - o), 'box_maxs': ' '.join('%g' % v for v in mx - o),
                                            'hintType': CODE[t]})
    for x in pl['exclude'] + pl['extra']:
        a = dmx.geta(m.E[x['n']], b'visexclude')
        if a: a[2] = True
        else: dmx.set_(m.E[x['n']], b'visexclude', dmx.T_BOOL, True)

def run(m, c, all_lower=False, extra_visex_box=None, lean=False, detail=False):
    old = collections.Counter({'3': 'Low', '8': 'Lower', '9': 'Lowest', '2': 'Medium', '0': 'High', '1': 'Normal', '10': 'Reduced'}
                              .get(m.P(e, 'hintType', ''), '?') for e in m.by_class('visibility_hint'))
    pl = plan(m, all_lower, extra_visex_box, lean=lean, detail=detail)
    apply(m, pl)
    s = pl['stats']; h = s['hints']
    c.log.append('visfit (%g-unit voxels): %.1f billion cubic units of playable air, %.1f of it walkable band; hints %d Medium, %d Low, %d Lower, %d Lowest%s%s'
                 % (s['vs'], s['play'], s['band'], h.get('Medium', 0), h.get('Low', 0), h.get('Lower', 0), h.get('Lowest', 0),
                    (' (detail split: %s)' % s['detail']) if s.get('detail') else '',
                    (' (replacing ' + ', '.join('%d %s' % (v, k) for k, v in old.items()) + ')') if old else ''))
    if s['shells']:
        c.log.append('visfit: %d of %d sky shell meshes set to Exclude from Vis, %d kept because they close playable air'
                     % (len(pl['exclude']), s['shells'], s['kept']))
    if pl['extra']: c.log.append('visfit: %d meshes inside %s set to Exclude from Vis' % (len(pl['extra']), extra_visex_box))
    cs = s.get('corridors') or {}
    if cs.get('cells'): c.log.append('visfit: %d Medium cells along %d long sight lines across gaps, so nothing pops out of view at the far end' % (cs['cells'], cs['lines']))
    if cs.get('cut'): c.todo.append('vis: %d long sight lines got no Medium corridor (over the %d cell limit): look for props popping out across long gaps' % (cs['cut'], MAX_CORRIDOR_CELLS))
    c.todo.append('vis: if anything pops in or out of view where players stand, change the nearest Lower hint to Low (or Low to Medium)')
    return pl
