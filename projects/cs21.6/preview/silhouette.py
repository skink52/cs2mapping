"""Silhouette check of a converted 1.6 player model against the 1.6 original (and optionally a stock CS2 agent).

usage: python -I preview/silhouette.py <Half-Life/cstrike> <class> <converted _body.dmx> <out.png> [stock agent _thirdperson_body.dmx]

Both bodies stand on z = 0, centred on the hip line (between the thigh joints); the 1.6 model is scaled uniformly to the converted model's height.
Front (y-z) and side (x-z) views; arms (upper arm and down) are left out, since the 1.6 reference pose is a T-pose and CS2's
bind pose an A-pose. Red = 1.6 only, cyan = converted only, white = both; the stock agent (if given) is a green outline.
Prints the overlap (IoU) per view, whole and from the hips up (the legs' stance differs by pose: 1.6 apart, CS2 together), and, per 2-unit row from the chest up, the width (front) and depth (side) of each.
"""
import os, sys
import numpy as np
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'tools')); sys.path.insert(0, os.path.join(HERE, '..', 'tools', 'goldsrc'))
import dmx9
from mdl import MDL, quat_mat

G = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float)     # 1.6 faces -Y; CS2 faces +X
ARM16 = ('UpperArm', 'Forearm', 'Hand', 'Finger', 'bicep', 'Elbow', 'orearm', 'wrist', 'knuckle', 'houlder outside')
ARMCS = ('arm_upper', 'arm_lower', 'hand_', 'finger_', 'weapon_hand')


def from_mdl(cs, cls):
    m = MDL(os.path.join(cs, 'models', 'player', cls, cls + '.mdl'))
    body = m.bodyparts[0]['models'][0]
    V, _ = m.world(body)
    names = [b['name'] for b in m.bones]
    arm = np.array([any(k in names[int(b)] for k in ARM16) for b in body['vbone']])
    tris = [[vi for (vi, ni, s, t) in tri] for mesh in body['meshes'] for tri in mesh['tris']]
    pel = G @ (m.T[names.index('Bip01 L Thigh')] + m.T[names.index('Bip01 R Thigh')]) / 2      # the hip line (pelvis joints sit differently)
    return V @ G.T, np.array(tris), arm, pel


def from_dmx(path):
    dm = dmx9.DMX.load(path)
    joints = [j.name for j in dm.root['skeleton']['jointList']]
    P, T, A = [], [], []
    for vd_mesh in [e for e in dm.elements if e.type == 'DmeMesh']:
        vd = vd_mesh['currentState'] or vd_mesh['bindState']
        pos = np.array(vd['position$0']); pidx = np.array(vd['position$0Indices'])
        jc = vd['jointCount']; bi = np.array(vd['blendindices$0']).reshape(-1, jc); bw = np.array(vd['blendweights$0']).reshape(-1, jc)
        main = bi[np.arange(len(bi)), bw.argmax(1)]
        arm_j = np.array([any(k in joints[j] for k in ARMCS) for j in main])
        bidx = np.array(vd['blendweights$0Indices']) if 'blendweights$0Indices' in vd else None   # per face corner, else per position
        arm_pos = np.zeros(len(pos), bool)
        if bidx is not None: arm_pos[pidx] = arm_j[bidx]
        else: arm_pos[:len(arm_j)] = arm_j
        off = sum(len(x) for x in P)
        for fs in vd_mesh['faceSets']:
            poly = []
            for c in fs['faces']:
                if c < 0:
                    for k in range(1, len(poly) - 1): T.append([poly[0] + off, poly[k] + off, poly[k + 1] + off])
                    poly = []
                else: poly.append(int(pidx[c]))
        P.append(pos); A.append(arm_pos)
    P = np.concatenate(P); A = np.concatenate(A)
    hips = {}
    def walk(j, R, t):
        tr = j['transform']; R2 = R @ quat_mat(tr['orientation']); t2 = R @ np.array(tr['position']) + t
        if j.name in ('leg_upper_L', 'leg_upper_R'): hips[j.name] = t2
        for c in j['children'] or []:
            if c.type == 'DmeJoint': walk(c, R2, t2)
    for c in dm.root['skeleton']['children']:
        if c.type == 'DmeJoint': walk(c, np.eye(3), np.zeros(3))
    return P, np.array(T), A, (hips['leg_upper_L'] + hips['leg_upper_R']) / 2 if len(hips) == 2 else P[~A].mean(0)


