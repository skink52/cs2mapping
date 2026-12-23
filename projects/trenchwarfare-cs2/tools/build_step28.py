"""Materials and models of the overhaul (22 Dec 2026), staged in out/step28/addon and out/addon (the gate reads them there), with the deploy list out/step28/deploy_files.txt.
usage: python tools/build_step28.py            about a minute; reads the staged files first, then the addon's (never writes the addon)
  stock/boards_dark, boards_warm, bark_maple, mud_brown   g_flModelTintAmount .5 / .5 / .6 / 0, so the props' colour (stage 9t_tint) colours the wood and not the mud on it
  stock/bark_trench_color.png       bark_maple_color.png without the moss (luminance kept, hue to a wet grey-brown); bark_maple.vmat points at it (one texture, every tree, post and revetment)
  tw/ground/tw_mud_bank.vmat        the ground's own material under its own name: the checks and the vis group tell the mud banks (stage 8l_look) from the ground by it
  *_room.vmat                       fog-free copies for the briefing room (z -2900 lies inside the ground mist's height band); a "room" skin on the 24 furniture models that points at them
  tw/ammo_niche                     bomb box let into the parapet (stage 8m_life), one LOD, no hull
  sign_airfield_de                  JAGD-STAFFEL: a triplane field was a fighter unit's (Flieger-Abteilung = two-seaters)
  tw/bare                           the living trees in October: bare poplars, brown beech and maple, bare bushes (tools/bare_trees.py)
  tw/hangar                     the outside canvas in weathered tan, no stripes (p_misc.hangar_canvas); same shape, same hulls
  tw/bare/foliage                   the tufts and weeds in straw and brown: the game's own models and shaders with recoloured textures (tools/bare_grass.py)
  maps/..._3dskybox.vmap            the 3D skybox with the front going on to the south (tools/patch_extend_sky.py on step 21's file, guarded)
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import json, math, os, re, shutil, sys
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import bare_grass, bare_trees, look_lib as L, look_room as RM            # noqa: E402
S28 = os.path.join(PROJ, 'out', 'step28'); OUT = os.path.join(S28, 'addon'); STOCK = 'materials/models/tw/stock/'
MTA = {'boards_dark': '0.500', 'boards_warm': '0.500', 'bark_maple': '0.600', 'mud_brown': '0.000'}
# two stock (Valve) materials have no source here: the room uses our own nearest material instead
WET = 'materials/de_train/hr_train_s2/wood/hrts2_wood_floor_boards_02_wet.vmat'; BOARDS = STOCK + 'boards_trench.vmat'
SWAP = {BOARDS: STOCK + 'boards_warm.vmat', 'materials/de_train/hr_train_s2/wood/hrts2_wood_floor_boards_02_wet.vmat': STOCK + 'boards_warm.vmat', 'materials/de_overpass/metal/rusty_metal_1.vmat': STOCK + 'steel.vmat'}
room = lambda v: v[:-5] + '_room.vmat'
def src(rel):
    p = L.find(rel, [OUT] + L.ROOTS[::-1])      # the addon before out/addon: skink52's material editor saves are only there
    if not p: sys.exit('build_step28: no source for %s' % rel)
    return p
def text(rel): return open(src(rel), encoding='utf-8', newline='').read().replace('\r\n', '\n')
def put(rel, t):
    p = os.path.join(OUT, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True)
    if isinstance(t, str): open(p, 'w', encoding='utf-8', newline='\n').write(t)
    else: t.save(p)


def tint_amount(t, v):
    t = re.sub(r'^[ \t]*"?g_flModelTintAmount"?.*\n', '', t, flags=re.M); t, n = re.subn(r'([ \t]*shader\s+"[^"]+"[ \t]*\n)', r'\1\tg_flModelTintAmount "%s"\n' % v, t, count=1); assert n == 1; return t


def bark():
    """luminance kept, hue pulled 88 % to a wet grey-brown, 14 % darker"""
    im = np.asarray(Image.open(src(STOCK + 'bark_maple_color.png')).convert('RGB'), float) / 255; l = np.where(im <= .04045, im / 12.92, ((im + .055) / 1.055) ** 2.4); lum = (l * [.2126, .7152, .0722]).sum(2, keepdims=True)
    o = (l * .12 + lum * np.array([1.12, .985, .80]) * .88) * .86; o = np.where(o <= .0031308, o * 12.92, 1.055 * np.clip(o, 0, 1) ** (1 / 2.4) - .055); return Image.fromarray((np.clip(o, 0, 1) * 255).round().astype('u1'))


def looks():
    for n, v in MTA.items():
        t = tint_amount(text(STOCK + n + '.vmat'), v); put(STOCK + n + '.vmat', t.replace('stock/bark_maple_color.png', 'stock/bark_trench_color.png'))
    put(STOCK + 'bark_trench_color.png', bark()); put(L.MUD, text(L.GMAT))


def boards():
    """the stock 'wet' boards mirror a bright sky and ignore the props' colour: grey-white wood in CS2 (23 Dec 2026). The same Valve texture in our own matte material, on every model that uses them"""
    t = text(STOCK + 'boards_warm.vmat'); t, n = re.subn(r'g_vColorTint "[^"]+"', 'g_vColorTint "[0.800 0.710 0.590 0.000000]"', t); assert n == 1
    put(BOARDS, t.replace('// boards_warm:', '// boards_trench (weathered trench timber, tools/build_step28.py):')); k = 0
    for d, _, fs in os.walk(os.path.join(L.CONTENT, 'models', 'tw')):
        for x in fs:
            m = os.path.relpath(os.path.join(d, x), L.CONTENT).replace(os.sep, '/')
            if not x.endswith('.vmdl') or '/tunnel_set/' in m or os.path.isfile(os.path.join(PROJ, 'out', 'step31', 'addon', *m.split('/'))): continue      # step31: rebuilt guns (deploy list 31); the addon still holds their first version, which must not go back into out/addon
            t = text(m)
            if WET in t or BOARDS in t: put(m, t.replace('to = "%s"' % WET, 'to = "%s"' % BOARDS)); k += 1
    assert k > 60, k; return k


