"""Runs the public toolkit's Hammer mesh writer on every exported shell and on 24 ruins (texture fit within 0.012 repeats: sagging eaves bend a face by a few pixels): python vmesh_test.py <cs2mapping folder>. AI-generated (Claude) for skink52."""
import sys, os, json, glob, tempfile
sys.path.insert(0, os.path.join(sys.argv[1], 'create'))
import vmesh
from tex import OUT
vmesh.tex_size = lambda m: (4096, 4096); n = bad = 0; tmp = tempfile.mkdtemp()
from testall import ruins; from assemble import house; import export
for k, a in [(k, a) for k, a in ruins(24) if k[:5] != 'ruin_']: export.house_files(tmp, k, house(**dict(a, lods=(0,))), {})          # the layout has no ruins yet
for f in sorted(glob.glob(os.path.join(tmp, export.REL, '*.json'))) + sorted(glob.glob(os.path.join(OUT, 'models/coldfront/houses/**/*.json'), recursive=True)):
    j = json.load(open(f))
    for q in j['shell'] + j['extra']:
        n += 1
        try: m = vmesh.polymesh_open(q['verts'], q['faces'], q['mats'], uvs=q['uvs']); vmesh.mesh_node(m); u = vmesh.uv_mismatch(m, tol=1.2e-2); bad += bool(u); print(f, 'uv', len(u)) if u else None
        except Exception as e: bad += 1; print(os.path.basename(f), repr(e)[:120])
print('%d meshes through polymesh_open, %d with faults' % (n, bad)); sys.exit(bad > 0)
