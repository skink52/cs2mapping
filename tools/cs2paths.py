#!/usr/bin/env python3
"""Where things are on this PC: one optional settings file, `cs2mapping.toml`, read the same way everywhere.

  python tools/cs2paths.py                 every setting, its value and where the value came from
  python tools/cs2paths.py --json          the same as JSON
  python tools/cs2paths.py --ps1           PowerShell lines that set the environment variables (`... --ps1 | Invoke-Expression`)
  python tools/cs2paths.py --bat           cmd lines (`set "CS2_ROOT=..."`) for a batch file to call

Precedence, the same for every key: command-line argument (the tool's own), then the environment variable, then the settings file,
then the built-in default (skink52's PC layout, docs/porting/setup.md). With no settings file every value is what it was before the
file existed. The file is written by `python cs2mapping.py init`; `cs2mapping.example.toml` in the repo root shows every key.

Where the file is looked for, first found wins: %CS2MAPPING_CONFIG% (a file path), `cs2mapping.toml` in the folder above this
module (the repo root in a clone, the cs2port root in the PC copy of tools/), then in the default clone `C:\\source1\\cs2mapping`.

Tools that read only environment variables still get the file's values when autoport or cs2mapping.py starts them: those call
`export_env()`, which sets each variable the file names and the environment does not already set. Nothing here writes a file
except `write()`, which `cs2mapping.py init` calls. Standard library only; Python 3.9+ (3.11+ reads TOML with tomllib, older
versions with the small reader below, which understands what `write()` writes).
"""
from __future__ import annotations

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FILE_NAME = 'cs2mapping.toml'
CS2_DEFAULT = r'C:\Program Files (x86)\Steam\steamapps\common\Counter-Strike Global Offensive'
CS2_DIR_NAME = 'Counter-Strike Global Offensive'

# key, environment variable, what it is, default (a string, or a function of the keys resolved before it), required for porting
KEYS = (
    ('cs2_root', 'CS2_ROOT', 'the CS2 install (with the Workshop Tools)', lambda r: CS2_DEFAULT, True),
    ('source1', 'CS2MAP_SOURCE1', 'the Source 1 workspace (decompiled maps, BSPSource, CS:GO pak01_dir.vpk)', lambda r: r'C:\source1', True),
    ('workspace', 'CS2PORT', 'the pipeline folder: PC copy of tools/ and autoport/, logs, work', lambda r: os.path.join(r['source1'], 'cs2port'), True),
    ('repo', 'CS2MAPPING', 'the clone of this repo that autoport reads TTT files from', lambda r: os.path.join(r['source1'], 'cs2mapping'), False),
    ('backups', 'CS2MAP_BACKUPS', 'the map backup store (made on first save)', lambda r: os.path.join(r['workspace'], 'map_backups'), False),
    ('bspsource', 'BSPSRC', 'BSPSource launcher (blank: tools/bspsrc.sh, or autoport/bspsrc.bat on the PC)', lambda r: '', False),
    ('s2v_cli', 'S2V_CLI', 'Source 2 Viewer CLI (Source2Viewer-CLI.exe)', lambda r: 'C:/source2/apps/s2v_cli_21.2/Source2Viewer-CLI.exe', False),
    ('steamcmd', 'STEAMCMD', 'SteamCMD folder (GMod player models and hats)', lambda r: r'C:\steamcmd', False),
)
KEY_NAMES = [k[0] for k in KEYS]
ENV_OF = {k[0]: k[1] for k in KEYS}


# ---------------------------------------------------------------- the file

