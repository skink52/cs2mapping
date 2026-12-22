"""make_look.py: writes out/content/lighting/postprocessing/mg_tanklab/thermal.vpost, the "heat" look of probe G3 (CONTRACT.md 5).
usage: python map/make_look.py [--check]          --check: exit 1 when the file is missing or stale

A 32^3 colour table: brightness -> dark blue-grey ... white, with more contrast in the middle; colour is thrown away. Written with REPO
tools/postfx.py (identity_lut, lut_layer, vpost), whose table layer was compile tested on 23 Nov 2026. This look itself was neither
compiled nor seen in CS2. It is a brightness look, not real heat: a pawn in the shade stays dark. AI-generated (Claude) for skink52."""
import os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping') + '/tools')
import numpy as np
import postfx

OUT = os.path.join(ROOT, 'out', 'content', 'lighting', 'postprocessing', 'mg_tanklab', 'thermal.vpost')
# brightness in -> r, g, b out (0..1)
STOPS = np.array([[0.00, 0.030, 0.045, 0.075], [0.18, 0.080, 0.105, 0.150], [0.40, 0.270, 0.310, 0.370], [0.60, 0.620, 0.650, 0.690],
                  [0.80, 0.900, 0.915, 0.930], [1.00, 1.000, 1.000, 1.000]])


def table():
    t = postfx.identity_lut(); y = t @ np.array([0.2126, 0.7152, 0.0722])
    return np.stack([np.interp(y, STOPS[:, 0], STOPS[:, k]) for k in (1, 2, 3)], -1).astype(np.float32)


if __name__ == '__main__':
    lut = table(); grey = lut[np.arange(32), np.arange(32), np.arange(32)]
    assert lut.shape == (32, 32, 32, 3) and (np.diff(grey, axis=0) > 0).all() and lut.min() >= 0 and lut.max() <= 1
    txt = postfx.vpost([postfx.lut_layer(lut)])
    if '--check' in sys.argv:
        ok = os.path.exists(OUT) and open(OUT, encoding='utf-8').read() == txt
        print('thermal.vpost is current' if ok else 'thermal.vpost is missing or stale'); sys.exit(0 if ok else 1)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8', newline='\n') as f: f.write(txt)
    print('%s: %d KB, black -> %s, mid -> %s, white -> %s' % (os.path.relpath(OUT, ROOT), len(txt) // 1024, *(np.round(grey[i] * 255).astype(int).tolist() for i in (0, 16, 31))))
