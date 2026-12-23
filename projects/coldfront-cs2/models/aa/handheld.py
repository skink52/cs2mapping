"""The four launchers as CS2 weapons (docs/LAUNCHER_HANDS.md): mesh on the stock gun's bones, one small hull, vmdl, material, weapons.vdata.
usage: python handheld.py [cf_at_w ...] [--out DIR] [--stock DIR] [--size 2048] [--no-maps]
--stock: the four stock guns and scripts/weapons.vdata as Source 2 Viewer writes them (weapons/models/<gun>/...). Valve's files: neither they nor what
         is made from them goes into git. After a CS2 update extract them again and run this again: the addon's weapons.vdata replaces the whole file.
--out:   a content addon folder. Beside it a compile_list.txt and handheld.json (numbers) are written.
Needs the baked atlas (core.py, AA_CACHE); the material is the same file as the rack and pick-up models' (build.py). numpy, scipy, Pillow.
AI-generated (Claude) for skink52."""
import os, re, sys, json, shutil
import numpy as np
import core, tubes, build, bake
import gunkit as G
from models import MODELS

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.append(os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'tools', 'weapons')))
import dmxmodel, dmx, fbxmesh

STOCK = os.environ.get('CF_STOCK', 'D:/work/warfare3/models/hands/stock'); OUT = 'D:/work/warfare3/models/aa_hand/addon'
FINE = 1.5          # share of the round parts' sides: these are seen from 12 u, the rack models from 60
# gun: the stock weapon whose hands and clips are used; move: our origin in the frame of its bone weapon_offset; muz: m_vecMuzzlePos0 (view frame, idle)
# back: weapon_holster_center in the gun frame, the point that lies on the back when the weapon is put away (stock: near the grip, so a long tube would stand over the head)
GUNS = {
    'cf_at_w': dict(gun='ump45', file='weapon_smg_ump45', cls='weapon_ump45', move=(-2.81, 0.19, -3.33), muz=(32.69, -5.13, -2.02), back=(-6.0, 0.15, -0.95)),
    'cf_at_e': dict(gun='mp9', file='weapon_smg_mp9', cls='weapon_mp9', move=(2.71, 0.19, -4.56), muz=(26.06, -4.78, -0.88), back=(-9.0, 0.16, -1.36)),
    'cf_aa_msl_w': dict(gun='xm1014', file='weapon_shot_xm1014', cls='weapon_xm1014', move=(-3.29, 0.19, -3.79), muz=(34.69, -4.28, -2.22), back=(-21.0, 0.18, -1.45)),
    'cf_aa_msl_e': dict(gun='sg556', file='weapon_rif_sg556', cls='weapon_sg556', move=(-3.36, 0.19, -3.08), muz=(32.16, -5.09, -1.49), back=(-21.0, 0.16, -0.75))}
ANIMS = ('dropped', 'reload', 'shoot', 'inventory_inspect', 'inventory_icon')
HIDE = ('stattrak', 'stattrak_legacy', 'nametag', 'nametag_legacy', 'keychain', 'keychain_legacy')          # a player's own counter, tag or charm: put inside the tube


# ---------------------------------------------------------------- text KV3 as Source 2 Viewer writes it
class Raw(str): """a bare token (number, true, null) or resource:"..." kept as spelt"""


TOK = re.compile(r'\s*(?://[^\n]*\n\s*)*("(?:\\.|[^"\\])*"|[{}\[\]=,]|[^\s{}\[\]=,"]+)')


def kv_load(txt):
    head, body = txt.split('-->', 1); T = TOK.findall(body); i = [0]

    def val():
        t = T[i[0]]; i[0] += 1
        if t == '{':
            d = {}
            while T[i[0]] != '}':
                k = T[i[0]].strip('"'); assert T[i[0] + 1] == '=', T[i[0]:i[0] + 5]; i[0] += 2; d[k] = val()
                if T[i[0]] == ',': i[0] += 1
            i[0] += 1; return d
        if t == '[':
            a = []
            while T[i[0]] != ']':
                a.append(val())
                if T[i[0]] == ',': i[0] += 1
            i[0] += 1; return a
        if t.startswith('"'): return t[1:-1]
        if t.endswith(':'): t += T[i[0]]; i[0] += 1
        return Raw(t)
    v = val(); assert i[0] == len(T), 'left over'; return head + '-->', v


