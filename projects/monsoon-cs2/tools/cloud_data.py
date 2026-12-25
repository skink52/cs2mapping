"""The numbers the generator and its checks take from files that stay on the PC, and stand-in files made from them, for runs in the cloud.
AI-generated (Claude) for skink52. What is missing and why: design/mapgen_cloud/NEEDS.md.

usage: python cloud_data.py standin <data.json>         made-up numbers from this repo's own tables (mv_stock, mv_models, props.json):
                                                        proves the pipeline runs, says nothing about the real map
       python cloud_data.py write <data.json> <out>     writes the stand-in files under <out> (= the project's out/, with addon/ in it)

<data.json> comes from tools/export_cloud_data.py on the PC. The stand-ins sit where the tools look for the real files, so the tools need
no cloud code: a model is a .vmdl naming a box (its bounds) for the render mesh and a box per hull; a material is a .vmat naming a flat
picture of the right size. Nothing here is game content. `write` never replaces a file that is there, and refuses an addon that has real
models in it, so it cannot touch the PC's addon.

MV_CLOUD_DATA=<data.json> (set by cloud_setup.sh; never set on the PC) lets check_world take triangle counts per LOD from the table, since
a box has 12. Without it lods() is None for every model and the checks read the files as always.
"""
import base64, json, os, pickle, sys, zlib
HERE = os.path.dirname(os.path.abspath(__file__))
MARK = '// cloud stand-in'
_T = None


def table():
    """the data file named by MV_CLOUD_DATA, or None"""
    global _T
    if _T is None:
        p = os.environ.get('MV_CLOUD_DATA')
        _T = json.load(open(p, encoding='utf-8')) if p else {}
        q = os.path.join(HERE, '..', 'out', 'changed_props.json')      # props remodelled since the export (cloud_props.py --changed): their own numbers
        if p and os.path.exists(q): _T['models'].update(json.load(open(q, encoding='utf-8')))
    return _T or None


def lods(model):
    """[(switch threshold, triangles), ...] of a model from the data file, or None (no data file, model not in it)"""
    t = table()
    r = None if t is None else t['models'].get(model) or t['stock'].get(model)
    return [(float(a), int(b)) for a, b in r['lods']] if r and r.get('lods') else None


class Catalog:
    """stands in for tools/fgdcat's catalog of the game's .fgd files in create/primitives.py: the key defaults of the few classes
    create/fxkit.py makes, from the data file ("fgd"); any other class is unknown, so an entity gets only the keys its caller gives"""
    def __init__(self): self.t = (table() or {}).get('fgd') or {}
    def is_entity(self, cls): return cls in self.t
    def defaults(self, cls): return dict(self.t[cls])
    def keys(self, cls): return self.t[cls]
    def helper_keys(self, cls): return set()
    def io(self, cls): return {}, {}
    def similar(self, cls): return []


# ---------------------------------------------------------------- writing the stand-ins
def box_smd(boxes, mat):
    """an SMD of closed boxes (Hammer space x0 y0 z0 x1 y1 z1), in the axes our SMDs have: (x, y, z) = Hammer (y, -x, z)"""
    out = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for x0, y0, z0, x1, y1, z1 in boxes:
        c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
        for q, n in (((0, 3, 2, 1), (0, 0, -1)), ((4, 5, 6, 7), (0, 0, 1)), ((0, 1, 5, 4), (0, -1, 0)), ((1, 2, 6, 5), (1, 0, 0)),
                     ((2, 3, 7, 6), (0, 1, 0)), ((3, 0, 4, 7), (-1, 0, 0))):
            for t in ((q[0], q[1], q[2]), (q[0], q[2], q[3])):
                out.append(mat)
                for k in t: out.append('0 %.4f %.4f %.4f %g %g %g 0 0' % (c[k][1], -c[k][0], c[k][2], n[1], -n[0], n[2]))
    return '\n'.join(out + ['end', ''])


