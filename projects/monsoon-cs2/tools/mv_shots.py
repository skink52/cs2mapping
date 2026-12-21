"""mg_monsoon GPU pictures of the generated map (moderngl), overhaul 6 W7: the loading-screen shots and the top-down buffers the
radar and its comparison render use.

  python mv_shots.py shots <map.vmap> <out dir> [name ...]     the loading-screen shots (SHOTS below), 1920 x 1080, 2x supersampled
  python mv_shots.py top <map.vmap> <out.png> [px]              the textured top-down render of the radar square (comparison picture)
  python mv_shots.py export <map.vmap> [name ...]               export the stock models the shots need as glb (Source2Viewer-CLI)
                                                                (the 3D skybox's and the briefing rooms' models included)
W7 review: outdoor shots draw the 3D skybox (<maps>/mg_monsoon_3dskybox.vmap beside the map, sky_camera scale 16) behind the map,
as CS2 does (the falls looked through the west water gate into a void); 'lobby_t' / 'lobby_ct' render the two briefing rooms under
the map with their own light_omni2 lights (no sun, no sky light; point lights without shadows).

What is drawn: the world meshes with their own texcoords and materials (Valve's colour / normal textures out of pak01, ours from
out/addon), the ground blend meshes as W6's ground render does it (3 layers, height blend, macro overlay, vertex paint), water,
the waterfall's sheets (alpha), and the props from their own meshes and textures: our models from their LOD0 SMD and vmdl
material remaps, Valve's from Source2Viewer glb exports (alpha-tested foliage). Sun (light_environment mv_sun) with a 4096
shadow map, sky ambient, the map's haze colour as distance fog, ACES tone map. Not drawn: particles, decals, baked GI, cubemap
reflections, CS2's post-processing. A picture of the generated map, not a screenshot of CS2.
AI-generated (Claude) for skink52, 20 Dec 2026.
"""
import os, sys, re, math, json, glob, pickle, hashlib, subprocess, time, struct
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.normpath(os.path.join(HERE, '..', '..', '..', 'tools')))
import layout as L

