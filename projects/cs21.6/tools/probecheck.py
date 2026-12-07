"""Checks a compiled arena map's baked light probes against the 1.6 map: sun per probe tile, and sky light from above.

Why (7 Dec 2026, r15): guns were dark in sunlit spots. Decoding the probe atlas showed what the bake had done (four nuke tiles
inside out) where looking at the map in Hammer could not.

usage: python -I tools/probecheck.py <map .vpk> <1.6 map .bsp> <_gen/maps.json> [--s2v <Source2Viewer-CLI.exe>]
Exit 1 when a volume's sun agreement is under 0.9 (WRONG). Run it after every lighting build of an arena map, before deploying
or uploading it (README, "Checks"); tools/build_all.sh runs the vmap side of it (mapsanity --light) before the build.
Decodes the probe atlases and the entity lump with Source 2 Viewer CLI into a temp folder, then prints per probe volume how often
its baked sun (dlshd) agrees with a sun ray traced through the 1.6 hull at sampled probes in playable air (good: over 0.9), and the
up-facing probe light under open sky. That colour mixes sky and ground bounce: a pale sky over bright sand (dust2) reads orange
(blue/red 0.5) with the sky light there; compare the blue channel between maps rather than the ratio (7 Dec: dust2 0.15, nuke 0.17 in shadow).
Probe k of a volume sits at origin + box_mins + (k + 0.5) * voxel; its atlas cell is light_probe_atlas_x/Y/Z + k (checked 7 Dec).
The atlas holds 6 directions, slice = direction * depth + z; direction 4 is up (+z).
"""
import argparse, glob, json, math, os, re, struct, subprocess, sys, tempfile, zlib
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'goldsrc'))
from bsp import BSP   # noqa: E402

S2V = 'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe'


