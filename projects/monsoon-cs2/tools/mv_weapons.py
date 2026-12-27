"""mg_monsoon era weapons: scripts/weapons.vdata for the addon (playtest 1 batch G, docs/WEAPONS.md).

usage: python mv_weapons.py [<addon content out>] [--base <stock weapons.vdata>] [--check]      default ../out/addon

Takes the stock decompile of CS2's weapons.vdata (Source 2 Viewer dev build; default C:/source2/projects/trenchwarfare/weapons.vdata,
25 Oct 2026, the file mg_trenchwarfare edits) and changes only the entries below: era stats for every class the script hands out, and
the world model of a class whose remodel is in the addon (models/weapons/mv/<name>/<name>.vmdl, built by tools/weapons/build_weapon.py
from tools/weapons_mv/*.json). A model that is not in the addon is never named (the stock model stays). Every edited key must already
exist in the entry, so a renamed key in a newer decompile fails loudly instead of being ignored. --check: report only, write nothing.
Writes <addon>/scripts/weapons.vdata and ../out/weapons.json (the table, for docs and tests). AI-generated (Claude) for skink52.
"""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = 'C:/source2/projects/trenchwarfare/weapons.vdata'

# class -> (era name, side, {key: vdata value text}); the remodel's model path goes in 'model' (used only when it exists)
# Overhaul 6 integration (S2-A1, 20 Dec 2026): the S2 loadout classes are STOCK here, so the vdata gives what the script names and the
# sims assume: weapon_galilar (T starter Galil AR, was the semi-auto 10-round SKS), weapon_ssg08 (starter SSG 08, was the 110-damage
# Mosin PU that one-shot a body like the AWP unlock), weapon_m4a1 (the M4A4 unlock, was the 20-round M16A1: a smaller magazine than the
# FAMAS it upgrades) and weapon_m4a1_silencer (the M4A1-S pick, was the 31-damage XM177E2) keep their numbers (docs/WEAPONS.md "Stats"; LOOK below).
# weapon_ak47 keeps only its era spare-magazine count (4, the M4A4's stock 4). STOCK lists them so --check proves no edit reaches them.
STOCK = ('weapon_famas', 'weapon_mac10')      # (24 Dec: the MEDIC's MAC-10, whose numbers the Thompson copies; SSG 08 and AWP: BOLT_CLASSES, MP5-SD: SMG_CLASSES below, stock but for the look)
# (playtest 11, 25 Dec 2026) our own guns on the classes whose hands and clips they were made for (tools/mv_guns_in.py brings the models):
# class -> (name, folder and file under models/weapons/mv, first number of m_vecMuzzlePos0, {more keys that belong to the look, the shot's sound too}). Damage, rate, magazine
# and all other numbers of these classes stay what W gives, or stock; --check proves that. Scoped bolt-action classes (SSG 08, AWP) only ever
# get bolt-action rifles, full-auto classes only full-auto guns (skink52). A model that is not in the addon leaves the stock gun, muzzle included.
LOOK = {
    'weapon_galilar': ('Type 56', 'type56', 38.663, {}),
    # (playtest 13) the PAVN's bought rifle: CS2's own AK-47 hands, sound and numbers (W keeps the 4 magazines); the muzzle 22.58 for 22.67
    'weapon_ak47': ('AKM', 'akm', 37.330, {}),
    'weapon_sg556': ('M14', 'm14_auto', 48.586, {}),
    'weapon_m4a1': ('M16A1', 'm16a1', 43.780, {}),
    # no silencer to screw off: right click does nothing (seen in the gun lab)
    'weapon_m4a1_silencer': ('XM177E2', 'xm177e2', 37.233, {'m_eSilencerType': '"WEAPONSILENCER_NONE"'}),
    'weapon_m249': ('M60', 'm60', 55.165, {}),
    'weapon_glock': ('TT-33', 'tt33', 22.035, {}),
    # (playtest 14) mg_trenchwarfare's Colt (tools/mv_colt_in.py) for the open-backed one of 13 November; its numbers stay in W. The muzzle: 5.367 for CS2's 4.260
    'weapon_hkp2000': ('M1911A1', 'm1911', 22.427, {}),
    # the RPD comes with gunlab's add_rpd.sh; the muzzle: None = the lab's own weapons.vdata says it (rpd_muzzle.txt beside the model)
    'weapon_negev': ('RPD', 'rpd', None, {}),
    # the snipers' two, with the script's OWN_GUNS.BOLT (src/09_cfg_own_guns.js): false = CS2's own models, the entries byte for byte stock.
    # The muzzle: CS2's own number, moved by as much as our barrel ends elsewhere (34.90 for 32.87, 31.53 for 37.39)
    'weapon_ssg08': ('Mosin PU', 'mosin_pu', 50.934, {}),
    'weapon_awp': ('M40', 'm40', 48.266, {}),
    # the medics' two, with the script's OWN_GUNS.SMG: false = CS2's own entries. The muzzle as above (17.89 for 12.88, 17.05 for 19.34). The Swedish K has no
    # silencer: the shot is CS2's own MP9 (9 mm) instead of the MP5-SD's; its flash is in the model (gunlab's gun_build.py, FLASH). m_eSilencerType stays: the
    # entry has two different values for speed and walking spread, and which of them counts may hang on it
    'weapon_ump45': ('Thompson', 'thompson', 39.684, {}),
    'weapon_mp5sd': ('Swedish K', 'swedish_k', 36.615, {'WEAPON_SOUND_SINGLE': 'soundevent:"Weapon_MP9.Single"', 'WEAPON_SOUND_SPECIAL1': 'soundevent:"Weapon_MP9.Single"'}),
}
BOLT_CLASSES, BOLT_GUNS = ('weapon_ssg08', 'weapon_awp'), ('mosin', 'm40', 'm700', 'm1903', 'm70', 'vz54')      # bolt-action rifles only here, and only here
# (playtest 13) the rifles one side gets by script (src/09_cfg_own_guns.js SIDES, LOOK): CS2 has one model a class. Each gets an entry of its own under a number, a copy of its class with this
# model: nobody is handed that entry, but the file names the model, so CS2 loads it with the file (hoped, not seen; the script asks for it too and looks whether it is there).
# number -> (class, folder, muzzle: CS2's own number moved by as much as our barrel ends elsewhere)
SIDES = {'9170': ('weapon_ssg08', 'm70'), '9171': ('weapon_awp', 'vz54')}
SMG_CLASSES = ('weapon_ump45', 'weapon_mp5sd')
_sw = re.search(r'OWN_GUNS = \{ ON: (\w+), RPD: \w+, BOLT: (\w+), SMG: (\w+) \}', open(os.path.join(HERE, '..', 'src', '09_cfg_own_guns.js'), encoding='utf-8').read())
if not _sw: raise SystemExit('mv_weapons: src/09_cfg_own_guns.js: no line OWN_GUNS = { ON, RPD, BOLT, SMG }')
SMG = _sw[1] == _sw[3] == 'true'
for _on, _cls in ((_sw[1] == _sw[2] == 'true', BOLT_CLASSES), (SMG, SMG_CLASSES)):
    if not _on:
        for c in _cls: del LOOK[c]
        STOCK += _cls
