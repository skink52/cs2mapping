"""Materials and ink.  A Mat holds rgb, height, wear and alpha maps, so that lettering chips where the tin chips and prints
where the paper stands proud.  Light comes from the top left everywhere.  Sizes are pixels of the exported picture."""
import os, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
from . import typeset as TS, geo
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TYPE = os.path.join(R, 'fonts', 'WARFAREFieldReport-Regular.otf')
G_ = lambda a, s: cv2.GaussianBlur(np.asarray(a, np.float32), (0, 0), s) if s > .05 else np.asarray(a, np.float32)
cv2.setNumThreads(1)
def st(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def white(h, w, seed, sx=0, sy=None):
    a = np.random.default_rng(seed).normal(0, 1, (h, w)).astype(np.float32); sy = sx if sy is None else sy
    if sx or sy: a = cv2.GaussianBlur(a, (0, 0), sigmaX=max(sx, .01), sigmaY=max(sy, .01)); a /= a.std()+1e-6
    return a
def fbm(h, w, scale, seed, octs=4, ax=1.0, ay=1.0):
    """fractal noise, about -1..1; scale = size in px of the biggest blotch, ax / ay stretch it"""
    o = np.zeros((h, w), np.float32); amp = 1; t = 0
    for k in range(octs):
        cx = max(2, int(w/(scale*ax))+3); cy = max(2, int(h/(scale*ay))+3); a = np.random.default_rng(seed*31+k).normal(0, 1, (cy, cx)).astype(np.float32)
        o += cv2.resize(a, (int(cx*scale*ax)+2, int(cy*scale*ay)+2), interpolation=cv2.INTER_CUBIC)[:h, :w]*amp if int(cy*scale*ay)+2 >= h and int(cx*scale*ax)+2 >= w else 0
        t += amp; amp *= .55; scale = max(scale/2, 1.5)
    return o/t/1.1
class Mat:
    def __init__(s, w, h): s.w, s.h = w, h; s.rgb = np.zeros((h, w, 3), np.float32); s.z = np.zeros((h, w), np.float32); s.wear = np.zeros((h, w), np.float32); s.a = np.ones((h, w), np.float32); s.kind = ''
    def mul(s, m): s.rgb *= m[..., None]; return s
    def mix(s, col, m): s.rgb += (np.array(col, np.float32)-s.rgb)*m[..., None]; return s
    def light(s, z=None, k=1.0, sm=.6):
        z = G_(s.z if z is None else z, sm); gx = cv2.Sobel(z, cv2.CV_32F, 1, 0, ksize=3)/8; gy = cv2.Sobel(z, cv2.CV_32F, 0, 1, ksize=3)/8
        s.rgb *= (1+np.clip((gx*.7+gy)*k, -.55, .75))[..., None]; return s
    def edge(s, inset, r, rough, seed, corners=0):
        """plate outline: rounded box with an uneven edge; returns the inside distance"""
        yy, xx = np.mgrid[0:s.h, 0:s.w].astype(np.float32); hx, hy = s.w/2-inset, s.h/2-inset
        q = np.abs(xx+.5-s.w/2)-hx+r; p = np.abs(yy+.5-s.h/2)-hy+r
        d = -(np.hypot(np.maximum(q, 0), np.maximum(p, 0))+np.minimum(np.maximum(q, p), 0)-r)
        d = d+fbm(s.h, s.w, 46, seed, 4)*rough+white(s.h, s.w, seed+9, 1.6)*rough*.16
        if corners: d = np.minimum(d, d-corners*np.clip(fbm(s.h, s.w, 70, seed+4, 3)-.35, 0, 1)*st(90, 0, np.hypot(np.minimum(xx, s.w-xx), np.minimum(yy, s.h-yy))))
        s.a = np.clip(d+.5, 0, 1); return d
    def thin(s, a=.82, keep=9):
        """a fight plate: the middle lets some of the world through, the rim stays solid"""
        d = cv2.distanceTransform((np.pad(s.a, 1) > .5).astype(np.uint8), cv2.DIST_L2, 5)[1:-1, 1:-1]; s.a = s.a*(a+(1-a)*st(keep+3, keep-3, d)); return s
    def arris(s, d, k=1.0, w=2.6):
        """the lit top and left edge, the dark lower lip"""
        g = G_(d, 1.2); gx = cv2.Sobel(g, cv2.CV_32F, 1, 0, ksize=3)/8; gy = cv2.Sobel(g, cv2.CV_32F, 0, 1, ksize=3)/8; l = gx*.6+gy; b = st(w+1.4, w-1, d)*st(-.5, .6, d); s.mix((196, 194, 168), np.clip(l, 0, 1)*b*.62*k); s.mix((8, 8, 6), np.clip(-l, 0, 1)*b*.7*k); return s
    def image(s, shadow=0, sh_a=.55):
        a = s.a; rgb = np.clip(s.rgb, 0, 255)
        if shadow:
            b = G_(np.roll(np.roll(a, int(shadow*.35), 1), int(shadow*.6), 0), shadow*.5)*sh_a; oa = a+b*(1-a); rgb = rgb*(a/np.maximum(oa, 1e-4))[..., None]; a = oa
        return Image.fromarray(np.dstack([rgb, a*255]).round().clip(0, 255).astype(np.uint8), 'RGBA')
# ---------------------------------------------------------------- materials
def paper(w, h, seed=1, tone=(214, 198, 158), inset=5, rough=1.4, folds=(), age=1.0, corners=0):
    m = Mat(w, h); m.kind = 'paper'; d = m.edge(inset, 3, rough, seed, corners); m.rgb[:] = tone
    f = white(h, w, seed+1, .7, .6)*.6+white(h, w, seed+2, 3.4, .8)*.5+white(h, w, seed+3, .8, 3.0)*.4; m.z = f*.9
    m.mul(1+fbm(h, w, 240, seed+4, 5)*.06*age+f*.012); m.mix((150, 112, 62), np.clip(fbm(h, w, 120, seed+5, 5)-.42, 0, 1)*.55*age); m.mix((120, 86, 48), st(34, 0, d)*.42*age); m.mix((92, 62, 34), st(7, 0, d)*.4*age)
    sp = white(h, w, seed+6, 1.1); m.mix((112, 78, 44), st(3.5, 4.3, sp)*.6)
    for ax, t in folds:
        c = np.arange(w if ax == 'x' else h, dtype=np.float32)-t*(w if ax == 'x' else h); wob = fbm(h, w, 90, seed+11, 3)*1.4
        c = (c[None, :] if ax == 'x' else c[:, None])+wob; m.mul(1-.20*np.exp(-(c/1.3)**2)+.10*np.exp(-((c-3)/2.2)**2)-.05*np.exp(-(c/16)**2)); m.wear = np.maximum(m.wear, np.exp(-(c/1.6)**2)*np.clip(.62+fbm(h, w, 14, seed+12, 2)*.6, 0, 1))
    return m.light(k=.045)
def canvas(w, h, seed=1, tone=(72, 74, 48), inset=5, p=3.2, stitch=0, fade=1.0, thread=(150, 142, 104)):
    m = Mat(w, h); m.kind = 'canvas'; d = m.edge(inset, 7, 1.7, seed); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    xx = xx+fbm(h, w, 60, seed+1, 3)*1.6; yy = yy+fbm(h, w, 60, seed+2, 3)*1.6; ix, iy = np.floor(xx/p), np.floor(yy/p); u, v = xx/p-ix-.5, yy/p-iy-.5
    o = ((ix+iy) % 2 == 0); z = np.where(o, 1-2.6*v*v-.8*u*u, .92-2.6*u*u-.8*v*v); th = white(h, w, seed+3, 9, .5)*o+white(h, w, seed+4, .5, 9)*~o; m.z = z*2.2+th*.25; m.rgb[:] = tone
    m.mul(.70+.42*z+th*.045+fbm(h, w, 260, seed+5, 5)*.10); m.mix((168, 160, 120), np.clip(fbm(h, w, 150, seed+6, 5, 1.6, .8)-.25, 0, 1)*.30*fade*np.clip(z, 0, 1)); m.mix((26, 24, 16), np.clip(fbm(h, w, 190, seed+7, 5)-.30, 0, 1)*.55)
    pill = np.exp(-((d-(stitch-5 if stitch else 7))/6)**2); m.z += st(0, 9, d)*7+G_(pill, 2)*2; m.mix((14, 14, 9), st(8, 0, d)*.5)
    if stitch:
        per = np.where(np.minimum(xx, w-xx) < np.minimum(yy, h-yy), yy, xx) % 15; on = st(1.0, 2.6, per)*st(12.6, 10.6, per)
        for off in (stitch, stitch+9):
            l = np.exp(-((d-off)/1.5)**2)*on; m.mul(1-.5*np.exp(-((d-off-1.6)/2.4)**2)*on); m.mix(thread, np.clip(l*1.2, 0, 1)); m.z += l*2.5
    m.wear = np.clip(fbm(h, w, 40, seed+8, 5)*.5-.12, 0, 1)*st(-.2, .7, z)*.5; m.light(k=.12); return m.arris(d, .55, 2.2)
def steel(w, h, seed=1, tone=(70, 76, 50), inset=5, r=9, chips=1.0, rust=1.0, bolts=(), rim=9, scratch=1.0):
    m = Mat(w, h); m.kind = 'steel'; d = m.edge(inset, r, .5, seed); m.rgb[:] = tone
    m.mul(1+fbm(h, w, 300, seed+1, 5)*.10+white(h, w, seed+2, 1.2)*.018); m.mix((142, 140, 104), np.clip(fbm(h, w, 200, seed+3, 5, 1, 1.5)-.2, 0, 1)*.22)
    e = np.exp(-d/9.); n = fbm(h, w, 26, seed+4, 5)+white(h, w, seed+5, 1.0)*.10
    c = st(.60, .66, n*.62+e*.62*chips-.10+.10*fbm(h, w, 160, seed+6, 3)); halo = st(.50, .66, G_(n, 1.2)*.62+e*.62*chips-.10+.10*fbm(h, w, 160, seed+6, 3))
    m.mix((104, 58, 30), halo*.62*rust); run = cv2.blur(halo, (1, 61), anchor=(0, 60))*np.clip(.5+fbm(h, w, 12, seed+7, 3, .5, 6), 0, 1); m.mix((96, 56, 30), np.clip(run*.7*rust, 0, .5))
    m.mix((74, 72, 68), c*.92); m.mix((158, 156, 148), c*st(.4, 1.6, white(h, w, seed+8, 5, .7))*.5); m.wear = np.clip(c+halo*.25, 0, 1); m.z -= c*1.6
    rng = np.random.default_rng(seed+9); s_ = np.zeros((h, w), np.float32)
    for _ in range(int(w*h/22000*scratch)):
        x, y = rng.uniform(0, w), rng.uniform(0, h); a = rng.normal(.25, .5); l = rng.exponential(60)+14; cv2.line(s_, (int(x*8), int(y*8)), (int((x+l*np.cos(a))*8), int((y+l*np.sin(a))*8)), float(rng.uniform(.25, .8)), 1, cv2.LINE_AA, 3)
    m.mix((150, 150, 132), s_*.34); m.wear = np.maximum(m.wear, s_*.5)
    if rim: m.z += st(0, 5, d)*8-np.exp(-((d-rim-3)/3.2)**2)*4.5
    m.mix((16, 16, 12), np.exp(-((d-rim-3)/3.5)**2)*.34 if rim else np.zeros((h, w), np.float32))
    for x, y in bolts:
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); q = np.hypot(xx-x, yy-y); m.mul(1-.55*np.exp(-((q-9)/2.6)**2)); b = st(8.6, 7.2, q); m.mix((92, 92, 74), b*.8); m.z += np.where(q < 8.5, np.sqrt(np.maximum(72-q*q, 0)), 0)*1.0; sl = b*st(1.7, .8, np.abs((xx-x)*.5+(yy-y)*.86)); m.mix((22, 20, 16), sl*.9)
    m.light(k=.13); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); m.mul(1.09-.17*np.clip((xx/w*.45+yy/h*.8), 0, 1)); return m.arris(d)
