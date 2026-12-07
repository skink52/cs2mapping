"""Sky faces as toolsskybox only: removes the moondome meshes and puts the toolsskybox shell back where it is missing.

Why (7 Dec 2026, r15, skink52: "we don't need moondomes anymore i think too if each map gets its own skybox"): with one map per
addon, CS2's own sky (env_sky on the toolsskybox faces) shows each map's 1.6 sky, so the moondome faces (`csgo_moondome.vfx`
showing the panorama, from when three maps shared one env_sky) are not needed. cs16_dust2 had also lost its toolsskybox shell in
a Hammer save. (Checked: neither changed the baked light much; dust2's bake gets sky light either way.)

usage: python -I tools/skyshell.py <in.vmap> <out.vmap> [<built.vmap>]
       <built.vmap>: the converter's output for the same map, to copy the toolsskybox meshes from when <in> has none.
       Never writes <in>; everything else in the map (Hammer edits included) is left as it is.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', '..', 'tools'))
import vmapedit   # noqa: E402

SHELL = 'materials/tools/toolsskybox.vmat'


def mats(m, n):
    md = m.g(n, b'meshData')
    if md is None: return set()
    return {x.decode() for x in next((v for k, t, v in m.E[md]['attrs'] if k == b'materials'), [])}


def meshes(m):
    return [(n, p) for n, p in m.walk() if m.type(n) == b'CMapMesh']


def main(src, dst, built=None):
    if os.path.abspath(src) == os.path.abspath(dst): sys.exit('refusing to overwrite the input')
    m = vmapedit.Map(src)
    dome = [n for n, p in meshes(m) if any(s.endswith('_moondome.vmat') for s in mats(m, n))]
    for n in dome: m.remove_node(n)
    shell = [n for n, p in meshes(m) if SHELL in mats(m, n)]
    added = 0
    if not shell:
        if not built: sys.exit('%s has no toolsskybox shell: give the built vmap to copy it from' % src)
        b = vmapedit.Map(built)
        memo = {}; nid = [m.next_node_id()]
        for n, p in meshes(b):
            if mats(b, n) == {SHELL} and (b.g(n, b'customVisGroup') or b'') == b'cs16_gen':
                j = m.import_subtree(b, n, memo, nid)
                vmapedit.dmx.geta(m.E[m.world], b'children')[2].append(j); added += 1
        if not added: sys.exit('no toolsskybox meshes in ' + built)
    m.prune()
    m.save(dst)
    print('%s: %d moondome meshes removed, toolsskybox shell %s' % (os.path.basename(src), len(dome),
          ('%d meshes kept' % len(shell)) if shell else ('%d meshes copied from the build' % added)))


if __name__ == '__main__':
    main(*sys.argv[1:4])
