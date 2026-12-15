"""Flesh worm (SARG) mouth seen from inside: thick wet flesh lobes of the star mouth rooted round the camera and
reaching in toward the mouth's centre, dark red inner faces with rows of small bone teeth and a midrib groove, pink
outer skin, plus SARG's thin branching pink feelers at the sides."""
import math
import numpy as np
from mathutils import Vector, Matrix
import zvlib as Z
from zvlib import P, V

INNER = np.array([0.13, 0.014, 0.013])
INNER_DEEP = np.array([0.07, 0.006, 0.006])
OUTER = np.array([0.36, 0.12, 0.11])
TOOTH = np.array([0.62, 0.48, 0.40])


class Lobe:
    def __init__(self, root, mid, tip, width, axis_pt, flat=0.42):
        self.root, self.mid, self.tip, self.width, self.axis_pt, self.flat = root, mid, tip, width, axis_pt, flat


class Mouth:
    """lobes: list of Lobe; centre: a world point on the mouth axis (the lobes' inner faces look toward it)"""

    def __init__(self, lobes, seed, teeth=True, ring=None, axis=None):
        self.lobes = lobes
        self.axis = axis.normalized() if axis is not None else Vector((0, 1, 0))
        self.seed = seed
        self.flesh = Z.Builder()
        self.horn = Z.Builder()
        self.paths = []
        self.tooth_paths = []
        for i, lb in enumerate(lobes):
            inward = (lb.axis_pt - lb.mid)
            inward = (inward - (lb.tip - lb.root).normalized() * inward.dot((lb.tip - lb.root).normalized())).normalized()
            # the flat cross-section lies across the lobe: `up` = inward so the flat faces look in/out
            w = lb.width
            prof = lambda t, w=w: w * ((1.0 - t) ** 0.5 * (0.8 + 0.35 * math.sin(math.pi * min(t * 1.3, 1))) * 0.9 + 0.1 * (1 - t))
            path = self.flesh.tube([lb.root, lb.mid, lb.tip], prof, up=inward, flat_fn=lambda t, f=lb.flat: min(1.0, f * (1.5 - 0.2 * t)),
                                   seg=24)
            self.paths.append((path, inward))
            if teeth:
                self._teeth(path, inward, prof, i)
        if ring:            # the lip: a thick wrinkled roll joining the lobe roots, a row of teeth on its inner side
            pts, rr = ring
            self.flesh.tube(pts, [rr] * len(pts), up=self.axis, flat=0.8, seg=20)
            rng = np.random.RandomState(seed + 99)
            for k in range(1, len(pts) - 1):
                for sub in (0.0, 0.5)[:1 + (rng.rand() > 0.45)]:
                    c = pts[k].lerp(pts[k + 1], sub) if k + 1 < len(pts) else pts[k]
                    ax_c = self.axis * c.dot(self.axis)
                    inw = (ax_c - c).normalized()
                    base = c + inw * rr * 0.75 - self.axis * rr * 0.1
                    L = rr * rng.uniform(0.3, 1.0) ** 1.5
                    d = (inw * 0.8 + self.axis * 0.5).normalized()
                    tip = base + d * L
                    tr = L * 0.25
                    pth = self.horn.tube([base - d * tr, base + d * L * 0.5 + self.axis * L * 0.1, tip],
                                         lambda tt, tr=tr: tr * (1 - tt) ** 0.9 + 0.0002, up=inw, seg=10, n=12)
                    self.tooth_paths.append(pth)

    def _teeth(self, path, inward, prof, i):
        rng = np.random.RandomState(self.seed + i * 13)
        n = len(path)
        for edge in (-1, 1):
            for k in range(4):
                t = 0.3 + k * 0.15 + rng.uniform(-0.02, 0.02)
                j = int(t * (n - 1))
                tan = (path[min(j + 1, n - 1)] - path[max(j - 1, 0)]).normalized()
                nrm = (inward - tan * inward.dot(tan)).normalized()
                side = tan.cross(nrm).normalized()
                r = prof(t)
                base = path[j] + side * (edge * r * 0.78) + nrm * r * 0.25
                L = r * rng.uniform(0.45, 0.75)
                d = (nrm * 0.75 + side * edge * 0.25 + tan * 0.45).normalized()
                tip = base + d * L
                mid = base + d * L * 0.5 + tan * L * 0.12
                rr = L * 0.22
                p = self.horn.tube([base - d * rr, mid, tip], lambda tt, rr=rr: rr * (1 - tt) ** 0.9 + 0.0002, up=tan, seg=10, n=12)
                self.tooth_paths.append(p)

    def objects(self, name, voxel=0.0025):
        fl = self.flesh.to_object(name)
        Z.fuse(fl, voxel=voxel, smooth=0.5, iters=6)
        self.detail(fl)
        Z.smooth_shade(fl)
        fl.data.materials.append(flesh_mat())
        out = [fl]
        if self.tooth_paths:
            th = self.horn.to_object(name + '_teeth')
            co, nr = Z.arrays(th)
            tt = np.zeros(len(co)); best = np.full(len(co), 1e9)
            for p in self.tooth_paths:
                t, dd, _ = Z.nearest_on_polyline(co, p)
                m = dd < best; best[m] = dd[m]; tt[m] = t[m]
            col = TOOTH[None] * (0.55 + 0.6 * tt[:, None]) * (0.8 + 0.4 * Z.fbm(co * 300, 2, self.seed)[:, None])
            col = col * (1 - np.clip(0.4 - tt, 0, 1)[:, None]) + INNER[None] * np.clip(0.4 - tt, 0, 1)[:, None]
            Z.set_attr(th, 'col', col)
            Z.set_attr(th, 'rough', 0.3 + 0 * tt)
            Z.smooth_shade(th)
            th.data.materials.append(tooth_mat())
            out.append(th)
        return out

    def detail(self, ob):
        co, nr = Z.arrays(ob)
        sd = self.seed
        n = len(co)
        best = np.full(n, 1e9); tt = np.zeros(n); inner = np.zeros(n); lat = np.zeros(n)
        for path, inward in self.paths:
            t, dd, c = Z.nearest_on_polyline(co, path)
            m = dd < best
            best[m] = dd[m]; tt[m] = t[m]
            iw = np.array(tuple(inward))
            rel = co[m] - c[m]
            # lateral coordinate across the lobe (for the midrib groove)
            tan = np.array(tuple((path[-1] - path[0]).normalized()))
            side = np.cross(tan, iw); side /= np.linalg.norm(side)
            lat[m] = rel @ side
        ax = np.array(tuple(self.axis))
        onax = np.outer(co @ ax, ax)
        inw = onax - co
        inw /= np.maximum(np.linalg.norm(inw, axis=1, keepdims=True), 1e-6)
        inner = (nr * inw).sum(1) * 0.8 - (nr @ ax) * 0.4
        lat = np.where(best < 0.2, lat, 1.0)
        q = co
        # transverse wrinkles (the lobes fold as they flex), long veins, lumps
        wr = np.sin(tt * 70 + (Z.fbm(q * 25, 2, sd) - 0.5) * 6)
        disp = 0.0022 * wr * np.clip(1.2 - tt, 0, 1)
        disp += 0.003 * (Z.fbm(q * 18, 4, sd + 1) - 0.5) + 0.0018 * (Z.ridged(q * 60, 2, sd + 12) - 0.5)
        vein = Z.ridged(q * 14, 2, sd + 2)
        veinm = np.clip((vein - 0.8) * 5, 0, 1)
        disp += 0.0016 * veinm * (inner < 0.2)
        groove = np.exp(-(lat / 0.008) ** 2) * (inner > 0.3)
        disp -= 0.004 * groove * np.clip((0.9 - tt) * 3, 0, 1)
        Z.set_co(ob, co + nr * disp[:, None])
        # colour: dark red wet inside, pink outside, deep red in the groove and folds
        ins = np.clip((inner + 0.1) * 2.2, 0, 1)
        mott = Z.fbm(q * 40, 3, sd + 5)
        col = OUTER[None] * (1 - ins[:, None]) + INNER[None] * ins[:, None]
        col = col * (0.5 + 0.95 * mott[:, None])
        col = col * (1 - 0.5 * groove[:, None]) + INNER_DEEP[None] * 0.5 * groove[:, None]
        col = col * (1 - 0.35 * np.clip(-wr, 0, 1)[:, None] * ins[:, None])
        col = col * (1 - veinm[:, None] * 0.35) + np.array([0.35, 0.05, 0.08])[None] * veinm[:, None] * 0.35 * (1 - ins[:, None])
        root = np.clip((0.12 - tt) * 8, 0, 1)
        col = col * (1 - 0.6 * root[:, None])
        Z.set_attr(ob, 'col', col)
        Z.set_attr(ob, 'rough', 0.45 - 0.25 * ins + 0.1 * (mott - 0.5))