def wood(w, h, seed=1, tone=(58, 42, 28), inset=5, plank=0, nails=True, rough=1.2, edge=1.0):
    m = Mat(w, h); m.kind = 'wood'; d = m.edge(inset, 4, rough, seed, 0); yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); plank = plank or h; k = np.floor((yy-2)/plank)
    y = yy+k*517.; wp = fbm(h, w, 200, seed+1, 4, 2.6, .5)*11+np.sin(xx/310+k*2.1)*5; g = np.sin((y+wp)/3.1+fbm(h, w, 60, seed+2, 3, 5, .4)*2.6)*.5+.5; f = white(h, w, seed+3, 26, .55)
    m.rgb[:] = tone; m.mul((.74+.30*g**1.6+f*.055)*(1+fbm(h, w, 300, seed+4, 4, 2, .7)*.16)*(1+.07*np.sin(k*4.7))); m.z = g*1.1+f*.5; pore = st(1.5, 2.4, white(h, w, seed+5, 14, .6)); m.mul(1-pore*.45); m.z -= pore
    if plank < h:
        t = np.minimum((yy-2) % plank, plank-(yy-2) % plank); m.mul(1-.88*np.exp(-(t/2.0)**2)); m.z += st(0, 5, t)*3.5
    m.mix((126, 100, 70), np.clip(np.exp(-d/5)*.9*edge*(.6+fbm(h, w, 24, seed+6, 3)), 0, .6)); m.z += st(0, 7, d)*6; m.wear = np.clip(pore*.7+np.clip(fbm(h, w, 34, seed+7, 5, 5, .6)-.35, 0, 1)*.8, 0, 1)
    if nails and plank:
        for i in range(max(1, h//plank)):
            for x in (24, w-24):
                yc = i*plank+plank/2+2; q = np.hypot(xx-x, yy-yc); m.mix((22, 18, 14), np.exp(-(q/7.5)**4)*.75); b = st(5.4, 4.2, q); m.mix((104, 96, 84), b); m.z += b*2.4; m.mix((58, 30, 16), np.exp(-(((xx-x)/3)**2))*st(0, 8, yy-yc)*st(34, 6, yy-yc)*.35)
    return m.light(k=.15)
# ---------------------------------------------------------------- lettering
def mask(p, w, h, s, ox, oy, ss=4): return geo.raster(p, w, h, s, ox, oy, ss)
def setmask(m, text, x, y, cap, align='l', track=0, sx=1.0, amt=1.0, clean=False, want=82, p=None, width=None):
    """mask of a line in WARFARE Display: y = baseline, cap = height of the capitals in px"""
    if p is None: p, wd = TS.line(text, track, amt, clean, want)
    else: p, wd = p, width
    s = cap/1000.; p = geo.xf(p, a=sx); X = x-(dict(l=0, m=.5, r=1)[align])*wd*sx*s; return mask(p, m.w, m.h, s, X, y), wd*sx*s
def ink(m, k, col, kind='press', seed=1, den=.95, wear=1.0):
    """lay colour through mask k.
    press: wood letter on paper, the ink squeezed darker to the rim, grain and thin spots inside; paint: brushed or stencilled
    paint that chips with the ground; spray: a stencil held a little off the plate; type: a ribbon"""
    h, w = k.shape; inside = cv2.distanceTransform((k > .5).astype(np.uint8), cv2.DIST_L2, 5)
    if kind == 'press':
        rim = np.exp(-((inside-2.0)/1.7)**2); gr = white(h, w, seed+1, .7, 20); mott = fbm(h, w, 30, seed+2, 4)
        a = den*(.90+.13*rim+gr*.022+mott*.05); thin = st(1.25, 2.5, gr*.8+mott*1.3-m.z*.25+(1-rim)*.35-.35); a = a*(1-.62*thin*wear*(1-rim*.7))*(1-m.wear*.8*wear); salt = st(2.3, 3.0, white(h, w, seed+3, .8)-m.z*.18); a *= 1-.55*salt*wear*(1-rim); a = a*k
        a = np.clip(a+.10*G_(k, 1.4)*(1-k), 0, 1)
    elif kind in ('paint', 'spray'):
        s = .7 if kind == 'spray' else .45; e = G_(k, s); a = den*(.95+fbm(h, w, 46, seed+1, 4)*.07+white(h, w, seed+2, 1.1)*.016)*e
        if m.kind == 'canvas': a *= np.clip(.93+.10*np.clip(m.z/2.2, -1, 1), 0, 1)
        a = a*(1-np.clip(m.wear*1.0*wear, 0, .92)); a = np.clip(a, 0, 1)
        if kind == 'spray': a = np.maximum(a, G_(k, 3.2)*.13*np.clip(1+white(h, w, seed+4, .7)*.6, 0, 2)*(1-k))
        lz = G_(k*(1-m.wear), .8)*1.6; m.mix(col, a); return m.light(lz, .10, .4)
    else: a = den*k*np.clip(.90+fbm(h, w, 26, seed+1, 3)*.16+white(h, w, seed+2, .9)*.05-m.z*.03, 0, 1)*(1-m.wear*.5*wear)
    m.mix(col, np.clip(a, 0, 1)); return m
def typed(m, text, x, y, size, col=(38, 32, 26), align='l', den=.98, seed=1, track=0):
    """a line of WARFARE Field Report: y = baseline; every key strikes with its own weight"""
    f = ImageFont.truetype(TYPE, size*4); im = Image.new('L', (int(f.getlength(text))+size*8, size*7)); ImageDraw.Draw(im).text((size*2, size*4), text, 255, f, anchor='ls'); wd = f.getlength(text)/4
    k = np.asarray(im, np.float32)/255; k = cv2.dilate(k, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))) if size < 30 else k             # small type: a fresh ribbon, a quarter pixel heavier each side
    k = cv2.resize(k, (im.width//4, im.height//4), interpolation=cv2.INTER_AREA); X = x-dict(l=0, m=.5, r=1)[align]*wd-size/2; Y = y-size; M = np.float32([[1, 0, X], [0, 1, Y]]); q = cv2.warpAffine(k, M, (m.w, m.h), flags=cv2.INTER_LINEAR)
    rng = np.random.default_rng(seed+len(text)*13); d = np.ones(m.w, np.float32)
    for i in range(len(text)): a = X+size/2+f.getlength(text[:i])/4; b = X+size/2+f.getlength(text[:i+1])/4; d[max(0, int(a)):max(0, int(b)+1)] = rng.uniform(.92, 1.0)
    ink(m, q*d[None, :], col, 'type', seed, den); return wd
def box(m, x0, y0, x1, y1, t=2.0, seed=1, r=0):
    """a ruled frame as a mask, slightly uneven, like brass rule or a brush line"""
    yy, xx = np.mgrid[0:m.h, 0:m.w].astype(np.float32); n = fbm(m.h, m.w, 50, seed, 3)*t*.25; d = np.abs(np.maximum(np.abs(xx+.5-(x0+x1)/2)-(x1-x0)/2, np.abs(yy+.5-(y0+y1)/2)-(y1-y0)/2)+n); return np.clip(t/2-d+.5, 0, 1)
def bar(m, x0, y0, x1, y1): yy, xx = np.mgrid[0:m.h, 0:m.w].astype(np.float32); return np.clip(np.minimum(np.minimum(xx+.5-x0, x1-xx-.5), np.minimum(yy+.5-y0, y1-yy-.5))+.5, 0, 1)
def hexc(s): s = s.lstrip('#'); return tuple(int(s[i:i+2], 16) for i in (0, 2, 4))
