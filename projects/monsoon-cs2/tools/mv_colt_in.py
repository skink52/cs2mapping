"""the US pistol: mg_trenchwarfare's Colt (modelled in code, seen in CS2 there) into this map's addon under the old pistol's paths (docs/WEAPONS.md "The M1911A1").

usage: python mv_colt_in.py [<addon content out>] [--src <trench addon content>] [--check]      default ../out/addon, ../../trenchwarfare-cs2/out/addon

Copies models/weapons/ww1/colt_m1911/* to .../mv/m1911/ and the gun's own five pictures and .vmat. In the file names and in the text of .vmdl, .vmat and .dmx `ww1/colt_m1911` becomes
`mv/m1911` and `colt_m1911` becomes `m1911` (binary DMX: the strings are zero-ended, nothing counts their length). weapon_hkp2000's model path in weapons.vdata and on the server stays the same.
Trench's own skins are NOT taken: Monsoon's (jungle, gold, leaf) come from tools/mv_gun_skins.py, which must run afterwards; a second run keeps them. Files the new gun does not have
(the old one's m1911_lambert1*) are named, never deleted. --check: compares only, exit 1 on a difference or a missing file. AI-generated (Claude)."""
import os, re, sys
sys.dont_write_bytecode = True
from mv_gun_skins import groups, is_skin
HERE = os.path.dirname(os.path.abspath(__file__)); OLD, NEW = 'colt_m1911', 'm1911'


def main(argv):
    src = argv[argv.index('--src') + 1] if '--src' in argv else os.path.join(HERE, '..', '..', 'trenchwarfare-cs2', 'out', 'addon')
    if not os.path.isdir(src): src = 'C:/source1/cs2mapping/projects/trenchwarfare-cs2/out/addon'      # (a work copy of this project alone)
    args = [a for a in argv if not a.startswith('--') and a != src]; out = os.path.abspath(args[0] if args else os.path.join(HERE, '..', 'out', 'addon')).replace('\\', '/'); check = '--check' in argv; bad = n = 0; named = set()
    for top in ('models', 'materials/models'):
        a, b = '%s/%s/weapons/ww1/%s' % (src, top, OLD), '%s/%s/weapons/mv/%s' % (out, top, NEW); want = set()
        for f in sorted(os.listdir(a)):
            if is_skin(f, OLD): continue
            d = open('%s/%s' % (a, f), 'rb').read(); g = f.replace(OLD, NEW)
            if not f.endswith('.png'):
                d = d.replace(b'weapons/ww1/' + OLD.encode(), b'weapons/mv/' + NEW.encode()).replace(OLD.encode(), NEW.encode())
                if g in (NEW + '.vmdl', NEW + '_mag.vmdl'): d = groups(d, NEW, NEW)
                if b'ww1/' in d or b'colt' in d: print('PROBLEM %s still names the trench gun' % g); bad += 1
                named |= {x.decode() for x in re.findall(rb'(?:materials/)?models/weapons/mv/[a-z0-9_/]+\.[a-z]+', d)}
            p = '%s/%s' % (b, g); want.add(g)
            if os.path.isfile(p) and open(p, 'rb').read() == d: continue
            n += 1
            if not check: os.makedirs(b, exist_ok=True); open(p, 'wb').write(d)
        for f in (os.listdir(b) if os.path.isdir(b) else ()):
            if f not in want and not is_skin(f, NEW): print('not of this gun, nothing names it: %s/%s' % (b, f))
    gone = sorted(x for x in named if not os.path.isfile('%s/%s' % (out, x)))
    for x in gone: print('PROBLEM: named, but not there: %s%s' % (x, ' (run mv_gun_skins.py --only m1911)' if is_skin(x.rsplit('/', 1)[1], NEW) else ''))
    print('m1911: %d %s, %d paths named' % (n, 'differ' if check else 'written', len(named)))
    return 1 if bad or (check and (n or gone)) else 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
