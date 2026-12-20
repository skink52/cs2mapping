"""ci/gotchas_index.py (data/gotchas.json: every cs2-gotchas entry with a short id, and the "By symptom" table), the lookup behind
`python cs2mapping.py gotcha <words>`, and the map names CLAUDE.md's routing table carries into docs/index.json and create/context.py.

  python -m unittest discover -s tools/tests -p "test_gotchas_index.py" -v
"""
import contextlib, io, json, os, re, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cs2mcp_fixtures as _F; _F.need_repo('ci', 'create', 'cs2mapping.py')   # the PC copy has none of them
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(REPO, 'ci'), os.path.join(REPO, 'create'), REPO]
import gotchas_index as G, docs_index, context, cs2mapping

SAMPLE = '''# Gotchas

Intro text.

## By symptom

| Symptom | Look at |
|---|---|
| The door stays shut | [slow door](#g-REPLACE) · [the entities section](#entities) |

## Entities

| CS:GO | What happens in CS2 | Replacement |
|---|---|---|
| A slow `func_door` with players against it | It reverses. | Wait -1. |
| `env_beam` | Can't spawn. | A func_brush. |

## Hammer

- Hammer keeps the open map in memory.
  Close it before a script edits the map.
- **Bold lead here** then more words.

| Problem | Fix |
|---|---|
| `env_beam` | Duplicate first cell in another section. |

## A dated finding (1 Dec 2026)

Prose only: the stored normals are what renders.
'''


def run(fn, argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()): code = fn(argv)
    return code, buf.getvalue()


class Parse(unittest.TestCase):
    def test_rows_bullets_sections_and_ids(self):
        es = G.parse(SAMPLE)
        self.assertEqual([(e['kind'], e['section']) for e in es],
                         [('row', 'Entities'), ('row', 'Entities'), ('bullet', 'Hammer'), ('bullet', 'Hammer'), ('row', 'Hammer'),
                          ('section', 'A dated finding (1 Dec 2026)')])
        self.assertEqual(es[0]['fix'], 'It reverses. | Wait -1.')             # the header rows and the pointer table are not entries
        self.assertEqual(es[2]['first'], 'Hammer keeps the open map in memory. Close it before a script edits the map.')
        self.assertEqual(es[3]['id'], G.short_id('Bold lead here'))
        self.assertEqual(es[5]['fix'], 'Prose only: the stored normals are what renders.')
        self.assertEqual(es[0]['id'], G.short_id('A slow `func_door` with players against it'))
        self.assertEqual(len({e['id'] for e in es}), len(es))                 # the duplicate env_beam got its own id
        self.assertTrue(all(re.fullmatch(r'g-[0-9a-f]{6}(-\d+)?', e['id']) for e in es))

    def test_id_survives_fix_edits_moves_and_anchors(self):
        rid = G.parse(SAMPLE)[0]['id']
        edited = SAMPLE.replace('It reverses.', 'It reverses, then shuts.').replace('Intro text.', 'Intro text.\n\nMore intro.\n')
        anchored = edited.replace('| A slow `func_door`', '| <a id="%s"></a>A slow `func_door`' % rid)
        for text in (edited, anchored):
            e = G.parse(text)[0]
            self.assertEqual((e['id'], e['first']), (rid, 'A slow `func_door` with players against it'))
        self.assertNotEqual(G.parse(SAMPLE.replace('A slow', 'A fast'))[0]['id'], rid)    # the first cell is the key

    def test_symptoms_and_find(self):
        rid = G.parse(SAMPLE)[0]['id']
        idx = G.build(SAMPLE.replace('g-REPLACE', rid))
        self.assertEqual(idx['symptoms'], [{'symptom': 'The door stays shut', 'see': [rid, '#entities']}])
        syms, res = G.find(idx, "door stays shut")
        self.assertEqual([s['symptom'] for s in syms], ['The door stays shut'])
        self.assertEqual(res[0][1]['id'], rid)
        self.assertEqual(G.find(idx, 'qqqzzz'), ([], []))
        self.assertEqual(G.find(idx, 'the and of'), ([], []))                 # stop words only
        self.assertNotIn('"line"', G.dump(idx))                              # line numbers stay out of the stored file
        self.assertEqual(json.loads(G.dump(idx))['count'], 6)


class RealFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(REPO, G.SRC), encoding='utf-8') as f: cls.text = f.read()
        cls.idx = G.build(cls.text)

    def test_every_row_and_bullet_is_indexed_once(self):
        """counted here a different way: table lines that are not headers or separators, top-level bullets, outside the pointer table"""
        rows = bullets = 0
        sec = None
        lines = self.text.splitlines()
        for i, l in enumerate(lines):
            if l.startswith('## '): sec = l[3:].strip(); continue
            if sec in (None, 'By symptom'): continue
            s = l.strip()
            if s.startswith('|') and s.endswith('|'):
                nxt = lines[i + 1].strip() if i + 1 < len(lines) else ''
                if not re.fullmatch(r'\|[-:| ]+\|', s) and not re.fullmatch(r'\|[-:| ]+\|', nxt): rows += 1
            elif re.match(r'^[-*] ', l): bullets += 1
        kinds = [e['kind'] for e in self.idx['entries']]
        self.assertEqual((kinds.count('row'), kinds.count('bullet')), (rows, bullets))
        self.assertGreater(rows, 350)
        self.assertEqual(len({e['id'] for e in self.idx['entries']}), len(kinds))

    def test_anchors_and_symptom_links_name_real_entries(self):
        byline = {e['line']: e['id'] for e in self.idx['entries']}
        anchors = G.anchored_rows(self.text)
        self.assertGreater(len(anchors), 40)
        for no, i in anchors:
            self.assertEqual(byline.get(no), i, 'line %d: the anchor is not its row\'s id' % no)
        ids = {e['id'] for e in self.idx['entries']}
        self.assertGreaterEqual(len(self.idx['symptoms']), 15)
        for s in self.idx['symptoms']:
            self.assertTrue(s['see'], s)
            for t in s['see']:
                if t.startswith('g-'): self.assertIn(t, ids, s['symptom'])

    def test_common_symptoms_find_their_rows(self):
        for q, want in (('no walkable seeds', 'Bots'), ("doors don't open", 'func_door'), ('map is black', 'Static'),
                        ('players stuck on a moving train', 'Moving brush entities'), ('hud missing', 'HUD')):
            syms, res = G.find(self.idx, q, top=3)
            self.assertTrue(any(want in e['first'] for _, e in res), '%s: %s' % (q, [e['first'][:60] for _, e in res]))
        self.assertTrue(G.find(self.idx, "doors don't open")[0])                # and the By symptom row that fits

    def test_cli(self):
        code, out = run(cs2mapping.main, ['gotcha', 'bots', 'stand', 'still', '--top', '2'])
        self.assertEqual(code, 0); self.assertIn('By symptom: Bots', out); self.assertRegex(out, r'\[g-[0-9a-f]{6}\] Sky and world')
        code, out = run(cs2mapping.main, ['gotcha', 'qqqzzz'])
        self.assertEqual(code, 1); self.assertIn('By symptom', out)
        code, out = run(cs2mapping.main, ['gotcha', 'env_beam', '--json', '--top', '1'])
        self.assertEqual(len(json.loads(out)['entries']), 1)
        code, out = run(G.main, ['--find', 'no', 'walkable', 'seeds', '--top', '1'])
        self.assertEqual(code, 0); self.assertIn('Bots', out)


class Routes(unittest.TestCase):
    def test_project_rows_carry_their_map_names(self):
        routes = docs_index.routes()
        for r in routes:
            if any(f.startswith('projects/') and '<' not in f for f in r['folder']):
                self.assertTrue(r['maps'], r['says'])
        allmaps = [m for r in routes for m in r['maps']]
        for m in ('mg_hellescape', 'cs16_dust2', 'mg_space_racer', 'mg_cs2_fighter', 'mg_nanite_temple', 'mg_ironframe_sprawl'):
            self.assertIn(m, allmaps)

    def test_map_names_and_phrases_find_their_folder(self):
        for arg, proj in (('mg_hellescape', 'hellmatch-ze-cs2'), ('mg_hellmatch', 'hellmatch-cs2'), ('Hellmatch', 'hellmatch-cs2'),
                          ('zombie escape', 'hellmatch-ze-cs2'), ('cs16_nuke', 'cs21.6'), ('mg_depth_racer', 'space-racer-cs2'),
                          ('racing', 'space-racer-cs2'), ('mg_cs2_fighter', 'cs2-fighter'), ('mg_ironframe_orbital', 'ironframe-cs2'),
                          ('mg_nanite_temple', 'cs2-roguelike'), ('TTT', 'cs2mapTTT'), ('ttt_not_ported_yet', 'cs2mapTTT')):
            self.assertEqual(os.path.basename(context.find_project(arg)), proj, arg)
        self.assertEqual(os.path.basename(context.find_project('mg_pirates')), 'mg_pirates')   # a port's own folder still wins
        with self.assertRaises(SystemExit): context.find_project('porting')                  # a row with no project folder

    def test_every_built_map_in_the_nav_sweep_resolves(self):
        p = os.path.join(REPO, 'docs', 'reference', 'nav-sweep-2026-12-20.md')
        if not os.path.exists(p): self.skipTest('no nav sweep record')
        with open(p, encoding='utf-8') as f:
            names = re.findall(r'^\| ((?:mg|cs16|ttt|jb|ba)_[a-z0-9_]+) \|', f.read(), re.M)
        self.assertGreater(len(names), 10)
        for n in names:
            if n == 'mg_bomb_arena': continue                                # no folder yet (CLAUDE.md says so)
            self.assertTrue(os.path.isdir(context.find_project(n)), n)


if __name__ == '__main__':
    unittest.main()
