"""view.py: pictures of a generated .vmap on the graphics card, to look at shapes before a compile. Reads the file itself, so it shows what was written.

  python test/gen/view.py [map.vmap] [--out folder] [--shot name=x,y,z,yaw,pitch] [--no-cull]
Default: top view, both bases, all five flags, the bridge, the cellar -> <map folder>/view/*.jpg. Colour = material (grey family) with simple sun; back faces are not drawn
(a hole or a wall seen through = wrong winding). Tool materials are left out; green points = spawns and deploy points.
Plain picture, not the look in CS2. AI-generated (Claude) for skink52."""
import argparse, hashlib, math, os, sys
os.environ.setdefault('OMP_NUM_THREADS', '2'); sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, ROOT + '/tools/gen')
import ctx as X
import numpy as np, moderngl
from PIL import Image
import geo

VS = '#version 330\nin vec3 p; in vec3 n; in vec3 c; uniform mat4 m; out vec3 N, C, P; void main(){ N = n; C = c; P = p; gl_Position = m * vec4(p, 1.0); }'
FS = '''#version 330
in vec3 N, C, P; out vec4 o; uniform vec3 eye; uniform float fog;
void main(){ vec3 n = normalize(N); float d = max(dot(n, normalize(vec3(-.71, -.33, .62))), 0.) * .75 + .3 + .15 * n.z; 
  vec2 g = abs(fract((abs(n.z) > .7 ? P.xy : abs(n.x) > .7 ? P.yz : P.xz) / 64.) - .5);
  vec3 c = C * d * (max(g.x, g.y) > .485 ? .86 : 1.); o = vec4(mix(c, vec3(.66, .7, .72), clamp((distance(P, eye) - 900.) / 11000., 0., .8) * fog), 1.); }'''
SHOTS = {'west_base': (-4700, -3700, 330, 40, -8), 'east_base': (4700, 3700, 330, 220, -8), 'A_farm': (-2850, -1650, 260, 38, -12), 'B_mill': (-2350, 1100, 260, 45, -14),
    'C_market': (-520, -330, 90, 32, 2), 'C_over': (-1500, -1500, 1300, 45, -33),
         'D_roundhouse': (1550, -2050, 420, 48, -18), 'E_crossing': (2850, 950, 300, 150, -14), 'bridge': (-900, 1330, 80, 185, -4), 'cellar': (-60, -40, -120, 210,
             0), 'cellar_stair': (600, 640, -130, 180, 5), 'mountain_side': (-3300, -2620, 64, -20, 2)}


def colour(m):
    h = int(hashlib.md5(m.encode()).hexdigest(), 16); b = .45 + (h % 97) / 97 * .3
    return b + ((h >> 8) % 41 - 20) / 260, b + ((h >> 16) % 41 - 20) / 260, b + ((h >> 24) % 41 - 20) / 260


def triangles(path):
    d = X.dmx.DMX.load(path); V, col = [], []; dots = []; w = X.G.world_of(d)
    for c in X.G.walk_nodes(w):
        if c.type == 'CMapEntity' and (X.G.props_of(c).get('targetname') or '').startswith(('cf_spawn', 'cf_flagspawn')): dots.append(c.get('origin'))
        if c.type != 'CMapMesh': continue
        md = c.get('meshData'); mats = list(md.get('materials') or [])
        fm = next((s.get('data') for s in md.get('faceData').get('streams') if s.get('semanticName') == 'materialindex'), None)
        p = np.array(next(s for s in md.get('vertexData').get('streams') if s.get('semanticName') == 'position').get('data'), float) + np.array(c.get('origin') or (0, 0, 0), float)
        vi, vd = md.get('edgeVertexIndices'), md.get('edgeNextIndices')
        for k, e0 in enumerate(md.get('faceEdgeIndices')):
            m = mats[fm[k]] if fm is not None else mats[0]
            if m.startswith(X.T) and not m.endswith('black.vmat'): continue
            q, e = [], e0
            while True:
                q.append(vi[e]); e = vd[e]
                if e == e0: break
            P = p[q]; n = np.cross(P - np.roll(P, 1, 0), np.roll(P, -1, 0) - P).sum(0) if len(q) < 5 else sum(np.cross(P[i] - P[0], P[i + 1] - P[0]) for i in range(1, len(q) - 1))
            L = np.linalg.norm(n)
            if L < 1e-9: continue
            n = n / L; T = [(0, i, i + 1) for i in range(1, len(q) - 1)]
            if len(q) > 4: a = int(np.argmax(np.abs(n))); r = [i for i in range(3) if i != a]; f = P[:, r]; T = fix(f)
            for t in T: V += [(*P[i], *n) for i in t]; col += [colour(m)] * 3
    return np.c_[np.array(V), np.array(col)].astype('f4'), dots


