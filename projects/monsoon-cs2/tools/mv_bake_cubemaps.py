"""mg_monsoon: bake the map's cubemaps (what water, wet stone and metal reflect) into the compiled map. A step of its own, after the compile.

usage: python tools/mv_bake_cubemaps.py                    says what it would do and checks that it could (starts nothing, changes nothing)
       python tools/mv_bake_cubemaps.py --go               does it: starts CS2's workshop tools minimised, about 10-30 minutes
       python tools/mv_bake_cubemaps.py --check            only reads the compiled map: are the cubemaps in it?
       python tools/mv_bake_cubemaps.py --restore          puts back the map as it was before the last bake
  --addon mg_monsoon  --map mg_monsoon  --timeout 3600

Why: resourcecompiler (so build_maps.ps1) places the 79 env_combined_light_probe_volume and fills their light probes, but it does not render their
cubemaps: the compiled map has no maps/<map>/cubemaps/env_cubemap_array.vtex_c, where every Valve map has one (de_ancient 43 MB). Without it
the shaders fall back to a default: flat grey water, dull metal. The render needs the game's own renderer, so there is no way round a running CS2:
- Valve's gameinfo.gi switches the compile-time path off itself ("envmap" "0" // this is broken); "bakedlighting" "1", which the command needs, is on.
- csgo's client.dll holds the bake (CBuildCubemapsGameSystem): console command `buildcubemaps`, "Must be in tools mode!", needs a loaded map. It renders
  each cubemap (1024 px, stored 256 px BC6H), compiles them, disconnects, unzips the map's .vpk, adds the cubemaps, zips it again, puts it over
  the old one and loads the map again. Its messages, read from the file, are what this script waits for (OK / BAD below).
- There is also a start switch -buildcubemaps (engine2.dll and client.dll name it: bake after loading and quit). Hammer's "Build cubemaps on load" sends the
  same console command. The switch would need the map loaded from the command line, which does not work for a loose addon map
  (`+map` fails, only `map_workshop <addon> <map>` over the console does: docs/reference/cs2-gotchas.md), so this script uses the console.
- No headless mode was found: the renderer needs a window. autoport's launcher starts it minimised and never in front (r_always_render_all_windows 1 and
  the VConsole "awake" packet keep it rendering there).

Order: assets and map compile -> this step -> check -> upload. A new map compile throws the cubemaps away (it writes a new .vpk): bake again each time; an
entity-only build starts from the existing .vpk and should keep them (not tested). Do not run it while anything compiles or renders, or while skink52 has CS2 open.
Not run yet (23 Dec 2026): written from Valve's files and our autoport tools, dry run only. AI-generated (Claude) for skink52.
"""
import argparse, os, shutil, sys, time

