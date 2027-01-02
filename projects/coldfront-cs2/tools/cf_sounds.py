"""cf_sounds.py: the map's sound events: soundevents/soundevents_addon.vsndevts. Stock CS2 sounds named by path, and four of our own made here in code (a rocket's booster, motor and ignition: CS2 has none),
written to <addon>/sounds/cf/*.wav beside it.

  python tools/cf_sounds.py --need <gen out>/sound_events.json --out <addon>/soundevents/soundevents_addon.vsndevts

A first set, so that nothing is silent; to be judged by ear in CS2. Fails when the map or the script asks for an event that is not here, or a
sound is not in the install. '<name>.flat' is the same sound without a place, for StartSound to everybody or one man. Ranges of the script's
events come from src/09_cfg_sound.js. AI-generated (Claude) for skink52."""
import argparse, json, math, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT + '/tools/gen', ROOT + '/../../create']
import sndevents as E, ctx
A, W, U = 'ambient/common/', 'weapons/', 'ui/'
# event -> (sound, volume, pitch); range from the script's table
ACT = dict(whistle=(A + 'thunder/thunder_close_02', .5, 1.6), lock=(W + 'c4/c4_beep2', .7, 1.3), siren=('ambient/inferno/siren_01', .5, 1), gsdown=(A + 'thunder/thunder_close_03', .8, .8), tanknear=(A + 'vehicles/tankidle2', .8, .9),
    tankreload=(W + 'm249/m249_boxin', .9, .7), drone=('ambient/cbble/biplane_01', .5, .7), mgfire=(W + 'm249/m249-1', .8, .85), boom=(W + 'hegrenade/hegrenade_detonate_02', .9, .85),
    bigboom=(W + 'c4/c4_explode1', 1, .9), tankboom=(W + 'c4/c4_explode1', 1, .7), bump=(A + 'materials/metal_shippingcontainer_impact_02', .8, .9), tankstart=(A + 'vehicles/truck_drive1', .7, .8),
    aafire=(W + 'm249/m249-1-distant', .9, .8), g25=(W + 'm249/m249-1-distant', .8, .7), g40=(W + 'flashbang/flashbang_explode1_distant', .8, .8),
    g105=(W + 'c4/c4_explode1', .9, .75), flare=(W + 'molotov/molotov_throw_fire_01', .7, 1), riflefire=(W + 'ak47/ak47_01', .8, 1), smgfire=(W + 'mp5/mp5_01', .8, 1), snipefire=(W + 'ssg08/ssg08_01', .85, 1), pistolfire=(W + 'hkp2000/hkp2000_01', .75, 1), weld=(A + 'energy/weld1', .7, 1))
