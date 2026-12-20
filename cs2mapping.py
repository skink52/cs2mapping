#!/usr/bin/env python3
"""One front door for setting up this PC and for the repo's own checks. Thin: it runs existing scripts and reads the environment.

  python cs2mapping.py init [--yes] [--set key=value ...] [--mkdirs] [--force] [--offload FOLDER]
                                           write cs2mapping.toml, the one settings file (where CS2, the workspace, BSPSource ...
                                           are): CS2 is found through Steam's library list, the rest asked for (Enter keeps the
                                           value shown). --yes, or no console (an AI assistant running it), asks nothing
  python cs2mapping.py doctor [--json]     is this PC set up? Python / Node, packages, every path and where its value came from,
                                           Valve's tools, whether the PC copy of tools/ and autoport/ matches this clone, and for
                                           each missing thing where to download it and which folder it goes in
  python cs2mapping.py check               what CI runs: ci/check_repo.py, then ci/check_links.py
  python cs2mapping.py test                the unit tests: tools/tests, then autoport/tests
  python cs2mapping.py sync-pc [--apply] [--untracked] [--force] [--json]
                                           the PC copy (workspace) against this clone, by content: new, changed, kept (meant to
                                           differ: build_maps.ps1), edited on the PC, only on the PC. --apply copies new and changed
                                           files and reads them back; it never deletes (tools/syncpc.py)
  python cs2mapping.py new-project <name> [--addon NAME] [--author NAME]
                                           a new original addon from the starter template (create/starter/) in projects/<name>/:
                                           a cs_script, run.py (check, deploy, compile, build), README, NOTES, licence files
  python cs2mapping.py project-report <project> [--vmap FILE] [--json]
                                           one read-only report on a project or port: where it stands and git (create/context.py),
                                           its scripts against Valve's typings (create/test/api.py), and with --vmap a map's
                                           entities, references and wiring (tools/mapdigest.py), cross-checked: RunScriptInput
                                           names the map sends that no script answers. Static: "simulated", not "works in game".
  python cs2mapping.py gotcha <words ...> [--top 5] [--json]
                                           look a symptom, an error line or an entity up in docs/reference/cs2-gotchas.md: the
                                           best-matching rows with their section, line and short id (g-xxxxxx, data/gotchas.json),
                                           and the "By symptom" row it fits. Reads only

Only init (cs2mapping.toml), new-project (projects/<name>/) and sync-pc --apply (the PC copy) write anything. doctor exit code: 0 = everything required is there,
1 = something required is missing (listed under PROBLEMS). Optional things that are missing are listed as notes and do not fail it.
Paths: tools/cs2paths.py (argument, then environment variable, then cs2mapping.toml, then the built-in default; docs/porting/setup.md
"Paths without editing files"). Python 3.9+, stdlib only.
"""
from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import time

REPO = os.path.dirname(os.path.abspath(__file__))


sys.path.insert(0, os.path.join(REPO, 'tools'))
import cs2paths  # noqa: E402  (tools/cs2paths.py: the settings file, standard library only)


def _version(cmd):
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        r = subprocess.run([exe] + cmd[1:], capture_output=True, text=True, timeout=30)
        return (r.stdout or r.stderr).strip().splitlines()[0] if (r.stdout or r.stderr).strip() else 'present'
    except (OSError, subprocess.TimeoutExpired):
        return None


def _packages(req_file):
    """names listed in a requirements file (comments, -r lines and options skipped)"""
    out = []
    try:
        with open(os.path.join(REPO, 'requirements', req_file), encoding='utf-8') as f:
            for ln in f:
                ln = ln.split('#', 1)[0].strip()
                if ln and not ln.startswith('-'):
                    out.append(ln.split('=')[0].split('<')[0].split('>')[0].strip())
    except OSError:
        pass
    return out


def _same_text(a, b):
    """same bytes, ignoring CRLF / LF (a copy made on Windows may differ only in line endings)"""
    try:
        with open(a, 'rb') as f, open(b, 'rb') as g:
            return f.read().replace(b'\r\n', b'\n') == g.read().replace(b'\r\n', b'\n')
    except OSError:
        return False