def _parse_toml(text):
    """the subset write() produces: [section] headers, key = 'literal' or "basic" strings, true/false, integers, # comments"""
    out = {}
    cur = out
    for no, raw in enumerate(text.splitlines(), 1):
        ln = raw.strip()
        if not ln or ln.startswith('#'):
            continue
        m = re.match(r'^\[([A-Za-z0-9_.-]+)\]\s*(#.*)?$', ln)
        if m:
            cur = out.setdefault(m.group(1), {})
            continue
        m = re.match(r'''^([A-Za-z0-9_-]+)\s*=\s*('([^']*)'|"((?:[^"\\]|\\.)*)"|true|false|-?\d+)\s*(#.*)?$''', ln)
        if not m:
            raise ValueError('line %d: cannot read %r' % (no, raw))
        k, v = m.group(1), m.group(2)
        if m.group(3) is not None:
            val = m.group(3)
        elif m.group(4) is not None:
            val = re.sub(r'\\(.)', lambda e: {'n': '\n', 't': '\t', '\\': '\\', '"': '"'}.get(e.group(1), e.group(1)), m.group(4))
        elif v in ('true', 'false'):
            val = v == 'true'
        else:
            val = int(v)
        cur[k] = val
    return out


def read_file(path):
    with open(path, 'rb') as f:
        data = f.read()
    try:
        import tomllib                                   # Python 3.11+
        return tomllib.loads(data.decode('utf-8'))
    except ImportError:
        return _parse_toml(data.decode('utf-8'))


def candidates():
    out = []
    env = os.environ.get('CS2MAPPING_CONFIG')
    if env and env.lower() in ('none', 'off', '-'):    # tests, or a one-off run that must ignore the file
        return []
    if env:
        out.append(env)
    out.append(os.path.join(os.path.dirname(HERE), FILE_NAME))
    out.append(os.path.join(r'C:\source1', 'cs2mapping', FILE_NAME))
    seen, uniq = set(), []
    for p in out:
        n = os.path.normcase(os.path.abspath(p))
        if n not in seen:
            seen.add(n); uniq.append(p)
    return uniq


def find_file():
    """the settings file in use, or None"""
    for p in candidates():
        if os.path.isfile(p):
            return p
    return None


def file_values(path=None):
    """(path, {key: value}) from the settings file's [paths] table; (None, {}) without a file. A file that cannot be read raises."""
    path = path or find_file()
    if not path:
        return None, {}
    data = read_file(path)
    paths = data.get('paths', {}) if isinstance(data.get('paths'), dict) else {}
    return path, {k: str(v) for k, v in paths.items() if k in KEY_NAMES and str(v).strip()}


def _lit(v):
    return "'%s'" % v if "'" not in v and '\n' not in v else '"%s"' % v.replace('\\', '\\\\').replace('"', '\\"')


def write(path, values, notes=None):
    """write a settings file (every key, unset ones commented out). Returns the text written."""
    lines = ['# cs2mapping settings for this PC: written by `python cs2mapping.py init`, safe to edit by hand.',
             '# Not committed (.gitignore). Precedence: a tool\'s own argument, then the environment variable, then this file,',
             '# then the built-in default. A commented-out key uses its default. Every key: cs2mapping.example.toml.',
             '# Paths are TOML literal strings (single quotes), so Windows backslashes need no escaping.', '', '[paths]']
    flat = {}
    for key, env, what, default, _ in KEYS:
        lines.append('# %s (environment variable %s)' % (what, env))
        v = values.get(key)
        flat[key] = v or default(flat)
        lines.append(('%s = %s' % (key, _lit(v))) if v else ('# %s = %s   (the default)' % (key, _lit(flat[key]))))
    if notes:
        lines += [''] + ['# ' + n for n in notes]
    text = '\n'.join(lines) + '\n'
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    os.replace(tmp, path)
    return text


# ---------------------------------------------------------------- detection

def steam_roots():
    """Steam install folders from the registry (Windows), then the usual folders"""
    roots = []
    try:
        import winreg
        for hive, sub, name in ((winreg.HKEY_CURRENT_USER, r'Software\Valve\Steam', 'SteamPath'),
                                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\WOW6432Node\Valve\Steam', 'InstallPath'),
                                (winreg.HKEY_LOCAL_MACHINE, r'SOFTWARE\Valve\Steam', 'InstallPath')):
            try:
                with winreg.OpenKey(hive, sub) as k:
                    roots.append(os.path.normpath(winreg.QueryValueEx(k, name)[0]))
            except OSError:
                pass
    except ImportError:
        pass
    roots += [r'C:\Program Files (x86)\Steam', r'C:\Program Files\Steam', os.path.expanduser('~/.steam/steam'),
              os.path.expanduser('~/.local/share/Steam')]
    out = []
    for r in roots:
        if os.path.isdir(r) and os.path.normcase(r) not in [os.path.normcase(x) for x in out]:
            out.append(r)
    return out


