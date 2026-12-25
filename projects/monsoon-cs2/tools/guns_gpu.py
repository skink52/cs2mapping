"""GPU pictures (moderngl) of the emplaced guns with their real baked materials: turntable, single views, LOD chains. guns_review.py's shading model
(sun with shadow map, sky and ground light, metal reflections), but on the graphics card, so a 24-frame turntable takes seconds.

usage: python guns_gpu.py turn <set> <out.gif> [--n 36] [--size 900x640] [--pitch deg] [--yaw deg]    the set (guns_review.SETS) turning; also <out>_sheet.png, 8 views
       python guns_gpu.py shot <set> <out.png> <eye x,y,z> <target x,y,z> <fov> [--pitch deg] [--yaw deg] [--lod n]
       python guns_gpu.py lods <set> <out.png>                                             every LOD at the distance where CS2 switches to it
--pitch / --yaw: how far the gun part is raised / turned on its pivot. Do not run while vrad3.exe uses the card. AI-generated (Claude) for skink52.
"""
import sys, os, math
import numpy as np
import moderngl
from PIL import Image, ImageDraw
import guns_review as GR
import geo

VS = """#version 330
in vec3 p; in vec3 n; in vec2 uv; in vec4 t; uniform mat4 vp; uniform mat4 sm; out vec3 P; out vec3 N; out vec2 U; out vec4 T; out vec4 S;
void main(){ P = p; N = n; U = uv; T = t; S = sm * vec4(p + n * 0.15, 1.0); gl_Position = vp * vec4(p, 1.0); }"""
FS = """#version 330
in vec3 P; in vec3 N; in vec2 U; in vec4 T; in vec4 S; out vec4 o;
uniform sampler2D col; uniform sampler2D nrm; uniform sampler2D rma; uniform sampler2DShadow sh; uniform vec3 eye; uniform vec3 L; uniform int ground;
const vec3 SUN = vec3(1.0, .93, .80) * 3.4, ZEN = vec3(.36, .52, .80), HOR = vec3(.80, .84, .86), GND = vec3(.20, .17, .13);
vec3 sky(vec3 d, float r){ float b = .03 + r * .75; float t = smoothstep(0., 1., clamp((d.z + b) / (2. * b), 0., 1.)); return mix(GND, HOR + (ZEN - HOR) * pow(clamp(d.z, 0., 1.), .6), t); }
float hash(vec2 q){ return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
float vn(vec2 q){ vec2 i = floor(q), f = fract(q); f = f * f * (3. - 2. * f); return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y); }
void main(){
  vec3 V = normalize(eye - P), Ng = normalize(N), c; float ro, me, ao; vec3 n = Ng;
  if (ground == 1) { float a = vn(P.xy * .02) + .5 * vn(P.xy * .09) + .25 * vn(P.xy * .5) + .12 * vn(P.xy * 2.1); c = vec3(.40, .335, .26) * (.62 + .42 * a); ro = .92; me = 0.; ao = 1.; }
  else {
    c = texture(col, U).rgb; vec3 r = texture(rma, U).rgb; ro = r.r; me = r.g; ao = r.b; vec3 m = texture(nrm, U).xyz * 2. - 1.;
    vec3 t = normalize(T.xyz - Ng * dot(T.xyz, Ng)), b = cross(Ng, t) * T.w; n = normalize(t * m.x + b * m.y + Ng * m.z); }
  c = pow(clamp(c, 0., 1.), vec3(2.2)); float v = 0.; vec3 q = S.xyz / S.w * .5 + .5;
  for (int i = -1; i < 2; i++) for (int j = -1; j < 2; j++) v += texture(sh, vec3(q.xy + vec2(i, j) / 4096., q.z - .0006)); v /= 9.; if (any(lessThan(q.xy, vec2(.002))) || any(greaterThan(q.xy, vec2(.998)))) v = 1.;
  float nl = clamp(dot(n, L), 0., 1.) * v * step(0., dot(Ng, L)), nv = clamp(dot(n, V), .02, 1.); vec3 H = normalize(L + V); float nh = clamp(dot(n, H), 0., 1.), vh = clamp(dot(V, H), 0., 1.), a = pow(clamp(ro, .08, 1.), 2.);
  float D = a * a / (3.14159 * pow(nh * nh * (a * a - 1.) + 1., 2.)), k = a / 2., G = 1. / ((nl * (1. - k) + k) * (nv * (1. - k) + k) * 4.); vec3 F0 = mix(vec3(.04), c, me), F = F0 + (1. - F0) * pow(1. - vh, 5.);
  vec3 R = reflect(-V, n), Fe = F0 + (max(vec3(1. - ro), F0) - F0) * pow(1. - nv, 5.); float so = clamp(pow(nv + ao, 2. * ro + .5) - 1. + ao, 0., 1.);
  vec3 l = c * (1. - me) * (SUN * nl / 3.14159 * 1.15 + sky(n, 1.) * .75 * ao) + F * D * G * nl * SUN + sky(R, ro) * .75 * Fe * so;
  l *= .95 * .8; l = clamp(l * (2.51 * l + .03) / (l * (2.43 * l + .59) + .14), 0., 1.); o = vec4(pow(l, vec3(1. / 2.2)), 1.); }"""
