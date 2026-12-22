"""lab_session.py: drives a running CS2 (Workshop Tools) from the console port and saves what the lab script prints. No focus, no mouse.

  python tools/lab_session.py --launch                    start CS2 minimised with the addon, load the map, stay out of the way
  python tools/lab_session.py --load                      CS2 is already open with -tools: load the map
  python tools/lab_session.py --say "!auto quick"         send a chat command, record until the table's END line (or --until REGEX)
  python tools/lab_session.py --record 1200               only record, for the human part (one connection keeps the game awake)
  --no-cheats             do not set sv_cheats 1 (then the bots walk about and everything measured with them is INVALID)
  options: --log FILE (default out/lab_console.log, appended; --fresh starts it new)  --timeout S (default 1500)  --port 29000

sv_cheats: bot_stop and bot_zombie carry the cheat flag, and nearly every experiment needs bots that stand still. So before a run ("!auto" or
"!e...") this sends `sv_cheats 1`, reads the value back and stops with exit 4 when it is not on. Only for this PC's own Workshop Tools game: on a
dedicated server whoever runs it sets sv_cheats 1 himself, on a private test server only.

Why not simply console.log: script output has been missing from it in earlier projects, and a minimised CS2 stops drawing and loading unless
a console client says it is in front. Both are what autoport/vconsole.py (REPO) is for; CS2 serves ONE such client at a time, so close VConsole2.
--launch refuses while any CS2 runs. Nothing here stops CS2. Uses REPO autoport/cs2live.py + vconsole.py, read only.
AI-generated (Claude) for skink52. Tested against a fake console only, never against CS2."""
import argparse, os, re, sys, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.environ.get('CS2MAPPING', 'C:/source1/cs2mapping') + '/autoport')
import vconsole

ADDON = MAP = 'mg_tanklab'
END = r'\[tlt\] ===== END |LABRESULT \{'
for s in (sys.stdout, sys.stderr):
    if hasattr(s, 'reconfigure'): s.reconfigure(encoding='utf-8', errors='replace')


def record(con, cursor, log, seconds, until=None, echo=True):
    """append every console line to log until `until` matches a lab line or the time is up; prints the lab's own lines. -> matched?"""
    drain = 1.0                                                          # after the match: the LABRESULT line follows the table
    stop = time.monotonic() + seconds; rx = re.compile(until) if until else None; hit = False
    with open(log, 'a', encoding='utf-8', newline='\n') as f:
        while time.monotonic() < stop:
            time.sleep(0.2); new = con.since(cursor); cursor += len(new)
            for l in new:
                f.write(l.text + '\n')
                if echo and '[tl' in l.text: print(l.text, flush=True)
                if rx and '[tl' in l.text and rx.search(l.text) and not hit: hit = True; stop = min(stop, time.monotonic() + drain)
            f.flush()
            if not con.alive: print('the console connection closed (did CS2 quit?)'); return False
    return hit


def cheats(con, seconds=8.0):
    """sv_cheats 1, and what the game says it is now: True, False, or None when it never answered"""
    cur = con.cursor(); con.send('sv_cheats 1'); end = time.monotonic() + seconds; ask = 0.0; val = None
    while time.monotonic() < end:
        if time.monotonic() >= ask: con.send('sv_cheats'); ask = time.monotonic() + 1.5
        time.sleep(0.1); new = con.since(cur); cur += len(new)
        for l in new:
            m = re.match(r'\s*"?sv_cheats"?\s*=\s*"?(\w+)', l.text)       # "name = value", as autoport/cs2live.py cvar_values reads it
            if m: val = m[1].lower() in ('1', 'true')
        if val: return True
    return val


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--launch', action='store_true'); ap.add_argument('--load', action='store_true'); ap.add_argument('--say'); ap.add_argument('--record', type=float)
    ap.add_argument('--until', default=END); ap.add_argument('--timeout', type=float, default=1500); ap.add_argument('--log', default=os.path.join(ROOT, 'out', 'lab_console.log'))
    ap.add_argument('--fresh', action='store_true'); ap.add_argument('--no-cheats', action='store_true'); ap.add_argument('--port', type=int, default=vconsole.PORT)
    a = ap.parse_args(argv)
    if not (a.launch or a.load or a.say or a.record): ap.error('nothing to do: --launch, --load, --say or --record')
    os.makedirs(os.path.dirname(os.path.abspath(a.log)), exist_ok=True)
    if a.fresh: open(a.log, 'w').close()
    if a.launch:
        import cs2live
        print(cs2live.launch(ADDON, port=a.port, extra=['-condebug', '-insecure'])['state'])
    with vconsole.Console(port=a.port) as con:
        time.sleep(2.5); start = con.cursor()                            # CS2 replays its old console first; skip that
        if a.launch or a.load:
            import cs2live
            r = cs2live.Game(con, ADDON).load_map(MAP, timeout=240)
            print('map loaded in %s s, player in game: %s' % (r.get('seconds'), r.get('player')) if r['ok'] else 'LOAD FAILED: %s' % r['reason'])
            record(con, start, a.log, 1)
            if not r['ok']: return 1
            start = con.cursor()
        if not a.no_cheats and (a.launch or a.load or re.match(r'\s*!(auto|e\d)', a.say or '', re.I)):
            on = cheats(con)
            if not on:
                print('sv_cheats is %s: the bots cannot be held still, so nothing was started. Type "sv_cheats 1" in the game\'s console as its host, then try again (--no-cheats runs anyway)'
                      % ('OFF' if on is False else 'unknown (no answer from the console)')); return 4
            print('sv_cheats is on')
            start = con.cursor()
        if a.say:
            con.send('say ' + a.say)
            ok = record(con, start, a.log, a.timeout, a.until)
            print('done, log: %s' % a.log if ok else 'no "%s" within %g s, log: %s' % (a.until, a.timeout, a.log))
            if not ok: return 2
        elif a.record: record(con, start, a.log, a.record)
    return 0


if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:                                               # GameError, ConsoleError: say it in one line
        print('%s: %s' % (type(e).__name__, e)); sys.exit(3)
