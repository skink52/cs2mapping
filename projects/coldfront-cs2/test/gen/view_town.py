"""view_town.py: pictures of a generated .vmap with the stock textures, sun shadow and haze, on the graphics card. For looking at houses from eye height and from the orbit.

  python test/gen/view_town.py [map.vmap | fast] [--out folder] [--shot name=x,y,z,yaw,pitch[,fov]]
      [--shots file.json] [--only name,name] [--ground] [--props bounds]
fast = build the town in memory and draw it, without writing a map (four times quicker while working on a part).
Reads the written file with its own texture coordinates (so a crooked tile row shows here), textures from the install's pak01, static props as their real mesh in the mean colour of their picture.
A shot's z under 400 counts from the design's ground. --ground adds the design's height sheet under a town-only map. Back faces are drawn magenta: a hole or a wrong winding is loud. Red man = 72 u high.
Rendered offline; it is not the look in CS2. AI-generated (Claude) for skink52."""
import argparse, json, math, os, re, subprocess, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT + '/tools/gen')
import ctx as X
import numpy as np, moderngl
from PIL import Image
import town_mats, vtexread, view

CACHE = 'D:/work/warfare3/gen/town/tex/cache'; V = X.CS2 + '/game/csgo'
VS = '''#version 330
in vec3 p; in vec3 n; in vec2 t; uniform mat4 m, sm; out vec3 N, W, S; out vec2 T;
void main(){ N = n; W = p; T = t; vec4 q = sm * vec4(p + n * 1.5, 1.); S = q.xyz * .5 + .5; gl_Position = m * vec4(p, 1.); }'''
FS = '''#version 330
in vec3 N, W, S; in vec2 T; out vec4 o; uniform sampler2D tex; uniform sampler2DShadow sh; uniform vec3 eye, sun, tint; uniform float fog, glow, two;
void main(){ vec3 n = normalize(N); if(!gl_FrontFacing && two < .5){ o = vec4(1., 0., 1., 1.); return; }
  float s = 0.; for(int i = -1; i < 2; i++) for(int j = -1; j < 2; j++) s += texture(sh, S + vec3(vec2(i, j) / 4096. * 1.3, -.0006)); s = (S.x < 0. || S.x > 1. || S.y < 0. || S.y > 1.) ? 1. : s / 9.;
  vec3 c = pow(texture(tex, T).rgb, vec3(2.2)) * pow(tint, vec3(2.2)); float d = max(dot(n, sun), 0.) * s;
  vec3 l = vec3(1.0, .93, .82) * 1.05 * d + mix(vec3(.20, .19, .17), vec3(.50, .55, .60), n.z * .5 + .5) * .95 + glow; c = c * l;
  float f = clamp((distance(W, eye) - 900.) / 10100., 0., 1.); c = mix(c, vec3(.40, .45, .48), pow(f, 1.25) * .34 * fog); c = c * 1.15 / (1. + .25 * c); o = vec4(pow(c, vec3(1. / 2.2)), 1.); }'''
SV = '#version 330\nin vec3 p; uniform mat4 m; void main(){ gl_Position = m * vec4(p, 1.); }'


def picture(mat):
    """(RGB array, how it was found) of a material's colour picture, 512 px, kept in a cache"""
    f = CACHE + '/' + re.sub(r'\W', '_', mat) + '.png'
    if not os.path.exists(f):
        try:
            r = vtexread.refs(vtexread.vpk_read(mat + '_c')); c = [q for q in r if re.search(r'_color|_col[_.]|albedo', q)] or r
            im = vtexread.decode_vtex(vtexread.vpk_read(c[0] + '_c'), 0).convert('RGB')
            im = im.resize((min(1024, im.size[0]), min(1024, im.size[1])), Image.LANCZOS)
        except Exception: im = Image.new('RGB', (8, 8), (150, 150, 150))
        os.makedirs(CACHE, exist_ok=True); im.save(f)
    return Image.open(f).convert('RGB')


