"""The helicopters' guns as parts of their own (skink52's live test, 23 Dec 2026: "gun doesnt move").

The Mi-8's PK in the left door and the AH-64's M230 under the chin are part of the hull's one mesh, so nothing could turn them. This takes
their triangles out of every LOD of the hull and writes them as models with the bore along +x and the origin on the pivot; the script
(src/30_heli.js dgPlace, numbers in src/09_cfg_guns.js) holds them on the hull and turns them with the aim. The hull's own SMDs are not
touched: the cut ones are written beside them (<name>_nogun.smd) and the .vmdl names those. Running it again gives the same files; a tool
that writes the hull's .vmdl anew (mv_lodfar.py, apache_setup.py) needs `split` after it.

usage: heli_guns.py split <addon content dir>          the models (about 20 s)
       heli_guns.py entities <tools/mv_entities.py>    adds the parts to the map generator (mv_dgun_<t|ct>_<n>); says so when they are in
       heli_guns.py check <addon content dir>          every LOD: hull + gun = the triangles of the whole; exit 1 otherwise
       heli_guns.py eyes <addon content dir> <out.png> what pilots and gunners see from the eyes in src/09_cfg_guns.js (GPU, moderngl)
AI-generated (Claude) for skink52's mg_monsoon addon."""
import os, re, sys
import numpy as np

# files: the hull's folder / name; axes: smd -> nose frame (x forward, y left, z up); pick: does a connected piece with these bounds belong to the gun;
# rest: where the bore points at rest in the nose frame, tilt = the mesh's own barrel angle (deg up), taken out
HIP_AX = lambda q: np.stack([-q[..., 1], q[..., 0], q[..., 2]], -1)
APA_AX = lambda q: q
hip_pick = lambda a, b: a[0] > 112 and b[0] < 126 and a[1] > 28 and b[1] < 74 and a[2] > 52 and b[2] < 71
apa_pick = lambda a, b: a[0] > 74 and b[0] < 158 and max(abs(a[1]), abs(b[1])) < 17 and b[2] < 51.2 and (a[2] < 33 or (a[0] > 84 and b[0] < 113))
GUNS = [dict(hulls=['models/mv/ext/hip/hip_upper', 'models/mv/ext/hip_slick/hip_slick'], out='models/mv/ext/hip/hip_doorgun', axes=HIP_AX, pick=hip_pick, q=0.02,
             pivot=(118.7, 46.5, 61.5), rest=90.0, tilt=3.0),
        dict(hulls=['models/vehicles/apache/apache'], out='models/vehicles/apache/apache_chingun', axes=APA_AX, pick=apa_pick, q=0.05, pivot=(100.0, 1.5, 40.0), rest=0.0, tilt=0.0)]
LOD_AT = (0.0, 45.0, 110.0, 240.0)      # as the emplaced guns, which are this size
MESH = '''\t\t\t\t\t{
\t\t\t\t\t\t_class = "RenderMeshFile"
\t\t\t\t\t\tname = "%s"
\t\t\t\t\t\tfilename = "%s"
\t\t\t\t\t\timport_scale = 1.0
\t\t\t\t\t\timport_filter =
\t\t\t\t\t\t{
\t\t\t\t\t\t\texclude_by_default = false
\t\t\t\t\t\t\texception_list = [  ]
\t\t\t\t\t\t}
\t\t\t\t\t},
'''
LODG = '''\t\t\t\t\t{
\t\t\t\t\t\t_class = "LODGroup"
\t\t\t\t\t\tmesh_references =
\t\t\t\t\t\t[
\t\t\t\t\t\t\t{
\t\t\t\t\t\t\t\tmesh_name = "%s"
\t\t\t\t\t\t\t\tcopy_and_simplify = false
\t\t\t\t\t\t\t},
\t\t\t\t\t\t]
\t\t\t\t\t\tswitch_threshold = %.1f
\t\t\t\t\t},
'''


