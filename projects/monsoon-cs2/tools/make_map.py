"""mg_monsoon map generator.

usage: make_map.py <template or the user's latest .vmap> <out .vmap> <addon content out> [<previous generated .vmap>]

Everything generated goes into vis group mv_gen (replaced on every run); the user's Hammer edits to generated objects are kept as
mv_user (vmapgen.EditKeeper, pass the previous generated output as argv[4]). Each section has its own seeded rng so an added
obstacle never reshuffles another section. Stages:
  1 world: terrain tiles, karst towers, water, sky shell, edge clips, lightmap shells
  2 environment: sun, sky, fog, post, probes, soundscape, 3D skybox reference, vis hints
  3 lobby: two sealed briefing rooms (one per side, tools/mv_lobby.py), banners, 32+32 spawns, dressing, intro entities, script / HUD / params
  4 places: firebase, camp, flags, village, temple, crash site, bridge, paddies dressing, jungle   (mv_places.py)
  5 entities for the script: helicopters, guns, stations, mounts, flags, spawns, caches             (mv_entities.py)
"""
import os, sys, json, math, time
import numpy as np
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vmaplib, vmesh, vmapgen as G
from vmaplib import ent
import layout as L
import mv_terrain as TER
from noise import fbm

GROUP = 'mv_gen'
USER_GROUP = 'mv_user'
NAME = 'mg_monsoon'
T0 = time.time()


def stamp(msg):
    print('[%5.1fs] %s' % (time.time() - T0, msg)); sys.stdout.flush()


