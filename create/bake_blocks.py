"""Bakes a big map's light in small blocks, so that the graphics driver does not reset in the middle (AI-generated code).

    python bake_blocks.py <addon game folder>/_vrad3 [--block 512] [--hours 6]     run it beside the compile, start it before the light bake

resourcecompiler writes _vrad3/script-gpu.vrad3 and starts vrad3.exe, which bakes the lightmap in blocks of 1024 x 1024. On a heavy map one
submission to the card can take longer than Windows allows (2 s without a TdrDelay): VK_ERROR_DEVICE_LOST, five attempts, "Map build FAILED".
This waits for the script and rewrites it in place: the same lightmap in 512 blocks, four times as many, each a quarter of the work. The layout
(lightmap_info.dat: a chart number for every texel) is stored block by block too, so a copy in the new block order is written beside it and named
in the script; with the old order every wall and floor comes out black and striped, without any error message. vrad3 reads the script when it
starts; if it was faster than this, its first attempt may still fail and the next one uses the rewritten file.
Quality settings and lightmap size stay as they are. Found on mg_monsoon, 24 Dec 2026 (Arc B580, driver 32.0.101.8629): blocks of 1024 took
497 s or lost the device, blocks of 512 take 14 to 22 s. --once <file> rewrites one script and ends.
"""
import argparse, os, re, sys, time
import numpy as np


def reorder(info, w, h, old, new):
    """lightmap_info.dat (uint32 per texel, block after block, rows of blocks) from blocks of `old` to blocks of `new`"""
    a = np.frombuffer(info, '<u4')
    if a.size != w * h or w % old or h % old or old % new: raise ValueError('lightmap_info.dat: %d texels, expected %d x %d in blocks of %d' % (a.size, w, h, old))
    image = a.reshape(h // old, w // old, old, old).transpose(0, 2, 1, 3).reshape(h, w)
    return image.reshape(h // new, new, w // new, new).transpose(0, 2, 1, 3).reshape(-1).astype('<u4').tobytes()


def small_name(name, block): return '%s_%d%s' % (os.path.splitext(name)[0], block, os.path.splitext(name)[1])


def rewrite(text, block=512):
    """(the script with smaller blocks, layout file it named, w, h, old block size), or None when there is nothing to do"""
    nl = '\r\n' if '\r\n' in text else '\n'; t = text.replace('\r\n', '\n')
    m = re.search(r'^(lightmap_image_gpu (\d+) (\d+) )(\d+)[ \t]*$', t, re.M)
    if not m or int(m.group(4)) <= block: return None
    w, h, old = int(m.group(2)), int(m.group(3)), int(m.group(4))
    b = re.search(r'(?:^[ \t]*lightmap_load_block_gpu (\S+) \d+[ \t]*\n[ \t]*(lightmap_compute_block_gpu [^\n]*)\n)+', t, re.M)
    if not b: return None
    if b.group(0).count('lightmap_load_block_gpu') != -(-w // old) * -(-h // old): return None      # not the whole lightmap: leave it alone
    n = -(-w // block) * -(-h // block)
    runs = ''.join('    lightmap_load_block_gpu %s %d\n    %s\n' % (small_name(b.group(1), block), k, b.group(2).strip()) for k in range(n))
    t = t[:b.start()] + runs + t[b.end():]
    return re.sub(r'^(lightmap_image_gpu \d+ \d+ )\d+[ \t]*$', lambda q: q.group(1) + str(block), t, count=1, flags=re.M).replace('\n', nl), b.group(1), w, h, old


def fix(path, block):
    with open(path, encoding='utf-8', newline='') as f: s = f.read()
    if not s.rstrip(): return False
    r = rewrite(s, block)
    if r is None: return False
    r, info, w, h, old = r; folder = os.path.dirname(os.path.abspath(path))
    with open(os.path.join(folder, info), 'rb') as f: data = reorder(f.read(), w, h, old, block)      # first the layout, then the script that names it
    with open(os.path.join(folder, small_name(info, block)), 'wb') as f: f.write(data)
    with open(path, 'r+', encoding='utf-8', newline='') as f: f.write(r); f.truncate()
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('folder'); ap.add_argument('--block', type=int, default=512); ap.add_argument('--hours', type=float, default=6); ap.add_argument('--once', action='store_true')
    a = ap.parse_args()
    if a.once: print('rewritten' if fix(a.folder, a.block) else 'nothing to do'); return 0
    p = os.path.join(a.folder, 'script-gpu.vrad3'); end = time.time() + a.hours * 3600; print('waiting for', p, flush=True); seen = None
    while time.time() < end:
        try:
            st = os.stat(p).st_mtime_ns
            if st != seen:
                if fix(p, a.block): print(time.strftime('%H:%M:%S'), 'rewritten to blocks of', a.block, flush=True)
                seen = os.stat(p).st_mtime_ns
        except (OSError, ValueError) as e:
            if isinstance(e, ValueError): print('left alone:', e, flush=True); seen = st
            pass                                  # not there yet, or being written
        time.sleep(0.005)
    return 0


if __name__ == '__main__': sys.exit(main())