# the US start rifle is the M14 on the SG 553's hands and clips, and it fires exactly as the FAMAS did: every number that decides a shot, the recoil,
# the speed, the magazine and the price are copied from the FAMAS entry of the same file. Not copied: names, model, skeleton, sounds, tracer,
# loadout place, and the time a reload blocks the trigger, which belongs to the SG 553's reload clip. The same for the RPD on the Negev's hands: it
# shoots as the M60 (weapon_m249 below), so both sides' machine gunners stay alike and the Negev's warm-up spread is gone
SUBCLASS_TEST = os.environ.get('MV_SUBCLASS_TEST', '9155') if os.environ.get('MV_SUBCLASS_TEST', '9155') != '0' else ''      # playtest 13: MV_SUBCLASS_TEST=0 leaves the test entry out
AS = {'weapon_sg556': ('weapon_famas', 'M14', 'US start rifle, as the FAMAS'), 'weapon_negev': ('weapon_m249', 'RPD', 'PAVN machine gunner, as the M60')}
# and the PAVN MEDIC's Thompson on the UMP-45's hands: the MAC-10's numbers; the trigger is free after the UMP's own reload, 3.47 s instead of 2.57
if SMG: AS['weapon_ump45'] = ('weapon_mac10', 'Thompson', 'PAVN medic, as the MAC-10')
AS_KEYS = ('m_nDamage', 'm_flHeadshotMultiplier', 'm_flPenetration', 'm_flRange', 'm_flAttackMovespeedFactor', 'm_flRecoilAngle', 'm_nRecoveryTransitionStartBullet',
            'm_nRecoveryTransitionEndBullet', 'm_flInaccuracyJumpApex', 'm_flInaccuracyReload', 'm_flInaccuracyPitchShift', 'm_flInaccuracyAltSoundThreshold', 'm_nKillAward', 'm_bIsFullAuto',
            'm_flArmorRatio', 'm_flCycleTime', 'm_flInaccuracyCrouch', 'm_flInaccuracyFire', 'm_flInaccuracyJump', 'm_flInaccuracyJumpInitial', 'm_flInaccuracyLadder',
            'm_flInaccuracyLand', 'm_flInaccuracyMove', 'm_flInaccuracyStand', 'm_flMaxSpeed', 'm_flRangeModifier', 'm_flRecoilAngleVariance', 'm_flRecoilMagnitude',
            'm_flRecoilMagnitudeVariance', 'm_flRecoveryTimeCrouch', 'm_flRecoveryTimeCrouchFinal', 'm_flRecoveryTimeStand', 'm_flRecoveryTimeStandFinal', 'm_flSpread',
            'm_flZoomTime0', 'm_flZoomTime1', 'm_iMaxClip1', 'm_iDefaultClip1', 'm_iRumbleEffect', 'm_iWeight', 'm_nPrice', 'm_nPrimaryReserveAmmoMax', 'm_nRecoilSeed', 'm_nZoomFOV1', 'm_nZoomLevels')
