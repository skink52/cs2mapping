"""Open issues across the ports, and which existing pass fixes each one. Report only: it reads the ports' README "Open" lists and
cleanup logs (and, with --content, the deployed addons) and prints; it never runs a pass and never writes a file.

  python openissues.py [--table] [--ports DIR] [--content DIR] [--json FILE]     per issue: ports, count, fixing pass, kind, pass date
  python openissues.py --plan [--kind gameplay|cosmetic] [--only PASS[,PASS]] [--port ADDON ...] [--content DIR]
                                                                                 dry text: the commands per port (stage_d.py, laserhurt.py,
                                                                                 run_pass.py), with the vmap path, the pass and why
  python openissues.py --stale [--content DIR]                                   README Open lines a later pass already fixed (prune by hand)

Inputs: ports/<addon>/README.md ("## Open ..." section: one bullet per issue) and ports/<addon>/*_cleanup_log.txt ("TO CHECK:" lines,
"Follow-up pass (<date>): a, b" headers written by stage_d.py / run_pass.py, "== <pass>" section headers, and the log lines each pass
writes when it ran). With --content <CS2>/content/csgo_addons the addon's own maps/<addon>_cleanup_log.txt is read instead of the repo
copy when it exists (it is the one the passes append to), and the deployed map is checked read-only (tools/mapdigest.py) where a check
exists: trigger_hurt named <laser>_hurt / laserhurt_N for the lasers, trigger_gravity and game_ui left in the map, port_smoke particles,
materials/spotlights/ in the addon, the overlay vmats in the addon,
a skybox_reference for a split 3D skybox. Without --content the status comes from the log text only.

PATTERNS below maps an issue line (regex) to the pass that fixes it, whether it is gameplay or cosmetic, and the date the pass became
available for maps already through stage C (git history of tools/stage_d.py, tools/laserhurt.py, tools/stage_c.py). A port made before
that date never got the pass unless someone ran it later. plan=False rows are reported but never planned (conditional, opt-in, or
manual). The plan is text for a person or a supervised session to review and run: Hammer closed on the map, no test-server lock
(slime_server.lock), a backup first (docs/reference/file-safety.md). Every pass here edits the .vmap; the change shows only after the
next map compile.

"level": a read of text files (and of the deployed .vmap with --content), not of the running map: "untested" in the words of
docs/reference/compatibility.md. Exit 0 (report), 2 (no ports folder).
"""
import argparse, collections, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
S1 = os.environ.get('CS2MAP_SOURCE1') or r'C:\source1'
CS2 = os.environ.get('CS2_ROOT') or r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'

