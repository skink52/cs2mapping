"""What is built: model -> parts, their pivots, atlases, LOD count and budgets. AI-generated (Claude) for skink52."""
import os
import aa_e, aa_w, tubes as T

W_GREEN = (0.292, 0.284, 0.198); E_GREEN = (0.300, 0.320, 0.228)
TUBE_TEX = int(os.environ.get('AA_TUBE_TEX', 2048))          # the spec says 1024; at 12 u from the eye its lettering is mush (README)
BIG = (0.0, 6.0, 9.5, 16.0, 1.0)


def P(fn, pivot=(0, 0, 0), tex='a', drop=BIG, n=4, **kw): return dict(fn=fn, pivot=pivot, tex=tex, drop=drop, n=n, **kw)


MODELS = {
    'cf_aa_w': dict(od=W_GREEN, u_per_m=43.5, tex=dict(gun=2048, mount=2048, wreck=2048), parts=dict(
        wreck=P(aa_w.wreck, tex='wreck', n=3, ground=0.0, fine=0.66, minbev=0.21, tol=2.5, shift=1), base=P(aa_w.base, tex='mount', ground=0.0, fine=0.84, minbev=0.21, tol=2.5), mount=P(aa_w.mount, st=aa_w.LETTERS, tex='mount', fine=0.8, minbev=0.21, tol=2.5), guns=P(aa_w.guns, (0, 0, aa_w.TZ), 'gun', fine=1.0, minbev=0.11, tol=2.2), belt=P(aa_w.belt, (0, 0, aa_w.TZ), 'gun', fine=1.0, minbev=0.11, tol=2.2, follow='guns'))),
    'cf_aa_e': dict(od=E_GREEN, u_per_m=43.5, tex=dict(gun=2048, mount=2048, wreck=2048), parts=dict(
        wreck=P(aa_e.wreck, tex='wreck', n=3, ground=0.0, fine=0.66, minbev=0.21, tol=2.5, shift=1), base=P(aa_e.base, tex='mount', ground=0.0, fine=0.66, minbev=0.21, tol=2.5), mount=P(aa_e.mount, tex='mount', fine=0.8, minbev=0.21, tol=2.5), guns=P(aa_e.guns, (0, 0, aa_e.TZ), 'gun', fine=0.79, minbev=0.16, tol=2.2), belt=P(aa_e.belt, (0, 0, aa_e.TZ), 'gun', st=aa_e.LETTERS, follow='guns'))),

}


def H(fn, **kw): return P(fn, tex='a', drop=(0.0, 0.7, 2.2, 5.0, 0.35), n=3, res=0.12, scales=(0.3, 0.6, 1.2, 2.4, 4.8), aok=0.6, par=dict(carried=1.0), tol=0.5, **kw)


def V(fn): return P(fn, tex='a', par=dict(carried=1.0), drop=(0.0, 0.6, 3.0, 6.0, 0.5), n=2, res=0.12, scales=(0.4, 0.8, 1.6, 3.2, 6.4), fine=0.99, tol=0.35)


for n_, fn, c, r in (('at_w', T.at_w, W_GREEN, T.rocket_w), ('at_e', T.at_e, E_GREEN, T.rocket_e), ('msl_w', T.msl_w, W_GREEN, lambda k: T.missile(k, 1.38, 54.0, True)), ('msl_e', T.msl_e, E_GREEN, lambda k: T.missile(k, 1.42, 56.0, False))):
    nm = {'at_w': 'cf_at_w', 'at_e': 'cf_at_e', 'msl_w': 'cf_aa_msl_w', 'msl_e': 'cf_aa_msl_e'}[n_]
    MODELS[nm] = dict(od=c, u_per_m=39.37, key=n_, tex=dict(a=TUBE_TEX), parts={'tube': H(fn, bake=lambda k, fn=fn: fn(k, None), st=T.LETTERS[n_]), 'empty': H(lambda k, fn=fn: fn(k, False), like='tube'), 'racked': H(lambda k, fn=fn: fn(k, 'racked'), like='tube'), 'rocket' if n_.startswith('at') else 'missile': V(r)})
MODELS['cf_rack'] = dict(od=(0.275, 0.275, 0.20), u_per_m=39.37, tex=dict(a=1024), parts=dict(rack=P(T.rack, tex='a', n=3, ground=0.0, fine=0.9, st=T.rack_letters())))
