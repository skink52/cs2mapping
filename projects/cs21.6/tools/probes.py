"""Light probe volumes in tiles: CS2 caps one env_combined_light_probe_volume at about 128 voxels an axis.

Why (7 Dec 2026, skink52: "weapon lighting is inconsistent across map - several areas weapons are dark despite baked shadows
indicating it should be a lit area"): each arena map had one volume over the whole map with voxel_size 24, but the compiled probe
atlases were 116x132x24 (dust2), 132x124x32 (train) and 132x72x20 (nuke) voxels: the compiler had widened the voxels to about
43 u, 33 u and 55 u so the longest axis fit in 132 (128 + border). Valve's de_dust2 atlas is 192x176x120, packed from many volumes,
so the cap is per volume. A 43-55 u cell next to a wall or shadow edge averages in the dark side: guns go dark in lit spots.
Tiles of at most MAX_VOX voxels an axis keep the asked-for voxel size; neighbours overlap by OVERLAP units.

usage: python -I tools/probes.py <in.vmap> <out.vmap> [voxel]   replaces every env_combined_light_probe_volume named *_probes
       with tiles over the same box (other entities, meshes and Hammer edits untouched; never writes <in>). Needs a lighting build.
"""
import math, os, sys

MAX_VOX = 120        # voxels an axis a tile (CS2 keeps about 128)
OVERLAP = 64.0       # units shared by neighbouring tiles (more than the 32 u edge fade)


def tiles(center, half, voxel, max_vox=MAX_VOX, overlap=OVERLAP):
    """(center, half) boxes covering center +- half, each at most max_vox * voxel long an axis"""
    span = max_vox * voxel
    axes = []
    for c, h in zip(center, half):
        L = 2 * h
        n = max(1, math.ceil((L - overlap) / (span - overlap)))
        t = (L + (n - 1) * overlap) / n                         # tile length
        lo = c - h
        axes.append([(lo + i * (t - overlap) + t / 2, t / 2) for i in range(n)])
    return [((x[0], y[0], z[0]), (x[1], y[1], z[1])) for x in axes[0] for y in axes[1] for z in axes[2]]


def main(src, dst, voxel=None):
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, '..', '..', '..', 'tools'))
    import vmapedit, dmx
    if os.path.abspath(src) == os.path.abspath(dst): sys.exit('refusing to overwrite the input')
    m = vmapedit.Map(src)
    parents = m.parent_of()
    vols = [e for e in m.by_class('env_combined_light_probe_volume') if m.name(e).endswith('_probes')]
    if not vols: sys.exit('no *_probes volume in ' + src)
    for e in vols:
        pe = m.props(e)
        props = {k.decode(): (v.decode() if isinstance(v, bytes) else v) for k, t, v in pe['attrs'] if k != b'classname'}
        vs = float(voxel or props.get('voxel_size', 24))
        lo = [float(x) for x in props['box_mins'].split()]; hi = [float(x) for x in props['box_maxs'].split()]
        o = m.origin(e)
        c = [o[i] + (lo[i] + hi[i]) / 2 for i in range(3)]; h = [(hi[i] - lo[i]) / 2 for i in range(3)]
        group = m.g(e, b'customVisGroup', b'')
        parent = parents.get(e, m.world)
        ts = tiles(c, h, vs)
        for k, (tc, th) in enumerate(ts):
            p = dict(props, targetname='%s_%d' % (m.name(e), k + 1), voxel_size='%.1f' % vs,
                     box_mins='%g %g %g' % tuple(-x for x in th), box_maxs='%g %g %g' % tuple(th))
            n = m.new_entity('env_combined_light_probe_volume', tc, p, parent=parent)
            if group: dmx.set_(m.E[n], b'customVisGroup', vmapedit.T_STR, group)
            print('  %s_%d  center %s  size %s  voxels %s' % (m.name(e), k + 1, ' '.join('%g' % x for x in tc),
                  ' '.join('%g' % (2 * x) for x in th), 'x'.join('%d' % math.ceil(2 * x / vs) for x in th)))
        print('%s: %s -> %d tiles at %g u' % (os.path.basename(src), m.name(e), len(ts), vs))
        m.remove_node(e)
    m.save(dst)


if __name__ == '__main__':
    main(*sys.argv[1:4])
