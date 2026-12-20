"""Where can players get? A flood fill from the spawns over a .vmap's solid faces, and where players get out.

  python reach.py <map.vmap> [--area x0,y0,x1,y1 | --area-file poly.json] [--png out.png] [--json] [--no-props] [--no-cache]

Read-only. Exit 0 = nothing at warning level, 1 = warnings, 2 = the map could not be read.

  warning escape     reached floor outside the play area (--area box, or --area-file: a JSON list of [x, y] points or
                     {"outline": [[x, y], ...]}): players get out, e.g. through a gap between a fence and a wall
  warning crouch_jump  floor outside the play area that only a crouch-jump reaches (a 56-66 u ledge): players who know the
                     trick get out
  warning void_edge  reached floor next to a cell with no floor under it and no wall or clip in the way, outside every
                     trigger_hurt / trigger_teleport: players can walk off the built map into nothing
  info    unreached  starts that stand on no floor the fill could use (on a prop, in a wall, or in the air)

The player is a world-axis box 32 x 32 x 72 (it does not turn with a rotated building: a doorway turned 45 degrees needs
45 units, not 32), steps 18 units, jumps 55.83 units up (66.02 crouch-jumping) and may drop any height: create/movement.py,
reported by cs2-nav, not In-game verified. A node is a floor height in a 16-unit
cell (32 on big maps) where the box fits: no face between 2 and 72 over the floor, no wall between 18.5 and 72.
The fill starts at the spawns and at every info_teleport_destination / point_teleport (scripts and triggers move
players there; --no-teleports leaves them out, --seed x,y,z adds a start). Neighbouring nodes (diagonals too) connect when the step can be walked or jumped; a hop two cells straight over the strip
beside a wall (where the box does not fit) joins the floor at a ledge's foot to its top, and its top to the foot. Props block with their collision
footprint (data/stock_prop_facts.jsonl); props with solid 0 or without collision don't. Deliberate pits into a kill
trigger are not void edges. --png draws a top view: reached floor green, floor nobody reaches grey, findings red.

Ported from cs2-map-mcp's reach.py (github.com/Rmgs123/cs2-map-mcp v1.5.1, MIT): the flood fill and wall raster are
theirs; the void-edge check, the two-cell ledge hop, the crouch-jump tier and the stand-alone CLI are ours. Written by Claude (AI); not hand-written.
"""
import argparse, json, math, os, sys
from collections import defaultdict, deque
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import faceindex as FI


def _movement():
    """create/movement.py (the shared movement numbers) loaded by path; None in the PC copy of tools/, which has no create/"""
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'create', 'movement.py')
    if not os.path.isfile(p): return None
    spec = importlib.util.spec_from_file_location('movement', p); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


M = _movement()
if M is not None: _STEP, _JUMP, _CJUMP, _TALL = M.STEP, M.JUMP_HEIGHT, M.CROUCH_JUMP_HEIGHT, M.PLAYER_HEIGHT
else: _STEP, _JUMP, _CJUMP, _TALL = 18.0, 55.83, 66.02, 72.0     # the same values (reported by cs2-nav, not In-game verified)

CELL = 16.0
HALF = 16.0
STEP = _STEP + 0.5                      # 0.5 u slack for rasterised heights
JUMP = _JUMP                            # standing jump
CROUCH_JUMP = _CJUMP                    # crouch-jump: the 56-66 u ledges (boost and escape spots)
TALL = _TALL
MAX_CELLS = 3_000_000
FLOOR_NZ = 0.7
SEV = {'escape': 'warning', 'crouch_jump': 'warning', 'void_edge': 'warning', 'unreached': 'info'}


