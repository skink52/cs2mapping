"""The machines, small kit and signs of the new mines (baked atlases mine_kit and mine_signs, 2048 each), plus trucks, winch, hoist and lamps in tiling materials.
usage: python build_mine_kit.py [--out <addon folder>] [--only kit,signs,old,soup,dyn]      about 9 minutes on the processor. Files only, nothing compiled. AI-generated (Claude) for skink52.
27 Dec 2026: the tubs, hoist and winch are the old mine's (grey wood), a tub of pit props, the old mine's oil lamp, its date boards, tally and two Dutch boards (atlas signs_mine_old, 1024); dyn = the prop_dynamic copies the charge takes away.
  Second round: the boards at the charge say to keep out (nothing can be cut any more), the dates 1887, 1891 and 1898 have other seeds (the brush ran dry in the 8: it read as a 5), a bulb on a longer flex (mine_bulb_mid).
  Third round: a small c for the German broken script; a letter that is missing in a face stops the build (letters())."""
import argparse, json, math, os, sys, time
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import mine_paths                                          # noqa: E402
import geo, bake, build_prop, modelio, tw_kit as T      # noqa: E402
import p_signs as S                                        # noqa: E402
import build_mine as BM, mine_geo as MG                     # noqa: E402
from mine_geo import Soup, rot                             # noqa: E402
R_ = geo.rot


# ---------------------------------------------------------------- baked: pump, charge, exploder, geophone
def pump(k):
    """oil engine and three-throw pump on one timber bed: 126 x 80 x 104; x along the bed, the wall behind at -y"""
    for y in (-24, 24):
        with k.use(gx=1, mud=7, seed=abs(y)): k.box(-63, y - 6, 0, 63, y + 6, 9, 'oak', bev=.6)
    for x in (-54, -18, 22, 56):
        with k.use(gy=1, mud=8, seed=x + 100): k.box(x - 5, -38, 9, x + 5, 38, 15, 'oak', bev=.5, axis='y')
    with k.use(smear=.3, oil=.8, seed=3):                  # engine: crankcase, cylinder with its water hopper
        k.box(-50, -13, 15, -12, 13, 33, 'green', bev=1.2, corner=2); k.box(-46, -10, 33, -24, 10, 40, 'green', bev=1.0, corner=2)
        k.turn([(0, 0), (0, 10), (26, 10), (26, 0)], 'green', 24, 'x', (-20, 0, 31)); k.box(-14, -13, 34, 8, 13, 56, 'green', bev=.8, corner=1.5); k.box(-12, -11, 55.8, 6, 11, 56.6, 'dark', bev=.05)
        for x in (-19, 7): k.turn([(-1.4, 0), (-1.4, 12), (1.4, 12), (1.4, 0)], 'dark', 24, 'x', (x, 0, 31)); k.bolts([(x + 1.4, 10.4 * math.cos(a), 31 + 10.4 * math.sin(a)) for a in np.arange(8) * math.pi / 4], (1, 0, 0), r=.8, h=.6, mat='steel')
        k.rod((-33, -36, 34), (-33, 36, 34), 2.2, 'steel', n=14)
        for y in (-22, 22):                                # flywheels, six spokes
            k.turn([(-3, 22.5), (-3, 27), (3, 27), (3, 22.5), (-3, 22.5)], 'black', 40, 'y', (-33, y, 34)); k.turn([(-4, 0), (-4, 5), (4, 5), (4, 0)], 'black', 16, 'y', (-33, y, 34))
            for i in range(6): a = i * math.pi / 3 + .3; k.rod((-33 + 4 * math.cos(a), y, 34 + 4 * math.sin(a)), (-33 + 23.5 * math.cos(a), y, 34 + 23.5 * math.sin(a)), 1.7, 'black', r1=1.3, n=8, caps=False)
        k.turn([(0, 0), (0, 3.4), (5, 3.4), (6, 1.8), (9, 1.8), (9, 0)], 'copper', 14, 'z', (2, 0, 56)); k.pipe([(-8, 13, 46), (-8, 20, 48), (-8, 22, 60), (-8, 22, 96)], 1.8, 'burnt', n=10, steps=5); k.turn([(0, 2.6), (12, 4.4), (22, 4.4), (30, 2.4)], 'burnt', 14, 'z', (-8, 22, 62))
        k.box(-52, -30, 48, -30, -18, 62, 'dark', bev=.6, corner=1); k.turn([(0, 1.6), (1.4, 1.6), (1.4, 0)], 'brass', 12, 'z', (-41, -24, 62)); k.pipe([(-36, -20, 48), (-34, -14, 42), (-26, -10, 40)], .5, 'copper', n=6)
        for x in (-50, -32): k.box(x - 1, -29, 40, x + 1, -27, 48, 'dark', bev=.1)
    with k.use(smear=.3, seed=9):                          # the belt from the engine's pulley to the pump's
        k.pipe([(-33, 31.5, 60.6), (20, 31.5, 57.8)], 1, 'leather', steps=1, sec=[(-2.6, -.25), (2.6, -.25), (2.6, .25), (-2.6, .25)], up=(0, 0, 1)); k.pipe([(-33, 31.5, 8.4), (20, 31.5, 25.6)], 1, 'leather', steps=1, sec=[(-2.6, -.25), (2.6, -.25), (2.6, .25), (-2.6, .25)], up=(0, 0, 1))
    k.turn([(-3.2, 22), (-3.2, 26.5), (3.2, 26.5), (3.2, 22), (-3.2, 22)], 'black', 36, 'y', (-33, 31.5, 34)); k.turn([(-3.2, 13.5), (-3.2, 16), (3.2, 16), (3.2, 13.5), (-3.2, 13.5)], 'black', 28, 'y', (20, 31.5, 41.7))
    for i in range(4): a = i * math.pi / 2 + .4; k.rod((20 + 2 * math.cos(a), 31.5, 41.7 + 2 * math.sin(a)), (20 + 14 * math.cos(a), 31.5, 41.7 + 14 * math.sin(a)), 1.2, 'black', n=8, caps=False); k.rod((-33 + 2 * math.cos(a), 31.5, 34 + 2 * math.sin(a)), (-33 + 22.5 * math.cos(a), 31.5, 34 + 22.5 * math.sin(a)), 1.4, 'black', n=8, caps=False)
    with k.use(smear=.35, oil=.7, seed=5):                 # the pump: two cheeks, crank with three throws, rods, barrels
        for y in (-27, 24): k.ext([(4, 15), (50, 15), (44, 24), (31, 48), (28, 50), (16, 50), (12, 47), (8, 24)], y, y + 3, 'red', 'y', bev=.4, corner=2)
        k.rod((20, -30, 41.7), (20, 36, 41.7), 2.0, 'steel', n=14)
        for i, y in enumerate((-16, 0, 16)):
            a = i * 2.094 + .5; c = np.array([20 + 6 * math.cos(a), y, 41.7 + 6 * math.sin(a)])
            for q in (-3.4, 3.4): k.box(20 - 2.4, y + q - .8, 41.7 - 9, 20 + 2.4, y + q + .8, 41.7 + 9, 'dark', bev=.3)
            k.rod(c + (0, -3, 0), c + (0, 3, 0), 1.8, 'steel', n=12); k.rod(c, (40, y, 40), 1.4, 'steel', n=10); k.turn([(0, 0), (0, 5.6), (3, 6.4), (3, 5.4), (24, 5.4), (24, 6.4), (27, 6.4), (27, 0)], 'red', 22, 'z', (42, y, 15)); k.rod((42, y, 42), (42, y, 50 - 6 * math.sin(a)), 1.5, 'steel', n=10)
        k.box(33, -28, 17, 57, 28, 23, 'red', bev=.8); k.turn([(0, 0), (0, 8), (16, 8), (22, 5), (24, 0)], 'red', 20, 'z', (54, 0, 20))
    with k.use(rust=.9, seed=7):
        k.pipe([(54, 0, 36), (54, 0, 70), (54, -14, 86), (54, -34, 90), (54, -40, 96), (54, -40, 104)], 3.4, 'iron', n=14, steps=5); k.pipe([(57, -10, 20), (62, -26, 20), (62, -34, 12), (60, -38, 0)], 4.0, 'iron', n=14)
        for z in (44, 64): k.turn([(-1.2, 3.4), (-1.2, 6.2), (1.2, 6.2), (1.2, 3.4)], 'iron', 18, 'z', (54, 0, z)); k.bolts([(54 + 4.9 * math.cos(a), 4.9 * math.sin(a), z + 1.2) for a in np.arange(6) * math.pi / 3], (0, 0, 1), r=.6, h=.5, mat='steel')
        k.turn([(-2, 2.4), (-2, 4.6), (6, 4.6), (9, 2), (15, 1.2), (15, 0)], 'brass', 14, 'x', (54, 0, 54)); k.torus(5.4, .7, 'red', 'x', (69, 0, 54), 20)
        for a in (0, 2.1, 4.2): k.rod((69, 0, 54), (69, 5.2 * math.cos(a), 54 + 5.2 * math.sin(a)), .5, 'red', n=6)
    for p in ((-58, 30), (-58, -30), (60, 30)): k.bolt((p[0], np.sign(p[1]) * 24, 9), (0, 0, 1), r=1.6, h=1.2, mat='iron')
    with k.at((-2, -31, 15), R_('z', 20)): k.turn([(0, 0), (0, 4.4), (9, 4.0), (12, 1.4), (15, 1.2), (15, 0)], 'tin', 16, 'z'); k.pipe([(3.6, 0, 6), (8, 0, 10), (11, 0, 15)], .6, 'tin', n=7)