def main(src, out_vmap, out_addon, prev=None):
    global OUT
    OUT = out_addon
    os.makedirs(os.path.join(OUT, 'maps'), exist_ok=True)
    d = G.open_map(src, OUT)
    keeper = G.EditKeeper(d, prev, GROUP, user_group=USER_GROUP, edits_json=os.path.join(os.path.dirname(os.path.abspath(out_vmap)), '..', 'user_edits.json')) if prev else None
    clone = lambda cls, origin, angles=(0, 0, 0), **k: G.clone(d, cls, origin, angles, GROUP, **k)

    # ---------------------------------------------------------------- 1 world
    stamp('terrain')
    import mv_places as PL
    holes = PL.terrain_holes if hasattr(PL, 'terrain_holes') else None
    T = TER.build_terrain(GROUP, holes_extra=holes)
    stamp('karst'); karst = TER.build_karst(GROUP)
    stamp('water'); TER.build_water(GROUP)
    # the underwater post-processing the river's volumes name (tools/postprocess_filmic_underwater.vpost, from ba_jail_seaside)
    import shutil
    vp = os.path.join(OUT, TER.UNDERWATER_VPOST.replace('/', os.sep)); os.makedirs(os.path.dirname(vp), exist_ok=True)
    shutil.copyfile(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'postprocess_filmic_underwater.vpost')), vp)
    TER.build_sky_shell(GROUP); TER.build_edge_clips(GROUP)
    stamp('lightmap shells'); TER.build_lmres(GROUP)

    # ---------------------------------------------------------------- 2 environment
    stamp('environment')
    # low, warm sun from the west-south-west through haze; skylight blue-grey
    clone('light_environment', (0, 0, 3000), (28, 205, 0), targetname='mv_sun', color='255 232 196', brightness='1.9', castshadows='1', directlight='3',
          skycolor='170 186 205', skyintensity='1.5', fog='1', fogstrength='0.6', angulardiameter='1.2')
    clone('env_sky', (64, 0, 3000), targetname='sky', skyname='materials/skybox/sky_overcast_01.vmat', tint_color='226 206 180', brightnessscale='1.05')
    clone('env_cubemap_fog', (128, 0, 3000), cubemapfogstartdistance='300', cubemapfogenddistance='9000', cubemapfogfalloffexponent='1.3',
          cubemapheightfog='1', cubemapfogheightstart='-40.0', cubemapfogheightend='1900.0', cubemapfogheightexponent='1.2', cubemapfogmaxopacity='0.88',
          cubemapfogskyentity='sky')
    # overhaul 2 (world-look, playtest finding 11: period look, humid, alive): CS2 has NO volumetric fog (cs2-gotchas, 18 Nov 2026: csgo.fgd
    # excludes env_volumetric_fog_controller), so the mv_vfog that stood here never rendered. The humid haze is now an env_gradient_fog,
    # distance only (heightfog 0: the form seen in game in Hellmatch / Valve maps; height fog's dense end is undocumented), a damp
    # green-grey that reads as moisture in the air rather than smoke, thin near the player (fair sight lines: a 2,000-u flag-to-flag
    # look is ~5 % fogged: 0.18^1.25 of the 0.42 cap) and closing the far valley (0.42 max at 9,000 u). The cubemap fog keeps the sky-coloured far haze.
    ent('env_gradient_fog', (192, 0, 3000), group=GROUP, targetname='mv_haze', fogcolor='150 158 138', fogstrength='1.0', fogmaxopacity='0.42',
        fogstart='450', fogend='9000', fogfalloffexponent='1.25', heightfog='0', fogstartheight='-100', fogendheight='1600',
        fogverticalexponent='1.0', fadetime='1.0', farz='-1', StartDisabled='0')
    # the grade, bloom and tone map are tools/mv_post.py's postprocess/mg_monsoon.vpost (1968 colour film). Exposure: the jungle floor
    # under canopy is dark and the paddies are bright; the old 0.55..1.7 let auto exposure lift the shade by 1.7x and flatten it. 0.6..1.35
    # keeps shade darker than sun (it reads as canopy) without making a dark corner unplayable
    # overhaul 5 Q2: post_processing_volume is a SolidClass: without a mesh the compiler DROPS it, master or not (mv-1.0.1 compiled 21 of
    # the 22 volumes, never this one), so the valley ran on engine-default exposure with no grade and every tunnel volume was a jump
    # from that. It now carries a 128-u toolsnodraw box (a master applies map-wide whatever its bounds). Fades shortened: 1.5 s -> 0.4 s,
    # exposure adapts 3x up / 2x down, so the tunnel mouths no longer go black for a second (skink52, mv-1.0.1)
    _ppm = clone('post_processing_volume', (256, 0, 3000), postprocessing='postprocess/%s.vpost' % NAME, master='1', minexposure='0.6', maxexposure='1.35',
                 enableexposure='1', fadetime='0.4', exposurespeedup='3.0', exposurespeeddown='2.0', spawnflags='4097', StartDisabled='0')
    _ppm.attr('children')[2].append(vmesh.mesh_node(vmesh.box_mesh(256 - 64.0, -64.0, 3000 - 64.0, 256 + 64.0, 64.0, 3000 + 64.0, TER.NODRAW), GROUP,
                                                    attach=False, bake=False, shadows=False))
    # light probes: the valley (64), the bases (48), far slopes (108), the lobby (48); tunnels/bunkers come with the places
    # playtest 1 (p2, p5): this volume was centred at z 300 with box -200..1200, so it covered z 100..1500 only. Everything probe-lit
    # below z 100 (grass, palms, slim trees, sandbags near the river: the ground there is -30..60) sat outside every volume and was lit
    # by the fallback: a pale band on the lower trunks and a hard horizontal line across the grass at z 100. It now reaches from under
    # the deepest river bed to above the highest valley ground; check_world.py check 8 fails on any probe-lit prop outside a volume.
    clone('env_combined_light_probe_volume', (0, 0, 840), box_mins='-6500 -3400 -1160', box_maxs='6500 3400 1160', voxel_size='64.0', targetname='valley_probe')
    for name, c, r, z0, z1 in (('ct_probe', L.CT_BASE, 1100, L.CT_Z - 420, L.CT_Z + 700), ('t_probe', L.T_BASE, L.T_PLATEAU_R + 50, L.T_Z - 300, L.T_Z + 900)):
        clone('env_combined_light_probe_volume', (c[0], c[1], (z0 + z1) / 2), box_mins='%g %g %g' % (-r, -r, -(z1 - z0) / 2), box_maxs='%g %g %g' % (r, r, (z1 - z0) / 2),
              voxel_size='48.0', targetname=name, indoor_outdoor_level='1')
    # playtest 1 (check_world check 8): out to the sky shell (7424 x 6400), so the banyans past the play space are inside one too
    for k, (x0, y0, x1, y1) in enumerate(((-7424, 3400, 7424, 6400), (-7424, -6400, 7424, -3400), (-7424, -3400, -6500, 3400), (6500, -3400, 7424, 3400))):
        clone('env_combined_light_probe_volume', ((x0 + x1) / 2, (y0 + y1) / 2, 900), box_mins='%g %g -1100' % (-(x1 - x0) / 2, -(y1 - y0) / 2),
              box_maxs='%g %g 1100' % ((x1 - x0) / 2, (y1 - y0) / 2), voxel_size='108.0', targetname='far_probe_%d' % k, indoor_outdoor_level='-1')
    for kk in karst:   # the tower tops (landable or not) sit above the valley probe; overhaul 5 Q1: from the lowest foot vertex (z_min)
        zb_ = kk.get('z_min', kk['z0'])
        clone('env_combined_light_probe_volume', (kk['x'], kk['y'], (kk['top'] + zb_) / 2 + 200), box_mins='%g %g %g' % (-kk['r'] - 200, -kk['r'] - 200, -(kk['top'] - zb_) / 2 - 200),
              box_maxs='%g %g %g' % (kk['r'] + 200, kk['r'] + 200, (kk['top'] - zb_) / 2 + 200), voxel_size='96.0', targetname='karst_probe_%d' % int(kk['x']))
    clone('env_soundscape', (0, 0, 300), radius='14000', soundscape='Nothing', enablesoundevent='1', soundevent='mv.amb.valley')
    G.skybox_reference(NAME, GROUP, name='mv_skybox')
    # vis: Lowest over everything, Lower over the open valley, Low only in sealed spaces (lobby; tunnels/bunkers come with the places)
    G.hint((-L.SKY_X, -L.SKY_Y, L.SKY_Z0, L.SKY_X, L.SKY_Y, L.SKY_Z1), 'Lowest', GROUP)
    # overhaul 1: the Lower hint only over the walkable band (from under the ground to 320 u over its highest point, per 1,600 x 1,700-u
    # block) instead of one box from z -120 to 900 over the whole valley; the open sky over the valley gets Lowest. In an open valley
    # nothing blocks sight but terrain and karst (props never block vis), so clusters cannot cull much: this saves compile time and
    # the 4,096-cluster cap (152,878 clusters were merged down to it), not frames. Distance fade, LODs and the shadow budget do that
    # (mv_places.World.budget, docs/SKYBOX_PERF.md "Main map").
    nbx, nby = 8, 4
    for i in range(nbx):
        for j in range(nby):
            x0_ = -L.MAP_X + 2 * L.MAP_X * i / nbx; x1_ = -L.MAP_X + 2 * L.MAP_X * (i + 1) / nbx
            y0_ = -3400.0 + 6800.0 * j / nby; y1_ = -3400.0 + 6800.0 * (j + 1) / nby
            gx_, gy_ = np.meshgrid(np.linspace(x0_, x1_, 17), np.linspace(y0_, y1_, 17))
            hz_ = np.asarray(L.height(gx_, gy_), float)
            G.hint((x0_, y0_, max(-120.0, float(hz_.min()) - 96.0), x1_, y1_, min(1400.0, float(hz_.max()) + 320.0)), 'Lower', GROUP)

    # ---------------------------------------------------------------- 3 lobby
    stamp('lobby')
    lobby(d, clone)

    # ---------------------------------------------------------------- 4 places, 5 entities
    stamp('places')
    PL.build(d, GROUP, OUT, T, karst, clone)
    import mv_entities as EN
    stamp('entities')
    EN.build(d, GROUP, OUT, T, clone)

    # ---------------------------------------------------------------- finish
    stamp('finish')
    counts = G.finish(d, out_vmap, group=GROUP, keeper=keeper, drop_classes=G.GENERATOR_OWNS_EXAMPLE + EN.DROP_CLASSES,     # overhaul 2: + the template's bomb sites
                      extra_refs=[G.NAVATTR, G.LMRES, TER.CLIP, TER.NODRAW, TER.SKYBOX],
                      entities_json=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(out_vmap)), '..', '..', 'entities.json')))      # out/entities.json (the mock reads it)
    L.export(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(out_vmap)), '..', '..', 'layout.json')))
    # light probe volumes the bake gets right (7 Dec 2026): valley_probe (203 voxels) and far_probe_0/1 (137) were over CS2's ~128-voxel
    # cap, so their probes were baked further apart than asked; the karst, tunnel and water volumes had their origin inside rock, and with
    # flood_fill a volume bakes from its origin. The repo's tools/probefix.py tiles them and moves origins into open air (its own process:
    # it uses the repo's dmx.py, not this folder's).
    import subprocess
    pf = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'probefix.py'))
    subprocess.run([sys.executable, '-I', pf, out_vmap, out_vmap + '.probefix'], check=True); os.replace(out_vmap + '.probefix', out_vmap)
    stamp('done: %d entities' % sum(counts.values()))


