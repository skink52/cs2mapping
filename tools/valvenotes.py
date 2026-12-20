"""CS2 release notes against the repo: which map, scripting, Workshop and misc lines name something (a cvar, a launch flag, an entity
class, a script call, a file type) that no tracked file in this repo mentions. Report only: it reads Steam's news feed (or a saved copy)
and the repo, and writes nothing unless --json is given.

  python valvenotes.py [--count 20] [--since 2026-10-01] [--sections MAPS,MAP SCRIPTING,...] [--all] [--json OUT]
  python valvenotes.py --file news.json [...]      a saved GetNewsForApp response instead of the network (the tests use this)

Feed: https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=730&count=N&maxlength=0&feeds=steam_community_announcements
(public, no key). Each announcement is split into its "[ SECTION ]" blocks; the kept sections are those whose name contains MAP,
SCRIPTING, WORKSHOP or MISC (override with --sections, a comma list of substrings). Each kept line's identifiers are looked up in the
content of every file `git ls-files` lists (case-insensitive; a plain folder walk when --repo is not a git checkout). A line is flagged
when it names at least one identifier the repo never mentions; --all prints the kept lines that are covered too.

What it finds is a reading list, not a finding: a line flagged here is a Valve release note (reported by Valve's Steam announcements)
that nobody has recorded or tested here yet. Record what matters in docs/reference/cs2-gotchas.md or cs_script-notes.md, with its
level from docs/reference/compatibility.md. The last date printed is the one to pass as --since next time.
Exit 0 (report), 2 (feed not read).
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
URL = 'https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/?appid=730&count=%d&maxlength=0&feeds=steam_community_announcements'
KEEP = ('MAP', 'SCRIPTING', 'WORKSHOP', 'MISC')
LEVEL = 'untested'

# identifiers: snake_case names (cvars, commands, entity classes, keys), launch flags, Class.Member script calls, file types
ID_RX = [
    ('flag', re.compile(r'(?:(?<=\s)|(?<=^)|(?<=[("\'`]))-[a-z][a-z0-9_]{3,}\b')),
    ('call', re.compile(r'\b[A-Z][A-Za-z0-9]*\.[A-Z][A-Za-z0-9]+\b')),
    ('name', re.compile(r'\b[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b')),
    ('file', re.compile(r'(?<![\w/])\.(?:vjs|vts|vmap|vpk|vsnd|vpcf|vdata|vmdl|vmat|vtex|vpost|nav|gi)\b')),
]
STOP = {'e_g', 'i_e'}
SELF = ('tools/valvenotes.py', 'tools/tests/test_valvenotes.py', 'tools/tests/data/valvenotes_*')   # never count our own fixture as a mention


def fetch(count, timeout=30):
    req = urllib.request.Request(URL % count, headers={'User-Agent': 'cs2mapping-valvenotes'})
    with urllib.request.urlopen(req, timeout=timeout) as r: return json.loads(r.read().decode('utf-8'))


def items(data):
    return (data.get('appnews') or {}).get('newsitems') or []


def text_lines(contents):
    """Steam BBCode / plain text -> lines (paragraphs and list items each on their own line)"""
    t = contents.replace('\r', '')
    t = re.sub(r'\[/?(?:p|list|olist|\*|/\*|h\d|b|i|u|strike|code|quote|noparse)\]', '\n', t, flags=re.I)
    t = re.sub(r'\[/?\*\]', '\n', t)
    t = re.sub(r'\[url=[^\]]*\]|\[/url\]|\[img\][^\[]*\[/img\]', '', t, flags=re.I)
    t = t.replace('\\[', '[').replace('\\]', ']')
    return [re.sub(r'\s+', ' ', ln).strip(' -\u2022\t') for ln in t.split('\n') if ln.strip(' -\u2022\t')]


SECTION = re.compile(r'^\[\s*([^\]]+?)\s*\]$')


def sections(contents):
    """[(section name, [lines])]; lines before the first header go under ''"""
    out = [['', []]]
    for ln in text_lines(contents):
        m = SECTION.match(ln)
        if m: out.append([m.group(1).upper(), []])
        else: out[-1][1].append(ln)
    return [(n, ls) for n, ls in out if ls]


def identifiers(line):
    seen, out, spans = set(), [], []
    for kind, rx in ID_RX:
        for m in rx.finditer(line):
            v = m.group(0)
            if any(a <= m.start() < b for a, b in spans): continue                # inside a flag or a call found first
            spans.append(m.span())
            if v.lower() in STOP or v.lower() in seen: continue
            if kind == 'name' and re.fullmatch(r'[a-z]+_\d+', v): continue        # map_2, part_1: not a name worth a lookup
            seen.add(v.lower()); out.append((kind, v))
    return out


class RepoText:
    """case-insensitive 'does any tracked file mention this' over the repo. The files are read once (git ls-files, or a folder walk
    when the repo is not a git checkout). A Class.Member call also counts as mentioned when one file names the class and declares
    or calls the member (the typings write `class CSHostage { ... IsRescued(): boolean }`, not `CSHostage.IsRescued`)."""
    def __init__(self, repo):
        self.repo = repo; self.cache = {}; self._files = None; self._blob = None

    def _paths(self):
        if os.path.exists(os.path.join(self.repo, '.git')):
            r = subprocess.run(['git', '-C', self.repo, 'ls-files', '-z'], capture_output=True)
            if r.returncode == 0: return [x for x in r.stdout.decode('utf-8', 'replace').split('\0') if x]
        out = []
        for dp, dns, fs in os.walk(self.repo):
            dns[:] = [d for d in dns if d != '.git']
            out += [os.path.relpath(os.path.join(dp, f), self.repo).replace(os.sep, '/') for f in fs]
        return out

    def files(self):
        if self._files is None:
            self._files = []
            for rel in self._paths():
                if any(re.fullmatch(x.replace('.', r'\.').replace('*', '.*'), rel) for x in SELF): continue
                try:
                    with open(os.path.join(self.repo, rel), 'rb') as fh: raw = fh.read()
                except OSError: continue
                if b'\0' in raw[:4096]: continue                        # binary
                self._files.append(raw.decode('utf-8', 'replace').lower())
            self._blob = '\n'.join(self._files)
        return self._files

    def mentions(self, ident):
        k = ident.lower()
        if k not in self.cache:
            self.files()
            hit = k in self._blob
            m = re.fullmatch(r'([a-z][a-z0-9]*)\.([a-z][a-z0-9]*)', k)
            if not hit and m:
                cls, mem = m.groups(); rx = re.compile(r'\b' + re.escape(mem) + r'\s*[(:<?=,]')
                hit = any(cls in t and rx.search(t) for t in self._files if mem in t)
            self.cache[k] = hit
        return self.cache[k]


def keep_section(name, keep):
    return any(k in name for k in keep)


def report(data, repo_text, since=None, keep=KEEP, show_all=False):
    out = []
    for it in sorted(items(data), key=lambda x: x.get('date', 0)):
        d = dt.datetime.fromtimestamp(it.get('date', 0), dt.timezone.utc).date()
        if since and d < since: continue
        rows = []
        for sec, lines in sections(it.get('contents', '')):
            if not keep_section(sec, keep): continue
            for ln in lines:
                ids = identifiers(ln)
                if not ids: continue
                missing = [v for _, v in ids if not repo_text.mentions(v)]
                if missing or show_all:
                    rows.append({'section': sec, 'line': ln, 'identifiers': [v for _, v in ids], 'missing': missing})
        out.append({'date': d.isoformat(), 'title': it.get('title', ''), 'url': it.get('url', ''), 'lines': rows})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--file', help='a saved GetNewsForApp JSON response (no network)')
    ap.add_argument('--count', type=int, default=20, help='announcements to fetch (default 20)')
    ap.add_argument('--since', help='only announcements on or after this date (YYYY-MM-DD)')
    ap.add_argument('--sections', help='comma list of section-name substrings to keep (default MAP,SCRIPTING,WORKSHOP,MISC)')
    ap.add_argument('--repo', default=REPO, help='repo to look identifiers up in (default this one)')
    ap.add_argument('--all', action='store_true', help='also print kept lines whose identifiers the repo already mentions')
    ap.add_argument('--json', metavar='OUT', help='write the report as JSON')
    a = ap.parse_args(argv)
    try:
        if a.file:
            with open(a.file, encoding='utf-8') as f: data = json.load(f)
        else: data = fetch(a.count)
    except (OSError, ValueError) as ex:
        print('feed not read: %s' % ex, file=sys.stderr); return 2
    since = dt.date.fromisoformat(a.since) if a.since else None
    keep = tuple(s.strip().upper() for s in a.sections.split(',')) if a.sections else KEEP
    rep = report(data, RepoText(a.repo), since, keep, a.all)
    flagged = 0
    for r in rep:
        if not r['lines']: continue
        print('%s  %s' % (r['date'], r['title']))
        for ln in r['lines']:
            if ln['missing']: flagged += 1
            print('  [%s] %s\n      %s' % (ln['section'], ln['line'][:220], ('not in the repo: ' + ', '.join(ln['missing'])) if ln['missing'] else 'covered'))
    dates = [r['date'] for r in rep]
    print('%d announcements read (%s .. %s), %d lines name something the repo never mentions' % (len(rep), dates[0] if dates else '-', dates[-1] if dates else '-', flagged))
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            json.dump({'source': a.file or URL % a.count, 'level': LEVEL, 'manual_check_required': True, 'reported_by': 'Valve Steam announcements',
                       'since': a.since, 'last_date': dates[-1] if dates else None, 'flagged': flagged, 'items': rep}, f, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