OUT = os.path.normpath(os.path.join(HERE, '..', 'out'))
ADDON = os.path.join(OUT, 'addon')
CACHE = os.path.join(OUT, 'cache', 'shots')
STOCK_GLB = [os.path.join(OUT, 'scratch_ov5', 'stock', r, 'glb') for r in ('mapper', 'ancient', 'shoots')] + [os.path.join(CACHE, 'glb')]
S2V = r'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe'
PAK = os.path.join(os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'), 'game', 'csgo', 'pak01_dir.vpk')
SUN = np.array([0.80, 0.373, 0.469]); SUN = SUN / np.linalg.norm(SUN)      # toward the sun: mv_sun angles 28 205 0
SUN_COL = np.array([1.0, 0.91, 0.77]) * 3.1                                # light_environment colour 255 232 196, brightness 1.9
SKY_COL = np.array([0.66, 0.73, 0.80]) * 0.95                              # skycolor 170 186 205
FOG_COL = np.array([0.60, 0.63, 0.56])                                     # env_gradient_fog 150 158 138
FOLIAGE = ('foliage', 'root', 'vines', 'leaf', 'leaves', 'fern', 'grass', 'vine', 'palm', 'banyan', 'yucca', 'taro', 'frond', 'reed', 'bamboo', 'rice', 'bush',
           'plant', 'nypa', 'mangrove', 'canopy', 'ivy', 'moss_hang', 'tree')
GROUND_KEYS = ('mv_blend_mud_grass', 'groundmud03', 'mv_ground_', 'mv_blend_rock_moss')

# ---------------------------------------------------------------- the shots
# (name, eye (x, y, z or None = eye height over the ground there + dz), target (x, y, z), fov, label)
SHOTS = {
    'walls': dict(eye=(1150.0, -1180.0, 330.0), tgt=(-250.0, -1520.0, 160.0), fov=62.0, label='The B court walls and the south gopura'),
    'temple': dict(eye=(2600.0, -300.0, 800.0), tgt=(2600.0, 1000.0, 300.0), fov=55.0, label='Temple D from the south: the prasat over its galleries and moat'),
    # overhaul 6 integration (W7 leftover): from 170 u higher and 200 u further back, looking down onto the pool: at eye height the
    # gate's three openings showed the upper river's banks past the ring with sky between them (out/ov6/integ/shots/shot_try_f0..f3)
    'waterfall': dict(eye=(-4900.0, -280.0, 330.0), tgt=(-5560.0, -220.0, 20.0), fov=60.0, label='The falls under the west water gate'),
    # W7 review (W7-R3): the briefing rooms (mv_lobby.ROOMS: x -768..768, floor z LOBBY_Z), from the back corner toward the banner
    'lobby_ct': dict(eye=(560.0, 120.0, L.LOBBY_Z + 250.0), tgt=(-120.0, 896.0, L.LOBBY_Z + 120.0), fov=78.0, lobby=True, rng=3000.0,
                     label='The US briefing room'),
    'lobby_t': dict(eye=(-560.0, -840.0, L.LOBBY_Z + 250.0), tgt=(120.0, -64.0, L.LOBBY_Z + 120.0), fov=78.0, lobby=True, rng=3000.0,
                    label='The PAVN briefing room'),
}
LOBBY_SHOTS = ('lobby_ct', 'lobby_t')
SKY_SCALE = 16.0


def gz(x, y): return float(L.height(np.array([x]), np.array([y]))[0])


def rot_matrix(ang):
    p, y, r = (math.radians(a) for a in ang)
    cp, sp, cy, sy, cr, sr = math.cos(p), math.sin(p), math.cos(y), math.sin(y), math.cos(r), math.sin(r)
    return np.array([[cp * cy, sp * sr * cy - cr * sy, sp * cr * cy + sr * sy], [cp * sy, sp * sr * sy + cr * cy, sp * cr * sy - sr * cy], [-sp, cp * sr, cp * cr]])


# ================================================================ scene (cached per vmap)
def load_scene(vmap, part='main'):
    """part 'main': everything above the lobby (the map); 'lobby': the briefing rooms under it (+ their light_omni2 lights);
    'all': no cut (the 3D skybox map)"""
    st = os.stat(vmap)
    os.makedirs(CACHE, exist_ok=True)
    cp = os.path.join(CACHE, 'scene_%d_%d%s.pkl' % (st.st_size, int(st.st_mtime), '' if part == 'main' else '_' + part))
    cut = L.LOBBY_Z + 1500
    keep = (lambda z: z >= cut) if part == 'main' else (lambda z: z < cut) if part == 'lobby' else (lambda z: True)
    if os.path.exists(cp): return pickle.load(open(cp, 'rb'))
    import vmapedit as V
    t0 = time.time()
    m = V.Map(vmap)
    groups = {}            # material -> list of rows (3, 15): p 3, n 3, uv 2, paint 4, tint 3
    water = []

    def streams(arr_el):
        out = {}
        for s_ in m.g(arr_el, b'streams') or []:
            out[m.E[s_]['name'].decode()] = m.g(s_, b'data')
        return out
    for n, _ in m.walk():
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData')
        if md is None or md < 0: continue
        mats = [x.decode().lower() for x in m.g(md, b'materials') or []]
        if not mats or all(k.startswith('materials/tools/') for k in mats): continue
        vs = streams(m.g(md, b'vertexData')); fvs = streams(m.g(md, b'faceVertexData')); fds = streams(m.g(md, b'faceData'))
        pos = next((v for k, v in vs.items() if k.startswith('position')), None)
        fei, evi, nxt, vdi, fdi, evdi = (m.g(md, k) for k in (b'faceEdgeIndices', b'edgeVertexIndices', b'edgeNextIndices', b'vertexDataIndices',
                                                              b'faceDataIndices', b'edgeVertexDataIndices'))
        if pos is None or fei is None: continue
        o = np.array(m.g(n, b'origin', [0, 0, 0]), float); a = m.g(n, b'angles', [0, 0, 0]); sc = np.array(m.g(n, b'scales', [1, 1, 1]), float)
        R = rot_matrix(a) if any(a) else np.eye(3)
        P = (np.array(pos, float) * sc) @ R.T + o
        if not keep(P[:, 2].max()): continue
        k_ = lambda s: next((np.array(v, float) for kk, v in fvs.items() if kk.startswith(s)), None)
        N, UV, BP, TI = k_('normal'), k_('texcoord'), k_('VertexPaintBlendParams'), k_('VertexPaintTintColor')
        if N is not None: N = N[:, :3] @ R.T
        mi = next((v for kk, v in fds.items() if kk.startswith('materialindex')), None)
        for f, he in enumerate(fei):
            mat = mats[mi[fdi[f]]] if mi is not None else mats[0]
            if mat.startswith('materials/tools/'): continue
            loop = []; h = he
            for _ in range(64):
                loop.append(h); h = nxt[h]
                if h == he: break
            vv = [vdi[evi[x]] for x in loop]; dd = [evdi[x] for x in loop]
            isw = 'water' in mat and 'mv_fall_' not in mat
            for j in range(1, len(loop) - 1):
                t = [0, j, j + 1]
                p = P[[vv[i] for i in t]]
                if isw: water.append(p); continue
                d = [dd[i] for i in t]
                nn = N[d] if N is not None else np.repeat(np.cross(p[1] - p[0], p[2] - p[0])[None], 3, 0)
                uv = UV[d][:, :2] if UV is not None else np.zeros((3, 2))
                bp = BP[d][:, :4] if BP is not None else np.zeros((3, 4))
                ti = TI[d][:, :3] if TI is not None else np.ones((3, 3))
                groups.setdefault(mat, []).append(np.concatenate([p, nn, uv, bp, ti], 1))
    props = []; lights = []
    import lod_banyan
    canon = {lod_banyan.our_model(sm): sm for sm in lod_banyan.stock_models()}
    for e in m.entities():
        cls = m.cls(e)
        if cls == 'light_omni2' and keep(float(m.origin(e)[2])):
            lights.append(dict(o=[float(v) for v in m.origin(e)], col=[float(v) for v in (m.P(e, 'color', '255 255 255') or '255 255 255').split()[:3]],
                               lm=float(m.P(e, 'brightness_lumens', '1000') or 1000), rng=float(m.P(e, 'range', '1000') or 1000)))
            continue
        if cls not in ('prop_static', 'prop_dynamic', 'prop_physics_override', 'prop_physics_multiplayer'): continue
        mdl = m.P(e, 'model', '') or ''
        if not mdl.endswith('.vmdl'): continue
        o = [float(v) for v in m.origin(e)]
        if not keep(o[2]): continue
        props.append(dict(model=canon.get(mdl, mdl), o=o, a=[float(v) for v in m.g(e, b'angles', [0, 0, 0])],
                          s=[float(v) for v in (m.g(e, b'scales', None) or (1, 1, 1))], cls=cls,
                          rc=m.P(e, 'rendercolor', '255 255 255') or '255 255 255', name=m.name(e)))
    sc_ = dict(groups={k: np.array(v, 'f4') for k, v in groups.items()}, water=np.array(water, 'f4').reshape(-1, 3, 3), props=props, lights=lights)
    pickle.dump(sc_, open(cp, 'wb'), protocol=4)
    print('scene: %d materials, %d tris, %d water, %d props (%.0f s)' % (len(groups), sum(len(v) for v in groups.values()), len(water), len(props), time.time() - t0), flush=True)
    return sc_


def sky_scene(vmap):
    """the 3D skybox map beside the main map, scaled to world size round the sky_camera (at 0 0 0, scale 16): world meshes, water
    and props. What falls inside the main map's square is dropped (CS2 draws the skybox behind the map; here a depth test decides).
    None when there is no skybox map."""
    p = os.path.join(os.path.dirname(os.path.abspath(vmap)), os.path.basename(vmap).replace('.vmap', '') + '_3dskybox.vmap')
    if not os.path.exists(p):
        p = os.path.join(ADDON, 'maps', 'mg_monsoon_3dskybox.vmap')
        if not os.path.exists(p): return None
    s = load_scene(p, 'all')
    k = SKY_SCALE
    inside = lambda c: (np.abs(c[..., 0]) < 7424.0 + 64.0) & (np.abs(c[..., 1]) < 6400.0 + 64.0)
    groups = {}
    for mat, rows in s['groups'].items():
        r = rows.copy(); r[:, :, :3] *= k
        r = r[~inside(r[:, :, :2].mean(1))]
        if len(r): groups[mat] = r
    w = s['water'] * k; w = w[~inside(w[:, :, :2].mean(1))] if len(w) else w
    props = []
    for q in s['props']:
        o = [v * k for v in q['o']]
        if inside(np.array(o[:2])): continue
        props.append(dict(q, o=o, s=[v * k for v in q['s']], far=True))
    return dict(groups=groups, water=w, props=props)


# ================================================================ materials and textures
_VPK = {}


def vpk_index():
    if 'ix' not in _VPK:
        import vtexread as VT
        ix = VT.index()
        _VPK['ix'] = ix
        stem = {}
        for k in ix:
            if k.endswith('.vtex_c'):
                mm = re.match(r'(.*)_(tga|png|psd|jpg|exr)_[0-9a-f]{8}\.vtex_c$', k)
                if mm: stem.setdefault(mm.group(1), k)
        _VPK['stem'] = stem
    return _VPK['ix']


def parse_kv(text):
    return {k: v for k, v in re.findall(r'^[ \t]*"?([A-Za-z_]\w*)"?[ \t]+"?([^"\n]*?)"?[ \t]*$', text, re.M)}


def vmat_info(vmat):
    """dict(layers=[{c, n, h, scale, rot}], blend, alpha, translucent, overlay, tint)"""
    vmat = vmat.replace('\\', '/').lower()
    own = os.path.join(ADDON, vmat)
    info = dict(layers=[], blend=False, alpha=False, translucent=False, overlay=None, tint=(1.0, 1.0, 1.0), name=vmat)
    if os.path.exists(own):
        kv = parse_kv(open(own, encoding='utf-8', errors='ignore').read())
        info['blend'] = 'environment_blend' in kv.get('shader', '') or 'TextureColor2' in kv
        for i in ('', '1', '2', '3'):
            c = kv.get('TextureColor' + i)
            if not c or c.startswith('['): continue
            if i == '3' and kv.get('F_ENABLE_LAYER_3') != '1': continue
            def num(k, d):
                v = kv.get(k + i, d)
                try: return float(v.strip('[]').split()[0])
                except Exception: return float(d.strip('[]').split()[0])
            tr = kv.get('TextureTranslucency' + i)
            if tr and not tr.startswith('['): c = c + '|' + tr           # alpha from its own texture
            info['layers'].append(dict(c=c, n=kv.get('TextureNormal' + i), h=kv.get('TextureHeight' + i), scale=num('g_vTexCoordScale', '1'),
                                       rot=num('g_flTexCoordRotation', '0'), soft=num('g_flBlendSoftness', '0.2'), bri=num('g_fTextureColorBrightness', '1')))
        info['alpha'] = kv.get('F_ALPHA_TEST') == '1'
        info['translucent'] = kv.get('F_TRANSLUCENT') == '1' or kv.get('F_BLEND_MODE', '0') in ('1', '4')
        info['additive'] = kv.get('F_BLEND_MODE') == '4'
        if kv.get('F_SHARED_COLOR_OVERLAY') == '1':
            info['overlay'] = dict(c=kv.get('TextureSharedColorOverlay'), scale=float(kv.get('g_vOverlayTexCoordScale', '[1').strip('[]').split()[0]),
                                   rot=float(kv.get('g_flOverlayTexCoordRotation', '0')))
        t = kv.get('g_vColorTint')
        if t:
            try: info['tint'] = tuple(float(v) for v in t.strip('[]').split()[:3])
            except Exception: pass
        return info
    # Valve's: the compiled material's texture references
    import vtexread as VT
    try:
        data = VT.vpk_read(vmat + '_c')
    except Exception:
        return info
    refs = VT.refs(data)
    col = [r for r in refs if re.search(r'(_color|albedo|_diffuse|_basecolor|_col)', r)]
    nrm = [r for r in refs if '_normal' in r]
    if col:
        # a blend material lists layer 1 first; take its colour (and normal)
        info['layers'].append(dict(c=col[0], n=nrm[0] if nrm else None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0))
        if len(col) > 1 and 'blend' in vmat:
            info['blend'] = True
            info['layers'].append(dict(c=col[1], n=nrm[1] if len(nrm) > 1 else None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0))
    nm = vmat.split('/')[-1]
    info['alpha'] = any(k in nm for k in FOLIAGE) and 'wall' not in nm and 'stone' not in nm
    info['translucent'] = 'glass' in nm
    return info


def load_image(path, maxw=1024):
    """a texture as RGBA PIL: our png / tga under out/addon, a Valve .vtex (compiled, from pak01) or a source path Valve compiled"""
    if not path: return None
    path = path.replace('\\', '/').lower()
    if '|' in path:                                              # colour|translucency: the second picture's grey becomes the alpha
        a, b = path.split('|', 1)
        ia = load_image(a, maxw); ib = load_image(b, maxw)
        if ia is None: return None
        if ib is not None:
            ia = ia.copy(); ia.putalpha(ib.convert('L').resize(ia.size))
        return ia
    key = hashlib.md5(('%s|%d' % (path, maxw)).encode()).hexdigest()
    cp = os.path.join(CACHE, 'tex', key + '.png')
    if os.path.exists(cp): return Image.open(cp)
    im = None
    own = os.path.join(ADDON, path)
    if os.path.exists(own) and not path.endswith('.vtex'):
        try: im = Image.open(own).convert('RGBA')
        except Exception: im = None
    if im is None:
        import vtexread as VT
        vpk_index()
        cand = None
        if path.endswith('.vtex'): cand = path + '_c'
        else: cand = _VPK['stem'].get(os.path.splitext(path)[0])
        if cand and cand in _VPK['ix']:
            data = VT.vpk_read(cand)
            for mip in range(0, 6):
                try:
                    im = VT.decode_vtex(data, mip)
                except Exception:
                    im = None; break
                if im.size[0] <= maxw: break
            if im is not None: im = im.convert('RGBA')
    if im is None: return None
    if im.size[0] > maxw: im = im.resize((maxw, max(1, int(im.size[1] * maxw / im.size[0]))), Image.LANCZOS)
    os.makedirs(os.path.dirname(cp), exist_ok=True); im.save(cp)
    return im


# ================================================================ model meshes
_MODEL = {}


# glTF reader for Source2Viewer exports (from the overhaul 5 stock contact sheet, out/scratch_ov5/stock/ancient/sheet.py)
CT = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}
NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}


