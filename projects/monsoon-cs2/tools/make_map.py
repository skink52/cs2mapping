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

HUD_COPIES = 32           # = CONFIG.HUD_COPIES in src/00_config.js
GROUP = 'mv_gen'
USER_GROUP = 'mv_user'
NAME = 'mg_monsoon'
T0 = time.time()


def stamp(msg):
    print('[%5.1fs] %s' % (time.time() - T0, msg)); sys.stdout.flush()


def json_out():
    """where layout.json / entities.json go: the project's out/ folder, which tools/build_script.mjs, test/mock.mjs, check_play and
    render_board read. (gen 9 triage B3 #19: they were written to dirname(out_vmap)/../.., which is out/ only for out/addon/maps/*.vmap;
    an out/ov7/*.vmap overwrote the git-tracked copies at the project root, without the aid / mounts / models blocks.) layout.export
    reads mounts.json / aid.json beside its output, and mv_entities writes those to dirname(<addon content out>), which is out/ for
    out/addon. MV_JSON_OUT=<dir> writes the two json elsewhere (a snapshot; copy mounts.json / aid.json there first)."""
    p = os.environ.get('MV_JSON_OUT') or os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'out')
    p = os.path.normpath(os.path.abspath(p)); os.makedirs(p, exist_ok=True)
    return p


def edits_path(out_vmap):
    """the one list of generated objects the user changed or deleted in Hammer: json_out()/user_edits.json, whatever out_vmap is. (gen 10
    triage B3.4: it was dirname(out_vmap)/../user_edits.json, so a run into out/ov7 and one into out/addon/maps kept two lists and each
    brought back what the other had left out.) Entries of a list in either old place are taken over first; that file then becomes
    user_edits.json.merged, so nothing is lost and an entry removed here on purpose does not come back."""
    p = os.path.join(json_out(), 'user_edits.json'); nc_ = lambda q: os.path.normcase(os.path.normpath(os.path.abspath(q)))
    old = {nc_(os.path.join(json_out(), 'addon', 'user_edits.json')), nc_(os.path.join(os.path.dirname(os.path.abspath(out_vmap)), '..', 'user_edits.json'))} - {nc_(p)}
    for q in sorted(old):
        more = set(json.load(open(q))) if os.path.exists(q) else set()
        if not more: continue
        have = set(json.load(open(p))) if os.path.exists(p) else set()
        with open(p + '.tmp', 'w') as f: json.dump(sorted(have | more), f, indent=0)
        os.replace(p + '.tmp', p); os.replace(q, q + '.merged'); print('user edits: %d entries of %s taken into %s' % (len(more - have), q, p))
    return p


