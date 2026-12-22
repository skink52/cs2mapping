"""wait_room.py <ram GB> <commit GB> <HH:MM>: exit 0 once both are free for 10 s, 1 at the given time. Only reads. AI-generated (Claude)."""
import ctypes, sys, time
class M(ctypes.Structure): _fields_ = [('n', ctypes.c_ulong), ('l', ctypes.c_ulong)] + [(k, ctypes.c_ulonglong) for k in 'tp ap tc ac tv av x'.split()]
ram, com, end = float(sys.argv[1]), float(sys.argv[2]), sys.argv[3]; ok = 0; last = 0
while time.strftime('%H:%M') < end:
    m = M(); m.n = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); r, c = m.ap / 2**30, m.ac / 2**30
    if time.time() - last > 30: last = time.time(); print(time.strftime('%H:%M:%S'), 'free RAM %.1f commit %.1f' % (r, c), flush=True)
    ok = ok + 1 if r >= ram and c >= com else 0
    if ok >= 5: print('room', time.strftime('%H:%M:%S')); sys.exit(0)
    time.sleep(2)
print('no room by', end); sys.exit(1)
