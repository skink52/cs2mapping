"""Tests for the stage C `soundscapes` step (tools/soundscape.py, 20 Dec 2026): synthetic soundscape text (2 loops, a playrandom with
ranges, a nested playsoundscape, a cycle) -> the csgo_mega parent + child event tree; soundscripts no longer reads soundscape files;
the resolver order on a tiny synthetic stock name list; the step on a small vmap built from tools/box_template.vmap. No map content.
The stock-name cache check needs CS2 and skips without it (CI has no CS2).

  python -m unittest discover -s tools/tests -p "test_soundscape.py" -v
"""
import os, re, sys, tempfile, unittest
TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
import soundscape as S, soundscripts, vmapedit as V, watervol as W
from stage_c import Ctx

TEXT = '''// synthetic soundscapes for the test
"test.outside"
{
	"dsp"	"21"
	"soundmixer"	"Default_Mix"
	"playlooping"
	{
		"volume"	"0.5"
		"pitch"	"100"
		"wave"	"ambient/test/wind_loop.wav"
	}
	"playlooping"
	{
		"volume"	"0.3"
		"pitch"	"110"
		"position"	"0"
		"wave"	"ambient/test/water_loop.wav"
	}
	"playrandom"
	{
		"time"	"10,20"
		"volume"	"0.4,0.6"
		"pitch"	"90,110"
		"position"	"random"
		"soundlevel"	"SNDLVL_140dB"
		"rndwave"
		{
			"wave"	"ambient/test/bird1.wav"
			"wave"	"ambient/test/bird2.wav"
			"wave"	"ambient/test/bird3.wav"
		}
	}
	"playsoundscape"
	{
		"name"	"test.child"
		"volume"	"0.5"
	}
}

"test.child"
{
	"dsp"	"5"
	"playlooping"
	{
		"volume"	"0.8"
		"wave"	"ambient/test/hum.wav"
	}
	"playsoundscape"
	{
		"name"	"test.outside"
		"volume"	"1"
	}
}

"test.unknowndsp"
{
	"dsp"	"99"
	"playlooping"
	{
		"volume"	"1"
		"wave"	"ambient/test/hum.wav"
	}
}
'''


def stub_waves(waves):
    return ['sounds/' + os.path.splitext(w.lower())[0] + '.vsnd' for w in waves], []


def events(text):
    """KV3 event text -> {name: {key: value text}} (flat, enough for these asserts)"""
    out = {}
    for m in re.finditer(r'^\t"([^"]+)" =\n\t\{\n(.*?)^\t\}', text, re.M | re.S):
        out[m.group(1)] = dict(re.findall(r'^\t\t(\w+) = (.+)$', m.group(2), re.M))
    return out


