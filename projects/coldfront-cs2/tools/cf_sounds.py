"""cf_sounds.py: the map's sound events from stock CS2 sounds only (no file of ours): soundevents/soundevents_addon.vsndevts.

  python tools/cf_sounds.py --need <gen out>/sound_events.json --out <addon>/soundevents/soundevents_addon.vsndevts

A first set, so that nothing is silent; to be judged by ear in CS2. Fails when the map or the script asks for an event that is not here, or a
sound is not in the install. '<name>.flat' is the same sound without a place, for StartSound to everybody or one man. Ranges of the script's
events come from src/09_cfg_sound.js. AI-generated (Claude) for skink52."""
import argparse, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/tools/gen', ROOT + '/../../create']
import sndevents as E, ctx
A, W, U = 'ambient/common/', 'weapons/', 'ui/'
# event -> (sound, volume, pitch); range from the script's table
ACT = dict(whistle=(A + 'thunder/thunder_close_02', .5, 1.6), lock=(W + 'c4/c4_beep2', .7, 1.3), siren=('ambient/inferno/siren_01', .5, 1), gsdown=(A + 'thunder/thunder_close_03', .8, .8), tanknear=(A + 'vehicles/tankidle2', .8, .9),
    tankreload=(W + 'm249/m249_boxin', .9, .7), drone=('ambient/cbble/biplane_01', .5, .7), tankfire=(W + 'c4/c4_explode_close_01', .9, 1.35), mgfire=(W + 'm249/m249-1', .8, .85), boom=(W + 'hegrenade/hegrenade_detonate_02', .9, .85),
    bigboom=(W + 'c4/c4_explode1', 1, .9), tankboom=(W + 'c4/c4_explode1', 1, .7), bump=(A + 'materials/metal_shippingcontainer_impact_02', .8, .9), tankstart=(A + 'vehicles/truck_drive1', .7, .8), rocket=(W + 'hegrenade/hegrenade_distant_detonate_01', .9, 1.5),
    missile=(W + 'hegrenade/hegrenade_distant_detonate_02', .9, 1.3), aafire=(W + 'm249/m249-1-distant', .9, .8), g25=(W + 'm249/m249-1-distant', .8, .7), g40=(W + 'flashbang/flashbang_explode1_distant', .8, .8),
    g105=(W + 'c4/c4_explode1', .9, .75), flare=(W + 'molotov/molotov_throw_fire_01', .7, 1), riflefire=(W + 'ak47/ak47_01', .8, 1), smgfire=(W + 'mp5/mp5_01', .8, 1), snipefire=(W + 'ssg08/ssg08_01', .85, 1), pistolfire=(W + 'hkp2000/hkp2000_01', .75, 1), weld=(A + 'energy/weld1', .7, 1))
# which slider of CS2 an event hangs on, as Valve's own weapon sounds do; without it Monsoon's helicopter guns were silent (24 Dec 2026)
MIX = dict.fromkeys(('tankfire', 'riflefire', 'smgfire', 'snipefire', 'pistolfire', 'mgfire', 'aafire', 'g25', 'g40', 'g105', 'rocket', 'missile'), 'Weapons') | dict.fromkeys(('boom', 'bigboom', 'tankboom'), 'Explosions')
FLAT = dict(cap_w=(U + 'armsrace_level_up', .4), cap_e=(U + 'armsrace_level_up_e', .4), draw=(U + 'deathmatch_end', .4), go=(U + 'bonus_alert_start', .5), last=(U + 'counter_beep_done', .5), prep=(U + 'counter_beep', .4),
    win_w=(U + 'armsrace_become_leader_team', .5), win_e=(U + 'armsrace_become_leader_match', .5))
# loops in the world -> (sound, volume, pitch, range)
AMB = dict(canvas=(A + 'wind/office_outside_flag_lp_02', .5, .8, 700), drain=('ambient/anubis/anubis_riverlap', .5, 1.1, 600), drip=(A + 'water/amb_water_drip_01', .5, 1, 400),
    halyard=(A + 'wind/flag_and_rope_loop', .6, 1, 800), mill_wheel=('ambient/anubis/anubis_waterfall_01', .5, .9, 1100), oven=(W + 'molotov/fire_loop_1', .35, .8, 450), phone=('ambient/cache/cache_phone_03', .4, 1, 600),
    radio=('ambient/inferno/inferno_radio_01', .3, .95, 500), river=('ambient/canals/ambience_canals_water_lap_01', .5, .9, 1200), steam=(A + 'gas/steam_loop_01', .4, .9, 700), transformer=(A + 'energy/power_transformer_loop_1', .4, 1, 600),
    vault_drip=(A + 'water/distant_drip1', .6, .9, 1200), weir=('ambient/aztec2/swamp_waterfall', .6, 1, 1500), wind_metal=('ambient/cbble/metal_creak_heavy_01', .4, 1, 900), wind_tower=(A + 'tones/tunnel_wind_loop', .4, 1, 700))