def charge(k):
    """the mine: ammonal in soldered tins, stacked and tamped with planks, the detonator leads gathered on top. 94 x 70 x 40; the leads leave at +x"""
    g = np.random.RandomState(4); n = 0
    for lay, (nx, ny) in enumerate(((6, 5), (6, 5), (5, 4))):
        for i in range(nx):
            for j in range(ny):
                if lay == 0 and 0 < i < nx - 1 and 0 < j < ny - 1: continue
                if lay == 1 and 1 < i < nx - 2 and 1 < j < ny - 2: continue
                if lay == 2 and g.rand() < .25: continue
                x, y, z = (i - (nx - 1) / 2) * 14.6 + g.uniform(-.5, .5), (j - (ny - 1) / 2) * 12.6 + g.uniform(-.5, .5), 2.6 + lay * 11.6
                with k.at((x, y, z), R_('z', g.uniform(-3, 3) + (4 if lay == 2 else 0))), k.use(seed=n % 5, rust=.7, smear=.35), k.inst('tin%d' % (n % 5)):
                    m = ('drab', 'drab', 'galv', 'khaki', 'drab')[n % 5]; k.box(-6.9, -5.9, 0, 6.9, 5.9, 11.2, m, bev=.5, corner=1.0, axis='z'); k.turn([(0, 0), (0, 2.2), (.8, 2.2), (.8, 0)], 'dark', 12, 'z', (3.2, 0, 11.2)); k.pipe([(-4.6, 0, 11.2), (-4.4, 0, 12.4), (-1.0, 0, 12.4), (-.8, 0, 11.2)], .3, 'wire', n=5, steps=3)
                n += 1
    for y in (-24, 0, 24):
        with k.use(gx=1, mud=3, seed=abs(y)): k.box(-46, y - 4, 0, 46, y + 4, 2.4, 'oak', bev=.3)
    for s in (-1, 1):
        with k.use(gx=1, seed=s + 7, mud=4): k.box(-46, s * 34, 1, 46, s * 32.6, 11, 'pine', bev=.2, axis='x'); k.box(-44, s * 34, 12, 38, s * 32.6, 21, 'pine', bev=.2, axis='x')
        for x in (-38, 38): k.box(x - 2, s * 35.6, 0, x + 2, s * 34, 25, 'oak', bev=.2, axis='z')
    for a, b in (((-20, -8), 1), ((4, 10), 2), ((22, -12), 3)):
        k.turn([(0, 0), (0, 1.5), (7, 1.5), (7, 0)], 'red', 10, 'z', (a[0], a[1], 36.5)); k.pipe([(a[0], a[1], 43), (a[0] + 4, a[1] * .7, 46), (28, a[1] * .3 + b - 2, 40), (47, b - 2, 27), (52, b - 2, 8), (58, b - 2, 1)], .45, 'cordw', n=6, steps=5)
    k.turn([(0, 0), (0, 1.0), (4, 1.0), (4, 0)], 'linen', 9, 'x', (36, 0, 37))


