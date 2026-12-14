"""The faces and props of a .vmap as numpy arrays: one read shared by reach.py, perfcheck.py, preview3d.py and region.py.

  python faceindex.py <map.vmap> [--no-cache]      prints a summary (triangles, materials, props, spawns, bounds)

  import faceindex as FI
  sc = FI.load('mg_x.vmap')       # cached by file size + mtime in %LOCALAPPDATA%\\cs2mapping\\faces (CS2MAP_CACHE overrides the folder)
  sc.tris (N, 3, 3) float32 world triangles, sc.mat (N,) material index into sc.materials, sc.flags (N,) SOLID | TOOL bits,
  sc.node (N,) nodeID of the mesh, sc.props [{id, cls, model, origin, angles, scale, lo, hi, tris, foot, solid, fademaxdist}],
  sc.spawns [(x, y, z)], sc.teleports [(x, y, z)] (info_teleport_destination, point_teleport), sc.bounds ((lo xyz), (hi xyz)), sc.triggers [(cls, lo, hi)] (hurt / teleport volumes).

Solid follows mapsanity.solid_triangles (world meshes and brush entities, minus trigger / volume classes, meshes with
physicsType none and tool materials that don't collide); player clips are solid. TOOL marks faces that are not drawn
(materials under tools/). Prop sizes come from data/stock_prop_facts.jsonl (12 139 stock models: render bounds,
triangles, collision footprint 0-72 units over the origin; measured by cs2-map-mcp, Rmgs123, MIT, from CS2 of
Nov 2026); addon models (a map in <addon>/maps) from the SMD / OBJ meshes their source .vmdl names, their box used as
the footprint when it is at most OWN_FOOT_MAX across. Addon model sources edited after a map's cache was written: run with --no-cache.

Idea and layout from cs2-map-mcp's faceindex.py / propfacts.py (github.com/Rmgs123/cs2-map-mcp v1.5.1, MIT); written
fresh on skink52's vmapedit / mapsanity readers. Written by Claude (AI); not hand-written.
"""
import argparse, json, math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import vmapedit as V, mapsanity

SOLID, TOOL = 1, 2
CACHE_VERSION = 3
FACTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'stock_prop_facts.jsonl')
SPAWNS = ('info_player_terrorist', 'info_player_counterterrorist', 'info_deathmatch_spawn', 'info_player_start')
KILL_VOLUMES = ('trigger_hurt', 'trigger_teleport')
OWN_FOOT_MAX = 256.0     # addon models up to this size block players with their whole box (no collision data for them)
TELEPORTS = ('info_teleport_destination', 'point_teleport')   # where scripts and triggers put players: extra flood starts
_facts = None


def facts():
    """{model path (lower case, forward slashes): record}; empty when the file is missing."""
    global _facts
    if _facts is None:
        _facts = {}
        try:
            with open(FACTS, encoding='utf-8') as f:
                for line in f:
                    try: r = json.loads(line)
                    except ValueError: continue
                    if isinstance(r, dict) and isinstance(r.get('model'), str): _facts[r['model'].lower()] = r
        except OSError:
            pass
    return _facts


def fact(model):
    return facts().get(str(model).replace('\\', '/').lower())


class Scene:
    def __init__(s, tris, mat, flags, node, materials, props, spawns, triggers, teleports=()):
        s.tris = np.asarray(tris, np.float32).reshape(-1, 3, 3)
        s.mat = np.asarray(mat, np.int32); s.flags = np.asarray(flags, np.uint8); s.node = np.asarray(node, np.int64)
        s.materials, s.props, s.spawns, s.triggers = list(materials), list(props), [tuple(p) for p in spawns], list(triggers)
        s.teleports = [tuple(p) for p in teleports]
        pts = [s.tris.reshape(-1, 3)] if len(s.tris) else []
        pts += [np.array([p['lo'], p['hi']], np.float32) for p in s.props if p.get('lo')]
        if pts:
            allp = np.concatenate(pts)
            s.bounds = (allp.min(axis=0).tolist(), allp.max(axis=0).tolist())
        else:
            s.bounds = ([0.0, 0.0, 0.0], [0.0, 0.0, 0.0])

    def summary(s):
        return {'triangles': int(len(s.tris)), 'solid': int(((s.flags & SOLID) > 0).sum()),
                'drawn': int(((s.flags & TOOL) == 0).sum()), 'meshes': int(len(np.unique(s.node))) if len(s.node) else 0,
                'materials': len(s.materials), 'props': len(s.props),
                'props_unmeasured': sum(1 for p in s.props if not p.get('lo')), 'spawns': len(s.spawns), 'teleports': len(s.teleports),
                'bounds': [[round(v) for v in s.bounds[0]], [round(v) for v in s.bounds[1]]]}