W = {
    'weapon_ak47': ('AK-47 / Type 56', 'NVA rifleman', {
        'm_nPrimaryReserveAmmoMax': '4'}),
    # (PT9 issue 3, 22 Dec 2026) the M249 is SUPPORT's gun on BOTH sides (CONFIG.KITS.mg): one class, so one entry, the same for T and CT
    # (vdata has no per-side keys). The Negev has the same numbers (AS above): the PAVN's RPD, handed out once its model is here
    # (CONFIG.OWN_GUNS.RPD in the script).
    'weapon_m249': ('M60', 'machine gunner (both sides)', {
        'm_nDamage': '35', 'm_iMaxClip1': '100', 'm_flCycleTime': '0.1', 'm_flArmorRatio': '1.7', 'm_flMaxSpeed': '[ 190.0, 190.0 ]',
        'm_flRecoilMagnitude': '[ 27.0, 27.0 ]'}),
    'weapon_scar20': ('M14', 'US marksman', {
        'm_nDamage': '52', 'm_iMaxClip1': '20', 'm_nPrimaryReserveAmmoMax': '4', 'm_bIsFullAuto': 'false', 'm_flCycleTime': '0.15',
        'm_flArmorRatio': '1.7', 'm_nZoomLevels': '1', 'm_nZoomFOV1': '55', 'm_nZoomFOV2': '55', 'm_bHideViewModelWhenZoomed': 'false',
        'm_flMaxSpeed': '[ 220.0, 160.0 ]', 'm_flInaccuracyStand': '[ 0.008, 0.004 ]', 'm_flInaccuracyCrouch': '[ 0.006, 0.003 ]',
        'm_flRecoilMagnitude': '[ 32.0, 32.0 ]',
        'model': 'models/weapons/mv/m14/m14.vmdl'}),
    'weapon_hkp2000': ('M1911A1', 'US pistol', {
        'm_nDamage': '40', 'm_iMaxClip1': '7', 'm_nPrimaryReserveAmmoMax': '5', 'm_flCycleTime': '0.2', 'm_flRangeModifier': '0.85',
        'm_flArmorRatio': '0.95', 'm_flRecoilMagnitude': '[ 30.0, 30.0 ]'}),
    'weapon_glock': ('TT-33', 'NVA pistol', {
        'm_nDamage': '34', 'm_iMaxClip1': '8', 'm_nPrimaryReserveAmmoMax': '5', 'm_bHasBurstMode': 'false', 'm_flCycleTime': '[ 0.17, 0.3 ]',
        'm_flArmorRatio': '1.2', 'm_flPenetration': '1.5'}),
    'weapon_nova': ('Ithaca 37', 'upgrade (both sides)', {
        'm_nDamage': '24', 'm_iMaxClip1': '5', 'm_nPrimaryReserveAmmoMax': '25', 'm_flCycleTime': '0.75'}),
    'weapon_g3sg1': ('M21', 'US upgrade', {
        'm_nDamage': '85', 'm_iMaxClip1': '20', 'm_nPrimaryReserveAmmoMax': '3', 'm_bIsFullAuto': 'false', 'm_flCycleTime': '0.35',
        'm_flArmorRatio': '1.8', 'm_nZoomFOV1': '30', 'm_nZoomFOV2': '12', 'm_flRecoilMagnitude': '[ 34.0, 30.0 ]',
        'model': 'models/weapons/mv/m21/m21.vmdl'}),
}


def block(text, cls):
    """(start, end) of the entry's body: from the line after '\\t<cls> = ' to its closing '\\n\\t}'"""
    m = re.search(r'\n\t%s = \s*\n\t\{' % re.escape(cls), text)
    if not m: raise SystemExit('mv_weapons: no entry %s in the base vdata' % cls)
    end = text.find('\n\t}', m.end())
    return m.end(), end


