"""Reads the finished torch addon back and compares it with the stock Zeus: skeleton, skin, attachments, files, hull, materials, weapons.vdata key by key, particles. exit 1 on a failure.
usage: python check_torch.py [addon folder]. Checked offline: whether resourcecompiler takes the files is not known. AI-generated (Claude) for skink52."""
import os, re, sys
sys.dont_write_bytecode = True
import numpy as np
from PIL import Image
from scipy.spatial import ConvexHull
import build_torch as B
from build_torch import H, TT, ME, REL
import dmx
A = sys.argv[1] if len(sys.argv) > 1 else B.OUT; bad = 0


def ok(v, t):
    global bad; bad += not v; print('ok  ' if v else 'FAIL', t)


fl = lambda a: np.array([float(x) for x in a]); g = lambda D, t: [e for e in D.elements if e.type == t]; full = lambda p: os.path.exists(A + '/' + p)
src = H.STOCK + '/weapons/models/taser/weapon_pist_taser'; txt = open('%s/%s/%s.vmdl' % (A, REL, ME), encoding='utf8').read(); head, v = H.kv_load(txt); _, s = H.kv_load(open(src + '.vmdl', encoding='utf8').read())
ok(H.kv_load(H.kv_dump(head, v))[1] == v, 'vmdl reads back the same'); ok('weapons/models/' not in txt and not re.search('StickerMarkup|KeychainMarkup|magazine_model', txt), 'nothing of the stock model is named, no sticker or charm markup')
bs, bv = [H.flat(H.child(H.child(x, 'Skeleton'), 'Bone')) for x in (s, v)]; ok([b for b, _ in bs] == [b for b, _ in bv] and np.allclose([p for _, p in bs], [p for _, p in bv]), 'skeleton as stock: %s' % [b for b, _ in bv]); wo = dict(bv)['weapon_offset']
ok([k['filename'] for k, _ in H.nodes(v, 'NmSkeletonReference')] == ['animation/skeletons/weapons/taser.vnmskel'], 'clips of the Zeus: animation/skeletons/weapons/taser.vnmskel'); ok([k['name'] for k, _ in H.nodes(v, 'AnimFile')] == list(B.ANIMS), 'three animations')
ok([k['name'] for k, _ in H.nodes(v, 'RenderMeshFile')] == ['body_hd', 'torch_flame'], 'meshes body_hd and torch_flame')
at = {k['name']: (k['parent_bone'], fl(k['relative_origin']), fl(k['relative_angles'])) for k, _ in H.nodes(v, 'Attachment')}; sa = [k['name'] for k, _ in H.nodes(s, 'Attachment')]; ok(list(at) == sa, 'all attachments kept: %s' % sa)
b, o, a = at['muzzle_flash']; p = np.radians(a[0]); ok(b == 'weapon_offset' and np.allclose(o, TT.TIP) and np.allclose([np.cos(p), 0, -np.sin(p)], TT.DIR), 'muzzle_flash at the mouth %s, x along the flame %s' % (o, a))
F = [k.get('filename') or k.get('source_filename') for c in ('RenderMeshFile', 'AnimFile', 'PhysicsHullFile') for k, _ in H.nodes(v, c)]; ok(all(map(full, F)), '%d files named, all there' % len(F))
ref = dmx.DMX.load(src + '_body_hd.dmx'); J = lambda D: {e.name: np.round(e.get('transform').get('position'), 3) for e in g(D, 'DmeJoint')}; jr = J(ref); tri = 0
for n, mat in (('body', B.BODY), ('flame', B.FLAME)):
    d = dmx.DMX.load('%s/%s/%s_%s.dmx' % (A, REL, ME, n)); jd = J(d); vd = g(d, 'DmeVertexData')[0]; P, N, T, U = [np.array(vd.get(k + '$0')) for k in ('position', 'normal', 'tangent', 'texcoord')]; jl = [e.name for e in g(d, 'DmeModel')[0].get('jointList')]; f = np.array(g(d, 'DmeFaceSet')[0].get('faces')).reshape(-1, 4)[:, :3]
    ok(set(jr) == set(jd) and all(np.allclose(jr[k], jd[k], atol=2e-3) for k in jr), n + ': joints as the stock mesh file'); ok(set(np.array(vd.get('blendindices$0')).tolist()) == {jl.index('weapon_offset')}, n + ': every vertex on weapon_offset')
    ok(np.isfinite(P).all() and abs(np.linalg.norm(N, axis=1) - 1).max() < 1e-3 and abs((N * T[:, :3]).sum(1)).max() < 2e-2, n + ': normals and tangents'); ok(U.min() >= 0 and U.max() <= 1, n + ': texture coordinates inside the picture'); ok([e.get('mtlName') for e in g(d, 'DmeMaterial')] == [mat] and full(mat), n + ': ' + mat)
    q = P[f]; area = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1); ok((area > 1e-9).all(), '%s: %d triangles, none empty, x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f in the gun frame' % ((n, len(f)) + tuple(np.column_stack([(P - wo).min(0), (P - wo).max(0)]).ravel()))); tri += len(f); BODYP, BODYF = (P, f) if n == 'body' else (BODYP, BODYF)
X = (BODYP - wo)[BODYF].astype(float)


def rays(p, d):
    """how far from p to each surface of the torch along d, nearest first"""
    e1, e2, d = X[:, 1] - X[:, 0], X[:, 2] - X[:, 0], np.array(d, float); h = np.cross(d, e2); det = (e1 * h).sum(1); i = np.where(abs(det) > 1e-12, 1 / np.where(abs(det) > 1e-12, det, 1), 0); s = p - X[:, 0]; q = np.cross(s, e1); u = (s * h).sum(1) * i; w = q @ d * i; t = (e2 * q).sum(1) * i
    return np.sort(t[(i != 0) & (u >= 0) & (w >= 0) & (u + w <= 1) & (t > 1e-6)])