def install_hints(p):
    """{thing: (where to get it, where it goes)} for everything doctor can find missing; p = {key: path} from cs2paths"""
    cs2, s1, ws = p['cs2_root'], p['source1'], p['workspace']
    wt = ('Steam: Library > Counter-Strike 2 > right-click > Properties > DLC > tick "Counter-Strike 2 Workshop Tools" '
          '(https://developer.valvesoftware.com/wiki/Counter-Strike_2_Workshop_Tools)')
    return {
        'cs2_root': ('Steam: install Counter-Strike 2, then run `python cs2mapping.py init` if it is not in the default Steam folder', cs2),
        'source1': ('nothing to download: make the folder (`python cs2mapping.py init --mkdirs`), or point source1 at your own in cs2mapping.toml', s1),
        'workspace': ('copy the repo\'s tools\\ and autoport\\ into it (docs/porting/setup.md "Where the repo goes on the PC")', ws),
        'resourcecompiler': (wt, os.path.join(cs2, 'game', 'bin', 'win64')),
        'import_scripts': (wt + '; the importer comes with them', os.path.join(cs2, 'game', 'csgo', 'import_scripts')),
        'content_addons': (wt + '; the folder appears once the Workshop Tools have run and made an addon', os.path.join(cs2, 'content', 'csgo_addons')),
        'cs2_vpk': ('Steam: Counter-Strike 2 > Properties > Installed Files > Verify integrity of game files', os.path.join(cs2, 'game', 'csgo')),
        'csgo_content': ('CS:GO\'s own content (materials, models, gameinfo.txt) extracted from a CS:GO install: docs/porting/setup.md, '
                         '"One-time PC setup" step 5', os.path.join(cs2, 'csgo')),
        'bspsource': ('https://github.com/ata4/bspsrc/releases/latest : bspsrc-windows.zip (Java included). Unzip it so that '
                      'bin\\java.exe is inside this folder', os.path.join(s1, 'bspsrc-windows')),
        'addon_template': ('copy Valve\'s template from the CS2 install: robocopy "%s" "%s" /E and robocopy "%s" "%s" /E' % (
            os.path.join(cs2, 'content', 'csgo_addons', 'addon_template'), os.path.join(ws, 'tools', 'addon_template', 'content'),
            os.path.join(cs2, 'game', 'csgo_addons', 'addon_template'), os.path.join(ws, 'tools', 'addon_template', 'game')),
            os.path.join(ws, 'tools', 'addon_template')),
        'csgo_vpk': ('copy csgo\\pak01_dir.vpk from a CS:GO install (only the directory file; stage C asks for the archive chunks it needs)', s1),
        'import_map_auto': ('make it once: py scripts\\make_import_map_auto.py (copied into the workspace first; docs/porting/setup.md '
                            '"One-time PC setup" step 3)', ws),
        's2v_cli': ('https://github.com/ValveResourceFormat/ValveResourceFormat/releases/latest : cli-windows-x64.zip. Unzip it and set '
                    's2v_cli in cs2mapping.toml to Source2Viewer-CLI.exe (used by the pbr step and probebake)', os.path.dirname(p['s2v_cli'])),
        'steamcmd': ('https://developer.valvesoftware.com/wiki/SteamCMD : steamcmd.zip (only for GMod player models and hats)', p['steamcmd']),
        'node': ('https://nodejs.org/en/download (the LTS installer, 22 or newer)', 'its installer\'s default folder (it adds itself to PATH)'),
        'tsc': ('after Node: npm install --global typescript@7.0.2', 'npm\'s global folder (on PATH)'),
        'git': ('https://git-scm.com/downloads/win', 'its installer\'s default folder (on PATH)'),
        'ffmpeg': ('https://ffmpeg.org/download.html (a Windows build); put its bin\\ folder on PATH', 'any folder on PATH'),
        'python_packages': ('setup.bat (or setup.sh) in the repo root makes a .venv and installs them; or the pip line above', '.venv in the repo root'),
    }


