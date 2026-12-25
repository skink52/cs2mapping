"""WARFARE Display: the drawn letters. Original outlines, y up, cap height 1000 (build_display.py scales to font units).

Rules of the drawing
- tall headline letters, thick 198 / thin 116, short square feet;
- serifs and arm ends are straight blunt wedges (a wood letter with thorns would break in the press);
- every closed counter is cut with a flat chisel: square foot, two straight shoulders, flat head, like a round in its case;
- high waist: middle bars sit at 0.52-0.66, the bar of A below 0.29.  The band 0.31-0.49 holds only stems and legs, so the
  front line can cross a word there without hurting a letter."""
from .geo import *
H = 1000; S = 198; T = 116; SP = 27; SH = 74; TIP = 30; OV = 10
L0 = 52
def serif_stem(x0, x1, y0=0, y1=H, l0=SP, r0=SP, l1=SP, r1=SP, w=0):
    m = (y0+y1)/2; d = f'M{x0-l0} {y0} L{x1+r0} {y0} '
    d += f'L{x1+r0} {y0+TIP} L{x1} {y0+SH} ' if r0 else f'L{x1} {y0+SH} '
    d += f'Q{x1-w} {m} {x1} {y1-SH} '
    d += (f'L{x1+r1} {y1-TIP} L{x1+r1} {y1} ' if r1 else f'L{x1} {y1} ') + f'L{x0-l1} {y1} '
    d += f'L{x0-l1} {y1-TIP} L{x0} {y1-SH} ' if l1 else f'L{x0} {y1-SH} '
    d += f'Q{x0+w} {m} {x0} {y0+SH} ' + (f'L{x0-l0} {y0+TIP} L{x0-l0} {y0}Z' if l0 else f'L{x0} {y0}Z')
    return path(d)
def cart(x, y0, w, h, nose=None, foot=None):
    n = min(w*.92, h*.46); f = foot if foot is not None else min(w*.16, 22); t = y0+h-n; k = w*.27
    return poly((x+f, y0), (x+w-f, y0), (x+w, y0+f), (x+w, t), (x+w-k, y0+h), (x+k, y0+h), (x, t), (x, y0+f)) if f else poly((x, y0), (x+w, y0), (x+w, t), (x+w-k, y0+h), (x+k, y0+h), (x, t))
def dshape(x0, x1, y0, y1, r0, r1, k=.58, fl=.34):
    """bowl: flat left, right side rounded with radius r0 (bottom) r1 (top)"""
    w = x1-x0; c = x0+w*fl; rx = x1-c
    return path(f'M{x0} {y0} L{c} {y0} C{c+rx*k} {y0} {x1} {y0+r0*(1-k)} {x1} {y0+r0} L{x1} {y1-r1} C{x1} {y1-r1*(1-k)} {c+rx*k} {y1} {c} {y1} L{x0} {y1}Z')
def oval(x0, x1, y0, y1, r=300, k=.58, r1=None):
    m = (x0+x1)/2; h = (x1-x0)/2; q = h*k; a = r*(1-k); r1 = r1 or r; b = r1*(1-k)
    return path(f'M{m} {y0} C{m+q} {y0} {x1} {y0+a} {x1} {y0+r} L{x1} {y1-r1} C{x1} {y1-b} {m+q} {y1} {m} {y1} C{m-q} {y1} {x0} {y1-b} {x0} {y1-r1} L{x0} {y0+r} C{x0} {y0+a} {m-q} {y0} {m} {y0}Z')
def slant(xb, xt, w, y0=0, y1=H, wt=None): return poly((xb, y0), (xb+w, y0), (xt+(wt or w), y1), (xt, y1))
def wedge(xb, xt, w, sl, sr, top=False, wt=None):
    """blunt wedge serif on a slanted stroke (slant(xb, xt, w)); sl/sr how far the tips reach"""
    wt = wt or w; X = lambda y, r: (xb+w*r) + ((xt+wt*r)-(xb+w*r))*y/H
    y = [0, TIP, SH] if not top else [H, H-TIP, H-SH]
    return poly((X(y[0], 0)-sl, y[0]), (X(y[0], 1)+sr, y[0]), (X(y[0], 1)+sr, y[1]), (X(y[2], 1), y[2]), (X(y[2], 0), y[2]), (X(y[0], 0)-sl, y[1]))
