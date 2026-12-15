"""Imp (TROO) arm and hand: dark brown ribbed hide with TROO's gold chevrons on the forearm, long knobbly fingers,
bony hooked claws, small bone spurs along the ulna. Built per pose (no armature): the pose is a dict of joint angles."""
import math
import numpy as np
from mathutils import Vector, Matrix
import zvlib as Z
from zvlib import V

HIDE = np.array([0.026, 0.013, 0.007])
HIDE_DARK = np.array([0.020, 0.012, 0.008])
GOLD = np.array([0.55, 0.30, 0.04])
BONE = np.array([0.50, 0.40, 0.27])


def rot(v, axis, ang):
    return Matrix.Rotation(ang, 3, axis) @ v


class Hand:
    """one arm. pose keys: elbow, wrist (Vectors), fwd (wrist->knuckles), up (back of hand), hand (+1 right, -1 left),
    curl: 5 lists of joint curl (radians, + toward palm) thumb..pinky, spread: 5 angles, claw: claw hook extra,
    scale: overall size"""

    def __init__(self, pose, seed):
        self.p = pose
        self.seed = seed
        self.flesh = Z.Builder()
        self.horn = Z.Builder()
        self.horn_paths = []
        self.joints = []          # (centre, radius) for wrinkle bands
        self.forearm = None
        self.build()

    def build(self):
        p = self.p
        k = p.get('scale', 1.0)
        f = p['fwd'].normalized()
        u = (p['up'] - f * p['up'].dot(f)).normalized()
        s = f.cross(u).normalized() * p['hand']          # toward the little finger
        w = p['wrist']
        el = p['elbow']
        # forearm: thicker at the elbow end, slightly flattened, a muscle bulge on the thumb side
        mid = el.lerp(w, 0.5) + u * 0.012 * k
        self.forearm = self.flesh.tube([el, mid, w], [0.050 * k, 0.045 * k, 0.036 * k], up=u, flat=0.8)
        self.fa_axis = (el, w)
        self.flesh.ellipsoid(el.lerp(w, 0.32) - s * 0.016 * k + u * 0.012 * k, (s, (w - el).normalized(), u),
                             (0.036 * k, 0.11 * k, 0.034 * k))
        # wrist knob (ulna head) and palm
        self.flesh.ellipsoid(w + s * 0.022 * k + u * 0.006 * k, (s, f, u), (0.013 * k, 0.014 * k, 0.012 * k))
        pc = w + f * 0.048 * k
        self.flesh.ellipsoid(pc - u * 0.004 * k, (s, f, u), (0.047 * k, 0.056 * k, 0.021 * k))
        # fingers: thumb, index, middle, ring, little
        lens = [(0.040, 0.034), (0.052, 0.036, 0.030), (0.058, 0.040, 0.032), (0.054, 0.037, 0.030), (0.044, 0.031, 0.026)]
        offs = [None, -0.027, -0.009, 0.009, 0.026]
        rads = [0.0150, 0.0138, 0.0142, 0.0136, 0.0122]
        for i in range(5):
            curl = p['curl'][i]
            spread = p['spread'][i]
            if i == 0:
                base = w + f * 0.030 * k - s * 0.030 * k - u * 0.008 * k
                d = rot(f, u, p['hand'] * 0.75)                # angled out toward the thumb side
                d = rot(d, s, 0.35)
                fu = (u - d * u.dot(d)).normalized()
                fu = rot(fu, d, -0.6 * p['hand'])              # thumb turned toward the palm
            else:
                base = w + f * 0.090 * k + s * offs[i] * k + u * 0.004 * k
                d = rot(f, u, -spread * p['hand'])
                fu = u.copy()
                # metacarpal tendon ridge on the back of the hand
                self.flesh.tube([w + s * offs[i] * 0.55 * k + u * 0.006 * k, base + u * 0.004 * k],
                                [0.0068 * k, 0.0078 * k], up=u, flat=0.7, seg=10)
            fs = d.cross(fu).normalized()
            pts = [base]
            r0 = rads[i] * k
            cur = base
            dd, uu = d.copy(), fu.copy()
            for j, L in enumerate(lens[i]):
                ang = curl[j] if j < len(curl) else curl[-1]
                dd = rot(dd, fs, -ang); uu = rot(uu, fs, -ang)
                cur = cur + dd * L * k
                pts.append(cur)
            radii = [r0 * (1 - 0.32 * j / len(lens[i])) for j in range(len(pts))]
            self.flesh.tube(pts, radii, up=uu, flat=0.85, seg=14)
            for j in range(len(pts) - 1):      # knobbly knuckles
                self.flesh.ellipsoid(pts[j] + uu * 0.0025 * k, (fs, dd, uu), (radii[j] * 1.12, radii[j] * 0.9, radii[j] * 1.02), 16, 10)
                self.joints.append((pts[j], radii[j]))
            # claw: grows out of the fingertip, hooking toward the palm
            hook = p.get('claw', 0.5)
            cl = (0.050 if i else 0.044) * k * p.get('claw_len', 1.0)
            c0 = pts[-1] - dd * radii[-1] * 0.4 + uu * radii[-1] * 0.25
            d1 = rot(dd, fs, -hook * 0.45)
            d2 = rot(dd, fs, -hook * 1.3)
            cpts = [c0, c0 + dd * cl * 0.35 + uu * 0.002 * k, c0 + dd * cl * 0.35 + d1 * cl * 0.35, c0 + dd * cl * 0.35 + d1 * cl * 0.35 + d2 * cl * 0.3]
            cr = radii[-1] * 0.95
            path = self.horn.tube(cpts, lambda t, cr=cr: cr * (1 - t) ** 0.85 + 0.0003, up=uu, flat=0.8, seg=14, n=26)
            self.horn_paths.append(path)
        # bone spurs along the ulna (little-finger side of the forearm), pointing back toward the elbow
        ax = (w - el)
        for j, t in enumerate((0.25, 0.42, 0.58, 0.73)):
            b = el + ax * t + s * 0.040 * k * (1.1 - 0.35 * t) + u * 0.022 * k
            out = (s * 0.8 + u * 0.6).normalized()
            back = -ax.normalized()
            L = (0.028 - 0.004 * j) * k
            sp = [b - out * 0.006 * k, b + out * L * 0.5 + back * L * 0.15, b + out * L * 0.8 + back * L * 0.6]
            path = self.horn.tube(sp, lambda t, L=L: 0.0075 * k * (1 - t) ** 0.9 + 0.0003, up=u, seg=12, n=16)
            self.horn_paths.append(path)

    def objects(self, name):
        import bpy
        fl = self.flesh.to_object(name + '_flesh')
        Z.fuse(fl, voxel=0.0016 * self.p.get('scale', 1.0), smooth=0.55, iters=6)
        self.detail(fl)
        Z.smooth_shade(fl)
        fl.data.materials.append(hide_mat())
        hn = self.horn.to_object(name + '_horn')
        self.horn_attrs(hn)
        Z.smooth_shade(hn)
        hn.data.materials.append(horn_mat())
        return fl, hn

    def detail(self, ob):
        co, nr = Z.arrays(ob)
        k = self.p.get('scale', 1.0)
        el, w = self.fa_axis
        a = np.array(tuple(el)); b = np.array(tuple(w))
        ab = b - a; Lf = np.linalg.norm(ab); axn = ab / Lf
        t = ((co - a) @ axn) / Lf                       # 0 elbow .. 1 wrist
        rel = co - (a + np.outer(t * Lf, axn))
        f = self.p['fwd'].normalized()
        u = np.array(tuple((self.p['up'] - f * self.p['up'].dot(f)).normalized()))
        s = np.cross(axn, u); s /= np.linalg.norm(s)
        ang = np.arctan2(rel @ s * self.p['hand'], rel @ u)          # 0 = top of the forearm
        onfa = np.clip((0.97 - t) * 12, 0, 1) * np.clip(t * 8 + 0.4, 0, 1)
        sd = self.seed
        q = co / k
        # TROO-like ribbing round the forearm, wobbly
        wob = Z.fbm(q * 18, 2, sd) - 0.5
        rib = np.sin((t * Lf / k / 0.0115 + wob * 2.2) * 2 * math.pi)
        rib = np.sign(rib) * np.abs(rib) ** 0.6
        ramp = np.clip(Z.fbm(q * 9, 2, sd + 77) * 1.8 - 0.35, 0.15, 1)       # ribs fade in and out
        disp = 0.0011 * k * rib * onfa * ramp
        # skin folds / lumps everywhere, veins as raised ridges on the forearm
        disp += 0.0016 * k * (Z.fbm(q * 55, 4, sd + 3) - 0.5)
        vein = Z.ridged(q * np.array([9, 9, 9]) + np.outer(t, [0, 0, 3]), 2, sd + 9)
        disp += 0.0012 * k * np.clip((vein - 0.82) * 6, 0, 1) * onfa
        # wrinkle bands across the knuckles
        wr = np.zeros(len(co))
        for (c, r) in self.joints:
            d = np.linalg.norm(co - np.array(tuple(c)), axis=1)
            wr += np.clip(1 - d / (r * 2.2), 0, 1)
        ph = Z.fbm(q * 120, 2, sd + 5)
        disp -= 0.0007 * k * np.clip(wr, 0, 1) * (np.sin(ph * 40) * 0.5 + 0.5)
        co = co + nr * disp[:, None]
        Z.set_co(ob, co)
        # colour: hide with mottling, darker in rib grooves, gold chevrons on the top of the forearm
        mott = Z.fbm(q * 30, 3, sd + 11)
        col = HIDE[None] * (0.7 + 0.6 * mott[:, None])
        col = col * (1 - 0.35 * np.clip(-rib, 0, 1)[:, None] * onfa[:, None])
        col = np.where((disp < -0.0003 * k)[:, None], col * 0.7, col)
        chev = (t * Lf / k / 0.05 - np.abs(ang) * 0.55 + (Z.fbm(q * 40, 2, sd + 21) - 0.5) * 0.35) % 1.0
        stripe = np.clip(1 - np.abs(chev - 0.5) / 0.11, 0, 1) ** 0.6
        region = np.clip((0.95 - np.abs(ang)) * 3, 0, 1) * np.clip((t - 0.12) * 6, 0, 1) * np.clip((0.9 - t) * 8, 0, 1)
        gold = np.clip(stripe * region * 1.6 - 0.25, 0, 1) * (0.75 + 0.5 * Z.fbm(q * 90, 2, sd + 4))
        gold = np.clip(gold, 0, 1)
        col = col * (1 - gold[:, None]) + GOLD[None] * gold[:, None] * (0.8 + 0.4 * mott[:, None])
        Z.set_attr(ob, 'col', col)
        Z.set_attr(ob, 'rough', 0.52 - 0.18 * gold + 0.12 * (mott - 0.5))

    def horn_attrs(self, ob):
        co, nr = Z.arrays(ob)
        tt = np.zeros(len(co)); best = np.full(len(co), 1e9)
        for path in self.horn_paths:
            t, d, _ = Z.nearest_on_polyline(co, path)
            m = d < best; best[m] = d[m]; tt[m] = t[m]
        q = co / self.p.get('scale', 1.0)
        streak = Z.fbm(q * np.array([200, 200, 200]), 3, self.seed + 40)
        root = np.clip(1 - tt * 3.5, 0, 1)
        tip = np.clip((tt - 0.7) * 3.3, 0, 1)
        col = BONE[None] * (0.75 + 0.5 * streak[:, None])
        col = col * (1 - root[:, None]) + HIDE_DARK[None] * 1.6 * root[:, None]
        col = col * (1 - 0.55 * tip[:, None])
        Z.set_attr(ob, 'col', col)
        Z.set_attr(ob, 'rough', 0.28 + 0.15 * streak)