def library_folders(vdf_text):
    """(library path, set of app ids) from steamapps/libraryfolders.vdf"""
    out = []
    for block in re.finditer(r'"\d+"\s*\{(.*?)"apps"\s*\{(.*?)\}', vdf_text, re.S):
        m = re.search(r'"path"\s*"([^"]*)"', block.group(1))
        if m:
            out.append((m.group(1).replace('\\\\', '\\'), set(re.findall(r'"(\d+)"\s*"', block.group(2)))))
    return out


def detect_cs2():
    """the CS2 install found through Steam's library list (app 730), or None"""
    for root in steam_roots():
        vdf = os.path.join(root, 'steamapps', 'libraryfolders.vdf')
        libs = []
        try:
            with open(vdf, encoding='utf-8', errors='replace') as f:
                libs = library_folders(f.read())
        except OSError:
            pass
        for lib, apps in sorted(libs, key=lambda x: '730' not in x[1]):
            p = os.path.join(lib, 'steamapps', 'common', CS2_DIR_NAME)
            if os.path.isdir(os.path.join(p, 'game')):
                return p
        p = os.path.join(root, 'steamapps', 'common', CS2_DIR_NAME)
        if os.path.isdir(os.path.join(p, 'game')):
            return p
    return None


# ---------------------------------------------------------------- resolve

def resolve(args=None, path=None, detect=True):
    """{key: {'value', 'source', 'env', 'what', 'required', 'exists'}}. source is 'argument', 'env NAME', 'file <path>',
    'detected' (cs2_root only, when the default folder does not exist) or 'default'."""
    args = args or {}
    fpath, fvals = file_values(path)
    rep, flat = {}, {}
    for key, env, what, default, required in KEYS:
        if args.get(key):
            v, src = args[key], 'argument'
        elif os.environ.get(env):
            v, src = os.environ[env], 'env ' + env
        elif key in fvals:
            v, src = fvals[key], 'file ' + fpath
        else:
            v, src = default(flat), 'default'
            if key == 'cs2_root' and detect and not os.path.isdir(v):
                d = detect_cs2()
                if d:
                    v, src = d, 'detected'
        flat[key] = v
        rep[key] = {'value': v, 'source': src, 'env': env, 'what': what, 'required': required,
                    'exists': bool(v) and os.path.exists(v)}
    return rep


def get(key):
    return resolve()[key]['value']


def export_env(path=None, environ=None):
    """set the environment variable of every key the settings file gives and the environment leaves unset, so programs this one
    starts (and modules that read the variable afterwards) see the file's values. Returns the names set. Never raises."""
    environ = os.environ if environ is None else environ
    try:
        _, fvals = file_values(path)
    except Exception as e:                               # a broken file must not stop autoport: report it and carry on
        sys.stderr.write('cs2paths: settings file not read (%s)\n' % e)
        return []
    done = []
    for key, val in fvals.items():
        env = ENV_OF[key]
        if not environ.get(env):
            environ[env] = val
            done.append(env)
    return done


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument('--json', action='store_true'); g.add_argument('--ps1', action='store_true'); g.add_argument('--bat', action='store_true')
    a = ap.parse_args(argv)
    rep = resolve()
    if a.json:
        print(json.dumps({'file': find_file(), 'paths': rep}, indent=1))
    elif a.ps1:
        for k, v in rep.items():
            if v['value']:
                print("$env:%s = '%s'" % (v['env'], v['value'].replace("'", "''")))
    elif a.bat:
        for k, v in rep.items():
            if v['value']:
                print('set "%s=%s"' % (v['env'], v['value']))
    else:
        print('settings file: %s' % (find_file() or 'none (looked for %s)' % ', '.join(candidates())))
        for k, v in rep.items():
            print('  %-10s %s  [%s]%s' % (k, v['value'] or '(blank)', v['source'], '' if v['exists'] or not v['value'] else '  MISSING'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