# ------------------------------------------------------------------ bangs with a body: one event starts a near layer and its children (Valve's own explosions are built so: BaseGrenade.Explode)
# event -> [(files, volume, pitch, curve, more)]: the first row is the event itself, the others are its children cf.<event>.<n>. curve = ((u, volume), ...), straight between. more: delay s, mix, wet (share of the
# room's echo: 0.5 and more = a cellar booms, a street does not), rnd = pitch either way. Range: the last point; the table of the script (r) says the same
HE, C4, MO, FL = W + 'hegrenade/hegrenade_', W + 'c4/c4_', W + 'molotov/molotov_', W + 'flashbang/flashbang_'; CON, MET, TH = 'physics/concrete/', 'physics/metal/', A + 'thunder/'
n = lambda p, *q: [p + str(i) for i in q]
NEAR = lambda a, b: ((0, 1), (a, 1), (a + (b - a) * .35, .5), (b, 0)); FAR = lambda a, b, z: ((0, 0), (a, 0), (b, 1), (b * 1.6, .8), (z, 0))
DEBRIS, ECHO = [C4 + 'shockwave_debris_0%d' % i for i in (1, 2, 3, 4)], [HE + 'distant_detonate_0%d' % i for i in (1, 2, 3)]
LAYERS = dict(
    # a shoulder rocket leaves: the crack of the booster, its push in the chest, the gas that roars out behind, the echo over the town
    rocket=[([FL + 'explode1', FL + 'explode2'], .80, .80, NEAR(500, 3000), dict(rnd=.03, wet=.5)), ([C4 + 'thump_01'], .60, 1.25, NEAR(200, 1500), {}), (['cf/rk_boost_1', 'cf/rk_boost_2'], .95, 1, NEAR(450, 2800), dict(delay=.01, rnd=.04)), ([FL + 'explode1_distant', FL + 'explode2_distant'], .9, .9, FAR(1000, 2400, 5500), dict(mix='ExplosionsDistant', wet=.6))],
    # an anti-air missile is thrown out softly
    missile=[([W + 'mag7/mag7_01', W + 'mag7/mag7_02'], .45, .62, NEAR(350, 2400), dict(rnd=.03, wet=.5)), ([C4 + 'thump_01'], .38, 1.5, NEAR(150, 1000), {}), (['cf/rk_boost_2'], .7, 1.2, NEAR(400, 2400), dict(rnd=.04)), ([FL + 'explode2_distant'], .6, 1.05, FAR(1000, 2400, 5500), dict(mix='ExplosionsDistant', wet=.6))],
    # the motor lights, 11 m ahead of him
    motorlit=[(['cf/rk_ignite'], 1.0, 1, NEAR(700, 3600), dict(rnd=.05)), ([W + 'molotov/fire_ignite_2', W + 'molotov/fire_ignite_5'], .8, 1.3, NEAR(400, 2200), dict(rnd=.05))],
    # shaped charge on brick, stone or street: a hard bang, the low push, then the wall comes down in bits
    rkhit=[([HE + 'detonate_02', HE + 'detonate_03'], 1.0, .97, NEAR(700, 3200), dict(rnd=.03, wet=.7)), ([C4 + 'thump_01'], .95, 1.08, NEAR(450, 2300), {}), ([MO + 'detonate_%d_distant' % i for i in (1, 2, 3)], .62, .92, NEAR(700, 4200), dict(delay=.03, rnd=.04, wet=.6)),
           (DEBRIS, .85, 1, NEAR(350, 1700), dict(delay=.10, rnd=.05)), ([CON + 'concrete_break2', CON + 'concrete_break3', CON + 'boulder_impact_hard4'], .55, .9, NEAR(300, 1500), dict(delay=.24, rnd=.08)), (ECHO, 1.5, .86, FAR(1300, 3000, 7000), dict(mix='ExplosionsDistant', wet=.7))],
    # the same on armour: sharper, a struck bell of steel in it, no stones
    rkarmour=[([HE + 'detonate_03'], 1.0, 1.10, NEAR(700, 3200), dict(rnd=.03, wet=.7)), ([C4 + 'thump_01'], .85, 1.25, NEAR(400, 2100), {}), ([MET + 'metal_container_break_01', MET + 'metal_container_break_02', MET + 'metal_container_break_03'], .9, .62, NEAR(500, 2600), dict(rnd=.06, wet=.5)),
              ([MET + 'metal_sheet_impact_hard6', MET + 'metal_sheet_impact_hard7', MET + 'metal_sheet_impact_hard8'], .7, .5, NEAR(400, 2200), dict(delay=.05, rnd=.06)), ([C4 + 'shockwave_debris_02'], .45, 1.15, NEAR(300, 1400), dict(delay=.12, rnd=.08)), (ECHO, 1.4, .98, FAR(1300, 3000, 7000), dict(mix='ExplosionsDistant', wet=.7))],
    # a round of the tank gun: lower, longer, more of everything
    shellhit=[([C4 + 'explode_close_01'], .95, 1.06, NEAR(900, 4200), dict(rnd=.03, wet=.6)), ([HE + 'detonate_02'], .8, .84, NEAR(600, 3000), dict(rnd=.03, wet=.6)), ([C4 + 'thump_01'], 1.15, .92, NEAR(600, 3000), {}), (DEBRIS, 1.0, .94, NEAR(450, 2200), dict(delay=.12, rnd=.05)),
              (['physics/destruction/smash_rockcollapse1'], .42, .9, NEAR(300, 1700), dict(delay=.30, rnd=.06)), (ECHO, 1.7, .74, FAR(1500, 3400, 9000), dict(mix='ExplosionsDistant', wet=.7)), ([TH + 'thunder_distant_03', TH + 'thunder_distant_04'], .32, 1, FAR(1500, 3600, 9000), dict(delay=.25, mix='ExplosionsDistant', wet=.3))],
    # under the ground: the crack is missing, earth rains down for long
    minehit=[([C4 + 'exp_deb1'], 1.0, 1.05, NEAR(700, 3200), dict(rnd=.04, wet=.5)), ([W + 'incgrenade/inc_grenade_detonate_%d' % i for i in (1, 2, 3)], .75, .74, NEAR(600, 3000), dict(rnd=.03, wet=.6)), ([C4 + 'thump_01'], 1.1, .84, NEAR(550, 2600), {}), (DEBRIS, 1.0, .82, NEAR(450, 2000), dict(delay=.18, rnd=.06)),
             ([MET + 'metal_container_break_02'], .4, .55, NEAR(300, 1500), dict(delay=.02)), (ECHO, 1.5, .78, FAR(1300, 3000, 7500), dict(mix='ExplosionsDistant', wet=.7))],
    # 105 mm from the gunship: heard by everybody
    bighit=[([C4 + 'explode1'], 1.0, .88, NEAR(1200, 5500), dict(rnd=.03, wet=.6)), ([HE + 'detonate_03'], .8, .72, NEAR(800, 3600), dict(wet=.6)), ([C4 + 'thump_01'], 1.35, .76, NEAR(900, 4200), {}), ([C4 + 'exp_deb2'], .8, .95, NEAR(900, 4500), dict(delay=.12, rnd=.05)), (DEBRIS, 1.1, .85, NEAR(600, 2600), dict(delay=.16, rnd=.05)),
            (['physics/destruction/smash_rockcollapse1'], .5, .8, NEAR(400, 2200), dict(delay=.34)), (ECHO, 1.8, .62, FAR(1800, 4000, 11000), dict(mix='ExplosionsDistant', wet=.7)), ([TH + 'thunder_distant_03', TH + 'thunder_distant_06'], .34, .95, FAR(1800, 4200, 11000), dict(delay=.3, mix='ExplosionsDistant', wet=.3))],
    # a wall pushed in by a tank: stone breaks, falls, rolls. No bang
    crumble=[(['physics/destruction/smash_rockcollapse1'], 1.0, .86, NEAR(600, 3600), dict(rnd=.05, wet=.5)), ([CON + 'boulder_impact_hard4', CON + 'concrete_break2'], .9, .72, NEAR(400, 2400), dict(rnd=.05)), ([CON + 'concrete_break2', CON + 'concrete_break3'], .8, .85, NEAR(350, 2000), dict(delay=.22, rnd=.08)),
             ([CON + 'concrete_break3', CON + 'boulder_impact_hard4'], .6, .95, NEAR(300, 1700), dict(delay=.52, rnd=.1)), (DEBRIS, .6, .8, NEAR(300, 1500), dict(delay=.30, rnd=.08)), ([CON + 'rock_impact_hard%d' % i for i in (1, 2, 4, 5)], .5, .8, NEAR(250, 1200), dict(delay=.95, rnd=.12))],
    # the tank gun itself
    tankfire=[([C4 + 'explode_close_01'], .85, 1.32, NEAR(800, 3800), dict(rnd=.03, wet=.5)), ([W + 'awp/awp_01'], .55, .58, NEAR(600, 3000), dict(rnd=.02, wet=.5)), ([C4 + 'thump_01'], 1.0, 1.1, NEAR(500, 2600), {}), ([W + 'awp/awp_distant'], .7, .62, FAR(1000, 2600, 8000), dict(mix='ExplosionsDistant', wet=.6))])
