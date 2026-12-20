#!/usr/bin/env python3
"""Build data/gotchas.json: every entry of docs/reference/cs2-gotchas.md with a short id that stays put, so a symptom or an error line
can be looked up (`python cs2mapping.py gotcha <words>`) and a row can be cited by its id.

  python ci/gotchas_index.py            write data/gotchas.json
  python ci/gotchas_index.py --check    compare with the file on disk: exit 1 if it is missing or does not parse, print a note (exit 0)
                                        if it is only out of date (run without --check to refresh)
  python ci/gotchas_index.py --stdout   print it instead of writing
  python ci/gotchas_index.py --find <words ...> [--top 5]
                                        the entries that match the words best (what `cs2mapping.py gotcha` prints)

An entry is a table row (its first cell, and the other cells as the fix), a top-level bullet of a section, or a whole section that has
neither (the dated single findings). The pointer table under "By symptom" is not indexed: it only links to entries.
symptoms  the "By symptom" rows: {symptom, see: [entry ids, or #section / file links as written]}.
Each entry carries:
  id        "g-" + 6 hex of the SHA-1 of its first cell (a bullet's bold lead, or its first sentence; a whole section's title), with any
            `<a id>` anchor and extra spaces taken out. Editing that first cell changes the id; editing the fix or moving the row does not.
            Two entries with the same first cell get the section mixed in, then -2, -3.
  kind      row | bullet | section
  section   the section's title, and anchor: its #fragment
  line      where it starts in the .md (1-based; in the lookup's output only, not in data/gotchas.json, so the file's diff stays small)
  first     the first cell (Markdown kept, anchors taken out), and fix: the rest of the row (cells joined with " | "), or the bullet / section text
A row the "By symptom" table links to carries `<a id="g-xxxxxx"></a>` at the start of its first cell: the same id, so the link and the
lookup agree (tools/tests/test_gotchas_index.py checks it).

Python 3.9+, stdlib. Reads the .md; writes only data/gotchas.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = 'docs/reference/cs2-gotchas.md'
OUT = 'data/gotchas.json'
POINTER_SECTIONS = {'by symptom'}

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_links import slug  # noqa: E402  (GitHub's anchor rules, the same ones the link check uses)

FENCE = re.compile(r'^\s*(```|~~~)')
HEAD = re.compile(r'^(#{1,6})\s+(.*?)\s*#*\s*$')
ANCHOR = re.compile(r'<a\s+(?:id|name)="[^"]*"\s*>\s*</a>\s*', re.I)
ANCHOR_ID = re.compile(r'<a\s+(?:id|name)="(g-[0-9a-f]{6}(?:-\d+)?)"', re.I)
BOLD_LEAD = re.compile(r'^\*\*(.+?)\*\*')
WORD = re.compile(r"[a-z0-9_]+(?:[.'][a-z0-9_]+)*")
STOP = set('a an and are as at be but by can do does doesnt don dont for from has have i in is isnt it its my no not of on or so '
           'that the their them then there they this to was wasnt we what when where which who why will with wont you your'.split())


def cells(line: str) -> list[str]:
    s = line.strip()
    if not (s.startswith('|') and s.endswith('|')):
        return []
    return [c.strip() for c in re.split(r'(?<!\\)\|', s[1:-1])]


def clean(text: str) -> str:
    """the text without row anchors, one space between words"""
    return re.sub(r'\s+', ' ', ANCHOR.sub('', text)).strip()


def key_of(first: str, kind: str) -> str:
    """what the id is hashed from: a row's first cell, a bullet's bold lead (or first sentence), a section's title"""
    t = clean(first)
    if kind == 'bullet':
        m = BOLD_LEAD.match(t)
        t = m.group(1) if m else re.split(r'(?<=[.:;])\s', t, maxsplit=1)[0]
    return t


def short_id(text: str) -> str:
    return 'g-' + hashlib.sha1(text.encode('utf-8')).hexdigest()[:6]


