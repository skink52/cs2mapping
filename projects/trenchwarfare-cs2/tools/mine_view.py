"""Pictures of the new mines on the graphics card: the real meshes, textures, normal maps and lamps; shadows only from the lamps that have them in the map; bounce and exposure as in tools/room_view.py (fitted to two CS2 pictures).
usage: python mine_view.py <region.pkl of the patched map | plan> <out dir> [--shots name,name | --eye x,y,z,yaw,pitch,fov,name ..] [--size 1600x900] [--men]
  plan: straight from mine_plan / mine_mesh / mine_dress, without the ground. --blown: the charge rooms after the blast. CS2's own models (skink52's barrels, crates, wheelbarrow) stand there in one rust brown, in their real shape (mine_plan.stock; boxes of their size where the game cannot be read): a pile on the rails must not go unseen. Waits while vrad3.exe runs. A preview, not CS2. AI-generated (Claude) for skink52."""
import argparse, json, math, os, pickle, re, subprocess, sys, time
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths as MP                                    # noqa: E402
import mine_plan as P                                      # noqa: E402
ROOTS = [MP.NEW, os.path.join(MP.OUT, 'props', 'addon'), MP.ROOM, MP.ADDON, MP.CONTENT, r'C:\source1\cs2mapping\projects\trenchwarfare-cs2\out\pt24\room\addon']
SHOTS = {      # x, y, z of the eye, yaw, pitch, fov (horizontal): 64 over the floor = a standing man's eye
    '01_sap_mouth': (2150, -800, -16, 270, 6, 90), '02_sap_down': (2152, -1090, -76, 270, 12, 90), '03_dugout': (2170, -1500, -200, 236, 3, 90), '04_dugout_table': (1900, -1800, -200, 38, 2, 90),
    '05_high_drive': (1838, -1780, -200, 176, 0, 90), '06_bomb_store': (1190, -1756, -200, 205, 3, 90), '07_balcony': (300, -1912, -200, 150, 14, 95), '08_hall_floor': (292, -1390, -328, 208, -6, 95),
    '09_hall_from_west': (-290, -1470, -328, 330, -10, 95), '10_haulage': (860, -1444, -328, 172, 0, 90), '11_turnout': (1010, -1560, -328, 150, 1, 90), '12_charge_room': (1046, -1376, -328, 28, 4, 90),
    '13_foot_drive': (1500, -1300, -328, 100, 0, 90), '14_listening': (1380, -1078, -328, 178, 0, 90), '15_listening_post': (560, -1096, -328, 128, 6, 90), '16_break_in': (300, -1176, -328, 176, 0, 90),
    '17_incline': (1860, -1352, -168, 180, 14, 90), '18_hall_stairs': (268, -1840, -200, 96, 12, 95), '19_shaft_up': (40, -1540, -328, 250, -52, 95), '20_sap_b_mouth': (1932, -770, -16, 270, 8, 90), '21_t_dugout': (-2170, -1500, -200, 304, 3, 90), '22_way_up': (2152, -1330, -156, 90, -14, 90),
    '23_shaft_above': (150, -1460, 62, 232, 8, 90), '24_cuts_above': (2010, -1150, 84, 62, 22, 95), '25_hall_from_balcony': (130, -1850, -200, 112, 16, 100), '26_under_deck': (-190, -1900, -328, 38, -2, 95), '27_charge_room_east': (1352, -1196, -328, 214, 4, 95), '28_hall_middle': (60, -1352, -328, 262, -6, 100), '29_way_down': (1840, -1632, -200, 180, 14, 90), '30_dugout_west': (2180, -1690, -200, 182, 2, 95),
    '31_siding_points': (1200, -1572, -328, 200, 14, 95), '32_bend': (1000, -1600, -328, 128, 12, 95), '33_front': (250, -1500, -328, 160, 4, 95), '34_front_hole': (40, -1356, -328, 180, 0, 80), '35_door_hole': (985, -1400, -328, 180, 0, 80), '36_shaft_plate': (60, -1500, -328, 225, 34, 95), '37_outer_way': (1545, -1636, -328, 176, 6, 90), '38_old_way': (380, -1440, -328, 8, 4, 90), '39_t_bend': (-1000, -1600, -328, 52, 12, 95), '40_t_front': (-250, -1500, -328, 20, 4, 95)}

