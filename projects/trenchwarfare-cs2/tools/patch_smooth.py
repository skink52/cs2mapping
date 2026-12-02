"""Smooth ground (1 Dec 2026, the user: "smooth how the ground looks (rough squares visible), soften the normals / smaller grid"), as one
guarded patch: chain stage 5s_smooth, after the seam and world patches, so it sees every ground mesh there is.

Found 1 Dec: 18,835 of the 22,784 faces of the 32-u terrain tiles and every face of the parapet sheets carried ONE FLAT NORMAL per face
(vmesh.polymesh_open writes the face normal, and Hammer keeps stored normals), so each grid cell shaded as its own square. Round 2 had only
given smooth normals to the faces it re-patched.

usage: python tools/patch_smooth.py --in V --out V [--targets T] [--report R]
  then python tools/patch_guard.py <in> <out> <targets> --strict
Changes, in tw_gen meshes whose only material is one of the two ground blends (terrain tiles, parapet and dugout-bank sheets, seam caps):
  normals   every face-vertex takes one normal from a blurred picture of the visible ground (terrain, with the parapet sheets and banks laid
            over it and the trench openings filled): the same normal on every face and mesh that meets there, so no cell edge, tile edge or
            sheet edge shades. Trench floors get their own (ground_low). Walls (steep faces) keep theirs. Tangents made square to them.
  uv        the world-planar x / y projection on every ground face (a face steeper than 45 degrees had switched axis: a stretched square)
  paint     blend and tint of the 16-u tiles blurred a little, per material (no stair-steps where mud, wet and grass meet)
  nml       the battle ground's tint darker in no man's land (2 Dec 2026; NML_MUD / NML_GRASS; --no-darken leaves it)
Geometry is not touched. Level: "simulated". AI-generated (Claude) for skink52.
"""
import argparse, json, os, sys, time, zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import patch_terrain as PT      # noqa: E402
import numpy as np              # noqa: E402
from scipy import ndimage       # noqa: E402
V, LY, safepath, dmx = PT.V, PT.LY, PT.safepath, PT.dmx
CELL, X0, Y0, NX, NY = PT.CELL, PT.X0, PT.Y0, PT.NX, PT.NY
SIGMA = 1.35                    # cells (16 u): the normals' blur on the fine ground
NZ_MIN = 0.45                   # steeper faces are walls


# no man's land darker (2 Dec 2026, skink52: "make the dirt darker in no man's land"): the battle blend's tint between the two fire trenches,
# mud (blend x 0) by NML_MUD, grass by NML_GRASS, fading out over NML_FADE u toward the fire trenches and the battle zone's ends
NML_MUD, NML_GRASS, NML_FADE = 0.30, 0.12, 220.0


def nml_weight(x, y):
    ex = np.clip((LY.XF - LY.HW - 30 - np.abs(x)) / NML_FADE, 0, 1)
    ey = np.clip((LY.fy(3350) - np.abs(y)) / NML_FADE, 0, 1)
    return ex * ey


def nml_dark(m, fst, P, vdi, evi, evd, hs):
    """darken every face-vertex of one battle-blend mesh by its place in no man's land; returns how many changed"""
    bp = PT.sdata(m, fst['VertexPaintBlendParams:0']); tc = PT.sdata(m, fst['VertexPaintTintColor:0'])
    BB = np.array(bp[2], float); CC = np.array(tc[2], float)
    e = evd[hs]; v = vdi[evi[hs]]
    w = nml_weight(P[v, 0], P[v, 1])
    if not (w > 0).any(): return 0
    g = np.clip(BB[e, 0], 0, 1)
    f = 1.0 - w * (NML_MUD * (1 - g) + NML_GRASS * g)
    CC[e, :3] = CC[e, :3] * f[:, None]
    tc[2] = CC.tolist()
    return int((w > 0).sum())


