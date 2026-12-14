"""Blend a map's water into its 3D skybox water (cs2kz mapping guide, "Infinite water"; skink52's mg_pirates, 29 Oct 2026).

  python3 waterblend.py <main.vmap> <skybox.vmap> <main out> <skybox out> <addon content root> <name> <cs2 pak01_dir.vpk> [fade]

The main map renders over the 3D skybox, so the main map's water has to fade out at its edges to show the skybox water behind it:
- The water material both maps use (a stock csgo_water_fancy one, decompiled from the VPK with vmatc.py, or the addon's own vmat) is
  copied to materials/<name>/<name>_water.vmat with g_vMapUVMin/Max = the main water's XY extent, g_flSkyBoxFadeRange = fade (default 0.1)
  and g_flSkyBoxScale = the sky_camera scale, and to <name>_water_skybox.vmat (same look, no fade) for the skybox map.
- Main-map meshes under the water (the sea bed) would show through the fading water and hide the skybox: they are cut back to the
  inner rectangle that doesn't fade (fade x the water's width / depth from each edge).
- The skybox sea bed is moved down so the water fog hides it, as it does in the deeper main map.
- Skybox light probe volumes whose edges cross the water are grown to cover the whole skybox water (probe edges on water show as seams).

  python3 waterblend.py --fade-only <main.vmap> <main out> <addon content root> <name> <cs2 pak01_dir.vpk> [--fade 0.1]

Fade only (no skybox water): the main water gets MapUV + fade and the sea bed is cut out of the fade band, so the water fades into the
sky. The cs2kz mapping guide ("Infinite water"): a map with a low perspective, where players can't look straight down onto the water,
"can get by with only water fade"; skybox water matters for tall maps. Make the water much larger than in CS:GO, keep it within
20 000 units of the origin (CS2 stops drawing water past that), one large light probe volume with no edge on the water, SSR reflections,
and CMAA2 or no anti-aliasing (MSAA draws a line at the horizon).

  python3 waterblend.py --horizon <main.vmap> <main out> <skybox out> <addon content root> <name> <cs2 pak01_dir.vpk>
                        [--scale 16] [--reach 130000] [--fade 0.1] [--sky <existing skybox.vmap>]

Water to the horizon for a map whose skybox has no water (method from the community "kz_infinite_water_template", Slime JB mapping
guide v1.4, Nov 2026): one flat water quad goes into the 3D skybox, `reach` world units from the map's water centre each way (130 000
at scale 16 is 8 125 skybox units), at the height of the main water, with a light probe volume over it. With no 3D skybox yet, a new
skybox map is written (sky_camera at the origin, scale 16 = CS2's default in core/base.fgd and what skysplit.py writes; the KZ template
used 100, our default is the standard 1:16; an existing skybox keeps its own sky_camera scale and --scale is ignored for it; copies of light_environment / env_sky / env_fog_controller, mapUsageType
skybox) and the main map gets a skybox_reference to it; a map that has one passes it with --sky. Then the blend above runs. The skybox
water reflects the cubemap only (F_REFLECTION_TYPE 1, as in the template; screen-space reflections belong to the main map's water).
The skybox only shows through the main map's sky faces (toolsskybox): a map closed in by other walls shows none of it.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dmx, vmapedit as V, vmatc, watervol as W


def is_water(mat): return 'water' in mat or mat.startswith('materials/liquids/')


def meshes(m):
    for n, _ in m.walk():
        if m.type(n) == b'CMapMesh':
            mats = [x.decode() for x in m.g(m.g(n, b'meshData'), b'materials') or []]
            yield n, mats


def positions(m, n):
    for st in m.g(m.g(m.g(n, b'meshData'), b'vertexData'), b'streams'):
        if m.E[st]['name'].startswith(b'position'): return dmx.geta(m.E[st], b'data')


def set_mat(m, n, old, new):
    md = m.E[m.g(n, b'meshData')]
    dmx.set_(md, b'materials', dmx.ARR + dmx.T_STR, [new.encode() if x.decode() == old else x for x in dmx.get(md, b'materials')])


def water_of(m):
    ws = [(n, [x for x in mats if is_water(x)][0]) for n, mats in meshes(m) if any(is_water(x) for x in mats)]
    if not ws: raise SystemExit('no water mesh')
    lo = [min(m.bounds(n)[0][k] for n, _ in ws) for k in range(3)]; hi = [max(m.bounds(n)[1][k] for n, _ in ws) for k in range(3)]
    return ws, lo, hi


RENDER_LIMIT = 20000.0     # cs2kz mapping guide: water stops rendering once it reaches 20 000 units from the origin on any side


def run(main_in, sky_in, main_out, sky_out, content, name, dir_vpk, fade=0.1):
    """sky_in None (--fade-only): only the main map's water and sea bed change; the water fades to the sky behind it"""
    main = V.Map(main_in); sky = V.Map(sky_in) if sky_in else None
    cams = sky.by_class('sky_camera') if sky else []
    scale = float(sky.P(cams[0], 'scale', '16') or 16) if cams else 16.0
    ws, lo, hi = water_of(main)
    src = ws[0][1]
    own = os.path.join(content, src)
    text = open(own, encoding='utf-8').read() if os.path.exists(own) else vmatc.to_vmat(vmatc.parse(vmatc.read_vpk_file(dir_vpk, src + '_c')), src + '_c')
    if 'csgo_water_fancy' not in text: raise SystemExit('%s is not a csgo_water_fancy material' % src)
    mv = vmatc.set_param(text, 'g_vMapUVMin', '"[%g %g 0.000000 0.000000]"' % (lo[0], lo[1]))
    mv = vmatc.set_param(mv, 'g_vMapUVMax', '"[%g %g 0.000000 0.000000]"' % (hi[0], hi[1]))
    mv = vmatc.set_param(mv, 'g_flSkyBoxFadeRange', '"%.6f"' % fade)
    if sky: mv = vmatc.set_param(mv, 'g_flSkyBoxScale', '"%.6f"' % scale)
    sv = vmatc.set_param(mv, 'g_flSkyBoxFadeRange', '"0.000000"')
    sv = vmatc.set_param(sv, 'g_vMapUVMin', '"[-100000 -100000 0.000000 0.000000]"')
    sv = vmatc.set_param(sv, 'g_vMapUVMax', '"[100000 100000 0.000000 0.000000]"')
    mm, sm = 'materials/%s/%s_water.vmat' % (name, name), 'materials/%s/%s_water_skybox.vmat' % (name, name)
    files = {mm: '// main-map water: fades out at its edges (g_vMapUVMin/Max, g_flSkyBoxFadeRange) into the %s\n'
                 % ('3D skybox water' if sky else 'sky (no skybox water)') + mv}
    if sky: files[sm] = '// 3D skybox water: same look as %s, no fade\n' % mm + sv
    log = []
    far = max(abs(x) for x in lo[:2] + hi[:2])
    if far > RENDER_LIMIT:
        log.append('WARNING: the water reaches %g units from the origin; CS2 stops drawing water past %g on any side (cs2kz mapping guide): '
                   'centre the map on the origin or make the water smaller' % (far, RENDER_LIMIT))
    for n, mats in ws: set_mat(main, n, src, mm)
    # main-map meshes under the water inside the fade band -> cut back to the inner rectangle
    top = hi[2]
    bx, by = fade * (hi[0] - lo[0]), fade * (hi[1] - lo[1])
    ilo, ihi = [lo[0] + bx, lo[1] + by], [hi[0] - bx, hi[1] - by]
    cut = 0
    for n, mats in meshes(main):
        if any(is_water(x) for x in mats) or all(x.startswith('materials/tools/') for x in mats): continue
        b = main.bounds(n)
        if not b or b[1][2] > top + 1 or list(main.g(n, b'angles', [0, 0, 0])) != [0, 0, 0]: continue
        if b[0][0] >= ilo[0] and b[1][0] <= ihi[0] and b[0][1] >= ilo[1] and b[1][1] <= ihi[1]: continue
        if b[1][0] < lo[0] or b[0][0] > hi[0] or b[1][1] < lo[1] or b[0][1] > hi[1]: continue
        o = main.origin(n); a = positions(main, n)
        a[2] = [[min(max(p[0] + o[0], ilo[0]), ihi[0]) - o[0], min(max(p[1] + o[1], ilo[1]), ihi[1]) - o[1], p[2]] for p in a[2]]
        cut += 1
    log.append('main map: water -> %s (fade %.2f of the width from each edge, MapUV %g %g .. %g %g); %d meshes under the water cut back to %g %g .. %g %g'
               % (mm, fade, lo[0], lo[1], hi[0], hi[1], cut, ilo[0], ilo[1], ihi[0], ihi[1]))
    if not sky:
        main.prune(); main.save(main_out)
        return files, log
    # skybox: water material, sea bed down, probe volumes over the whole water
    sws, slo, shi = water_of(sky)
    for n, mats in meshes(sky):                   # (water_of gives one material per mesh; a mesh can have several)
        for x in mats:
            if is_water(x): set_mat(sky, n, x, sm)
    sz = shi[2]; depth = 256.0 / scale * 4                     # sea bed at least 1024 world units down
    moved = 0
    for n, mats in meshes(sky):
        if any(is_water(x) for x in mats): continue
        b = sky.bounds(n)
        if not b or b[1][2] > sz + 0.5 or b[1][2] < sz - depth: continue
        if b[1][0] < slo[0] or b[0][0] > shi[0] or b[1][1] < slo[1] or b[0][1] > shi[1]: continue
        dz = (sz - depth) - b[1][2]
        a = positions(sky, n); a[2] = [[p[0], p[1], p[2] + dz] for p in a[2]]
        moved += 1
    grown = 0
    for e in sky.by_class('env_combined_light_probe_volume'):
        o = sky.origin(e)
        mn = [float(x) for x in (sky.P(e, 'box_mins', '-64 -64 -64') or '').split()]; mx = [float(x) for x in (sky.P(e, 'box_maxs', '64 64 64') or '').split()]
        wl = [o[k] + mn[k] for k in range(3)]; wh = [o[k] + mx[k] for k in range(3)]
        if not (wl[2] <= sz <= wh[2]): continue
        if wl[0] <= slo[0] - 8 and wh[0] >= shi[0] + 8 and wl[1] <= slo[1] - 8 and wh[1] >= shi[1] + 8: continue
        nl = [min(wl[0], slo[0] - 64), min(wl[1], slo[1] - 64), min(wl[2], sz - depth - 16)]
        nh = [max(wh[0], shi[0] + 64), max(wh[1], shi[1] + 64), wh[2]]
        sky.setp(e, 'box_mins', '%g %g %g' % tuple(nl[k] - o[k] for k in range(3)))
        sky.setp(e, 'box_maxs', '%g %g %g' % tuple(nh[k] - o[k] for k in range(3)))
        grown += 1
    log.append('skybox: water -> %s; %d sea-bed meshes moved to %g below the water (%g world units); %d light probe volumes grown over the water'
               % (sm, moved, depth, depth * scale, grown))
    main.prune(); sky.prune(); main.save(main_out); sky.save(sky_out)
    return files, log