def parse(text: str) -> list[dict]:
    """the entries of the gotchas file, in file order (see the module docstring)"""
    out: list[dict] = []
    sec = None                     # {'title', 'anchor', 'line', 'body': [], 'n': entries}
    sections: list[dict] = []
    fenced = False
    bullet = None                  # the bullet being collected: (entry, [lines])
    header_next = False            # the row before a separator was a header: drop it

    def close_bullet():
        nonlocal bullet
        if bullet:
            e, lines = bullet
            e['first'] = clean(' '.join(lines))
            bullet = None

    for no, line in enumerate(text.splitlines(), 1):
        if FENCE.match(line):
            fenced = not fenced
        m = None if fenced else HEAD.match(line)
        if m and len(m.group(1)) <= 2:
            close_bullet()
            if len(m.group(1)) == 2:
                sec = {'title': m.group(2), 'anchor': '#' + slug(m.group(2)), 'line': no, 'body': [], 'n': 0}
                sections.append(sec)
            else:
                sec = None
            continue
        if sec is None or sec['title'].lower() in POINTER_SECTIONS:
            continue
        if not fenced:
            c = cells(line)
            if c:
                close_bullet()
                if set(c[0]) <= set('-: '):
                    if out and out[-1]['kind'] == 'row' and out[-1]['line'] == no - 1:
                        out.pop()                      # the separator: the row above it was the header
                        sec['n'] -= 1
                    continue
                out.append({'kind': 'row', 'section': sec['title'], 'anchor': sec['anchor'], 'line': no,
                            'first': clean(c[0]), 'fix': clean(' | '.join(c[1:])), '_raw': c[0]})
                sec['n'] += 1
                continue
            if re.match(r'^[-*] ', line):
                close_bullet()
                e = {'kind': 'bullet', 'section': sec['title'], 'anchor': sec['anchor'], 'line': no, 'first': '', 'fix': ''}
                out.append(e)
                sec['n'] += 1
                bullet = (e, [line[2:]])
                continue
            if bullet and line.strip() and line[:1] in ' \t':
                bullet[1].append(line.strip())
                continue
            close_bullet()
        sec['body'].append(line)
    close_bullet()
    for s in sections:                                  # a section with no rows and no bullets is one entry
        if s['n'] == 0 and s['title'].lower() not in POINTER_SECTIONS:
            body = clean(' '.join(s['body']))
            if body:
                out.append({'kind': 'section', 'section': s['title'], 'anchor': s['anchor'], 'line': s['line'],
                            'first': clean(s['title']), 'fix': body})
    out.sort(key=lambda e: e['line'])
    seen: dict[str, int] = {}
    for e in out:
        k = key_of(e.pop('_raw', e['first']), e['kind'])
        i = short_id(k)
        if i in seen:
            i = short_id(e['section'] + '\n' + k)
        if i in seen:
            seen[i] += 1
            i = '%s-%d' % (i, seen[i])
        seen.setdefault(i, 1)
        e['id'] = i
    return [{k: e[k] for k in ('id', 'kind', 'section', 'anchor', 'line', 'first', 'fix')} for e in out]


def anchored_rows(text: str) -> list[tuple[int, str]]:
    """(line, id) for every `<a id="g-...">` row anchor in the file"""
    return [(no, m.group(1)) for no, line in enumerate(text.splitlines(), 1) for m in ANCHOR_ID.finditer(line)]


def symptoms(text: str) -> list[dict]:
    """the "By symptom" table: each symptom and what it links to (entry ids, or #section anchors and other files as written)"""
    out, on, fenced = [], False, False
    for line in text.splitlines():
        if FENCE.match(line):
            fenced = not fenced
        m = None if fenced else HEAD.match(line)
        if m:
            on = m.group(2).strip().lower() in POINTER_SECTIONS
            continue
        c = cells(line) if on else []
        if len(c) < 2 or set(c[0]) <= set('-: ') or c[0] == 'Symptom':
            continue
        out.append({'symptom': clean(c[0]), 'see': [t.lstrip('#') if t.startswith('#g-') else t
                                                    for t in re.findall(r'\]\(([^)\s]+)\)', c[1])]})
    return out


def build(text: str | None = None) -> dict:
    text = (ROOT / SRC).read_text(encoding='utf-8') if text is None else text
    entries = parse(text)
    return {'about': f'Generated by ci/gotchas_index.py from {SRC}; do not edit by hand. '
                     'Look one up: python cs2mapping.py gotcha <words>. An id changes only when its first cell does.',
            'source': SRC, 'count': len(entries), 'symptoms': symptoms(text), 'entries': entries}


def stored(idx: dict) -> dict:
    """the index as data/gotchas.json keeps it: without line numbers, so a row added near the top does not rewrite every line below
    (the lookup reads the .md itself and prints them)"""
    return dict(idx, entries=[{k: v for k, v in e.items() if k != 'line'} for e in idx['entries']])


def dump(idx: dict) -> str:
    idx = stored(idx)
    parts = ['{']
    for k in ('about', 'source', 'count'):
        parts.append(f' {json.dumps(k)}: {json.dumps(idx[k], ensure_ascii=False)},')
    for k in ('symptoms', 'entries'):
        es = idx[k]
        parts.append(f' {json.dumps(k)}: [')
        parts += ['  ' + json.dumps(e, ensure_ascii=False) + (',' if j < len(es) - 1 else '') for j, e in enumerate(es)]
        parts.append(' ],' if k == 'symptoms' else ' ]')
    parts.append('}')
    return '\n'.join(parts) + '\n'


def words(text: str) -> list[str]:
    out = []
    for w in WORD.findall(text.lower().replace('`', ' ').replace('*', ' ')):
        w = w.replace("'", '')
        if w in STOP:
            continue
        if len(w) > 4 and w.endswith('ies'):
            w = w[:-3] + 'y'
        elif len(w) > 3 and w.endswith('s') and not w.endswith('ss'):
            w = w[:-1]
        out.append(w)
    return out


