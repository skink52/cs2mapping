"""Writer for binary KV3 (v4, v5) and the compiled-resource container, so tests can build *_c fixtures at run time.

  dumps_kv3(value, version=4, comp=0, fmt=GENERIC) -> bytes      comp 0 = raw, 1 = LZ4 (literal-only blocks), 2 = zstd (needs a compressor)
  resource({'DATA': kv3_bytes, 'RERL': rerl_block([...])}, version=0) -> bytes of a *_c file
  rerl_block([(id, 'materials/x.vtex'), ...]) -> RERL block bytes

Values map like create/s2/kv3bin.py decodes them: dict, list, str, bytes (a binary blob), int, float, bool, None. Force a node type
with Typed(type, value) (e.g. Typed(26, 0) for UINT32_ZERO, Typed(19, 0.5) for a float32, Typed(12, n) for a uint32) and write a
typed array with TypedArray(subtype, items) (node type 24 when there are fewer than 256 items, else 10). A value with a `flag`
attribute (kv3bin.FlaggedStr/FlaggedDict, or tools/kv3text.Flagged with a flag name) keeps its flag.

Layout after ValveResourceFormat BinaryKV3.Serialization.cs (MIT; read on 20 Dec 2026, reimplemented): v4 keeps every lane, the
strings and the types in one buffer; v5 puts the strings in buffer 1 and the object counts, lanes and types in buffer 2. Blobs are
LZ4 frames of at most 16384 bytes with a uint16 size each, as Valve's files store them. Our LZ4 encoder only writes literals
(valid LZ4, no compression).

Checked against our own readers only (kv3bin.py, kv3.mjs: tools/tests/test_kv3write.py, unit tested). Whether CS2 or
resourcecompiler accepts files this writes is Untested; it is meant for test fixtures, not for shipping compiled files.
"""
import struct, uuid

GENERIC = uuid.UUID('7412167c-06e9-4698-aff2-e63eb59037e7')
TRAILER = 0xFFEEDD00
FRAME = 16384
FLAG_IDS = {'resource': 1, 'resource_name': 2, 'panorama': 3, 'soundevent': 4, 'subclass': 5, 'entity_name': 6}

# node types (ValveResourceFormat BinaryKV3.NodeType.cs)
NULL, BOOLEAN, INT64, UINT64, DOUBLE, STRING, BINARY_BLOB, ARRAY, OBJECT, ARRAY_TYPED = 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
INT32, UINT32, TRUE, FALSE, INT64_ZERO, INT64_ONE, DOUBLE_ZERO, DOUBLE_ONE = 11, 12, 13, 14, 15, 16, 17, 18
FLOAT, INT16, UINT16, INT8, UINT8, ARRAY_TYPED_BYTE_LENGTH, ARRAY_TYPED_BYTE_LENGTH2 = 19, 20, 21, 22, 23, 24, 25
UINT32_ZERO, UINT32_ONE = 26, 27

_LANE = {BOOLEAN: (1, '?'), INT8: (1, 'b'), UINT8: (1, 'B'), INT16: (2, 'h'), UINT16: (2, 'H'), INT32: (4, 'i'), UINT32: (4, 'I'),
         FLOAT: (4, 'f'), INT64: (8, 'q'), UINT64: (8, 'Q'), DOUBLE: (8, 'd')}
_NO_PAYLOAD = {NULL: None, TRUE: True, FALSE: False, INT64_ZERO: 0, INT64_ONE: 1, DOUBLE_ZERO: 0.0, DOUBLE_ONE: 1.0,
               UINT32_ZERO: 0, UINT32_ONE: 1}


class Typed:
    """write `value` as node type `type`"""
    __slots__ = ('type', 'value', 'flag')

    def __init__(s, type, value, flag=0):
        s.type, s.value, s.flag = type, value, flag


class TypedArray:
    """an array whose items all have node type `subtype` (written once, before the items)"""
    __slots__ = ('subtype', 'items', 'flag')

    def __init__(s, subtype, items, flag=0):
        s.subtype, s.items, s.flag = subtype, list(items), flag


