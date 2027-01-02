"""The four launchers as CS2 weapons (docs/LAUNCHER_HANDS.md): mesh on the stock gun's bones, one small hull, vmdl, material, weapons.vdata.
usage: python handheld.py [cf_at_w ...] [--out DIR] [--stock DIR] [--size 2048] [--no-maps]
       python handheld.py --vdata <weapons.vdata> <new file>      only the four launchers' entries of a finished file (with the torch and the own guns in it), nothing else
--stock: the four stock guns and scripts/weapons.vdata as Source 2 Viewer writes them (weapons/models/<gun>/...). Valve's files: neither they nor what
         is made from them goes into git. After a CS2 update extract them again and run this again: the addon's weapons.vdata replaces the whole file.
The round is a mesh of its own (body group `round`: loaded, empty) with its own material `<name>_round.vmat`. That material reads the rounds in the clip, so the tube is empty in the very
picture in which the holder's own game fires, for them and for everybody who watches; no script, no wait for the server (LOADED below). For a server that does not take our weapons.vdata there are two
fixed models beside it, `<name>_hand_loaded.vmdl` and `<name>_hand_empty.vmdl` (src/45_launcher.js laBare). What a new launcher must bring for this: `need()`.
The stock gun is silenced here: no shot sound, no tracer, no bullet mark, and muzzle flash and shell case happen FAR below the map: CS2's own firing clips play them and an addon cannot change those clips, but it says where they are.
--out:   a content addon folder. Beside it a compile_list.txt and handheld.json (numbers) are written.
Needs the baked atlas (core.py, AA_CACHE); the material is the same file as the rack and pick-up models' (build.py). numpy, scipy, Pillow.
AI-generated (Claude) for skink52."""
import os, re, sys, json, shutil
import numpy as np
if os.name == 'nt': import types; sys.modules.setdefault('fcntl', types.SimpleNamespace(LOCK_EX=2, LOCK_NB=4, LOCK_UN=8, flock=lambda f, op: None))          # launchers/kit.py locks its bake places with it; Windows has none
import build
HERE = os.path.dirname(os.path.abspath(__file__)); NEW = os.path.exists(os.path.join(HERE, 'launchers', 'kit.py'))          # the launchers of January 2027 (models/aa/launchers/); without them the first ones
if NEW:
    sys.path.append(os.path.join(HERE, 'launchers')); import kit; sys.path.append(kit.LIB); import export          # behind our own folder: both have a bake.py
else:
    import core, tubes, bake, gunkit as G
    from models import MODELS

