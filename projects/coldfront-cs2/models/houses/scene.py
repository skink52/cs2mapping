"""Path-traced review pictures (Blender's Cycles as a Python module, CPU): review tool only, nothing in the build needs it. AI-generated (Claude) for skink52."""
import os, math
import numpy as np
import bpy

OUT = os.environ.get('HOUSES_OUT', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out'))


def reset(grey=False):
    bpy.ops.wm.read_factory_settings(use_empty=True); s = bpy.context.scene; s.render.engine = 'CYCLES'; s.cycles.device = 'CPU'; s.cycles.use_denoising = True; s.cycles.max_bounces = 5; s.cycles.transparent_max_bounces = 6
    s.view_settings.view_transform = 'AgX' if False else 'Standard'; s.render.threads_mode = 'AUTO'; s.render.use_persistent_data = True; s.cycles.adaptive_threshold = .03
    w = bpy.data.worlds.new('w'); s.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes['Background']
    # overcast: brighter overhead, a paler band low in the west, dark bank in the south-east
    tc = nt.nodes.new('ShaderNodeTexCoord'); sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0]); r = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(sep.outputs[2], r.inputs[0])
    e = r.color_ramp.elements; e[0].position = 0.0; e[0].color = (.50, .55, .58, 1); e[1].position = .6; e[1].color = (.62, .69, .75, 1); nt.links.new(r.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = 1.0
    l = bpy.data.lights.new('sun', 'SUN'); l.energy = 1.5; l.angle = math.radians(12); l.color = (1, .93, .82); o = bpy.data.objects.new('sun', l); o.visible_glossy = False; o.rotation_euler = (math.radians(52), 0, math.radians(205 - 90 + 180)); s.collection.objects.link(o)
    return s


def sun(yaw, pitch=38, energy=1.5):
    o = bpy.data.objects['sun']; o.data.energy = energy; o.rotation_euler = (math.radians(90 - pitch), 0, math.radians(yaw)) 


_m = {}
def material(key, grey=False):
    k = (key, grey)
    if k in bpy.data.materials.keys(): return bpy.data.materials[str(k)]
    if str(k) in bpy.data.materials: return bpy.data.materials[str(k)]
    m = bpy.data.materials.new(str(k)); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']; at = nt.nodes.new('ShaderNodeVertexColor'); at.layer_name = 'tint'
    if grey: nt.links.new(at.outputs[0], b.inputs['Base Color']); b.inputs['Roughness'].default_value = .8; return m
    if key == 'glass':
        b.inputs['Base Color'].default_value = (.02, .025, .025, 1); b.inputs['Roughness'].default_value = .04; b.inputs['Alpha'].default_value = .16; return m
    def tex(n, noncol=True):
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(OUT, 'textures', 'cf_house_%s_%s.png' % (key, n)), check_existing=True); t.image.colorspace_settings.name = 'Non-Color' if noncol else 'sRGB'; return t
    col = tex('color', False); mk = tex('mask'); mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'; mx.inputs[0].default_value = 1
    nt.links.new(mk.outputs[0], mx.inputs[0]); nt.links.new(col.outputs[0], mx.inputs[6]); nt.links.new(at.outputs[0], mx.inputs[7]); nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    nt.links.new(tex('rough').outputs[0], b.inputs['Roughness']); nt.links.new(tex('metal').outputs[0], b.inputs['Metallic'])
    n = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(tex('normal').outputs[0], n.inputs[1]); nt.links.new(n.outputs[0], b.inputs['Normal'])
    g = tex('glow', False); nt.links.new(g.outputs[0], b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value = 2.2
    return m


LIN = lambda c: np.where(np.asarray(c) <= .04045, np.asarray(c) / 12.92, ((np.asarray(c) + .055) / 1.055) ** 2.4)


def add(name, mesh, loc=(0, 0, 0), yaw=0.0, grey=False, col=None):
    if not mesh.P: return
    V, T, N, idx = mesh.triangles(); n = len(V); me = bpy.data.meshes.new(name); me.from_pydata(V.reshape(-1, 3).tolist(), [], np.arange(3 * n).reshape(-1, 3).tolist())
    uv = me.uv_layers.new(name='uv'); t = T.reshape(-1, 2).copy(); t[:, 1] = 1 - t[:, 1]; uv.data.foreach_set('uv', t.ravel().astype(np.float32))
    ca = me.color_attributes.new('tint', 'FLOAT_COLOR', 'CORNER'); tint = np.array([mesh.tint[i] if mesh.layer[i] != 'glass' else (1, 1, 1) for i in idx]); tint = LIN(np.clip(tint, 0, 1)) * np.where(tint > 1, tint, 1)
    if col is not None: tint = np.repeat(LIN(np.array(col))[None], n, 0)
    ca.data.foreach_set('color', np.repeat(np.c_[tint, np.ones(n)], 3, 0).ravel().astype(np.float32))
    keys = sorted({('glass' if mesh.layer[i] == 'glass' else mesh.mat[i]) for i in range(len(mesh.P))}); mi = {k: i for i, k in enumerate(keys)}
    for k in keys: me.materials.append(material(k, grey))
    me.polygons.foreach_set('material_index', [mi['glass' if mesh.layer[i] == 'glass' else mesh.mat[i]] for i in idx]); me.polygons.foreach_set('use_smooth', [True] * n)
    me.normals_split_custom_set(N.reshape(-1, 3).tolist()); o = bpy.data.objects.new(name, me); o.location = loc; o.rotation_euler = (0, 0, math.radians(yaw)); bpy.context.scene.collection.objects.link(o)
    return o


def ground(size=9000, wet=.35):
    me = bpy.data.meshes.new('g'); s = size; me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)]); m = bpy.data.materials.new('ground'); m.use_nodes = True; nt = m.node_tree; b = nt.nodes['Principled BSDF']
    tc = nt.nodes.new('ShaderNodeTexCoord'); v = nt.nodes.new('ShaderNodeTexVoronoi'); v.inputs['Scale'].default_value = .16; nt.links.new(tc.outputs['Object'], v.inputs[0]); v.feature = 'DISTANCE_TO_EDGE'
    r = nt.nodes.new('ShaderNodeValToRGB'); nt.links.new(v.outputs[0], r.inputs[0]); r.color_ramp.elements[0].color = (.03, .028, .022, 1); r.color_ramp.elements[1].color = (.095, .085, .07, 1); r.color_ramp.elements[1].position = .12; nt.links.new(r.outputs[0], b.inputs['Base Color'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Distance'].default_value = 1.2; nt.links.new(r.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal']); b.inputs['Roughness'].default_value = .5
    me.materials.append(m); o = bpy.data.objects.new('g', me); bpy.context.scene.collection.objects.link(o)


def lamp(at, col, power=60000, r=4):
    l = bpy.data.lights.new('l', 'POINT'); l.energy = power; l.color = [c / 255 for c in col]; l.shadow_soft_size = r; o = bpy.data.objects.new('l', l); o.location = at; bpy.context.scene.collection.objects.link(o)


def shot(path, eye, at, fov=70, res=(1280, 720), spp=48):
    s = bpy.context.scene; c = bpy.data.cameras.new('c'); c.lens_unit = 'FOV'; c.angle = math.radians(fov); c.clip_start = 1; c.clip_end = 40000; o = bpy.data.objects.new('c', c); s.collection.objects.link(o); s.camera = o
    from mathutils import Vector
    o.location = eye; o.rotation_euler = (Vector(at) - Vector(eye)).to_track_quat('-Z', 'Y').to_euler(); s.render.resolution_x, s.render.resolution_y = res; s.cycles.samples = spp; j = path.endswith('.jpg'); s.render.image_settings.file_format = 'JPEG' if j else 'PNG'
    if j: s.render.image_settings.quality = 90
    s.render.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True); bpy.data.objects.remove(o)