def exploder(k):
    """twist exploder in its oak box with the two leads on it, 13 x 8 x 14"""
    with k.use(gx=1, hand=.5): k.box(-6.5, -4, 0, 6.5, 4, 9.4, 'mahog', bev=.35, axis='x')
    k.box(-6.7, -4.2, 9.4, 6.7, 4.2, 10.2, 'black', bev=.15, axis='x'); k.turn([(0, 0), (0, 2.4), (.8, 2.4), (1, 1.2), (3, 1.0), (3, 0)], 'brass', 16, 'z', (-1.5, 0, 10.2)); k.rod((-5.2, 0, 13.4), (2.2, 0, 13.4), .75, 'mahog', n=10, bev=.2)
    for y in (-2.4, 2.4): k.turn([(0, 0), (0, .9), (1.2, .9), (1.6, .5), (2.2, .5), (2.2, 0)], 'brass', 10, 'z', (4.6, y, 10.2)); k.pipe([(4.6, y, 11.4), (7, y * 1.4, 11), (8.6, y * 1.2, 5), (12, y, .6), (24, y * .4, .4)], .32, 'cordw', n=6)
    k.pipe([(-6.6, -3, 8), (-9.4, -3.4, 5.5), (-9.4, 3.4, 5.5), (-6.6, 3, 8)], 1, 'leather', steps=4, sec=[(-.8, -.12), (.8, -.12), (.8, .12), (-.8, .12)], up=(0, 0, 1))


def geophone(k):
    """geophone: two brass-bound wooden discs on the clay, rubber tubes to a stethoscope headpiece; the listener's pad beside them. 30 x 20 x 4"""
    for x, y in ((-9, -3), (4, -6)):
        k.turn([(0, 0), (0, 3.4), (.5, 3.7), (1.8, 3.7), (2.3, 3.4), (2.3, 0)], 'mahog', 24, 'z', (x, y, 0)); k.turn([(.4, 3.68), (.4, 3.9), (1.2, 3.9), (1.2, 3.68)], 'brass', 24, 'z', (x, y, 0)); k.turn([(0, 0), (0, 1.0), (1.2, 1.0), (1.4, .5), (2.4, .45), (2.4, 0)], 'brass', 12, 'z', (x, y, 2.3))
    k.pipe([(-9, -3, 4.6), (-8, 0, 5.4), (-4, 5, 1), (2, 7, .5), (7, 6, .8), (10, 7, 1)], .5, 'rubber', n=7); k.pipe([(4, -6, 4.6), (6, -3, 5.6), (9, 1, 1.4), (10, 4, .5), (12, 6, .8), (13, 7, 1)], .5, 'rubber', n=7)
    k.pipe([(10, 7, 1), (9, 10, 1.2), (6.5, 12, 1.1), (6.2, 13.4, 1.1)], .3, 'brass', n=6); k.pipe([(13, 7, 1), (15, 9.6, 1.2), (15.6, 12.6, 1.1), (14.4, 14, 1.1)], .3, 'brass', n=6); k.pipe([(8.6, 10.4, 1.3), (11.6, 11.4, 1.8), (15.4, 10.2, 1.3)], 1, 'steel', steps=4, sec=[(-.3, -.05), (.3, -.05), (.3, .05), (-.3, .05)], up=(0, 0, 1))
    with k.at((-12, 8, 0), R_('z', 14)): k.box(-4.2, -3, 0, 4.2, 3, .5, 'linen', bev=.05, axis='z'); k.rod((-3, -1, .75), (3.4, .6, .75), .22, 'red', n=6)


KIT = {'mine_pump': (pump, 'metal', [((-63, -38, 0), (63, 38, 36)), ((-60, -36, 36), (6, 36, 62)), ((8, -28, 36), (58, 34, 72))], (0, .8, 2.6, 6)), 'mine_charge': (charge, 'metal', [((-47, -36, 0), (47, 36, 38))], (0, .8, 2.4, 5)), 'mine_exploder': (exploder, 'wood', [], (0, .3, 1, 3)), 'mine_geophone': (geophone, 'metal', [], (0, .3, 1, 3))}


def kit(out, J):
    size = 2048; sp = []
    for n, (f, sf, hb, drop) in KIT.items(): t = time.time(); sp.append((n, T.spec(f, 'mine_kit', size, hulls=[T.cube(*a, *b) for a, b in hb], surface=sf, drop=drop, res=.6))); print(n, [len(m.F) for m in sp[-1][1]['lods']], '%.0f s' % (time.time() - t), flush=True)
    t = time.time(); b, rects = T.bake_shared(sp, size, .82); print('baked %.0f s' % (time.time() - t), flush=True); mr = 'materials/models/tw/kit'; vm = mr + '/mine_kit.vmat'; modelio.write_vmat(out, vm, modelio.write_textures(out, mr, 'mine_kit', b, metal=True), comment='mg_trenchwarfare mine_kit: machines of the mines (procedural, AI-generated)')
    for n, s in sp:
        rel = 'models/tw/' + n; d = os.path.join(out, *rel.split('/')); os.makedirs(d, exist_ok=True); ms, hs = [], []
        for i, m in enumerate(s['lods']): ms.append('%s_lod%d' % (n, i)); build_prop.write_multi_smd(os.path.join(d, ms[-1] + '.smd'), m, bake.atlas_uv(m, rects[n], size), [('mine_kit', np.ones(len(m.F), bool))])
        for i, p in enumerate(s['hulls']): hs.append('%s_hull%d' % (n, i)); modelio.write_hull_smd(os.path.join(d, hs[-1] + '.smd'), [p])
        th = [0, 9, 24, 55] if n in ('mine_pump', 'mine_charge') else [0, 3, 8, 18]; open(os.path.join(d, n + '.vmdl'), 'w', newline='\n').write(modelio.vmdl_text(n, rel, ms, [('mine_kit.vmat', vm)], hs, surface=s['surface'], lod_thresholds=th)); lo, hi = s['lods'][0].bounds(); J[n] = dict(model=rel + '/' + n + '.vmdl', tris=[len(m.F) for m in s['lods']], lo=lo.round(1).tolist(), hi=hi.round(1).tolist(), hulls=len(hs))


