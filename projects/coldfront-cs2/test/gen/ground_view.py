"""ground_view.py: pictures of a generated .vmap with stock ground textures, their blend paint and tint, sun shadow and haze, on the graphics card.

  python test/gen/ground_view.py [map.vmap] [--out folder] [--shot name=x,y,z,yaw,pitch[,fov]] [--only a,b] [--eye name=x,y,yaw,pitch]   (--eye: 64 u over the ground at that place)
Default shots: a man's eye at each flag, base, bridge, crossing and the ford; the gunship's orbit (radius 3,200, height 3,200) from six sides; straight down. Places come from the layout.
Colour pictures and heights of the layers come from the install; the blend rule is a close guess of csgo_environment_blend. Props: track pieces as their real mesh.
Our own materials and pictures are read from the folders of tools/own_addon.py and the map's own addon folder; static props show their picture with its cut-out and their tint.
Magenta = back of a face (a hole or a wrong winding). Rendered offline; it is not the look in CS2. AI-generated (Claude) for skink52."""
import argparse, json, math, os, re, subprocess, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT + '/tools/gen')
import ctx as X
import numpy as np, moderngl
from PIL import Image
import geo, ground_mats as GM, view
import shapes as S

OWN = [os.environ.get('COLDFRONT_GROUND2_OUT', X.PROJECT + '/models/ground/out/addon'), os.environ.get('COLDFRONT_WINTER', 'F:/CS2Offload/coldfront_partb_20261228/winter/addon')] + [os.environ.get('COLDFRONT_WORK', 'D:/work/warfare3') + '/own/' + q for q in ('ground/out', 'houses/out', 'aa/src/out', 'tanks/out', 'launchers/out')]
BASE = 'D:/work/warfare3/gen/ground'; CACHE = BASE + '/texcache'; VPK = X.CS2 + '/game/csgo'
VS = '''#version 330
in vec3 p, n; in vec2 t; in vec4 b, c; uniform mat4 m, sm; out vec3 N, W, Q; out vec2 T; out vec4 B, C;
void main(){ N = n; W = p; T = t; B = b; C = c; vec4 q = sm * vec4(p + n * 1.5, 1.); Q = q.xyz * .5 + .5; gl_Position = m * vec4(p, 1.); }'''
FS = '''#version 330
in vec3 N, W, Q; in vec2 T; in vec4 B, C; out vec4 o; uniform sampler2DArray tex; uniform sampler2DShadow sh; uniform vec3 eye, sun; uniform vec4 sc[3]; uniform int layers, both, cut; uniform float soft;
vec4 L(int i){ return texture(tex, vec3(T * sc[i].xy, i)); }
float mixw(float w, float a, float b){ float t = w + (b - a) * 2.4 * w * (1. - w); return smoothstep(.5 - soft, .5 + soft, t); }
void main(){ vec3 n = normalize(N); if(!gl_FrontFacing && both == 0){ o = vec4(1., 0., 1., 1.); return; }
  vec4 k = L(0); if(cut == 1 && k.a < .45) discard; vec3 c = pow(k.rgb, vec3(2.2)); float h = k.a;
  if(layers > 1){ vec4 q = L(1); float f = mixw(B.x, h, q.a); c = mix(c, pow(q.rgb, vec3(2.2)), f); h = mix(h, q.a, f); }
  if(layers > 2){ vec4 q = L(2); float f = mixw(B.y, h, q.a); c = mix(c, pow(q.rgb, vec3(2.2)), f); }
  c *= pow(C.rgb, vec3(2.2)) * mix(1., .62, B.z);
  float s = 0.; for(int i = -1; i < 2; i++) for(int j = -1; j < 2; j++) s += texture(sh, Q + vec3(vec2(i, j) / 4096. * 1.3, -.0006)); s = (Q.x < 0. || Q.x > 1. || Q.y < 0. || Q.y > 1.) ? 1. : s / 9.;
  float d = max(dot(n, sun), 0.) * s; vec3 l = vec3(1.0, .93, .82) * 1.25 * d + mix(vec3(.20, .19, .17), vec3(.50, .55, .60), n.z * .5 + .5) * .9; vec3 v = normalize(eye - W);
  c = c * l + B.z * .10 * pow(1. - max(dot(n, v), 0.), 3.) * vec3(.6, .66, .7) * 3.;
  float f = clamp((distance(W, eye) - 900.) / 10100., 0., 1.); c = mix(c, vec3(.40, .45, .48), pow(f, 1.25) * .34); c = c * 1.25 / (1. + .25 * c); o = vec4(pow(c, vec3(1. / 2.2)), cut == 2 ? k.a : 1.); }'''
