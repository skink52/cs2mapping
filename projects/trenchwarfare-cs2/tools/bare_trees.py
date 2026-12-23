"""October trees (23 Dec 2026): the living trees behind the lines stood in full summer green. Ypres in October 1917: poplars bare, beech and maple brown and thin, bushes bare twigs.
usage: python tools/bare_trees.py [--preview out.jpg]        writes out/step28/addon (tools/build_step28.py calls build() and stages it)
Same shapes and SAME FILE NAMES as the stock models, in models/tw/bare/, so look_lib.Owner and user_edits.py still know a tree by its name. Stage 9t_tint (patch_look.py keys) swaps the model
of the generated trees and gives the near poplars the game's own "Winter" skin; patch_extend_sky.py swaps those of the 3D skybox. What skink52 placed is left alone.
The meshes and textures come from the game's files on this PC and stay out of git. Far poplars are cards: the winter tree is drawn from two sides on the GPU, twigs thickened to a texel so they
survive the mips; the card is crossed (the stock one is a single sheet, invisible edge-on). AI-generated (Claude) for skink52."""
import json, math, os, subprocess, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ND
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); REPO = os.path.dirname(os.path.dirname(PROJ)); sys.path.insert(0, HERE)
import look_lib as L, modelio as MO, vtexread as X      # noqa: E402
OUT = os.path.join(PROJ, 'out', 'step28', 'addon'); SRC = os.path.join(PROJ, 'out', 'step28', 'src', 'trees'); PAK = X.VPK_DIR
PO = 'models/foliage/trees/poplar/'; MA = 'models/foliage/trees/maple/maple_01/'; NU = 'models/props/de_nuke/hr_nuke/foliage/'; DO = 'models/foliage/bushes/dogwood/'; MD = 'models/tw/bare/'; MT = 'materials/models/tw/bare/'
CARDS = ['tree_poplar_adult_01', 'tree_poplar_adult_02', 'tree_poplar_mature_01', 'tree_poplar_mature_02']
STOCK = [MA + 'maple_tree_01', MA + 'maple_tree_02', NU + 'tree_small_beech_01', NU + 'tree_small_beech_03', NU + 'tree_small_beech_05', NU + 'bushes_viburnum_01', DO + 'dogwood_adult_01', DO + 'shrub_dogwood_mature_01', DO + 'shrub_dogwood_juvenile_02']
SWAP = {p + '.vmdl': MD + p.split('/')[-1] + '.vmdl' for p in STOCK}; SWAP.update({PO + c + '_vista.vmdl': MD + c + '_vista.vmdl' for c in CARDS})
WINTER = {PO + c + '.vmdl' for c in CARDS}      # these have the skin "Winter" in the game's own file
KEEP = {'maple_tree_leaves_1': .30, 'beech_branch_01': 1.0}      # share of the leaf cards that stay on the tree
TILE = (256, 1024)


def meshes(p):
    n = p.split('/')[-1]; f = os.path.join(SRC, n + '.json')
    if not os.path.isfile(f):
        os.makedirs(SRC, exist_ok=True); r = subprocess.run(['node', os.path.join(REPO, 'create', 's2', 'prop_mesh.mjs'), p + '.vmdl_c', '--vpk', PAK, '--mesh', SRC], capture_output=True, text=True)
        if not os.path.isfile(f): sys.exit('bare_trees: no mesh for %s\n%s' % (p, r.stderr[-400:]))
    return [(m['mat'].split('/')[-1][:-5], np.array(m['P'], float).reshape(-1, 3), np.array(m['I'], int).reshape(-1, 3), np.array(m['UV'], float).reshape(-1, 2)) for m in json.load(open(f))]


def tex(vmat):
    t = [t for t in X.refs(X.vpk_read(vmat + '.vmat_c')) if '_color_' in t.split('/')[-1] and '_trans_' not in t and 'default_' not in t][0]; a = X.decode_vtex(X.vpk_read(t + '_c'))
    return np.asarray((a if isinstance(a, Image.Image) else Image.fromarray(a)).convert('RGBA'), float) / 255


def img(rel, a):
    p = os.path.join(OUT, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); Image.fromarray((np.clip(a, 0, 1) * 255).round().astype('u1')).save(p)


