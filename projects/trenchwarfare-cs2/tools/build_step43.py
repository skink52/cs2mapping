"""The land past the edge of play as files (24 Dec 2026): the props of p_edge.py and the two airfield strips' ground sheets. Staged in out/step43/addon and out/addon (the gate reads them there), list out/step43/deploy_files.txt.
usage: python tools/build_step43.py [--only-textures] [--out <root, default out/>]        about 5 minutes on the processor, 2 GB; nothing compiled, nothing written outside out/
  materials/tw/runway/tw_runway_gb, _de           csgo_static_overlay, 1024 x 4096 px for one strip width by 2048 u, seamless along the strip (seeded noise that wraps); tools/patch_edge.py and patch_extend_sky.py lay them
  materials/tw/runway/tw_runway_gb_end, _de_end   the last 512 u, worn off into the grass
  materials/tw/runway/tw_runway_fill              a filled-in shell hole: fresh, lighter earth, raked and rolled
    British: broad, rolled and dry, cinders on the soft spots, grass left along the edges, many shallow wheel lines. German: narrower and wetter, two worn tracks with a grass ridge between, deeper ruts, boards' prints
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, os, re, shutil, sys, time
import numpy as np
from PIL import Image
from scipy import ndimage as nd
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
from p_craters import VMAT                   # noqa: E402
REL = 'materials/tw/runway'; TW, TH = 1024, 4096; NAMES = 'te_wires te_wires_end te_pole_down te_belt te_belt_b te_litter_a te_litter_b te_litter_c te_limber te_sock_gb te_sock_de te_mark_gb te_mark_de te_flare te_roller'.split()
ST = lambda a, lo, hi: (lambda t: t * t * (3 - 2 * t))(np.clip((a - lo) / (hi - lo), 0, 1))
srgb = lambda c: np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-9, 1) ** (1 / 2.4) - .055)


def noise(seed, su, sv, shape=(TH, TW), k=1):
    """gaussian noise, sizes in px across and along; wraps along the strip"""
    h, w = shape; f = max(1, int(min(su, sv) / 3)); r = np.random.RandomState(seed).randn(h // f, w // f); n = nd.gaussian_filter(r, (sv / f, su / f), mode=('wrap', 'reflect')); n = np.asarray(Image.fromarray(np.vstack([n[-4:], n, n[:4]]).astype('f4'), 'F').resize((w, h + 8 * f), Image.BICUBIC))[4 * f:4 * f + h] if f > 1 else n
    return ((n - n.mean()) / n.std()).astype('f4')


def strip(side):
    gb = side == 'gb'; W = 560. if gb else 500.; s0 = 7100 if gb else 7400; X = ((np.arange(TW) + .5) / TW - .5) * W; Y = (np.arange(TH) + .5) / TH; X = np.repeat(X[None].astype('f4'), TH, 0)      # X in u from the middle; Y 0..1 along
    big, mid, sm, fine, grit = noise(s0, 150, 420), noise(s0 + 1, 46, 120), noise(s0 + 2, 14, 34), noise(s0 + 3, 4, 7), noise(s0 + 4, 1.2, 1.6); wave = lambda k, a, n: a * np.sin(2 * np.pi * n * Y + k * 2.3)[:, None].astype('f4')
    half = (W / 2 - 52) + 13 * big + 10 * mid + 5 * sm; d = half - np.abs(X); m = ST(d, -26, 34) * (.80 + .07 * mid) ; m = m * (1 - .25 * ST(sm + .5 * fine, .3, 1.8) * (1 - ST(d, 20, 90)))
    tuft = ST(mid + .9 * sm + .4 * fine, 1.05, 1.7) * ST(np.abs(X), 60, 190); m *= 1 - (.62 if gb else .5) * tuft                                      # grass left standing towards the edges
    v = 1 + .07 * big + .07 * mid + .07 * sm + .06 * fine + .05 * grit; base = np.array([.128, .092, .058]) if gb else np.array([.098, .066, .040]); wet = ST(big + .8 * mid, .7, 2.) * (.45 if gb else .8)
    rng = np.random.RandomState(s0 + 9); rut = np.zeros((TH, TW), 'f4'); lip = rut.copy(); skid = rut.copy()
    def line(cx, w, a, n, k, dep, gap=0.):
        c = cx + 1.8 * wave(k, a, n) + wave(k + 5, a * .7, n + 3) + 2.4 * mid * .8 + 1.6 * sm; dep = dep * (.35 + .65 * ST(np.roll(mid, 700 * k + int(cx) * 9, 0) + .7 * big, -1.0, .7)); q = (X - c) / w; on = 1. if not gap else ST(np.sin(2 * np.pi * (rng.randint(2, 5) * Y + rng.rand()))[:, None] + .5 * big, gap - .4, gap + .5); return np.exp(-q ** 2) * dep * on, np.exp(-((np.abs(q) - 1.7) / .7) ** 2) * dep * .6 * on
    tracks = [(-88, .5), (-22, .55), (38, .6), (96, .45), (-150, .3), (150, .28)] if gb else [(-104, 1.), (-84, .7), (72, 1.), (96, .75), (4, .28)]
    for k, (cx, dep) in enumerate(tracks):
        for q in (-32, 32):                              # one machine: two wheels 64 u apart and the skid between them
            r, l = line(cx + q, 5.0 if gb else 7.0, 7 if gb else 11, 1 + k % 3, k, dep, .0 if gb else 0.); rut = np.maximum(rut, r); lip = np.maximum(lip, l)
        r, l = line(cx, 1.7, 9 if gb else 13, 1 + (k + 1) % 3, k, .9, .15); skid = np.maximum(skid, r)
    if not gb: ridge = ST(np.abs(X - 2 + wave(1, 9, 1)), 34, 12) * ST(mid + .6 * sm, -.9, .5); m *= 1 - .72 * ridge                                      # the grass between the two tracks
    if not gb:                                           # prints of the boards laid over the softest places
        for y0, x0 in ((.18, -78), (.63, 66)):
            a = (((Y - y0 + .5) % 1) - .5) * 2048; i = np.floor(a / 12.5 + .5).astype(int); c = np.random.RandomState(s0 + 40).rand(400, 4)[i % 400]; on = (c[:, 0] > .22) & (np.abs(a + 14 * (c[:, 3] - .5)) < 118); q = np.abs(a / 12.5 + .5 - i - .5 + .10 * (c[:, 1] - .5))[:, None] + .03 * sm; lx = np.abs(X - x0 - 26 * (c[:, 1] - .5)[:, None]) - (52 + 30 * c[:, 2])[:, None]
            bar = on[:, None] * ST(-lx, 0, 5) * (.35 + .65 * ST(sm + mid, -1.2, .6)); v = v * (1 + .13 * bar * ST(q, .42, .30)) * (1 - .38 * bar * np.exp(-((q - .46) / .06) ** 2))
    churn = ST(big + .9 * mid + .5 * sm, 1.0, 2.1); v = v * (1 - .20 * churn * (.5 + .5 * ST(fine + sm, -.4, .8)))
    cind = ST(noise(s0 + 11, 60, 90) + .5 * sm, 1.1, 1.9) * ST(d, 40, 110) * (.75 if gb else 0.)
    v = v * (1 - .40 * rut - .42 * skid) * (1 + .16 * lip) * (1 - .36 * wet); c = base * v[..., None]; c = c * (1 - .55 * cind[..., None]) + np.array([.050, .047, .044]) * (.55 * cind * (1 + .5 * grit))[..., None]
    c = c * (1 - wet[..., None] * .35 * np.array([0, .06, .16])); g = 1 - ST(m, .15, .75); c = c * (1 - .35 * g[..., None]) + np.array([.084, .070, .037]) * .35 * g[..., None] * (1 + .08 * fine[..., None]); m = np.maximum(m, .6 * np.maximum(rut * ST(d, -40, 10), skid * ST(d, -30, 0))); m = np.clip(m, 0, .97) * ST(W / 2 - np.abs(X), 1, 16)
    return np.clip(srgb(np.clip(c, 0, 1)), 0, 1), np.clip(m, 0, 1)


def fill():
    n = 512; y, x = (np.mgrid[0:n, 0:n] + .5) / n * 2 - 1; q = lambda s, a: noise(s, a, a, (n, n)); b, m_, f, g = q(7801, 60), q(7802, 20), q(7803, 5), q(7804, 1.3); r = np.hypot(x, y) / (.72 + .05 * b + .04 * m_); a = 1 - ST(r, .72, 1.12); rake = np.sin(2 * np.pi * (x * 21 + .10 * b + .05 * m_)) * (1 - ST(r, .6, .95))
    v = 1 + .10 * m_ + .10 * f + .07 * g + .07 * rake - .20 * np.exp(-((r - .97) / .07) ** 2); c = np.array([.150, .108, .068]) * v[..., None]; clod = ST(f + .5 * g, 1.5, 2.1); c *= 1 - .4 * clod[..., None]; return np.clip(srgb(np.clip(c, 0, 1)), 0, 1), np.clip(a * (.86 + .05 * m_ + .05 * f), 0, .96)


def end(col, a, y1):
    """the strip's last 512 u in the north: the rows of the main sheet that lie there, worn away towards the top"""
    h = TH // 4; rows = [int(((1 - ((y1 - 512 * (i + .5) / h) / 2048.) % 1)) * TH) % TH for i in range(h)]; c, a = col[rows], a[rows]; t = 1 - (np.arange(h) + .5) / h; x = np.abs((np.arange(TW) + .5) / TW - .5) * 2; n = noise(7900 + int(y1), 60, 60, (h, TW)); n2 = noise(7950 + int(y1), 14, 14, (h, TW)); return c, a * (1 - ST(t[:, None] + .16 * x[None] ** 2 + .10 * n + .05 * n2, .52, .95))