# ---------------------------------------------------------------- signs (hand lettering: sign_paint.py, boards: p_signs.py)
K, W, W2, RED, COAL, TAR = S.K, S.W, S.W2, S.RED, S.COAL, S.TAR
import sign_paint as SP                                    # noqa: E402
SP.FRAK.setdefault('c', '.1,3.2 .1,.6 .6,.05 1.35,.55|.1,3.2 .65,3.95 1.35,3.35')          # the broken script had no small c, and a block capital stood in for it: 'HorChposten', 'StreCke', 'NaCh' (its place is sign_paint.py, whose owner may take it over)
two = dict(rows=[(-17.6, 17.2, 7.0, 15.6), (-16.6, 17.8, .2, 6.7, dict(tilt=.7))], battens=(-11, 11.5), th=.6)
def _s(seed, paint, age=.35, lean=1.0, **k): return dict(dict(two, **k), seed=seed, paint=paint, age=age, lean=(lean,))
SIGNS = {
    'tk_mine_gb_out': _s(201, lambda b: (S._white(b, .9, streak=.4), b.text('WAY OUT', -2, 9.2, 4.6, K, w=25, runs=.15), b.text('to the support line', -1, 2.6, 2.4, K, 'hand', w=27), b.arrow_up(14.2, 7.6, 15.0, .5, K))),
    'tk_mine_gb_haul': _s(202, lambda b: (b.text('HAULAGE WAY', 0, 8.8, 4.2, K, w=32, runs=.12), b.text('mind the trucks', 0, 2.2, 2.6, COAL, 'hand', w=26, kind='charcoal')), .3, -1.4),
    'tk_mine_gb_high': _s(203, lambda b: (b.wash(TAR, .85, streak=.6), b.text('HIGH DRIVE', 0, 8.8, 4.6, W, w=31, runs=.1), b.text('bombs along here', 0, 2.4, 2.5, W2, 'hand', w=28, kind='chalk')), .45),
    'tk_mine_gb_listen': _s(204, lambda b: (S._white(b, .85, streak=.6), b.text('LISTENING POST', 0, 9.0, 3.6, K, w=32, runs=.08), b.text('NOT A SOUND', 0, 1.6, 3.6, RED, w=28)), .4, -.8),
    'tk_mine_gb_bombs': _s(205, lambda b: (b.wash(W2, .9, box=(-18, 6.9, 18, 16)), b.text('BOMB STORE', 0, 9.0, 4.4, K, w=31, kind='stencil', wob=.4), b.text('take one, sign for two', 0, 2.2, 2.4, K, 'hand', w=29)), .35, 1.8),
    'tk_mine_gb_aid': _s(206, lambda b: (S._white(b), b.cross(-12.0, 11.2, 3.9, W, RED), b.text('AID POST', 4.6, 9.2, 4.4, K, w=22, runs=.1), b.text('stretcher cases first', 0, 2.4, 2.4, K, 'hand', w=29)), .4, -1.1),
    'tk_mine_gb_charge': _s(207, lambda b: (b.text('LIVE CHARGE', 0, 8.8, 4.6, RED, w=31, weight=.75, runs=.2), b.text('KEEP OUT', 0, 1.6, 3.8, K, w=26)), .3, 2.0),
    'tk_mine_gb_mid': _s(208, lambda b: (b.wash(TAR, .9, streak=.4), b.text('BERLIN 420', -2, 8.8, 4.4, W, w=28, runs=.1), b.text('no charge for return', -1, 2.4, 2.3, W2, 'hand', w=28, kind='chalk')), .4, -2.0),
    'tk_mine_de_out': _s(221, lambda b: (b.wash(W2, .9, streak=.4), b.text('AUSGANG', -2, 9.0, 4.6, K, w=26, runs=.12), b.text('zur 2. Linie', -2, 2.5, 2.6, K, 'hand', w=22), b.arrow_up(14.4, 7.6, 15.0, .5, K)), .35, -1.2),
    'tk_mine_de_haul': _s(222, lambda b: (b.text('FÖRDERSTRECKE', 0, 8.6, 3.8, K, w=33, runs=.12), b.text('Vorsicht, Wagen!', 0, 2.2, 2.6, K, 'hand', w=27)), .3, 1.2),
    'tk_mine_de_high': _s(223, lambda b: (b.wash(TAR, .85, streak=.5), b.text('Obere Strecke', 0, 9.0, 4.4, W, 'frak', w=31), b.text('HANDGRANATEN', 1, 2.0, 2.8, W, w=30)), .42, -.7),
    'tk_mine_de_listen': _s(224, lambda b: (b.wash(W2, .85, streak=.6), b.text('Horchposten', 0, 9.2, 4.4, K, 'frak', w=30), b.text('RUHE!', 0, 1.4, 4.0, RED, w=20, weight=.7)), .4, 1.0),
    'tk_mine_de_bombs': _s(225, lambda b: (b.text('HANDGRANATEN', 0, 8.8, 3.8, K, w=33, kind='stencil', wob=.4), b.text('je Mann eine', 0, 2.4, 2.6, COAL, 'hand', w=23, kind='charcoal')), .3, -1.7),
    'tk_mine_de_aid': _s(226, lambda b: (b.wash(W2, .94), b.cross(-12.0, 11.2, 3.9, W, RED), b.text('VERBAND-', 4.6, 9.4, 3.8, K, w=23, runs=.08), b.text('PLATZ', 1, 1.6, 3.8, K, w=20)), .4, .9),
    'tk_mine_de_charge': _s(227, lambda b: (b.text('SPRENGLADUNG', 0, 8.9, 3.7, RED, w=30, weight=.75, runs=.2), b.text('LEBENSGEFAHR!', 0, 1.6, 3.4, K, w=30)), .3, -2.0),
    'tk_mine_de_mid': _s(228, lambda b: (b.wash(W2, .7, streak=.8), b.text('Nach London', 0, 9.2, 4.4, K, 'frak', w=30), b.text('nur für Schwimmer', 0, 2.4, 2.5, K, 'hand', w=29)), .35, 1.6),
}


