"""Mark IV wreck: the track frames' inner faces back (2 Dec 2026, skink52: see-through faces on one of the tanks).

p_wreck.hidden_tank_faces dropped every face pressed together at |y| 50 (hull side against frame), but the frames are 40 u longer than
the hull at both ends and higher round the curves, so from a trench you looked through the missing inner face into the frame's back
faces. This adds them to each LOD's SMD from the frame's own outer face (same outline, same part of the atlas, mirrored), so no texture
is baked again. p_wreck drops only the hull's sides now (its hull is 0.6 u narrower a side), so a later rebuild is right by itself.

usage: python tools/fix_wreck_tank.py [--src <models/tw/wreck_tank>] [--out out/step18/addon/models/tw/wreck_tank]
Level: simulated (back-face render). AI-generated (Claude) for skink52.
"""
import argparse, os, shutil
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = r'C:\source1\links\content_addons\mg_trenchwarfare\models\tw\wreck_tank'
IN, OUTER, TOL = 49.95, 76.0, 0.06


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--src', default=SRC); ap.add_argument('--out', default=os.path.join(HERE, '..', 'out', 'step18', 'addon', 'models', 'tw', 'wreck_tank'))
    a = ap.parse_args(); os.makedirs(a.out, exist_ok=True)
    src = open(os.path.join(a.src, 'wreck_tank_lod0.smd'), encoding='latin1').read().split('\n')
    i = src.index('triangles') + 1; caps = []
    while src[i].strip() != 'end':
        if src[i].strip().startswith('wreck_tank_main'):
            V = [src[i + k].split() for k in (1, 2, 3)]; P = np.array([[float(x) for x in v[1:4]] for v in V])
            n = np.cross(P[1] - P[0], P[2] - P[0]); l = np.linalg.norm(n)
            s = np.sign(P[0, 0])                                    # SMD x = -(model y): the frames' outer faces stand at |x| 76
            if l > 1e-9 and (abs(abs(P[:, 0]) - OUTER) < TOL).all() and n[0] * s / l > 0.99: caps.append((src[i], V, s, l / 2))
        i += 4
    area = {s: sum(c[3] for c in caps if c[2] == s) for s in (1.0, -1.0)}
    print('outer frame faces: %d triangles, area %s' % (len(caps), area))
    if min(area.values()) < 15000: raise SystemExit('the frame outlines are not whole (want > 15,000 sq u a side): nothing written')
    new = []
    for mat, V, s, _ in caps:
        new.append(mat)
        for v in (V[0], V[2], V[1]):
            w = list(v); w[1] = '%.6f' % (s * IN); w[4:7] = ['%.6f' % (-s), '0.000000', '0.000000']; new.append(' '.join(w))
    for f in ('wreck_tank_lod0.smd', 'wreck_tank_lod2d.smd', 'wreck_tank_lod4d.smd'):
        t = open(os.path.join(a.src, f), encoding='latin1').read().split('\n')
        k = len(t) - 1 - t[::-1].index('end')
        open(os.path.join(a.out, f), 'w', encoding='latin1', newline='\n').write('\n'.join(t[:k] + new + t[k:]))
        print(f, '+%d triangles' % len(caps))


if __name__ == '__main__': main()