class ParseAndBuild(unittest.TestCase):
    def setUp(self):
        self.defs = S.parse(TEXT)

    def test_parse(self):
        d = self.defs['test.outside']
        self.assertEqual(len(d['loops']), 2)
        self.assertEqual(d['dsp'], 21)
        self.assertEqual(d['soundmixer'], 'Default_Mix')
        r = d['randoms'][0]
        self.assertEqual(r['time'], (10.0, 20.0)); self.assertEqual(r['volume'], (0.4, 0.6)); self.assertEqual(r['pitch'], (90.0, 110.0))
        self.assertEqual(r['position'], 'random'); self.assertEqual(len(r['waves']), 3)
        self.assertEqual(d['loops'][1]['position'], '0')
        self.assertEqual(d['subs'][0]['name'], 'test.child')

    def test_flatten_nested_and_cycle(self):
        f = S.flatten(self.defs, 'test.outside')
        self.assertEqual(len(f['loops']), 3)                       # 2 own + the child's hum
        hum = [l for l in f['loops'] if 'hum' in l['wave']][0]
        self.assertAlmostEqual(hum['volume'], 0.8 * 0.5)          # volume multiplied by the playsoundscape volume
        self.assertEqual(len(f['cycles']), 1)                      # test.child -> test.outside is cut
        self.assertIn('test.outside -> test.child -> test.outside', f['cycles'][0])
        self.assertEqual(f['dsp'], 21)                             # the top soundscape's dsp only

    def test_event_tree(self):
        text, notes = S.build('test.outside', S.flatten(self.defs, 'test.outside'), stub_waves, presets=['reverb_21_outsideStreet'])
        ev = events(text)
        p = ev['test.outside']
        self.assertEqual(p['type'], '"csgo_mega"')
        self.assertEqual(p['enable_child_events'], 'true'); self.assertEqual(p['set_child_position'], 'false')
        self.assertEqual(p['soundevent_01'], '[ "test.outside.loop1", "test.outside.loop2", "test.outside.loop3", "test.outside.rand1" ]')
        self.assertEqual(p['dsp_preset'], '"reverb_21_outsideStreet"'); self.assertEqual(p['override_dsp_preset'], 'true')
        self.assertIn('mixgroup', p)
        l1, l2 = ev['test.outside.loop1'], ev['test.outside.loop2']
        self.assertEqual(l1['enable_retrigger'], 'false'); self.assertEqual(l1['volume'], '0.5')
        self.assertEqual(l1['vsnd_files_track_01'], '"sounds/ambient/test/wind_loop.vsnd"')
        self.assertNotIn('pitch', l1); self.assertEqual(l2['pitch'], '1.1')
        r = ev['test.outside.rand1']
        self.assertEqual(r['enable_retrigger'], 'true')
        self.assertEqual((r['retrigger_interval_min'], r['retrigger_interval_max']), ('10', '20'))
        self.assertEqual((r['pitch_random_min'], r['pitch_random_max']), ('-0.1', '0.1'))
        self.assertEqual(r['volume'], '0.5'); self.assertEqual((r['volume_random_min'], r['volume_random_max']), ('-0.1', '0.1'))
        self.assertEqual((r['randomize_position_min_radius'], r['randomize_position_max_radius']), ('300', '300'))
        self.assertEqual(r['position_relative_to_player'], 'true')
        self.assertEqual(r['vsnd_files_track_01'].count('.vsnd'), 3)
        self.assertEqual(notes['positions'], [('test.outside.loop2', '0')])
        self.assertEqual(notes['soundmixer'], 'Default_Mix')
        self.assertIsNone(notes['dsp_dropped'])
        self.assertEqual(text.count('{'), text.count('}'))

    def test_dsp(self):
        self.assertEqual(S.dsp_preset(0, []), (None, None))
        self.assertEqual(S.dsp_preset(21, [])[0], 'reverb_21_outsideStreet')        # built-in
        self.assertIsNone(S.dsp_preset(99, ['reverb_21_outsideStreet'])[0])
        self.assertIsNone(S.dsp_preset(10, ['reverb_10_a', 'reverb_10_b'])[0])       # shared number: not guessed
        _, notes = S.build('test.unknowndsp', S.flatten(self.defs, 'test.unknowndsp'), stub_waves)
        self.assertIn('99', notes['dsp_dropped'])

    def test_missing_waves_skip_children(self):
        text, notes = S.build('test.outside', S.flatten(self.defs, 'test.outside'), lambda w: ([], list(w)))
        self.assertEqual(text, ''); self.assertTrue(notes['lost'])


class Resolver(unittest.TestCase):
    def test_order(self):
        local = {'map.only': 1, 'both': 1}; cs = {'csgo.only': 1, 'both': 1, 'stock.one': 1}
        stock = {'stock.one'}
        self.assertEqual(S.resolve('Stock.One', {'stock.one'}, stock, local, cs), 'addon')
        self.assertEqual(S.resolve('stock.one', set(), stock, local, cs), 'stock')
        self.assertEqual(S.resolve('both', set(), stock, local, cs), 'map')
        self.assertEqual(S.resolve('csgo.only', set(), stock, local, cs), 'csgo')
        self.assertIsNone(S.resolve('nowhere', set(), stock, local, cs))
        self.assertEqual(S.resolve('stock.one', set(), None, local, cs), 'csgo')      # no cache: falls through

    def test_names_file(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'n.txt'); open(p, 'w').write('# header\nAssault.Building\nfoo.bar\n')
            self.assertEqual(S.stock_names(p), {'assault.building', 'foo.bar'})
            self.assertIsNone(S.stock_names(os.path.join(d, 'none.txt')))

    def test_flattened_old_event_detected(self):
        ev = '{\n\t// soundscript a.b (scripts/soundscapes_x.txt), used by env_soundscape s\n\t"a.b" =\n\t{\n\t\tbase = "amb.base"\n\t\tx =\n\t\t[\n\t\t\t[ 1 ],\n\t\t]\n\t}\n\t"keep" =\n\t{\n\t}\n}\n'
        self.assertTrue(S.flattened_by_soundscripts(ev, 'a.b'))
        self.assertFalse(S.flattened_by_soundscripts(ev, 'keep'))
        out = S.drop_event(ev, 'a.b')
        self.assertNotIn('a.b', out); self.assertIn('"keep"', out); self.assertEqual(out.count('{'), out.count('}'))


class FakeSrc:
    def __init__(self, local, vpk_files=None):
        self.local = local; self.vpk = type('V', (), {'files': vpk_files or {}})()
    def has(self, p): return p in self.local
    def read(self, p): return open(self.local[p], 'rb').read() if p in self.local else None