def kv_dump(head, v):
    def w(x, n):
        t = '\t' * n
        if isinstance(x, dict): return '\n%s{\n%s%s}' % (t, ''.join('%s\t%s = %s\n' % (t, k if re.match(r'^[A-Za-z_][A-Za-z0-9_]*$', k) else '"%s"' % k, w(y, n + 1)) for k, y in x.items()), t) if x else '{  }'
        if isinstance(x, (list, tuple)):
            if not x: return '[  ]'
            if all(isinstance(y, (Raw, int, float)) for y in x): return '[ %s ]' % ', '.join(w(y, 0) for y in x)
            return '\n%s[\n%s%s]' % (t, ''.join('%s\t%s,\n' % (t, w(y, n + 1).lstrip('\n\t')) for y in x), t)
        if isinstance(x, Raw): return str(x)
        if isinstance(x, bool): return 'true' if x else 'false'
        if x is None: return 'null'
        return '%.6f' % x if isinstance(x, float) else '"%s"' % x if isinstance(x, str) else repr(x)
    return head + '\n' + w(v, 0).lstrip('\n') + '\n'


def nodes(x, cls):
    """every node of this _class with the list it stands in"""
    if isinstance(x, dict):
        for y in x.values():
            for z in list(y) if isinstance(y, list) else [y]:
                if isinstance(z, dict):
                    if z.get('_class') == cls: yield z, y
                    yield from nodes(z, cls)


def child(x, cls): return next(n for n, _ in nodes(x, cls))


# ---------------------------------------------------------------- mesh and hull
def mesh(name):
    """the loaded tube with rounder round parts, without sling and buckle (they would run through the holder's arms); the same charts as the rack model, so the same texture coordinates rule"""
    p = MODELS[name]['parts']['tube']; m = G.lods(p['fn'], 1, p['drop'], FINE, p.get('tol', 1.0), p.get('minbev', 0.0), p.get('shift', 0), dict(p.get('par') or {}, bare=1))[0]; q = core.lods(p)[0]
    a, b = [np.array([(c['w'], c['h']) for c in x.charts]) for x in (m, q)]; assert [c['mat'] for c in m.charts] == [c['mat'] for c in q.charts] and np.abs(a - b).max() < 0.06, name + ': charts differ, the atlas would not fit'          # caps of thin rods differ by a hair
    return m


def small_hull(name, V):
    """one convex piece of at most 16 corners: an eight-sided tube from flange to muzzle and the feet of the grips. Never the whole mesh (a full-mesh hull crashed a server when dropped)"""
    k = MODELS[name]['key']; z = tubes.BORE[k]; f, b = tubes.FRONT[k], tubes.REAR[k]; r = 1.7; a = np.radians(22.5 + 45 * np.arange(8)); P = [(x, r * np.cos(q), z + r * np.sin(q)) for x in (b, f) for q in a[:4]]
    lo = V[(np.abs(V[:, 1]) < 1.0) & (V[:, 2] < -1.5) & (V[:, 0] > -8)]; x0, x1 = lo[:, 0].min(), lo[:, 0].max(); P += [(x, y, z - r * 0.6) for x in (b, f) for y in (-1.5, 1.5)] + [(x, y, -2.0) for x in (x0, x1) for y in (-0.6, 0.6)]
    from scipy.spatial import ConvexHull
    P = np.array(P); h = ConvexHull(P); P = P[h.vertices]; h = ConvexHull(P); T = h.simplices.copy(); fl = np.einsum('ij,ij->i', np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), P[T].mean(1) - P.mean(0)) < 0; T[fl] = T[fl][:, ::-1]; return P, T, float(h.volume)


# ---------------------------------------------------------------- one weapon
def joints(b):
    p = [float(x) for x in b['origin']]; return dmxmodel.joint(b['name'], p, [joints(c) for c in b.get('children', []) if c['_class'] == 'Bone'])


def flat(b, o=(0, 0, 0)):
    p = np.array([float(x) for x in b['origin']]) + o; return [(b['name'], p)] + [q for c in b.get('children', []) if c['_class'] == 'Bone' for q in flat(c, p)]