def main(src, out_vmap, out_addon, prev=None):
    global OUT
    OUT = out_addon
    os.makedirs(os.path.join(OUT, 'maps'), exist_ok=True)
    d = G.open_map(src, OUT)
    keeper = G.EditKeeper(d, prev, GROUP, user_group=USER_GROUP, edits_json=edits_path(out_vmap)) if prev else None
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
    # round 6 J2 (V3 + V19): the sun, sky, fog and ambient colours come from tools/mv_env.py, which make_sky.py reads too (one colour
    # family: the fog and the ambient take the sky's horizon hue; MV_ENV_V3=0 gives the round-5 colours). MV_SKY / MV_SUN pick the
    # sky and sun presets for skink52's A/B (defaults: sky_overcast_01, pitch 28 / yaw 205: the round-5 sky and sun)
    import mv_env
    EV = mv_env.env()
    stamp('environment: sky %s, sun %s %s, fog %s, ambient %s (MV_ENV_V3 %s)' % (EV['sky_key'], EV['sun_key'], EV['sun']['angles'][:2],
                                                                           EV['fog'], EV['sun']['skycolor'], 'on' if EV['v3'] else 'off'))
    clone('light_environment', (0, 0, 3000), EV['sun']['angles'], targetname='mv_sun', color=EV['sun']['color'], brightness=EV['sun']['brightness'],
          castshadows='1', directlight='3', skycolor=EV['sun']['skycolor'], skyintensity=EV['sun']['skyintensity'], fog='1', fogstrength='0.6',
          angulardiameter='1.2')
    clone('env_sky', (64, 0, 3000), targetname='sky', **EV['sky'])
    clone('env_cubemap_fog', (128, 0, 3000), cubemapfogstartdistance='300', cubemapfogenddistance='9000', cubemapfogfalloffexponent='1.3',
          cubemapheightfog='1', cubemapfogheightstart='-40.0', cubemapfogheightend='1900.0', cubemapfogheightexponent='1.2', cubemapfogmaxopacity='0.88',
          cubemapfogskyentity='sky')
    # overhaul 2 (world-look, playtest finding 11: period look, humid, alive): CS2 has NO volumetric fog (cs2-gotchas, 18 Nov 2026: csgo.fgd
    # excludes env_volumetric_fog_controller), so the mv_vfog that stood here never rendered. The humid haze is now an env_gradient_fog,
    # distance only (heightfog 0: the form seen in game in Hellmatch / Valve maps; height fog's dense end is undocumented), a damp
    # green-grey that reads as moisture in the air rather than smoke, thin near the player (fair sight lines: a 2,000-u flag-to-flag
    # look is ~5 % fogged: 0.18^1.25 of the 0.42 cap) and closing the far valley (0.42 max at 9,000 u). The cubemap fog keeps the sky-coloured far haze.
    # (round 6 V3: the colour is mv_env's: the sky's horizon hue at this fog's old luminance, 10 % of the old green kept)
    ent('env_gradient_fog', (192, 0, 3000), group=GROUP, targetname='mv_haze', fogcolor=EV['fog'], fogstrength='1.0', fogmaxopacity='0.42',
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
    # round 6 J2 review: the valley volume set no indoor_outdoor_level, so clone() copied the first volume in the map, mv_water_probe
    # (mv_terrain, level 1): gen 8's valley_probe_1/_2 are level 1, tied with the bases (48 u), the karst, the water and V6's sites
    # nested in them (equal priorities overlapping is undefined, cs2-gotchas). It is now the base level 0 the finer volumes sit on;
    # MV_PROBE_VALLEY0=0 keeps the inherited level
    _vl = dict(indoor_outdoor_level='0') if os.environ.get('MV_PROBE_VALLEY0', '1') != '0' else {}
    clone('env_combined_light_probe_volume', (0, 0, 840), box_mins='-6500 -3400 -1160', box_maxs='6500 3400 1160', voxel_size='64.0', targetname='valley_probe', **_vl)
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
              box_maxs='%g %g %g' % (kk['r'] + 200, kk['r'] + 200, (kk['top'] - zb_) / 2 + 200), voxel_size='96.0', targetname='karst_probe_%d' % int(kk['x']),
              indoor_outdoor_level='1')      # (map join) said, not inherited: a map made from its own last version gave 1, one made from the template none (= the valley's 0)
    clone('env_soundscape', (0, 0, 300), radius='14000', soundscape='Nothing', enablesoundevent='1', soundevent='mv.amb.valley')
    G.skybox_reference(NAME, GROUP, name='mv_skybox')
    # vis: Lowest over everything, Lower over the open valley, Low only in sealed spaces (lobby; tunnels/bunkers come with the places)
    G.hint((-L.SKY_X, -L.SKY_Y, L.SKY_Z0, L.SKY_X, L.SKY_Y, L.SKY_Z1), 'Lowest', GROUP)
    # overhaul 1: the Lower hint only over the walkable band (from under the ground to 320 u over its highest point, per 1,600 x 1,700-u
    # block) instead of one box from z -120 to 900 over the whole valley; the open sky over the valley gets Lowest. In an open valley
    # nothing blocks sight but terrain and karst (props never block vis), so clusters cannot cull much: this saves compile time and
    # the 4,096-cluster cap (152,878 clusters were merged down to it), not frames. Distance fade, LODs and the shadow budget do that
    # (mv_places.World.budget, docs/SKYBOX_PERF.md "Main map").
    # render budget (22 Dec 2026): these blocks end at y +-3400, so the back of both bases (11.5 M u2 of walkable ground) has only the 256-u
    # Lowest regions, while 21 M u2 of fine ones lie past the foot line. MV_VIS_FOOT=1 lays them over the foot area instead (800 x 800-u blocks,
    # about the same total). Off until a compile has shown its vis time and gain (design/monsoon_perf/REPORT.md, "Occlusion")
    foot_ = os.environ.get('MV_VIS_FOOT', '0') != '0'
    if foot_:
        nh_ = 0
        for x0_ in np.arange(-6400.0, 6400.0, 800.0):
            for y0_ in np.arange(-4800.0, 4800.0, 800.0):
                gx_, gy_ = np.meshgrid(np.linspace(x0_, x0_ + 800.0, 17), np.linspace(y0_, y0_ + 800.0, 17))
                if (L.foot_dist(gx_, gy_) < 0).mean() < 0.1: continue
                hz_ = np.asarray(L.height(gx_, gy_), float); nh_ += 1
                G.hint((x0_, y0_, max(-120.0, float(hz_.min()) - 96.0), x0_ + 800.0, y0_ + 800.0, min(1400.0, float(hz_.max()) + 320.0)), 'Lower', GROUP)
        print('vis hints: %d blocks of 800 u over the foot area (%.0f M u2)' % (nh_, nh_ * 0.64))
    nbx, nby = 8, 4
    for i in range(0 if foot_ else nbx):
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
    room_probes(clone, PL.W)
    import mv_ours; mv_ours.build(PL.W)              # MV_OURS=m113_hulk,truck_wreck: our wrecks where the converted ones stand (nothing by default); before mv_entities, which saves W.exc for the checks
    import mv_karst; mv_karst.dress(PL.W)            # round 7 A: greenery on the karst ledges, after every pass that reads the placed props (MV_KARST_GREEN=0 off)
    import mv_seat; mv_seat.build(PL.W)              # playtest 13: loose stones lie as stones can lie, big ones are solid, lit lanterns and candles give light (MV_SEAT=0, MV_SMALL_LIGHTS=0 off); before mv_entities (exceptions, spawns)
    import mv_entities as EN
    stamp('entities')
    EN.build(d, GROUP, OUT, T, clone)
    import mv_perf; mv_perf.build(PL.W)              # round 7 K3: the last pass over every entity (render keys only; MV_PERF=0 off)
    import mv_foliage_lod; mv_foliage_lod.build(PL.W)      # round 8: far-LOD wrappers in place of stock plants, model key only (MV_FOLIAGE_LODS=0 off)
    import mv_perf2; mv_perf2.build(PL.W)            # render budget: fades that keep props from merging, shadows cast in shade (MV_PERF2=0 off)

    # ---------------------------------------------------------------- finish
    stamp('finish')
    counts = G.finish(d, out_vmap, group=GROUP, keeper=keeper, drop_classes=G.GENERATOR_OWNS_EXAMPLE + EN.DROP_CLASSES,     # overhaul 2: + the template's bomb sites
                      extra_refs=[G.NAVATTR, G.LMRES, TER.CLIP, TER.NODRAW, TER.SKYBOX, 'materials/tools/toolstrigger.vmat'],
                      entities_json=os.path.join(json_out(), 'entities.json'))      # out/entities.json (the mock reads it)
    L.export(os.path.join(json_out(), 'layout.json'))
    stamp('layout.json / entities.json -> %s' % json_out())
    # light probe volumes the bake gets right (7 Dec 2026): valley_probe (203 voxels) and far_probe_0/1 (137) were over CS2's ~128-voxel
    # cap, so their probes were baked further apart than asked; the karst, tunnel and water volumes had their origin inside rock, and with
    # flood_fill a volume bakes from its origin. The repo's tools/probefix.py tiles them and moves origins into open air (its own process,
    # run through with_dmx.py: the same result in a fifth of the time and memory).
    import subprocess
    pf = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'tools', 'probefix.py'))
    subprocess.run([sys.executable, '-I', os.path.join(os.path.dirname(os.path.abspath(__file__)), 'with_dmx.py'), pf, out_vmap, out_vmap + '.probefix'], check=True); os.replace(out_vmap + '.probefix', out_vmap)
    stamp('done: %d entities' % sum(counts.values()))