# used only when the script's table asks for them (job rules, src/48_break.js: a rammed wall leans, then comes down): the crack that is heard while it still stands, and the fall. No blast, no metal in them
WALL = dict(
    wallcrack=[([CON + 'concrete_break2', CON + 'concrete_break3'], 1.0, .74, NEAR(400, 2200), dict(rnd=.06, wet=.4)), ([CON + 'boulder_impact_hard4'], .7, .62, NEAR(350, 1900), dict(rnd=.06)), ([CON + 'rock_impact_hard%d' % i for i in (1, 2, 4, 5)], .5, .8, NEAR(250, 1200), dict(delay=.14, rnd=.12))],
    wallfall=[(['physics/destruction/smash_rockcollapse1'], 1.0, .86, NEAR(500, 2600), dict(rnd=.05, wet=.5)), ([CON + 'boulder_impact_hard4', CON + 'concrete_break2'], .9, .72, NEAR(400, 2200), dict(rnd=.05)), ([C4 + 'thump_01'], .35, 1.3, NEAR(200, 1000), dict(delay=.03)),
              ([CON + 'concrete_break2', CON + 'concrete_break3'], .75, .85, NEAR(350, 1900), dict(delay=.2, rnd=.08)), (DEBRIS, .55, .8, NEAR(300, 1500), dict(delay=.28, rnd=.08)), ([CON + 'rock_impact_hard%d' % i for i in (1, 2, 4, 5)], .5, .8, NEAR(250, 1200), dict(delay=.8, rnd=.12))])