def weapon(name, out, stock, uv):
    W = GUNS[name]; src = '%s/weapons/models/%s/%s' % (stock, W['gun'], W['file']); rel = 'models/cf/%s' % name; me = name + '_hand'; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True)
    head, v = kv_load(open(src + '.vmdl', encoding='utf-8').read()); root = child(child(v, 'Skeleton'), 'Bone'); B = flat(root); bn = [b for b, _ in B]; wo = bn.index('weapon_offset'); at = B[wo][1]; mv = np.array(W['move'])
    m = mesh(name); V = m.V + mv; mat = 'materials/models/cf/%s/%s_a.vmat' % (name, name); T, N = uv, m.N
    dmxmodel.write_model(d + '/%s_body.dmx' % me, dmxmodel.build_model(me, [joints(root)], me + '_body', V + at, N, T, fbxmesh.tangents(V, N, T, m.F), m.F, np.full(len(V), wo), mat))
    # the hull file as Valve's and as build_weapon.py's, which have been dropped in CS2: no joints, a mesh without a name, the gun's own surface as material
    surf = child(v, 'PhysicsHullFile')['surface_prop']; P, H, vol = small_hull(name, m.V); dmxmodel.write_model(d + '/%s_hull.dmx' % me, dmxmodel.build_model(me + '_hull', [], '', P + mv + at, None, None, None, H, None, '$' + surf, hull=True))
    for a in ANIMS: shutil.copyfile('%s_%s.dmx' % (src, a), d + '/%s_%s.dmx' % (me, a))
    # the stock vmdl with what is ours put in
    for n, _ in nodes(v, 'RenderMeshFile'): n['filename'] = '%s/%s_body.dmx' % (rel, me)
    for n, _ in nodes(v, 'AnimFile'):
        n['source_filename'] = '%s/%s_%s.dmx' % (rel, me, n['name'])
        if 'children' in n: n['children'] = [c for c in n['children'] if not (c['_class'] == 'AnimForceBoneScale' or c.get('event_class') == 'AE_CL_EJECT_MAG' or 'shell_casing' in str((c.get('event_keys') or {}) if isinstance(c.get('event_keys'), dict) else ''))]
    k = MODELS[name]['key']; z = tubes.BORE[k]; num = lambda a: [Raw('%.6f' % x) for x in a]; muz = mv + [tubes.FRONT[k], 0, z]
    for n, _ in nodes(v, 'Attachment'):
        if n['name'] == 'muzzle_flash': n['parent_bone'] = 'weapon_offset'; n['relative_origin'] = num(muz); n['relative_angles'] = num((0, 0, 0))
        if n['name'] == 'weapon_holster_center': assert n['parent_bone'] == 'weapon_offset'; n['relative_origin'] = num(W['back'])
        if n['name'] in HIDE: n['relative_origin'] = num(mv + [-2.0, 0, z])
    for cls in ('StickerMarkup', 'KeychainMarkup', 'StickerMarkupList', 'KeychainMarkupList'):
        for n, l in list(nodes(v, cls)): l.remove(n)
    for n, _ in nodes(v, 'GenericGameData'):
        if n.get('game_class') == 'weapon_metadata': n['game_keys'].pop('magazine_model', None); n['game_keys']['holster_attachment_preferred'] = n['game_keys']['holster_attachment_fallback'] = 'primary'          # on the back, not on the chest as an SMG
    lo, hi = V[m.F].min((0, 1)), V[m.F].max((0, 1))
    for n, _ in nodes(v, 'Hitbox'): n['hitbox_mins'], n['hitbox_maxs'] = num(lo), num(hi)
    for n, _ in nodes(v, 'PhysicsHullFile'): n['filename'] = '%s/%s_hull.dmx' % (rel, me)
    for cls in ('ClothShapeSDF', 'ClothShapeBox'):          # as on the xm1014, which has no magazine either: only the shape of the gun's own bone stays
        for n, l in list(nodes(v, cls)):
            if n.get('parent_bone', 'weapon_offset') != 'weapon_offset' or cls == 'ClothShapeBox': l.remove(n)
    open(d + '/%s.vmdl' % me, 'w', newline='\n', encoding='utf-8').write(kv_dump(head, v))
    return dict(weapon=W['cls'], model='%s/%s.vmdl' % (rel, me), material=mat, triangles=len(m.F), vertices=len(m.V), bones=bn, move=W['move'], weapon_offset_bind=np.round(at, 3).tolist(), muzzle_flash=np.round(muz, 2).tolist(), exhaust=np.round(mv + [tubes.REAR[k], 0, z], 2).tolist(),
                bounds=[np.round(lo, 2).tolist(), np.round(hi, 2).tolist()], holster=W['back'], hull=dict(points=len(P), volume=round(vol, 1), surface=surf))


