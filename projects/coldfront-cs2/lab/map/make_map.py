"""make_map.py: writes out/mg_tanklab.vmap from the frozen yard.json + entities.json (CONTRACT.md section 5).

  python map/make_map.py [--out out/mg_tanklab.vmap]      build, then read the file back and check it
  python map/make_map.py --verify [--out ...]             only check an existing map (exit 1 on a problem)

Template (read only): Valve's addon_template map; everything of it goes except its settings and nav data block.
Written on top: one world mesh per yard solid, the sky shell, one lightmap player-space box, every entity of entities.json,
the two post processing volumes of yard.json and the nav seeds. All in vis group 'tanklab_gen', with stable node GUIDs.

Two things differ from entities.json on purpose (both checked by --verify):
  - boards (point_worldtext): entities.json gives the way a board FACES as yaw with roll 0, which would lie flat in the air. Written
    as pitch 0, yaw = face + 90, roll 90: Valve's own standing sign in the template has angles (0, 0, 90) and faces -y.
  - sun, sky, probes have no keys in entities.json: Valve's template values for light and sky, a probe box over the yard (voxel 108: the contract's 128 is not one of the FGD's choices).
Grid lines on every material are 40 u apart = 1 m at the project's scale (gray_grid_8 and black_grid_8 repeat every 8 m).

Uses REPO create/ (vmapgen, vmesh, primitives), read only, no bytecode written there. AI-generated (Claude) for skink52.
Not compiled and not seen in CS2: the checks here only read the file."""
import argparse, json, math, os, sys, uuid
sys.dont_write_bytecode = True
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
REPO = os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping')
sys.path.insert(0, REPO + '/tools'); sys.path.insert(0, REPO + '/create')      # create/ first: its dmx.py must win
import numpy as np
import dmx, vmaplib, vmesh, vmapgen as G, primitives as PR

CS2 = os.environ.get('CS2_ROOT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive')
TEMPLATE = CS2 + '/content/csgo_addons/addon_template/maps/xxx_mapname_xxx.vmap'
GROUP = 'tanklab_gen'
SKY, CLIP = 'materials/tools/toolsskybox.vmat', 'materials/tools/toolsplayerclip.vmat'
# yard material -> (stock material in core/pak01, texture pixels, grid cells across it): looked up in the pak and viewed, 22 Dec 2026
MATS = {'floor': ('materials/dev/black_grid_8.vmat', 512, 8),            # dark: people and hulls stand out from above, and on a heat look
        'ramp': ('materials/dev/gray_grid_8.vmat', 512, 8), 'pit': ('materials/dev/dev_measuregeneric01c.vmat', 128, 2), 'crater': ('materials/dev/dev_measuregeneric01c.vmat', 128, 2), 'cliff': ('materials/dev/gray_grid_8.vmat', 512, 8),
        'wall': ('materials/dev/dev_measuregeneric01b.vmat', 128, 2), 'kerb': ('materials/dev/dev_measuregeneric01.vmat', 128, 2),
        'target': ('materials/dev/dev_measuregeneric01.vmat', 128, 2), 'clip': (CLIP, 64, 2)}
METRE = 40.0
SKYNAME = 'materials/editor/toolscene_lighting_sky_dust.vmat'            # the template's own sky (in csgo/pak01)


def texel(mat):                                                          # world units per texel so that a grid cell is one metre
    _, px, cells = MATS[mat]; return METRE * cells / px