def load(path):
    """{material: float32 array (n * 3, 8)} and the static props of a map"""
    d = X.dmx.DMX.load(path); out, props = {}, []
    for c in X.G.walk_nodes(X.G.world_of(d)):
        if c.type == 'CMapEntity':
            q = X.G.props_of(c)
            if q.get('classname') == 'prop_static': props.append((q.get('model'), c.get('origin'), c.get('angles'), c.get('scales') or (1, 1, 1)))
        if c.type != 'CMapMesh': continue
        md = c.get('meshData'); mats = list(md.get('materials') or []); o = np.array(c.get('origin') or (0, 0, 0), float)
        def st(part, n): return next((np.array(s.get('data'), float) for s in md.get(part).get('streams') if s.get('semanticName') == n), None)
        fm = st('faceData', 'materialindex'); p = st('vertexData', 'position') + o; uv = st('faceVertexData', 'texcoord'); vi, nx = md.get('edgeVertexIndices'), md.get('edgeNextIndices')
        for k, e0 in enumerate(md.get('faceEdgeIndices')):
            m = mats[int(fm[k])]
            if m.startswith(X.T): continue
            q, e = [e0], nx[e0]
            while e != e0: q.append(e); e = nx[e]
            a = p[[vi[e] for e in q]]; n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); L = np.linalg.norm(n)
            if L < 1e-9: continue
            n = n / L; tri = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            if len(q) > 4:
                ax = int(np.argmax(np.abs(n))); r = [i for i in range(3) if i != ax]; tri = view.fix(a[:, r])
                tri = [t if np.dot(np.cross(a[t[1]] - a[t[0]], a[t[2]] - a[t[0]]), n) > 0 else (t[0], t[2], t[1]) for t in tri]
            out.setdefault(m, []).append(np.array([(*a[i], *n, *uv[q[i]]) for t in tri for i in t]))
    return {m: np.vstack(v).astype('f4') for m, v in out.items()}, props


def prop_mesh(props):
    """{material: triangles} of the static props: real meshes (dump_models.mjs), each in the mean colour of its picture"""
    f = CACHE + '/meshes.json'; b = json.load(open(f)) if os.path.exists(f) else {}; need = sorted({m for m, *_ in props} - set(b)); out = {}
    if need:
        os.makedirs(CACHE, exist_ok=True); a, o = CACHE + '/in.json', CACHE + '/out.json'; json.dump(need, open(a, 'w'))
        subprocess.run(['node', HERE + '/dump_models.mjs', a, o], check=True, capture_output=True); b.update(json.load(open(o))); json.dump(b, open(f, 'w'))
    for m, at, an, sc in props:
        for q in b[m].get('meshes', ()):
            p = np.array(q['P'], float).reshape(-1, 3)[np.array(q['I'])] * np.array(sc); y = math.radians(an[1]); c, s = math.cos(y), math.sin(y)
            p = np.stack([at[0] + c * p[:, 0] - s * p[:, 1], at[1] + s * p[:, 0] + c * p[:, 1], at[2] + p[:, 2]], 1)
            t = p.reshape(-1, 3, 3); n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.maximum(1e-9, np.linalg.norm(n, axis=1))[:, None]; k = 'prop:' + (q['mat'] or '?')
            out.setdefault(k, []).append(np.hstack([p, np.repeat(n, 3, 0), np.zeros((len(p), 2))]))
    return {k: np.vstack(v).astype('f4') for k, v in out.items()}


