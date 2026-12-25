"""The sheets of the loading screens and Workshop pictures: each function lays its sheets on a picture of the map (slides_monsoon.py)."""
import sys
from .hudkit import *; from . import glyphs as GL
SIGN = (52, 57, 46); PAPER = (212, 197, 158); INK_ = (27, 23, 18); REDT = (128, 28, 18)
def lay(im, m, x, y, sh=16, a=.6): p = m.image(0); q = Image.new('RGBA', (m.w+80, m.h+80)); s = Image.new('L', q.size); s.paste(p.getchannel('A'), (40+sh//3, 40+sh//2)); s = Image.fromarray((cv2.GaussianBlur(np.asarray(s), (0, 0), sh*.6)*a).astype(np.uint8)); im.paste((8, 8, 5), (x-40, y-40), s.convert('L')); im.paste(p, (x, y), p)
def goth(m, t, x, y, s, col, al='l', tr=1.5, kind='paint'): ink(m, gmask(m.w, m.h, t, x, y, s, al, tr), col, kind, 3, .96, .4 if s > 26 else .12); return sum(ImageFont.truetype(GOTH, s*4).getlength(c)/4 for c in t)+tr*(len(t)-1)
def head(m, t, x, y, cap, col, al='l', kind='paint', width=0, wear=.8, tr=8, seed=3):
    p, wd = TS.line(t, tr); 
    if width: cap = width/(wd/1000.)
    k = mask(p, m.w, m.h, cap/1000., x-dict(l=0, m=.5, r=1)[al]*wd*cap/1000., y); ink(m, k, col, kind, seed, .97, wear); return cap
def sign(m, line, x, y, cap, col, kind='paint', al='l', wear=.7, w=46): p, wd = GL.mark(line, w); ink(m, mask(p, m.w, m.h, cap/1000., x-dict(l=0, m=.5, r=1)[al]*wd*cap/1000., y), col, kind, 5, .97, wear); return wd*cap/1000.
def wraptype(m, t, x, y, size, w, col=INK_, lead=1.27, seed=1):
    f = ImageFont.truetype(TYPE, size*4); ln = ''
    for wd in t.split(' '):
        if ln and f.getlength(ln+' '+wd)/4 > w: typed(m, ln, x, y, size, col, seed=seed); y += size*lead; ln = wd
        else: ln = (ln+' '+wd).strip()
    typed(m, ln, x, y, size, col, seed=seed); return y+size*lead
def num(m, n, x, y, r, col=INK_): k = disc(m, x, y, r)*(1-setmask(m, str(n), x, y+r*.56, r*1.12, 'm', clean=True)[0]); ink(m, k, col, 'press', 6, .95)
def rubber(im, t, x, y, cap, rot, col=(150, 34, 24), pad=16):
    p, wd = TS.line(t, 30); w = int(wd*cap/1000)+2*pad+16; h = int(cap+2*pad+12); b = Mat(w, h); b.kind = 'paper'; b.rgb[:] = 255; b.z = white(h, w, 5, .8); k = np.maximum(mask(p, w, h, cap/1000., pad+8, h-pad-6), box(b, 5, 5, w-5, h-5, 4)); ink(b, k, (0, 0, 0), 'press', 8, .86, 1.7); a = Image.fromarray((255-b.rgb[..., 0]).clip(0, 255).astype(np.uint8)).rotate(rot, expand=True, resample=Image.BICUBIC); im.paste(col, (int(x-a.width/2), int(y-a.height/2)), a)
def rule(m, x0, x1, y, t, col, kind): ink(m, bar(m, x0, y, x1, y+t), col, kind, 4, .92)
# ---------------------------------------------------------------- monsoon
# a map's name, year and line: change a name here only, then run brand.py (COLDFRONT is a working name)
NAMES = {'trench': ('TRENCH', '1917'), 'monsoon': ('MONSOON', '1968'), 'coldfront': ('COLDFRONT', '1987')}; LINES = {'master': 'step', 'trench': 'trench', 'monsoon': 'river', 'coldfront': 'teeth'}
def map_title(k, name=None, clean=True, thumb=False):
    """the 'map title' arrangement: the map's name large, a rule, WARFARE left and the year right at .43 of its height (.56 and a heavier
    line on a thumbnail).  Returns (name, rest) as paths and the whole height for a name 1000 high; baseline of the last line at 0"""
    n, y = NAMES[k]; s = .56 if thumb else .43; q, a = TS.line(name or n, 8, clean=clean); b = geo.bounds(q); x0, x1 = b[0], b[2]; m, _ = GL.mark(LINES[k], 86 if thumb else 58); r, _ = TS.line(y, 22, clean=clean); mb, rb = geo.bounds(m), geo.bounds(r); g = s*1000+118
    return geo.xf(q, f=g+118), geo.union(geo.rect(x0, g, x1, g+36), geo.xf(m, a=s, d=s, e=x0-mb[0]*s), geo.xf(r, a=s, d=s, e=x1-rb[2]*s)), g+1118
def put_title(m, k, x, y, w, c1, c2, kind, name=None, wear=.8, thumb=False):
    """map_title() on a material, never stretched: x, y = top left, w = width.  Returns the last baseline"""
    p, q, h = map_title(k, name, thumb=thumb); b = geo.bounds(p); s = w/(b[2]-b[0]); base = y+h*s
    for i, (g, c) in enumerate(((p, c1), (q, c2))): ink(m, mask(g, m.w, m.h, s, x-b[0]*s, base), c, kind, 3+i, .98, wear)
    return base
def title_h(k, w, name=None, thumb=False): p, _, h = map_title(k, name, thumb=thumb); b = geo.bounds(p); return h*w/(b[2]-b[0])
def grease(im, pts_, col, w=10, seed=1, head=True):
    """a grease-pencil arrow: the pressure changes, the wax skips on the grain, the head is two strokes of the hand"""
    from scipy.interpolate import CubicSpline
    P = np.array(pts_, float); W, H = im.size; t = np.linspace(0, 1, len(P)); f = np.linspace(0, 1, 260); X, Y = CubicSpline(t, P[:, 0])(f), CubicSpline(t, P[:, 1])(f); rng = np.random.default_rng(seed); k = np.zeros((H, W), np.float32)
    def stroke(xs, ys, ws):
        for i in range(len(xs)-1): cv2.line(k, (int(xs[i]*16), int(ys[i]*16)), (int(xs[i+1]*16), int(ys[i+1]*16)), 1., max(1, int(round(ws[i]))), cv2.LINE_AA, 4)
    wv = w*(1+.26*np.sin(f*9+seed)+.14*np.sin(f*23+2*seed)); wv[:12] *= np.linspace(.55, 1, 12); stroke(X, Y, wv)
    if head:
        a = math.atan2(Y[-1]-Y[-9], X[-1]-X[-9])
        for d, l in ((2.55, 4.6), (-2.48, 5.1)): q = np.linspace(0, 1, 14); stroke(X[-1]+math.cos(a+d)*w*l*q+math.cos(a)*w*.6*(1-q), Y[-1]+math.sin(a+d)*w*l*q+math.sin(a)*w*.6*(1-q)+np.sin(q*3)*1.5, w*(1.1-.35*q))
    n = white(H, W, seed+40, .9)*.6+white(H, W, seed+41, 2.4)*.7; k = G_(k, .6)*np.clip(1.02-st(.75, 1.7, n)*.75, 0, 1)*.88; a = np.asarray(im.convert('RGB'), np.float32); im.paste(Image.fromarray((a*(1-k[..., None])+np.array(col, np.float32)*k[..., None]).clip(0, 255).astype(np.uint8))); return im
BLUE_, RED_, YEL_ = (58, 88, 158), (172, 52, 40), (222, 172, 96)
def m_title(w=870, facts='CONQUEST    5 FLAGS    500 TICKETS A SIDE    20-MINUTE ROUNDS', name='MONSOON VALLEY'):
    h = int(32+title_h('monsoon', w-108, name)+62); m = steel(w, h, 22, SIGN, inset=3, r=8, chips=.62, rust=1.0, rim=7, bolts=((21, 21), (w-21, 21), (21, h-21), (w-21, h-21)))
    y = put_title(m, 'monsoon', 54, 32, w-108, CREAM, AMBER, 'spray', name); goth(m, facts, 54, y+37, 18, (214, 204, 166), 'l', 1.4); return m
def steps_of(prep, w0, w1, cap, mx, tk, death, fl, rmin): return [('PREP', '%d s|MOUSE1 / 2: class|R: deploy point' % prep), ('WAVES', 'Respawn|every %d-%d s' % (w0, w1)), ('CAPTURE', '%d s in the ring|Up to %d: faster|One man is enough|More men win it' % (cap, mx)), ('TICKETS', '%d a side|%d a death|Hold %d: they bleed|%d minutes' % (tk, death, fl, rmin))]
STEPS = steps_of(15, 4, 10, 15, 3, 500, 1, 3, 20)
def m_steps(steps=STEPS, w=1100, h=308, title='HOW A ROUND RUNS'):
    m = paper(w, h, 41, (218, 206, 170), inset=5, rough=1.3, age=.7); head(m, title, 40, 56, 26, INK_, kind='press'); rule(m, 36, w-36, 68, 3, INK_, 'press'); rule(m, 36, w-36, 74, 1.2, INK_, 'press'); cw = (w-72)/4
    for i, (n, t) in enumerate(steps):
        x = 38+i*cw
        if i: ink(m, bar(m, x-10, 92, x-8.8, h-26), INK_, 'press', 4, .55)
        num(m, i+1, x+17, 112, 17); head(m, n, x+44, 125, 27, OXRED, kind='press'); [typed(m, l, x+2, 172+31*q, 24, INK_, seed=i+q) for q, l in enumerate(t.split('|'))]
    return m
def halo(im, t, x, y, s, col=(24, 24, 20)):
    k = gmask(im.width, im.height, t, x, y, s, 'm', s*.12); a = np.asarray(im.convert('RGB'), np.float32); g = np.clip(G_(k, 3)*2.2, 0, 1)[..., None]*.75; a = a*(1-g)+np.array((214, 204, 160), np.float32)*g; k = k[..., None]*.92; im.paste(Image.fromarray((a*(1-k)+np.array(col, np.float32)*k).clip(0, 255).astype(np.uint8)))
def monsoon_round(im, facts=None, steps=STEPS): lay(im, m_title(**(dict(facts=facts) if facts else {})), 254, 112); lay(im, m_steps(steps), 254, 628); return im
def on_table(im, box=(262, 34, 1310, 1046)):
    """the overview as a print on a canvas table: cream border, less green, lamp light that never falls to black"""
    x0, y0, x1, y1 = box; W, H = im.size; a = np.asarray(im.crop(box).convert('RGB'), np.float32)/255; g = a.mean(2, keepdims=True); a = (g+(a-g)*.68)**.86*np.array([1.04, .99, .86])+np.array([.055, .048, .03]); a *= 1+white(y1-y0, x1-x0, 5, 1.0)[..., None]*.018
    t = canvas(W, H, 91, (74, 66, 47), inset=0, p=3.4, stitch=0, fade=.6); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); r = np.hypot((xx-800)/(W*.60), (yy-H*.46)/(H*.86)); o = t.rgb*np.clip(1.12-.62*r**1.7, .34, 1.1)[..., None]*np.array([1., .97, .9]); s = np.zeros((H, W), np.float32); s[y0+6:y1+34, x0-6:x1+36] = 1; o *= (1-G_(s, 14)*.62)[..., None]
    o[y0-15:y1+15, x0-15:x1+15] = np.array((206, 194, 158), np.float32)*np.clip(1.05-.40*r[y0-15:y1+15, x0-15:x1+15, None]**1.7, .4, 1); o[y0-3:y1+3, x0-3:x1+3] = (34, 32, 26); o[y0:y1, x0:x1] = a*255; return Image.fromarray(o.clip(0, 255).astype(np.uint8))
def monsoon_overview(im):
    im = on_table(im)
    m = steel(534, 140, 23, SIGN, inset=3, r=7, chips=.6, rust=.9, rim=6); head(m, 'THE VALLEY', 34, 94, 66, CREAM); goth(m, 'FROM THE MAP AS BUILT', 34, 121, 16, (206, 196, 156), 'l', 1.6); lay(im, m, 254, 120)
    m = steel(376, 250, 24, (52, 51, 36), inset=3, r=7, chips=.4, rust=.7, rim=6); y = 42
    for k, col, t in (('dash', (236, 214, 150), 'FOOT LINE: RUINED WALLS'), ('box', (150, 146, 130), 'RING WALL, COURTS, TEMPLE'), ('disc', (220, 214, 196), 'FLAGS A - E'), ('ring', CC, 'US FIREBASE'), ('ring', TC, 'PAVN CAMP')):
        q = np.clip(sum(bar(m, 26+i*13, y-2, 34+i*13, y+2) for i in range(3)), 0, 1) if k == 'dash' else bar(m, 26, y-7, 60, y+7) if k == 'box' else arc(m, 43, y, 10, 2.4 if k == 'disc' else 3.6, 0, 360); ink(m, q, col, 'paint', 3); goth(m, t, 78, y+6, 17, CREAM, 'l', .8); y += 35
    goth(m, 'Beyond the foot line: helicopters only', 26, y+4, 15, (190, 182, 148), 'l', .3); lay(im, m, 990, 120); return im
def caption(im, title, sub, x=254, y=790, w=860): 
    m = canvas(w, 174, 27, (44, 36, 25), inset=4, p=2.2, stitch=13, fade=.7); head(m, title, 42, 94, 54, CREAM); typed(m, sub, 44, 134, 26, (238, 230, 204)); lay(im, m, x, y); return im
def monsoon_workshop(im): m = m_title(896, 'CONQUEST   5 FLAGS   SIMULATED HELICOPTERS   GUIDED MISSILES'); lay(im, m, 26, 1080-m.h-6); return im            # right edge 922: clear of CRASH SITE and flag E
def monsoon_thumb(im):
    h = int(46+title_h('monsoon', 932, thumb=True)+64); m = steel(1140, h+30, 25, SIGN, inset=4, r=12, chips=.7, rust=1.1, rim=10, bolts=()); put_title(m, 'monsoon', 104, 46, 932, CREAM, AMBER, 'spray', thumb=True); lay(im, m, -30, 1080-h); return im
