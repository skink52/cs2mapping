"""build.py: the small things the script throws about: tracer, shell, anti-tank mine, ammunition chest, as a content addon.

  python models/small/build.py [--out DIR]     writes models/coldfront/cf_{tracer,shell,mine,crate,medbox}.vmdl with their meshes, pictures and materials

The names are those tools/gen/ctx.py (MODELS, row of _q) looks for in the stage; without them it falls back to stock stand-ins. Forward is +x.
  tracer  90 long, 2.5 thick in the middle, unshaded and opaque (an additive one is lost against the white winter sky), no hull
  shell   24 long, 4.2 thick, driving band, burning tracer in its tail; no hull
  mine    13.6 across, stands on the ground; skin 0 = west, 1 = east (src/47_engineer.js); no hull: nobody trips over one
  crate   40 x 22 x 19, stands on the ground; one hull
  medbox  the MEDIC's: the same chest a fifth smaller, pale, SANITÄT on it; no cross (the protected sign has no place on a thing that is shot at)
AI-generated (Claude) for skink52. Not compiled when written."""
import argparse, math, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.dont_write_bytecode = True; sys.path[:0] = [REPO + '/create']
import modelio

OUT = 'F:/CS2Offload/coldfront_work_20261228/fix_play/small/addon'; M = 'models/coldfront'; D = M + '/small'; SIZE = 1024
CELL = dict(steel=(0, 0, 512, 512), wood=(512, 0, 1024, 512), paint=(0, 512, 512, 1024), text=(512, 512, 1024, 768), brass=(512, 768, 768, 1024), dark=(768, 768, 1024, 1024))      # pixels in the atlas
TINT = {'cf_mine_w': (.50, .52, .36), 'cf_mine_e': (.40, .46, .42)}


# ------------------------------------------------------------ pictures
def noise(rng, n, cells):
    """smooth noise 0..1, n x n"""
    q = Image.fromarray((rng.random((cells, cells)) * 255).astype('u1')).resize((n, n), Image.BICUBIC); return np.asarray(q, 'f4') / 255


