"""play_view.py: lit pictures of the generated map with its 3D sky, on the graphics card: sun shadow, overcast sky with the dark bank, both fogs, exposure, stand-ins and lamps.

  python test/gen/play_view.py <folder of run_gen> [--shot name=x,y,z,yaw,pitch[,fov]] [--set eye|air|all|nav] [--clips] [--lamps red|amber|off] [--own-sky|--stock-sky]
Eye pictures stand 64 u over the ground. --clips draws player clips blue, --set nav draws the NONAV boxes from above. Colours are the plan's (DESIGN section 12), light is one sun with
shadow plus a sky term: it shows shapes, sight lines, contrast and fog, not the look in CS2. AI-generated (Claude) for skink52."""
import argparse, json, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(os.path.dirname(HERE)) + '/tools/gen')
import view, play, play_sky, light, town_mats, ground_look
import ctx as X, shapes as S
import numpy as np, moderngl
from PIL import Image

HEX = dict(field='6f7350', meadow='7a7a55', far='6b7054', asphalt='4c4e50', cobble='66635d', slab='8d8a82', dirt='5d4f3e', ballast='5f5a55', sett='625c55', plaster='ddd6c8', plaster_b='c2baa8',
    brick='8c5647', panel='a9a79f', stone='8f897d', tile='7e4435', roof_flat='77766f', corrugated='7d837f', boards='6d5a45', floor_in='7a6650', cellar='8b8478', cover='6d5a45', salt='e4e2da',
    bark='4b4036', crown='7d6a35', water='46525a', iron='3b3d3f', paint='d8d4c4', gully='b3b5b1', spruce='34413a', glow='ff5030', stubble='8d7f5c', furrow='6b5a45',
    g_field='6f7350', g_dirt='76705a', g_mud='5a4c3c', g_yard='6d675c', g_fan='6b665e', g_sett='66615a', g_asph='4c4e50', g_slab='8a877e', g_base='8d8a82', g_ballast='565049',
            g_plough='7b6a4e', g_salt='d9d7ce', g_line='d0ccbc',
    g_kerb='8f8c85', g_plank='6d5a45', g_mason='9a9283', w_white='ddd6c8', w_cream='dccfa8', w_warm='cbc3b4', w_tan='c4a988', w_green='b8bd9c', w_ochre='bf9560', e_render='b9b2a3',
            e_grey='9c9a93', e_pale='c2baa8',
    e_olive='8b9273', e_blue='8b9ca6', brick_r='85503f', brick_w='a08a78', rubble='837b6d', ashlar='9a9283', plinth='77726a', slabs='a5a39b', siding='9d9c96', concrete='9b9991',
            inside='b8b09f', inside_g='9b9c97', r_red='7e4435',
    r_brown='6e4a3a', r_slate='54575b', r_scale='6b4438', r_eternit='85837d', r_felt='5b5b58', r_tin='7d837f', timber='4a3d30', timber_r='6d3a2c', fascia='4a3d30', barge='5c4c3b',
            planks='6d5a45', planks_d='54473a', frame='c9c5b8',
    frame_d='4a3d30', sill='8a877f', sh_green='4e6450', sh_red='6d3a2c', sh_blue='3f6078', shutter_m='7b7f82', pane='39424a', pane_lit='e0b060', saltw='e0ded6', hedge='4b5a38',
            straw='a8935c', earth='5a4c3c')
SHOTS = {'west_base': (-4500, -3380, 25), 'east_base': (4500, 3380, 205), 'A': (-2300, -1240, 60), 'B': (-1890, 1565, -40), 'C': (-60, -120, -42), 'C_north': (60, 120, 120), 'D': (1896, -1572, -35),
    'E': (2300, 1240, 215), 'west_gate': (-3300, -2620, -20), 'patrol_road': (3780, 2300, -68), 'bridge': (-1400, 1285, -42), 'ring': (-1330, -560, 92), 'radar_hill': (-1500, 2400, -60),
    'chapel_lane': (600, 2150, -105), 'mill_lane': (-600, -2150, 75), 'mountain': (1700, -2600, -36)}