def read_smd(p):
    """-> (head lines, material per triangle, the 3 text lines per triangle, positions, normals, uvs)"""
    L = open(p, encoding='latin1').read().splitlines(); i = L.index('triangles'); body = L[i + 1:]; body = body[:len(body) - 1 - body[::-1].index('end')] if 'end' in body else body
    n = len(body) // 4; f = np.array([body[4 * k + j].split()[1:9] for k in range(n) for j in (1, 2, 3)], float).reshape(n, 3, 8)
    return L[:i + 1], np.array([body[4 * k].strip() for k in range(n)]), [body[4 * k:4 * k + 4] for k in range(n)], f[..., :3], f[..., 3:6], f[..., 6:8]


def pieces(V, q):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    _, inv = np.unique(np.round(V.reshape(-1, 3) / q).astype(np.int64), axis=0, return_inverse=True); inv = inv.reshape(-1, 3); n = inv.max() + 1
    r = np.r_[inv[:, 0], inv[:, 1]]; c = np.r_[inv[:, 1], inv[:, 2]]
    return connected_components(coo_matrix((np.ones(len(r)), (r, c)), shape=(n, n)), directed=False)[1][inv[:, 0]]


def is_gun(g, V):
    X = g['axes'](V); c = pieces(X, g['q']); n = c.max() + 1; lo = np.full((n, 3), 1e9); hi = -lo
    for k in range(3): np.minimum.at(lo, c, X[:, k]); np.maximum.at(hi, c, X[:, k])
    return np.array([g['pick'](lo[k], hi[k]) for k in range(n)])[c]


def gun_frame(g, q, move=True):
    """nose frame -> the gun's own: pivot at 0, bore along +x"""
    y, t = np.radians(g['rest']), np.radians(g['tilt']); X = q - np.array(g['pivot']) if move else q
    X = np.stack([X[..., 0] * np.cos(y) + X[..., 1] * np.sin(y), -X[..., 0] * np.sin(y) + X[..., 1] * np.cos(y), X[..., 2]], -1)
    return np.stack([X[..., 0] * np.cos(t) + X[..., 2] * np.sin(t), X[..., 1], -X[..., 0] * np.sin(t) + X[..., 2] * np.cos(t)], -1)


def lods_of(addon, hull):
    t = open(os.path.join(addon, hull + '.vmdl'), encoding='utf8').read(); base = hull.rsplit('/', 1)[0] + '/'
    names = [q for q in re.findall(r'_class = "RenderMeshFile"\s*name = "[^"]*"\s*filename = "([^"]+)"', t)]
    return t, [n.replace('_nogun.smd', '.smd') for n in names if n.startswith(base)]


def put(p, s):
    old = open(p, encoding='latin1', newline='').read() if os.path.exists(p) else None
    if old != s: open(p, 'w', encoding='latin1', newline='').write(s)
    return old != s