def atlas(med=False):
    """med = the MEDIC's box: pale grey boards, dark green letters"""
    rng = np.random.default_rng(19871205 + med); n = SIZE; col = np.zeros((n, n, 3), 'f4'); h = np.zeros((n, n), 'f4'); rough = np.full((n, n), .7, 'f4')
    def put(cell, rgb, r, amp=.10, scratch=0.0):
        a, b, c, d = CELL[cell]; w, t = c - a, d - b; big = noise(rng, 512, 7)[:t, :w]; fine = noise(rng, 512, 170)[:t, :w]; k = 1 + amp * (big - .5) * 2 + amp * .6 * (fine - .5)
        col[b:d, a:c] = np.array(rgb) * k[..., None]; rough[b:d, a:c] = r + .12 * (big - .5); h[b:d, a:c] = fine * .15
        if scratch:                                                       # worn paint: bare spots with a dark rim
            s = noise(rng, 512, 60)[:t, :w] * .45 + noise(rng, 512, 256)[:t, :w] * .55; e = np.clip((s - .77) * 14, 0, 1) * scratch; col[b:d, a:c] = col[b:d, a:c] * (1 - e[..., None]) + np.array((.20, .17, .14)) * e[..., None]; h[b:d, a:c] -= e * .5
    put('steel', (.27, .29, .20), .62, scratch=.8); put('paint', (.86, .86, .84), .68, scratch=.75); put('brass', (.62, .46, .22), .38, .16); put('dark', (.10, .10, .10), .5, .2)
    for cell in ('wood', 'text'):                                          # painted boards, five or two and a half to the cell, the grain along them
        put(cell, (.60, .62, .56) if med else (.32, .33, .22), .82, .12); a, b, c, d = CELL[cell]; y = np.arange(d - b)[:, None]; g = np.asarray(Image.fromarray((rng.random((d - b, 9)) * 255).astype('u1')).resize((c - a, d - b), Image.BICUBIC), 'f4') / 255
        col[b:d, a:c] *= (.86 + .28 * g)[..., None]; h[b:d, a:c] += g * .5; gap = np.clip(1 - np.abs((y % 102.4) - 51.2 - 48) / 2.5, 0, 1) * np.ones((1, c - a)); col[b:d, a:c] *= (1 - .75 * gap)[..., None]; h[b:d, a:c] -= gap * 2.2
        bare = np.clip((noise(rng, 512, 24)[:d - b] - .74) * 8, 0, .8); col[b:d, a:c] = col[b:d, a:c] * (1 - bare[..., None]) + np.array((.42, .33, .22)) * bare[..., None] * (.8 + .4 * g[..., None])
    a, b, c, d = CELL['text']; im = Image.new('L', (c - a, d - b), 0); q = ImageDraw.Draw(im); F = lambda s: ImageFont.truetype('C:/Windows/Fonts/bahnschrift.ttf', s)
    W = ('SANITÄT', 'VERBANDSTOFF', 'TROCKEN LAGERN') if med else ('MUNITION', '800 SCHUSS', 'BRUTTO 27 KG   NICHT WERFEN')
    q.text((256, 88), W[0], 215 + 30 * med, F(84 + 12 * med), 'mm'); q.text((256, 158), W[1], 215 + 30 * med, F(33 + 10 * med), 'mm'); q.text((256, 204), W[2], 205, F(25), 'mm')
    e = np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), 'f4')[..., None] / 255 * np.clip(1.5 - noise(rng, 512, 90)[:d - b, :, None], .35, 1); col[b:d, a:c] = col[b:d, a:c] * (1 - e) + np.array((.07, .20, .12) if med else (.80, .76, .60)) * e
    gy, gx = np.gradient(h); N = np.dstack([-gx * 1.6, gy * 1.6, np.ones_like(h)]); N /= np.linalg.norm(N, axis=2, keepdims=True); return dict(color=np.clip(col, 0, 1), normal=N, rough=np.clip(rough, 0, 1), ao=np.clip(1 + np.minimum(h, 0) * .25, 0, 1))


def streak():
    """the tracer's colour along its length: dim at the tail (left), white hot before the middle of the front half, orange at the tip"""
    x = np.linspace(0, 1, 128)[None, :, None]; at = (0, .25, .55, .72, .9, 1); C = np.array(((.62, .10, .02), (1, .30, .05), (1, .74, .36), (1, .95, .80), (1, .70, .30), (1, .42, .10)))
    return np.repeat(np.dstack([np.interp(x[..., 0], at, C[:, k]) for k in range(3)]), 8, 0)