def apply(text, addon):
    rows, bad = [], []
    for cls, (name, side, keys) in W.items():
        a, b = block(text, cls)
        body = text[a:b]
        done = {}
        for k, v in keys.items():
            if k == 'model':
                if os.path.exists(os.path.join(addon, *v.split('/'))):
                    k, v = 'm_szWorldModel', 'resource_name:"%s"' % v
                else: done['model'] = 'stock (%s not built)' % v; continue
            rx = re.compile(r'(\n\t\t%s = )([^\n]*)' % re.escape(k))
            if not rx.search(body): bad.append('%s: key %s not in the entry' % (cls, k)); continue
            old = rx.search(body).group(2)
            body = rx.sub(lambda m: m.group(1) + v, body, count=1)
            done[k] = '%s -> %s' % (old.strip(), v)
        text = text[:a] + body + text[b:]
        rows.append(dict(cls=cls, name=name, side=side, edits=done))
    for cls, (like, name, side) in AS.items():
        a, b = block(text, like); src = text[a:b]; a, b = block(text, cls); body = text[a:b]; done = {}
        for k in AS_KEYS:
            rx = re.compile(r'(\n\t\t%s = )([^\n]*)' % k); f, m = rx.search(src), rx.search(body)
            if not f or not m or not f.group(2).strip(): bad.append('%s: key %s not on one line in both entries' % (cls, k)); continue
            if f.group(2) != m.group(2): done[k] = '%s -> %s' % (m.group(2), f.group(2)); body = body[:m.start(2)] + f.group(2) + body[m.end(2):]
        text = text[:a] + body + text[b:]; rows.append(dict(cls=cls, name=name, side=side, edits=done))
    for cls, (name, folder, muzzle, keys) in LOOK.items():
        mdl = 'models/weapons/mv/%s/%s.vmdl' % (folder, folder); at = os.path.join(addon, *mdl.split('/')); a, b = block(text, cls); body = text[a:b]; done = {}
        # the .vmdl keeps the lab's file name (m14_auto/m14.vmdl)
        if not os.path.exists(at): mdl = 'models/weapons/mv/%s/%s.vmdl' % (folder, folder.split('_')[0]); at = os.path.join(addon, *mdl.split('/'))
        if not os.path.exists(at): rows.append(dict(cls=cls, name=name, side='look', edits={'model': 'stock (%s not built)' % mdl})); continue
        if muzzle is None: muzzle = float(open(os.path.join(os.path.dirname(at), folder + '_muzzle.txt')).read().split()[0])
        todo = [('m_szWorldModel', r'[^\n]*', 'resource_name:"%s"' % mdl), ('m_vecMuzzlePos0', r'\[ [-\d.]+', '[ %.3f' % muzzle)] + [(k, r'[^\n]*', v) for k, v in keys.items()]
        for k, old, new in todo:
            m = re.search(r'\n\t\t\t?%s = (%s)' % (k, old), body)      # (three tabs: a shot sound inside m_aShootSounds)
            if not m: bad.append('%s: key %s not in the entry' % (cls, k)); continue
            done[k] = '%s -> %s' % (m.group(1), new); body = body[:m.start(1)] + new + body[m.end(1):]
        text = text[:a] + body + text[b:]; rows.append(dict(cls=cls, name=name, side='look', edits=done))
    return text, rows, bad


def same_numbers(base, out):
    """the classes that only got a look: everything but the look's keys as in the base entry"""
    bad = []
    for cls, (name, _, _, keys) in LOOK.items():
        if cls in W or cls in AS: continue
        drop = re.compile(r'\n\t\t\t?(?:%s) = [^\n]*' % '|'.join(('m_szWorldModel', 'm_vecMuzzlePos0') + tuple(keys)))
        (a, b), (a2, b2) = block(base, cls), block(out, cls)
        if drop.sub('', base[a:b]) != drop.sub('', out[a2:b2]): bad.append('%s: more than the look differs from the stock entry' % cls)
        else: print('%-22s %-24s stock numbers' % (cls, name))
    for cls, (name, folder, _, _) in LOOK.items():      # skink52's rule: what the model is, the class does
        (a, b), rifle = block(out, cls), folder.split('_')[0] in BOLT_GUNS; auto = 'm_bIsFullAuto = true' in out[a:b]
        if (cls in BOLT_CLASSES) != rifle: bad.append('%s: %s breaks the rule bolt-action rifles on the bolt-action classes, and nowhere else' % (cls, name))
        elif auto != (not rifle and cls not in ('weapon_glock', 'weapon_hkp2000')): bad.append('%s: %s and m_bIsFullAuto = %s do not go together' % (cls, name, auto))
    return bad


