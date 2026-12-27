"""our own Vietnam guns from the gun lab into this map's addon (docs/WEAPONS.md "Our own guns").

usage: python mv_guns_in.py [<addon content out>] [--only m16a1,m60] [--check]      default ../out/addon

Source: the lab's scratch addon mv_gunlab (built by D:/work/gunlab/tools/gun_build.py, seen in CS2; MV_GUNLAB=<content dir> for another
place). Copies models/weapons/vn/<key> and materials/models/weapons/vn/<key> to .../weapons/mv/<name> and writes the new folder into the
.vmdl, .vmat and .dmx (binary DMX: the paths are zero-ended strings, nothing counts their length). GUNS: lab key -> folder here; the M14
is `m14_auto` because `m14` is the old semi-automatic marksman's gun on the SCAR-20's animations.
A gun the lab does not have yet is named and left out. --check: compares only, exit 1 on a difference or a file that names a missing one.
tools/mv_weapons.py gives the weapon classes these models; the classes keep a stock model as long as ours is not here. AI-generated (Claude)."""
import os, re, sys
from mv_gun_skins import groups, is_skin      # the skins (camo, gold) are not from the lab: their files stay, and the models get their groups

HERE = os.path.dirname(os.path.abspath(__file__))
ENV = os.environ.get('MV_GUNLAB'); LAB0 = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/content/csgo_addons/mv_gunlab'
GUNS = {'type56': 'type56', 'm14': 'm14_auto', 'm16a1': 'm16a1', 'xm177e2': 'xm177e2', 'm60': 'm60', 'tt33': 'tt33', 'rpd': 'rpd', 'mosin_pu': 'mosin_pu', 'm40': 'm40', 'thompson': 'thompson', 'swedish_k': 'swedish_k',
        'akm': 'akm', 'm70': 'm70', 'vz54': 'vz54'}      # (playtest 13: D:/work/monsoon_pt13/add_guns.sh brings these three)
# built beside the scratch addon (25 Dec 2026, a compiler was running): read from there. The scratch addon still holds the OLD first four; gun_build.py has the same table.
# Textures are copied as they are, nothing is converted here. gun_build.py's metal conversion is for m14 and tt33 only (its DARK_ALREADY: all others arrive dark non-metal)
BESIDE = {'thompson': 'lab_smg', 'swedish_k': 'lab_smg', 'm16a1': 'lab_polish', 'type56': 'lab_polish', 'xm177e2': 'lab_polish', 'm60': 'lab_polish', 'akm': 'lab_pt13', 'm70': 'lab_pt13', 'vz54': 'lab_pt13'}


def main(argv):
    only = next((a.split('=')[-1] if '=' in a else argv[i + 1] for i, a in enumerate(argv) if a.startswith('--only')), None)
    args = [a for a in argv if not a.startswith('--') and a != only]
    out = os.path.abspath(args[0] if args else os.path.join(HERE, '..', 'out', 'addon')); check = '--check' in argv; bad = 0
    for key, name in GUNS.items():
        if only and key not in only.split(','): continue
        LAB = ENV or ('D:/work/gunlab/' + BESIDE[key] if key in BESIDE else LAB0)
        if not os.path.isfile('%s/models/weapons/vn/%s/%s.vmdl' % (LAB, key, key)): print('%-8s not in the lab, left out' % key); continue
        a, b = b'models/weapons/vn/%s/' % key.encode(), b'models/weapons/mv/%s/' % name.encode(); n = size = diff = 0; named = set(); want = set()
        for top in ('models', 'materials/models'):
            src, dst = '%s/%s/weapons/vn/%s' % (LAB, top, key), '%s/%s/weapons/mv/%s' % (out, top, name)
            for f in sorted(os.listdir(src)):
                d = open(src + '/' + f, 'rb').read()
                if not f.endswith('.png'): d = d.replace(a, b)
                if f in (key + '.vmdl', key + '_mag.vmdl') and os.path.isfile('%s/materials/models/weapons/mv/%s/%s_gold.vmat' % (out, name, key)): d = groups(d, name, key)
                if b'weapons/vn/' in d and not f.endswith('.png'): print('PROBLEM %s/%s still names the lab folder' % (name, f)); bad += 1
                if f.endswith(('.vmdl', '.vmat', '.dmx')): named |= {x.decode() for x in re.findall(rb'(?:materials/)?models/weapons/mv/[a-z0-9_/]+\.[a-z]+', d)}
                p = '%s/%s' % (dst, f); same = os.path.isfile(p) and open(p, 'rb').read() == d; n += 1; size += len(d); want.add(os.path.normcase(os.path.normpath(p)))
                if not same:
                    diff += 1
                    if not check: os.makedirs(dst, exist_ok=True); open(p, 'wb').write(d)
            if os.path.isdir(dst): [print('PROBLEM %s/%s is not from the lab' % (dst, f)) for f in os.listdir(dst) if not is_skin(f, key) and os.path.normcase(os.path.normpath(dst + '/' + f)) not in want]
        gone = [x for x in sorted(named) if not os.path.isfile(out + '/' + x)]
        for x in gone: print('PROBLEM %s: names %s, which is not there' % (name, x))
        bad += len(gone) + (diff if check else 0)
        print('%-8s -> weapons/mv/%-9s %2d files, %5.1f MB, %s, %d paths named' % (key, name, n, size / 1e6, ('%d differ' if check else '%d written') % diff, len(named)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
