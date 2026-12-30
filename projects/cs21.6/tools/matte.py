"""Roughness for the 1.6 textures. 1.6 had no shine; convert_map.py wrote CS2's default roughness (0.5) into every material until 30 Dec 2026, a satin sheen
on roofs, sand and brick (skink52 saw it on inferno's tiles). What a texture is made of stands in the player's own cstrike/sound/materials.txt (1.6's footstep list).

usage: python tools/matte.py <Half-Life/cstrike> <addon content folder> [...] [--apply]        sets TextureRoughness in materials/cs16/**.vmat where it is still the default
Only the materials need a compile: the light bake reads colours, not roughness. textures.py writes the values itself now. AI-generated (Claude) for skink52."""
import glob, os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'goldsrc'))
# values: medians of CS2's own materials of the same kind (docs/porting/pipeline.md, pbr), metal and tile a little duller, as 1.6 drew them flat
KIND = {'C': .96, 'D': .96, 'S': .96, 'W': .96, 'M': .75, 'G': .75, 'V': .7, 'T': .8, 'P': .7, 'Y': .4}
DEFAULT = '"materials/default/default_rough.tga"'


def kinds(cstrike):
    """{first 12 letters of the texture, upper case: letter}: 1.6 compares no more than that"""
    out = {}
    for f in (os.path.join(cstrike, '..', 'valve', 'sound', 'materials.txt'), os.path.join(cstrike, 'sound', 'materials.txt')):
        if os.path.exists(f):
            for l in open(f, encoding='latin-1'):
                m = re.match(r'\s*([A-Z])\s+(\S+)', l.split('//')[0])
                if m: out[m[2].upper()[:12]] = m[1]
    return out


def rough(name, K):
    """name: the 1.6 texture. 1.6 drops -0 +0 and one of { ! ~ and blank before it looks"""
    n = name.upper(); n = n[2:] if n[:1] in '-+' else n; n = n[1:] if n[:1] in '{!~ ' else n
    if 'ROOF' in n: return .96                      # clay tiles: 1.6 lists them with the bathroom tiles, for the footsteps
    return KIND.get(K.get(n[:12], 'C'), .96)


def line(v): return '"[%.6f %.6f %.6f 0.000000]"' % (v, v, v)


if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if a != '--apply']; K = kinds(A[0]); go = '--apply' in sys.argv
    for d in A[1:]:
        n = 0; C = {}
        for p in glob.glob(os.path.join(d, 'materials/cs16/**/*.vmat'), recursive=True):
            t = open(p, encoding='utf-8').read(); m = re.match(r'// CS 1\.6 (?:texture|decal|picture) (.+)', t)
            if DEFAULT not in t or not m: continue
            v = rough(m[1].strip(), K); C[v] = C.get(v, 0) + 1; n += 1
            if go:
                with open(p, 'w', encoding='utf-8', newline='\n') as f: f.write(t.replace('TextureRoughness ' + DEFAULT, 'TextureRoughness ' + line(v)))
        print('%s: %d materials%s, roughness %s' % (os.path.basename(d.rstrip('/\\')), n, '' if go else ' would change', dict(sorted(C.items()))))
