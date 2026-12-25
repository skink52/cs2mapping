"""Shared by both maps' HUD art: colours, tags, discs, rings, bars, word pictures, and the css pass for the native font."""
import os, re, math
from .print import *
CREAM = (232, 221, 186); AMBER = (232, 162, 62); GOOD = (186, 198, 132); BAD = (232, 104, 70); WARN = (238, 92, 62); INKB = (30, 26, 21); OXRED = (146, 36, 24)
TC = (226, 166, 62); CC = (112, 168, 220); GREY = (150, 146, 122)
OD = (50, 55, 45); ODK = (38, 38, 28); CANV = (50, 41, 28)
MAIN = '"Noto Sans JP", "Noto Sans", Stratum2, Arial'; TYPEF = '"Noto Mono", "Noto Sans", Arial'
def blank(w, h, seed=1): m = Mat(w, h); m.kind = 'air'; m.z = white(h, w, seed, 1.2)*.4; m.wear = st(.56, .64, fbm(h, w, 17, seed+1, 5)*.66+white(h, w, seed+5, 1.0)*.05+.10*fbm(h, w, 120, seed+7, 3))*.85; return m
def decal(w, h, k, col, seed=1, kind='paint', wear=.7, shade=4, sh=.8):
    """a painted shape on nothing: colour, worn alpha, and a dark breath behind it so it holds over sky"""
    m = blank(w, h, seed); e = G_(k, .45); a = np.clip(e*(.97+fbm(h, w, 40, seed+2, 4)*.05)*(1-np.clip(m.wear*wear, 0, .9)), 0, 1); m.rgb[:] = col; m.mul(1+fbm(h, w, 34, seed+3, 4)*.07+white(h, w, seed+4, 1.2)*.012); m.light(G_(k, .9)*1.8, .10, .4)
    if shade: b = np.clip(G_(np.roll(k, int(shade*.35), 0), shade)*1.5, 0, 1)*sh; oa = a+b*(1-a); m.rgb *= (a/np.maximum(oa, 1e-4))[..., None]; a = oa
    m.a = a; return m
def word(text, w, h, cap, col, seed=1, wear=.7, amt=.7, minsx=.80, track=22):
    """one fixed string as one picture: centred, never wider than the picture"""
    p, wd = TS.line(text, track, amt); s = cap/1000.; sx = min(1, (w-24)/(wd*s)); 
    if sx < minsx: cap *= sx/minsx; s = cap/1000.; sx = minsx
    k = mask(geo.xf(p, a=sx), w, h, s, (w-wd*s*sx)/2, (h+cap)/2); return decal(w, h, k, col, seed, wear=wear)
def disc(m, cx, cy, r): yy, xx = np.mgrid[0:m.h, 0:m.w].astype(np.float32); return np.clip(r-np.hypot(xx+.5-cx, yy+.5-cy)+.5, 0, 1)
def arc(m, cx, cy, r, t, a0, a1):
    yy, xx = np.mgrid[0:m.h, 0:m.w].astype(np.float32); d = np.hypot(xx+.5-cx, yy+.5-cy); a = np.degrees(np.arctan2(xx+.5-cx, -(yy+.5-cy))) % 360
    return np.clip(t/2-np.abs(d-r)+.5, 0, 1)*(((a-a0) % 360 < (a1-a0)) if a1-a0 < 360 else 1)
