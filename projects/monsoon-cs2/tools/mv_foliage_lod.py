"""Puts lod_foliage.py's wrappers in the place of the stock plants, at the very end of the generation (round 8, 23 Dec 2026). AI-generated (Claude)
for skink52. Only the model key of prop_static entities changes: same place, scale, skin, tint, fade, shadow and collision keys. Every pass and every
random draw before it still sees the stock model, so nothing moves.

MV_FOLIAGE_LODS=0: off (the map as before). A plant is swapped only when its wrapper's .vmdl is in the addon and out/foliage_lods.json lists it.
build(W): called by make_map.py after mv_perf.build. canon(): {wrapper: stock model} for the checks, which judge a wrapper as the stock plant.
    python mv_foliage_lod.py <in.vmap> <out.vmap>      the pass on a finished map (reads the whole map: about 3 GB)
    python mv_foliage_lod.py --check-compiled [game addon]"""
import json, os, sys
from collections import Counter
HERE = os.path.dirname(os.path.abspath(__file__)); PREFIX = 'models/mv/foliage_lod/'; GAME = 'C:/source1/links/game_addons/mg_monsoon'


def _addon(a=None): return a or os.environ.get('MV_OUT') or os.path.normpath(os.path.join(HERE, '..', 'out', 'addon'))


def report(addon=None):
    p = os.path.join(os.path.dirname(os.path.abspath(_addon(addon))), 'foliage_lods.json')
    if not os.path.exists(p): p = os.path.normpath(os.path.join(HERE, '..', 'out', 'foliage_lods.json'))
    try: return json.load(open(p))
    except (OSError, ValueError): return {}


def canon():
    """{wrapper model: stock model}, whether it is in the addon or not"""
    import lod_foliage as LF
    return dict({PREFIX + '%s/%s.vmdl' % (n, n): m for n, m in LF.STOCK.items()}, **TWO_SIDED)


# fix round 23 Dec 2026: Valve's root curtain is an open shell; tipped down the river banks 11 of 12 showed their insides (nothing: back faces are
# not drawn). The wrapper (tools/mv_lookfix.py roots) is the same model with every face drawn from both sides
TWO_SIDED = {PREFIX + 'hr_aztec_banyan_medium_roots_01_2s/hr_aztec_banyan_medium_roots_01_2s.vmdl': 'models/props/de_aztec/hr_aztec/aztec_foliage/hr_aztec_banyan_medium_roots_01.vmdl'}


def table(addon=None):
    """{stock model: wrapper} for the wrappers the map may use"""
    if os.environ.get('MV_FOLIAGE_LODS', '1') == '0': return {}
    a = _addon(addon); r = report(a); return {s: w for w, s in canon().items() if (w in TWO_SIDED or s in {v.get('stock') for v in r.values()}) and os.path.exists(os.path.join(a, w))}


def apply(ents, tab):
    from mv_perf import _get, _set
    c = Counter()
    for e in ents:
        p = e.get('entity_properties')
        if p is None or _get(p, 'classname') != 'prop_static': continue
        m = _get(p, 'model')
        if m in tab: _set(p, 'model', tab[m]); c[m.split('/')[-1][:-5]] += 1
    return c


def build(W=None):
    t = table()
    if not t: print('mv_foliage_lod: off or no wrappers in the addon: stock plants stay'); return
    import vmaplib
    c = apply([x for x in vmaplib.new_children if getattr(x, 'type', '') == 'CMapEntity'], t); print('mv_foliage_lod: %d plants of %d kinds on wrappers with far LODs: %s' % (sum(c.values()), len(c), dict(c.most_common()))); return c


def check_compiled(game=GAME):
    miss = [w for w in table().values() if not os.path.exists(os.path.join(game, w + '_c'))]
    for w in miss: print('MISSING', w + '_c')
    print('%d wrappers, %d not compiled%s' % (len(table()), len(miss), ': fix the compile, or generate the map with MV_FOLIAGE_LODS=0' if miss else '')); return 1 if miss else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--check-compiled': sys.exit(check_compiled(*a[1:2]))
    if len(a) != 2 or os.path.abspath(a[0]) == os.path.abspath(a[1]): print(__doc__); sys.exit(2)
    import dmx, mv_perf
    dmx.COMPACT = True; D = dmx.DMX.load(a[0]); print(apply(mv_perf._walk(D.root.get('world')), table())); D.save(a[1])