def side_muzzle(base, addon, cls, folder):
    """m_vecMuzzlePos0's first number for our barrel: CS2's own, moved by as much as the model's muzzle_flash lies elsewhere"""
    stock = {'weapon_ssg08': 'weapon_snip_ssg08', 'weapon_awp': 'weapon_snip_awp'}[cls]; at = lambda p: float(re.search(r'name = "muzzle_flash".*?relative_origin = \[([^,]*),', open(p, encoding='utf-8').read(), re.S)[1])
    a, b = block(base, cls); m0 = float(re.search(r'm_vecMuzzlePos0 = \[ ([-\d.]+)', base[a:b])[1])
    return m0 + at(os.path.join(addon, 'models/weapons/mv/%s/%s.vmdl' % (folder, folder))) - at('D:/work/gunlab/stock/%s.vmdl' % stock)


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    addon = os.path.abspath(args[0] if args else os.path.join(HERE, '..', 'out', 'addon'))
    base = argv[argv.index('--base') + 1] if '--base' in argv else BASE
    if '--base' in argv: args = [a for a in args if a != base]
    text = open(base, encoding='utf-8').read()
    if not text.startswith('<!-- kv3'): raise SystemExit('mv_weapons: %s is not a kv3 text vdata' % base)
    out, rows, bad = apply(text, addon)
    for cls in STOCK:  # the S2 loadout classes must come out byte-identical to the base entry
        if cls in W: bad.append('%s: an S2 loadout class is edited (keep it stock)' % cls); continue
        a, b = block(text, cls); a2, b2 = block(out, cls)
        if text[a:b] != out[a2:b2]: bad.append('%s: entry differs from the stock base' % cls)
        else: print('%-22s %-24s stock (S2 loadout)' % (cls, '-'))
    bad += same_numbers(text, out)
    for r in rows:
        print('%-22s %-24s %-22s %s' % (r['cls'], r['name'], r['side'], ', '.join('%s %s' % (k.replace('m_', ''), v) for k, v in r['edits'].items())))
    for b in bad: print('PROBLEM:', b)
    if bad: sys.exit(1)
    if '--check' in argv: return
    if SUBCLASS_TEST:                                   # playtest 13: one more entry under a number, for the server test of weapon subclasses: our M14 whole, nothing else changes
        head = '\n\tweapon_sg556 = '; a = out.index(head) + len(head); b = out.index('\n\t}', a) + 3; key = '"%s"' % SUBCLASS_TEST
        if out.count(head) != 1 or key + ' =' in out: raise SystemExit('mv_weapons: the entry %s cannot be made' % key)
        out = out[:b] + '\n\t' + key + ' = ' + out[a:b] + out[b:]; print('one more entry %s: a copy of weapon_sg556 (%d bytes)' % (key, b - a))
    for num, (cls, folder) in SIDES.items():
        mdl = 'models/weapons/mv/%s/%s.vmdl' % (folder, folder); key = '"%s"' % num
        if not os.path.exists(os.path.join(addon, *mdl.split('/'))): print('%s: %s not built, no entry' % (key, folder)); continue
        head = '\n\t%s = ' % cls; a = out.index(head) + len(head); b = out.index('\n\t}', a) + 3; e, n = re.subn(r'(\n\t\tm_szWorldModel = )[^\n]*', lambda m: m[1] + 'resource_name:"%s"' % mdl, out[a:b])
        if n != 1 or key + ' =' in out: raise SystemExit('mv_weapons: the entry %s cannot be made' % key)
        e, n = re.subn(r'(\n\t\tm_vecMuzzlePos0 = \[ )[-\d.]+', lambda m: m[1] + '%.3f' % side_muzzle(text, addon, cls, folder), e); assert n == 1
        out = out[:b] + '\n\t' + key + ' = ' + e + out[b:]; print('one more entry %s: %s as %s' % (key, cls, folder))
    dst = os.path.join(addon, 'scripts', 'weapons.vdata'); os.makedirs(os.path.dirname(dst), exist_ok=True)
    open(dst, 'w', encoding='utf-8', newline='\n').write(out)
    json.dump(rows, open(os.path.join(HERE, '..', 'out', 'weapons.json'), 'w'), indent=1)
    print('wrote %s (%d classes edited, %d bytes)' % (dst, len({r['cls'] for r in rows if r['edits']}), len(out)))


if __name__ == '__main__':
    main(sys.argv[1:])
