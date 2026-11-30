"""respawnwindow.afk_targets: a killer over the spawns, else a disabled killer named *afk* (mg_kohztec_course). AI-generated."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import respawnwindow as R


class Fake:
    def __init__(s, ents): s.ents = ents
    def by_class(s, *cl): return [i for i, e in enumerate(s.ents) if e['c'] in cl]
    def name(s, i): return s.ents[i].get('n', '')
    def origin(s, i): return s.ents[i].get('o', [0, 0, 0])
    def bounds(s, i): return s.ents[i]['b']
    def P(s, i, k, d=''): return s.ents[i].get(k, d)


SPAWN = {'c': 'info_player_terrorist', 'o': [0, 0, 0]}
def hurt(n, lo, hi, dis='1'): return {'c': 'trigger_hurt', 'n': n, 'b': (lo, hi), 'StartDisabled': dis}
NEAR, FAR = ([-50, -50, -50], [50, 50, 50]), ([900, 900, 0], [999, 999, 99])


class AfkTargets(unittest.TestCase):
    def test_over_spawn_wins(self):
        self.assertEqual(R.afk_targets(Fake([SPAWN, hurt('kill', *NEAR), hurt('x_afk', *FAR)])), {'kill'})
    def test_by_name_when_none_covers_a_spawn(self):
        self.assertEqual(R.afk_targets(Fake([SPAWN, hurt('map_AFK_trigger', *FAR), hurt('lava', *FAR)])), {'map_afk_trigger'})
    def test_enabled_or_unnamed_afk_ignored(self):
        self.assertEqual(R.afk_targets(Fake([SPAWN, hurt('map_afk', *FAR, dis='0')])), set())


if __name__ == '__main__': unittest.main()
