"""The hangar yards (23 Dec 2026): the churned mud laid over the moon shadow's edge at both hangar mouths, and the petrol cans' paint. Staged in out/step34/addon and out/addon, list out/step34/deploy_files.txt.
usage: python tools/build_step34.py [--cans <content addon root with the can's textures>] [--out <root, default out/>]        about 20 s; no compile, nothing written outside out/
  tw/yard/tw_yard_mud_ct / _t.vmat   csgo_static_overlay, own procedural colour + mask (seeded), one for each hangar. The "round lighter patch" on the floor was no texture: it is the hangar's own shadow under the
                               moon, a line 6 u wide. One dark mud over both sides keeps the line (its ratio went from 1.26 to 1.48, the review of 23 Dec 2026). So the mud has two tones: on the shaded side as light as the
                               ground, on the moonlit side browner by what the moon adds (LIT, measured across the line in spad.jpg), and that tone runs out in a ragged edge 60-130 u wide. tools/patch_yard.py lays it.
  petrol_can_m0 / _m1.vmat     were F_TRANSLUCENT with an alpha of 255: cans further back were drawn through nearer ones and seemed to stand inside each other. Now opaque.
  petrol_can_c0 / _c4_tw.png   War Office can: dark, worn brown-green in place of signal red; the brass is dulled. New texture names, the old ones stay.
Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, os, re, shutil, sys
import numpy as np
from PIL import Image, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
from p_craters import VMAT, fbm              # noqa: E402
YARD = 'materials/tw/yard'; MATS = {k: YARD + '/tw_yard_mud_%s.vmat' % k for k in ('ct', 't')}; CAN = 'materials/models/tw/ext/petrol_can/'
W, H = 380., 860.; TW, TH = 1024, 2048       # the sheet in units (x, y) and in pixels
CX, CY = 5670., 10.                          # its middle on the CT side; the T side's sheet lies at the same place moved along x (the line has the same shape there: moonlight falls in through the mouth, shade is behind it)
SHIFT = -11524.
LINE = [(5762, -328), (5676, -272), (5588, 120), (5676, 392), (5762, 332)]      # the hangar's outline thrown on the ground by the moon (angles 55 145). In spad.jpg the line lies 0 to 7 u off this one
OFF = dict(ct=(-7.5, 4.5), t=(18., 0.))        # where the pictures show it: hangar_t.jpg has it 18 u nearer to the mouth (the light comes in under the inner edge of the front arch)
GROUND = np.array([.095, .062, .035])        # the ground's own mean colour, linear (tools/build_step36.py: mud .098 .061 .034, dirt .100 .064 .037, grass .084 .070 .037)
# shade / moonlight 3 to 12 u beside the line, red green blue, by y along the mouth (spad.jpg, hangar_t.jpg; the lamp inside makes it weaker in the middle). The moonlit side's mud is that much darker and browner, so both
# sides come out alike. CT beyond y 120 and T below y -100 are not in any picture: taken from the other end
LIT = dict(ct=((-328, .830, .710, .550), (-272, .850, .730, .560), (-180, .950, .840, .670), (150, .950, .840, .670), (392, .870, .750, .570)), t=((-328, .920, .830, .610), (-100, 1.08, 1.00, .700), (60, 1.03, .950, .700), (170, .760, .690, .620), (392, .710, .660, .620)))
RUTS = (-188, -150, -112, 122, 160, 198)     # wheels and tail skid of the two machines, along x


def resize(a): return np.asarray(Image.fromarray(a.astype(np.float32), 'F').resize((TW, TH), Image.BICUBIC))


def field(seed, base, octv=5):
    """noise with the same grain along x and y on the oblong sheet"""
    return resize(fbm(seed, oct=octv, base=base, size=1024)[:, :int(1024 * W / H)])


def smooth(a, lo, hi): a = np.clip((a - lo) / (hi - lo), 0, 1); return a * a * (3 - 2 * a)


def yard(side):
    y, x = np.mgrid[0:TH, 0:TW].astype(np.float32); X = CX - W / 2 + (x + .5) / TW * W; Y = CY + H / 2 - (y + .5) / TH * H; k0 = 910 if side == 'ct' else 950
    n = [field(k0 + k, b) for k, b in enumerate((6, 12, 30, 70, 230))]; n = [(a - a.mean()) / a.std() for a in n]; n.append(np.random.RandomState(k0 + 9).randn(TH, TW).astype(np.float32)); L = [(a + OFF[side][0], b + OFF[side][1]) for a, b in LINE]
    def signed(wx, wy):
        """how far inside the outline (towards the hangar) a point lies; negative = towards the field"""
        d = np.full(X.shape, 1e9, np.float32); inn = np.zeros(X.shape, bool); P = L + [(6300, 332), (6300, -328)]
        for (ax, ay), (bx, by) in zip(L, L[1:]): t = np.clip(((wx - ax) * (bx - ax) + (wy - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2), 0, 1); d = np.minimum(d, np.hypot(wx - ax - t * (bx - ax), wy - ay - t * (by - ay)))
        for (ax, ay), (bx, by) in zip(P, P[1:] + P[:1]):
            if ay != by: inn ^= ((ay > wy) != (by > wy)) & (wx < (bx - ax) * (wy - ay) / (by - ay) + ax)
        return np.where(inn, d, -d)
    d = signed(X + 2.5 * n[2], Y + 2.5 * n[3]); far = signed(X + 13 * n[0] + 7 * n[2], Y + 13 * n[1] + 6 * n[3])      # d: close to the true line, a little frayed; far: ragged, for the outer edges
    lit, wide = (-d, -far) if side == 'ct' else (d, far)                                                              # distance into the moonlight: outside at the CT hangar, inside at the T hangar
    m = np.where(wide > 0, 1 - smooth(wide, 42 + 16 * n[1], 104 + 14 * n[1]), 1 - smooth(-wide, 16 + 12 * n[1], 74 + 18 * n[0])); m = np.clip(m * (.86 + .06 * n[3] + .06 * n[4]), 0, .97)      # the ground's own stones and leaves show through a little
    rut = np.zeros_like(X)
    for k, r in enumerate(RUTS): c = r + 5 * n[0][:, :1].mean() + 4 * np.sin(X / 61 + k * 1.7) + 1.5 * n[2]; rut = np.maximum(rut, np.exp(-((Y - c) / (3.0 if k % 3 == 1 else 4.6)) ** 2) * np.clip(.75 + .35 * n[1], 0, 1))
    m = np.maximum(m, rut * .55); edge = np.minimum(np.minimum(X - (CX - W / 2), CX + W / 2 - X), np.minimum(Y - (CY - H / 2), CY + H / 2 - Y)); m = m * np.clip((edge - 3 + 7 * n[2] * np.clip(edge / 20, 0, 1)) / 32, 0, 1)
    # colour: the ground's own mean with clods and wet spots of its own, the ruts darker; on the moonlit side less by LIT, most at the line and none 110 u away
    t = smooth(lit, -3.5, 3.5) * (1 - smooth(wide, 34 + 14 * n[1], 112 + 16 * n[0])); q = np.array(LIT[side]); tone = 1 - (1 - np.stack([np.interp(Y, q[:, 0], q[:, i]) for i in (1, 2, 3)], -1)) * t[..., None]; v = np.exp(.03 * n[1] + .15 * n[2] + .20 * n[3] + .24 * n[4] + .10 * n[5]); v = v / v.mean() * (1 - .30 * rut)
    tone = np.clip(1 - (1 - tone) / np.maximum(m, .3)[..., None], .15, 1.15)      # the ground showing through is not darkened, so the mud over it is that much darker
    c = GROUND * tone * v[..., None]; c = np.where(c <= .0031308, c * 12.92, 1.055 * np.clip(c, 1e-9, 1) ** (1 / 2.4) - .055)
    return Image.fromarray((np.clip(c, 0, 1) * 255).round().astype('u1'), 'RGB'), Image.fromarray((np.clip(m, 0, 1) * 255).astype('u1'), 'L').filter(ImageFilter.GaussianBlur(.8))


def paint(p, tone, sat):
    """the texture's light and shade in another paint; scratches and rust keep some of their own colour. tone = linear mean"""
    a = np.asarray(Image.open(p).convert('RGB'), 'f4') / 255; l = np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4); g = l @ np.array([.2126, .7152, .0722], 'f4'); g = np.clip(g / g.mean(), .25, 2.2)[..., None]
    o = g * np.array(tone, 'f4') * (1 - sat) + l / l.mean((0, 1)) * np.array(tone, 'f4') * sat; h, w = o.shape[:2]
    n = np.asarray(Image.fromarray(fbm(77, oct=6, base=5, size=1024)).resize((w, h)), 'f4'); n = (n - n.mean()) / n.std(); dirt = np.clip(.18 + .22 * n, 0, .6)[..., None]; o = o * (1 - dirt) + np.array([.060, .043, .027], 'f4') * dirt
    return Image.fromarray((np.clip(np.where(o <= .0031308, o * 12.92, 1.055 * np.clip(o, 1e-9, 1) ** (1 / 2.4) - .055), 0, 1) * 255).round().astype('u1'))


