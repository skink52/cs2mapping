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
GUT = 32 / 1024      # empty rows over the crown: the trunk in the last row wrapped into the first one in the small mips and stood as a row of dots over every far tree in CS2
# the far poplars (23 Dec 2026, measured in the pictures, look_out/far_model.py): pixel = light x (texel + .03 .03 .04). The second part is the 4 % reflection of csgo_complex with F_SPECULAR 1: half of
# the blue and a third of the red of a card this dark, so red / blue 1.8 in the texture showed .73. The game's own card (tree_poplar_billboard) has no F_SPECULAR; now ours has none either.
# The light on a card is .13 on the side away from the moon and .31 towards it: black against flat grey. The normals now look up (CARD_UP), both sides get .24-.31.
# The colour is set for that light: about 37 35 32 in the picture, the brown trees in front have 38 36 35 (red / blue 1.13-1.17 over all, maple 1.3). If the line still shows blue-grey in CS2, a part of
# the reflection is left without the flag: then lower the last number of CROWN and BARK. That needs only this one material compiled again, not the map.
CROWN, BARK = (.335, .277, .222), (.344, .301, .246); CARD_UP = .30      # how much of a card's normal is its own direction, the rest is up
TREE = {'tree_poplar_adult_01': (1.0, 1.0, 1.0), 'tree_poplar_adult_02': (.94, .97, 1.02), 'tree_poplar_mature_01': (1.03, 1.0, .98), 'tree_poplar_mature_02': (.96, .95, .95)}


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


def around(c, a):
    """like fill, but away from the cut-out the mean colour of what is drawn. A leaf card is 75-90 % empty and its small mips are made of that part: with the nearest colour (mostly a grey twig) every
    crown further off than some 1000 u was pinkish grey (seen 23 Dec 2026)"""
    d, i = ND.distance_transform_edt(a < .5, return_indices=True); w = np.exp(-d / 5).astype('f4')[..., None]; return c[i[0], i[1]] * w + c[a > .35].mean(0) * (1 - w)


def leaf_normal(v, cell, leaf, R, twig):
    """the stock leaf's normal map; where the stock one is a single flat texel, every leaf gets a tilt of its own. (x + y - 1, x - y) is how the game packs a normal"""
    r = [t for t in X.refs(X.vpk_read(v + '.vmat_c')) if '_normal' in t.split('/')[-1] and 'default_' not in t]; a = np.asarray(X.decode_vtex(X.vpk_read(r[0] + '_c')).convert('RGB'), float) / 255 if r else np.zeros((1, 1, 3))
    if a.shape[:2] == cell.shape: x, y = (a[..., 0] + a[..., 1] - 1.0039).astype('f4'), (a[..., 0] - a[..., 1]).astype('f4'); del a; z = 1 - np.abs(x) - np.abs(y)
    else: q = R.uniform(-.5, .5, (twig, 2))[cell]; x, y = q[..., 0] * leaf, q[..., 1] * leaf; z = np.ones(cell.shape)
    n = np.stack([x, y, z], -1); return n / np.linalg.norm(n, axis=-1, keepdims=True) * .5 + .5