def pts(m, P_): k = np.zeros((m.h*4, m.w*4), np.uint8); cv2.fillPoly(k, [np.round(np.array(P_)*4*16).astype(np.int32)], 255, cv2.LINE_AA, 4); return cv2.resize(k, (m.w, m.h), interpolation=cv2.INTER_AREA).astype(np.float32)/255
def star(cx, cy, R_, r, n=5, rot=0): return [(cx+math.sin(math.radians(rot+i*180/n))*(R_ if i % 2 == 0 else r), cy-math.cos(math.radians(rot+i*180/n))*(R_ if i % 2 == 0 else r)) for i in range(2*n)]
def tin(size, r, col, seed, rim=True, dark=.0, chips=1.0):
    """a stamped tin disc in worn paint; returns a Mat with the disc as its alpha"""
    m = steel(size, size, seed, tuple(c*(1-dark) for c in col), inset=0, r=2, rim=0, chips=0, rust=.7, scratch=2.2); c = size/2; yy, xx = np.mgrid[0:size, 0:size].astype(np.float32); d = r-np.hypot(xx+.5-c, yy+.5-c)
    z = st(0, r*.10, d)*6-np.exp(-((d-r*.17)/(r*.05))**2)*4; m.light(z, .20, .6); m.mix((20, 18, 14), np.exp(-((d-r*.20)/(r*.05))**2)*.35); m.mix((150, 146, 132), st(.45, .62, (fbm(size, size, 18, seed+3, 4)*.5+np.exp(-d/3.5)*.62)*(.55+.45*chips)+(chips-1)*.12)*.8); m.arris(d, .8, 2.4); m.a = np.clip(d+.5, 0, 1); return m
def over(m, n, x=0, y=0, op_=1.0):
    """lay Mat n on Mat m (both straight alpha)"""
    x, y = int(x), int(y); a = n.a*op_; s = (slice(y, y+n.h), slice(x, x+n.w)); b = m.a[s]; o = a+b*(1-a); m.rgb[s] = (np.clip(n.rgb, 0, 255)*a[..., None]+m.rgb[s]*(b*(1-a))[..., None])/np.maximum(o, 1e-4)[..., None]; m.a[s] = o; return m
def halo_(m, r=3, k=.85): b = np.clip(G_(m.a, r)*1.7, 0, 1)*k; o = m.a+b*(1-m.a); m.rgb *= (m.a/np.maximum(o, 1e-4))[..., None]; m.a = o; return m
def sunk(m, x0, y0, x1, y1, dark=.42, seed=3):
    """a pressed well in a plate"""
    k = bar(m, x0, y0, x1, y1); m.mul(1-k*dark); m.light(-G_(k, 1.6)*9, .13, .3); return m
def save(m, D, n, shadow=0): im = m.image(shadow) if isinstance(m, Mat) else m; im.save(os.path.join(D, n+'.png'), optimize=False)
def emblem_mat(team, size, seed=5):
    """the side marks the maps already use, repainted as stamped tin (team marks only, never the brand mark)"""
    c = size/2; r = size*.46
    if team == 't':
        m = tin(size, r, (150, 40, 28), seed); s = pts(m, star(c, c+size*.01, r*.66, r*.27)); ink(m, s, (234, 192, 74), 'paint', seed)
    elif team == 'ct':
        m = tin(size, r, (40, 52, 82), seed); s = pts(m, star(c, c+size*.01, r*.70, r*.28)); ink(m, s, (228, 222, 200), 'paint', seed)
        for q in (-1, 1): ink(m, bar(m, c+q*r*.80-r*.13, c-r*.10, c+q*r*.80+r*.13, c+r*.10), (228, 222, 200), 'paint', seed)
    else:
        m = tin(size, r, (74, 68, 44), seed); ink(m, pts(m, star(c, c, r*.74, r*.18, 4)), AMBER, 'paint', seed); ink(m, pts(m, star(c, c, r*.46, r*.14, 4, 45)), CREAM, 'paint', seed)
    return m
# ---------------------------------------------------------------- the native font
def font_pass(css, main=MAIN, shift=.23, line=1.45, ids=None):
    """the css after lab() / label() use the new font.  Noto Sans JP sits .23 em lower in its line than Stratum2 / Arial and its line
    is 1.45 em tall, so every label moves up by .23 em and its box grows to 1.45 em"""
    def fix(r):
        b = r.group(0); f = re.search(r'font-size: *(\d+)px', b); t = re.search(r'margin-top: *(-?\d+)px', b); h = re.search(r'(?<![-\w])height: *(\d+)px', b)
        if not (f and t and h) or 'Noto Mono' in b: return b
        s = int(f.group(1)); y = int(t.group(1))-round(s*shift); b = b.replace(t.group(0), 'margin-top: %dpx' % max(0, y)); return re.sub(r'(?<![-\w])height: *\d+px', 'height: %dpx' % max(int(h.group(1)), math.ceil(s*line)), b, count=1)
    return re.sub(r'[^{}]+\{[^{}]*\}', fix, css.replace('font-family: Stratum2, "Stratum2 Bold", Arial', 'font-family: '+main))