def _walls(tris, x0, y0, cell, nx, ny):
    """(cell index, zlo, zhi) of cells whose player box (centre +-HALF) a steep face crosses (cs2-map-mcp reach._walls)."""
    if not len(tris):
        return np.zeros(0, int), np.zeros(0, np.float32), np.zeros(0, np.float32)
    tris = np.asarray(tris, np.float64)
    out_i, out_lo, out_hi = [], [], []
    a, b, c = tris[:, 0, :2], tris[:, 1, :2], tris[:, 2, :2]
    d_ab, d_bc, d_ca = np.linalg.norm(a - b, axis=1), np.linalg.norm(b - c, axis=1), np.linalg.norm(c - a, axis=1)
    p = np.where((d_ab >= d_bc) & (d_ab >= d_ca), 0, np.where(d_bc >= d_ca, 1, 2))
    s0 = np.where(p[:, None] == 0, a, np.where(p[:, None] == 1, b, c))
    s1 = np.where(p[:, None] == 0, b, np.where(p[:, None] == 1, c, a))
    zlo, zhi = tris[:, :, 2].min(axis=1), tris[:, :, 2].max(axis=1)
    length = np.linalg.norm(s1 - s0, axis=1)
    steps = np.maximum(1, np.ceil(length / min(cell * 0.25, 4.0))).astype(int)
    reach = int(math.ceil(HALF / cell))
    for n in sorted(set(steps.tolist())):
        sel = np.where(steps == n)[0]
        for part in np.array_split(sel, max(1, len(sel) * (n + 1) // 400_000 + 1)):
            f = (np.arange(n + 1) / n)[None, :, None]
            pts = s0[part][:, None, :] + (s1[part] - s0[part])[:, None, :] * f
            ci = np.floor((pts - [x0, y0]) / cell).astype(int)
            for dx in range(-reach - 1, reach + 2):
                for dy in range(-reach - 1, reach + 2):
                    gx, gy = ci[..., 0] + dx, ci[..., 1] + dy
                    cx, cy = x0 + (gx + 0.5) * cell, y0 + (gy + 0.5) * cell
                    hit = (np.abs(cx - pts[..., 0]) <= HALF) & (np.abs(cy - pts[..., 1]) <= HALF) & \
                          (gx >= 0) & (gy >= 0) & (gx < nx) & (gy < ny)
                    if not hit.any(): continue
                    t_idx = np.broadcast_to(part[:, None], hit.shape)[hit]
                    out_i.append((gx * ny + gy)[hit]); out_lo.append(zlo[t_idx]); out_hi.append(zhi[t_idx])
    if not out_i:
        return np.zeros(0, int), np.zeros(0, np.float32), np.zeros(0, np.float32)
    i = np.concatenate(out_i); lo, hi = np.concatenate(out_lo), np.concatenate(out_hi)
    lo_i = np.clip(np.round(lo), -32768, 32767).astype(np.int64) + 32768
    hi_i = np.clip(np.round(hi), -32768, 32767).astype(np.int64) + 32768
    key = np.unique((i.astype(np.int64) << 32) | (lo_i << 16) | hi_i)
    return ((key >> 32).astype(int), (((key >> 16) & 0xFFFF) - 32768).astype(np.float32),
            ((key & 0xFFFF) - 32768).astype(np.float32))


def _prop_walls(sc, box):
    """four vertical triangles per blocking prop footprint (world AABB of its 0-72 collision band)"""
    x0, y0, x1, y1 = box
    out = []
    for pr in sc.props:
        if pr['solid'] == '0' or pr.get('parented') or not pr.get('foot') or pr['cls'].startswith('prop_physics'):
            continue
        (bx0, by0, z0), (bx1, by1, z1) = pr['foot']
        if bx1 < x0 or bx0 > x1 or by1 < y0 or by0 > y1: continue
        for (ax, ay), (cx, cy) in (((bx0, by0), (bx1, by0)), ((bx1, by0), (bx1, by1)), ((bx1, by1), (bx0, by1)), ((bx0, by1), (bx0, by0))):
            out.append([[ax, ay, z0], [cx, cy, z0], [cx, cy, z1]])
    return np.asarray(out, np.float32).reshape(-1, 3, 3)


def flood(sc, box=None, props=True, teleports=True, extra=()):
    """{cell, origin, shape, nodes (N, 3) [gx, gy, z], reached (N,), seeds, spawns, walls} or None (no spawns / no floor).
    Starts: the spawns, teleport destinations (teleports=True) and `extra` points."""
    spawns = list(sc.spawns) + (list(sc.teleports) if teleports else []) + [tuple(p) for p in extra]
    if not spawns or not len(sc.tris):
        return None
    solid = (sc.flags & FI.SOLID) > 0
    if box is None:
        lo3, hi3 = sc.bounds
        box = [min([lo3[0]] + [s[0] - 256 for s in spawns]), min([lo3[1]] + [s[1] - 256 for s in spawns]),
               max([hi3[0]] + [s[0] + 256 for s in spawns]), max([hi3[1]] + [s[1] + 256 for s in spawns])]
    cell = CELL
    while (box[2] - box[0]) * (box[3] - box[1]) / cell ** 2 > MAX_CELLS:
        cell *= 2
    x0, y0 = box[0] - 2 * cell, box[1] - 2 * cell
    nx, ny = int((box[2] - x0) / cell) + 3, int((box[3] - y0) / cell) + 3
    t = sc.tris[solid]
    tlo, thi = t.min(axis=1), t.max(axis=1)
    keep = (thi[:, 0] >= x0 - HALF) & (tlo[:, 0] <= x0 + nx * cell + HALF) & (thi[:, 1] >= y0 - HALF) & (tlo[:, 1] <= y0 + ny * cell + HALF)
    tris = t[keep]
    if not len(tris):
        return None
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    ln = np.linalg.norm(n, axis=1)
    nz = np.divide(n[:, 2], ln, out=np.zeros(len(n), np.float32), where=ln > 1e-9)
    floors = tris[nz > FLOOR_NZ]
    others = tris[(np.abs(nz) >= 0.05) & ~(nz > FLOOR_NZ)]
    steep = tris[np.abs(nz) < FLOOR_NZ]
    if props:
        pw = _prop_walls(sc, (x0, y0, x0 + nx * cell, y0 + ny * cell))
        if len(pw): steep = np.concatenate([steep, pw])
    fi, fz = FI.raster(floors, x0, y0, cell, nx, ny)
    oi, oz = FI.raster(others, x0, y0, cell, nx, ny)
    ai, az = np.concatenate([fi, oi]), np.concatenate([fz, oz])
    wi, wlo, whi = _walls(steep, x0, y0, cell, nx, ny)
    order = np.lexsort((fz, fi)); fi, fz = fi[order], fz[order]
    k = np.ones(len(fi), bool); k[1:] = ~((fi[1:] == fi[:-1]) & (fz[1:] - fz[:-1] < 2)); fi, fz = fi[k], fz[k]
    BIG, SHIFT = 1e6, 4e5
    fkey = fi.astype(np.float64) * BIG + fz + SHIFT
    akey = np.sort(ai.astype(np.float64) * BIG + az + SHIFT)
    ceiling = (np.searchsorted(akey, fkey + TALL, 'left') - np.searchsorted(akey, fkey + 2, 'right')) > 0
    order = np.lexsort((wlo, wi))
    wkey = wi[order].astype(np.float64) * BIG + wlo[order] + SHIFT
    wtop = np.maximum.accumulate(wi[order].astype(np.float64) * BIG + whi[order] + SHIFT) if len(wkey) else wkey
    last = np.searchsorted(wkey, fkey + TALL, 'left') - 1
    walled = np.zeros(len(fkey), bool); has = last >= 0
    walled[has] = wtop[last[has]] > fkey[has] + STEP
    ok = ~ceiling & ~walled
    nodes = list(zip(fi[ok].tolist(), fz[ok].tolist()))
    if not nodes:
        return None
    by_cell = defaultdict(list)
    for j, (i, _) in enumerate(nodes): by_cell[i].append(j)
    zs = np.array([z for _, z in nodes], dtype=np.float32)
    seeds = []
    for sx, sy, sz in spawns:
        gx, gy = int((sx - x0) // cell), int((sy - y0) // cell)
        best = None
        for dx in (0, -1, 1):
            for dy in (0, -1, 1):
                for j in by_cell.get((gx + dx) * ny + gy + dy, ()):
                    if zs[j] <= sz + 8 and zs[j] >= sz - 96 and (best is None or zs[j] > zs[best]): best = j
        if best is not None: seeds.append(best)
    wall_at = defaultdict(list)
    for i, lo, hi in zip(wi.tolist(), wlo.tolist(), whi.tolist()): wall_at[i].append((lo, hi))
    reached = _fill(nodes, zs, by_cell, ny, wall_at, seeds, JUMP)
    reached_crouch = _fill(nodes, zs, by_cell, ny, wall_at, np.nonzero(reached)[0].tolist(), CROUCH_JUMP, reached.copy())
    arr = np.array([[i // ny, i % ny, z] for i, z in nodes], dtype=np.float32)
    return {'cell': cell, 'origin': (x0, y0), 'shape': (nx, ny), 'nodes': arr, 'reached': reached, 'reached_crouch': reached_crouch,
            'seeds': len(seeds), 'spawns': len(spawns), 'walls': (wi, wlo, whi), 'any_floor': set(fi.tolist()) | set(oi.tolist())}


def _clear(wall_at, by_cell, zs, i, zlo, zhi):
    """nothing in cell i between zlo and zhi: no wall reaching into the band, no floor inside it"""
    if any(hi > zlo and lo < zhi for lo, hi in wall_at.get(i, ())): return False
    return not any(zlo < zs[q] < zhi for q in by_cell.get(i, ()))


def _fill(nodes, zs, by_cell, ny, wall_at, seeds, up, reached=None):
    """breadth-first fill from `seeds` (node indices). Moves: to any of the 8 neighbour cells a step (STEP) up or any height down,
    straight (not diagonal) neighbours up to `up` (a jump); and a hop two cells straight over the strip beside a wall, where no node
    stands (a player 16 u from the wall face), up to `up` or any height down, when nothing in the middle cell rises 2 u over the
    higher of the two floors (the ledge face itself, a curb). Returns the reached flags (bool per node)."""
    reached = np.zeros(len(nodes), bool) if reached is None else reached
    queue = deque(seeds)
    for s_ in seeds: reached[s_] = True
    while queue:
        j = queue.popleft()
        i, z = nodes[j]
        gx, gy = divmod(i, ny)
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            for q in by_cell.get((gx + dx) * ny + gy + dy, ()):
                if not reached[q] and zs[q] - z <= (up if dx == 0 or dy == 0 else STEP):
                    reached[q] = True; queue.append(q)
            if dx and dy: continue
            mid = (gx + dx) * ny + gy + dy
            for q in by_cell.get((gx + 2 * dx) * ny + gy + 2 * dy, ()):
                if reached[q] or zs[q] - z > up: continue
                top = max(z, float(zs[q]))
                if _clear(wall_at, by_cell, zs, mid, top + 2.0, top + TALL):
                    reached[q] = True; queue.append(q)
    return reached


def world(r):
    x0, y0 = r['origin']
    return np.stack([x0 + (r['nodes'][:, 0] + 0.5) * r['cell'], y0 + (r['nodes'][:, 1] + 0.5) * r['cell'], r['nodes'][:, 2]], axis=1)


def in_polygon(x, y, poly):
    inside = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]; xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi: inside = not inside
        j = i
    return inside


def _group(points, cell, size=512):
    """findings from points: 512-unit squares, squares that touch merged into one run (a long edge is one finding)"""
    squares = {}
    for x, y, z in points: squares.setdefault((int(x // size), int(y // size)), []).append((x, y, z))
    seen, out = set(), []
    for k0 in squares:
        if k0 in seen: continue
        run, todo = [], [k0]; seen.add(k0)
        while todo:
            k = todo.pop(); run.append(k)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    q = (k[0] + dx, k[1] + dy)
                    if q in squares and q not in seen: seen.add(q); todo.append(q)
        pts = [p for k in run for p in squares[k]]
        x, y, z = pts[len(pts) // 2]
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        out.append({'at': [round(x, 1), round(y, 1), round(z, 1)], 'area_m2': round(len(pts) * (cell / 39.37) ** 2, 1), 'cells': len(pts),
                    'box': [[round(min(xs)), round(min(ys))], [round(max(xs)), round(max(ys))]]})
    return sorted(out, key=lambda g: -g['cells'])


def escapes(r, poly, crouch=False):
    """groups of reached floor outside the polygon; crouch=True: floor outside it that only a crouch-jump reaches"""
    pts = world(r)[(r['reached_crouch'] & ~r['reached']) if crouch else r['reached']]
    return _group([p for p in pts.tolist() if not in_polygon(p[0], p[1], poly)], r['cell'])


def void_edges(r, triggers=()):
    """groups of reached nodes beside a cell with no floor at any height and nothing in the way at the node's height"""
    nx, ny = r['shape']; cell = r['cell']; x0, y0 = r['origin']
    wi, wlo, whi = r['walls']
    walls = defaultdict(list)
    for i, lo, hi in zip(wi.tolist(), wlo.tolist(), whi.tolist()): walls[i].append((lo, hi))
    floor = r['any_floor']
    pts = world(r)
    out = []
    for j in np.where(r['reached'])[0].tolist():
        gx, gy, z = int(r['nodes'][j, 0]), int(r['nodes'][j, 1]), float(r['nodes'][j, 2])
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ax, ay = gx + dx, gy + dy
            i = ax * ny + ay
            if 0 <= ax < nx and 0 <= ay < ny and i in floor: continue
            if any(hi > z + STEP and lo < z + TALL for lo, hi in walls.get(i, ())): continue
            px, py = x0 + (ax + 0.5) * cell, y0 + (ay + 0.5) * cell
            if any(lo[0] - 32 <= px <= hi[0] + 32 and lo[1] - 32 <= py <= hi[1] + 32 and lo[2] <= z + 8 for _, lo, hi in triggers): continue
            out.append(tuple(pts[j].tolist()))
            break
    return _group(out, cell)


def picture(r, path, marks=()):
    from PIL import Image
    nx, ny = r['shape']
    img = np.full((ny, nx, 3), 18, np.uint8)
    nodes = r['nodes'].astype(int)
    img[ny - 1 - nodes[:, 1], nodes[:, 0]] = (90, 90, 90)
    hit = nodes[r['reached']]
    img[ny - 1 - hit[:, 1], hit[:, 0]] = (70, 200, 90)
    x0, y0 = r['origin']
    for x, y in marks:
        gx, gy = int((x - x0) // r['cell']), int((y - y0) // r['cell'])
        img[max(0, ny - 1 - gy - 3):ny - gy + 3, max(0, gx - 3):gx + 4] = (230, 50, 50)
    im = Image.fromarray(img)
    scale = max(1, int(1024 / max(nx, ny)))
    if scale > 1: im = im.resize((nx * scale, ny * scale), Image.NEAREST)
    im.save(path)
    return path


def check(sc, area=None, props=True, png=None, teleports=True, extra=()):
    r = flood(sc, props=props, teleports=teleports, extra=extra)
    found = []
    def add(code, text, at=None):
        f = {'severity': SEV[code], 'code': code, 'text': text}
        if at is not None: f['at'] = at
        found.append(f)
    if r is None:
        add('unreached', 'no spawns or no solid floor: nothing to fill from')
        return {'findings': found}
    if r['seeds'] < r['spawns']:
        add('unreached', '%d of %d starts (spawns, teleport destinations) stand on no usable floor (on a prop, in a wall, or more than 96 u up)'
            % (r['spawns'] - r['seeds'], r['spawns']))
    if area:
        for g in escapes(r, area)[:12]:
            add('escape', 'players reach %.1f m2 of floor outside the play area around (%g, %g, %g), in %s' % (g['area_m2'], *g['at'], g['box']), g['at'])
        for g in escapes(r, area, crouch=True)[:12]:
            add('crouch_jump', 'a crouch-jump (%.2f u ledge; a standing jump makes %.2f) reaches %.1f m2 of floor outside the play area around (%g, %g, %g), in %s'
                % (CROUCH_JUMP, JUMP, g['area_m2'], *g['at'], g['box']), g['at'])
    for g in void_edges(r, sc.triggers)[:12]:
        add('void_edge', 'reached floor ends in nothing (no floor, wall, clip or kill trigger) along %d cells in %s, e.g. (%g, %g, %g)'
            % (g['cells'], g['box'], *g['at']), g['at'])
    if png:
        picture(r, png, [f['at'][:2] for f in found if f.get('at')])
    nreach = int(r['reached'].sum())
    return {'cell': r['cell'], 'nodes': len(r['reached']), 'reached': nreach, 'crouch_jump_only': int((r['reached_crouch'] & ~r['reached']).sum()),
            'reached_m2': round(nreach * (r['cell'] / 39.37) ** 2), 'seeds': r['seeds'], 'spawns': r['spawns'], 'findings': found}


def parse_area(box=None, path=None):
    if box:
        x0, y0, x1, y1 = [float(v) for v in box.split(',')]
        return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if path:
        with open(path, encoding='utf-8') as f: d = json.load(f)
        pts = d.get('outline') if isinstance(d, dict) else d
        return [(float(p[0]), float(p[1])) for p in pts]
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description='Where players can get, and where they get out (read-only)')
    ap.add_argument('vmap'); ap.add_argument('--area'); ap.add_argument('--area-file'); ap.add_argument('--png')
    ap.add_argument('--json', action='store_true'); ap.add_argument('--no-props', action='store_true'); ap.add_argument('--no-cache', action='store_true')
    ap.add_argument('--no-teleports', action='store_true'); ap.add_argument('--seed', action='append', default=[], help='x,y,z: another start (repeatable)')
    a = ap.parse_args(argv)
    try:
        sc = FI.load(a.vmap, cache=not a.no_cache)
        res = check(sc, parse_area(a.area, a.area_file), not a.no_props, a.png, not a.no_teleports,
                    [tuple(float(v) for v in x.split(',')) for x in a.seed])
    except (OSError, ValueError) as ex:
        print('cannot read %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    res['map'] = os.path.basename(a.vmap)
    res.update(level='untested', manual_check_required=True, checked="the .vmap's floors and walls, offline (a walk simulation, no player movement in game)")
    warn = sum(f['severity'] == 'warning' for f in res['findings'])
    if a.json: print(json.dumps(res, indent=1))
    else:
        for f in res['findings']: print('%s\t%s\t%s' % (f['severity'], f['code'], f['text']))
        if 'reached' in res:
            print('# %s: %d of %d floor cells reached (%d m2, %g-unit cells) from %d of %d starts, %d more by a crouch-jump only; %d warnings'
                  % (res['map'], res['reached'], res['nodes'], res['reached_m2'], res['cell'], res['seeds'], res['spawns'], res['crouch_jump_only'], warn))
    return 1 if warn else 0


if __name__ == '__main__':
    sys.exit(main())
