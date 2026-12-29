"""breaks.py: what breaks on mg_coldfront besides the windows (glass.py).

  build(C)    last part of extras.py
  walls       the layout names places in thin street and garden walls ("breach": [[x, y, width]] of a wall) where a hole opens a new view or way. The wall leaves that hole (ctx.py), a cracked section fills it:
              cf_brw_NN, solid, broken only by the script (shells, rockets, mines, a tank that drives through: src/48_break.js). In it stands the foot that stays; the rubble cf_brh_NN waits under the ground (heap_be, heap_ce: with a mound over the end where the wall stops)
  props       chairs, mugs, bottles, boxes, fences, snowmen that stand there already become things that break when shot (cf_brk_NNN). Solid for bullets; men pass (interactExclude) where they passed before, and are stopped by the fences and chairs that stopped them
Models: tools/make_breaks.py. Not seen in CS2. AI-generated (Claude) for skink52."""
import json, math, os, re
import ctx as X
import shapes as S
import vmaplib
OUT = os.environ.get('COLDFRONT_EXTRAS', 'F:/CS2Offload/coldfront_extras_20261229') + '/breaks'; REL = 'models/coldfront/breaks/cf_br_%s.vmdl'
B = 'models/generic/winebottle_kit_01/wine_bottle_02_%s'; Z_HEAP = -70.0
# prop in the map: (what takes its place, one or several by turns, health for stock ones without their own, how far one sees it, most of them)
SWAP = {'models/props/cs_office/coffee_mug.vmdl': (None, 5, 1100, 40), B % 'a.vmdl': (B % 'a_breakable.vmdl', 0, 1300, 20), B % 'c.vmdl': (B % 'c_breakable.vmdl', 0, 1300, 20),
        'models/generic/tableware_kit_01/tablewarekit01_tableplate_01.vmdl': (None, 5, 1100, 12), 'models/cs_italy/seating/chair/wood_chair_1.vmdl': (None, 40, 1900, 40), 'models/props/cs_italy/radio_wooden.vmdl': (None, 30, 1300, 10),
        'models/props_interiors/lamp_table02.vmdl': (None, 10, 1300, 4), 'models/cs_italy/italy_crates/italy_wooden_crate_02.vmdl': (tuple(REL % ('box_' + q) for q in 'bcab'), 0, 3000, 60),
        **{'models/coldfront/%s/cf_%s.vmdl' % (f, n): (REL % n, 0, far, 40) for f, n, far in (('litter', 'lit_crate_a', 3200), ('litter', 'lit_crate_b', 2600), ('litter', 'lit_crate_c', 2600), ('litter', 'lit_bottles_a', 1800), ('yard', 'yard_fence', 4500), ('yard', 'yard_sledge_up', 2600),
                                                                                        ('yard', 'yard_snowman', 5200), ('feet', 'f_pallets', 4200), ('feet', 'f_board', 3600))}}


def places(d):
    """[(number, wall, x, y, width)] in the order the script's data has too (tools/export_layout.py)"""
    return [(i, *q) for i, q in enumerate(((w, float(g[0]), float(g[1]), float(g[2])) for w in d['walls'] for g in w.get('breach') or ()), 1)]


def near(d, p, pad):
    """in or just beside such a hole: nothing may lie or stand there, it would hang in the air or bar the way when the wall is gone"""
    return any(math.dist(p, g[:2]) < g[2] / 2 + pad for w in d['walls'] for g in w.get('breach') or ())


def pose(w, x, y):
    ln = [tuple(map(float, q[:2])) for q in w['line']]; a, b = min(zip(ln, ln[1:]), key=lambda q: math.dist(q[0], (x, y)) + math.dist(q[1], (x, y)) - math.dist(*q))
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def free_end(w, x, y, yaw, wide):
    """+1 or -1: that end of the section (along its x) is where the whole wall stops, in the open; 0: wall on both sides"""
    a = math.radians(yaw); return next((s for s, q in ((-1, w['line'][0]), (1, w['line'][-1])) if math.dist(q[:2], (x + math.cos(a) * wide / 2 * s, y + math.sin(a) * wide / 2 * s)) < 4), 0)


