"""test_props.py: every stock model the generated map uses, and every one the rooms may use: is it in CS2, and do its materials have all their textures?

  python test/gen/test_props.py [<generated .vmap> ...]        seconds; only reads (the game's pak01 and core)
Materials and textures lie under materials/ and under models/ (Valve's newer props): both are read (28 Dec 2026).
Why: CS2 ships models whose textures are gone (radiator01a, tv_monitor01_static): pink and black in the game, and neither the compiler nor the generator says a word (v15, 25 Dec 2026).
AI-generated (Claude) for skink52."""
import json, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)).replace('\\', '/'); ROOT = os.path.abspath(HERE + '/../../../..').replace('\\', '/')
sys.path[:0] = [ROOT + '/tools', ROOT + '/create', HERE + '/../../tools/gen']
import vpk

GAME = os.environ.get('CS2_GAME', 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game')
OURS = ('models/cf_', 'models/coldfront')


def main():
    paks = [p for p in (GAME + '/csgo/pak01_dir.vpk', GAME + '/core/pak01_dir.vpk') if os.path.exists(p)]
    if not paks: print('  skip  no CS2 here'); return 0
    V = [vpk.VPK(p) for p in paks]; has = lambda n: any(v.has(n) for v in V)
    get = lambda n: next(vpk.extract(p, n) for p, v in zip(paks, V) if v.has(n))
    import room_sets as RS
    want = {'models/%s.vmdl' % v[0]: 'room_sets ' + k for k, v in RS.PROPS.items()}
    for g in sys.argv[1:]: want.update({m: 'the map' for m in {x.decode() for x in re.findall(rb'models/[\w/.\-]+?\.vmdl', open(g, 'rb').read())}})
    seen, bad, own = {}, [], 0
    for m, who in sorted(want.items()):
        m = m.lower()
        if not has(m + '_c'):
            if m.startswith(OURS) or who == 'the map': own += 1
            else: bad.append('%s: %s is not in the game' % (who, m))
            continue
        for a in sorted({x.decode().lower() for x in re.findall(rb'(?<!/)(?:materials|models)/[\w/.\- ]+?\.vmat', get(m + '_c'))}):
            if a not in seen: seen[a] = ['no such material'] if not has(a + '_c') else sorted({t for t in (x.decode().lower() for x in re.findall(rb'(?<!/)(?:materials|models)/[\w/.\- ]+?\.vtex', get(a + '_c'))) if not has(t + '_c')})
            if seen[a]: bad.append('%s: %s: %s: %s' % (who, m, a, ', '.join(seen[a])))
    print('  %-4s textures of %d models, %d materials (%d models are not stock)' % ('FAIL' if bad else 'ok', len(want) - own, len(seen), own)); print('\n'.join('       ' + b for b in bad)); return bool(bad)


sys.exit(main())