def raster(P, T, keep, axes, lo, scale, size):
    img = Image.new('L', size, 0); d = ImageDraw.Draw(img)
    for t in T:
        if not keep[t].all(): continue
        pts = [((P[i, axes[0]] - lo[0]) * scale, size[1] - (P[i, 2] - lo[1]) * scale) for i in t]
        d.polygon(pts, fill=255)
    return np.array(img) > 0


def main():
    cs, cls, dmx_path, out = sys.argv[1:5]
    stock = sys.argv[5] if len(sys.argv) > 5 else None
    V16, T16, A16, p16 = from_mdl(cs, cls)
    VC, TC, AC, pc = from_dmx(dmx_path)
    VC = VC - [pc[0], pc[1], VC[:, 2].min()]
    h = VC[:, 2].max()
    V16 = (V16 - [p16[0], p16[1], V16[:, 2].min()]) * (h / (V16[:, 2].max() - V16[:, 2].min()))
    S = None
    if stock:
        VS, TS, AS, ps = from_dmx(stock); VS = VS - [ps[0], ps[1], VS[:, 2].min()]; S = (VS, TS, AS)
    scale, W, H = 8, 60, 84
    panels = []
    for name, ax in (('front', 1), ('side', 0)):
        size = (W * scale, H * scale); lo = (-W / 2, -2)
        a = raster(V16, T16, ~A16, (ax,), lo, scale, size)
        b = raster(VC, TC, ~AC, (ax,), lo, scale, size)
        rgb = np.zeros(a.shape + (3,), np.uint8)
        rgb[a & ~b] = (220, 60, 60); rgb[b & ~a] = (60, 200, 220); rgb[a & b] = (235, 235, 235)
        im = Image.fromarray(rgb)
        if S:
            s = raster(S[0], S[1], ~S[2], (ax,), lo, scale, size)
            edge = s ^ np.roll(s, 1, 0) | s ^ np.roll(s, 1, 1)
            arr = np.array(im); arr[edge] = (60, 230, 90); im = Image.fromarray(arr)
        d = ImageDraw.Draw(im)
        for z in range(0, H, 8): d.line([(0, size[1] - (z + 2) * scale), (12, size[1] - (z + 2) * scale)], fill=(120, 120, 120))
        d.text((8, 8), '%s %s   IoU %.3f' % (cls, name, (a & b).sum() / max(1, (a | b).sum())), fill=(255, 255, 255))
        panels.append(im)
        top = size[1] - int((0.55 * h + 2) * scale)          # rows from the hips up: the legs' stance differs by pose (1.6 apart, CS2 together)
        ua, ub = a[:top], b[:top]
        print('%s %s IoU %.3f  hips up %.3f' % (cls, name, (a & b).sum() / max(1, (a | b).sum()), (ua & ub).sum() / max(1, (ua | ub).sum())))
        rows = []
        for z in range(44, int(h) + 1, 2):
            r = size[1] - int((z + 2) * scale)
            ca, cb = np.where(a[r])[0], np.where(b[r])[0]
            wa = (ca.max() - ca.min()) / scale if len(ca) else 0; wb = (cb.max() - cb.min()) / scale if len(cb) else 0
            rows.append('z%2d %5.1f/%5.1f' % (z, wa, wb))
        print('  %s 1.6/converted: ' % ('width' if ax == 1 else 'depth') + '  '.join(rows))
    img = Image.new('RGB', (sum(p.width for p in panels), panels[0].height))
    x = 0
    for p in panels: img.paste(p, (x, 0)); x += p.width
    img.save(out)


if __name__ == "__main__": main()
