"""Run individual clean passes on an already-cleaned map (keeps your own Hammer edits).

python3 stage_d.py <addon> <root> pass[,pass...]      passes: beams, lights, alpha, radar, daylight, skyvis, visfit, visfit_lower, visfit_lean, gravity, roundend (game_round_end / player_weaponstrip -> io script), weaponmodels (CS:GO w_ weapon props -> CS2 weapon models), playercolor (!activator Color -> io script SetColor), envglobal (env_global + logic_autos reading a global state -> io script),
        overlayfix (rebuild placeholder overlay quads), overlaydepth (same + projection depth 8 on every overlay), facescale, matflags, matscroll (TextureScroll materials scroll: unlit), pbr (ported materials get roughness / metalness from the closest CS2 material + their CS:GO bump maps; pbrmatch.py),
        probes (report static func_breakable/func_brush outside probe volumes), probecover (add volumes for them),
        probefix (probe volumes over CS2's ~128-voxel cap tiled, origins in the void or in solid moved into open air; also runs after every pass that adds volumes),
        lightbright (rebuild light brightness from the VMF: the importer's brightness = nan / too dim), relight (delete every light and rebuild it
        from the VMF; run before lights), equipitems (item_* out of equip slots),
        steam (env_steam -> particles), soundscapes (env_soundscape names -> csgo_mega parent + child soundevents), soundscripts (Source 1 soundscript names -> same-named soundevents), physpush (players push physics props by mass),
        gameui (game_ui -> key polling in the io script), physlaunch (physics-only trigger_push cannons -> script launch),
        rendermode (Source 1 render mode numbers -> CS2's kRenderNormal / kRenderTransAlpha / kRenderNone), renderamt (renderamt 255 where rendermode is Normal), ventlight (stationary lights in vents behind func_breakable grates),
        doorsolid (doors flagged Non-solid to Player: meshes -> never-solid func_brush parented to the door),
        skyshell (moondome sky shells -> toolsskybox: the sun bakes through toolsskybox, not through a moondome),
        water (water meshes -> func_water, underwater post_processing_volume, master volume),
        doorhinge (maps already through doorsolid: hinge cubes moved into the frame), iofix (logic_auto is_pc global state, output target name case, short vectors),
        tesla (point_tesla -> crackle particle), doorparent (doorsolid brushes parented at spawn instead of in the map),
        probefill (light probe volumes over the whole play space, existing ones kept at higher priority),
        probedetail (finer nested volumes over walkable floors: 32 outdoors, 24 indoors),
        visfit_detail (visfit + Medium over busy enclosed cells, open-sky cells with nothing standing in them left to Lowest, maps open to the void),
        lightcover (stationary lights by line-of-sight floor cover per roofed compartment + open-sky fills; for maps that are one open compartment), overlays (static overlay materials -> csgo_static_overlay, opaque ones as <name>_overlay),
        fire (env_fire -> stock burning_fx particle + burn trigger_hurt; env_spark -> spark particle), particles (CS:GO particle system names -> CS2's particle of that name), splitfaces (lit faces over 512x512 cut on a 512 grid),
        waterprobe (one probe volume per water surface crossed by several; also runs after water / probefill / probedetail), culled (faces culled under
        water rebuilt from the VMF), displaybrush (display-only func_brush/func_illusionary -> world meshes), trigmat, toolpaths, trigsplit (multi-mesh
        triggers -> one entity per piece), nullparams, origindup (delete the importer's copies of brush entities at the origin; stage C only reports them),
        underwaterfog (after water: underwater vpost tinted per CS:GO water fog colour), colorcorrect (color_correction -> .vpost lookup table),
        texlights (lights.rad texture lights -> self-illum / light_rect; needs the BSP), lightcal / lightcal_apply (light brightness from the
        compiled light list + BSP traces: report / apply), fullbright (map with no baked light: unlit world, shadowless sun, probes),
        blendpaint (displacement blend paint from the VMF), thintrigfix (thin boost/gravity triggers raised to 6 u), spawnliftfix (spawns in the
        floor lifted), spawndropfix (spawns floating 16-48 u put down), numnames (names the importer read as numbers get their VMF text back; run with io / droppedio), smoke (smoke / dust /
        embers / trails -> particles), momentum (Momentum Mod triggers -> io script), blendupgrade (one-layer blend vmats from older
        runs -> two layers; before blendpaint), spotbeam (point_spotlight / beam_spotlight -> cones), stockmodels (CS:GO chicken /
        hostage / agent props -> CS2 stock models),
        arenashell (opt-in: arena maps hollowed in nodraw with the toolsskybox faces dropped -> a toolsskybox_occluder box round each
        arena in the void, before visfit; see arenashell.py),
        navseed (opt-in: point_nav_walkable seeds on the floor under each T / CT spawn cluster, none within 256 u of a seed; see navseed.py),
        propshadows (prop_static the VMF marks No Shadows (1) and the importer wrote as Only Realtime (2) -> 1; opt-in, see propshadows.py),
        compat = lightio, telekeys, ambientstop, defaultanim, clipvphys, cliplayer (CS:GO entity / I/O behaviour; see csgocompat.py)
Appends to maps/<addon>_cleanup_log.txt (reads the current one from <root>/content/<addon>/maps if present).
Writes only under <root>/out/<addon> (and <addon>_game); --dry-run runs the passes and prints their log, TO CHECK lines and the
files they would write, and writes nothing. Passes that read the VMF take <root>/source1/maps/<addon>.vmf; for a port whose decompiled VMF
is gone, `bsp2vmf_lite.py <map.bsp> that.vmf --entities` is enough for spotbeam, smoke and laserhurt.py (not for droppedio / relight).
"""
import os, re, sys, json, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pbrmatch, tesla, probefill, probefix, repair, firefx, splitfaces, waterprobe, vmapedit as V, stage_c, gameui, beams, lighting, assets, vpk, radar, daylight, skyvis, visfit, gravity, texfix, probecover, steam, soundscripts, soundscape, physpush, physlaunch, droppedio, ovlquad, ventlight, doorsolid, watervol, ropes, particles, roundend, texlights, postfx, smokestack, momentum, blendpaint, jsapi, csgocompat

