"""mg_monsoon script entities (stage 5): every name in docs/CONTRACT.md. Positions come from layout.py and from what mv_places.py
actually built (W.sites: kit stations, flag poles, mounts, racks, boards, pads, tunnel mouths, platform tops).

Also the bot navigation markup: WALKABLESEED seeds at the bases, flags and roads, NONAV boxes over everything bots do not use
(nav_play_mask: outside the bases, flags, roads, trails, fords and the tunnels; inside them steep slopes, karst and deep river),
so the nav mesh stays small (mg_trenchwarfare's 44k-area nav cost FPS; this map's first compile made 33,661 areas).
tools/check_play.py check 9 estimates the nav from these boxes (`--nav-plan` before a regenerate).
nav_markup(box, prop, name) writes one func_nav_markup with its closed toolsnavattribute box.

Writes out/world_sites.json for tools/check_world.py (platform tops, tunnel floor samples, listed off-ground props, spawn list).
"""
import os, json, math
import numpy as np
import vmaplib, vmesh, vmapgen as G
from vmaplib import ent, polymesh, box_faces
import layout as L
import mv_stock as S
import mv_models as M
import mv_places as PL
import mv_flag_anim as FA

BOOM = 'particles/explosions_fx/explosion_basic.vpcf'
DIRT_FX = 'particles/ambient_fx/impact_dirt.vpcf'
DUST = 'particles/ambient_fx/copter_land_loop_1_dust_low.vpcf'
# (overhaul 4, heli track) the rocket / missile motor: a stock trail (flame core, embers, a lingering smoke ribbon; children
# gas_cannister_trail_smoke / _embers / _smoke_fire), one per pool slot, parented to the projectile prop at its tail; the script
# Starts it at launch and Stops it at the burst (30_heli.js trail()). The same effect the cs2-map-mcp fire.py parents to its rockets.
ROCKET_TRAIL = 'particles/burning_fx/gas_canister_trail.vpcf'
ROCKET_MSL_SLOTS = 4      # the last 4 pool slots carry the missile model (CONFIG.HELI.FX.MSL_SLOTS in 04_cfg_heli2.js)
FX = lambda n: 'models/mv/fx/mv_%s/mv_%s.vmdl' % (n, n)
# models the script may SetModel to (uniforms): add paths to out/cache_models.json (a list) when the player models are copied in
CACHE_DEFAULT = [S.mv('rocket_122'), S.mv('shell_105_dyn')]            # + the crash hulks (mv_models.static('wreck_*'))


# (mv.flag_lost added in the fix pass, 16 Dec: the game track stings it on every lost / neutralised flag; the event already existed)
SND_CALLS = ('mv.cap_us', 'mv.cap_pavn', 'mv.round_prep', 'mv.round_go_us', 'mv.round_go_pavn', 'mv.last_tickets', 'mv.win_us', 'mv.win_pavn', 'mv.flag_lost')

# overhaul 2 (skink52 9: "delete the A and B bomb sites"): the addon template's two func_bomb_target brushes (template bombsites A and B at
# (256, 640) and (768, 640), 512 x 512 x 64 each, in the valley floor south of the bridge) were never in GENERATOR_OWNS_EXAMPLE, so every
# build carried them (and the compile baked bomb damage for them: 53 s). make_map.py drops these classes whatever their group (the user's
# own copies too); the script never used them (mp_give_player_c4 0). check_world fails if any comes back.
DROP_CLASSES = ('func_bomb_target', 'info_bomb_target', 'func_hostage_rescue', 'info_hostage_spawn', 'hostage_entity')

# overhaul 2: helicopter sound emitters for the heli track (contract: mv_heli<N>_snd_<role>, N = the helicopter's tag ct_1 .. t_3, so the
# names read mv_heli_ct_1_snd_rotor). One point_soundevent per role, parented to the hull (parentname = mv_heli_<tag>) at the place
# the sound comes from, startOnSpawn 0; the script fires StartSound / StopSound (and may SetSourceEntity). Guns and rockets have an _a and
# a _b emitter for round-robin (a rapid repeat on one emitter cuts the last shot off). Events per team from the audio track's list.
HELI_SND = {  # role (src/30_heli.js HELI_SND_ROLES): (CT event, T event); docs/HELI_SIM.md "Sound" is the contract
    'rotor': ('mv.heli_uh_rotor_loop', 'mv.heli_mi8_rotor_loop'),
    'cockpit': ('mv.heli_cockpit_loop_us', 'mv.heli_cockpit_loop_ru'),
    'start': ('mv.heli_turbine_start', 'mv.heli_turbine_start'),
    'spool': ('mv.heli_turbine_spool', 'mv.heli_turbine_spool'),
    'lowrpm': ('mv.heli_warn_lowrpm', 'mv.heli_warn_lowrpm'),
    'overtq': ('mv.heli_warn_overtq', 'mv.heli_warn_overtq'),
    'gun_a': ('mv.heli_gun_m230', 'mv.heli_gun_a127'),
    'gun_b': ('mv.heli_gun_m230', 'mv.heli_gun_a127'),
    'gun_c': ('mv.heli_gun_m230', 'mv.heli_gun_a127'),
    'door_a': ('mv.heli_gun_m60_door', 'mv.heli_gun_pk_door'),
    'door_b': ('mv.heli_gun_m60_door', 'mv.heli_gun_pk_door'),
    'door_c': ('mv.heli_gun_m60_door', 'mv.heli_gun_pk_door'),
    'rkt_a': ('mv.heli_rocket', 'mv.heli_rocket'),
    'rkt_b': ('mv.heli_rocket', 'mv.heli_rocket'),
    'msl': ('mv.heli_missile', 'mv.heli_missile'),
    'lock': ('mv.heli_missile_lock', 'mv.heli_missile_lock'),
    # integration pass (overhaul 2): the second launch emitter (a pair fired 0.8 s apart must not cut the first's 3.2 s launch), the
    # seeker growl (missileState 'seek') and the turbine shutdown (engine off / out), from the audio track's optional events
    'msl_b': ('mv.heli_missile', 'mv.heli_missile'),
    'seek': ('mv.heli_missile_seek', 'mv.heli_missile_seek'),
    'stop': ('mv.heli_turbine_stop', 'mv.heli_turbine_stop'),
}


def nav_markup(box, prop='NONAV', name='', group=''):
    """func_nav_markup over box (x0, y0, z0, x1, y1, z1): prop = WALKABLESEED (a seed just above a floor), NONAV, NONAVNONSOLID
    or NONAVSPACE. The closed toolsnavattribute box is its child mesh."""
    kw = dict(targetname=name) if name else {}
    e = ent('func_nav_markup', (0, 0, 0), group=group, navProperty_NavGen=prop, flags='1', **kw)
    v, faces = box_faces(*box, inward=False)
    e.attr('children')[2].append(vmaplib.mesh_node(polymesh(v, faces, [G.NAVATTR] * 6, scale=1.0), group, attach=False))
    return e