def armT(x, xe, y=H, d=290, t=T, dn=1):
    """top arm: thin bar, end is a straight blunt wedge falling d"""
    Y = (lambda v: v) if dn == 1 else (lambda v: H-v)
    p = [(x, y), (xe, y), (xe+8, y-d), (xe-24, y-d), (xe-150, y-t), (x, y-t)]
    return poly(*[(a, Y(b)) for a, b in p])
def armB(x, xe, d=300, t=T): return armT(x, xe, H, d, t, -1)
def armM(x, xe, y=592, t=T*.94, h=86):
    return poly((x, y-t/2), (xe-72, y-t/2), (xe-26, y-h), (xe, y-h), (xe, y+h), (xe-26, y+h), (xe-72, y+t/2), (x, y+t/2))
def beakT(x0, x1, y1, d, t=T): return None

G = {}
def g(n, adv, *add, sub=()): G[n] = (cut(union(*add), *sub), adv)
def st(x=L0, **k): return serif_stem(x, x+S, **k)
R0 = L0+S                                            # right edge of a left stem
TK = 226; TN = 122

g('I', 314, st())
g('H', 690, st(), st(690-R0), rect(R0-20, 536, 690-R0+20, 536+T))
g('L', 520, st(r0=0), armB(L0+60, 498, 330))
g('E', 548, st(r0=0, r1=0), armT(L0+60, 506), armM(R0-20, 446), armB(L0+60, 514))
g('F', 520, st(r1=0), armT(L0+60, 502), armM(R0-20, 442))
g('T', 580, serif_stem(290-S/2, 290+S/2, l1=0, r1=0), armT(290, 552), flip(armT(290, 552), 580))
def A(w=640, bar=160):
    lt = (62, 236, TN); rt = (w-46-TK, 236, TK)
    return union(slant(*lt), slant(*rt), rect(160, bar, w-170, bar+T*.9), wedge(*lt, 32, 32), wedge(*rt, 30, 22))
def W(w=962):
    a = (190, 44, TK); c = (590, 418, TK); b = (190+TK-TN, 418+TK-TN-6, TN); d = (590+TK-TN, 796, TN)
    p = union(slant(*a), slant(*b), slant(*c), slant(*d), wedge(*a, 28, 26, True), wedge(*d, 34, 30, True), wedge(*c, 26, 0, True))
    return p
g('A', 640, A()); g('W', 962, W())
def bowlR(x1=586, y0=482, r0=200, r1=230, x0=L0+40): return dshape(x0, x1, y0, H, r0, r1)
def ctr(x1, y0, y1, th=S-14, x0=None): 
    x0 = R0 if x0 is None else x0; return cart(x0, y0, x1-th-x0, y1-y0)
g('P', 604, st(r1=0), bowlR(590, 420, 230), sub=[ctr(590, 420+T, H-T+4)])
def leg(xt=296, xb=412, w=214, y=560):
    f = lambda v: xt+(xb-xt)*(1-v/y)
    return poly((xb, 0), (xb+w+18, 0), (xb+w+18, TIP), (f(SH)+w, SH), (xt+w, y), (xt, y))
g('R', 654, st(r1=0), bowlR(), leg(), sub=[ctr(586, 482+T, H-T+6)])
g('D', 654, st(r0=0, r1=0), dshape(L0+40, 618, 0, H, 300, 300), sub=[ctr(618, T, H-T+4, S-4)])
g('B', 642, st(r0=0, r1=0), dshape(L0+40, 584, 500, H, 190, 200), dshape(L0+40, 610, 0, 560, 230, 200),
  sub=[ctr(584, 576, H-T+4, S-18), ctr(610, T, 470, S-6)])