# Every pass run() acts on (its name-in-passes tests) plus csgocompat's passes. The command line refuses any other name before it
# runs or writes anything: a typo used to run nothing, exit 0 and be logged as a follow-up pass (20 Dec 2026).
# tools/tests/test_passnames.py checks this set against run()'s body.
KNOWN_PASSES = frozenset((
    'alpha', 'arenashell', 'beams', 'blendpaint', 'blendupgrade', 'colorcorrect', 'compat', 'culled', 'daylight', 'displaybrush',
    'doorhinge', 'doorparent', 'doorsolid', 'droppedio', 'envglobal', 'equipitems', 'facescale', 'fire', 'fullbright', 'gameui',
    'gravity', 'iofix', 'lightbright', 'lightcal', 'lightcal_apply', 'lightcover', 'lights', 'matflags', 'matscroll', 'momentum',
    'navseed', 'nullparams', 'numnames', 'origindup', 'overlaydepth', 'overlayfix', 'overlays', 'ovlquads', 'particles', 'pbr',
    'physlaunch', 'physpush', 'playercolor', 'probecover', 'probedetail', 'probefill', 'probefix', 'probes', 'propshadows',
    'radar', 'relight', 'renderamt', 'rendermode', 'ropes', 'roundend', 'skyshell', 'skyvis', 'smoke', 'soundscapes',
    'soundscripts', 'spawndropfix', 'spawnliftfix', 'splitfaces', 'spotbeam', 'steam', 'stockmodels', 'tesla', 'texlights',
    'thintrigfix', 'toolpaths', 'trigmat', 'trigsplit', 'underwaterfog', 'ventlight', 'visfit', 'visfit_detail', 'visfit_lean',
    'visfit_lower', 'water', 'waterprobe', 'watersplit', 'weaponmodels')) | frozenset(csgocompat.PASSES)

