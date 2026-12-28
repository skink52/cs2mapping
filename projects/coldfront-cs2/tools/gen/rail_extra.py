"""rail_extra.py: the railway yard of mg_coldfront made whole. AI-generated (Claude) for skink52.

canopy(C, o)   D_signals and D_gantry (called by town_marks.canopies): a lattice signal bridge with semaphores, ladder and railed walkway; the salt conveyor's gallery from its transfer house on the goods shed
               to the drive house with a chute into the coal road's roof. Both on braced lattice legs. The layout's box stays what it was for men, hulls and the checks: C.solid and a player clip over all of it.
build(C)       last pass: the inside, ends, glass and floor of the night coaches.
Models: tools/make_rail.py. Doors, bogies and fittings of the wagons are stock parts and stand in town_cover.MODEL. Without --own the old plain canopies are drawn."""
import json, math, os
import shapes as S
OUT = os.environ.get('COLDFRONT_RAIL', 'F:/CS2Offload/coldfront_extras_20261229/rail'); REL = 'models/coldfront/rail/cf_rail_%s.vmdl'; STEEL = '98 112 100'; LADDER = 270.0
J = json.load(open(OUT + '/props.json')) if os.path.exists(OUT + '/props.json') else {}
FEET = {'D_signals': ((1394, -1479), (1394, -1561), (1730, -1566)), 'D_gantry': ((1404, -1634), (1404, -1728), (1810, -1746), (1810, -1790))}
BRACED = {'D_signals': ((0, 1, 0),), 'D_gantry': ((0, 1, 0), (2, 3, -8.5))}                             # pairs of feet, and how far the bars lie beside the legs' middle


def ready(C): return bool(C.own and J)


def put(C, key, name, at, yaw=0.0, scale=1.0, solid='6', paint=True): return C.prop(REL % name, at, yaw, scale, key=key, solid=solid, **(dict(rendercolor=STEEL) if paint else {}))


def leg(C, oid, k, x, y, z, g):
    """leg from the bridge's underside down into its concrete foot"""
    key = 'rail_extra/%s/leg%d' % (oid, k); put(C, key, 'leg', (x, y, z)); C.solid(S.rect((x, y), (17, 17)), g - 16, z, oid + ' post', 'detail')
    put(C, key + 'f', 'footing', (x, y, g), 0, 1.0, '6', False)


def canopy(C, o):
    oid = o['id']
    if oid not in FEET or not ready(C): return False
    p = S.ccw(C.core.poly_of(o)); z = C.ground(*C.core.centroid(C.core.np.array(p))) + o['clear']; t = float(o['t']); x0, y0, x1, y1 = o['box']; c = ((x0 + x1) / 2, (y0 + y1) / 2); sig = oid == 'D_signals'
    C.solid(p, z, z + t, oid); C.mesh(S.prism(p, z, z + t, 'clip'), 'clip', 'canopy/%s/0' % oid); put(C, 'rail_extra/%s/body' % oid, 'bridge' if sig else 'gantry', (*c, z)); F = FEET[oid]
    for k, (x, y) in enumerate(F): leg(C, oid, k, x, y, z, C.surf(x, y))
    for k, (a, b, d) in enumerate(BRACED[oid]):
        (x, ya), (_, yb) = F[a], F[b]; w = abs(ya - yb); put(C, 'rail_extra/%s/brace%d' % (oid, k), 'brace', (x + d, (ya + yb) / 2, z), 0, (1, (w - 14) / 68, 1), '0')
    lx, ly, top = (x0 - 3.0, c[1], z + 8) if sig else (x0 - 3.0, c[1] + 24.0, z + 8); g = C.surf(lx - 4, ly); put(C, 'rail_extra/%s/ladder' % oid, 'ladder', (lx, ly, top), 90, (1, 1, (top - g) / LADDER), '0')
    if not sig:                                                                      # the house where the band starts, on the roof of the goods shed; the pipes' feet
        put(C, 'rail_extra/D_gantry/house', 'house', (1375, -1752, z)); C.solid(S.rect((1375, -1752), (98, 94)), z - 58, z + 110, 'transfer house', 'detail'); C.solid(S.rect((x0 - 12, c[1] + 65.5), (18, 37)), -16, z + 9, 'gantry pipes', 'detail')
    return True


def build(C):
    if not ready(C): C.note('rail_extra: no models of our own, nothing done'); return
    import town_cover as O
    n0 = len(C.prop_keys)
    for o in C.d['railcars']:
        if 'coach' in o.get('note', ''): p, _, g = O.slot(C, o); C.prop(REL % 'coach', (*S.centre(p), g + O.MODEL['coach'][3]), o['yaw'], key='rail_extra/%s/inside' % o['id'], solid='0')      # exactly where town_cover.vehicle put the body
    C.note('rail_extra: %d props in the last pass, %d in all' % (len(C.prop_keys) - n0, sum(k.startswith('rail_extra/') for k in C.prop_keys)))