def hangar():
    """the hangar's outside canvas: tan and weathered, without the stripe pattern (p_misc.hangar_canvas). After boards(), which stages the same hangar.vmdl; shape and collision stay"""
    import p_misc
    M = 'models/tw/hangar/hangar'; o, n = p_misc.hangar_canvas(text(M + '_lod0.smd'), text(M + '.vmdl')); assert n == dict(hangar_wall=1168, hangar_roof=2364), n
    for k, v in o.items(): put(k, v)
    return sum(n.values())


def spad():
    """British markings (tools/spad_british.py writes them to out/step29)"""
    r = 'materials/models/tw/ext/plane_spad7/plane_spad7_skin_color.png'; q = os.path.join(OUT, *r.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(os.path.join(PROJ, 'out', 'step29', 'addon', *r.split('/')), q)


def rooms():
    done = set()
    def need(v):
        s = SWAP.get(v, v)
        if s not in done:
            t = text(s); sh = re.search(r'shader\s+"([^"]+)"', t)[1]; assert sh in ('csgo_complex.vfx', 'csgo_unlitgeneric.vfx'), (s, sh)
            t = re.sub(r'^[ \t]*"?g_bFogEnabled"?.*\n', '', t, flags=re.M); t, n = re.subn(r'([ \t]*shader\s+"[^"]+"[ \t]*\n)', r'\1\tg_bFogEnabled "0"\n', t, count=1); assert n == 1, s
            put(room(s), '// fog-free copy for the briefing room; made from %s by tools/build_step28.py\n' % os.path.basename(s) + t); done.add(s)
        return room(s)
    for v in (STOCK + 'boards_dark.vmat', RM.BANNER[0]): need(v)
    head = '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "MaterialGroup"\n\t\t\t\t\t\tname = "room"\n'; ms = sorted({x[0] for x in RM.props() + RM.props3()})
    for m in ms:
        t = text(m)
        while head in t: i = t.index(head); t = t[:i] + t[t.index('\n\t\t\t\t\t},\n', i) + len('\n\t\t\t\t\t},\n'):]      # a second run: the group of the first
        assert '_class = "MaterialGroup"' not in t, m
        k = t.index('"DefaultMaterialGroup"'); tos = sorted(set(re.findall(r'to = "([^"]+\.vmat)"', t[k:t.index('use_global_default', k)]))); e = t.index('},\n', t.index('global_default_material', k)) + 3      # just after the default group
        b = head + '\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n' + ''.join('\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n' % (v, need(v)) for v in tos) + '\t\t\t\t\t\t]\n\t\t\t\t\t},\n'
        put(m, t[:e] + b + t[e:])
    return len(ms), len(done)


# ---------------------------------------------------------------- the bomb box
D, W, ST = (STOCK + n + '.vmat' for n in ('boards_dark', 'boards_warm', 'paint_dark'))
def board(a, b, w, t, mat, up=(0, 0, 1)):
    """board from a to b, width w (across up), thickness t -> (P, N, UV, mat) triangles"""
    a, b = np.array(a, float), np.array(b, float); d = b - a; ln = np.linalg.norm(d); d /= ln; s = np.cross(d, up); s = s / np.linalg.norm(s) if np.linalg.norm(s) > .01 else np.array([1.0, 0, 0]); u = np.cross(s, d); T = []
    for ax, sg in ((0, 0), (0, 1), (1, 0), (1, 1), (2, 0), (2, 1)):
        q = []
        for p, r in ((0, 0), (1, 0), (1, 1), (0, 1)):
            v = [0, 0, 0]; v[ax] = sg; o = [i for i in range(3) if i != ax]; v[o[0]] = p; v[o[1]] = r; q.append((a + d * ln * v[0] + s * w * (v[1] - .5) + u * t * (v[2] - .5), (v[0] * ln / 96 + .13 * sg, (v[1] * w + v[2] * t) / 96)))
        n = (d, s, u)[ax] * (1 if sg else -1)
        if np.dot(np.cross(q[1][0] - q[0][0], q[2][0] - q[0][0]), n) < 0: q = q[::-1]
        for t3 in ((0, 1, 2), (0, 2, 3)): T.append(([q[i][0] for i in t3], [n] * 3, [q[i][1] for i in t3], mat))
    return T
def lathe(o, r, h, mat, n=8, prof=((0, .55), (.18, .95), (.5, 1.0), (.8, .8), (1, .35))):
    T = []; o = np.array(o, float); mid = o + np.array([0, 0, h / 2]); P = [[o + np.array([math.cos(2 * math.pi * i / n) * r * q, math.sin(2 * math.pi * i / n) * r * q, h * z]) for i in range(n)] for z, q in prof]
    def tri(a, b, c):
        if np.dot(np.cross(b - a, c - a), (a + b + c) / 3 - mid) < 0: b, c = c, b
        T.append(([a, b, c], [(p - mid) / max(np.linalg.norm(p - mid), 1e-6) for p in (a, b, c)], [(0, 0), (.1, 0), (.1, .1)], mat))
    for A, B in zip(P, P[1:]):
        for i in range(n): j = (i + 1) % n; tri(A[i], A[j], B[j]); tri(A[i], B[j], B[i])
    c = o + np.array([0, 0, h * prof[-1][0]])
    for i in range(n): tri(P[-1][i], P[-1][(i + 1) % n], c)
    return T
def niche():
    """box let into the parapet: open front (+y), 34 x 9 x 18, one shelf, two rows of hand grenades. local y = out of the wall"""
    T = []
    for z in (0, 8.4, 17.2): T += board((-17, 4, z), (17, 4, z), 9.0, 1.2, W)
    for x in (-16.6, 16.6): T += board((x, 4, -.6), (x, 4, 17.8), 9.0, 1.2, W, up=(1, 0, 0))
    T += board((-17, .3, 8.6), (17, .3, 8.6), .6, 17.5, D)
    for x in np.linspace(-13, 13, 6): T += lathe((x, 4.6, .7), 2.1, 4.8, ST)
    for x in (-12.5, -7.8, -2.9): T += lathe((x, 4.6, 9.1), 2.1, 4.8, ST)
    return T + board((8, 4.4, 11.4), (8.01 + 6, 4.4, 11.4), 6.0, 4.6, W)
VMDL = '''<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc41:version{12fc9d44-453a-4ae4-b4d9-7e2ac0bbd4e0} -->
{ rootNode = { _class = "RootNode" children = [
{ _class = "MaterialGroupList" children = [ { _class = "DefaultMaterialGroup" remaps = [
%s
] use_global_default = false global_default_material = "" }, ] },
{ _class = "RenderMeshList" children = [ { _class = "RenderMeshFile" name = "ammo_niche_lod0" filename = "models/tw/ammo_niche/ammo_niche_lod0.smd" import_scale = 1.0
import_filter = { exclude_by_default = false exception_list = [  ] } }, ] },
] model_archetype = "static_prop_model" primary_associated_entity = "" } }
'''
def box():
    T = niche(); nm = {k: 'stock_' + k.split('/')[-1][:-5] for k in (D, W, ST)}; Ls = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for P, N, U, m in T: Ls.append(nm[m]); Ls += ['0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f' % (*L.unhammer(p), *L.unhammer(n), *u) for p, n, u in zip(P, N, U)]
    put('models/tw/ammo_niche/ammo_niche_lod0.smd', '\n'.join(Ls + ['end', ''])); put('models/tw/ammo_niche/ammo_niche.vmdl', VMDL % '\n'.join('{ from = "%s.vmat" to = "%s" },' % (nm[k], k) for k in sorted(nm))); return len(T)


def sign():
    """the painted words sit in the decal texture, upside down (mirrored top to bottom) and turned a degree or two: fit the old words to it, lay the new ones the same way"""
    import p_misc
    d = 'materials/models/tw/sign_airfield_de/sign_airfield_de_decal_'; old = Image.open(os.path.join(S28, 'src', 'sign_airfield_de_decal_trans.png')).convert('L')      # the sign before the change (the live one already reads JAGD-STAFFEL)
    def mask(lines): return Image.fromarray((p_misc.text_img(lines, 512, 160, color=(0.10, 0.09, 0.08))[::-1, :, 3] * 255).astype('u1'))
    def lay(im, c, k, ang):                                                             # the 512 x 160 picture scaled by k, turned by ang, its middle at c
        a = math.radians(ang); ca, sa = math.cos(a) / k, math.sin(a) / k; return im.transform((512, 512), Image.AFFINE, (ca, sa, 256 - ca * c[0] - sa * c[1], -sa, ca, 80 + sa * c[0] - ca * c[1]), Image.BILINEAR)
    def corr(a): return float(np.corrcoef(np.asarray(a, float)[:180].ravel(), t)[0, 1])
    t = np.asarray(old, float)[:180].ravel(); o = mask(['FLIEGER-', 'ABTEILUNG']); y, x = np.nonzero(np.asarray(old) > 80); p = [(x.min() + x.max()) / 2, (y.min() + y.max()) / 2, np.ptp(x) / float(np.ptp(np.nonzero(np.asarray(o) > 80)[1])), 0.0]; best = corr(lay(o, p[:2], p[2], p[3]))
    for step in ((4, 4, .04, 1), (2, 2, .02, .5), (1, 1, .01, .25), (.5, .5, .005, .12)):
        go = True
        while go:
            go = False
            for i in range(4):
                for sg in (1, -1):
                    q = list(p); q[i] += sg * step[i]; c = corr(lay(o, q[:2], q[2], q[3]))
                    if c > best + 1e-4: p, best, go = q, c, True
    new = lay(mask(['JAGD-', 'STAFFEL']), p[:2], p[2], p[3])
    if best < .65 or np.asarray(new)[[0, -1]].max() > 80: sys.exit('build_step28: the old sign text was not found in its texture (fit %.2f, %s)' % (best, p))
    put(d + 'trans.png', new); return 'text fit %.2f' % best


def sky():
    """the 3D skybox with the front going on to the south: patch_extend_sky.py on step 21's file (the one that is live; it refuses an already patched one), then the guard"""
    import subprocess
    M = 'maps/mg_trenchwarfare_3dskybox.vmap'; a = os.path.join(PROJ, 'out', 'step21', 'addon', *M.split('/')); w = os.path.join(S28, 'sky'); b = os.path.join(w, os.path.basename(M)); os.makedirs(w, exist_ok=True); live = os.path.join(L.CONTENT, *M.split('/'))
    if open(a, 'rb').read() != open(live, 'rb').read(): print('NOTE: the skybox in the addon is not step 21\'s file: if skink52 changed it in Hammer, stop here; if step 28 is already live, all is well')
    for c in (['patch_extend_sky.py', '--in', a, '--out', b], ['patch_guard.py', a, b, b[:-5] + '.targets.json', '--strict']):
        r = subprocess.run([sys.executable, os.path.join(HERE, c[0])] + c[1:], capture_output=True, text=True)
        if r.returncode: sys.exit('build_step28: %s failed\n%s%s' % (c[0], r.stdout[-600:], r.stderr[-600:]))
    q = os.path.join(OUT, *M.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copy2(b, q); return r.stdout.strip().splitlines()[-1]


def main():
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    looks(); nb = boards(); hg = hangar(); spad(); r = rooms(); n = box(); s = sign(); tr = bare_trees.build(); gr = bare_grass.build()[1]; g = sky(); Ls = ['# 22 Dec 2026: the overhaul\'s materials and models; tools/build_step28.py']
    for d, _, fs in sorted(os.walk(OUT)):
        for x in sorted(fs):
            p = os.path.relpath(os.path.join(d, x), OUT).replace(os.sep, '/'); Ls.append('%s <- out/step28/addon/%s' % (p, p)); q = os.path.join(PROJ, 'out', 'addon', *p.split('/'))
            if not p.startswith('maps/'): os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(os.path.join(d, x), q)
    open(os.path.join(S28, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(Ls) + '\n')
    print('%d models with matte boards; hangar canvas on %d triangles; ' % (nb, hg) + '%d models with a "room" skin, %d fog-free materials, ammo_niche %d triangles, %d October trees, %d October grass models, sign %s; skybox %s; %d files -> out/step28/deploy_files.txt' % (*r, n, len(tr) + 4, len(gr), s, g, len(Ls) - 1))


if __name__ == '__main__': main()
