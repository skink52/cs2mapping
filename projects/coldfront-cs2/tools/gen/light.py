"""light.py: sky shell, sun, sky, fog, exposure, light probes, lightmap space, vis hints and the 3D sky map of mg_coldfront.

  plan(C)       nothing yet
  build(C)      everything in the main map
  build_sky(C)  the second file mg_coldfront_3dskybox.vmap; runs after C.finish because the writer holds one map at a time. Its shapes are in play_sky.py
Numbers come from `light` in the layout file; key forms from monsoon make_map.py. AI-generated (Claude) for skink52."""
import math, os
import numpy as np
import ctx as X
import play_sky
import shapes as S

# The layout says "pitch -38, yaw 205". Read as the direction TO the sun (up 38, in the south-west): then the side of the white mountain that the town sees is lit, as
# light.heap.lit asks. light_environment wants the way the light travels, so its angles are (38, 25, 0). To turn it round set SUN_TO_SOURCE to False.
SUN_TO_SOURCE = True
SKY_K = 16.0                                                                    # 3D sky: world size / 16 (sky_camera scale 16)
FAR_VOX, PLAY_VOX, ROOM_VOX = 108, 48, 24


def plan(C): pass


def rgb(h): h = h.lstrip('#'); return '%d %d %d' % tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def sun_angles(C): s = C.d['light']['sun']; return (abs(s['pitch']), (s['yaw'] + (180 if SUN_TO_SOURCE else 0)) % 360, 0)


def sky_name(C):
    """stock overcast sky; with --look full our own panorama, which has the dark bank of cloud behind the mountain (written to <out>/content, not yet seen in CS2: which way
    round the picture sits must be checked on the first compile)"""
    return play_sky.own_sky(C) if C.look == 'full' else X.SKYNAME


def winter_light(C, L):
    """a snow sky: weak, cool, soft sun; more and bluer light from the sky; paler haze (its distances stay: play_checks.py holds them to the plan). The layout's numbers stay as they are for ground_look.SNOW = 0. Assumed until seen"""
    import ground_look
    if not ground_look.SNOW or C.look != 'full': return L
    return dict(L, sun=dict(L['sun'], colour='#f1f1ee', lux_like=.85, soft=24), sky=dict(L['sky'], colour='#aebccc', strength=1.2), fog_colour='#b4bec7')


def sun_and_sky(C):
    L = winter_light(C, C.d['light']); z = 3900
    # directlight 1 = baked only
    C.ent('light_environment', (0, 0, z), sun_angles(C), 'cf_sun', copy=True, color=rgb(L['sun']['colour']), brightness=L['sun']['lux_like'], castshadows='1', directlight='1',
        skycolor=rgb(L['sky']['colour']), skyintensity=L['sky']['strength'], fog='1', fogstrength='0.6', angulardiameter=L['sun']['soft'])
    C.ent('env_sky', (64, 0, z), name='sky', copy=True, skyname=sky_name(C), tint_color='255 255 255', brightnessscale='1.0')
    f = L['cubemap_fog']
    C.ent('env_cubemap_fog', (128, 0, z), name='cf_fog_sky', copy=True, cubemapfogstartdistance=f['start'], cubemapfogenddistance=f['end'], cubemapfogfalloffexponent=f['exp'],
        cubemapfogmaxopacity=f['max'], cubemapheightfog='0', cubemapfogskyentity='sky')
    f = L['gradient_fog']
    C.ent('env_gradient_fog', (192, 0, z), name='cf_haze', fogcolor=rgb(L['fog_colour']), fogstrength='1.0', fogmaxopacity=f['max'], fogstart=f['start'], fogend=f['end'],
        fogfalloffexponent=f['exp'], heightfog='0', fogstartheight='-100', fogendheight='1600', fogverticalexponent='1.0', fadetime='1.0', farz='-1', StartDisabled='0')
    b = X.P.box((192, -64, z - 64), (320, 64, z + 64))                          # without a mesh the compiler drops the volume (monsoon overhaul 5)
    C.brush('post_processing_volume', b, 'nodraw', name='cf_post', copy=True, postprocessing=X.VPOST, master='1', minexposure=L['exposure']['min'],
        maxexposure=L['exposure']['max'], enableexposure='1', fadetime='0.4', exposurespeedup='3.0', exposurespeeddown='2.0', spawnflags='4097', StartDisabled='0')