ring = [(np.cos(a), np.sin(a), 0) for a in np.radians(np.arange(5, 365, 30))]; ko = at['keychain'][1]; down = rays(ko, (0, 0, -1)); lo = down[0] if len(down) else 0; side = min((rays(ko - (0, 0, z), r)[:1].tolist() or [0])[0] for z in np.linspace(0, 4.4, 12) for r in ring)
ok(at['keychain'][0] == 'weapon_offset' and lo >= 4.4 and side >= 1.0, "a player's charm hangs inside the bottle: %.2f u free below its point, %.2f u to the nearest side" % (lo, side))
ok(all(at[k][0] == 'weapon_offset' and all(len(rays(at[k][1], r)) for r in ring + [(0, 0, 1), (0, 0, -1)]) for k in ('stattrak', 'nametag')), 'counter and name tag have torch on every side')
ok(tri <= 8000, '%d triangles in all (limit 8,000)' % tri)
h = dmx.DMX.load('%s/%s/%s_hull.dmx' % (A, REL, ME)); Q = np.array(g(h, 'DmeVertexData')[0].get('position$0')); f = np.array(g(h, 'DmeFaceSet')[0].get('faces')).reshape(-1, 4)[:, :3]; c = ConvexHull(Q); q = Q[f]; ok(len(c.vertices) == len(Q) <= 16 and len(f) == 2 * len(Q) - 4 and (np.einsum('ij,ij->i', np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), q.mean(1) - Q.mean(0)) > 0).all(), 'hull convex, closed, faces outward, %d corners' % len(Q))
out = (BODYP @ c.equations[:, :3].T + c.equations[:, 3]).max(); ok(out < 0.6, 'the torch stands at most %.2f u out of its hull' % out)
K = lambda D: (len(g(D, 'DmeJoint')), [e.name for e in g(D, 'DmeMesh')], [e.get('mtlName') for e in g(D, 'DmeMaterial')], len(g(D, 'DmeModel')[0].get('jointList'))); ok(K(h) == K(dmx.DMX.load(src + '_hull.dmx')), 'hull file laid out as stock %s' % (K(h),))
for m in (B.BODY, B.FLAME):
    for t in re.findall(r'"(materials/[^"]+\.png)"', open(A + '/' + m).read()): z = Image.open(A + '/' + t).size if full(t) else (0, 0); ok(all(k and k & (k - 1) == 0 for k in z), '%s %s' % (t.split('/')[-1], z))
im = np.array(Image.open(A + '/' + B.MREL + '/cf_torch_flame.png').convert('RGB')).astype(int); ok(max(im[0].max(), im[-1].max(), im[:, int(im.shape[1] * .75) - 1].max()) <= 6, 'the flame picture is black at its edges')


def table(p):
    """{weapon: {key: text}} of the top blocks, one line a key; nested blocks stay as text"""
    D, w = {}, None
    for l in open(p, encoding='utf8').read().splitlines():
        q = re.match(r'\t(\w+) = $|\t(\w+) =$', l)
        if q: w = D.setdefault(q[1] or q[2], []); continue
        if w is not None: w.append(l)
    return D


a, b = table(H.STOCK + '/scripts/weapons.vdata'), table(A + '/scripts/weapons.vdata'); ok(list(a) == list(b), '%d blocks in weapons.vdata, as stock' % len(b)); d = {k: [(x, y) for x, y in zip(a[k], b[k]) if x != y] for k in a if a[k] != b[k]}; ok(set(d) == {w['cls'] for w in H.GUNS.values()} | {'weapon_taser'}, 'only these differ: %s' % sorted(d))
t = {y.split(' = ')[0].strip(): y.split(' = ')[1] for y in b['weapon_taser'] if re.match(r'\t\t\w+ = ', y)}; ch = {x.split(' = ')[0].strip() for x, _ in d['weapon_taser']}
ok(all(t[k] == x for k, x in B.VDATA.items()) and ch == set(B.VDATA) - {'m_iDefaultClip1'} and len(a['weapon_taser']) == len(b['weapon_taser']), 'weapon_taser: the eight keys as planned (m_iDefaultClip1 = 1 is stock\'s own value), nothing else')
for x, y in d['weapon_taser']: print('       %s -> %s' % (x.strip(), y.split(' = ')[1]))
hand = 'D:/work/warfare3/models/aa_hand/addon/scripts/weapons.vdata'
if os.path.exists(hand): c = table(hand); ok({k for k in c if c[k] != b.get(k)} == {'weapon_taser'}, 'the four launchers stand in it as in their own addon')
ok(H.kv_load(open(A + '/scripts/weapons.vdata', encoding='utf8').read()) is not None, 'weapons.vdata parses')
L = open(A + '/compile_list.txt').read().split(); ok(all(map(full, L)) and L[-1] == 'scripts/weapons.vdata' and L.index(B.BODY) < L.index('%s/%s.vmdl' % (REL, ME)), '%d files in compile_list.txt, all there' % len(L))
try: import torch_fx; ok(torch_fx.check(A, lambda t: print('      ', t)) == 0, 'particles')
except ImportError as e: ok(False, 'particles not checked: %s' % e)
print('FAILED %d' % bad if bad else 'PASSED'); sys.exit(bool(bad))