def _f(x, d=0.0):
    try: return float(x)
    except (TypeError, ValueError): return d


def prop_box(m, e, lo, hi):
    """world AABB of a prop's model box (lo, hi in model units) turned and scaled like the prop"""
    o = m.origin(e); ang = list(m.g(e, b'angles', [0, 0, 0])); sc = list(m.g(e, b'scales', [1, 1, 1]))
    k = _f(m.P(e, 'modelscale', '1'), 1.0)
    lo = [lo[i] * sc[i] * k for i in range(3)]; hi = [hi[i] * sc[i] * k for i in range(3)]
    pts = [V.xform([x, y, z], o, ang) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def extract(m, bounds=None):
    """Scene of a vmapedit.Map. bounds: optional callable [models] -> {model: [lo, hi] or None} for models the facts don't know."""
    tris, mat, flags, node = [], [], [], []
    mats, mat_ix = [], {}
    triggers = []

    def visit(n, owner_cls):
        t = m.type(n)
        if t == b'CMapEntity':
            owner_cls = m.cls(n).lower()
        if t == b'CMapMesh':
            phys = m.g(n, b'physicsType', b'default')
            phys = (phys.decode() if isinstance(phys, (bytes, bytearray)) else str(phys)).lower()
            solid_owner = phys != 'none' and not (owner_cls and owner_cls.startswith(mapsanity.NONSOLID_CLASSES))
            nid = m.g(n, b'nodeID', n)
            faces = mapsanity.mesh_faces(m, n)
            if owner_cls in KILL_VOLUMES and faces:
                pts = [p for _, loop in faces for p in loop]
                triggers.append((owner_cls, [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]))
            for mname, loop in faces:
                if len(loop) < 3: continue
                low = mname.lower()
                if low not in mat_ix:
                    mat_ix[low] = len(mats); mats.append(mname)
                fl = 0
                if solid_owner and not any(x in low for x in mapsanity.NONSOLID_MATS): fl |= SOLID
                if '/tools/' in low.replace('\\', '/') or os.path.basename(low).startswith('tools'): fl |= TOOL
                for i in range(1, len(loop) - 1):
                    tris.append((loop[0], loop[i], loop[i + 1])); mat.append(mat_ix[low]); flags.append(fl); node.append(nid)
        for c in m.children(n): visit(c, owner_cls)
    visit(m.world, '')

    props, spawns, unknown, teleports = [], [], [], []
    for e in m.entities():
        c = m.cls(e).lower()
        if c in SPAWNS:
            spawns.append(tuple(float(v) for v in m.origin(e)))
            continue
        if c in TELEPORTS:
            teleports.append(tuple(float(v) for v in m.origin(e)))
            continue
        model = m.P(e, 'model', '')
        if not model.lower().endswith('.vmdl'): continue
        rec = fact(model)
        p = {'id': m.g(e, b'nodeID', e), 'cls': c, 'model': model.replace('\\', '/'), 'name': m.name(e),
             'origin': [float(v) for v in m.origin(e)], 'angles': [float(v) for v in m.g(e, b'angles', [0, 0, 0])],
             'solid': m.P(e, 'solid', '6').strip(), 'fademaxdist': _f(m.P(e, 'fademaxdist', '0')),
             'parented': bool(m.P(e, 'parentname', '')), 'tris': None, 'lo': None, 'hi': None, 'foot': None, '_e': e}
        if rec and not rec.get('empty') and rec.get('lo'):
            p['lo'], p['hi'] = prop_box(m, e, rec['lo'], rec['hi'])
            p['tris'] = rec.get('tris')
            ph = rec.get('phys')
            if ph is None:
                p['solid'] = '0'                       # the model has no collision at all
            elif ph.get('bands', {}).get('foot'):
                x0, y0, x1, y1 = ph['bands']['foot']
                z0 = ph['lo'][2]
                p['foot'] = prop_box(m, e, [x0, y0, max(z0, 0.0)], [x1, y1, min(ph['hi'][2], 72.0)])
        else:
            unknown.append(p)
        props.append(p)
    if unknown and bounds is not None:
        got = bounds(sorted({p['model'] for p in unknown}))
        for p in unknown:
            b = got.get(p['model'])
            if b:
                p['lo'], p['hi'] = prop_box(m, p['_e'], b[0], b[1])
                p['own_bounds'] = True
                if max(p['hi'][0] - p['lo'][0], p['hi'][1] - p['lo'][1]) <= OWN_FOOT_MAX:   # big addon models are hollow or have rotors:
                    p['foot'] = (p['lo'], [p['hi'][0], p['hi'][1], min(p['hi'][2], p['lo'][2] + 72)])   # their box is no footprint
    for p in props: p.pop('_e', None)
    return Scene(tris, mat, flags, node, mats, props, spawns, triggers, teleports)


def addon_content(vmap):
    """content/csgo_addons/<addon> of a map saved in an addon's maps folder, else None"""
    d = os.path.dirname(os.path.abspath(vmap))
    return os.path.dirname(d) if os.path.basename(d).lower() == 'maps' else None


def source_bounds(content):
    """callable [models] -> {model: [lo, hi] or None} from the SMD / OBJ render meshes an addon model's source .vmdl names
    (import_scale applied; collision, hull and LOD1+ files left out)"""
    import re
    from visualcheck import _mesh_points
    def get(models):
        out = {}
        for model in models:
            try:
                with open(os.path.join(content, model.replace('/', os.sep)), encoding='utf-8', errors='replace') as f: text = f.read()
            except OSError:
                out[model] = None; continue
            ms = re.search(r'import_scale\s*=\s*([-0-9.eE]+)', text)
            k = float(ms.group(1)) if ms else 1.0
            lo, hi = [1e18] * 3, [-1e18] * 3
            for ref in sorted(set(re.findall(r'"([^"]+\.(?:smd|obj))"', text, re.I))):
                if re.search(r'phys|hull|collision|_lod[1-9]|lod[1-9]\b', ref.lower()): continue
                for xyz in _mesh_points(os.path.join(content, ref.replace('/', os.sep))):
                    for i in range(3): lo[i] = min(lo[i], xyz[i] * k); hi[i] = max(hi[i], xyz[i] * k)
            out[model] = [lo, hi] if lo[0] < 1e17 else None
        return out
    return get


def _cache_dir():
    base = os.environ.get('CS2MAP_CACHE')
    base = os.path.dirname(base) if base and base.endswith('.json') else base
    return os.path.join(base or os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'cs2mapping'), 'faces')