# ---------------------------------------------------------------- lobby: two sealed briefing rooms with the banner
# overhaul 6 W7 (Playtest 7: "two separate boxes, one per team ... no line of fire between them"): one closed room per side
# (tools/mv_lobby.py ROOMS: T south, CT north, 128 u apart with a closed block between them), each with its own banner, lights,
# probe volume, nav seed and dressing; every info_player_* in its side's room. Checked by `mv_lobby.py check` (check_world 4b).
import mv_lobby as LB
LZ = L.LOBBY_Z
LW, LH = LB.LW, LB.LH
WOODW = 'materials/de_ancient/hr_ancient_ceiling_wood_01_base.vmat'
FLOORM = 'materials/cs_italy/wood/wood_boards_worn_1.vmat'
# W7 review (W7-R3): plaster walls over plank panelling, timber posts / beams / rails (mv_lobby.trim); the ceiling keeps WOODW
PLASTER = 'materials/de_ancient/hr_ancient_wall_plaster_01_base.vmat'
TRIM_MAT = {'plank': 'materials/de_train/hr_train_s2/wood/hrts2_wood_floor_boards_02_wet.vmat',
            'timber': 'materials/de_train/hr_train_s2/wood/hrts2_wood_timber_framing_01_wet.vmat'}
BANNERS = {t: 'materials/mv/briefing_banner_%s.vmat' % t for t in ('t', 'ct')}
for m in (WOODW, FLOORM, PLASTER) + tuple(TRIM_MAT.values()): vmesh.TEX_SIZE.setdefault(m, (1024, 1024))
LIGHT = {'ct': ('255 222 176', 9000), 't': ('255 196 140', 8000)}       # US: bulbs; PAVN: lantern light
LIGHT_XY = [(-224.0, -208.0), (224.0, -208.0), (-224.0, 208.0), (224.0, 208.0)]   # (W7 review: 4 lights, each 0.55 of the old 2, between the beams)


