"""Monsoon's loading slides from its own generator with the new sheets: render_board.py calls main() for the loading screen and the Workshop pictures
render_board.py draws the map and reads every number from the script (facts()); its plates and stamps are switched off and the new
sheets go over the same boxes.  Slides whose pictures only exist on the PC (overview from the vmap, the three shots) are skipped when missing."""
import sys, json
from .slides import *
def load(tools):
    import importlib; B = importlib.import_module('render_board'); from PIL import ImageFont as IF
    disp = os.path.join(R, 'fonts', 'WARFAREDisplay-Clean.otf'); B.TITLE_F = lambda s: IF.truetype(disp, int(s*1.12))
    B.muted = 0; pil = B.ImageDraw; tr_ = B.tracked
    class Mute:
        def __getattr__(s, n): return lambda *a, **k: None
    B.ImageDraw = type('ID', (), dict(Draw=lambda im, *a: Mute() if B.muted else pil.Draw(im, *a))); B.tracked = lambda *a, **k: 0 if B.muted else tr_(*a, **k)                # once a slide lays its first plate, all it writes is plate text
    def plate(*a, **k): B.muted = 1
    B.plate = plate; B.stamp = lambda *a, **k: None
    B.OPT, B.SHIFT, B.MOVE = {}, 0, {}; topo, View, B.old_grease, B.old_aid = B.R.render_topo, B.R.View, B.grease, B.aid_cross; B.R.render_topo = lambda v, **k: topo(v, **{**k, **B.OPT}); B.R.View = lambda x, y, u, W, H, **k: View(x-B.SHIFT*u, y, u, W, H, **k)
    import inspect; B.sight_src = getattr(B, 'sight_src', None) or inspect.getsource(B.sight); exec(B.sight_src, B.__dict__); B.n = 0      # (its text is kept: a second load() can't read it back from an exec)
    def pen(im, pts, col, w, *a, **k):
        q = B.MOVE.get(B.n, pts); B.n += 1
        if q is not None: o = im.convert('RGB'); grease(o, q, BLUE_ if col[2] > col[0] else RED_, w*1.05, B.n); im.paste(o.convert('RGBA'))
    B.grease = pen; return B
SHORT = {'SPACE / CTRL': 'collective up / down', 'W / S': 'nose down / up', 'A / D': 'bank', 'MOUSE': 'pedals', 'SHIFT': 'free look', 'R': 'hover hold', 'F': 'cockpit / chase view', 'MOUSE1': 'rockets; on LOCK: missile', 'MOUSE2': 'gun'}
def s_classes(im, F):
    w = 800; m = steel(w, 172, 22, (58, 57, 40), inset=3, r=8, chips=.55, rust=.9, rim=7, bolts=((21, 21), (w-21, 21), (21, 151), (w-21, 151))); head(m, 'CLASSES AND PILOTS', 54, 98, 62, CREAM, wear=.5); goth(m, 'BRIEFING ROOM: MOUSE1 / MOUSE2     ANYWHERE: !class <name>', 54, 136, 20, AMBER, 'l', .6); lay(im, m, 254, 120)
    nc = len(F['classes']); dy = 96 if nc < 5 else 78; H = 108+nc*dy+58; ABIL = dict(rifleman='hold E: fire mission', sniper='hold E: recon run', support='hold E: ammo crate', medic='hold E: health box', pilot='after a capture')      # (24 Dec: a fifth class, one ability each)
    W = 1100; m = paper(W, H, 43, (218, 206, 170), inset=5, rough=1.3, age=.7); X = (40, 470, 790)
    for x, t, c in zip(X, ('CLASS', 'US', 'PAVN'), (INK_, (38, 74, 116), (150, 96, 20))): head(m, t, x, 56, 27, c, kind='press')
    rule(m, 36, W-36, 70, 3, INK_, 'press'); rule(m, 36, W-36, 76, 1.2, INK_, 'press'); K = F['kits']; y = 122 if nc < 5 else 114
    for i, c in enumerate(F['classes']):
        head(m, c['label'], X[0], y+4, 31, OXRED, kind='press')
        typed(m, '   '.join(filter(None, ['%d a side' % c['max'] if c['max'] else 'no limit', ABIL.get(c['id'], '')])), X[0]+2, y+34, 19, INK_)
        pv, us = K['smg' if c['kit'] == 'pilot' else c['kit']]                                # a pilot carries the medic's submachine gun (mv-2.12)
        typed(m, us, X[1], y+10, 27, INK_); typed(m, pv, X[2], y+10, 27, INK_)                # points, prices and the armory exist only with the server's plugin: they are not printed
        y += dy
        if i < len(F['classes'])-1: ink(m, bar(m, 38, y-32-(dy-78)*.45, W-38, y-30.8-(dy-78)*.45), INK_, 'press', 4, .5)
    y = H-62; rule(m, 36, W-36, y, 2.2, INK_, 'press'); head(m, 'ARMORY', X[0], y+37, 31, OXRED, kind='press'); typed(m, '!armory, or hold E at a weapons rack: better guns for round points', X[0]+150, y+34, 21, INK_)      # (30 Dec, skink52: a part of the game)
    lay(im, m, 254, 298); return im