# ---- round letters
def rnd(x0, x1, y0=-OV, y1=H+OV, r=300, th=S, t=T, r1=None): return oval(x0, x1, y0, y1, r, .58, r1), cart(x0+th, y0+t, x1-x0-2*th, y1-y0-2*t+16)
def O(x1=626): a, c = rnd(34, x1); return cut(a, c)
g('O', 660, O())
g('Q', 660, O(), poly((330, 40), (470, 150), (640, -90), (640, -140), (470, -140)))
def C(x1=604, lo=352, hi=668):
    a, c = rnd(34, x1, th=S)
    m = (34+S)+(x1-34-2*S)*.5
    return cut(a, c, poly((m, lo+40), (x1+60, lo-26), (x1+60, hi+20), (m, hi-30)))
g('C', 620, C())
g('G', 640, C(604, 300, 668), poly((394, 60), (520, 120), (560, 280), (604, 300), (604, 484), (336, 484), (336, 484-T*.86), (394, 484-T*.86)))
def Sh():
    """round shoulders, a straight spine, the same chiselled counters and slanted ends as C"""
    return path('M382 668 L580 700 L580 716 C580 902 484 1010 307 1010 C130 1010 34 902 34 740 C34 598 84 522 230 430 L330 367 L382 325 L382 196 L350 112 L264 112 L232 196 L232 340 L34 308 L34 284 C34 98 130 -10 307 -10 C484 -10 580 98 580 260 C580 402 530 478 384 570 L284 633 L232 675 L232 804 L264 888 L350 888 L382 804 Z')
g('S', 608, Sh())
def bullet_down(x, w, y0, y1, n=None): return xf(cart(0, 0, w, y1-y0, nose=n or w*1.6, foot=0), 1, 0, 0, -1, x, y1)
def Uh():
    x1 = 612; sh = path(f'M{L0} {H} L{L0} 260 C{L0} 70 160 {-OV} 336 {-OV} C512 {-OV} {x1} 70 {x1} 260 L{x1} {H}Z')
    a = cut(sh, bullet_down(L0+S, x1-TN-14-L0-S, T, H+40, 250))
    return union(a, poly((L0-SP, H), (L0+S+SP, H), (L0+S+SP, H-TIP), (L0+S, H-SH), (L0, H-SH), (L0-SP, H-TIP)), poly((x1-TN-14-52, H), (x1+44, H), (x1+44, H-TIP), (x1, H-SH), (x1-TN-14, H-SH), (x1-TN-66, H-TIP)))
g('U', 668, Uh())
g('J', 474, poly((222-SP, H), (420+SP, H), (420+SP, H-TIP), (420, H-SH), (420, 220), (222, 220), (222, H-SH), (222-SP, H-TIP)), cut(oval(14, 420, -OV, 470, 220), poly((150, 500), (222, 500), (222, 180), (206, T), (166, T), (150, 180)), rect(0, 270, 222, 560)))
# ---- diagonals
def V():
    a = (206, 40, TK); d = (206+TK-TN, 446, TN)
    return union(slant(*a), slant(*d), wedge(*a, 34, 40, True), wedge(*d, 54, 44, True))
g('V', 620, V())
def Y():
    c = 296; a = [(c-S/2+3, 440), (c+S/2-3, 440), (40+TK, H), (40, H)]
    return union(poly(*a), poly((c-10, 440), (c+S/2, 470), (560, H), (560-TN, H)), serif_stem(c-S/2, c+S/2, 0, 470, l1=0, r1=0),
                 poly((4, H), (302, H), (302, H-TIP), (282.7, H-SH), (61.2, H-SH), (4, H-TIP)), poly((386, H), (606, H), (606, H-TIP), (537, H-SH), (418, H-SH), (386, H-TIP)))
g('Y', 610, Y())
def X():
    a = (352, 48, TK+4); b = (56, 424, TN)
    return union(slant(*a), slant(*b), wedge(*a, 34, 40, True), wedge(*a, 44, 30), wedge(*b, 44, 48), wedge(*b, 50, 44, True))
g('X', 618, X())
def K():
    x = R0-12
    return union(st(), poly((x, 556), (446, H), (446+TN+4, H), (340, 476), (x, 424)), poly((326, 556), (408, 0), (408+TK, 0), (428, 690)),
                 poly((388, H), (616, H), (616, H-TIP), (539.2, H-SH), (411.4, H-SH), (388, H-TIP)), poly((408, 0), (408+TK+16, 0), (408+TK+16, TIP), (612, SH), (397, SH)))