def banner(team):
    x0, y0, z0, x1, y1, z1 = LB.room(team)
    bw, bh, bz = LB.BANNER_W, LB.BANNER_H, LB.BANNER_Z
    by = y1 - 2
    verts = [(-bw / 2, by, LZ + bz), (bw / 2, by, LZ + bz), (bw / 2, by, LZ + bz + bh), (-bw / 2, by, LZ + bz + bh),
             (-bw / 2, by + 1, LZ + bz), (bw / 2, by + 1, LZ + bz), (bw / 2, by + 1, LZ + bz + bh), (-bw / 2, by + 1, LZ + bz + bh)]
    mat = BANNERS[team]
    vmesh.TEX_SIZE[mat] = (2048, int(2048 * bh / bw))
    # W7 (found by mv_lobby check 3): the loops were wound for a box seen from OUTSIDE its +y face, so the picture faced the wall
    # (polymesh_open: CCW seen from the visible side) and the room saw the nodraw back plate: every loop reversed, face 0 faces -y
    bm = vmesh.polymesh_open(verts, [[0, 1, 2, 3], [4, 7, 6, 5], [0, 4, 5, 1], [2, 6, 7, 3], [1, 5, 6, 2], [3, 7, 4, 0]],
                             [mat] + [TER.NODRAW] * 5, scale=0.25)
    fvd = bm.get('faceVertexData'); tex = fvd.get('streams')[0].get('data')
    E_dest = bm.get('edgeVertexIndices'); E_face = bm.get('edgeFaceIndices')
    for i, f in enumerate(E_face):
        if f == 0:
            vx, vy, vz = verts[E_dest[i]]
            tex[i] = ((vx + bw / 2) / bw, 1 - (vz - LZ - bz) / bh)
    vmesh.mesh_node(bm, GROUP, bake=False, shadows=False)