def load(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as f: return json.load(f)


def solid_shape(s, mat):
    if s['kind'] == 'wedge': return PR.wedge(s['mins'], s['maxs'], s['rise'], mat)
    v, f, m = PR.box(s['mins'], s['maxs'], mat)
    return (v, f, m) if not s.get('yaw') else ([turned(s, q) for q in v], f, m)


def turned(s, q):                                                        # mins / maxs are the shape before it is turned by yaw about its centre
    w = math.radians(s['yaw']); c, k = math.cos(w), math.sin(w); mx, my = (s['mins'][0] + s['maxs'][0]) / 2, (s['mins'][1] + s['maxs'][1]) / 2; dx, dy = q[0] - mx, q[1] - my
    return (mx + dx * c - dy * k, my + dx * k + dy * c, q[2])


def bounds_of(s):
    if not s.get('yaw'): return s['mins'] + s['maxs']
    q = np.array([turned(s, (x, y, z)) for x in (s['mins'][0], s['maxs'][0]) for y in (s['mins'][1], s['maxs'][1]) for z in (s['mins'][2], s['maxs'][2])])
    return list(q.min(0)) + list(q.max(0))


def board_angles(a): return [0.0, (a[1] + 90.0) % 360.0, 90.0]


def filled(e, yard):
    """an entity of entities.json as it goes into the map: (origin, angles, keys)"""
    k = dict(e['keys']); ang = list(e['angles'])
    if e['cls'] == 'point_worldtext': ang = board_angles(ang); k.setdefault('reorient_mode', '0')
    if e['cls'] == 'light_environment':
        k.update(color='248 249 232', brightness='2.25', skycolor='138 200 255', skyintensity='0.875', skytexture='sky', angulardiameter='0.5', directlight='1')
    if e['cls'] == 'env_sky': k.update(skyname=SKYNAME)
    if e['cls'] == 'env_combined_light_probe_volume':
        b = yard['bounds']
        k.update(box_mins='%g %g %g' % (b['mins'][0], b['mins'][1], -128), box_maxs='%g %g %g' % (b['maxs'][0], b['maxs'][1], 512), voxel_size='108.0',
                 bakefarz='12000.0', edge_fade_dists='0 32 0')
    return e['origin'], ang, k


def put(e, yard, n):
    o, ang, k = filled(e, yard)
    loose = {a: k.pop(a) for a in ('model_archetype',) if a in k}        # no FGD lists it; Hammer writes it
    node = PR.entity(e['cls'], o, ang, group=GROUP, strict=True, **k)
    for a, v in loose.items(): G.props_of(node).set(a, dmx.T_STRING, v)
    vmaplib.set_key(node, 'ent/%s' % (e['name'] or '%s/%d' % (e['cls'], n)), GROUP)
    return node


def build(out):
    yard, ents = load('yard.json'), load('entities.json')
    d = G.open_map(TEMPLATE, os.path.join(ROOT, 'out', 'content')); vmaplib.rng.seed(1337); old = {id(e) for e in vmaplib.walk(d.root, set())}
    for m, (path, px, _) in MATS.items(): vmesh.TEX_SIZE[path] = (px, px)
    vmesh.TEX_SIZE[SKY] = (128, 128)
    for s in yard['solids']:
        v, f, m = solid_shape(s, MATS[s['mat']][0]); clip = s['mat'] == 'clip'
        assert not PR.check((v, f, m)), s['id']
        vmesh.mesh_node(vmesh.polymesh_open(v, f, m, scale=texel(s['mat'])), GROUP, bake=not clip, shadows=not clip, key='solid/' + s['id'])
    h, top, bot = yard['sky']['half'], yard['sky']['top'], yard['bounds']['mins'][2]
    G.shell((-h, -h, bot, h, h, top), SKY, group=GROUP, key='sky/shell')
    b = yard['bounds']; vmaplib.set_key(G.lmres_box((b['mins'][0], b['mins'][1], -98, b['maxs'][0], b['maxs'][1], 260), GROUP), 'lmres', GROUP)
    for n, e in enumerate(ents): put(e, yard, n)
    for v in yard['volumes']:
        node = PR.brush_entity(v['cls'], PR.box(v['mins'], v['maxs'], 'materials/tools/toolstrigger.vmat'), group=GROUP, targetname=v['name'], **v['keys'])
        mesh, c = node.get('children')[0], node.get('origin')            # as Valve saves them: the mesh node sits on the entity, corners local
        mesh.attr('origin')[2] = tuple(c)
        for st in mesh.get('meshData').get('vertexData').get('streams'):
            if st.get('semanticName') == 'position': st.attr('data')[2] = [tuple(q[i] - c[i] for i in range(3)) for q in st.get('data')]
        vmaplib.set_key(node, 'vol/' + v['name'], GROUP)
    for i, s in enumerate(yard['navSeeds']): G.nav_seed(s, GROUP, key='nav/%d' % i)
    keep = lambda c: c.type not in ('CMapEntity', 'CMapMesh', 'CMapGroup')          # of the template only its CMapNavData block stays
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    def settle(d):                                                       # sub-elements get GUIDs by their order: same data, same file, byte for byte
        fixed = {id(e) for e in vmaplib.keys_used.values()} | old
        for i, e in enumerate(vmaplib.walk(d.root, set())):
            if id(e) not in fixed: e.guid = uuid.uuid5(vmaplib.NODE_NS, '%s/#%d' % (GROUP, i)).bytes
    G.finish(d, out, group=GROUP, keep=keep, extra_refs=(G.NAVATTR, G.LMRES, SKY, CLIP), before_save=settle)


# ---------------------------------------------------------------- read it back
def mesh_of(node):
    md = node.get('meshData'); pos = None
    for st in md.get('vertexData').get('streams'):
        if st.get('semanticName') == 'position': pos = np.array(st.get('data'), float) + np.array(node.get('origin') or (0, 0, 0), float)
    ev, en, fe = md.get('edgeVertexIndices'), md.get('edgeNextIndices'), md.get('faceEdgeIndices')
    faces = []
    for e0 in fe:
        loop, e = [], e0
        while True:
            loop.append(ev[e]); e = en[e]
            if e == e0: break
        faces.append(loop)
    return pos, faces, list(md.get('materials') or [])


def verify(out):
    yard, ents = load('yard.json'), load('entities.json'); bad = []
    d = dmx.DMX.load(out); kids = list(G.world_of(d).get('children'))
    meshes = [c for c in kids if c.type == 'CMapMesh']; E = [c for c in kids if c.type == 'CMapEntity']
    # solids: same bounds, volume, material, collision left on, faces out
    left = {}
    for c in meshes:
        p, f, m = mesh_of(c); left.setdefault(tuple(np.round(np.r_[p.min(0), p.max(0)], 2)), []).append((c, p, f, m))
    for s in yard['solids']:
        k = tuple(np.round(np.array(bounds_of(s), float), 2)); hit = left.get(k)
        if not hit: bad.append('solid %s not in the map' % s['id']); continue
        c, p, f, m = hit.pop()
        if not hit: del left[k]
        vol = PR.volume(([tuple(q) for q in p], f, m)); want = math.prod(s['maxs'][i] - s['mins'][i] for i in range(3)) * (.5 if s['kind'] == 'wedge' else 1)
        if abs(vol - want) > 1e-3 * want: bad.append('solid %s volume %g, wants %g' % (s['id'], vol, want))
        if s['kind'] == 'wedge':                                         # full height at the rise side
            ax = 'xy'.index(s['rise'][1]); hi = s['maxs'][ax] if s['rise'][0] == '+' else s['mins'][ax]
            if any(abs(q[ax] - hi) > .01 for q in p if q[2] > s['mins'][2] + .01): bad.append('wedge %s rises the wrong way' % s['id'])
        if m != [MATS[s['mat']][0]] or c.get('physicsType') != 'default': bad.append('solid %s: material %s physics %s' % (s['id'], m, c.get('physicsType')))
    rest = sorted(m[0] for v in left.values() for (_, _, _, m) in v)
    if rest != sorted([SKY, G.LMRES]): bad.append('meshes that are no yard solid: %s' % rest)
    for v in left.values():
        for (_, p, f, m) in v:
            if m[0] == SKY:
                if PR.volume(([tuple(q) for q in p], f, m)) >= 0: bad.append('sky shell faces outward')
                for g in (yard['gunship'], yard['gunship']['alt']):      # wings 734 to the side, nose 837, height 516 of the model
                    if g['radius'] + 837 > p[:, 0].max() or g['height'] + 516 > p[:, 2].max(): bad.append('an orbit leaves the sky shell')
    # entities: class, name, place, every key; nothing more in the map than asked for
    pool = {}
    for c in E: pool.setdefault((G.props_of(c).get('classname'), G.props_of(c).get('targetname') or ''), []).append(c)
    def close(a, b): return all(abs(x - y) < 0.01 for x, y in zip(a, b))
    for e in ents:
        o, ang, keys = filled(e, yard); hit = next((c for c in pool.get((e['cls'], e['name']), []) if close(c.get('origin'), o)), None)
        if hit is None: bad.append('entity %s %s not in the map' % (e['cls'], e['name'])); continue
        pool[(e['cls'], e['name'])].remove(hit); p = G.props_of(hit)
        if not close([x % 360 for x in hit.get('angles')], [x % 360 for x in ang]): bad.append('%s angles %s' % (e['name'], hit.get('angles')))
        for k, v in keys.items():
            if p.get(k) != v: bad.append('%s key %s is %r, wants %r' % (e['name'] or e['cls'], k, p.get(k), v))
    for v in yard['volumes']:
        c = (pool.get((v['cls'], v['name'])) or [None])[0]
        if c is None: bad.append('volume %s not in the map' % v['name']); continue
        pool[(v['cls'], v['name'])].remove(c); p, _, _ = mesh_of(c.get('children')[0])
        if not close(p.min(0), v['mins']) or not close(p.max(0), v['maxs']): bad.append('volume %s has bounds %s %s' % (v['name'], p.min(0), p.max(0)))
        for k, x in v['keys'].items():
            if G.props_of(c).get(k) != x: bad.append('%s key %s' % (v['name'], k))
    extra = {k: len(v) for k, v in pool.items() if v}
    if extra != {('func_nav_markup', ''): len(yard['navSeeds'])}: bad.append('entities beyond the contract: %s' % extra)
    names = [G.props_of(c).get('targetname') for c in E if G.props_of(c).get('targetname')]
    if len(names) != len(set(names)): bad.append('duplicate names')
    for b in bad[:20]: print('FAIL', b)
    print('%s: %d solids, %d entities (%d from entities.json), %s' % (out, len(yard['solids']), len(E), len(ents), 'matches the contract data' if not bad else '%d problems' % len(bad)))
    return not bad


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=os.path.join(ROOT, 'out', 'mg_tanklab.vmap')); ap.add_argument('--verify', action='store_true')
    a = ap.parse_args()
    if not a.verify: build(a.out)
    sys.exit(0 if verify(a.out) else 1)
