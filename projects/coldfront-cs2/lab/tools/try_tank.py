"""try_tank.py: the test tank for a person. Starts CS2 in front with mg_tanklab, sets it up, shows what to try. AI-generated (Claude).

  TRY_THE_TANK.cmd (double click)      or   python tools/try_tank.py --go
  without --go                         only says whether it could start; starts nothing
  --go --check SECONDS                 our own check in a granted slot: load, read the setup back, quit the CS2 it started

Uses the player's own CS2 settings and changes none. Never closes a CS2 it did not start. -insecure: no VAC servers in this one session."""
import argparse, os, subprocess, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping') + '/autoport')
import psutil, vconsole, cs2live
cs2live.LOAD_FAILED = r"invalid map|can't find map|couldn't find map|failed to load map|map load failed|Host_Error|no such map"      # not 'missing map': CS2 says 'missing mapgroupsSP entry' on every good load
ADDON = MAP = 'mg_tanklab'
GAME = 'C:/Program Files (x86)/Steam/steamapps/common/Counter-Strike Global Offensive/game'
ARGS = ['-tools', '-retail', '-novid', '-noassetbrowser', '+sv_steamauth_enforce', '0', '-steam', '-dx11', '-insecure', '-addon', ADDON, '-playtest',
        '-maxplayers', '64', '+sv_lan', '1', '+bot_join_after_player', '0', '+game_type', '3', '+game_mode', '0']
SHEET = """
  THE TEST TANK                          (a grey stand-in: judge how it moves, not how it looks)

  Get in       type in chat:   !solo D1        (then !solo D2 for the second one)
  Drive        W S A D    SPACE brake    SHIFT slow
  Look         mouse turns the turret    F = gun sight and back
  Fire         MOUSE1 gun    MOUSE2 machine gun
  Get out      hold E

  Try                                               Tell us
  1  Drive the street with bends, then turn         too fast, too slow, sluggish, slippery?
     on the spot
  2  Swing the turret while driving                 smooth, or does it shake or lag?   D1 against D2
  3  Look around, then F for the sight              can you see enough? camera too near, too far, jerky?
  4  Kerbs, ramps, the trench, a wall               does it feel heavy? does it catch on anything?
  5  Get out in the open, then beside a wall        do you ever land somewhere silly?
  6  Drive slowly into the standing bots            pushed aside, or stuck?

  Stuck or lost:   !home puts the tanks back     !out leaves the seat
  Close CS2 when you are done; this window then closes by itself. One line per number is plenty.
"""


def blocked():
    if [p for p in psutil.process_iter(['name']) if (p.info['name'] or '').lower() == 'cs2.exe']: return 'CS2 is already running. Close it, then start this again.'
    if psutil.virtual_memory().available < 5 * 2 ** 30: return 'Less than 5 GB of memory is free. Close something large, then start this again.'
    if not os.path.isfile('%s/csgo_addons/%s/maps/%s.vpk' % (GAME, ADDON, MAP)): return 'The test map is not built on this PC.'
    return ''


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--go', action='store_true'); ap.add_argument('--check', type=float, default=0); a = ap.parse_args()
    no = blocked()
    if no: print(no); return 3
    if not a.go: print('Everything is there. Nothing was started; --go starts it.'); return 0
    print('Starting CS2 with the test map. The instructions come here when it is ready.', flush=True)
    proc = subprocess.Popen([GAME + '/bin/win64/cs2.exe'] + ARGS, cwd=GAME + '/bin/win64', env=dict(os.environ, SteamAppId='730', SteamGameId='730')); t0 = time.time(); con = None
    try:
        while con is None:
            if proc.poll() is not None: print('CS2 closed during its start (exit %s).' % proc.returncode); return 1
            if time.time() - t0 > 240: print('No answer from CS2 after 4 minutes.'); return 1
            try: con = vconsole.Console(port=vconsole.PORT).connect()
            except vconsole.ConsoleError: time.sleep(2)
        time.sleep(3); g = cs2live.Game(con, ADDON, proc.pid); r = g.load_map(MAP, timeout=600)
        if not r['ok']: print('The map did not load: %s' % r['reason']); return 1
        g.command(['sv_cheats 1', 'bot_stop 1', 'tl tune street', 'tl reset'], wait=0.6)
        print('Ready after %.0f s.' % (time.time() - t0)); print(SHEET, flush=True)
        if a.check:
            print('\n'.join([x for x in con.texts(0) if '[tl' in x][-6:])); print('read back:', g.cvars(['sv_cheats', 'bot_stop', 'bot_quota'])); time.sleep(a.check); return 0
        while proc.poll() is None: time.sleep(1)
        return 0
    finally:
        if con is not None:
            out = os.path.join(ROOT, 'out', 'try_%s.log' % time.strftime('%Y%m%d_%H%M%S'))
            try:
                with open(out, 'w', encoding='utf-8', newline='\n') as f: f.write('\n'.join(con.texts(0)))
                print('log:', out)
            except Exception as e: print('no log:', e)
        if a.check and proc.poll() is None:                              # only in our own check, and only the CS2 started above
            try: con and con.send('quit'); proc.wait(20)
            except Exception: proc.terminate()


if __name__ == '__main__': sys.exit(main())
