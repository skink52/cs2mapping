"""Swap the minimap's lettering in seconds, to compare the two in CS2 (25 Dec 2026). AI-generated (Claude) for skink52.

make_radar.py leaves both beside the map: out/radar/names/ (flag letters with one short name each; the default) and out/radar/letters/ (big flag letters alone, the
names stand in the HUD's top bar), each with its .png and lossless .vtex (BGRA8888, one mip: the repo rule).

python radar_pick.py names|letters                     the picture and its .vtex into ../out/addon (the next compile takes it)
python radar_pick.py names|letters --game <addon>      also its compiled .vtex_c, when it was kept, into <addon>/panorama/images/overheadmaps (then load the map again)
python radar_pick.py keep names|letters --game <addon> keeps the .vtex_c that addon holds now as that lettering's
To compare: compile with `names`, keep names; pick letters, compile the .vtex alone, keep letters. After that every swap is one copy.
"""
import os, shutil, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', 'out', 'radar'); REL = 'panorama/images/overheadmaps'
STYLES = ('names', 'letters')


def keep(pictures, vtex, name):
    for st in STYLES:
        if st not in pictures: continue
        d = os.path.join(OUT, st); os.makedirs(d, exist_ok=True); pictures[st].save(os.path.join(d, name + '_radar_psd.png'), optimize=True)
        open(os.path.join(d, name + '_radar_psd.vtex'), 'w', newline='\n').write(vtex)
        c = os.path.join(d, name + '_radar_psd.vtex_c')
        if os.path.exists(c): os.remove(c)              # it was compiled from the picture before


def main(a):
    game = None
    if '--game' in a: i = a.index('--game'); game = a[i + 1]; a = a[:i] + a[i + 2:]
    st = a[-1] if a else ''
    if st not in STYLES or (a[0] == 'keep' and not game): print(__doc__); return 2
    d = os.path.join(OUT, st); n = 'mg_monsoon_radar_psd'; g = game and os.path.join(game, REL, n + '.vtex_c')
    if a[0] == 'keep': shutil.copy2(g, d); print('kept', g, '->', d); return 0
    to = os.path.join(HERE, '..', 'out', 'addon', REL); os.makedirs(to, exist_ok=True)
    for e in ('.png', '.vtex'): shutil.copy2(os.path.join(d, n + e), to)
    print('radar lettering:', st, '->', os.path.normpath(to))
    if g:
        c = os.path.join(d, n + '.vtex_c')
        if not os.path.exists(c): print('no compiled picture kept for', st, '(compile the .vtex, then `keep`)'); return 1
        shutil.copy2(c, g); print('and compiled ->', g, '(load the map again)')
    return 0


if __name__ == '__main__': sys.exit(main(sys.argv[1:]))
