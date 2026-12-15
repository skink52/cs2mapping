"""Blender-side helpers for the 3D zombie-view frames (run inside Blender; numpy only, no addons).

Geometry is built as swept tubes / ellipsoids written straight into one mesh, fused with a voxel remesh, smoothed so
the joins fillet like flesh, then displaced per vertex with deterministic numpy noise (ribs, wrinkles, folds, veins)
and given per-vertex colour / roughness attributes the skin shaders read. Fine detail (pores, scale bumps) is shader
bump. Everything is seeded: the same arguments give the same render.

World axes: camera at the origin looking along +Y, X to the right, Z up. P(px, py, d) gives the world point that
shows at Doom screen pixel (px, py) of the 320x200 view at depth d metres.
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix

HFOV = 74.0                       # horizontal field of view of the 4:3 view
TAN = math.tan(math.radians(HFOV / 2))


def P(px, py, d):
    return Vector(((px - 160) / 160 * d * TAN, d, (100 - py) / 100 * d * TAN * 0.75))


def V(*a):
    return Vector(a)


# ---------------------------------------------------------------- numpy noise (deterministic)
def _h3(ix, iy, iz, seed):
    h = (ix * 73856093) ^ (iy * 19349663) ^ (iz * 83492791) ^ (seed * 2654435761 & 0xffffffff)
    h &= 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return ((h ^ (h >> 16)) & 0xffff) / 65535.0


def vnoise3(p, seed=0):
    """value noise in [0,1] at points p (N,3)"""
    f = np.floor(p)
    i = f.astype(np.int64)
    t = p - f
    t = t * t * (3 - 2 * t)
    out = 0
    for dx in (0, 1):
        wx = t[:, 0] if dx else 1 - t[:, 0]
        for dy in (0, 1):
            wy = t[:, 1] if dy else 1 - t[:, 1]
            for dz in (0, 1):
                wz = t[:, 2] if dz else 1 - t[:, 2]
                out = out + wx * wy * wz * _h3(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz, seed)
    return out


def fbm(p, octaves=4, seed=0, lac=2.03, gain=0.5):
    s, a, tot = 0, 1.0, 0
    for o in range(octaves):
        s = s + a * vnoise3(p * (lac ** o) + o * 17.13, seed + o * 101)
        tot += a
        a *= gain
    return s / tot


def ridged(p, octaves=3, seed=0):
    s, a, tot = 0, 1.0, 0
    for o in range(octaves):
        n = 1 - np.abs(2 * vnoise3(p * (2.1 ** o) + o * 7.7, seed + o * 31) - 1)
        s = s + a * n * n
        tot += a
        a *= 0.5
    return s / tot


# ---------------------------------------------------------------- mesh building
class Builder:
    """collects tubes / ellipsoids into one vertex/face list"""

    def __init__(self):
        self.v = []
        self.f = []

    def _ring_mesh(self, rings, cap0=True, cap1=True):
        n = len(rings[0])
        base = len(self.v)
        for r in rings:
            self.v.extend(r)
        for i in range(len(rings) - 1):
            for j in range(n):
                a = base + i * n + j
                b = base + i * n + (j + 1) % n
                self.f.append((a, b, b + n, a + n))
        if cap0:
            c = len(self.v); self.v.append(sum(rings[0], Vector()) / n)
            for j in range(n):
                self.f.append((c, base + (j + 1) % n, base + j))
        if cap1:
            c = len(self.v); self.v.append(sum(rings[-1], Vector()) / n)
            last = base + (len(rings) - 1) * n
            for j in range(n):
                self.f.append((c, last + j, last + (j + 1) % n))

    def tube(self, pts, radii, up=None, flat=1.0, n=None, seg=18, flat_fn=None, round_ends=True):
        """sweep along a Catmull-Rom spline through pts; radii: per control point (list) or callable(t);
        flat: cross-section height/width (width along `side`, height along `up`)"""
        pts = [Vector(p) for p in pts]
        if n is None:
            L = sum((pts[i + 1] - pts[i]).length for i in range(len(pts) - 1))
            n = max(8, int(L / 0.004))
        path = spline(pts, n)
        if callable(radii):
            rad = [radii(i / (n - 1)) for i in range(n)]
        else:
            rad = list(np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii))
        tans = [(path[min(i + 1, n - 1)] - path[max(i - 1, 0)]).normalized() for i in range(n)]
        u = Vector(up) if up is not None else Vector((0, 0, 1))
        if abs(u.dot(tans[0])) > 0.95:
            u = Vector((1, 0, 0))
        rings = []
        nrm = (u - tans[0] * u.dot(tans[0])).normalized()
        for i in range(n):
            t = tans[i]
            nrm = (nrm - t * nrm.dot(t)).normalized()          # parallel transport
            side = t.cross(nrm).normalized()
            fl = flat_fn(i / (n - 1)) if flat_fn else flat
            ring = []
            for j in range(seg):
                a = 2 * math.pi * j / seg
                ring.append(path[i] + side * (math.cos(a) * rad[i]) + nrm * (math.sin(a) * rad[i] * fl))
            rings.append(ring)
        if round_ends:          # domed ends so the remesh gives rounded tips
            for end in (0, 1):
                k = 0 if end == 0 else n - 1
                t = tans[k] * (-1 if end == 0 else 1)
                c = path[k]
                extra = []
                for s in (0.55, 0.85, 0.97):
                    ang = s * math.pi / 2
                    sc, off = math.cos(ang), math.sin(ang) * rad[k]
                    extra.append([c + (p - c) * sc + t * off for p in rings[k]])
                rings = (extra[::-1] + rings) if end == 0 else (rings + extra)
        self._ring_mesh(rings)
        return path

    def ellipsoid(self, c, axes, radii, nu=24, nv=14):
        """axes: 3 orthonormal Vectors, radii: 3 floats"""
        c = Vector(c); ax = [Vector(a).normalized() for a in axes]
        rings = []
        for i in range(1, nv):
            th = math.pi * i / nv
            ring = []
            for j in range(nu):
                ph = 2 * math.pi * j / nu
                d = ax[0] * (math.sin(th) * math.cos(ph) * radii[0]) + ax[1] * (math.sin(th) * math.sin(ph) * radii[1]) \
                    + ax[2] * (math.cos(th) * radii[2])
                ring.append(c + d)
            rings.append(ring)
        base = len(self.v)
        self._ring_mesh(rings, cap0=False, cap1=False)
        top = len(self.v); self.v.append(c + ax[2] * radii[2])
        bot = len(self.v); self.v.append(c - ax[2] * radii[2])
        last = base + (nv - 2) * nu
        for j in range(nu):
            self.f.append((top, base + (j + 1) % nu, base + j))
            self.f.append((bot, last + j, last + (j + 1) % nu))

    def to_object(self, name):
        me = bpy.data.meshes.new(name)
        me.from_pydata([tuple(v) for v in self.v], [], self.f)
        me.validate()
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def spline(pts, n):
    """Catmull-Rom through pts, n samples"""
    if len(pts) == 2:
        return [pts[0].lerp(pts[1], i / (n - 1)) for i in range(n)]
    P_ = [pts[0] * 2 - pts[1]] + list(pts) + [pts[-1] * 2 - pts[-2]]
    seglen = [(P_[i + 2] - P_[i + 1]).length for i in range(len(pts) - 1)]
    tot = sum(seglen)
    out = []
    for k in range(n):
        s = k / (n - 1) * tot
        i = 0
        while i < len(seglen) - 1 and s > seglen[i]:
            s -= seglen[i]; i += 1
        t = s / seglen[i] if seglen[i] > 0 else 0
        p0, p1, p2, p3 = P_[i], P_[i + 1], P_[i + 2], P_[i + 3]
        t2, t3 = t * t, t * t * t
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return out


def fuse(ob, voxel=0.0022, smooth=0.6, iters=8):
    """voxel remesh + smooth, applied"""
    r = ob.modifiers.new('remesh', 'REMESH'); r.mode = 'VOXEL'; r.voxel_size = voxel; r.adaptivity = 0
    s = ob.modifiers.new('smooth', 'SMOOTH'); s.factor = smooth; s.iterations = iters
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    old = ob.data
    ob.modifiers.clear()
    ob.data = me
    bpy.data.meshes.remove(old)
    return ob


def arrays(ob):
    me = ob.data
    n = len(me.vertices)
    co = np.zeros(n * 3); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    nr = np.zeros(n * 3)
    try:
        me.vertex_normals.foreach_get('vector', nr)
    except Exception:
        me.vertices.foreach_get('normal', nr)
    return co, nr.reshape(-1, 3)


def set_co(ob, co):
    ob.data.vertices.foreach_set('co', co.ravel())
    ob.data.update()


def set_attr(ob, name, arr):
    me = ob.data
    arr = np.asarray(arr, np.float32)
    if arr.ndim == 2:
        a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT_COLOR', 'POINT')
        if arr.shape[1] == 3:
            arr = np.concatenate([arr, np.ones((len(arr), 1), np.float32)], 1)
        a.data.foreach_set('color', arr.ravel())
    else:
        a = me.attributes.get(name) or me.attributes.new(name, 'FLOAT', 'POINT')
        a.data.foreach_set('value', arr.ravel())


def smooth_shade(ob):
    me = ob.data
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.update()


def nearest_on_polyline(co, path):
    """for points co (N,3) and a polyline path (list of Vectors): param t in [0,1], distance, closest point"""
    P0 = np.array([tuple(p) for p in path])
    best = np.full(len(co), 1e9); bt = np.zeros(len(co)); bc = np.zeros_like(co)
    L = np.r_[0, np.cumsum(np.linalg.norm(P0[1:] - P0[:-1], axis=1))]
    for i in range(len(P0) - 1):
        a, b = P0[i], P0[i + 1]
        ab = b - a
        t = np.clip(((co - a) @ ab) / max(ab @ ab, 1e-12), 0, 1)
        c = a + t[:, None] * ab
        d = np.linalg.norm(co - c, axis=1)
        m = d < best
        best[m] = d[m]; bc[m] = c[m]; bt[m] = (L[i] + t[m] * np.linalg.norm(ab)) / L[-1]
    return bt, best, bc


# ---------------------------------------------------------------- materials
def _nodes(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != 'OUTPUT_MATERIAL':
            nt.nodes.remove(n)
    return m, nt, nt.nodes['Material Output']


def skin_material(name, sss=0.25, sss_radius=(1.0, 0.35, 0.2), sss_scale=0.006, coat=0.0, coat_rough=0.2,
                  pore_scale=900.0, pore_str=0.25, scale_scale=180.0, scale_str=0.35, wr_scale=60.0, wr_str=0.3,
                  bump_dist=0.0015, spec=0.5, emit_attr=None):
    """Principled skin reading the per-vertex 'col' and 'rough' attributes; bump = pores + scale cells + wrinkles"""
    m, nt, out = _nodes(name)
    L = nt.links
    bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    col = nt.nodes.new('ShaderNodeAttribute'); col.attribute_name = 'col'
    rough = nt.nodes.new('ShaderNodeAttribute'); rough.attribute_name = 'rough'
    L.new(col.outputs['Color'], bs.inputs['Base Color'])
    L.new(rough.outputs['Fac'], bs.inputs['Roughness'])
    bs.inputs['Subsurface Weight'].default_value = sss
    bs.inputs['Subsurface Radius'].default_value = sss_radius
    bs.inputs['Subsurface Scale'].default_value = sss_scale
    bs.inputs['Specular IOR Level'].default_value = spec
    bs.inputs['Coat Weight'].default_value = coat
    bs.inputs['Coat Roughness'].default_value = coat_rough
    tc = nt.nodes.new('ShaderNodeTexCoord')
    pores = nt.nodes.new('ShaderNodeTexNoise'); pores.inputs['Scale'].default_value = pore_scale
    pores.inputs['Detail'].default_value = 2.0
    vor = nt.nodes.new('ShaderNodeTexVoronoi'); vor.inputs['Scale'].default_value = scale_scale
    vor.feature = 'F1'
    wr = nt.nodes.new('ShaderNodeTexNoise'); wr.inputs['Scale'].default_value = wr_scale
    wr.inputs['Detail'].default_value = 6.0; wr.inputs['Roughness'].default_value = 0.6
    for t in (pores, vor, wr):
        L.new(tc.outputs['Object'], t.inputs['Vector'])
    # height = pores*ps + voronoi distance*ss + wrinkles*ws
    def mul(sock, k):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = 'MULTIPLY'
        L.new(sock, n.inputs[0]); n.inputs[1].default_value = k
        return n.outputs[0]

    def add(a, b):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = 'ADD'
        L.new(a, n.inputs[0]); L.new(b, n.inputs[1])
        return n.outputs[0]
    h = add(add(mul(pores.outputs['Fac'], pore_str), mul(vor.outputs['Distance'], scale_str)), mul(wr.outputs['Fac'], wr_str))
    bump = nt.nodes.new('ShaderNodeBump'); bump.inputs['Distance'].default_value = bump_dist
    bump.inputs['Strength'].default_value = 1.0
    L.new(h, bump.inputs['Height'])
    L.new(bump.outputs['Normal'], bs.inputs['Normal'])
    L.new(bump.outputs['Normal'], bs.inputs['Coat Normal'])
    if emit_attr:
        em = nt.nodes.new('ShaderNodeAttribute'); em.attribute_name = emit_attr
        L.new(em.outputs['Color'], bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value = 1.0
    L.new(bs.outputs['BSDF'], out.inputs['Surface'])
    return m


def emit_material(name, color, strength):
    m, nt, out = _nodes(name)
    e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = tuple(color) + (1,)
    e.inputs['Strength'].default_value = strength
    nt.links.new(e.outputs[0], out.inputs['Surface'])
    return m


def fire_volume_material(name, seed=0, scale=9.0, stretch=2.6, density=60.0, emit=18.0, temp_lo=900, temp_hi=2200,
                         speed_dir=(0, 0, 1), lean=(0, 0, 0)):
    """flame volume for a unit-cube domain (object coords -1..1): density from fbm noise stretched along local Z,
    fading upward and toward the sides; emission by blackbody of the density"""
    m, nt, out = _nodes(name)
    L = nt.links
    tc = nt.nodes.new('ShaderNodeTexCoord')
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); L.new(tc.outputs['Object'], sep.inputs[0])
    # warp coords: scale z down (tall tongues), shift by seed
    mp = nt.nodes.new('ShaderNodeMapping')
    mp.inputs['Scale'].default_value = (1.0, 1.0, 1.0 / stretch)
    mp.inputs['Location'].default_value = (seed * 3.1, seed * 1.7, seed * 2.3)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = scale
    nz.inputs['Detail'].default_value = 8.0; nz.inputs['Roughness'].default_value = 0.62
    nz.inputs['Distortion'].default_value = 0.6
    L.new(mp.outputs['Vector'], nz.inputs['Vector'])
    # shape: (1 - (z+1)/2)^0.8 height falloff * (1 - x^2)(1 - y^2)
    def math(op, a, b=None, k=None):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = a
        else:
            L.new(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = b
            else:
                L.new(b, n.inputs[1])
        return n.outputs[0]
    zt = math('MULTIPLY', math('ADD', sep.outputs['Z'], 1.0), 0.5)          # 0 bottom .. 1 top
    hfall = math('POWER', math('SUBTRACT', 1.0, zt), 1.4)
    xs = math('SUBTRACT', 1.0, math('MULTIPLY', sep.outputs['X'], sep.outputs['X']))
    ys = math('SUBTRACT', 1.0, math('MULTIPLY', sep.outputs['Y'], sep.outputs['Y']))
    shape = math('MULTIPLY', math('MULTIPLY', xs, ys), hfall)
    # density = clamp((noise - (1 - shape)*0.9 - 0.08) * 4)
    d0 = math('SUBTRACT', nz.outputs['Fac'], math('MULTIPLY', math('SUBTRACT', 1.0, shape), 0.75))
    d1 = math('MULTIPLY', math('SUBTRACT', d0, 0.12), 9.0)
    dcl = nt.nodes.new('ShaderNodeClamp'); L.new(d1, dcl.inputs['Value'])
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    L.new(math('MULTIPLY', dcl.outputs[0], density), vol.inputs['Density'])
    vol.inputs['Absorption Color'].default_value = (0.0, 0.0, 0.0, 1)
    vol.inputs['Color'].default_value = (0.3, 0.1, 0.02, 1)
    L.new(math('MULTIPLY', dcl.outputs[0], emit), vol.inputs['Blackbody Intensity'])
    tmp = math('ADD', math('MULTIPLY', math('POWER', dcl.outputs[0], 0.7), temp_hi - temp_lo), temp_lo)
    L.new(tmp, vol.inputs['Temperature'])
    L.new(vol.outputs[0], out.inputs['Volume'])
    return m


# ---------------------------------------------------------------- scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def setup(res_x, samples, seed, ambient=(0.02, 0.016, 0.014)):
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'
    sc.cycles.samples = samples
    sc.cycles.seed = seed
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = 'OPENIMAGEDENOISE'
    except Exception:
        pass
    sc.cycles.max_bounces = 6
    sc.cycles.volume_bounces = 0
    sc.cycles.volume_step_rate = 1.0
    sc.render.resolution_x = res_x
    sc.render.resolution_y = res_x * 3 // 4
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.threads_mode = 'AUTO'
    sc.view_settings.view_transform = 'Standard'
    sc.view_settings.look = 'None'
    sc.render.image_settings.file_format = 'PNG'
    sc.render.image_settings.color_mode = 'RGBA'
    sc.render.image_settings.color_depth = '16'
    w = bpy.data.worlds.new('w'); sc.world = w
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = ambient + (1,)
    w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0
    cam = bpy.data.cameras.new('cam')
    cam.sensor_fit = 'HORIZONTAL'
    cam.angle = math.radians(HFOV)
    cam.clip_start = 0.01
    co = bpy.data.objects.new('cam', cam)
    co.rotation_euler = (math.pi / 2, 0, 0)
    sc.collection.objects.link(co)
    sc.camera = co
    return sc


def light(kind, loc, target, energy, color=(1, 1, 1), size=0.5, name='L'):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if kind == 'AREA':
        ld.size = size
    elif kind in ('POINT', 'SPOT'):
        ld.shadow_soft_size = size
    ob = bpy.data.objects.new(name, ld)
    ob.location = Vector(loc)
    d = Vector(target) - Vector(loc)
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
    bpy.context.scene.collection.objects.link(ob)
    return ob


def doom_lights(target, key=1.0, fill=1.0, rim=1.0):
    """the Freedoom-hands rig: warm key from the upper left front, dim cool fill from the right, rim from behind"""
    t = Vector(target)
    light('AREA', t + V(-0.9, -0.55, 0.85), t, 75 * key, (1.0, 0.80, 0.58), 0.5, 'key')
    light('AREA', t + V(0.9, -0.4, -0.1), t, 8 * fill, (0.8, 0.8, 0.9), 0.8, 'fill')
    light('AREA', t + V(0.4, 0.7, 0.6), t, 70 * rim, (1.0, 0.75, 0.5), 0.3, 'rim')


def render(path):
    bpy.context.scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
