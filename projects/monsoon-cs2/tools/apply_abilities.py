"""Playtest 10 (24 Dec 2026): what the class abilities need from the map tree, as small exact edits (each once, a second run changes nothing).
  mv_entities.py   mv_radar_1..40 (radar_element, the recon run's marks), mv_recon_1 / _2 + mv_recon_snd_1 / _2 (the aircraft), mv_medbox_model (precaches the box)
  toolkit.json     p_recon among the prop modules     sounds.py   mv.recon_plane, its engine
  check_world.py   the new names                      make_radar.py   the aircraft is no building
  mv_weapons.py    the MAC-10 is a loadout class now: stock, like every other one (it still had the K-50M's numbers of the old carbine)
usage: python apply_abilities.py <the map tree's tools folder>      then: copy p_recon.py there, build_all_props.py recon_plane med_box, sounds.py, mv_weapons.py, make_map.py.
The script plays without all of it (it makes its own marks, no aircraft, a medi-shot for the box)."""
import sys, os

E = {
 'mv_entities.py': [("""        snd('mv_chute_snd_%d' % (k + 1), (-700.0 + 60.0 * k, -1130.0, pz), 'mv.chute_open')
""", """        snd('mv_chute_snd_%d' % (k + 1), (-700.0 + 60.0 * k, -1130.0, pz), 'mv.chute_open')
    # (24 Dec) the SNIPER's recon run (src/36_recon.js CONFIG.RECON): the radar's own entity as the marks (red, the hostage's man; team_filter 3 = everybody but observers, until
    # the script shows one to a side), an aircraft a side (tools/p_recon.py) with its engine; and one health box, never seen, that puts the model in the map
    for k in range(40): E('radar_element', (-700.0 + 40.0 * k, -3900.0, pz), targetname='mv_radar_%d' % (k + 1), element_type='2', element_color='5', team_filter='3')
    for k in range(2):
        dyn('mv_recon_%d' % (k + 1), S.mv('recon_plane'), (-700.0 + 600.0 * k, -4300.0, pz))
        snd('mv_recon_snd_%d' % (k + 1), (-700.0 + 60.0 * k, -1160.0, pz), 'mv.recon_plane')
    dyn('mv_medbox_model', S.mv('med_box'), (-640.0, -1190.0, pz), disableshadows='1')
""")],
 'toolkit.json': [('"p_chute", "p_station"]', '"p_chute", "p_station", "p_recon"]')],
 'check_world.py': [("""e['mv_chute_snd_%d' % i] = Sn      # (23 Dec) the helicopter passengers' parachutes
""", """e['mv_chute_snd_%d' % i] = Sn      # (23 Dec) the helicopter passengers' parachutes
    for i in range(1, 41): e['mv_radar_%d' % i] = 'radar_element'      # (24 Dec) the recon run's marks, aircraft; the health box's holder
    for i in (1, 2): e['mv_recon_%d' % i] = D; e['mv_recon_snd_%d' % i] = Sn
    e['mv_medbox_model'] = D
""")],
 'make_radar.py': [("'chute_canopy', 'hip_doorgun')", "'chute_canopy', 'recon_plane', 'med_box', 'hip_doorgun')")],
 'mv_weapons.py': [("STOCK = ('weapon_galilar', 'weapon_famas', 'weapon_ssg08', 'weapon_m4a1', 'weapon_m4a1_silencer', 'weapon_awp')",
                    "STOCK = ('weapon_galilar', 'weapon_famas', 'weapon_ssg08', 'weapon_m4a1', 'weapon_m4a1_silencer', 'weapon_awp', 'weapon_mac10', 'weapon_mp5sd')      # (24 Dec: the MEDIC's two)"),
                   ("""    'weapon_mac10': ('K-50M', 'NVA upgrade', {
        'm_nDamage': '30', 'm_iMaxClip1': '35', 'm_nPrimaryReserveAmmoMax': '4', 'm_flCycleTime': '0.067', 'm_flRange': '4000.0',
        'm_flRangeModifier': '0.82', 'm_flArmorRatio': '1.25', 'm_flMaxSpeed': '[ 235.0, 235.0 ]'}),
""", "")],
 'sounds.py': [('''def make_cfx_crack(rng, v):
''', '''def make_recon(rng):
    """4.0 s loop: a light aircraft overhead. Flat six at 2,340 rpm (39 turns a second: 117 firings), two blades (78 passes), the exhaust's rasp on every
    firing, the slow beat of engine against propeller, air. Every tone is a whole number of cycles in the loop"""
    L = 4.0; n = int(SR * L); t = np.arange(n) / SR; x = np.zeros(n); wow = 0.35 * np.sin(2 * np.pi * 0.5 * t) + 0.2 * np.sin(2 * np.pi * 1.25 * t + 1)
    for f0, amp, top, fall in ((78.0, 1.0, 16, 0.80), (117.0, 0.85, 14, 0.95), (39.0, 0.35, 9, 0.9), (19.5, 0.16, 11, 0.7)):
        for k in range(1, top): x += amp / k ** fall * np.exp(-(k * f0 / 900.0) ** 2) * np.sin(2 * np.pi * k * f0 * t + 2.4 * np.sin(1.9 * k) + wow * k * f0 / 78.0)
    fire_ = (t * 117.0) % 1.0; rasp = shaped_noise(n, rng, band(220, 1700)) * np.exp(-fire_ / 0.22); air = shaped_noise(n, rng, band(120, 900)) * (0.85 + 0.15 * np.sin(2 * np.pi * 0.25 * t))
    x = x / np.std(x) + rasp / np.std(rasp) * 0.34 + air / np.std(air) * 0.20; x *= 1 + 0.07 * np.sin(2 * np.pi * 0.75 * t) + 0.05 * np.sin(2 * np.pi * 1.5 * t + 2)
    return clip(x / np.max(np.abs(x)), 1.3)


def make_cfx_crack(rng, v):
'''), ("    for v in range(2): add('chute_open_%d' % (v + 1), make_chute(R(193 + v), v), centroid=(120, 2600), dur=(1.4, 1.6))\n",
       "    for v in range(2): add('chute_open_%d' % (v + 1), make_chute(R(193 + v), v), centroid=(120, 2600), dur=(1.4, 1.6))\n    add('recon_plane', make_recon(R(197)), loop=True, centroid=(90, 900))\n"),
      ("(3000, 0)], pitch=(0.94, 1.06)))      # (src/33_chute.js)\n", "(3000, 0)], pitch=(0.94, 1.06)))      # (src/33_chute.js)\n    ev.append(ev3d('mv.recon_plane', files('recon_plane'), 0.80, [(0, 1), (1700, 1), (3200, 0.55), (5500, 0.2), (8000, 0)]))      # (src/36_recon.js: it circles 1,300 u up)\n"),
      ("'mv.chute_open', 'mv.mount_gun',", "'mv.chute_open', 'mv.recon_plane', 'mv.mount_gun',")],
}

if __name__ == '__main__':
    d = sys.argv[1]; bad = 0
    for f, pairs in E.items():
        p = os.path.join(d, f); s = open(p, encoding='utf-8', newline='').read(); crlf = '\r\n' in s; s0 = s; s = s.replace('\r\n', '\n'); k = 0
        for a, b in pairs:
            if b and b in s or (not b and a not in s): continue
            if s.count(a) != 1: print('%s: %d times, not once: %r' % (f, s.count(a), a[:90])); bad += 1; continue
            s = s.replace(a, b); k += 1
        if k: open(p, 'w', encoding='utf-8', newline='').write(s.replace('\n', '\r\n') if crlf else s)
        print('%-16s %d of %d edits made' % (f, k, len(pairs)))
    sys.exit(1 if bad else 0)