# key: (regex on the issue line, pass, how, kind, date the pass became available, needs the CS:GO VMF, plan, evidence regex in the log
#       that the pass ran, note). how: stage_d (stage_d.py pass), run_pass (stage C step through run_pass.py), laserhurt (laserhurt.py),
#       manual (a tool or Hammer work with choices), none (no pass exists).
P = collections.namedtuple('P', 'key rx pass_ how kind date vmf plan evidence note')
PATTERNS = [
    P('laser_damage', r'lasers did damage in CS:GO but there is no trigger_hurt', 'laserhurt', 'laserhurt', 'gameplay', '2026-10-24', True, True,
      None, 'damaging env_lasers are only visual in CS2 until laserhurt adds a trigger_hurt along each'),
    P('trigger_gravity', r'\d+ trigger_gravity \(.*not converted automatically', 'gravity', 'stage_d', 'gameplay', '2026-10-19', False, True,
      r'trigger_gravity \(does nothing to players in CS2\) ->', 'trigger_gravity does nothing to players in CS2'),
    P('game_ui', r'\d+ game_ui \(.*not converted automatically|`?game_ui`? \S+ is dead in CS2', 'gameui', 'stage_d', 'gameplay', '2026-10-29', False, True,
      r'\d+ game_ui -> script', 'game_ui does nothing in CS2; the pass polls the keys from the io script'),
    P('point_spotlight', r'\d+ point_spotlight\b', 'spotbeam', 'stage_d', 'cosmetic', '2026-11-24', True, True,
      r'point_spotlight: \d+ beams rebuilt', 'the importer drops point_spotlight; the pass rebuilds the beams as cones from the VMF'),
    P('dust_smoke', r'\d+ func_dustmotes\b|\d+ env_spritetrail\b|func_dustmotes (weren.t|were not) recreated', 'smoke', 'stage_d', 'cosmetic', '2026-11-24', True, True,
      r'^- smoke: .* -> info_particle_system', 'dust motes / sprite trails draw nothing in CS2; the pass makes port_smoke particles from the VMF'),
    P('overlay_vmat', r'overlay materials not converted: .*\(vmat not in addon\)|decal overlays not converted \(no vmat in the addon\)', 'assets,overlays', 'run_pass',
      'cosmetic', '2026-10-17', False, True, None,
      'overlay vmats the addon lacks; assets rebuilds them from CS:GO\'s VPK, then overlays converts them (whether assets reaches overlay '
      'materials is Untested: audit 20 Dec rank 13). Needs the CS:GO pak01_NNN chunks staged as <root>\\vpk\\csgo_pak01_NNN.vpk'),
    P('overlay_depth', r'\d+ static overlays have a projection depth >= \d+', 'overlaydepth', 'stage_d', 'cosmetic', '2026-10-26', True, True,
      r'static overlays: projection depth set to', 'deep overlays can draw as a box with the overlay invisible'),
    P('probe_cover', r'\d+ static func_breakable / func_brush meshes are not fully inside an env_combined_light_probe_volume', 'probecover', 'stage_d',
      'cosmetic', '2026-10-27', False, True, r'probecover: added \d+ light probe volumes|probes: every static func_breakable', 'static brush entities outside a probe volume are lit wrong'),
    P('placeholder_overlays', r'placeholder static overlays left alone, no CS:GO texture size', 'overlayfix', 'stage_d', 'cosmetic', '2026-10-26', True, False,
      None, 'texture size unknown at the time; rerun only once the texture is in the addon'),
    P('physics_push', r'physics props: if player pushes on them feel wrong', 'physpush', 'stage_d', 'gameplay', '2026-10-29', False, False,
      r'physpush|players push physics props', 'conditional: only if pushing feels wrong in game'),
    P('color_correction', r'\d+ color_correction\b', 'colorcorrect', 'stage_d', 'cosmetic', '2026-11-23', True, False,
      r'color_correction ->', 'opt-in until one map is seen in game'),
    P('sky_camera', r'CS:GO 3D skybox \(sky_camera', 'skysplit.py', 'manual', 'cosmetic', '2026-10-17', False, False,
      r'skybox_reference', 'a separate skybox map: a choice per map (or delete the geometry)'),
    P('fog', r'\d+ env_fog_controller\b', '-', 'none', 'cosmetic', '', False, False, None, 'no pass: fog is set by hand (env_volumetric_fog_controller / post-processing)'),
    P('light_glow', r'\d+ env_lightglow\b', '-', 'none', 'cosmetic', '', False, False, None, 'no pass'),
    P('precipitation', r'\d+ func_precipitation\b', '-', 'none', 'cosmetic', '', False, False, None, 'no pass'),
]
_RX = {p.key: re.compile(p.rx, re.I) for p in PATTERNS}
_EV = {p.key: re.compile(p.evidence, re.I | re.M) for p in PATTERNS if p.evidence}
BY_KEY = {p.key: p for p in PATTERNS}
FOLLOW = re.compile(r'^Follow-up pass \(([^)]*)\): (.*)$')
SECTION = re.compile(r'^== (\w+)')
LASER = re.compile(r'(\S+) at (-?[\d.]+ -?[\d.]+ -?[\d.]+) \(damage ([\d.]+)\)')
VMAT = re.compile(r'(materials/[^;()]+?\.vmat) \(vmat not in addon\)')
NOSRC = re.compile(r'(materials/[^;()]+?\.vmat) \([^)]*no CS:GO source')   # assets looked and found nothing to rebuild from
LEVEL = 'untested'


def _count(p, text):
    if p.key == 'laser_damage': return len(LASER.findall(text)) or 1
    if p.key == 'overlay_vmat':
        n = len(VMAT.findall(text))
        if n: return n
        m = re.search(r'(\d+) [^;]*decal overlays not converted', text)
        return int(m.group(1)) if m else 1
    m = re.search(r'(\d+) (?:' + {'trigger_gravity': 'trigger_gravity', 'game_ui': 'game_ui', 'point_spotlight': 'point_spotlight',
                                  'dust_smoke': 'func_dustmotes|env_spritetrail', 'overlay_depth': 'static overlays',
                                  'probe_cover': 'static func_breakable', 'physics_push': '', 'color_correction': 'color_correction',
                                  'fog': 'env_fog_controller', 'light_glow': 'env_lightglow', 'precipitation': 'func_precipitation'}.get(p.key, 'x^') + ')', text)
    if p.key == 'physics_push':
        m = re.search(r'the map has (\d+) physics props', text)
    return int(m.group(1)) if m else 1


