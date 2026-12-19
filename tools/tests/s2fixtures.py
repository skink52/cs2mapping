"""Synthetic Source 2 fixtures built at test time with create/s2/kv3write.py: binary KV3 values, *_c resources, a material
(vmat_c) shaped like CS2's, and a one-file VPK. Nothing here is read from the game and no binary is committed. AI-generated.
"""
import os, struct, sys

TESTS = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(TESTS))
S2 = os.path.join(REPO, 'create', 's2')
for _p in (S2, os.path.join(REPO, 'create'), os.path.join(REPO, 'tools')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import kv3write as W   # noqa: E402
from kv3write import Typed, TypedArray   # noqa: E402,F401


def every_node_type():
    """a value holding each node type the writer emits, plus what kv3bin decodes it to"""
    blob_big = bytes((i * 31 + (i >> 9)) & 255 for i in range(40000))   # three LZ4 frames
    v = {
        'null': None, 'true': True, 'false': False,
        'bool_lane': Typed(W.BOOLEAN, True),
        'i64': -1234567890123, 'u64': Typed(W.UINT64, 2 ** 63 + 5), 'i64_0': 0, 'i64_1': 1,
        'dbl': 2.5, 'dbl_0': 0.0, 'dbl_1': 1.0,
        'i32': Typed(W.INT32, -7), 'u32': Typed(W.UINT32, 4000000000), 'f32': Typed(W.FLOAT, 0.5),
        'i16': Typed(W.INT16, -300), 'u16': Typed(W.UINT16, 60000), 'i8': Typed(W.INT8, -5), 'u8': Typed(W.UINT8, 200),
        'u32_0': Typed(W.UINT32_ZERO, 0), 'u32_1': Typed(W.UINT32_ONE, 1),
        'str': 'hello', 'empty': '', 'utf8': 'caf\u00e9',
        'blob': b'\x00\x01\x02\xff', 'blob_big': blob_big,
        'arr': [1, 'two', 3.5, None, {'x': 1}],
        'typed_f32': TypedArray(W.FLOAT, [0.25, 0.5, 1.0, -2.0]),
        'typed_dbl': TypedArray(W.DOUBLE, [1.5, 2.5]),
        'typed_long': TypedArray(W.INT32, list(range(300))),
        'typed_ones': TypedArray(W.UINT32_ONE, [1, 1, 1]),
        'nested': {'a': {'b': {'c': [[], {}]}}},
    }
    expect = {
        'null': None, 'true': True, 'false': False, 'bool_lane': True,
        'i64': -1234567890123, 'u64': 2 ** 63 + 5, 'i64_0': 0, 'i64_1': 1,
        'dbl': 2.5, 'dbl_0': 0.0, 'dbl_1': 1.0,
        'i32': -7, 'u32': 4000000000, 'f32': 0.5, 'i16': -300, 'u16': 60000, 'i8': -5, 'u8': 200,
        'u32_0': 0, 'u32_1': 1, 'str': 'hello', 'empty': '', 'utf8': 'caf\u00e9',
        'blob': b'\x00\x01\x02\xff', 'blob_big': blob_big,
        'arr': [1, 'two', 3.5, None, {'x': 1}],
        'typed_f32': [0.25, 0.5, 1.0, -2.0], 'typed_dbl': [1.5, 2.5], 'typed_long': list(range(300)), 'typed_ones': [1, 1, 1],
        'nested': {'a': {'b': {'c': [[], {}]}}},
    }
    return v, expect


def flagged_value():
    """flags on strings and objects (kv3bin decodes them with keep_flags=True)"""
    import kv3bin
    v = {'model': kv3bin._flagged('models/a.vmdl', 2), 'snd': kv3bin._flagged('weapons.shot', 4),
         'sub': kv3bin._flagged({'k': 1}, 5)}
    return v


def material_value(shader='csgo_water_fancy.vfx'):
    """a DATA block shaped like a CS2 vmat_c (names only; no values from a stock material)"""
    import kv3bin
    return {
        'm_materialName': 'materials/test/water_test.vmat',
        'm_shaderName': shader,
        'm_intParams': [{'m_name': 'F_REFLECTION', 'm_nValue': Typed(W.INT32, 1)},
                        {'m_name': 'F_TRANSLUCENT', 'm_nValue': Typed(W.UINT32_ZERO, 0)}],
        'm_floatParams': [{'m_name': 'g_flFresnelExponent', 'm_flValue': Typed(W.FLOAT, 2.5)},
                          {'m_name': 'g_flWaterFogStrength', 'm_flValue': Typed(W.FLOAT, 0.25)}],
        'm_vectorParams': [{'m_name': 'g_vWaterFogColor', 'm_value': TypedArray(W.FLOAT, [0.5, 0.25, 0.125, 1.0])},
                           {'m_name': 'TextureColor', 'm_value': TypedArray(W.FLOAT, [1.0, 1.0, 1.0, 0.0])}],
        'm_textureParams': [{'m_name': 'g_tNormal', 'm_pValue': kv3bin._flagged('materials/test/water_normal.vtex', 1)}],
        'm_dynamicParams': [], 'm_dynamicTextureParams': [],
        'm_intAttributes': [{'m_name': 'Representative', 'm_nValue': 1}, {'m_name': 'water', 'm_nValue': 1}],
        'm_floatAttributes': [], 'm_vectorAttributes': [], 'm_textureAttributes': [],
        'm_stringAttributes': [{'m_name': 'PhysicsSurfaceProperties', 'm_value': 'water'}],
        'm_renderAttributesUsed': [],
    }


def vmat_c(version=5, comp=1):
    """bytes of a synthetic compiled material, its DATA block in KV3 `version`, compression `comp`"""
    data = W.dumps_kv3(material_value(), version=version, comp=comp)
    rerl = W.rerl_block([(0x1122334455667788, 'materials/test/water_normal.vtex')])
    return W.resource([('RERL', rerl), ('DATA', data)])


def vpk_dir(files):
    """a v2 VPK dir file with every file stored in the dir file itself (archive 0x7fff): {path: bytes} -> bytes"""
    groups = {}
    for path, data in files.items():
        folder, _, name = path.rpartition('/')
        stem, _, ext = name.rpartition('.')
        groups.setdefault(ext, {}).setdefault(folder or ' ', []).append((stem, data))
    tree, blob = bytearray(), bytearray()
    for ext, folders in groups.items():
        tree += ext.encode() + b'\0'
        for folder, names in folders.items():
            tree += folder.encode() + b'\0'
            for stem, data in names:
                tree += stem.encode() + b'\0' + struct.pack('<IHHIIH', 0, 0, 0x7fff, len(blob), len(data), 0xffff)
                blob += data
            tree += b'\0'
        tree += b'\0'
    tree += b'\0'
    return struct.pack('<7I', 0x55aa1234, 2, len(tree), len(blob), 0, 0, 0) + bytes(tree) + bytes(blob)