# ------------------------------------------------------------ meshes
class Mesh:
    """faces with their own corners, sorted by material"""
    def __init__(s): s.V, s.N, s.T, s.F, s.mat = [], [], [], [], []
    def tri(s, p, n, t, mat='cf_small'):
        if np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0])) < 1e-6: return
        k = len(s.V); s.V += list(p); s.N += list(n); s.T += list(t); s.F.append((k, k + 1, k + 2)); s.mat.append(mat)
    def quad(s, p, uv, mat='cf_small', n=None):
        p = np.array(p, float); m = np.cross(p[1] - p[0], p[3] - p[0]); m /= np.linalg.norm(m); n = n if n is not None else [m] * 4
        for a in ((0, 1, 2), (0, 2, 3)): s.tri([p[i] for i in a], [n[i] for i in a], [uv[i] for i in a], mat)
    def box(s, lo, hi, cell, scale=11.0, text=(), skip='', mat='cf_small'):
        """a block; cell = atlas cell, scale = pixels a unit; faces named in text carry the whole text cell"""
        x, y, z = [(lo[k], hi[k]) for k in range(3)]; P = {'-x': [(0, 1, 0), (0, 0, 0), (0, 0, 1), (0, 1, 1)], '+x': [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)], '-y': [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
            '+y': [(1, 1, 0), (0, 1, 0), (0, 1, 1), (1, 1, 1)], '-z': [(0, 1, 0), (1, 1, 0), (1, 0, 0), (0, 0, 0)], '+z': [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)]}
        for f, q in P.items():
            if f in skip.split(): continue
            p = [(x[a], y[b], z[c]) for a, b, c in q]; w, h = np.linalg.norm(np.subtract(p[1], p[0])), np.linalg.norm(np.subtract(p[3], p[0]))
            if f in text: a, b, c, d = CELL['text']; uv = [(a + 4, d - 4), (c - 4, d - 4), (c - 4, b + 4), (a + 4, b + 4)]
            else:
                a, b, c, d = CELL[cell]; W, H = min(w * scale, c - a - 8), min(h * scale, d - b - 8); o = (hash((round(lo[0] * 7), round(lo[1] * 5), round(lo[2] * 3))) % 97) / 97; a += 4 + o * (c - a - 8 - W); b += 4 + (0 if cell == 'wood' else o * (d - b - 8 - H))
                uv = [(a, b + H), (a + W, b + H), (a + W, b), (a, b)]
            s.quad(p, np.array(uv, float) / SIZE, mat)
    def lathe(s, prof, n, cell, axis='x', at=(0, 0, 0), mat='cf_small', sharp=35.0, uv=None):
        """a turned body: prof = [(along, radius)] forward; soft where two bands meet under sharp degrees"""
        P = np.array(prof, float); d = np.diff(P, axis=0); nb = np.stack([-d[:, 1], d[:, 0]], 1); nb /= np.linalg.norm(nb, axis=1)[:, None]; L = np.r_[0, np.cumsum(np.linalg.norm(d, axis=1))]; L = L / L[-1]; a0, b0, a1, b1 = [q / SIZE for q in CELL.get(cell, (0, 0, SIZE, SIZE))]
        def end(i, j):                                                    # normal of band i at its corner j
            k = i + (1 if j == i + 1 else -1); return (nb[i] + nb[k]) / np.linalg.norm(nb[i] + nb[k]) if 0 <= k < len(nb) and nb[i] @ nb[k] > math.cos(math.radians(sharp)) else nb[i]
        def world(a, r, t): c, q = math.cos(t), math.sin(t); return np.array((a, r * c, r * q) if axis == 'x' else (r * c, r * q, a), float)
        for i in range(len(d)):
            m0, m1 = end(i, i), end(i, i + 1)
            for k in range(n):
                t = [2 * math.pi * q / n for q in (k, k + 1)]; c = [(i, t[0]), (i, t[1]), (i + 1, t[1]), (i + 1, t[0])]; p = [world(*P[j], q) + at for j, q in c]; nn = [world(*(m0 if j == i else m1), q) for j, q in c]
                T = [(uv(P[j][0]), (k + (q == t[1])) / n) if uv else (a0 + .01 + (a1 - a0 - .02) * (k + (q == t[1])) / n, b0 + .01 + (b1 - b0 - .02) * L[j]) for j, q in c]; o = (0, 1, 2, 3) if axis == 'z' else (0, 1, 2, 3)
                for a in ((0, 1, 2), (0, 2, 3)):
                    f = [p[o[z]] for z in a]; g = np.cross(f[1] - f[0], f[2] - f[0]); a = a if g @ sum(nn[z] for z in a) >= 0 else a[::-1]; s.tri([p[z] for z in a], [nn[z] for z in a], [T[z] for z in a], mat)
    def write(s, out, name):
        """one .smd for the model; returns its materials"""
        V, N, T, F = np.array(s.V), np.array(s.N), np.array(s.T), np.array(s.F); f = '%s/%s/%s.smd' % (out, D, name); body = []
        for m in sorted(set(s.mat)):
            q = type('Q', (), dict(V=V, N=N, F=F[[k for k, z in enumerate(s.mat) if z == m]])); modelio.write_smd(f, q, T, m); t = open(f).read(); head, tail = t.split('triangles\n', 1); body.append(tail.rsplit('end', 1)[0])
        open(f, 'w', newline='\n').write(head + 'triangles\n' + ''.join(body) + 'end\n'); return sorted(set(s.mat))