sys.path.append(os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', 'tools', 'weapons')))
import dmxmodel, dmx, fbxmesh
if NEW: sys.path.insert(0, kit.LIB); sys.modules.pop("material", None)          # tools/weapons has a material.py too

STOCK = os.environ.get('CF_STOCK', 'D:/work/warfare3/models/hands/stock'); OUT = 'D:/work/warfare3/models/aa_hand/addon'
FINE = 1.5          # share of the round parts' sides: these are seen from 12 u, the rack models from 60
# gun: the stock weapon whose hands and clips are used; move: our origin in the frame of its bone weapon_offset; muz: m_vecMuzzlePos0 (view frame, idle)
# back: weapon_holster_center in the gun frame, the point that lies on the back when the weapon is put away (stock: near the grip, so a long tube would stand over the head)
GUNS = {
    'cf_at_w': dict(gun='ump45', file='weapon_smg_ump45', cls='weapon_ump45', move=(-2.81, 0.19, -3.33), muz=(32.69, -5.13, -2.02), back=(-6.0, 0.15, -0.95)),
    'cf_at_e': dict(gun='mp9', file='weapon_smg_mp9', cls='weapon_mp9', move=(2.71, 0.19, -4.56), muz=(26.06, -4.78, -0.88), back=(-9.0, 0.16, -1.36)),
    'cf_aa_msl_w': dict(gun='xm1014', file='weapon_shot_xm1014', cls='weapon_xm1014', move=(-3.29, 0.19, -3.79), muz=(34.69, -4.28, -2.22), back=(-21.0, 0.18, -1.45)),
    'cf_aa_msl_e': dict(gun='sg556', file='weapon_rif_sg556', cls='weapon_sg556', move=(-3.36, 0.19, -3.08), muz=(32.16, -5.09, -1.49), back=(-21.0, 0.16, -0.75))}
# where the round's picture is read: 0 = its own half, .5 = the other half, which is see-through. AT: rounds in the clip 1 = loaded, 0 = fired. AA: 0 = no lock, 1 = lock (both loaded), 2 = fired: the script sets it
# (CONFIG.LAUNCHER.FIRED). Seen in CS2 on 1 Jan 2027, in the hand and on others: $ent_ammo changes with the clip, g_vTexCoordOffset follows it, g_flAlphaTestReference does not
LOADED = {'at': 'return float2($ent_ammo>0 ? 0 : .5,0);', 'aa': 'return float2($ent_ammo>1.5 ? .5 : 0,0);'}
FAR = (0.0, 0.0, -4000.0)          # where the stock clips put their flash, smoke and shell case
HOLE = lambda u, v: (u, v)          # the picture is read at uv * scale + offset, v from the top: with scale 0 everything reads the offset. Seen in CS2 on 2 Jan 2027 (a cube of the test model went with the clip)
SILENT = 'cf.none'                 # tools/cf_sounds.py: an event nobody hears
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
def need(name):
    """what a launcher model must bring: parts `tube` (loaded) and `empty` (fired) made of the SAME charts (one atlas, same order), same origin and grips; every face that belongs to the round, its seal or cap is there
    only in `tube`, every face of the bare bore only in `empty`. Nothing else may differ. Then split() finds the round by itself"""
    a, b = mesh(name), mesh(name, 'empty'); assert [c['mat'] for c in a.charts] == [c['mat'] for c in b.charts], name + ': loaded and fired do not share their charts'; return a, b


def split(a, b):
    """(body, round): the faces of the fired tube and all it has in common with the loaded one; the faces only the loaded one has. As one vertex list with two face lists and the texture owner of each vertex"""
    key = lambda m: [tuple(sorted(map(tuple, t))) for t in np.round(m.V[m.F], 3).tolist()]
    ka, kb = key(a), key(b); sb = set(kb); common = np.array([k in sb for k in ka]); assert common.sum() > 0.5 * len(ka), 'loaded and fired have too little in common'
    rnd = a.F[~common]; assert len(rnd) >= 24, 'no round found: loaded and fired are the same'
    return b, a, rnd


def mesh(name, state='tube'):
    """the tube (loaded, or the fired one) with rounder round parts, without sling and buckle (they would run through the holder's arms); the same charts as the rack model, so the same texture coordinates rule"""
    p = MODELS[name]['parts']['tube']; m = G.lods(MODELS[name]['parts'][state]['fn'], 1, p['drop'], FINE, p.get('tol', 1.0), p.get('minbev', 0.0), p.get('shift', 0), dict(p.get('par') or {}, bare=1))[0]; q = core.lods(p)[0]
    a, b = [np.array([(c['w'], c['h']) for c in x.charts]) for x in (m, q)]; assert [c['mat'] for c in m.charts] == [c['mat'] for c in q.charts] and np.abs(a - b).max() < 0.06, name + ': charts differ, the atlas would not fit'          # caps of thin rods differ by a hair
    return m


def ends(name):
    """muzzle x, rear x, height of the bore, in our frame (origin in the fist on the grip)"""
    if NEW: c = kit.KEYS[kit.NAMES[name]]; return c['front'], c['rear'], c['bore']
    k = MODELS[name]['key']; return tubes.FRONT[k], tubes.REAR[k], tubes.BORE[k]


def small_hull(name, V):
    """one convex piece of at most 16 corners: an eight-sided tube from flange to muzzle and the feet of the grips. Never the whole mesh (a full-mesh hull crashed a server when dropped)"""
    f, b, z = ends(name); r = 1.7; a = np.radians(22.5 + 45 * np.arange(8)); P = [(x, r * np.cos(q), z + r * np.sin(q)) for x in (b, f) for q in a[:4]]
    lo = V[(np.abs(V[:, 1]) < 1.0) & (V[:, 2] < -1.5) & (V[:, 0] > -8)]; x0, x1 = lo[:, 0].min(), lo[:, 0].max(); P += [(x, y, z - r * 0.6) for x in (b, f) for y in (-1.5, 1.5)] + [(x, y, -2.0) for x in (x0, x1) for y in (-0.6, 0.6)]
    from scipy.spatial import ConvexHull
    P = np.array(P); h = ConvexHull(P); P = P[h.vertices]; h = ConvexHull(P); T = h.simplices.copy(); fl = np.einsum('ij,ij->i', np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), P[T].mean(1) - P.mean(0)) < 0; T[fl] = T[fl][:, ::-1]; return P, T, float(h.volume)


