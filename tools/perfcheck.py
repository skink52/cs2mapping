"""What a .vmap costs to draw, and what no player ever sees. Read-only, offline and repeatable (no frame times).

  python perfcheck.py <map.vmap> [--limit 12] [--area x0,y0,x1,y1 | --area-file poly.json] [--json] [--no-cache]

Reports:
  triangles        drawn mesh faces (tool faces left out) + stock prop triangles (LOD0, the worst case) from
                   data/stock_prop_facts.jsonl + addon models counted from the SMD / OBJ render meshes their source .vmdl
                   names (map in <addon>/maps/; LOD1+ and collision files left out); props_unmeasured = neither
  heaviest_props   model, copies, triangles each and in all (one bush x 149 copies x 7 500 tris = 1.1 M on a town map)
  heaviest_meshes  mesh nodeIDs with the most drawn triangles, with their centre and main material
  zones            2048-unit squares with the most triangles
  never_seen       props and meshes away from the floor players reach (reach.py: spawns + teleport destinations,
                   or outside --area) that no eye sees over a height map of opaque faces. Eyes: one per 384-unit
                   square of reached floor, 64 units up. Glass, water, fences, foliage and decals hide nothing;
                   arcades and canopies count as solid columns, so treat every entry as a candidate: delete it only
                   after the same in-game views before and after look the same.
  fade_hint        the heaviest props that have no fade distance (fademaxdist 0) and stand far from reached floor

Open maps have no visibility culling, so a house behind a hill is drawn every frame. Offer the pass on big or open
maps (Monsoon, Trench Warfare, IRONFRAME arenas); never trade looks for speed without asking skink52.

Ported from cs2-map-mcp's perfcheck.py (github.com/Rmgs123/cs2-map-mcp v1.5.1, MIT; the viewshed is theirs), on
skink52's faceindex.py / reach.py. Written by Claude (AI); not hand-written.
"""
import argparse, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import faceindex as FI
import reach as R

EYE_GRID = 384.0
OCC_CELL = 32.0
VIEW_CELL = 32.0
SEE_THROUGH = ('glass', 'water', 'fence', 'grate', 'chainlink', 'foliage', 'leaf', 'leaves', 'decal', 'overlay',
               'wire', 'cable', 'tools', 'sky', 'barbed', 'net', 'trans')


def addon_root(vmap):
    """content/csgo_addons/<addon> of a map saved in an addon's maps folder, else None"""
    d = os.path.dirname(os.path.abspath(vmap))
    return os.path.dirname(d) if os.path.basename(d).lower() == 'maps' else None