MORE = dict(bleed=(U + 'counter_beep', .7, .55))          # the same: one sound each
# which slider of CS2 an event hangs on, as Valve's own weapon sounds do; without it Monsoon's helicopter guns were silent (24 Dec 2026)
MIX = dict.fromkeys(('tankfire', 'motorlit', 'riflefire', 'smgfire', 'snipefire', 'pistolfire', 'mgfire', 'aafire', 'g25', 'g40', 'g105', 'rocket', 'missile'), 'Weapons') | dict.fromkeys(('boom', 'bigboom', 'tankboom', 'rkhit', 'rkarmour', 'shellhit', 'minehit', 'bighit', 'crumble', 'wallcrack', 'wallfall'), 'Explosions')
FLAT = dict(cap_w=(U + 'armsrace_level_up', .4), cap_e=(U + 'armsrace_level_up_e', .4), draw=(U + 'deathmatch_end', .4), go=(U + 'bonus_alert_start', .5), last=(U + 'counter_beep_done', .5), prep=(U + 'counter_beep', .4),
    win_w=(U + 'armsrace_become_leader_team', .5), win_e=(U + 'armsrace_become_leader_match', .5))
# loops in the world -> (sound, volume, pitch, range)
AMB = dict(canvas=(A + 'wind/office_outside_flag_lp_02', .5, .8, 700), drain=('ambient/anubis/anubis_riverlap', .5, 1.1, 600), drip=(A + 'water/amb_water_drip_01', .5, 1, 400),
    halyard=(A + 'wind/flag_and_rope_loop', .6, 1, 800), mill_wheel=('ambient/anubis/anubis_waterfall_01', .5, .9, 1100), oven=(W + 'molotov/fire_loop_1', .35, .8, 450), phone=('ambient/cache/cache_phone_03', .4, 1, 600),
    radio=('ambient/inferno/inferno_radio_01', .3, .95, 500), river=('ambient/canals/ambience_canals_water_lap_01', .5, .9, 1200), steam=(A + 'gas/steam_loop_01', .4, .9, 700), transformer=(A + 'energy/power_transformer_loop_1', .4, 1, 600),
    vault_drip=(A + 'water/distant_drip1', .6, .9, 1200), weir=('ambient/aztec2/swamp_waterfall', .6, 1, 1500), wind_metal=('ambient/cbble/metal_creak_heavy_01', .4, 1, 900), wind_tower=(A + 'tones/tunnel_wind_loop', .4, 1, 700))
SCAPE = dict(barn=('ambient/cbble/cbble_ext_wind_dist_01', .25), cellar=(A + 'backgrounds/bg_interior_bunker_01', .3), field=('ambient/cbble/cbble_ext_wind_gusty', .3), indoor=('ambient/cbble/cbble_ext_wind_dist_02', .15),
    town=(A + 'wind/amb_wind_01', .3), yard=(A + 'wind/css15_wind_01', .3))