SCAPE = dict(barn=('ambient/cbble/cbble_ext_wind_dist_01', .25), cellar=(A + 'backgrounds/bg_interior_bunker_01', .3), field=('ambient/cbble/cbble_ext_wind_gusty', .3), indoor=('ambient/cbble/cbble_ext_wind_dist_02', .15),
    town=(A + 'wind/amb_wind_01', .3), yard=(A + 'wind/css15_wind_01', .3))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--need', required=True); ap.add_argument('--out', required=True); a = ap.parse_args(); ev, used = {}, set()
    f = lambda s: (used.add('sounds/%s.vsnd' % s), 'sounds/%s.vsnd' % s)[1]; js = open(ROOT + '/src/09_cfg_sound.js', encoding='utf8').read()
    tab = {m[1]: (int(m[2]), float(m[3])) for m in re.finditer(r'(\w+): \{ pool: (\d+), gap: [\d.]+, r: (\d+)', js)}
    if set(tab) != set(ACT): sys.exit('stopped: script and list differ: %s' % sorted(set(tab) ^ set(ACT)))
    for k, (s, v, p) in ACT.items():
        ev['cf.%s.flat' % k] = E.event_music_flat('cf.%s.flat' % k, f(s), v * .6).replace('pitch = 1.0', 'pitch = %.2f' % p)
        if tab[k][0]: ev['cf.' + k] = E.event_3d('cf.' + k, f(s), tab[k][1], v, p, extra=['mixgroup = "%s"' % MIX[k]] if k in MIX else ())
    for k, (s, v) in FLAT.items(): ev['cf.' + k] = E.event_music_flat('cf.' + k, f(s), v)
    for k, (s, v, p, r) in AMB.items(): ev['cf.amb.' + k] = E.event_3d('cf.amb.' + k, f(s), r, v, p)
    ev['cf.amb.crows'] = E._event('cf.amb.crows', ['base = "amb.intermittent.randomAroundPlayer.base"', 'volume = 0.35', 'randomize_position_min_radius = 900.0', 'randomize_position_max_radius = 2200.0',
        'retrigger_interval_min = 18.0', 'retrigger_interval_max = 55.0', 'pitch_random_min = 0.94', 'pitch_random_max = 1.04', 'vsnd_files_track_01 =', '['] + ['\t"%s",' % f('ambient/cache/cache_crow_%02d' % i) for i in range(1, 8)] + [']'])      # crows are what is left of the birds in December
    for k, (s, v) in SCAPE.items(): ev['cf.amb.scape_' + k] = E.event_music_flat('cf.amb.scape_' + k, f(s), v)
    ev['cf.tank_loop'] = E.event_3d('cf.tank_loop', f(A + 'vehicles/tankidle2'), 2600, .8, .85)
    ev['cf.bike_loop'] = E.event_3d('cf.bike_loop', f(A + 'machines/generator_crude_lp'), 1900, .6, 1.7)      # a small engine, pitched up; not listened to in the game yet
    ev['cf.tank_burn'] = E.event_3d('cf.tank_burn', f(W + 'molotov/fire_loop_1'), 1600, .7, .8)      # a burning tank or wreck
    ev['cf.torch_loop'] = E.event_3d('cf.torch_loop', f(A + 'gas/gas_loop_1'), 900, .5, 1)      # the gas of SUPPORT's torch; `weld` above crackles over it
    pak = ctx.pak_listing(); no = sorted(used - pak); need = json.load(open(a.need, encoding='utf8')); miss = sorted(set(need) - set(ev))
    if no or miss: sys.exit('stopped: not in the install: %s; asked for and not here: %s' % (no, miss))
    os.makedirs(os.path.dirname(a.out), exist_ok=True); open(a.out, 'w', encoding='utf8', newline='\n').write(E.wrap(list(ev.values()))); print('sounds: %d events, %d stock files; not asked for: %s' % (len(ev), len(used), ' '.join(sorted(set(ev) - set(need))) or 'none'))


if __name__ == '__main__': main()
