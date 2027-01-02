"""Memory gate for a PC that several Claude sessions share: start a heavy job only when there is room for it.

  python memgate.py --need 6 [--wait 7200] [--label x] -- <command> [args...]   wait for 6 GB (plus the reserve), then run it; its exit code is returned
  python memgate.py status                                                     free memory, the biggest processes, CS2 and compiler processes
  python memgate.py stale                                                      cs2.exe / resourcecompiler.exe whose starter is gone or that sit idle

--need is the job's peak PRIVATE memory in GB (measure it once: `status` shows private MB). Room = min(free RAM + what can be paged out sensibly, free commit).
A start is refused while free commit would drop under RESERVE. Jobs that started in the last 3 minutes count with their full --need, so two
sessions do not both take the same space. It never kills anything. Windows only, stdlib only. AI-generated (Claude) for skink52, 22 Dec 2026.
"""
import argparse, ctypes, json, os, subprocess, sys, time
RESERVE = 6.0                                                       # GB of commit that stays free for Windows, CS2's needs and small jobs
MINRAM = 1.5                                                        # GB of real RAM that must be free after the start
BOOK = os.path.join(os.environ.get('LOCALAPPDATA', '.'), 'Temp', 'memgate.json')
class MS(ctypes.Structure):
    _fields_ = [('len', ctypes.c_ulong), ('load', ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in ('tphys', 'aphys', 'tpage', 'apage', 'tv', 'av', 'ext')]
def mem():
    m = MS(); m.len = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); g = 2.0 ** 30
    return m.aphys / g, m.apage / g, m.tphys / g, m.tpage / g
def book():
    try: return [b for b in json.load(open(BOOK)) if time.time() - b['t'] < 180]
    except (OSError, ValueError): return []
def ps(cmd):
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', cmd], capture_output=True, text=True, errors='replace'); return r.stdout.strip()
def room(need):
    ram, com, *_ = mem(); b = sum(x['need'] for x in book())
    return com - b - need >= RESERVE and ram - min(b, 4) >= min(need * 0.5, 4) + MINRAM, ram, com, b
def take(need, label):
    lock = BOOK + '.lock'
    for _ in range(100):
        try: fd = os.open(lock, os.O_CREAT | os.O_EXCL); break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(lock) > 20: os.remove(lock)
            except OSError: pass
            time.sleep(0.2)
    else: return False
    try:
        ok = room(need)[0]
        if ok: json.dump(book() + [dict(t=time.time(), need=need, label=label)], open(BOOK, 'w'))
        return ok
    finally: os.close(fd); os.remove(lock)
def main():
    if sys.argv[1:2] == ['status']:
        r, c, tr, tc = mem(); print('free RAM %.1f of %.1f GB, free commit %.1f of %.1f GB, booked %.1f GB' % (r, tr, c, tc, sum(x['need'] for x in book())))
        print(ps("Get-Process | Sort PrivateMemorySize64 -Desc | Select -First 12 Id,Name,@{n='privMB';e={[int]($_.PrivateMemorySize64/1MB)}},@{n='ramMB';e={[int]($_.WorkingSet64/1MB)}},StartTime | Format-Table -Auto | Out-String -Width 160")); return 0
    if sys.argv[1:2] == ['stale']:
        print(ps("$n='cs2','resourcecompiler','vconsole2','cs2_dedicated'; $a=@{}; Get-Process $n -EA 0 | %{$a[$_.Id]=$_.CPU}; Start-Sleep 5; $all=@{}; Get-CimInstance Win32_Process | %{$all[[int]$_.ProcessId]=$_}; "
                 "Get-Process $n -EA 0 | %{ $q=$all[[int]$_.Id]; $p=$all[[int]$q.ParentProcessId]; '{0} {1} {2} MB, started {3}, cpu in 5 s {4:n1}, started by {5}' -f $_.Id,$_.Name,[int]($_.PrivateMemorySize64/1MB),$_.StartTime,($_.CPU-$a[$_.Id]),$(if($p){$p.Name}else{'NOBODY (its starter is gone)'}) }") or 'none running'); return 0
    ap = argparse.ArgumentParser(); ap.add_argument('--need', type=float, required=True); ap.add_argument('--wait', type=float, default=7200); ap.add_argument('--label', default=''); ap.add_argument('cmd', nargs=argparse.REMAINDER)
    a = ap.parse_args(); cmd = a.cmd[1:] if a.cmd[:1] == ['--'] else a.cmd
    if not cmd: ap.error('no command')
    t = time.time(); said = -999
    while not take(a.need, a.label):
        if time.time() - t > a.wait: print('memgate: still no room for %.1f GB after %d s, not started' % (a.need, a.wait), flush=True); return 123
        if time.time() - said > 120: _, r, c, b = room(a.need); print('memgate %s: waiting for %.1f GB (free RAM %.1f, free commit %.1f, booked %.1f), %d s' % (a.label, a.need, r, c, b, time.time() - t), flush=True); said = time.time()
        time.sleep(10)
    print('memgate %s: starting' % a.label, flush=True)
    return subprocess.call(cmd)
if __name__ == '__main__': sys.exit(main())