def lobby(d, clone):
    for team in ('t', 'ct'):
        x0, y0, z0, x1, y1, z1 = LB.room(team)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        vmesh.mesh_node(vmesh.box_mesh(x0, y0, z0, x1, y1, z1, dict(bottom=FLOORM, top=WOODW, side=PLASTER), inward=True), GROUP)
        for (b, mk) in LB.trim(team):
            vmesh.mesh_node(vmesh.box_mesh(*b, TRIM_MAT[mk]), GROUP)
        banner(team)
        for (x, y, z, yaw) in LB.spawns(team):
            ent(LB.SPAWN_CLS[team], (x, y, z), (0, yaw, 0), group=GROUP, enabled='1', priority='0')
        col, lm = LIGHT[team]
        for (lx, ly) in LIGHT_XY:
            ent('light_omni2', (lx, cy + ly, z1 - LB.BEAM[1] - 20), (90, 0, 0), group=GROUP, brightness_units='1', brightness_lumens=str(int(lm * 0.55)), brightness='2',
                color=col, range='1000', directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0')
        clone('env_combined_light_probe_volume', (cx, cy, z0 + LH / 2), box_mins='%g %g %g' % (-(x1 - x0) / 2, -(y1 - y0) / 2, -LH / 2),
              box_maxs='%g %g %g' % ((x1 - x0) / 2, (y1 - y0) / 2, LH / 2), voxel_size='48.0', targetname='lobby_probe_' + team, indoor_outdoor_level='2')
        G.lmres_box((x0, y0, z0, x1, y1, z0 + 160), GROUP)
        G.nav_seed((-200, y0 + 40, z0 + 2, 200, y0 + 120, z0 + 34), GROUP)
        for (nm, x, y, z, yaw) in LB.dressing(team):
            ent('prop_static', (x, y, z), (0, yaw, 0), group=GROUP, model=LB.model(nm), rendercolor='255 255 255', skin='default', solid='6',
                bakelighting='1', disableshadows='0', lodlevel='-1', baketoworld='0', rendertocubemaps='1')
    # the wall between the rooms: a closed block filling the gap, 8 u clear of both rooms' wall faces (no coplanar faces to z-fight)
    vmesh.mesh_node(vmesh.box_mesh(*LB.SEPARATOR, WOODW), GROUP, bake=False, shadows=False)
    tx0, ty0, tz0, tx1, ty1, tz1 = LB.room('t'); cx0, cy0, cz0, cx1, cy1, cz1 = LB.room('ct')
    for cls, team, x in (('terrorist_team_intro', 't', -300.0), ('end_of_match', 't', 300.0),
                         ('counterterrorist_team_intro', 'ct', 300.0), ('team_select', 'ct', -300.0)):
        x0, y0, z0, x1, y1, z1 = LB.room(team)
        clone(cls, (x, y0 + 620.0, z0 + 64), (0, 90, 0))          # the free band between the spawn grid and the banner
    G.hint((-LW / 2 - 64, ty0 - 64, LZ - 64, LW / 2 + 64, cy1 + 64, LZ + LH + 64), 'Low', GROUP)
    # script, HUD, params (point entities: inside the CT room, under its ceiling)
    ent('point_script', (0, cy0 + 100, LZ + 300), group=GROUP, targetname='mv_script', cs_script='maps/scripts/%s.vjs' % NAME)
    ent('custom_hud_layout', (32, cy0 + 100, LZ + 300), group=GROUP, targetname='mv_hud', layout='panorama/layout/custom_game/%s.vxml' % NAME, observable='1')
    ent('info_map_parameters', (-32, cy0 + 100, LZ + 300), group=GROUP, targetname='mv_params', buying='3', usenormalspawnsfordm='1', disableautogenerateddmspawns='1')
    for team in ('t', 'ct'): banner_png(team)


def _font(names, size):
    for n in names:
        for d in (r'C:\Windows\Fonts', '/usr/share/fonts/truetype/dejavu'):
            p = os.path.join(d, n)
            if os.path.exists(p):
                try: return ImageFont.truetype(p, size)
                except Exception: pass
    return ImageFont.load_default()


def banner_png(team):
    bw, bh = LB.BANNER_W, LB.BANNER_H
    W, H = 2048, int(2048 * bh / bw)
    bg, edge, accent = ((26, 33, 30), (150, 160, 120), (150, 190, 230)) if team == 'ct' else ((36, 28, 22), (176, 140, 90), (226, 186, 96))
    im = Image.new('RGB', (W, H), bg)
    dr = ImageDraw.Draw(im)
    f1 = _font(['impact.ttf', 'DejaVuSerif-Bold.ttf'], 96); f2 = _font(['arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf'], 38)
    f3 = _font(['arialbd.ttf', 'DejaVuSansCondensed-Bold.ttf'], 30); f4 = _font(['arial.ttf', 'DejaVuSansCondensed.ttf'], 26)
    dr.rectangle((14, 14, W - 15, H - 15), outline=edge, width=6)
    def centre(t, y, f, col):
        bb = dr.textbbox((0, 0), t, font=f); dr.text(((W - (bb[2] - bb[0])) / 2 - bb[0], y), t, fill=col, font=f)
    centre('MONSOON VALLEY', 22, f1, (226, 214, 176))
    dr.line((W * 0.3, 134, W * 0.7, 134), fill=edge, width=3)
    # overhaul 6 W7: one banner a side, the side named; the keys are the S2 / S3 briefing-room keys (src/90_main.js lobby())
    centre('US FORCES  BRIEFING ROOM' if team == 'ct' else 'PAVN  BRIEFING ROOM', 150, f2, accent)
    centre('FIVE FLAGS, ONE VALLEY: HOLD THREE AND THE ENEMY BLEEDS', 200, f2, (214, 186, 96))
    centre('MOUSE1 / MOUSE2 OR !CLASS <NAME> PICKS YOUR CLASS      R PICKS YOUR DEPLOY POINT', 262, f3, (214, 206, 188))
    centre('F OPENS THE ARMORY, E BUYS      E AT A HELICOPTER TO FLY OR RIDE      !HELP FOR EVERY KEY', 304, f3, (214, 206, 188))
    centre('CREATED FOR SLIME SERVERS', 372, f4, (170, 160, 136))
    centre('DISCORD.GG/SLIMESERVERS', 406, f4, (150, 200, 140))
    arr = np.asarray(im, np.float32)
    yy, xx = np.mgrid[0:H, 0:W]
    grain = fbm(xx / 60.0, yy / 60.0, 1.0, 3, seed=4 if team == 'ct' else 5)[..., None]
    arr = arr * (0.9 + 0.12 * grain)
    p = os.path.join(OUT, 'materials/mv'); os.makedirs(p, exist_ok=True)
    Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).save(os.path.join(p, 'briefing_banner_%s_color.png' % team))
    open(os.path.join(p, 'briefing_banner_%s.vmat' % team), 'w', newline='\n').write(
        '// mg_monsoon briefing banner, %s room (generated)\nLayer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE 0\n'
        '\tTextureColor "materials/mv/briefing_banner_%s_color.png"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n}\n' % (team.upper(), team))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print(__doc__); sys.exit(1)
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