REPO = 'C:/source1/cs2mapping'
for p_ in (REPO + '/autoport', REPO + '/tools'): sys.path.insert(0, p_)
ROOT = os.environ.get('CS2_ROOT', r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive')
OK = r'Finished building cubemaps|Force-reloading resident cubemaps|Re-loading map'
BAD = r'Must be in tools mode|Must enable .* in gameinfo|No map loaded|No TEMP directory|Could not deduce full path|Cannot build cubemaps for cubemap|Failed to (compile cubemaps|pack \S+|read \S+vpk|write \S+(vpk|exr))|because it is still loaded|game shutdown before cubemaps|Could not find a \.vmap_c'
SETUP = ['sv_cheats 1', 'r_always_render_all_windows 1', 'engine_no_focus_sleep 0', 'mat_fullbright 0', 'r_drawskybox 1', 'r_draw3dskybox 1', 'r_drawparticles 0', 'fog_enable 1']
LOCKS = [r'C:\cs2server\slime_server.lock', r'F:\CS2Offload\cs2server\slime_server.lock']


def paths(a):
    v = os.path.join(ROOT, 'game', 'csgo_addons', a.addon, 'maps', a.map + '.vpk'); return v, os.path.join(os.path.dirname(v), '..', '_before_cubemaps', a.map + '.vpk')


def cubemaps(vpk):
    """-> [(file, bytes)] of the cubemaps in a compiled map"""
    import vpk as V
    return [(f, x[2]) for f, x in V.VPK(vpk).files.items() if '/cubemaps/' in f]


def problems(a):
    """what stands in the way of a bake now"""
    import psutil
    v, b = paths(a); out = []; names = {(p.info['name'] or '').lower() for p in psutil.process_iter(['name'])}
    if not os.path.exists(v): out.append('no compiled map: %s' % v)
    for n in ('cs2.exe', 'vrad3.exe', 'resourcecompiler.exe'):
        if n in names: out.append('%s is running' % n)
    for q in LOCKS:
        if os.path.exists(q): out.append('the test server is locked: %s' % q)
    if not os.environ.get('TEMP'): out.append('TEMP is not set (the bake writes there)')
    if os.path.exists(v):
        need = 4 * os.path.getsize(v) + 2 ** 30
        for d in {os.path.splitdrive(v)[0] + '\\', os.path.splitdrive(os.environ.get('TEMP', 'C:'))[0] + '\\'}:
            if shutil.disk_usage(d).free < need: out.append('%s has under %.1f GB free' % (d, need / 2 ** 30))
    return out


def report(v):
    c = cubemaps(v); print('%s: %s' % (os.path.basename(v), ', '.join('%s %.1f MB' % (f, n / 1e6) for f, n in c) if c else 'NO cubemaps in it')); return bool(c)


def bake(a):
    import cs2live as G
    v, b = paths(a); t0 = time.time(); before = os.path.getsize(v)
    os.makedirs(os.path.dirname(b), exist_ok=True); shutil.copy2(v, b); print('copy of the map: %s' % os.path.abspath(b), flush=True)
    with G.exclusive('mv_bake_cubemaps'):
        s = G.launch(a.addon, wait=240); print('CS2 tools: %s, pid %s' % (s['state'], s['pid']), flush=True); done = None
        try:
            g = G.connect(addon=a.addon); r = g.load_map(a.map, a.addon, timeout=600)
            if not r['ok']: raise SystemExit('the map did not load: %s' % r['reason'])
            g.command(SETUP, wait=1.0); time.sleep(20)                       # textures stream in before the first face is rendered
            at = g.c.cursor(); g.c.send('buildcubemaps'); seen = at; end = time.time() + a.timeout
            while time.time() < end and done is None:
                hit = g.c.wait_for('%s|%s|Building \\d+ cubemaps' % (OK, BAD), 60, since=seen)
                for l in g.c.texts(seen):
                    if 'ubemap' in l or 'to vpk' in l or 'ipping' in l: print('  %5.0f s  %s' % (time.time() - t0, l.strip()[:200]), flush=True)
                seen = g.c.cursor()
                if hit is None: print('  %5.0f s  ...' % (time.time() - t0), flush=True); continue
                import re
                if re.search(BAD, hit.text): done = 'FAILED: ' + hit.text.strip()
                elif re.search(OK, hit.text): done = 'ok'
        finally:
            time.sleep(10); print(G.stop(s['pid']), flush=True)
    good = done == 'ok' and report(v) and os.path.getsize(v) > before
    print('%s after %.0f min, map %.0f -> %.0f MB' % ('BAKED' if good else done or 'TIMED OUT', (time.time() - t0) / 60, before / 1e6, os.path.getsize(v) / 1e6))
    if not good: shutil.copy2(b, v); print('the map is as it was before (copied back)')
    return 0 if good else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--addon', default='mg_monsoon'); p.add_argument('--map', default='mg_monsoon'); p.add_argument('--timeout', type=float, default=3600.0)
    for f in ('--go', '--check', '--restore'): p.add_argument(f, action='store_true')
    a = p.parse_args(); v, b = paths(a)
    if a.check: return 0 if report(v) else 1
    if a.restore:
        if not os.path.exists(b): print('no copy to put back: %s' % b); return 1
        shutil.copy2(b, v); print('put back: %s' % v); return 0
    if os.path.exists(v): report(v)
    q = problems(a); print('\n'.join('in the way: ' + x for x in q) or 'nothing in the way')
    if not a.go:
        print('dry run. --go would: copy the map aside, start "cs2.exe -tools -addon %s" minimised, map_workshop %s %s, buildcubemaps, close it, check the .vpk' % (a.addon, a.addon, a.map)); return 0
    return 2 if q else bake(a)


if __name__ == '__main__': sys.exit(main())
