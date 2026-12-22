"""logtools_test.py: tools/read_log.py on made-up logs and tools/lab_session.py against a fake VConsole2 server. python test/logtools_test.py"""
import contextlib, io, os, socket, sys, tempfile, threading, time
sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, os.path.join(ROOT, 'tools'))
import read_log as R, lab_session as L
bad = 0
def ok(name, c, info=''):
    global bad; print(('ok   ' if c else 'FAIL ') + name + ('  ' + str(info) if info and not c else '')); bad += not c
RUN = ['[tl] step 1/8 E4', '[tlr] E2 front200/excl stuck=0 embed=3.1 -> PASS', '[tlr] E2 wall/solid stuck=4 -> FAIL', '[tlr] G6 hits -> PASS', '[tlt] ===== TABLE 0.1 =====',
       '[tlt] E2 excl PASS stuck=0', '[tlt] E2 solid INFO stuck=4', '[tlt] E3 excl PASS via=impact', '[tlt] E1 smooth HUMAN', '[tl] VERDICT arch=A', '[tlt] ===== END pass=2 fail=0 invalid=0 human=1 =====']
tmp = tempfile.mkdtemp()
def rc(lines, enc='utf-8', *a):
    f = os.path.join(tmp, 'x.log'); open(f, 'w', encoding=enc).write('\n'.join(lines)); o = io.StringIO()
    with contextlib.redirect_stdout(o): c = R.main([f, *a])
    return c, o.getvalue()
c, o = rc(['12/22 10:48:49 [Script] ' + l for l in RUN]); ok('passing run, with time stamps', c == 0 and '2 PASS, 0 FAIL, 0 INVALID, 1 HUMAN, 1 INFO' in o and 'arch=A' in o and 'unread' not in o, (c, o))
ok('a FAIL gives 1', rc([l.replace('solid INFO', 'solid FAIL').replace('fail=0', 'fail=1') for l in RUN])[0] == 1)
ok('no END line gives 2', rc(RUN[:-1])[0] == 2); ok('empty log gives 2', rc(['hello'])[0] == 2); ok('UTF-16 log', rc(RUN, 'utf-16')[0] == 0)
two = [l.replace('PASS', 'FAIL') if 'tlt' in l else l for l in RUN] + RUN; ok('only the last run counts', rc(two)[0] == 0)
c, o = rc(RUN, 'utf-8', '--all', '--exp', 'e2'); ok('--all --exp', 'front200/excl' in o and 'G6' not in o and 'E3' not in o, o)

DONE = '[tl] LABRESULT {"v":"x","run":"auto","status":"%s","fail":%d,"form":"excl"}'
c, o = rc(['[tl] auto: about 12 min'] + RUN + [DONE % ('done', 0)], 'utf-8', '--json'); ok('--json prints the LABRESULT object', c == 0 and '"form": "excl"' in o, (c, o))
ok('--json: a FAIL gives 1, none gives 2, stopped gives 2', [rc(RUN + x, 'utf-8', '--json')[0] for x in ([DONE % ('done', 1)], [], [DONE % ('stopped', 0)])] == [1, 2, 2])
ok('a run begun after the last result is not finished', rc(RUN + [DONE % ('done', 0), '[tl] auto quick: about 5 min'])[0] == 2 and rc(RUN + [DONE % ('done', 0), '[tl] auto quick: about 5 min'], 'utf-8', '--json')[0] == 2)

AUTO = '[tl] LABRESULT {"v":"x","run":"auto","status":"done","fail":%d,"form":"excl","decision":"%s"}'
ok('an !auto run: the decision is the exit code, not the FAILs', [rc(RUN + [AUTO % (f, d)])[0] for f, d in ((0, 'clear'), (3, 'clear'), (0, 'conflict'), (0, 'incomplete'))] == [0, 0, 1, 2] and [rc(RUN + [AUTO % (f, d)], 'utf-8', '--json')[0] for f, d in ((3, 'clear'), (0, 'conflict'), (0, 'incomplete'))] == [0, 1, 2])
XF = [l.replace('solid INFO', 'solid XFAIL').replace('human=1', 'human=1 xfail=1') for l in RUN]; c, o = rc(XF); ok('XFAIL is read and does not count', c == 0 and '1 XFAIL' in o and 'unread' not in o and 'warning' not in o, (c, o))

srv = socket.socket(); srv.bind(('127.0.0.1', 0)); srv.listen(1); got = []; mode = {'cheats': 'true'}
def serve():
    s, _ = srv.accept(); s.settimeout(0.3); buf = b''; t0 = time.time(); said = [0]; ran = False
    s.sendall(L.vconsole.prnt_packet('[tlt] ===== END pass=9 fail=9 invalid=9 human=9 =====\n'))      # old backlog: must be skipped
    while time.time() - t0 < 15:
        try: buf += s.recv(4096)
        except socket.timeout: pass
        except OSError: return
        if b'sv_cheats' in buf.split(b'!auto')[0] and buf.count(b'sv_cheats') > said[0]: said[0] = buf.count(b'sv_cheats'); s.sendall(L.vconsole.prnt_packet('sv_cheats = %s\n' % mode['cheats']))
        if b'!auto quick' in buf and not ran:
            ran = True; got.append(buf)
            for l in RUN + [DONE % ('done', 0)]: s.sendall(L.vconsole.prnt_packet(l + '\n'))
threading.Thread(target=serve, daemon=True).start()
log = os.path.join(tmp, 's.log'); o = io.StringIO()
with contextlib.redirect_stdout(o): c = L.main(['--say', '!auto quick', '--port', str(srv.getsockname()[1]), '--log', log, '--timeout', '8', '--fresh'])
t = open(log, encoding='utf-8').read()
ok('session: sends, records to END, skips the backlog', c == 0 and got and b'say !auto quick' in got[0] and b'sv_cheats 1' in got[0].split(b'!auto')[0] and b'VFCS' in got[0] and 'pass=2' in t and 'LABRESULT' in t and 'pass=9' not in t, (c, t, o.getvalue()))
mode['cheats'] = 'false'; got.clear(); threading.Thread(target=serve, daemon=True).start(); o = io.StringIO()
with contextlib.redirect_stdout(o): c = L.main(['--say', '!auto quick', '--port', str(srv.getsockname()[1]), '--log', log, '--timeout', '8'])
ok('session: sv_cheats refused: exit 4, says what to do, starts nothing', c == 4 and 'sv_cheats is OFF' in o.getvalue() and not got, (c, o.getvalue(), got))
print('%d FAILED' % bad if bad else 'log tools: all passed (fake console)'); sys.exit(bool(bad))