def dead(t, cut, keep, tone, seed, twig, v):
    """a leaf texture in October: thin parts (twigs) stay, leaves in a random share of patches; leaves brown by their own light and shade, twigs grey-brown"""
    c, a = t[..., :3], t[..., 3]; lum = c @ np.array([.30, .59, .11], 'f4'); solid = a > .5; r = max(2, int(cut)); y, x = np.ogrid[-r:r + 1, -r:r + 1]; leaf = ND.binary_opening(solid, x * x + y * y <= r * r); leaf = ND.binary_dilation(leaf, iterations=2) & solid
    R = np.random.RandomState(seed); h, w = a.shape; s = np.stack([R.uniform(0, h, twig), R.uniform(0, w, twig)], 1); on = R.rand(twig) < keep
    m = np.zeros((h, w), int) - 1; q = s.astype(int); m[q[:, 0], q[:, 1]] = np.arange(twig); i = ND.distance_transform_edt(m < 0, return_distances=False, return_indices=True); cell = m[i[0], i[1]]; gone = leaf & ~on[cell]
    del i, q, m; k = R.uniform(.72, 1.22, twig).astype('f4')[cell][..., None]; w_ = R.uniform(-.10, .10, twig).astype('f4')[cell]; b = lum[..., None] / max(lum[leaf].mean(), .02) * np.array(tone, 'f4') * k; b[..., 0] *= 1 + w_; b[..., 2] *= 1 - w_
    o = np.where(leaf[..., None], b, (lum[..., None] * .50 + .07) * np.array([1.12, .96, .78], 'f4')); al = np.where(gone, 0, a); al = np.maximum(al, ND.grey_dilation(np.where(leaf, 0, al), 3))      # twigs one texel thicker
    return np.clip(around(np.clip(o, 0, 1), al), 0, 1), al, leaf_normal(v, cell, leaf, R, twig)


def vmat(n, color, trans=None, ref='0.400', extra=()):
    MO.write_vmat(OUT, MT + n + '.vmat', dict(ao='materials/default/default_ao.tga', color=color, normal='materials/default/default_normal.tga', rough='[0.900000 0.900000 0.900000 0.000000]'), 'October trees: tools/bare_trees.py', trans, bool(trans), extra)
    if trans:
        p = os.path.join(OUT, *(MT + n + '.vmat').split('/')); t = open(p).read(); assert t.count('g_flAlphaTestReference "0.500"') == 1; open(p, 'w', newline='\n').write(t.replace('g_flAlphaTestReference "0.500"', 'g_flAlphaTestReference "%s"' % ref))


LEAF = '''// October trees: tools/bare_trees.py. The shader and the values of the stock leaves: some light through the leaf, cut-out kept in the distance. No wind animation
Layer0
{
	shader "csgo_foliage.vfx"
	F_ALPHA_TEST 1
	F_RENDER_BACKFACES 1
	F_TRANSMISSIVE_BACKFACE_NDOTL 1
	g_bFogEnabled "1"
	g_flAlphaBoostDistance "20000.0"
	g_flAlphaBoostStrength "3.0"
	g_flAlphaTestReference "0.350"
	g_flGrazingAngleMask "0.0"
	g_flModelTintAmount "1.0"
	g_flVertexAmbientOcclusionAmount "0.0"
	g_vColorTint "[1.0 1.0 1.0 0.0]"
	TextureAmbientOcclusion "[1.0 1.0 1.0 0.0]"
	TextureRoughness "[0.850000 0.850000 0.850000 0.0]"
	TextureColor "%s_color.png"
	TextureTranslucency "%s_trans.png"
	TextureNormal "%s_normal.png"
	TextureTransmissiveColor "materials/models/tw/bare/leaf_through_color.png"
	SystemAttributes
	{
		PhysicsSurfaceProperties "foliage"
	}
}
'''
THROUGH = (.225, .168, .115)      # moonlight through a dead leaf: a bit under half of what its lit side gives back (the stock green ones let all of it through)
POPLAR, POPLAR_THROUGH = (1.74, .88, .38), (.18, .130, .085)      # the twigs' brown at luminance 1, linear: red / blue 4.6 (stock 1.7), about 2 under the blue moon; twigs let less light through than leaves
def leaf_vmat(n):
    """csgo_complex lit the leaves on one side only: black against flat grey (seen 23 Dec 2026)"""
    p = os.path.join(OUT, *(MT + n + '.vmat').split('/')); open(p, 'w', newline='\n').write(LEAF % ((MT + n,) * 3))