def doctor():
    problems, notes, fixes = [], [], []
    rep = {'system': {'os': platform.platform(), 'python': platform.python_version()}, 'programs': {}, 'packages': {}, 'paths': {},
           'settings_file': None, 'valve': {}, 'pc_copy': {}}
    try:
        res = cs2paths.resolve()
        rep['settings_file'] = cs2paths.find_file()
    except Exception as e:                                       # a settings file that does not parse
        problems.append('settings file %s could not be read: %s' % (cs2paths.find_file(), e))
        os.environ['CS2MAPPING_CONFIG'] = 'none'; res = cs2paths.resolve()
    P = {k: v['value'] for k, v in res.items()}
    hints = install_hints(P)

    def need(lst, text, key=None):
        lst.append(text)
        if key in hints:
            fixes.append({'problem': text, 'what': key, 'required': lst is problems, 'get': hints[key][0], 'put_it_in': hints[key][1]})

    if sys.version_info < (3, 9):
        problems.append('Python %s: the tools are run with 3.13; 3.9 is the least this script supports' % platform.python_version())

    for name, cmd in (('node', ['node', '--version']), ('tsc', ['tsc', '-v']), ('git', ['git', '--version']), ('ffmpeg', ['ffmpeg', '-version'])):
        v = _version(cmd)
        rep['programs'][name] = v
        if not v:
            need(notes, '%s not found (optional: %s)' % (name, {'node': 'script tests, compiled-material reading', 'tsc': 'script type-checks',
                                                                'git': 'repo checks', 'ffmpeg': 'audio analysis, MP4 previews'}[name]), name)

    missing_pkg = False
    for group, required in (('porting.txt', True), ('porting-optional.txt', False), ('creation.txt', False), ('models.txt', False)):
        for pkg in _packages(group):
            try:
                ver = importlib.metadata.version(pkg)
            except importlib.metadata.PackageNotFoundError:
                ver = None
            rep['packages'].setdefault(group, {})[pkg] = ver
            if ver is None:
                missing_pkg = True
                (problems if required else notes).append('Python package %s is not installed (%s): pip install -r requirements/%s -c requirements/constraints.txt'
                                                         % (pkg, 'required for porting' if required else 'optional', group))
    if missing_pkg:
        fixes.append({'problem': 'Python packages missing', 'what': 'python_packages', 'required': any('required for porting' in p for p in problems), 'get': hints['python_packages'][0], 'put_it_in': hints['python_packages'][1]})

    for key, v in res.items():
        rep['paths'][key] = {'path': v['value'], 'from': v['source'], 'exists': v['exists']}
        if key in ('bspsource', 's2v_cli', 'steamcmd'):              # programs, checked below or optional
            continue
        if not v['exists']:
            need(problems if v['required'] else notes, '%s: %s does not exist (%s; set %s in cs2mapping.toml or the environment)'
                 % (v['what'], v['value'], v['source'], key), key)
    cs2, s1, port = P['cs2_root'], P['source1'], P['workspace']

    for key, rel, required, what in (
            ('resourcecompiler', r'game\bin\win64\resourcecompiler.exe', True, 'Workshop Tools (the compiler)'),
            ('import_scripts', r'game\csgo\import_scripts\import_map_community.py', True, "Valve's map importer"),
            ('csgo_content', r'csgo\gameinfo.txt', True, 'extracted CS:GO content in <CS2>\\csgo'),
            ('cs2_vpk', r'game\csgo\pak01_dir.vpk', True, "CS2's pak01_dir.vpk"),
            ('content_addons', r'content\csgo_addons', True, 'the addon source folder'),
            ('vpk_signatures', r'game\bin\win64\vpk.signatures', False, None)):
        p = os.path.join(cs2, rel)
        ok = os.path.exists(p)
        rep['valve'][key] = ok
        if key == 'vpk_signatures':
            if ok:
                notes.append('vpk.signatures is present: the importer fails while it exists (run_import.bat renames it each run)')
        elif not ok and os.path.isdir(cs2):
            need(problems if required else notes, '%s not found: %s' % (what, p), key)
    for key, p, what, required in (('bspsource', os.path.join(s1, 'bspsrc-windows', 'bin', 'java.exe'), 'BSPSource (its Windows image)', True),
                                   ('addon_template', os.path.join(port, 'tools', 'addon_template', 'content'), 'tools\\addon_template (copied from the CS2 install)', True),
                                   ('csgo_vpk', os.path.join(s1, 'pak01_dir.vpk'), "CS:GO's pak01_dir.vpk", True),
                                   ('import_map_auto', os.path.join(port, 'import_map_auto.py'), 'import_map_auto.py (the importer without its prompt)', False)):
        if key == 'bspsource' and P['bspsource']:
            p = P['bspsource']
        ok = os.path.exists(p)
        rep['valve'][key] = ok
        if not ok and os.path.isdir(port if key != 'bspsource' else s1):
            need(problems if required else notes, '%s not found: %s' % (what, p), key)
    for key, what in (('s2v_cli', 'Source 2 Viewer CLI (optional: the pbr step, probebake)'), ('steamcmd', 'SteamCMD (optional: GMod player models and hats)')):
        ok = os.path.exists(P[key])
        rep['valve'][key] = ok
        if not ok:
            need(notes, '%s not found at %s' % (what, P[key]), key)

    # the PC copy is what runs: compare it with this clone
    differ, missing, n = [], [], 0
    for area in ('tools', 'autoport'):
        src = os.path.join(REPO, area); dst = os.path.join(port, area)
        if not os.path.isdir(dst) or os.path.normcase(os.path.abspath(dst)) == os.path.normcase(src):
            continue
        for fn in sorted(os.listdir(src)):
            a = os.path.join(src, fn)
            if not os.path.isfile(a) or not fn.endswith(('.py', '.bat', '.md', '.vmap', '.vpost')):
                continue
            n += 1
            b = os.path.join(dst, fn)
            if not os.path.exists(b):
                missing.append(area + '/' + fn)
            elif not _same_text(a, b):
                differ.append(area + '/' + fn)
    rep['pc_copy'] = {'compared': n, 'differ': differ, 'missing': missing}
    if differ or missing:
        notes.append('the PC copy under %s is not this clone: %d differ, %d missing (%s%s). Run python cs2mapping.py sync-pc (docs/porting/setup.md)'
                     % (port, len(differ), len(missing), ', '.join((differ + missing)[:6]), ', ...' if len(differ + missing) > 6 else ''))

    fixes.sort(key=lambda f: not f['required'])                  # what blocks porting first, optional extras after
    rep['problems'] = problems; rep['notes'] = notes; rep['fixes'] = fixes; rep['ok'] = not problems
    return rep