_date = lambda seed, t, age=.72: _s(seed, lambda b: (b.wash(W2, .34, streak=1.0), b.text(t, 0, 1.6, 6.4, K, w=20, weight=.8, wob=.3)), age, (seed % 5 - 2) * .5, rows=[(-14.6, 14.2, 0, 9.6, dict(split=1, broken=.25))], battens=(), th=.9)
def _tally(b):
    """strokes for tubs, five to a gate, a row a month; the last month stops half way (the fourth army came in October)"""
    b.wash(TAR, .55, streak=.9); r = np.random.RandomState(14)
    for i, (m, n) in enumerate((('MEI 14', 9), ('JUN 14', 10), ('JUL 14', 10), ('AUG 14', 6), ('SEP 14', 7), ('OCT 14', 3))):
        z = 19.6 - i * 3.7; b.text(m, -13.2, z, 2.0, W2, w=7.2, kind='chalk')
        for g in range(n):
            x = -7.6 + g * 2.45
            for k in range(4 if g < n - 1 or i < 5 else 2): b.line([(x + k * .42 + r.uniform(-.06, .06), z), (x + k * .42 + r.uniform(-.08, .08), z + 2.0 + r.uniform(-.2, .2))], .11, W2, 'chalk')
            if g < n - 1 or i < 5: b.line([(x - .3, z + .5), (x + 1.6, z + 1.6)], .11, W2, 'chalk')
OLD_SIGNS = {
    'tk_mine_old_1887': _date(336, '1887', .66), 'tk_mine_gb_old_a': _date(366, '1891', .62), 'tk_mine_gb_old_b': _date(386, '1898', .55), 'tk_mine_gb_old_c': _date(304, '1909', .6), 'tk_mine_de_old_a': _date(305, '1893'), 'tk_mine_de_old_b': _date(306, '1901', .66), 'tk_mine_de_old_c': _date(307, '1912', .58),
    'tk_mine_old_wagens': _s(308, lambda b: (b.wash(W2, .5, streak=1.0), b.text('PAS OP', 0, 9.2, 4.4, K, w=24, wob=.4), b.text('WAGENS', 0, 1.4, 4.2, K, w=26, wob=.4)), .72, 1.4), 'tk_mine_old_rooken': _s(309, lambda b: (b.wash(W2, .5, streak=1.0), b.text('NIET', 0, 9.2, 4.4, RED, w=17, wob=.4), b.text('ROOKEN', 0, 1.4, 4.2, K, w=26, wob=.4)), .75, -1.8),
    'tk_mine_old_tally': _s(310, _tally, .6, .6, rows=[(-18, 17.8, 15.8, 23.6), (-17.8, 18, 8.0, 15.5, dict(tilt=.2)), (-18, 17.6, 0, 7.7, dict(split=1))], battens=(-13, 13), th=.8),
}


def letters():
    """small letters of the boards' texts that their face lacks: sign_paint would put a block capital there"""
    miss = set()
    class Ear:
        def text(s, t, x, z, h, col, face='caps', **k): miss.update((face, c, t) for c in t if c.islower() and face != 'caps' and c not in SP.FACE[face] and c != 'ß')
        def __getattr__(s, n): return lambda *a, **k: None
    for q in (SIGNS, OLD_SIGNS):
        for k in q.values(): k['paint'](Ear())
    return sorted(miss)


def signs(out, J, SIGNS=SIGNS, atlas='signs_mine', size=2048):
    if letters(): sys.exit('build_mine_kit: letters missing: %s' % letters())
    S.SIGNS.update(SIGNS); names = list(SIGNS); M = {n: [S.build(n, q) for q in (0, 1, 2)] for n in names}; charts = []; at = {}
    for n in names: c = M[n][0][0].charts; at[n] = (len(charts), len(charts) + len(c)); charts += c
    d, rects = bake.pack(charts, size, .90); keep = bake.pack; o = None
    try:
        for n in names:
            t = time.time(); a, b = at[n]; bake.pack = lambda ch, sz, fl: (d, rects[a:b]); m, k = M[n][0]; r = bake.bake(m, S.shaders_for(n, S.picture(n), k), size=size, res=.35, ground=None, verbose=False)
            if o is None: o = {q: np.zeros_like(r[q]) for q in ('color', 'normal', 'rough', 'metal', 'ao')}; mask = np.zeros((size, size), bool)
            k0 = r['mask']; mask |= k0
            for q in o: o[q][k0] = r[q][k0]
            print('  %s %s %.0f s' % (n, [len(q[0].F) for q in M[n]], time.time() - t), flush=True)
    finally: bake.pack = keep
    v = list(o); o = dict(zip(v, bake.dilate(mask, *[o[q] for q in v]))); mr = 'materials/models/tw/signs'; vm = mr + '/%s.vmat' % atlas; modelio.write_vmat(out, vm, modelio.write_textures(out, mr, atlas, o, metal=True), comment='mg_trenchwarfare ' + atlas + ': hand-made boards of the mines (procedural, AI-generated)')
    for n in names:
        rel = 'models/tw/' + n; dd = os.path.join(out, *rel.split('/')); os.makedirs(dd, exist_ok=True); ms = []; key = {c['key']: rects[at[n][0] + i] for i, c in enumerate(M[n][0][0].charts)}
        for i, (m, k) in enumerate(M[n]): ms.append('%s_lod%d' % (n, i)); build_prop.write_multi_smd(os.path.join(dd, ms[-1] + '.smd'), m, bake.atlas_uv(m, [key[c['key']] for c in m.charts], size), [(atlas, np.ones(len(m.F), bool))])
        open(os.path.join(dd, n + '.vmdl'), 'w', newline='\n').write(modelio.vmdl_text(n, rel, ms, [(atlas + '.vmat', vm)], [], surface='wood', lod_thresholds=[0, 12, 30])); q = M[n][0][0].V; J[n] = dict(model=rel + '/' + n + '.vmdl', tris=[len(m.F) for m, _ in M[n]], lo=q.min(0).round(1).tolist(), hi=q.max(0).round(1).tolist(), hulls=0)