# ---------------------------------------------------------------- round 6 J2 (V6): light probes per walk-in room and per site
# The valley volume (64 u voxels, cubemap in mid-air over the map centre) lit every hut and bunker: its voxels straddle the walls, so
# a player's arms and body inside a hooch took sky light through the thatch, and the cubemap showed open sky. Each walk-in room now has
# its own volume (Valve's practice: one box-projected cube per space): the model's bounds turned with it (box_oriented) + ROOM_PAD,
# voxel 24 (fgd: 6 / 12 / 24 / 48 / 108), priority 2 (Highest), flood_fill 0 (every voxel inside the box bakes; voxelize 1 still drops
# the ones in solid, so probefix.py, which only moves flood-filled origins, leaves them alone). The temple court (the C2 terrace and
# its galleries), the village square and the bridge get one level-1 volume each (24 u, under the rooms' 2, over the valley's 0), so
# their probes are 24 u apart under the gallery roofs and trusses and their cubemaps are taken on the site, not in mid-air.
# MV_PROBE_ROOMS=0 / MV_PROBE_SITES=0 turn them off. The fgd voxel sizes: the 64 (valley), 32 (tunnels) and 96 (karst) that stand
# outside the fgd list are honoured, not snapped (the 21 Dec compile log, cs2port/logs/mg_monsoon_final_watch.log: the tunnel's
# 408-u height at 32 u bakes 13 voxels, the valley tiles' 2,320 u at 64 bake 37, the karst's 2,088 at 96 bake 22), so they stay.
ROOM_MODELS = ('/hooch_a.vmdl', '/hooch_b.vmdl', '/hooch_c.vmdl', '/bunker_large.vmdl', '/bunker_small.vmdl', '/french_bunker.vmdl')
# playtest 14: sideways the box ends at the building's own bounds (ROOM_PAD_XY 0; it passed them by 16 u plus the 4..24 u the placer
# keeps clear, so a man against the outer wall could stand in the room's volume); ROOM_PAD is what it keeps under the floor and over
# the roof. Checked by mv_check_volumes.py. MV_ROOM_PAD_XY=16: nearly as before
ROOM_PAD, ROOM_VOXEL, SITE_VOXEL = 16.0, 24.0, 24.0
ROOM_PAD_XY = float(os.environ.get('MV_ROOM_PAD_XY', '0'))
PROBE_STATS = {}


