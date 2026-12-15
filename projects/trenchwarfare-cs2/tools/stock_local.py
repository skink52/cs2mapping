"""Trench warfare's overrides of the shared stock materials (create/stock.py loads this from next to its copy; 15 Dec 2026).

skink52: "mud is a bit too reflective / not brown enough". The stock key 'mud' (revetment earth lips, shelter, root plates) points at
the brown, rougher mud that tools/mud_brown.py makes from the terrain's own mud layer, instead of de_ancient's grey wet mud.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def apply(STOCK, GENERATORS, PREFIX):
    vmat = 'materials/models/' + PREFIX + '/stock/mud_brown.vmat'
    for k in ('mud', 'mud_fine'):
        if k in STOCK: STOCK[k] = dict(STOCK[k], vmat=vmat)

    def _mud_brown(outdir):
        import importlib.util as u
        sp = u.spec_from_file_location('tw_mud_brown', os.path.join(HERE, 'mud_brown.py'))
        mb = u.module_from_spec(sp); sp.loader.exec_module(mb); mb.main(['--out', outdir])
    GENERATORS[vmat] = _mud_brown