# ---------------------------------------------------------------- tiling materials: trucks, winch, hoist, lamps
Q = {}
def model(n, lods=3, th=(0, 12, 30, 60), sf='wood'):
    def d(f): Q[n] = (f, lods, th[:lods], sf); return f
    return d


def tub(s, full=True, box=True):
    """spoil tub on rails: 72 long, 40 wide, wheels 13 across on 22-gauge; z 0 = top of the rail. box False: the bare frame"""
    r = np.random.RandomState(3)
    for y in (-13, 13): s.beam((-38, y, 10.5), (38, y, 10.5), 5, 6, mat='dark', seed=y + 40)
    for x in (-37, 37): s.beam((x, -15, 10.5), (x, 15, 10.5), 5, 7, mat='dark', seed=x + 80); s.turn([(3.4, 0), (3.4, 3), (2, 3.6), (0, 3.6)] if x > 0 else [(0, 0), (2, 0), (3.4, .6), (3.4, 3.6)], 'rust', 12, (x + 2.5 if x > 0 else x - 6.1, 0, 10.5), 'x')
    for x in (-19, 19):
        s.tube([(x, -14, 6.4), (x, 14, 6.4)], 1.3, 'rust', 8, 1)
        for y in (-11, 11):
            sg = np.sign(y); o = (x, y - 1.6, 6.4); s.turn([(1.2, 0), (2.6, .2), (2.6, 1.0), (5.2, 1.2), (6.4, .4), (6.4, 2.9), (5.4, 2.6), (2.6, 2.4), (2.6, 3.2), (1.2, 3.4)], 'rust', 18, o, 'y'); s.turn([(6.42, .4), (6.42, 2.8)], 'steel', 18, o, 'y'); s.turn([(6.4, 0), (7.4, .1), (7.4, .7), (6.4, .8)], 'steel', 18, (x, y - sg * 2.0 - .4, 6.4), 'y'); s.beam((x - 4, y + sg * 4, 9), (x + 4, y + sg * 4, 9), 2, 5, mat='rust', bev=.3, seed=x + y + 60)
    z0, z1, w0, w1, l0, l1 = 14, 41, 15, 20, 29, 35
    if not box: return
    for sd in (-1, 1):                                    # flared sides and ends
        for i in range(4): tm = (i + .5) / 4; y = sd * (w0 + (w1 - w0) * tm); l = l0 + (l1 - l0) * tm; n = MG.unit((0, sd * (z1 - z0), -(w1 - w0))); s.plank((-l, y, z0 + (z1 - z0) * tm), (l, y, z0 + (z1 - z0) * tm), (z1 - z0) / 4 * 1.0, 1.7, n, ('boards', 'dark', 'boards', 'warm')[i], i + 100 + sd * 7)
        for i in range(4): tm = (i + .5) / 4; x = sd * (l0 + (l1 - l0) * tm); y = w0 + (w1 - w0) * tm; n = MG.unit((sd * (z1 - z0), 0, -(l1 - l0))); s.plank((x, -y + .5, z0 + (z1 - z0) * tm), (x, y - .5, z0 + (z1 - z0) * tm), (z1 - z0) / 4, 1.7, n, ('dark', 'boards', 'warm', 'boards')[i], i + 120 + sd * 7)
    s.beam((-29, 0, z0 - .5), (29, 0, z0 - .5), 30, 2, mat='dark', seed=60)
    for x in (-24, 0, 24):
        for sd in (-1, 1): s.beam((x, sd * (w0 + 1.2), z0 - 2), (x, sd * (w1 + 1.4), z1 + .4), 2.6, .7, (0, 1, 0), 'rust', bev=0, warp=0, seed=x + 40); s.nails([(x, sd * (w0 + (w1 - w0) * t + 1.9), z0 + (z1 - z0) * t) for t in (.15, .4, .62, .88)], (0, sd, -.18))
    for sd in (-1, 1): s.beam((-l1 - 1, sd * w1, z1 + .5), (l1 + 1, sd * w1, z1 + .5), 3.2, .9, (0, 0, 1), 'rust', bev=.1, warp=0, seed=200 + sd); s.beam((sd * l1, -w1, z1 + .5), (sd * l1, w1, z1 + .5), 3.2, .9, (0, 0, 1), 'rust', bev=.1, warp=0, seed=210 + sd)
    if full:
        with s.at((0, 0, 34)): s.heap(30.5, 16.4, 12, 21, (13, 8, 5)[min(s.lod, 2)], 'mud', 2.4, .22, uv=50)
        for i in range(9): s.clod((r.uniform(-26, 26), r.uniform(-12, 12), 41 + r.uniform(-1, 2)), (r.uniform(2, 5), r.uniform(2, 4.4), r.uniform(1.5, 3.4)), i + 60)


@model('mine_truck')
def truck(lod): s = Soup(lod, 'old'); tub(s); s.box_hull(-39, -21, 0, 39, 21, 44); return s


@model('mine_truck_props')
def truck_props(lod):
    """the frame of a tub with a load of pit props, chained between four stanchions, 86 x 43 x 74 over the rail"""
    s = Soup(lod, 'old'); tub(s, False, False); s.wood = {}; r = np.random.RandomState(27); z = 14.6
    for x in (-26, 26): s.beam((x, -20, 15.6), (x, 20, 15.6), 5, 5, mat='dark', seed=x + 30)
    for k, n in enumerate((4, 4, 4, 4, 4, 4, 3)):
        for i in range(n): q = r.uniform(3.9, 4.6); y = (i - (n - 1) / 2) * 9.2 + (k % 2) * 1.6 * (1 if n < 4 else (-1) ** k * .6) + r.uniform(-.3, .3); a = r.uniform(38, 43); b = 81 - a; s.log((-a, y, z + 8), (b, y + r.uniform(-.8, .8), z + 8 + r.uniform(-.4, .4)), q, q * .93, k * 11 + i + 400, bend=.6)
        z += 7.7
    for x in (-26, 26):
        for sd in (-1, 1): s.beam((x, sd * 20.4, 12), (x + r.uniform(-1, 1), sd * 20.9, 72), 3.2, 3.0, (0, 1, 0), 'rust', bev=.2, warp=0, seed=int(x + sd))
        s.tube([(x + 3, -20, 50), (x + 3, -19.4, 66), (x + 3, -9, 72.2), (x + 3, 0, 72.6), (x + 3, 9, 72.2), (x + 3, 19.4, 66), (x + 3, 20, 50)], .7, 'rust', 5, 3, 6)
    s.box_hull(-39, -21, 0, 39, 21, 73); return s