def lz4_literals(data):
    """one LZ4 block holding `data` as a single literal run"""
    n = len(data)
    head = bytearray([min(n, 15) << 4])
    if n >= 15:
        r = n - 15
        while r >= 255:
            head.append(255); r -= 255
        head.append(r)
    return bytes(head) + bytes(data)


def zstd_compress(data):
    """zstd frame of `data`: compression.zstd (Python 3.14+), else node 22.15+ zlib.zstdCompressSync"""
    try:
        from compression import zstd as _cz
        return _cz.compress(bytes(data))
    except ImportError:
        pass
    import shutil, subprocess
    if shutil.which('node'):
        js = ("const z=require('zlib');if(typeof z.zstdCompressSync!=='function')process.exit(3);const c=[];"
              "process.stdin.on('data',x=>c.push(x));process.stdin.on('end',()=>process.stdout.write(z.zstdCompressSync(Buffer.concat(c))))")
        r = subprocess.run(['node', '-e', js], input=bytes(data), capture_output=True)
        if r.returncode == 0:
            return r.stdout
    raise RuntimeError('writing zstd KV3 needs Python 3.14+ or Node 22.15+')


def _flag_of(v):
    f = getattr(v, 'flag', 0) or 0
    if isinstance(f, str):
        if f not in FLAG_IDS:
            raise ValueError('unknown KV3 flag %r' % f)
        f = FLAG_IDS[f]
    return f


class _W:
    def __init__(s, version):
        s.version = version
        s.lanes = {1: bytearray(), 2: bytearray(), 4: bytearray(), 8: bytearray()}
        s.objlens = bytearray()
        s.types = bytearray()
        s.strings, s.string_ids = [], {}
        s.blobs = []
        s.n_objects = s.n_arrays = s.n_elements = s.n_nodes = 0

    def put(s, t, v):
        size, fmt = _LANE[t]
        s.lanes[size] += struct.pack('<' + fmt, v)

    def i32(s, v):
        s.lanes[4] += struct.pack('<i', v)

    def sid(s, text):
        if text not in s.string_ids:
            s.string_ids[text] = len(s.strings); s.strings.append(text)
        return s.string_ids[text]

    def type_byte(s, t, flag):
        if flag:
            s.types += bytes([t | 0x80, flag])
        else:
            s.types.append(t)

    def classify(s, v):
        """(node type, plain value, flag) for a Python value"""
        flag = _flag_of(v)
        if isinstance(v, (Typed, TypedArray)):
            return (v.type if isinstance(v, Typed) else ARRAY_TYPED), v, flag
        if type(v).__name__ == 'Flagged' and hasattr(v, 'value'):     # tools/kv3text.Flagged
            t, x, _ = s.classify(v.value)
            return t, x, flag
        if v is None:
            return NULL, v, flag
        if v is True:
            return TRUE, v, flag
        if v is False:
            return FALSE, v, flag
        if isinstance(v, int):
            if v == 0: return INT64_ZERO, v, flag
            if v == 1: return INT64_ONE, v, flag
            return (INT64 if -2 ** 63 <= v < 2 ** 63 else UINT64), int(v), flag
        if isinstance(v, float):
            if v == 0.0 and str(v)[0] != '-': return DOUBLE_ZERO, v, flag
            if v == 1.0: return DOUBLE_ONE, v, flag
            return DOUBLE, v, flag
        if isinstance(v, str):
            return STRING, str(v), flag
        if isinstance(v, (bytes, bytearray, memoryview)):
            return BINARY_BLOB, bytes(v), flag
        if isinstance(v, dict):
            return OBJECT, v, flag
        if isinstance(v, (list, tuple)):
            return ARRAY, v, flag
        raise TypeError('KV3 cannot hold %s' % type(v).__name__)

    def node(s, v):
        """type byte(s), then the payload (the reader takes them in this order)"""
        t, x, flag = s.classify(v)
        s.type_byte(t if t != ARRAY_TYPED else (ARRAY_TYPED_BYTE_LENGTH if len(x.items) < 256 else ARRAY_TYPED), flag)
        s.payload(t, x)

    def member(s, key, v):
        t, x, flag = s.classify(v)
        s.type_byte(t if t != ARRAY_TYPED else (ARRAY_TYPED_BYTE_LENGTH if len(x.items) < 256 else ARRAY_TYPED), flag)
        s.i32(s.sid(key))
        s.payload(t, x)

    def payload(s, t, x):
        s.n_nodes += 1
        if isinstance(x, Typed):
            x = x.value
        if t in _NO_PAYLOAD:
            return
        if t in _LANE:
            s.put(t, x); return
        if t == STRING:
            s.i32(s.sid(x)); return
        if t == BINARY_BLOB:
            s.blobs.append(bytes(x)); return
        if t == ARRAY:
            s.n_arrays += 1; s.n_elements += max(len(x), 1)
            s.i32(len(x))
            for item in x:
                s.node(item)
            return
        if t == ARRAY_TYPED:
            s.n_arrays += 1; s.n_elements += max(len(x.items), 1)
            if len(x.items) < 256:
                s.put(UINT8, len(x.items))
            else:
                s.i32(len(x.items))
            st = x.subtype
            if st in (ARRAY, OBJECT, ARRAY_TYPED, ARRAY_TYPED_BYTE_LENGTH, ARRAY_TYPED_BYTE_LENGTH2):
                raise ValueError('TypedArray subtype %d is not a scalar node type' % st)
            s.type_byte(st, 0)
            for item in x.items:
                if st in _NO_PAYLOAD:
                    continue
                s.payload(st, item.value if isinstance(item, Typed) else item)
            return
        if t == OBJECT:
            s.n_objects += 1
            if s.version >= 5:
                s.objlens += struct.pack('<i', len(x))
            else:
                s.i32(len(x))
            for k, item in x.items():
                s.member(str(k), item)
            return
        raise ValueError('node type %d cannot be written' % t)