def load_glb(path):
    b = open(path, 'rb').read()
    n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n])
    o = 20 + n; bn = struct.unpack('<I', b[o:o + 4])[0]; bin_ = b[o + 8:o + 8 + bn]

    def acc(i):
        a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
        off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); dt = CT[a['componentType']]; k = NC[a['type']]
        stride = bv.get('byteStride', 0); cnt = a['count']; isz = np.dtype(dt).itemsize * k
        if stride and stride != isz:
            raw = np.frombuffer(bin_, np.uint8, cnt * stride, off).reshape(cnt, stride)[:, :isz].copy()
            return raw.view(dt).reshape(cnt, k)
        return np.frombuffer(bin_, dt, cnt * k, off).reshape(cnt, k).copy()
    # node transforms (S2V puts meshes under nodes, possibly scaled/rotated)
    def nmat(nd):
        if 'matrix' in nd: return np.array(nd['matrix'], float).reshape(4, 4).T
        M = np.eye(4)
        if 'scale' in nd: M = np.diag(list(nd['scale']) + [1]) @ M
        if 'rotation' in nd:
            x, y, z, w = nd['rotation']
            R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                          [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
            R4 = np.eye(4); R4[:3, :3] = R; M = R4 @ M
        if 'translation' in nd: T = np.eye(4); T[:3, 3] = nd['translation']; M = T @ M
        return M
    inst = []
    def walk(ni, P):
        nd = j['nodes'][ni]; M = P @ nmat(nd)
        if 'mesh' in nd: inst.append((nd['mesh'], M, nd.get('name', '')))
        for c in nd.get('children', []): walk(c, M)
    for ni in j['scenes'][j.get('scene', 0)]['nodes']: walk(ni, np.eye(4))
    texcache = {}
    parts = []
    for mi, M, name in inst:
        m = j['meshes'][mi]
        if 'lod' in (m.get('name', '') + name).lower() and not (m.get('name', '') + name).lower().endswith('lod0') and 'lod0' not in (m.get('name', '') + name).lower():
            pass
        for p in m['primitives']:
            P = acc(p['attributes']['POSITION']).astype(float); N = acc(p['attributes']['NORMAL']).astype(float)
            T = acc(p['attributes']['TEXCOORD_0']) if 'TEXCOORD_0' in p['attributes'] else np.zeros((len(P), 2), np.float32)
            I = acc(p['indices']).reshape(-1).astype(np.uint32)
            P = (np.c_[P, np.ones(len(P))] @ M.T)[:, :3]; N = N @ M[:3, :3].T
            tex = None
            mat = j['materials'][p['material']] if 'material' in p else None
            if mat and 'baseColorTexture' in mat.get('pbrMetallicRoughness', {}):
                uri = j['images'][j['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']]['source']].get('uri')
                if uri:
                    tp = os.path.join(os.path.dirname(path), uri)
                    if tp not in texcache: texcache[tp] = Image.open(tp).convert('RGBA') if os.path.exists(tp) else None
                    tex = texcache[tp]
            parts.append((P, N, T, I, tex))
    out = []
    for P, N, T, I, tex in parts:       # glTF Y-up metres -> Source Z-up inches
        Pz = np.stack([P[:, 0], -P[:, 2], P[:, 1]], 1) / 0.0254
        Nz = np.stack([N[:, 0], -N[:, 2], N[:, 1]], 1)
        out.append((Pz.astype('f4'), Nz.astype('f4'), T.astype('f4'), I, tex))
    return out