def load(path, cache=True, bounds='addon', m=None):
    """Scene of a .vmap file, from the cache when the file (size, mtime) and the facts are unchanged.
    bounds: 'addon' (default) sizes addon models from their source meshes when the map sits in <addon>/maps, None
    leaves them unmeasured, or a callable [models] -> {model: [lo, hi]}."""
    if bounds == 'addon':
        content = addon_content(path)
        bounds = source_bounds(content) if content else None
    st = os.stat(path)
    try: fst = os.stat(FACTS); fkey = '%d_%d' % (fst.st_size, int(fst.st_mtime))
    except OSError: fkey = 'none'
    prefix = os.path.splitext(os.path.basename(path))[0] + '__'
    key = prefix + '%d_%d_%s_%s_v%d' % (st.st_size, int(st.st_mtime), fkey, 'own' if bounds else 'stock', CACHE_VERSION)
    cp = os.path.join(_cache_dir(), key + '.npz')
    if cache and os.path.exists(cp):
        try:
            z = np.load(cp, allow_pickle=False)
            meta = json.loads(str(z['meta']))
            return Scene(z['tris'], z['mat'], z['flags'], z['node'], meta['materials'], meta['props'], meta['spawns'], meta['triggers'], meta.get('teleports', ()))
        except (OSError, ValueError, KeyError):
            pass
    sc = extract(m or V.Map(path), bounds)
    if cache:
        try:
            os.makedirs(_cache_dir(), exist_ok=True)
            for old in os.listdir(_cache_dir()):           # one entry per map name
                if old.startswith(prefix) and old != key + '.npz':
                    try: os.remove(os.path.join(_cache_dir(), old))
                    except OSError: pass
            meta = json.dumps({'materials': sc.materials, 'props': sc.props, 'spawns': sc.spawns, 'triggers': sc.triggers, 'teleports': sc.teleports})
            tmp = cp + '.tmp.npz'
            np.savez_compressed(tmp, tris=sc.tris, mat=sc.mat, flags=sc.flags, node=sc.node, meta=np.array(meta))
            os.replace(tmp, cp)
        except OSError:
            pass
    return sc