SV = '#version 330\nin vec3 p; uniform mat4 m; void main(){ gl_Position = m * vec4(p, 1.); }'


def ours(mat, size=1024):
    """a material of our own from its vmat and pictures: ([RGBA], [(u, v scale)], is it an overlay?) or None"""
    root = next((q for q in OWN if os.path.exists(q + '/' + mat)), None)
    if not root: return None
    at = lambda q: next((r + '/' + q for r in [root] + OWN if os.path.exists(r + '/' + q)), None) if q else None      # a snow material takes its lower layers from the ground's own pictures
    P = dict(re.findall(r'"?(\w+)"?\s+"([^"]*)"', open(root + '/' + mat, encoding='utf8', errors='replace').read())); im, sc = [], []; over = 'TextureTranslucency' in P and 'TextureColor' in P
    for k in ('1', '2', '3', ''):
        q = P.get('TextureColor' + k)
        if not q or not q.endswith(('.png', '.tga')) or not at(q): continue
        a = np.asarray(Image.open(at(q)).convert('RGB').resize((size, size)), np.uint8); h = P.get('TextureTranslucency') if over else P.get('TextureHeight' + k)
        h = np.asarray(Image.open(at(h)).convert('L').resize((size, size)), np.uint8) if at(h) else np.full((size, size), 128, np.uint8)
        im.append(np.dstack([a, h])); s = re.findall(r'[-\d.]+', P.get('g_vTexCoordScale' + k, '1 1')); sc.append((float(s[0]), float(s[1])))
    return (np.stack(im), np.array(sc), over) if im else None


def cutout(mat, size=512):
    """RGBA picture of a prop's material, alpha = its cut-out"""
    f = CACHE + '/prop_' + re.sub(r'\W', '_', mat) + '.png'
    if not os.path.exists(f):
        try:
            sh, P = GM.params(mat); k, v = GM.colours(P)[0]; a = GM.image(v, size)[0].convert('RGBA').resize((size, size)); t = next((P[q] for q in P if 'Translucency' in q), None); al = GM.image(t, size)[0].convert('L').resize((size, size)) if t else None
            if al: a.putalpha(al)
        except Exception as e: print('no picture', mat, e); a = Image.new('RGBA', (8, 8), (120, 116, 100, 255))
        a.save(f)
    a = np.asarray(Image.open(f)); return a[None]


def stock_overlay(mat):
    """a stock overlay carries its cut-out in the alpha of its colour picture"""
    try: return 'overlay' in GM.params(mat)[0]
    except Exception: return False


def layers(mat, size=1024):
    """([RGBA picture: colour + height], [(u scale, v scale)], colour layers) of a material, kept in a cache"""
    f = CACHE + '/' + re.sub(r'\W', '_', mat) + '.npz'
    if not os.path.exists(f):
        os.makedirs(CACHE, exist_ok=True); im, sc = [], []
        try: sh, P = GM.params(mat); cols = GM.colours(P)[:3]
        except Exception: P, cols = {}, []
        for k, v in cols:
            try: a = np.asarray(GM.image(v, size)[0].convert('RGB').resize((size, size)), np.uint8)
            except Exception as e: print('no picture', mat, k, e); continue
            q = re.sub(r'Color|BaseColor|Albedo', 'Height', k); q = re.sub(r'^g_tHeight$', 'g_tHeight1', q)
            try: h = np.asarray(GM.image(P[q], size)[0].convert('RGB').resize((size, size)), np.float32)[..., 0]
            except Exception: h = a.mean(2)
            h = (h - h.min()) / max(1, h.max() - h.min()) * 255; n = k[-1] if k[-1].isdigit() else '1'; s = P.get('g_vTexCoordScale' + n) or P.get('g_vTexCoordScale') or (1, 1)
            c = P.get('g_vTextureColorTint' + n) or (1, 1, 1)
            g = P.get('g_fTextureColorContrast' + n, 1.0); a = np.clip(((a / 255.0 - .5) * min(1.0, g) + .5) * np.array([float(x) ** (1 / 2.2) for x in c[:3]]) * 255, 0, 255)
            im.append(np.dstack([a, h]).astype(np.uint8)); sc.append((float(s[0]), float(s[1])))
        if not im: im, sc = [np.full((size, size, 4), 128, np.uint8)], [(1, 1)]
        np.savez_compressed(f, im=np.stack(im), sc=np.array(sc))
    z = np.load(f); return z['im'], z['sc']


