"""burn_fx.py: writes the particles of a hit tank (thin smoke, dark smoke, fire, the explosion) and checks them.

  python -B burn_fx.py [--out <addon folder>]       writes particles/coldfront/cf_tank_{thin,dark,burn,death}*.vpcf, then checks them (exit 1 on a mistake)
  python -B burn_fx.py --check [--out <folder>]     only checks what is there

thin, dark, burn: endless, the script starts and stops them (src/36_tank_burn.js) and hangs them on the hull, later on the wreck. death: once, 3 s of new sprites at most.
The entity stands on the engine deck's left edge, z up, y left: the smoke leans out to that side, or its column would stand in the driver's line of fire (preview of 24 Dec 2026). Sprites near a camera fade (`near`): the driver sits 420 u behind that smoke and must see where he aims.
The text layout and the check are those of the tank gun's particles (tank_fx.py, fx_check.py; CF_FX says where). Compiled and looked at in the test yard on 24 Dec 2026.
No Valve file is copied: stock pictures are named by path. AI-generated (Claude) for skink52."""
import glob, math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ.get('CF_FX', 'D:/work/warfare3/fx/final'))
import tank_fx as F, fx_check as K
import kv3text as T

OUT = 'D:/work/warfare3/fx/burn'; WIND = (0.0, -38.0, 95.0)      # the map's wind, and how fast it rises
BALL = [(0, 'ffa04a'), (.25, 'd85a18'), (.6, '5a2008'), (1, '140c08')]      # the body behind the flames: deep, soon dark. Brighter and it covers them as one flat pale ball (seen in CS2, 24 Dec 2026)
LAYERS = {
    # 1. a grey thread: hit, no more than that
    'thin_smoke': dict(rate=(8, 0), life=(1.8, 2.6), at=((-14, -14, 0), (14, 14, 6)), speed=((-10, 45, 80), (10, 80, 130)), drag=1.2, wind=WIND, size=(34, 48, 3.0, .6), see=[(0, 0), (.08, .46), (.4, .30), (1, 0)],
                       colour=[(0, '8c8a86'), (1, 'b4b4b2')], bright=1.0, own=.125, sheet='smoke', near=(.16, .42)),
    # 2. a black column about 400 u high: seen over the hedges, across the river
    'dark_smoke': dict(rate=(12, 0), life=(3.2, 4.2), at=((-26, -22, 0), (26, 22, 10)), speed=((-18, 95, 110), (18, 150, 180)), drag=1.0, wind=WIND, size=(62, 86, 3.6, .6), see=[(0, 0), (.05, .95), (.5, .74), (1, 0)],
                       colour=[(0, '0f0d0c'), (.5, '1c1a18'), (1, '3a3835')], bright=.55, own=0, sheet='smoke', near=(.16, .42)),
    # 3. fire on the engine deck: body, tongues on top of it, embers, its glow and one light without shadows
    'burn_body': dict(rate=(16, 0), life=(.45, .75), at=((-36, -28, -4), (36, 28, 6)), speed=((-15, -15, 90), (15, 15, 190)), drag=1.0, size=(46, 70, 1.3, .6), see=[(0, 0), (.15, .62), (.6, .45), (1, 0)], colour=BALL, bright=1.2, own=1, sheet='smoke', near=(.3, .8)),
    'burn_tongue': dict(rate=(18, 0), life=(.40, .70), at=((-32, -24, -4), (32, 24, 4)), speed=((-12, -12, 120), (12, 12, 240)), drag=1.0, size=(50, 78, 1.1, .5), see=[(0, 0), (.15, .9), (.6, .6), (1, 0)], colour=[(0, 'ffe0a0'), (.5, 'ff9c3c'), (1, 'c04a14')], bright=7.0, own=1, sheet='flame', add=True, near=(.3, .8)),
    'burn_ember': dict(rate=(12, 0), life=(.7, 1.3), at=((-30, -24, 0), (30, 24, 10)), speed=((-50, -50, 120), (50, 50, 280)), drag=.8, size=(2.0, 3.4, .6, .5), see=[(0, 1), (.6, .8), (1, 0)], colour=[(0, 'ffd890'), (1, 'ff6a20')], bright=2.6, own=1, sheet='spark', add=True, trail=(.02, .04)),
    'burn_glow': dict(rate=(6, 0), life=(.40, .40), at=((0, 0, 20), (0, 0, 40)), size=(210, 280, 1, .5), see=[(0, 0), (.5, .30), (1, 0)], colour=[(0, 'ff9a40')], bright=1.4, own=1, sheet='glow', add=True, near=(.4, 1.0)),
    'burn_light': dict(rate=(10, 0), life=(.20, .20), at=((0, 0, 60), (0, 0, 60)), size=(620, 760, 1, .5), see=[(0, 0), (.5, 1), (1, 0)], colour=[(0, 'ff9a48')], bright=.9, sheet='light'),
    # the end: flash, ball of fire, what flies about, black smoke, a skirt of dust, one light
    'death_core': dict(born=[(4, 0, 0)], life=(.07, .11), at=((-40, -30, 0), (40, 30, 60)), size=(300, 420, 1.3, .75), see=[(0, 1), (.45, .7), (1, 0)], colour=[(0, 'fff2d0'), (.5, 'ffc060'), (1, 'ff8a30')], bright=5.0, own=1, sheet='glow', add=True, near=(.9, 1.8)),
    'death_ball': dict(born=[(12, 0, 0), (8, .03, .22)], life=(.55, 1.0), ring=(5, 50, (1, 1, .6), 160, 520), at=((0, 0, 10), (0, 0, 40)), speed=((-60, -60, 120), (60, 60, 460)), drag=3.2, size=(120, 170, 2.0, .75), see=[(0, .35), (.25, .6), (.65, .6), (1, 0)], colour=BALL, bright=1.0, own=1, sheet='smoke', near=(.8, 1.7)),
    'death_hot': dict(born=[(12, 0, 0), (8, .04, .24)], life=(.45, .8), ring=(5, 45, (1, 1, .6), 140, 460), at=((0, 0, 10), (0, 0, 40)), speed=((-60, -60, 140), (60, 60, 420)), drag=3.2, size=(110, 160, 1.8, .7), see=[(0, .9), (.6, .75), (1, 0)], colour=[(0, 'ffe2a8'), (.5, 'ff9c3c'), (1, 'c04a14')], bright=6.0, own=1, sheet='flame', add=True, near=(.8, 1.7)),
    'death_bits': dict(born=[(30, 0, .02)], life=(.8, 1.7), at=((-40, -30, 20), (40, 30, 60)), speed=((-520, -520, 260), (520, 520, 980)), drag=.5, fall=-760, size=(4.0, 8.0, .7, .5), see=[(0, 1), (.6, .85), (1, 0)], colour=[(0, 'ffe0a0'), (.5, 'ff8c3c'), (1, 'a03a14')], bright=2.6, own=1, sheet='spark', add=True, trail=(.03, .06)),
    'death_smoke': dict(born=[(10, .06, .35), (12, .4, 2.4)], life=(3.2, 4.8), at=((-50, -40, 10), (50, 40, 60)), speed=((-120, -120, 120), (120, 120, 320)), drag=1.4, wind=WIND, size=(120, 165, 3.0, .7), see=[(0, 0), (.05, .95), (.45, .72), (1, 0)], colour=[(0, '0f0d0c'), (.5, '1c1a18'), (1, '3a3835')], bright=.55, own=0, sheet='smoke', near=(.35, .9)),
    'death_dust': dict(born=[(16, 0, .05)], life=(1.1, 1.9), ring=(40, 110, (1, 1, 0), 380, 760), at=((0, 0, -50), (0, 0, -40)), speed=((0, 0, 16), (0, 0, 46)), drag=3.4, wind=(0, -18, 3), size=(50, 76, 3.0, .72), see=[(0, .2), (.04, .60), (.3, .34), (1, 0)], colour=F.DUST, bright=1.0, own=.125, sheet='smoke', soft=52, near=(.5, 1.0)),
    'death_light': dict(born=[(1, 0, 0)], life=(.30, .30), at=((0, 0, 90), (0, 0, 90)), size=(2000, 2000, 1, .5), see=[(0, 1), (.4, .6), (1, 0)], colour=[(0, 'ffb060')], bright=1.6, sheet='light')}