def blocked(W, x, y, z, r=17.0, h=80.0):
    """something solid recorded by the placer inside a player-sized box here (keep-out discs do not count)"""
    f = dict(c=(x, y), h=(r, r), a=0.0, z=(z + 2.0, z + h), model='probe')
    seen = set()
    for k in W.PL._keys(f):
        for idx in W.PL.grid.get(k, ()):
            if idx in seen: continue
            seen.add(idx); g = W.PL.items[idx]
            if g['model'].startswith('keepout/'): continue
            if W.PL.overlap(f, g): return True
    return False


STAND_TRIES = [(0, 0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for r in (24, 40, 60, 80, 100, 130, 160)
                          for a in range(0, 360, 30)]


def stand(W, x, y, tries=STAND_TRIES):
    """a clear spot to stand at or near (x, y): -> (x, y, z of the surface). Playtest 1: the props' footprints were the only test, so
    a T spawn stood in a rocket pit's berm clip and four flag D spawns in the temple's terrace walls and stairs. Now a 32 x 32 player
    hull from 1 u over the surface to 74 u (the teleport puts the feet 8 u up) must also miss every solid world mesh and player clip
    (W.hull_hits), nearest spot first."""
    for dx, dy in tries:
        px, py = x + dx, y + dy
        z = max(PL.surf_z(px, py), W.T.surf_z(px, py, pad=16.0))
        if not blocked(W, px, py, z) and float(L.slope(px, py)) < 30.0 and not W.hull_hits(px, py, z + 1.0, z + 82.0, r=17.0): return px, py, z
    print('WARNING no clear standing spot near (%.0f, %.0f)' % (x, y))
    return x, y, PL.surf_z(x, y)


def build(d, group, out, T, clone):
    W = PL.W
    S_ = W.sites
    n = {}
    def E(cls, pos, ang=(0, 0, 0), **kw):
        n[cls] = n.get(cls, 0) + 1
        return ent(cls, pos, ang, group=group, **kw)
    def dyn(name, model, pos, yaw=0.0, solid='0', pitch=0.0, disableshadows='0', **kw):
        # (27 Dec) a weapon model carries prop_data, and CS2 deletes a prop_dynamic with one at the start: the medi-shots on the aid crates were never there (tools/mv_propdata.py)
        return E('prop_dynamic_override' if model.startswith(('weapons/', 'models/weapons/')) else 'prop_dynamic', pos, (pitch, yaw, 0), targetname=name, model=model, solid=solid, disableshadows=disableshadows, rendercolor='255 255 255',
                 skin='default', **kw)
    def snd(name, pos, event, start='0'):
        return E('point_soundevent', pos, targetname=name, soundName=event, startOnSpawn=start, toLocalPlayer='0', stopOnNew='0', saveAndRestore='0')
    def fx(name, pos, effect):
        return E('info_particle_system', pos, targetname=name, effect_name=effect, start_active='0')
    spawn_log = []
    def tele(name, x, y, yaw, tries=STAND_TRIES):
        px, py, z = stand(W, x, y, tries)
        spawn_log.append([name, px, py, z])
        return E('info_teleport_destination', (px, py, z + 8.0), (0, yaw, 0), targetname=name)

    fb = L.firebase(); cp = L.camp()
    apache = json.load(open(os.path.join(os.path.dirname(os.path.abspath(out)), 'apache.json'))) if os.path.exists(os.path.join(os.path.dirname(os.path.abspath(out)), 'apache.json')) else {}
    nose = float(apache.get('nose_yaw', -90.0))
    # ---------------------------------------------------------------- base spawns, kit stations
    for tg, plan in (('ct', fb), ('t', cp)):
        c = plan['rack']
        for k, p in enumerate(plan['spawns']):
            tele('mv_spawn_%s_%d' % (tg, k + 1), p[0], p[1], math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])))
        kx, ky, kz = S_['kit'][tg]
        E('info_target', (kx, ky, kz + 30.0), targetname='mv_kit_' + tg)
    # ---------------------------------------------------------------- flags
    for l, name, c in L.FLAGS:
        px, py, pz, pyaw = S_['flagpole'][l]
        E('info_target', (px, py, pz), targetname='mv_flag_' + l)
        # (26 Dec, skink52: the waving started anew with every step up the pole) the bare pole and the cloth are two props; the script moves the cloth
        # (src/60_conquest.js tickCloths), its one endless sequence is never touched. MV_FLAG_CLOTH=0: one prop with 21 poses, as before
        if os.environ.get('MV_FLAG_CLOTH', '1') != '0' and all(os.path.exists(os.path.join(os.path.abspath(out), 'models/mv/flag_pole/flag_pole_%s.vmdl' % q)) for q in ('mast', 'cloth')):
            dyn('mv_flagpole_' + l, 'models/mv/flag_pole/flag_pole_mast.vmdl', (px, py, pz), pyaw, solid='6')
            dyn('mv_flagcloth_' + l, 'models/mv/flag_pole/flag_pole_cloth.vmdl', (px, py, pz + FA.CLOTH_Z - FA.TRAVEL), pyaw, IdleAnim='fly', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING')
        else:
            print('flag %s: one prop with 21 poses (MV_FLAG_CLOTH=0, or no flag_pole_mast / _cloth: mv_flag_anim.py)' % l)
            dyn('mv_flagpole_' + l, S.mv('flag_pole'), (px, py, pz), pyaw, solid='6', IdleAnim='flag_00', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING')
        snd('mv_flag_snd_' + l, (px, py, pz + 120.0), 'mv.capture')
        for k, p in enumerate(L.flag_spawns(l)):
            tele('mv_flagspawn_%s_%d' % (l, k + 1), p[0], p[1], math.degrees(math.atan2(c[1] - p[1], c[0] - p[0])) + 180.0)
        if l in S_['kit']:
            kx, ky, kz = S_['kit'][l]
            E('info_target', (kx, ky, kz + 24.0), targetname='mv_kit_' + l)
    # ---------------------------------------------------------------- helicopters on their pads
    # the guns of the airframes as parts the script turns (tools/heli_guns.py; the numbers are src/09_cfg_guns.js PART.PIVOT). No model: no part
    def gun_part(tg, i, model, pad, yaw, piv, rest):
        if not M.have(model): return print('no %s: the gun stays in the hull (heli_guns.py split)' % model)
        gx, gy = PL.local(pad[0], pad[1], yaw, piv[0], piv[1]); dyn('mv_dgun_%s_%d' % (tg, i), model, (gx, gy, pad[2] + piv[2]), yaw + rest)
    for tg, plan in (('ct', fb), ('t', cp)):
        yaw = plan['pad_yaw']
        for k, (px, py, pz) in enumerate(S_['pads'][tg]):
            i = k + 1
            E('info_target', (px, py, pz), (0, yaw, 0), targetname='mv_pad_%s_%d' % (tg, i))
            wreck = M.static('wreck_' + tg); wyaw = 90.0 if M.is_ext(wreck) else 0.0
            if tg == 'ct':
                dyn('mv_heli_ct_%d' % i, S.APACHE['model'], (px, py, pz), yaw + nose, solid='6', IdleAnim=apache.get('default_anim', 'idle'), IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING')
                gun_part(tg, i, 'models/vehicles/apache/apache_chingun.vmdl', (px, py, pz), yaw, (100.0, 1.5, 40.0), 0.0)
                dyn('mv_wreck_ct_%d' % i, wreck, (-600.0 + 700.0 * k, 600.0, L.PARK_Z), wyaw, solid='6')
            else:
                h = M.pick(M.HELI_ON_PAD['t'][k])                 # body + the two rotor props on their hubs (model table)
                dyn('mv_heli_t_%d' % i, h['body'], (px, py, pz), yaw, solid='6')
                mx, my = PL.local(px, py, yaw, h['hub'][0], h['hub'][1])
                dyn('mv_rotor_t_%d' % i, h['rotor'], (mx, my, pz + h['hub'][2]), yaw + 25.0 * k)
                tx, ty = PL.local(px, py, yaw, h['tail_hub'][0], h['tail_hub'][1])
                dyn('mv_tail_t_%d' % i, h['tail'], (tx, ty, pz + h['tail_hub'][2]), yaw)
                if '/ext/' in h['body']: gun_part(tg, i, 'models/mv/ext/hip/hip_doorgun.vmdl', (px, py, pz), yaw, (118.7, 46.5, 61.5), 90.0)
                dyn('mv_wreck_t_%d' % i, wreck, (-600.0 + 700.0 * k, 1400.0, L.PARK_Z), wyaw, solid='6')
            for nm, ev in (('eng', 'mv.heli_rotor'), ('gun', 'mv.heli_gun'), ('gun2', 'mv.heli_gun'), ('rkt', 'mv.rocket_launch')):
                snd('mv_heli_%s_%s_%d' % (nm, tg, i), (px, py, pz + 120.0), ev)
            # overhaul 2: the helicopter sound states (docs/HELI_SIM.md "Sound"): ONE emitter set per side, mv_heli_<t|ct>_snd_<role>, at
            # the side's first pad; a side has one live helicopter and the script binds the set to it with SetSourceEntity at load.
            # PT9 issue 7: pad 2 holds the second helicopter (CONFIG.HELI.SECOND, own tickets below 200), live beside the first: it gets
            # its own set mv_heli_<t|ct>_2_snd_<role> (heliSoundLoad's per-pad name), so it never takes the first one's emitters
            if k == 0 or (k == 1 and getattr(L, 'PT9_PADS', False)):
                for role, (ev_ct, ev_t) in HELI_SND.items():
                    E('point_soundevent', (px, py, pz + 120.0), targetname=('mv_heli_%s_snd_%s' % (tg, role)) if k == 0 else ('mv_heli_%s_%d_snd_%s' % (tg, i, role)), soundName=ev_ct if tg == 'ct' else ev_t,
                      startOnSpawn='0', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0')
            fx('mv_heli_smoke_%s_%d' % (tg, i), (px, py, pz + 150.0), PL.SMOKE_DARK)
            fx('mv_heli_dust_%s_%d' % (tg, i), (px, py, pz + 4.0), DUST)
    # ---------------------------------------------------------------- batteries: carriage, elevating part, racks, sight seats, board (set dressing)
    # (overhaul 4 integration: T (-50, 65) stood in the launcher's collision; now behind it. A hull at (-88, 4) touches the berm, so
    # stand() moves the seat in to about (-70, 19): inside the launcher's bounds box, clear of its collision (check_play 10 tests the
    # gun seats with a player hull; check_world 4 lists them))
    GUNSEAT_OFF = {'ct': (-30.0, 112.0),      # 23 Dec: was (-40, 95), up to 5 u inside the M102 when it turned; clear of it at every aim of ARTY.ARC
                    't': (-88.0, 4.0)}
    for tg, kind, ev in (('ct', 'howitzer', 'mv.howitzer_fire'), ('t', 'rocket', 'mv.rocket_fire')):
        g = M.pick(kind); tr = g['trunnion']; rest = g['rest_pitch']
        for k, (gx, gy, gz_, yaw) in enumerate(S_['guns'][tg]):
            i = k + 1
            dyn('mv_gun_%s_%d' % (tg, i), g['carriage'], (gx, gy, gz_), yaw, solid='6')
            tx, ty = PL.local(gx, gy, yaw, tr[0], tr[1])
            dyn('mv_tube_%s_%d' % (tg, i), g['tube'], (tx, ty, gz_ + tr[2]), yaw, pitch=rest)
            if 'round' in g: dyn('mv_round_t_%d' % i, g['round'], (tx, ty, gz_ + tr[2] + g['round_up']), yaw, pitch=rest)
            snd('mv_gun_snd_%s_%d' % (tg, i), (gx, gy, gz_ + 60.0), ev)
            mz = tr[0] + g['muzzle']
            fx('mv_gun_fx_%s_%d' % (tg, i), (gx + mz * math.cos(math.radians(yaw)), gy + mz * math.sin(math.radians(yaw)), gz_ + tr[2] + 14.0), DIRT_FX)
            rx, ry, rz = S_['racks'][tg][k]
            E('info_target', (rx, ry, rz + 30.0), targetname='mv_rack_%s_%d' % (tg, i))
            # overhaul 4: the gun's sight seat beside the breech (src/00_config.js ARTY.SEAT_OFF is the script's fallback: keep in step)
            so = GUNSEAT_OFF[tg]; sx_, sy_ = PL.local(gx, gy, yaw, so[0], so[1])
            tele('mv_gunseat_%s_%d' % (tg, i), sx_, sy_, yaw, tries=[t for t in STAND_TRIES if math.hypot(*t) <= 40.0])      # (playtest 9b: 24: launcher 2's stood in the spawn net's pole)
        b = S_['board'][tg]
        E('info_target', (b['pos'][0], b['pos'][1], b['pos'][2] + 40.0), (0, b['yaw'], 0), targetname='mv_board_' + tg)
        for k in range(len(S_['guns'][tg])):
            s = b['seats'][k]
            tele('mv_boardseat_%s_%d' % (tg, k + 1), s[0], s[1], math.degrees(math.atan2(b['pos'][1] - s[1], b['pos'][0] - s[0])))
    # ---------------------------------------------------------------- mounted guns
    for k, m in enumerate(S_['mounts']):
        i = k + 1; x, y, z = m['pos']
        dyn('mv_mount_%d' % i, M.pick(m['kind'])['gun'], (x, y, z), m['yaw'])
        tele('mv_mountseat_%d' % i, m['seat'][0], m['seat'][1], m['yaw'], tries=[t for t in STAND_TRIES if math.hypot(*t) <= 40.0])   # the gunner stays behind his gun
        snd('mv_mount_snd_%d' % i, (x, y, z + 10.0), 'mv.mount_gun')
        E('info_target', (x, y, z + 20.0), (0, m['yaw'], 0), targetname='mv_mountinfo_%d' % i, message='%s:%s' % (m['kind'], m['team']))
    json.dump([dict(n=k + 1, kind=m['kind'], team=m['team'], x=round(m['pos'][0], 1), y=round(m['pos'][1], 1), z=round(m['pos'][2], 1), yaw=round(m['yaw'] % 360.0, 1))
               for k, m in enumerate(S_['mounts'])], open(os.path.join(os.path.dirname(os.path.abspath(out)), 'mounts.json'), 'w'), indent=1)
    # ---------------------------------------------------------------- pools, parked at PARK_Z
    pz = L.PARK_Z
    for k in range(16):
        p = (-700.0 + 90.0 * k, -400.0, pz)
        fx('mv_boom_fx_%d' % (k + 1), p, BOOM); fx('mv_dirt_fx_%d' % (k + 1), (p[0], p[1] + 30, pz), DIRT_FX)
        snd('mv_boom_snd_%d' % (k + 1), (p[0], p[1] + 60, pz), 'mv.shell_impact'); snd('mv_whistle_snd_%d' % (k + 1), (p[0], p[1] + 90, pz), 'mv.shell_whistle')
        E('env_shake', (p[0], p[1] + 120, pz), targetname='mv_shake_%d' % (k + 1), amplitude='7', radius='1000', duration='1.3', frequency='40', spawnflags='0')
        dyn('mv_rocket_%d' % (k + 1), FX('missile' if k >= 16 - ROCKET_MSL_SLOTS else 'rocket'), (p[0], p[1] + 200, pz))
        E('info_particle_system', (p[0] - 26.0, p[1] + 200, pz), (0, 180, 0), targetname='mv_rocket_fx_%d' % (k + 1), effect_name=ROCKET_TRAIL,
          start_active='0', parentname='mv_rocket_%d' % (k + 1))   # at the tail (the models' nose is +x, 46 / 64 u long), facing aft
    for k in range(24): dyn('mv_tracer_%d' % (k + 1), FX('tracer'), (-700.0 + 60.0 * k, 0.0, pz))
    for k in range(10): dyn('mv_marker_%d' % (k + 1), FX('mission_ring'), (-700.0 + 260.0 * (k % 5), 300.0 + 300.0 * (k // 5), pz - 400.0))
    for k in range(6): fx('mv_smoke_fx_%d' % (k + 1), (-700.0 + 90.0 * k, -700.0, pz), PL.SMOKESTACK)
    for k in range(12): dyn('mv_pip_%d' % (k + 1), FX('gunpip'), (-700.0 + 150.0 * k, -900.0, pz))
    for k in range(12): dyn('mv_shell_%d' % (k + 1), S.mv('shell_105_dyn'), (-700.0 + 60.0 * k, -1100.0, pz))
    # (23 Dec) the helicopter passengers' parachutes (tools/p_chute.py; src/33_chute.js CONFIG.CHUTE.POOL): the canopy and the crack it opens with
    for k in range(10):
        dyn('mv_chute_%d' % (k + 1), S.mv('chute_canopy'), (-700.0 + 260.0 * (k % 5), -3300.0 - 260.0 * (k // 5), pz))
        snd('mv_chute_snd_%d' % (k + 1), (-700.0 + 60.0 * k, -1130.0, pz), 'mv.chute_open')
    # (24 Dec) the SNIPER's recon run (src/36_recon.js CONFIG.RECON): the radar's own entity as the marks (red, the hostage's man; team_filter 3 = everybody but observers, until
    # the script shows one to a side), an aircraft a side (tools/p_recon.py) with its engine; and one health box, never seen, that puts the model in the map
    for k in range(40): E('radar_element', (-700.0 + 40.0 * k, -3900.0, pz), targetname='mv_radar_%d' % (k + 1), element_type='2', element_color='5', team_filter='3')      # (review: 3 = no observers; 4 left them on the spectators' radar for good, the script can only hide them from the sides)
    for k in range(2):
        dyn('mv_recon_%d' % (k + 1), S.mv('recon_plane'), (-700.0 + 600.0 * k, -4300.0, pz))
        snd('mv_recon_snd_%d' % (k + 1), (-700.0 + 60.0 * k, -1160.0, pz), 'mv.recon_plane')
    dyn('mv_medbox_model', S.mv('med_box'), (-640.0, -1190.0, pz), disableshadows='1')
    # (30 Dec 2026) and one of each side's ammunition crate (src/28_crate.js spawns them): the crates that lie about are baked into the world, which keeps no model loaded, so on a server players saw ERROR
    for t_, m_ in ((2, 'models/mv/ext/nva_ammo_case/nva_ammo_case.vmdl'), (3, S.mv('ammo_crate'))):
        E('prop_dynamic_override', (-640.0 + 60.0 * (t_ - 1), -1190.0, pz), targetname='mv_crate_model_%d' % t_, model=m_, solid='0', disableshadows='1', rendercolor='255 255 255', skin='default')
    import mv_combatfx                                    # combat effects (src/45_combatfx.js): pools of their own, each optional for the script
    mv_combatfx.pools(E, dyn, snd, fx, pz, os.path.abspath(out))
    cj = os.path.join(os.path.dirname(os.path.abspath(out)), 'cache_models.json')
    cache = [M.static('wreck_t'), M.static('wreck_ct')] + list(CACHE_DEFAULT) + (json.load(open(cj)) if os.path.exists(cj) else [])
    # perf A9 (PERF_REPORT 21 Dec 2026): the precache holders are never meant to be seen (parked at PARK_Z; the script only reads their
    # model name, src/20_players.js loadUniforms). They cast no sun shadow (17 GMod bodies, ~176 k LOD0 triangles, were redrawn whenever a
    # cascade covered them) and are not drawn (kRenderNone: CS2's RenderMode_t name for Don't Render, cs2-gotchas "rendermode numbers";
    # renderamt 0 as well). The model is still precached from its model key. The pool props (rockets, shells, tracers...) are untouched:
    # the script shows them. MV_CACHE_HIDE=0: drawn and casting as before
    hide = dict(disableshadows='1', rendermode='kRenderNone', renderamt='0') if os.environ.get('MV_CACHE_HIDE', '1') != '0' else {}
    for k, m in enumerate(dict.fromkeys(cache)):
        dyn('mv_cache_%d' % (k + 1), m, (-700.0 + 120.0 * (k % 12), -1500.0 - 120.0 * (k // 12), pz), **hide)
    # ---------------------------------------------------------------- aid stations (overhaul 2): the marker on the crate lid and the USE spot
    aid = {}
    for l, a_ in sorted(S_.get('aid', {}).items()):
        x, y, z = a_['pos']
        # the two medi-shots lie 22 u apart on the crate's raised top (x -26..22, y -22..10; check_world 3: 6 u apart they interpenetrated)
        dyn('mv_aid_' + l, PL.AID_MARK, (*PL.local(x, y, a_['yaw'], 8.6, -11.0), z + 1.5), a_['yaw'] + 90.0)
        dyn('', PL.AID_MARK, (*PL.local(x, y, a_['yaw'], 9.0, 2.0), z + 1.5), a_['yaw'] + 120.0)
        px_, py_, pz_ = a_['prompt']
        E('info_target', (px_, py_, pz_ + 8.0), (0, (a_['yaw'] + 180.0) % 360.0, 0), targetname='mv_aid_%s_use' % l)
        aid[l] = dict(pos=[round(x, 1), round(y, 1), round(z, 1)], yaw=round(a_['yaw'] % 360.0, 1), prompt=[round(px_, 1), round(py_, 1), round(pz_, 1)], r=80.0)
    json.dump(aid, open(os.path.join(os.path.dirname(os.path.abspath(out)), 'aid.json'), 'w'), indent=1)
    # ---------------------------------------------------------------- playtest 10: what moves. The base flags (each side's own colours, always up, the same
    # flying loop as the capture flags) and the pull rope at the checkpoint's barrier (mv_rope_anim.py: it sways, and swings when somebody brushes past)
    for tg, (x, y, z, yaw) in sorted(S_.get('baseflag', {}).items()):
        E('prop_dynamic', (x, y, z), (0, yaw, 0), targetname='mv_baseflag_' + tg, model=S.mv('flag_pole'), solid='6', disableshadows='0', rendercolor='255 255 255', skin=tg, IdleAnim='flag_20', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING')
    ropes = []
    for (x, y, z, yaw) in S_.get('ropes', []):
        if not os.path.exists(os.path.join(os.path.abspath(out), *S.mv('checkpoint_rope').split('/'))): print('WARNING no checkpoint_rope model: run mv_rope_anim.py (the barrier has no pull rope)'); break
        nm = 'mv_rope_%d' % (len(ropes) + 1); a = math.radians(yaw)
        dyn(nm, S.mv('checkpoint_rope'), (x, y, z), yaw, IdleAnim='idle', IdleAnimationLoopMode='ANIM_LOOP_MODE_LOOPING', fademindist='1400', fademaxdist='1700', disableshadows='1')
        ropes.append(dict(n=nm, x=round(x + math.sin(a) * 6.2, 1), y=round(y - math.cos(a) * 6.2, 1), z0=round(z + 74.0, 1), z1=round(z + 165.0, 1), yaw=round(yaw % 360.0, 1)))
    # the barbed wire (mv_perimeter.ct_wire): the script slows and cuts whoever is in it (src/47_wire.js); [x, y, ground z] along each run
    json.dump(dict(runs=S_.get('wire', []), half=26.0, h=78.0, ropes=ropes), open(os.path.join(os.path.dirname(os.path.abspath(out)), 'wire.json'), 'w'))
    snd('mv_ambience', (0.0, 0.0, L.LOBBY_Z + 200.0), 'mv.amb.valley', start='1')
    # overhaul 1: the team calls (tools/sounds.py). Flat stingers (no fall-off), so the emitters sit in the lobby with the ambience;
    # 60_conquest fires StartSound on them (targetname mv_snd_<event without 'mv.'>)
    for k, ev_ in enumerate(SND_CALLS):
        snd('mv_snd_' + ev_[3:].replace('.', '_'), (-300.0 + 60.0 * k, 300.0, L.LOBBY_Z + 200.0), ev_)
    for k, (x, y, z) in enumerate(S_['tunnels']):
        n['info_teleport_destination'] = n.get('info_teleport_destination', 0) + 1
        ent('info_teleport_destination', (x, y, z + 8.0), group=group, targetname='mv_tunnel_%d' % (k + 1))
    # ---------------------------------------------------------------- navigation
    seeds = 0
    for (x, y) in S_['seeds']:
        x, y, z = stand(W, x, y)
        nav_markup((x - 40, y - 40, z + 2, x + 40, y + 40, z + 34), 'WALKABLESEED', 'mv_nav_seed_%d' % (seeds + 1), group); seeds += 1
    for (x, y, z) in S_.get('plat_seed', []):
        nav_markup((x - 40, y - 40, z + 2, x + 40, y + 40, z + 34), 'WALKABLESEED', 'mv_nav_seed_%d' % (seeds + 1), group); seeds += 1
    for (x, y, z) in S_['tunnels'][:1]:
        nav_markup((x - 24, y - 24, z + 2, x + 24, y + 24, z + 34), 'WALKABLESEED', 'mv_nav_seed_%d' % (seeds + 1), group); seeds += 1
    for b in can_rows(W): W.sites.setdefault('nav_shut', []).append(b)
    nonav = nonav_boxes(W)
    for k, b in enumerate(nonav): nav_markup(b, 'NONAV', 'mv_nav_no_%d' % (k + 1), group)
    n['func_nav_markup'] = seeds + len(nonav)
    json.dump(dict(surfaces=S_['surfaces'], exceptions=W.exc, spawns=spawn_log, nonav=[list(map(float, b)) for b in nonav],
                   tunnel=dict(samples=np.concatenate([t_['samples'] for t_ in PL.tunnel_plans()]).tolist(), floor=np.concatenate([t_['floor'] for t_ in PL.tunnel_plans()]).tolist(),
                               chamber=list(L.TUNNEL_CHAMBER) + [L.TUNNEL_CHAMBER_R, PL.tunnel_plan(0)['f_ch']]),
                   aid=S_.get('aid', {}),
                   mounts=len(S_['mounts']), karst=[dict(x=k['x'], y=k['y'], r=k['r'], top=k['top']) for k in W.karst], waypoints=S_.get('waypoints', []),
                   landing=S_.get('landing', []), interiors=S_.get('interiors', []), nav_shut=[list(b) for b in S_.get('nav_shut', [])], weirs=__import__('mv_terrain').MOAT_STATS.get('weir_quads', []),
                   vis_blockers=S_.get('vis_blockers', []), cover=S_.get('cover', []), foot=[list(p) for p in getattr(L, 'FOOT', [])]),
              open(os.path.join(os.path.dirname(os.path.abspath(out)), 'world_sites.json'), 'w'))
    print('entities:', ', '.join('%s %d' % kv for kv in sorted(n.items())), '| mounts %d, nav seeds %d, NONAV boxes %d' % (len(S_['mounts']), seeds, len(nonav)))


NAV_MARGIN = 64.0           # nav kept this far beyond a road's / trail's own half width (pass 4: 160 -> 64; overhaul 6 W2 tried 40: NONAV cells then cover road edges)
NAV_CELL = 128.0
# pass 3 review (bot nav cost): the first compile made 33,661 nav areas ("Compute Approach areas" 26 min; mg_trenchwarfare lost FPS
# with bots at 44k). Nav is kept only where bots fight and walk: the bases, the five flags and their surroundings, every road and
# trail, two fords and the gully approach from the firebase to the temple's river stair (the CT walking route to D), the farm and
# the tunnels. Everything else (outer valley sides, karst, the marsh, the jungle between the routes, deep river) is NONAV.
# pass 4 review: the compile made 15,033 areas with these at ct_base +100, t_base +150, flag 820, flag_a 650, margin 160. Cut toward
# ~12,000 (check_play --nav-plan on the pass 3 map: 115,469 -> ~91,000 cells): the CT disc ends 40 u past the wire, the T disc 50 u
# inside its plateau edge (its pads, AA pits and hooches are all within r 1000), the flag discs 600 u (capture radius 350, flag spawns
# at 230, cover counted to 600), road margins 64 u. Every station stays on the nav and both bases still route to every flag (check 9).
# overhaul 6 integration (critic C3: ~15,571 areas on the W7 map, target 15,000): flag discs 600 -> 550 (capture radius 350, flag
# spawns at 230; the 13 cover distances are measured on the ground, not the nav) and the bridge box 560 -> 380 u either side of the deck
# (the bridge heads' spawns, the M2 and the bunker stay inside it); check_play 9 / 1b measure the result
NAV_ZONES = dict(ct_base=L.CT_PLATEAU_R - 70.0, t_base=L.T_PLATEAU_R - 80.0, flag=550.0, flag_a=550.0,      # (integration: t_base R - 50 -> R - 80)
                 farm=400.0, c123=400.0, portal=380.0,       # (integration: farm / c123 450 -> 400, portal 420 -> 380)
                 waypoint=160.0, seed=160.0)


def nav_corridors():
    """(polyline, half width) of every walking route bots need beyond the roads: the fords and the CT approach to the temple"""
    ry = lambda x: float(L.river_y(x))
    t = L.TEMPLE
    return [
        # ford west: the camp - river trail on the north bank to the paddies (T's way to flag A)
        ([(-2600.0, ry(-2600.0) + 420.0), (-2650.0, ry(-2650.0)), (-2700.0, ry(-2700.0) + L.PADDY_YR1 - 40.0)], 230.0),
        # out of the firebase gate, down its north-west flank and the gully floodplain, across the river at x 2100-2400 to the temple's
        # west stair (CT's walking route to flag D, check_play 1b; the hill north of the gate is too steep)
        ([(3240.0, -2504.0), (2872.0, -2472.0), (2664.0, -2152.0), (2664.0, -920.0), (2424.0, -200.0), (2136.0, 88.0), (2056.0, 456.0), (2104.0, 840.0),
          (t[0] - L.TEMPLE_R, t[1])], 230.0),                 # overhaul 5: ends on the cruciform landing (2040, 1000), outside the C2 west gallery
        # pass 3: the branch across the river to the temple's ghat (the flights down from the south stair)
        ([(2424.0, -200.0), (2330.0, 300.0), (t[0] - 200.0, float(L.river_y(t[0])) + 110.0), (t[0], float(L.river_y(t[0])) + 110.0)], 200.0),
    ]


def nav_play_mask(CX, CY, sites=None):
    """True where bots keep nav (see NAV_ZONES / nav_corridors)"""
    m = np.zeros(CX.shape, bool)
    d = lambda p: np.hypot(CX - p[0], CY - p[1])
    m |= d(L.CT_BASE) < NAV_ZONES['ct_base']
    m |= d(L.T_BASE) < NAV_ZONES['t_base']
    for l, _, c in L.FLAGS:
        if l == 'a': continue
        m |= d(c) < (600.0 if l == 'd' else NAV_ZONES['flag'])        # (integration) D keeps 600: its court spawns stand 560-730 u out
    fa = L.FLAGS[0][2]
    m |= d(fa) < NAV_ZONES['flag_a']
    yr = CY - L.river_y(CX)                                    # the whole paddy field (flag A) and the north-bank paddies
    m |= (CX > L.PADDY_X0 - 150.0) & (CX < L.PADDY_X1 + 150.0) & (yr > L.PADDY_YR0 - 150.0) & (yr < L.PADDY_YR1 + 120.0)
    m |= (CX > L.PADDY2_X0 - 120.0) & (CX < L.PADDY2_X1 + 120.0) & (yr > L.PADDY2_YR0 - 120.0) & (yr < L.PADDY2_YR1 + 120.0)
    m |= d(L.FARM) < NAV_ZONES['farm']
    m |= d(L.C123[:2]) < NAV_ZONES['c123']
    m |= (np.abs(CX - L.BRIDGE_X) < 380.0) & (np.abs(CY - L.BRIDGE_Y) < L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + 420.0)
    for p in L.TUNNEL_PORTALS: m |= d(p) < NAV_ZONES['portal']
    for hw, pts in L.ROADS:
        dd, _ = L.seg_dist(CX, CY, pts); m |= dd < hw + NAV_MARGIN
    for pts, hw in nav_corridors():
        dd, _ = L.seg_dist(CX, CY, pts); m |= dd < hw
    for (nm, x, y, z) in (sites or {}).get('waypoints', []):
        if 'waterfall' not in nm: m |= d((x, y)) < NAV_ZONES['waypoint']
    for (x, y) in (sites or {}).get('seeds', []): m |= d((x, y)) < NAV_ZONES['seed']
    # (overhaul 3 fix pass) every walk-in hut / bunker keeps the nav over its room: a disc of its half diagonal + 3/4 of a nav cell, so
    # every 128-u cell that overlaps the room has its centre inside (mv_places records them as it places them)
    for (x, y, r) in (sites or {}).get('interiors', []): m |= d((x, y)) < r + 0.75 * NAV_CELL
    # (playtest 9 integration) every emplaced gun's seat and the cells round it: two guns moved out of the zones above and no bot could reach them
    ms = (sites or {}).get('mounts', [])
    for q in (ms if isinstance(ms, list) else []):
        if q.get('seat') is not None: m |= d(q['seat'][:2]) < 220.0
    return m


def tunnel_roof(cell=NAV_CELL):
    """{(i, j) of the nonav grid: highest tunnel ceiling (or open cut) z inside that cell}"""
    X0, Y0 = -L.MAP_X - 256.0, -L.MAP_Y - 256.0
    out = {}
    for t in PL.tunnel_plans():                    # overhaul 2: every tunnel system
        gx, gy, occ, CZ = t['gx'], t['gy'], t['occ'], t['CZ']
        for i, j in zip(*np.nonzero(occ)):
            cz = float(CZ[i:i + 2, j:j + 2].max()) + (400.0 if t['open'][i, j] else 0.0)
            k = (int((gx[i] + 8.0 - X0) // cell), int((gy[j] + 8.0 - Y0) // cell))
            out[k] = max(out.get(k, -1e9), cz)
    return out


def _xy(o):
    """every (x, y) in nested sites data: the first two numbers of each innermost list or tuple"""
    if isinstance(o, dict): o = list(o.values())
    if not isinstance(o, (list, tuple, np.ndarray)): return
    n = [float(v) for v in o if isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)]; deep = [v for v in o if isinstance(v, (dict, list, tuple, np.ndarray))]
    if len(n) >= 2 and not deep: yield n[0], n[1]
    for v in deep: yield from _xy(v)


def nav_clutter(CX, CY, cell, sites=None):
    """True for the nav grid cells listed in tools/data/nav_clutter.json (made for one cell size: another size or no file = none), without the
    cells that hold a station, a base spawn, a room or a walk-on surface of THIS map (the list was made for the map of 23 Dec 14:29; guns and
    stations have moved since). D:/work/monsoon_nav/REPORT.md, docs/NAV_TEST.md"""
    m = np.zeros(CX.shape, bool)
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'nav_clutter.json')
    if os.environ.get('MV_NAV_CLUTTER', '1') == '0' or not os.path.exists(p): return m
    d = json.load(open(p))
    if d['cell'] != cell: return m
    for (x, y) in d['cells']: m |= (np.abs(CX - x) < 1.0) & (np.abs(CY - y) < 1.0)
    st = sites or {}
    near = [q for k, v in st.items() if k in ('mounts', 'aid', 'board', 'kit', 'racks', 'landing', 'guns', 'pads', 'fires', 'flagpole', 'seeds', 'waypoints') for q in _xy(v)]
    near += [q for b in (L.firebase(), L.camp()) for k in ('spawns', 'guns', 'rockets', 'aa', 'quad50', 'm2', 'pads') for q in _xy([b.get(k) or ()])]
    for (x, y) in near: m &= ~(np.maximum(np.abs(CX - x), np.abs(CY - y)) < cell * 0.5 + 48.0)
    for (x, y, r) in st.get('interiors', []): m &= ~(np.hypot(CX - x, CY - y) < r + 0.75 * cell)
    for (x0, y0, x1, y1, z) in st.get('surfaces', []): m &= ~((CX + cell / 2 > x0) & (CX - cell / 2 < x1) & (CY + cell / 2 > y0) & (CY - cell / 2 < y1))
    return m


def can_rows(W):
    """(25 Dec 2026) bots stuck at the row of jerry cans by the mouth of a US bunker (3640 -2055): the cans are solid, under step height for the nav's cells and lean on the
    bunker's wing. One NONAV box over every group of three or more in the US base, 8 u wider than the cans: -> [box]"""
    if os.environ.get('MV_CAN_ROWS', '1') == '0': return []
    C = [f for f in W.PL.items if any(k in f.get('model', '') for k in ('/vg_can.', '/jerry_can.')) and math.hypot(f['c'][0] - L.CT_BASE[0], f['c'][1] - L.CT_BASE[1]) < 1700.0]
    out = []; left = list(range(len(C)))
    while left:
        g = [left.pop(0)]
        for i in g:
            for j in [j for j in left if math.hypot(C[i]['c'][0] - C[j]['c'][0], C[i]['c'][1] - C[j]['c'][1]) < 26.0]: g.append(j); left.remove(j)
        if len(g) < 3: continue
        r = [max(C[i]['h']) + 8.0 for i in g]
        out.append((min(C[i]['c'][0] - q for i, q in zip(g, r)), min(C[i]['c'][1] - q for i, q in zip(g, r)), min(C[i]['z'][0] for i in g) - 24.0,
                    max(C[i]['c'][0] + q for i, q in zip(g, r)), max(C[i]['c'][1] + q for i, q in zip(g, r)), max(C[i]['z'][1] for i in g) + 70.0))
    print('  no nav over %d rows of jerry cans in the US base: %s' % (len(out), [tuple(round(v) for v in b) for b in out]))
    return out


def nonav_boxes(W, cell=NAV_CELL, sites=None):
    """NONAV boxes over every grid cell bots do not need (nav_play_mask), and inside the play zones over cells that are too steep,
    under a karst tower or deep river (the fords and the bridge stay open); merged into rectangles. Over the tunnels a box starts
    above the gallery roof, so the galleries keep their nav; a cell where the gallery is open to the sky (portal cuts) stays open.
    W: the World (its sites: seeds, waypoints) or None with `sites` given (tools/check_play.py's estimate)."""
    if sites is None: sites = W.sites if W is not None else {}
    X0, Y0 = -L.MAP_X - 256.0, -L.MAP_Y - 256.0
    nx = int((2 * L.MAP_X + 512) / cell); ny = int((2 * L.MAP_Y + 512) / cell)
    f = (np.arange(5) + 0.5) / 5 * cell
    ox, oy = np.meshgrid(f, f, indexing='ij')
    X = X0 + np.arange(nx)[:, None, None, None] * cell + ox[None, None]; Y = Y0 + np.arange(ny)[None, :, None, None] * cell + oy[None, None]
    X, Y = np.broadcast_arrays(X, Y)
    Z = L.height(X, Y); SL = L.slope(X, Y)
    CX = X.mean((2, 3)); CY = Y.mean((2, 3))
    steep = (SL > 40.0).mean((2, 3)) > 0.6
    water = (Z < L.WATER_Z - 8.0).mean((2, 3)) > 0.7
    ford = ((CX > 100.0) & (CX < 620.0)) | (np.abs(CX + 2650.0) < 260.0)
    route = np.zeros(CX.shape, bool)              # a route keeps its steep cells (nav generation itself skips what is too steep)
    for pts, hw in nav_corridors():
        dd, _ = L.seg_dist(CX, CY, pts); ford |= dd < hw; route |= dd < hw
    for hw, pts in L.ROADS:
        dd, _ = L.seg_dist(CX, CY, pts); route |= dd < hw + 64.0
    steep &= ~route
    edge = (np.abs(CX) > L.MAP_X) | (np.abs(CY) > L.MAP_Y)
    # overhaul 5 (walled valley): everything beyond the ring wall's inner face is NONAV (the moat, the outer bank: no bot goes there)
    if hasattr(L, 'ring_dist'): edge |= L.ring_dist(CX, CY) > -L.RING_T / 2
    # overhaul 6 W2: and beyond the FOOT line (the freed band behind the rubble and its clip): a cell whose centre is 48 u past the line
    if hasattr(L, 'foot_dist') and (sites or {}).get('vis_blockers'): edge |= L.foot_dist(CX, CY) > 48.0
    karst = L.karst_dist(CX, CY) < -cell * 0.45
    bridge = (np.abs(CX - L.BRIDGE_X) < cell * 0.5 + 110.0) & (np.abs(CY - L.BRIDGE_Y) < L.BRIDGE_LEN / 2 + L.BRIDGE_RAMP + cell * 0.5)
    play = nav_play_mask(CX, CY, sites)
    # playtest 1: the deeper channel made the cells under the bridge "steep", and a steep box rises 260 u over the ground: through the
    # deck (bots lost flag B). The bridge is never steep; the water under it gets the water-only box, whose top (WATER_Z + 30, below)
    # is far under the deck (56). 12 Nov review: before that cap, the river boxes swallowed the deck.
    steep &= ~bridge
    water &= ~ford
    no = ~play | steep | water | edge | karst
    wateronly = water & play & ~(steep | edge | karst)
    zlo = Z.min((2, 3)); zhi = Z.max((2, 3))
    z0c = zlo - 48.0
    zt = zhi + 260.0
    for (kx, ky, kr, kh, ks) in L.KARST:                     # the karst crowns too (bots never get up there)
        zt = np.where(np.hypot(CX - kx, CY - ky) < kr, np.maximum(zt, L.gz(kx, ky) + kh + 320.0), zt)
    # overhaul 5: the wall and gopura bodies (layout.wall_tops). Over a wall the box reaches 64 u over its top (no nav on the coping or
    # a gopura crest); a wall cell that is in play otherwise keeps its ground (gate passages, the wall foot): its box starts 96 u over
    # the cell's highest ground, under a gopura's 224-u passage soffit and over any floor a bot stands on
    WT = np.full(CX.shape, -1e9)
    if hasattr(L, 'wall_tops'):
        for (x0_, y0_, x1_, y1_, ht_, zt_) in L.wall_tops():
            dd, _ = L.seg_dist(CX.ravel(), CY.ravel(), [(x0_, y0_), (x1_, y1_)])
            m_ = (dd <= ht_ + cell * 0.5).reshape(CX.shape)
            WT = np.where(m_, np.maximum(WT, zt_), WT)
    # overhaul 6 W2: the ruins (mv_ruins: foot line walls and mounds, breakers, karst boulders) are walls here too: no nav on their tops
    for b_ in (sites or {}).get('vis_blockers', []):
        if b_.get('kind') == 'disc':
            m_ = np.hypot(CX - b_['c'][0], CY - b_['c'][1]) <= b_['r'] / 0.8 + cell * 0.25
        else:
            dd, _ = L.seg_dist(CX.ravel(), CY.ravel(), [tuple(b_['a']), tuple(b_['b'])]); m_ = (dd <= b_['hw'] + cell * 0.25).reshape(CX.shape)
        WT = np.where(m_, np.maximum(WT, b_['top'] + 140.0), WT)
    # nav size (23 Dec 2026: 28,555 areas): cells the props and walls cut into many small areas and that no road, route, station, flag core,
    # room, bridge or temple court needs (tools/data/nav_clutter.json, cell centres) are NONAV from the ground up. MV_NAV_CLUTTER=0: off
    no |= nav_clutter(CX, CY, cell, sites)
    wall = WT > -1e8
    zt = np.where(wall, np.maximum(zt, WT + 64.0), zt)
    wallonly = wall & ~no
    no = no | wallonly
    # (integration) a walk-on surface in the cell (the naga causeway deck through the B court's east gopura) lifts the start with it:
    # over the deck the box started 6 u over the paving (check_play 9 "NONAV over surface")
    zfl = zhi.copy()
    for (sx0, sy0, sx1, sy1, szt) in (sites or {}).get('surfaces', []):
        ms_ = (CX + cell / 2 > sx0) & (CX - cell / 2 < sx1) & (CY + cell / 2 > sy0) & (CY - cell / 2 < sy1)
        zfl = np.where(ms_, np.maximum(zfl, szt), zfl)
    z0c = np.where(wallonly, zfl + 96.0, z0c)
    # over the tunnels: the box starts above the roof (or the cell stays open where the roof is within 40 u of the ground / cut open)
    tun = np.zeros(no.shape, bool)
    for (i, j), roof in tunnel_roof(cell).items():
        if not (0 <= i < nx and 0 <= j < ny): continue
        tun[i, j] = True
        if roof + 40.0 > zlo[i, j]: no[i, j] = False
        else: z0c[i, j] = max(roof + 12.0, zlo[i, j] - 48.0)
    done = np.zeros(no.shape, bool); out = []
    for i in range(nx):
        for j in range(ny):
            if not no[i, j] or done[i, j]: continue
            kind = (wateronly[i, j], tun[i, j], wallonly[i, j])
            same = lambda a, b: no[a, b] & ~done[a, b] & (wateronly[a, b] == kind[0]) & (tun[a, b] == kind[1]) & (wallonly[a, b] == kind[2])
            j1 = j
            while j1 + 1 < ny and same(i, j1 + 1) and j1 + 1 - j < 15 and not kind[1]: j1 += 1
            i1 = i
            while i1 + 1 < nx and np.all(same(i1 + 1, slice(j, j1 + 1))) and i1 + 1 - i < 15 and not kind[1]: i1 += 1
            done[i:i1 + 1, j:j1 + 1] = True
            ztop = float(zt[i:i1 + 1, j:j1 + 1].max())
            if kind[0]: ztop = L.WATER_Z + 30.0          # river cells: nothing above the water is closed
            out.append((X0 + i * cell, Y0 + j * cell, float(z0c[i:i1 + 1, j:j1 + 1].min()), X0 + (i1 + 1) * cell, Y0 + (j1 + 1) * cell, ztop))
    # openings only a player clip shuts (the temple gallery's windows, mv_temple.c2): the nav generator does not see player clips
    out += [tuple(float(v) for v in b) for b in (sites or {}).get('nav_shut', [])]
    return out
