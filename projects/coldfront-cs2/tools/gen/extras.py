"""extras.py: the last pass of run_gen.py: what makes the world of mg_coldfront lived in. Each part is a module of its own with build(C), run when it is there; it comes after ground, town, play and light, so
everything else stands already (C.may_dress, C.solid and C.keep know it).

  rail_extra.py   the railway yard: coach ends, signal bridge, salt conveyor        green.py    hedges, shrubs, ivy, reeds, gardens
  shops.py        signs, shop windows, posters                                      litter.py   rubbish, papers, stains, painted words
  yard.py         playground, bus stop, allotments, small things of every day
Environment CF_EXTRAS=green,litter runs only these (for a trial). A part that is not built says so and is left out. AI-generated (Claude) for skink52."""
import importlib, os, time
PARTS = ('rail_extra', 'green', 'shops', 'yard', 'litter')


def build(C):
    want = [q for q in os.environ.get('CF_EXTRAS', ','.join(PARTS)).split(',') if q]; here = os.path.dirname(os.path.abspath(__file__))
    for p in PARTS:
        if p not in want: continue
        if not os.path.exists('%s/%s.py' % (here, p)): C.note('extras: %s is not there' % p); continue
        t = time.time(); importlib.import_module(p).build(C); C.note('extras: %s in %.1f s' % (p, time.time() - t))
