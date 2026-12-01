"""Measures every model of the addon (models/tw/**, the render SMDs) into tools/prop_bounds.json: {model: [lo, hi]} in model units.
make_map.py gives it to placer.Bounds: without it (out/props.json was lost in the PC restage of 12 Nov 2026) every one of our props was
placed as a 24-u box, so trench dressing stood in walls, hung off them, or was thrown out as "no room".

usage: python tools/measure_bounds.py            (after adding or rebuilding a prop; tools/make_map.py reads the json)
AI-generated (Claude) for skink52."""
import glob, importlib.util, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('tw_check_play', os.path.join(HERE, 'check_play.py'))
TP = importlib.util.module_from_spec(spec); sys.modules['tw_check_play'] = TP; spec.loader.exec_module(TP)
ROOT = r'C:\source1\links\content_addons\mg_trenchwarfare'
B = TP.CP.Bounds(TP.A, set())
out = {}
for f in sorted(glob.glob(os.path.join(ROOT, 'models', 'tw', '**', '*.vmdl'), recursive=True)):
    rel = os.path.relpath(f, ROOT).replace(os.sep, '/')
    if '/players/' in rel: continue
    lo, hi = B(rel)
    out[rel] = [[round(float(v), 2) for v in lo], [round(float(v), 2) for v in hi]]
json.dump(out, open(os.path.join(HERE, 'prop_bounds.json'), 'w'), indent=0)
bad = [k for k, (lo, hi) in out.items() if lo == [-12.0, -12.0, 0.0] and hi == [12.0, 12.0, 24.0]]
print('%d models measured; not readable (24-u default): %s' % (len(out), bad))