def show(rep):
    print('cs2mapping doctor  (%s, Python %s)' % (rep['system']['os'], rep['system']['python']))
    print('\nPrograms');  [print('  %-8s %s' % (k, v or 'not found')) for k, v in rep['programs'].items()]
    print('\nPython packages')
    for group, pk in rep['packages'].items():
        print('  %-22s %s' % (group, ', '.join('%s %s' % (k, v or 'MISSING') for k, v in pk.items())))
    print('\nPaths  (settings file: %s)' % (rep['settings_file'] or 'none; `python cs2mapping.py init` writes one'))
    for k, v in rep['paths'].items():
        print('  %-10s %s  [%s]%s' % (k, v['path'] or '(blank)', v['from'], '' if v['exists'] or not v['path'] else '  MISSING'))
    print('\nValve tools and content');  print('  ' + ', '.join('%s %s' % (k, 'yes' if v else 'no') for k, v in rep['valve'].items()))
    c = rep['pc_copy']
    print('\nPC copy of tools/ and autoport/: %d files compared, %d differ, %d missing' % (c['compared'], len(c['differ']), len(c['missing'])))
    if rep['notes']:
        print('\nNotes');  [print('  - ' + n) for n in rep['notes']]
    print('\nPROBLEMS' if rep['problems'] else '\nOK: everything required for porting is in place.')
    for p in rep['problems']:
        print('  - ' + p)
    if rep['fixes']:
        print('\nHow to get what is missing')
        for f in rep['fixes']:
            print('  %s%s\n      get it:     %s\n      put it in:  %s' % (f['what'], '' if f['required'] else ' (optional)', f['get'], f['put_it_in']))


# ---------------------------------------------------------------- init: the settings file

def _ask(prompt, default, interactive):
    if not interactive:
        return default
    try:
        a = input('%s\n  [%s]: ' % (prompt, default or 'blank')).strip().strip('"')
    except EOFError:
        return default
    return a or default