def fix(f):
    """triangles of a flat loop that may be concave, wound as the loop is"""
    f = [tuple(q) for q in f]
    if X.S.area(f) > 0: return geo.ear_clip(f)
    return [tuple(len(f) - 1 - i for i in t) for t in geo.ear_clip(f[::-1])]


def matrix(eye, yaw, pitch, fov, asp, near=8, far=30000):
    y, p = math.radians(yaw), math.radians(pitch); f = np.array([math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)]); r = np.array([math.sin(y), -math.cos(y), 0])
    u = np.cross(r, f); V = np.eye(4); V[0, :3], V[1, :3], V[2, :3] = r, u, -f; V[:3, 3] = -V[:3, :3] @ np.array(eye, float)
    t = 1 / math.tan(math.radians(fov) / 2)
    return np.array([[t / asp, 0, 0, 0], [0, t, 0, 0], [0, 0, -(far + near) / (far - near), -2 * far * near / (far - near)], [0, 0, -1, 0]]) @ V


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument('map', nargs='?', default=X.GEN + '/%s.vmap' % X.NAME)
    a.add_argument('--out'); a.add_argument('--shot', action='append', default=[]); a.add_argument('--no-cull', action='store_true'); a = a.parse_args(); X.polite()
    A, dots = triangles(a.map); out = a.out or os.path.dirname(a.map) + '/view'; os.makedirs(out, exist_ok=True); c = moderngl.create_standalone_context(require=330)
    W, H = 1600, 900; pr = c.program(vertex_shader=VS, fragment_shader=FS)
    D = [(*(np.array(p) + o), 0, 0, 1, .1, .9, .2) for p in dots for o in ((-14, -14, 40), (14, -14, 40), (0, 16, 40))]; A = np.vstack([A, np.array(D, 'f4')]) if D else A
    va = c.vertex_array(pr, [(c.buffer(A.astype('f4').tobytes()), '3f 3f 3f', 'p', 'n', 'c')])
    fb = c.framebuffer([c.renderbuffer((W, H), samples=4)], c.depth_renderbuffer((W, H), samples=4)); fin = c.framebuffer([c.renderbuffer((W, H))]); c.enable(moderngl.DEPTH_TEST)
    if not a.no_cull: c.enable(moderngl.CULL_FACE)
    shots = {k.split('=')[0]: tuple(float(v) for v in k.split('=')[1].split(',')) for k in a.shot} or SHOTS
    def draw(name, M, eye, fog):
        fb.use(); fb.clear(.66, .7, .72, 1., 1.); pr['m'].write(M.T.astype('f4').tobytes()); pr['eye'] = tuple(float(v) for v in eye); pr['fog'] = fog; va.render()
        c.copy_framebuffer(fin, fb); Image.frombytes('RGB', (W, H), fin.read(components=3)).transpose(1).save('%s/%s.jpg' % (out, name), quality=88)
    if not a.shot: k = 5400.0; draw('top', np.array([[1 / k * H / W * 1.02, 0, 0, 0], [0, 1.02 / k, 0, 0], [0, 0, -1 / 4500, 0], [0, 0, 0, 1.0]]), (0, 0, 99999), 0.0)
    for n, (x, y, z, yaw, pitch) in shots.items(): draw(n, matrix((x, y, z), yaw, pitch, 62, W / H), (x, y, z), 1.0)
    print('%d triangles, %d pictures in %s (%s)' % (len(A) // 3, len(shots) + (not a.shot), out, c.info['GL_RENDERER']))


if __name__ == '__main__': main()
