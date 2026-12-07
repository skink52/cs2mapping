"""Light probe volumes in tiles, each with its origin in air players can reach.

Why (7 Dec 2026, skink52: "weapon lighting is inconsistent across map - several areas weapons are dark despite baked shadows
indicating it should be a lit area"):
- r14: CS2 caps one env_combined_light_probe_volume at about 128 voxels an axis. Each arena map had one volume over the whole map
  at voxel_size 24; the compiled atlases were 116x132x24 (dust2), 132x124x32 (train), 132x72x20 (nuke) voxels, so the probes were
  really about 43 u, 33 u and 55 u apart. Valve's de_dust2 atlas is 192x176x120, packed from 43 volumes: the cap is per volume.
  Tiles of at most MAX_VOX voxels an axis keep the asked-for voxel size.
- r15: a tile whose origin is not in the map's air bakes wrong. "Ignore Unreachable Space" (flood_fill) fills from the origin:
  nuke tiles 1, 2, 5 and 6 had their origin in the void outside the map, and their baked sun visibility was the inverse of the
  map (playable air 0.97 shadowed, the void lit). Each tile's origin is now the reachable-air point (flood-filled from the spawns
  on a 24 u grid of the 1.6 hull) nearest its middle with 48 u of clearance; a tile with no reachable air is left out.
  Edge fade is 0: the tiles overlap by OVERLAP units instead.

usage: python -I tools/probes.py <in.vmap> <out.vmap> <map .bsp> <_gen/maps.json>
       replaces every env_combined_light_probe_volume named cs16_<key>_probes* with tiles over their combined box (other
       entities, meshes and Hammer edits untouched; never writes <in>). Needs a lighting build.
"""
import math, os, sys, json
import numpy as np

MAX_VOX = 120        # voxels an axis a tile (CS2 keeps about 128)
OVERLAP = 64.0       # units shared by neighbouring tiles
CLEAR = 48.0         # wanted distance from the origin to the nearest solid


def tiles(center, half, voxel, max_vox=MAX_VOX, overlap=OVERLAP):
    """(center, half) boxes covering center +- half, each at most max_vox * voxel long an axis"""
    span = max_vox * voxel
    axes = []
    for c, h in zip(center, half):
        L = 2 * h
        n = max(1, math.ceil((L - overlap) / (span - overlap)))
        t = (L + (n - 1) * overlap) / n
        lo = c - h
        axes.append([(lo + i * (t - overlap) + t / 2, t / 2) for i in range(n)])
    return [((x[0], y[0], z[0]), (x[1], y[1], z[1])) for x in axes[0] for y in axes[1] for z in axes[2]]


def reach_air(bsp, off, seeds, lo, hi, step=24.0):
    """centres (CS2 coordinates) of the grid cells of air connected to a seed, and each one's clearance in units"""
    from scipy import ndimage
    off = np.asarray(off, float); lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    shape = tuple(int(math.ceil((hi[k] - lo[k]) / step)) for k in range(3))
    ax = [lo[k] + (np.arange(shape[k]) + .5) * step for k in range(3)]
    air = np.zeros(shape, bool)
    X, Y = np.meshgrid(ax[0], ax[1], indexing='ij')
    for k, z in enumerate(ax[2]):
        P = np.stack([X, Y, np.full_like(X, z)], -1).reshape(-1, 3) - off
        air[:, :, k] = (bsp.point_contents(P, 0) == -1).reshape(X.shape)
    lab, _ = ndimage.label(air)
    keep = set()
    for s in np.asarray(seeds, float):
        i = np.floor((s - lo) / step).astype(int)
        if np.all(i >= 0) and np.all(i < shape) and lab[tuple(i)]: keep.add(lab[tuple(i)])
    reach = np.isin(lab, list(keep))
    clear = ndimage.distance_transform_edt(air) * step
    idx = np.argwhere(reach)
    return np.stack([ax[k][idx[:, k]] for k in range(3)], 1), clear[reach]


def place(boxes, R, clear):
    """(origin, mins, maxs) per tile with reachable air: origin = the reachable point nearest the tile's middle, with CLEAR
    clearance where the tile has any"""
    out = []
    for c, h in boxes:
        c = np.asarray(c); h = np.asarray(h)
        inside = np.all(np.abs(R - c) <= h - 12, 1)
        if not inside.any(): continue
        cand = inside & (clear >= CLEAR)
        if not cand.any(): cand = inside
        k = np.where(cand)[0][np.argmin(np.linalg.norm(R[cand] - c, axis=1))]
        o = R[k]
        out.append((o, c - h - o, c + h - o))
    return out


def main(src, dst, bspf, mapsjson):
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, '..', '..', '..', 'tools')); sys.path.insert(0, os.path.join(here, 'goldsrc'))
    import vmapedit, dmx
    from bsp import BSP
    if os.path.abspath(src) == os.path.abspath(dst): sys.exit('refusing to overwrite the input')
    md = json.load(open(mapsjson))['maps']
    if len(md) != 1: sys.exit('one map per vmap expected')
    md = md[0]; key = md['key']; off = np.array(md['offset'], float)
    seeds = [np.array(p[:3]) + (0, 0, 40) for t in ('T', 'CT') for p in md['spawns'][t]]
    m = vmapedit.Map(src); parents = m.parent_of()
    vols = [e for e in m.by_class('env_combined_light_probe_volume') if m.name(e).startswith('cs16_%s_probes' % key)]
    if not vols: sys.exit('no cs16_%s_probes* volume in %s' % (key, src))
    lo = np.full(3, np.inf); hi = np.full(3, -np.inf); props = None
    for e in vols:
        pe = m.props(e)
        pr = {k.decode(): (v.decode() if isinstance(v, bytes) else v) for k, t, v in pe['attrs'] if k != b'classname'}
        props = props or pr
        o = np.array(m.origin(e))
        lo = np.minimum(lo, o + [float(x) for x in pr['box_mins'].split()]); hi = np.maximum(hi, o + [float(x) for x in pr['box_maxs'].split()])
    group = m.g(vols[0], b'customVisGroup', b''); parent = parents.get(vols[0], m.world)
    vs = float(props.get('voxel_size', 24))
    R, clear = reach_air(BSP(bspf), off, seeds, lo, hi)
    placed = place(tiles((lo + hi) / 2, (hi - lo) / 2, vs), R, clear)
    for e in vols: m.remove_node(e)
    for k, (o, mn, mx) in enumerate(placed):
        p = dict(props, targetname='cs16_%s_probes_%d' % (key, k + 1), voxel_size='%.1f' % vs, edge_fade_dists='0 0 0',
                 box_mins='%g %g %g' % tuple(mn), box_maxs='%g %g %g' % tuple(mx))
        n = m.new_entity('env_combined_light_probe_volume', o, p, parent=parent)
        if group: dmx.set_(m.E[n], b'customVisGroup', vmapedit.T_STR, group)
        print('  cs16_%s_probes_%d  origin %s  box %s .. %s' % (key, k + 1, ' '.join('%g' % x for x in o),
              ' '.join('%g' % x for x in o + mn), ' '.join('%g' % x for x in o + mx)))
    print('%s: %d volumes -> %d tiles at %g u (reachable air cells %d)' % (os.path.basename(src), len(vols), len(placed), vs, len(R)))
    m.save(dst)


if __name__ == '__main__':
    main(*sys.argv[1:5])