class Step(unittest.TestCase):
    def test_csgo_defs_skip_unstaged_chunks(self):
        class Src(FakeSrc):
            arcs = {}
            def read(self, p):
                raise AssertionError('read an unstaged VPK chunk: %s' % p)
        src = Src({}, {'scripts/soundscapes_x.txt': (3, 0, 10, b''), 'scripts/soundscapes_manifest.txt': (0x7fff, 0, 0, b'')})
        self.assertEqual(S.csgo_defs(src), {})

    def test_soundscripts_skips_soundscape_files(self):
        with tempfile.TemporaryDirectory() as d:
            a = os.path.join(d, 'soundscapes_test.txt'); open(a, 'w').write(TEXT)
            b = os.path.join(d, 'game_sounds_test.txt'); open(b, 'w').write('"Test.Snd"\n{\n\t"wave"\t"x/y.wav"\n}\n')
            idx = soundscripts.index(FakeSrc({'scripts/soundscapes_test.txt': a, 'scripts/game_sounds_test.txt': b}))
            self.assertIn('test.snd', idx)
            self.assertNotIn('test.outside', idx)

    def test_run_on_vmap(self):
        with tempfile.TemporaryDirectory() as d:
            m = V.Map(W.TEMPLATE)
            e1 = m.new_entity('env_soundscape', (0, 0, 64), {'targetname': 'ss1', 'soundscape': 'test.outside', 'enablesoundevent': '1',
                                                             'soundevent': 'test.outside', 'position0': 'water_spot'})
            e2 = m.new_entity('env_soundscape_triggerable', (0, 0, 64), {'soundscape': 'test.child'})        # no soundevent: filled
            m.new_entity('env_soundscape', (0, 0, 64), {'soundscape': 'stock.ambience'})                      # stock: left alone
            m.new_entity('env_soundscape', (0, 0, 64), {'soundscape': 'nowhere.at_all'})                       # TO CHECK
            sp = os.path.join(d, 'soundscapes_test.txt'); open(sp, 'w').write(TEXT)
            c = Ctx('x', d)
            c.pc_files = set('sounds/ambient/test/%s.wav' % n for n in ('wind_loop', 'water_loop', 'bird1', 'bird2', 'bird3', 'hum'))
            c.src = FakeSrc({'scripts/soundscapes_test.txt': sp})
            # an old flattened copy from the soundscripts step: replaced
            c.write('soundevents/soundevents_addon.vsndevts', '{\n\t// soundscript test.outside (scripts/soundscapes_test.txt), used by env_soundscape ss1\n'
                    '\t"test.outside" =\n\t{\n\t\tbase = "amb.base"\n\t}\n}\n')
            old = S.NAMES_FILE
            try:
                S.NAMES_FILE = os.path.join(d, 'names.txt'); open(S.NAMES_FILE, 'w').write('stock.ambience\n')
                S.run(m, c)
            finally:
                S.NAMES_FILE = old
            ev = c.files['soundevents/soundevents_addon.vsndevts'].decode()
            got = events(ev)
            self.assertEqual(got['test.outside']['type'], '"csgo_mega"')
            self.assertNotIn('amb.base"\n\t}', ev.split('"test.outside" =')[1][:40])
            self.assertIn('test.child', got); self.assertIn('test.child.loop1', got)
            self.assertNotIn('stock.ambience', got); self.assertNotIn('nowhere.at_all', got)
            self.assertEqual(m.P(e2, 'soundevent'), 'test.child'); self.assertEqual(m.P(e2, 'enablesoundevent'), '1')
            self.assertEqual(m.P(e1, 'soundevent'), 'test.outside')
            log, todo = '\n'.join(c.log), '\n'.join(c.todo)
            self.assertIn('replaced the old one-event', log); self.assertIn('stock.ambience', log)
            self.assertIn('nowhere.at_all', todo); self.assertIn('position0 = water_spot', todo)
            self.assertIn('Default_Mix', todo); self.assertIn('cycle', todo)
            self.assertEqual(ev.count('{'), ev.count('}'))
            # rerun-safe: a second run keeps the built events and adds nothing
            n = len(ev); c.log.clear()
            try:
                S.NAMES_FILE = os.path.join(d, 'names.txt'); S.run(m, c)
            finally:
                S.NAMES_FILE = old
            self.assertEqual(len(c.files['soundevents/soundevents_addon.vsndevts'].decode()), n)


@unittest.skipUnless(__import__('fgdcat').fgd_paths(), 'needs CS2 (its FGDs) installed')
class StockCache(unittest.TestCase):
    def test_cache_is_names_only(self):
        names = S.stock_names()
        if names is None: self.skipTest('no tools/data/cs2_soundevent_names.txt: run python tools/soundscape.py --refresh')
        self.assertGreater(len(names), 1000)
        self.assertFalse([n for n in names if re.search(r'[{}=\[\]"\s]', n)][:5])


if __name__ == '__main__':
    unittest.main()
