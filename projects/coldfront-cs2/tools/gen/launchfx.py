"""launchfx.py: the generator's side of models/aa/launch_fx.py: which entities the launch, the motors and the bursts need. play.py places them, checks.py wants them.
Without the staged particles everything is as before (stock trail, stock burst); the script then plays the old effects. AI-generated (Claude) for skink52."""
import os, sys
import own_addon
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'models', 'aa'))
D = 'particles/coldfront/'; HANDS = ['models/cf/%s/%s_hand_%s.vmdl' % (g, g, q) for g in ('cf_at_w', 'cf_at_e', 'cf_aa_msl_w', 'cf_aa_msl_e') for q in ('loaded', 'empty')]


def _L():
    import launch_fx; return launch_fx          # needs tank_fx.py (CF_FX), so only when it is used


def have(C): return bool(getattr(C, 'own_fx', False)) and D + 'cf_rk_rocket.vpcf' in own_addon.staged()


def look(C, name):
    """for the trail entity that hangs on a round: our motor instead of the stock effect"""
    return dict(effect_name=D + 'cf_rk_%s.vpcf' % name) if have(C) else {}


def noise(C, name, i, at):
    """the sound of the burning motor, on the round itself"""
    if have(C): C.ent('point_soundevent', at, (0, 0, 0), 'cf_%s_%d_snd' % (name, i), soundName='cf.motor', startOnSpawn='0', toLocalPlayer='0', stopOnNew='0', saveAndRestore='0', parentname='cf_%s_%d' % (name, i))


def pools(C): return [(n, k) for n, c, k, p in _L().ENTITIES() if c == 'info_particle_system'] if have(C) else []


def hands():
    """the fixed hand models (loaded, empty) for a server that does not take our weapons.vdata: one hidden prop each loads them"""
    return [m for m in HANDS if m in own_addon.staged()]


def names(C): return [(n, 'fx' if c == 'info_particle_system' else 'snd') for n, c, k, p in _L().ENTITIES()] if have(C) else []
