"""Checks a compiled map's baked light probes: is each volume lit the right way round?

Why (7 Dec 2026): a flood-filled volume whose origin was in the void or inside solid bakes inside out (cs16 nuke, mg_kohztec_course's
boulder walls). Hammer shows nothing wrong; the baked atlas does. In a right bake the probes in open air carry light and those inside
solid carry little; inside out it is the other way round. Needs no source map: the open air / solid test is probefix.Faces on the vmap.

usage: python -I tools/probebake.py <map .vpk> <map .vmap> [--s2v <Source2Viewer-CLI.exe>] [--samples 1500]
Prints per compiled volume the mean light (all 6 directions) of sampled probes in open air and inside solid, and how many air probes
carry no light at all. WRONG when over half the air probes are black (the bake reached none of them: 7 Dec 2026, mg_kohztec_course's
boulder volumes and the boulder-run volume, origins in the rock or the void, all 0.000). Air darker than solid is printed as a hint only:
CS2 fills probes inside solid from their neighbours, so that comparison is loose. Exit 1 on any WRONG.
A room lit only by lights that are not baked (no sky, no baked bounce) reads black too: mg_monsoon's lobby, black before and after
the 7 Dec fix, lit at run time. Check a WRONG against the build before the change before acting on it. Run it after a lighting build (stage D build, or build_maps.ps1 lighting).
Decodes the atlas and the entity lump with Source 2 Viewer CLI into a temp folder (as cs21.6 tools/probecheck.py does, whose EXR reader
this copies, so it runs from the PC tools folder alone). Probe k of a volume sits at origin + box_mins + (k + 0.5) * voxel; its atlas cell is light_probe_atlas_x/Y/Z + k; the
atlas holds 6 directions, slice = direction * depth + z.
"""
import argparse, glob, os, re, struct, subprocess, sys, tempfile, zlib
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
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
    vec = lambda s: [float(x) for x in s.strip('[] "').split(',' if ',' in s else None)]
    for blk in t.split('===='):
        if '"env_combined_light_probe_volume"' not in blk and '"env_light_probe_volume"' not in blk: continue
        def g(k):
            mm = re.search(r'\n%s\s+(.+)' % k, blk)
            return mm.group(1).strip() if mm else None
        try:
            out.append(dict(name=(g('targetname') or '').strip('"'), o=vec(g('origin')), mn=vec(g('box_mins')), vs=float(g('voxel_size').strip('"')),
                            n=[int(g('light_probe_size_%s' % a)) for a in 'xyz'], at=[int(g('light_probe_atlas_%s' % a)) for a in ('x', 'Y', 'Z')]))
        except (TypeError, AttributeError, ValueError):
            continue
    return out


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('vpk'); ap.add_argument('vmap'); ap.add_argument('--s2v', default=S2V)
    ap.add_argument('--samples', type=int, default=1500)
    a = ap.parse_args()
    import vmapedit, probefix
    name = os.path.splitext(os.path.basename(a.vpk))[0]
    tmp = tempfile.mkdtemp(prefix='probebake_')
    subprocess.run([a.s2v, '-i', a.vpk, '-f', 'maps/%s/lightmaps/env_light_probe_volume_atlas,maps/%s/entities/default_ents' % (name, name),
                    '-o', tmp, '-d', '-q'], check=True, capture_output=True)
    D = os.path.join(tmp, 'maps', name)
    V = volumes(os.path.join(D, 'entities', 'default_ents.vents'))
    ex = sorted(glob.glob(os.path.join(D, 'lightmaps', 'env_light_probe_volume_atlas_z*.exr')))
    if not V or not ex: sys.exit('no probe volumes or atlas in %s' % a.vpk)
    Z = len(ex) // 6
    F = probefix.Faces(vmapedit.Map(a.vmap)); rng = np.random.default_rng(1); cache = {}; wrong = 0
    def light(z, y, x):
        tot = 0.0
        for d in range(6):
            k = d * Z + z
            if k not in cache: e = read_exr(ex[k]); cache[k] = e['R'] + e['G'] + e['B']
            tot += float(cache[k][y, x])
        return tot / 6
    print('%s: %d probe volumes, atlas depth %d' % (name, len(V), Z))
    for v in sorted(V, key=lambda v: (v['name'], v['o'])):
        n = np.array(v['n']); k = min(a.samples, int(np.prod(n)))
        ii = np.stack([rng.integers(0, m, k) for m in n], 1)
        P = np.array(v['o']) + v['mn'] + (ii + .5) * v['vs']
        air = []; solid = []
        for p, i in zip(P, ii):
            st = F.state(p)[0]
            if st not in ('air', 'solid'): continue
            (air if st == 'air' else solid).append(light(v['at'][2] + i[2], v['at'][1] + i[1], v['at'][0] + i[0]))
        ma = np.mean(air) if air else float('nan'); msol = np.mean(solid) if solid else float('nan')
        black = float(np.mean(np.array(air) <= 1e-4)) if air else float('nan')
        bad = len(air) >= 5 and black > .5; wrong += bad
        print('  %-28s origin %-24s %3dx%3dx%3d @%g  air %4d light %.3f black %3.0f%% | solid %4d light %.3f%s' % (
            v['name'][:28] or '(unnamed)', ' '.join('%g' % round(x) for x in v['o']), n[0], n[1], n[2], v['vs'], len(air), ma, 100 * black, len(solid), msol,
            '   <-- WRONG (no light reached it)' if bad else ('   (air darker than solid)' if len(solid) >= 10 and ma < msol else '')))
    print('%s: %s' % (name, '%d probe volumes WRONG' % wrong if wrong else 'probe bake OK'))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