def layer(name, files, vol, pitch, curve, mix, kids=(), delay=0, rnd=0, wet=.35, **_):
    """one csgo_mega event with the keys Valve's explosions have; kids = the events it starts with itself"""
    L = ['type = "csgo_mega"', 'preload_vsnds = true', 'volume = %.3f' % vol, 'pitch = %.3f' % pitch, 'mixgroup = "%s"' % mix, 'use_distance_volume_mapping_curve = true', 'use_distance_unfiltered_stereo_mapping_curve = true',
         'occlusion_intensity = %.2f' % (0 if 'Distant' in mix else .25), 'reverb_wet = %.2f' % wet, 'reverb_source_wet = %.2f' % (wet * .7), 'distance_effect_mix = 0.0', 'restrict_source_reverb = false', 'display_broadcast = true']
    if rnd: L += ['pitch_random_min = %.3f' % -rnd, 'pitch_random_max = %.3f' % rnd]          # csgo_mega adds them to pitch
    if delay: L.append('delay = %.2f' % delay)
    if kids: L += ['enable_child_events = true', 'soundevent_01 =', '['] + ['\t"%s",' % k for k in kids] + [']']
    return E._event(name, L + ['vsnd_files_track_01 =', '['] + ['\t"%s",' % f for f in files] + [']', 'distance_volume_mapping_curve ='] + E.curve(curve) + ['distance_unfiltered_stereo_mapping_curve ='] + E.curve([(60, 1), (400, 0)]))


