"""The scoped rifles' first-person fixes (2 Dec 2026, skink52: "player side of scope on both awp and scout have an invisible ring? and CT
weapon floats in hand a little").

1. Eyepiece ring (Gewehr 98 on weapon_awp, Lee-Enfield on weapon_ssg08): tools/weapons/scope2.lens_end built the rear lip's profile running
   backwards along the tube (x decreasing), so the lathe wound every face of that ring inside out (and its normals point in): from behind
   the rifle you looked through it. Here the faces are found by their profile points (the rear glass disc gives the axis and the radius),
   their winding reversed and their normals negated. scope2.lens_end is fixed too, so a rebuild comes out right.
2. Lee-Enfield height: the arms animation closes the right hand round the stock SSG 08's vertical pistol grip (down to z -7.2 in
   weapon_offset space, the ag1_hand_r bone at -4.5); the Lee's straight wrist only reaches -3.2 and its fore-end sits ~2 u over the stock's,
   so both hands closed under the wood. Everything (body, hull, magazine mesh and hull, the weapon_offset attachments) moves DROP u down.

usage: python tools/fix_rifles.py [--src <addon models/weapons/ww1>] [--out out/step19/addon]   (reads the addon, writes the staging copy)
Level: simulated (renders out/step19/renders); first person only in CS2 (docs/TESTING.md X16). AI-generated (Claude) for skink52.
"""
import argparse, os, re, shutil, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PROJ, '..', '..', 'tools', 'weapons'))
import dmx      # noqa: E402

SRC = r'C:\source1\links\content_addons\mg_trenchwarfare\models\weapons\ww1'
DROP = 1.5
# scope2.lens_end, rear end (d = -1): (dx from the lens end, radius - R)
REAR = [(0.5, 0.0), (0.45, 0.14), (-0.12, 0.14), (-0.2, 0.04), (-0.2, -0.02), (0.2, -0.06)]


def faces_of(fs):
    f = np.array(fs.get('faces'), np.int64)
    return f.reshape(-1, 4)[:, :3] if (f.reshape(-1, 4)[:, 3] == -1).all() else None


def fix_ring(d, log):
    vd = [e for e in d.elements if e.type == 'DmeVertexData'][0]
    P = np.array(vd.get('position$0'), float); Pi = np.array(vd.get('position$0Indices'))
    N = np.array(vd.get('normal$0'), float); Ni = np.array(vd.get('normal$0Indices'))
    sets = {e.name: e for e in d.elements if e.type == 'DmeFaceSet'}
    g = faces_of(sets['materials/models/weapons/ww1/scope/glass.vmat'])
    gp = P[Pi[g.ravel()]]
    # the two glass discs: split by x; the rear one is the lower x (the muzzle is +x)
    xs = np.unique(np.round(gp[:, 0], 3)); xr = xs.min()
    disc = gp[np.abs(gp[:, 0] - xr) < 1e-3]
    cy, cz = disc[:, 1].mean(), disc[:, 2].mean()
    R = np.hypot(disc[:, 1] - cy, disc[:, 2] - cz).max() + 0.05
    xe = xr + 0.02                                     # the disc stands 0.02 u inside the lens end
    pts = np.array([(xe + dx, R + dr) for dx, dr in REAR])
    n = 0
    for name, fs in sets.items():
        if 'scope/' not in name or 'glass' in name: continue
        f = np.array(fs.get('faces'), np.int64).reshape(-1, 4)
        q = P[Pi[f[:, :3].ravel()]].reshape(-1, 3, 3)
        r = np.hypot(q[..., 1] - cy, q[..., 2] - cz)
        ok = np.ones(len(f), bool)
        for k in range(3):
            dd = np.min(np.hypot(q[:, k, 0][:, None] - pts[:, 0][None], r[:, k][:, None] - pts[:, 1][None]), axis=1)
            ok &= dd < 0.004
        if not ok.any(): continue
        nidx = np.unique(Ni[f[ok, :3].ravel()])
        N[nidx] *= -1
        f[ok, :3] = f[ok][:, [0, 2, 1]]
        fs.set('faces', fs.attr('faces')[1], [int(v) for v in f.ravel()])
        n += int(ok.sum())
    if n == 0: raise SystemExit('no eyepiece ring found (rebuilt already?): nothing written')
    vd.set('normal$0', vd.attr('normal$0')[1], [tuple(map(float, v)) for v in N])
    log('  eyepiece ring: %d faces turned (axis y %.2f z %.2f, lens end x %.2f, R %.2f)' % (n, cy, cz, xe, R))
    return n


def drop(d, dz):
    for e in d.elements:
        if e.type == 'DmeVertexData':
            P = [tuple(v) for v in e.get('position$0')]
            e.set('position$0', e.attr('position$0')[1], [(x, y, z - dz) for x, y, z in P])


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--src', default=SRC); ap.add_argument('--out', default=os.path.join(PROJ, 'out', 'step19', 'addon'))
    a = ap.parse_args()
    rel = 'models/weapons/ww1'
    for name in ('gewehr98', 'lee_enfield'):
        src = os.path.join(a.src, name); dst = os.path.join(a.out, rel, name); os.makedirs(dst, exist_ok=True)
        print(name)
        body = dmx.DMX.load(os.path.join(src, name + '_body.dmx'))
        fix_ring(body, print)
        if name == 'lee_enfield':
            drop(body, DROP)
            for f in ('_hull.dmx', '_mag_mesh.dmx', '_mag_hull.dmx'):
                d = dmx.DMX.load(os.path.join(src, name + f)); drop(d, DROP); d.save(os.path.join(dst, name + f))
            t = open(os.path.join(src, name + '.vmdl'), encoding='utf-8').read()
            k = [0]
            def mv(m):
                k[0] += 1; return '%s%s, %s, %.6f ]' % (m.group(1), m.group(2), m.group(3), float(m.group(4)) - DROP)
            t2 = re.sub(r'(parent_bone = "weapon_offset"\s*\n\s*relative_origin = \[ )([-\d.e]+), ([-\d.e]+), ([-\d.e]+) \]', mv, t)
            open(os.path.join(dst, name + '.vmdl'), 'w', encoding='utf-8', newline='\n').write(t2)
            print('  %.1f u down: body, hull, magazine mesh and hull, %d attachments' % (DROP, k[0]))
        body.save(os.path.join(dst, name + '_body.dmx'))
    L = ['# 2 Dec 2026: scope eyepiece rings turned the right way out (both rifles), Lee-Enfield lowered into the hands; tools/fix_rifles.py']
    for r, _, fs in os.walk(a.out):
        for x in sorted(fs):
            p = os.path.relpath(os.path.join(r, x), a.out).replace(os.sep, '/'); L.append('%s <- out/step19/addon/%s' % (p, p))
    open(os.path.join(a.out, '..', 'deploy_files.txt'), 'w', newline='\n').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__': main()
