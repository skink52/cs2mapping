"""desk.py [--name tanklab] -- <command>: runs a command on its own hidden Windows desktop, so none of its windows can come in front of the user's.
Children (CS2, VConsole) inherit that desktop. This process stays on the normal desktop and counts every time a window of the tree is in front there.
Last line: DESK exit=<code> focus_on_user_desktop=<polls of 20 ms>. Exit code = the command's. AI-generated (Claude)."""
import ctypes, ctypes.wintypes as wt, msvcrt, os, subprocess, sys, time
import psutil
u32, k32 = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
u32.CreateDesktopW.restype = wt.HANDLE; u32.CreateDesktopW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p, wt.DWORD, wt.DWORD, ctypes.c_void_p]
u32.CloseDesktop.argtypes = [wt.HANDLE]; u32.GetForegroundWindow.restype = wt.HWND
class SI(ctypes.Structure):
    _fields_ = [('cb', wt.DWORD), ('r', wt.LPWSTR), ('desktop', wt.LPWSTR), ('title', wt.LPWSTR)] + [(n, wt.DWORD) for n in 'x y xs ys xc yc fill flags'.split()] + \
               [('show', wt.WORD), ('cbr', wt.WORD), ('lpr', ctypes.c_void_p), ('i', wt.HANDLE), ('o', wt.HANDLE), ('e', wt.HANDLE)]
class PI(ctypes.Structure): _fields_ = [('proc', wt.HANDLE), ('thread', wt.HANDLE), ('pid', wt.DWORD), ('tid', wt.DWORD)]
def run(cmd, name='tanklab'):
    d = u32.CreateDesktopW(name, None, None, 0, 0x10000000, None)            # GENERIC_ALL, for our own desktop object only
    if not d: raise ctypes.WinError(ctypes.get_last_error())
    s, p = SI(), PI(); s.cb = ctypes.sizeof(s); s.desktop = 'winsta0\\' + name; s.flags = 0x100
    s.i, s.o, s.e = None, msvcrt.get_osfhandle(sys.stdout.fileno()), msvcrt.get_osfhandle(sys.stderr.fileno())
    for h in (s.o, s.e): k32.SetHandleInformation(wt.HANDLE(h), 1, 1)
    os.environ['LAB_DESK'] = name                                            # tells k4game's guard and lab_run that they are on it
    sys.stdout.flush()
    if not k32.CreateProcessW(None, ctypes.create_unicode_buffer(subprocess.list2cmdline(cmd)), None, None, True, 0x08000000, None, None, ctypes.byref(s), ctypes.byref(p)):
        raise ctypes.WinError(ctypes.get_last_error())
    pr, tree, at, bad = psutil.Process(p.pid), {p.pid}, 0, 0
    while k32.WaitForSingleObject(p.proc, 20) == 0x102:
        if time.time() - at > 0.5:
            at = time.time()
            try: tree |= {c.pid for c in pr.children(recursive=True)}
            except psutil.Error: pass
        q = wt.DWORD(); u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(q)); bad += q.value in tree
    c = wt.DWORD(); k32.GetExitCodeProcess(p.proc, ctypes.byref(c)); u32.CloseDesktop(d)
    print('DESK exit=%d focus_on_user_desktop=%d' % (c.value, bad), flush=True)
    return c.value
if __name__ == '__main__':
    i = sys.argv.index('--'); a = sys.argv[1:i]
    sys.exit(run(sys.argv[i + 1:], a[a.index('--name') + 1] if '--name' in a else 'tanklab'))
