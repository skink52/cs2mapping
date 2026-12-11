"""Distant gun flashes (11 Dec 2026, skink52's list: "distant gun flashes on the horizon at night"): the particle the script starts and
stops on the far rigs tw_gunflash_N (tools/patch_dress.py, chain stage 8d_dress; src/modules/74_weather.js fires them in battery
ripples, only in the dark). A short orange-white bloom with a flicker, and a wide dim red-orange glow round it that lights the low sky
for half a second. Additive sprites only (stock flare texture), a handful at a time: the rigs are far beyond the battlefield.

usage: python tools/p_gunflash.py [out root]      (default out/step25/addon) writes particles/tw/tw_gunflash*.vpcf
Level: written; compiled only after deploy; not seen in game (docs/TESTING.md Y17). AI-generated (Claude) for skink52.
"""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import p_flare as F      # noqa: E402

BLOOM = ((255, 206, 140), (255, 232, 186))
SKY = ((255, 128, 64), (255, 168, 96))
DEFS = {
    # the muzzle bloom over the horizon: while the script keeps the rig running (~0.2 s) a few big bright sprites
    'tw_gunflash': F.system(12, [F.sprites(F.FLARE, overbright=2.4)],
                            [{'_class': 'C_OP_Decay'}, F.move(), F.fade_out(0.08), F.flicker(14, 24, 0.5, 1.2), {'_class': 'C_OP_PositionLock'}],
                            [F.sphere(60.0), F.init(F.LIFE, 0.12, 0.22), F.init(F.RADIUS, 260, 420), F.init(F.ROT, 0, 360, True),
                             F.color(*BLOOM), F.init(F.ALPHA, 0.65, 0.85)],
                            40, children=('tw_gunflash_sky',), bbox=1600.0),
    # the sky lit round it: one or two very large, faint, warm sprites that outlast the bloom
    'tw_gunflash_sky': F.system(4, [F.sprites(F.FLARE, overbright=1.0)],
                                [{'_class': 'C_OP_Decay'}, F.move(), F.fade_out(0.3)],
                                [F.sphere(), F.init(F.LIFE, 0.45, 0.65), F.init(F.RADIUS, 900, 1300), F.color(*SKY), F.init(F.ALPHA, 0.10, 0.16)],
                                8, bbox=2600.0),
}


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else os.path.join(PROJ, 'out', 'step25', 'addon')
    out = os.path.join(root, 'particles', 'tw'); os.makedirs(out, exist_ok=True)
    for n, d in DEFS.items():
        open(os.path.join(out, n + '.vpcf'), 'w', encoding='utf-8', newline='\n').write(F.dumps(F.KV3(F.HDR, d)))
    print('gunflash: %s in %s' % (', '.join(DEFS), out))


if __name__ == '__main__':
    main()