def poplar():
    """the near poplars keep the game's model and its skin "Winter" (187 trees, all generated); only the picture of their twigs is ours, at the game's own path, so the addon's file is found before the game's.
    The stock one is a pale pinkish grey (106 92 81), lets no light through (13 9 3) and has a hard vertex shade: half of a crown was flat pink-grey, the other half black (measured 23 Dec 2026).
    Now brown at .66 of its brightness, every patch of twigs in a tone of its own, a dead leaf's share of light from behind, half the vertex shade. The cut-out is the stock one, texel for texel, so
    silhouettes, shadows and sight stay; so do model, levels of detail, hulls and entities"""
    from scipy.spatial import cKDTree
    v = PO + 'tree_poplar_branch_winter'; r = X.refs(X.vpk_read(v + '.vmat_c')); f = lambda q: [t for t in r if q in t and '_trans_' not in t][0]; n = MT + 'poplar_winter'
    a = np.asarray(X.decode_vtex(X.vpk_read(f('_color_') + '_c')).convert('RGBA'), 'u1'); h, w = a.shape[:2]; R = np.random.RandomState(17); s = np.stack([R.uniform(0, 512, 420), R.uniform(0, 512, 420)], 1); y, x = np.mgrid[0:512, 0:512]
    cell = cKDTree(s).query(np.stack([y, x], -1).reshape(-1, 2))[1].reshape(512, 512); k = R.uniform(.72, 1.30, 420).astype('f4')[cell]; g = R.uniform(-.12, .12, 420).astype('f4')[cell]; o = np.empty((h, w, 3), 'u1'); q = h // 512
    for i in range(512):      # in strips: 4096 x 4096 as floats would take 800 MB
        c = a[i * q:i * q + q, :, :3].astype('f4') / 255; c = np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4); l = c @ np.array([.2126, .7152, .0722], 'f4'); e = np.repeat(k[i], q)[None, :, None]; b = np.repeat(g[i], q)[None]; m = l[..., None] * np.array(POPLAR, 'f4'); m[..., 0] *= 1 + b; m[..., 2] *= 1 - b
        c = np.clip((c * .15 + m * .85) * .66 * e, 0, 1); o[i * q:i * q + q] = (np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055) * 255).round()
    p = lambda e: os.path.join(OUT, *(n + e).split('/')); os.makedirs(os.path.dirname(p('')), exist_ok=True); Image.fromarray(o).save(p('_color.png')); Image.fromarray(a[..., 3]).save(p('_trans.png')); del a, o
    a = np.asarray(X.decode_vtex(X.vpk_read(f('_normal_') + '_c'), 1).convert('RGB'), 'f4') / 255; x, y = a[..., 0] + a[..., 1] - 1.0039, a[..., 0] - a[..., 1]; m = np.stack([x, y, 1 - np.abs(x) - np.abs(y)], -1); m = m / np.linalg.norm(m, axis=-1, keepdims=True) * .5 + .5; Image.fromarray((np.clip(m, 0, 1) * 255).round().astype('u1')).save(p('_normal.png'))
    img(n + '_through_color.png', np.ones((4, 4, 3)) * POPLAR_THROUGH); t = LEAF % ((n,) * 3)
    for u, z in (('g_flAlphaBoostStrength "3.0"', 'g_flAlphaBoostStrength "4.0"'), ('g_flAlphaTestReference "0.350"', 'g_flAlphaTestReference "0.400"'), (MT + 'leaf_through_color.png', n + '_through_color.png'), ('g_flVertexAmbientOcclusionAmount "0.0"', 'g_flVertexAmbientOcclusionAmount "0.5"\n\tg_flVertexAmbientOcclusionPower "1.244"')):
        assert t.count(u) == 1, u; t = t.replace(u, z)
    q = os.path.join(OUT, *(v + '.vmat').split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); open(q, 'w', newline='\n').write(t)