g('K', 652, K())
def N():
    x1 = 640
    return union(serif_stem(L0+8, L0+8+TN, 0, H, 48, 48, 0, 0, 0), serif_stem(x1-TN, x1, 0, H, 0, 0, 48, 44, 0), poly((L0+8, H), (L0+230, H), (x1, 0), (x1-218, 0)), poly((L0-34, H), (L0+230, H), (L0+230, H-60), (L0+8, H-SH), (L0-34, H-TIP)))
g('N', 696, N())
def M():
    w = 930; rs = w-52-S; a = (356, 58, TK); b = (356+TK-TN, rs+44, TN)
    return union(serif_stem(L0+8, L0+8+TN, 0, H, 48, 48, 0, 0, 0), serif_stem(rs, rs+S, l1=0), slant(*a), slant(*b),
                 poly((L0-34, H), (L0+232, H), (L0+232, H-60), (L0+8, H-SH), (L0-34, H-TIP)))
g('M', 930, M())
g('Z', 560, poly((34, 0), (34+TK+16, 0), (526, H), (526-TK-16, H)), xf(armT(0, 500, d=280), -1, 0, 0, 1, 540), armB(30, 524, 300))
# ---- figures: one width
F = 596
g('0', F, cut(oval(34, F-34, -OV, H+OV, 290), cart(34+S-10, T-OV, F-68-2*S+20, H+2*OV-2*T+16)))
g('1', F, serif_stem(210, 210+S, 0, H, 84, 84, 0, 0), poly((210, H), (300, H), (300, 780), (110, 700), (84, 700), (84, 790)))
BX = F-36
def bowl5(): return cut(oval(30, BX, -OV, 640, 240), cart(30+S-8, T-OV, BX-30-2*S+16, 640-2*T+OV+20), rect(0, 292, 296, 544))
def two():
    a = cut(oval(34, BX, 420, H+OV, 250), cart(34+S-8, 560, BX-34-2*S+16, H+OV-T-560+16), rect(0, 380, BX-S+8, 676), rect(0, 380, 600, 640))
    return union(a, poly((40, 0), (40, 150), (BX-S+8, 640), (BX-S+8, 720), (BX, 720), (BX, 640), (276, T), (276, 0)), armB(40, F-44, 300))
g('2', F, two())
g('3', F, union(cut(bowl5(), poly((0, 500), (194, 500), (194, 540), (290, 706), (0, 706))), poly((BX-10, H), (BX-10, H-T), (380, 590), (380, 540), (194, 540), (392, H-T)), xf(armT(0, 470, d=250), -1, 0, 0, 1, BX-10)))
g('4', F, serif_stem(300, 300+S, 0, H, 40, 40, 0, 0), poly((20, 250), (20, 250+T), (300, H), (430, H), (166, 250+T), (F-14, 250+T), (F-14, 250)))
g('5', F, union(bowl5(), poly((70, 544), (70, H), (186, H), (186, 640), (297, 640), (310, 560), (310, 544)), armT(80, F-56, d=250, t=T+20)))
def six(cs=None):
    o = union(cut(oval(34, BX, -OV, H+OV, 290), rect(236, -40, 700, 712)), oval(34, BX, -OV, 640, 240))
    return union(o, rect(200, 560, 297, 640))
CW = BX-34-2*S+16; CXX = 34+S-8
g('6', F, cut(six(), cart(CXX, T-OV, CW, 640-2*T+OV+20), union(cart(CXX, 640, CW, H+OV-T-640+16, foot=0), poly((CXX, 640), (640, 640), (640, 712), (CXX, 712)))))
g('7', F, slant(150, F-40-S-20, S+20), xf(armT(0, 516, d=290), -1, 0, 0, 1, F-40), wedge(150, F-40-S-20, S+20, 40, 40))
g('8', F, cut(union(oval(44, F-44, 480, H+OV, 220), oval(28, F-28, -OV, 570, 230)), cart(44+S-20, 484+T-8, F-88-2*S+40, H+OV-T-484-T+24), cart(28+S-14, T-OV, F-56-2*S+28, 470-T+OV)))
def nine():
    o = xf(six(), -1, 0, 0, -1, F-2, H)
    return cut(o, cart(CXX, H-640+T, CW, 640-2*T+OV+20), xf(cart(CXX, 640, CW, H+OV-T-640+16, foot=0), 1, 0, 0, -1, 0, H), poly((CXX+CW, 360), (-60, 360), (-60, 288), (CXX+CW, 288)))
