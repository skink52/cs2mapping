"""Run ON THE PC: collects the numbers the map generator and its checks need in the cloud into one text file. Read-only: it writes that
file and nothing else. AI-generated (Claude) for skink52. The list behind it: design/mapgen_cloud/NEEDS.md; the reader: cloud_data.py.

usage (from tools/, with the addon built and one generated map there):
  python export_cloud_data.py [out.json] [--vmap ../out/addon/maps/mg_monsoon.vmap] [--addon ../out/addon]
  default out: ../../../design/mapgen_cloud/cloud_data.json (commit it on the cloud branch; run it again after a model or LOD changes)

What goes in, and nothing else:
  models     every .vmdl in the addon: bounds, triangles and switch threshold per LOD, archetype; per collision hull its bounding box, and
             the hull's own corner points only for the props our code builds (build_all_props specs)
  stock      every stock model our tables or the map name: bounds, triangles and threshold per LOD (from out/sky_cache)
  materials  every material the map uses: colour texture width x height, two-sided or not, ours or not
  fgd        the default value of each key of the few entity classes create/fxkit.py makes (from the game's .fgd files)
  sky        the entities make_sky.py keeps from its template map (class, place, keys: our own skybox's sun, sky and camera)
  skins      skin names per stone kit piece;  paths: names of stock files the tools name and pak01 has
  pictures   tools/data's terrain relief and paint masks (ours, make_detail.py), row differences as text
No mesh, texture, sound, map or Valve text. The end of the run prints what it could not find; exit 1 when a needed group is empty.
"""
import argparse, json, os, pickle, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
REPO = os.path.normpath(os.path.join(HERE, '..', '..', '..')); sys.path.append(os.path.join(REPO, 'create'))
os.environ.pop('MV_CLOUD_DATA', None)                                      # never export stand-ins
os.environ.setdefault('TEXSIZE_CACHE', os.path.join(tempfile.gettempdir(), 'cloud_export_texsize.json'))      # texsize's own cache stays as it is
import numpy as np
import cloud_data as CD

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
R1 = lambda v: [round(float(c), 1) + 0.0 for c in v]


def from_map(path):
    """(models, materials, every other file name) a .vmap mentions"""
    import vmap_digest
    models, mats, other = set(), set(), set()
    for t, _, _, at in vmap_digest.elements(path):
        for k, ty, v in at:
            if ty == 5 and v[:7] in (b'models/', b'particl', b'materia', b'sounds/'):
                (models if v.endswith(b'.vmdl') else other).add(v.decode())
            elif ty == 37 and k == b'materials': mats.update(x.decode() for x in v)
    return models, mats, other