VS = """#version 330
in vec3 p; in vec3 n; in vec2 t; in vec4 c; in mat4 im; in vec3 it;
uniform mat4 vp; out vec3 wp; out vec3 wn; out vec2 uv; out vec4 vc; out vec3 tn;
void main(){ vec4 w = im * vec4(p, 1.0); wp = w.xyz; mat3 m = mat3(im); wn = inverse(transpose(m)) * n; uv = t; vc = c; tn = it; gl_Position = vp * w; }"""
GFS = """#version 330
in vec3 wp; in vec3 wn; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1; uniform vec3 eye;
void main(){ vec3 n = normalize(wn); if (dot(n, eye - wp) < 0.0) n = -n; o0 = vec4(wp, 1.0); o1 = vec4(n, 1.0); }"""
DFS = """#version 330
in vec3 wp; uniform vec3 lp; layout(location=0) out float o; void main(){ o = length(wp - lp); }"""
QVS = """#version 330
in vec2 q; out vec2 s; void main(){ s = q * .5 + .5; gl_Position = vec4(q, 0.0, 1.0); }"""
AFS = """#version 330
in vec2 s; uniform sampler2D gp; uniform sampler2D gn; uniform vec3 eye; uniform float k; uniform vec2 res; out vec4 o;
float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }
void main(){ vec4 P = texture(gp, s); if (P.a < .5) { o = vec4(1.0); return; } vec3 N = texture(gn, s).xyz; float d = length(P.xyz - eye), a = 0.0; float r0 = h(gl_FragCoord.xy) * 6.283;
 for (int j = 0; j < 2; j++) { float R = j == 0 ? 9.0 : 34.0; for (int i = 0; i < 16; i++) { float t = (float(i) + .5) / 16.0; float an = r0 + float(i) * 2.4; vec2 q = s + vec2(cos(an), sin(an) * res.x / res.y) * sqrt(t) * R * k / d; vec4 Q = texture(gp, q); if (Q.a < .5) continue; vec3 v = Q.xyz - P.xyz; float l = length(v); a += max(0.0, dot(N, v) / (l + .5) - .08) * smoothstep(R * 1.6, R * .3, l) * (j == 0 ? .9 : 1.0); } }
 o = vec4(vec3(clamp(1.0 - a / 32.0 * 1.9, 0.0, 1.0)), 1.0); }"""