_mats = {}


def hide_mat():
    import bpy
    if 'hide' not in _mats or _mats['hide'].name not in bpy.data.materials:
        _mats['hide'] = Z.skin_material('hide', sss=0.12, sss_radius=(0.9, 0.3, 0.15), sss_scale=0.004, pore_scale=1400,
                                        pore_str=0.25, scale_scale=420, scale_str=0.2, wr_scale=90, wr_str=0.4,
                                        bump_dist=0.0009, spec=0.35)
    return _mats['hide']


def horn_mat():
    import bpy
    if 'horn' not in _mats or _mats['horn'].name not in bpy.data.materials:
        _mats['horn'] = Z.skin_material('horn', sss=0.08, sss_radius=(0.8, 0.5, 0.3), sss_scale=0.002, pore_scale=2500,
                                        pore_str=0.1, scale_scale=60, scale_str=0.05, wr_scale=300, wr_str=0.25,
                                        bump_dist=0.0004, spec=0.7)
    return _mats['horn']


def reset_mats():
    _mats.clear()


# ---------------------------------------------------------------- fireball (BAL1): white core, yellow, ragged flame skin
def fireball(c, R, seed, power=1.0):
    import bpy
    B = Z.Builder()
    B.ellipsoid(c, (V(1, 0, 0), V(0, 1, 0), V(0, 0, 1)), (R, R, R), 40, 24)
    core = B.to_object('ballcore')
    co, nr = Z.arrays(core)
    q = (co - np.array(tuple(c))) / R
    disp = R * 0.18 * (Z.fbm(q * 2.5, 4, seed) - 0.5)
    Z.set_co(core, co + nr * disp[:, None])
    Z.smooth_shade(core)
    core.data.materials.append(ball_core_mat(power))
    # flame shell: a volume cube round the ball, density from noise falling off with radius
    bpy.ops.mesh.primitive_cube_add(size=2, location=c)
    sh = bpy.context.active_object
    sh.scale = (R * 1.9, R * 1.9, R * 1.9)
    m, nt, out = Z._nodes('ballshell')
    L = nt.links
    tc = nt.nodes.new('ShaderNodeTexCoord')
    ln = nt.nodes.new('ShaderNodeVectorMath'); ln.operation = 'LENGTH'
    L.new(tc.outputs['Object'], ln.inputs[0])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 3.2
    nz.inputs['Detail'].default_value = 8; nz.inputs['Roughness'].default_value = 0.65
    nz.inputs['Distortion'].default_value = 0.8
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Location'].default_value = (seed * 1.3, seed * 0.7, seed * 2.1)
    L.new(tc.outputs['Object'], mp.inputs['Vector']); L.new(mp.outputs['Vector'], nz.inputs['Vector'])

    def mth(op, a, b):
        n = nt.nodes.new('ShaderNodeMath'); n.operation = op
        for i, x in enumerate((a, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                L.new(x, n.inputs[i])
        return n.outputs[0]
    # d = clamp((noise*0.9 + 0.62 - len) * 4)  -> ragged boundary around radius ~0.55..1 of the domain
    d = mth('MULTIPLY', mth('SUBTRACT', mth('ADD', mth('MULTIPLY', nz.outputs['Fac'], 0.7), 0.3), ln.outputs['Value']), 10.0)
    cl = nt.nodes.new('ShaderNodeClamp'); L.new(d, cl.inputs['Value'])
    vol = nt.nodes.new('ShaderNodeVolumePrincipled')
    L.new(mth('MULTIPLY', cl.outputs[0], 30.0 / R * 0.05), vol.inputs['Density'])
    vol.inputs['Absorption Color'].default_value = (0, 0, 0, 1)
    vol.inputs['Color'].default_value = (0.4, 0.15, 0.02, 1)
    L.new(mth('MULTIPLY', cl.outputs[0], 2.5 * power), vol.inputs['Blackbody Intensity'])
    L.new(mth('ADD', mth('MULTIPLY', cl.outputs[0], 900), 1500), vol.inputs['Temperature'])
    L.new(vol.outputs[0], out.inputs['Volume'])
    sh.data.materials.append(m)
    # the light it throws on the hands
    Z.light('POINT', c, c + V(0, 0, -1), 60 * power * (R / 0.04) ** 2, (1.0, 0.62, 0.25), R * 0.8, 'balllight')
    return core, sh


def ball_core_mat(power):
    """BAL1-like: white-yellow where it faces the viewer, gold to orange toward the limb"""
    m, nt, out = Z._nodes('ballcore')
    L = nt.links
    lw = nt.nodes.new('ShaderNodeLayerWeight'); lw.inputs['Blend'].default_value = 0.55
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    el = ramp.color_ramp.elements
    el[0].position = 0.0; el[0].color = (1.0, 0.97, 0.8, 1)
    el[1].position = 1.0; el[1].color = (0.9, 0.28, 0.02, 1)
    mid = el.new(0.45); mid.color = (1.0, 0.8, 0.2, 1)
    L.new(lw.outputs['Facing'], ramp.inputs['Fac'])
    e = nt.nodes.new('ShaderNodeEmission'); e.inputs['Strength'].default_value = 3.0 * power
    L.new(ramp.outputs['Color'], e.inputs['Color'])
    L.new(e.outputs[0], out.inputs['Surface'])
    return m