MOST = dict(thin=26, dark=58, burn=70, death=116)      # room for sprites in one effect
ENDLESS = ('thin', 'dark', 'burn'); LAST = 2.5             # s after which the explosion makes nothing new
ME = 'cf_tank_'; BOX = 900


def layer(q):
    if 'born' in q: o = F.layer(q)
    else:
        o = F.layer(dict(q, rate=(q['rate'][0], 60.0))); o['m_nMaxParticles'] = int(math.ceil(q['rate'][0] * q['life'][1])) + 2
        for e in o['m_Emitters']: del e['m_flEmissionDuration']                    # no such word = no end, as in models/torch/torch_fx.py
    return dict(o, m_BoundingBoxMin=F.V((-BOX,) * 3), m_BoundingBoxMax=F.V((BOX,) * 3))


def write(out):
    d = out + '/' + F.DIR; os.makedirs(d, exist_ok=True); W = {ME + n: layer(q) for n, q in LAYERS.items()}
    for g in MOST: W[ME + g] = dict(F.parent([ME + n for n in LAYERS if n.startswith(g + '_')]), m_BoundingBoxMin=F.V((-BOX,) * 3), m_BoundingBoxMax=F.V((BOX,) * 3))
    for f in glob.glob(d + '*.vpcf'):
        if os.path.basename(f)[:-5] not in W: os.remove(f)                         # the folder is ours alone
    for n, o in W.items(): open(d + n + '.vpcf', 'w', encoding='utf-8', newline='\n').write(T.dumps(T.KV3(F.HDR, o)))
    return sorted(W)