def match(text):
    """the PATTERNS keys an issue line matches (an exclusion-list line can name several dropped classes)"""
    return [p.key for p in PATTERNS if _RX[p.key].search(text)]


def _lines(path):
    with open(path, encoding='utf-8', errors='replace') as f: return f.read().splitlines()


def read_open(readme):
    """README "## Open..." bullets: [(line number, text)], continuation lines joined"""
    if not os.path.exists(readme): return []
    out, on = [], False
    for i, ln in enumerate(_lines(readme), 1):
        if ln.startswith('## '):
            on = bool(re.match(r'## Open\b', ln)); continue
        if not on: continue
        if ln.startswith('- '): out.append([i, ln[2:].strip()])
        elif ln.startswith((' ', '\t')) and ln.strip() and out: out[-1][1] += ' ' + ln.strip()
    return [tuple(x) for x in out]


def read_log(path):
    """cleanup log -> {'todo': [(line, text)], 'ran': [(line, date, set(passes))], 'lines': [str]}"""
    lines = _lines(path) if path and os.path.exists(path) else []
    todo, ran = [], []
    for i, ln in enumerate(lines, 1):
        m = FOLLOW.match(ln)
        if m: ran.append((i, m.group(1), {x.strip() for x in m.group(2).split(',') if x.strip()})); continue
        m = SECTION.match(ln)
        if m: ran.append((i, '', {m.group(1)})); continue
        if 'TO CHECK' in ln:
            todo.append((i, ln.split('TO CHECK', 1)[1].lstrip(': -').strip()))
    return {'todo': todo, 'ran': ran, 'lines': lines}


def last_fix(p, log):
    """line number of the last sign in the log that p's pass ran (a Follow-up header naming it, a == section, or its own log line)"""
    passes = set(p.pass_.split(','))
    best = None
    for i, _, s in log['ran']:
        if passes <= s: best = i        # assets,overlays: assets alone does not convert the overlays (stage_c retries only with both)
    if p.key in _EV:
        for i, ln in enumerate(log['lines'], 1):
            if 'TO CHECK' not in ln and _EV[p.key].search(ln): best = max(best or 0, i)
    return best


