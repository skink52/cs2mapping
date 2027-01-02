"""scene.py: path-traced review pictures (Blender's Cycles as a Python module, on the processor). A review tool: the build does not need it.
The ground is a flat mesh with colour, normal, roughness, height and AO pictures, as in the game: no displacement, so what looks deep here comes from the normal map alone.
The blend rule is the one of test/gen/ground_view.py; the wet rule is a guess of csgo_environment_blend. AI-generated (Claude) for skink52."""
import math, os
import numpy as np, bpy
from mathutils import Vector
from gtex import C
import table as TB
HERE = os.path.dirname(os.path.abspath(__file__)); TEX = os.path.join(HERE, 'out', 'addon', 'materials', 'coldfront', 'ground')
LIGHT = dict(overcast=(1.0, .55, 38, 14), low=(.62, 2.3, 11, 2.5), noon=(1.0, 1.0, 38, 8))      # sky strength, sun, height of the sun, softness


def reset(light='overcast', sun_yaw=205, haze=True):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'; c.use_denoising = True; c.max_bounces = 4; c.adaptive_threshold = .02; s.view_settings.view_transform = 'Standard'; sky, sun, pitch, soft = LIGHT[light]
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']; L = nt.links.new
    tc = nt.nodes.new('ShaderNodeTexCoord'); sp = nt.nodes.new('ShaderNodeSeparateXYZ'); L(tc.outputs['Generated'], sp.inputs[0]); r = nt.nodes.new('ShaderNodeValToRGB'); L(sp.outputs[2], r.inputs[0]); e = r.color_ramp.elements
    e[0].position = 0; e[0].color = (*C('#aab4b8'), 1); e[1].position = .5; e[1].color = (*C('#b9c3c8'), 1); n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 2.2; n.inputs['Detail'].default_value = 4; m = nt.nodes.new('ShaderNodeMapRange'); L(tc.outputs['Generated'], n.inputs[0]); L(n.outputs[0], m.inputs[0])
    m.inputs[1].default_value = .3; m.inputs[2].default_value = .7; m.inputs[3].default_value = .72; m.inputs[4].default_value = 1.25; q = nt.nodes.new('ShaderNodeVectorMath'); q.operation = 'SCALE'; L(r.outputs[0], q.inputs[0]); L(m.outputs[0], q.inputs['Scale']); L(q.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = sky
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = sun * 1.6; l.angle = math.radians(soft); l.color = (1, .88, .72) if light == 'low' else (1, .94, .85); o = bpy.data.objects.new('sun', l); o.rotation_euler = (math.radians(90 - pitch), 0, math.radians(sun_yaw + 90)); s.collection.objects.link(o)
    s.view_settings.exposure = .85 if light == 'overcast' else .5; return s


def image(path, data=True): i = bpy.data.images.load(path, check_existing=True); i.colorspace_settings.name = 'Non-Color' if data else 'sRGB'; return i
def picture(name, a):
    """numpy (h, w, 3), row 0 = lowest y -> image"""
    i = bpy.data.images.new(name, a.shape[1], a.shape[0], float_buffer=True, is_data=True); i.pixels.foreach_set(np.concatenate([a, np.ones(a.shape[:2] + (1,))], 2).astype(np.float32).ravel()); i.pack(); return i


class G:
    """a few short names for building node trees"""
    def __init__(s, m): m.use_nodes = True; s.nt = m.node_tree; s.b = s.nt.nodes['Principled BSDF']; s.b.inputs['Specular IOR Level'].default_value = .5
    def n(s, k): return s.nt.nodes.new('ShaderNode' + k)
    def put(s, sock, v):
        if hasattr(v, 'links') or hasattr(v, 'is_output'): s.nt.links.new(v, sock)
        else: sock.default_value = v
    def m(s, op, *a, clamp=False):
        q = s.n('Math'); q.operation = op; q.use_clamp = clamp; [s.put(q.inputs[i], v) for i, v in enumerate(a)]; return q.outputs[0]
    def mix(s, f, a, b, mode='MIX'):
        q = s.n('Mix'); q.data_type = 'RGBA'; q.blend_type = mode; s.put(q.inputs[0], f); s.put(q.inputs[6], a); s.put(q.inputs[7], b); return q.outputs[2]
    def step(s, lo, hi, x):
        q = s.n('MapRange'); q.interpolation_type = 'SMOOTHSTEP'; s.put(q.inputs[0], x); s.put(q.inputs[1], lo); s.put(q.inputs[2], hi); return q.outputs[0]
    def uv(s, unit, rot=0.0):
        t = s.n('UVMap'); t.uv_map = 'uv'; q = s.n('Mapping'); s.nt.links.new(t.outputs[0], q.inputs[0]); q.inputs['Scale'].default_value = (1 / unit,) * 3; q.inputs['Rotation'].default_value = (0, 0, math.radians(rot)); return q.outputs[0]
    def tex(s, path, uv, data=True): t = s.n('TexImage'); t.image = path if not isinstance(path, str) else image(path, data); t.interpolation = 'Cubic' if data else 'Linear'; s.nt.links.new(uv, t.inputs[0]); return t.outputs[0]


def ground_mat(key, paint=None, area=None, wet=0.0, macro=True, xattr=False):
    """one material of the table. paint: (h, w, 3) picture of x, y, z over area = (x0, y0, size) in map units; or None"""
    M = TB.MAT[key]; m = bpy.data.materials.new(key); g = G(m); p = {'x': 0.0, 'y': 0.0, 'z': wet}
    if paint is not None:
        q = g.n('NewGeometry'); mp = g.n('Mapping'); mp.vector_type = 'TEXTURE'; g.nt.links.new(q.outputs[0], mp.inputs[0]); mp.inputs['Location'].default_value = (area[0], area[1], 0); mp.inputs['Scale'].default_value = (area[2], area[2], 1); im = g.tex(picture(key + '_paint', paint), mp.outputs[0]); im.node.interpolation = 'Linear'; im.node.extension = 'EXTEND'
        sp = g.n('SeparateColor'); g.nt.links.new(im, sp.inputs[0]); p = dict(zip('xyz', sp.outputs))
        if xattr: at = g.n('VertexColor'); at.layer_name = 'broken'; p['x'] = at.outputs[0]             # one number for each slab
    def lay(name, i):
        f = lambda k, d=True: g.tex(os.path.join(TEX, 'cf_%s_%s.png' % (name, k)), uv, d); sc, ro = M.get('xf', {}).get(i, (1.0, 0.0)); uv = g.uv(TB.LAYER[name][1] / sc, ro); f_n = f; br = TB.bright(M, i); return dict(c=f('color', False) if br == 1 else g.mix(1.0, f('color', False), (br, br, br, 1), 'MULTIPLY'), n=f('normal'), r=f('rough'), h=f('height'), a=f('ao'))
    A = lay(M['layers'][0], 0)
    for i, k in ((1, 'x'), (2, 'y')):
        if not M['layers'][i] or (paint is None and not M.get('fix', {}).get(k)): continue
        B = lay(M['layers'][i], i); w = p[k] if paint is not None else M['fix'][k]; t = g.m('ADD', w, g.m('MULTIPLY', g.m('SUBTRACT', B['h'], A['h']), g.m('MULTIPLY', 2.4, g.m('MULTIPLY', w, g.m('SUBTRACT', 1.0, w))))); f = g.step(.5 - TB.soft(M, i), .5 + TB.soft(M, i), t)
        A = {q: g.mix(f, A[q], B[q]) for q in 'cnrha'}
    col, nrm, ro = A['c'], A['n'], A['r']
    if macro: im = g.tex(os.path.join(TEX, 'cf_ground_macro.png'), g.uv(4096, 23)); col = g.mix(1.0, col, g.mix(1.0, im, (2, 2, 2, 1), 'MULTIPLY'), 'MULTIPLY')
    z = p['z']; W = dict(TB.WET, **M.get('wr', {}))
    if paint is not None or wet:
        hollow = g.m('SUBTRACT', 1.0, A['h']); pud = g.step(1.0, 1.22, g.m('ADD', g.m('MULTIPLY', hollow, .75), g.m('MULTIPLY', z, .62))) if W['puddle'] else g.m('MULTIPLY', z, 0.0); film = g.m('MULTIPLY', z, W['strength'])
        col = g.mix(film, col, g.mix(1.0, col, (W['dark'],) * 3 + (1,), 'MULTIPLY')); ro = g.m('ADD', g.m('MULTIPLY', ro, g.m('SUBTRACT', 1.0, film)), g.m('MULTIPLY', film, W.get('film', .24))); ro = g.m('ADD', g.m('MULTIPLY', ro, g.m('SUBTRACT', 1.0, pud)), g.m('MULTIPLY', pud, .05)); nrm = g.mix(g.m('MULTIPLY', pud, .93), nrm, (.5, .5, 1, 1)); col = g.mix(g.m('MULTIPLY', pud, .4), col, (.012, .011, .009, 1))
    g.nt.links.new(g.mix(.75, col, A['a'], 'MULTIPLY'), g.b.inputs['Base Color']); g.nt.links.new(ro, g.b.inputs['Roughness']); nm = g.n('NormalMap'); nm.uv_map = 'uv'; g.nt.links.new(nrm, nm.inputs[1]); g.nt.links.new(nm.outputs[0], g.b.inputs['Normal']); return m


def flat(col, rough=.9):
    n = 'flat' + str(col) + str(rough)
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = bpy.data.materials.new(n); g = G(m); g.b.inputs['Base Color'].default_value = (*C(col), 1); g.b.inputs['Roughness'].default_value = rough; return m


def mesh(verts, faces, uvs, mats, fm=None, smooth=False, broken=None):
    """faces with a uv in map units for each corner"""
    me = bpy.data.meshes.new('m'); me.from_pydata([tuple(map(float, v)) for v in verts], [], [tuple(f) for f in faces]); l = me.uv_layers.new(name='uv'); l.data.foreach_set('uv', np.array([q for f in uvs for q in f], np.float32).ravel())
    for m in mats: me.materials.append(m)
    if broken is not None: a = me.color_attributes.new('broken', 'FLOAT_COLOR', 'CORNER'); a.data.foreach_set('color', np.repeat(np.array([[b, b, b, 1] for b in broken], np.float32), [len(f) for f in faces], 0).ravel())
    if fm is not None: me.polygons.foreach_set('material_index', list(fm))
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(faces))
    o = bpy.data.objects.new('o', me); bpy.context.scene.collection.objects.link(o); return o