# ---------------------------------------------------------------- small baked words: the display face stops at 14 px capitals (1x), under that the HUD gothic
GOTH = os.path.join(R, 'fonts', 'NotoSansJP-Bold-latin.ttf')
def gmask(w, h, text, x, y, size, al='m', track=0):
    """mask of a baked label in the HUD font; y = baseline, track in px"""
    f = ImageFont.truetype(GOTH, size*4); wd = sum(f.getlength(c)/4 for c in text)+track*(len(text)-1); X = x-dict(l=0, m=.5, r=1)[al]*wd; im = Image.new('L', (w*4, h*4)); d = ImageDraw.Draw(im)
    for c in text: d.text((X*4, y*4), c, 255, f, anchor='ls'); X += f.getlength(c)/4+track
    return cv2.resize(np.asarray(im, np.float32)/255, (w, h), interpolation=cv2.INTER_AREA)
def small(m, text, x, y, size, col, al='m', track=1.5): ink(m, gmask(m.w, m.h, text, x, y, size, al, track), col, 'paint', 3, .97, .35)
# ---------------------------------------------------------------- instruments
def dialface(size, marks, a0, a1, minor, title, unit, arcs=(), face=(26, 25, 21), inkc=(226, 214, 180), num=.105, seed=1, rnum=.62, window=None, ty=-.135, uy=.145):
    """an instrument face: marks [(value, text)], angles clockwise from the top; arcs [(v0, v1, colour)]; window = a dark read-out box (fractions)"""
    m = Mat(size, size); m.kind = 'air'; c = size/2; R_ = size*.44; m.rgb[:] = face; m.mul(1+fbm(size, size, size*.5, seed, 4)*.10+white(size, size, seed+1, 1.0)*.02); yy, xx = np.mgrid[0:size, 0:size].astype(np.float32); d = np.hypot(xx+.5-c, yy+.5-c); m.mul(1-.45*st(R_*.75, R_*1.08, d)); m.a = np.clip(size*.488-d+.5, 0, 1); m.z = white(size, size, seed+2, .8)*.2; m.wear = np.clip(fbm(size, size, size*.12, seed+3, 5)*.8-.42, 0, .6)
    v0, v1 = marks[0][0], marks[-1][0]; ang = lambda v: a0+(a1-a0)*(v-v0)/(v1-v0); pt = lambda a, r: (c+math.sin(math.radians(a))*r, c-math.cos(math.radians(a))*r)
    for p, q, col in arcs: ink(m, arc(m, c, c, R_*.93, size*.043, ang(p) % 360, ang(p) % 360+(ang(q)-ang(p))), col, 'paint', 3, .97, .15)
    n = (len(marks)-1)*minor; k = np.zeros((size, size), np.float32)
    for i in range(n+1):
        a = a0+(a1-a0)*i/n; b = i % minor == 0; w = size*(.0085 if b else .004); (x0, y0), (x1, y1) = pt(a, R_*(.80 if b else .88)), pt(a, R_); u = np.array([y1-y0, x0-x1]); u = u/np.hypot(*u)*w; k = np.maximum(k, pts(m, [(x0-u[0], y0-u[1]), (x1-u[0], y1-u[1]), (x1+u[0], y1+u[1]), (x0+u[0], y0+u[1])]))
    s = int(size*num)
    for v, t in marks:
        if t: x, y = pt(ang(v), R_*rnum); k = np.maximum(k, gmask(size, size, t, x, y+s*.36, s))
    if title: k = np.maximum(k, gmask(size, size, title, c, c+size*ty+size*.02, int(size*.056), 'm', size*.004))
    if unit: k = np.maximum(k, gmask(size, size, unit, c, c+size*uy+size*.02, int(size*.05), 'm', size*.002))
    ink(m, k, inkc, 'paint', 5, .97, .5)
    if window: x0, y0, x1, y1 = [c+q*size for q in window]; b = bar(m, x0, y0, x1, y1); m.mix((8, 8, 6), b); m.light(-G_(b, 1.2)*8, .16, .3); ink(m, box(m, x0, y0, x1, y1, size*.008), tuple(q*.6 for q in inkc), 'paint', 3, .8)
    return m