def run(addon, root, passes):
    c = stage_c.Ctx(addon, root)
    vp = os.path.join(c.content, 'maps', addon + '.vmap')
    m = V.Map(vp)
    vd = os.path.join(root, 'vpk')
    if os.path.exists(os.path.join(vd, 'cs2_pak01_dir.vpk')):
        c.cs2v = vpk.VPK(os.path.join(vd, 'cs2_pak01_dir.vpk')); csgov = vpk.VPK(os.path.join(vd, 'csgo_pak01_dir.vpk'))
        arcs = {int(f[11:14]): os.path.join(vd, f) for f in os.listdir(vd) if re.match(r'csgo_pak01_\d{3}\.vpk$', f)}
        c.src = assets.Source(c, csgov, arcs)
    vmfp = os.path.join(root, 'source1', 'maps', addon + '.vmf')
    if 'overlayfix' in passes or 'overlaydepth' in passes: texfix.overlay_geometry(m, c, vmfp, depth=8.0 if 'overlaydepth' in passes else None)
    if 'ovlquads' in passes: ovlquad.run(m, c)   # overlays on brush entities -> parented quads
    if 'facescale' in passes: texfix.face_scales(m, c, vmfp)
    if 'matflags' in passes: texfix.material_flags(m, c)
    if 'matscroll' in passes: texfix.texture_scroll(m, c)
    if 'pbr' in passes: pbrmatch.run(m, c)                        # after matflags: CS2 surface values for ported materials
    if 'beams' in passes: beams.run(m, c)
    if 'ropes' in passes: ropes.run(m, c, vmfp)   # path_particle_rope needs no vmf
    if 'skyvis' in passes: skyvis.run(m, c)
    if 'arenashell' in passes:
        import arenashell
        arenashell.run(m, c)                                      # before visfit: the shells close each arena for vis
    if 'visfit' in passes or 'visfit_lower' in passes or 'visfit_lean' in passes or 'visfit_detail' in passes:
        visfit.run(m, c, all_lower='visfit_lower' in passes, lean='visfit_lean' in passes, detail='visfit_detail' in passes)
    if 'relight' in passes: lighting.relight(m, c, vmfp)
    elif 'lightbright' in passes: lighting.fix_brightness(m, c, vmfp)
    if 'equipitems' in passes:
        stage_c.equip_items(m, c)
        if c.items_js:
            jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = stage_c.gen_script.patch_items(open(jp, encoding='utf-8').read(), c.items_js) if os.path.exists(jp) else stage_c.gen_script.build(addon, c.script, equip_items=c.items_js)
            c.write('maps/scripts/%s_io.js' % addon, js)
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                sp = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]; o = m.origin(sp)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
    if 'steam' in passes: steam.run(m, c, vmfp)
    if 'soundscapes' in passes: soundscape.run(m, c, vmfp)
    if 'soundscripts' in passes: soundscripts.run(m, c, vmfp)
    if 'physpush' in passes:
        physpush.run(m, c)
        if c.phys:
            jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = physpush.patch_script(open(jp, encoding='utf-8').read(), c.phys) if os.path.exists(jp) else stage_c.gen_script.build(addon, c.script, phys=c.phys)
            c.write('maps/scripts/%s_io.js' % addon, js)
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                sp = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]; o = m.origin(sp)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
    if 'rendermode' in passes: stage_c.render_modes(m, c)
    if 'renderamt' in passes: stage_c.render_alpha(m, c)
    if 'ventlight' in passes: ventlight.run(m, c)
    if 'doorsolid' in passes: doorsolid.run(m, c)
    if 'doorhinge' in passes: doorsolid.rebury(m, c)
    if 'tesla' in passes: tesla.run(m, c)
    if 'doorparent' in passes: doorsolid.unparent(m, c)
    if 'probefill' in passes: probefill.run(m, c)
    if 'probedetail' in passes: probefill.detail(m, c, probefill.tiles_of(m))
    if 'overlays' in passes: stage_c.overlays(m, c)
    if 'iofix' in passes: stage_c.io_fixups(m, c)
    if 'water' in passes and watervol.run(m, c) and c.needs_underwater_vpost and not c.exists(watervol.VPOST):
        c.write(watervol.VPOST, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'postprocess_filmic_underwater.vpost'), 'rb').read())
    if 'watersplit' in passes: watervol.split_volumes(m, c)
    if 'underwaterfog' in passes: postfx.underwater(m, c)            # after water: a vpost per CS:GO water fog colour
    if 'colorcorrect' in passes: postfx.color_correction(m, c, vmfp)
    if 'texlights' in passes: texlights.run(m, c)
    if 'lightcal' in passes or 'lightcal_apply' in passes:
        bsp = texlights.find_bsp(c)
        if bsp: lighting.calibrate(m, c, bsp, apply='lightcal_apply' in passes, vmfpath=vmfp)
        else: c.todo.append('lightcal: no BSP staged at <root>/source1/maps/%s.bsp' % addon)
    if 'fullbright' in passes: daylight.fullbright(m, c)
    if 'blendupgrade' in passes and c.src:                         # one-layer blend vmats from older runs -> two layers
        assets.upgrade_blends(m, c, c.src.vpk, c.src.arcs, src=c.src)
    if 'blendpaint' in passes and os.path.exists(vmfp):
        st, single = blendpaint.run(m, vmfp, c.content, log=c.log)
        single = [x for x in single if 'materials/%s.vmat' % x not in c.files]   # rewritten in this run (blendupgrade)
        if single: c.todo.append('blendpaint: blend materials with a single-layer vmat (paint shows only on a two-layer material): ' + ', '.join(single))
    if 'numnames' in passes and os.path.exists(vmfp): repair.numeric_names(m, c, vmfp)
    if 'thintrigfix' in passes: repair.thin_triggers(m, c, fix=True)
    if 'spawnliftfix' in passes: repair.spawn_lift(m, c, fix=True)
    if 'spawndropfix' in passes: repair.spawn_drop(m, c, fix=True)
    if 'compat' in passes or any(p in passes for p in csgocompat.PASSES): csgocompat.run(m, c, passes)   # lightio after relight
    if 'propshadows' in passes:
        if os.path.exists(vmfp):
            import propshadows
            propshadows.run(m, c, vmfp)                           # VMF No Shadows (1) back where the importer wrote 2
        else: c.todo.append('propshadows: no VMF at <root>/source1/maps/%s.vmf' % addon)
    if 'smoke' in passes: smokestack.run(m, c, vmfp)
    if 'momentum' in passes:
        momentum.run(m, c)
        if getattr(c, 'momentum', None):
            jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = open(jp, encoding='utf-8').read() if os.path.exists(jp) else stage_c.gen_script.build(addon, c.script)
            c.write('maps/scripts/%s_io.js' % addon, jsapi.ensure_imports(momentum.patch_script(js, c.momentum)))
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
                o = m.origin(spawn)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
                c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'nullparams' in passes: repair.null_params(m, c)
    if 'trigmat' in passes: repair.trigger_materials(m, c)
    if 'toolpaths' in passes: repair.tool_paths(m, c)
    if 'trigsplit' in passes: repair.split_triggers(m, c)
    if 'fire' in passes: firefx.run(m, c)
    if 'particles' in passes: particles.run(m, c)
    if 'culled' in passes and os.path.exists(vmfp): repair.culled_faces(m, c, vmfp)
    if 'displaybrush' in passes: repair.display_brushes(m, c)
    if 'splitfaces' in passes: splitfaces.run(m, c)
    if 'origindup' in passes and os.path.exists(vmfp): repair.origin_duplicates(m, c, vmfp, delete=True)
    if any(p in passes for p in ('waterprobe', 'water', 'probefill', 'probedetail')): waterprobe.run(m, c)
    if 'skyshell' in passes:
        import skysplit
        n = skysplit.moondome_to_skybox(m)
        c.log.append('skyshell: %d moondome sky shells -> toolsskybox (areas under them baked black: the sun only bakes through toolsskybox)' % n)
    if 'lightcover' in passes:
        import lightcover
        lightcover.run(m, c)
    if 'lights' in passes: lighting.run(m, c)
    if 'alpha' in passes and c.src: assets.fix_alpha(m, c)
    if 'daylight' in passes: daylight.run(m, c)
    if 'probecover' in passes or 'probes' in passes: probecover.run(m, c, fix='probecover' in passes)
    if any(p in passes for p in ('probefix', 'probecover', 'probefill', 'probedetail', 'waterprobe', 'water')): probefix.run(m, c)   # after every pass that adds volumes
    if 'radar' in passes: radar.run(m, c, tex=radar.textures_for(c))
    if 'gravity' in passes:
        gravity.run(m, c)
        if c.gravities:
            jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            if os.path.exists(jp): js = gravity.patch_script(open(jp, encoding='utf-8').read(), c.gravities)
            else: js = stage_c.gen_script.build(addon, c.script, gravities=c.gravities)
            c.write('maps/scripts/%s_io.js' % addon, js)
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
                o = m.origin(spawn)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
                c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'gameui' in passes and gameui.run(m, c):
        jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
        js = open(jp, encoding='utf-8').read() if os.path.exists(jp) else 'import { Instance } from "cs_script/point_script";\n'
        c.write('maps/scripts/%s_io.js' % addon, gameui.patch_script(js, c.gameuis, gravity.THINK_JS))
        if not any(m.name(e) == c.script for e in m.by_class('point_script')):
            spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
            o = m.origin(spawn)
            m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
            c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'spotbeam' in passes:
        import spotbeam
        spotbeam.run(m, c, spotbeam.from_vmf(vmfp) if os.path.exists(vmfp) else spotbeam.kept(m))
    if 'stockmodels' in passes:
        import stockmodels
        stockmodels.run(m, c)
    if 'weaponmodels' in passes:
        import weaponmodels
        weaponmodels.run(m, c)
    if 'playercolor' in passes:
        import playercolor
        playercolor.run(m, c, vmfp)
        if c.colors:
            rel = 'maps/scripts/%s_io.js' % addon; jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = c.files[rel].decode('utf-8') if rel in c.files else open(jp, encoding='utf-8').read() if os.path.exists(jp) else ''
            c.write(rel, playercolor.patch_script(js, c.colors))
    if 'envglobal' in passes:
        import envglobal
        envglobal.run(m, c)
        if c.globals:
            rel = 'maps/scripts/%s_io.js' % addon; jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = c.files[rel].decode('utf-8') if rel in c.files else open(jp, encoding='utf-8').read() if os.path.exists(jp) else ''
            c.write(rel, envglobal.patch_script(js, c.globals))
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
                o = m.origin(spawn)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
    if 'roundend' in passes:
        roundend.run(m, c)
        if c.roundend or c.weaponstrip:
            rel = 'maps/scripts/%s_io.js' % addon; jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
            js = c.files[rel].decode('utf-8') if rel in c.files else open(jp, encoding='utf-8').read() if os.path.exists(jp) else ''
            c.write(rel, roundend.patch_script(js, c))
            if not any(m.name(e) == c.script for e in m.by_class('point_script')):
                spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
                o = m.origin(spawn)
                m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
                c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'physlaunch' in passes and physlaunch.run(m, c):
        jp = os.path.join(c.content, 'maps', 'scripts', addon + '_io.js')
        js = open(jp, encoding='utf-8').read() if os.path.exists(jp) else 'import { Instance } from "cs_script/point_script";\n'
        c.write('maps/scripts/%s_io.js' % addon, physlaunch.patch_script(js, c.launch))
        if not any(m.name(e) == c.script for e in m.by_class('point_script')):
            spawn = (m.by_class('info_player_counterterrorist') + m.by_class('info_player_terrorist') + m.entities())[0]
            o = m.origin(spawn)
            m.new_entity('point_script', [o[0], o[1], o[2] + 64], {'targetname': c.script, 'cs_script': 'maps/scripts/%s_io.vjs' % addon})
            c.log.append('added point_script %s (maps/scripts/%s_io.js)' % (c.script, addon))
    if 'navseed' in passes:                                      # opt-in, never a stage C default: after spawnliftfix / spawndropfix moved spawns
        import navseed
        navseed.run(m, c, apply=True)
    if 'droppedio' in passes and os.path.exists(vmfp): droppedio.run(m, c, vmfp)   # last, so it sees what our steps converted
    c.log.append('pruned %d orphaned elements' % m.prune())
    c.write('maps/%s.vmap' % addon, m.dumps())
    lp = os.path.join(c.content, 'maps', addon + '_cleanup_log.txt')
    old = open(lp, encoding='utf-8').read() if os.path.exists(lp) else ''
    c.write('maps/%s_cleanup_log.txt' % addon, old.rstrip() + '\n\nFollow-up pass (%s): %s\n' % (datetime.date.today(), ', '.join(passes)) +
            '\n'.join('- ' + l for l in c.log) + '\n' + '\n'.join('- TO CHECK: ' + t for t in c.todo) + '\n')
    return c

