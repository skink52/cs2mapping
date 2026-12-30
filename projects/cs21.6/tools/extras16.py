"""What de_aztec needs and the first three maps did not: water, grass sprites, jungle plants, rain, thunder. convert_map.py calls it for every map; a map
without such entities gets nothing.

  water    func_water brushes and world water ('!' faces that look up): closed volumes in one func_water, stock Aztec water on top (it carries
           mapbuilder.water, so players wade in it), nodraw round the rest
  grass    env_sprite with a .spr: two crossed upright cards of its size, drawn from both sides (1.6 turned one card to the viewer)
  plants   cycler_sprite with an .mdl: its triangles as a mesh, not solid (nor were they in 1.6)
  rain     env_rain: rain round each viewer (particles/cs16/rain.vpcf, from mg_trenchwarfare's p_rain.py) and the rain.wav loops where 1.6 had them
  thunder  trigger_multiple -> multi_manager -> ambient_generic: the clap for everybody, once in `wait` seconds
AI-generated (Claude) for skink52. Nothing from the 1.6 install goes into the repo.
"""
import json, math, os, struct, sys, wave
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, 'goldsrc'))
from meshlib import Face, polymesh, mapmesh, entity
import textures as TX
from mdl import MDL

WATER = 'materials/de_aztec/hr_aztec/hr_aztec_water_shallow.vmat'
NODRAW = 'materials/tools/toolsnodraw.vmat'


def is_water(name): return name.startswith('!')


def _mesh(faces, physics, group, shadows=False, bake=True):
    P = np.array([p for f in faces for p in f.loop]); o = tuple(np.round((P.min(0) + P.max(0)) / 2))
    m = mapmesh(polymesh(faces, o, islands=False), o, physics=physics, group=group, castshadows=shadows, bakelighting=bake); m['visexclude'] = 1
    return m


def prism(loop, z0):
    """closed volume under a horizontal face (loop CCW from above) down to z0"""
    top = [tuple(map(float, p)) for p in loop]; bot = [(p[0], p[1], float(z0)) for p in top]; n = len(top)
    F = [Face(top, WATER, [(p[0] / 256, p[1] / 256) for p in top]), Face(bot[::-1], NODRAW)]
    return F + [Face([top[i], bot[i], bot[(i + 1) % n], top[(i + 1) % n]], NODRAW) for i in range(n)]


def water(b, off, group):
    """[func_water entity] or []"""
    vols = []
    for e in b.entities[1:]:
        if e.get('classname') == 'func_water' and e.get('model', '').startswith('*'):
            m = b.models[int(e['model'][1:])]; lo, hi = np.array(m['mins'], float) + 1, np.array(m['maxs'], float) - 1      # model bounds are 1 u wider
            vols.append(([(lo[0], lo[1], hi[2]), (hi[0], lo[1], hi[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])], lo[2]))
    f0 = b.models[0]['firstface']
    for fi in range(f0, f0 + b.models[0]['numfaces']):
        if not is_water(b.textures[b.texinfo[b.faces[fi]['texinfo']]['miptex']][0]) or b.face_normal(fi)[2] < .9: continue
        V = b.face_verts(fi)[::-1]; c = V.mean(0)
        z = next((float(l['mins'][2]) for l in b.leaves if l['contents'] == -3 and abs(l['maxs'][2] - c[2]) < 4 and l['mins'][0] - 1 <= c[0] <= l['maxs'][0] + 1 and l['mins'][1] - 1 <= c[1] <= l['maxs'][1] + 1), c[2] - 8)
        vols.append(([tuple(p) for p in V], z))
    if not vols: return []
    kids = [_mesh(prism([np.array(p) + off for p in l], z + off[2]), 'default', group, bake=False) for l, z in vols]
    return [entity('func_water', np.mean([k['origin'] for k in kids], axis=0), props={}, kids=kids, group=group)]