class MapCheck:
    """read-only checks of the deployed addon (content/csgo_addons/<addon>); each returns (done: bool | None, detail)"""
    def __init__(self, content, addon):
        self.dir = os.path.join(content, addon) if content else None
        self.vmap = os.path.join(self.dir, 'maps', addon + '.vmap') if self.dir else None
        self._d = None

    def ok(self): return bool(self.vmap and os.path.isfile(self.vmap))

    def others(self):
        """the vmaps in the addon's maps/ when maps/<addon>.vmap is not there (a renamed map: ttt_island17_pezversion -> ttt_island)"""
        if not self.dir or self.ok(): return []
        return sorted(os.path.basename(x) for x in glob.glob(os.path.join(self.dir, 'maps', '*.vmap')))

    def digest(self):
        if self._d is None:
            sys.path.insert(0, HERE)
            import mapdigest
            try: self._d = mapdigest.digest(self.vmap, classes=('trigger_hurt', 'trigger_gravity', 'game_ui', 'info_particle_system', 'skybox_reference'), limit=100000)
            except Exception as ex: self._d = {'error': '%s: %s' % (type(ex).__name__, ex)}
        return self._d

    def check(self, key, text, vmats=None):
        if not self.ok(): return None, 'no deployed vmap'
        if key in ('laser_damage', 'trigger_gravity', 'game_ui', 'dust_smoke', 'sky_camera') and 'error' in self.digest():
            return None, 'vmap not read (%s)' % self.digest()['error'][:120]
        if key == 'laser_damage':
            names = [n for n, _, _ in LASER.findall(text)]
            hurts = [e.get('name', '') for e in self.digest()['entities'] if e['class'] == 'trigger_hurt']
            want = {n.lower() + '_hurt' for n in names}
            got = [h for h in hurts if h.lower() in want or re.match(r'laserhurt_\d+$', h, re.I)]
            if names and len(got) >= len(names): return True, 'map has %d laser hurts (%s)' % (len(got), ', '.join(sorted(set(got)))[:120])
            return False, 'map has %d of %d laser hurts' % (len(got), len(names) or 1)
        if key in ('trigger_gravity', 'game_ui'):
            n = self.digest()['summary']['by_class'].get(key, 0)
            return (n == 0), 'map has %d %s' % (n, key)
        if key == 'dust_smoke':
            parts = [k for k in self.digest()['summary'].get('references', {}).get('particles', {}) if 'port_smoke' in k.lower()]
            return (bool(parts) or None), ('map has %d port_smoke particle systems' % len(parts) if parts else 'no port_smoke particles in the map')
        if key == 'point_spotlight':
            have = glob.glob(os.path.join(self.dir, 'materials', 'spotlights', 'spot_*.vmat'))
            return (bool(have) or None), ('addon has %d spotlight beam materials' % len(have) if have else 'no materials/spotlights/ in the addon')
        if key == 'sky_camera':
            n = self.digest()['summary']['by_class'].get('skybox_reference', 0)
            sky = [os.path.basename(x) for x in glob.glob(os.path.join(self.dir, 'maps', '*sky*.vmap')) if os.path.normcase(x) != os.path.normcase(self.vmap)]
            if n: return True, 'map has %d skybox_reference%s' % (n, ' (%s)' % ', '.join(sky) if sky else '')
            return None, ('no skybox_reference in the map, but the addon has %s' % ', '.join(sky) if sky else 'no skybox_reference in the map')
        if key == 'overlay_vmat':
            mats = vmats if vmats is not None else VMAT.findall(text)
            if not mats: return None, 'no vmat names in the line'
            miss = [x for x in mats if not os.path.isfile(os.path.join(self.dir, x.replace('/', os.sep)))]
            return (not miss), ('%d of %d overlay vmats now in the addon' % (len(mats) - len(miss), len(mats)) + ('; missing: ' + ', '.join(miss) if miss else ''))
        return None, ''


def scan(ports_dir, content=None, only_ports=()):
    """every port -> {'addon', 'log', 'log_src', 'issues': [...], 'readme': [...], 'unmatched': n}"""
    out = []
    for d in sorted(glob.glob(os.path.join(ports_dir, '*', ''))):
        addon = os.path.basename(os.path.dirname(d))
        if only_ports and addon not in only_ports: continue
        mc = MapCheck(content, addon)
        live = os.path.join(mc.dir, 'maps', addon + '_cleanup_log.txt') if mc.dir else None
        repo_logs = sorted(glob.glob(os.path.join(d, '*_cleanup_log.txt')))
        logp = live if live and os.path.isfile(live) else (repo_logs[0] if repo_logs else None)
        log = read_log(logp)
        readme = read_open(os.path.join(d, 'README.md'))
        issues = {}
        unmatched = 0
        for src, items in (('log', log['todo']), ('readme', readme)):
            for line, text in items:
                keys = match(text)
                if not keys and src == 'log': unmatched += 1
                for k in keys:
                    it = issues.setdefault(k, {'key': k, 'log_line': None, 'log_text': None, 'readme_lines': [], 'count': 0})
                    if src == 'log':
                        it['log_line'], it['log_text'] = line, text; it['count'] = _count(BY_KEY[k], text)
                    else:
                        it['readme_lines'].append((line, text))
                        if not it['count']: it['count'] = _count(BY_KEY[k], text)
        nosrc = {x.lower() for _, t in log['todo'] for x in NOSRC.findall(t)}
        for k, it in issues.items():
            p = BY_KEY[k]
            it['plan'] = p.plan
            if k == 'overlay_vmat' and it['log_text']:
                allm = VMAT.findall(it['log_text'])
                it['vmats'] = [x for x in allm if x.lower() not in nosrc]
                it['no_source'] = [x for x in allm if x.lower() in nosrc]
                if allm:
                    it['count'] = len(it['vmats'])
                    if not it['vmats']: it['plan'] = False
            fix = last_fix(p, log)
            if it['log_line'] is not None:
                status = 'fixed (log)' if fix and fix > it['log_line'] else 'open'
            else:
                status = 'fixed (log)' if fix else 'open (README only)'
            why = ''
            if fix:
                hdr = [(i, dt, s) for i, dt, s in log['ran'] if i == fix]
                why = ('log line %d: %s' % (fix, ('Follow-up pass (%s): %s' % (hdr[0][1], ', '.join(sorted(hdr[0][2]))) if hdr[0][1] else '== ' + ', '.join(hdr[0][2])))
                       if hdr else 'log line %d: %s' % (fix, log['lines'][fix - 1].strip()[:120]))
            text = it['log_text'] or (it['readme_lines'][0][1] if it['readme_lines'] else '')
            done, detail = (mc.check(k, text, it.get('vmats')) if content else (None, ''))
            if it.get('no_source'): detail = (detail + '; ' if detail else '') + '%d with no CS:GO source (assets found none), left out' % len(it['no_source'])
            if k == 'overlay_vmat' and it.get('vmats') == [] and it.get('no_source'): done = None
            if done is True: status, why = 'fixed (map)', detail
            elif done is False: status = 'open'; why = detail
            elif detail and content: why = (why + '; ' if why else '') + detail
            it.update(status=status, why=why, pass_=p.pass_, how=p.how, kind=p.kind, date=p.date)
        out.append({'addon': addon, 'log': logp, 'log_src': ('addon' if logp == live else 'repo') if logp else None,
                    'vmap': mc.vmap if mc.ok() else None, 'other_vmaps': mc.others(), 'issues': [issues[k] for k in BY_KEY if k in issues],
                    'readme': readme, 'unmatched': unmatched})
    return out