if __name__ == '__main__':
    USAGE = 'usage: stage_d.py <addon> <root> pass[,pass...] [--dry-run]   (passes: this file\'s docstring, tools/README.md)'
    args = [a for a in sys.argv[1:] if a != '--dry-run']; dry = '--dry-run' in sys.argv[1:]
    if len(args) != 3: print(USAGE, file=sys.stderr); sys.exit(2)
    addon, root = args[0], args[1]
    passes = stage_c.names_or_exit(args[2], KNOWN_PASSES, 'stage_d.py', 'pass', USAGE)   # before anything runs or is written
    c = run(addon, root, passes)
    if dry:                                   # report only: what the passes did and which files they would write under <root>/out
        print('\n'.join(['- ' + l for l in c.log] + ['TO CHECK: ' + t for t in c.todo]))
        print('dry run, nothing written: would write %d files under %s (%s)' % (len(c.files) + len(c.game_files), os.path.join(root, 'out', addon),
              ', '.join(sorted(c.files)[:12]) + (' ...' if len(c.files) > 12 else '')))
        sys.exit(0)
    out = os.path.join(root, 'out', addon)
    for rel, data in c.files.items():
        p = os.path.join(out, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
    for rel, data in c.game_files.items():
        p = os.path.join(root, 'out', addon + '_game', rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'wb').write(data)
    print('\n'.join(['- ' + l for l in c.log] + ['TO CHECK: ' + t for t in c.todo]))
