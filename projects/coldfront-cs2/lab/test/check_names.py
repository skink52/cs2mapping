"""check_names.py: do CONTRACT.md, the script and the written map name the same things? Reads files and runs the mock; no CS2.

  python test/check_names.py [--map out/mg_tanklab.vmap]        exit 1 on a mismatch

1 CONTRACT.md section 5: every name of its tables is in the map with the class it gives; every other `tk_ gs_ snd_ ...` name in the text exists.
2 The built script: every entity it asked for while the mock ran all experiments, probes and commands, and every such name written out in
  it, is in the map. Every input it fired and output it listens to belongs to that entity's class in the installed FGDs.
3 Keyvalues against the contract's form table (solid, interactExclude, spawnflags, LagCompensate, health, the script's path ...), read from the
  map itself, not from entities.json; and entities.json against the map, key by key.
4 Points, tours and tanks named in the script are in yard.json.
AI-generated (Claude) for skink52. A match here says the files agree, not that CS2 does what the names promise."""
import argparse, json, os, re, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'map'))
import make_map as M                                                     # sets REPO's create/ and tools/ paths; reading helpers only
import fgdcat
G, dmx = M.G, M.dmx
bad, notes = [], []
PRE = r'(?:tk|gs|gear|wheel|shell|fx|snd|fog|pp|bd)_'
# asked for by code that copes with their absence: only D1 and P7 have a drawn hull, X1's sound is unused
MAYBE = lambda n: re.fullmatch(r'tk_\w+_vis', n) is not None
# not in any FGD, on purpose: probe G4 asks whether CS2 still takes it (contract 4.6)
PROBE_INPUTS = {('player', 'SetFogController')}

NODE = r'''
import { makeEngine, Keys } from './test/mock_lab.mjs';
const asked = new Set(), sent = new Set(), outs = new Set(), problems = [];
const take = (E) => { E.asked.forEach((n) => asked.add(n)); E.sent.forEach((n) => sent.add(n)); problems.push(...E.problems, ...E.exceptions()); };
const E = makeEngine({ profile: 'ideal' }); const cls = new Map(E.ents.map((e) => [e, e._c]));
const old = E.conns.set.bind(E.conns); E.conns.set = (k, v) => { outs.add(v.target._c + ' ' + v.output); return old(k, v); };
E.run(1); E.chat('!auto quick'); E.run(900, () => /LABRESULT/.test(E.log[E.log.length - 1] || ''));
const a = E.join(false, 2); E.run(0.3);
for (const c of ['e1 side', 'e1 kerb street', 'e1 hull', 'e2 me', 'e2 me pair', 'e3 human', 'e3 human awp', 'e3 human shotgun', 'e4', 'e7', 'e7 1', 'e7 2', 'e7 3', 'e7 4', 'e7 5', 'e7 6', 'e8', 'e9', 'g1', 'g1 alt', 'g2', 'g3 thermal', 'g3 plain', 'g4', 'g4 main', 'g5', 'g7', 'g7 off', 'out', 'form P3 nocol', 'form P3 excl', 'tour D2 sbend 150', 'solo D1']) { E.chat('!' + c, a); E.run(c === 'e9' ? 45 : 2.2); if (c[0] === 'e') { E.chat('!stop'); E.run(0.2); } }
for (let i = 0; i < 10; i++) { E.keys(a, Keys.ATTACK); E.run(5.2); }           // ten shells: every effect and sound of the pools
E.chat('!stop'); take(E);
console.log('\n@@' + JSON.stringify({ asked: [...asked], sent: [...sent], outs: [...outs], problems }));
'''