def fill(c, a):
    """colour of the nearest covered texel outside the cut-out, so that no mip draws in a wrong colour"""
    i = ND.distance_transform_edt(a < .5, return_distances=False, return_indices=True); return c[i[0], i[1]]


def dead(t, cut, keep, tone, seed, twig):
    """a leaf texture in October: thin parts (twigs) stay, leaves in a random share of patches; leaves brown by their own light and shade, twigs grey-brown"""
    c, a = t[..., :3], t[..., 3]; lum = c @ [.30, .59, .11]; solid = a > .5; r = max(2, int(cut)); y, x = np.ogrid[-r:r + 1, -r:r + 1]; leaf = ND.binary_opening(solid, x * x + y * y <= r * r); leaf = ND.binary_dilation(leaf, iterations=2) & solid
    R = np.random.RandomState(seed); h, w = a.shape; s = np.stack([R.uniform(0, h, twig), R.uniform(0, w, twig)], 1); on = R.rand(twig) < keep
    m = np.zeros((h, w), int) - 1; q = s.astype(int); m[q[:, 0], q[:, 1]] = np.arange(twig); i = ND.distance_transform_edt(m < 0, return_distances=False, return_indices=True); cell = m[i[0], i[1]]; gone = leaf & ~on[cell]
    k = R.uniform(.72, 1.22, twig)[cell][..., None]; w_ = R.uniform(-.10, .10, twig)[cell]; b = lum[..., None] / max(lum[leaf].mean(), .02) * np.array(tone) * k; b[..., 0] *= 1 + w_; b[..., 2] *= 1 - w_
    o = np.where(leaf[..., None], b, (lum[..., None] * .55 + .10) * np.array([1.06, .97, .86])); al = np.where(gone, 0, a); al = np.maximum(al, ND.grey_dilation(np.where(leaf, 0, al), 3))      # twigs one texel thicker
    return np.clip(fill(np.clip(o, 0, 1), al), 0, 1), al


def vmat(n, color, trans=None, ref='0.400', extra=()):
    MO.write_vmat(OUT, MT + n + '.vmat', dict(ao='materials/default/default_ao.tga', color=color, normal='materials/default/default_normal.tga', rough='[0.900000 0.900000 0.900000 0.000000]'), 'October trees: tools/bare_trees.py', trans, bool(trans), extra)
    if trans:
        p = os.path.join(OUT, *(MT + n + '.vmat').split('/')); t = open(p).read(); assert t.count('g_flAlphaTestReference "0.500"') == 1; open(p, 'w', newline='\n').write(t.replace('g_flAlphaTestReference "0.500"', 'g_flAlphaTestReference "%s"' % ref))


def draw(ms, tx, basis, box, size, ss=4):
    """orthographic picture of a mesh (GPU): colour and coverage. basis: rows right, up, towards the viewer"""
    import moderngl
    g = draw.g = getattr(draw, 'g', None) or moderngl.create_standalone_context(); W, H = size[0] * ss, size[1] * ss
    pr = g.program(vertex_shader='#version 330\nin vec3 p;in vec2 t;in float s;out vec2 u;out float k;void main(){gl_Position=vec4(p,1);u=t;k=s;}', fragment_shader='#version 330\nuniform sampler2D c;in vec2 u;in float k;out vec4 f;void main(){vec4 q=texture(c,u);if(q.a<.4)discard;f=vec4(q.rgb*k,1);}')
    fb = g.framebuffer([g.texture((W, H), 4)], g.depth_renderbuffer((W, H))); fb.use(); fb.clear(); g.enable(moderngl.DEPTH_TEST); B = np.array(basis, float); lo, hi = box
    for n, P, I, U in ms:
        if n not in tx: continue
        q = P @ B.T; nr = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9; sh = .72 + .28 * np.abs(nr @ (B[2] * .6 + np.array([0, 0, .8])))
        xy = (q[:, :2] - lo) / (np.array(hi) - lo) * 2 - 1; z = -q[:, 2] / 2000; v = np.concatenate([np.c_[xy, z][I.ravel()], U[I.ravel()], np.repeat(sh, 3)[:, None]], 1).astype('f4'); a = tx[n]
        t = g.texture((a.shape[1], a.shape[0]), 4, (np.clip(a, 0, 1) * 255).astype('u1').tobytes()); t.build_mipmaps(max_level=2); t.use(0); g.vertex_array(pr, [(g.buffer(v.tobytes()), '3f 2f 1f', 'p', 't', 's')]).render(); t.release()
    a = np.frombuffer(fb.read(components=4), 'u1').reshape(H, W, 4)[::-1].astype(float) / 255; fb.release(); a = a.reshape(size[1], ss, size[0], ss, 4).mean((1, 3)); cv = a[..., 3]; return a[..., :3] / np.maximum(cv, 1e-3)[..., None], cv