def init(out=None, yes=False, force=False, mkdirs=False, sets=(), offload=None):
    """Write cs2mapping.toml: CS2 found through Steam's library list, the rest from today's defaults, each one asked for (Enter keeps
    it). Without a console (an AI assistant running it) or with --yes nothing is asked. Never overwrites a different file without --force."""
    # both ends a console: Windows reports NUL as a tty, and an AI assistant's shell pipes stdout
    interactive = not yes and sys.stdin is not None and sys.stdin.isatty() and sys.stdout.isatty()
    out = out or os.path.join(REPO, cs2paths.FILE_NAME)
    given = {}
    for s in sets:
        k, _, v = s.partition('=')
        if k not in cs2paths.KEY_NAMES:
            print('unknown key %r (keys: %s)' % (k, ', '.join(cs2paths.KEY_NAMES))); return 2
        given[k] = v.strip().strip('"')
    try:
        old = cs2paths.file_values(out)[1] if os.path.isfile(out) else {}
    except Exception as e:
        print('%s exists but cannot be read (%s): fix or move it first' % (out, e)); return 2
    if not interactive:
        print('Not asking (no console, or --yes): writing what was found; change a value with --set key=value or by editing the file.')
    print('Settings file: %s\n' % out)
    detected = cs2paths.detect_cs2()
    values, flat = {}, {}
    for key, env, what, default, required in cs2paths.KEYS:
        if key in given:
            v, why = given[key], '--set'
        elif key in old:
            v, why = old[key], 'the existing file'
        elif os.environ.get(env):
            v, why = os.environ[env], 'environment variable ' + env
        elif key == 'cs2_root' and detected:
            v, why = detected, "Steam's library list"
        else:
            v, why = default(flat), 'default'
        if key not in given:
            v = _ask('%s (%s, from %s)%s' % (key, what, why, '' if not v or os.path.exists(v) else ' - NOT FOUND'), v, interactive)
        flat[key] = v
        exists = bool(v) and os.path.exists(v)
        print('  %-10s %s  (%s)%s' % (key, v or '(blank)', why, '' if exists or not v else '  not found'))
        if v and not exists and mkdirs and key in ('source1', 'workspace', 'backups'):
            os.makedirs(v, exist_ok=True); print('             made the folder')
        if v and (v != default(flat) or key in given or key in old or key == 'cs2_root'):
            values[key] = v

    # Everything on one drive is the default and all a PC needs. Another drive is only an option for a PC short of space.
    if offload is None and 'backups' not in given and 'backups' not in old:
        offload = _ask('\nOptional, only if this drive is short of space: a folder on another drive for the map backups (the store '
                       'that grows most), e.g. E:\\cs2_offload. Enter keeps everything on one drive', '', interactive)
    if offload:
        values['backups'] = flat['backups'] = os.path.join(offload, 'map_backups')
        print('  %-10s %s  (offloaded; made on first save)' % ('backups', values['backups']))
        print('  Other big folders can be moved to that drive too, with a junction left at the old path: '
              'docs/porting/setup.md "Offloading to another drive".')
    elif not interactive:
        print('\nEverything stays on one drive (the default). To put the map backups on another drive: --offload <folder>.')
    if os.path.isfile(out) and old != values and not force:
        if not interactive or _ask('\n%s already exists with other values. Replace it? (y/n)' % out, 'n', True).lower() != 'y':
            print('\nNot written: %s exists with other values (use --force to replace it).' % out); return 1
    cs2paths.write(out, values)
    print('\nWrote %s. Next: python cs2mapping.py doctor' % out)
    return 0


def run(cmds):
    for c in cmds:
        print('> ' + ' '.join(c[1:]), flush=True)
        r = subprocess.run(c, cwd=REPO)
        if r.returncode:
            return r.returncode
    return 0


