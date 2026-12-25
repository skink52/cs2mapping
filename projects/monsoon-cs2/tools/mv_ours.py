"""Our own rebuilt wrecks in place of the converted vehicles, at the spots the map marks as wrecks (mv_places.wreck -> W.wrecks). AI-generated (Claude)
for skink52. Off unless MV_OURS names them (mv_models.OUR_VEHICLES); design/monsoon_join/VEHICLES.md.

Runs after everything is placed and only changes the model of an entity: no position, no turn, no key, nothing else on the map moves. Parked, whole
vehicles (the APC at the gate and the one at the bridge's fuel point, jeeps) are not wrecks and stay.
"""
import math
import mv_models as M

SWAP = {'m113_hulk': (M.ext('m113'),), 'truck_wreck': (M.ext('m35'), M.ext('ural'))}


def build(W):
    want = {old: M.mv(new) for new, olds in SWAP.items() if new in M.OURS for old in olds}; done = []
    if not want: return done
    import vmaplib
    from mv_perf import _set
    for c in vmaplib.new_children:
        if c.type != 'CMapEntity': continue
        p = c.get('entity_properties'); m = p.get('model') if p is not None else None
        if m not in want or p.get('classname') != 'prop_static': continue
        o = c.get('origin')
        if not any(math.hypot(w['x'] - o[0], w['y'] - o[1]) < 2.0 for w in getattr(W, 'wrecks', ())): continue
        _set(p, 'model', want[m]); done.append('%s -> %s at (%.0f, %.0f)' % (m.split('/')[-1][:-5], want[m].split('/')[-1][:-5], o[0], o[1]))
        for e in [e for e in W.exc if e[0] == m and math.hypot(e[1] - o[0], e[2] - o[1]) < 2.0]: W.exc.append([want[m]] + list(e[1:]))
    print('mv_ours: %d wrecks are ours: %s' % (len(done), '; '.join(done))); return done
