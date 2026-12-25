"""mg_monsoon: the converted M35 truck gets its wheels (playtest 10: "truck in dirt ... it's too stuck - looks unnatural, too deep in dirt").

usage: python mv_m35_wheels.py [<addon content out>]        (default: $MV_OUT or ../out/addon); run again at any time, it starts from its own copy
  reads   models/mv/ext/m35/m35.smd, m35_lod2d.smd, m35.vmdl     (the first run keeps them in <addon>/../cache/m35_nowheels)
  writes  the same three files: the one loose tyre that lay flat under the left step (the addon's wheels are separate physics objects, so the converted body
          stood on its two differentials) becomes ten wheels, two in front and four pairs behind; six wheel hulls; the loose tyre's own hulls go
The origin stays on the differentials' underside: placed on the ground as before the wheels stand 13 u in it, up to the hubs' lower edge, and the body is free.
WHEELS (the contact points under the tyres) is what mv_places.bogged() sets down on the ground. AI-generated (Claude) for skink52.
"""
import os, re, shutil, sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REL = 'models/mv/ext/m35'
AX_F, AX_R = 101.4, (-32.5, -84.4)          # the axles along x (the differentials in the mesh)
R, W_T = 20.9, 13.5                         # the tyre: radius, width
Z_AX = 7.7                                  # the axles' height over the origin
Y_F, Y_R = 42.0, (30.0, 44.5)               # the tyres' middles across: front, rear pairs
WHEELS = [(x, s * y, Z_AX - R) for x, y in ((AX_F, Y_F), (AX_R[0], 37.0), (AX_R[1], 37.0)) for s in (-1.0, 1.0)]
TYRE = 'veh_m35_tires_front_c.vmat'


def read(p):
    q = open(p).read().split('\n'); i = q.index('triangles'); head = q[:i + 1]; m, t = [], []; i += 1
    while q[i].strip() != 'end': m.append(q[i].strip()); t.append([[float(v) for v in q[i + k].split()] for k in (1, 2, 3)]); i += 4
    return head, m, np.array(t)


def to_h(p): return np.stack([-p[..., 1], p[..., 0], p[..., 2]], -1)          # SMD -> Hammer model space and back
def to_s(p): return np.stack([p[..., 1], -p[..., 0], p[..., 2]], -1)


def wheels(t, outer_only=False):
    """the loose tyre's triangles (n, 3, 9) -> every wheel's"""
    P, N = to_h(t[..., 1:4]), to_h(t[..., 4:7]); c = (P.reshape(-1, 3).min(0) + P.reshape(-1, 3).max(0)) / 2; P = P - c; out = []
    spots = [(AX_F, Y_F, 1, 0.0)] + [(AX_F, Y_F, -1, 40.0)]
    for i, x in enumerate(AX_R):
        for s in (-1, 1): spots += [(x, Y_R[1], s, 25.0 * i + 70.0 * (s > 0))] + ([] if outer_only else [(x, Y_R[0], s, 130.0 + 33.0 * i)])
    for x, y, s, turn in spots:
        a = np.radians(turn); ct, st = np.cos(a), np.sin(a); M0 = np.array([[ct, -st, 0], [st, ct, 0], [0, 0, 1.0]])
        # the tyre lies on its outer face or not: FACE_UP = the hub's dished side is up in the source. It is stood up with that side outwards (inwards for the inner tyre of a pair)
        out_ = s * (1 if y != Y_R[0] else -1) * FACE_UP
        M1 = np.array([[1.0, 0, 0], [0, 0, out_], [0, -out_, 0]]); M = M1 @ M0; q = t.copy()
        q[..., 1:4] = to_s(P @ M.T + np.array([x, s * y, Z_AX])); q[..., 4:7] = to_s(N @ M.T); out.append(q)
    return np.concatenate(out)


FACE_UP = 1


def write(p, head, m, t):
    L = list(head)
    for a, tr in zip(m, t):
        L.append(a)
        for r in tr: L.append('%d %.4f %.4f %.4f %.4f %.4f %.4f %.4f %.4f' % (int(r[0]), *r[1:9]))
    open(p, 'w', newline='\n').write('\n'.join(L + ['end']) + '\n')