def read_exr(path):
    """half-float EXR, no / ZIPS / ZIP compression (what Source 2 Viewer writes): {channel: HxW float32}"""
    d = open(path, 'rb').read(); o = 8; hdr = {}
    while d[o] != 0:
        e = d.index(b'\0', o); name = d[o:e].decode(); o = e + 1
        e = d.index(b'\0', o); o = e + 1
        n, = struct.unpack_from('<i', d, o); o += 4; hdr[name] = d[o:o + n]; o += n
    o += 1
    ch = []; c = hdr['channels']; p = 0
    while c[p] != 0:
        e = c.index(b'\0', p); ch.append(c[p:e].decode()); p = e + 1 + 16
    x0, y0, x1, y1 = struct.unpack('<4i', hdr['dataWindow']); W, H = x1 - x0 + 1, y1 - y0 + 1
    comp = hdr['compression'][0]; lpc = {0: 1, 2: 1, 3: 16}[comp]
    offs = struct.unpack_from('<%dQ' % ((H + lpc - 1) // lpc), d, o)
    out = {nm: np.zeros((H, W), np.float32) for nm in ch}
    for off in offs:
        y, sz = struct.unpack_from('<ii', d, off); raw = d[off + 8: off + 8 + sz]; nl = min(lpc, y1 - y + 1)
        if comp in (2, 3) and sz < nl * W * 2 * len(ch):
            t = np.frombuffer(zlib.decompress(raw), np.uint8).astype(np.int64)
            t[1:] -= 128; t = (np.cumsum(t) & 255).astype(np.uint8); h = (len(t) + 1) // 2
            u = np.empty(len(t), np.uint8); u[0::2] = t[:h]; u[1::2] = t[h:]; raw = u.tobytes()
        a = np.frombuffer(raw, np.float16).reshape(nl, len(ch), W)
        for k, nm in enumerate(ch): out[nm][y - y0: y - y0 + nl] = a[:, k]
    return out


def volumes(vents):
    t = open(vents, encoding='utf-8', errors='replace').read(); out = []
    vec = lambda s: [float(x) for x in s.strip('[] ').split(',')]
    for blk in t.split('===='):
        if '"env_combined_light_probe_volume"' not in blk: continue
        g = lambda k: re.search(r'\n%s\s+(.+)' % k, blk).group(1).strip()
        out.append(dict(name=g('targetname').strip('"').replace('[PR#]', ''), o=vec(g('origin')), mn=vec(g('box_mins')),
                        vs=float(g('voxel_size').strip('"')), n=[int(g('light_probe_size_%s' % a)) for a in 'xyz'],
                        at=[int(g('light_probe_atlas_%s' % a)) for a in ('x', 'Y', 'Z')]))
    sun = next(b for b in t.split('====') if '"light_environment"' in b)
    ang = [float(x) for x in re.search(r'\nangles\s+\[(.+)\]', sun).group(1).split(',')]
    p, y = math.radians(ang[0]), math.radians(ang[1])
    return out, np.array([-math.cos(p) * math.cos(y), -math.cos(p) * math.sin(y), math.sin(p)])


def trace(b, P, d, step=6.0, far=8000.0):
    """1: the ray from P toward the sun reaches sky in the 1.6 hull, 0: it hits solid, -1: P not in air"""
    res = np.full(len(P), -9, np.int8); res[b.point_contents(P, 0) != -1] = -1
    act = res == -9; t = step
    while act.any() and t < far:
        idx = np.where(act)[0]; c = b.point_contents(P[idx] + d * t, 0)
        res[idx[c == -6]] = 1; res[idx[c == -2]] = 0; act = res == -9; t += step
    res[res == -9] = 1
    return res


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('vpk'); ap.add_argument('bsp'); ap.add_argument('mapsjson'); ap.add_argument('--s2v', default=S2V)
    a = ap.parse_args()
    md = json.load(open(a.mapsjson))['maps'][0]; off = np.array(md['offset'], float); name = 'cs16_' + md['key']
    tmp = tempfile.mkdtemp(prefix='probecheck_')
    subprocess.run([a.s2v, '-i', a.vpk, '-f', 'maps/%s/lightmaps/env_light_probe_volume_atlas,maps/%s/entities/default_ents' % (name, name),
                    '-o', tmp, '-d', '-q'], check=True, capture_output=True)
    D = os.path.join(tmp, 'maps', name)
    V, sun = volumes(os.path.join(D, 'entities', 'default_ents.vents'))
    sh = sorted(glob.glob(os.path.join(D, 'lightmaps', 'env_light_probe_volume_atlas_dlshd_z*.png')))
    A = np.stack([np.asarray(Image.open(f))[..., 0] for f in sh]).astype(float) / 255; Z = len(sh)
    b = BSP(a.bsp); rng = np.random.default_rng(1); ups = []; wrong = 0
    print('%s: %d probe volumes, atlas %s, sun toward %s' % (name, len(V), 'x'.join(map(str, A.shape[::-1])), sun.round(2)))
    for v in sorted(V, key=lambda v: v['name']):
        n = np.array(v['n']); lo = np.array(v['o']) + v['mn']
        ii = np.stack([rng.integers(0, k, 12000) for k in n], 1)
        P = lo + (ii + .5) * v['vs'] - off
        s = trace(b, P, sun); m = s >= 0
        at = np.array(v['at']) + ii; val = A[at[:, 2], at[:, 1], at[:, 0]]
        agree = ((val[m] < .5) == (s[m] == 1)).mean() if m.any() else float('nan')
        bad = m.any() and not agree > .9; wrong += bad
        print('  %-24s origin %-28s air samples %5d  sun agreement %.3f%s' % (v['name'], ' '.join('%g' % x for x in v['o']), m.sum(), agree,
              '   <-- WRONG' if bad else ''))
        # up-facing light under open sky
        up = (s == 1)
        for k in np.where(up)[0][:400]:
            col = P[k] + np.outer(np.arange(8, 3000, 16.0), (0, 0, 1)); c = b.point_contents(col, 0)
            first = next((x for x in c if x != -1), -6)
            if first == -6: ups.append((v, ii[k]))
    rgb = []; cache = {}
    for v, k in ups[::max(1, len(ups) // 600)]:
        z = v['at'][2] + k[2]
        if z not in cache: cache[z] = read_exr(os.path.join(D, 'lightmaps', 'env_light_probe_volume_atlas_z%03d.exr' % (4 * Z + z)))
        e = cache[z]
        rgb.append([e[c][v['at'][1] + k[1], v['at'][0] + k[0]] for c in 'RGB'])
    if rgb:
        r = np.array(rgb).mean(0)
        print('  up-facing probe light under open sky (%d sunlit probes): rgb %s' % (len(rgb), r.round(3)))
    print('%s: %s' % (name, '%d probe volumes WRONG (baked sun disagrees with the map)' % wrong if wrong else 'probe sun OK'))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