def plane(x0, y0, x1, y1, mat, z=0.0, uv=lambda x, y: (x, y), n=1):
    X, Y = np.linspace(x0, x1, n + 1), np.linspace(y0, y1, n + 1); V = [(x, y, z) for y in Y for x in X]; Q = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]; return mesh(V, Q, [[uv(V[k][0], V[k][1]) for k in q] for q in Q], [mat])


def box(x0, y0, z0, x1, y1, z1, mat):
    V = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]; Q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]; return mesh(V, Q, [[(0, 0)] * 4] * 6, [mat])


def man(x, y, col='#6a6b4c', z=0.0, yaw=0.0):
    """a stand-in of 72 u, for scale and for the contrast with the coat colours"""
    from math import cos, sin
    for dx, dz, rx, rz, c in ((-4, 18, 4, 18, '#4a4a3c'), (4, 18, 4, 18, '#4a4a3c'), (0, 46, 10, 15, col), (-11, 45, 3, 13, col), (11, 45, 3, 13, col), (0, 65, 5.5, 7, col)):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=12, location=(x + dx * cos(yaw), y + dx * sin(yaw), z + dz)); o = bpy.context.object; o.scale = (rx, rx * .75, rz); o.rotation_euler = (0, 0, yaw); o.data.materials.append(flat(c, .85))


def shot(path, eye, at, fov=70, res=(1600, 900), spp=72, clip=(2, 40000)):
    s = bpy.context.scene; c = bpy.data.cameras.new('c'); c.lens_unit = 'FOV'; c.angle = math.radians(fov); c.clip_start, c.clip_end = clip; o = bpy.data.objects.new('c', c); s.collection.objects.link(o); s.camera = o; o.location = eye; o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler()
    s.render.resolution_x, s.render.resolution_y = res; s.cycles.samples = spp; s.render.image_settings.file_format = 'JPEG'; s.render.image_settings.quality = 88; s.render.filepath = os.path.abspath(path); os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); bpy.ops.render.render(write_still=True)
