#!/usr/bin/env python3
"""check_guns.py: the script, scripts/weapons.vdata, the gun models and the credits are of one build. The script hands out weapon CLASSES, the
vdata gives each class its model and magazine, and a model fits only the class whose skeleton it was built on: one of the three from another
build shows the wrong gun, an ERROR model or a gun that comes apart in the hand. Reads only; compiles nothing.

usage: python tools/check_guns.py --list out/step9/deploy_files.txt     what the addon will hold after that deploy: a file the merged list names is
                                                                        read from its source, every other file from the addon (the deploy gate)
       python tools/check_guns.py [--root <content root> ...]           the first root that has a file wins; default: the content addon as it is now
       python tools/check_guns.py --game [<game addon>]                 after the build: the COMPILED weapons.vdata_c and gun models against the addon
       python tools/check_guns.py --balance [--vdata <file>]            damage, time to kill and rounds a second of the rifles, from the vdata
What tells a new gun (made in code, tools/build_step33.py) from the old one at the same path: the old six use materials/models/weapons/ww1/scope/.
Exit: 0 all agree, 1 something does not (each named), 2 no vdata. Level: computed. AI-generated (Claude) for skink52.
"""
import argparse, math, os, re, sys

PROJ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTENT = os.environ.get('TW_CONTENT', r'C:\source1\links\content_addons\mg_trenchwarfare')
GAME = os.environ.get('TW_GAME', r'C:\source1\links\game_addons\mg_trenchwarfare')
WW1 = 'models/weapons/ww1/'
VDATA, DESC = 'scripts/weapons.vdata', 'mg_trenchwarfare STEAM DESCRIPTION.txt'
# class -> CONFIG table and team, name on the HUD, model folder, skeleton, magazine, spare magazines, zoom steps
GUNS = {
    'weapon_awp':     ('INF_RIFLE', 2, 'Gewehr 98', 'gewehr98', 'awp', 5, 6, 2),
    'weapon_ssg08':   ('INF_RIFLE', 3, 'Lee-Enfield', 'lee_enfield', 'ssg08', 10, 5, 2),
    'weapon_glock':   ('INF_PISTOL', 2, None, 'luger_p08', 'glock18', 8, 4, 0),
    'weapon_hkp2000': ('INF_PISTOL', 3, None, 'colt_m1911', 'hkp2000', 7, 4, 0),
    'weapon_scar20':  ('UPGRADE', 2, 'Mondragon self-loader', 'mondragon_m1908', 'scar20', 20, 4, 2),
    'weapon_g3sg1':   ('UPGRADE', 3, 'Winchester 1907', 'winchester_1907', 'g3sg1', 20, 4, 2),
}
# the same on both streak rifles, so that neither side is better off (the reload is the stock animation's and is not)
EVEN = ('m_nDamage', 'm_flCycleTime', 'm_flArmorRatio', 'm_flRangeModifier', 'm_flHeadshotMultiplier', 'm_flFlinchVelocityModifierLarge', 'm_flFlinchVelocityModifierSmall')
OLD_CREDITS = ('MaX3Dd', 'Isager', 'lawlordp', 'Burdock', 'Moony_State', 'DilanMendozaHer')      # authors of the six models that went


def vdata_class(text, cls):
    """{key: value text} of one top-level weapon entry (its first occurrence of each key)"""
    m = re.search(r'^\t%s = *\r?\n\t\{(.*?)^\t\}' % cls, text, re.S | re.M)
    out = {}
    for k, v in re.findall(r'^\t\t(\w+) = (\S.*?)\r?$', m.group(1) if m else '', re.M): out.setdefault(k, v)
    return out


def nums(v): return [float(x) for x in re.findall(r'-?\d+(?:\.\d+)?', v or '')]
def raw(p): return open(p, 'rb').read()
def text(p): return raw(p).decode('utf-8', 'replace')