# ---------------------------------------------------------------- weapons.vdata: the whole stock file, four weapons changed key by key
def vdata(stock, out, names):
    txt = open(stock + '/scripts/weapons.vdata', encoding='utf-8').read(); log = {}
    for n in names:
        W = GUNS[n]; c = W['cls']; a = txt.index('\n\t%s = ' % c); b = txt.index('\n\t}', a); blk = txt[a:b]; log[c] = {}
        ch = dict(m_szWorldModel='resource_name:"models/cf/%s/%s_hand.vmdl"' % (n, n), m_vecMuzzlePos0='[ %.3f, %.3f, %.3f ]' % W['muz'], m_iMaxClip1='1', m_nPrimaryReserveAmmoMax='0', m_bIsFullAuto='false', m_nDamage='0', m_nNumBullets='1', m_flMaxSpeed='[ 200.0, 200.0 ]')
        ch['m_nTracerFrequency'] = '[ 0, 0 ]' if c == 'weapon_sg556' else '0'; ch['m_flRange'] = '1.0'          # no tracer and no bullet mark beside our rocket: the shot itself only calls the script
        if c == 'weapon_sg556': ch['m_nZoomLevels'] = '0'
        for k, x in ch.items():
            q = re.search(r'\n\t\t%s = ([^\n]*)' % k, blk)
            assert q, (c, k)
            log[c][k] = [q[1], x]; blk = blk[:q.start(1)] + x + blk[q.end(1):]
        if c == 'weapon_sg556': q = re.search(r'\n\t\t\taimsight = true', blk); blk = blk[:q.start()] + blk[q.end():]; log[c]['taxonomy.aimsight'] = ['true', None]
        txt = txt[:a] + blk + txt[b:]
    os.makedirs(out + '/scripts', exist_ok=True); open(out + '/scripts/weapons.vdata', 'w', newline='\n', encoding='utf-8').write(txt); return log


def main(a):
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d; out = opt('--out', OUT); stock = opt('--stock', STOCK); size = int(opt('--size', 2048)); names = [n for n in a if n in GUNS] or list(GUNS); J = {}
    for n in names:
        m = mesh(n); A = core.atlas(MODELS[n], 'a', size)
        k0 = 0          # the tube is the first part of the atlas: its charts are the first rectangles
        assert list(MODELS[n]['parts'])[0] == 'tube'; uv = bake.atlas_uv(m, A['rects'][k0:k0 + len(m.charts)], size)
        if '--no-maps' not in a: old = build.OUT; build.OUT = os.path.dirname(out) + '/maps'; build.write_maps((n, 'a')); shutil.copytree(build.OUT + '/%s/materials' % n, out + '/materials', dirs_exist_ok=True); shutil.rmtree(build.OUT); build.OUT = old
        J[n] = weapon(n, out, stock, uv); print(n, J[n]['weapon'], J[n]['triangles'], 'triangles, hull', J[n]['hull'], flush=True)
    log = vdata(stock, out, list(GUNS)); L = sorted({j['material'] for j in J.values()} | {j['model'] for j in J.values()}, key=lambda p: (p.startswith('models'), p)) + ['scripts/weapons.vdata']
    if len(names) == len(GUNS): open(os.path.dirname(out) + '/compile_list.txt', 'w', newline='\n').write('\n'.join(L) + '\n'); json.dump(dict(weapons=J, vdata=log), open(os.path.dirname(out) + '/handheld.json', 'w', newline='\n'), indent=1)


if __name__ == '__main__': main(sys.argv[1:])