# ---------------------------------------------------------------- pictures
def cutout(out, name, rgba, scale=2):
    """alpha-tested two-sided material from an RGBA picture; returns its path"""
    a = rgba[..., 3]; src = rgba[..., :3].astype(np.float32)
    if (a == 0).any() and (a > 0).any():
        from scipy import ndimage
        i = ndimage.distance_transform_edt(a == 0, return_distances=False, return_indices=True); src = src[i[0], i[1]]
    d = os.path.join(out, TX.MAT_DIR); os.makedirs(d, exist_ok=True); w, h = [min(1024, TX.pow2(s * scale)) for s in (a.shape[1], a.shape[0])]
    Image.fromarray(src.astype(np.uint8), 'RGB').resize((w, h), Image.BICUBIC).save(os.path.join(d, name + '_color.png'))
    Image.fromarray(a, 'L').resize((w, h), Image.BILINEAR).save(os.path.join(d, name + '_trans.png'))
    q = '%s/%s' % (TX.MAT_DIR, name)
    open(os.path.join(out, q + '.vmat'), 'w', newline='\n').write('\n'.join(['// CS 1.6 picture %s' % name, 'Layer0', '{', '\tshader "csgo_complex.vfx"', '\tF_ALPHA_TEST 1', '\tF_RENDER_BACKFACES 1',
        '\tTextureTranslucency "%s_trans.png"' % q, '\tg_flAlphaTestReference "0.400"', '\tTextureColor "%s_color.png"' % q, '\tTextureNormal "materials/default/default_normal.tga"',
        '\tTextureRoughness "[0.960000 0.960000 0.960000 0.000000]"', '\tTextureMetalness "materials/default/default_metal.tga"', '}', '']))
    return q + '.vmat'


def sprite(path):
    """(rgba, width, height, left, top) of a sprite's first frame"""
    d = open(path, 'rb').read(); assert d[:4] == b'IDSP'; fmt = struct.unpack_from('<i', d, 12)[0]; n = struct.unpack_from('<h', d, 40)[0]
    pal = np.frombuffer(d, np.uint8, n * 3, 42).reshape(n, 3); p = 42 + n * 3; p += 4
    x, y, w, h = struct.unpack_from('<4i', d, p); idx = np.frombuffer(d, np.uint8, w * h, p + 16).reshape(h, w)
    rgba = np.zeros((h, w, 4), np.uint8); rgba[..., :3] = pal[idx]; rgba[..., 3] = 255
    if fmt == 3: rgba[idx == 255, 3] = 0             # alpha-test sprite: the last colour is a hole
    if fmt == 2: rgba[..., :3] = pal[-1]; rgba[..., 3] = idx
    return rgba, w, h, x, y


def grass(b, off, dirs, out, group):
    faces, done, n = [], {}, 0
    for e in b.entities[1:]:
        if e.get('classname') != 'env_sprite' or not e.get('model', '').endswith('.spr'): continue
        if e.get('targetname') and not int(e.get('spawnflags', '0')) & 1: continue
        m = e['model']
        if m not in done:
            f = next((os.path.join(x, m) for x in dirs if os.path.exists(os.path.join(x, m))), None)
            if not f: print('WARNING sprite missing', m); done[m] = None
            else: q = sprite(f); done[m] = (cutout(out, 'spr_' + TX.safe(os.path.basename(m)[:-4]), q[0]),) + q[1:]
        if not done[m]: continue
        mat, w, h, x, y = done[m]; s = float(e.get('scale', '1') or 1); o = np.array([float(v) for v in e['origin'].split()]) + off
        z1, z0 = y * s, (y - h) * s; r = w * s / 2; a0 = math.radians((n * 47) % 90)              # each clump turned a little: no rows of crosses
        for a in (a0, a0 + math.pi / 2):
            c, t = math.cos(a) * r, math.sin(a) * r; faces.append(Face([tuple(o + (-c, -t, z0)), tuple(o + (c, t, z0)), tuple(o + (c, t, z1)), tuple(o + (-c, -t, z1))], mat, [(0, 1), (1, 1), (1, 0), (0, 0)]))
        n += 1
    return _brushes(faces, group), n


