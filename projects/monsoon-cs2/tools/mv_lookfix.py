"""mg_monsoon: small look fixes on assets that no build step makes any more (imported models), fix round of 23 Dec 2026.

usage: python tools/mv_lookfix.py <addon content dir> [taro] [roots]   writes the fixed files into the addon (run it after an import, before
                                                                    the compile; running it again changes nothing)

taro   models/mv/ext/rs_taro (29 plants on the map) glowed emerald beside every other plant: its leaf picture is a bright, saturated green
       (measured mean of the leaves 78 143 71 sRGB, where Valve's own taro has 94 114 66), and its material was 15 % metal, which
       tints every reflection green. The picture is brought to the leaf tones of Valve's taro (darker, half the green excess; veins, spots
       and contrast stay), the stems a little paler than the leaves, metalness 0, and the leaves get a rain-wet sheen by roughness alone.
roots  Valve's root curtain hr_aztec_banyan_medium_roots_01 is an open shell: tipped down the river banks its insides (not drawn from
       behind) were see-through. Writes a wrapper with every face doubled, turned round; mv_foliage_lod.py swaps it in.
AI-generated (Claude) for skink52. Not seen in CS2.
"""
import os, re, sys
import numpy as np

TARO = 'materials/models/mv/ext/rs_taro/t_taroroot_d'
LEAF, STEM = (76.0, 101.0, 52.0), (103.0, 122.0, 72.0)      # target means, sRGB
STEM_U = 0.735                                              # the picture's right strip is the stem


def taro(addon):
    from PIL import Image
    p = os.path.join(addon, TARO); src = np.asarray(Image.open(p + '_color.png').convert('RGB'), np.float32)
    tr = np.asarray(Image.open(p + '_trans.png').convert('L').resize(src.shape[1::-1])) > 128; out = src.copy(); x = np.arange(src.shape[1]) / src.shape[1]
    for sel, want in ((x < STEM_U, LEAF), (x >= STEM_U, STEM)):
        a = src[:, sel]; mean = a[tr[:, sel]].mean(0); lum = a @ np.array([0.2126, 0.7152, 0.0722], np.float32); lm = float(lum[tr[:, sel]].mean())
        # light and dark by the picture's own luminance, colour half from the target and half from the picture's own hue differences
        k = (lum / lm)[..., None]; own = a / np.maximum(mean, 1.0); out[:, sel] = np.array(want, np.float32) * (0.5 * k + 0.5 * own)
    Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).save(p + '_mv_color.png')
    s = open(p + '.vmat', encoding='utf-8').read()
    s = re.sub(r'(TextureColor ")[^"]*"', r'\1%s_mv_color.png"' % TARO, s); s = re.sub(r'(g_flMetalness ")[^"]*"', r'\g<1>0.000"', s)
    if 'mv_lookfix' not in s: s = s.replace('\nLayer0', ' (colour and metalness: tools/mv_lookfix.py)\nLayer0', 1)
    open(p + '.vmat', 'w', encoding='utf-8', newline='\n').write(s)
    got = np.asarray(Image.open(p + '_mv_color.png'), np.float32); print('taro: leaves %s -> %s' % (np.round(src[:, x < STEM_U][tr[:, x < STEM_U]].mean(0)), np.round(got[:, x < STEM_U][tr[:, x < STEM_U]].mean(0))))
    return [TARO + '.vmat', TARO + '_mv_color.png']


ROOTS = 'models/props/de_aztec/hr_aztec/aztec_foliage/hr_aztec_banyan_medium_roots_01'
ROOTS_2S = 'models/mv/foliage_lod/hr_aztec_banyan_medium_roots_01_2s'


def _double(path):
    """every face of a decompiled DMX mesh a second time: turned round, normals turned, 0.15 u in under the first -> triangles before"""
    import dmx as D
    head, els = D.read(path); n_tri = 0
    if not any('normal$0' in e.attrs for e in els if e.type == 'DmeVertexData'): return 0          # a physics mesh: as it is
    for vd in [e for e in els if e.type == 'DmeVertexData']:
        fmt = vd['vertexFormat'].items; N = len(vd[fmt[0] + 'Indices'].items); jc = int(vd.get('jointCount', 0) or 0)
        ni = np.asarray(vd['normal$0Indices'].items); pi = np.asarray(vd['position$0Indices'].items); nv = np.asarray(vd['normal$0'].items, np.float32); pv = np.asarray(vd['position$0'].items, np.float32)
        for k in fmt:
            a, ix = vd[k], vd[k + 'Indices']; val = np.asarray(a.items); idx = np.asarray(ix.items)
            if k == 'position$0': new = pv[pi] - 0.15 * nv[ni]
            elif k == 'normal$0': new = -nv[ni]
            else:
                ix.items = np.concatenate([idx, idx]).astype('<i4'); continue
            a.items = np.concatenate([val, new]).astype('<f4'); ix.items = np.concatenate([idx, len(val) + np.arange(len(idx))]).astype('<i4')
        for ms in [e for e in els if e.type == 'DmeMesh' and e.get('currentState') is vd or e.type == 'DmeMesh' and vd in e['baseStates'].items]:
            for fs in ms['faceSets'].items:
                f = np.asarray(fs['faces'].items); loops = np.split(f, np.nonzero(f == -1)[0] + 1); back = [np.r_[q[:-1][::-1] + N, -1] for q in loops if len(q) > 2]
                fs['faces'].items = np.concatenate([f] + back).astype('<i4'); n_tri += sum(len(q) - 3 for q in loops if len(q) > 2)
    D.write(path, els[0]); return n_tri


def roots(addon):
    """Valve's hr_aztec_banyan_medium_roots_01, drawn from both sides (see mv_foliage_lod.TWO_SIDED), under a name of our own"""
    import glob, shutil, subprocess, tempfile
    import mv_waterfall as WF
    out = os.path.join(addon, ROOTS_2S); nm = os.path.basename(ROOTS_2S); files = []
    with tempfile.TemporaryDirectory() as t:
        subprocess.run([WF.S2V, '-i', WF.PAK, '--vpk_filepath', ROOTS + '.vmdl_c', '-o', t, '-d'], capture_output=True)
        src = os.path.join(t, ROOTS + '.vmdl'); txt = open(src, encoding='utf-8').read(); os.makedirs(out, exist_ok=True)
        for f in sorted(glob.glob(os.path.join(t, os.path.dirname(ROOTS), '*.dmx'))):
            b = os.path.basename(f); n = _double(f)
            if 'models/' + b in txt or b in txt: shutil.copy(f, os.path.join(out, b)); files.append('%s/%s' % (ROOTS_2S, b)); print('roots: %s, %d triangles doubled' % (b, n))
        txt = txt.replace(os.path.dirname(ROOTS) + '/', ROOTS_2S + '/')
        open(os.path.join(out, nm + '.vmdl'), 'w', encoding='utf-8', newline='\n').write(txt); files.append('%s/%s.vmdl' % (ROOTS_2S, nm))
    return files


FIXES = dict(taro=taro, roots=roots)
if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: raise SystemExit(__doc__)
    for n in (a[1:] or FIXES):
        for f in FIXES[n](a[0]): print('wrote', f)