def project_report(project, vmap=None):
    """One report on a project or port from the three read-only helpers, each still usable alone:
    create/context.py (where it stands), create/test/api.py (its scripts against the typings), tools/mapdigest.py (a map's entities
    and wiring, when --vmap names one). Nothing is written and nothing here runs CS2: the report's level is "simulated" at best."""
    for d in ('create', os.path.join('create', 'test'), 'tools'):
        p = os.path.join(REPO, d)
        if p not in sys.path: sys.path.insert(0, p)
    import context, api
    root = context.find_project(project)
    snap = context.snapshot(root)
    rep = {'project': snap['project'], 'path': snap['path'], 'level': 'simulated', 'manual_check_required': True,
           'status_file': snap['status_file'], 'where': [{'title': w['title'], 'line': w['line']} for w in snap['where']],
           'git': snap['git'], 'tests': snap['tests']['commands'], 'overrides': snap['overrides'], 'warnings': []}
    decls = api.parse(os.path.join(REPO, 'create', 'test', 'point_script.d.ts')); allow = api.load_allow(api.ALLOW)
    scripts = []; answered = set()
    for s in snap['scripts']:
        f = os.path.join(root, s['file'])
        try: unknown, dep = api.check(decls, f)
        except OSError: continue
        kept = [t for _, t in dep if api.allowed(allow, f, t.split(' is deprecated')[0])]
        scripts.append({'file': s['file'], 'bytes': s['bytes'], 'invalid': [t for _, t in unknown],
                        'deprecated': [t for _, t in dep if t not in kept], 'allowed_deprecated': len(kept)})
    answered = set(snap['script_facts'].get('inputs', [])); prefixes = set()
    for s in snap['scripts']:                              # names built at run time: OnScriptInput("Cmd_" + i, ...) answers every Cmd_*
        try:
            with open(os.path.join(root, s['file']), encoding='utf-8', errors='replace') as fh: src = fh.read()
        except OSError: continue
        prefixes |= set(re.findall(r'OnScriptInput\(\s*["\']([^"\']+)["\']\s*\+', src)) | set(re.findall(r'OnScriptInput\(\s*`([^`$]+)\$\{', src))
    rep['scripts'] = scripts
    rep['api'] = {'invalid': sum(len(s['invalid']) for s in scripts), 'deprecated': sum(len(s['deprecated']) for s in scripts),
                  'allowed_deprecated': sum(s['allowed_deprecated'] for s in scripts)}
    if rep['api']['invalid']: rep['warnings'].append('%d script call(s) the typings do not declare' % rep['api']['invalid'])
    if rep['api']['deprecated']: rep['warnings'].append('%d deprecated script call(s) with no allowlist reason' % rep['api']['deprecated'])
    if snap['git']['uncommitted']: rep['warnings'].append('%d uncommitted file(s) in the folder: someone may be working here' % len(snap['git']['uncommitted']))
    if vmap:
        import mapdigest
        d = mapdigest.digest(vmap, limit=0)
        sm = d['summary']
        rep['map'] = {'file': d['map'], 'bytes': d['bytes'], 'entities': sm['entities_in_map'], 'classes': len(sm['by_class']),
                      'top_classes': dict(list(sm['by_class'].items())[:12]), 'meshes': sm['meshes'], 'bounds': sm.get('bounds'),
                      'dangling_targets': sm['dangling_targets'], 'duplicate_names': len(sm.get('duplicate_names') or {}),
                      'references': sm.get('reference_counts', {}), 'scripts': sm.get('references', {}).get('scripts', {}),
                      'script_inputs': sm['script_inputs']}
        missing = sorted(n for n in set(sm['script_inputs']) - answered if not any(n.startswith(p) for p in prefixes)) if scripts else []
        if missing: rep['map']['inputs_no_script_answers'] = missing; rep['warnings'].append('the map sends %d RunScriptInput name(s) no script here answers (literal OnScriptInput names only; names built at run time are not seen)' % len(missing))
        if sm['dangling_targets']: rep['warnings'].append('%d output target(s) no entity in the file is named (may be named at run time)' % len(sm['dangling_targets']))
    return rep


def show_report(r):
    print('%s  (%s)   level: %s, never "works in game"' % (r['project'], r['path'], r['level']))
    for w in r['where']: print('  where it stands: %s  [%s line %d]' % (w['title'], r['status_file'], w['line']))
    print('  git: %s, %d uncommitted, last: %s' % (r['git']['branch'], len(r['git']['uncommitted']), (r['git']['recent'] or ['none'])[0]))
    print('  scripts: %d   api: %d invalid, %d deprecated, %d deprecated kept by the allowlist' % (len(r['scripts']), r['api']['invalid'], r['api']['deprecated'], r['api']['allowed_deprecated']))
    for s in r['scripts']:
        for t in s['invalid'] + s['deprecated']: print('    %s: %s' % (s['file'], t[:150]))
    if 'map' in r:
        m = r['map']
        print('  map %s: %d entities in %d classes, %d meshes, %d dangling targets, %d duplicate names; references %s' % (
            m['file'], m['entities'], m['classes'], m['meshes'], len(m['dangling_targets']), m['duplicate_names'], m['references'] or 'none'))
        if m.get('inputs_no_script_answers'): print('    RunScriptInput names no script answers: ' + ', '.join(m['inputs_no_script_answers'][:20]))
    for c in r['tests'][:6]: print('  test: ' + c)
    for w in r['warnings']: print('  WARNING: ' + w)
    if not r['warnings']: print('  no warnings from the static checks')


STARTER = os.path.join(REPO, 'create', 'starter')
SKINK = 'skink52 (https://github.com/skink52)'
NAME_RX = r'[a-z0-9][a-z0-9_]{1,40}'