def plants(b, off, dirs, out, group):
    faces, done, n = [], {}, 0
    for e in b.entities[1:]:
        if e.get('classname') not in ('cycler_sprite', 'cycler', 'env_model') or not e.get('model', '').endswith('.mdl'): continue
        m = e['model']
        if m not in done:
            f = next((os.path.join(x, m) for x in dirs if os.path.exists(os.path.join(x, m))), None)
            if not f: print('WARNING model missing', m); done[m] = None; continue
            M = MDL(f); M.pose(0, 0); T = []; mats = []
            for i, t in enumerate(M.textures):
                rgba = np.zeros((t['h'], t['w'], 4), np.uint8); rgba[..., :3] = t['pal'][t['pix']]; rgba[..., 3] = 255
                if t['flags'] & 64: rgba[t['pix'] == 255, 3] = 0
                mats.append(cutout(out, 'mdl_%s_%d' % (TX.safe(os.path.basename(m)[:-4]), i), rgba))
            for bp in M.bodyparts:
                g = bp['models'][0]; P = np.array([M.R[k] @ v + M.T[k] for k, v in zip(g['vbone'], g['verts'])])
                for me in g['meshes']:
                    k = M.skinref[me['skin']] if M.skinref else me['skin']; tx = M.textures[k]
                    for tri in me['tris']: T.append((mats[k], [(P[q[0]], (q[2] / tx['w'], q[3] / tx['h'])) for q in tri][::-1]))
            done[m] = T; print('plant %s: %d triangles, %d textures, flags %s' % (m, len(T), len(mats), [t['flags'] for t in M.textures]))
        if not done[m]: continue
        o = np.array([float(v) for v in e['origin'].split()]) + off; a = math.radians(float(e.get('angles', '0 0 0').split()[1])); c, s = math.cos(a), math.sin(a)
        for mat, tri in done[m]:
            L = [tuple(o + (p[0] * c - p[1] * s, p[0] * s + p[1] * c, p[2])) for p, _ in tri]
            if np.linalg.norm(np.cross(np.subtract(L[1], L[0]), np.subtract(L[2], L[0]))) > 1e-3: faces.append(Face(L, mat, [uv for _, uv in tri]))
        n += 1
    return _brushes(faces, group), n