def smooth(P, I):
    n = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); _, w = np.unique(P.round(2), axis=0, return_inverse=True); w = w.ravel(); S = np.zeros((w.max() + 1, 3))
    for k in range(3): np.add.at(S, w[I[:, k]], n)
    N = S[w]; return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)


def smd(rel, parts):
    Ls = ['version 1', 'nodes', '0 "root" -1', 'end', 'skeleton', 'time 0', '0 0 0 0 0 0 0', 'end', 'triangles']
    for mat, P, N, I, U in parts:
        rows = ['0 %.3f %.3f %.3f %.4f %.4f %.4f %.5f %.5f' % (p[1], -p[0], p[2], n[1], -n[0], n[2], u[0], 1 - u[1]) for p, n, u in zip(P, N, U)]
        for t in I: Ls += [mat, rows[t[0]], rows[t[1]], rows[t[2]]]
    p = os.path.join(OUT, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8', newline='\n').write('\n'.join(Ls + ['end', '']))


def model(n, parts, remap, hull=None):
    smd(MD + n + '_lod0.smd', parts)
    if hull is not None: MO.write_hull_smd(os.path.join(OUT, *(MD + n + '_phys.smd').split('/')), [hull])
    open(os.path.join(OUT, *(MD + n + '.vmdl').split('/')), 'w', encoding='utf-8', newline='\n').write(MO.vmdl_text(n, MD[:-1], [n + '_lod0'], [(a + '.vmat', b) for a, b in remap], [n + '_phys'] if hull is not None else [], surface='wood'))


def cards():
    tx = {k: tex(PO + v) for k, v in (('tree_poplar_branch', 'tree_poplar_branch_winter'), ('tree_poplar_bark', 'tree_poplar_bark'), ('tree_poplar_adult_trunk_01', 'tree_poplar_adult_trunk_01'), ('tree_poplar_adult_trunk_02', 'tree_poplar_adult_trunk_02'), ('tree_poplar_mature_trunk_01', 'tree_poplar_mature_trunk_01'), ('tree_poplar_mature_trunk_02', 'tree_poplar_mature_trunk_02'))}
    for k in tx:
        if k != 'tree_poplar_branch': tx[k][..., 3] = 1
    W, H = TILE; C = np.zeros((H, W * 8, 3)); A = np.zeros((H, W * 8))
    for i, n in enumerate(CARDS):
        ms = meshes(PO + n); P = np.concatenate([m[1] for m in ms]); h = np.percentile(np.abs(P[:, :2]), 99.9) * 1.03; top = P[:, 2].max() + 2; parts = []
        for j, B in enumerate((((1, 0, 0), (0, 0, 1), (0, -1, 0)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)))):
            c, cv = draw(ms, tx, B, ((-h, 0), (h, top)), TILE); al = np.clip(cv * 1.0, 0, 1); al[:, :3] = al[:, -3:] = 0; al[:3] = 0; k = 2 * i + j; g = c @ [.30, .59, .11]; c = (c * .45 + g[..., None] * np.array([1.05, .97, .87]) * .55) * .82
            C[:, k * W:(k + 1) * W] = fill(c, np.where(cv > .02, 1, 0)); A[:, k * W:(k + 1) * W] = al
            r = np.array(B[0], float); f = np.array(B[2], float); q = np.array([r * -h, r * h, r * h + [0, 0, top], r * -h + [0, 0, top]]); u = np.array([[k / 8, 1], [(k + 1) / 8, 1], [(k + 1) / 8, 0], [k / 8, 0]])
            for s, I in ((1, [[0, 1, 2], [0, 2, 3]]), (-1, [[2, 1, 0], [3, 2, 0]])):
                nn = f * s * .8 + np.array([0, 0, .6]); parts.append(('bare_poplar_card', q, np.repeat([nn / np.linalg.norm(nn)], 4, 0), np.array(I), u))
                if np.dot(np.cross(q[I[0][1]] - q[I[0][0]], q[I[0][2]] - q[I[0][0]]), f * s) < 0: raise AssertionError('card wound the wrong way')
        model(n + '_vista', parts, [('bare_poplar_card', MT + 'bare_poplar_card.vmat')])
    img(MT + 'bare_poplar_card_color.png', C); img(MT + 'bare_poplar_card_trans.png', A); vmat('bare_poplar_card', MT + 'bare_poplar_card_color.png', MT + 'bare_poplar_card_trans.png', '0.330'); p = os.path.join(OUT, *(MT + 'bare_poplar_card.vmat').split('/')); t = open(p).read(); open(p, 'w', newline='\n').write(t.replace('\tF_RENDER_BACKFACES 1\n', ''))      # the card has a back of its own
    return C, A