def ring_mat(size, inner, col, seed=3, screws=True, shine=.10):
    """the bezel: a turned metal ring, lit from the top left, with a shadow on the glass and a faint glint"""
    m = Mat(size, size); m.kind = 'steel'; c = size/2; yy, xx = np.mgrid[0:size, 0:size].astype(np.float32); d = np.hypot(xx+.5-c, yy+.5-c); R_ = size*.498; ri = inner*size/2; t = np.clip((d-ri)/(R_-ri), 0, 1); m.rgb[:] = col; m.mul(1+white(size, size, seed, 1.1)*.03+fbm(size, size, size*.3, seed+1, 4)*.12); m.light(np.sin(t*np.pi)*size*.035, .16, .8); m.mix((40, 34, 24), st(.86, 1, t)*.6); m.mix((22, 18, 12), st(.55, .8, fbm(size, size, size*.1, seed+2, 5)*.7+.25)*.35)
    a = np.clip(d-ri+.5, 0, 1)*np.clip(R_-d+.5, 0, 1)
    if screws:
        for q in (45, 135, 225, 315): x, y = c+math.cos(math.radians(q))*(R_+ri)/2, c+math.sin(math.radians(q))*(R_+ri)/2; e = np.hypot(xx+.5-x, yy+.5-y); r = (R_-ri)*.30; m.mix(tuple(v*.45 for v in col), np.clip(r-e+.5, 0, 1)*.9); m.mix((18, 14, 8), np.clip(1.2-np.abs((xx-x)*.5+(yy-y)*.86), 0, 1)*(e < r)*.9)
    sh = st(ri-size*.09, ri, d)*(d < ri)*.55; gl = np.exp(-((np.hypot(xx-c*.72, yy-c*.60)/(size*.17))**2))*shine*(d < ri); al = np.maximum(sh, gl); inside = (1-a); m.rgb = m.rgb*a[..., None]+(np.where((gl > sh)[..., None], 235., 0.))*inside[..., None]; m.a = np.clip(a+inside*al*(d < ri+1), 0, 1); return m
def paste_png(m, D, n, x, y, size=None):
    p = os.path.join(D, n+'.png')
    if not os.path.exists(p): return
    i = Image.open(p).convert('RGBA'); i = i.resize((size, size), Image.LANCZOS) if size else i; a = np.asarray(i, np.float32); q = Mat(i.width, i.height); q.rgb = a[..., :3].copy(); q.a = a[..., 3]/255; over(m, q, x, y)
def colour_fix(css):
    """`.Screen Label {color; text-shadow}` beats every `.qN {color}` (a type and a class against one class), so no label ever showed its
    own colour.  The shared rule keeps the font only; colour stays on the label, the shadow moves there."""
    sh = re.search(r'\.Screen Label \{[^}]*?(text-shadow: [^;]+;)', css); sh = sh.group(1) if sh else ''
    css = re.sub(r'(\.Screen Label \{[^}]*?)color: [^;]+; text-shadow: [^;]+;', r'\1', css, count=1)
    return re.sub(r'(\.q\d+ \{[^}]*font-size[^}]*)\}', lambda r: r.group(0) if 'text-shadow' in r.group(1) else r.group(1)+sh+' }', css)