def draw(ms, tx, basis, box, size, ss=4):
    """orthographic picture of a mesh (GPU): colour and coverage. basis: rows right, up, towards the viewer"""
    import moderngl
    g = draw.g = getattr(draw, 'g', None) or moderngl.create_standalone_context(); W, H = size[0] * ss, size[1] * ss
    pr = g.program(vertex_shader='#version 330\nin vec3 p;in vec2 t;in float s;out vec2 u;out float k;void main(){gl_Position=vec4(p,1);u=t;k=s;}', fragment_shader='#version 330\nuniform sampler2D c;in vec2 u;in float k;out vec4 f;void main(){vec4 q=texture(c,u);if(q.a<.4)discard;f=vec4(q.rgb*k,1);}')
    fb = g.framebuffer([g.texture((W, H), 4)], g.depth_renderbuffer((W, H))); fb.use(); fb.clear(); g.enable(moderngl.DEPTH_TEST); B = np.array(basis, float); lo, hi = box
    for n, P, I, U in ms:
        if n not in tx: continue
        q = P @ B.T; nr = np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]); nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9; sh = (.72 + .28 * np.abs(nr @ (B[2] * .6 + np.array([0, 0, .8])))) * (1 + .3 * np.clip(P[I].mean(1) @ B[2] / hi[0], -1, 1))      # twigs at the back darker
        xy = (q[:, :2] - lo) / (np.array(hi) - lo) * 2 - 1; z = -q[:, 2] / 2000; v = np.concatenate([np.c_[xy, z][I.ravel()], U[I.ravel()], np.repeat(sh, 3)[:, None]], 1).astype('f4'); a = tx[n]
        t = g.texture((a.shape[1], a.shape[0]), 4, (a if a.dtype == np.uint8 else (np.clip(a, 0, 1) * 255).astype('u1')).tobytes()); t.build_mipmaps(max_level=2); t.use(0); g.vertex_array(pr, [(g.buffer(v.tobytes()), '3f 2f 1f', 'p', 't', 's')]).render(); t.release()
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


def brown(t, tone):
    """a stock texture in one brown by its own light and shade; the cut-out stays. Bytes: six 4096-px textures as floats took 3.6 GB"""
    lum = t[..., :3] @ np.array([.30, .59, .11], 'f4'); lum = np.clip(lum / lum[t[..., 3] > .4].mean(), .35, 1.7); return np.dstack([(np.clip(lum * f, 0, 1) * 255).round().astype('u1') for f in tone] + [(t[..., 3] * 255).round().astype('u1')])


def cards():
    tx = {}
    for k, v in (('tree_poplar_branch', 'tree_poplar_branch_winter'), ('tree_poplar_bark', 'tree_poplar_bark'), ('tree_poplar_adult_trunk_01', 'tree_poplar_adult_trunk_01'), ('tree_poplar_adult_trunk_02', 'tree_poplar_adult_trunk_02'), ('tree_poplar_mature_trunk_01', 'tree_poplar_mature_trunk_01'), ('tree_poplar_mature_trunk_02', 'tree_poplar_mature_trunk_02')):
        a = tex(PO + v).astype('f4')
        if k != 'tree_poplar_branch': a[..., 3] = 1
        tx[k] = brown(a, CROWN if k == 'tree_poplar_branch' else BARK)
    W, H = TILE; C = np.zeros((H, W * 8, 3)); A = np.zeros((H, W * 8))
    for i, n in enumerate(CARDS):
        ms = meshes(PO + n); P = np.concatenate([m[1] for m in ms]); h = np.percentile(np.abs(P[:, :2]), 99.9) * 1.03; top = P[:, 2].max() + 2; parts = []
        for j, B in enumerate((((1, 0, 0), (0, 0, 1), (0, -1, 0)), ((0, 1, 0), (0, 0, 1), (1, 0, 0)))):
            c, cv = draw(ms, tx, B, ((-h, 0), (h, top / (1 - GUT))), TILE); al = np.clip(cv * 1.0, 0, 1); al[:, :3] = al[:, -3:] = 0; al[:3] = 0; k = 2 * i + j; q = ND.gaussian_filter(np.random.RandomState(40 + k).rand(H, W), (9, 4), mode='wrap'); q = (q - q.mean()) / q.std(); o = ND.gaussian_filter(cv, (7, 4)); c = c * np.array(TREE[n]) * (1.22 - .42 * o + .07 * np.clip(q, -2, 2))[..., None]      # dense places darker, open twigs lighter: one flat brown read as cut paper
            C[:, k * W:(k + 1) * W] = fill(c, np.where(cv > .02, 1, 0)); A[:, k * W:(k + 1) * W] = al
            r = np.array(B[0], float); f = np.array(B[2], float); q = np.array([r * -h, r * h, r * h + [0, 0, top], r * -h + [0, 0, top]]); u = np.array([[k / 8, 1], [(k + 1) / 8, 1], [(k + 1) / 8, GUT], [k / 8, GUT]])
            for s, I in ((1, [[0, 1, 2], [0, 2, 3]]), (-1, [[2, 1, 0], [3, 2, 0]])):
                nn = f * s * CARD_UP + np.array([0, 0, math.sqrt(1 - CARD_UP ** 2)]); parts.append(('bare_poplar_card', q, np.repeat([nn / np.linalg.norm(nn)], 4, 0), np.array(I), u))
                if np.dot(np.cross(q[I[0][1]] - q[I[0][0]], q[I[0][2]] - q[I[0][0]]), f * s) < 0: raise AssertionError('card wound the wrong way')
        model(n + '_vista', parts, [('bare_poplar_card', MT + 'bare_poplar_card.vmat')])
    img(MT + 'bare_poplar_card_color.png', C); img(MT + 'bare_poplar_card_trans.png', A); vmat('bare_poplar_card', MT + 'bare_poplar_card_color.png', MT + 'bare_poplar_card_trans.png', '0.330'); p = os.path.join(OUT, *(MT + 'bare_poplar_card.vmat').split('/')); t = open(p).read(); assert t.count('\tF_SPECULAR 1\n') == t.count('\tF_RENDER_BACKFACES 1\n') == 1; open(p, 'w', newline='\n').write(t.replace('\tF_RENDER_BACKFACES 1\n', '').replace('\tF_SPECULAR 1\n', ''))      # the card has a back of its own
    return C, A