def find_glb(model):
    rel = model[:-5] + '.glb'
    for r in STOCK_GLB:
        p = os.path.join(r, rel)
        if os.path.exists(p): return p
    n = os.path.basename(rel)
    for r in STOCK_GLB:
        for p in glob.glob(os.path.join(r, '**', n), recursive=True): return p
    return None


def smd_parts(path, remap):
    """[(P (n,3,3), N (n,3,3), UV (n,3,2), vmat)] of an SMD, model space ((-y, x, z) as view_world.smd_mesh)"""
    parts = {}; cur = None; buf = []; intri = False
    for line in open(path, errors='ignore'):
        q = line.split()
        if not intri:
            if line.strip() == 'triangles': intri = True
            continue
        if len(q) >= 9 and q[0].lstrip('-').isdigit():
            try:
                v = [float(x) for x in q[1:9]]
            except ValueError: continue
            buf.append(v)
            if len(buf) == 3:
                parts.setdefault(cur, []).append(buf); buf = []
        elif len(q) == 1 and q[0] != 'end':
            cur = q[0]; buf = []
    out = []
    for mat, tris in parts.items():
        a = np.array(tris, float)                            # (n, 3, 8)
        P = np.stack([-a[:, :, 1], a[:, :, 0], a[:, :, 2]], -1); N = np.stack([-a[:, :, 4], a[:, :, 3], a[:, :, 5]], -1)
        UV = np.stack([a[:, :, 6], 1.0 - a[:, :, 7]], -1)
        ml = (mat or '').lower()
        vm = next((remap[k] for k in (ml, ml + '.vmat', os.path.basename(ml), os.path.basename(ml) + '.vmat') if k in remap), None)
        if vm is None:
            vm = remap.get('__default__') or ('materials/' + mat if mat.endswith('.vmat') else None)
        out.append((P, N, UV, vm))
    return out


def model_parts(model):
    """[(P, N, UV, texture key, alpha flag, tint)] in model space"""
    if model in _MODEL: return _MODEL[model]
    parts = []
    vmdl = os.path.join(ADDON, model)
    if os.path.exists(vmdl):
        txt = open(vmdl, encoding='utf-8', errors='ignore').read()
        remap = {}
        for fr, to in re.findall(r'from\s*=\s*"([^"]*)"\s*to\s*=\s*"([^"]*)"', txt):
            remap[fr.lower()] = to.lower(); remap[os.path.basename(fr).lower()] = to.lower()
        gd = re.search(r'global_default_material\s*=\s*"([^"]+)"', txt)
        if gd: remap['__default__'] = gd.group(1).lower()
        files = re.findall(r'filename\s*=\s*"([^"]+\.smd)"', txt)
        files = [f for f in files if 'hull' not in f and 'phys' not in f]
        if files:
            sp = os.path.join(ADDON, files[0])
            if os.path.exists(sp):
                for P, N, UV, vm in smd_parts(sp, remap):
                    info = vmat_info(vm) if vm else dict(layers=[], alpha=False, tint=(1, 1, 1))
                    c = info['layers'][0]['c'] if info['layers'] else None
                    parts.append((P, N, UV, c, info.get('alpha', False) or any(k in (vm or '') for k in ('foliage', 'leaf', 'frond', 'grass', 'fern')), info.get('tint', (1, 1, 1))))
    if not parts:
        g = find_glb(model)
        if g:
            nm = os.path.basename(model).lower()
            for P, N, T, I, tex in load_glb(g):
                I = np.asarray(I, np.int64).reshape(-1, 3)
                Pv = np.c_[-P[:, 1], P[:, 0], P[:, 2]].astype(float); Nv = np.c_[-N[:, 1], N[:, 0], N[:, 2]].astype(float)
                key = None
                if tex is not None:
                    key = 'glb:' + hashlib.md5(tex.tobytes()[:4096] + str(tex.size).encode()).hexdigest()
                    _GLBTEX[key] = tex
                alpha = any(k in nm for k in FOLIAGE)
                parts.append((Pv[I], Nv[I], np.asarray(T, float)[I], key, alpha, (1, 1, 1)))
    _MODEL[model] = parts
    return parts


_GLBTEX = {}


def stock_wanted(sc, centre, rng):
    """stock models near centre with no glb yet"""
    need = set()
    for p in sc['props']:
        if math.hypot(p['o'][0] - centre[0], p['o'][1] - centre[1]) > rng: continue
        mdl = p['model']
        own = os.path.join(ADDON, mdl)
        if os.path.exists(own) and '.smd"' in open(own, encoding='utf-8', errors='ignore').read(): continue
        if find_glb(mdl) is not None: continue
        if os.path.exists(own):                     # one of our wrappers round a Valve mesh (stock_lod): export the Valve model of that name
            ix = vpk_index(); b = '/' + os.path.basename(mdl) + '_c'
            hit = next((k[:-2] for k in ix if k.endswith(b) and k.startswith('models/')), None)
            if hit: need.add(hit)
        else: need.add(mdl)
    return sorted(need)


