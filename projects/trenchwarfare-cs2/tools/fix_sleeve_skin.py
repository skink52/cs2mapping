"""Skin left on the first-person sleeves (1 Dec 2026, skink52: pink teeth on the left cuff).
The Tripo arm was split into hand and sleeve per triangle (arms.py: 2 of 3 corners skin = hand), so the sleeve kept triangles that
reach over the hem into the hand's part of the texture, and hem triangles whose texels are partly skin.
 - teeth: sleeve triangles that are mostly skin AND have an open edge are dropped (repeated until none are left);
 - texels: every skin texel (grown by GROW px, for the mip levels) takes the cloth round it. The hand itself is a stock CS2 glove, so
   nothing else uses those texels.
usage: python tools/fix_sleeve_skin.py <sleeves.dmx> <color.png> <out dmx> <out png>"""
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import binary_dilation, distance_transform_edt, gaussian_filter
import dmx9

GROW, SAMPLES, TOOTH = 10, 12, 0.3


def skin_mask(C):
    C = C.astype(int); r, g, b = C[..., 0], C[..., 1], C[..., 2]
    return (r - g > 22) & (r - g > (g - b) * 1.2) & (r > 90)


def faces_of(me):
    out = []
    for k, fs in enumerate(me['faceSets']):
        cur = []
        for i in fs['faces']:
            if i < 0: out.append((k, cur)); cur = []
            else: cur.append(i)
    return out


def skin_share(me, faces, mask):
    vd = me['currentState']; ti = np.array(vd['texcoord$0Indices']); uv = np.array(vd['texcoord$0']); H, W = mask.shape
    assert all(len(f) == 3 for _, f in faces)
    k = SAMPLES
    bc = np.array([(i + 1 / 3, j + 1 / 3) for i in range(k) for j in range(k - i)]) / k; bc = np.c_[bc, 1 - bc.sum(1)]
    X = np.einsum('kc,tcd->tkd', bc, uv[ti[np.array([f for _, f in faces])]])
    return mask[np.clip((X[..., 1] * H).astype(int), 0, H - 1), np.clip((X[..., 0] * W).astype(int), 0, W - 1)].mean(1)


def main(dmx_in, png_in, dmx_out, png_out):
    im = np.asarray(Image.open(png_in).convert('RGB')); mask = skin_mask(im)
    d = dmx9.DMX.load(dmx_in)
    for me in [e for e in d.elements if e.type == 'DmeMesh']:
        faces = faces_of(me); share = skin_share(me, faces, mask)
        pi = np.array(me['currentState']['position$0Indices']); P = np.round(np.array(me['currentState']['position$0']), 4)
        _, weld = np.unique(P, axis=0, return_inverse=True); weld = weld.ravel()
        keep = np.ones(len(faces), bool)
        while True:
            n = {}
            E = [[tuple(sorted((weld[pi[f[a]]], weld[pi[f[(a + 1) % 3]]]))) for a in range(3)] for _, f in faces]
            for i in np.nonzero(keep)[0]:
                for e in E[i]: n[e] = n.get(e, 0) + 1
            drop = [i for i in np.nonzero(keep)[0] if share[i] > TOOTH and any(n[e] == 1 for e in E[i])]
            if not drop: break
            keep[drop] = False
        for k, fs in enumerate(me['faceSets']):
            fs['faces'] = [x for i, (kk, f) in enumerate(faces) if kk == k and keep[i] for x in f + [-1]]
        print('%s: %d of %d triangles dropped; %d more had skin texels' % (me.name, (~keep).sum(), len(faces), (keep & (share > 0)).sum()))
    m = binary_dilation(mask, iterations=GROW)
    ny, nx = distance_transform_edt(m, return_distances=False, return_indices=True)       # nearest cloth, softened inside the patch
    f = im[ny, nx].astype(float)
    soft = np.stack([gaussian_filter(f[..., c], 5) for c in range(3)], -1)
    grain = (im - np.stack([gaussian_filter(im[..., c].astype(float), 5) for c in range(3)], -1)).mean(-1, keepdims=True).clip(-14, 14)
    out = np.where(m[..., None], soft + grain, im).clip(0, 255).astype(np.uint8)
    for _ in range(4):                                                                     # the grain may tip a texel back over
        bad = skin_mask(out) & m
        if not bad.any(): break
        out[bad] = soft[bad].clip(0, 255).astype(np.uint8)
    print('%s: %d skin texels, %d left' % (png_in[-20:], mask.sum(), skin_mask(out).sum()))
    d.save(dmx_out); Image.fromarray(out).save(png_out)


if __name__ == '__main__':
    main(*sys.argv[1:5])
