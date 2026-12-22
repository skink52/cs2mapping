"""light.py: sky shell, sun, sky, fog, exposure, light probes, lightmap space, vis hints and the 3D sky map of mg_coldfront.

  plan(C)       nothing yet
  build(C)      everything in the main map
  build_sky(C)  the second file mg_coldfront_3dskybox.vmap; runs after C.finish because the writer holds one map at a time. Its shapes are in play_sky.py
Numbers come from `light` in the layout file; key forms from monsoon make_map.py. AI-generated (Claude) for skink52."""
import math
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


def sun_and_sky(C):
    L = C.d['light']; z = 3900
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


def hints(C, step=1600.0):
    """vis: Lowest over the whole box, Lower over the walkable band, Low only in the closed rooms. Low and Lower must not overlap"""
    x0, y0, z0, x1, y1, z1 = C.shell; X.G.hint((x0, y0, z0, x1, y1, z1), 'Lowest', X.GROUP, key='hint/all'); b = S.bounds(C.d['boundary'])
    nx, ny = [math.ceil((b[k + 2] - b[k]) / step) for k in (0, 1)]
    for i in range(nx):
        for j in range(ny):
            q = (b[0] + i * step, b[1] + j * step, min(b[2], b[0] + (i + 1) * step), min(b[3], b[1] + (j + 1) * step))
            m = S.rect(((q[0] + q[2]) / 2, (q[1] + q[3]) / 2), (q[2] - q[0], q[3] - q[1]))
            if not S.touch(m, C.d['boundary']): continue
            u, v = np.meshgrid(np.linspace(q[0], q[2], 33), np.linspace(q[1], q[3], 33)); z = C.ground(u, v)
            X.G.hint((q[0], q[1], float(z.min()) - 16, q[2], q[3], float(z.max()) + 320), 'Lower', X.GROUP, key='hint/%d,%d' % (i, j))
    for s, box in C.lobbies: X.G.hint([box[k] - 32 for k in range(3)] + [box[k] + 32 for k in range(3, 6)], 'Low', X.GROUP, key='hint/lobby_' + s)


def build(C):
    X.G.shell(C.shell, X.TOOL['sky'], group=X.GROUP, key='sky/shell'); X.G.skybox_reference(X.NAME, X.GROUP, key='sky/3d'); sun_and_sky(C); probes(C); lightmap_space(C); hints(C)
    C.main_ents = [n for n in X.vmaplib.new_children if n.type == 'CMapEntity']                             # for the checks: the sky file empties the writer's list


# ---------------------------------------------------------------- the 3D sky
def build_sky(C):
    """mg_coldfront_3dskybox.vmap: the far ground, woods, the white mountain. Sizes are world / 16 round the sky camera at the origin"""
    import make_skybox as MS
    L = C.d['light']; k = 1 / SKY_K; D = X.G.open_map(X.TEMPLATE, C.out + '/content'); X.vmaplib.rng.seed(1337)
    C._old = {id(e) for e in X.vmaplib.walk(D.root, set())}; X.vmaplib.keys_used.clear(); C.map = D; X.vmaplib.new_children[:] = []; MS.ensure_skybox_map(D, X.GROUP)
    play_sky.build(C, k)
    C.ent('light_environment', (0, 0, 280), sun_angles(C), 'cf_sky_sun', copy=True, color=rgb(L['sun']['colour']), brightness=L['sun']['lux_like'], directlight='1',
        skycolor=rgb(L['sky']['colour']), skyintensity=L['sky']['strength'], angulardiameter=L['sun']['soft'])
    C.ent('env_sky', (0, 32, 280), name='cf_sky_sky', copy=True, skyname=sky_name(C), tint_color='255 255 255', brightnessscale='1.0'); f = L['sky3d_fog']['max']
    C.ent('env_gradient_fog', (0, 64, 280), name='cf_sky_haze', fogcolor=rgb(L['fog_colour']), fogstrength='1.0', fogmaxopacity=f, fogstart=4000 * k, fogend=26000 * k,
        fogfalloffexponent='1.2', heightfog='0', fadetime='1.0', farz='-1', StartDisabled='0')
    return C.finish('%s/%s_3dskybox.vmap' % (C.out, X.NAME))