VS = '#version 330\nin vec3 p; in vec3 n; in vec3 c; uniform mat4 m; uniform float k; out vec3 N, C, P; void main(){ N = n; C = c; P = p * k; gl_Position = m * vec4(P, 1.0); }'
FS = '''#version 330
in vec3 N, C, P; out vec4 o; uniform vec3 eye, sun, sunc, skyc, fogc; uniform sampler2DShadow sh; uniform mat4 ms; uniform vec4 g, q; uniform float far, ex, glow; uniform sampler2D pano;
float fog(vec4 f, float d){ return f.z * pow(clamp((d - f.x) / (f.y - f.x), 0., 1.), f.w); }
void main(){ vec3 n = normalize(N); if (C.r > .98 && C.b < .25) { o = vec4(C * 1.4, 1.); return; } float s = 0.; vec4 a = ms * vec4(P + n * 5., 1.); vec3 b = a.xyz * .5 + .5;
  if (far > .5) s = 1.; else for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) s += texture(sh, vec3(b.xy + vec2(i, j) / 2600., b.z - .0006)) / 9.;
  vec3 l = sunc * max(dot(n, sun), 0.) * s + skyc * (.62 + .38 * n.z); vec3 c = pow(C, vec3(2.2)) * l * ex; float d = distance(P, eye); vec3 v = normalize(P - eye);
  vec2 uv = vec2(.5 - atan(v.y, v.x) / 6.2831853, .5 - asin(max(v.z, .02)) / 3.1415927); vec3 sk = pow(textureLod(pano, uv, 4.).rgb, vec3(2.2));
  c = mix(c, pow(fogc, vec3(2.2)), fog(g, d)); if (far < .5) c = mix(c, sk, fog(q, d)); c = c * (1. + c * .12) / (1. + c * .42); o = vec4(pow(c, vec3(1. / 2.2)), 1.); }'''
SKYV = '#version 330\nin vec2 p; out vec2 u; void main(){ u = p; gl_Position = vec4(p, .9999, 1.); }'
SKYF = '''#version 330
in vec2 u; out vec4 o; uniform sampler2D pano; uniform mat4 mi; uniform vec3 eye;
void main(){ vec4 a = mi * vec4(u, 1., 1.); vec3 v = normalize(a.xyz / a.w - eye); o = texture(pano, vec2(.5 - atan(v.y, v.x) / 6.2831853, .5 - asin(clamp(v.z, -1., 1.)) / 3.1415927)); }'''
FLATF = '#version 330\nin vec3 N, C, P; out vec4 o; uniform float al; void main(){ o = vec4(C * (.75 + .25 * abs(normalize(N).z)), al); }'
BOUNDS = {'hull': ((-142, -66, 20), (144, 66, 105)), 'turret': ((-49, -40, 0), (143, 40, 36)), 'barrel': ((-10, -5, -5), (120, 5, 5)), 'drum': ((-17, -17, 0), (17, 17, 48)),
        'box': ((-22, -22, 0), (22, 22, 44)),
    'man': ((-14, -10, 0), (14, 10, 72)), 'pole': ((-5, -5, 0), (5, 5, 300))}


