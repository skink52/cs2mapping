"""Halve chosen texture sources of an addon, so the compiled map downloads smaller: the same picture CS2 would show one mip further away.

usage: python create/texture_shrink.py <content addon> --list <list.txt>                 what it would do (writes nothing)
       python create/texture_shrink.py <content addon> --list <list.txt> --apply [--vmats out.txt] [--game <game addon>]
options: --max 1024      longest side a listed picture may have (default); it is halved until it fits, never enlarged
         --vmats <file>  writes the absolute paths of every .vmat that names a changed picture: the -filelist for resourcecompiler
         --game <dir>    with --vmats: only materials that have a .vmat_c there (a pruned addon stays pruned)
         --jobs 8

The list holds one addon path per line (materials/.../x_normal.png); '#' starts a comment. Keep it in the project: a deploy that copies the
full-size pictures into the addon again undoes the change, so run this after the deploy and before the material compile. Running it twice
changes nothing.

How a picture is halved (box filter, 2 x 2): colour (the slot name in the .vmat has Color) in linear light, normals averaged and made
unit length again, everything else as it is. That is what the compiler does for the next mip, so a halved texture looks as the old one did
from twice the distance. Compiled names stay the same (their hash comes from the settings, not from the pixels): models and maps need no compile.

What to put on the list: measure texels per world unit first. Tried on three maps (30 Dec 2026): props with 5 or more texels per unit
before halving looked the same with normal / roughness / AO halved and slightly softer with the colour halved; below that leave them
alone (a tank body had 2-4). Left out there: ground, first-person arms, gun colours, signs with text. In csgo_complex metalness and alpha are
packed with the colour, so halve them together or not at all. Pictures over 2048 are cut to 2048 by the compiler already.

Level: compiled. AI-generated code for skink52's cs2mapping. Licence: PolyForm Noncommercial 1.0.0 (see LICENSE)."""
import argparse, os, re, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None


def lin(a): a = a / 255.; return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)
def srgb(a): return np.where(a <= .0031308, a * 12.92, 1.055 * np.maximum(a, 0) ** (1 / 2.4) - .055) * 255.


def halve(im, kind, limit):
    """Image -> Image no larger than limit on its longest side; kind: color, normal or data"""
    if im.mode == 'P': im = im.convert('RGBA' if 'transparency' in im.info else 'RGB')
    if im.mode not in ('L', 'LA', 'RGB', 'RGBA'): raise ValueError('mode %s is not handled' % im.mode)
    mode = im.mode; a = np.asarray(im).astype('f8'); a = a[..., None] if a.ndim == 2 else a; n = 3 if a.shape[2] >= 3 else 1
    if kind == 'color': a = np.concatenate([lin(a[..., :n]), a[..., n:]], 2)
    if kind == 'normal' and n == 3: a = np.concatenate([a[..., :3] / 127.5 - 1, a[..., 3:]], 2)
    while max(a.shape[:2]) > limit:
        if a.shape[0] % 2 or a.shape[1] % 2: raise ValueError('odd size %s' % (a.shape[:2],))
        a = (a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2]) / 4
    if kind == 'color': a = np.concatenate([srgb(a[..., :n]), a[..., n:]], 2)
    if kind == 'normal' and n == 3:
        v = a[..., :3]; a = np.concatenate([(v / np.maximum(np.linalg.norm(v, axis=2, keepdims=True), 1e-6) + 1) * 127.5, a[..., 3:]], 2)
    a = np.clip(a + .5, 0, 255).astype('u1'); return Image.fromarray(a[..., 0] if a.shape[2] == 1 else a, mode)


def uses(addon):
    """-> {picture: set of slots}, {picture: set of vmats}; addon paths, lower case"""
    S, V = {}, {}
    for b, _, fs in os.walk(addon):
        for f in fs:
            if not f.endswith('.vmat'): continue
            p = os.path.join(b, f).replace('\\', '/')
            with open(p, encoding='utf8', errors='replace') as h: t = h.read()
            for k, v in re.findall(r'"?(\w*Texture\w*)"?\s+"([^"]+\.(?:png|tga))"', t):
                S.setdefault(v.lower(), set()).add(k); V.setdefault(v.lower(), set()).add(p)
    return S, V


def one(job):
    p, kind, limit = job
    try:
        with Image.open(p) as im: old = im.size; new = halve(im, kind, limit)
        q = p + '.tmp'; new.save(q, 'PNG', compress_level=4); os.replace(q, p); return p, old, new.size, None
    except (OSError, ValueError) as e: return p, None, None, str(e)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('addon'); ap.add_argument('--list', required=True)
    ap.add_argument('--max', type=int, default=1024); ap.add_argument('--apply', action='store_true'); ap.add_argument('--vmats'); ap.add_argument('--game')
    ap.add_argument('--jobs', type=int, default=8); a = ap.parse_args(argv)
    with open(a.list, encoding='utf8') as h: L = [x.split('#')[0].strip() for x in h]
    L = [x for x in L if x]; S, V = uses(a.addon); jobs, V2, bad = [], set(), 0
    for r in L:
        p = os.path.join(a.addon, r).replace('\\', '/')
        if '..' in r.split('/') or not os.path.isfile(p) or r.lower() not in S: print('  not there or in no .vmat: %s' % r); bad += 1; continue
        V2 |= V[r.lower()]
        with Image.open(p) as im: z = im.size
        if max(z) <= a.max: continue
        s = S[r.lower()]; jobs.append((p, 'color' if any('Color' in k for k in s) else 'normal' if any('Normal' in k for k in s) else 'data', a.max))
    print('%d pictures on the list, %d to halve, %d at %d or below already' % (len(L), len(jobs), len(L) - len(jobs) - bad, a.max))
    if a.apply and jobs:
        with ProcessPoolExecutor(a.jobs) as ex:
            for i, (p, o, n, e) in enumerate(ex.map(one, jobs, chunksize=2), 1):
                if e: print('  FAILED %s: %s' % (p, e)); bad += 1
                if i % 50 == 0 or i == len(jobs): print('  %d / %d' % (i, len(jobs)), flush=True)
    if a.vmats:
        W = sorted(v for v in V2 if not a.game or os.path.isfile(os.path.join(a.game, os.path.relpath(v, a.addon))[:-5] + '.vmat_c'))
        with open(a.vmats, 'w', newline='\n') as h: h.write(''.join(os.path.abspath(v) + '\n' for v in W))
        print('%d materials to compile -> %s' % (len(W), a.vmats))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