def project_licence(title, author):
    """the repo's standard licence pair for a new project (docs/creation/workshop.md "Licence"): the root LICENSE's PolyForm text under
    a header naming the project and its copyright holder; the CC BY-NC text is copied unchanged"""
    with open(os.path.join(REPO, 'LICENSE'), encoding='utf-8') as f:
        root = f.read()
    rule = root.index('\n---')                          # the rule above "# PolyForm Noncommercial License 1.0.0"
    year = time.strftime('%Y')
    who = author or SKINK
    plain = who.split(' (')[0]
    head = ('%s\nCopyright (c) %s %s\n\n'
            'Free for any non-commercial use: copy, change, share and run it.\n'
            "Not for commercial use: don't sell it, paywall it, or build it into a paid product or service.\n\n"
            '- Code, scripts, tools and docs: PolyForm Noncommercial License 1.0.0 (full text below).\n'
            '- Art, models, textures, sounds, music and maps made for this project: Creative Commons\n'
            '  Attribution-NonCommercial 4.0 International (CC BY-NC 4.0), full text in LICENSE-CC-BY-NC-4.0.txt.\n'
            '  Attribution: "%s by %s".\n\n'
            'Extra permission (on top of both licences): running this work on a game server is allowed,\n'
            'including community servers that take donations or sell perks (VIP, skins, etc.), as long as\n'
            'access to this work itself is not sold or paywalled and the work is not resold.\n\n'
            "Not covered: Valve's files and tools the project uses (CS2, its Workshop Tools, the cs_script typings) belong to Valve.\n\n"
            'Required Notice: Copyright (c) %s %s\n') % (title, year, who, title, plain, year, who)
    return head + root[rule:]


NEXT_STEPS = """
Next:
  cd {rel}
  python run.py check        the script against Valve's typings, the type check and the mock engine
  then README.md step 2: make the map in Hammer (addon {addon}); steps 3-5: deploy, compile, try it in CS2.

To list it with the other projects, add a row to the project table in README.md and in CLAUDE.md ("Start here"):
  README.md:  | {name}: <one line on the game> | [{rel}]({rel}) | Active |
  CLAUDE.md:  | {name} | `{rel}/` | `{rel}/NOTES.md`, `README.md` |"""


def _rel(path):
    """path relative to the repo, with / separators; the absolute path when it is not under the repo (on Windows another drive
    makes os.path.relpath raise: CI's temp folder is on C:, its checkout on D:)"""
    try:
        rel = os.path.relpath(path, REPO)
    except ValueError:
        return os.path.abspath(path)
    return os.path.abspath(path) if rel.startswith('..') else rel.replace(os.sep, '/')