def colours():
    """material path -> colour, for the full look and the grey one"""
    out = {}; X.MATS.update(ground_look.MATS_G)
    for k, m in X.MATS.items(): c = HEX.get(k); out[m[0]] = tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)) if c else pale(view.colour(m[0]))
    for k, v in (('floor', '7b7f70'), ('road', '55575a'), ('wall', 'c8c2b4'), ('part', '8a6a58'), ('low', '8d8a80')): out[X.GREY[k][0]] = tuple(int(v[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return out


def pale(c): g = sum(c) / 3; return tuple(g + (v - g) * .3 for v in c)                    # a material this table does not know: nearly grey


def load(path, tools=False):
    """triangles of a file, kept beside it until the file changes"""
    key = path + ('.clip' if tools else '') + '.tri.npz'
    if os.path.exists(key) and os.path.getmtime(key) > max(os.path.getmtime(path), os.path.getmtime(__file__)): return np.load(key)['a']
    col, seen, clip, tool = colours(), view.colour, X.TOOL['clip'], X.T
    view.colour = lambda m: ((.2, .45, 1.) if m == clip else (9., 9., 9.)) if tools else col.get(m) or pale(seen(m))
    if tools: X.T = 'no such path'                          # view.triangles leaves tool materials out by this prefix; the rest is dropped by its colour below
    try: a = view.triangles(path)[0]
    finally: view.colour, X.T = seen, tool
    if tools: a = a[a[:, 6] < 2]
    np.savez(key, a=a); return a


def boxes(items):
    """triangles of coloured boxes: (bounds, origin, yaw, colour)"""
    out = []
    for (lo, hi), at, yaw, c in items:
        v, f, _ = X.P.translate(X.P.rotate_z(X.P.box(lo, hi, ''), yaw), at)
        for q in f:
            p = [np.array(v[i]) for i in q]; n = np.cross(p[1] - p[0], p[2] - p[0]); n = n / np.linalg.norm(n)
            for t in ((0, 1, 2), (0, 2, 3)): out += [(*p[i], *n, *c) for i in t]
    return np.array(out, 'f4').reshape(-1, 9)


def things(ents, lamps):
    out = []; olive, grey = (.36, .38, .27), (.4, .42, .43)
    for e in ents:
        n, at = e.get('name') or '', e['at']; yaw = e['yaw']
        if n.endswith('_hull'): out.append((BOUNDS['hull'], at, yaw, olive))
        elif n.endswith('_turret') and 'tank' in n: out.append((BOUNDS['turret'], at, yaw, olive))
        elif n.endswith('_barrel'): out.append((BOUNDS['barrel'], at, yaw, olive))
        elif n.startswith('cf_aa_') and n.endswith('_guns'): out += [(BOUNDS['drum'], (at[0], at[1], at[2] - 60), yaw, grey), (BOUNDS['barrel'], at, yaw, grey)]
        elif n.startswith('cf_pole_'): out.append((BOUNDS['pole'], at, 0, (.8, .8, .78)))
        elif n.startswith('cf_rack_') and '_t' not in n: out.append((BOUNDS['box'], at, yaw, (.3, .36, .26)))
        elif n.startswith('cf_flagspawn_') and int(n.split('_')[-1]) % 4 == 1: out.append((BOUNDS['man'], at, yaw, (.35, .42, .3)))
        elif n.startswith('cf_lamp_') and lamps != 'off' and n.endswith(lamps): r = 7; out.append((((-r, -r, -r), (r, r, r)), at, 0, (1., .2, .1) if lamps == 'red' else (1., .62, .2)))
    return boxes(out)


def entities(path):
    d = X.dmx.DMX.load(path); out = []
    for e in X.G.entities(d):
        p = X.G.props_of(e); a = e.get('angles') or (0, 0, 0); r = dict(cls=p.get('classname'), name=p.get('targetname'), at=[float(v) for v in e.get('origin')], yaw=float(a[1]))
        if r['cls'] == 'func_nav_markup' and p.get('navProperty_NavGen') == 'NONAV':
            v = np.array(next(s for s in e.get('children')[0].get('meshData').get('vertexData').get('streams') if s.get('semanticName') == 'position').get('data'), float) + r['at']
            r['box'] = [*v.min(0), *v.max(0)]
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('dir'); ap.add_argument('--shot', action='append', default=[])
    ap.add_argument('--set', default='all'); ap.add_argument('--clips', action='store_true'); ap.add_argument('--lamps', default='red'); ap.add_argument('--layout', default=X.LAYOUT)
    ap.add_argument('--stock-sky', action='store_true'); ap.add_argument('--out'); a = ap.parse_args(); C = X.Ctx(a.layout, a.dir + '/view_tmp', log=lambda s: None); X.polite(); L = C.d['light']
    name = a.dir + '/' + X.NAME; out = a.out or a.dir + '/view'; os.makedirs(out, exist_ok=True); A = load(name + '.vmap'); K = load(name + '_3dskybox.vmap'); E = entities(name + '.vmap')
    A = np.vstack([A, things(E, a.lamps)]); c = moderngl.create_standalone_context(require=330); W, H = 1600, 900; c.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
    h = lambda s: np.array([int(s.lstrip('#')[i:i + 2], 16) for i in (0, 2, 4)]) / 255
    pano = play_sky.panorama(C)
    if a.stock_sky: pano = np.broadcast_to((h(L['sky']['colour']) * 255).astype(np.uint8), pano.shape).copy()
    tx = c.texture((pano.shape[1], pano.shape[0]), 3, pano.tobytes()); tx.build_mipmaps(); tx.repeat_y = False
    pr = c.program(vertex_shader=VS, fragment_shader=FS); fl = c.program(vertex_shader=VS, fragment_shader=FLATF); sk = c.program(vertex_shader=SKYV, fragment_shader=SKYF); F = '3f 3f 3f'
    bufA, bufK = c.buffer(A.astype('f4').tobytes()), c.buffer(K.astype('f4').tobytes()); vA, vK = [c.vertex_array(pr, [(b, F, 'p', 'n', 'c')]) for b in (bufA, bufK)]
    quad = c.vertex_array(sk, [(c.buffer(np.array([-1, -1, 3, -1, -1, 3], 'f4').tobytes()), '2f', 'p')])
    # the sun's own picture: depth only
    sp, sy, _ = light.sun_angles(C); d = -np.array([math.cos(math.radians(sp)) * math.cos(math.radians(sy)), math.cos(math.radians(sp)) * math.sin(math.radians(sy)),
            -math.sin(math.radians(sp))]); r = np.cross((0, 0, 1), d); r /= np.linalg.norm(r); u = np.cross(d, r); R = 6200.0
    MS = np.eye(4); MS[0, :3], MS[1, :3], MS[2, :3] = r / R, u / R, -d / 9000; dep = c.depth_texture((8192, 8192)); dep.compare_func = '<='; sf = c.framebuffer(depth_attachment=dep)
    sf.use(); sf.clear(depth=1.)
    dm = c.program(vertex_shader='#version 330\nin vec3 p; uniform mat4 m; void main(){ gl_Position = m * vec4(p, 1.); }', fragment_shader='#version 330\nvoid main(){}')
    dm['m'].write(MS.T.astype('f4').tobytes())
    c.vertex_array(dm, [(bufA, '3f 24x', 'p')]).render()
    fb = c.framebuffer([c.renderbuffer((W, H), samples=8)], c.depth_renderbuffer((W, H), samples=8)); fin = c.framebuffer([c.renderbuffer((W, H))]); tx.use(0); dep.use(1); pr['pano'] = 0
    sk['pano'] = 0; pr['sh'] = 1; pr['ms'].write(MS.T.astype('f4').tobytes())
    pr['sun'] = tuple(d); pr['sunc'] = tuple(h(L['sun']['colour']) ** 2.2 * L['sun']['lux_like']); pr['skyc'] = tuple(h(L['sky']['colour']) ** 2.2 * L['sky']['strength'] * 1.5)
    pr['fogc'] = tuple(h(L['fog_colour'])); f = lambda q: (q['start'], q['end'], q['max'], q['exp'])
    over = None
    if a.clips: b = load(name + '.vmap', True); over = c.vertex_array(fl, [(c.buffer(b.astype('f4').tobytes()), F, 'p', 'n', 'c')])
    if a.set == 'nav': b = boxes([(((q['box'][0] + 4, q['box'][1] + 4, 700), (q['box'][2] - 4, q['box'][3] - 4, 710)), (0, 0, 0), 0, (.9, .3, .2) if q['box'][5] < 1400 else (.2, .5, .9))
            for q in E if 'box' in q]); over = c.vertex_array(fl, [(c.buffer(b.tobytes()), F, 'p', 'n', 'c')])
    shots = {}
    if a.shot: shots = {k.split('=')[0]: [float(v) for v in k.split('=')[1].split(',')] for k in a.shot}
    if not a.shot and a.set in ('eye', 'all'): shots.update({k: [x, y, C.stand(x, y) + 64 if k != 'bridge' else 64 + max(C.stand(x, y), 0), w, 3] for k, (x, y, w) in SHOTS.items()})
    if not a.shot and a.set in ('air', 'all'):
        for k in range(4): t = math.radians(45 + 90 * k); shots['orbit%d' % k] = [3200 * math.cos(t), 3200 * math.sin(t), 3200, 225 + 90 * k, -45, 70]
    def draw(n, M, eye):
        fb.use(); fb.clear(.7, .72, .74, 1., 1.); c.disable(moderngl.DEPTH_TEST); sk['mi'].write(np.linalg.inv(M).T.astype('f4').tobytes()); sk['eye'] = tuple(eye); quad.render()
        c.enable(moderngl.DEPTH_TEST); pr['m'].write(M.T.astype('f4').tobytes()); pr['eye'] = tuple(eye); pr['ex'] = 1.0
        g = f(L['gradient_fog']); pr['k'] = 16.; pr['far'] = 1.; pr['g'] = (4000., 26000., L['sky3d_fog']['max'], 1.2); vK.render();
        clear_depth(c, fb); pr['k'] = 1.; pr['far'] = 0.; pr['g'] = g; pr['q'] = f(L['cubemap_fog']); vA.render()
        if over:
            c.enable(moderngl.BLEND); fl['m'].write(M.T.astype('f4').tobytes()); fl['k'] = 1.; fl['al'] = .35
            c.disable(moderngl.CULL_FACE); over.render(); c.enable(moderngl.CULL_FACE); c.disable(moderngl.BLEND)
        c.copy_framebuffer(fin, fb); Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(1).save('%s/%s.jpg' % (out, n), quality=90)
    for n, s in shots.items(): x, y, z, yaw, pit = s[:5]; draw(n, view.matrix((x, y, z), yaw, pit, s[5] if len(s) > 5 else 56, W / H, 6, 60000), (x, y, z))
    if a.set == 'nav': k = 5200.0; draw('nav', np.array([[1 / k * H / W, 0, 0, 0], [0, 1 / k, 0, 0], [0, 0, -1 / 9000, 0], [0, 0, 0, 1.0]]), (0, 0, 6000))
    if len(shots) > 4: sheet(out, list(shots))
    print('%d + %d triangles, %d pictures in %s (%s)' % (len(A) // 3, len(K) // 3, len(shots), out, c.info['GL_RENDERER']))


def clear_depth(c, fb):
    """depth only: the 3D sky lies behind the whole map"""
    p = getattr(c, 'extra', None)
    if p is None:
        g = c.program(vertex_shader='#version 330\nin vec2 p; void main(){ gl_Position = vec4(p, 1., 1.); }', fragment_shader='#version 330\nout vec4 o; void main(){ o = vec4(0.); }')
        p = c.extra = c.vertex_array(g, [(c.buffer(np.array([-1, -1, 3, -1, -1, 3], 'f4').tobytes()), '2f', 'p')])
    fb.color_mask = (False,) * 4; fb.use(); c.depth_func = '1'; p.render(); c.depth_func = '<'; fb.color_mask = (True,) * 4; fb.use()


def sheet(out, names):
    w, h, n = 640, 360, 3; im = Image.new('RGB', (w * n, h * math.ceil(len(names) / n)))
    for i, k in enumerate(names): im.paste(Image.open('%s/%s.jpg' % (out, k)).resize((w, h), 1), (w * (i % n), h * (i // n)))
    im.save(out + '/sheet.jpg', quality=88)


if __name__ == '__main__': main()