def config():
    s = text(os.path.join(PROJ, 'src', 'modules', '00_config.js'))
    return {k: {int(t): v for t, v in re.findall(r'(\d): "([^"]*)"', re.search(r'\b%s: \{([^}]*)\}' % k, s).group(1))}
            for k in ('INF_RIFLE', 'INF_PISTOL', 'UPGRADE', 'RIFLE_NAME', 'UPGRADE_NAME')}


class Files:
    """where a file of the addon comes from: find(rel) -> (path, origin) or (None, None)"""
    def __init__(self, roots, lst=None):
        self.roots, self.rows = roots, {}
        if lst:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from deploy_tw import parse_list
            lines = open(lst, encoding='utf-8-sig').read().split('\n')
            for r in parse_list(lst):
                src = r['src'] or ('out/game/' if r['side'] == 'game' else 'out/addon/') + r['rel']; whole = lines[r['line'] - 1].split('<-')[-1].strip()
                if os.path.isfile(os.path.join(PROJ, whole)): src = whole      # the merged list writes a source with spaces without quotes, as deploy_addon.py reads it
                self.rows[(r['side'], r['rel'].lower())] = src

    def find(self, rel, side='content'):
        src = self.rows.get((side, rel.lower()))
        if src:                                                  # listed: its source counts even when that file is missing
            p = os.path.join(PROJ, *src.split('/')); m = re.match(r'out/step\d+/', src)
            return (p if os.path.isfile(p) else None), m.group(0) if m else 'out/'
        for r in ([GAME] if side == 'game' else self.roots):
            p = os.path.join(r, *rel.split('/'))
            if os.path.isfile(p): return p, r
        return None, None


def model(fs, m, cls, skel, bad):
    """one gun: its vmdl, its magazine and everything they name are there, from one place, and of the new kind"""
    todo, seen, bones = [m, m[:-5] + '_mag.vmdl'], {}, None
    while todo:
        f = todo.pop()
        if f in seen: continue
        p, origin = fs.find(f)
        if not p: bad.append('model: %s is nowhere (%s)' % (f, cls)); seen[f] = None; continue
        seen[f] = origin
        if f.endswith('.png') or '_anim_' in f: continue
        b = raw(p).decode('latin-1')
        if f == m: bones = sorted(set(re.findall(r'animation/skeletons/weapons/(\w+)\.vnmskel', b)))
        todo += re.findall(r'(?:models|materials/models)/weapons/ww1/[\w/]+\.(?:vmdl|dmx|vmat|png)', b)
    if bones is not None and bones != [skel]: bad.append('model: %s is built on the skeleton of %s, %s needs %s: an older build of the gun?' % (m, bones or '?', cls, skel))
    if any('/ww1/scope/' in f for f in seen): bad.append('model: %s uses materials/models/weapons/ww1/scope/: that is the OLD model (converted from Sketchfab), %s' % (m, seen.get(m)))
    where = sorted({str(o) for o in seen.values() if o})
    if len(where) > 1: bad.append('model: the files of %s come from %s: half old, half new' % (m, ' and '.join(where)))
    return len(seen)