VSD = """#version 330
in vec3 p; uniform mat4 vp; void main(){ gl_Position = vp * vec4(p, 1.0); }"""
FSD = "#version 330\nvoid main(){}"


def look(eye, tgt):
    f = np.asarray(tgt, float) - eye; f /= np.linalg.norm(f); up = np.array([0, 0, 1.0]) if abs(f[2]) < 0.99 else np.array([1.0, 0, 0]); r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[0, :3], M[1, :3], M[2, :3] = r, u, -f; M[:3, 3] = -M[:3, :3] @ np.asarray(eye, float); return M


def persp(fov, asp, n=2.0, f=8000.0):
    t = 1 / math.tan(math.radians(fov) / 2); M = np.zeros((4, 4)); M[0, 0] = t; M[1, 1] = t * asp; M[2, 2] = -(f + n) / (f - n); M[2, 3] = -2 * f * n / (f - n); M[3, 2] = -1; return M


def ortho(r, d): return np.diag([1 / r, 1 / r, -1 / d, 1.0])


def tangents(m, uv):
    P, T = m.V[m.F], uv[m.F]; e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]; d1, d2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]; r = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]; s = np.where(r < 0, -1.0, 1.0)
    t = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) * s[:, None]; b = -(e2 * d1[:, :1] - e1 * d2[:, :1]) * s[:, None]; n = m.N[m.F].mean(1); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
    return np.repeat(np.column_stack([t, np.where((np.cross(n, t) * b).sum(1) < 0, -1.0, 1.0)]), 3, 0)


class Stage:
    def __init__(s, W, H, ss=2):
        s.c = moderngl.create_standalone_context(); s.W, s.H, s.ss = W, H, ss; s.pr = s.c.program(VS, FS); s.pd = s.c.program(VSD, FSD); s.tex = {}
        s.f = s.c.framebuffer([s.c.texture((W * ss, H * ss), 4)], s.c.depth_renderbuffer((W * ss, H * ss))); s.sd = s.c.depth_texture((4096, 4096)); s.sd.compare_func = '<='; s.sd.repeat_x = s.sd.repeat_y = False; s.sf = s.c.framebuffer(depth_attachment=s.sd)

    def textures(s, b):
        if id(b) not in s.tex:
            q = []
            for a in (b['color'], b['normal'] * 0.5 + 0.5, np.stack([b['rough'], b['metal'], b['ao']], -1)):
                t = s.c.texture(a.shape[1::-1], 3, (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8).tobytes()); t.build_mipmaps(); t.anisotropy = 16.0; q.append(t)
            s.tex[id(b)] = q
        return s.tex[id(b)]

    def draw(s, items, eye, tgt, fov, sun=(0.45, -0.55, 0.75), gz=0.02):
        """items: [(mesh, uv, baked)] in world place"""
        L = np.asarray(sun, float); L /= np.linalg.norm(L); lo = np.min([m.V.min(0) for m, _, _ in items], 0); hi = np.max([m.V.max(0) for m, _, _ in items], 0); cen = (lo + hi) / 2; rad = np.linalg.norm(hi - lo) * 0.6
        SM = ortho(rad, rad * 2) @ look(cen + L * rad * 1.5, cen); SM[2, 3] += -0.0; VPm = persp(fov, s.W / s.H) @ look(np.asarray(eye, float), tgt); va = []
        for m, uv, b in items:
            v = np.column_stack([m.V[m.F].reshape(-1, 3), m.N[m.F].reshape(-1, 3), uv[m.F].reshape(-1, 2), tangents(m, uv)]).astype('f4'); va.append((s.c.buffer(v.tobytes()), b))
        g = np.array([(-1, -1), (1, -1), (1, 1), (-1, -1), (1, 1), (-1, 1)], float) * 6000 + cen[:2]; g = np.column_stack([g, np.full(6, gz), np.tile([0, 0, 1.0, 0, 0, 1, 0, 0, 1], (6, 1))]).astype('f4')
        s.c.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE); s.sf.use(); s.sf.clear(depth=1.0); s.pd['vp'].write(SM.T.astype('f4').tobytes())
        for q, _ in va: s.c.vertex_array(s.pd, [(q, '3f 9x4', 'p')]).render()
        s.f.use(); s.f.clear(0.60, 0.70, 0.80, 1.0); p = s.pr; p['vp'].write(VPm.T.astype('f4').tobytes()); p['sm'].write(SM.T.astype('f4').tobytes()); p['eye'].value = tuple(map(float, eye)); p['L'].value = tuple(L)
        for i, n in enumerate(('col', 'nrm', 'rma', 'sh')): p[n].value = i
        s.sd.use(3)
        for q, b in va:
            for i, t in enumerate(s.textures(b)): t.use(i)
            p['ground'].value = 0; s.c.vertex_array(p, [(q, '3f 3f 2f 4f', 'p', 'n', 'uv', 't')]).render()
        q = s.c.buffer(g.tobytes()); p['ground'].value = 1; s.c.vertex_array(p, [(q, '3f 3f 2f 4f', 'p', 'n', 'uv', 't')]).render(); q.release(); [q.release() for q, _ in va]
        im = Image.frombytes('RGBA', (s.W * s.ss, s.H * s.ss), s.f.color_attachments[0].read()).transpose(Image.FLIP_TOP_BOTTOM).convert('RGB'); return im.resize((s.W, s.H), Image.BOX)