def _smd_tris(path):
    try:
        with open(path, encoding='utf-8', errors='replace') as f: text = f.read()
    except OSError:
        return None
    if path.lower().endswith('.obj'):
        return sum(max(0, len(ln.split()) - 3) for ln in text.splitlines() if ln.startswith('f '))
    tri = text.split('\ntriangles', 1)
    if len(tri) < 2: return 0
    return max(0, len([ln for ln in tri[1].split('\nend', 1)[0].splitlines() if ln.strip()]) // 4)


def own_tris(sc, content, cache=None):
    """fill tris of addon props from the render meshes their source .vmdl names (SMD / OBJ; collision and LOD1+ files left out)"""
    cache = {} if cache is None else cache
    for pr in sc.props:
        if not content or (pr.get('tris') is not None and not pr.get('own_bounds')): continue
        m = pr['model']
        if m not in cache:
            try:
                with open(os.path.join(content, m.replace('/', os.sep)), encoding='utf-8', errors='replace') as f: text = f.read()
            except OSError:
                cache[m] = None; continue
            total, any_file = 0, False
            for ref in sorted(set(re.findall(r'"([^"]+\.(?:smd|obj))"', text, re.I))):
                low = ref.lower()
                if re.search(r'phys|hull|collision|_lod[1-9]|lod[1-9]\b', low): continue
                n = _smd_tris(os.path.join(content, ref.replace('/', os.sep)))
                if n is not None: total += n; any_file = True
            cache[m] = total if any_file else None
        pr['tris'] = cache[m]
        pr['own'] = cache[m] is not None
    return cache


def _main_material(sc, idx):
    if not len(idx): return ''
    vals, cnt = np.unique(sc.mat[idx], return_counts=True)
    return sc.materials[int(vals[np.argmax(cnt)])]


def cost(sc, limit=12, area=None, content=None):
    if content: own_tris(sc, content)
    drawn = (sc.flags & FI.TOOL) == 0
    mesh_tris = int(drawn.sum())
    nodes, counts = np.unique(sc.node[drawn], return_counts=True) if mesh_tris else (np.zeros(0, int), np.zeros(0, int))
    rows, unknown, prop_tris, own = {}, 0, 0, 0
    for pr in sc.props:
        t = pr.get('tris')
        if t is None:
            unknown += 1; continue
        prop_tris += t
        if pr.get('own'): own += t
        row = rows.setdefault(pr['model'], [0, t]); row[0] += 1
    heavy_props = sorted(({'model': k, 'count': v[0], 'tris_each': v[1], 'tris': v[0] * v[1]} for k, v in rows.items()),
                         key=lambda r: -r['tris'])[:limit]
    heavy_meshes = []
    for i in np.argsort(-counts)[:limit]:
        idx = np.where(drawn & (sc.node == nodes[i]))[0]
        c = sc.tris[idx].reshape(-1, 3).mean(axis=0)
        heavy_meshes.append({'node': int(nodes[i]), 'tris': int(counts[i]), 'at': [round(float(v)) for v in c],
                             'material': _main_material(sc, idx)})
    zones = {}
    if mesh_tris:
        centre = sc.tris[drawn].mean(axis=1)
        keys, zc = np.unique(np.floor(centre[:, :2] / 2048).astype(int), axis=0, return_counts=True)
        for k, n in zip(keys.tolist(), zc.tolist()): zones[tuple(k)] = n
    for pr in sc.props:
        if pr.get('tris'):
            k = (int(pr['origin'][0] // 2048), int(pr['origin'][1] // 2048))
            zones[k] = zones.get(k, 0) + pr['tris']
    zone_rows = [{'box': [[k[0] * 2048, k[1] * 2048], [k[0] * 2048 + 2048, k[1] * 2048 + 2048]], 'tris': n}
                 for k, n in sorted(zones.items(), key=lambda kv: -kv[1])[:5]]
    out = {'triangles': {'meshes': mesh_tris, 'props': prop_tris, 'own_props': own, 'props_unmeasured': unknown, 'total': mesh_tris + prop_tris},
           'props': len(sc.props), 'heaviest_props': heavy_props, 'heaviest_meshes': heavy_meshes, 'zones': zone_rows}
    flood = R.flood(sc)
    if flood is None or not flood['seeds']:
        out['never_seen'] = 'no spawns, teleport destinations or floor to stand on: nothing to look from'
        return out
    out['never_seen'] = never_seen(sc, flood, limit, area)
    out['fade_hint'] = fade_hint(sc, flood, limit)
    return out


def _occluders(sc):
    names = [str(s).lower() for s in sc.materials]
    clear = np.array([any(w in s for w in SEE_THROUGH) for s in names] or [False])
    opaque = ((sc.flags & FI.TOOL) == 0) & ~clear[sc.mat] if len(sc.mat) else np.zeros(0, bool)
    tris = sc.tris[opaque]
    lo3, hi3 = sc.bounds
    x0, y0 = lo3[0] - OCC_CELL, lo3[1] - OCC_CELL
    nx, ny = int((hi3[0] - x0) / OCC_CELL) + 2, int((hi3[1] - y0) / OCC_CELL) + 2
    k = int(VIEW_CELL // OCC_CELL)
    nx, ny = (nx + k - 1) // k * k, (ny + k - 1) // k * k
    height = np.full(nx * ny, -1e9, np.float32)
    if len(tris):
        i, z = FI.raster(tris, x0, y0, OCC_CELL, nx, ny)
        np.maximum.at(height, i, z)
        pts = tris.reshape(-1, 3)                                  # walls leave no top inside a cell: their corners count
        gx = np.clip(((pts[:, 0] - x0) // OCC_CELL).astype(int), 0, nx - 1)
        gy = np.clip(((pts[:, 1] - y0) // OCC_CELL).astype(int), 0, ny - 1)
        np.maximum.at(height, gx * ny + gy, pts[:, 2])
    return height.reshape(nx, ny), x0, y0


def lowest_seen(height, x0, y0, eye):
    """per VIEW_CELL cell: the lowest height any eye sees there over the occluder height map (cs2-map-mcp's viewshed)"""
    k = int(VIEW_CELL // OCC_CELL)
    nx, ny = height.shape[0] // k, height.shape[1] // k
    occ = height[:nx * k, :ny * k].reshape(nx, k, ny, k).max(axis=(1, 3)).ravel()
    gx, gy = np.meshgrid(np.arange(nx), np.arange(ny), indexing='ij')
    gx, gy = gx.ravel().astype(np.float64), gy.ravel().astype(np.float64)
    low = np.full(nx * ny, np.inf)
    for ex, ey, ez in eye.tolist():
        fx, fy = (ex - x0) / VIEW_CELL - 0.5, (ey - y0) / VIEW_CELL - 0.5
        dx, dy = gx - fx, gy - fy
        d = np.hypot(dx, dy)
        back = np.where(d > 1.5, (d - 1.5) / np.maximum(d, 1e-9), 0.0)
        px = np.clip(np.rint(fx + dx * back), 0, nx - 1).astype(np.int64)
        py = np.clip(np.rint(fy + dy * back), 0, ny - 1).astype(np.int64)
        pred = px * ny + py
        dw = np.maximum(d, 0.5) * VIEW_CELL
        own = (occ - ez) / dw
        slope = np.full(nx * ny, -np.inf)
        band = np.floor(d * 2).astype(np.int64)
        order = np.argsort(band, kind='stable')
        edges = np.searchsorted(band[order], np.arange(band.max() + 2))
        first = d <= 1.5
        for b in range(len(edges) - 1):
            idx = order[edges[b]:edges[b + 1]]
            if not len(idx): continue
            idx = idx[~first[idx]]
            if len(idx):
                pr = pred[idx]
                slope[idx] = np.maximum(slope[pr], own[pr])
        low = np.minimum(low, np.where(np.isfinite(slope), ez + slope * dw, -np.inf))
    return low.reshape(nx, ny)


def _eyes(flood):
    pts = R.world(flood)[flood['reached']]
    eyes = {}
    for x, y, z in pts.tolist():
        k = (int(x // EYE_GRID), int(y // EYE_GRID))
        if k not in eyes or z > eyes[k][2]: eyes[k] = (x, y, z)
    return pts, np.array([[x, y, z + 64] for x, y, z in eyes.values()], dtype=np.float64)


def never_seen(sc, flood, limit, area=None):
    height, x0, y0 = _occluders(sc)
    pts, eye = _eyes(flood)
    near = {(int(x // 256) + dx, int(y // 256) + dy) for x, y, _ in pts.tolist() for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
    outside = (lambda x, y: not R.in_polygon(x, y, area)) if area else (lambda x, y: (int(x // 256), int(y // 256)) not in near)
    targets = []
    for pr in sc.props:
        if not pr.get('lo'): continue
        lo, hi = pr['lo'], pr['hi']
        if outside((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2):
            targets.append(('prop', pr['id'], pr['model'].rsplit('/', 1)[-1], pr.get('tris') or 0, lo, hi))
    drawn = np.where((sc.flags & FI.TOOL) == 0)[0]
    if len(drawn):
        order = drawn[np.argsort(sc.node[drawn], kind='stable')]
        ids, start, count = np.unique(sc.node[order], return_index=True, return_counts=True)
        nlo = np.minimum.reduceat(sc.tris[order].min(axis=1), start)
        nhi = np.maximum.reduceat(sc.tris[order].max(axis=1), start)
        for nid, lo, hi, c in zip(ids.tolist(), nlo.tolist(), nhi.tolist(), count.tolist()):
            if (hi[0] - lo[0]) * (hi[1] - lo[1]) > 4096 ** 2: continue          # ground and huge shells are always in view somewhere
            if outside((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2):
                targets.append(('mesh', int(nid), '', int(c), lo, hi))
    low = lowest_seen(height, x0, y0, eye)

    def visible(lo, hi):
        cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
        tz = hi[2] - 1
        for ax, ay, az in ((cx, cy, tz), (lo[0], lo[1], tz), (hi[0], lo[1], tz), (hi[0], hi[1], tz), (lo[0], hi[1], tz),
                           (cx, cy, (lo[2] + tz) / 2)):
            gx = min(max(int((ax - x0) // VIEW_CELL), 0), low.shape[0] - 1)
            gy = min(max(int((ay - y0) // VIEW_CELL), 0), low.shape[1] - 1)
            if az >= low[gx, gy] - 1: return True
        return False

    hidden = sorted((t for t in targets if not visible(t[4], t[5])), key=lambda t: -t[3])
    return {'eyes': len(eye), 'checked': len(targets), 'count': len(hidden), 'tris': int(sum(t[3] for t in hidden)),
            'objects': [{'kind': k, ('node' if k == 'mesh' else 'id'): i, **({'model': mdl} if mdl else {}), 'tris': tr,
                         'at': [round((lo[0] + hi[0]) / 2), round((lo[1] + hi[1]) / 2), round(lo[2])]}
                        for k, i, mdl, tr, lo, hi in hidden[:limit]],
            'note': 'candidates only: canopies and arcades count as solid; delete after the same in-game views before and after match'}


def fade_hint(sc, flood, limit, far=2048.0):
    """props with no fade distance standing more than `far` units from any reached floor, heaviest models first"""
    pts = R.world(flood)[flood['reached']]
    if not len(pts): return []
    cells = {(int(x // far), int(y // far)) for x, y, _ in pts.tolist()}
    rows = {}
    for pr in sc.props:
        if not pr.get('tris') or pr.get('fademaxdist', 0) > 0: continue
        k = (int(pr['origin'][0] // far), int(pr['origin'][1] // far))
        if any((k[0] + dx, k[1] + dy) in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)): continue
        r = rows.setdefault(pr['model'], [0, pr['tris']]); r[0] += 1
    return [{'model': m, 'count': c, 'tris': c * t} for m, (c, t) in sorted(rows.items(), key=lambda kv: -kv[1][0] * kv[1][1])[:limit]]


def main(argv=None):
    ap = argparse.ArgumentParser(description='What a map costs to draw, and what nobody sees (read-only)')
    ap.add_argument('vmap'); ap.add_argument('--limit', type=int, default=12); ap.add_argument('--area'); ap.add_argument('--area-file')
    ap.add_argument('--json', action='store_true'); ap.add_argument('--no-cache', action='store_true')
    ap.add_argument('--no-own', action='store_true', help="don't count addon models' source meshes")
    a = ap.parse_args(argv)
    try:
        sc = FI.load(a.vmap, cache=not a.no_cache)
        res = cost(sc, a.limit, R.parse_area(a.area, a.area_file), None if a.no_own else addon_root(a.vmap))
    except (OSError, ValueError) as ex:
        print('cannot read %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    res['map'] = os.path.basename(a.vmap)
    res.update(level='untested', manual_check_required=True, checked="the .vmap's meshes and props, offline (triangle counts, not frame times)")
    if a.json:
        print(json.dumps(res, indent=1)); return 0
    t = res['triangles']
    print('%s: %d triangles (meshes %d, props %d of which addon models %d; %d props not measured), %d props'
          % (res['map'], t['total'], t['meshes'], t['props'], t['own_props'], t['props_unmeasured'], res['props']))
    print('heaviest props:'); [print('  %8d  %4d x %6d  %s' % (r['tris'], r['count'], r['tris_each'], r['model'])) for r in res['heaviest_props']]
    print('heaviest meshes:'); [print('  %8d  node %d at %s  %s' % (r['tris'], r['node'], r['at'], r['material'])) for r in res['heaviest_meshes']]
    print('busiest 2048-unit zones:'); [print('  %8d  %s' % (r['tris'], r['box'])) for r in res['zones']]
    ns = res['never_seen']
    if isinstance(ns, str): print('never seen: ' + ns)
    else:
        print('never seen: %d of %d objects away from players (%d tris), %d eyes; %s' % (ns['count'], ns['checked'], ns['tris'], ns['eyes'], ns['note']))
        for o in ns['objects']: print('  %8d  %s %s %s' % (o['tris'], o['kind'], o.get('model') or 'node %s' % o.get('node'), o['at']))
    if res.get('fade_hint'):
        print('far props with no fade distance (fademaxdist 0):')
        for r in res['fade_hint']: print('  %8d  %4d x  %s' % (r['tris'], r['count'], r['model']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