def own_sounds(folder):
    """the sounds CS2 does not have, made here: noise shaped by hand, no recording. 44.1 kHz, mono"""
    import numpy as np, chiptune
    SR = 44100; os.makedirs(folder, exist_ok=True)
    def band(seed, secs, lo, hi, wrap=False, slope=0.0):
        """noise between lo and hi Hz; wrap = its end fits its start (a loop)"""
        k = int(SR * secs); q = np.fft.rfft(np.random.default_rng(seed).standard_normal(k)); f = np.fft.rfftfreq(k, 1 / SR); g = 1 / (1 + (lo / np.maximum(f, 1)) ** 4) / (1 + (f / hi) ** 4) * (np.maximum(f, 20) / 300) ** slope; x = np.fft.irfft(q * g, k); return x / np.sqrt((x * x).mean())
    def save(name, x, loop=False, peak=.95, hard=1.6): x = np.tanh(hard * x / np.abs(x).max()); chiptune.write_wav('%s/%s.wav' % (folder, name), peak * x / np.abs(x).max(), loop)
    env = lambda k, a, d: np.minimum(1, np.arange(k) / max(1, a * SR)) * np.exp(-np.arange(k) / (d * SR))
    for i, (secs, seed) in enumerate(((1.5, 3), (1.7, 11)), 1):          # the booster: a tearing roar that falls in pitch, gone in half a second, then the gas hisses out
        k = int(SR * secs); x = 1.0 * band(seed, secs, 90, 900, slope=-.5) * env(k, .004, .16) + .9 * band(seed + 1, secs, 700, 5200, slope=-.3) * env(k, .002, .10) + .30 * band(seed + 2, secs, 2200, 9000) * env(k, .05, .38) + .8 * band(seed + 3, secs, 30, 140) * env(k, .003, .20)
        x *= 1 + .5 * np.sign(band(seed + 4, secs, 20, 130)) * env(k, .001, .12); save('rk_boost_%d' % i, x * np.minimum(1, np.arange(k)[::-1] / (.1 * SR)))
    k = int(SR * 1.3); up = 1 - np.exp(-np.arange(k) / (.045 * SR)); x = (band(21, 1.3, 120, 1500, slope=-.4) * 1.0 + band(22, 1.3, 1200, 6500) * .55 + band(23, 1.3, 35, 130) * .8) * up * np.exp(-np.maximum(0, np.arange(k) / SR - .10) / .24); save('rk_ignite', x * np.minimum(1, np.arange(k)[::-1] / (.1 * SR)))      # a whoosh that jumps up
    secs = 2.4; k = int(SR * secs); t = np.arange(k) / SR; crackle = np.clip(band(33, secs, 15, 90), 0, 3); x = band(31, secs, 110, 1700, slope=-.45) * (1 + .45 * crackle) + .5 * band(32, secs, 1500, 7000, slope=-.2) * (1 + .6 * crackle) + .5 * band(34, secs, 40, 150); save('rk_motor', x * (1 + .08 * np.sin(2 * np.pi * 5 / secs * t)), True, .9, 1.3)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--need', required=True); ap.add_argument('--out', required=True); a = ap.parse_args(); ev, used = {}, set()
    f = lambda s: (used.add('sounds/%s.vsnd' % s), 'sounds/%s.vsnd' % s)[1]; js = open(ROOT + '/src/09_cfg_sound.js', encoding='utf8').read()
    tab = {m[1]: (int(m[2]), float(m[3])) for m in re.finditer(r'(\w+): \{ pool: (\d+), gap: [\d.]+, r: (\d+)', js)}
    LAYERS.update({k: v for k, v in WALL.items() if k in tab}); ACT.update({k: v for k, v in MORE.items() if k in tab}); both = set(ACT) & set(LAYERS)
    if set(tab) != set(ACT) | set(LAYERS) or both: sys.exit('stopped: script and list differ: %s %s' % (sorted(set(tab) ^ (set(ACT) | set(LAYERS))), sorted(both)))
    for k, (s, v, p) in ACT.items():
        ev['cf.%s.flat' % k] = E.event_music_flat('cf.%s.flat' % k, f(s), v * .6).replace('pitch = 1.0', 'pitch = %.2f' % p)
        if tab[k][0]: ev['cf.' + k] = E.event_3d('cf.' + k, f(s), tab[k][1], v, p, extra=['mixgroup = "%s"' % MIX[k]] if k in MIX else ())
    ours = set()
    def g(s):          # a stock file, or one of ours
        if s.startswith('cf/'): ours.add(s); return 'sounds/%s.vsnd' % s
        return f(s)
    for k, L in LAYERS.items():
        names = ['cf.' + k] + ['cf.%s.%d' % (k, i) for i in range(1, len(L))]; far = max(c[-1][0] for _, _, _, c, _ in L)
        if far != tab[k][1]: sys.exit('stopped: %s is heard to %d u here and to %d u in the script' % (k, far, tab[k][1]))
        for i, (nm, (files, v, p, c, o)) in enumerate(zip(names, L)): ev[nm] = layer(nm, [g(s) for s in files], v, p, c, o.get('mix') or MIX.get(k, 'Weapons'), names[1:] if i == 0 else (), **{q: w for q, w in o.items() if q != 'mix'})
        files, v, p, _, _ = L[0]; ev['cf.%s.flat' % k] = E.event_music_flat('cf.%s.flat' % k, g(files[0]), v * .6).replace('pitch = 1.0', 'pitch = %.2f' % p)
    ev['cf.none'] = E._event('cf.none', ['type = "csgo_mega"', 'volume = 0.0', 'vsnd_files_track_01 = "%s"' % f(U + 'counter_beep')])          # what the launchers' stock guns say when they fire (scripts/weapons.vdata)
    ev['cf.motor'] = E.event_3d('cf.motor', g('cf/rk_motor'), 4200, 1.0, 1, full=.14, extra=['mixgroup = "Weapons"', 'use_doppler = true'])          # rides on a rocket or missile while its motor burns: cf_rocket_<n>_snd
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
    own_sounds(os.path.dirname(os.path.dirname(os.path.abspath(a.out))) + '/sounds/cf'); no = [s for s in ours if not os.path.exists(os.path.dirname(os.path.dirname(os.path.abspath(a.out))) + '/sounds/%s.wav' % s)]
    if no: sys.exit('stopped: not made: %s' % no)
    os.makedirs(os.path.dirname(a.out), exist_ok=True); open(a.out, 'w', encoding='utf8', newline='\n').write(E.wrap(list(ev.values()))); print('sounds: %d events, %d stock files; not asked for: %s' % (len(ev), len(used), ' '.join(sorted(set(ev) - set(need))) or 'none'))


if __name__ == '__main__': main()
