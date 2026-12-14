"""Region maps: one area of a big .vmap written as a throwaway map that compiles and loads in a fraction of the time.

  python region.py <map.vmap> --box x0,y0,x1,y1 [--box ...] [--out <name>_region.vmap] [--margin 64] [--dry-run] [--json]

Keeps, from the saved map (never changes it):
- meshes and brush entities whose box comes within --margin units of a region box (big meshes that cross it, such
  as the terrain, are kept whole and those over 64 faces listed: cutting faces out of them is not done here);
- spatial point entities (props, lights, particles, sounds, spawns, light probe volumes, cubemaps, decals...) inside
  a box + margin;
- every other point entity wherever it stands (logic, scripts, HUD layouts, env_sky, light_environment, fog, map
  parameters, team intros), so the map's I/O and scripts still find their targets;
- groups that still hold something.
When no spawn is left inside, one T and one CT spawn are added at the first box's centre, on the highest solid floor
there (a region without a spawn loads with the player falling: black frames).
Coordinates stay those of the full map, so getpos, marks and preview views apply as they are. The output must be a new
file or an earlier region (its name ends in _region*.vmap); the source map is never overwritten. Compile it with
`rcompile.py` like any other map, then delete it.

Idea from cs2-map-mcp's region.py (github.com/Rmgs123/cs2-map-mcp v1.5.1, MIT); written fresh on skink52's
vmapedit / faceindex. Written by Claude (AI); not hand-written.
"""
import argparse, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import dmx
import vmapedit as V, mapsanity, faceindex as FI

SPATIAL = ('prop_', 'light_', 'info_particle_system', 'point_soundevent', 'snd_', 'ambient_', 'info_player_', 'info_deathmatch_spawn',
           'env_light_probe_volume', 'env_combined_light_probe_volume', 'env_cubemap', 'info_overlay', 'env_decal', 'info_target',
           'info_teleport_destination', 'env_sprite', 'env_beam', 'env_spark', 'env_smokestack', 'env_fire', 'env_explosion',
           'env_shake', 'visibility_hint', 'func_', 'trigger_', 'weapon_', 'item_', 'path_', 'keyframe_', 'move_rope', 'info_hostage')
SPAWNS = ('info_player_terrorist', 'info_player_counterterrorist', 'info_deathmatch_spawn')


def _xy_box_of_mesh(m, node):
    md = m.g(node, b'meshData')
    if md is None: return None
    vs = mapsanity._streams(m, md, b'vertexData')
    pos = next((v for k, v in vs.items() if k.startswith('position')), None)
    if not pos: return None
    o = m.g(node, b'origin', [0, 0, 0]); ang = m.g(node, b'angles', [0, 0, 0]); sc = m.g(node, b'scales', [1, 1, 1])
    p = np.asarray(pos, float) * np.asarray(sc, float)
    if any(ang):
        R = np.asarray(V.rot_matrix(ang)); p = p @ R.T
    p = p + np.asarray(o, float)
    nfaces = len(m.g(md, b'faceEdgeIndices') or [])
    return p.min(axis=0).tolist(), p.max(axis=0).tolist(), nfaces


def _touch(lo, hi, boxes, margin):
    return any(hi[0] >= b[0] - margin and lo[0] <= b[2] + margin and hi[1] >= b[1] - margin and lo[1] <= b[3] + margin for b in boxes)


def _within(lo, hi, boxes, margin):
    return any(lo[0] >= b[0] - margin and hi[0] <= b[2] + margin and lo[1] >= b[1] - margin and hi[1] <= b[3] + margin for b in boxes)


def plan(m, boxes, margin=64.0):
    """{keep: set(node), drop: set(node), whole: [{node, faces, box}], spawns_inside: n}"""
    keep, drop, whole = set(), set(), []
    spawns_inside = 0

    def subtree_box(n):
        out = []
        for c, _ in m.walk(n):
            if m.type(c) == b'CMapMesh':
                b = _xy_box_of_mesh(m, c)
                if b: out.append(b)
        if m.type(n) == b'CMapMesh':
            b = _xy_box_of_mesh(m, n)
            if b: out.append(b)
        if not out: return None
        return [min(b[0][i] for b in out) for i in range(3)], [max(b[1][i] for b in out) for i in range(3)], sum(b[2] for b in out)

    def visit(n):
        nonlocal spawns_inside
        t = m.type(n)
        if t in (b'CMapGroup', b'CMapPrefab'):
            kept = False
            for c in m.children(n):
                kept = visit(c) or kept
            (keep if kept else drop).add(n)
            return kept
        if t == b'CMapMesh' or (t == b'CMapEntity' and any(m.type(c) == b'CMapMesh' for c, _ in m.walk(n))):
            b = subtree_box(n)
            if b is None:
                keep.add(n); return True
            lo, hi, faces = b
            if not _touch(lo, hi, boxes, margin):
                drop.add(n); return False
            if not _within(lo, hi, boxes, margin * 6) and faces > 64:      # small tiles over the edge are not worth a line
                whole.append({'node': m.g(n, b'nodeID', n), 'faces': faces,
                              'box': [[round(lo[0]), round(lo[1])], [round(hi[0]), round(hi[1])]],
                              'class': m.cls(n) if t == b'CMapEntity' else 'mesh'})
            keep.add(n); return True
        if t == b'CMapEntity':
            c = m.cls(n).lower()
            if not c.startswith(SPATIAL):
                keep.add(n); return True
            o = m.origin(n)
            if _touch(o, o, boxes, margin):
                keep.add(n)
                if c in SPAWNS: spawns_inside += 1
                return True
            drop.add(n); return False
        keep.add(n); return True                  # anything else (cordons, paths, instances): kept
    for c in m.children(m.world): visit(c)
    return {'keep': keep, 'drop': drop, 'whole': sorted(whole, key=lambda w: -w['faces']), 'spawns_inside': spawns_inside}


