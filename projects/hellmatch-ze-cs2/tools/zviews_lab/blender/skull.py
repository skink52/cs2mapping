"""Deadflare (SKUL): the crown of a big peach flesh orb with broad soft folds just below the view, thin hooked
pink-red legs at the lower corners, banks of volumetric fire rising off its sides, sparks."""
import math
import numpy as np
from mathutils import Vector, Matrix
import zvlib as Z
from zvlib import P, V

PEACH = np.array([0.72, 0.36, 0.22])
PEACH_DARK = np.array([0.20, 0.05, 0.03])
LEGC = np.array([0.55, 0.16, 0.14])


def orb(c, R, seed, fold=1.0):
    B = Z.Builder()
    B.ellipsoid(c, (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), (R, R, R * 0.92), 160, 90)
    ob = B.to_object('orb')
    co, nr = Z.arrays(ob)
    q = (co - np.array(tuple(c))) / R
    # broad soft diagonal folds: warped stripes + ridged noise, no sharp creases
    warp = Z.fbm(q * 2.2, 3, seed) - 0.5
    st = np.sin((q[:, 0] * 0.8 + q[:, 1] * 0.5 + q[:, 2] * 0.9) * 11 + warp * 11)
    rid = Z.ridged(q * 4.0 + warp[:, None] * 0.8, 3, seed + 3)
    h = 0.35 * st * 0.5 + 0.65 * (rid - 0.5) * 1.6
    disp = R * 0.06 * h * fold + R * 0.012 * (Z.fbm(q * 14, 3, seed + 8) - 0.5)
    Z.set_co(ob, co + nr * disp[:, None])
    mott = Z.fbm(q * 6, 3, seed + 5)
    shade = np.clip(0.5 + h * 1.4, 0, 1) ** 0.8
    col = PEACH_DARK[None] * (1 - shade[:, None]) + PEACH[None] * shade[:, None]
    col = col * (0.82 + 0.36 * mott[:, None])
    vein = np.clip((Z.ridged(q * 5, 2, seed + 9) - 0.85) * 6, 0, 1)
    col = col * (1 - vein[:, None] * 0.3) + np.array([0.45, 0.08, 0.08])[None] * vein[:, None] * 0.3
    Z.set_attr(ob, 'col', col)
    Z.set_attr(ob, 'rough', 0.42 + 0.15 * (mott - 0.5))
    Z.smooth_shade(ob)
    ob.data.materials.append(Z.skin_material('orbskin', sss=0.5, sss_radius=(1.0, 0.45, 0.3), sss_scale=0.02, coat=0.25,
                                             coat_rough=0.3, pore_scale=500, pore_str=0.3, scale_scale=60, scale_str=0.05,
                                             wr_scale=30, wr_str=0.6, bump_dist=0.003, spec=0.5))
    return ob


def legs(specs, seed):
    """specs: list of control point lists; thin jointed legs ending in a hook"""
    B = Z.Builder()
    paths = []
    for i, pts in enumerate(specs):
        r0 = 0.011
        paths.append(B.tube(pts, lambda t: r0 * (1 - 0.8 * t) + 0.0008, seg=12))
        for j in (1, 2):           # joint knobs
            B.ellipsoid(pts[j], (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), (r0 * 1.05 * (1 - 0.3 * j),) * 3, 14, 8)
    ob = B.to_object('legs')
    Z.fuse(ob, voxel=0.0018, smooth=0.4, iters=4)
    co, nr = Z.arrays(ob)
    tt = np.zeros(len(co)); best = np.full(len(co), 1e9)
    for p in paths:
        t, dd, _ = Z.nearest_on_polyline(co, p)
        m = dd < best; best[m] = dd[m]; tt[m] = t[m]
    rings = np.sin(tt * 60 + Z.fbm(co * 50, 2, seed) * 4)
    Z.set_co(ob, co + nr * (0.0006 * rings)[:, None])
    col = LEGC[None] * (0.7 + 0.5 * Z.fbm(co * 90, 2, seed + 1)[:, None]) * (0.85 + 0.15 * rings[:, None])
    col = col * (1 - 0.5 * np.clip(tt - 0.75, 0, 1)[:, None] * 4)
    Z.set_attr(ob, 'col', col)
    Z.set_attr(ob, 'rough', 0.35 + 0 * tt)
    Z.smooth_shade(ob)
    ob.data.materials.append(Z.skin_material('legskin', sss=0.4, sss_radius=(1.0, 0.3, 0.25), sss_scale=0.004, coat=0.3,
                                             pore_scale=900, pore_str=0.2, scale_scale=100, scale_str=0.05, wr_scale=80,
                                             wr_str=0.3, bump_dist=0.0006, spec=0.5))
    return ob


def flame(loc, size, rot=(0, 0, 0), seed=0, **kw):
    """one bank of fire: a box domain (size = full x, y, z extents) with the flame volume shader"""
    import bpy
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    ob = bpy.context.active_object
    ob.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    ob.rotation_euler = rot
    ob.data.materials.append(Z.fire_volume_material('fire%d' % seed, seed=seed, **kw))
    return ob


def sparks(pts, r, seed):
    B = Z.Builder()
    rng = np.random.RandomState(seed)
    for p in pts:
        rr = r * rng.uniform(0.5, 1.2)
        B.ellipsoid(p, (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), (rr, rr, rr * rng.uniform(1.5, 3.0)), 8, 6)
    ob = B.to_object('sparks')
    ob.data.materials.append(Z.emit_material('spark', (1.0, 0.85, 0.35), 25))
    return ob