def fast(only=None):
    """({material: triangles}, props) of a town built in memory: the two calls that make map nodes are replaced by a recorder"""
    import importlib, vmesh
    C = X.Ctx(out='D:/work/warfare3/gen/town/tmp', look='full', log=lambda s: None); X.polite(); _C.append(C); rec = []
    X.vmesh.TEX_SIZE.update({k: tuple(v) for k, v in json.load(open(CACHE + '/size.json')).items()} if os.path.exists(CACHE + '/size.json') else {})
    def poly(v, f, m, scale=None, tex_axes=None, **kw): rec.append((v, f, m, scale, tex_axes))
    vmesh.polymesh_open, vmesh.mesh_node = poly, lambda *a, **k: None
    props = []; C.prop = lambda model, at, yaw=0.0, scale=1.0, *a, **kw: props.append((C.model(model) if model in X.MODELS else model, at, (0, yaw, 0), (scale,) * 3 if np.isscalar(scale) else scale))
    for q in ('town', 'play', 'light', 'ground'): importlib.import_module(q).plan(C)
    importlib.import_module('town').build(C); json.dump({k: list(v) for k, v in vmesh.TEX_SIZE.items()}, open(CACHE + '/size.json', 'w')); out = {}
    for v, f, m, sc, ax in rec:
        if m[0].startswith(X.T): continue
        v = np.array(v, float)
        for k, q in enumerate(f):
            a = v[q]; n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); L = np.linalg.norm(n)
            if L < 1e-9: continue
            n /= L; px = vmesh.tex_size(m[k])
            u, w = ax[k][:2] if ax and ax[k] else (((1, 0, 0), (0, -1, 0)) if abs(n[2]) > .7 else ((0, 1, 0), (0, 0, -1)) if abs(n[0]) > abs(n[1]) else ((1, 0, 0), (0, 0, -1)))
            uv = np.stack([a @ np.array(u) / (sc[k] * px[0]), a @ np.array(w) / (sc[k] * px[0])], 1); tri = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            if len(q) > 4:
                x = int(np.argmax(np.abs(n))); r = [i for i in range(3) if i != x]
                tri = [t if np.dot(np.cross(a[t[1]] - a[t[0]], a[t[2]] - a[t[0]]), n) > 0 else (t[0], t[2], t[1]) for t in view.fix(a[:, r])]
            i = [i for t in tri for i in t]; out.setdefault(m[k], []).append(np.hstack([a[i], np.tile(n, (len(i), 1)), uv[i]]))
    print(C.stats); [print('BAD', q) for q in C.bad[:20]]; [print('note', q) for q in C.notes]; return {m: np.vstack(v).astype('f4') for m, v in out.items()}, props


def sheet():
    """the design's height sheet at 32 u, coloured as grass or road"""
    C = view_ctx(); R = C.R; k = 4; Z = np.where(R.water > R.sheet, R.sheet, R.sheet)[::k, ::k]; x, y = R.xs[::k], R.ys[::k]; rd = R.road[::k, ::k] > 0; g, r, w = [], [], []
    for j in range(len(y) - 1):
        for i in range(len(x) - 1):
            a = np.array([(x[i], y[j], Z[j, i]), (x[i + 1], y[j], Z[j, i + 1]), (x[i + 1], y[j + 1], Z[j + 1, i + 1]), (x[i], y[j + 1], Z[j + 1, i])])
            n = np.cross(a[1] - a[0], a[3] - a[0]); n /= np.linalg.norm(n)
            q = np.array([(*a[c], *n, a[c][0] / 256, a[c][1] / 256) for c in (0, 1, 2, 0, 2, 3)]); (r if rd[j, i] else g).append(q)
    return {X.MATS['field'][0]: np.vstack(g).astype('f4'), X.MATS['cobble'][0]: np.vstack(r).astype('f4')}


_C = []
def view_ctx():
    if not _C: _C.append(X.Ctx(out='D:/work/warfare3/gen/town/tmp', log=lambda s: None)); X.polite()
    return _C[0]