def fix(f):
    """triangles of a flat loop that may be concave, wound as the loop is (view.fix turns the clockwise ones round)"""
    f = [tuple(q) for q in f]
    return geo.ear_clip(f) if S.area(f) > 0 else [tuple(len(f) - 1 - i for i in t)[::-1] for t in geo.ear_clip(f[::-1])][::1]


def load(path):
    d = X.dmx.DMX.load(path); out, props = {}, []
    for c in X.G.walk_nodes(X.G.world_of(d)):
        if c.type == 'CMapEntity':
            q = X.G.props_of(c)
            if q.get('classname') == 'prop_static': props.append((q.get('model'), c.get('origin'), c.get('angles'), c.get('scales') or (1, 1, 1), q.get('rendercolor') or '255 255 255', str(q.get('skin') or 'default').lower()))
        if c.type != 'CMapMesh': continue
        md = c.get('meshData'); mats = list(md.get('materials') or []); o = np.array(c.get('origin') or (0, 0, 0), float)
        def st(part, n): return next((np.array(s.get('data'), float) for s in md.get(part).get('streams') if s.get('semanticName') == n), None)
        fm = st('faceData', 'materialindex'); p = st('vertexData', 'position') + o; uv = st('faceVertexData', 'texcoord'); vi, nx = md.get('edgeVertexIndices'), md.get('edgeNextIndices')
        B, C, NR = st('faceVertexData', 'VertexPaintBlendParams'), st('faceVertexData', 'VertexPaintTintColor'), st('faceVertexData', 'normal')
        zero, one = np.zeros((len(uv), 4)), np.ones((len(uv), 4)); B = zero if B is None else B; C = one if C is None else C
        for k, e0 in enumerate(md.get('faceEdgeIndices')):
            m = mats[int(fm[k])]
            if m.startswith(X.T): continue
            q, e = [e0], nx[e0]
            while e != e0: q.append(e); e = nx[e]
            a = p[[vi[e] for e in q]]; n = np.cross(a - a[0], np.roll(a, -1, 0) - a[0]).sum(0); L = np.linalg.norm(n)
            if L < 1e-9: continue
            tri = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            if len(q) > 4: ax = int(np.argmax(np.abs(n))); r = [i for i in range(3) if i != ax]; tri = fix(a[:, r])
            nr = NR[q] if NR is not None else np.repeat((n / L)[None], len(q), 0); R = np.c_[a, nr, uv[q], B[q], C[q]]; out.setdefault(m, []).append(R[[i for t in tri for i in t]])
    return {m: np.vstack(v).astype('f4') for m, v in out.items()}, props


def prop_mesh(props):
    os.makedirs(CACHE, exist_ok=True); f = CACHE + "/props2.json"; b = json.load(open(f)) if os.path.exists(f) else {}; need = sorted({m + '_c' for m, *_ in props} - set(b))
    if need:
        json.dump(need, open(CACHE + '/in.json', 'w')); subprocess.run(['node', HERE + '/ground_props.mjs', CACHE + '/in.json', CACHE + '/out.json', VPK], check=True)
        b.update(json.load(open(CACHE + '/out.json'))); json.dump(b, open(f, 'w'))
    out = {}
    for m, at, an, sc, tint, skin in props:
        a, c = math.radians(an[1]), math.radians(an[0]); r = math.radians(an[2]); Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
        Ry = np.array([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]])
        R = Rz @ Ry @ np.array([[1, 0, 0], [0, math.cos(r), -math.sin(r)], [0, math.sin(r), math.cos(r)]])
        for g in b.get(m + '_c', ()):
            P = (np.array(g['P']).reshape(-1, 3) * np.array(sc)) @ R.T + np.array(at); I = np.array(g['I'], int); T = P[I].reshape(-1, 3, 3); uv = np.array(g.get('T') or np.zeros(len(P) * 2)).reshape(-1, 2)[I].reshape(-1, 3, 2); n = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])
            L = np.linalg.norm(n, axis=1); k = L > 1e-6; T, uv, n = T[k], uv[k], n[k] / L[k][:, None]
            q = T.reshape(-1, 3); col = [int(v) / 255 for v in str(tint).split()[:3]]
            mt = g['material'] if g['material'].endswith('.vmat') else g['material'] + '.vmat'; mt = mt.replace('poplar_branch.', 'poplar_branch_%s.' % skin) if skin in ('fall', 'winter') else mt         # the only stock model here with skins
            out.setdefault(mt, []).append(np.c_[q, np.repeat(n, 3, 0), uv.reshape(-1, 2), np.zeros((len(q), 4)), np.tile((*col, 1), (len(q), 1))])
    return {k: np.vstack(v).astype('f4') for k, v in out.items()}