def grade(name, col):
    """25 Dec 2026, seen in CS2 at dusk: the strips stood out orange and the filled holes as pale discs. Darker and greyer (in linear light), the holes only a little lighter than their strip"""
    k, sat = {'tw_runway_fill': (.50, .55)}.get(name, (.62, .60) if '_gb' in name else (.72, .60)); lin = np.where(col <= .04045, col / 12.92, ((col + .055) / 1.055) ** 2.4); y = (lin @ np.array([.2126, .7152, .0722]))[..., None]
    return np.clip(srgb(np.clip((y + (lin - y) * sat) * k, 0, 1)), 0, 1)


def write(root, name, col, a, bright=1.0):
    col = grade(name, col)
    d = os.path.join(root, *REL.split('/')); os.makedirs(d, exist_ok=True); Image.fromarray((col * 255).round().astype('u1'), 'RGB').save(os.path.join(d, name + '.png')); Image.fromarray((a * 255).round().astype('u1'), 'L').save(os.path.join(d, name + '_mask.png'))
    with open(os.path.join(d, name + '.vmat'), 'w', newline='\n') as f: f.write((VMAT % dict(name=name, rel=REL, b=bright)).replace('shell-hole scorch overlay (procedural, generated by tools/p_craters.py', 'airfield strip (procedural, generated by tools/build_step43.py'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--only-textures', action='store_true'); ap.add_argument('--out', default=os.path.join(PROJ, 'out')); a = ap.parse_args(); t0 = time.time(); S = os.path.join(a.out, 'step43'); A = os.path.join(S, 'addon')
    if not a.only_textures:
        if os.path.isdir(A): shutil.rmtree(A)
        os.environ['TW_OUT'] = A; import build_prop, p_edge; sp = p_edge.specs()
        for n in NAMES: build_prop.build(n, sp[n], preview=False); print('  %s, %.0f s' % (n, time.time() - t0), flush=True)
    for side, y1 in (('gb', 560.), ('de', 400.)): c, m = strip(side); write(A, 'tw_runway_' + side, c, m); write(A, 'tw_runway_%s_end' % side, *end(c, m, y1))
    write(A, 'tw_runway_fill', *fill()); Ls = sorted(os.path.relpath(os.path.join(d, f), A).replace(os.sep, '/') for d, _, fs in os.walk(A) for f in fs if not f.endswith('.json')); miss = []
    for r in Ls:
        if r.endswith(('.vmdl', '.vmat')): miss += ['%s -> %s' % (r, q) for q in re.findall(r'"((?:materials|models)/[^"]+\.(?:vmat|png|smd))"', open(os.path.join(A, r), encoding='utf-8').read()) if not os.path.isfile(os.path.join(A, q))]
        d = os.path.join(a.out, 'addon', *r.split('/')); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copyfile(os.path.join(A, *r.split('/')), d)
    open(os.path.join(S, 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write(''.join('%s <- out/step43/addon/%s\n' % (r, r) for r in Ls)); print('step43: %d files, %.1f MB, %d references not staged here%s; %.0f s' % (len(Ls), sum(os.path.getsize(os.path.join(A, r)) for r in Ls) / 1e6, len(miss), ': ' + ', '.join(sorted(set(miss))[:6]) if miss else '', time.time() - t0))


if __name__ == '__main__': sys.exit(main())