def table(ports):
    agg = collections.OrderedDict((p.key, {'open': [], 'fixed': []}) for p in PATTERNS)
    for port in ports:
        for it in port['issues']:
            agg[it['key']]['fixed' if it['status'].startswith('fixed') else 'open'].append((port['addon'], it['count']))
    rows = []
    for k, v in agg.items():
        if not v['open'] and not v['fixed']: continue
        p = BY_KEY[k]
        rows.append({'issue': k, 'pass': p.pass_, 'how': p.how, 'kind': p.kind, 'pass_date': p.date, 'planned': p.plan,
                     'open_ports': [a for a, _ in v['open']], 'open_count': sum(c for _, c in v['open']),
                     'fixed_ports': [a for a, _ in v['fixed']], 'note': p.note})
    return rows


def find_bsp(addon, dirs):
    hits = []
    for d in dirs:
        if not os.path.isdir(d): continue
        for dp, dns, fs in os.walk(d):
            for f in fs:
                if f.lower().endswith('.bsp') and f.lower().startswith(addon.lower()): hits.append(os.path.join(dp, f))
    return sorted(hits, key=lambda h: (len(os.path.basename(h)), h))


def plan(ports, kind=None, only=None, root=None, pc=None, maps=None, content=None, bsp_dirs=(), stamp='before-backfill'):
    """dry text, one block per port with something to run"""
    root = root or os.path.join(S1, 'cs2port', 'work'); pc = pc or os.path.join(S1, 'cs2port'); maps = maps or os.path.join(S1, 'maps')
    content = content or os.path.join(CS2, 'content', 'csgo_addons')
    tools = os.path.join(pc, 'tools'); auto = os.path.join(pc, 'autoport')
    lines, totals, blocks = [], collections.Counter(), []
    for port in ports:
        todo = [it for it in port['issues'] if it['plan'] and not it['status'].startswith('fixed') and (not kind or it['kind'] == kind)
                and (not only or any(x in only for x in it['pass_'].split(',')) or it['key'] in (only or ()))]
        if not todo: continue
        a = port['addon']
        vmap = os.path.normpath(os.path.join(content, a, 'maps', a + '.vmap'))
        vmf = os.path.join(maps, a + '.vmf')
        b = ['', '# ---- %s' % a, '# vmap: %s' % vmap]
        for it in todo:
            src = ('log line %d' % it['log_line']) if it['log_line'] else ('README line %d' % it['readme_lines'][0][0])
            b.append('#   %-16s [%s] %d: %s (%s; pass available since %s)' % (it['pass_'], it['kind'], it['count'], BY_KEY[it['key']].note, src, it['date']))
            if it['why']: b.append('#       %s' % it['why'])
            totals[it['pass_']] += 1
        b.append('# needs: Hammer closed on this map, no slime_server.lock, CS2 not running on this addon')
        if not os.path.isfile(vmf):
            bsps = find_bsp(a, bsp_dirs)
            b.append('# %s is missing: pclocal root copies it and the VMF passes read it. Decompile the BSP the port was made from' % vmf)
            b.append('# (check the README import report; entity data is all these passes read, so prep.py\'s re-save fixes are not needed):')
            if bsps:
                b.append('"%s" -o "%s" "%s"' % (os.path.join(auto, 'bspsrc.bat'), vmf, bsps[0]))
                if len(bsps) > 1: b.append('#   other BSPs that match: %s' % ', '.join(bsps[1:])[:300])
            else: b.append('#   no BSP named %s* found under %s: decompile it by hand' % (a, ', '.join(bsp_dirs) or '(no BSP folders)'))
        b.append('python "%s" root %s "%s"' % (os.path.join(auto, 'pclocal.py'), a, root))
        b.append('python "%s" save "%s" --pin %s' % (os.path.join(tools, 'mapbackup.py'), vmap, stamp))
        # pclocal apply copies every file under out\<addon> (and out\<addon>_game) that differs from the addon, not only this run's:
        # an earlier run's io script, materials or log left there would go back over newer addon files (backed up, but reverted)
        b.append('# out\\%s and out\\%s_game must hold only this run\'s files: apply copies every file there that differs from the addon' % (a, a))
        for d in (os.path.join(root, 'out', a), os.path.join(root, 'out', a + '_game')):
            if os.path.isdir(d):
                b.append('#   %s holds an earlier run\'s files: move it aside first' % d)
                b.append('move "%s" "%s.old_%s"' % (d, d, stamp))
        sd = sorted({x for it in todo if it['how'] == 'stage_d' for x in it['pass_'].split(',')})
        rp = sorted({x for it in todo if it['how'] == 'run_pass' for x in it['pass_'].split(',')}, key=lambda x: ['assets', 'overlays'].index(x) if x in ('assets', 'overlays') else 9)
        wvmap = os.path.join(root, 'content', a, 'maps', a + '.vmap'); ovmap = os.path.join(root, 'out', a, 'maps', a + '.vmap')
        if rp:
            b.append('python "%s" %s "%s" %s' % (os.path.join(tools, 'run_pass.py'), a, root, ','.join(rp)))
            b.append('python "%s" apply %s "%s" --dry-run' % (os.path.join(auto, 'pclocal.py'), a, root))
            b.append('python "%s" apply %s "%s"' % (os.path.join(auto, 'pclocal.py'), a, root))
        if sd:
            b.append('python "%s" %s "%s" %s' % (os.path.join(tools, 'stage_d.py'), a, root, ','.join(sd)))
        if any(it['how'] == 'laserhurt' for it in todo):
            src = ovmap if sd else wvmap
            b.append('python "%s" "%s" "%s" "%s"' % (os.path.join(tools, 'laserhurt.py'), src, os.path.join(root, 'source1', 'maps', a + '.vmf'), ovmap))
        if sd or any(it['how'] == 'laserhurt' for it in todo):
            b.append('python "%s" apply %s "%s" --dry-run' % (os.path.join(auto, 'pclocal.py'), a, root))
            b.append('python "%s" apply %s "%s"' % (os.path.join(auto, 'pclocal.py'), a, root))
        if port.get('other_vmaps'):
            k = b.index('# needs: Hammer closed on this map, no slime_server.lock, CS2 not running on this addon')
            b[k + 1:] = ['# ' + x for x in b[k + 1:]]
            b.insert(k + 1, '# NOT RUNNABLE AS IS: the addon has no maps/%s.vmap (it has %s); stage_d.py, run_pass.py and pclocal read maps/<addon>.vmap, '
                            'so the commands below are commented out: run the passes on the renamed map by hand' % (a, ', '.join(port['other_vmaps'])))
        b.append('# then: mapdigest the vmap for the new entities, and compile (the edits show only after the next build)')
        blocks.append({'addon': a, 'vmap': vmap, 'vmf_present': os.path.isfile(vmf), 'items': [
            {'issue': it['key'], 'pass': it['pass_'], 'kind': it['kind'], 'count': it['count'], 'why': BY_KEY[it['key']].note,
             'source': ('log', it['log_line']) if it['log_line'] else ('readme', it['readme_lines'][0][0]), 'evidence': it['why']} for it in todo]})
        lines += b
    head = ['# openissues --plan: dry text, nothing has been run. Review each block, then run it with Hammer closed and a backup taken.',
            '# %d ports, %s' % (len(blocks), ', '.join('%s %d' % kv for kv in sorted(totals.items())) or 'nothing to run')]
    return '\n'.join(head + lines) + '\n', blocks, dict(totals)