def export_stock(models):
    od = os.path.join(CACHE, 'glb'); os.makedirs(od, exist_ok=True)
    for i, mdl in enumerate(models):
        r = subprocess.run([S2V, '-i', PAK, '-f', mdl + '_c', '-o', od, '--gltf_export_format', 'glb', '--gltf_export_materials'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
        print('export %d/%d %s -> %s' % (i + 1, len(models), mdl, 'ok' if find_glb(mdl) else 'MISSING (exit %d)' % r.returncode), flush=True)


# ================================================================ renderer
VS = """#version 330
uniform mat4 mvp; uniform mat4 lvp;
in vec3 p; in vec3 n; in vec2 uv; in vec4 bp; in vec3 ti;
out vec3 vp; out vec3 vn; out vec2 vuv; out vec4 vbp; out vec3 vti; out vec4 vl;
void main(){ vp = p; vn = n; vuv = uv; vbp = bp; vti = ti; vl = lvp * vec4(p, 1.0); gl_Position = mvp * vec4(p, 1.0); }"""
FS = """#version 330
uniform sampler2D c1, n1, h1, c2, n2, h2, c3, n3, h3, ov, shadow;
uniform vec4 xf1, xf2, xf3, xfo;          // scale, rotation (deg), softness, brightness
uniform int nl; uniform float ovon, alphatest, translucent, hasn, ground, additive;
uniform vec3 eye, sun, sunc, skyc, fogc, tint; uniform float fogd, fogmax, top;
uniform float indoor; uniform int npl; uniform vec3 plp[4]; uniform vec3 plc[4];
in vec3 vp; in vec3 vn; in vec2 vuv; in vec4 vbp; in vec3 vti; in vec4 vl;
out vec4 o;
vec2 xf(vec2 uv, vec4 t){ float a = radians(t.y); vec2 q = uv - 0.5; q = mat2(cos(a), sin(a), -sin(a), cos(a)) * q; return q * t.x + 0.5; }
vec3 lin(vec3 c){ return pow(max(c, 0.0), vec3(2.2)); }
float shad(){
  vec3 q = vl.xyz / vl.w * 0.5 + 0.5; if (q.x < 0.0 || q.x > 1.0 || q.y < 0.0 || q.y > 1.0) return 1.0;
  float s = 0.0; vec2 ts = 1.0 / vec2(textureSize(shadow, 0));
  for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) { float d = texture(shadow, q.xy + vec2(i, j) * ts * 1.2).r; s += (q.z - 0.0009 > d) ? 0.0 : 1.0; }
  return s / 25.0; }
void main(){
  vec2 u1 = xf(vuv, xf1);
  vec4 T1 = texture(c1, u1); vec3 C = lin(T1.rgb) * xf1.w; float A = T1.a;
  if (alphatest > 0.5 && A < 0.45) discard;
  vec3 Nt = texture(n1, u1).rgb * 2.0 - 1.0;
  if (nl >= 2) {
    vec2 u2 = xf(vuv, xf2); vec3 C2 = lin(texture(c2, u2).rgb) * xf2.w; float H1 = texture(h1, u1).r, H2 = texture(h2, u2).r;
    float b2 = clamp((vbp.x * 2.0 - 1.0 + (H2 - H1)) / max(xf2.z, 0.05) * 0.5 + 0.5, 0.0, 1.0); b2 = smoothstep(0.0, 1.0, b2);
    if (vbp.x <= 0.001) b2 = 0.0; if (vbp.x >= 0.999) b2 = 1.0;
    C = mix(C, C2, b2); Nt = mix(Nt, texture(n2, u2).rgb * 2.0 - 1.0, b2); float H = mix(H1, H2, b2);
    if (nl >= 3) {
      vec2 u3 = xf(vuv, xf3); float H3 = texture(h3, u3).r;
      float b3 = clamp((vbp.y * 2.0 - 1.0 + (H3 - H)) / max(xf3.z, 0.05) * 0.5 + 0.5, 0.0, 1.0); b3 = smoothstep(0.0, 1.0, b3);
      if (vbp.y <= 0.001) b3 = 0.0;
      C = mix(C, lin(texture(c3, u3).rgb) * xf3.w, b3); Nt = mix(Nt, texture(n3, u3).rgb * 2.0 - 1.0, b3);
    }
  }
  if (ovon > 0.5) { vec3 t = texture(ov, xf(vuv, xfo)).rgb * 2.0 - 1.0; C *= (1.0 + t); }
  C *= tint; if (ground > 0.5) C *= vti;
  if (ground > 0.5 && vbp.z > 0.0) C = mix(C, pow(C, vec3(1.3)) * 0.78, clamp(vbp.z, 0.0, 1.0) * 0.6);
  vec3 Nv = normalize(vn); if (!gl_FrontFacing) Nv = -Nv;
  vec3 N = Nv;
  if (hasn > 0.5) {
    vec3 dp1 = dFdx(vp), dp2 = dFdy(vp); vec2 du1 = dFdx(vuv), du2 = dFdy(vuv);
    vec3 dp2p = cross(dp2, Nv), dp1p = cross(Nv, dp1);
    vec3 Tg = dp2p * du1.x + dp1p * du2.x; vec3 Bg = dp2p * du1.y + dp1p * du2.y;
    float inv = inversesqrt(max(max(dot(Tg, Tg), dot(Bg, Bg)), 1e-12));
    N = normalize(Tg * inv * Nt.x - Bg * inv * Nt.y + Nv * max(Nt.z, 0.25));
  }
  vec3 Ls = normalize(sun); float ndl = max(dot(N, Ls), 0.0);
  if (alphatest > 0.5) ndl = max(dot(N, Ls), 0.0) * 0.7 + 0.25;     // thin foliage: light through the leaf
  float sh = shad();
  float sky = 0.55 + 0.45 * N.z;
  vec3 col = C * (sunc * ndl * sh / 3.14159 + skyc * sky * 0.62 + vec3(0.06, 0.055, 0.05));
  if (indoor > 0.5) {               // W7 review: the briefing rooms: their own lights (inverse square, soft), a little bounce, no sun / sky
    vec3 acc = vec3(0.0), amb = vec3(0.0);
    for (int i = 0; i < npl; i++) {
      vec3 Lv = plp[i] - vp; float d = length(Lv); vec3 Ld = Lv / max(d, 1.0);
      float at = 1.0 / (1.0 + (d / 260.0) * (d / 260.0));
      float nd = max(dot(N, Ld), 0.0); if (alphatest > 0.5) nd = nd * 0.7 + 0.25;
      acc += plc[i] * nd * at; amb += plc[i] * 0.035;
    }
    col = C * (acc + amb * (0.6 + 0.4 * N.z));
  }
  // a soft sheen on wet stone and water-dark ground toward the sun
  vec3 V = normalize(eye - vp); vec3 Hh = normalize(V + Ls);
  col += sunc * pow(max(dot(N, Hh), 0.0), 48.0) * 0.035 * sh;
  float dist = length(eye - vp); float fg = (1.0 - exp(-dist / fogd)) * fogmax;
  col = mix(col, fogc, fg);
  float a = (translucent > 0.5) ? A : 1.0;
  if (additive > 0.5) { o = vec4(col * A * 0.45, 1.0); return; }
  o = vec4(col, a);
}"""
VSS = """#version 330
uniform mat4 lvp; in vec3 p; in vec2 uv; out vec2 vuv; void main(){ vuv = uv; gl_Position = lvp * vec4(p, 1.0); }"""
FSS = """#version 330
uniform sampler2D c1; uniform float alphatest; in vec2 vuv; out vec4 o;
void main(){ if (alphatest > 0.5 && texture(c1, vuv).a < 0.45) discard; o = vec4(1.0); }"""
VSW = """#version 330
uniform mat4 mvp; uniform mat4 lvp; in vec3 p; out vec3 vp; out vec4 vl; void main(){ vp = p; vl = lvp * vec4(p, 1.0); gl_Position = mvp * vec4(p, 1.0); }"""
FSW = """#version 330
uniform sampler2D shadow; uniform vec3 eye, sun, sunc, skyc, fogc; uniform float fogd, fogmax; in vec3 vp; in vec4 vl; out vec4 o;
void main(){ vec3 V = normalize(eye - vp); vec3 N = normalize(vec3(0.012 * sin(vp.x * 0.05 + vp.y * 0.021), 0.012 * cos(vp.y * 0.047), 1.0));
  vec3 q = vl.xyz / vl.w * 0.5 + 0.5; float s = 1.0; if (q.x > 0.0 && q.x < 1.0 && q.y > 0.0 && q.y < 1.0) s = (q.z - 0.001 > texture(shadow, q.xy).r) ? 0.35 : 1.0;
  float F = 0.03 + 0.97 * pow(1.0 - max(dot(N, V), 0.0), 5.0);
  vec3 H = normalize(V + normalize(sun)); float sp = pow(max(dot(N, H), 0.0), 300.0) * 4.0 * s;
  vec3 body = vec3(0.035, 0.05, 0.035) * (0.5 + 0.5 * s); vec3 refl = mix(skyc * 0.42, fogc * 0.6, 0.35);
  vec3 col = mix(body, refl, F * 0.85) + sunc * sp * 0.05;
  float dist = length(eye - vp); col = mix(col, fogc, (1.0 - exp(-dist / fogd)) * fogmax); o = vec4(col, 0.9); }"""


def persp(fov, aspect, n=6.0, f=40000.0):
    t = 1.0 / math.tan(math.radians(fov) / 2)
    return np.array([[t / aspect, 0, 0, 0], [0, t, 0, 0], [0, 0, (f + n) / (n - f), 2 * f * n / (n - f)], [0, 0, -1, 0]])


def look(eye, tgt, up=None):
    eye = np.asarray(eye, float); f = np.asarray(tgt, float) - eye; f /= np.linalg.norm(f)
    if up is None: up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.99 else np.array([0, 1.0, 0])
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[0, :3] = r; M[1, :3] = u; M[2, :3] = -f; M[:3, 3] = -M[:3, :3] @ eye
    return M


def ortho(x0, x1, y0, y1, n, f):
    return np.array([[2 / (x1 - x0), 0, 0, -(x1 + x0) / (x1 - x0)], [0, 2 / (y1 - y0), 0, -(y1 + y0) / (y1 - y0)],
                     [0, 0, -2 / (f - n), -(f + n) / (f - n)], [0, 0, 0, 1]])


class Renderer:
    def __init__(self, sc):
        import moderngl
        self.mgl = moderngl
        self.c = moderngl.create_standalone_context()
        self.sc = sc
        self.prog = self.c.program(vertex_shader=VS, fragment_shader=FS)
        self.sprog = self.c.program(vertex_shader=VSS, fragment_shader=FSS)
        self.wprog = self.c.program(vertex_shader=VSW, fragment_shader=FSW)
        self.tex = {}
        self.flat = {}
        self.far = None          # sky_scene(): drawn uncut by range, not in the shadow pass
        self.lights = []         # [(pos, colour)] point lights (indoor shots)
        self.indoor = False

    def texture(self, key, kind='c'):
        """a GL texture for a path / glb key; None -> a flat stand-in"""
        k = (key, kind)
        if k in self.tex: return self.tex[k]
        im = None
        if key and key.startswith('glb:'): im = _GLBTEX.get(key)
        elif key: im = load_image(key)
        if im is None:
            im = Image.new('RGBA', (4, 4), (128, 128, 255, 255) if kind == 'n' else (128, 128, 128, 255) if kind == 'h' else (150, 142, 124, 255))
        im = im.convert('RGBA')
        t = self.c.texture(im.size, 4, im.tobytes()); t.build_mipmaps(); t.repeat_x = t.repeat_y = True
        t.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR); t.anisotropy = 8.0
        self.tex[k] = t
        return t

    def batches(self, centre, rng, top=False):
        """[(rows (n,3,15) f4, material dict)] near centre: world meshes by material, props by texture"""
        out = []
        c = np.asarray(centre, float)
        for mat, rows in self.sc['groups'].items():
            cm = rows[:, :, :2].mean(1)
            sel = np.hypot(cm[:, 0] - c[0], cm[:, 1] - c[1]) < rng
            if not sel.any(): continue
            info = vmat_info(mat)
            if 'mv_fall_' in mat and 'foam' not in mat: info = dict(info, tint=(1.7, 1.75, 1.75))     # aerated white water scatters light
            ground = any(k in mat for k in GROUND_KEYS) or info['blend']
            out.append((rows[sel], dict(info=info, ground=ground, flipv=False, glb=False)))
        if self.far:
            for mat, rows in self.far['groups'].items():
                info = vmat_info(mat)
                out.append((rows, dict(info=info, ground=any(k in mat for k in GROUND_KEYS) or info['blend'], flipv=False, glb=False, far=True)))
        # props, merged per (texture, alpha)
        acc = {}
        for p in self.sc['props'] + (self.far['props'] if self.far else []):
            if not p.get('far') and math.hypot(p['o'][0] - c[0], p['o'][1] - c[1]) > rng: continue
            parts = model_parts(p['model'])
            if not parts: continue
            R = rot_matrix(p['a']); s = np.array(p['s']); o = np.array(p['o'])
            rc = np.array([float(v) for v in p['rc'].split()[:3]]) / 255.0 if p['rc'] else np.ones(3)
            for (P, N, UV, key, alpha, tint) in parts:
                W = (P * s) @ R.T + o; Nw = N @ R.T
                rows = np.concatenate([W, Nw, UV, np.zeros(W.shape[:2] + (4,)), np.broadcast_to(rc * np.array(tint), W.shape[:2] + (3,))], 2).astype('f4')
                acc.setdefault((key, alpha, bool(p.get('far'))), []).append(rows)
        for (key, alpha, far), lst in acc.items():
            info = dict(layers=[dict(c=key, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)], alpha=alpha, translucent=False, overlay=None,
                        tint=(1, 1, 1), name=key or 'flat', blend=False)
            out.append((np.concatenate(lst), dict(info=info, ground=False, flipv=False, glb=bool(key and key.startswith('glb:')), prop=True, far=far)))
        return out

    def draw(self, eye, tgt, fov, W, H, ss=2, rng=7000.0, ortho_box=None, fogd=7000.0, fogmax=0.55, shadow_r=None):
        mgl = self.mgl; c = self.c
        centre = tgt if ortho_box is None else ((ortho_box[0] + ortho_box[2]) / 2, (ortho_box[1] + ortho_box[3]) / 2)
        B = self.batches((np.asarray(eye[:2]) + np.asarray(tgt[:2])) / 2 if ortho_box is None else centre, rng)
        # vertex buffers
        vaos = []
        for rows, md in B:
            V = rows.reshape(-1, 15)
            vb = c.buffer(V.astype('f4').tobytes())
            vaos.append((vb, c.vertex_array(self.prog, [(vb, '3f 3f 2f 4f 3f', 'p', 'n', 'uv', 'bp', 'ti')]),
                         c.vertex_array(self.sprog, [(vb, '3f 12x 2f 28x', 'p', 'uv')]), md, len(V)))
        # sun shadow map around the view
        sr = shadow_r or (rng * 0.75)
        sc_c = np.array([centre[0], centre[1], gz(centre[0], centre[1])])
        Lv = look(sc_c + SUN * 12000.0, sc_c, up=np.array([0, 0, 1.0]))
        Lp = ortho(-sr, sr, -sr, sr, 100.0, 30000.0)
        lvp = Lp @ Lv
        SM = 4096
        sdepth = c.depth_texture((SM, SM)); sfbo = c.framebuffer(depth_attachment=sdepth)
        sfbo.use(); sfbo.clear(depth=1.0); c.enable(mgl.DEPTH_TEST); c.disable(mgl.CULL_FACE)
        self.sprog['lvp'].write(lvp.T.astype('f4').tobytes()); self.sprog['c1'].value = 0
        for vb, va, sva, md, n in vaos:
            info = md['info']
            if info.get('translucent') or 'mv_fall_' in info.get('name', '') or md.get('far'): continue
            self.texture(info['layers'][0]['c'] if info['layers'] else None).use(0)
            self.sprog['alphatest'].value = 1.0 if info.get('alpha') else 0.0
            sva.render(mgl.TRIANGLES)
        # main pass
        Wp, Hp = W * ss, H * ss
        fbo = c.framebuffer(color_attachments=[c.renderbuffer((Wp, Hp), 4, dtype='f4')], depth_attachment=c.depth_renderbuffer((Wp, Hp)))
        fbo.use(); fbo.clear(0, 0, 0, 0.0, depth=1.0); c.enable(mgl.DEPTH_TEST); c.disable(mgl.CULL_FACE)
        if ortho_box is None:
            M = persp(fov, W / H) @ look(eye, tgt)
        else:
            x0, y0, x1, y1 = ortho_box
            M = ortho(x0 - centre[0], x1 - centre[0], y0 - centre[1], y1 - centre[1], 100.0, 20000.0) @ look((centre[0], centre[1], 9000.0), (centre[0], centre[1], 0.0), up=np.array([0, 1.0, 0]))
        pr = self.prog
        pr['mvp'].write(M.T.astype('f4').tobytes()); pr['lvp'].write(lvp.T.astype('f4').tobytes())
        for k, v in (('eye', tuple(float(x) for x in (eye if ortho_box is None else (centre[0], centre[1], 9000.0)))), ('sun', tuple(SUN)), ('sunc', tuple(SUN_COL)),
                     ('skyc', tuple(SKY_COL)), ('fogc', tuple(FOG_COL ** 2.2 * 1.6))):
            pr[k].value = v
        pr['fogd'].value = float(fogd); pr['fogmax'].value = float(fogmax) if ortho_box is None else 0.0
        pr['indoor'].value = 1.0 if self.indoor else 0.0
        lp = np.zeros((4, 3), 'f4'); lc = np.zeros((4, 3), 'f4')
        for i, (p_, c_) in enumerate(self.lights[:4]): lp[i] = p_; lc[i] = c_
        pr['npl'].value = min(len(self.lights), 4); pr['plp'].write(lp.tobytes()); pr['plc'].write(lc.tobytes())
        units = ['c1', 'n1', 'h1', 'c2', 'n2', 'h2', 'c3', 'n3', 'h3', 'ov', 'shadow']
        for i, u in enumerate(units): pr[u].value = i
        sdepth.use(10)
        order = sorted(vaos, key=lambda t: (t[3]['info'].get('translucent', False) or 'mv_fall_' in t[3]['info'].get('name', ''),))
        for vb, va, sva, md, n in order:
            info = md['info']
            tr = info.get('translucent', False) or 'mv_fall_' in info.get('name', '')
            if tr:
                c.enable(mgl.BLEND)
                c.blend_func = (mgl.ONE, mgl.ONE, mgl.ONE, mgl.ONE) if info.get('additive') else (mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA, mgl.ONE, mgl.ONE)   # coverage stays 1 (the sky goes only where nothing was drawn)
                c.depth_mask = False if info.get('additive') else True
            else:
                c.disable(mgl.BLEND); c.depth_mask = True
            lay = info['layers'] or [dict(c=None, n=None, h=None, scale=1.0, rot=0.0, soft=0.2, bri=1.0)]
            for li in range(3):
                l_ = lay[min(li, len(lay) - 1)]
                self.texture(l_['c'], 'c').use(li * 3); self.texture(l_.get('n'), 'n').use(li * 3 + 1); self.texture(l_.get('h'), 'h').use(li * 3 + 2)
                pr['xf%d' % (li + 1)].value = (float(l_.get('scale', 1.0)), float(l_.get('rot', 0.0)), float(l_.get('soft', 0.2)), float(l_.get('bri', 1.0)))
            ov = info.get('overlay')
            self.texture(ov['c'] if ov else None).use(9)
            pr['xfo'].value = (float(ov['scale']), float(ov['rot']), 0.0, 1.0) if ov else (1.0, 0.0, 0.0, 1.0)
            pr['ovon'].value = 1.0 if ov else 0.0
            pr['nl'].value = len(lay) if md['ground'] else 1
            pr['alphatest'].value = 1.0 if info.get('alpha') else 0.0
            pr['translucent'].value = 1.0 if tr else 0.0
            pr['additive'].value = 1.0 if info.get('additive') else 0.0
            pr['hasn'].value = 1.0 if (lay[0].get('n')) else 0.0
            pr['ground'].value = 1.0 if md['ground'] else 0.0
            pr['tint'].value = tuple(float(v) for v in info.get('tint', (1, 1, 1)))
            va.render(mgl.TRIANGLES)
        c.disable(mgl.BLEND); c.depth_mask = True
        # water
        Wt = self.sc['water']
        if self.far is not None and len(self.far['water']): Wt = np.concatenate([Wt, self.far['water']]) if len(Wt) else self.far['water']
        if len(Wt):
            cm = Wt[:, :, :2].mean(1)
            sel = (np.hypot(cm[:, 0] - centre[0], cm[:, 1] - centre[1]) < rng) | (np.abs(cm[:, 0]) > 7488.0) | (np.abs(cm[:, 1]) > 6464.0)
            if sel.any():
                wb = c.buffer(Wt[sel].reshape(-1, 3).astype('f4').tobytes()); wv = c.vertex_array(self.wprog, [(wb, '3f', 'p')])
                wp = self.wprog
                wp['mvp'].write(M.T.astype('f4').tobytes()); wp['lvp'].write(lvp.T.astype('f4').tobytes())
                wp['eye'].value = pr['eye'].value; wp['sun'].value = tuple(SUN); wp['sunc'].value = tuple(SUN_COL); wp['skyc'].value = tuple(SKY_COL)
                wp['fogc'].value = tuple(FOG_COL ** 2.2 * 1.6); wp['fogd'].value = float(fogd); wp['fogmax'].value = pr['fogmax'].value; wp['shadow'].value = 10
                c.enable(mgl.BLEND); c.blend_func = (mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA, mgl.ONE, mgl.ONE)
                wv.render(mgl.TRIANGLES); c.disable(mgl.BLEND)
                wv.release(); wb.release()
        raw = np.frombuffer(fbo.read(components=4, dtype='f4'), np.float32).reshape(Hp, Wp, 4)[::-1].copy()
        for vb, va, sva, md, n in vaos: va.release(); sva.release(); vb.release()
        fbo.release(); sfbo.release(); sdepth.release()
        return raw


def tonemap(raw, sky=True, horizon=None):
    """ACES fit, the haze sky behind, a light grade; returns RGB uint8 at the raw size"""
    rgb = raw[..., :3]; a = np.clip(raw[..., 3:4], 0, 1)
    if sky:
        H = rgb.shape[0]
        yy = np.linspace(0, 1, H)[:, None, None]
        top = np.array([0.42, 0.52, 0.62]); hor = FOG_COL ** 2.2 * 1.6
        skyc = top * (1 - yy) ** 1.4 + hor * (1 - (1 - yy) ** 1.4)
        rgb = rgb * a + skyc * (1 - a)
    x = rgb * 0.9
    y = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14)
    y = np.clip(y, 0, 1) ** (1 / 2.2)
    y = y * np.array([1.03, 1.0, 0.95])                     # warm film grade
    return (np.clip(y, 0, 1) * 255).astype(np.uint8)