def tracer():
    m = Mesh(); L = [(-45, .05), (-22, .8), (4, 1.25), (24, 1.05), (38, .55), (45, .05)]; m.lathe(L, 6, '', mat='cf_tracer', uv=lambda x: .5 / 128 + (x + 45) / 90 * 127 / 128); return m


def shell():
    m = Mesh(); r = 2.1; m.lathe([(-12, 0), (-12, 1.55), (-9.4, r)], 14, 'steel'); m.lathe([(-9.4, r), (-9.2, r + .14), (-7.9, r + .14), (-7.7, r)], 14, 'brass'); m.lathe([(-7.7, r), (2.5, r), (5.4, 1.86), (7.8, 1.42), (9.3, 1.02)], 14, 'steel')
    m.lathe([(9.3, 1.02), (10.9, .72), (11.7, .42), (12, 0)], 14, 'brass'); m.lathe([(-12.12, 0), (-12.1, .8), (-12, .82)], 8, '', mat='cf_tracer', uv=lambda x: .74); return m


def mine():
    k = 'cf_mine'; m = Mesh(); m.lathe([(0, 0), (0, 6.3), (.5, 6.8), (2.7, 6.8), (3.4, 6.3), (3.5, 4.4), (3.05, 4.3), (3.05, 4.1), (4.3, 4.0), (4.6, 3.6), (4.6, 1.3)], 22, 'paint', 'z', mat=k)
    m.lathe([(4.6, 1.3), (4.3, 1.25), (4.3, 1.0), (4.95, .95), (5.0, 0)], 10, 'dark', 'z')                         # the plug in the middle
    for q in range(8): a = math.radians(q * 45 + 22); c, s = math.cos(a) * 5.3, math.sin(a) * 5.3; m.lathe([(3.3, .34), (3.75, .3), (3.78, 0)], 6, 'dark', 'z', at=(c, s, 0))
    for y in (-2.1, 2.1): m.box((6.6, y - .28, 1.2), (8.2, y + .28, 1.75), 'dark')                                      # the carrying handle
    m.box((7.7, -2.4, 1.2), (8.25, 2.4, 1.75), 'dark'); return m


def crate():
    m = Mesh(); x, y = 20.0, 10.2; m.box((-x + 1, -y, 1.6), (x - 1, y, 14.6), 'wood', text=('-y', '+y'), skip='-z'); m.box((-x + .3, -y - .7, 14.6), (x - .3, y + .7, 17.4), 'wood')
    for a in (-13.5, 13.5): m.box((a - 1.5, -y - .1, 0), (a + 1.5, y + .1, 1.6), 'wood'); m.box((a - 1.5, -y - 1.0, 17.4), (a + 1.5, y + 1.0, 18.6), 'wood')      # runners, battens of the lid
    for s in (-1, 1):
        e = sorted((s * (x - 1), s * x)); m.box((e[0], -y - .75, 1.6), (e[1], y + .75, 14.6), 'wood')
        h = sorted((s * x, s * (x + 1.3))); m.box((h[0], -4.6, 9.6), (h[1], 4.6, 11.2), 'wood'); [m.box((h[0] if s > 0 else h[0] + .5, q - .5, 8.6), (h[1] - (.5 if s > 0 else 0), q + .5, 12.2), 'dark') for q in (-3.4, 3.4)]      # carrying cleats
        for q in (-9.5, 9.5): m.box((q - 1.0, *sorted((s * y, s * (y + 1.0)))[:1], 12.9), (q + 1.0, sorted((s * y, s * (y + 1.0)))[1], 16.4), 'steel', 14)      # hasps and hinges
        for q in (-x + .9, x - .9): m.box((q - 1.0, *sorted((s * y, s * (y + .8)))[:1], 1.7), (q + 1.0, sorted((s * y, s * (y + .8)))[1], 4.4), 'steel', 14); m.box((q - 1.0, *sorted((s * y, s * (y + .8)))[:1], 11.8), (q + 1.0, sorted((s * y, s * (y + .8)))[1], 14.5), 'steel', 14)
    return m