def hull_smd(pts):
    """the convex hull of points [x, y, z, x, y, z, ...] as an SMD (the readers only take its corners)"""
    import numpy as np
    from scipy.spatial import ConvexHull
    P = np.array(pts, float).reshape(-1, 3)
    try: T = P[ConvexHull(P).simplices]
    except Exception: T = P[[(0, k, k + 1) for k in range(1, len(P) - 1)]]                 # flat
    out = box_smd([], '').split('\n')[:-2]
    for t in T.tolist(): out += ['cloud_box'] + ['0 %.4f %.4f %.4f 0 0 1 0 0' % (y, -x, z) for x, y, z in t]
    return '\n'.join(out + ['end', ''])


def vmdl(rel, lod, hulls, arch):
    """the lines of a .vmdl the tools read: one render mesh, its LOD groups (all naming that mesh), the hull files, the archetype"""
    n = os.path.basename(rel)[:-5]; d = os.path.dirname(rel)
    t = [MARK, '{', '\trootNode =', '\t{', '\t\tchildren =', '\t\t[', '\t\t\t{', '\t\t\t\t_class = "RenderMeshList"',
         '\t\t\t\t_class = "RenderMeshFile"', '\t\t\t\tname = "%s"' % n, '\t\t\t\tfilename = "%s/%s.smd"' % (d, n), '\t\t\t},']
    for th, _ in lod:
        t += ['\t\t\t{', '\t\t\t\t_class = "LODGroup"', '\t\t\t\tmesh_references =', '\t\t\t\t[', '\t\t\t\t\t{ mesh_name = "%s" },' % n, '\t\t\t\t]',
              '\t\t\t\tswitch_threshold = %g' % th, '\t\t\t},']
    for k in range(len(hulls)):
        t += ['\t\t\t{', '\t\t\t\t_class = "PhysicsHullFile"', '\t\t\t\tname = "%s_hull%d"' % (n, k), '\t\t\t\tsurface_prop = "default"',
              '\t\t\t\tfilename = "%s/%s_hull%d.smd"' % (d, n, k), '\t\t\t\timport_mode = "SingleHull"', '\t\t\t},']
    return '\n'.join(t + ['\t\t]', '\t\tmodel_archetype = "%s"' % arch, '\t}', '}', ''])