def scene(key, pitch=None, yaw=0.0, lod=0):
    """the set's parts in place; pitch (degrees up) and yaw move the gun part (the second one)"""
    out = []
    for i, (n, t, p) in enumerate(GR.SETS[key][0]): out.append(GR.moved(GR.load(n, False, 0, lod), geo.rot('z', yaw * (i > 0)) @ GR.ry(p if pitch is None or not i else -pitch), t))
    return out


def main(a):
    opt = {}
    for f in ('--n', '--size', '--pitch', '--yaw', '--lod'):
        if f in a: i = a.index(f); opt[f[2:]] = a[i + 1]; a = a[:i] + a[i + 2:]
    pitch = float(opt['pitch']) if 'pitch' in opt else None; yaw = float(opt.get('yaw', 0)); W, H = map(int, opt.get('size', '900x640').split('x')); st = Stage(W, H)
    if a[0] == 'shot':
        v = lambda s: tuple(float(x) for x in s.split(',')); st.draw(scene(a[1], pitch, yaw, int(opt.get('lod', 0))), v(a[3]), v(a[4]), float(a[5])).save(a[2])
    elif a[0] == 'turn':
        it = scene(a[1], pitch, yaw); lo = np.min([m.V.min(0) for m, _, _ in it], 0); hi = np.max([m.V.max(0) for m, _, _ in it], 0); c = (lo + hi) / 2; r = np.linalg.norm(hi - lo) * 0.5; n = int(opt.get('n', 36))
        eye = lambda q, e=0.36: c + np.array([math.cos(q), math.sin(q), e]) * r * 2.15
        fr = [st.draw(it, eye(2 * math.pi * i / n), c - np.array([0, 0, r * 0.05]), 40) for i in range(n)]; fr[0].save(a[2], save_all=True, append_images=fr[1:], duration=90, loop=0)
        sh = Image.new('RGB', (W * 4, H * 2))
        for i in range(8): sh.paste(st.draw(it, eye(2 * math.pi * (i + 0.5) / 8, 0.36 if i % 2 else 0.16), c - np.array([0, 0, r * 0.05]), 40), (W * (i % 4), H * (i // 4)))
        sh.save(os.path.splitext(a[2])[0] + '_sheet.png')
    elif a[0] == 'lods':
        sw = [250.0] + [t * 16 for t in __import__('p_guns2').LOD_T[1:]]; sh = Image.new('RGB', (W * 4, H * 2)); d = ImageDraw.Draw(sh)
        for l in range(4):          # above: close up; below: as big as it is on a 1080p screen at the switch, four times enlarged
            it = scene(a[1], pitch, yaw, l); c = np.array([5, 0, 48.0]); u = np.array([0.72, 0.66, 0.22]); sh.paste(st.draw(it, c + u * 260, c, 42), (W * l, 0))
            D = sw[l] * 14.4 if l else 250.0; fov = 2 * math.degrees(math.atan(math.tan(math.radians(53)) * W / 4 / 1920.0)); sh.paste(st.draw(it, c + u * D * 1.0, c, fov), (W * l, H)); d.text((W * l + 8, H + 6), 'LOD%d at %d u, where it switches in (1080p pixels, 4 x)' % (l, D), fill=(255, 255, 255)); d.text((W * l + 8, 6), 'LOD%d %d tris' % (l, sum(len(m.F) for m, _, _ in it)), fill=(255, 255, 255))
        sh.save(a[2])
    else: print(__doc__); return 2
    print('->', a[2])


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