# ---------------------------------------------------------------- one weapon
def joints(b):
    p = [float(x) for x in b['origin']]; return dmxmodel.joint(b['name'], p, [joints(c) for c in b.get('children', []) if c['_class'] == 'Bone'])


def flat(b, o=(0, 0, 0)):
    p = np.array([float(x) for x in b['origin']]) + o; return [(b['name'], p)] + [q for c in b.get('children', []) if c['_class'] == 'Bone' for q in flat(c, p)]


def round_vmat(out, name, full, rnd, uv_of):
    """the round's own pictures: the pieces of the body's atlas it uses, packed close, in the left half; nothing (see-through) in the right half. Returns the texture coordinates that fit, one for each vertex of `full`"""
    from PIL import Image
    rel = 'materials/models/cf/%s/%s' % (name, name); d = out + '/' + rel; t = open(d + '_a.vmat', encoding='utf8').read(); k = 'at' if MODELS[name]['key'].startswith('at') else 'aa'; S = uv_of.size; PAD = 8
    owner = np.full(len(full.V), -1); key = [tuple(sorted(f)) for f in full.F.tolist()]; want = {tuple(sorted(f)) for f in rnd.tolist()}
    for f, c, kf in zip(full.F, full.FC, key):
        if kf in want: owner[f] = c
    R = {c: np.array(uv_of.rects[c][:4], float) for c in np.unique(owner[owner >= 0])}; side = {c: (int(np.ceil(r[2])) + 2 * PAD, int(np.ceil(r[3])) + 2 * PAD) for c, r in R.items()}          # shelves, tallest first
    W = max(256, int(2 ** np.ceil(np.log2(max(w for w, h in side.values()))))); best = None
    for w in (W, W * 2, W * 4):
        x = y = tall = 0; at = {}
        for c in sorted(side, key=lambda c: -side[c][1]):
            if x + side[c][0] > w: x, y, tall = 0, y + tall, 0
            at[c] = (x, y); x += side[c][0]; tall = max(tall, side[c][1])
        h = int(2 ** np.ceil(np.log2(y + tall)))
        if best is None or w * h < best[0] * best[1] or (w * h == best[0] * best[1] and max(2 * w, h) < max(2 * best[0], best[1])): best = (w, h, at)
    w, h, at = best; uv = uv_of(full) * S; new = np.zeros((len(full.V), 2))
    for c, (x, y) in at.items(): i = owner == c; new[i] = uv[i] - R[c][:2] + PAD + (x, y)
    for m in ('color', 'normal', 'rough', 'metal', 'ao'):
        im = Image.open('%s_a_%s.png' % (d, m)); q = S // im.size[0]; im = im.resize((S, S), Image.LANCZOS) if q > 1 else im; one = Image.new(im.mode, (w, h))
        for c, (x, y) in at.items(): X, Y = (int(round(v)) for v in R[c][:2]); one.paste(im.crop((X - PAD, Y - PAD, X - PAD + side[c][0], Y - PAD + side[c][1])), (x, y))
        two = Image.new(im.mode, (w * 2, h)); two.paste(one, (0, 0)); two.paste(one, (w, 0)); two = two.resize((w * 2 // q, h // q), Image.LANCZOS) if q > 1 else two; two.save('%s_round_%s.png' % (d, m), compress_level=5)
    al = Image.new('L', (64, 32), 0); al.paste(255, (0, 0, 32, 32)); al.save(d + '_round_trans.png')
    for m in ('color', 'normal', 'rough', 'metal', 'ao'): assert t.count(rel + '_a_%s.png' % m) == 1, m; t = t.replace(rel + '_a_%s.png' % m, rel + '_round_%s.png' % m)
    assert t.count('F_SPECULAR 1') == 1 and t.rstrip().endswith('}'); t = t.replace('F_SPECULAR 1', 'F_SPECULAR 1\n\tF_ALPHA_TEST 1\n\tg_flAlphaTestReference "0.500"\n\tTextureTranslucency "%s_round_trans.png"' % rel)
    t = t.rstrip()[:-1].rstrip() + '\n\tDynamicParams\n\t{\n\t\tg_vTexCoordOffset "%s"\n\t}\n}\n' % LOADED[k]; open(d + '_round.vmat', 'w', newline='\n', encoding='utf8').write(t)
    return new / [2 * w, h]


class Piece: pass


def piece(V, N, T, F, mats):
    """mats: [(which faces, vmat path)]. T with v from the top of the picture"""
    u = np.unique(F); back = np.full(len(V), -1); back[u] = np.arange(len(u)); q = Piece(); q.V, q.N, q.T, q.F, q.mats = V[u], N[u], T[u], back[F], mats; return q


def old_pieces(name, out, uv_of):
    body, full, rnd = split(*need(name)); ru = round_vmat(out, name, full, rnd, uv_of); a = 'materials/models/cf/%s/%s_a.vmat' % (name, name); all_ = lambda F: np.ones(len(F), bool)
    return dict(body=piece(body.V, body.N, uv_of(body), body.F, [(all_(body.F), a)]), round=piece(full.V, full.N, ru, rnd, [(all_(rnd), a.replace('_a.vmat', '_round.vmat'))]), round_plain=piece(full.V, full.N, uv_of(full), rnd, [(all_(rnd), a)]))


def new_pieces(name, out):
    """parts of launchers/<key>: body + up = always; core + seated = the round, there while it is loaded; spent = soot, torn window: there after the shot"""
    k = kit.NAMES[name]; M = kit.modules(k); P = {}; rel = 'materials/models/cf/%s/' % name
    for tag, parts in (('body', ('body', 'up')), ('round', ('core', 'seated')), ('spent', ('spent',))):
        p = export.piece(k, M, parts, 0)
        if p is None: continue
        A = np.hstack([np.round(p.V.reshape(-1, 3), 5), np.round(p.N.reshape(-1, 3), 4), np.round(p.T.reshape(-1, 2), 6)]); u, i = np.unique(A, axis=0, return_inverse=True); F = i.reshape(-1, 3); ok = (F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 2] != F[:, 0]); F, mat = F[ok], p.mat[ok]
        T = np.column_stack([u[:, 6], 1 - u[:, 7]]); N = u[:, 3:6] / np.linalg.norm(u[:, 3:6], axis=1)[:, None]; L = []
        for m in np.unique(mat):          # a round may use the launcher's picture too (and the other way round)
            f = '%s%s.vmat' % (rel, m); L.append((mat == m, f if tag == 'body' else hide_vmat(out, name, m, tag, T, F[mat == m])))
        P[tag] = piece(u[:, :3], N, T, F, L)
        if tag != 'body': P[tag + '_plain'] = piece(u[:, :3], N, T, F, [(w, '%s%s.vmat' % (rel, m)) for (w, _), m in zip(L, np.unique(mat))])
    assert 'round' in P, name + ': no parts core or seated'; return P


def hide_vmat(out, name, m, tag, T, F):
    """a copy of the vmat `m` that is there only while loaded (tag round) or only after the shot (tag spent). Hidden = every point of it reads ONE place of the picture, a hole we make where this piece uses nothing"""
    from PIL import Image, ImageDraw
    from scipy.ndimage import distance_transform_edt
    rel = 'materials/models/cf/%s/' % name; t = open(out + '/' + rel + m + '.vmat', encoding='utf8').read(); n = 512; im = Image.new('L', (n, n), 0); d = ImageDraw.Draw(im)
    for q in (T[F] * n).reshape(-1, 6).tolist(): d.polygon(q, fill=255, outline=255)
    free = distance_transform_edt(np.pad(np.array(im) == 0, 1))[1:-1, 1:-1]; y, x = np.unravel_index(free.argmax(), free.shape); R = free[y, x]; assert R >= 6, '%s %s: no free place in the picture (%.1f of 512)' % (name, m, R)
    me = '%s%s_%s_hand' % (rel, m, tag) if tag == 'spent' else '%s%s_hand' % (rel, m); r = int(min(R - 3, 12)); al = Image.new('L', (n, n), 255); ImageDraw.Draw(al).rectangle((x - r, y - r, x + r, y + r), fill=0); al.save(out + '/' + me + '_trans.png')
    k = 'at' if name.startswith('cf_at') else 'aa'; on = {'at': '$ent_ammo>0', 'aa': '$ent_ammo<1.5'}[k]; u, v = (x + .5) / n, (y + .5) / n; yes, no = ('float2(1,1)', 'float2(0,0)') if tag == 'round' else ('float2(0,0)', 'float2(1,1)'); far = 'float2(%.5f,%.5f)' % HOLE(u, v); o1, o0 = ('float2(0,0)', far) if tag == 'round' else (far, 'float2(0,0)')
    assert t.count('F_SPECULAR 1') == 1 and t.rstrip().endswith('}') and 'DynamicParams' not in t; t = t.replace('F_SPECULAR 1', 'F_SPECULAR 1\n\tF_ALPHA_TEST 1\n\tg_flAlphaTestReference "0.500"\n\tTextureTranslucency "%s_trans.png"' % me)
    t = t.rstrip()[:-1].rstrip() + '\n\tDynamicParams\n\t{\n\t\tg_vTexCoordScale "return %s ? %s : %s;"\n\t\tg_vTexCoordOffset "return %s ? %s : %s;"\n\t}\n}\n' % (on, yes, no, on, o1, o0); open(out + '/' + me + '.vmat', 'w', newline='\n', encoding='utf8').write(t); return me + '.vmat'


def weapon(name, out, stock, P):
    """P: pieces by name: body (always), round (loaded), spent (fired; may be missing), *_plain = the same with a material that never hides"""
    W = GUNS[name]; src = '%s/weapons/models/%s/%s' % (stock, W['gun'], W['file']); rel = 'models/cf/%s' % name; me = name + '_hand'; d = os.path.join(out, rel); os.makedirs(d, exist_ok=True)
    head, v = kv_load(open(src + '.vmdl', encoding='utf-8').read()); root = child(child(v, 'Skeleton'), 'Bone'); B = flat(root); bn = [b for b, _ in B]; wo = bn.index('weapon_offset'); at = B[wo][1]; mv = np.array(W['move'])
    for tag, q in P.items(): dmxmodel.write_model(d + '/%s_%s.dmx' % (me, tag), dmxmodel.build_model(me, [joints(root)], me + '_' + tag, q.V + mv + at, q.N, q.T, fbxmesh.tangents(q.V, q.N, q.T, q.F), q.F, np.full(len(q.V), wo), q.mats if len(q.mats) > 1 else q.mats[0][1]))
    V = np.vstack([P[t].V for t in ('body', 'round')]); mats = sorted({f for q in P.values() for _, f in q.mats})
    # the hull file as Valve's and as build_weapon.py's, which have been dropped in CS2: no joints, a mesh without a name, the gun's own surface as material
    surf = child(v, 'PhysicsHullFile')['surface_prop']; C, H, vol = small_hull(name, V); dmxmodel.write_model(d + '/%s_hull.dmx' % me, dmxmodel.build_model(me + '_hull', [], '', C + mv + at, None, None, None, H, None, '$' + surf, hull=True))
    for a in ANIMS: shutil.copyfile('%s_%s.dmx' % (src, a), d + '/%s_%s.dmx' % (me, a))
    # the stock vmdl with what is ours put in
    for n, _ in nodes(v, 'RenderMeshFile'): n['filename'] = '%s/%s_body.dmx' % (rel, me)
    for n, _ in nodes(v, 'AnimFile'):
        n['source_filename'] = '%s/%s_%s.dmx' % (rel, me, n['name'])
        if 'children' in n: n['children'] = [c for c in n['children'] if not (c['_class'] == 'AnimForceBoneScale' or c.get('event_class') == 'AE_CL_EJECT_MAG' or 'shell_casing' in str((c.get('event_keys') or {}) if isinstance(c.get('event_keys'), dict) else ''))]
    fr, re_, z = ends(name); num = lambda a: [Raw('%.6f' % x) for x in a]; muz = mv + [fr, 0, z]
    for n, _ in nodes(v, 'Attachment'):
        if n['name'] == 'muzzle_flash': n['parent_bone'] = 'weapon_offset'; n['relative_origin'] = num(FAR); n['relative_angles'] = num((0, 0, 0))
        if n['name'] == 'shell_eject': n['parent_bone'] = 'weapon_offset'; n['relative_origin'] = num(FAR)
        if n['name'] == 'weapon_holster_center': assert n['parent_bone'] == 'weapon_offset'; n['relative_origin'] = num(W['back'])
        if n['name'] in HIDE: n['relative_origin'] = num(mv + [-2.0, 0, z])
    for cls in ('StickerMarkup', 'KeychainMarkup', 'StickerMarkupList', 'KeychainMarkupList'):
        for n, l in list(nodes(v, cls)): l.remove(n)
    for n, _ in nodes(v, 'GenericGameData'):
        if n.get('game_class') == 'weapon_metadata': n['game_keys'].pop('magazine_model', None); n['game_keys']['holster_attachment_preferred'] = n['game_keys']['holster_attachment_fallback'] = 'primary'          # on the back, not on the chest as an SMG
    lo, hi = V.min(0) + mv, V.max(0) + mv
    for n, _ in nodes(v, 'Hitbox'): n['hitbox_mins'], n['hitbox_maxs'] = num(lo), num(hi)
    for n, _ in nodes(v, 'PhysicsHullFile'): n['filename'] = '%s/%s_hull.dmx' % (rel, me)
    for cls in ('ClothShapeSDF', 'ClothShapeBox'):          # as on the xm1014, which has no magazine either: only the shape of the gun's own bone stays
        for n, l in list(nodes(v, cls)):
            if n.get('parent_bone', 'weapon_offset') != 'weapon_offset' or cls == 'ClothShapeBox': l.remove(n)
    R = child(v, 'RenderMeshList')['children']; G_ = child(v, 'BodyGroupList')['children']; R0, G0 = list(R), list(G_)
    for tail, show in (('', ('round', 'spent')), ('_loaded', ('round_plain',)), ('_empty', ('spent_plain',))):          # one that reads the clip; two that do not
        show = [t for t in show if t in P]; R[:] = R0 + [dict(_class='RenderMeshFile', name=t, filename='%s/%s_%s.dmx' % (rel, me, t)) for t in show]; G_[:] = G0 + [dict(_class='BodyGroup', name=t.split('_')[0], children=[dict(_class='BodyGroupChoice', name='on', meshes=[t]), dict(_class='BodyGroupChoice', name='off', meshes=[])]) for t in show]
        open(d + '/%s%s.vmdl' % (me, tail), 'w', newline='\n', encoding='utf-8').write(kv_dump(head, v))
    return dict(weapon=W['cls'], model='%s/%s.vmdl' % (rel, me), materials=mats, fixed=['%s/%s_%s.vmdl' % (rel, me, k) for k in ('loaded', 'empty')], triangles={t: len(q.F) for t, q in P.items() if '_plain' not in t}, bones=bn, move=W['move'], weapon_offset_bind=np.round(at, 3).tolist(), muzzle_flash=np.round(muz, 2).tolist(), exhaust=np.round(mv + [re_, 0, z], 2).tolist(),
                bounds=[np.round(lo, 2).tolist(), np.round(hi, 2).tolist()], holster=W['back'], hull=dict(points=len(C), volume=round(vol, 1), surface=surf))


# ---------------------------------------------------------------- weapons.vdata: the whole stock file, four weapons changed key by key
def vdata(stock, out, names, src=None, dst=None):          # ../torch/build_torch.py calls it with three words
    """src may be a file that is already changed (torch, own guns): only the four blocks are touched"""
    src, dst = src or stock + '/scripts/weapons.vdata', dst or out + '/scripts/weapons.vdata'; txt = open(src, encoding='utf-8').read(); log = {}
    for n in names:
        W = GUNS[n]; c = W['cls']; a = txt.index('\n\t%s = ' % c); b = txt.index('\n\t}', a); blk = txt[a:b]; log[c] = {}
        ch = dict(m_szWorldModel='resource_name:"models/cf/%s/%s_hand.vmdl"' % (n, n), m_vecMuzzlePos0='[ %.3f, %.3f, %.3f ]' % W['muz'], m_iMaxClip1='2' if '_aa_' in n else '1', m_nPrimaryReserveAmmoMax='0', m_bIsFullAuto='false', m_nDamage='0', m_nNumBullets='1', m_flMaxSpeed='[ 200.0, 200.0 ]')
        ch['m_nTracerFrequency'] = '[ 0, 0 ]' if c == 'weapon_sg556' else '0'; ch['m_flRange'] = '1.0'          # no tracer and no bullet mark beside our rocket: the shot itself only calls the script
        # the shot is only the holder's finger: nobody hears it, it comes once until the tube is gone or loaded again, and CS2 does not put the empty tube away by itself
        ch['m_flCycleTime'] = '[ 1.5, 1.5 ]' if re.search(r'm_flCycleTime = \[', blk) else '1.5'; ch['m_bAutoSwitchFrom'] = 'false'
        if c == 'weapon_sg556': ch['m_nZoomLevels'] = '0'
        for k, x in ch.items():
            q = re.search(r'\n\t\t%s = ([^\n]*)' % k, blk)
            assert q, (c, k)
            log[c][k] = [q[1], x]; blk = blk[:q.start(1)] + x + blk[q.end(1):]
        if c == 'weapon_sg556': q = re.search(r'\n\t\t\taimsight = true', blk); blk = blk[:q.start()] + blk[q.end():] if q else blk; log[c]['taxonomy.aimsight'] = ['true', None]
        q = re.search(r'\n\t\tm_aShootSounds = *\n\t\t\{\n(.*?)\n\t\t\}', blk, re.S); old = q[1]; new = re.sub(r'(WEAPON_SOUND_(?:SINGLE|NEARLYEMPTY|SINGLE_ACCURATE|SPECIAL\d|BURST|DOUBLE)) = soundevent:"[^"]*"', r'\1 = soundevent:"%s"' % SILENT, old)
        assert 'WEAPON_SOUND_SINGLE = soundevent:"%s"' % SILENT in new, c; log[c]['m_aShootSounds'] = [old, new]; blk = blk[:q.start(1)] + new + blk[q.end(1):]
        txt = txt[:a] + blk + txt[b:]
    os.makedirs(os.path.dirname(dst), exist_ok=True); open(dst, 'w', newline='\n', encoding='utf-8').write(txt); return log


def main(a):
    opt = lambda k, d: a[a.index(k) + 1] if k in a else d; out = opt('--out', OUT); stock = opt('--stock', STOCK); size = int(opt('--size', 2048)); names = [n for n in a if n in GUNS] or list(GUNS); J = {}
    if '--vdata' in a: i = a.index('--vdata'); vdata(None, None, list(GUNS), a[i + 1], a[i + 2]); print('launchers put into', a[i + 2]); return
    for n in names:
        if NEW:
            shutil.copytree(os.path.join(build.OUT, n, 'materials'), out + '/materials', dirs_exist_ok=True); P = new_pieces(n, out)
        else:
            m = mesh(n); A = core.atlas(MODELS[n], 'a', size); assert list(MODELS[n]['parts'])[0] == 'tube'          # the tube is the first part of the atlas: its charts are the first rectangles
            uv = lambda q, A=A: bake.atlas_uv(q, A['rects'][:len(q.charts)], size); uv.rects, uv.size = A['rects'], size
            if '--no-maps' not in a: old = build.OUT; build.OUT = os.path.dirname(out) + '/maps'; build.write_maps((n, 'a')); shutil.copytree(build.OUT + '/%s/materials' % n, out + '/materials', dirs_exist_ok=True); shutil.rmtree(build.OUT); build.OUT = old
            P = old_pieces(n, out, uv)
        J[n] = weapon(n, out, stock, P); print(n, J[n]['weapon'], J[n]['triangles'], 'triangles, hull', J[n]['hull'], flush=True)
    log = vdata(stock, out, list(GUNS)); L = sorted({j['model'] for j in J.values()} | {p for j in J.values() for p in j['fixed'] + j['materials']}, key=lambda p: (p.startswith('models'), p)) + ['scripts/weapons.vdata']
    if len(names) == len(GUNS): open(os.path.dirname(out) + '/compile_list.txt', 'w', newline='\n').write('\n'.join(L) + '\n'); json.dump(dict(weapons=J, vdata=log), open(os.path.dirname(out) + '/handheld.json', 'w', newline='\n'), indent=1)


if __name__ == '__main__': main(sys.argv[1:])