def write(data, out):
    addon = os.path.join(out, 'addon'); n = dict(models=0, stock=0, materials=0, kept=0)
    for r, _, ff in os.walk(os.path.join(addon, 'models')):
        for f in ff:
            if f.endswith('.vmdl') and '/mv/ext/' in (os.path.join(r, f)).replace(os.sep, '/') and not open(os.path.join(r, f), errors='replace').readline().startswith(MARK):
                raise SystemExit('cloud_data: %s holds converted models; stand-ins are for the cloud only' % addon)

    def put(rel, text, base=addon, binary=False):
        p = os.path.join(base, rel.replace('/', os.sep))
        if os.path.exists(p): n['kept'] += 1; return False
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f: f.write(text if binary else text.encode())
        return True
    for m, r in sorted(data['models'].items()):
        b = tuple(r['lo']) + tuple(r['hi']); hulls = r.get('hulls') or []
        if not put(m, vmdl(m, r.get('lods') or [(0, 12)], hulls, r.get('arch', 'static_prop_model'))): continue
        put(m[:-5] + '.smd', box_smd([b], 'cloud_box'))
        pts = r.get('points') or []                                                # our own props: the hulls' real corners
        for k, h in enumerate(hulls): put('%s_hull%d.smd' % (m[:-5], k), hull_smd(pts[k]) if k < len(pts) else box_smd([h], 'cloud_box'))
        if m.endswith('/rs_elephant_grass.vmdl'):                                  # mv_models.ensure_tall_grass makes taller copies of its LODs
            for k in (2, 3, 4): put('%s_lod%dd.smd' % (m[:-5], k), box_smd([b], 'cloud_box'))
        n['models'] += 1
    for m, r in sorted(data['stock'].items()):                                    # what sky_meshes.mjs / lod_stock.mjs write on the PC
        x0, y0, z0 = r['lo']; x1, y1, z1 = r['hi']
        P = [x0, y0, z0, x1, y0, z0, x1, y1, z0, x0, y1, z0, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1]
        I = [0, 3, 2, 0, 2, 1, 4, 5, 6, 4, 6, 7, 0, 1, 5, 0, 5, 4, 1, 2, 6, 1, 6, 5, 2, 3, 7, 2, 7, 6, 3, 0, 4, 3, 4, 7]
        k = 'sky_cache/' + m.replace('/', '__')
        put(k + '.json', json.dumps(dict(model=m, standin=1, draws=[dict(material='cloud_box', P=P, UV=[0] * 16, I=I)], lods=len(r.get('lods') or [0]))), out)
        ld = r.get('lods') or [(0, 12)]
        n['stock'] += put(k + '.lods.json', json.dumps(dict(model=m, switch=[a for a, _ in ld], tris=[b for _, b in ld], meshes=1)), out)
    pics = set()
    for m, (w, h, two, ours) in sorted(data['materials'].items()):
        pics.add((w, h))
        n['materials'] += put(m, '%s\nLayer0\n{\n\tshader "csgo_complex.vfx"\n%s\tTextureColor "materials/cloud/%dx%d.png"\n}\n' % (
            MARK, '\tF_RENDER_BACKFACES 1\n' if two else '', w, h))
    if pics:
        import io
        from PIL import Image
        for w, h in pics:
            b = io.BytesIO(); Image.new('L', (w, h), 128).save(b, 'png'); put('materials/cloud/%dx%d.png' % (w, h), b.getvalue(), binary=True)
    put('vpk_index/cs2_index.pkl', pickle.dumps(set(data['paths'])), out, True)
    put('scratch_ov5/stock/ancient/inv_all.json', json.dumps({k: dict(skins=v) for k, v in data['skins'].items()}), out)
    for k in ('stock_lods', 'banyan_lods', 'gmod_models', 'cache_models'):
        if data.get(k): put(k + '.json', json.dumps(data[k]), out)
    for k, v in (data.get('pictures') or {}).items():                              # tools/data: ours (make_detail.py), git-ignored as pictures
        p = os.path.join(HERE, 'data', k + '.png')
        if os.path.exists(p): n['kept'] += 1; continue
        from PIL import Image
        Image.fromarray(unpack(v)).save(p); n['pictures'] = n.get('pictures', 0) + 1
    if data.get('sky') and os.path.exists(os.path.join(out, 'template.vmap')) and not os.path.exists(os.path.join(out, 'sky_template.vmap')):
        sky_template(data['sky'], os.path.join(out, 'template.vmap'), os.path.join(out, 'sky_template.vmap')); n['sky'] = len(data['sky'])
    print('cloud_data: ' + ', '.join('%s %d' % kv for kv in n.items()) + ('  (MADE-UP numbers)' if data.get('standin') else ''))
    return n


def sky_template(ents, src, dst):
    """make_sky's template map (on the PC: our trench map's skybox): Hammer's empty template as a skybox map holding the given entities
    [class, origin, angles, {key: value}]"""
    import dmx, vmaplib
    d = dmx.DMX.load(src); vmaplib.init(d, os.path.dirname(dst)); w = d.root.get('world'); w.attr('mapUsageType')[2] = 'skybox'
    w.attr('children')[2] = [c for c in w.get('children') if c.type not in ('CMapEntity', 'CMapMesh')]
    for cls, o, a, kv in ents: w.attr('children')[2].append(vmaplib.ent(cls, o, a, **kv))
    d.elements = [d.root]; d.save(dst)


PICTURES = ('detail', 'splat_rock', 'splat_mud', 'splat_grass', 'splat_cavity', 'density_trees', 'density_undergrowth')     # tools/data/*.png