def split(addon):
    for g in GUNS:
        done = False
        for hull in g['hulls']:
            if not os.path.exists(os.path.join(addon, hull + '.vmdl')): print('no', hull); continue
            t, names = lods_of(addon, hull); parts = []
            for n in names:
                head, mats, tri, V, N, T = read_smd(os.path.join(addon, n)); s = is_gun(g, V)
                if not s.any(): sys.exit('no gun found in ' + n)
                cut = n.replace('.smd', '_nogun.smd'); put(os.path.join(addon, cut), '\n'.join(head + [l for k, q in enumerate(tri) if not s[k] for l in q] + ['end']) + '\n')
                t = re.sub(r'(filename = ")%s"' % re.escape(n), r'\1%s"' % cut, t); parts.append((mats[s], g['axes'](V[s]), g['axes'](N[s]), T[s])); print('%-52s %6d triangles, the gun %5d' % (n, len(tri), s.sum()))
            p = os.path.join(addon, hull + '.vmdl')
            if open(p, encoding='utf8').read() != t: open(p, 'w', encoding='utf8', newline='\n').write(t)
            if done: continue
            done = True; name = g['out'].rsplit('/', 1)[1]; meshes = lods = ''; used = set(); parts = [q for k, q in enumerate(parts) if len(parts) <= len(LOD_AT) or k != 1]        # (one LOD too many: the second goes)
            for k, (m, V, N, T) in enumerate(parts):
                X, Y = gun_frame(g, V), gun_frame(g, N, False); sm = lambda q: np.stack([q[..., 1], -q[..., 0], q[..., 2]], -1); X, Y = sm(X), sm(Y); fn = g['out'] + ('_lod%d' % k) + '.smd'; used |= set(m)
                put(os.path.join(addon, fn), 'version 1\nnodes\n0 "root" -1\nend\nskeleton\ntime 0\n0 0 0 0 0 0 0\nend\ntriangles\n' + ''.join('%s\n%s' % (m[i], ''.join('0 %.4f %.4f %.4f %.4f %.4f %.4f %.5f %.5f\n' % (*X[i, j], *Y[i, j], *T[i, j]) for j in range(3))) for i in range(len(m))) + 'end\n')
                meshes += MESH % ('%s_lod%d' % (name, k), fn); lods += LODG % ('%s_lod%d' % (name, k), LOD_AT[k])
            re_ = dict(re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', t)); rem = ''
            for m in sorted(used):
                to = re_.get(m) or re_.get(m + '.vmat') or re_.get(m.replace('.vmat', ''))
                if not to: sys.exit('no material for ' + m)
                rem += '\t\t\t\t\t\t\t{\n\t\t\t\t\t\t\t\tfrom = "%s"\n\t\t\t\t\t\t\t\tto = "%s"\n\t\t\t\t\t\t\t},\n' % (m if m.endswith('.vmat') else m + '.vmat', to)
            put(os.path.join(addon, g['out'] + '.vmdl'), '<!-- kv3 encoding:text:version{e21c7f3c-8a33-41c5-9977-a76d3a32aa0d} format:modeldoc41:version{12fc9d44-453a-4ae4-b4d9-7e2ac0bbd4e0} -->\n{\n\trootNode =\n\t{\n\t\t_class = "RootNode"\n\t\tchildren =\n\t\t[\n'
                '\t\t\t{\n\t\t\t\t_class = "MaterialGroupList"\n\t\t\t\tchildren =\n\t\t\t\t[\n\t\t\t\t\t{\n\t\t\t\t\t\t_class = "DefaultMaterialGroup"\n\t\t\t\t\t\tremaps =\n\t\t\t\t\t\t[\n' + rem + '\t\t\t\t\t\t]\n\t\t\t\t\t\tuse_global_default = false\n\t\t\t\t\t\tglobal_default_material = ""\n\t\t\t\t\t},\n\t\t\t\t]\n\t\t\t},\n'
                '\t\t\t{\n\t\t\t\t_class = "RenderMeshList"\n\t\t\t\tchildren =\n\t\t\t\t[\n' + meshes + '\t\t\t\t]\n\t\t\t},\n\t\t\t{\n\t\t\t\t_class = "LODGroupList"\n\t\t\t\tchildren =\n\t\t\t\t[\n' + lods + '\t\t\t\t]\n\t\t\t},\n\t\t]\n'
                '\t\tmodel_archetype = ""\n\t\tprimary_associated_entity = "prop_dynamic"\n\t\tdocument_sub_type = "ModelDocSubType_None"\n\t}\n}\n')
            X = gun_frame(g, parts[0][1]).reshape(-1, 3); print('%s: %d LODs, from %s to %s, muzzle at x %.1f, z %.1f' % (g['out'], len(parts), X.min(0).round(1), X.max(0).round(1), X[:, 0].max(), X[X[:, 0] > X[:, 0].max() - 1][:, 2].mean()))


def check(addon):
    bad = 0
    for g in GUNS:
        for hull in g['hulls']:
            t, names = lods_of(addon, hull)
            for n in names:
                a = len(read_smd(os.path.join(addon, n))[1]); cut = os.path.join(addon, n.replace('.smd', '_nogun.smd')); b = len(read_smd(cut)[1]) if os.path.exists(cut) else -1
                s = int(is_gun(g, read_smd(os.path.join(addon, n))[3]).sum()); ok = b >= 0 and a - b == s and '"%s"' % n.replace('.smd', '_nogun.smd') in t; bad += not ok; print('%s %-52s %d = %d + %d' % ('ok ' if ok else 'BAD', n, a, b, s))
        if not os.path.exists(os.path.join(addon, g['out'] + '.vmdl')): bad += 1; print('BAD no', g['out'])
    return bad


ENT = [("""                dyn('mv_wreck_ct_%d' % i, wreck,""", """                gun_part(tg, i, 'models/vehicles/apache/apache_chingun.vmdl', (px, py, pz), yaw, (100.0, 1.5, 40.0), 0.0)
"""), ("""                dyn('mv_wreck_t_%d' % i, wreck,""", """                if '/ext/' in h['body']: gun_part(tg, i, 'models/mv/ext/hip/hip_doorgun.vmdl', (px, py, pz), yaw, (118.7, 46.5, 61.5), 90.0)
""")]
ENT_DEF = ("""    # ---------------------------------------------------------------- helicopters on their pads
""", """    # the guns of the airframes as parts the script turns (tools/heli_guns.py; the numbers are src/09_cfg_guns.js PART.PIVOT). No model: no part
    def gun_part(tg, i, model, pad, yaw, piv, rest):
        if not M.have(model): return print('no %s: the gun stays in the hull (heli_guns.py split)' % model)
        gx, gy = PL.local(pad[0], pad[1], yaw, piv[0], piv[1]); dyn('mv_dgun_%s_%d' % (tg, i), model, (gx, gy, pad[2] + piv[2]), yaw + rest)
""")


def entities(p):
    s = open(p, encoding='utf8', newline='').read(); crlf = '\r\n' in s; s = s.replace('\r\n', '\n')
    if 'mv_dgun_' in s: print('the gun parts are in', p); return
    for a, add, after in [(*q, False) for q in ENT] + [(*ENT_DEF, True)]:
        if s.count(a) != 1: sys.exit('%d times in %s: %s' % (s.count(a), p, a.strip()[:80]))
        s = s.replace(a, a + add if after else add + a)
    open(p, 'w', encoding='utf8', newline='').write(s.replace('\n', '\r\n') if crlf else s); print('added to', p)


# ---------------------------------------------------------------- what they see
VS = '#version 330\nuniform mat4 mvp; in vec3 p; in vec3 n; in vec2 t; out vec3 N; out vec2 T; void main(){gl_Position=mvp*vec4(p,1);N=n;T=t;}'
FS = '#version 330\nuniform sampler2D tx; uniform float a; in vec3 N; in vec2 T; out vec4 o; void main(){vec4 c=texture(tx,T); if(a<.5&&c.a<.5)discard; vec3 n=normalize(N); float l=.62+.38*dot(n,normalize(vec3(.3,.4,.8)))+.12*n.x; o=vec4(c.rgb*l*1.35,a>.5?c.a*.8:1.);}'


class Scene:
    """a small viewer: back faces culled as CS2 does, 16:9 with CS2's 73.7 deg vertical field of view, near plane 15 u"""
    def __init__(s, addon, W=960, H=540):
        import moderngl
        s.gl = moderngl; s.addon = addon; s.c = moderngl.create_standalone_context(); s.W, s.H = W, H; s.pr = s.c.program(vertex_shader=VS, fragment_shader=FS); s.items = []; s.fbo = s.c.framebuffer([s.c.texture((W, H), 4)], s.c.depth_texture((W, H)))

    def tex(s, vmdl, mat):
        from PIL import Image
        t = open(os.path.join(s.addon, vmdl), encoding='utf8').read(); R = dict(re.findall(r'from = "([^"]+)"\s*to = "([^"]+)"', t)); p = R.get(mat) or R.get(mat + '.vmat'); q = open(os.path.join(s.addon, p), encoding='utf8').read()
        c = re.search(r'TextureColor\s+"([^"]+)"', q); tr = re.search(r'TextureTranslucency\s+"([^"]+)"', q); im = Image.open(os.path.join(s.addon, c.group(1))).convert('RGB'); im.thumbnail((1024, 1024))
        al = Image.open(os.path.join(s.addon, tr.group(1))).convert('L').resize(im.size) if tr else Image.new('L', im.size, 255); im.putalpha(al); return im, bool(tr) and 'F_ALPHA_TEST 1' not in q, 'F_RENDER_BACKFACES 1' in q

    def _put(s, im, d, tr, two):
        from PIL import Image
        tx = s.c.texture(im.size, 4, im.transpose(Image.FLIP_TOP_BOTTOM).tobytes()); tx.build_mipmaps(); tx.filter = (s.gl.LINEAR_MIPMAP_LINEAR, s.gl.LINEAR); tx.anisotropy = 8
        s.items.append((tr, two, tx, s.c.vertex_array(s.pr, [(s.c.buffer(d.astype('f4').tobytes()), '3f 3f 2f', 'p', 'n', 't')]))); s.items.sort(key=lambda q: q[0])

    def add(s, vmdl, smd, axes, move=lambda V: V, turn=lambda N: N):
        with s.c:
            _, m, _, V, N, T = read_smd(os.path.join(s.addon, smd)); V, N = move(axes(V)), turn(axes(N))
            for k in np.unique(m): q = m == k; im, tr, two = s.tex(vmdl, k); s._put(im, np.concatenate([V[q].reshape(-1, 3), N[q].reshape(-1, 3), T[q].reshape(-1, 2)], 1), tr, two)

    def ground(s, z, half=9000., step=200.):
        from PIL import Image, ImageDraw
        im = Image.new('RGBA', (64, 64), (96, 112, 66, 255)); ImageDraw.Draw(im).rectangle((0, 0, 63, 63), outline=(70, 84, 50, 255), width=3)
        with s.c: s._put(im, np.array([[x, y, z, 0, 0, 1, x / step, y / step] for x, y in ((-half, -half), (half, -half), (half, half), (-half, -half), (half, half), (-half, half))]), False, True)

    def shot(s, eye, pitch, yaw, label, fov=73.7, near=15., cross=True):
        from PIL import Image, ImageDraw
        p, y = np.radians([pitch, yaw]); f = np.array([np.cos(p) * np.cos(y), np.cos(p) * np.sin(y), -np.sin(p)]); l = np.array([-np.sin(y), np.cos(y), 0]); R = np.eye(4); R[:3, :3] = [-l, np.cross(f, l), -f]; R[:3, 3] = -R[:3, :3] @ np.array(eye, float); g = 1 / np.tan(np.radians(fov / 2)); fa = 20000.
        P = np.array([[g * s.H / s.W, 0, 0, 0], [0, g, 0, 0], [0, 0, (fa + near) / (near - fa), 2 * fa * near / (near - fa)], [0, 0, -1, 0]])
        with s.c:
            s.fbo.use(); s.c.clear(.66, .72, .76, 1.); s.c.enable(s.gl.DEPTH_TEST | s.gl.BLEND); s.c.blend_func = s.gl.SRC_ALPHA, s.gl.ONE_MINUS_SRC_ALPHA; s.pr['mvp'].write((P @ R).T.astype('f4').tobytes())
            for tr, two, tx, va in s.items: (s.c.disable if two else s.c.enable)(s.gl.CULL_FACE); s.fbo.depth_mask = not tr; tx.use(); s.pr['a'] = 1. if tr else 0.; va.render()
            s.fbo.depth_mask = True; im = Image.frombytes('RGB', (s.W, s.H), s.fbo.read(components=3)).transpose(Image.FLIP_TOP_BOTTOM)
        d = ImageDraw.Draw(im); a, b = s.W // 2, s.H // 2
        if cross: d.line((a - 10, b, a + 10, b), fill=(255, 60, 40), width=2); d.line((a, b - 10, a, b + 10), fill=(255, 60, 40), width=2)
        d.rectangle((0, 0, s.W, 16), fill=(0, 0, 0)); d.text((5, 2), label, fill=(255, 255, 255)); return im


def turn_of(yaw, pitch):
    p, y = np.radians([pitch, yaw]); return np.array([[np.cos(p) * np.cos(y), -np.sin(y), np.sin(p) * np.cos(y)], [np.cos(p) * np.sin(y), np.cos(y), np.sin(p) * np.sin(y)], [-np.sin(p), 0, np.cos(p)]])


def scene(addon, g, hull, yaw, pitch, ground=-300.):
    """the hull with its gun part turned (deg from the nose, pitch + = down)"""
    s = Scene(addon); t, names = lods_of(addon, hull); R = turn_of(yaw, pitch); s.add(hull + '.vmdl', names[0].replace('.smd', '_nogun.smd'), g['axes']); s.add(g['out'] + '.vmdl', g['out'] + '_lod0.smd', HIP_AX, lambda V: V @ R.T + np.array(g['pivot']), lambda N: N @ R.T)
    s.ground(ground); return s


def eyes(addon, out):
    from PIL import Image
    I = []; hip, apa = GUNS
    for hull in hip['hulls']: s = scene(addon, hip, hull, 90, 0); I += [s.shot((178, 22, 118), 6, 0, hull.rsplit('/', 1)[1] + ' pilot BEFORE'), s.shot((162, 22, 87), 6, 0, hull.rsplit('/', 1)[1] + ' pilot now'), s.shot((162, 22, 87), 12, 50, 'looking left')]
    for dy, p in ((0, 8), (35, 20), (-38, 20), (0, 38)):
        s = scene(addon, hip, hip['hulls'][0], 90 + dy, p); e = np.array(hip['pivot']) + turn_of(90 + np.clip(dy, -38, 38), np.clip(p, -12, 25)) @ np.array([-22, 0, 14.5]); I += [s.shot(e, p, 90 + dy, 'door gunner, %d deg along, %d down' % (dy, p)), s.shot((210, 150, 95), 14, -122, 'the same from outside', cross=False)]
    for dy, p in ((0, 10), (60, 20), (-100, 25)): s = scene(addon, apa, apa['hulls'][0], dy, min(p, 24)); I += [s.shot((114, 0, 92), p, dy, 'AH-64 gunner BEFORE'), s.shot((100, 0, 6), p, dy, 'AH-64 gunner now, yaw %d' % dy), s.shot((230, -150, 20), -4, 146, 'the same from outside', cross=False)]
    s = scene(addon, apa, apa['hulls'][0], 0, 0); I += [s.shot((158, 0, 112), 6, 0, 'AH-64 pilot (unchanged)')]
    w, h = 640, 360; S = Image.new('RGB', (4 * w, -(-len(I) // 4) * h)); [S.paste(q.resize((w, h), Image.LANCZOS), (k % 4 * w, k // 4 * h)) for k, q in enumerate(I)]; S.save(out); print(out)


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2: sys.exit(__doc__)
    if a[0] == 'split': split(a[1])
    elif a[0] == 'entities': entities(a[1])
    elif a[0] == 'check': sys.exit(1 if check(a[1]) else 0)
    elif a[0] == 'eyes': eyes(a[1], a[2])
    else: sys.exit(__doc__)
