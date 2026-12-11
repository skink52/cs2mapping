"""Gas cloud (10 Dec 2026): the particle the script carries with a gas shell's cloud (src/modules/79_gas.js; rigs tw_gas_N from
tools/patch_gas.py). Low, slow, yellow-green-grey smoke that clings to the ground and spreads (CONFIG.GAS R0 110 -> R1 300 u over 5 s,
22 s), new puffs born where the entity is now, so the cloud trails along the wind as the script moves it. Plus a thin wisp layer that
creeps along the ground. vpcf54 text, the same builders as tools/p_flare.py (seen compiling for the star shells); stock smoke texture only.
Overdraw: a few dozen large translucent sprites (cs2-gotchas: the large translucent sprites are the cost), capped by m_nMaxParticles.

usage: python tools/p_gas.py [out root]      (default out/step23/addon) writes particles/tw/tw_gas*.vpcf
Level: written; compiled only after deploy; not seen in game (docs/TESTING.md Y14). AI-generated (Claude) for skink52.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import p_flare as F      # noqa: E402

GAS = ((150, 156, 78), (186, 188, 112))
DEFS = {
    # the body of the cloud: big puffs born in a flat disc round the entity, drifting outward and a little up, growing as they age
    'tw_gas': F.system(70, [F.sprites(F.SMOKE, additive=False, anim=0.6)],
                       [{'_class': 'C_OP_Decay'}, F.move(0.4, (0, 0, 4)), F.fade_out(1.6, prop=True),
                        {'_class': 'C_OP_FadeIn', 'm_flFadeInTimeMin': 0.25, 'm_flFadeInTimeMax': 0.25, 'm_bProportional': True},
                        {'_class': 'C_OP_InterpolateRadius', 'm_flStartScale': 0.6, 'm_flEndScale': 2.2}],
                       [F.sphere(180, speed=(6, 22), bias=(1, 1, 0.15)), F.init(F.LIFE, 6.0, 8.0), F.init(F.RADIUS, 90, 140),
                        F.init(F.ROT, 0, 360, True), F.color(*GAS), F.init(F.ALPHA, 0.22, 0.32)],
                       9, children=('tw_gas_wisp',), bbox=700.0),
    # wisps hugging the ground at the edge, where the cloud spills into shell holes and the trench
    'tw_gas_wisp': F.system(40, [F.sprites(F.SMOKE, additive=False, anim=0.4)],
                            [{'_class': 'C_OP_Decay'}, F.move(0.2, (0, 0, -6)), F.fade_out(1.2, prop=True),
                             {'_class': 'C_OP_InterpolateRadius', 'm_flStartScale': 0.5, 'm_flEndScale': 1.8}],
                            [F.sphere(260, speed=(10, 30), bias=(1, 1, 0.02)), F.init(F.LIFE, 4.0, 6.0), F.init(F.RADIUS, 50, 80),
                             F.init(F.ROT, 0, 360, True), F.color((128, 136, 66), (160, 164, 92)), F.init(F.ALPHA, 0.16, 0.24)],
                            7, bbox=800.0),
}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, 'out', 'step23', 'addon')
    out = os.path.join(root, 'particles', 'tw'); os.makedirs(out, exist_ok=True)
    for n, d in DEFS.items():
        open(os.path.join(out, n + '.vpcf'), 'w', encoding='utf-8', newline='\n').write(F.dumps(F.KV3(F.HDR, d)))
    print('gas: %s in %s' % (', '.join(DEFS), out))


if __name__ == '__main__': main()