def shots(C):
    d = C.d; e, h = {}, {}
    for f in d['flags']:
        x, y = f['at']; c = S.centre([q['at'] for q in f['spawns']]) if f.get('spawns') else (0, 0); a = math.degrees(math.atan2(y, x)) + 180 if math.hypot(x, y) > 200 else 40
        e['flag_' + f['id']] = (x + 90, y - 70, a, -3); e['flag_%s_back' % f['id']] = (x + 90, y - 70, a + 180, -3)
    for b, q in (('west', 1), ('east', -1)): p = S.centre([s['at'] if isinstance(s, dict) else s for s in d['bases'][b]['spawns']]); e['base_' + b] = (p[0] + 200 * q, p[1] + 300 * q,
            45 if q > 0 else 225, -3)
    b = d['bridges'][0]['line']; e['bridge'] = (b[0][0] + 330, b[0][1] - 330, 128, -2); w = d['water'][0]; f = w['fords'][0]; e['ford'] = (f[0], f[1] - 330, 75, -7)
    for i, g in enumerate(d['embankments'][0].get('crossings', [])): q = g['line']; m = S.at_s([p[:2] for p in q],
            S.cum([p[:2] for p in q])[-1] / 2 - 420); n = S.centre([p[:2] for p in q]); e['rail%d' % i] = (m[0], m[1], math.degrees(math.atan2(n[1] - m[1], n[0] - m[0])), -2)
    for k in range(6): a = math.radians(30 + 60 * k); h['orbit%d' % k] = (3200 * math.cos(a), 3200 * math.sin(a), 3200, 30 + 60 * k + 180 - 12, -42)
    h['down'] = (0, 0, 9500, 90, -89.9, 62); return e, h


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('map', nargs='?', default=BASE + '/mg_coldfront.vmap')
    ap.add_argument('--out', default=BASE + '/view')
    ap.add_argument('--shot', action='append', default=[]); ap.add_argument('--eye', action='append', default=[]); ap.add_argument('--only', default=''); a = ap.parse_args(); X.polite()
    os.makedirs(a.out, exist_ok=True)
    X.one_at_a_time(); G, props = load(a.map); C = X.Ctx(out=BASE + '/tmp', log=lambda s: None); X.polite(); eye, high = shots(C); only = [q for q in a.only.split(',') if q]; q = prop_mesh(props)
    num = lambda k: [float(v) for v in k.split('=')[1].split(',')]
    v = C.d['vault']; w = math.radians(v['yaw']); high['vault'] = (-150 * math.cos(w), -150 * math.sin(w), v['floor'] + 64, v['yaw'] + 8, -4, 80)
    g = next(p for p in C.d['passages'] if p['id'] == 'drain_w')['line']
    high['drain'] = (*S.at_s([tuple(x) for x in g[1:]], 60), v['floor'] + 64, math.degrees(math.atan2(g[2][1] - g[1][1], g[2][0] - g[1][0])), -6, 80)
    p = C.R.sharp[0]['at']; high['pit'] = (p[0] + 230, p[1] - 330, 190, 126, -26)
    if a.shot or a.eye: only = []                                                    # views of your own: all of them, and no others
    if a.shot or a.eye: eye, high = {k.split('=')[0]: num(k) for k in a.eye}, {k.split('=')[0]: num(k) for k in a.shot}
    try: import winter_mats as WM; tab = json.load(open(WM.W_OUT + '/winter.json'))['table']                  # share of snow the game shows for a paint value (winter_mats.py measured it): this shader mixes by share
    except Exception as e: print('no snow table', e); tab = {}
    for m, v in G.items():
        k = 'g_' + os.path.basename(m)[5:-5]
        if '/cf_w_' in m and k in tab: v[:, 9] = np.interp(v[:, 9], np.linspace(0, 1, 41), tab[k])
    P = np.vstack([v[:, :3] for v in G.values()]); up = np.vstack([v[:, :3] for k, v in G.items() if 'water' not in k])
    def ground(x, y): k = (np.abs(up[:, 0] - x) < 60) & (np.abs(up[:, 1] - y) < 60) & (up[:, 2] < C.ground(x, y) + 70); return float(np.median(up[k][:, 2])) if k.any() else C.ground(x, y)
    all_ = {k: (v[0], v[1], max(C.ground(v[0], v[1]), ground(v[0], v[1])) + 64, *v[2:]) for k, v in eye.items()}; all_.update(high)
    G.update({'prop:' + k: v for k, v in q.items()})
    c = moderngl.create_standalone_context(require=330); W, H = 1600, 900; pr = c.program(vertex_shader=VS, fragment_shader=FS); names = {}; sp = c.program(vertex_shader=SV); parts = []
    for m, v in sorted(G.items()):
        cut = int(m.startswith('prop:')); mine = None if cut else ours(m); cut = 2 if mine and mine[2] else cut; im, sc = (cutout(m[5:]), np.ones((1, 2))) if cut == 1 else mine[:2] if mine else layers(m)
        if not cut and not mine and stock_overlay(m): cut, im, sc = 2, cutout(m, 1024), np.ones((1, 2))
        if 'water' in m: im = np.tile(np.array([70, 84, 80, 128], np.uint8), (1, 4, 4, 1)); sc = np.ones((1, 2)); v = v.copy(); v[:, 10] = 1
        t = c.texture_array((im.shape[2], im.shape[1], im.shape[0]), 4, im.tobytes()); t.build_mipmaps(); t.anisotropy = 8; t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        b = c.buffer(v.tobytes())
        names[id(t)] = m; parts.append((c.vertex_array(pr, [(b, '3f 3f 2f 4f 4f', 'p', 'n', 't', 'b', 'c')]), c.vertex_array(sp, [(b, '3f 52x', 'p')]), t, sc, cut))
    parts.sort(key=lambda q: q[4] == 2)
    fb = c.framebuffer([c.renderbuffer((W, H), samples=4)], c.depth_renderbuffer((W, H), samples=4)); fin = c.framebuffer([c.renderbuffer((W, H))]); dt = c.depth_texture((4096, 4096))
    dt.compare_func = '<='; df = c.framebuffer(depth_attachment=dt)
    c.enable(moderngl.DEPTH_TEST); y, p = math.radians(205), math.radians(38); sun = (math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)); done = 0
    def ortho(q, r): f = -np.array(sun); s = np.cross(f, (0, 0, 1)); s /= np.linalg.norm(s); u = np.cross(s, f); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = s, u, -f; V[:3, 3] = -V[:3,
            :3] @ np.array(q, float); return np.diag([1 / r, 1 / r, -1 / 9000.0, 1.0]) @ V
    for n, s in all_.items():
        if only and n not in only: continue
        x, y, z, yaw, pitch = s[:5]; fov = s[5] if len(s) > 5 else 65; hi = z > 900; r = min(6500, 1.1 * z + 300) if hi else 1500
        k = min(4500, z / max(.05, math.tan(math.radians(max(1, -pitch))))) if hi else 1000
        sm = ortho((x + math.cos(math.radians(yaw)) * k, y + math.sin(math.radians(yaw)) * k, 0), r); df.use(); df.clear(depth=1.0); sp['m'].write(sm.T.astype('f4').tobytes())
        for q in parts:
            if q[4] == 0: q[1].render()
        fb.use(); fb.clear(.66, .70, .73, 1., 1.); M = view.matrix((x, y, z), yaw, pitch, fov, W / H, 4 if not hi else 40, 30000); pr['m'].write(M.T.astype('f4').tobytes())
        pr['sm'].write(sm.T.astype('f4').tobytes())
        pr['eye'] = (x, y, z); pr['sun'] = sun; pr['tex'] = 0; pr['sh'] = 1; dt.use(1); pr['soft'] = .22
        for va, _, t, sc, cut in parts: t.use(0); pr['cut'] = cut; (c.enable if cut == 2 else c.disable)(moderngl.BLEND); pr['both'] = int(cut > 0); pr['layers'] = len(sc); pr['both'] = int(cut > 0 or bool(re.search('foliage|leaf|branch|hedge|fence|wire|chain|glass',
                names[id(t)]))); pr['sc'] = [tuple(sc[min(i, len(sc) - 1)]) + (0, 0) for i in range(3)]; va.render()
        c.copy_framebuffer(fin, fb); Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(1).save('%s/%s.jpg' % (a.out, n), quality=88); done += 1
    print('%d triangles, %d props, %d pictures in %s (%s)' % (sum(len(v) for v in G.values()) // 3, len(props), done, a.out, c.info['GL_RENDERER']))


if __name__ == '__main__': main()
