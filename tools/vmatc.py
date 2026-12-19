"""Compiled CS2 material (vmat_c) -> editable vmat, so stock materials can be copied and tuned (e.g. csgo_water_fancy water for a 3D skybox blend).

  python3 vmatc.py <pak01_dir.vpk> <material path, e.g. materials/liquids/nuke_water.vmat> <out.vmat>   (the needed pak01_NNN.vpk next to the dir file)

parse() reads the resource's DATA block with kv3bin.py (create/s2/kv3bin.py in the repo; on the PC, sync-pc copies it next to this file):
binary KV3 v1-v5, LZ4 or zstd. Before 20 Dec 2026 this file had its own KV3 v5-only reader. Offline read of stock pak01 on 20 Dec 2026
(every 40th vmat_c, 586 files): the old reader failed on 289, and on 14 of the 297 it read it returned misaligned values (e.g.
m_shaderName = 1, param names as keys) where kv3bin consumed every lane exactly and gave the expected shader, params and
attributes; kv3bin read all 586. (A researcher's earlier sample reported the old reader failing on 33 of 60.) Node is only needed now for zstd-compressed files, and only when Python has no zstd (3.14+ or libzstd).
Textures are written as the compiled param pointing at the compiled file (g_tFoo "...vtex_c"): the stock texture is used as is. Int/float/vector params keep their g_ names.
"""
import sys, os

_HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (_HERE, os.path.join(_HERE, '..', 'create', 's2')):     # the PC copy sits next to this file; the repo's is in create/s2
    if os.path.isfile(os.path.join(_p, 'kv3bin.py')):
        if _p not in sys.path: sys.path.append(_p)
        break
import kv3bin   # noqa: E402

lz4_block = kv3bin.lz4_block          # tools/vtexc.py uses it when the lz4 package is not installed


def data_block(d):
    """the raw DATA block of a compiled resource (None if it has none)"""
    return kv3bin.read_block(d, 'DATA')


def parse(d):
    """a vmat_c file's bytes -> its DATA block as Python values (m_shaderName, m_intParams, m_textureParams, ...)"""
    return kv3bin.decode_resource(d)


def to_vmat(kv, src=''):
    L = ['// %s, decompiled by vmatc.py' % (src or kv.get('m_materialName', '')), 'Layer0', '{', '\tshader "%s"' % kv['m_shaderName'], '']
    for p in kv.get('m_intParams') or []: L.append('\t%s %d' % (p['m_name'], p['m_nValue']))
    for p in kv.get('m_floatParams') or []: L.append('\t%s "%.6f"' % (p['m_name'], p['m_flValue']))
    for p in kv.get('m_vectorParams') or []:
        if p['m_name'].startswith('Texture'): continue          # default colours of unset texture inputs
        L.append('\t%s "[%s]"' % (p['m_name'], ' '.join('%.6f' % x for x in p['m_value'])))
    for p in kv.get('m_textureParams') or []:    # a compiled texture has to be named with its _c extension ("An output texture can only point to a .vtex_c file")
        v = p['m_pValue']; L.append('\t%s "%s"' % (p['m_name'], v + '_c' if v.endswith('.vtex') else v))
    attrs = [(a['m_name'], a['m_nValue']) for a in kv.get('m_intAttributes') or [] if not a['m_name'].startswith('Representative')]
    if attrs: L += ['', '\tAttributes', '\t{'] + ['\t\t%s "%d"' % a for a in attrs] + ['\t}']
    sattrs = [(a['m_name'], a['m_value']) for a in kv.get('m_stringAttributes') or []]
    if sattrs: L += ['', '\tSystemAttributes', '\t{'] + ['\t\t%s "%s"' % a for a in sattrs] + ['\t}']
    return '\n'.join(L + ['}', ''])


def set_param(text, name, value):
    """replace (or add) one param line in a vmat written by to_vmat"""
    import re
    line = '\t%s %s' % (name, value)
    if re.search(r'^\t%s ' % re.escape(name), text, re.M):
        return re.sub(r'^\t%s .*$' % re.escape(name), lambda _: line, text, flags=re.M)
    i = text.index('\tshader ')
    j = text.index('\n', i) + 1
    return text[:j] + line + '\n' + text[j:]


def read_vpk_file(dir_vpk, path):
    import vpk
    v = vpk.VPK(dir_vpk); f = path.lower().replace('\\', '/')
    arc = v.archive_of(f)
    d = os.path.dirname(dir_vpk); base = os.path.basename(dir_vpk).replace('_dir.vpk', '')
    return v.read(f, {arc: os.path.join(d, '%s_%03d.vpk' % (base, arc))} if arc is not None and arc != 0x7fff else {})


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    a = sys.argv[1:]
    mat = a[1] if a[1].endswith('_c') else a[1] + '_c'
    kv = parse(read_vpk_file(a[0], mat))
    open(a[2], 'w', encoding='utf-8').write(to_vmat(kv, mat))
    print('wrote', a[2])