def hull_smd(path, x, y0, y1, head):
    """a ten-sided wheel (or pair) as one convex piece"""
    n = 10; a = np.arange(n) * 2 * np.pi / n + np.pi / n; ring = lambda y: np.stack([x + R * np.cos(a), np.full(n, y), Z_AX + R * np.sin(a)], 1); A, B = ring(y0), ring(y1); T = []
    for k in range(n): j = (k + 1) % n; T += [(A[k], A[j], B[j]), (A[k], B[j], B[k])]
    for k in range(1, n - 1): T += [(A[0], A[k + 1], A[k]), (B[0], B[k], B[k + 1])]
    c = np.array([x, (y0 + y1) / 2, Z_AX]); rows = []
    for t in T:
        t = np.array(t); nn = np.cross(t[1] - t[0], t[2] - t[0])
        if nn @ (t.mean(0) - c) < 0: t = t[::-1]; nn = -nn
        nn = nn / np.linalg.norm(nn); rows.append([[0.0, *to_s(p), *to_s(nn), 0.0, 0.0] for p in t])
    write(path, head, ['toolsnodraw'] * len(rows), np.array(rows))


def main(argv):
    out = os.path.abspath(argv[0] if argv else os.environ.get('MV_OUT', os.path.join(HERE, '..', 'out', 'addon'))); d = os.path.join(out, *REL.split('/'))
    keep = os.path.join(out, '..', 'cache', 'm35_nowheels'); src = lambda n: os.path.join(keep, n); os.makedirs(keep, exist_ok=True)
    if 'm35_wheel0' not in open(os.path.join(d, 'm35.vmdl')).read():                      # as converted: (new) originals
        for n in ('m35.smd', 'm35_lod2d.smd', 'm35.vmdl'): shutil.copyfile(os.path.join(d, n), src(n))
    elif not os.path.exists(src('m35.vmdl')): print('m35: has its wheels already'); return 0
    loose = None
    for n in ('m35.smd', 'm35_lod2d.smd'):
        head, m, t = read(src(n)); k = np.array([TYRE in q for q in m]); assert 300 < k.sum() < 500, 'm35: %d tyre triangles, one loose tyre expected' % k.sum()
        w = wheels(t[k], outer_only=n != 'm35.smd'); P = to_h(t[k][..., 1:4]).reshape(-1, 3); loose = loose or (P.min(0), P.max(0))
        write(os.path.join(d, n), head, [q for q, u in zip(m, k) if not u] + [TYRE] * len(w), np.concatenate([t[~k], w])); print('%s: %d -> %d triangles' % (n, len(t), (~k).sum() + len(w)))
    # hulls: the loose tyre's out, the wheels' in
    v = open(src('m35.vmdl')).read(); blk = re.findall(r'\t\t\t\t\t\{\n\t\t\t\t\t\t_class = "PhysicsHullFile"\n.*?\n\t\t\t\t\t\},\n', v, flags=re.S); assert blk, 'm35.vmdl: no hulls'
    gone = 0; hh = None
    for b in blk:
        f = os.path.join(out, *re.search(r'filename = "([^"]+)"', b).group(1).split('/')); head, _, t = read(f); hh = hh or head; P = to_h(t[..., 1:4]).reshape(-1, 3)
        if (P.min(0) > loose[0] - 1.5).all() and (P.max(0) < loose[1] + 1.5).all(): v = v.replace(b, '', 1); gone += 1
    one = blk[0]; nm = re.search(r'name = "([^"]+)"', one).group(1); new = ''
    for i, (x, y0, y1) in enumerate([(AX_F, s * (Y_F - W_T / 2), s * (Y_F + W_T / 2)) for s in (-1, 1)] + [(x, s * (Y_R[0] - W_T / 2), s * (Y_R[1] + W_T / 2)) for x in AX_R for s in (-1, 1)]):
        w = 'm35_wheel%d' % i; hull_smd(os.path.join(d, w + '.smd'), x, y0, y1, hh); new += one.replace('"%s"' % nm, '"%s"' % w).replace('%s.smd' % nm, '%s.smd' % w)
    v = v.replace(re.search(r'\t\t\t\t\t\{\n\t\t\t\t\t\t_class = "PhysicsHullFile"\n', v).group(0), new + '\t\t\t\t\t{\n\t\t\t\t\t\t_class = "PhysicsHullFile"\n', 1)
    open(os.path.join(d, 'm35.vmdl'), 'w', newline='\n').write(v); print('m35.vmdl: %d hulls of the loose tyre out, 6 wheel hulls in' % gone); return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