def lattice_normals(H, sig):
    Z = ndimage.gaussian_filter(H, sig, mode='nearest')
    gx, gy = np.gradient(Z, CELL)
    n = np.stack([-gx, -gy, np.ones_like(Z)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def sample(G, x, y):
    fx = np.clip((np.asarray(x, float) - X0) / CELL, 0, NX - 1.001); fy_ = np.clip((np.asarray(y, float) - Y0) / CELL, 0, NY - 1.001)
    i = fx.astype(int); j = fy_.astype(int); u = (fx - i)[:, None]; v = (fy_ - j)[:, None]
    return G[i, j] * (1 - u) * (1 - v) + G[i + 1, j] * u * (1 - v) + G[i, j + 1] * (1 - u) * v + G[i + 1, j + 1] * u * v


def fill(H, hole):
    idx = ndimage.distance_transform_edt(hole, return_distances=False, return_indices=True)
    return H[tuple(idx)]


class _Plan:                                                    # what PT.res_map reads of a plan
    def __init__(s, t): s.t, s.r = t, t['res']


def visible_ground(tiles):
    """(Hv, H): the ground one sees on the lattice, and the bare tiles"""
    H, miss = PT.base_lattice(tiles)
    X, Y = PT.lat_xy()
    d, front = LY.trench_dist(X, Y)
    Zp, _ = LY.parapet(X, Y)
    Hv = np.where((d >= 2) & (d < 116), Zp, H)
    hole = d < 2
    for s in (-1, 1):
        for my in LY.MORTAR_Y:
            r = np.hypot(X - s * LY.MORTAR_X, Y - my)
            Hv = np.where((r >= LY.PIT_R) & (r < LY.PIT_OUT - 8), LY.pit_bank(X, Y), Hv)
            hole |= r < LY.PIT_R
    return fill(Hv, hole), H


def main(argv=None):
    ap = argparse.ArgumentParser(description='smooth ground normals')
    ap.add_argument('--in', dest='inp', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--targets'); ap.add_argument('--report'); ap.add_argument('--no-darken', action='store_true')
    a = ap.parse_args(argv)
    darken = not a.no_darken
    outp = os.path.abspath(a.out)
    if not safepath.inside(PT.OUT, outp) or os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.inp)):
        sys.exit('patch_smooth: --out must be under %s and not the input' % PT.OUT)
    tp = a.targets or os.path.splitext(outp)[0] + '.targets.json'; rp = a.report or os.path.splitext(outp)[0] + '.report.json'
    t0 = time.time()
    raw = open(a.inp, 'rb').read()
    m = V.Map(a.inp, data=raw); m.path = a.inp
    V.random.seed('patch_smooth:%08x:%d' % (zlib.crc32(raw) & 0xffffffff, len(raw)))
    T = dict(input=os.path.abspath(a.inp), input_bytes=len(raw), input_crc32='%08x' % (zlib.crc32(raw) & 0xffffffff), modify={}, remove={}, add=[],
             prefix=[], root=False)
    tiles, skipped = PT.find_tiles(m)
    if skipped or len(tiles) != 672: sys.exit('patch_smooth: TARGET MISMATCH, nothing written: %d tiles, skipped %s' % (len(tiles), skipped[:5]))
    Hv, H = visible_ground(tiles)
    X, Y = PT.lat_xy()
    rmap = PT.res_map([_Plan(t) for t in tiles])
    N = lattice_normals(Hv, SIGMA)
    for r_ in (32, 64, 128):
        n_ = lattice_normals(Hv, max(SIGMA, 0.62 * r_ / CELL)); N[rmap == r_] = n_[rmap == r_]
    Nfloor = lattice_normals(LY.ground_low(X, Y), 1.0)
    tile_by = {t['i']: t for t in tiles}

    def arrays(n):
        md = m.g(n, b'meshData')
        vst = PT.streams(m, m.g(md, b'vertexData')); fst = PT.streams(m, m.g(md, b'faceVertexData'))
        P = np.array(PT.sdata(m, vst['position:0'])[2], float)
        vdi = np.array(m.g(md, b'vertexDataIndices')); evi = np.array(m.g(md, b'edgeVertexIndices')); evd = np.array(m.g(md, b'edgeVertexDataIndices'))
        efi = np.array(m.g(md, b'edgeFaceIndices'))
        return md, fst, P, vdi, evi, evd, efi

    # ---- tint and blend, one lattice per material, from the 16-u tiles
    paint = {mat: [np.zeros((NX, NY, 8)), np.zeros((NX, NY))] for mat in PT.BLENDS}
    for t in tiles:
        if t['res'] != 16: continue
        md, fst, P, vdi, evi, evd, efi = arrays(t['i'])
        h = np.nonzero(efi >= 0)[0]; v = vdi[evi[h]]
        B = np.array(PT.sdata(m, fst['VertexPaintBlendParams:0'])[2], float)[evd[h]]; C = np.array(PT.sdata(m, fst['VertexPaintTintColor:0'])[2], float)[evd[h]]
        ii = np.round((P[v, 0] - X0) / CELL).astype(int); jj = np.round((P[v, 1] - Y0) / CELL).astype(int)
        A, W = paint[t['mat']]
        A[ii, jj] = np.concatenate([B, C], 1); W[ii, jj] = 1.0
    blur = {}
    for mat, (A, W) in paint.items():
        Wb = np.maximum(ndimage.gaussian_filter(W, 0.85), 1e-6)
        blur[mat] = np.stack([ndimage.gaussian_filter(A[..., k] * W, 0.85) / Wb for k in range(8)], -1)
    # ---- apply
    stat = dict(tiles=0, sheets=0, faces=0, walls_kept=0)
    for n in m.children(m.world):
        if m.type(n) != b'CMapMesh': continue
        md = m.g(n, b'meshData')
        if md is None or md < 0: continue
        mats = [x.decode() for x in m.g(md, b'materials') or []]
        if len(mats) != 1 or mats[0] not in PT.BLENDS: continue
        vg = m.g(n, b'customVisGroup') or b''
        if (vg.decode() if isinstance(vg, bytes) else vg) != 'tw_gen': continue
        if list(m.g(n, b'origin')) != [0.0, 0.0, 0.0]: continue
        md, fst, P, vdi, evi, evd, efi = arrays(n)
        loops, _ = PT.face_loops(m, md)
        nrm = PT.sdata(m, fst['normal:0']); tan = PT.sdata(m, fst['tangent:0']); tex = PT.sdata(m, fst['texcoord:0'])
        NN = np.array(nrm[2], float); TT = np.array(tan[2], float); UV = np.array(tex[2], float)
        lens = np.array([len(h) for h in loops])
        hs = np.array([h for L in loops for h in L]); fi = np.repeat(np.arange(len(loops)), lens)
        vs = vdi[evi[hs]]
        fn = np.zeros((len(loops), 3)); st = np.concatenate([[0], np.cumsum(lens)])
        for k_ in np.unique(lens):
            sel = np.nonzero(lens == k_)[0]
            q = np.stack([P[vs[st[sel] + c]] for c in range(k_)], 1)
            q = q - q.mean(1, keepdims=True)                     # about the face's middle: far from the origin the cross products lose digits
            f = np.cross(q, np.roll(q, -1, 1)).sum(1)
            fn[sel] = f / np.maximum(np.linalg.norm(f, axis=1, keepdims=True), 1e-9)
        ok = fn[fi, 2] > NZ_MIN
        stat['walls_kept'] += int((fn[:, 2] <= NZ_MIN).sum()); stat['faces'] += int((fn[:, 2] > NZ_MIN).sum())
        hs2, vs2 = hs[ok], vs[ok]
        if not len(hs2): continue
        x, y = P[vs2, 0], P[vs2, 1]
        g = sample(N, x, y)
        t = tile_by.get(n)
        if t is not None:
            dd, _ = LY.trench_dist(x, y)
            fl = dd < 48
            for s in (-1, 1):
                for my in LY.MORTAR_Y: fl |= np.hypot(x - s * LY.MORTAR_X, y - my) < LY.PIT_R + 20
        else:
            fl = P[vs2, 2] < sample(Hv[..., None], x, y)[:, 0] - 30      # a floor-level piece (a sap mouth's)
        if fl.any(): g[fl] = sample(Nfloor, x[fl], y[fl])
        g /= np.linalg.norm(g, axis=1, keepdims=True)
        e = evd[hs2]
        NN[e] = g
        tx = np.zeros_like(g); tx[:, 0] = 1.0
        tx -= g * g[:, :1]; tx /= np.linalg.norm(tx, axis=1, keepdims=True)
        TT[e, :3] = tx; TT[e, 3] = -1.0
        UV[e, 0] = x / 256.0; UV[e, 1] = -y / 256.0
        nrm[2] = NN.tolist(); tan[2] = TT.tolist(); tex[2] = UV.tolist()
        if t is not None and t['res'] == 16:
            ii = np.round((x - X0) / CELL).astype(int); jj = np.round((y - Y0) / CELL).astype(int)
            bp = PT.sdata(m, fst['VertexPaintBlendParams:0']); tc = PT.sdata(m, fst['VertexPaintTintColor:0'])
            BB = np.array(bp[2], float); CC = np.array(tc[2], float)
            q = blur[t['mat']][ii, jj]
            BB[e] = q[:, :4]; CC[e] = q[:, 4:]
            bp[2] = BB.tolist(); tc[2] = CC.tolist()
        if mats[0] == PT.BLEND_BATTLE and 'VertexPaintTintColor:0' in fst and darken:
            stat['nml_darkened'] = stat.get('nml_darkened', 0) + nml_dark(m, fst, P, vdi, evi, evd, hs)
        stat['tiles' if t is not None else 'sheets'] += 1
        T['modify'][str(m.g(n, b'nodeID'))] = dict(i=n, fields=['mesh'], why='smooth ground normals, planar uv, softened paint (no geometry)')
    nbytes = m.save(outp)
    T['output'] = outp
    json.dump(T, open(tp, 'w'), indent=1); json.dump(dict(tool='tools/patch_smooth.py', **stat), open(rp, 'w'), indent=1)
    print('patched map: %s (%d bytes); %d tiles and %d sheets, %d ground faces, %d wall faces left; %d face-vertices darkened in no man\'s land; %.1f s'
          % (outp, nbytes, stat['tiles'], stat['sheets'], stat['faces'], stat['walls_kept'], stat.get('nml_darkened', 0), time.time() - t0))


if __name__ == '__main__':
    main()