def shot(R, name, out_dir, W=1920, H=1080, ss=2):
    s = SHOTS[name]
    if bool(s.get('lobby')) != R.indoor:
        raise SystemExit('mv_shots: %s needs the %s scene' % (name, 'lobby' if s.get('lobby') else 'main'))
    ex, ey, ez = s['eye']; tx, ty, tz = s['tgt']
    eye = np.array([ex, ey, ez]); tgt = np.array([tx, ty, tz])
    t0 = time.time()
    raw = R.draw(eye, tgt, s['fov'], W, H, ss=ss, rng=s.get('rng', 6500.0))
    img = Image.fromarray(tonemap(raw, sky=not s.get('lobby'))).resize((W, H), Image.LANCZOS)
    p = os.path.join(out_dir, 'shot_%s.png' % name); img.save(p)
    print('shot %s: %s (%.0f s)' % (name, p, time.time() - t0), flush=True)
    return p


def top(R, out_png, px=2048, box=(-6400.0, -6400.0, 6400.0, 6400.0)):
    """orthographic top-down render of the box, north up (the radar square); returns the RGB image"""
    raw = R.draw((0, 0, 9000), (0, 0, 0), 60.0, px, px, ss=1, rng=12000.0, ortho_box=box, shadow_r=9200.0)
    img = Image.fromarray(tonemap(raw, sky=False))
    img.save(out_png)
    return img