def check(out, say=print):
    """reads the files back: every word known, pictures there, endless only where it is meant, few sprites, all of them dying"""
    O, bad, vals, room = {}, 0, 0, dict.fromkeys(MOST, 0)
    for f in sorted(glob.glob(out + '/' + F.DIR + ME + '*.vpcf')):
        d = T.load(f); O[os.path.basename(f)[:-5]] = K.plain(d.root); bad += d.header.strip() != F.HDR
    if set(O) != {ME + n for n in LAYERS} | {ME + g for g in MOST}: say('  ERROR files: %s' % sorted(O)); bad += 1
    full = {F.DIR + n + '.vpcf': o for n, o in O.items()}
    for n, o in O.items():
        err, warn, k = K.names(o, full); vals += k; g = n[len(ME):].split('_')[0]
        if o.get('m_Emitters'):
            err += K.shine(o); room[g] += o['m_nMaxParticles']; life = max(K.top(q['m_InputValue']) for q in o['m_Initializers'] if q['_class'] == 'C_INIT_InitFloat' and q.get('m_nOutputField') == F.LIFE)
            if g in ENDLESS:
                need = sum(math.ceil(K.top(e['m_flEmitRate']) * life) for e in o['m_Emitters'])
                if any('m_flEmissionDuration' in e for e in o['m_Emitters']): err.append('it ends by itself')
                if o['m_nMaxParticles'] < need: err.append('m_nMaxParticles is too small')
            else:
                _, last, e2 = K.burden(o); err += e2
                if last > LAST: err.append('still makes sprites after %.1f s' % last)
            if not any(q['_class'] == 'C_OP_Decay' for q in o['m_Operators']): err.append('its sprites never die')
        for e in err: say('  ERROR %s: %s' % (n, e))
        for w in warn: say('  warn  ' + w)
        bad += len(err)
    for g, lim in MOST.items():
        if room[g] > lim: say('  ERROR %s: room for %d sprites, limit %d' % (g, room[g], lim)); bad += 1
    say('%d particle files, %d values checked, room for %s sprites, %d errors' % (len(O), vals, ' '.join('%s %d' % q for q in room.items()), bad)); return bad


if __name__ == '__main__':
    a = sys.argv[1:]; out = a[a.index('--out') + 1] if '--out' in a else OUT
    if '--check' not in a: print('written: %d files to %s' % (len(write(out)), out))
    sys.exit(1 if check(out) else 0)