def score(q: list[str], fields) -> tuple[float, int]:
    """(score, words hit) of the query words against (words, weight) fields: the best field per word; a word of 4 letters or more found
    only inside a longer word counts half"""
    s, hit = 0.0, 0
    for w in q:
        best = 0.0
        for ws, weight in fields:
            if w in ws:
                best = max(best, weight)
            elif len(w) >= 4 and any(w in x for x in ws):          # part of a longer word: seed in WALKABLESEED
                best = max(best, weight / 2)
        s += best
        hit += best > 0
    return s, hit


def find(idx: dict, query: str, top: int = 5) -> tuple[list[dict], list[tuple[float, dict]]]:
    """(symptoms, entries) matching the query. An entry's score: each query word found in its first cell counts 3, in the section title 2,
    in the fix 1, scaled by the share of the query's words it holds; the whole query as written, found in it, adds 4. A "By symptom" row
    that holds at least half the words lifts every entry it links to by twice its own score, so "doors don't open" finds the door rows
    the table lists before rows that merely say "door" and "open"."""
    q = list(dict.fromkeys(words(query)))
    if not q:
        return [], []
    phrase = clean(query).lower()
    lift, matched = {}, []
    for sy in idx.get('symptoms', []):
        s, hit = score(q, ((words(sy['symptom']), 3.0),))
        if hit and hit * 2 >= len(q):
            s *= hit / len(q)
            matched.append((s, sy))
            for i in sy['see']:
                lift[i] = max(lift.get(i, 0.0), 2 * s)
    matched.sort(key=lambda x: -x[0])
    scored = []
    for e in idx['entries']:
        s, hit = score(q, ((words(e['first']), 3.0), (words(e['section']), 2.0), (words(e['fix']), 1.0)))
        s = s * hit / len(q) + lift.get(e['id'], 0.0)
        if not s:
            continue
        if len(q) > 1 and phrase in (e['first'] + ' ' + e['fix']).lower():
            s += 4
        scored.append((round(s, 2), e))
    scored.sort(key=lambda x: (-x[0], x[1]['line']))
    best = matched[0][0] if matched else 0
    return [sy for s, sy in matched if s >= best][:2], scored[:top]


def show(found: tuple[list[dict], list[tuple[float, dict]]], width: int = 240) -> str:
    def cut(t, n):
        return t if len(t) <= n else t[:n - 3].rstrip() + '...'
    syms, results = found
    lines = ['By symptom: %s (%s#by-symptom)' % (sy['symptom'], SRC) for sy in syms]
    for s, e in results:
        lines.append(f"[{e['id']}] {e['section']} ({SRC}{e['anchor']}, line {e['line']})")
        lines.append('  ' + cut(e['first'], width))
        if e['fix']:
            lines.append('  fix: ' + cut(e['fix'], width))
    return '\n'.join(lines)


def check() -> tuple[list[str], str]:
    """(problems, note) for ci/check_repo.py: missing or unparsable is a problem; merely out of date is a note"""
    p = ROOT / OUT
    if not p.exists():
        return [f'{OUT} is missing: run python ci/gotchas_index.py'], ''
    try:
        on_disk = json.loads(p.read_text(encoding='utf-8'))
    except ValueError as e:
        return [f'{OUT} does not parse ({e}): run python ci/gotchas_index.py'], ''
    fresh = build()
    ids = {e['id'] for e in fresh['entries']}
    probs = [f'{SRC} line {no}: anchor {i} is not the id of any entry (the row\'s first cell changed? run python ci/gotchas_index.py '
             f'--stdout and use the new id, in the anchor and in the link to it)' for no, i in anchored_rows((ROOT / SRC).read_text(encoding='utf-8'))
             if i not in ids]
    note = f'{fresh["count"]} entries, ' + ('up to date' if stored(fresh) == on_disk else 'out of date (not a failure): run python ci/gotchas_index.py')
    return probs, note


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description='Build data/gotchas.json, or look a symptom up (see the module docstring)')
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--stdout', action='store_true')
    ap.add_argument('--find', nargs='+', metavar='WORD')
    ap.add_argument('--top', type=int, default=5)
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')    # the rows hold arrows and accents; a cp1252 console must not stop it
    if a.find:
        res = find(build(), ' '.join(a.find), a.top)
        print(show(res) if res[1] else 'no gotcha matches %r: try fewer or other words, or grep -n -i %s' % (' '.join(a.find), SRC))
        return 0 if res[1] else 1
    if a.check:
        probs, note = check()
        for x in probs:
            print('gotchas_index:', x)
        print('gotchas_index:', note if not probs else f'{len(probs)} problem(s)')
        return 1 if probs else 0
    text = dump(build())
    if a.stdout:
        sys.stdout.write(text)
    else:
        (ROOT / OUT).write_text(text, encoding='utf-8', newline='\n')
        print(f'{OUT}: {json.loads(text)["count"]} entries, {len(text) // 1024} KB')
    return 0


if __name__ == '__main__':
    sys.exit(main())