g('9', F, nine())
# ---- marks
sq = lambda x, y, s=170: poly((x+16, y), (x+s-16, y), (x+s, y+16), (x+s, y+s-16), (x+s-16, y+s), (x+16, y+s), (x, y+s-16), (x, y+16))
com = lambda x, y: union(sq(x, y), poly((x+50, y+10), (x+170, y+60), (x+96, y-130), (x+30, y-130)))
g('.', 250, sq(40, 0)); g(',', 250, com(40, 0)); g(':', 250, sq(40, 60), sq(40, 480)); g(';', 250, com(40, 60), sq(40, 480))
ex = poly((40, H), (230, H), (230, H-60), (172, 268), (98, 268), (40, H-60))
g('!', 270, ex, sq(50, 0)); g('\'', 210, poly((30, H), (180, H), (180, H-40), (134, 640), (76, 640), (30, H-40))); g('"', 380, poly((30, H), (170, H), (128, 640), (72, 640)), poly((210, H), (350, H), (308, 640), (252, 640)))
def quest():
    a = cut(oval(16, 530, 420, H+OV, 250), cart(16+S-8, 560, 514-2*S+16, H+OV-T-560+16), rect(-20, 380, 530-S+8, 676), rect(-20, 380, 600, 640))
    return union(a, poly((168, 268), (346, 268), (354, 390), (530, 640), (530, 720), (340, 720), (340, 640), (168, 430)), sq(172, 0))
g('?', 540, quest())
g('-', 380, rect(40, 430, 340, 560)); g('\u2014', 840, rect(30, 430, 810, 560)); g('\u2026', 690, sq(40, 0), sq(260, 0), sq(480, 0)); g('\u00b0', 330, oval(20, 310, 710, H, 130), sub=[rect(118, 806, 212, 904)])
quo = poly((30, H), (180, H), (180, H-70), (112, 690), (40, 690), (88, H-130), (30, H-130)); g('\u2019', 220, quo); g('\u2018', 220, xf(quo, -1, 0, 0, -1, 212, 1690)); g('\u201d', 420, quo, move(quo, 200)); g('\u201c', 420, xf(quo, -1, 0, 0, -1, 212, 1690), xf(quo, -1, 0, 0, -1, 412, 1690))
g('[', 300, rect(60, -120, 176, H+60), rect(60, H-50, 280, H+60), rect(60, -120, 280, -10)); g(']', 300, rect(124, -120, 240, H+60), rect(20, H-50, 240, H+60), rect(20, -120, 240, -10))
g('\u2013', 560, rect(30, 430, 530, 560)); g('/', 440, slant(10, 290, 140, -60, H+40)); g('+', 520, rect(40, 440, 480, 560), rect(200, 280, 320, 720))
par = cut(oval(30, 560, -120, H+100, 420), oval(190, 700, -40, H+20, 420)); par = clip(par, rect(0, -200, 262, H+200))
g('(', 290, par); g(')', 290, flip(par, 290)); g('=', 500, rect(40, 560, 460, 670), rect(40, 330, 460, 440))
g('%', 900, cut(oval(20, 380, 480, H+OV, 180), cart(150, 580, 100, 330)), cut(oval(520, 880, -OV, 520, 180), cart(650, 90, 100, 330)), slant(240, 560, 100))
g('*', 420, *[xf(rect(-44, -190, 44, 190), math.cos(a), math.sin(a), -math.sin(a), math.cos(a), 210, 790) for a in (0, math.pi/3, -math.pi/3)])
g('<', 440, poly((30, 450), (400, 720), (400, 580), (200, 450), (200, 450), (400, 320), (400, 180))); g('>', 440, flip(G['<'][0], 440)); g(' ', 250)
# ---- accents (cap height + 60)
ac = dict(acute=poly((-70, 1070), (60, 1070), (170, 1230), (0, 1230)), grave=poly((70, 1070), (-60, 1070), (-170, 1230), (0, 1230)), circ=poly((-190, 1070), (-60, 1070), (0, 1130), (60, 1070), (190, 1070), (60, 1230), (-60, 1230)),
          diaer=union(sq(-180, 1070, 140), sq(40, 1070, 140)), tilde=poly((-190, 1080), (-190, 1180), (-80, 1220), (70, 1170), (190, 1230), (190, 1130), (80, 1080), (-70, 1130)), breve=cut(oval(-160, 160, 1060, 1400, 150), oval(-70, 70, 1150, 1500, 70), rect(-300, 1230, 300, 1600)), dotb=sq(-75, -230, 150), ring=cut(oval(-110, 110, 1050, 1270, 110), oval(-45, 45, 1115, 1205, 45)))