def pack(a):
    """an 8 or 16-bit grey picture as text: row differences, high bytes then low bytes, deflated, base85"""
    import numpy as np
    a = np.asarray(a); t = np.uint8 if a.dtype == np.uint8 else np.uint16; q = np.diff(a.astype(t), axis=1, prepend=t(0)).astype(t)
    raw = q.tobytes() if t is np.uint8 else (q >> 8).astype(np.uint8).tobytes() + (q & 255).astype(np.uint8).tobytes()
    return dict(shape=list(a.shape), bits=8 if t is np.uint8 else 16, z=base64.b85encode(zlib.compress(raw, 9)).decode())


def unpack(v):
    import numpy as np
    q = np.frombuffer(zlib.decompress(base64.b85decode(v['z'])), np.uint8)
    if v['bits'] == 16: h, l = q.reshape(2, -1).astype(np.uint16); q = (h << 8) | l
    return np.ascontiguousarray(np.cumsum(q.reshape(v['shape']), 1, dtype=q.dtype))


def pictures_of(folder):
    """{name: packed} of the PICTURES in a folder; all seven or none (the terrain paint reads them together)"""
    import numpy as np
    from PIL import Image
    fs = {k: os.path.join(folder, k + '.png') for k in PICTURES}
    miss = [k for k, f in fs.items() if not os.path.exists(f)]
    if miss: print('cloud_data: no terrain relief in %s (missing %s)' % (folder, ', '.join(miss))); return {}
    out = {}
    for k, f in fs.items():
        a = np.asarray(Image.open(f)); a = a.astype(np.uint8 if a.dtype == np.uint8 else np.uint16); out[k] = pack(a)
        if not np.array_equal(unpack(out[k]), a): raise SystemExit('cloud_data: %s does not survive packing' % f)
    return out


# ---------------------------------------------------------------- mv_waterfall's inputs from the game: noise in their place
def noise_rgba(h, w, seed=0):
    """(h, w, 4) floats 0..255: smooth noise that tiles both ways, streaked down"""
    import numpy as np
    rng = np.random.RandomState(900 + seed); a = rng.normal(size=(h, w, 4))
    f = np.exp(-(np.fft.fftfreq(h)[:, None] * 60) ** 2 - (np.fft.fftfreq(w)[None, :] * 10) ** 2)[..., None]
    a = np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * f, axes=(0, 1)).real
    return np.clip(127.5 + 50.0 * a / a.std((0, 1)), 0, 255)


def pictures(vpath, cache):
    import numpy as np
    from PIL import Image
    os.makedirs(cache, exist_ok=True); foam = 'foam' in vpath
    p = os.path.join(cache, 'cloud_Foam.png' if foam else 'cloud_back_color_Color.png'); a = noise_rgba(*((512, 512) if foam else (1024, 256)))
    Image.fromarray((a if foam else a[..., :3]).astype(np.uint8)).save(p)
    return [p]


def water_vmat(params):
    return ('%s\nLayer0\n{\n\tshader "csgo_water_fancy.vfx"\n\tg_flWaterFogStrength "0.5"\n\tg_vWaterFogColor "[0.2 0.2 0.2 0.0]"\n\tg_vWaterDecayColor "[0.2 0.2 0.2 0.0]"\n'
            '\tg_flWaterInitialDirection "0.0"\n%s\tAttributes\n\t{\n\t\tmapbuilder.nonsolid "1"\n\t\tmapbuilder.water "1"\n\t\tPhysicsSurfaceProperties "water"\n\t}\n}\n'
            % (MARK, ''.join('\t%s "0.0"\n' % k for k in params)))