def probe(C, key, box, voxel, level, yaw=0.0, at=None):
    """one volume. box = world box, or the box in its own turned frame round (0, 0) when yaw and at = (x, y) are given. The origin is where its cubemap is taken: free air, 64 u over
    the floor (mapsanity probe_origin_solid). bakefarz 12000 outdoors, so that a cubemap sees the edge of the map (lab/map/make_map.py; the default is 4096)"""
    size = [box[k + 3] - box[k] for k in range(3)]; n = [q / voxel for q in size]; assert max(n) <= 120, '%s: %d voxels on one axis, 120 at most' % (key, max(n))
    c0 = [(box[0] + box[3]) / 2, (box[1] + box[4]) / 2, box[2] + 64 if level >= 1 else (box[2] + box[5]) / 2]; ca, sa = math.cos(math.radians(yaw)), math.sin(math.radians(yaw)); best = None
    w = lambda q: (at[0] + q[0] * ca - q[1] * sa, at[1] + q[0] * sa + q[1] * ca, q[2]) if at else tuple(q)
    # over the bridge, not under it
    if level == 0: x, y = w(c0)[:2]; j, i = int((y - C.R.y0) / 8), int((x - C.R.x0) / 8); c0[2] = float(np.nanmax([C.surf(x, y), C.R.water[j, i], C.R.deck[j, i]])) + 100
    fl = [f['at'] for f in C.d['flags']]                                           # not in a flag's pole and base either: those are props and trim, C.hit does not know them
    for d in (0, .06, .12, .24, .36):                                                    # free air, as near to the middle as there is
        for k in range(8 if d else 1):
            q = (c0[0] + d * size[0] * math.cos(k * math.pi / 4), c0[1] + d * size[1] * math.sin(k * math.pi / 4), c0[2]); e = w(q)
            if best is None and all(math.dist(e[:2], v) > 72 for v in fl) and not C.hit(*e[:2], e[2] - 12, e[2] + 12, 14, ('world', 'detail')): best = q
    if best is None: C.note('RED no free air for the origin of light probe volume ' + key); best = c0
    C.ent('env_combined_light_probe_volume', w(best), (0, yaw, 0), key='probe/' + key, copy=True, box_mins='%g %g %g' % tuple(round(box[k] - best[k], 2) for k in range(3)),
        box_maxs='%g %g %g' % tuple(round(box[k + 3] - best[k], 2) for k in range(3)), voxel_size='%.1f' % voxel, indoor_outdoor_level=str(level), flood_fill='1',
        bakefarz='12000' if level <= 0 else '4096', edge_fade_dists='32 32 32' if level <= 0 else '0 32 0')
    p = [w((box[i], box[j], 0))[:2] for i, j in ((0, 1), (3, 1), (3, 4), (0, 4))]; C.probes.append((key, (*S.bounds(p)[:2], box[2], *S.bounds(p)[2:], box[5]), voxel, level, p, w(best)))


def clash(C, p, z0, z1, level):
    """name of a volume of the same level that this footprint runs into"""
    return next((q[0] for q in C.probes if q[3] == level and q[1][2] < z1 and q[1][5] > z0 and S.touch(p, q[4])), None)


def probes(C):
    """level -2: the whole box, coarse; -1: tiles over the play area; 0: flags, bases, bridge and the street round the town, each with a cubemap of its own over the ground;
    1: every open house in its own turned box, gate rooms, cellar; 2: lobbies. The higher level wins; equal ones never overlap"""
    C.probes = []; x0, y0, _, x1, y1, z1 = C.shell; b = S.bounds(C.d['boundary']); probe(C, 'far', (x0 + 16, y0 + 16, -140, x1 - 16, y1 - 16, z1 - 16), FAR_VOX, -2)
    for i, (a, c) in enumerate(((b[0], 0), (0, b[2]))):
        for j, (d, e) in enumerate(((b[1], 0), (0, b[3]))): probe(C, 'play%d%d' % (i, j), (a, d, -130, c, e, 640), PLAY_VOX, -1)
    b0 = next(q for q in C.d['bridges'] if q['id'] == 'salt_bridge'); sites = [('bridge', b0.get('at') or S.centre([q[:2] for q in b0['line']]), 220)]
    sites += [('flag_' + f['id'], f['at'], 480) for f in C.d['flags']] + [('base_' + k, q['at'], 620) for k, q in C.d['bases'].items()]
    sites += [('ring_w', (-1330, -560), 420), ('ring_e', (1330, 560), 420), ('chapel_lane', (560, 1750), 480), ('mill_lane', (-560, -1750), 480)]
    for k, (x, y), h in sites:
        while clash(C, S.rect((x, y), (2 * h, 2 * h)), -130, 420, 0) and h > 200: h -= 20
        z = C.surf(x, y); probe(C, 'site_' + k, (x - h, y - h, z - 90, x + h, y + h, z + 420), PLAY_VOX, 0)
    for i, h in enumerate(C.d['buildings']):
        if h.get('enter'): z = C.R.bz[i]; room(C, h['id'], C.core.poly_of(h), z - 4, z + h['h'])
    for r in C.d['rooms']: room(C, r['id'], C.core.poly_of(r), r['floor'], r['ceil'])
    q = [S.bounds(p) for p in C.cellar['rooms'] + [w['poly'] for w in C.cellar['wells']]]
    probe(C, 'cellar', (min(v[0] for v in q) - 16, min(v[1] for v in q) - 16, -208, max(v[2] for v in q) + 16, max(v[3] for v in q) + 16, -72), PLAY_VOX, 1)
    for s, box in C.lobbies: probe(C, 'lobby_' + s, box, PLAY_VOX, 2)