def feeler(B, root, dirs, length, r0, seed, twigs=2):
    """thin branching tendril: a curling main strand and a couple of twigs; returns paths"""
    rng = np.random.RandomState(seed)
    pts = [root]
    d = dirs.normalized()
    side = d.cross(V(0, 1, 0)).normalized()
    cur = root
    curl = rng.uniform(0.6, 1.0) * (1 if rng.rand() > 0.5 else -1)
    for k in range(6):
        d = (Matrix.Rotation(curl * 0.22, 3, V(0, 1, 0)) @ d).normalized()
        cur = cur + d * length / 6
        pts.append(cur)
    paths = [B.tube(pts, lambda t: r0 * (1 - 0.85 * t) + 0.0006, seg=10)]
    for j in range(twigs):
        k = 2 + j * 2
        b = pts[k]
        dd = (Matrix.Rotation(-curl * rng.uniform(0.6, 1.0), 3, V(0, 1, 0)) @ (pts[k + 1] - pts[k]).normalized())
        tw = [b, b + dd * length * 0.12, b + dd * length * 0.22 + V(0, 0, 0.01)]
        paths.append(B.tube(tw, lambda t: r0 * 0.55 * (1 - 0.85 * t) + 0.0005, seg=8))
    return paths


def feelers_object(specs, seed, name='feelers'):
    B = Z.Builder()
    paths = []
    for i, (root, d, L, r0) in enumerate(specs):
        paths += feeler(B, root, d, L, r0, seed + i)
    ob = B.to_object(name)
    co, nr = Z.arrays(ob)
    tt = np.zeros(len(co)); best = np.full(len(co), 1e9)
    for p in paths:
        t, dd, _ = Z.nearest_on_polyline(co, p)
        m = dd < best; best[m] = dd[m]; tt[m] = t[m]
    rings = 0.5 + 0.5 * np.sin(tt * 90)
    Z.set_co(ob, co + nr * (0.0004 * rings)[:, None])
    col = OUTER[None] * (0.75 + 0.35 * Z.fbm(co * 80, 2, seed)[:, None]) * (0.85 + 0.15 * rings[:, None])
    col = col * (1 - np.clip(0.3 - tt, 0, 1)[:, None] * 1.5) + np.array([0.3, 0.03, 0.03])[None] * np.clip(tt - 0.6, 0, 1)[:, None]
    Z.set_attr(ob, 'col', col)
    Z.set_attr(ob, 'rough', 0.3 + 0 * tt)
    Z.smooth_shade(ob)
    ob.data.materials.append(flesh_mat())
    return ob


_m = {}


def reset_mats():
    _m.clear()


def flesh_mat():
    if 'f' not in _m:
        _m['f'] = Z.skin_material('wormflesh', sss=0.3, sss_radius=(1.0, 0.25, 0.2), sss_scale=0.005, coat=0.25,
                                  coat_rough=0.2, pore_scale=700, pore_str=0.25, scale_scale=90, scale_str=0.12,
                                  wr_scale=70, wr_str=0.7, bump_dist=0.0015, spec=0.35)
    return _m['f']


def tooth_mat():
    if 't' not in _m:
        _m['t'] = Z.skin_material('wormtooth', sss=0.2, sss_radius=(1.0, 0.6, 0.4), sss_scale=0.002, coat=0.4,
                                  coat_rough=0.15, pore_scale=1500, pore_str=0.1, scale_scale=100, scale_str=0.02,
                                  wr_scale=300, wr_str=0.2, bump_dist=0.0003, spec=0.6)
    return _m['t']
