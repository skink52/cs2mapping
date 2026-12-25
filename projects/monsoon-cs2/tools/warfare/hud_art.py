"""mg_monsoon's HUD pictures in painted steel and canvas, drawn by mv_hud.py: draw(folder of the HUD pictures, flags, info card sizes, airframes).
Every picture is 2x its size in the layout. The titles the script shows as pictures: words() and ENDS (out/hud.json "words", 70_hud.js hudTitle)."""
import json
from .hudkit import *
slug = lambda s: re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')
ENDS = [('VICTORY', GOOD), ('DEFEAT', BAD), ('STALEMATE', AMBER), ('PAVN WINS', AMBER), ('US WINS', AMBER)]
def words(flags, second=()):
    """every announcement title that is a picture, with its colour; any other title shows as live text"""
    w = [(f+' '+v, c) for _, f in flags for v, c in (('CAPTURED', GOOD), ('LOST', BAD), ('UNDER ATTACK', WARN))]+[(t+' TOOK '+f, WARN) for _, f in flags for t in ('PAVN', 'US')]
    w += [('ASSAULT BEGINS', AMBER), ('WE ARE BLEEDING', WARN), ('PAVN IS BLEEDING', AMBER), ('US IS BLEEDING', AMBER), ('PAVN NEARLY BEATEN', AMBER), ('US NEARLY BEATEN', AMBER), ('LAST 50 TICKETS', WARN), ('FINAL 2 MINUTES', WARN), ('FINAL MINUTE', WARN)]
    return w+[('SECOND %s READY' % h.upper(), AMBER) for h in second]+[('ROUND %d' % i, AMBER) for i in range(1, 10)]
def cap(m, t, x, y, c, col, al='m', seed=1, wear=.6, tr=10, clean=True): k, w = setmask(m, t, x, y, c, al, tr, amt=.4, clean=clean); ink(m, k, col, 'paint', seed, .97, wear); return w
def chev(m, x, y, s, up, col, seed=1):
    d = -1 if up else 1; ink(m, pts(m, [(x-s, y-d*s*.42), (x, y+d*s*.42), (x+s, y-d*s*.42), (x+s, y-d*s*.42+s*.62), (x, y+d*s*.42+s*.62), (x-s, y-d*s*.42+s*.62)]), col, 'paint', seed)