def room_probes(clone, W):
    """-> PROBE_STATS (counts and voxels). Rooms: the walk-in buildings mv_places placed (W.bld footprints of ROOM_MODELS) and the
    temple libraries (W.sites waypoints 'temple library', r 110 in mv_temple); sites: temple court, village square, bridge deck"""
    vox = lambda h: int(np.prod([max(1, math.ceil(2 * v / ROOM_VOXEL)) for v in h]))
    rooms = []; sites = []
    if os.environ.get('MV_PROBE_ROOMS', '1') != '0' and W is not None:
        seen = set()
        for f in getattr(W, 'bld', []):
            if not f.get('model', '').endswith(ROOM_MODELS): continue
            key = (round(f['c'][0]), round(f['c'][1]))
            if key in seen: continue
            seen.add(key)
            z0, z1 = f['z']; lo_, hi_ = W.B(f['model']); hx, hy = min(f['h'][0], (hi_[0] - lo_[0]) / 2), min(f['h'][1], (hi_[1] - lo_[1]) / 2)
            rooms.append((f['model'].split('/')[-1][:-5], (f['c'][0], f['c'][1], (z0 + z1) / 2), round(math.degrees(f['a']) % 360.0, 2),
                          (hx + ROOM_PAD_XY, hy + ROOM_PAD_XY, (z1 - z0) / 2 + ROOM_PAD)))
        for wp in (getattr(W, 'sites', {}) or {}).get('waypoints', []):
            if wp[0] == 'temple library':
                rooms.append(('temple_library', (wp[1], wp[2], wp[3] + 110.0), 0.0, (110.0 + ROOM_PAD_XY, 110.0 + ROOM_PAD_XY, 110.0 + ROOM_PAD)))
        for k, (nm, c, yaw, h) in enumerate(rooms):
            clone('env_combined_light_probe_volume', c, (0, yaw, 0), box_mins='%g %g %g' % tuple(-v for v in h), box_maxs='%g %g %g' % h,
                  voxel_size='%.1f' % ROOM_VOXEL, targetname='room_probe_%d' % k, indoor_outdoor_level='2', flood_fill='0')
    if os.environ.get('MV_PROBE_SITES', '1') != '0':
        zc = L.temple_court_z(); tx, ty = L.TEMPLE
        try:
            import mv_temple as MT_
            chx, chy = MT_.C2['hx'], MT_.C2['hy']
        except Exception:
            chx, chy = 540.0, 480.0
        sites.append(('temple_court', (tx, ty, zc + 146.0), (chx + 16.0, chy + 16.0, 194.0)))
        vx, vy = L.VILLAGE
        gx_, gy_ = np.meshgrid(np.linspace(vx - 420, vx + 420, 9), np.linspace(vy - 420, vy + 420, 9))
        hz_ = np.asarray(L.height(gx_, gy_), float)
        sites.append(('village_square', (vx, vy, (float(hz_.min()) - 32.0 + float(hz_.max()) + 300.0) / 2),
                      (420.0, 420.0, (float(hz_.max()) + 300.0 - float(hz_.min()) + 32.0) / 2)))
        dz = L.BRIDGE_DECK_Z
        sites.append(('bridge', (L.BRIDGE_X, L.BRIDGE_Y, dz + 70.0), (160.0, L.BRIDGE_LEN / 2 + 24.0, 190.0)))
        for nm, c, h in sites:
            clone('env_combined_light_probe_volume', c, box_mins='%g %g %g' % tuple(-v for v in h), box_maxs='%g %g %g' % h,
                  voxel_size='%.1f' % SITE_VOXEL, targetname='site_probe_' + nm, indoor_outdoor_level='1', flood_fill='0')
    PROBE_STATS.update(rooms=len(rooms), sites=len(sites), room_voxels=sum(vox(r[3]) for r in rooms), site_voxels=sum(vox(s[2]) for s in sites),
                       kinds=sorted(set(r[0] for r in rooms)))
    stamp('probes (V6): %d room volumes (%s), %d site volumes; %d + %d voxels of 24 u (the valley volume: about 780 k of 64 u)' % (
        len(rooms), ', '.join('%s %d' % (k, sum(1 for r in rooms if r[0] == k)) for k in PROBE_STATS['kinds']), len(sites),
        PROBE_STATS['room_voxels'], PROBE_STATS['site_voxels']))
    return PROBE_STATS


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
        # round 7 job F (PLAN_R7 item 6): the bunker / dug-out finish (mv_lobby_art, p_lobby); MV_LOBBY_R7=0: the plaster rooms
        if LB.R7:
            import mv_lobby_art as ART; ART.materials(OUT)
            vmesh.mesh_node(ART.shell(team), GROUP)
            for k_, (b, mk) in enumerate(LB.trim(team)): vmesh.mesh_node(ART.trim_mesh(b, mk, 100 + k_), GROUP, bake=mk != 'clip', shadows=mk != 'clip')
        else:
            vmesh.mesh_node(vmesh.box_mesh(x0, y0, z0, x1, y1, z1, dict(bottom=FLOORM, top=WOODW, side=PLASTER), inward=True), GROUP)
            for (b, mk) in LB.trim(team):
                vmesh.mesh_node(vmesh.box_mesh(*b, TRIM_MAT[mk]), GROUP)
        banner(team)
        for (x, y, z, yaw) in LB.spawns(team):
            ent(LB.SPAWN_CLS[team], (x, y, z), (0, yaw, 0), group=GROUP, enabled='1', priority='0')
        col, lm = LIGHT[team]
        lights = [(lx, y0 + ly, z0 + lz, l_) for lx, ly, lz, l_ in LB.R7_LIGHTS[team]] if LB.R7 else [(lx, cy + ly, z1 - LB.BEAM[1] - 20, lm * 0.55) for (lx, ly) in LIGHT_XY]
        for (lx, ly, lz, l_) in lights:
            ent('light_omni2', (lx, ly, lz), (90, 0, 0), group=GROUP, brightness_units='1', brightness_lumens=str(int(l_)), brightness='2',
                color=col, range='1000', directlight='3', castshadows='0', colormode='0', enabled='1', bouncescale='1.0', shape='0')
        clone('env_combined_light_probe_volume', (cx, cy, z0 + LH / 2), box_mins='%g %g %g' % (-(x1 - x0) / 2, -(y1 - y0) / 2, -LH / 2),
              box_maxs='%g %g %g' % ((x1 - x0) / 2, (y1 - y0) / 2, LH / 2), voxel_size='48.0', targetname='lobby_probe_' + team, indoor_outdoor_level='2')
        G.lmres_box((x0, y0, z0, x1, y1, z0 + 160), GROUP)
        # nav in the room: without any, the compile's "Compute Early Occupy Times" works out every way from the ground nearest to each of the 64 starts
        # (Coldfront, 23 Dec: 1.7 -> 1,502 s). That bots then look for goals in here is handled on the server (bot_path_require_reachable_goal 0).
        # MV_LOBBY_NAV=0: no nav here
        if os.environ.get('MV_LOBBY_NAV', '1') != '0': G.nav_seed((-200, y0 + 40, z0 + 2, 200, y0 + 120, z0 + 34), GROUP)
        else: import mv_entities as EN_; EN_.nav_markup((x0 - 8, y0 - 8, z0 - 8, x1 + 8, y1 + 8, z1 + 8), 'NONAV', 'mv_nav_no_room_' + team, GROUP)
        for (nm, x, y, z, yaw) in LB.dressing(team):
            if nm.startswith('lobby_') and not os.path.isfile(os.path.join(OUT, LB.model(nm))): print('  briefing rooms: NOT placed, build first: %s' % nm); continue
            ent('prop_static', (x, y, z), (0, yaw, 0), group=GROUP, model=LB.model(nm), rendercolor='255 255 255', skin='default', solid=LB.solid(nm),
                bakelighting='1', disableshadows='0', lodlevel='-1', baketoworld='0', rendertocubemaps='1')
        if LB.R7:
            for m_ in ART.extras(team): vmesh.mesh_node(m_, GROUP, physics='none')        # last: every other lobby node keeps its place in the list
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
    # (26 Dec 2026, playtest 14) observable '0': with '1' whoever watches a player gets that player's panels, and CS2's client never takes them off again when he stops
    # (they stood frozen until he joined again: docs/HUD.md "A HUD that stays"). A dead player and a spectator see their own HUD, which the script draws. MV_HUD_OBSERVABLE=1: as before
    seen = '1' if os.environ.get('MV_HUD_OBSERVABLE') == '1' else '0'
    ent('custom_hud_layout', (32, cy0 + 100, LZ + 300), group=GROUP, targetname='mv_hud', layout='panorama/layout/custom_game/%s.vxml' % NAME, observable=seen)
    # (PT9 / perf B2) layout copies mv_hud_2 .. mv_hud_32 on the same xml: the script spreads players over them (slot % copies; CONFIG.HUD_COPIES). 8 until playtest 14: what a player was ever
    # shown is never freed, and a copy must stay under CS2's 16 KB (docs/HUD.md "Entries are never freed")
    for k in range(2, HUD_COPIES + 1):
        ent('custom_hud_layout', (32 + 16 * ((k - 1) % 16 + 1), cy0 + 100 + 16 * ((k - 1) // 16), LZ + 300), group=GROUP, targetname='mv_hud_%d' % k, layout='panorama/layout/custom_game/%s.vxml' % NAME, observable=seen)
    ent('info_map_parameters', (-32, cy0 + 100, LZ + 300), group=GROUP, targetname='mv_params', buying='3', usenormalspawnsfordm='1', disableautogenerateddmspawns='1')
    for team in ('t', 'ct'): banner_png(team)


def banner_png(team):
    bw, bh = LB.BANNER_W, LB.BANNER_H
    W, H = 2048, int(2048 * bh / bw)
    # (WARFARE identity) the title, the side, and the keys of the briefing room (src/90_main.js lobby()): the armory's are not printed, it is the server's
    from warfare import room
    im = room.banner(team, W, H).convert('RGB')
    p = os.path.join(OUT, 'materials/mv'); os.makedirs(p, exist_ok=True)
    im.save(os.path.join(p, 'briefing_banner_%s_color.png' % team))
    open(os.path.join(p, 'briefing_banner_%s.vmat' % team), 'w', newline='\n').write(
        '// mg_monsoon briefing banner, %s room (generated)\nLayer0\n{\n\tshader "csgo_unlitgeneric.vfx"\n\tF_BLEND_MODE 0\n'
        '\tTextureColor "materials/mv/briefing_banner_%s_color.png"\n\tg_vColorTint "[1.000000 1.000000 1.000000 0.000000]"\n}\n' % (team.upper(), team))


if __name__ == '__main__':
    if len(sys.argv) < 4:
        print(__doc__); sys.exit(1)
    main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else None)