# ================================================================ top-down buffers (the radar's structures)
VST = """#version 330
uniform mat4 mvp; in vec3 p; in vec3 n; in vec3 c; out vec3 vn; out vec3 vc; out float vz;
void main(){ vn = n; vc = c; vz = p.z; gl_Position = mvp * vec4(p, 1.0); }"""
FST = """#version 330
in vec3 vn; in vec3 vc; in float vz; layout(location = 0) out vec4 o0; layout(location = 1) out vec4 o1;
void main(){ vec3 N = normalize(vn); if (N.z < 0.0) N = -N; o0 = vec4(vc, 1.0); o1 = vec4(vz, N); }"""


def top_buffers(T, C, box, W, H):
    """orthographic top-down raster (GPU) of triangles T (n,3,3) with colours C (n,3, 0..1) over box (x0, y0, x1, y1), north up:
    (rgb (H,W,3), z of the top surface (H,W), normal (H,W,3), covered (H,W) bool). Row 0 = north."""
    import moderngl
    c = moderngl.create_standalone_context()
    n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); nl = np.linalg.norm(n, axis=1); ok = nl > 1e-9
    T = T[ok]; C = C[ok]; n = n[ok] / nl[ok][:, None]
    V = np.concatenate([T.reshape(-1, 3), np.repeat(n, 3, 0), np.repeat(C, 3, 0)], 1).astype('f4')
    prog = c.program(vertex_shader=VST, fragment_shader=FST)
    vb = c.buffer(V.tobytes()); va = c.vertex_array(prog, [(vb, '3f 3f 3f', 'p', 'n', 'c')])
    x0, y0, x1, y1 = box
    M = ortho(x0, x1, y0, y1, -20000.0, 20000.0)          # world as eye space looking down -z: NDC depth = -z / 20000, the highest surface nearest
    prog['mvp'].write(M.T.astype('f4').tobytes())
    a0 = c.renderbuffer((W, H), 4, dtype='f4'); a1 = c.renderbuffer((W, H), 4, dtype='f4')
    fbo = c.framebuffer(color_attachments=[a0, a1], depth_attachment=c.depth_renderbuffer((W, H)))
    fbo.use(); fbo.clear(0, 0, 0, 0, depth=1.0); c.enable(moderngl.DEPTH_TEST); c.disable(moderngl.CULL_FACE)
    va.render(moderngl.TRIANGLES)
    r0 = np.frombuffer(fbo.read(components=4, dtype='f4', attachment=0), np.float32).reshape(H, W, 4)[::-1]
    r1 = np.frombuffer(fbo.read(components=4, dtype='f4', attachment=1), np.float32).reshape(H, W, 4)[::-1]
    va.release(); vb.release(); fbo.release(); c.release()
    return r0[..., :3].copy(), r1[..., 0].copy(), r1[..., 1:4].copy(), r0[..., 3] > 0.5

