"""Prints the trench kit's table for design/trench_kit/README.md: triangles, box, hulls, atlas, average colour (bakes the atlases if they are not in the cache). AI-generated (Claude) for skink52."""
import numpy as np
import p_trenchkit as K, p_trenchkit_new as N, tw_kit as T

if __name__ == '__main__':
    print('| Prop | What | LOD0 / 1 / 2 / 3 | Box (x, y, z) | Hulls | Atlas | Average colour |\n|---|---|---|---|---|---|---|')
    for a in list(K.MEMBERS) + list(N.MEMBERS):
        g = K.group(a); T.shared(a, g, K.ATLAS[a])
        for n, s in g: lo, hi = (v.round(1) + 0.0 for v in s['lods'][0].bounds()); print('| `%s` | %s | %s | %s | %d | `%s` | %d %d %d |' % (n, s['info'], ' / '.join('{:,}'.format(len(m.F)) for m in s['lods']), ', '.join('%g..%g' % (p, q) for p, q in zip(lo, hi)), len(s['hulls']), a, *(s['mean'] * 255).round()))