# ---------------------------------------------------------------- made-up numbers
def names():
    """the names the generator can ask for, read from the tools' own tables: (own vmdls, stock models, materials)"""
    sys.path.insert(0, HERE)
    import lod_banyan as LB, mv_ground as MG, mv_khmer as KH, mv_models as M, mv_perimeter as PM, mv_stock as S, mv_waterfall as WF
    pj = os.path.join(HERE, '..', 'out', 'props.json')
    tab, built = S.bounds_table(pj)
    own = {S.mv(n): (v['mins'], v['maxs']) for n, v in built.items()}
    own.update({m: b for m, b in tab.items() if m.startswith(('models/mv/', 'models/vehicles/'))})
    copies = {LB.our_model(m): m for m in LB.stock_models()}; copies.update({LB.stock_lod_model(m): m for m in LB.STOCK_HEAVY})
    copies.update(__import__('mv_foliage_lod').canon())      # round 8
    for c, m in copies.items():
        if m in tab: own[c] = tab[m]
    stock = {m: b for m, b in tab.items() if not m.startswith(('models/mv/', 'models/vehicles/'))}
    mats = set(MG.GROUND.values()) | set(MG.SINGLE.values()) | {PM.PSP_VMAT} | {WF.RIVER_FLOW_MAT, WF.RIVER_STILL_MAT}
    return own, stock, sorted(mats), built, S.TRUNK


def standin():
    import subprocess, tempfile
    own, stock, mats, built, _ = names()
    L3 = lambda b: [round(float(v), 1) for v in b]
    d = dict(format=1, standin=1, models={}, stock={}, materials={m: [1024, 1024, 0, 1] for m in mats}, skins={}, paths=[], banyan_lods={})
    import lod_banyan as LB
    for m, (lo, hi) in own.items():
        n = m.split('/')[-1][:-5]; t = (built.get(n) or {}).get('tris') or [2000, 600]
        d['models'][m] = dict(lo=L3(lo), hi=L3(hi), lods=[[40.0 * k, int(v)] for k, v in enumerate(t)], arch='' if (built.get(n) or {}).get('dynamic') or n.endswith('_dyn') else 'static_prop_model',
                              hulls=[] if any(k in m for k in ('/ext/rs_', 'grass', 'banyan', 'rice', 'reeds', 'taro')) else [L3(lo) + L3(hi)])
    for m, (lo, hi) in stock.items():
        d['stock'][m] = dict(lo=L3(lo), hi=L3(hi), lods=[[0, 1500], [40, 700], [100, 250]])
    import re                                                                     # dynamic models: the last real map's entities; stock names: the tools' own text
    for e in json.load(open(os.path.join(HERE, '..', 'out', 'entities.json'))):
        if e['cls'] == 'prop_dynamic' and e.get('model') in d['models']: d['models'][e['model']]['arch'] = ''
    w = set(stock)
    for f in os.listdir(HERE):
        if f.endswith('.py'): w.update(re.findall(r'(?:models|materials|particles|sounds)/[\w/.\-]+\.(?:vmdl|vmat|vpcf|vsnd|vtex)', open(os.path.join(HERE, f), encoding='utf-8', errors='replace').read()))
    d['paths'] = sorted(x + '_c' for x in w if not x.startswith(('models/mv/', 'materials/mv/', 'models/vehicles/')))
    d['stock_lods'] = {m.split('/')[-1][:-5]: dict(lods=[dict(tris=500, audit=dict(fail=False))]) for m in LB.STOCK_HEAVY}
    d['sky'] = [['sky_camera', [0, 0, 0], [0, 0, 0], dict(scale='16')], ['light_environment', [0, 0, 512], [28, 205, 0], dict(targetname='sun')],
                ['env_sky', [64, 0, 512], [0, 0, 0], dict(targetname='sky')]]
    with tempfile.TemporaryDirectory() as t:                                      # today's layout eroded again: like the PC's relief, not the same
        subprocess.run([sys.executable, os.path.join(HERE, 'make_detail.py'), t], check=True, stdout=subprocess.DEVNULL); d['pictures'] = pictures_of(t)
    return d


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) == 2 and a[0] == 'standin':
        with open(a[1], 'w', encoding='utf-8', newline='\n') as f: json.dump(standin(), f, separators=(',', ':'))
        print('%s: %d bytes (made-up numbers)' % (a[1], os.path.getsize(a[1])))
    elif len(a) == 3 and a[0] == 'write': write(json.load(open(a[1], encoding='utf-8')), os.path.abspath(a[2]))
    else: print(__doc__); sys.exit(2)
