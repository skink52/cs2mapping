"""Step 18 (2 Dec 2026): the dressing stations' shelter (doubled iron, gap round the mouth: p_trench.shelter) and the Mark IV wreck's frame
faces (fix_wreck_tank) and the rain (p_rain), staged in out/step18/addon and in out/addon (the gate reads them there). Hulls are copied from the addon unchanged.

usage: python tools/build_step18.py
"""
import json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
S18 = os.path.join(PROJ, 'out', 'step18')
OUT = os.path.join(S18, 'addon')
os.environ['TW_OUT'] = OUT                 # before build_prop is imported: it reads its output root at import
sys.path.insert(0, HERE)
LM = set(json.load(open(os.path.join(PROJ, 'out', 'step14', 'lightmapped.json'))))
KEEP = ('models/tw/shelter/', 'models/tw/wreck_tank/', 'particles/tw/')


def main():
    import build_prop, p_trench, lod_decimate
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    build_prop.build('shelter', p_trench.specs()['shelter'], preview=False)
    lod_decimate.process(OUT, OUT, 'tw/shelter', set(), LM)
    subprocess.run([sys.executable, os.path.join(HERE, 'fix_wreck_tank.py'), '--out', os.path.join(OUT, 'models', 'tw', 'wreck_tank')], check=True)
    subprocess.run([sys.executable, os.path.join(HERE, 'p_rain.py'), OUT], check=True)
    L = ['# 2 Dec 2026: shelter (walls, mouth), wreck_tank (frame inner faces), rain; tools/build_step18.py']
    for r, _, fs in os.walk(OUT):
        for x in sorted(fs):
            p = os.path.relpath(os.path.join(r, x), OUT).replace(os.sep, '/')
            if not p.startswith(KEEP) or p.endswith('_lod1.smd'): continue
            L.append('%s <- out/step18/addon/%s' % (p, p))
            d = os.path.join(PROJ, 'out', 'addon', p); os.makedirs(os.path.dirname(d), exist_ok=True); shutil.copy(os.path.join(r, x), d)
    open(os.path.join(S18, 'deploy_files.txt'), 'w', newline='\n').write('\n'.join(L) + '\n')
    print('\n'.join(L))


if __name__ == '__main__': main()
