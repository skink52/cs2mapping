#!/usr/bin/env python3
"""The six guns made in code as ONE deploy step (23 Dec 2026): models and materials, scripts/weapons.vdata with the changed classes, CREDITS.txt and the Steam description, in out/step33/addon and out/addon,
with the list out/step33/deploy_files.txt. deploy_tw.py merges it LAST and then drops every weapon file of the earlier lists: 11, 12 and 19 hold the old guns, 10 the old credits, and without this step each
deploy would put them back.
usage: python tools/build_step33.py [--guns <folder>] [--vdata <weapons.vdata to start from>]
  --guns   an addon folder as tools/weapons/build_weapon.py leaves it: models/weapons/ww1/<gun>/ and materials/models/weapons/ww1/<gun>/ for all six; the Lewis gun and everything else in it is left out
  --vdata  default: the one in the content addon. Only the values in EDITS change (stock file otherwise, too large and not ours to keep in the repo); running it on a changed file is harmless
CREDITS.txt and the description are the code blocks of docs/WORKSHOP.md: change them there. Ends with tools/check_guns.py on the result. Level: files only, nothing compiled. AI-generated (Claude) for skink52."""
import argparse, hashlib, os, re, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PROJ = os.path.dirname(HERE); sys.path.insert(0, HERE)
import check_guns as CG            # noqa: E402
OUT = os.path.join(PROJ, 'out'); S = os.path.join(OUT, 'step33'); ADD = os.path.join(S, 'addon')
M = 'resource_name:"models/weapons/ww1/%s/%s.vmdl"'
# class -> key -> (value until 23 Dec 2026, value now). The two flinch values: stock's G3SG1 numbers on both, so that a hit of either streak rifle slows a man the same (stock SCAR-20: 0.35 / 0.4)
EDITS = {
    'weapon_g3sg1': {'m_szWorldModel': (M % (('mondragon_m1908',) * 2), M % (('winchester_1907',) * 2))},
    'weapon_scar20': {'m_iMaxClip1': ('47', '20'), 'm_nPrimaryReserveAmmoMax': ('2', '4'), 'm_bHideViewModelWhenZoomed': ('false', 'true'), 'm_nZoomLevels': ('0', '2'),
                      'm_flFlinchVelocityModifierLarge': ('0.35', '0.5'), 'm_flFlinchVelocityModifierSmall': ('0.4', '0.65'),
                      'm_szWorldModel': (M % (('lewis_mk1',) * 2), M % (('mondragon_m1908',) * 2))}}


def vdata(t):
    nl = '\r\n' if '\r\n' in t else '\n'; n = 0
    for c, keys in EDITS.items():
        a = t.index(nl + '\t' + c + ' = '); b = t.index(nl + '\t}' + nl, a); blk = t[a:b]
        for k, (old, new) in keys.items():
            f = [v for v in (old, new) if blk.count('\t\t%s = %s%s' % (k, v, nl)) == 1]
            if len(f) != 1: sys.exit('build_step33: %s %s is neither %s nor %s: somebody changed it, nothing staged' % (c, k, old, new))
            n += f[0] != new; blk = blk.replace('\t\t%s = %s%s' % (k, f[0], nl), '\t\t%s = %s%s' % (k, new, nl))
        t = t[:a] + blk + t[b:]
    return t, n