CX = dict(A=350, E=270, I=157, O=324, U=332, N=348, C=330, Y=296)
ACC = {'\u00c9': 'E acute', '\u00c8': 'E grave', '\u00ca': 'E circ', '\u00cb': 'E diaer', '\u00c0': 'A grave', '\u00c1': 'A acute', '\u00c2': 'A circ', '\u00c4': 'A diaer', '\u00c3': 'A tilde', '\u00c5': 'A ring', '\u0102': 'A breve', '\u00d3': 'O acute', '\u00d2': 'O grave', '\u00d4': 'O circ', '\u00d6': 'O diaer', '\u00d5': 'O tilde',
       '\u00da': 'U acute', '\u00d9': 'U grave', '\u00db': 'U circ', '\u00dc': 'U diaer', '\u00cd': 'I acute', '\u00cc': 'I grave', '\u00ce': 'I circ', '\u00cf': 'I diaer', '\u00d1': 'N tilde', '\u00dd': 'Y acute', '\u1ea0': 'A dotb', '\u1ecc': 'O dotb'}
ac['caron'] = poly((-190, 1230), (-60, 1230), (0, 1170), (60, 1230), (190, 1230), (60, 1070), (-60, 1070)); ac['dota'] = sq(-70, 1070, 140); CX.update({c: round((bounds(G[c][0])[0]+bounds(G[c][0])[2])/2) for c in 'SZR'})
ACC.update({'\u010c': 'C caron', '\u0106': 'C acute', '\u0160': 'S caron', '\u015a': 'S acute', '\u017d': 'Z caron', '\u0179': 'Z acute', '\u017b': 'Z dota', '\u0143': 'N acute', '\u0147': 'N caron', '\u011a': 'E caron', '\u0158': 'R caron'})
for u, v in ACC.items():
    b, a = v.split(); G[u] = (union(G[b][0], move(ac[a], CX[b])), G[b][1])
G['\u00c7'] = (union(G['C'][0], poly((300, 20), (400, 20), (390, -60), (430, -140), (330, -220), (220, -200), (300, -120))), G['C'][1])
G['\u0110'] = (union(G['D'][0], rect(0, 470, 330, 570)), G['D'][1])
G['\u0141'] = (union(G['L'][0], poly((-20, 400), (-20, 520), (330, 680), (330, 560))), G['L'][1])
_a = cut(union(oval(84, 470, 500, H+OV, 190), oval(20, 530, -OV, 590, 230)), cart(230, 640, 96, 262), cart(20+S-14, T-OV, 150, 330))
G['&'] = (union(_a, poly((240, 560), (440, 0), (690, 0), (690, TIP), (640, SH), (420, 560)), poly((480, 250), (560, 410), (540, 436), (540, 462), (720, 462), (720, 436), (680, 410), (560, 160))), 730)
G['\u00b7'] = (sq(60, 420, 150), 270)
horn = poly((0, 0), (110, 40), (150, 200), (150, 250), (20, 250), (20, 180), (-60, 120)); G['\u01af'] = (union(G['U'][0], move(horn, 620, 870)), 760); G['\u01a0'] = (union(G['O'][0], move(horn, 540, 830)), 690)
def word(s, gap=0, kern={}, alt={}):
    x = 0; o = []
    for i, ch in enumerate(s):
        p, a = G[alt.get(i, ch)]; o.append(move(p, x)); x += a+gap+kern.get(s[i:i+2], 0)
    return union(*o), x-gap