def build():
    for n, v, a in (('beech_branch_01', 'materials/models/props/de_nuke/hr_nuke/foliage/beech_branch_01', (5, .42, (.36, .222, .105), 3, 700)), ('maple_tree_leaves_1', MA + 'maple_tree_leaves_1', (14, .70, (.37, .255, .13), 5, 160)),
                    ('dogwood_branch', DO + 'dogwood_branch', (7, .10, (.31, .20, .125), 7, 2600)), ('viburnum_davidii_01_color', 'materials/models/props/de_nuke/hr_nuke/foliage/viburnum_davidii_01_color', (16, .45, (.25, .185, .12), 9, 420))):
        c, al, nm = dead(tex(v).astype('f4'), *a, v); img(MT + n + '_color.png', c); img(MT + n + '_trans.png', al); img(MT + n + '_normal.png', nm); leaf_vmat(n)
    img(MT + 'leaf_through_color.png', np.ones((4, 4, 3)) * THROUGH)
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
            N = P - cen; N[:, 2] += 60; N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
            back = (np.cross(P[I[:, 1]] - P[I[:, 0]], P[I[:, 2]] - P[I[:, 0]]) * N[I].sum(1)).sum(1) < 0; I = np.where(back[:, None], I[:, ::-1], I)      # every card's front looks out of the crown, as its normal does
            N = .6 * N + .5 * smooth(P, I); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; parts.append((m, P, N, I, U))      # half the crown's roundness, half the card's own direction
        if hull is not None and len(hull) > 400: hull = hull[np.random.RandomState(1).permutation(len(hull))[:400]]
        rm = [(m, 'materials/models/tw/stock/bark_maple.vmat' if m == 'maple_tree_bark_1' else MT + m + '.vmat') for m, *_ in parts]; model(n, parts, rm, hull); done[n] = (sum(len(q[3]) for q in parts), sum(len(m[2]) for m in ms))
    poplar(); cards(); return done


if __name__ == '__main__':
    d = build(); print('\n'.join('%-28s %6d triangles (stock %d)' % (k, *v) for k, v in d.items()))