def ours():
    """the names of the props our code builds (toolkit.json "props")"""
    import build_all_props as BP
    c = BP.build_prop.CONF.get('props') or {}
    return set(BP.all_specs(c.get('modules', []), c.get('calls')))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', nargs='?', default=os.path.join(HERE, '..', '..', '..', 'design', 'mapgen_cloud', 'cloud_data.json'))
    ap.add_argument('--addon', default=os.path.join(OUT, 'addon')); ap.add_argument('--vmap')
    a = ap.parse_args(); addon = os.path.abspath(a.addon); vmap = a.vmap or os.path.join(addon, 'maps', 'mg_monsoon.vmap')
    if not os.path.isdir(os.path.join(addon, 'models', 'mv')): sys.exit('no models under %s: run this on the PC, with the addon built' % addon)
    if open(next(os.path.join(r, f) for r, _, ff in os.walk(os.path.join(addon, 'models', 'mv')) for f in ff if f.endswith('.vmdl')), errors='replace').readline().startswith(CD.MARK):
        sys.exit('%s holds cloud stand-ins, not the real models' % addon)
    import check_world as CW, hull_fit as HF, mv_open_edges as OE, texsize
    warn = []; d = dict(format=1, models={}, stock={}, materials={}, skins={}, paths=[])
    t_own, t_stock, t_mats, _, _ = CD.names()
    m_map, mats, other = from_map(vmap) if os.path.isfile(vmap) else (set(), set(), set())
    if not m_map: warn.append('no generated map at %s: materials and stock models come from the tables alone' % vmap)
    try: built = ours()
    except Exception as e: built = set(); warn.append('build_all_props specs not readable (%s): every hull goes out as a box' % e)
    # ---- the addon's models
    for r, dd, ff in os.walk(os.path.join(addon, 'models')):
        dd.sort()
        for f in sorted(ff):
            if not f.endswith('.vmdl'): continue
            p = os.path.join(r, f); m = os.path.relpath(p, addon).replace(os.sep, '/')
            if not m.startswith(('models/mv/', 'models/vehicles/apache')): continue
            try:
                mm = OE.model_mesh(m) if '/foliage_banyan/' not in m and '/stock_lod/' not in m else None
                P = mm[0].reshape(-1, 3) if mm is not None and len(mm[0]) else None
                if P is None:
                    b = t_own.get(m)
                    if b is None: warn.append('no mesh and no table bounds: ' + m); continue
                    lo, hi = b
                else: lo, hi = P.min(0), P.max(0)
                txt = open(p, encoding='utf-8', errors='replace').read(); ar = re.search(r'model_archetype\s*=\s*"([^"]*)"', txt)
                e = dict(lo=R1(lo), hi=R1(hi), lods=[[float(t), int(n)] for t, n in CW.model_lods(m)], arch=ar.group(1) if ar else '')
                sm = re.search(r'filename = "([^"]+\.smd)"', txt)                          # LOD0's materials and their triangles (mv_cost.py: draw calls)
                if sm and os.path.exists(os.path.join(addon, sm.group(1))):
                    import lod_decimate as LD
                    fn = LD.read_smd(os.path.join(addon, sm.group(1)))[1]; e['mats'] = [[str(k), int(n)] for k, n in zip(*np.unique(fn, return_counts=True))]
                H = HF.compiled_hulls(p, addon)
                if H: e['hulls'] = [R1(h.min(0)) + R1(h.max(0)) for h in H]
                if H and f[:-5] in built and '/ext/' not in m:
                    from scipy.spatial import ConvexHull
                    e['points'] = []
                    for h in H:
                        q = np.unique(np.round(h, 1), axis=0)
                        try: q = q[ConvexHull(q).vertices]
                        except Exception: pass                     # flat: as it is
                        e['points'].append([v + 0.0 for v in q.ravel().round(1).tolist()])
                d['models'][m] = e
            except Exception as ex: warn.append('%s: %s' % (m, ex))
    # ---- stock models: only from what out/sky_cache already holds (sky_meshes.mjs / lod_stock.mjs wrote it); nothing is decompiled here
    n_cache = 0
    for m in sorted(set(t_stock) | {m for m in m_map if not m.startswith(('models/mv/', 'models/vehicles/'))}):
        k = os.path.join(OUT, 'sky_cache', m.replace('/', '__')); b = t_stock.get(m); lods = None
        if os.path.exists(k + '.json'):
            n_cache += 1; j = json.load(open(k + '.json'))
            P = np.concatenate([np.array(w['P'], float).reshape(-1, 3) for w in j['draws']]) if j['draws'] else np.zeros((0, 3))
            if len(P): b = (P.min(0), P.max(0))
            mt = [[w.get('material', ''), len(w['I']) // 3] for w in j['draws']]
            lods = [[0.0, int(sum(len(w['I']) // 3 for w in j['draws']))]]
        if os.path.exists(k + '.lods.json'):
            j = json.load(open(k + '.lods.json')); lods = [[float(x), int(y)] for x, y in zip(j['switch'], j['tris'])]
        if b is None: warn.append('stock model with no bounds: ' + m); continue
        d['stock'][m] = dict(lo=R1(b[0]), hi=R1(b[1])); 
        if os.path.exists(k + '.json'): d['stock'][m]['mats'] = mt
        if lods: d['stock'][m]['lods'] = lods
        elif m in m_map: warn.append('stock model in the map but not in out/sky_cache (run check_world.py --budget once): ' + m)
    # ---- materials
    for m in sorted(mats | set(t_mats)):
        q = texsize.lookup(m, addon); own = os.path.isfile(os.path.join(addon, *m.split('/')))
        if q is None or q[2] == 'tools':
            if own: d['materials'][m] = [1024, 1024, int(bool(OE.two_sided(m))), 1]
            elif q is None: warn.append('no texture size: ' + m)
            continue
        d['materials'][m] = [int(q[0]), int(q[1]), int(bool(OE.two_sided(m))), int(own)]
    for m in t_mats:
        if not os.path.isfile(os.path.join(addon, *m.split('/'))): d['materials'].pop(m, None); warn.append('our material is not in the addon: ' + m)
    # ---- names
    idx = os.path.join(OUT, 'vpk_index', 'cs2_index.pkl')
    if os.path.exists(idx):
        have = pickle.load(open(idx, 'rb')); want = set(d['stock']) | m_map | mats | other
        for f in os.listdir(HERE):
            if f.endswith('.py'): want.update(re.findall(r'(?:models|materials|particles|sounds)/[\w/.\-]+\.(?:vmdl|vmat|vpcf|vsnd|vtex)', open(os.path.join(HERE, f), encoding='utf-8', errors='replace').read()))
        d['paths'] = sorted(w + '_c' for w in want if w + '_c' in have)
    else: warn.append('no %s' % idx)
    import mv_moss
    if os.path.exists(mv_moss.INV_PATH):
        j = json.load(open(mv_moss.INV_PATH)); d['skins'] = {k: v.get('skins', []) for k, v in (j if isinstance(j, list) else j.items()) if v.get('skins')}
    else: warn.append('no %s' % mv_moss.INV_PATH)
    for k in ('stock_lods', 'banyan_lods'):
        p = os.path.join(OUT, k + '.json')
        if not os.path.exists(p): warn.append('no ' + p); continue
        d[k] = {n: dict(lods=[dict(tris=l.get('tris'), audit=dict(fail=bool((l.get('audit') or {}).get('fail')))) for l in r.get('lods', [])])
                for n, r in json.load(open(p)).items() if isinstance(r, dict)}
    p = os.path.join(OUT, 'cache_models.json')                             # mv_entities: more model names to keep loaded; not on every PC
    if os.path.exists(p): d['cache_models'] = json.load(open(p))
    p = os.path.join(OUT, 'gmod_models.json')
    if os.path.exists(p): d['gmod_models'] = {k: dict(model=v['model'], bounds=v['bounds']) for k, v in json.load(open(p)).items() if isinstance(v, dict) and v.get('model') and v.get('bounds')}
    try:
        sys.path.append(os.path.join(REPO, 'tools')); import fgdcat; c = fgdcat.load()
        cl = set(re.findall(r"_ent\('([a-z_0-9]+)'", open(os.path.join(REPO, 'create', 'fxkit.py'), encoding='utf-8').read()))
        d['fgd'] = {k: {a_: str(v) for a_, v in c.defaults(k).items()} for k in sorted(cl) if c.is_entity(k)}
    except Exception as ex: warn.append('no .fgd defaults (%s): the weather entities get no default keys in the cloud' % ex)
    d['pictures'] = CD.pictures_of(os.path.join(HERE, 'data'))
    import make_sky, dmx
    p = next((q for q in (os.path.join(OUT, 'sky_template.vmap'), make_sky.TRENCH_SKY) if os.path.exists(q)), None)
    if p:
        kids = [c for c in dmx.DMX.load(p).root.get('world').get('children') if c.get('customVisGroup', '') not in tuple(make_sky.OLD_GROUPS) + (make_sky.GROUP,)]
        d['sky'] = [[c.get('entity_properties').get('classname'), R1(c.get('origin')), R1(c.get('angles')), {q[0]: q[2] for q in c.get('entity_properties').attrs if q[0] != 'classname'}]
                    for c in kids if c.type == 'CMapEntity']
        if any(c.type == 'CMapMesh' for c in kids): warn.append('%d meshes in the sky template stay on the PC' % sum(c.type == 'CMapMesh' for c in kids))
    else: warn.append('no sky template: make_sky.py cannot run in the cloud')
    p = os.path.join(OUT, 'template.vmap')                                  # only its fingerprint: the public repo has the same empty template
    if os.path.exists(p): import hashlib; d['template_sha256'] = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f: json.dump(d, f, separators=(',', ':'), sort_keys=True)
    for w in warn[:60]: print('  ! ' + w)
    if len(warn) > 60: print('  ! ... %d more' % (len(warn) - 60))
    print('%s: %.2f MB; %d addon models, %d stock (%d measured), %d materials, %d paths, %d skins, %d pictures' % (
        os.path.normpath(a.out), os.path.getsize(a.out) / 1e6, len(d['models']), len(d['stock']), n_cache, len(d['materials']), len(d['paths']), len(d['skins']), len(d['pictures'])))
    return 0 if d['models'] and d['materials'] and d['pictures'] and n_cache else 1


if __name__ == '__main__': sys.exit(main())