# ---------------------------------------------------------------- the mark
KW = {'WA': -152, 'AR': 14, 'RF': 12, 'FA': -96, 'RE': 12}
def ribbon(pts, w):
    """even-width band along a polyline, mitred"""
    n = len(pts); L = []; R = []
    for i in range(n):
        d = []
        if i: d.append(np.subtract(pts[i], pts[i-1]))
        if i < n-1: d.append(np.subtract(pts[i+1], pts[i]))
        u = [v/np.hypot(*v) for v in d]; t = sum(u); t = t/np.hypot(*t); m = np.array([-t[1], t[0]]); k = 1/max(.4, float(m @ np.array([-u[0][1], u[0][0]])))
        L.append(tuple(np.array(pts[i])+m*w/2*k)); R.append(tuple(np.array(pts[i])-m*w/2*k))
    return poly(*(L+R[::-1]))
LO, HI = 338, 432
def strokes(p, y=395):
    """where the letters stand at height y: [(x0, x1)], so that the line only ever turns inside a stroke"""
    b = bounds(p); w = int(b[2])+80; m = raster(p, w, 1100, 1, 0, 1050, ss=1)[1050-y] > .5; d = np.flatnonzero(np.diff(np.r_[0, m, 0].astype(int))); return [(a, c) for a, c in zip(d[::2], d[1::2]) if c-a > 60]
def front(kind, x, w=42, p=None):
    """the front line of a war across WARFARE, x units wide.  step: broad bays, the series; trench: every fire bay and traverse,
    1917; river: the bend of the Song Mua, 1968; teeth: tank obstacles, the third map"""
    a, b = -90, x+90
    if kind == 'river': t = np.linspace(0, 1, 160); return ribbon(list(zip(a+(b-a)*t, (LO+HI)/2+4+76*np.sin(t*math.pi*2*max(1, x/2050)+2.5))), w*1.1)
    q = strokes(p); m = [(c+d)/2 for c, d in q]; cx = q[2][0]+112                      # strokes: W a, b, c+d; A l, r; R stem, leg; F; A l, r; R stem, leg; E
    if kind == 'step': at, y = [cx, m[5], m[7], m[10]], LO
    elif kind == 'trench': at, y = [m[0], cx, m[4], m[6], m[7], m[9], m[11], m[12]], HI
    else:
        r = [(a, LO)]
        for c in (m[0], cx, m[4], m[5], m[7], m[9], m[10], m[12]): r += [(c-72, LO), (c, HI+20), (c+72, LO)]
        return ribbon(r+[(b, LO)], w*.9)
    r = [(a, y)]
    for c in at: r.append((c, y)); y = LO if y == HI else HI; r.append((c, y))
    return ribbon(r+[(b, y)], w)
def mark(kind='step', w=42, text='WARFARE'):
    p, x = word(text, 0, KW)
    if kind:
        f = front(kind, x, w, p); fb = lambda c: (lambda r: float(np.mean(np.flatnonzero(r))) if r.any() else LO)(raster(xf(f, e=-c+5), 10, 900, 1, 0, 900, ss=1)[:, 5] > .5)
        o = [0]; [o.append(o[-1]+G[c][1]+KW.get(text[i:i+2], 0)) for i, c in enumerate(text)]
        for i, c in enumerate(text):                       # crotches that would end just above the line end on it
            if c == 'W': x0, x1, t = 436, 540, 480
            elif c == 'R': x0, x1, t = R0-20, 350, 500
            else: continue
            yl = 900-fb(o[i]+(x0+x1)/2); p = union(p, rect(o[i]+x0, yl, o[i]+x1, t))
        return cut(p, f), x
    return p, x