def strip(D, Z):
    """the bar at the very top of the screen: opaque (it stands over CS2's round clock and portraits), its upper edge cut off flat by the screen"""
    W, B, TW, TY, TH, KW, X0, CELL = (v*2 for v in Z['obj']); U = 10; V = U+2*Z['pad']      # U: rows drawn above the screen's edge and cut off; V: the ticket columns' content, moved down with the layout's OBJ_PAD
    m = Mat(W, U+TY+TH); m.a[:] = 0
    t = steel(TW, TH+16, 21, OD, inset=3, r=6, chips=.5, rust=.7, rim=5, bolts=()); over(m, t, (W-TW)//2, U+TY-16)
    s = steel(W, U+B, 22, OD, inset=3, r=8, chips=.62, rust=.8, rim=7)
    for x0, col, n in ((12, TC, 'PAVN'), (W-12-KW, CC, 'US')):
        sunk(s, x0, U+6, x0+KW, U+B-14, .46); k = bar(s, x0+2, V+8, x0+KW-2, V+34); ink(s, k, tuple(c*.62 for c in col), 'paint', 5, .96, .8); small(s, n, x0+KW/2, V+31, 25, CREAM, track=4)
        s.mix((8, 8, 6), bar(s, x0+5, V+93, x0+KW-5, V+113)*.72); small(s, 'TICKETS', x0+KW/2, V+138, 21, (206, 197, 160), track=2)
    for i in range(6): x = X0+i*CELL; y1 = U+(B-18 if i in (0, 5) else B-36); s.mix((12, 12, 9), bar(s, x-1.2, U+8, x+1.2, y1)*.6); s.mix((120, 118, 90), bar(s, x+1.2, U+8, x+2.6, y1)*.28)
    over(m, s); save(m.image(0).crop((0, U, W, m.h)), D, 'pl_obj')
def objective(D, FLAGS, Z):
    strip(D, Z)
    for n, col in (('t', TC), ('ct', CC)):
        f = blank(168, 16, 7); f.rgb[:] = col; f.light(np.tile(st(0, 5, np.minimum(np.arange(16), 15-np.arange(16)).astype(np.float32))[:, None], (1, 168))*5, .10); f.mul(1+fbm(16, 168, 20, 4, 3)*.12); q = (np.arange(168)+.5) % 8.4; f.a = np.tile(np.clip(np.minimum(q+.5, 6.4-q), 0, 1).astype(np.float32)[None, :], (16, 1))*(1-np.clip(f.wear, 0, .35))
        for k in range(21):
            g = Mat(168, 16); g.rgb = f.rgb.copy(); w = round(168*k/20); g.a = f.a.copy(); g.a[:, :168-w] = 0 if n == 'ct' else g.a[:, :168-w]; 
            if n == 't': g.a[:, w:] = 0
            save(g, D, 'tk_%s_%d' % (n, k))
    t_ = Mat(184, 24); t_.rgb[:] = (30, 29, 21); t_.a = bar(t_, 36, 0, 148, 24)*.95; m = blank(184, 24); m.rgb[:] = CREAM; m.a = pts(m, [(62, 3), (75, 20), (49, 20)]); k = gmask(184, 24, 'YOU', 88, 20, 21, 'l', 2); m.a = np.maximum(m.a, k); save(over(t_, m), D, 'obj_me')
    for n, col in (('n', (98, 96, 78)), ('t', (142, 100, 38)), ('ct', (56, 86, 118))): d = tin(120, 44, col, 31, chips=.35); m = Mat(120, 120); m.a = disc(m, 60, 60, 58)*.90; m.rgb[:] = (12, 12, 9); save(over(m, d), D, 'fb_'+n)
    def ring(n, sz, r, t, ks, tk):
        for tm, col in (('t', TC), ('ct', CC)):
            for k in ks:
                m = blank(sz, sz, 9); a = arc(m, sz/2, sz/2, r, t, 0, k*36); m = decal(sz, sz, a, col, 9, wear=.35, shade=2.5); save(m, D, n+'_%s_%d' % (tm, k))
    ring('fr', 120, 49.5, 8, range(1, 11), 0)
    m = blank(120, 120); m.rgb[:] = (0, 0, 0); m.a = sum(arc(m, 60, 60, 49.5, 8, t*36+2, t*36+34) for t in range(10))*.62; save(m, D, 'fr_track')
    a = blank(120, 120); save(decal(120, 120, sum(arc(a, 60, 60, 57, 5.4, t*30, t*30+18) for t in range(12)), WARN, 3, wear=.1, shade=2.5), D, 'fr_warn')      # outside the capture ring, which stays readable
    save(decal(120, 120, arc(a, 60, 60, 57, 3.2, 0, 360), CREAM, 4, wear=.2, shade=2), D, 'fr_here')
    for l, name in FLAGS:
        L_ = l.upper(); m = blank(120, 120); k, _ = setmask(m, L_, 60, 82, 44, 'm', clean=True, sx=1.06); save(decal(120, 120, k, CREAM, 5, wear=.3, shade=3), D, 'fl_l_'+l)
        w = 148; k = gmask(w, 28, name, 74, 23, 22 if len(name) > 8 else 24, 'm', .5 if len(name) > 8 else 1.5); save(decal(w, 28, k, CREAM, 6, wear=.15, shade=2), D, 'fn_'+l)
        m = tin(168, 54, (44, 43, 32), 12); k, _ = setmask(m, L_, 84, 113, 58, 'm', clean=True, sx=1.06); ink(m, k, CREAM, 'paint', 5, .97, .5); save(m, D, 'cap_core_'+l)
        m = steel(320, 48, 40+ord(l), OD, inset=3, r=5, chips=.12, rust=.4, rim=0); small(m, name, 160, 34, 28, CREAM, track=4); save(m, D, 'cap_name_'+l)
    ring('ring', 168, 75, 14, range(1, 11), 1); base = blank(168, 168)
    for n in ('ring_n',)+tuple('ring_%s_%d' % (t, k) for t in ('t', 'ct') for k in range(1, 11)):
        m = Mat(168, 168); m.rgb[:] = (14, 14, 10); m.a = disc(m, 84, 84, 82)*.80; tk = sum(arc(m, 84, 84, 75, 14, t*36-1, t*36+1) for t in range(10)); m.mix((150, 144, 112), np.clip(tk, 0, 1)*.7)
        if n != 'ring_n': f = Image.open(os.path.join(D, n+'.png')); q = Mat(168, 168); q.rgb = np.asarray(f, np.float32)[..., :3].copy(); q.a = np.asarray(f, np.float32)[..., 3]/255; over(m, q)
        save(m, D, n)
    for word, name in (('CONTESTED', 'cap_contest'), ('DEFENDING', 'cap_defend')):
        m = steel(320, 48, 44, (150, 48, 30), inset=3, r=5, chips=.4, rust=.3, rim=0)
        for x in (16, 34, 274, 292): ink(m, pts(m, [(x, 6), (x+10, 6), (x+2, 42), (x-8, 42)]), (28, 22, 16), 'paint', 3)
        small(m, word, 160, 34, 28, CREAM, track=3); save(m, D, name)
def boxes(D, info_w, info_h, Z):
    def side(m, col, h): ink(m, bar(m, 9, 9, 17, h-9), col, 'paint', 5, .97, .5)
    w, h = (v*2 for v in Z['tag']); m = steel(w, h, 51, OD, inset=2, r=5, chips=.4, rust=.5, rim=0); ink(m, bar(m, 7, 8, 13, h-8), AMBER, 'paint', 5, .97, .5); save(m.thin(.80), D, 'pl_status')
    ws, h = Z['prompt']; h *= 2                                            # one plate per width: 70_hud.js msgFit picks by the length of the text
    for i, w in enumerate(ws): save(steel(w*2, h, 52+i, OD, inset=3, r=6, chips=.45, rust=.7, rim=5).thin(.80, 9), D, 'pl_prompt_%d' % i)
    ws, h = Z['toast']; h *= 2
    for i, w in enumerate(ws):
        w *= 2; m = canvas(w, h, 53+i, (42, 34, 24), inset=3, stitch=0, fade=.4)
        for x0 in (10, w-10-22):
            for q in range(2): ink(m, pts(m, [(x0+q*11+6, 13), (x0+q*11+11, 13), (x0+q*11+5, h-13), (x0+q*11, h-13)]), AMBER, 'paint', 4, .9)
        save(m.thin(.87, 5), D, 'pl_toast_%d' % i)
    w, h = (v*2 for v in Z['hold']); m = steel(w, h, 54, OD, inset=3, r=5, chips=.4, rust=.5, rim=0); m.mix((8, 8, 6), bar(m, 20, 37, w-20, 55)*.8); save(m.thin(.84), D, 'pl_hold')
    f = decal(520, 16, np.ones((16, 520), np.float32), AMBER, 5, wear=.4, shade=0); f.a[:, 24::26] = 0; f.a[:, 25::26] = 0; f.a[:, 23::26] = 0
    for k in range(21): g = Mat(520, 16); g.rgb = f.rgb; g.a = f.a.copy(); g.a[:, round(520*k/20):] = 0; save(g, D, 'hold_%d' % k)
    save(canvas(1280, 200, 55, CANV, inset=4, stitch=0, fade=.6).thin(.84, 6), D, 'pl_banner')
    m = canvas(1280, 240, 56, CANV, inset=4, stitch=0, fade=.5); ink(m, bar(m, 12, 12, 22, 228), AMBER, 'paint', 5, .95, .6); q = steel(576, 96, 57, OD, inset=3, r=6, chips=.4, rust=.6, rim=0); sh = np.zeros((240, 1280), np.float32); sh[20:112, 696:1260] = 1; m.mul(1-G_(sh, 6)*.45); over(m, q, 692, 12); ink(m, box(m, 704, 24, 1248, 96, 3), AMBER, 'paint', 4, .9); m.mix((16, 15, 10), bar(m, 44, 170, 660, 172)*.6); m.mix((150, 144, 112), bar(m, 44, 172, 660, 173.4)*.35); save(m, D, 'pl_brief')
    def card(w, h, head, foot, seed, ln=0):
        m = canvas(w, h, seed, (46, 45, 32), inset=4, stitch=0, fade=.45); k = bar(m, 12, 12, w-12, head); ink(m, k, (30, 30, 21), 'paint', 5, .9, .5); ink(m, bar(m, 14, head-1, w-14, head+3), AMBER, 'paint', 6, .92); m.mix((16, 15, 10), bar(m, 32, foot-1, w-32, foot+1)*.7); m.mix((150, 144, 112), bar(m, 32, foot+1, w-32, foot+2.4)*.4); return m
    w, h = (v*2 for v in Z['help']); save(card(w, h, 72, h-50, 57), D, 'pl_help'); [save(card(info_w*2, h*2, 76, h*2-58, 58), D, n) for h, n in ((info_h[5], 'pl_info'), (info_h[8], 'pl_info_tall'))]
    w, h, ly, dy = (v*2 for v in Z['cls']); m = card(w, h, 72, h-50, 59)
    for k in range(6):
        y = ly+k*dy
        if k: m.mix((14, 13, 9), bar(m, 40, y-3, w-40, y-1.4)*.42)
    save(m, D, 'pl_cls')
    k = np.zeros((52, 1344), np.float32); xx = np.linspace(0, 1, 1344)[None, :]; e = fbm(52, 1344, 60, 3, 4, 8, .3); k = np.clip(st(1.0, .55, xx+e*.12), 0, 1)*st(0, 6, np.minimum(np.arange(52), 51-np.arange(52)).astype(np.float32)[:, None]+e*4); m = decal(1344, 52, k*.62, (176, 112, 34), 4, wear=.5, shade=0); b = decal(1344, 52, bar(blank(1344, 52), 0, 3, 10, 49), AMBER, 4, wear=.3, shade=0); save(over(m, b), D, 'cls_hl')
    for n, col in (('n', (190, 180, 146)), ('good', GOOD), ('bad', BAD)):
        h, w = 52, 920; xx = np.linspace(0, 1, w)[None, :]; e = fbm(h, w, 70, 8, 4, 7, .3); a = st(.12, .62, xx+e*.10)*st(0, 5, np.minimum(np.arange(h), h-1-np.arange(h)).astype(np.float32)[:, None]+e*3); m = canvas(w, h, 66, (44, 37, 26), inset=1, p=2.6, stitch=0, fade=.4); m.a *= st(.02, .24, xx+e*.05)*.88; m.mix((18, 16, 11), bar(m, w-54, 0, w, h)*.7)
        q = blank(w, h); s = pts(q, [(w-20, 12), (w-8, 38), (w-32, 38)]) if n == 'good' else pts(q, [(w-20, 40), (w-8, 14), (w-32, 14)]) if n == 'bad' else bar(q, w-28, 16, w-12, 36); s = np.roll(s, -6, 1); d = decal(w, h, s, col, 4, wear=.2, shade=2); save(over(m, d), D, 'feed_'+n)
    def gun():
        m = steel(GWd, GHt, 61, OD, inset=3, r=7, chips=.4, rust=.6, rim=5); small(m, 'HEAT', 28, 128, 23, CREAM, 'l', 2); m.mix((8, 8, 6), bar(m, 107, 105, GWd-23, 135)*.8); return m
    GWd, GHt = (v*2 for v in Z['gun'])
    save(gun(), D, 'pl_gun'); m = Mat(GWd, GHt); m.a[:] = 0; q = decal(GWd, GHt, box(m, 6, 6, GWd-6, GHt-6, 6), WARN, 4, wear=.6, shade=2); over(m, q); t = steel(188, 42, 62, (156, 46, 28), inset=3, r=5, chips=.3, rust=.2, rim=0); small(t, 'OVERHEAT', 94, 30, 24, CREAM, track=1); over(m, t, GWd-188-20, 60); save(m, D, 'gun_hot')
    f = Mat(440, 28); f.rgb[:] = 0; f.a[:] = 1
    for i in range(10): c = np.array(GOOD)+(np.array(AMBER)-np.array(GOOD))*min(1, i/4) if i < 5 else np.array(AMBER)+(np.array(WARN)-np.array(AMBER))*(i-4)/5; f.rgb[:, i*44:i*44+44] = c
    f.light(np.tile(st(0, 6, np.minimum(np.arange(28), 27-np.arange(28)).astype(np.float32))[:, None], (1, 440))*5, .10); f.mul(1+fbm(28, 440, 24, 4, 3)*.12)
    for i in range(10): f.a[:, i*44+40:i*44+44] = 0
    for k in range(11): g = Mat(440, 28); g.rgb = f.rgb; g.a = f.a.copy(); g.a[:, k*44:] = 0; save(g, D, 'heat_%d' % k)
def announce(D, FLAGS, second):
    m = canvas(1280, 264, 62, (40, 33, 23), inset=6, stitch=0, fade=.35)
    m.thin(.88, 5); fray(m, 63); save(m, D, 'pl_ann')
    for n, col in (('good', GOOD), ('bad', BAD), ('neutral', AMBER), ('warn', WARN)):
        q = blank(1280, 264); k = np.zeros((264, 1280), np.float32)
        for y in (26, 232):
            if n == 'bad': k = np.maximum(k, bar(q, 60, y, 720, y+7)); k = np.maximum(k, bar(q, 820, y, 1220, y+7))
            elif n == 'warn':
                for i in range(41): k = np.maximum(k, pts(q, [(44+i*29+10, y-3), (44+i*29+24, y-3), (44+i*29+14, y+11), (44+i*29, y+11)]))
            else: k = np.maximum(k, bar(q, 60, y, 1220, y+7))
        if n in ('good', 'bad'):
            u = n == 'good'; 
            for y in ((26, 232)): s = 20; d = -1 if u else 1; k = np.maximum(k, pts(q, [(770-s, y+3-d*9), (770, y+3+d*9), (770+s, y+3-d*9), (770+s, y+3-d*9+9), (770, y+3+d*9+9), (770-s, y+3-d*9+9)])) if not u else np.maximum(k, pts(q, [(770-s, y+12), (770, y-8), (770+s, y+12)]))
        save(decal(1280, 264, k, col, 8, wear=1.0, shade=2, sh=.6), D, 'an_'+n)
    for t in ('t', 'ct', 'n'):
        save(halo_(emblem_mat(t, 192), 3), D, 'em_'+t); col = dict(t=(146, 102, 38), ct=(56, 88, 122), n=(108, 98, 60))[t]
        for l, _ in FLAGS: m = tin(192, 88, col, 14+ord(l)*7, chips=.8); k, _ = setmask(m, l.upper(), 96, 145, 98, 'm', clean=True, sx=1.06); ink(m, k, CREAM, 'paint', 5, .97, .6); save(halo_(m, 3), D, 'an_l_%s_%s' % (t, l))
    q = blank(184, 94); k = np.zeros((94, 184), np.float32)
    for x in (16, 168):
        for y in (34, 50): k = np.maximum(k, pts(q, [(x-10, y-6), (x, y+3), (x+10, y-6), (x+10, y+1), (x, y+10), (x-10, y+1)]))
    save(decal(184, 94, k, (255, 122, 84), 3, wear=0, shade=2), D, 'tk_bleed')
    for s, c in words(FLAGS, second): save(word(s, 980, 100, 72, c, 3+len(s)), D, 'an_w_'+slug(s))
    for s, c in ENDS: save(word(s, 1000, 136, 100, c, 3+len(s), track=22), D, 'end_w_'+slug(s))
def end(D):
    W, H = 1400, 860; m = steel(W, H, 71, OD, inset=4, r=10, chips=.5, rust=.8, rim=9, bolts=((30, 30), (W-30, 30), (30, H-30), (W-30, H-30))); sunk(m, 46, 428, W-46, H-86, .40)
    for k in range(5):
        y = 436+k*68
        if k: m.mix((130, 126, 96), bar(m, 60, y-3, W-60, y-1.6)*.30)
    cap(m, 'TOP SOLDIERS', 80, 420, 36, CREAM, 'l', tr=26); small(m, 'KILLS', 1060, 417, 24, CREAM, track=3); small(m, 'CAPS', 1260, 417, 24, CREAM, track=3)
    for x0, tm, n, col in ((48, 't', 'PAVN', TC), (W-648, 'ct', 'US', CC)):
        sunk(m, x0, 250, x0+600, 358, .44); ink(m, bar(m, x0+4, 254, x0+14, 354), col, 'paint', 4); over(m, emblem_mat(tm, 88), x0+22, 260); small(m, n, x0+124, 316, 32, col, 'l', track=3); small(m, 'TICKETS', x0+280, 287, 20, (190, 182, 150), track=3); small(m, 'FLAGS', x0+472, 287, 20, (190, 182, 150), track=3)
    save(m, D, 'pl_end')
    for t, col in (('t', TC), ('ct', CC), ('n', GREY)):
        b = blank(W, 236); k = np.clip(bar(b, 60, 218, W-60, 226), 0, 1); q = decal(W, 236, k, col, 5, wear=1, shade=2)
        base = Mat(W, 236); base.rgb[:] = tuple(c*.42 for c in col); base.mul(1+fbm(236, W, 90, 6, 5, 3, .6)*.16+white(236, W, 7, 40, .9)*.05); e = fbm(236, W, 60, 8, 4, 5, .5)*24; xx = np.arange(W, dtype=np.float32)[None, :]; yy = np.arange(236, dtype=np.float32)[:, None]; base.a = np.clip(np.minimum(np.minimum(xx-34, W-34-xx)+e, np.minimum(yy-22, 212-yy)+e*.3)/2, 0, 1)*.80*(1-np.clip(b.wear, 0, .8)); over(base, q)
        if t != 'n': g = emblem_mat(t, 168); over(base, g, 44, 34); over(base, g, W-44-168, 34)
        save(base, D, 'end_band_'+t)
PHOS = (178, 226, 150)
LAMPS = [('idle', 'STANDBY', (176, 170, 140), 0, 0), ('laying', 'LAYING', AMBER, 116, 0), ('laid', 'LAID', GOOD, 0, 40), ('disabled', 'DISABLED', WARN, 116, 40)]
def crew(D):
    m = canvas(560, 392, 81, (46, 45, 32), inset=4, stitch=0, fade=.45); ink(m, bar(m, 10, 10, 550, 66), (30, 30, 21), 'paint', 5, .9, .5); ink(m, bar(m, 12, 65, 548, 69), AMBER, 'paint', 6, .92); cap(m, 'CREW', 32, 54, 34, CREAM, 'l', tr=30); save(m, D, 'pl_crew')
    m = steel(308, 60, 82, (158, 44, 28), inset=3, r=5, chips=.35, rust=.2, rim=0); ink(m, box(m, 9, 9, 299, 51, 3), CREAM, 'paint', 3, .75); save(m, D, 'hm_warn')
    for n, c in (('seek', AMBER), ('lock', (236, 84, 56))): m = steel(472, 60, 83, OD if n == 'seek' else (128, 34, 22), inset=3, r=5, chips=.3, rust=.3, rim=0); ink(m, box(m, 9, 9, 463, 51, 3.4), c if n == 'seek' else CREAM, 'paint', 3, .9); save(m, D, 'msl_'+n)
def board(D):
    """fire direction: a green steel desk, the map under glass, a typed card with the key and the drill"""
    W, H = 1800, 1544; m = steel(W, H, 91, (58, 60, 42), inset=4, r=12, chips=.55, rust=.8, rim=10, bolts=((30, 44), (W-30, 44), (30, H-30), (W-30, H-30)), scratch=.6); k = bar(m, 20, 100, 1308, 1388); m.mix((12, 12, 9), k); m.light(-G_(k, 3)*16, .13, .3)
    cap(m, 'FIRE DIRECTION CENTER', 66, 70, 42, CREAM, 'l', tr=30); small(m, 'PLOTTING BOARD   1:25 000   GRID A-P / 1-16', W-66, 66, 25, (200, 190, 150), 'r', 1.5); sunk(m, 1318, 98, 1786, 612, .40)
    for n, t, c, x, y in LAMPS:
        q = steel(216, 64, 92+x+y, tuple(v*.26 for v in c), inset=3, r=5, chips=.3, rust=.2, rim=0); small(q, t, 108, 41, 25, tuple(v*.62 for v in c), track=2); over(m, q, 1328+x*2, 104+y*2)
        q = steel(216, 64, 92+x+y, tuple(v*.94 for v in c), inset=3, r=5, chips=.25, rust=.1, rim=0); small(q, t, 108, 41, 25, (26, 22, 15), track=2); ink(q, box(q, 9, 9, 207, 55, 3), (26, 22, 15), 'paint', 3, .7); save(q, D, 'lamp_'+n)
    m.mix((14, 13, 9), bar(m, 1332, 270, 1772, 272)*.8); m.mix((14, 13, 9), bar(m, 1332, 434, 1772, 436)*.8)
    c = paper(468, 772, 93, (210, 199, 163), inset=5, rough=1.3, folds=(('y', .53),), age=.75); I = (30, 26, 20); typed(c, 'KEY', 28, 50, 27, (146, 36, 24)); y = 88
    for n, a, b in (('m_ret', 'your reticle', ''), ('m_lock', 'locked target,', '50 % circle'), ('m_gpos', 'your gun', ''), ('m_imp', 'last impacts', ''), ('m_msn', 'fire mission', 'from the field'), ('m_fl', 'enemy gun flash', '')):
        paste_png(c, D, n, 22, y-31, 62); typed(c, a, 100, y+(8 if not b else -3), 25, I); 
        if b: typed(c, b, 100, y+22, 25, I)
        y += 60
    ink(c, bar(c, 26, 428, 442, 430), I, 'type', 3, .6); typed(c, 'CONTROLS', 28, 470, 27, (146, 36, 24))
    for i, (a, b) in enumerate((('WASD', 'Aim'), ('SHIFT', 'Fine aim'), ('R', 'Next mark'), ('MOUSE1', 'Lock, fire'), ('E', 'Leave'))): typed(c, a, 28, 516+i*50, 25, (146, 36, 24)); typed(c, b, 142, 516+i*50, 25, I)
    sh = np.zeros((H, W), np.float32); sh[636:1398, 1326:1784] = 1; m.mul(1-G_(sh, 9)*.55); over(m, c, 1318, 624)
    sunk(m, 24, 1400, W-24, H-24, .44); save(m, D, 'pl_board')
    n = 640; yy, xx = np.mgrid[0:n, 0:n]/float(n); e = np.minimum(np.minimum(xx, 1-xx), np.minimum(yy, 1-yy)); g = Mat(n, n); g.a = (np.clip(1-e/.03, 0, 1)**2*.5).astype(np.float32); save(g, D, 'board_glass')
def cockpit(D, Z):
    """the crew's dash: hammered olive steel, wells for the two dials, engraved labels, black bezels"""
    W, H, GD, GX, GY, HX, HY, HW, RX, RY = [tuple(q*2 for q in v) if isinstance(v, tuple) else v*2 for v in Z['dash']]; G2 = 296; m = steel(W, H, 95, (62, 64, 46), inset=0, r=2, chips=.5, rust=.6, rim=0, scratch=.7); z = fbm(H, W, 11, 5, 3)*1.3; m.light(z, .07)
    P = pts(m, [(24, 2), (W-24, 2), (W-2, 30), (W-2, H), (2, H), (2, 30)]); d = cv2.distanceTransform((P > .5).astype(np.uint8), cv2.DIST_L2, 5); m.light(st(0, 7, d)*9, .13); m.a = P
    for x in GX: k = disc(m, x+GD/2, GY+GD/2, GD/2+5); m.light(-G_(k, 3)*14, .13, .3); m.mix((13, 13, 10), k)
    for x in (22, W-22):
        for y in (H-24,): q = disc(m, x, y, 7); m.mix((96, 94, 76), q); m.light(G_(q, 1.4)*7, .14); m.mix((22, 20, 14), q*np.clip(1.4-np.abs((np.arange(W)[None, :]-x)*.5+(np.arange(H)[:, None]-y)*.86), 0, 1))
    small(m, 'AIRFRAME', HX-12, HY+18, 20, CREAM, 'r', .6); k = bar(m, HX-6, HY-6, HX+HW+6, HY+26); m.mix((9, 9, 7), k); m.light(-G_(k, 1.6)*8, .12, .3)
    q = steel(128, 52, 96, (64, 22, 15), inset=2, r=4, chips=.3, rust=.2, rim=0); small(q, 'RTB', 64, 37, 30, (150, 62, 44), track=3); i = q.image(0).resize((108, 44), Image.LANCZOS); a = np.asarray(i, np.float32); q = Mat(108, 44); q.rgb = a[..., :3].copy(); q.a = a[..., 3]/255; over(m, q, RX, RY); save(m, D, 'dash')
    q = steel(128, 52, 96, (206, 62, 36), inset=2, r=4, chips=.25, rust=.1, rim=0); small(q, 'RTB', 64, 37, 30, (255, 240, 214), track=3); save(q, D, 'rtb_on')
    f = Mat(440, 28); f.a[:] = 1
    f.rgb[:] = GOOD
    for i in range(20): f.a[:, i*22+19:i*22+22] = 0
    f.light(np.tile(st(0, 6, np.minimum(np.arange(28), 27-np.arange(28)).astype(np.float32))[:, None], (1, 440))*5, .10)
    for k in range(21): g = Mat(440, 28); g.rgb = f.rgb*(np.array(WARN if k < 7 else AMBER if k < 11 else GOOD, np.float32)/np.array(GOOD, np.float32)); g.a = f.a.copy(); g.a[:, k*22:] = 0; save(g, D, 'hp_%d' % k)      # one colour for the whole bar, by what is left
    fc = (22, 26, 20); w1 = (-.118, -.236, .118, -.095)
    save(dialface(G2, [(v, str(v)) for v in range(10)]+[(10, '')], 0, 360, 5, 'RADAR ALT', 'x 10 M', (), fc, PHOS, .098, 4, .68, w1, ty=.12, uy=.19), D, 'g_alt')
    save(ring_mat(G2, .915, (74, 74, 62), 6), D, 'g_bezel')
    p = os.path.join(D, 'g_bezel_ai.png')                              # keeps the horizon's scale and aircraft; nothing outside the ring
    if os.path.exists(p):
        o = np.asarray(Image.open(p).convert('RGBA'), np.float32); yy, xx = np.mgrid[0:G2, 0:G2]; rr = np.hypot(xx+.5-148, yy+.5-148)/148; b = st(.965, .99, rr)[..., None]; n = np.dstack([o[..., :3], np.zeros((G2, G2))]); Image.fromarray((o*(1-b)+n*b).round().clip(0, 255).astype(np.uint8), 'RGBA').save(p)
    p = os.path.join(D, 'tape_frame.png')
    if os.path.exists(p):
        w, h = 648, 172; o = np.asarray(Image.open(p).convert('RGBA'), np.float32); t = steel(w, h, 98, (58, 60, 42), inset=0, r=2, rim=0, chips=.4, rust=.5); a = np.maximum(bar(t, 8, 8, w-8, 100)-bar(t, 24, 24, w-24, 84), 0); b = bar(t, w/2-76, 112, w/2+76, 170); z = cv2.distanceTransform(((a+b) > .5).astype(np.uint8), cv2.DIST_L2, 5); t.light(st(0, 5, z)*7, .14); t.mix((9, 11, 8), bar(t, w/2-66, 121, w/2+66, 161)); t.a = np.clip(a+b, 0, 1); g = Mat(w, h); g.rgb = o[..., :3].copy(); g.a = o[..., 3]/255*(1-np.clip(b+bar(g, 0, 100, w, h), 0, 1)); over(g, t); ink(g, pts(g, [(w/2-15, 12), (w/2+15, 12), (w/2, 46)]), AMBER, 'paint', 3); g.a = np.maximum(g.a, pts(g, [(w/2-15, 12), (w/2+15, 12), (w/2, 46)])); save(g, D, 'tape_frame')
def draw(D, flags, info_w, info_h, second=(), sizes=None):
    """all of them into D, the plates for `sizes` (mv_hud.py SIZES, display px) (mv_hud.py has drawn the needles, tapes, board marks and the helmet sight's lines there before)"""
    from multiprocessing import Pool
    with Pool(4) as p: [r.get() for r in [p.apply_async(f, a) for f, a in ((objective, (D, flags, sizes)), (boxes, (D, info_w, info_h, sizes)), (announce, (D, flags, second)), (end, (D,)), (crew, (D,)), (board, (D,)), (cockpit, (D, sizes)))]]
    resight(D)
