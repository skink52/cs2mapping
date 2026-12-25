"""Builds the real geometry of our own procedural props in the cloud: LOD meshes, UVs and collision hulls from p_*.py, without baking
their textures (flat 8 x 8 pictures instead; the bake is most of build_all_props' time). They replace cloud_data.py's boxes, so the checks
see real huts, bunkers and sandbags. AI-generated (Claude) for skink52. Never run it against the PC's addon: it refuses one without
stand-ins.

usage: MV_CLOUD_DATA=<file> python cloud_props.py [--jobs N] [--addon ../out/addon] [--changed [--old-hulls]] [names...]     (names: default every prop not built yet)
--changed: the named props are new or were remodelled after the PC's export: their own hulls, not the export's; their new bounds go into
out/props.json (the workspace's copy), as build_all_props.py would do on the PC, their triangles per LOD into out/changed_props.json (cloud_data.table).
--old-hulls: with it, for props whose collision did not change on purpose: the export's hulls stay (a refit of the walk-in huts takes minutes each).
Hulls: the data file's own points when it has them ("points", from the PC), else fitted here (hull_fit: seconds, walk-in buildings minutes).
"""
import argparse, json, os, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)


def all_specs():
    """build_all_props' specs, and the scene sets of p_vignette.py, which has a builder of its own and is not in toolkit.json"""
    import build_all_props as BP, p_vignette
    c = BP.build_prop.CONF.get('props') or {}; return dict(BP.all_specs(c.get('modules', []), c.get('calls')), **p_vignette.specs())


def one(a):
    name, addon, changed = a; t0 = time.time()
    import contextlib, io
    log = io.StringIO()
    try:
        with contextlib.redirect_stdout(log):
            import numpy as np, bake, build_prop as B, build_all_props as BP, cloud_data as CD, hull_fit
            z = lambda *s: np.zeros((8, 8) + s, np.float32)
            bake.bake = lambda *a_, **k: dict(color=z(3) + 0.5, rough=z() + 0.8, metal=z(), normal=z(3), ao=z() + 1.0, uv=None, density=1.0, mask=z() > -1)
            B.bake.atlas_uv = lambda *a_, **k: None; B.stock_preview = lambda *a_, **k: None; B.stock.ensure = lambda *a_, **k: None       # (ensure copies Valve's tiling pictures)
            pts = ((CD.table() or {}).get('models', {}).get('models/mv/%s/%s.vmdl' % (name, name)) or {}).get('points')
            c = B.CONF.get('props') or {}; sp = one.specs = getattr(one, 'specs', None) or all_specs()
            s = sp[name]() if callable(sp[name]) else sp[name]
            if pts and not changed: s = dict(s, hulls=[np.array(p, float).reshape(-1, 3) for p in pts])
            i = B.build(name, s, preview=False)
            if name.startswith('vg_'):                                              # p_vignette.build's own LODs
                import lod_decimate as LD, p_vignette
                LD.process(addon, addon, 'mv/' + name, set(), screen='hard'); p_vignette.tidy_lods(os.path.join(addon, 'models', 'mv', name), name)
        return name, i, time.time() - t0, None
    except Exception as e: return name, None, time.time() - t0, '%s: %s' % (type(e).__name__, e)


def chain(addon, n):
    """[[switch threshold, triangles], ...] as the written .vmdl has them"""
    import re
    d = os.path.join(addon, 'models', 'mv', n); t = open(os.path.join(d, n + '.vmdl'), encoding='utf-8').read()
    G = re.findall(r'mesh_name = "([^"]+)"[^\]]*\]\s*switch_threshold = ([\d.]+)', t)
    return sorted([float(th), sum(1 for l in open(os.path.join(d, m + '.smd'), encoding='utf-8') if len(l.split()) > 8) // 3] for m, th in G)


def texture_copies(addon):
    """stand-ins for the tinted copies of the game's own pictures that make_map asks for (stock.CUSTOM; the briefing rooms): no game files here"""
    import cloud_data as CD, mv_lobby_art, stock
    n = 0
    for k in stock.CUSTOM:
        p = os.path.join(addon, 'materials', 'models', stock.PREFIX, 'stock', k + '.vmat')
        if os.path.exists(p): continue
        os.makedirs(os.path.dirname(p), exist_ok=True); n += 1
        with open(p, 'w', encoding='utf-8') as f: f.write('%s\nLayer0\n{\n\tshader "csgo_complex.vfx"\n\tTextureColor "materials/cloud/1024x1024.png"\n}\n' % CD.MARK)
    print('cloud_props: %d stand-in texture copies' % n)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('names', nargs='*'); ap.add_argument('--changed', action='store_true'); ap.add_argument('--old-hulls', action='store_true'); ap.add_argument('--jobs', type=int, default=os.cpu_count())
    ap.add_argument('--addon', default=os.path.join(HERE, '..', 'out', 'addon')); a = ap.parse_args(); addon = os.path.abspath(a.addon)
    if not os.environ.get('MV_CLOUD_DATA'): sys.exit('cloud_props: MV_CLOUD_DATA is not set (this is for the cloud only)')
    os.environ['MV_OUT'] = addon
    import cloud_data as CD, multiprocessing as mp, build_all_props as BP
    sp = all_specs()
    def stand_in(n):
        p = os.path.join(addon, 'models', 'mv', n, n + '.vmdl')
        return os.path.exists(p) and open(p, errors='replace').readline().startswith(CD.MARK)
    if not any(map(stand_in, sp)) and not a.names: print('cloud_props: nothing to do'); return 0
    todo = a.names or sorted(n for n in sp if stand_in(n)); bad = 0; t0 = time.time()
    P = json.load(open(os.path.join(HERE, '..', 'out', 'props.json')))
    with mp.get_context('spawn').Pool(a.jobs) as pool:
        for n, i, t, err in pool.imap_unordered(one, [(n, addon, a.changed and not a.old_hulls) for n in todo]):
            o = P.get(n); d = '' if not (i and o) else 'bounds as on the PC' if i['mins'] == o['mins'] and i['maxs'] == o['maxs'] and i['tris'] == o['tris'] else 'here %s %s tris %s, props.json %s %s tris %s' % (
                i['mins'], i['maxs'], i['tris'], o['mins'], o['maxs'], o['tris'])
            if a.changed and i: P[n] = i
            bad += err is not None; print('%-24s %5.1f s  %s' % (n, t, err or d)); sys.stdout.flush()
    if a.changed:
        q = os.path.join(HERE, '..', 'out', 'changed_props.json'); C = json.load(open(q)) if os.path.exists(q) else {}
        for n in todo:
            if n in P: C['models/mv/%s/%s.vmdl' % (n, n)] = dict((CD.table()['models'].get('models/mv/%s/%s.vmdl' % (n, n)) or {}) if a.old_hulls else {}, lo=P[n]['mins'], hi=P[n]['maxs'], lods=chain(addon, n), arch='')
        json.dump(C, open(q, 'w'), indent=1); json.dump(P, open(os.path.join(HERE, '..', 'out', 'props.json'), 'w'), indent=1)
    texture_copies(addon)
    print('cloud_props: %d props, %d failed, %.0f s' % (len(todo), bad, time.time() - t0)); return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