def new_project(name, addon=None, author=None, dest_root=None):
    """projects/<name>/ from create/starter/: the script, run.py (check / deploy / compile / build), the mock's entities, README with
    the AI disclaimer, NOTES (status), TESTING, and the two licence files. Writes only the new folder; refuses an existing one."""
    if not re.fullmatch(NAME_RX, name or ''):
        print('A project name is lower-case letters, digits and _ (2-41 characters), e.g. mg_mygame: it becomes the map, script and entity names.')
        return 2
    addon = addon or name
    if not re.fullmatch(NAME_RX, addon):
        print('An addon name is lower-case letters, digits and _ (2-41 characters).'); return 2
    dest = os.path.join(dest_root or os.path.join(REPO, 'projects'), name)
    if os.path.exists(dest):
        print('%s already exists: nothing written. Pick another name, or work in that folder.' % dest); return 1
    subs = {'__NAME__': name, '__ADDON__': addon, '__DATE__': time.strftime('%d %b %Y').lstrip('0')}
    tmp = dest + '.part'                                 # built aside, then renamed: never a half-made project folder
    if os.path.exists(tmp):
        shutil.rmtree(tmp)
    written = []
    for dp, dns, fns in os.walk(STARTER):
        dns[:] = [d for d in dns if d not in ('__pycache__', 'out')]
        for fn in fns:
            if fn.endswith(('.pyc', '.pyo')):
                continue
            src = os.path.join(dp, fn)
            rel = os.path.relpath(src, STARTER)
            with open(src, encoding='utf-8') as f:
                text = f.read()
            for k, v in subs.items():
                rel, text = rel.replace(k, v), text.replace(k, v)
            out = os.path.join(tmp, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with open(out, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
            written.append(rel.replace(os.sep, '/'))
    with open(os.path.join(tmp, 'LICENSE'), 'w', encoding='utf-8', newline='\n') as f:
        f.write(project_licence(name, author))
    shutil.copyfile(os.path.join(REPO, 'LICENSE-CC-BY-NC-4.0.txt'), os.path.join(tmp, 'LICENSE-CC-BY-NC-4.0.txt'))
    written += ['LICENSE', 'LICENSE-CC-BY-NC-4.0.txt']
    os.rename(tmp, dest)
    rel = _rel(dest)
    print('Made %s/ (%d files): %s' % (rel, len(written), ', '.join(sorted(written))))
    print(NEXT_STEPS.format(rel=rel, addon=addon, name=name))
    return 0


def gotcha(argv):
    """`gotcha <words> [--top N] [--json]`: the cs2-gotchas entries that best match a symptom, an error line or an entity name, each with
    its section, line and id (ci/gotchas_index.py reads docs/reference/cs2-gotchas.md itself, so it is never out of date)"""
    ap = argparse.ArgumentParser(prog='cs2mapping gotcha', description='look a symptom or error up in docs/reference/cs2-gotchas.md')
    ap.add_argument('words', nargs='+', help='what you saw, e.g. doors stay shut, or an error line')
    ap.add_argument('--top', type=int, default=5, help='how many entries to print (default 5)')
    ap.add_argument('--json', action='store_true', help='print the matches as JSON')
    a = ap.parse_args(argv)
    sys.path.insert(0, os.path.join(REPO, 'ci'))
    import gotchas_index as G
    syms, res = G.find(G.build(), ' '.join(a.words), a.top)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if a.json:
        print(json.dumps({'symptoms': syms, 'entries': [dict(e, score=sc) for sc, e in res]}, indent=1, ensure_ascii=False))
    elif res:
        print(G.show((syms, res)))
    else:
        print('No gotcha matches %r. Try fewer or other words (an entity class, a key, a word from the error), or read the '
              '"By symptom" table: %s#by-symptom' % (' '.join(a.words), G.SRC))
    return 0 if res else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cs2mapping', description='init, doctor, check, test, sync-pc, new-project, project-report, gotcha (see the module docstring)')
    ap.add_argument('cmd', choices=['init', 'doctor', 'check', 'test', 'sync-pc', 'new-project', 'project-report', 'gotcha'])
    ap.add_argument('project', nargs='?', help='project-report: a folder under projects/ or ports/ (name or path); new-project: the new name')
    ap.add_argument('--vmap', help='project-report: a .vmap to digest as well (read only)')
    ap.add_argument('--json', action='store_true', help='doctor, project-report: print the report as JSON')
    ap.add_argument('--yes', action='store_true', help='init: ask nothing, write what was found')
    ap.add_argument('--force', action='store_true', help='init: replace an existing settings file with other values')
    ap.add_argument('--mkdirs', action='store_true', help='init: make the source1 / workspace / backups folders if they are missing')
    ap.add_argument('--set', action='append', default=[], metavar='KEY=VALUE', help='init: give a setting (repeatable), e.g. --set cs2_root=D:\\Steam\\...')
    ap.add_argument('--out', help='init: write the settings file here instead of the repo root')
    ap.add_argument('--offload', metavar='FOLDER', help='init, optional: keep the map backups in FOLDER on another drive (only to save space; one drive is the default)')
    ap.add_argument('--addon', help='new-project: the addon folder name, if not the project name')
    ap.add_argument('--author', help="new-project: the copyright holder in LICENSE (default skink52, the repo's standard)")
    if argv is None: argv = sys.argv[1:]
    if argv and argv[0] == 'sync-pc':                 # its own options (tools/syncpc.py)
        import syncpc
        return syncpc.main(argv[1:], repo=REPO)
    if argv and argv[0] == 'gotcha':                  # free words, not one name
        return gotcha(argv[1:])
    a = ap.parse_args(argv)
    py = sys.executable
    if a.cmd == 'init':
        return init(a.out, a.yes, a.force, a.mkdirs, a.set, a.offload)
    if a.cmd == 'project-report':
        if not a.project: ap.error('project-report needs a project (python create/context.py --list)')
        rep = project_report(a.project, a.vmap)
        print(json.dumps(rep, indent=1)) if a.json else show_report(rep)
        return 0
    if a.cmd == 'new-project':
        if not a.project: ap.error('new-project needs a name, e.g. python cs2mapping.py new-project mg_mygame')
        return new_project(a.project, a.addon, a.author)
    if a.cmd == 'doctor':
        rep = doctor()
        print(json.dumps(rep, indent=1)) if a.json else show(rep)
        return 0 if rep['ok'] else 1
    if a.cmd == 'check':
        return run([[py, 'ci/check_repo.py'], [py, 'ci/check_links.py', '--anchors', '--baseline', 'ci/known_broken_links.txt']])
    return run([[py, '-m', 'unittest', 'discover', '-s', 'tools/tests', '-p', 'test_*.py'],
                [py, '-m', 'unittest', 'discover', '-s', 'autoport/tests', '-p', 'test_*.py']])


if __name__ == '__main__':
    sys.exit(main())