def expand(tok, ids):
    """`tk_<id>_hull`, `shell_1..24`, `snd_*`, `wheel_1..8` -> names or a regex"""
    m = re.fullmatch(r'(.*?)(\d+)\.\.(\d+)', tok)
    if m: return [m[1] + str(i) for i in range(int(m[2]), int(m[3]) + 1)]
    if '<id>' in tok: return [tok.replace('<id>', i) for i in ids]
    return [tok]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--map', default=os.path.join(ROOT, 'out', 'mg_tanklab.vmap')); a = ap.parse_args()
    yard, ents = M.load('yard.json'), M.load('entities.json'); cat = fgdcat.load()
    E = {}                                                               # name -> (class, {lower key: value}), from the map
    for c in G.world_of(dmx.DMX.load(a.map)).get('children'):
        if c.type != 'CMapEntity': continue
        p = {q[0]: q[2] for q in G.props_of(c).attrs}
        n = p.get('targetname') or ''
        if n: E[n] = (p['classname'], {k.lower(): str(v) for k, v in p.items()})
    ids = list(yard['tanks'])

    # ---- 1 the contract's text
    txt = open(os.path.join(ROOT, 'CONTRACT.md'), encoding='utf-8').read(); rows = 0
    sec = txt.split('## 5. Entities')[1].split('Tanks: P1')[0]
    for line in sec.splitlines():
        q = [x.strip() for x in line.strip().strip('|').split('|')]
        if not line.startswith('|') or len(q) < 2 or q[0] in ('Names', '---'): continue
        want = set(re.findall(r'`((?:prop|info|env|point|post|light)_\w+)`', q[1])); names = re.findall(r'`([^`]+)`', q[0]); rows += 1
        for t in names:
            for n in expand(t, ids):
                hit = [k for k in E if re.fullmatch(re.escape(n).replace(r'\*', r'.*'), k)]
                if not hit and not MAYBE(n): bad.append('contract: %s is not in the map' % n)
                for k in hit:
                    if want and E[k][0] not in want: bad.append('contract: %s is a %s, the contract says %s' % (k, E[k][0], '/'.join(sorted(want))))
    for t in sorted(set(re.findall(r'`(%s[^`\s]*)`' % PRE, txt))):
        if '<part>' in t: continue
        t = re.sub(r'_n$', '_1', t)
        for n in expand(t, ids):
            if not any(re.fullmatch(re.escape(n).replace(r'\*', r'.*'), k) for k in E) and not MAYBE(n): bad.append('contract text: `%s` is not in the map' % n)

    # ---- 2 the script
    js = open(os.path.join(ROOT, 'out', 'mg_tanklab.js'), encoding='utf-8').read(); code = js[js.index('const BUILD ='):]
    r = subprocess.run(['node', '--input-type=module', '-e', NODE], cwd=ROOT, capture_output=True, text=True, encoding='utf-8')
    if '@@' not in r.stdout: print(r.stdout[-800:], r.stderr[-1500:]); return 1
    run = json.loads(r.stdout.split('@@')[1])
    for p in run['problems']: bad.append('mock: ' + p[:160])
    for n in run['asked']:
        if n not in E and not MAYBE(n): bad.append('script asks for %s, the map has none' % n)
    lit = set(re.findall(r'"(%s\w*[A-Za-z0-9])"' % PRE, code))
    for n in sorted(lit):
        if n not in E: bad.append('script writes out "%s", the map has none' % n)
    for stem in sorted(set(re.findall(r'"(%s(?:\w*_)?)" \+' % PRE, code))):
        if not any(k.startswith(stem) for k in E): bad.append('script builds names from "%s", nothing in the map starts so' % stem)
    for what, lst, i in (('input', run['sent'], 0), ('output', run['outs'], 1)):
        for s in lst:
            c, n = s.split(' ')
            if n.lower() not in cat.io(c)[i] and (c, n) not in PROBE_INPUTS: bad.append('%s %s is not on %s in the FGDs' % (what, n, c))
    unused = sorted(k for k in E if re.match(PRE, k) and k not in run['asked'] and not k.startswith(('bd_', 'pp_')))
    if unused: notes.append('in the map, not used by the script: ' + ' '.join(unused))

    # ---- 3 keyvalues, from the map
    def key(n, k, v):
        have = E.get(n, ('', {}))[1].get(k.lower(), '')
        if have != v: bad.append('%s: %s is %r, the contract wants %r' % (n, k, have, v))
    for i, t in yard['tanks'].items():
        h, f, phys = 'tk_%s_hull' % i, t['form'], t['arch'] == 'E'
        if h not in E: continue
        if (E[h][0] == 'prop_physics_override') != phys: bad.append('%s is a %s but arch %s' % (h, E[h][0], t['arch']))
        excl = {'excl': 'player', 'pair': 'player', 'exclmove': 'player,player_movement'}.get(f, '')
        for part in ('hull', 'turret'):
            n = 'tk_%s_%s' % (i, part)
            if part == 'turret' and phys: key(n, 'solid', '0'); continue
            key(n, 'interactExclude', excl)
            if not phys: key(n, 'solid', '6'); key(n, 'LagCompensate', str(t['lag']))
            if int(E[n][1].get('health', 0)) < 100000: bad.append('%s: health too low for damage outputs' % n)
            fl = int(E[n][1].get('spawnflags', 0))
            if bool(fl & 256) != (f == 'nocol') and not phys: bad.append('%s: spawnflag 256 (collision off) against form %s' % (n, f))
            if not phys and fl & 2560 != 2560: bad.append('%s: spawnflags 512 + 2048 missing' % n)
        if ('tk_%s_vis' % i in E) != (f == 'pair'): bad.append('%s: drawn hull against form %s' % (i, f))
        if f == 'pair': key('tk_%s_vis' % i, 'solid', '0'); key(h, 'rendermode', 'kRenderNone')
        if ('monument' in E[h][1]['model']) != (t['size'] == 'monument'): bad.append('%s: model against size %s' % (h, t['size']))
        o = next(e['origin'] for e in ents if e['name'] == h)
        if abs(o[0] - t['home'][0]) + abs(o[1] - t['home'][1]) > .1: bad.append('%s does not stand at home' % h)
    key('script', 'cs_script', 'maps/scripts/mg_tanklab.vjs')
    for n in E:
        if n.endswith('_cam') or n == 'gs_dolly': key(n, 'spawnflags', '2')
        if 'model_archetype' in next((e['keys'] for e in ents if e['name'] == n), {}): key(n, 'model_archetype', '')
        if n.startswith('snd_') and E[n][1].get('sourceentityname') and E[n][1]['sourceentityname'] not in E: bad.append('%s: source entity %s missing' % (n, E[n][1]['sourceentityname']))
    if not M.verify(a.map): bad.append('map against yard.json / entities.json: see above')

    # ---- 4 the yard's names in the script
    for n in set(re.findall(r'\bpt\("(\w+)"\)', code)) | set(re.findall(r'YARD\.points\.(\w+)', code)) | set(re.findall(r'(?:boothPos|labCrowd|labGridAt)\("(\w+)"', code)):
        if n not in yard['points']: bad.append('script: no point %s in yard.json' % n)
    for n in set(re.findall(r'(?:atTour|tour)\(\w+, "(\w+)"', code)) | set(re.findall(r'YARD\.tours\.(\w+)', code)):
        if n not in yard['tours']: bad.append('script: no tour %s in yard.json' % n)
    for n in set(re.findall(r'labTank\("(\w+)"\)', code)):
        if n not in yard['tanks']: bad.append('script: no tank %s in yard.json' % n)
    for p in ('shooter', 'bait'):
        if not all('%s%d' % (p, i) in yard['points'] for i in range(1, 5)): bad.append('yard: %s1..4' % p)
    for n in notes: print('note  ' + n)
    for b in dict.fromkeys(bad): print('FAIL  ' + b)
    print('names: %d contract rows, %d names asked by the script, %d written out, %d inputs, %d outputs, %d named entities: %s' % (rows, len(run['asked']), len(lit), len(run['sent']), len(run['outs']), len(E), '%d problems' % len(set(bad)) if bad else 'all agree (offline check)'))
    return 1 if bad else 0


if __name__ == '__main__': sys.exit(main())