# ---------------------------------------------------------------- flame tongues (FIRE-like): emissive ribbons
def tongue_bank(specs, seed, strength=1.0, name='flames'):
    """specs: list of (base Vector, height m, width m, lean Vector (sideways drift at the tip), curl).
    Each tongue is a ribbon facing the camera, widest low down, pointed and wavy; colour runs white-yellow at the
    root to orange and red at the tip, and a noise mask in the shader eats the edges and the tip into licks."""
    import bpy
    B = Z.Builder()
    rng = np.random.RandomState(seed)
    paths = []
    for (base, h, w, lean, curl) in specs:
        up = V(0, 0, 1)
        side = V(1, 0, 0)
        ph = rng.uniform(0, 6.28)
        pts = []
        for k in range(6):
            t = k / 5
            sway = math.sin(ph + t * 5.0) * w * 0.35 * t + curl * w * t * t
            pts.append(base + up * h * t + lean * (t ** 1.6) + side * sway)
        prof = lambda t, w=w: w * 0.5 * (math.sin(math.pi * min(1, (t + 0.08) ** 0.7)) * (1 - t) ** 0.6 + 0.02)
        paths.append(B.tube(pts, prof, up=V(0, -1, 0), flat=0.3, seg=14, n=30))
    ob = B.to_object(name)
    co, nr = Z.arrays(ob)
    tt = np.zeros(len(co)); best = np.full(len(co), 1e9)
    for p in paths:
        t, dd, _ = Z.nearest_on_polyline(co, p)
        m = dd < best; best[m] = dd[m]; tt[m] = t[m]
    Z.set_attr(ob, 'tt', tt)
    Z.smooth_shade(ob)
    ob.data.materials.append(tongue_mat(seed, strength))
    return ob


def tongue_mat(seed, strength):
    m, nt, out = Z._nodes('tongue%d' % seed)
    L = nt.links
    at = nt.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'tt'
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.5
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (90, 90, 24)
    mp.inputs['Location'].default_value = (seed * 1.7, seed * 2.9, seed * 0.3)
    L.new(tc.outputs['Object'], mp.inputs['Vector'])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Detail'].default_value = 6; nz.inputs['Roughness'].default_value = 0.6
    nz.inputs['Distortion'].default_value = 1.2
    L.new(mp.outputs['Vector'], nz.inputs['Vector'])

    def mth(op, a, b):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]
    # heat: 1 at the root/core, falls toward the tip and the ribbon's limb
    heat = mth('SUBTRACT', mth('SUBTRACT', 1.05, mth('MULTIPLY', at.outputs['Fac'], 0.95)), mth('MULTIPLY', lw.outputs['Facing'], 0.55))
    heat = mth('ADD', heat, mth('MULTIPLY', mth('SUBTRACT', nz.outputs['Fac'], 0.5), 0.6))
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.05; el[0].color = (0.35, 0.03, 0.0, 1)
    el[1].position = 0.95; el[1].color = (1.0, 0.98, 0.85, 1)
    e2 = el.new(0.35); e2.color = (0.95, 0.32, 0.02, 1)
    e3 = el.new(0.65); e3.color = (1.0, 0.75, 0.12, 1)
    L.new(heat, ramp.inputs['Fac'])
    em = nt.nodes.new('ShaderNodeEmission'); em.inputs['Strength'].default_value = 1.15 * strength
    L.new(ramp.outputs['Color'], em.inputs['Color'])
    # alpha: hard-edged noise threshold that eats more toward the tip
    a = mth('MULTIPLY', mth('SUBTRACT', mth('ADD', nz.outputs['Fac'], 0.42), mth('ADD', mth('MULTIPLY', at.outputs['Fac'], 0.55),
                                                                                  mth('MULTIPLY', lw.outputs['Facing'], 0.35))), 14.0)
    cl = nt.nodes.new('ShaderNodeClamp'); L.new(a, cl.inputs['Value'])
    tr = nt.nodes.new('ShaderNodeBsdfTransparent')
    mix = nt.nodes.new('ShaderNodeMixShader')
    L.new(cl.outputs[0], mix.inputs['Fac']); L.new(tr.outputs[0], mix.inputs[1]); L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs['Surface'])
    return m


def bank(x0, x1, ybase, hpx, n, depth, seed, lean_px=0.0, wpx=None, yjit=6):
    """n tongues between screen x0..x1 rising hpx pixels from ybase at depth; lean_px drifts the tips sideways"""
    rng = np.random.RandomState(seed)
    k = depth * Z.TAN / 160.0          # metres per horizontal pixel at that depth
    kv = depth * Z.TAN * 0.75 / 100.0  # metres per vertical pixel
    specs = []
    for i in range(n):
        x = x0 + (x1 - x0) * (i + rng.uniform(0.1, 0.9)) / n
        y = ybase + rng.uniform(-yjit, yjit)
        h = hpx * rng.uniform(0.55, 1.1) * kv
        w = (wpx or (x1 - x0) / n * 1.8) * rng.uniform(0.7, 1.3) * k
        base = Z.P(x, y, depth + rng.uniform(-0.02, 0.02))
        specs.append((base, h, w, V(lean_px * k * rng.uniform(0.6, 1.2), 0, 0), rng.uniform(-0.6, 0.6)))
    return specs
