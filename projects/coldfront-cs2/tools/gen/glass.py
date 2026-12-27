"""glass.py: the windows of the open houses of mg_coldfront: frame, frosted pane that breaks, and the ice and glass teeth that stay.

  build(C)     called at the end of play.build. Holes keep the size and place the layout gives them; nothing here is solid but the pane itself
  C.panes      what was placed: [(name or None, house, model, centre, yaw)], for the report and the checks

Models: models/glass/build.py (origin = middle of the hole on the pane's plane, +x out of the house). Names cf_pane_01, 02 ... without a gap: src/44_glass.js looks them up that way.
About one hole in five has lost its pane before the battle; a few of these are boarded up. On the ground floor of the damaged house B1 none is left. AI-generated (Claude) for skink52."""
import math
import own_addon
import shapes as S
import town_house as H

M = 'models/cf/glass/'
BARE = {('B1', 1)}                                                               # (house, floor) shot to pieces: frames and teeth, no pane. Its upper room has glass again: men climb up there for the view
OPEN = ('A_barn', 'A_stable', 'D_goods', 'D_roundhouse', 'church_tower', 'works_s', 'works_n', 'vault')      # sheds, barns and towers without glass
SIZE = {48.0: '44x44', 60.0: '44x56'}                                            # height of the hole: pane
BOARDED, BROKEN = .08, .12                                                       # share of the holes


def holes(C):
    """[(house, building number, x, y, z of the middle, yaw outward, 48x48 or 48x60, floor number)] in a fixed order. From C.inner, the rooms as town.build made them: a window that gave way to a stair door
    or a covered way is not in there. The church is not either (it has pews, no furniture pass): its holes come from town_house.given"""
    out = []; num = {b['id']: i for i, b in enumerate(C.d['buildings'])}; rooms = {}
    for d in getattr(C, 'inner', ()): rooms.setdefault(d['id'], (d['p'], d['by'], d['base']))
    for k, i in num.items():
        b = C.d['buildings'][i]
        if k in rooms or not b.get('enter') or b.get('state') == 'ruin': continue
        _, p, z = H.house(C, i); rooms[k] = (p, H.given(C, i, b, p), z)
    for k in sorted(rooms, key=lambda q: num.get(q, 999)):
        if k in OPEN or k not in num: continue                                   # the gate rooms' slits are 24 wide: for shooting only, they stay open
        p, by, z = rooms[k]
        for e, ops in sorted(by.items()):
            a, c = p[e - 1], p[e]; L = math.dist(a, c); u = ((c[0] - a[0]) / L, (c[1] - a[1]) / L)
            for s, w, lo, hi, kind in ops:
                if kind != 'open' or w != 48.0 or hi - lo not in SIZE: continue
                out.append((k, num[k], a[0] + u[0] * s, a[1] + u[1] * s, z + (lo + hi) / 2, math.degrees(math.atan2(-u[0], u[1])), '48x%d' % (hi - lo), 2 if lo > 100 else 1))
    return out


def build(C):
    C.panes = []; have = own_addon.staged() if C.own else set(); need = [M + 'cf_pane_%s_%s.vmdl' % (s, v) for s in SIZE.values() for v in 'abcx']
    if any(q not in have for q in need): C.note('no glass in the windows: %s not in %s' % (next(q for q in need if q not in have).split('/')[-1], own_addon.OUT)); return
    r = C.rng('glass'); H_ = holes(C); idx = [i for i, h in enumerate(H_) if (h[0], h[7]) not in BARE]; r.shuffle(idx); fate = {}; seen = set(); n = 0
    for want, share in (('boards', BOARDED), ('broken', BROKEN)):                 # upstairs nothing is boarded and at most one pane a floor is gone: those rooms are climbed for the view
        left = round(share * len(idx))
        for i in idx:
            q = (H_[i][0], H_[i][7])
            if left < 1: break
            if i in fate or q[1] == 2 and (want == 'boards' or q in seen): continue
            fate[i] = want; seen.add(q); left -= 1
    for i, (house, k, x, y, z, yaw, hole, floor) in enumerate(H_):
        kind = 't' if H.look(C, k)['typ'] == 'timber' else 'm'; dep = 3.6 if kind == 't' else 5.0; a = math.radians(yaw); at = (x - dep * math.cos(a), y - dep * math.sin(a), z)
        what = 'broken' if (house, floor) in BARE else fate.get(i, 'whole'); rim = 1 + (i + floor) % 2; key = 'glass/%s/%d' % (house, i)
        C.prop(M + 'cf_wframe_%s_%s.vmdl' % (hole, kind), at, yaw, key=key + '/frame', solid='0'); C.prop(M + 'cf_wrim_%s_%d.vmdl' % (hole, rim), at, yaw, key=key + '/rim', solid='0', disableshadows='1')
        if what == 'boards': C.prop(M + 'cf_wboards_%s_%d.vmdl' % (hole, 1 + r.randrange(2)), at, yaw, key=key + '/boards', solid='0')
        if what != 'whole': C.panes.append((None, house, what, at, yaw)); continue
        q = r.random(); v = 'x' if q < .1 else 'c' if q < .3 else 'a' if q < .65 else 'b'; n += 1; name = 'cf_pane_%02d' % n; model = M + 'cf_pane_%s_%s.vmdl' % (SIZE[float(hole[3:])], v); C.panes.append((name, house, model, at, yaw))
        # keys copied from stock maps (de_inferno, hammer id 13103:3:34367): solid 6 = its own hull, no health key: the model's prop_data says 1
        C.dyn(name, model, at, (0, yaw, 0), solid='6', spawnflags='0', disableshadows='3', PerformanceMode='PM_NORMAL', BreakableContentsType='BC_DEFAULT')
    up = {h[0] for h, q in zip(H_, C.panes) if h[7] == 2 and q[0]}; lost = [b['id'] for b in C.d['buildings'] if b.get('enter') and b.get('upper') and b['id'] not in up]
    if lost: C.note('upper floors without a pane: ' + ', '.join(lost))
    C.note('windows: %d holes with a frame, %d panes that break, %d broken before, %d of them boarded' % (len(H_), n, len(H_) - n, sum(q[2] == 'boards' for q in C.panes)))
