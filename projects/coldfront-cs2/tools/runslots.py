"""Keep the coldfront layout tools out of the way of everything else on the shared PC.

    from runslots import wait_slot; wait_slot()      # at program start; layout_core does it on import

Three processes at a time (COLDFRONT_SLOTS, default 3), idle priority, two CPU threads (COLDFRONT_CPUS, default 2). An OS file lock is used, so a
killed process never leaves a slot taken. A child of a process that holds the slot does not wait for it. No effect outside Windows (cloud).
"""
import os, sys, tempfile, time
_held = []


def _polite(slot=0):
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetProcessAffinityMask.argtypes = [wintypes.HANDLE, ctypes.c_size_t]
    h = k.GetCurrentProcess(); n = os.cpu_count() or 4
    c = max(1, min(n, int(os.environ.get('COLDFRONT_CPUS', '2'))))
    k.SetPriorityClass(h, 0x4000)                                  # BELOW_NORMAL_PRIORITY_CLASS (rule of the v3 step)
    k.SetProcessAffinityMask(h, ((1 << c) - 1) << max(0, n // 2 - c * (slot % max(1, n // 2 // c) + 1)))   # each slot its own two threads, all in the lower half: the upper half is left to the other jobs


def wait_slot(n=None, limit_s=1800):
    if os.name != 'nt' or _held:
        return
    _polite()
    if os.environ.get('COLDFRONT_SLOT_HELD'):
        return
    n = n or int(os.environ.get('COLDFRONT_SLOTS', '3'))
    import msvcrt
    d = os.path.join(os.environ.get('LOCALAPPDATA', tempfile.gettempdir()), 'Temp', 'coldfront_slots')
    os.makedirs(d, exist_ok=True)
    t0 = time.time(); told = False
    while True:
        for i in range(n):
            f = open(os.path.join(d, 'slot%d' % i), 'a+b')
            try:
                f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                _held.append(f); _polite(i); os.environ['COLDFRONT_SLOT_HELD'] = '1'; return
            except OSError:
                f.close()
        if time.time() - t0 > limit_s:
            print('runslots: no free slot after %d s, starting anyway' % limit_s, file=sys.stderr); return
        if not told:
            print('runslots: waiting for the free slot (the PC is shared)', file=sys.stderr); told = True
        time.sleep(1.0)