def _brushes(faces, group):
    """not solid, light from the probes; one func_brush per 1024 cell"""
    G = {}
    for f in faces: c = np.mean(f.loop, axis=0); G.setdefault((int(c[0] // 1024), int(c[1] // 1024)), []).append(f)
    out = []
    for k in sorted(G):
        P = np.array([p for f in G[k] for p in f.loop]); o = tuple(np.round((P.min(0) + P.max(0)) / 2)); md = polymesh(G[k], o, islands=True)
        if md is None: continue
        m = mapmesh(md, o, physics='none', group=group, castshadows=True); m['visexclude'] = 1
        out.append(entity('func_brush', o, props={'targetname': '', 'Solidity': '1', 'spawnflags': '2', 'renderamt': '255', 'rendercolor': '255 255 255', 'disableshadows': '0', 'StartDisabled': '0'}, kids=[m], group=group))
    return out


# ---------------------------------------------------------------- weather
def loop_wav(src, dst):
    """mono 16-bit 44.1 kHz with loop markers over the whole file"""
    import sounds16 as S
    S.convert(src, dst); d = open(dst, 'rb').read(); n = struct.unpack_from('<I', d, 40)[0] // 2
    cue = struct.pack('<I', 1) + struct.pack('<II4sIII', 1, 0, b'data', 0, 0, 0); smpl = struct.pack('<9I', 0, 0, int(1e9 / 44100), 60, 0, 0, 0, 1, 0) + struct.pack('<6I', 1, 0, 0, n - 1, 0, 0)
    d += b'cue ' + struct.pack('<I', len(cue)) + cue + b'smpl' + struct.pack('<I', len(smpl)) + smpl
    open(dst, 'wb').write(d[:4] + struct.pack('<I', len(d) - 8) + d[8:])


def weather(b, off, dirs, out, key, tsp, group):
    """rain, its sound and the thunder; writes particles/cs16, sounds/cs16/ambience and _gen/ambient_events.json (put into the addon's sound events by put_events)"""
    E = [e for e in b.entities[1:]]; add = []; ev = {}
    if not any(e.get('classname') == 'env_rain' for e in E): return add, ev
    find = lambda rel: next((os.path.join(x, 'sound', rel) for x in dirs if os.path.exists(os.path.join(x, 'sound', rel))), None)
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'trenchwarfare-cs2', 'tools')); import p_rain as R
    R.DEEP = float(b.models[0]['mins'][2]) - 400.0; os.makedirs(os.path.join(out, 'particles/cs16'), exist_ok=True)                     # no depth lock: the trace decides
    defs = {'rain': R.rain(8, 300, 1100, 700, 850, .6, (60, 240), (.4, .9), (.4, .7), (.05, .08), ['particles/cs16/rain_far.vpcf', R.SPLASH], 48), 'rain_far': R.rain(280, 900, 1400, 1000, 900, .7, (40, 420), (.7, 1.4), (.2, .4), (.06, .1), [], 64)}
    for n, d in defs.items(): open(os.path.join(out, 'particles/cs16', n + '.vpcf'), 'w', encoding='utf-8', newline='\n').write(R.dumps(R.KV3(R.HDR, d)))
    add.append(entity('info_particle_system', (tsp[0], tsp[1], tsp[2] + 128), props={'targetname': 'cs16_rain', 'effect_name': 'particles/cs16/rain.vpcf', 'start_active': '1'}, group=group))
    amb = [e for e in E if e.get('classname') == 'ambient_generic']; by = {e.get('targetname'): e for e in amb if e.get('targetname')}
    snd = lambda name, p, start: entity('point_soundevent', p, props={'targetname': 'cs16_amb_' + name, 'soundName': 'cs16.amb_' + name.split('_')[0], 'sourceEntityName': '', 'startOnSpawn': start, 'toLocalPlayer': '0', 'stopOnNew': '0', 'saveAndRestore': '0'}, group=group)
    src = find('ambience/rain.wav'); k = 0
    for e in amb:
        if e.get('message') == 'ambience/rain.wav' and src: k += 1; add.append(snd('rain_%d' % k, np.array([float(v) for v in e['origin'].split()]) + off, '1'))
    if k:
        loop_wav(src, os.path.join(out, 'sounds/cs16/ambience/rain.wav'))
        ev['cs16.amb_rain'] = {'type': 'csgo_mega', 'volume': .3, 'pitch': 1.0, 'use_distance_volume_mapping_curve': True, 'distance_volume_mapping_curve': [[0., 1., 0., 0., 2., 3.], [900., .8, 0., 0., 2., 3.], [2600., 0., 0., 0., 2., 3.]], 'vsnd_files_track_01': ['sounds/cs16/ambience/rain.vsnd']}
    clap = find('ambience/thunder_clap.wav'); from meshlib import box_faces
    for e in E:
        if e.get('classname') != 'trigger_multiple' or not clap: continue
        mm = next((x for x in E if x.get('classname') == 'multi_manager' and x.get('targetname') == e.get('target')), None)
        hit = [(k2, float(v)) for k2, v in (mm or {}).items() if k2 in by and by[k2].get('message') == 'ambience/thunder_clap.wav']
        if not hit: continue
        m = b.models[int(e['model'][1:])]; lo, hi = np.array(m['mins'], float) + off, np.array(m['maxs'], float) + off
        t = _mesh(box_faces(*lo, *hi, 'materials/tools/toolstrigger.vmat'), 'default', group, bake=False)
        add.append(entity('trigger_multiple', t['origin'], props={'targetname': '', 'spawnflags': '1', 'wait': e.get('wait', '45'), 'StartDisabled': '0'}, kids=[t], conns=[('OnTrigger', 'cs16_amb_thunder', 'StartSound', '', dt) for _, dt in hit], group=group))
        if 'cs16.amb_thunder' not in ev:
            import sounds16 as S
            S.convert(clap, os.path.join(out, 'sounds/cs16/ambience/thunder_clap.wav')); p = np.array([float(v) for v in by[hit[0][0]]['origin'].split()]) + off; add.append(snd('thunder', p + (0, 0, 600), '0'))
            ev['cs16.amb_thunder'] = {'type': 'csgo_mega', 'volume': .8, 'pitch': 1.0, 'use_distance_volume_mapping_curve': True, 'distance_volume_mapping_curve': [[0., 1., 0., 0., 2., 3.], [9000., .8, 0., 0., 2., 3.]], 'vsnd_files_track_01': ['sounds/cs16/ambience/thunder_clap.vsnd']}
    return add, ev


def put_events(out, ev):
    """the events into the addon's soundevents_addon.vsndevts, in a block of their own"""
    import re, kv3bin
    p = os.path.join(out, 'soundevents/soundevents_addon.vsndevts')
    if not ev or not os.path.exists(p): return
    t = open(p, encoding='utf-8').read(); t = re.sub(r'\n\t// ---- cs16 ambience \(generated\) ----.*?// ---- end cs16 ambience ----\n', '\n', t, flags=re.S)
    body = kv3bin.to_kv3_text(ev, header=False); body = body[body.index('{') + 1:body.rindex('}')]; i = t.index('\n{') + 2
    open(p, 'w', encoding='utf-8', newline='\n').write(t[:i] + '\n\t// ---- cs16 ambience (generated) ----' + body.rstrip() + '\n\t// ---- end cs16 ambience ----\n' + t[i:])