def opaque(t, colour):
    """the can's own vmat text without the translucency and with the new colour; anything unexpected stops the build"""
    for pat, new in ((r'\n\tF_TRANSLUCENT 1(?=\r?\n)', ''), (r'\n\tTextureTranslucency "[^"]*"(?=\r?\n)', ''), (r'TextureColor "[^"]*"', 'TextureColor "%s"' % colour)):
        t, k = re.subn(pat, new, t)
        if k != 1: sys.exit('build_step34: %r found %d times in a can material, expected 1: nothing written' % (pat, k))
    return t.replace('(converted from glTF)', '(converted from glTF; opaque, tools/build_step34.py)')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--cans', default=os.environ.get('TW_CONTENT', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/content/csgo_addons/mg_trenchwarfare')); ap.add_argument('--out', default=os.path.join(PROJ, 'out')); a = ap.parse_args()
    src = lambda n: next((p for p in (os.path.join(r, *(CAN + n).split('/')) for r in (a.cans, os.path.join(PROJ, 'out', 'addon'))) if os.path.isfile(p)), None) or sys.exit('build_step34: %s not found: nothing written' % n)
    # a second run reads the vmats this script made: they are kept as they are
    T = {}
    for k, c in ((0, 0), (1, 4)):
        t = open(src('petrol_can_m%d.vmat' % k), encoding='utf-8', newline='').read(); T['petrol_can_m%d.vmat' % k] = t if 'tools/build_step34.py' in t else opaque(t, CAN + 'petrol_can_c%d_tw.png' % c)
    I = {'petrol_can_c0_tw.png': paint(src('petrol_can_c0.png'), (.175, .138, .080), .10), 'petrol_can_c4_tw.png': paint(src('petrol_can_c4.png'), (.210, .160, .085), .35)}
    S = {k: yard(k) for k in MATS}; root = os.path.join(a.out, 'step34', 'addon'); shutil.rmtree(root, ignore_errors=True); L = []
    def put(rel, w):
        for r in (root, os.path.join(a.out, 'addon')): p = os.path.join(r, *rel.split('/')); os.makedirs(os.path.dirname(p), exist_ok=True); w(p)
        L.append('%s <- out/step34/addon/%s' % (rel, rel))
    text = lambda s: (lambda p: open(p, 'w', encoding='utf-8', newline='').write(s))
    for n, i in I.items(): put(CAN + n, i.save)
    for n, t in T.items(): put(CAN + n, text(t))
    for k, (ci, mi) in S.items():
        n = 'tw_yard_mud_' + k; put('%s/%s.png' % (YARD, n), ci.save); put('%s/%s_mask.png' % (YARD, n), mi.save)
        put(MATS[k], text((VMAT % dict(name=n, rel=YARD, b=1.0)).replace('shell-hole scorch overlay (procedural, generated by tools/p_craters.py', 'churned mud at the hangar mouths (procedural, generated by tools/build_step34.py')))
    open(os.path.join(a.out, 'step34', 'deploy_files.txt'), 'w', encoding='utf-8', newline='\n').write('# 23 Dec 2026: hangar yard mud, opaque dark petrol cans; tools/build_step34.py. Force-compile the four vmats\n' + '\n'.join(L) + '\n')
    print('build_step34: %d files; two yard sheets %dx%d px on %.0fx%.0f u, covering %s %% of it' % (len(L), TW, TH, W, H, ' and '.join('%.0f' % (np.asarray(m, float).mean() / 2.55) for _, m in S.values())))


if __name__ == '__main__': main()