if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2:
        print(__doc__); sys.exit(2)
    sc = load_scene(a[1])
    if a[0] == 'export':
        names = a[2:] or list(SHOTS)
        need = set()
        far = sky_scene(a[1]); lob = load_scene(a[1], 'lobby')
        if far: need |= set(stock_wanted(dict(props=far['props']), (0.0, 0.0), 1e9))
        for n in names:
            s = SHOTS[n]
            need |= set(stock_wanted(lob if s.get('lobby') else sc, ((s['eye'][0] + s['tgt'][0]) / 2, (s['eye'][1] + s['tgt'][1]) / 2), s.get('rng', 6500.0)))
        print('%d stock models to export' % len(need), flush=True)
        export_stock(sorted(need))
    elif a[0] == 'shots':
        os.makedirs(a[2], exist_ok=True)
        names = a[3:] or list(SHOTS)
        out_ = [n for n in names if not SHOTS[n].get('lobby')]; in_ = [n for n in names if SHOTS[n].get('lobby')]
        if out_:
            R = Renderer(sc); R.far = sky_scene(a[1])
            print('3D skybox: %s' % ('%d props, %d materials' % (len(R.far['props']), len(R.far['groups'])) if R.far else 'none'), flush=True)
            for n in out_: shot(R, n, a[2])
        if in_:
            lob = load_scene(a[1], 'lobby')
            R = Renderer(lob); R.indoor = True
            for n in in_:
                s = SHOTS[n]; c = np.array(s['eye'][:2])
                ls = [q for q in lob['lights'] if (q['o'][1] > 0) == (s['eye'][1] > 0)][:4]      # this room's own (no light through the separator)
                R.lights = [(q['o'], np.array(q['col']) / 255.0 * q['lm'] / 1800.0) for q in ls]
                shot(R, n, a[2])
    elif a[0] == 'top':
        R = Renderer(sc)
        top(R, a[2], int(a[3]) if len(a) > 3 else 2048)
    else:
        print(__doc__); sys.exit(2)