# ---------------------------------------------------------------- cut cloth, helmet sight
def fray(m, seed=3, cut=22, n=58):
    """both ends of a canvas strip: an uneven cut, a loosened band, single threads hanging out"""
    h, w = m.h, m.w; rng = np.random.default_rng(seed); xx = np.arange(w, dtype=np.float32)[None, :]; e = fbm(h, w, 70, seed, 4, .5, 1)*9+white(h, w, seed+1, .6, 1.8)*1.1; d = np.minimum(xx, w-1-xx)-cut+e; m.mul(1-.22*st(12, 0, d)*(.5+.5*np.sin(np.arange(h)[:, None]*1.9))); m.a *= np.clip(d+.5, 0, 1); t = np.zeros((h, w), np.float32); lt = t.copy()
    for s in (0, 1):
        for _ in range(n):
            y = rng.uniform(6, h-6); l = rng.uniform(6, 22)*(1.6 if rng.random() < .12 else 1); dr = rng.uniform(-3, 7); x0 = cut+rng.uniform(0, 5); P_ = [(x0-l*q, y+dr*q*q+math.sin(q*4+y)*1.1) for q in np.linspace(0, 1, 9)]; P_ = [(w-1-a if s else a, b) for a, b in P_]; k = np.zeros((h, w), np.float32); cv2.polylines(k, [np.round(np.array(P_)*16).astype(np.int32)], False, float(rng.uniform(.6, 1)), 1, cv2.LINE_AA, 4); t = np.maximum(t, k); lt = np.maximum(lt, k*(rng.random() < .5))
    add = t*(1-m.a); m.rgb = m.rgb*(1-(add > .02)[..., None])+(np.array((82, 72, 48), np.float32)+np.array((46, 42, 30), np.float32)*lt[..., None])*((add > .02)[..., None]); m.a = np.clip(m.a+add*.9, 0, 1); return m
HM = (190, 230, 156)
def resight(D):
    """the pilot's helmet sight: from neon to an etched, slightly warm phosphor, with a dark under-stroke and dark glass behind the
    read-outs so that it holds against the sky.  Works on the pictures mv_hud.py has just written, so their text stays theirs."""
    import glob; from PIL.PngImagePlugin import PngInfo
    for p in sorted(glob.glob(D+'/hm_*.png')+[D+'/pip_%s.png' % n for n in ('fpm', 'bore')]+[q for n in ('tq', 'nr', 'col') for q in glob.glob(D+'/%s_*.png' % n)]):
        n = os.path.basename(p)[:-4]
        if n == 'hm_warn' or not os.path.exists(p): continue
        im = Image.open(p).convert('RGBA')
        if im.info.get('wf'): continue
        o = np.asarray(im, np.float32); r, g, b, a = o[..., 0], o[..., 1], o[..., 2], o[..., 3]/255; lit = np.clip((g-np.maximum(r, b)-8)/40, 0, 1)*(g > 70); m = Mat(im.width, im.height); m.rgb = o[..., :3]*(1-lit[..., None])+np.array(HM, np.float32)*np.clip(g/235., 0, 1)[..., None]*lit[..., None]; m.a = a.copy(); w, h = m.w, m.h
        solid = np.where(np.maximum(lit, (r > 150)*1.0) > .3, a, 0); k = np.clip(G_(solid, 1.8)*1.5, 0, 1)*.62
        f = dict(hm_box_ias=(1, 1, w-1, h-2), hm_box_alt=(1, 1, w-1, h-2), hm_hold_off=(2, 2, w-2, h-2), hm_v_cockpit=(2, 2, w-2, h-2), hm_v_chase=(2, 2, w-2, h-2), hm_slip=(8, 10, w-8, h-10)).get(n)
        if f: k = np.maximum(k, bar(m, *f)*.66)
        al = m.a+k*(1-m.a); m.rgb = (m.rgb*m.a[..., None]+np.array((12, 14, 9), np.float32)*(k*(1-m.a))[..., None])/np.maximum(al, 1e-4)[..., None]; m.a = al; i = PngInfo(); i.add_text('wf', '1'); m.image(0).save(p, pnginfo=i)                       # marked: a second run leaves it alone