BFS = """#version 330
in vec2 s; uniform sampler2D a; uniform sampler2D gp; uniform vec2 res; out vec4 o; void main(){ float d = 0.0, w = 0.0; vec4 P = texture(gp, s); for (int x = -3; x <= 3; x++) for (int y = -3; y <= 3; y++) { vec2 q = s + vec2(x, y) * 1.3 / res; vec4 Q = texture(gp, q); float k = exp(-dot(Q.xyz - P.xyz, Q.xyz - P.xyz) * .02); d += texture(a, q).r * k; w += k; } o = vec4(vec3(d / max(w, 1e-4)), 1.0); }"""
FS = """#version 330
#define NL 110
in vec3 wp; in vec3 wn; in vec2 uv; in vec4 vc; in vec3 tn; out vec4 o;
uniform sampler2D c1, n1, r1, a1, m1, c2, n2, r2, a2, h1, h2, sao, satlas; uniform int kind; uniform vec3 tint; uniform float rv, mv; uniform vec4 has; uniform vec3 eye; uniform vec2 res; uniform int nl; uniform vec4 L[NL]; uniform vec4 LC[NL]; uniform int cool; uniform float expo; uniform vec4 sky[4];
mat3 frame(vec3 N, vec3 p, vec2 u){ vec3 a = dFdx(p), b = dFdy(p); vec2 c = dFdx(u), d = dFdy(u); vec3 x = cross(b, N), y = cross(N, a); vec3 T = x * c.x + y * d.x, B = x * c.y + y * d.y; float k = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-12)); return mat3(T * k, B * k, N); }
float shadow(int s, vec3 d, float dist){ if (s < 0) return 1.0; vec3 a = abs(d); int f; vec2 q; float m; if (a.x >= a.y && a.x >= a.z) { f = d.x > 0.0 ? 0 : 1; m = a.x; q = vec2(d.x > 0.0 ? d.y : -d.y, d.z); } else if (a.y >= a.z) { f = d.y > 0.0 ? 2 : 3; m = a.y; q = vec2(d.y > 0.0 ? -d.x : d.x, d.z); } else { f = d.z > 0.0 ? 4 : 5; m = a.z; q = vec2(d.z > 0.0 ? d.x : -d.x, d.y); }
 q = q / m * .5 + .5; int t = s * 6 + f; vec2 o0 = vec2(t % 12, t / 12); float v = 0.0; for (int i = -2; i <= 2; i++) for (int j = -2; j <= 2; j++) { vec2 z = clamp(q + vec2(i, j) * .0028, .002, .998); v += texture(satlas, (o0 + z) / 12.0).r + 1.2 + dist * .006 > dist ? 1.0 : 0.0; } return v / 25.0; }
void main(){
 vec3 N = normalize(wn); vec3 V = normalize(eye - wp); if (dot(N, V) < 0.0) N = -N; vec3 al; float ro, me = 0.0, ao = 1.0; vec3 nm = vec3(0, 0, 1);
 if (kind == 1) { float h = clamp(vc.a, 0.0, 1.0); float ha = has.z > .5 ? texture(h1, uv).r : .5, hb = has.z > .5 ? texture(h2, uv).r : .5; float b = smoothstep(-.18, .18, (h * 2.0 - 1.0) * 1.15 + (hb - ha) * .8 * (1.0 - abs(h * 2.0 - 1.0))); al = mix(pow(texture(c1, uv).rgb, vec3(2.2)), pow(texture(c2, uv).rgb, vec3(2.2)), b); nm = normalize(mix(texture(n1, uv).rgb, texture(n2, uv).rgb, b) * 2.0 - 1.0); ro = mix(texture(r1, uv).r, texture(r2, uv).r, b); ao = mix(texture(a1, uv).r, texture(a2, uv).r, b); al *= vc.rgb; float w = clamp(tn.x, 0.0, 1.0) * .35; al *= 1.0 - .45 * w; ro = mix(ro, .22, w); }
 else { al = has.x > .5 ? pow(texture(c1, uv).rgb, vec3(2.2)) : pow(tint, vec3(1.0)); if (has.x > .5) al *= tint; al *= tn; ro = has.y > .5 ? texture(r1, uv).r : rv; me = has.w > .5 ? texture(m1, uv).r : mv; if (has.z > .5) nm = texture(n1, uv).rgb * 2.0 - 1.0; ao = texture(a1, uv).r; }
 if (kind == 2) { o = vec4(vec3(1.0, .80, .50) * 1.25, 1.0); return; }
 N = normalize(frame(N, wp, uv) * vec3(nm.x, nm.y, max(nm.z, .15))); if (kind == 3) { N = normalize(vec3(.02 * sin(wp.x * .21 + wp.y * .13), .02 * sin(wp.y * .19 - wp.x * .07), 1.0)); al = vec3(.018, .014, .010); ro = .10; }
 ro = clamp(ro, .10, 1.0); float nv = clamp(dot(N, V), .05, 1.0); vec3 F0 = .04 * (1.0 - me) + al * me, D = al * (1.0 - me), S = vec3(0); float a2_ = pow(ro, 4.0); float sa = texture(sao, gl_FragCoord.xy / res).r;
 vec3 amb = vec3(.012, .011, .010);
 for (int i = 0; i < nl; i++) { vec3 v = L[i].xyz - wp; float d = length(v), R = L[i].w; if (d > R * 2.2) continue; v /= d; float lm = abs(LC[i].a); int sh = int(fract(lm) * 100.0 + .5) - 1; lm = floor(lm);
  float q = clamp(1.0 - d / (R * 2.2), 0.0, 1.0); amb += LC[i].rgb * lm / 9000.0 * q * q * .115 * 9.0 * (.75 + .25 * dot(N, v));
  if (d >= R) continue; float w = clamp(1.0 - pow(d / R, 4.0), 0.0, 1.0); float I = lm / 9000.0 * w * w / (d * d + 60.0) * 10000.0; float nl_ = clamp(dot(N, v), 0.0, 1.0); if (nl_ <= 0.0) continue; vec3 h = normalize(v + V); float nh = clamp(dot(N, h), 0.0, 1.0); float t = nh * nh * (a2_ - 1.0) + 1.0; float s = shadow(sh, -v, d);
  S += (D * nl_ + F0 * min(a2_ / (t * t), 30.0) * nl_ / (4.0 * max(nl_ * .5 + .5, .2) * max(nv, .3)) * .32) * I * LC[i].rgb * s * (.55 + .45 * sa); }
 for (int i = 0; i < 4; i++) { if (sky[i].w <= 0.0) continue; vec3 v = sky[i].xyz - wp; float d = length(v); v /= d; float e = clamp(v.z, 0.0, 1.0); float I = sky[i].w * e * e / (d * d / 9000.0 + 1.0) * clamp(dot(N, v) * .7 + .3, 0.0, 1.0); S += D * I * vec3(.42, .60, .86); amb += vec3(.42, .60, .86) * I * .06; }
 float up = .72 + .28 * N.z; S += (D + F0 * .9) * amb * up * ao * sa * sa;
 vec3 E = S * vec3(4.4, 3.44, 2.22) * expo; vec3 c = E / (E * .6 + .7); o = vec4(pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0); }"""