@model('mine_truck_tipped')
def tipped(lod):
    """a tub off the rails, on its side, its clay run out toward +y"""
    s = Soup(lod, 'old')
    with s.at((0, -14, 18.5), rot('z', 7) @ rot('x', -101)), s.at((0, 0, -24)): tub(s, False)
    with s.at((2, 27, 0)): s.heap(34, 25, 19, 31, (15, 9, 5)[lod], 'mud', 1.1, .2, uv=55)
    r = np.random.RandomState(9)
    for i in range(12): s.clod((r.uniform(-34, 38), r.uniform(8, 58), .8), (r.uniform(1.6, 5), r.uniform(1.6, 5), r.uniform(1.2, 3.4)), i + 90)
    s.box_hull(-39, -36, 0, 39, 12, 38); s.hull([(-30, 8, 0), (32, 8, 0), (26, 50, 0), (-20, 50, 0), (-20, 12, 17), (22, 12, 17), (14, 32, 13), (-8, 32, 13)]); return s


@model('mine_winch')
def winch(lod):
    """hand windlass on two trestles, 88 x 64 x 60, the drum along x full of rope; a splinter screen of planks 82 high at both ends, so that nobody sees along the whole high drive"""
    s = Soup(lod, 'old')
    for x in (-34, 34):
        for sg in (-1, 1): s.beam((x, sg * 29, 0), (x, sg * 4, 46), 7, 7, up=(1, 0, 0), seed=x + sg + 50, mat='boards'); s.staple((x + 3.6 * np.sign(x), sg * 9, 34), (x + 3.6 * np.sign(x), 0, 41), (np.sign(x), 0, 0))
        s.beam((x, -32, 2.6), (x, 32, 2.6), 8, 5.2, mat='dark', seed=x + 47); s.beam((x, -18, 20), (x, 18, 20), 5, 5, mat='boards', seed=x + 49); s.beam((x - 5.5, 0, 46), (x + 5.5, 0, 46), 11, 6, mat='rust', seed=x + 40, bev=.6, warp=0)
    for y in (-27, 27): s.beam((-34, y * .62, 17), (34, y * .62, 17), 5, 6, mat='boards', seed=y + 60)
    s.turn([(2.4, -44), (2.4, 44)], 'steel', 12, (0, 0, 46), 'x', (20, 40)); s.turn([(6, -28), (14, -28), (14, -25.6), (7.5, -25.4), (7.5, 25.4), (14, 25.6), (14, 28), (6, 28)], 'dark', 20, (0, 0, 46), 'x', (40, 40))
    if lod < 2:
        for lay, (rr, n) in enumerate(((9.2, 27), (10.6, 26))):
            p = [((-24.5 + 49 * i / (n * 8)) * (1 - .04 * lay), rr * math.cos(i * math.pi / 4), 46 + rr * math.sin(i * math.pi / 4)) for i in range(n * 8 + 1)]; s.tube(p, .95, 'rope', (5, 4)[lod], 1, 9)
    else: s.turn([(11.2, -24.5), (11.2, 24.5)], 'rope', 12, (0, 0, 46), 'x', (9, 9))
    s.tube([(3, 11.5, 46), (3, 11.8, 40), (2, 14, 14), (6, 20, 2), (22, 24, .9), (30, 6, .9), (12, -2, .9)], .9, 'rope', 6, 5, 9)
    for sg in (-1, 1): x0 = sg * 45.5 - (11 if sg < 0 else 0); s.beam((sg * 45, 0, 46), (sg * 45, sg * 13, 52), 3.2, 1.4, (1, 0, 0), 'rust', bev=.2, warp=0); s.turn([(1.5, 0), (1.7, 1), (1.7, 10), (1.2, 11), (0, 11)], 'warm', 10, (x0, sg * 12, 51.6), 'x'); s.turn([(1, 0), (1, 11)], 'rust', 8, (x0, sg * 12, 51.6), 'x')
    s.turn([(17, -31.5), (18.2, -31.3), (18.2, -29.6), (17, -29.4)], 'rust', 26, (0, 0, 46), 'x'); s.turn([(3, -31), (17, -31), (17, -30), (3, -30)], 'rust', 26, (0, 0, 46), 'x')
    r = np.random.RandomState(82)
    for sg in (-1, 1):
        x = sg * 62.5
        for k in range(8): s.beam((x, -32 + r.uniform(-.8, .8), 5.4 + k * 10.1), (x, 32 + r.uniform(-.8, .8), 5.4 + k * 10.1), 3.2, 9.6, seed=int(300 + k * 7 + sg), mat=('boards', 'dark', 'boards', 'warm')[r.randint(4)], warp=.5)
        for y in (-24, 24): s.beam((x - sg * 3.4, y, 0), (x - sg * 3.4, y, 84), 5.5, 3.6, up=(1, 0, 0), seed=int(340 + y + sg), mat='boards'); s.beam((x - sg * 4, y, 44), (x - sg * 15.5, y, 1.5), 3.6, 3.6, up=(0, 1, 0), seed=int(350 + y + sg), mat='dark')
        s.box_hull(x - 4, -32, 0, x + 4, 32, 82)
    s.box_hull(-39, -33, 0, 39, 33, 28); s.box_hull(-46, -15, 28, 46, 15, 61); return s