# ------------------------------------------------------------------ shared numpy helpers
def raster(tris, x0, y0, cell, nx, ny):
    """(cell index gx*ny+gy, z) of every cell centre inside a triangle's xy footprint, with the triangle's height there
    (cs2-map-mcp reach._raster)."""
    tris = np.asarray(tris, np.float64)
    out_i, out_z = [], []
    if not len(tris):
        return np.zeros(0, int), np.zeros(0, np.float32)
    lo = np.floor((tris[:, :, :2].min(axis=1) - [x0, y0]) / cell - 0.5).astype(int)
    hi = np.ceil((tris[:, :, :2].max(axis=1) - [x0, y0]) / cell - 0.5).astype(int)
    span = np.maximum(hi - lo + 1, 1).max(axis=1)
    for k in sorted(set(int(2 ** math.ceil(math.log2(max(s, 1)))) for s in span)):
        sel = np.where((span <= k) & (span > k // 2) if k > 1 else span <= 1)[0]
        if not len(sel): continue
        for part in np.array_split(sel, max(1, len(sel) * k * k // 2_000_000 + 1)):
            t = tris[part]
            gx = lo[part, 0][:, None, None] + np.arange(k)[None, :, None]
            gy = lo[part, 1][:, None, None] + np.arange(k)[None, None, :]
            gx, gy = np.broadcast_arrays(gx, gy)
            px, py = x0 + (gx + 0.5) * cell, y0 + (gy + 0.5) * cell
            a, b, c = t[:, 0], t[:, 1], t[:, 2]
            d = ((b[:, 1] - c[:, 1]) * (a[:, 0] - c[:, 0]) + (c[:, 0] - b[:, 0]) * (a[:, 1] - c[:, 1]))[:, None, None]
            ok_d = np.abs(d) > 1e-9
            d = np.where(ok_d, d, 1)
            l1 = ((b[:, 1] - c[:, 1])[:, None, None] * (px - c[:, 0][:, None, None]) +
                  (c[:, 0] - b[:, 0])[:, None, None] * (py - c[:, 1][:, None, None])) / d
            l2 = ((c[:, 1] - a[:, 1])[:, None, None] * (px - c[:, 0][:, None, None]) +
                  (a[:, 0] - c[:, 0])[:, None, None] * (py - c[:, 1][:, None, None])) / d
            l3 = 1 - l1 - l2
            inside = ok_d & (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6) & (gx >= 0) & (gy >= 0) & (gx < nx) & (gy < ny)
            z = l1 * a[:, 2][:, None, None] + l2 * b[:, 2][:, None, None] + l3 * c[:, 2][:, None, None]
            out_i.append((gx * ny + gy)[inside]); out_z.append(z[inside])
    if not out_i:
        return np.zeros(0, int), np.zeros(0, np.float32)
    return np.concatenate(out_i), np.concatenate(out_z).astype(np.float32)


def main(argv=None):
    ap = argparse.ArgumentParser(description='Faces and props of a .vmap as arrays (summary)')
    ap.add_argument('vmap'); ap.add_argument('--no-cache', action='store_true')
    a = ap.parse_args(argv)
    try:
        sc = load(a.vmap, cache=not a.no_cache)
    except (OSError, ValueError) as ex:
        print('cannot read %s: %s' % (a.vmap, ex), file=sys.stderr); return 2
    print(json.dumps(sc.summary(), indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