def walls(C, J):
    import town_walls as TW
    n = []; miss = []                                                                         # the section is of the wall's own brick; between timber or panels it is a concrete panel
    for i, w, x, y, wide in places(C.d):
        k = {'brick_r': 'b', 'brick_w': 'w'}.get(TW.style(C, w)[1], 'c'); h = int(w['h']); m = 'wall_%s_%d' % (k, h)
        if m not in J: miss.append('%s: no model %s' % (w['id'], m)); continue
        yaw = pose(w, x, y); a = math.radians(yaw); z = max(C.surf(x, y) - 3, min(C.surf(x + math.cos(a) * s, y + math.sin(a) * s) for s in (-80, 0, 80))); at = (round(x, 2), round(y, 2), round(z, 2))
        C.dyn('cf_brw_%02d' % i, REL % m, at, (0, yaw, 0), solid='6', spawnflags='0', disableshadows='0', PerformanceMode='PM_NORMAL', BreakableContentsType='BC_DEFAULT')
        za, zb = (C.surf(x + math.cos(a) * s, y + math.sin(a) * s) for s in (-70, 70)); tip = math.degrees(math.atan2(za - zb, 140)) if abs(za - zb) > 4 else 0.0          # the rubble lies along the slope
        end = free_end(w, x, y, yaw, wide); heap = 'heap_%se' % k if end and 'heap_%se' % k in J else 'heap_' + k; turn = 180 if end < 0 and heap[-1] == 'e' else 0          # a mound over the end that stops in the open: it is at the model's +x
        if end and heap[-1] != 'e': miss.append('%s: no model heap_%se for its free end' % (w['id'], k))
        C.dyn('cf_brh_%02d' % i, REL % heap, (at[0], at[1], at[2] + Z_HEAP - (2 if tip else 0)), (-tip if turn else tip, (yaw + turn) % 360, 0), solid='0', disableshadows='1'); C.prop(REL % ('stump_' + k), at, yaw, key='breaks/stump%02d' % i, solid='0', disableshadows='1')
        n.append('%d %s %d %d' % (i, w['id'], x, y))
    C.bad += ['breaks: an open hole in ' + q for q in miss]
    C.note('breaks: %d wall sections that shells, rockets and tanks open: %s%s' % (len(n), '; '.join(n), '; NOT placed: ' + '; '.join(miss) if miss else ''))


def props(C, J):
    L = vmaplib.new_children; got = {}; k = 0
    for e in list(L):
        if e.type != 'CMapEntity': continue
        try: q = X.G.props_of(e)
        except Exception: continue
        m = (q.get('model') or '').lower()
        if q.get('classname') != 'prop_static' or m not in SWAP: continue
        new, hp, far, most = SWAP[m]; new = new[got.get(m, 0) % len(new)] if isinstance(new, tuple) else new or m
        if got.get(m, 0) >= most or new.startswith('models/coldfront/breaks/') and new.split('cf_br_')[-1][:-5] not in J: continue
        at, ang, sc = tuple(e.get('origin')), tuple(e.get('angles')), tuple(e.get('scales')); k += 1; got[m] = got.get(m, 0) + 1
        if max(sc) - min(sc) > .02: sc = (1.0, 1.0, 1.0)                                       # a thing that breaks has one scale only
        kv = dict(solid='6', spawnflags='0', disableshadows='1' if far < 1500 else q.get('disableshadows', '0'), rendercolor=q.get('rendercolor') or '255 255 255', PerformanceMode='PM_NORMAL', BreakableContentsType='BC_DEFAULT', interactExclude='player,npc' if q.get('solid') == '0' else '', fademindist=str(int(far * .85)), fademaxdist=str(far))
        n = C.dyn('cf_brk_%03d' % k, new, at, ang, cls='prop_dynamic_override' if hp else 'prop_dynamic', **(dict(kv, health=str(hp)) if hp else kv));      # an override with health 0 never breaks; a plain one takes the health in its model
        n.attr('scales')[2] = sc; L.remove(e); C._count('ent/prop_static', -1)
    C.note('breaks: %d props break when they are shot: %s' % (k, ', '.join('%s %d' % (m.split('/')[-1][:-5], v) for m, v in sorted(got.items(), key=lambda q: -q[1]))))


def build(C):
    f = OUT + '/breaks.json'
    if not (getattr(C, 'own', False) and os.path.exists(f)): C.note('breaks: the models of make_breaks.py are missing, nothing breaks but the windows'); C.bad += ['breaks: an open hole in ' + w['id'] for _, w, *_ in places(C.d)] if getattr(C, 'own', False) else []; return
    J = json.load(open(f)); J = {re.sub('^cf_br_', '', k): v for k, v in J.items()}; walls(C, J); props(C, J)
