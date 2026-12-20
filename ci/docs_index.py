#!/usr/bin/env python3
"""Build docs/index.json: a compact, machine-readable map of the repo for AI agents (and anyone scripting against it).

  python ci/docs_index.py            write docs/index.json
  python ci/docs_index.py --check    compare with the file on disk: exit 1 if it lists a path that no longer exists,
                                     print a note (exit 0) if it is only out of date (run without --check to refresh)
  python ci/docs_index.py --stdout   print it instead of writing

What goes in it, all read from files already in the repo (nothing is typed twice, so it cannot say something they don't):
  routes        the "Start here: which project?" table in CLAUDE.md: what the user says, the folder, what to read first, and the
                maps (the addon / map names in its last column, so a map name finds its project: create/context.py reads them)
  read_first    the few files every session should know about
  docs          every tracked Markdown doc outside projects/ and ports/<map>/ (and the generated gallery pages): path, title, size;
                for files over BIG_KB its section titles (h2, without a trailing
                "(date, source)" note), so an agent can grep for one section and read it instead of the file
  tools         every row of the tool indexes (tools/README.md, create/README.md, scripts/README.md, ...): file, index, section,
                the first sentence of what it does
  known_issues  the sections of docs/reference/cs2-gotchas.md with their entry counts (table rows / bullets), plus the other "what is broken" lists
  galleries     the picture galleries and catalogues (player models, hats), with the machine-readable catalogue next to each

One entry per line, so `grep` on the file works. Python 3.9+, stdlib. Reads tracked files; writes only docs/index.json.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = 'docs/index.json'
BIG_KB = 40
WHAT_MAX = 140

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_links import slug  # noqa: E402  (GitHub's anchor rules, the same ones the link check uses)

READ_FIRST = [
    ('CLAUDE.md', 'rules for every AI session and the project routing table (AGENTS.md, GEMINI.md, .cursorrules point here)'),
    ('docs/INDEX.md', 'one page that points at everything: known issues, galleries, scripts, porting, map generation, big files'),
    ('docs/reference/compatibility.md', 'the words for how far something was checked (Untested ... Playtested)'),
    ('QUICKSTART.md', 'port one map, or start your own map with a script'),
    ('CAPABILITIES.md', 'plain-language list of what the toolkit can do'),
]

TOOL_INDEXES = ['tools/README.md', 'tools/weapons/README.md', 'create/README.md', 'create/test/README.md', 'create/anim/README.md',
                'create/playermodels/README.md', 'create/hats/README.md', 'create/serverplugins/README.md', 'scripts/README.md',
                'autoport/README.md', 'ci/README.md', 'legacy/README.md']

GALLERIES = [
    ('create/playermodels/PACKGALLERY.md', 'player models by franchise and Workshop pack (pictures)', 'create/playermodels/catalog.json'),
    ('create/playermodels/GALLERY.md', 'player models A to Z (pictures)', 'create/playermodels/catalog.json'),
    ('create/playermodels/MODELS.md', 'player models: full table (CS2 path, triangles, warnings, batch)', 'create/playermodels/catalog.json'),
    ('create/hats/HATS.md', 'hats and accessories (pictures, ids)', 'create/hats/catalog.json'),
]

KNOWN_ISSUES = [
    ('docs/reference/cs2-gotchas.md', 'what breaks in CS2 and the fix (sections below)'),
    ('docs/reference/cs_script-notes.md', 'cs_script API patterns and traps'),
    ('docs/reference/external-tools.md', 'outside tools and their traps'),
    ('ports/README.md', 'every port, its status and open issues (each ports/<map>/README.md has the detail)'),
    ('autoport/REVIEW.md', 'how held autoport maps are reviewed'),
    ('ci/known_broken_links.txt', 'links CI accepts as broken for now'),
    ('data/gotchas.json', 'every cs2-gotchas entry with a short id, plus the By symptom table (ci/gotchas_index.py); '
                          'look one up with python cs2mapping.py gotcha <words>'),
]

SKIP = re.compile(r'^(projects/|ports/[^/]+/|create/playermodels/(pages|batches)/|docs/porting/borrowed-2026-11/|archive/)')
FENCE = re.compile(r'^\s*(```|~~~)')
HTML = re.compile(r'</?(?:br|img|a|b|i|em|strong|sub|sup|span|div|p|details|summary|code|kbd)\b[^>]*>', re.I)   # real tags only: <addon> stays
HEAD = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
MAP_NAME = re.compile(r'^[a-z0-9]+_[a-z0-9_]*\*?$')


def tracked() -> list[str]:
    out = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z'], capture_output=True, check=True).stdout
    return [p for p in out.decode('utf-8', 'replace').split('\0') if p and (ROOT / p).exists()]


def read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding='utf-8', errors='replace')


def plain(md: str) -> str:
    """Markdown cell -> plain text: links to their text, no bold/code marks, collapsed spaces."""
    s = re.sub(r'!?\[((?:[^\]\\]|\\.)*)\]\([^)]*\)', r'\1', md)
    s = HTML.sub(' ', s).replace('**', '').replace('`', '')
    return re.sub(r'\s+', ' ', s).strip()


def short(heading: str) -> str:
    """A section title without its trailing "(date, source)" note: enough to grep for, and the list stays small."""
    return re.sub(r'\s*\([^)]*\)\s*$', '', plain(heading)) or plain(heading)


def first_sentence(text: str) -> str:
    m = re.match(r'(.+?[.!?])(\s|$)', text)
    s = m.group(1) if m and len(m.group(1)) >= 20 else text
    return s if len(s) <= WHAT_MAX else s[:WHAT_MAX - 3].rstrip() + '...'


def headings(text: str):
    """(level, title) for each heading outside code fences."""
    fenced = False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
            continue
        m = None if fenced else HEAD.match(line)
        if m:
            yield len(m.group(1)), m.group(2)


def cells(line: str) -> list[str]:
    s = line.strip()
    if not (s.startswith('|') and s.endswith('|')):
        return []
    return [c.strip() for c in re.split(r'(?<!\\)\|', s[1:-1])]


def routes() -> list[dict]:
    out, on = [], False
    for line in read('CLAUDE.md').splitlines():
        c = cells(line)
        if c[:1] == ['User says']:
            on = True
            continue
        if on and not c:
            break
        if on and c and not set(c[0]) <= set('-: '):
            folder = [p for p in re.findall(r'`([^`]+)`', c[1]) if '/' in p] if len(c) > 1 else []

            def resolve(p, folder=folder):
                # "docs/DESIGN.md" in a project's row is relative to the project's folder
                for f in folder:                      # the project's own file first (its README.md, not the root one)
                    if '<' not in f and '*' not in f and not p.startswith(f) and (ROOT / f / p).is_file():
                        return f.rstrip('/') + '/' + p
                return p
            reads = [resolve(p) for p in re.findall(r'`([^`]+)`', c[2]) if p.endswith('.md')] if len(c) > 2 else []
            # the "Maps (addon names)" column: map / addon names (`mg_hellescape`, `cs16_dust2`, a `ttt_*` pattern) in backticks
            maps = [m for m in re.findall(r'`([^`]+)`', c[3]) if MAP_NAME.match(m)] if len(c) > 3 else []
            out.append({'says': c[0], 'folder': folder, 'read_first': reads, 'maps': maps})
    return out


def docs(files: list[str]) -> list[dict]:
    out = []
    for f in sorted(files):
        if not f.endswith('.md') or (SKIP.match(f) and f != 'ports/README.md'):
            continue
        text = read(f)
        heads = list(headings(text))
        title = next((plain(t) for lv, t in heads if lv == 1), Path(f).stem)
        kb = round((ROOT / f).stat().st_size / 1024)
        e = {'path': f, 'title': title, 'kb': kb}
        if kb > BIG_KB:
            e['big'] = True
            e['sections'] = [short(t) for lv, t in heads if lv == 2]
        out.append(e)
    return out


def tools(files: list[str]) -> list[dict]:
    out = []
    for idx in TOOL_INDEXES:
        if idx not in files:
            continue
        section, header, base = '', None, str(Path(idx).parent).replace('\\', '/')
        for line in read(idx).splitlines():
            m = HEAD.match(line)
            if m:
                section, header = plain(m.group(2)), None
                continue
            c = cells(line)
            if not c:
                header = None
                continue
            if header is None:
                header = [plain(x).lower() for x in c]
                continue
            if set(c[0]) <= set('-: '):
                continue
            m = re.match(r'\s*`([^`]+)`', c[0])
            if not m:
                continue
            name = m.group(1).split()[0].rstrip(',')
            if not re.search(r'\.(py|mjs|js|sh|bat|ps1|cs|json|txt|md)$|/$', name):
                continue
            col = next((i for i, h in enumerate(header) if h.startswith('what')), 1)
            what = first_sentence(plain(c[col])) if col < len(c) else ''
            path = name if '/' in name and (ROOT / name).exists() else f'{base}/{name}'.lstrip('./')
            e = {'file': path, 'index': idx, 'section': section, 'what': what}
            if not (ROOT / path).exists():
                # a file in a subfolder the section names (tools/README.md's `weapons/` section): the one tracked file of that name below the index
                below = [f for f in files if f.startswith(base + '/') and f.rsplit('/', 1)[-1] == name.rstrip('/')]
                e['file'] = below[0] if len(below) == 1 else name   # else a name the index explains that is not in git (e.g. on the PC only)
            out.append(e)
    return out


def known_issues(files: list[str]) -> dict:
    g = 'docs/reference/cs2-gotchas.md'
    sections, cur = [], None
    fenced = False
    for line in read(g).splitlines():
        if FENCE.match(line):
            fenced = not fenced
        m = None if fenced else HEAD.match(line)
        if m and len(m.group(1)) == 2:
            cur = {'title': plain(m.group(2)), 'anchor': '#' + slug(m.group(2)), 'entries': 0}
            sections.append(cur)
        elif cur is not None and not fenced:
            c = cells(line)
            if c and set(c[0]) <= set('-: '):
                cur['entries'] -= 1                   # the separator: the row above it was the header
            elif c or re.match(r'^[-*] ', line):
                cur['entries'] += 1                   # a table row or a top-level bullet
    return {'gotchas': g, 'gotcha_sections': sections,
            'lists': [{'path': p, 'what': w} for p, w in KNOWN_ISSUES if p in files]}


def build() -> dict:
    files = tracked()
    return {
        'about': 'Generated by ci/docs_index.py from CLAUDE.md, the tool indexes and the docs; do not edit by hand. '
                 'Human-readable version: docs/INDEX.md. Big docs: open one section (grep -n "^## " <file>) rather than the whole file.',
        'read_first': [{'path': p, 'why': w} for p, w in READ_FIRST if p in files],
        'routes': routes(),
        'known_issues': known_issues(files),
        'galleries': [{'path': p, 'what': w, 'data': d} for p, w, d in GALLERIES if p in files],
        'docs': docs(files),
        'tools': tools(files),
    }


def dump(idx: dict) -> str:
    """Pretty enough to read, one list entry per line so grep finds a whole entry."""
    parts = ['{']
    keys = list(idx)
    for i, k in enumerate(keys):
        v, comma = idx[k], ',' if i < len(keys) - 1 else ''
        if isinstance(v, list):
            parts.append(f' {json.dumps(k)}: [')
            parts += ['  ' + json.dumps(x, ensure_ascii=False) + (',' if j < len(v) - 1 else '') for j, x in enumerate(v)]
            parts.append(' ]' + comma)
        elif isinstance(v, dict):
            parts.append(f' {json.dumps(k)}: {{')
            sub = list(v)
            for j, sk in enumerate(sub):
                sv, sc = v[sk], ',' if j < len(sub) - 1 else ''
                if isinstance(sv, list):
                    parts.append(f'  {json.dumps(sk)}: [')
                    parts += ['   ' + json.dumps(x, ensure_ascii=False) + (',' if n < len(sv) - 1 else '') for n, x in enumerate(sv)]
                    parts.append('  ]' + sc)
                else:
                    parts.append(f'  {json.dumps(sk)}: {json.dumps(sv, ensure_ascii=False)}{sc}')
            parts.append(' }' + comma)
        else:
            parts.append(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}{comma}')
    parts.append('}')
    return '\n'.join(parts) + '\n'


def stale_paths(idx: dict) -> list[str]:
    """Paths the index on disk names that are not in the repo (a moved or deleted file)."""
    have = set(tracked())
    dirs = {str(Path(p).parent).replace('\\', '/') for p in have}
    names = []
    for e in idx.get('read_first', []) + idx.get('docs', []) + idx.get('galleries', []):
        names.append(e.get('path'))
    names += [e.get('path') for e in idx.get('known_issues', {}).get('lists', [])]
    names += [e.get('data') for e in idx.get('galleries', [])]
    for r in idx.get('routes', []):
        names += [p.rstrip('/') for p in r.get('folder', []) + r.get('read_first', []) if '<' not in p and '*' not in p]
    out = []
    for n in names:
        if n and n not in have and n not in dirs and not any(d.startswith(n + '/') for d in dirs):
            out.append(n)
    return sorted(set(out))


def check() -> tuple[list[str], str]:
    """(problems, note) for ci/check_repo.py: a stale path is a problem; an index that is merely out of date is a note."""
    p = ROOT / OUT
    if not p.exists():
        return [f'{OUT} is missing: run python ci/docs_index.py'], ''
    try:
        on_disk = json.loads(p.read_text(encoding='utf-8'))
    except ValueError as e:
        return [f'{OUT} does not parse ({e}): run python ci/docs_index.py'], ''
    probs = [f'{OUT} names {n}, which is not in the repo: run python ci/docs_index.py' for n in stale_paths(on_disk)]
    fresh = build()
    note = 'up to date' if fresh == on_disk else 'out of date (not a failure): run python ci/docs_index.py'
    return probs, note


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='Build docs/index.json (see the module docstring)')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--stdout', action='store_true')
    a = ap.parse_args(argv)
    if a.check:
        probs, note = check()
        for x in probs:
            print('docs_index:', x)
        print('docs_index:', note if not probs else f'{len(probs)} stale path(s)')
        return 1 if probs else 0
    text = dump(build())
    if a.stdout:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')   # docs hold arrows; a cp1252 console must not stop it
        sys.stdout.write(text)
    else:
        (ROOT / OUT).write_text(text, encoding='utf-8', newline='\n')
        idx = json.loads(text)
        print(f'{OUT}: {len(idx["routes"])} routes, {len(idx["docs"])} docs ({sum(1 for d in idx["docs"] if d.get("big"))} big), '
              f'{len(idx["tools"])} tools, {len(idx["known_issues"]["gotcha_sections"])} gotcha sections, {len(text) // 1024} KB')
    return 0


if __name__ == '__main__':
    sys.exit(main())