def s_flying(im, F, B):
    w = 1100; m = steel(w, 158, 26, (58, 57, 40), inset=3, r=8, chips=.55, rust=.9, rim=7, bolts=((21, 21), (w-21, 21), (21, 137), (w-21, 137))); head(m, 'FLYING', 54, 92, 62, CREAM, wear=.5); goth(m, 'US AH-64 APACHE   PAVN Mi-8TV   gun, rockets, %d guided missiles' % F['msl'], 54, 128, 20, AMBER, 'l', .5); lay(im, m, 254, 118)
    W, H = 632, 672; m = paper(W, H, 44, (218, 206, 170), inset=5, rough=1.3, age=.7); head(m, 'PILOT KEYS', 34, 50, 27, INK_, kind='press'); rule(m, 32, W-32, 62, 3, INK_, 'press'); y = 98
    for k, t in B.CTRL_ROWS: typed(m, k, 36, y, 20, REDT); typed(m, SHORT.get(k, t), 220, y, 23, INK_); y += 50
    rule(m, 32, W-32, y-22, 1.6, INK_, 'press'); y += 8
    for t in ('Lock: nose within %d degrees' % F['gate'], 'Pad: repairs, re-arms. Lost: back in %d s' % F['respawn'], 'Gunner: E, a parachute. Pilot: none', 'A free gunner seat is a deploy point'): y = wraptype(m, t, 36, y, 22, W-72, lead=1.18)+4
    lay(im, m, 254, 284)
    W = 462; m = steel(W, 672, 28, (40, 42, 31), inset=3, r=8, chips=.4, rust=.7, rim=7); k = bar(m, 16, 62, W-16, 518); m.mix((11, 15, 11), k*.92); m.light(-G_(k, 2)*8, .12, .3); head(m, 'HELMET SIGHT', 34, 50, 27, CREAM); y = 556
    for c, t in ((AMBER, 'Amber diamond: seeking'), ((240, 116, 84), 'Red box: locked, fire'), (CREAM, 'MSL LOCK / MISSILE: locked on you')): goth(m, t, 34, y, 21, c, 'l', .3); y += 34
    lay(im, m, 890, 284); im2 = im.convert('RGBA'); B.sight(im2, 890+W/2, 284+283); im.paste(im2.convert('RGB')); return im
