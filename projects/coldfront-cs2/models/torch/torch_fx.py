"""torch_fx.py: writes the particles of the blowtorch at work (sparks, a flickering glow, a light) and checks them.

  python -B torch_fx.py [--out <addon folder>]       writes particles/coldfront/cf_torch_work*.vpcf, then checks them (exit 1 on a mistake)
  python -B torch_fx.py --check [--out <folder>]     only checks what is there

The entity (info_particle_system) stands on the hull, x points AWAY from the hull. Endless: it runs until Stop, and every sprite dies by itself within 0.6 s after that.
The text layout and the check are those of the tank gun's particles (tank_fx.py, fx_check.py, CF_FX says where). Never compiled, not seen in CS2: simulated only.
No Valve file is copied: stock pictures are named by path. AI-generated (Claude) for skink52."""
import glob, math, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.environ.get('CF_FX', 'D:/work/warfare3/fx/final'))
import tank_fx as F, fx_check as K
import kv3text as T

OUT = 'D:/work/warfare3/repair/addon'; ME = 'cf_torch_work'
LAYERS = {
    # thrown off the hull in a cone, falling
    'sparks': dict(rate=(60, 0), life=(.25, .60), at=((0, 0, 0), (0, 0, 0)), speed=((120, -85, -70), (320, 85, 110)), drag=1.0, fall=-420, size=(1.3, 2.2, .6, .5), see=[(0, 1), (.55, .9), (1, 0)], colour=[(0, 'fff0c0'), (.4, 'ffc060'), (1, 'ff7a28')], bright=3.0, own=1, sheet='spark', add=True, trail=(.020, .034)),
    # where the flame meets the steel: a new glow 20 times a second, each of another size
    'core': dict(rate=(20, 0), life=(.09, .10), at=((1.0, 0, 0), (1.6, 0, 0)), size=(5, 8, 1.25, .5), see=[(0, .5), (.3, 1), (1, 0)], colour=[(0, 'bfe0ff'), (1, '7ab0ff')], bright=2.2, own=1, sheet='glow', add=True, lock=True),
    # two lights always overlap, one growing while the other fades; their size differs a little: that is the flicker. No shadows
    'light': dict(rate=(10, 0), life=(.20, .20), at=((7, 0, 0), (7, 0, 0)), size=(170, 210, 1, .5), see=[(0, 0), (.5, 1), (1, 0)], colour=[(0, 'a8ccff')], bright=.22, sheet='light')}
MOST, DEAD = 50, 0.6          # sprites alive at most, s until the last one is gone after Stop


def layer(q):
    """a layer of tank_fx without an end"""
    n = int(math.ceil(q['rate'][0] * q['life'][1])) + 2; o = F.layer(dict(q, rate=(q['rate'][0], 60.0))); o['m_nMaxParticles'] = n; o['m_BoundingBoxMin'], o['m_BoundingBoxMax'] = F.V((-260,) * 3), F.V((260,) * 3)
    for e in o['m_Emitters']: del e['m_flEmissionDuration']                    # no such word = no end: 702 of the 1,082 emitters of this kind in known_fields.json have none
    return o


def write(out):
    d = out + '/' + F.DIR; os.makedirs(d, exist_ok=True); W = {ME + '_' + n: layer(q) for n, q in LAYERS.items()}; W[ME] = dict(F.parent(list(W)), m_BoundingBoxMin=F.V((-260,) * 3), m_BoundingBoxMax=F.V((260,) * 3))
    for n, o in W.items(): open(d + n + '.vpcf', 'w', encoding='utf-8', newline='\n').write(T.dumps(T.KV3(F.HDR, o)))
    return ['%s%s.vpcf' % (F.DIR, n) for n in W]


def check(out, say=print):
    """reads the files back: every word known, pictures there, endless on purpose, few sprites, all dead soon after Stop"""
    O, bad, alive, vals = {}, 0, 0, 0
    for f in sorted(glob.glob(out + '/' + F.DIR + ME + '*.vpcf')):
        d = T.load(f); O[F.DIR + os.path.basename(f)] = K.plain(d.root); bad += d.header.strip() != F.HDR
    kids = [c['m_ChildRef'] for c in O.get(F.DIR + ME + '.vpcf', {}).get('m_Children', [])]
    if sorted(kids) != sorted(p for p in O if not p.endswith(ME + '.vpcf')) or len(kids) != len(LAYERS): say('  ERROR the parent names %s' % kids); bad += 1
    for p, o in O.items():
        err, warn, k = K.names(o, O); vals += k; err += K.shine(o)
        if o.get('m_Emitters'):
            life = max(K.top(q['m_InputValue']) for q in o['m_Initializers'] if q['_class'] == 'C_INIT_InitFloat' and q.get('m_nOutputField') == F.LIFE); n = sum(math.ceil(K.top(e['m_flEmitRate']) * life) for e in o['m_Emitters']); alive += o['m_nMaxParticles']
            if any('m_flEmissionDuration' in e for e in o['m_Emitters']): err.append('it ends by itself')
            if o['m_nMaxParticles'] < n: err.append('m_nMaxParticles is too small')
            if life > DEAD: err.append('sprites live %.2f s' % life)
            if not any(q['_class'] == 'C_OP_Decay' for q in o['m_Operators']): err.append('its sprites never die')
            say('%-26s %2d alive at most, life %.2f s' % (p.split('/')[-1], n, life))
        for e in err: say('  ERROR %s: %s' % (p.split('/')[-1], e))
        for w in warn: say('  warn  ' + w)
        bad += len(err)
    if alive > MOST: say('  ERROR %d sprites' % alive); bad += 1
    say('%d particle files, %d values checked, room for %d sprites (limit %d), %d errors' % (len(O), vals, alive, MOST, bad)); return bad


if __name__ == '__main__':
    a = sys.argv[1:]; out = a[a.index('--out') + 1] if '--out' in a else OUT
    if '--check' not in a: print('\n'.join(write(out)))
    sys.exit(1 if check(out) else 0)