def medbox():
    """the MEDIC's box: the chest, a fifth smaller, in its own paint"""
    m = crate(); m.V = [np.asarray(v) * .8 for v in m.V]; m.mat = ['cf_med' if q == 'cf_small' else q for q in m.mat]; return m


# ------------------------------------------------------------ files
def main(out):
    os.makedirs(out + '/' + D, exist_ok=True); tex = modelio.write_textures(out, D, 'cf_small', atlas()); say = 'mg_coldfront small things (models/small/build.py, AI-generated)'
    modelio.write_vmat(out, D + '/cf_small.vmat', tex, say)
    modelio.write_vmat(out, D + '/cf_med.vmat', modelio.write_textures(out, D, 'cf_med', atlas(True)), say)
    for n, t in TINT.items(): modelio.write_vmat(out, '%s/%s.vmat' % (D, n), tex, say); p = '%s/%s/%s.vmat' % (out, D, n); q = open(p).read(); open(p, 'w', newline='\n').write(q.replace('"[1.000000 1.000000 1.000000 0.000000]"', '"[%.6f %.6f %.6f 0.000000]"' % t))
    Image.fromarray((np.clip(streak(), 0, 1) * 255 + .5).astype('u1')).save('%s/%s/cf_tracer_color.png' % (out, D))
    open('%s/%s/cf_tracer.vmat' % (out, D), 'w', newline='\n').write('// %s\n\nLayer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\n\tF_DO_NOT_CAST_SHADOWS 1\n\tTextureColor "%s/cf_tracer_color.png"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n\tg_flModelTintAmount "1.000"\n\tg_bFogEnabled "0"\n}\n' % (say, D))
    HULL = {'cf_crate': [modelio.box_pts(-20, -11, 0, 20, 11, 18.6)], 'cf_medbox': [modelio.box_pts(-16, -8.8, 0, 16, 8.8, 14.9)]}
    for n, f in (('cf_tracer', tracer), ('cf_shell', shell), ('cf_mine', mine), ('cf_crate', crate), ('cf_medbox', medbox)):
        m = f(); mats = m.write(out, n); hulls = []
        if n in HULL: hulls = [n + '_hull0']; modelio.write_hull_smd('%s/%s/%s.smd' % (out, D, hulls[0]), HULL[n])
        to = lambda q, s='w': '%s/%s.vmat' % (D, 'cf_mine_' + s if q == 'cf_mine' else q); t = modelio.vmdl_text(n, D, [n], [(q + '.vmat', to(q)) for q in mats], hulls, 'Wood_Crate' if hulls else 'default', single_lod=True, archetype='animated_model', entity='prop_dynamic')
        if n == 'cf_mine':                                                                                                # the other side's paint is a skin
            i = t.index('global_default_material = ""\n\t\t\t\t\t},\n') + len('global_default_material = ""\n\t\t\t\t\t},\n'); T = '\t' * 5
            t = t[:i] + '%s{\n%s\t_class = "MaterialGroup"\n%s\tname = "east"\n%s\tremaps =\n%s\t[\n' % ((T,) * 5) + ''.join('%s\t\t{\n%s\t\t\tfrom = "%s"\n%s\t\t\tto = "%s"\n%s\t\t},\n' % (T, T, to(q), T, to(q, 'e'), T) for q in mats if q == 'cf_mine') + '%s\t]\n%s},\n' % (T, T) + t[i:]
        open('%s/%s/%s.vmdl' % (out, M, n), 'w', newline='\n').write(t); V = np.array(m.V); print('%-10s %4d triangles  %s .. %s' % (n, len(m.F), V.min(0).round(1), V.max(0).round(1)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('--out', default=OUT); main(ap.parse_args().out)