def ortho(c, r, sun):
    f = -np.array(sun); s = np.cross(f, (0, 0, 1)); s /= np.linalg.norm(s); u = np.cross(s, f); V_ = np.eye(4); V_[0, :3], V_[1, :3], V_[2, :3] = s, u, -f; V_[:3, 3] = -V_[:3, :3] @ np.array(c, float)
    return np.diag([1 / r, 1 / r, -1 / 6000.0, 1.0]) @ V_


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map', nargs='?', default='D:/work/warfare3/gen/town/mg_coldfront.vmap')
    ap.add_argument('--out'); ap.add_argument('--shot', action='append', default=[]); ap.add_argument('--shots', default=HERE + '/town_shots.json')
    ap.add_argument('--only', default=''); ap.add_argument('--ground', action='store_true')
    a = ap.parse_args(); X.polite(); G, props = fast() if a.map == 'fast' else load(a.map); out = a.out or 'D:/work/warfare3/gen/town/view'; os.makedirs(out, exist_ok=True)
    shots = {k.split('=')[0]: [float(v) for v in k.split('=')[1].split(',')] for k in a.shot} or json.load(open(a.shots)); only = [q for q in a.only.split(',') if q]
    if a.ground:
        for m, v in sheet().items(): G[m] = np.vstack([G[m], v]) if m in G else v
    G.update(prop_mesh(props))
    c = moderngl.create_standalone_context(require=330); W, H = 1600, 900; pr = c.program(vertex_shader=VS, fragment_shader=FS); sp = c.program(vertex_shader=SV); parts = []
    for m, v in sorted(G.items()):
        if 'chainlink' in m: continue                                   # cut-out picture, both sides in one plane
        im = Image.new('RGB', (4, 4), tuple(int(v) for v in np.array(picture(m[5:])).reshape(-1, 3).mean(0))) if m.startswith('prop:') else picture(m)
        t = c.texture(im.size, 3, im.tobytes(), alignment=1); t.build_mipmaps(); t.anisotropy = 8; b = c.buffer(v.tobytes())
        parts.append((c.vertex_array(pr, [(b, '3f 3f 2f', 'p', 'n', 't')]), c.vertex_array(sp, [(b, '3f 20x', 'p')]), t, town_mats.TINT.get(m, (1, 1, 1)),
            .55 if '_lit' in m else 0.0, 1.0 if m.startswith('prop:') else 0.0))
    fb = c.framebuffer([c.renderbuffer((W, H), samples=4)], c.depth_renderbuffer((W, H), samples=4)); fin = c.framebuffer([c.renderbuffer((W, H))])
    dt = c.depth_texture((4096, 4096)); dt.compare_func = '<='
    df = c.framebuffer(depth_attachment=dt); c.enable(moderngl.DEPTH_TEST); y, p = math.radians(205), math.radians(38); sun = (math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))
    for n, s in shots.items():
        if only and n not in only: continue
        x, y, z, yaw, pitch = s[:5]; z += view_ctx().ground(x, y) if z < 400 else 0; fov = s[5] if len(s) > 5 else 65; high = z > 700; r = 3800 if high else 1500
        d = min(4500, z / max(.05, math.tan(math.radians(max(1, -pitch))))) if high else 1000
        at = (x + math.cos(math.radians(yaw)) * d, y + math.sin(math.radians(yaw)) * d, 0); sm = ortho(at, r, sun); df.use(); df.clear(depth=1.0); sp['m'].write(sm.T.astype('f4').tobytes())
        for q in parts: q[1].render()
        fb.use(); fb.clear(.66, .70, .73, 1., 1.); M = view.matrix((x, y, z), yaw, pitch, fov, W / H, 4 if z < 700 else 40, 30000); pr['m'].write(M.T.astype('f4').tobytes())
        pr['sm'].write(sm.T.astype('f4').tobytes())
        pr['eye'] = (x, y, z); pr['sun'] = sun; pr['fog'] = 1.0; pr['tex'] = 0; pr['sh'] = 1; dt.use(1)
        for va, _, t, tint, glow, two in parts: t.use(0); pr['tint'] = tint; pr['two'] = two; pr['glow'] = glow; va.render()
        c.copy_framebuffer(fin, fb); Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(1).save('%s/%s.jpg' % (out, n), quality=88)
    print('%d triangles, %d props, %d pictures in %s (%s)' % (sum(len(v) for v in G.values()) // 3, len(props), len(only or shots), out, c.info['GL_RENDERER']))


if __name__ == '__main__': main()