def _floor_z(sc, x, y, top=1e9):
    solid = sc.tris[(sc.flags & FI.SOLID) > 0]
    if not len(solid): return 0.0
    i, z = FI.raster(solid, x - 8, y - 8, 16, 1, 1)
    z = z[z < top]
    return float(z.max()) if len(z) else 0.0


def cut(path, boxes, out=None, margin=64.0, dry_run=False):
    src = os.path.abspath(path)
    out = os.path.abspath(out or re.sub(r'\.vmap$', '', src, flags=re.I) + '_region.vmap')
    if os.path.normcase(out) == os.path.normcase(src):
        raise ValueError('the region would overwrite its source map')
    if os.path.exists(out) and not re.search(r'_region\w*\.vmap$', out, re.I):
        raise ValueError('%s exists and is not a region map (name ending _region*.vmap): pick another --out' % out)
    m = V.Map(src)
    p = plan(m, boxes, margin)
    before = len(m.entities())
    res = {'source': os.path.basename(src), 'out': out, 'boxes': boxes, 'margin': margin,
           'kept_top_level': sum(1 for c in m.children(m.world) if c in p['keep']),
           'dropped_top_level': sum(1 for c in m.children(m.world) if c in p['drop']),
           'kept_whole': p['whole'][:20], 'spawns_inside': p['spawns_inside'], 'spawns_added': 0}
    if dry_run:
        return res
    def filt(n):
        a = dmx.geta(m.E[n], b'children')
        if a is None: return
        a[2] = [c for c in a[2] if c not in p['drop']]
        for c in a[2]:
            if m.type(c) in (b'CMapGroup', b'CMapPrefab'): filt(c)
    filt(m.world)
    if not p['spawns_inside']:
        b = boxes[0]
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        z = _floor_z(FI.extract(m), cx, cy)
        m.new_entity('info_player_terrorist', (cx, cy, z + 1), {'targetname': 'region_spawn_t'})
        m.new_entity('info_player_counterterrorist', (cx + 48, cy, z + 1), {'targetname': 'region_spawn_ct'})
        res['spawns_added'] = 2
    m.prune()
    m.save(out)
    res['entities'] = [before, len(m.entities())]
    res['bytes'] = [os.path.getsize(src), os.path.getsize(out)]
    return res


def main(argv=None):
    ap = argparse.ArgumentParser(description='Cut one area of a map into a throwaway region map (the source is never changed)')
    ap.add_argument('vmap'); ap.add_argument('--box', action='append', required=True, help='x0,y0,x1,y1 (repeatable)')
    ap.add_argument('--out'); ap.add_argument('--margin', type=float, default=64.0)
    ap.add_argument('--dry-run', action='store_true'); ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    boxes = []
    for b in a.box:
        x0, y0, x1, y1 = [float(v) for v in b.split(',')]
        boxes.append([min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)])
    try:
        res = cut(a.vmap, boxes, a.out, a.margin, a.dry_run)
    except (OSError, ValueError) as ex:
        print('region: %s' % ex, file=sys.stderr); return 2
    if a.json: print(json.dumps(res, indent=1)); return 0
    print('%s -> %s%s: %d top-level nodes kept, %d dropped; spawns inside %d, added %d'
          % (res['source'], res['out'], ' (dry run, nothing written)' if a.dry_run else '', res['kept_top_level'],
             res['dropped_top_level'], res['spawns_inside'], res['spawns_added']))
    if 'bytes' in res: print('  %d -> %d entities, %d -> %d bytes' % (*res['entities'], *res['bytes']))
    for w in res['kept_whole']:
        print('  kept whole (crosses the region): %s node %s, %d faces, %s' % (w['class'], w['node'], w['faces'], w['box']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
