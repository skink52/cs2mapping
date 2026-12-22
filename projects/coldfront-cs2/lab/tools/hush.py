"""hush.py SECONDS: pauses this project's own background jobs (work folder or command line in warfare3 / coldfront-cs2) for a short measurement, then lets them go on. AI-generated (Claude)."""
import os, psutil, re, sys, time
me = {os.getpid()} | {p.pid for p in psutil.Process().parents()}; held = []
def tree(p): return [x for x in [p] + p.parents()]
for p in psutil.process_iter(['pid', 'name']):
    try:
        if p.pid in me or p.info['name'].lower() not in ('python.exe', 'node.exe', 'blender.exe'): continue
        s = (' '.join(p.cmdline()) + ' ' + p.cwd()).replace('\\', '/').lower()
        if not re.search(r'warfare3|coldfront', s) or re.search(r'warfare3/lab|watchdog|memgate|memsched', s): continue
        if any('server_cost' in ' '.join(q.cmdline()) or q.name().lower() == 'cs2.exe' for q in tree(p)): continue
        p.suspend(); held.append(p); print('paused', p.pid, s[-110:], flush=True)
    except psutil.Error: pass
try: time.sleep(float(sys.argv[1]))
finally:
    for p in held:
        try: p.resume()
        except psutil.Error: pass
    print('resumed', len(held))