def s_ground(im, F, B):
    k = np.asarray(im, np.float32).copy(); X = 1590; yy, xx = np.mgrid[0:1080, 0:1920]; w = canvas(1920, 1080, 93, (58, 52, 37), inset=0, p=3.4, stitch=0, fade=.5).rgb*np.clip(1.1-(xx-X)/900., .5, 1)[..., None]; w *= (1-np.exp(-((xx-X-14)/22.)**2)*.65)[..., None]; k[:, X+14:] = w[:, X+14:]; k[:, X:X+14] = np.array((196, 184, 148))*.62; k[:, X-3:X] = (24, 24, 18); im = Image.fromarray(k.clip(0, 255).astype(np.uint8))          # the printed map ends here; the raster has no more ground
    upp = 7.8; v = B.R.View(-4400-B.SAFE[0]*upp, 3300+B.SAFE[1]*upp, upp, 1920, 1080); q = im.convert('RGBA'); d = B.ImageDraw.Draw(q)
    A = {l: v.px(*p['pos'][:2]) for l, p in json.load(open(os.path.join(B.HERE, '..', 'out', 'layout.json'))).get('aid', {}).items()}
    for l, n, c in B.LY.FLAGS:                                        # at the real crate, unless that lies on the flag's own mark or under its name
        x, y = v.px(*c); a = A.get(l, (x+43, y+26)); a = (x+43, y+26) if math.hypot(a[0]-x, a[1]-y) < 34 or (l == 'd' and a[1] < y-34) else a; B.old_aid(d, a, 10)
    im = q.convert('RGB'); m = steel(438, 138, 29, SIGN, inset=3, r=7, chips=.55, rust=.9, rim=6); head(m, 'THE GROUND', 34, 84, 54, CREAM, wear=.5); goth(m, 'FLAGS, AID, TUNNELS, GRID', 34, 114, 18, AMBER, 'l', 1.2); lay(im, m, 908, 172)
    W, H = 396, 206; m = paper(W, H, 45, (214, 201, 164), inset=5, rough=1.3, age=.7); y = 48; T_, C_ = (178, 82, 30), (46, 88, 140); c = np.maximum(bar(m, 26, y-10, 46, y-3), bar(m, 32.5, y-17, 39.5, y+4)); ink(m, c, OXRED, 'press', 3); head(m, 'AID AT EVERY FLAG', 62, y, 22, INK_, kind='press', tr=14)
    y = wraptype(m, 'Medi-shot every %d s at your flags%s' % (F['aid_cd'], ', one free on capture' if F['aid_capture'] else ''), 62, y+29, 21, W-84, lead=1.18)+16
    for c, h in ((T_, 'PAVN TUNNELS'), (C_, 'US SAP')):
        for i in range(3): ink(m, bar(m, 22+i*12, y-10, 30+i*12, y-5), c, 'press', 3)
        head(m, h, 62, y, 22, c, kind='press', tr=14); y += 34
    lay(im, m, 284, 392); return im
def heli(B):
    """the generator's silhouette on a canvas that holds the whole rotor, as a painted body: dark olive, light from the top left, a pale rim on the lit side; the rotor a soft blur"""
    def put(im, xy, S, heading, alt=.16):
        E = B.ImageDraw.Draw; pad = int(S*.30); big = S+2*pad; hl = Image.new('RGBA', (big, big)); q = B.heli_plan(S, 0, blur_rotor=False); a0 = np.asarray(q).astype(np.float32); solid = st(.95, 1, a0[..., 3]/255); a0[..., 3] = solid*255; hl.paste(Image.fromarray(a0.astype(np.uint8)), (pad, pad)); hl = hl.rotate(-heading, resample=Image.BICUBIC); a = np.asarray(hl).astype(np.float32); k = a[..., 3]/255; s = max(1., S/420.); yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
        t = math.radians(heading); cx, cy = big/2+math.cos(t)*.06*S, big/2+math.sin(t)*.06*S; dx, dy = xx-cx, yy-cy; r = np.hypot(dx, dy)/(.47*S); th = np.degrees(np.arctan2(dy, dx))-heading; edge = np.clip((1-r)*.47*S/6, 0, 1); disc_ = (.07+.13*np.clip(r, 0, 1)**2)*edge; bl = np.zeros_like(r)
        for b in (24, 114, 204, 294): u = (th-b+180) % 360-180; bl = np.maximum(bl, np.exp(-np.clip(u, 0, None)/7.)*(u > -.6-1.2/np.maximum(r, .05))*st(-2.4, -.4, u))
        rot = np.clip(np.maximum(disc_, bl*.72*edge*(r < 1)), 0, 1); hub = np.clip(.03*S-np.hypot(dx, dy)+.5, 0, 1); k = np.maximum(k, hub)
        g = G_(k, 5*s); lit = np.clip((np.roll(g, (int(5*s), int(4*s)), (0, 1))-g)*-1.9, -1, 1)*k; rim = np.clip(k-np.roll(k, (round(2*s), round(2*s)), (0, 1)), 0, 1)*k; body = np.array([31, 34, 25])*(1+lit[..., None]*.8)+rim[..., None]*np.array([88, 86, 62]); al = k+rot*(1-k); rgb = (body*k[..., None]+np.array([16, 18, 12])*(rot*(1-k))[..., None])/np.maximum(al, 1e-4)[..., None]
        x, y = int(xy[0]-big/2), int(xy[1]-big/2); sh = G_(np.maximum(k, bl*.5*edge), S*.014)*.5; im.alpha_composite(Image.fromarray(np.dstack([np.zeros((big, big, 3)), sh*255]).astype(np.uint8)), (max(0, x+int(S*alt*.8)), max(0, y+int(S*alt)))) if x+int(S*alt*.8) >= 0 and y+int(S*alt) >= 0 else im.paste((0, 0, 0), (x+int(S*alt*.8), y+int(S*alt)), Image.fromarray((sh*255).astype(np.uint8)))
        o = Image.fromarray(np.dstack([rgb, al*255]).clip(0, 255).astype(np.uint8)); im.paste(o, (x, y), o)
    return put
