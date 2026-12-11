"""Step 25 (11 Dec 2026, trench dressing): writes the crater scorch materials (tools/p_craters.py) and the distant gun flash particles
(tools/p_gunflash.py) to out/step25/addon, checks the dressing models are built (TW_OUT=out/step25/addon tools/build_all_props.py revet_wattle
revet_wattle_128 revet_hurdle revet_hurdle_128 tl_telepole tl_telepole_end) and stages copies in out/addon (the gate reads models there), and writes out/step25/deploy_files.txt for deploy_tw.py.
The map itself comes from the chain (stage 8d_dress, tools/patch_dress.py); the rumble's event tw.gunflash_boom is in the vsndevts
that tools/sounds.py rebuilds into out/addon.

usage: python tools/dress_assets.py
After the deploy FORCE-compile every vmdl, vmat and vpcf in the list, the vsndevts and the script (resourcecompiler -f -i).
AI-generated (Claude) for skink52.
"""
import os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
OUT = os.path.join(PROJ, 'out')
S25 = os.path.join(OUT, 'step25', 'addon')
MODELS = ('revet_wattle', 'revet_wattle_128', 'revet_hurdle', 'revet_hurdle_128', 'tl_telepole', 'tl_telepole_end')


def main():
    for t in ('p_craters.py', 'p_gunflash.py'):
        subprocess.run([sys.executable, os.path.join(HERE, t), S25], check=True)
    rel = lambda p: os.path.relpath(p, PROJ).replace('\\', '/')
    L = ['# 11 Dec 2026: trench dressing (skink52\'s list): woven revetments and telegraph poles (tools/p_trench.py, tools/p_trenchlife.py),',
         '# crater scorch overlays (tools/p_craters.py), distant gun flashes (tools/p_gunflash.py; rigs from chain stage 8d_dress, the',
         '# rumble tw.gunflash_boom in the vsndevts), the script (74_weather: dawn / dusk rounds, gun flashes; 90_main: !crewlog).',
         '# FORCE-compile every vmdl, vmat, vpcf, the vsndevts and the script after the copy.',
         'maps/scripts/mg_trenchwarfare.js   <- src/mg_trenchwarfare.js',
         'soundevents/soundevents_addon.vsndevts   <- out/addon/soundevents/soundevents_addon.vsndevts']
    missing = []
    for n in MODELS:
        for sub in ('models/tw/%s' % n, 'materials/models/tw/%s' % n):
            d = os.path.join(S25, *sub.split('/'))
            if not os.path.isfile(os.path.join(S25, 'models', 'tw', n, n + '.vmdl')): missing.append(n); break
            st = os.path.join(OUT, 'addon', *sub.split('/'))          # staged in out/addon too: the gate's checks read models from there
            os.makedirs(st, exist_ok=True)
            for f in sorted(os.listdir(d)):
                shutil.copyfile(os.path.join(d, f), os.path.join(st, f))
                L.append('%s/%s   <- %s' % (sub, f, rel(os.path.join(d, f))))
    if missing: sys.exit('dress_assets: not built: %s (TW_OUT=out/step25/addon python tools/build_all_props.py %s)' % (', '.join(sorted(set(missing))), ' '.join(MODELS)))
    # (materials/models/tw/stock/bark_maple.vmat, which build_all_props also writes, is NOT listed: the live one is different)
    for sub in ('materials/tw/craters', 'particles/tw'):
        d = os.path.join(S25, *sub.split('/'))
        for f in sorted(os.listdir(d)):
            if sub == 'particles/tw' and not f.startswith('tw_gunflash'): continue
            L.append('%s/%s   <- %s' % (sub, f, rel(os.path.join(d, f))))
    lst = os.path.join(OUT, 'step25', 'deploy_files.txt')
    open(lst, 'w', encoding='utf-8', newline='\n').write('\n'.join(L) + '\n')
    print('dress_assets: %d lines -> %s' % (len(L) - 4, lst))


if __name__ == '__main__':
    main()
