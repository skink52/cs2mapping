r"""Read a CS2 crash minidump (standard library only; run with python -I).

  python -I crashdump.py <crash_cs2.exe_*.dmp> [--client <path to game/csgo/bin/win64/client.dll>] [--frames 25]

Prints the exception (code, module+offset, address read), whether the dump is from a dedicated server or a client, and, given the
client.dll the dump was made with, unwinds the faulting thread through client.dll's .pdata unwind tables (client frames only; it
stops at the first frame in another module). The dump says if the client.dll timestamp matches (MATCH / MISMATCH): a mismatched
dll gives wrong frames, so keep a copy of client.dll from the build you are analysing.

The cloth crash on the 16 Dec 2026 client: code 0xc0000005, client.dll+0xa98ea7, read of address 0, client (not dedicated).
"""
import argparse, bisect, struct, sys

REG = ['rax', 'rcx', 'rdx', 'rbx', 'rsp', 'rbp', 'rsi', 'rdi', 'r8', 'r9', 'r10', 'r11', 'r12', 'r13', 'r14', 'r15']


class PE:
    def __init__(self, path):
        b = self.b = open(path, 'rb').read()
        pe = struct.unpack_from('<I', b, 0x3c)[0]
        nsec, = struct.unpack_from('<H', b, pe + 6); optsz, = struct.unpack_from('<H', b, pe + 20); opt = pe + 24
        self.ts, = struct.unpack_from('<I', b, pe + 8)
        self.secs = []
        for i in range(nsec):
            o = opt + optsz + 40 * i; vs, va, rs, rp = struct.unpack_from('<IIII', b, o + 8); self.secs.append((va, vs, rp, rs))
        exc_rva, exc_sz = struct.unpack_from('<II', b, opt + 112 + 8 * 3)
        o = self.r2o(exc_rva)
        self.funcs = [struct.unpack_from('<III', b, o + 12 * i) for i in range(exc_sz // 12)]
        self.starts = [f[0] for f in self.funcs]

    def r2o(self, rva):
        for va, vs, rp, rs in self.secs:
            if va <= rva < va + max(vs, rs): return rp + rva - va

    def func_of(self, rva):
        i = bisect.bisect_right(self.starts, rva) - 1
        if i >= 0 and self.funcs[i][0] <= rva < self.funcs[i][1]: return self.funcs[i]


class Dump:
    def __init__(self, path):
        d = self.d = open(path, 'rb').read()
        _, _, n, rva = struct.unpack_from('<4sIII', d, 0)
        self.st = {}
        for i in range(n):
            t, s, r = struct.unpack_from('<III', d, rva + 12 * i); self.st.setdefault(t, (r, s))
        self.mods = []
        r, _ = self.st[4]
        for i in range(struct.unpack_from('<I', d, r)[0]):
            o = r + 4 + 108 * i; base, size, _, ts = struct.unpack_from('<QIII', d, o); nr, = struct.unpack_from('<I', d, o + 20)
            ln, = struct.unpack_from('<I', d, nr)
            self.mods.append((base, size, d[nr + 4:nr + 4 + ln].decode('utf-16le', 'replace').split('\\')[-1], ts))
        self.mem = []
        if 5 in self.st:
            r, _ = self.st[5]
            for i in range(struct.unpack_from('<I', d, r)[0]): self.mem.append(struct.unpack_from('<QII', d, r + 4 + 16 * i))
        if 9 in self.st:
            r, _ = self.st[9]; c, off = struct.unpack_from('<QQ', d, r)
            for i in range(c):
                s, ds = struct.unpack_from('<QQ', d, r + 16 + 16 * i); self.mem.append((s, ds, off)); off += ds
        r, _ = self.st[3]
        for i in range(struct.unpack_from('<I', d, r)[0]):
            f = struct.unpack_from('<IIIIQQII', d, r + 4 + 48 * i); self.mem.append((f[5], f[6], f[7]))

    def modof(self, a):
        for base, size, nm, _ in self.mods:
            if base <= a < base + size: return nm, a - base
        return '?', a

    def rq(self, a):
        for s, ds, dr in self.mem:
            if s <= a and a + 8 <= s + ds: return struct.unpack_from('<Q', self.d, dr + a - s)[0]
        raise KeyError(hex(a))

    def exception(self):
        r, _ = self.st[6]
        code, _, _, addr, n = struct.unpack_from('<IIQQI', self.d, r + 8)
        params = struct.unpack_from('<15Q', self.d, r + 8 + 32)[:n]
        ctsz, ctr = struct.unpack_from('<II', self.d, r + 8 + 152)
        ctx = self.d[ctr:ctr + ctsz]
        regs = {nm: struct.unpack_from('<Q', ctx, 0x78 + 8 * i)[0] for i, nm in enumerate(REG)}
        regs['rip'] = struct.unpack_from('<Q', ctx, 0xF8)[0]
        return code, addr, params, regs


def unwind(dump, pe, cbase, R):
    rva = R['rip'] - cbase; f = pe.func_of(rva); b = pe.b
    if not f:  # leaf function: return address on top of the stack
        R['rip'] = dump.rq(R['rsp']); R['rsp'] += 8; return
    first = True
    while True:
        s, _, u = f; uo = pe.r2o(u)
        flags = b[uo] >> 3; cnt = b[uo + 2]; fr = b[uo + 3]; freg = fr & 15; foff = (fr >> 4) * 16
        codes = [struct.unpack_from('<BB', b, uo + 4 + 2 * k) for k in range(cnt)]
        if freg and first: R['rsp'] = R[REG[freg]] - foff
        k = 0
        while k < cnt:
            co, info = codes[k]; op = info & 15; oi = info >> 4
            size = {0: 1, 1: 2 if oi == 0 else 3, 2: 1, 3: 1, 4: 2, 5: 3, 8: 2, 9: 3, 10: 1}.get(op, 1)
            if not first or co <= rva - s:
                if op == 0: R[REG[oi]] = dump.rq(R['rsp']); R['rsp'] += 8
                elif op == 1: R['rsp'] += 8 * (codes[k + 1][0] | codes[k + 1][1] << 8) if oi == 0 else struct.unpack_from('<I', b, uo + 6 + 2 * k)[0]
                elif op == 2: R['rsp'] += 8 * oi + 8
                elif op == 4: R[REG[oi]] = dump.rq(R['rsp'] + 8 * (codes[k + 1][0] | codes[k + 1][1] << 8))
                elif op == 5: R[REG[oi]] = dump.rq(R['rsp'] + struct.unpack_from('<I', b, uo + 6 + 2 * k)[0])
                elif op == 10: raise RuntimeError('machine frame')
            k += size
        if flags & 4:  # chained unwind info
            f = struct.unpack_from('<III', b, uo + 4 + 2 * ((cnt + 1) & ~1)); first = False; continue
        break
    R['rip'] = dump.rq(R['rsp']); R['rsp'] += 8


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dump'); ap.add_argument('--client'); ap.add_argument('--frames', type=int, default=25)
    a = ap.parse_args()
    d = Dump(a.dump)
    code, addr, params, R = d.exception()
    nm, off = d.modof(addr)
    names = [m[2].lower() for m in d.mods]
    print(f'exception {code:#x} at {nm}+{off:#x}' + (f' ({"read" if params[0] == 0 else "write" if params[0] == 1 else "execute"} of {params[1]:#x})' if code == 0xC0000005 and len(params) > 1 else ''))
    print('process:', 'client' if 'client.dll' in names else 'dedicated server' if 'engine2.dll' in names else 'unknown', f'({len(d.mods)} modules)')
    print('registers:', ' '.join(f'{k}={v:#x}' for k, v in R.items()))
    if not a.client: return
    cl = next((m for m in d.mods if m[2].lower() == 'client.dll'), None)
    if not cl: sys.exit('no client.dll in this dump')
    pe = PE(a.client)
    print(f'client.dll timestamp: dump {cl[3]:#x}, file {pe.ts:#x}:', 'MATCH' if cl[3] == pe.ts else 'MISMATCH (frames below are not reliable)')
    for i in range(a.frames):
        nm, off = d.modof(R['rip'])
        f = pe.func_of(off) if nm.lower() == 'client.dll' else None
        print(f'#{i:2d} {nm}+{off:#x}' + (f'  (function {f[0]:#x})' if f else ''))
        if nm.lower() != 'client.dll': break
        try: unwind(d, pe, cl[0], R)
        except (KeyError, RuntimeError) as ex: print('  stop:', ex); break


if __name__ == '__main__':
    main()
