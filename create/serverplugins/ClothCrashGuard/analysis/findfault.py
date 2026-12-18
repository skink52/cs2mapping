r"""Find the cloth crash code in a client.dll (any build) by its byte pattern; standard library only, run with python -I.

  python -I findfault.py "<...>/game/csgo/bin/win64/client.dll"

Prints the client.dll offset of the faulting instruction (`mov rdx,[rax]` after the GetPart call) for that build, and whether the
missing bounds check is still there. On the 16 Dec 2026 client it prints 0xa98ea7. If the pattern is gone, Valve changed the
function: read the cloth bone loop again (README "After a CS2 update") before trusting or retiring the guard.
"""
import re, struct, sys

# per cloth bone: idx = table[bone] ; if (idx < 0) skip ; part = ragdoll->GetPart(idx) ; part->vfunc_0x30()   (no idx < count check)
PAT = re.compile(rb'\x8b\x04\x81\x89\x45.\x85\xc0\x0f\x88....\x49\x8b\x4d\x00\x8b\xd0\x4c\x8b\x41\x20\x49\x8b\xcd\x41\xff\xd0'
                 rb'\x48\x8b\xc8\x48\x89\x85....\x48\x8b\xd8\x48\x8b\x10\xff\x52\x30', re.S)

b = open(sys.argv[1], 'rb').read()
pe, = struct.unpack_from('<I', b, 0x3c); nsec, = struct.unpack_from('<H', b, pe + 6); optsz, = struct.unpack_from('<H', b, pe + 20)
secs = [struct.unpack_from('<IIII', b, pe + 24 + optsz + 40 * i + 8) for i in range(nsec)]
def o2r(o):
    for vs, va, rs, rp in secs:
        if rp <= o < rp + rs: return va + o - rp
hits = [o2r(m.start()) + (m.end() - m.start()) - 6 for m in PAT.finditer(b)]
print(f'client.dll timestamp {struct.unpack_from("<I", b, pe + 8)[0]:#x}')
if not hits: print('pattern NOT found: the function changed (maybe fixed, maybe just recompiled); analyse it again'); sys.exit(1)
for h in hits: print(f'fault instruction at client.dll+{h:#x}: unchecked part index still there (crash still possible)')