def block(head):
    t = open(os.path.join(PROJ, 'docs', 'WORKSHOP.md'), encoding='utf-8').read(); return re.search(r'^## %s\n.*?^```\n(.*?)^```$' % re.escape(head), t, re.S | re.M).group(1)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('--guns', default=os.path.join(S, 'source'), help='default out/step33/source: the guns of the live build with the straight rifles (26 Dec 2026). D:/work/twbig/guns_out/addon is OLDER (23 Dec): it would bring the first Colt back'); ap.add_argument('--vdata', default=os.path.join(CG.CONTENT, *CG.VDATA.split('/')))
    ap.add_argument('--necks', choices=('installed', 'thick', 'original'), default='thick', help='the four rifles\' stocks: installed = slim and bent, as in the build of 25 Dec 2026; thick = bent with the real thickness, skink52\'s choice of 26 Dec 2026; original = as first made (CS2\'s hand sinks in: it can\'t be moved by a map)')
    a = ap.parse_args(); sha = lambda b: hashlib.sha256(b.replace(b'\r\n', b'\n')).hexdigest(); credits, desc = block('CREDITS.txt'), block('Description (BBCode)')
    live, before = os.path.join(CG.CONTENT, CG.DESC), os.path.join(OUT, 'step10', 'addon', CG.DESC)
    if os.path.isfile(live) and os.path.isfile(before) and sha(CG.raw(live)) not in (sha(CG.raw(before)), sha(desc.encode('utf-8'))):
        sys.exit('build_step33: the Steam description in the addon was edited by hand; take that over into docs/WORKSHOP.md first. Nothing staged')
    new, n = vdata(open(a.vdata, encoding='utf-8', newline='').read()); src = {}
    for g in [q[3] for q in CG.GUNS.values()]:
        for d in ('models/weapons/ww1/' + g, 'materials/models/weapons/ww1/' + g):
            p = os.path.join(a.guns, *d.split('/')); fs = sorted(f for f in os.listdir(p) if not f.endswith('.txt')) if os.path.isdir(p) else []
            if not fs: sys.exit('build_step33: %s has no %s: all six guns or none, nothing staged' % (a.guns, d))
            for f in fs: src[d + '/' + f] = os.path.join(p, f)
    if os.path.isdir(ADD): shutil.rmtree(ADD)
    def put(rel, data=None):
        for r in (ADD, os.path.join(OUT, 'addon')):
            q = os.path.join(r, *rel.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True)
            if data is None: shutil.copyfile(src[rel], q)
            else: open(q, 'w', encoding='utf-8', newline='').write(data)
    for r in src: put(r)
    st = os.path.join(S, 'straight'); shutil.rmtree(st, ignore_errors=True)      # 25 Dec 2026: the wrists of the four rifles are bent into CS2's hand afterwards; the straight ones stay here
    for r in [r for r in src if re.search(r'(lee_enfield|gewehr98|mondragon_m1908|winchester_1907)_body(_lod\d)?\.dmx$', r)]: q = os.path.join(st, *r.split('/')); os.makedirs(os.path.dirname(q), exist_ok=True); shutil.copyfile(src[r], q); src[r] = os.path.join(ADD, *r.split('/'))
    og = os.path.join(S, a.necks)
    if not os.path.isdir(og): sys.exit('build_step33: out/step33/%s (the four rifles\' stocks) is missing' % a.necks)
    for d, _, fs in os.walk(og):
        for f in fs: shutil.copyfile(os.path.join(d, f), os.path.join(ADD, os.path.relpath(os.path.join(d, f), og)))
    # 25 Dec 2026: the skins camo, gold and camo2 (tools/gun_skins.py): material groups in the .vmdl files, three materials a gun. Painted on the bent guns: after a change of shape run source, paint and look again first
    sk = os.path.join(S, 'skins'); shutil.rmtree(sk, ignore_errors=True); subprocess.run([sys.executable, os.path.join(HERE, 'gun_skins.py'), 'stage', '--out', sk.replace('\\', '/')], check=True)
    for d, _, fs in os.walk(sk):
        for f in fs: q = os.path.join(d, f); r = os.path.relpath(q, sk).replace(os.sep, '/'); src[r] = os.path.join(ADD, *r.split('/')); os.makedirs(os.path.dirname(src[r]), exist_ok=True); shutil.copyfile(q, src[r])
    for r in src:
        if src[r].startswith(ADD): shutil.copyfile(src[r], os.path.join(OUT, 'addon', *r.split('/')))
    put(CG.VDATA, new); put('CREDITS.txt', credits); put(CG.DESC, desc)
    L = ['# step 33 (tools/build_step33.py): the six guns made in code, weapons.vdata, credits. All of it or nothing; deploy_tw.py drops the older weapon files'] + ['%s <- out/step33/addon/%s' % (r, r) for r in sorted(src) + [CG.VDATA, 'CREDITS.txt']]
    L += ['%s <- "out/step33/addon/%s"' % (CG.DESC, CG.DESC), 'game:CREDITS.txt <- out/step33/addon/CREDITS.txt']
    lst = os.path.join(S, 'deploy_files.txt'); open(lst, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('%d gun files, weapons.vdata (%d values changed), CREDITS.txt, description -> out/step33/deploy_files.txt' % (len(src), n)); return CG.check(CG.Files([CG.CONTENT], lst))


if __name__ == '__main__': sys.exit(main())
