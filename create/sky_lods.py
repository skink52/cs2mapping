"""Take the LODs nobody can see out of a 3D skybox's props, so the skybox .vpk gets smaller.

The skybox compiler bakes every LOD of every prop_static into the map as geometry of its own. A tree 1,500 units outside the play area
never shows LOD0, but the download carries it. This gives each such prop a copy of its model whose LOD list starts at the first LOD that can
show from the nearest place a player reaches. Nothing changes on screen: the engine would have drawn that LOD anyway.

usage: python create/sky_lods.py <content addon> <skybox .vmap> --box 7000 5800                  what it would do (writes nothing)
       python create/sky_lods.py <content addon> <skybox .vmap> --box 7000 5800 --apply [--vmdls out.txt]
options: --box X Y       half extents (world units) of where players can be, pilots included; distance is measured from this box
         --unit 19.2     world units per switch_threshold unit: 14.4 at 1080p, 19.2 at 1440p, 28.8 at 4K. Larger = more careful
         --lean          keep two LODs only: the first that can show and one far one (from 4 x its distance on). Far props then draw a few more
                         triangles than with the whole list; the file gets about as much smaller again
         --only a,b / --skip a,b      model names (without folder and .vmdl)
         --as model=chain.vmdl        read the LOD list of this model from another .vmdl (its mesh files must be in the addon):
                                      for a stock tree with one LOD, made with foliage_lod.py
         --vmdls <file>  the new models' paths, for resourcecompiler -filelist: compile them BEFORE the skybox map
Writes models/.../<name>_sky<N>.vmdl (N = the LOD it starts at) and the skybox .vmap in place: back it up first and close Hammer. Then compile the
skybox map (`build_maps.ps1 final "<addon> <skybox map>"`); the main map stays. Scale is taken as sky_camera scale 16. Run it again after the
skybox is generated anew; props that already have a _sky model are left alone. A zoomed scope can show the difference between two LODs.

Level: see the CHANGELOG. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, collections, math, os, re, sys
_H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(_H, '..', 'tools'))
import vmapedit as V
SCALE = 16.0


def blocks(t, cls):
    """[(start, end)] of every { ... } object of this _class, with its trailing comma and line end"""
    out = []
    for m in re.finditer(r'\{\s*_class = "%s"' % cls, t):
        i, d = m.start(), 0
        while True:
            c = t[i]
            if c == '"': i = t.index('"', i + 1)
            d += (c == '{') - (c == '}'); i += 1
            if d == 0: break
        s = t.rfind('\n', 0, m.start()) + 1
        while i < len(t) and t[i] in ',\r': i += 1
        out.append((s, i + 1 if t[i:i + 1] == '\n' else i))
    return out


def chain(t):
    """[(threshold, [mesh names])] of a .vmdl's LODGroupList; [] without one"""
    r = []
    for a, b in blocks(t, 'LODGroup'):
        x = t[a:b]; r.append((float(re.search(r'switch_threshold = ([-\d.]+)', x).group(1)), re.findall(r'mesh_name = "([^"]+)"', x)))
    return r


def kept(c, n, lean):
    """which LODs of chain c stay when n is the first that can show: all from n on, or with lean n and one far one (from 4 x its distance)"""
    if not lean: return list(range(n, len(c)))
    return [n] + [i for i in range(n + 1, len(c)) if c[i][0] >= 4 * max(c[n][0], 32.)][:1]


def strip(t, n, lean=False):
    """the .vmdl text with only the kept LODs and their meshes; the first one shows from 0"""
    c = chain(t); k = kept(c, n, lean); keep = {m for i in k for m in c[i][1]}; cut = [b for i, b in enumerate(blocks(t, 'LODGroup')) if i not in k]
    for a, b in blocks(t, 'RenderMeshFile'):
        if re.search(r'\bname = "([^"]+)"', t[a:b]).group(1) not in keep: cut.append((a, b))
    for a, b in sorted(cut, reverse=True): t = t[:a] + t[b:]
    a, b = blocks(t, 'LODGroup')[0]
    return t[:a] + re.sub(r'switch_threshold = [-\d.]+', 'switch_threshold = 0.0', t[a:b]) + t[b:]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('addon'); ap.add_argument('vmap')
    ap.add_argument('--box', nargs=2, type=float, required=True); ap.add_argument('--unit', type=float, default=19.2)
    ap.add_argument('--lean', action='store_true'); ap.add_argument('--only'); ap.add_argument('--skip', default=''); ap.add_argument('--as', dest='as_', action='append', default=[])
    ap.add_argument('--apply', action='store_true'); ap.add_argument('--vmdls'); a = ap.parse_args(argv)
    m = V.Map(a.vmap); cam = m.by_class('sky_camera'); o = m.origin(cam[0]) if cam else [0, 0, 0]
    swap = dict(x.split('=', 1) for x in a.as_); txt, ch, new, R = {}, {}, {}, collections.Counter()
    only = set(a.only.split(',')) if a.only else None; skip = set(a.skip.split(','))
    for e in m.by_class('prop_static'):
        mod = m.P(e, 'model', ''); name = mod.rsplit('/', 1)[-1][:-5]
        if re.search(r'_sky\d+$', name) or name in skip or (only and name not in only): continue
        if mod not in ch:
            p = swap.get(mod, os.path.join(a.addon, mod)); txt[mod] = open(p, encoding='utf8').read() if os.path.isfile(p) else ''; ch[mod] = chain(txt[mod])
        if len(ch[mod]) < 2: continue
        p = [(x - y) * SCALE for x, y in zip(m.origin(e), o)]; s = max(m.g(e, b'scales') or [1]) * SCALE
        d = math.hypot(max(abs(p[0]) - a.box[0], 0), max(abs(p[1]) - a.box[1], 0))
        n = max(i for i, (t, _) in enumerate(ch[mod]) if i == 0 or t * a.unit * s <= d); k = kept(ch[mod], n, a.lean); R[(name, n, len(k), len(ch[mod]))] += 1
        if len(k) == len(ch[mod]): continue
        q = '%s_sky%d.vmdl' % (mod[:-5], n); new[q] = (mod, n); m.setp(e, 'model', q)
    for (nm, n, k, c), v in sorted(R.items()): print('  %-34s %3d props: start at LOD%d, %d of %d LODs stay' % (nm, v, n, k, c))
    if a.apply and new:
        for q, (mod, n) in new.items():
            with open(os.path.join(a.addon, q), 'w', encoding='utf8', newline='\n') as f: f.write(strip(txt[mod], n, a.lean))
        used = {m.P(e, 'model', '') for e in m.entities()}
        for pre in m.doc.prefix:
            for x in pre:
                if x[0] == b'map_asset_references':
                    gone = {mod.encode() for mod, _ in new.values() if mod not in used}
                    x[2] = [r for r in x[2] if r not in gone] + sorted(q.encode() for q in new if q.encode() not in x[2])
        m.save(a.vmap); print('%d new models, %s written' % (len(new), a.vmap))
    if a.vmdls:
        with open(a.vmdls, 'w', newline='\n') as f: f.write(''.join(os.path.abspath(os.path.join(a.addon, q)) + '\n' for q in sorted(new)))
    return 0


if __name__ == '__main__': sys.exit(main())
