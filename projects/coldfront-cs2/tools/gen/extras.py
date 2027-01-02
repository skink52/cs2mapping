"""extras.py: the last pass of run_gen.py: what makes the world of mg_coldfront lived in. Each part is a module of its own with build(C), run when it is there; it comes after ground, town, play and light, so
everything else stands already (C.may_dress, C.solid and C.keep know it).

  rail_extra.py   the railway yard: coach ends, signal bridge, salt conveyor        green.py    hedges, shrubs, ivy, reeds, gardens
  shops.py        signs, shop windows, posters                                      litter.py   rubbish, papers, stains, painted words
  yard.py         playground, bus stop, allotments, small things of every day       advent.py   the market in December: tree, stalls, lights
  wallart.py      paint on the border wall
  feet.py         snow drifts and dead grass at the foot of walls, dressing of large bare walls
  swap2.py        last of all: the new models of round 2 in the place of the old things, where they are built (reports/crude_list.json)
Environment CF_EXTRAS=green,litter runs only these (for a trial). A part that is not built says so and is left out. AI-generated (Claude) for skink52."""
import importlib, os, time
import ctx as X
PARTS = ('advent', 'rail_extra', 'green', 'shops', 'yard', 'wallart', 'feet', 'litter', 'breaks', 'swap2')


# single things that a rule put badly, seen in pictures or by check_stands.py: (word in the model's name, x, y). Taken out again when it stands there
OFF = (('fringe', -2753, 1179), ('fringe', -3134, 1281), ('fringe', -3115, -752), ('lit_', -2046, 1452), ('crate', 3230, 1430))


def tidy(C):
    import vmaplib
    L = vmaplib.new_children; done = []
    for word, x, y in OFF:
        q = [e for e in L if e.type == 'CMapEntity' and (lambda o: abs(o[0] - x) < 40 and abs(o[1] - y) < 40)(tuple(e.get('origin'))) and word in (X.G.props_of(e).get('model') or '')]
        for e in sorted(q, key=lambda e: abs(tuple(e.get('origin'))[0] - x) + abs(tuple(e.get('origin'))[1] - y))[:1]: L.remove(e); C._count('ent/prop_static', -1); done.append('%s %d %d' % (word, x, y))
    C.note('extras: %d of %d badly placed things taken out: %s' % (len(done), len(OFF), ', '.join(done)))


def build(C):
    want = [q for q in os.environ.get('CF_EXTRAS', ','.join(PARTS)).split(',') if q]; here = os.path.dirname(os.path.abspath(__file__))
    for p in PARTS:
        if p not in want: continue
        if not os.path.exists('%s/%s.py' % (here, p)): C.note('extras: %s is not there' % p); continue
        if p == 'breaks': tidy(C)
        t = time.time(); importlib.import_module(p).build(C); C.note('extras: %s in %.1f s' % (p, time.time() - t))