def jpg(im, p):
    for q in (92, 88, 84, 78, 70):                                 # Steam takes at most 1 MB
        im.save(p, quality=q, optimize=True)
        if os.path.getsize(p) < 1000000: return
def main(tools, out, cache=None, only=()):
    B = load(tools); F = B.facts(); os.makedirs(out, exist_ok=True); facts = 'CONQUEST    5 FLAGS    %d TICKETS A SIDE    %d-MINUTE ROUNDS' % (F['tickets'], F['round_min'])
    st_ = steps_of(F['prep'], F['wave_min'], F['wave_cap'], F['cap_s'], F['cap_max'], F['tickets'], F['death'], F['bleed_flags'], F['round_min'])
    def bg(n, f):
        p = cache and os.path.join(cache, n+'.png')
        if p and os.path.exists(p): return Image.open(p).convert('RGB')
        B.OPT, B.SHIFT, B.MOVE = SET.get(n, ({}, 0, {})); B.n = 0; im = f(F).convert('RGB'); B.muted = 0; B.OPT, B.SHIFT, B.MOVE = {}, 0, {}; os.makedirs(cache or out, exist_ok=True); p and im.save(p); return im
    OFF = dict(labels=False, flags=False); B.aid_cross = lambda *a, **k: 0
    SET = dict(round=(dict(labels=False), 0, {0: None, 2: None, 3: [(395, 330), (420, 440), (480, 520), (585, 568)]}), classes=(OFF, 0, {}), flying=(OFF, 170, {}))                 # the map behind a sheet is ground only; arrows whose heads would lie under a sheet are left out
    def names(im): V = B.full_view(); F_ = {l: V.px(*c) for l, n, c in B.LY.FLAGS}; halo(im, 'BRIDGE', F_['b'][0]+92, F_['b'][1]-52, 19); halo(im, 'TEMPLE', F_['d'][0]-46, F_['d'][1]-68, 19); return im
    jobs = dict(round=(0, B.slide_round, lambda im: monsoon_round(names(im), facts, st_)), classes=(3, B.slide_classes, lambda im: s_classes(im, F)), flying=(5, B.slide_flying, lambda im: s_flying(im, F, B)), ground=(7, B.slide_ground, lambda im: s_ground(im, F, B)))
    for n, (i, f, g) in jobs.items():
        if not only or n in only: g(bg(n, f)).save(os.path.join(out, 'mg_monsoon%s.png' % ('_%d' % i if i else ''))); print('slide', i, n)
    plate_ = B.plate
    if not only or 'workshop' in only:                             # the generator's own Workshop views, its plates and lettering off
        od = os.path.join(tools, '..', 'out', 'workshop'); src = [os.path.join(od, 'mg_monsoon_%s_src.png' % n) for n in ('preview', 'thumb')]
        if not cache or not os.path.exists(src[1]): H_ = heli(B); B.put_heli = lambda im, xy, S, h, alt=.16: H_(im, (xy[0]+60, xy[1]-60) if S == 720 else xy, S, h, alt); tk = B.tracked; B.plate = lambda *a, **k: None; B.tracked = lambda *a, **k: 0; B.workshop(); B.plate, B.tracked = plate_, tk
        for p, f, n in zip(src, (monsoon_workshop, monsoon_thumb), ('preview', 'thumb')): jpg(f(Image.open(p).convert('RGB')), os.path.join(out, 'mg_monsoon_%s.jpg' % n)); print('workshop', n)
    if not only or 'overview' in only:                              # the valley as built (make_radar.use_world), stand-ins from layout.py without a map
        monsoon_overview(bg('overview', B.slide_overview)).save(os.path.join(out, 'mg_monsoon_1.png')); print('slide', 1, 'overview')
    caps = dict(walls=(2, 'THE WALLS', 'B court and its gopuras'), temple=(4, 'TEMPLE D', 'Flag in the inner court'), waterfall=(6, 'THE FALLS', 'The west water gate'))
    for n, (i, t, s) in caps.items():
        p = os.path.join(tools, '..', 'out', 'shots', 'shot_%s.png' % n)
        if os.path.exists(p) and (not only or n in only): im = B.loading.cover(Image.open(p)).convert('RGB'); caption(im, t, s).save(os.path.join(out, 'mg_monsoon_%d.png' % i)); print('slide', i, n)