def check(fs):
    vpath, vorigin = fs.find(VDATA)
    if not vpath: print('no %s' % VDATA); return 2
    print('vdata: %s' % vpath)
    bad, notes, cfg, vd = [], [], config(), text(vpath)
    if any(os.path.isfile(os.path.join(r, VDATA + '_c')) for r in fs.roots): bad.append('%s_c lies in the content folder: the game takes that one' % VDATA)
    for cls, (table, team, name, folder, skel, clip, spare, zoom) in GUNS.items():
        n0 = len(bad); k = vdata_class(vd, cls); m = WW1 + '%s/%s.vmdl' % (folder, folder); names = cfg.get(table.replace('INF_', '') + '_NAME', {})
        if cfg[table].get(team) != cls: bad.append('script: %s[%d] is %s, want %s' % (table, team, cfg[table].get(team), cls))
        if name and names.get(team) != name: bad.append('script: %s is called %s, want %s' % (cls, names.get(team), name))
        if k.get('m_szWorldModel') != 'resource_name:"%s"' % m: bad.append('vdata: %s shows %s, want %s' % (cls, k.get('m_szWorldModel'), m))
        if 'weapons/%s.vnmskel' % skel not in k.get('m_szAnimSkeleton', ''): bad.append('vdata: %s has skeleton %s' % (cls, k.get('m_szAnimSkeleton')))
        want = {'m_iMaxClip1': clip, 'm_nPrimaryReserveAmmoMax': spare, 'm_nZoomLevels': zoom}
        if zoom: want['m_bHideViewModelWhenZoomed'] = 'true'
        for key, w in want.items():
            if k.get(key) != str(w): bad.append('vdata: %s %s is %s, want %s' % (cls, key, k.get(key), w))
        n = model(fs, m, cls, skel, bad)
        print('  %-4s %-15s %-22s %s (%d files)' % ('ok' if len(bad) == n0 else 'BAD', cls, name or folder, m, n))
    a, b = vdata_class(vd, 'weapon_scar20'), vdata_class(vd, 'weapon_g3sg1')
    bad += ['vdata: %s differs between the streak rifles: T %s, CT %s' % (q, a.get(q), b.get(q)) for q in EVEN if a.get(q) != b.get(q)]
    for side, f in (('content', 'CREDITS.txt'), ('game', 'CREDITS.txt'), ('content', DESC)):
        p, o = fs.find(f, side)
        if not p: bad.append('credits: no %s (%s)' % (f, side)); continue
        t = text(p); old = [w for w in OLD_CREDITS if w in t]
        if old or 'Winchester 1907' not in t: bad.append('credits: %s (%s, from %s) is the one of the old guns: names %s' % (f, side, o, ', '.join(old) or 'no Winchester 1907'))
    left = [d for d in (WW1 + 'lewis_mk1', 'materials/' + WW1 + 'lewis_mk1', 'materials/' + WW1 + 'scope') for r in (CONTENT, GAME) if os.path.isdir(os.path.join(r, *d.split('/')))]
    if left: notes.append('the old guns\' folders are still in the addon roots (%s): the deploy never deletes; remove them by hand before an upload' % ', '.join(sorted(set(left))))
    return tell(bad, notes, 'do not deploy script, vdata, guns or credits one without the other', 'script, vdata, models and credits agree')


def tell(bad, notes, what, good):
    for n in notes: print('note ' + n)
    for b in bad: print('FAIL ' + b)
    print('check_guns: %s' % ('%d problem(s): %s' % (len(bad), what) if bad else good)); return 1 if bad else 0