KEEP_BOTH = ('light_environment', 'env_sky', 'env_fog_controller')
SKY_REFLECT = '1 // Environment Cube Map'


def _probe_covers(m, e, p):
    o = m.origin(e)
    mn = [float(x) for x in (m.P(e, 'box_mins', '-64 -64 -64') or '-64 -64 -64').split()]
    mx = [float(x) for x in (m.P(e, 'box_maxs', '64 64 64') or '64 64 64').split()]
    return all(o[k] + mn[k] <= p[k] <= o[k] + mx[k] for k in range(3))


def add_horizon(main_in, main_out, sky_out, sky_in=None, scale=16.0, reach=130000.0):
    """put one water quad into the 3D skybox (a new skybox map unless sky_in is given); returns log lines.
    Skybox coordinates: world = skybox_reference origin + (skybox point - sky_camera origin) x scale."""
    main = V.Map(main_in)
    ws, lo, hi = water_of(main)
    src, top = ws[0][1], hi[2]
    refs = main.by_class('skybox_reference')
    log = []
    if sky_in:
        sky = V.Map(sky_in)
        cams = sky.by_class('sky_camera')
        if not cams: raise SystemExit('no sky_camera in %s' % sky_in)
        cam = sky.origin(cams[0]); scale = float(sky.P(cams[0], 'scale', '16') or 16)
        ref = main.origin(refs[0]) if refs else [0.0, 0.0, 0.0]
        if not refs: log.append('warning: %s has no skybox_reference; assumed one at the origin' % main_in)
    else:
        if refs:
            raise SystemExit('%s already has a 3D skybox (%s): pass it with --sky' % (main_in, main.P(refs[0], 'targetMapName', '?')))
        sky = V.Map(main_in)
        for n in list(sky.children(sky.world)):
            if not (sky.type(n) == b'CMapEntity' and sky.cls(n) in KEEP_BOTH): sky.remove_node(n)
        c = sky.new_entity('sky_camera', (0, 0, 0), {'scale': '%g' % scale})
        dmx.set_(sky.E[c], b'editorOnly', dmx.T_BOOL, False)
        w = sky.E[sky.world]
        if dmx.get(w, b'mapUsageType') is not None: dmx.set_(w, b'mapUsageType', dmx.T_STR, b'skybox')
        else: w['attrs'].append([b'mapUsageType', dmx.T_STR, b'skybox'])
        main.new_entity('skybox_reference', (0, 0, 0), {'targetname': 'skybox', 'fixupNames': '1', 'worldGroupID': 'skyboxWorldGroup0',
                                                       'targetMapName': 'maps/%s' % os.path.basename(sky_out)})
        cam = ref = [0.0, 0.0, 0.0]
        log.append('new skybox map %s: sky_camera scale %g, %d light / sky / fog entities copied; skybox_reference added to the main map'
                   % (os.path.basename(sky_out), scale, len(sky.entities()) - 1))
    try:
        water_of(sky)
        raise SystemExit('the skybox already has water: run the blend without --horizon')
    except SystemExit as e:
        if str(e) != 'no water mesh': raise
    cx, cy = (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2
    sx, sy = cam[0] + (cx - ref[0]) / scale, cam[1] + (cy - ref[1]) / scale
    sz = cam[2] + (top - ref[2]) / scale
    h = reach / scale
    if max(abs(sx), abs(sy)) + h > RENDER_LIMIT:
        h = RENDER_LIMIT - max(abs(sx), abs(sy)); log.append('skybox water cut to %g skybox units each way: CS2 stops drawing water %g units from the origin' % (h, RENDER_LIMIT))
    tm = V.Map(W.TEMPLATE); tnode = tm.children(tm.world)[0]
    j = W.box(sky, tm, tnode, [sx - h, sy - h, sz - 1.0], [sx + h, sy + h, sz], src.encode())
    dmx.geta(sky.E[sky.world], b'children')[2].append(j)
    log.append('skybox water: %s, %g x %g skybox units at z %g (%g world units from the water centre each way, surface at world z %g)'
               % (src, 2 * h, 2 * h, sz, reach, top))
    if not any(_probe_covers(sky, e, (sx, sy, sz)) for e in sky.by_class('env_combined_light_probe_volume')):
        vox = max(48, -(-(2 * h + 128) // 128))
        sky.new_entity('env_combined_light_probe_volume', (sx, sy, sz),
                       {'box_mins': '%g %g -64' % (-h - 64, -h - 64), 'box_maxs': '%g %g 256' % (h + 64, h + 64),
                        'voxel_size': '%g' % vox, 'flood_fill': '1', 'voxelize': '1', 'edge_fade_dists': '32 32 32',
                        'bakefarz': '16384', 'clientSideEntity': '1'})
        log.append('skybox: light probe volume added over the water (voxel %g)' % vox)
    if not any('materials/tools/toolsskybox' in x for _, mats in meshes(main) for x in mats):
        log.append('warning: the main map has no toolsskybox faces, so nothing of the 3D skybox (or its water) will show')
    main.prune(); sky.prune(); main.save(main_out); sky.save(sky_out)
    return log


def horizon(main_in, main_out, sky_out, content, name, dir_vpk, sky_in=None, scale=16.0, reach=130000.0, fade=0.1):
    log = add_horizon(main_in, main_out, sky_out, sky_in, scale, reach)
    files, more = run(main_out, sky_out, main_out, sky_out, content, name, dir_vpk, fade)
    sm = [k for k in files if k.endswith('_water_skybox.vmat')][0]
    files[sm] = vmatc.set_param(files[sm], 'F_REFLECTION_TYPE', SKY_REFLECT)
    return files, log + more


if __name__ == '__main__':
    a = sys.argv[1:]
    if a and a[0] == '--horizon':
        import argparse
        ap = argparse.ArgumentParser(prog='waterblend.py --horizon')
        for k in ('main', 'main_out', 'sky_out', 'content', 'name', 'dir_vpk'): ap.add_argument(k)
        ap.add_argument('--sky'); ap.add_argument('--scale', type=float, default=16.0, help='sky_camera scale of a NEW skybox map (1:16, the CS2 default)')
        ap.add_argument('--reach', type=float, default=130000.0); ap.add_argument('--fade', type=float, default=0.1)
        o = ap.parse_args(a[1:])
        files, log = horizon(o.main, o.main_out, o.sky_out, o.content, o.name, o.dir_vpk, o.sky, o.scale, o.reach, o.fade)
        a = [o.main, o.sky_out, o.main_out]
    elif a and a[0] == '--fade-only':
        import argparse
        ap = argparse.ArgumentParser(prog='waterblend.py --fade-only')
        for k in ('main', 'main_out', 'content', 'name', 'dir_vpk'): ap.add_argument(k)
        ap.add_argument('--fade', type=float, default=0.1)
        o = ap.parse_args(a[1:])
        files, log = run(o.main, None, o.main_out, None, o.content, o.name, o.dir_vpk, o.fade)
        a = [o.main, None, o.main_out]
    else:
        files, log = run(a[0], a[1], a[2], a[3], a[4], a[5], a[6], float(a[7]) if len(a) > 7 else 0.1)
    for rel, t in files.items():
        p = os.path.join(os.path.dirname(os.path.abspath(a[2])), '..', rel)
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w', encoding='utf-8').write(t); print('wrote', os.path.normpath(p))
    print('\n'.join(log))