def room(C, key, poly, z0, z1):
    """a house volume, turned with the house; made smaller where it would run into the next one"""
    c, hl, hw, ax = C.core.obb(np.array(poly, float)); yaw = math.degrees(math.atan2(ax[1], ax[0]))
    for cut in range(0, 72, 8):
        l, w = hl - cut, hw - cut
        if min(l, w) > 40 and not clash(C, S.rect(c, (2 * l, 2 * w), yaw), z0, z1, 1): return probe(C, key, (-l, -w, z0, l, w, z1), ROOM_VOX, 1, yaw, (float(c[0]), float(c[1])))
    C.note('RED no light probe volume for ' + key)


def lightmap_space(C, cell=256.0):
    """toolslightmapres: one shell over the walkable ground (large cells: a shell of 8,000 faces and more hangs the compile) and one box for each room"""
    b = np.array(C.d['boundary'], float); x0, y0 = np.floor(b.min(0) / cell) * cell; nx, ny = np.ceil((b.max(0) - (x0, y0)) / cell).astype(int)
    GX, GY = np.meshgrid(x0 + (np.arange(nx) + 0.5) * cell, y0 + (np.arange(ny) + 0.5) * cell, indexing='ij'); occ = C.core.inside(GX, GY, b); n = [0]
    def keyed(node, key): X.vmaplib.set_key(node, key, X.GROUP); n[0] += 1
    keyed(X.G.lmres_terrain(occ, x0, y0, cell, C.ground, below=8, above=160, samples=8, group=X.GROUP), 'lmres/ground')
    for i, h in enumerate(C.d['buildings']):
        if h.get('enter'):
            q = S.grow(S.ccw(C.core.poly_of(h)), -14); z = C.R.bz[i]; C.mesh(S.prisms(S.convex_parts(q), z - 6, z + h['h'] - 14, 'lmres'), 'unlit', 'lmres/' + h['id'])
    for k, p in enumerate(C.cellar['rooms']): C.mesh(S.prism(S.grow(p, -2), -206, -72, 'lmres'), 'unlit', 'lmres/cellar%d' % k)
    for s, box in C.lobbies: keyed(X.G.lmres_box(box, X.GROUP), 'lmres/lobby_' + s)


HCELL, ABOVE, UNDER = 512.0, 300.0, 40.0                                           # hint cells; how far a fine box goes over the ground; under it
VISB = 'materials/tools/visblocker.vmat'                                        # Valve's own: hides what lies behind it from vis; not drawn, not solid


def town_cell(C, q):
    """fine cells: a house, a gate room or a flag place touches the cell"""
    m = S.rect(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), (q[2] - q[0], q[3] - q[1]))
    return any(q[0] < b[2] + 64 and q[2] > b[0] - 64 and q[1] < b[3] + 64 and q[3] > b[1] - 64 for b in C._hb) or any(S.touch(m, S.ngon(f['at'], f['r'], 16)) for f in C.d['flags'])