def compiled(fs, game):
    """after the build. The strings of a vdata_c are compressed (searching the file for a name proves nothing), so it is decoded"""
    sys.path.insert(0, os.path.join(PROJ, '..', '..', 'create', 's2')); import kv3bin
    vpath, _ = fs.find(VDATA); c = os.path.join(game, VDATA + '_c'); bad = []
    if not vpath or not os.path.isfile(c): print('no %s, or no compiled one at %s' % (VDATA, c)); return 2
    old = lambda p, q: os.path.getmtime(p) < os.path.getmtime(q) - 2
    if old(c, vpath): bad.append('%s_c is older than its source: compile it (resourcecompiler -f -i on the source)' % VDATA)
    vd, got, n = text(vpath), kv3bin.decode_resource(raw(c)), 0
    for cls, (_, _, _, folder, skel, *_) in GUNS.items():
        g = got.get(cls) or {}; diff = []
        for k, v in vdata_class(vd, cls).items():
            w = g.get(k)
            if isinstance(w, bool): same = v == str(w).lower()
            elif isinstance(w, (int, float)): same = len(nums(v)) == 1 and abs(nums(v)[0] - w) < 1e-4
            elif isinstance(w, str): same = v[v.find('"'):].strip('"') == w or v == w
            elif isinstance(w, list) and v.startswith('[') and v.endswith(']') and all(isinstance(x, (int, float)) for x in w): same = [round(x, 4) for x in nums(v)] == [round(x, 4) for x in w]
            elif w is None: same = False
            else: continue
            n += 1
            if not same: diff.append('%s %s, source %s' % (k, w, v))
        if diff: bad.append('%s_c: %s: %s' % (VDATA, cls, '; '.join(diff[:6]) + (' and %d more' % (len(diff) - 6) if len(diff) > 6 else '')))
        for m in (WW1 + '%s/%s.vmdl' % (folder, folder), WW1 + '%s/%s_mag.vmdl' % (folder, folder)):
            src, _ = fs.find(m); p = os.path.join(game, *(m + '_c').split('/'))
            if not src: bad.append('model: no source %s' % m)
            if not os.path.isfile(p): bad.append('model: %s_c is not there' % m); continue
            if src and old(p, src): bad.append('model: %s_c is older than its source' % m)
            refs = [r[1] for r in kv3bin.rerl(raw(p))]; sk = [r for r in refs if r.endswith('.vnmskel')]
            if any('/ww1/scope/' in r for r in refs): bad.append('model: %s_c is the OLD gun (scope materials)' % m)
            if not m.endswith('_mag.vmdl') and sk != ['animation/skeletons/weapons/%s.vnmskel' % skel]: bad.append('model: %s_c is built on %s, want %s' % (m, sk, skel))
            bad += ['model: %s_c needs %s_c, not there' % (m, r) for r in refs if '/ww1/' in r and not os.path.isfile(os.path.join(game, *(r + '_c').split('/')))]
    print('compiled: %s, %d values compared' % (c, n))
    return tell(bad, [], 'the game would not show what the addon says', 'the compiled weapons.vdata and guns are those of the addon')


def balance(vd):
    """CS2's damage rule: damage x range modifier ^ (distance / 500) x hit group; on armoured parts x armour ratio / 2"""
    print('%-14s %-22s %6s %5s %9s %7s | %s | %s' % ('class', 'gun', 'damage', 'clip', 's / shot', 'reload', 'chest shots (seconds) at 600 / 1800 / 3300 u, armour', 'hits a second held up, magazines included'))
    for cls in ('weapon_awp', 'weapon_ssg08', 'weapon_scar20', 'weapon_g3sg1'):
        k = vdata_class(vd, cls); d, cyc, rm, ar = (nums(k[x])[0] for x in ('m_nDamage', 'm_flCycleTime', 'm_flRangeModifier', 'm_flArmorRatio'))
        clip, rel = int(k['m_iMaxClip1']), nums(k['m_flDisallowAttackAfterReloadStartDuration'])[0]
        def ttk(dist, armour):
            n = math.ceil(100 / (d * rm ** (dist / 500) * (min(1, ar / 2) if armour else 1))); return '%d (%.2f)' % (n, (n - 1) * cyc)
        print('%-14s %-22s %6g %5d %9g %7.2f | %s | %.2f' % (cls, GUNS[cls][2], d, clip, cyc, rel, ' / '.join(ttk(x, True) for x in (600, 1800, 3300)), clip / ((clip - 1) * cyc + rel)))
    a, b = vdata_class(vd, 'weapon_scar20'), vdata_class(vd, 'weapon_g3sg1')
    print('the two streak rifles differ in (scar20 T / g3sg1 CT):')
    for key in sorted(set(a) | set(b)):
        if a.get(key) != b.get(key) and re.search(r'fl|_n|_i|_b', key) and 'sz' not in key: print('  %-46s %s / %s' % (key, a.get(key), b.get(key)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--list'); ap.add_argument('--root', action='append'); ap.add_argument('--game', nargs='?', const=GAME); ap.add_argument('--vdata'); ap.add_argument('--balance', action='store_true')
    a = ap.parse_args(); fs = Files(a.root or [CONTENT], a.list)
    if a.balance:
        v = a.vdata or fs.find(VDATA)[0]; print('vdata: %s' % v); balance(text(v)); return 0
    return compiled(fs, a.game) if a.game else check(fs)


if __name__ == '__main__': sys.exit(main())