def find(rel): return next((p for p in (os.path.join(r, *rel.split('/')) for r in ROOTS) if os.path.isfile(p)), None)


class View:
    def __init__(s):
        import moderngl
        s.gl = moderngl; s.c = moderngl.create_standalone_context(); c = s.c; s.tx = {}; s.mt = {}; s.batch = {}; s.models = {}; s.inst = {}; s.lamps = []; s.missing = set()
        s.pg = c.program(vertex_shader=VS, fragment_shader=GFS); s.pd = c.program(vertex_shader=VS, fragment_shader=DFS); s.pf = c.program(vertex_shader=VS, fragment_shader=FS); s.pa = c.program(vertex_shader=QVS, fragment_shader=AFS); s.pb = c.program(vertex_shader=QVS, fragment_shader=BFS); s.q = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], 'f4').tobytes()); s.white = c.texture((1, 1), 4, b'\xff\xff\xff\xff'); s.flat = c.texture((1, 1), 4, b'\x80\x80\xff\xff'); s.vao = []
    def tex(s, rel):
        if rel not in s.tx:
            f = rel if os.path.isfile(rel) else find(rel); s.tx[rel] = None
            if f:
                im = Image.open(f).convert('RGBA')
                if max(im.size) > 2048: im.thumbnail((2048, 2048))
                t = s.c.texture(im.size, 4, im.transpose(Image.FLIP_TOP_BOTTOM).tobytes()); t.build_mipmaps(); t.anisotropy = 8.0; s.tx[rel] = t
            else: s.missing.add(rel)
        return s.tx[rel]
    def mat(s, v):
        if v in s.mt: return s.mt[v]
        r = dict(kind=0, tint=(.45, .40, .33), rv=.8, mv=0., t={}); f = find(v); b = v.split('/')[-1]
        if 'water' in b: r['kind'] = 3
        if f:
            t = open(f, encoding='utf-8', errors='replace').read()
            def g(*ks):
                for q in ks:
                    m = re.search(r'"?\b%s"?\s+"([^"]+)"' % q, t)
                    if m: return m[1]
            if 'environment_blend' in t: r['kind'] = 1
            if 'F_SELF_ILLUM 1' in t: r['kind'] = 2
            for k, ks in (('c1', ('TextureColor', 'TextureColor1')), ('n1', ('TextureNormal', 'TextureNormal1')), ('r1', ('TextureRoughness', 'TextureRoughness1')), ('a1', ('TextureAmbientOcclusion', 'TextureAmbientOcclusion1')), ('m1', ('TextureMetalness',)), ('h1', ('TextureHeight1',)), ('c2', ('TextureColor2',)), ('n2', ('TextureNormal2',)), ('r2', ('TextureRoughness2',)), ('a2', ('TextureAmbientOcclusion2',)), ('h2', ('TextureHeight2',))):
                x = g(*ks)
                if x and not x.startswith('['): r['t'][k] = s.tex(x)
                elif x:
                    y = [float(q) for q in x.strip('[]').split()]
                    if k == 'c1': r['tint'] = y[:3]
                    elif k == 'r1': r['rv'] = y[0]
                    elif k == 'm1': r['mv'] = y[0]
            x = g('g_vColorTint')
            if x and r['t'].get('c1'): r['tint'] = [float(q) for q in x.strip('[]').split()][:3]
            x = g('g_flMetalness')
            if x and x[0] != '[': r['mv'] = float(x)
        else: s.missing.add(v)
        s.mt[v] = r; return r
    def mesh(s, mat, Pt, N, UV, col=None):
        """world triangles: Pt, N (n,3,3), UV (n,3,2), col (n,3,4) = tint rgb and blend; wetness per triangle goes with the instance tint"""
        col = np.ones((len(Pt), 3, 4)) if col is None else col; s.batch.setdefault((mat, None), []).append(np.concatenate([Pt, N, UV, col], -1).reshape(-1, 12).astype('f4'))
    def model(s, mdl):
        if mdl not in s.models:
            f = find(mdl); G = {}; cd = os.path.join(os.path.dirname(MP.NEW), '..', 'smdcache'); os.makedirs(cd, exist_ok=True); cf = os.path.join(cd, '%s_%d.pkl' % (os.path.basename(mdl)[:-5], int(max(os.path.getmtime(os.path.join(os.path.dirname(f), q)) for q in os.listdir(os.path.dirname(f)))))) if f else None
            if cf and os.path.isfile(cf): G = pickle.load(open(cf, 'rb'))
            elif f:
                t = open(f, encoding='utf-8', errors='replace').read(); k = t.find('"DefaultMaterialGroup"'); rm = dict((a.split('/')[-1].replace('.vmat', ''), b) for a, b in re.findall(r'from\s*=\s*"([^"]+)"\s*to\s*=\s*"([^"]+)"', t[k:t.find('use_global', k)])); fs = [x for x in re.findall(r'filename\s*=\s*"([^"]+\.smd)"', t) if 'hull' not in x and 'phys' not in x][:1]; q = find(fs[0]) if fs else None
                if q:
                    A = {}; L_ = open(q, errors='replace').read().split('\n'); i = L_.index('triangles') + 1
                    while i < len(L_) and L_[i].strip() != 'end':
                        g = A.setdefault(L_[i].strip().replace('.vmat', '').split('/')[-1], [])
                        for j in (1, 2, 3): x = L_[i + j].split(); g.append((-float(x[2]), float(x[1]), float(x[3]), -float(x[5]), float(x[4]), float(x[6]), float(x[7]), float(x[8]), 1, 1, 1, 1))
                        i += 4
                    G = {rm.get(m, m): np.array(a, 'f4') for m, a in A.items()}
                if G: pickle.dump(G, open(cf, 'wb'))
            if not G: s.missing.add(mdl); G = stand_in(mdl)
            s.models[mdl] = G
        return s.models[mdl]
    def prop(s, mdl, o, a, sc=(1, 1, 1), tint=(1, 1, 1), cast=True):
        import look_lib as L
        M = np.eye(4); M[:3, :3] = L.rot(a) * np.asarray(sc, float); M[:3, 3] = o; s.inst.setdefault((mdl, cast), []).append(np.r_[M.T.ravel(), np.asarray(tint, float)].astype('f4'))
    def finish(s):
        c = s.c; one = np.r_[np.eye(4).ravel(), .5, .5, .5].astype('f4'); s.draw = []; s.tris = 0
        def add(mat, V, I, cen, cast=True):
            vb = c.buffer(V.tobytes()); ib = c.buffer(np.asarray(I, 'f4').tobytes()); f = lambda p: c.vertex_array(p, [(vb, '3f 3f 2f 4f', *[n for n in ('p', 'n', 't', 'c')]), (ib, '16f 3f/i', 'im', 'it')]) if p is s.pf else c.vertex_array(p, [(vb, '3f 36x', 'p') if p is s.pd else (vb, '3f 3f 24x', 'p', 'n'), (ib, '16f 12x/i', 'im')]); s.draw.append(dict(mat=mat, vf=f(s.pf), vg=f(s.pg), vd=f(s.pd), n=len(V), k=len(I), cen=cen, cast=cast)); s.tris += len(V) // 3 * len(I)
        for (mat, _), l in s.batch.items(): V = np.concatenate(l); add(mat, V, one[None], (V[:, :3].min(0), V[:, :3].max(0)))
        for (mdl, cast), I in s.inst.items():
            I = np.array(I)
            for mat, V in s.model(mdl).items():
                r = np.linalg.norm(V[:, :3], axis=1).max() * 1.3
                # near instances together, so that a lamp's shadow map draws only what it reaches
                cell = {}
                for q in I: cell.setdefault((int(q[12] // 700), int(q[13] // 500)), []).append(q)
                for q in cell.values(): q = np.array(q); add(mat, V, q, (q[:, 12:15].min(0) - r, q[:, 12:15].max(0) + r), cast)
        s.shadows()
    def shadows(s):
        c = s.c; T = 512; s.at = c.texture((T * 12, T * 12), 1, dtype='f4'); s.at.filter = (s.gl.NEAREST, s.gl.NEAREST); fb = c.framebuffer([s.at], c.depth_renderbuffer((T * 12, T * 12))); fb.use(); fb.clear(1e6, 0, 0, 0); c.enable(s.gl.DEPTH_TEST); c.disable(s.gl.CULL_FACE); k = 0
        for l in s.lamps:
            l['sh'] = -1
            if not l.get('shadow') or k >= 24: continue
            l['sh'] = k; e = np.array(l['o'], float); s.pd['lp'].value = tuple(e); R = l['range']
            for f, (d, r, u) in enumerate((((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (-1, 0, 0), (0, 1, 0)))):
                V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -np.array(d); V[:3, 3] = -V[:3, :3] @ e; n, fa = 6.0, R * 1.05; Pm = np.zeros((4, 4)); Pm[0, 0] = Pm[1, 1] = 1; Pm[2, 2] = -(fa + n) / (fa - n); Pm[2, 3] = -2 * fa * n / (fa - n); Pm[3, 2] = -1; s.pd['vp'].write((Pm @ V).T.astype('f4').tobytes()); t = k * 6 + f; fb.viewport = (T * (t % 12), T * (t // 12), T, T)
                for q in s.draw:
                    if not q['cast'] or s.mat(q['mat'])['kind'] in (2, 3) or (q['cen'][0] > e + R).any() or (q['cen'][1] < e - R).any(): continue
                    q['vd'].render(instances=q['k'])
            k += 1
        s.nsh = k
    def shot(s, eye, yaw, pitch, fov, W, H, ss=2, expo=1.0):
        c = s.c; gl = s.gl; W2, H2 = W * ss, H * ss; e = np.array(eye, float); y, p = math.radians(yaw), math.radians(pitch); f = np.array([math.cos(p) * math.cos(y), math.cos(p) * math.sin(y), -math.sin(p)]); r = np.cross(f, (0, 0, 1)); r /= np.linalg.norm(r); u = np.cross(r, f); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -f; V[:3, 3] = -V[:3, :3] @ e; k = 1 / math.tan(math.radians(fov) / 2); n, fa = 3.0, 6000.0; Pm = np.zeros((4, 4)); Pm[0, 0] = k; Pm[1, 1] = k * W / H; Pm[2, 2] = -(fa + n) / (fa - n); Pm[2, 3] = -2 * fa * n / (fa - n); Pm[3, 2] = -1; M = (Pm @ V).T.astype('f4').tobytes()
        if getattr(s, 'fs', None) != (W2, H2):
            s.fs = (W2, H2); s.gp = c.texture((W2, H2), 4, dtype='f4'); s.gn = c.texture((W2, H2), 4, dtype='f2'); s.dz = c.depth_renderbuffer((W2, H2)); s.fg = c.framebuffer([s.gp, s.gn], s.dz); s.ao = [c.texture((W2, H2), 4) for _ in 'ab']; s.fa = [c.framebuffer([t]) for t in s.ao]; s.co = c.texture((W2, H2), 4); s.fc = c.framebuffer([s.co], c.depth_renderbuffer((W2, H2)))
            for t in (s.gp, s.gn): t.filter = (gl.NEAREST, gl.NEAREST); t.repeat_x = t.repeat_y = False
        c.enable(gl.DEPTH_TEST); c.disable(gl.CULL_FACE); s.fg.use(); s.fg.clear(0, 0, 0, 0); s.pg['vp'].write(M); s.pg['eye'].value = tuple(e); vis = [q for q in s.draw if ((q['cen'][0] < e + 3500) & (q['cen'][1] > e - 3500)).all()]
        for q in vis: q['vg'].render(instances=q['k'])
        c.disable(gl.DEPTH_TEST); s.fa[0].use(); s.gp.use(0); s.gn.use(1); s.pa['gp'].value = 0; s.pa['gn'].value = 1; s.pa['eye'].value = tuple(e); s.pa['k'].value = k / 2; s.pa['res'].value = (W2, H2); c.vertex_array(s.pa, [(s.q, '2f', 'q')]).render(gl.TRIANGLE_STRIP); s.fa[1].use(); s.ao[0].use(0); s.gp.use(1); s.pb['a'].value = 0; s.pb['gp'].value = 1; s.pb['res'].value = (W2, H2); c.vertex_array(s.pb, [(s.q, '2f', 'q')]).render(gl.TRIANGLE_STRIP)
        c.enable(gl.DEPTH_TEST); s.fc.use(); s.fc.clear(.34, .40, .50, 1); g = s.pf; near = sorted(s.lamps, key=lambda l: np.linalg.norm(np.array(l['o']) - e))[:110]; A = np.zeros((110, 4), 'f4'); B = np.zeros((110, 4), 'f4')
        for i, l in enumerate(near): A[i] = [*l['o'], l['range']]; B[i] = [*[int(q) / 255 for q in l['color'].split()], int(l['lumens']) + (l.get('sh', -1) + 1) / 100.0]
        def st(n_, v):
            if n_ in g: g[n_].value = v
        g['L'].write(A.tobytes()); g['LC'].write(B.tobytes()); st('nl', len(near)); st('eye', tuple(e)); st('res', (W2, H2)); st('expo', expo); g['vp'].write(M); g['sky'].write(np.array(s.sky + [[0, 0, 0, 0]] * 4, 'f4')[:4].tobytes()); s.ao[1].use(11); s.at.use(12); st('sao', 11); st('satlas', 12)
        un = {n_: i for i, n_ in enumerate(('c1', 'n1', 'r1', 'a1', 'm1', 'c2', 'n2', 'r2', 'a2', 'h1', 'h2'))}
        for n_, i in un.items(): st(n_, i)
        for q in vis:
            m = s.mat(q['mat']); t = m['t']
            for n_, i in un.items(): (t.get(n_) or (s.flat if n_[0] == 'n' else s.white)).use(i)
            st('kind', m['kind']); st('tint', tuple(m['tint'])); st('rv', m['rv']); st('mv', m['mv']); st('has', (float(bool(t.get('c1'))), float(bool(t.get('r1'))), float(bool(t.get('n1')) if m['kind'] == 0 else bool(t.get('h1'))), float(bool(t.get('m1'))))); q['vf'].render(instances=q['k'])
        im = Image.frombytes('RGBA', (W2, H2), s.co.read()).transpose(Image.FLIP_TOP_BOTTOM).convert('RGB'); return im.resize((W, H), Image.LANCZOS)


def stand_in(mdl):
    """one of CS2's own models: its shape in one brown material where mine_plan.stock() can read it, else a box of its bounds"""
    import look_lib as L
    if mdl in P.STOCK:
        P.stock(L); t = L.tris_of(mdl)
        if t is not None: n = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9; o = np.ones((len(t), 3, 12), 'f4'); o[..., :3] = t; o[..., 3:6] = n[:, None]; o[..., 6:8] = (t[..., :2] + t[..., 2:]) / 64; return {'materials/tw/mine/tw_mine_rust.vmat': o.reshape(-1, 12)}
    b = L.BOUNDS.get(mdl) or getattr(__import__('placer'), 'STOCK', {}).get(mdl)
    if not b or '/foliage/' in mdl: return {}
    lo, hi = np.array(b, float); V = []
    for ax in range(3):
        u, w = [k for k in range(3) if k != ax]
        for sg in (0, 1):
            c = []
            for p, q in ((0, 0), (1, 0), (1, 1), (0, 1)): v = np.zeros(3); v[ax] = (lo, hi)[sg][ax]; v[u] = (lo, hi)[p][u]; v[w] = (lo, hi)[q][w]; n = np.zeros(3); n[ax] = sg * 2 - 1; c.append((*v, *n, v[u] / 64, v[w] / 64, 1, 1, 1, 1))
            f = (0, 1, 2, 0, 2, 3); t = np.cross(np.subtract(c[1][:3], c[0][:3]), np.subtract(c[2][:3], c[0][:3])); V += [c[k] for k in (f if t[ax] * (sg * 2 - 1) > 0 else f[::-1])]
    return {'materials/tw/mine/tw_mine_rust.vmat': np.array(V, 'f4')}


def tint_of(t): return [(int(x) / 255) ** 2.2 for x in t.split()[:3]] if t else (1, 1, 1)


def from_plan(v):
    import mine_mesh as MM, mine_dress as MD, look_lib as L
    pc, g = MM.build(None, P.lamps()); top = lambda x, y: 0.0
    for s in (1, -1):
        for n in P.HEADS: pc += MM.heads(g, top, s, n)
    pc += MM.shaft(top); world(v, pc)
    for p in MD.props():
        if p.get('dyn') == 'wreck' and '--blown' not in sys.argv or p.get('dyn') == 'whole' and '--blown' in sys.argv: continue
        v.prop(MD.path(p), p['o'], p['a'], p['s'], tint_of(L.tint(MD.TW(p['m']), [*p['o'][:2], 0]) or mine_tint(p)), p['m'].startswith('mine_') and p['why'].startswith(('cover', 'middle', 'room')))
    for l in MD.lights(): v.lamps.append(dict(l))
    v.sky = [[0, -1632, 60, 3.2], [2152, -950, 160, 5.0], [1928, -890, 160, 5.0], [-2152, -950, 160, 5.0]]


def mine_tint(p):
    """a small difference of brown between two pieces of timber (the stage writes the same colour)"""
    if not p.get('tint') or not p['m'].startswith('mine_'): return None
    import mine_dress as MD
    if p['m'].startswith(('mine_screen', 'mine_low', 'mine_bags')): v = .74 + .16 * MD.h01('tint', round(p['o'][0]), round(p['o'][1])); return '%d %d %d' % (255 * v, 236 * v, 204 * v)
    v = .80 + .20 * MD.h01('tint', round(p['o'][0]), round(p['o'][1])); w = .04 * (MD.h01('w', round(p['o'][0]), round(p['o'][1])) - .5); return '%d %d %d' % tuple(int(255 * min(1, x)) for x in (v * (1 + w), v, v * (1 - w)))


def world(v, pc):
    for q in pc:
        Pt, N, U, C, W = [], [], [], [], []
        for f, n, uv in zip(q['F'], q['N'], q['UV']):
            for i in range(1, len(f) - 1): I = [0, i, i + 1]; t = f[I]; Pt.append(q['P'][t]); N.append(n[I]); U.append(uv[I] * [1, -1] + [0, 1]); C.append(np.c_[q['TI'][t], q['BL'][t]])
        if Pt: v.mesh(q['mat'], np.array(Pt), np.array(N), np.array(U), np.array(C))


def from_region(v, path):
    import look_lib as L
    d = pickle.load(open(path, 'rb')); keep = ('blend_mud', 'tw_mine', 'mud_bank', 'water', 'boards', 'groundmud03', 'groundgrass', 'crater_a', 'crater_b')
    for m in d['mesh']:
        if m['P'] is None or m['ent'] is not None or 'uv' not in m: continue
        for i, mt in enumerate(m['mats']):
            if not any(k in mt for k in keep): continue
            k = np.nonzero(m['M'] == i)[0]
            if not len(k): continue
            T = m['P'][m['T'][k]]; n = m['nr'][k] if m['nr'] is not None else np.repeat(np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0])[:, None], 3, 1); C = np.ones((len(k), 3, 4)); C[..., 3] = 0
            if m['tint'] is not None: C[..., :3] = m['tint'][k][..., :3]
            if m['bl'] is not None: C[..., 3] = m['bl'][k][..., 0]
            v.mesh(mt, T, n, m['uv'][k] * [1, -1] + [0, 1], C)
    for e in d['ent']:
        o = e['o']
        if abs(o[0]) > 2700 or not -2700 < o[1] < -500 or not -700 < o[2] < 600: continue
        if e['kv'].get('targetname') == 'undergroundopen' and '--closed' not in sys.argv or (e['kv'].get('targetname') or '').startswith('tw_mine_%s_' % ('whole' if '--blown' in sys.argv else 'wreck')): continue
        if e['cls'] in ('prop_static', 'prop_dynamic') and e['kv'].get('model'): v.prop(e['kv']['model'], o, e['a'], e['s'], tint_of(e['kv'].get('rendercolor')), e['kv'].get('disableshadows') != '1')
        elif e['cls'] == 'light_omni2' and o[2] < -20: v.lamps.append(dict(o=o, color=e['kv'].get('color', '255 255 255'), lumens=float(e['kv'].get('brightness_lumens') or 300), range=float(e['kv'].get('range') or 150), shadow=e['kv'].get('castshadows') == '1'))
    v.sky = [[0, -1632, 60, 3.2], [2152, -950, 160, 5.0], [1928, -890, 160, 5.0], [-2152, -950, 160, 5.0]]


def vrad():
    import psutil
    return any((p.info['name'] or '').lower().startswith('vrad3') for p in psutil.process_iter(['name']))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--shots'); ap.add_argument('--eye', nargs='*', default=[]); ap.add_argument('--size', default='1600x900'); ap.add_argument('--ss', type=int, default=2); ap.add_argument('--closed', action='store_true'); ap.add_argument('--blown', action='store_true'); ap.add_argument('--expo', type=float, default=1.0); a = ap.parse_args(); t = time.time()
    while vrad(): print('vrad3.exe is running: waiting', flush=True); time.sleep(60)
    v = View(); from_plan(v) if a.src == 'plan' else from_region(v, a.src); v.finish(); os.makedirs(a.out, exist_ok=True); W, H = map(int, a.size.split('x')); print('%s: %.2f M triangles drawn whole, %d lamps (%d with shadows), %.0f s; not found: %s' % (v.c.info['GL_RENDERER'], v.tris / 1e6, len(v.lamps), v.nsh, time.time() - t, sorted(v.missing)[:12]), flush=True)
    t = time.time(); S = [(n, *SHOTS[n]) for n in SHOTS if (not a.shots and not a.eye) or (a.shots and any(n.startswith(q) for q in a.shots.split(',')))] + [(q.split(',')[6], *map(float, q.split(',')[:6])) for q in a.eye]
    for n, x, y, z, yaw, pi, fov in S:
        while vrad(): print('vrad3.exe is running: waiting', flush=True); time.sleep(60)
        v.shot((x, y, z), yaw, pi, fov, W, H, a.ss, a.expo).save(os.path.join(a.out, n + '.jpg'), quality=90)
    print('%d pictures, %.0f s' % (len(S), time.time() - t), flush=True)


if __name__ == '__main__': main()