def build():
    for n, v, a in (('beech_branch_01', 'materials/models/props/de_nuke/hr_nuke/foliage/beech_branch_01', (5, .42, (.36, .235, .125), 3, 700)), ('maple_tree_leaves_1', MA + 'maple_tree_leaves_1', (14, .70, (.37, .255, .13), 5, 160)),
                    ('dogwood_branch', DO + 'dogwood_branch', (7, .10, (.31, .20, .125), 7, 2600)), ('viburnum_davidii_01_color', 'materials/models/props/de_nuke/hr_nuke/foliage/viburnum_davidii_01_color', (16, .45, (.25, .185, .12), 9, 420))):
        c, al = dead(tex(v), *a); img(MT + n + '_color.png', c); img(MT + n + '_trans.png', al); vmat(n, MT + n + '_color.png', MT + n + '_trans.png', '0.350')
    b = tex('materials/models/props/de_nuke/hr_nuke/foliage/beech_bark_01')[..., :3]; img(MT + 'beech_bark_01_color.png', b * np.array([.86, .81, .73])); vmat('beech_bark_01', MT + 'beech_bark_01_color.png')
    done = {}
    for p in STOCK:
        n = p.split('/')[-1]; ms = meshes(p); parts = []; al = np.concatenate([m[1] for m in ms]); cen = np.array([al[:, 0].mean(), al[:, 1].mean(), al[:, 2].max() * .45]); hull = None
        for m, P, I, U in ms:
            if 'bark' in m:
                parts.append((m, P, smooth(P, I), I, U)); lo = P[(P[:, 2] < 130) & (np.hypot(P[:, 0], P[:, 1]) < (26 if 'maple' in n else 16))]
                if n != 'bushes_viburnum_01' and len(lo) > 12: hull = lo
                continue
            if KEEP.get(m, 1) < 1:                                      # whole cards: triangles that share vertices
                import scipy.sparse as SP
                from scipy.sparse.csgraph import connected_components as CC
                k, lab = CC(SP.coo_matrix((np.ones(len(I) * 2), (np.r_[I[:, 0], I[:, 1]], np.r_[I[:, 1], I[:, 2]])), shape=(len(P),) * 2), directed=False); on = np.random.RandomState(len(P)).rand(k) < KEEP[m]; I = I[on[lab[I[:, 0]]]]
            N = P - cen; N[:, 2] += 60; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; parts.append((m, P, N, I, U))
        if hull is not None and len(hull) > 400: hull = hull[np.random.RandomState(1).permutation(len(hull))[:400]]
        rm = [(m, 'materials/models/tw/stock/bark_maple.vmat' if m == 'maple_tree_bark_1' else MT + m + '.vmat') for m, *_ in parts]; model(n, parts, rm, hull); done[n] = (sum(len(q[3]) for q in parts), sum(len(m[2]) for m in ms))
    cards(); return done


if __name__ == '__main__':
    d = build(); print('\n'.join('%-28s %6d triangles (stock %d)' % (k, *v) for k, v in d.items()))