def _pad(buf, a):
    while len(buf) % a:
        buf.append(0)


def _blob_frames(blobs, comp):
    """(blob section bytes, uint16 frame sizes)"""
    if comp == 0:
        return b''.join(blobs), b''
    if comp == 2:
        return zstd_compress(b''.join(blobs)), b''
    frames, sizes = [], bytearray()
    for b in blobs:
        for i in range(0, len(b), FRAME):
            f = lz4_literals(b[i:i + FRAME])
            frames.append(f); sizes += struct.pack('<H', len(f))
    return b''.join(frames), bytes(sizes)


def _blob_tail(w, sizes):
    """blob lengths, trailer, LZ4 frame sizes: the end of the buffer that holds the types"""
    out = bytearray()
    for b in w.blobs:
        out += struct.pack('<i', len(b))
    out += struct.pack('<I', TRAILER)
    return out + sizes


def dumps_kv3(value, version=4, comp=0, fmt=GENERIC):
    """binary KV3 bytes for `value` (version 4 or 5; comp 0 raw, 1 LZ4, 2 zstd)"""
    if version not in (4, 5):
        raise ValueError('kv3write writes KV3 version 4 or 5, not %r' % version)
    if comp not in (0, 1, 2):
        raise ValueError('compression %r: use 0 (none), 1 (LZ4) or 2 (zstd)' % comp)
    w = _W(version)
    if version < 5:
        w.i32(0)                              # string count, filled in below: the first int of the 4-byte lane
    w.node(value)
    sbytes = b''.join(x.encode('utf-8') + b'\0' for x in w.strings)
    blob_data, sizes = _blob_frames(w.blobs, comp)
    nblobs, blob_bytes = len(w.blobs), sum(len(b) for b in w.blobs)
    L1, L2, L4, L8 = (w.lanes[k] for k in (1, 2, 4, 8))
    head = struct.pack('<I', 0x4B563300 | version) + fmt.bytes_le
    pack = (lambda raw: lz4_literals(raw)) if comp == 1 else (lambda raw: zstd_compress(raw)) if comp == 2 else bytes
    if version == 4:
        L4[0:4] = struct.pack('<i', len(w.strings))
        buf = bytearray(L1)
        if L2: _pad(buf, 2)
        buf += L2
        _pad(buf, 4)
        buf += L4
        _pad(buf, 8)                           # v4 aligns the 8-byte lane even when it is empty
        buf += L8 + sbytes + w.types
        buf += _blob_tail(w, sizes) if nblobs else struct.pack('<I', TRAILER)
        if comp == 2:                         # zstd v4: the main buffer and the blobs are one stream
            body, blob_section = zstd_compress(bytes(buf) + b''.join(w.blobs)), b''
        else:
            body, blob_section = pack(bytes(buf)), blob_data
        hdr = head + struct.pack('<IHH4i2H4i2i', comp, 0, FRAME if comp == 1 else 0,
                                 len(L1), len(L4) // 4, len(L8) // 8, len(sbytes) + len(w.types),
                                 min(w.n_objects, 65535), min(w.n_arrays, 65535),
                                 len(buf), len(body), nblobs, blob_bytes, len(L2) // 2, 0)
        out = hdr + body + blob_section
        return out + struct.pack('<I', TRAILER) if nblobs else out
    # version 5
    b1 = bytearray(sbytes)
    _pad(b1, 4)
    b1 += struct.pack('<i', len(w.strings))
    b2 = bytearray(w.objlens) + L1
    if L2: _pad(b2, 2)
    b2 += L2
    if L4: _pad(b2, 4)
    b2 += L4
    if L8: _pad(b2, 8)
    b2 += L8 + w.types + _blob_tail(w, sizes)
    c1 = pack(bytes(b1)); c2 = pack(bytes(b2))
    comp1, comp2 = (len(c1), len(c2)) if comp else (0, 0)
    total_comp = comp1 + comp2 + (len(blob_data) if comp == 2 else 0)
    hdr = head + struct.pack('<IHH4i2H4i2i', comp, 0, FRAME if comp == 1 else 0,
                             len(sbytes), 1, 0, len(w.types), min(w.n_objects, 65535), min(w.n_arrays, 65535),
                             len(b1) + len(b2), total_comp, nblobs, blob_bytes, 0, len(sizes))
    hdr += struct.pack('<12i', len(b1), comp1, len(b2), comp2, len(L1), len(L2) // 2, len(L4) // 4, len(L8) // 8,
                       w.n_nodes, w.n_objects, w.n_arrays, w.n_elements)
    out = hdr + c1 + c2 + blob_data
    return out + struct.pack('<I', TRAILER) if nblobs else out


def rerl_block(refs):
    """RERL block bytes for [(id, path)] (ValveResourceFormat ResourceExtRefList.cs layout)"""
    out = bytearray(struct.pack('<II', 8, len(refs)))
    names = bytearray()
    table = 8 + 16 * len(refs)
    offs = []
    for _, path in refs:
        offs.append(len(names)); names += path.encode('utf-8') + b'\0'
    for i, (rid, _) in enumerate(refs):
        field = 8 + 16 * i + 8
        out += struct.pack('<Qi4x', rid, table + offs[i] - field)
    return bytes(out + names)


def resource(blocks, version=0):
    """a compiled-resource file (*_c): header version 12, then the blocks ({name: bytes} or [(name, bytes)]), each 16-aligned"""
    items = list(blocks.items()) if isinstance(blocks, dict) else list(blocks)
    for name, _ in items:
        if len(name) != 4:
            raise ValueError('block names are 4 characters: %r' % name)
    data_start = 16 + 12 * len(items)
    pos = (data_start + 15) & ~15
    table, body, offs = bytearray(), bytearray(b'\0' * (pos - data_start)), []
    for name, data in items:
        offs.append(pos); body += data; pos += len(data)
        pad = (-pos) % 16; body += b'\0' * pad; pos += pad
    for i, (name, data) in enumerate(items):
        field = 16 + 12 * i + 4
        table += name.encode('ascii') + struct.pack('<II', offs[i] - field, len(data))
    out = bytearray(struct.pack('<IHHII', 0, 12, version, 8, len(items))) + table + body
    struct.pack_into('<I', out, 0, len(out))
    return bytes(out)