def merge(cells):
    """{(i, j): (kind, z0, z1)} -> [(i0, j0, i1, j1, kind, z0, z1)]: rectangles of one kind whose ground differs little, so that no box hangs in the air"""
    left, out = dict(cells), []
    while left:
        i0, j0 = min(left, key=lambda c: (c[1], c[0])); k, a, b = left[(i0, j0)]; i1, j1 = i0 + 1, j0 + 1
        def fits(I, J):
            nonlocal a, b
            q = [left.get((i, j)) for i in I for j in J]
            if any(v is None or v[0] != k for v in q): return False
            u, v = min([a] + [w[1] for w in q]), max([b] + [w[2] for w in q])
            if any(w[1] - u > 96 or v - w[2] > 96 for w in q + [(k, a, b)]): return False
            a, b = u, v; return True
        while i1 - i0 < 4 and fits((i1,), range(j0, j1)): i1 += 1
        while j1 - j0 < 4 and fits(range(i0, i1), (j1,)): j1 += 1
        for i in range(i0, i1):
            for j in range(j0, j1): del left[(i, j)]
        out.append((i0, j0, i1, j1, k, a, b))
    return out


def hints(C):
    """vis (DESIGN 13): Low = 64 u in the town and at the flags from the ground to 300 over it, and in every room under the ground; Lower = 64 u with fewer cells to start from
    on the open land; Lowest = 256 u over all, which leaves the air over the roofs and everything beyond the play line coarse. Low and Lower never overlap (gotchas, vis)"""
    x0, y0, z0, x1, y1, z1 = C.shell; X.G.hint((x0, y0, z0, x1, y1, z1), 'Lowest', X.GROUP, key='hint/all'); b = S.bounds(C.d['boundary']); C._hb = [S.bounds(C.core.poly_of(h)) for h in C.d['buildings']]
    lo = [HCELL * math.floor(b[k] / HCELL) for k in (0, 1)]; nx, ny = [math.ceil((b[k + 2] - lo[k]) / HCELL) for k in (0, 1)]; cells = {}
    for i in range(nx):
        for j in range(ny):
            q = (lo[0] + i * HCELL, lo[1] + j * HCELL, lo[0] + (i + 1) * HCELL, lo[1] + (j + 1) * HCELL)
            if not S.touch(S.rect(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), (HCELL, HCELL)), C.d['boundary']): continue
            u, v = np.meshgrid(np.linspace(q[0], q[2], 17), np.linspace(q[1], q[3], 17)); z = C.ground(u, v); fine = town_cell(C, q)
            cells[(i, j)] = ('Low' if fine else 'Lower', 32 * math.floor((float(z.min()) - UNDER) / 32), 32 * math.ceil((float(z.max()) + (ABOVE if fine else 192)) / 32))
    n = {}; C.hint_boxes = []
    def put(box, kind, key): X.G.hint(box, kind, X.GROUP, key=key); C.hint_boxes.append((kind, tuple(box))); n[kind] = n.get(kind, 0) + 1
    for i0, j0, i1, j1, k, a, c in merge(cells): put((lo[0] + i0 * HCELL, lo[1] + j0 * HCELL, a, lo[0] + i1 * HCELL, lo[1] + j1 * HCELL, c), k, 'hint/%d,%d' % (i0, j0))
    top = {(i, j): v[1] for (i, j), v in cells.items()}
    for p in C.d['passages']:                                                                        # drains and the salt cellar: a box round each stretch, up to the boxes above
        for k, (u, v) in enumerate(zip(p['line'], p['line'][1:])):
            w = p['w'] / 2 + 40; q = (min(u[0], v[0]) - w, min(u[1], v[1]) - w, max(u[0], v[0]) + w, max(u[1], v[1]) + w); z = p['z'] if isinstance(p['z'], list) else [p['z']] * len(p['line'])
            c = min(top.get((i, j), 0) for i in range(int((q[0] - lo[0]) // HCELL), int((q[2] - lo[0]) // HCELL) + 1) for j in range(int((q[1] - lo[1]) // HCELL), int((q[3] - lo[1]) // HCELL) + 1))
            put((q[0], q[1], min(z) - 40, q[2], q[3], c), 'Low', 'hint/under_%s_%d' % (p['id'], k))
    for s, box in C.lobbies: put([box[k] - 32 for k in range(3)] + [box[k] + 32 for k in range(3, 6)], 'Low', 'hint/lobby_' + s)
    C.note('vis hints: ' + ', '.join('%s %d' % q for q in sorted(n.items())) + ', Lowest over all')


def blockers(C):
    """DESIGN 13, point 5: hidden bodies for vis alone, each well inside something closed: the attic of a sound house (with the house kit its dormer roof is detail and hides nothing)
    and the goods wagons (props hide nothing). COLDFRONT_NO_BLOCKERS=1 leaves them out, to compare on the test map"""
    C.visblock = []
    if os.environ.get('COLDFRONT_NO_BLOCKERS'): return
    assert VISB in C.pak, VISB; X.TOOL['visblock'] = VISB; X.LAYERS['vis'] = dict(bake=False, shadows=False, visexclude=False, physics='none')
    def body(key, p, z0, z1): C.mesh(S.prism(p, z0, z1, 'visblock'), 'vis', 'visblock/' + key); C.visblock.append((key, p, z0, z1))
    for i, b in enumerate(C.d['buildings']):
        p = S.ccw(C.core.poly_of(b)); rg = float(b.get('ridge') or 0)
        if b.get('state', 'whole') != 'whole' or b.get('roof') in ('flat', 'none') or rg < 64 or len(p) != 4: continue
        e = [math.dist(p[k], p[(k + 1) % 4]) for k in range(4)]; a = 0 if e[0] >= e[1] else 1; u = [(p[(a + 1) % 4][k] - p[a][k]) / e[a] for k in (0, 1)]; L, W = max(e[:2]), min(e[:2])
        h = min(rg * .5, 72.0); half = W / 2 * (1 - h / rg) - 14; long = L / 2 - max(16, W / 2 * h / rg + 14)                      # under the slopes, whichever way the ridge runs and whether it is hipped or not
        half = min(half, W / 2 - 16)
        if W > L * .8: long = min(long, half)                                                                                        # nearly square: the ridge may run the other way
        if half < 24 or long < 24: continue
        c = S.centre(p); z = float(C.R.bz[i]) + b['h']; body('attic_' + b['id'], S.rect(c, (2 * long, 2 * half), math.degrees(math.atan2(u[1], u[0]))), z + 6, z + h - 6)
    for o in C.d['railcars']:
        if 'freight' in o.get('note', ''): q = o['at']; z = C.surf(*q); body('wagon_' + o['id'], S.rect(tuple(q), (o['size'][0] - 60, o['size'][1] - 44), o['yaw']), z + 60, z + o['h'] - 30)
    C.note('vis blockers: %d' % len(C.visblock))


def build(C):
    X.G.shell(C.shell, X.TOOL['sky'], group=X.GROUP, key='sky/shell'); X.G.skybox_reference(X.NAME, X.GROUP, key='sky/3d'); sun_and_sky(C); probes(C); lightmap_space(C); hints(C); blockers(C)
    C.main_ents = [n for n in X.vmaplib.new_children if n.type == 'CMapEntity']                             # for the checks: the sky file empties the writer's list


# ---------------------------------------------------------------- the 3D sky
def build_sky(C):
    """mg_coldfront_3dskybox.vmap: the far ground, woods, the white mountain. Sizes are world / 16 round the sky camera at the origin"""
    import make_skybox as MS
    L = winter_light(C, C.d['light']); k = 1 / SKY_K; D = X.G.open_map(X.TEMPLATE, C.out + '/content'); X.vmaplib.rng.seed(1337)
    C._old = {id(e) for e in X.vmaplib.walk(D.root, set())}; X.vmaplib.keys_used.clear(); C.map = D; X.vmaplib.new_children[:] = []; MS.ensure_skybox_map(D, X.GROUP)
    play_sky.build(C, k)
    C.ent('light_environment', (0, 0, 280), sun_angles(C), 'cf_sky_sun', copy=True, color=rgb(L['sun']['colour']), brightness=L['sun']['lux_like'], directlight='1',
        skycolor=rgb(L['sky']['colour']), skyintensity=L['sky']['strength'], angulardiameter=L['sun']['soft'])
    C.ent('env_sky', (0, 32, 280), name='cf_sky_sky', copy=True, skyname=sky_name(C), tint_color='255 255 255', brightnessscale='1.0'); f = L['sky3d_fog']['max']
    C.ent('env_gradient_fog', (0, 64, 280), name='cf_sky_haze', fogcolor=rgb(L['fog_colour']), fogstrength='1.0', fogmaxopacity=f, fogstart=4000 * k, fogend=26000 * k,
        fogfalloffexponent='1.2', heightfog='0', fadetime='1.0', farz='-1', StartDisabled='0')
    return C.finish('%s/%s_3dskybox.vmap' % (C.out, X.NAME))