def stale(ports):
    """README Open lines whose every matched issue a later pass (or, with --content, the deployed map) shows fixed"""
    out = []
    for port in ports:
        st = {it['key']: it for it in port['issues']}
        for line, text in port['readme']:
            keys = match(text)
            if not keys or not all(st[k]['status'].startswith('fixed') for k in keys): continue
            out.append({'addon': port['addon'], 'readme_line': line, 'text': text, 'issue': ','.join(keys),
                        'pass': ','.join(st[k]['pass_'] for k in keys), 'why': '; '.join(st[k]['why'] for k in keys)})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--table', action='store_true', help='per issue: ports, count, fixing pass (default)')
    g.add_argument('--plan', action='store_true', help='dry commands per port (never run)')
    g.add_argument('--stale', action='store_true', help='README Open lines a later pass already fixed')
    ap.add_argument('--ports', default=os.path.join(REPO, 'ports'))
    ap.add_argument('--content', help='CS2 content/csgo_addons: read the live cleanup logs and check the deployed maps (read only)')
    ap.add_argument('--port', action='append', default=[], help='only this addon (repeatable)')
    ap.add_argument('--kind', choices=('gameplay', 'cosmetic'))
    ap.add_argument('--only', help='only these passes (comma list, e.g. laserhurt,spotbeam,smoke)')
    ap.add_argument('--root', help=r'working root for the plan (default C:\source1\cs2port\work)')
    ap.add_argument('--pc', help=r'PC pipeline folder for the plan (default C:\source1\cs2port)')
    ap.add_argument('--maps', help=r'folder of the CS:GO VMFs pclocal root copies (default C:\source1\maps)')
    ap.add_argument('--bsp-dir', action='append', default=None, help='folders to look for the BSP in when a VMF is missing (repeatable)')
    ap.add_argument('--json', metavar='FILE', help='also write the report as JSON (never into ports/ or an addon)')
    a = ap.parse_args(argv)
    if not os.path.isdir(a.ports): print('no ports folder: %s' % a.ports, file=sys.stderr); return 2
    ports = scan(a.ports, a.content, set(a.port))
    rep = {'level': LEVEL, 'manual_check_required': True, 'ports': len(ports), 'content_checked': bool(a.content)}
    if a.plan:
        bsp = a.bsp_dir if a.bsp_dir is not None else [os.path.join(S1, 'bspsrc-windows', 'mg maps'), os.path.join(S1, 'bspsrc-windows', "bsp's")]
        text, blocks, totals = plan(ports, a.kind, set(a.only.split(',')) if a.only else None, a.root, a.pc, a.maps, a.content, bsp)
        sys.stdout.write(text); rep.update(plan=blocks, totals=totals)
    elif a.stale:
        rows = stale(ports)
        for r in rows: print('%s README.md:%d [%s -> %s] %s\n    %s' % (r['addon'], r['readme_line'], r['issue'], r['pass'], r['why'], r['text'][:200]))
        print('%d README Open lines look fixed by a later pass (prune by hand after checking)' % len(rows)); rep['stale'] = rows
    else:
        rows = table(ports)
        print('%-20s %-16s %-9s %-10s %5s %6s  %s' % ('issue', 'pass', 'kind', 'since', 'ports', 'count', 'open ports (fixed)'))
        for r in rows:
            print('%-20s %-16s %-9s %-10s %5d %6d  %s%s' % (r['issue'], r['pass'] + ('' if r['planned'] else '*'), r['kind'], r['pass_date'] or '-',
                  len(r['open_ports']), r['open_count'], ' '.join(r['open_ports']), ('  (fixed: %s)' % ' '.join(r['fixed_ports'])) if r['fixed_ports'] else ''))
        print('* not planned (conditional, opt-in, manual or no pass). Log lines no pattern matched: %d' % sum(p['unmatched'] for p in ports))
        rep['table'] = rows
    if a.json:
        rp = os.path.abspath(a.json)
        if rp.lower().startswith(os.path.abspath(a.ports).lower() + os.sep) or (a.content and rp.lower().startswith(os.path.abspath(a.content).lower())):
            print('--json must not point into ports/ or the addons', file=sys.stderr); return 2
        with open(rp, 'w', encoding='utf-8') as f: json.dump(rep, f, indent=1, default=list)
    return 0


if __name__ == '__main__':
    sys.exit(main())