@model('mine_hoist')
def hoist(lod):
    """landing stage under the shaft with the iron bucket on it (the rope is part of the hall timber): 72 x 72 x 48"""
    s = Soup(lod, 'old')
    for y in (-28, 0, 28): s.beam((-36, y, 3), (36, y, 3), 8, 6, mat='dark', seed=y + 40)
    for i in range(7): s.plank((-33 + i * 11, -36, 7), (-33 + i * 11, 36, 7), 10.4, 2.2, (0, 0, 1), ('boards', 'warm', 'dark')[i % 3], i, ((0, 4)[i % 2], 0))
    z = 8.2; s.turn([(0, z), (13, z), (15, z + 3), (17.4, z + 32), (18.4, z + 33), (17.6, z + 34), (16.4, z + 33), (14.4, z + 5), (0, z + 24)], 'rust', 26, uv=(60, 40)); s.turn([(16.1, z + 11), (16.6, z + 11.2), (16.7, z + 13.4), (16.4, z + 13.6)], 'steel', 26); s.turn([(17.2, z + 27), (17.8, z + 27.2), (17.9, z + 29.4), (17.4, z + 29.6)], 'steel', 26)
    with s.at((0, 0, z + 25)): s.heap(16.6, 16.6, 9, 4, (10, 7, 5)[lod], 'mud', 2.2, .3, uv=45)
    s.tube([(0, -17.6, z + 30), (0, -17, z + 40), (0, -9, z + 46), (0, 0, z + 47.4), (0, 9, z + 46), (0, 17, z + 40), (0, 17.6, z + 30)], .8, 'rust', 8, 4); s.turn([(1, 0), (2, .4), (2, 1.6), (1, 2)], 'steel', 10, (0, 0, z + 47))
    r = np.random.RandomState(2)
    for i in range(8): a = r.uniform(0, 6.28); s.clod((30 * math.cos(a), 30 * math.sin(a), 8.4), (r.uniform(1.4, 3.6), r.uniform(1.4, 3.6), r.uniform(1, 2)), i)
    s.box_hull(-36, -36, 0, 36, 36, 8); s.hull([(18 * math.cos(a), 18 * math.sin(a), z_) for a in np.arange(8) * math.pi / 4 for z_ in (8, 46)]); return s


def bulb(L):
    def f(lod):
        """electric lamp on its flex: z 0 = the middle of the bulb, the flex goes up L"""
        s = Soup(lod); s.tube([(0, 0, 4), (.4, .2, L * .4), (-.3, 0, L * .75), (0, 0, L)], .32, 'iron', 5, 3, 20); s.turn([(1.1, 1.6), (1.4, 2.4), (1.3, 5.4), (.6, 6)], 'iron', 10); s.turn([(1.2, 3.6), (3.2, 3.3), (6.5, .9), (6.9, .7), (6.6, 1.2), (3.4, 3.8), (1.3, 4.2)], 'iron', 18); s.turn([(0, -2.6), (1.1, -2.3), (1.75, -1.2), (1.8, -.2), (1.2, 1.0), (.8, 1.8)], 'glow', 12); return s
    return f
model('mine_bulb', 2, (0, 10), 'metal')(bulb(26)); model('mine_bulb_mid', 2, (0, 10), 'metal')(bulb(40)); model('mine_bulb_long', 2, (0, 10), 'metal')(bulb(100))


def lamp_old(L):
    def f(lod):
        """the old mine's oil lamp on a hook of iron rod: a flat tin font, a glass, a tin shade black with soot. z 0 = the flame, the rod goes up L"""
        s = Soup(lod); s.turn([(0, -7.2), (3.7, -7.0), (4.0, -6.4), (4.0, -4.2), (3.4, -3.4), (1.7, -3.0), (1.7, -1.9), (0, -1.8)], 'rust', 16); s.turn([(1.5, -1.9), (2.1, -.6), (1.9, 1.2), (1.1, 3.4), (1.0, 4.6)], 'glow', 12)
        s.turn([(1.4, 5.4), (4.2, 4.7), (6.2, 3.3), (6.4, 3.0), (6.1, 3.6), (4.2, 5.2), (1.5, 6.2), (1.3, 7.4), (0, 7.4)], 'iron', 18)
        for sd in (-1, 1): s.tube([(0, sd * 3.9, -5), (0, sd * 5.0, -1), (0, sd * 5.0, 3.4), (0, sd * 3.0, 7.6), (0, 0, 9.4)], .24, 'iron', 5, 3, 9)
        s.tube([(0, 0, 9.2), (.8, 0, 10.4), (.2, 0, 11.6), (0, 0, 12.4), (.2, 0, L * .6 + 5), (0, 0, L)], .34, 'rust', 6, 3, 9); return s
    return f
model('mine_lamp_old', 3, (0, 8, 22), 'metal')(lamp_old(26)); model('mine_lamp_old_long', 3, (0, 8, 22), 'metal')(lamp_old(100))


def dyn(out, J):
    """prop_dynamic copies (name_dyn.vmdl) of the baked things a charge takes away: the same meshes, no new bake"""
    for n in ('mine_charge', 'mine_exploder'):
        rel = 'models/tw/' + n; d = os.path.join(out, *rel.split('/')); f = sorted(os.listdir(d)); pick = lambda k: [q[:-4] for q in f if q.endswith('.smd') and k in q]; t = modelio.vmdl_text(n, rel, pick('_lod'), [('mine_kit.vmat', 'materials/models/tw/kit/mine_kit.vmat')], pick('_hull'), surface=KIT[n][1], lod_thresholds=[0, 9, 24, 55] if n == 'mine_charge' else [0, 3, 8, 18], archetype='', entity='prop_dynamic'); open(os.path.join(d, n + '_dyn.vmdl'), 'w', newline='\n').write(t); print(n + '_dyn', flush=True)


def soup(out, J):
    for n, (f, k, th, sf) in Q.items(): J[n] = BM.write_model(out, n, [f(i) for i in range(k)], th, sf); print('%-20s %s %s %s' % (n, J[n]['tris'], J[n]['lo'], J[n]['hi']), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--out', default=mine_paths.NEW); ap.add_argument('--only'); a = ap.parse_args(); os.makedirs(a.out, exist_ok=True); jp = os.path.join(os.path.dirname(a.out), 'models.json')
    for part, f in (('soup', soup), ('kit', kit), ('dyn', dyn), ('signs', signs), ('old', lambda o, j: signs(o, j, OLD_SIGNS, 'signs_mine_old', 1024))):
        if a.only and part not in a.only.split(','): continue
        J = {}; f(a.out, J); old = json.load(open(jp)) if os.path.isfile(jp) else {}; old.update(J); json.dump(old, open(jp, 'w'), indent=1)
