"""Poly Haven (CC0) models and textures for CS2 props: list, fetch at a chosen resolution, pack glTF to GLB for glb2cs2_multi.py.

usage: python -I polyhaven.py list [--grep regex] [--type models|textures]
       python -I polyhaven.py fetch <asset id>... --work <folder outside the repo> [--res 2k|4k] [--type models|textures]
       python -I polyhaven.py pack <model.gltf> <out.glb>

fetch writes <work>/<id>/<res>/ (the glTF, its .bin and textures as Poly Haven serves them; for textures the maps) and, for models,
<work>/<id>/<id>_<res>.glb with every buffer and image embedded, ready for
    python create/glb2cs2_multi.py <id>_<res>.glb <addon content> <name> --scale <units per metre> --maxtex 4096 --sub models/<x>/<name>
Poly Haven models are real-size photoscans in metres. Everything on Poly Haven is CC0 (no credit required; we credit anyway).
Downloads are data (glTF JSON, .bin, JPG/PNG); nothing is executed. The API asks for a descriptive User-Agent: a generic one is sent.
AI-generated (Claude) for skink52.
"""
import os, sys, json, re, struct, argparse, urllib.request

API = 'https://api.polyhaven.com'
UA = {'User-Agent': 'cs2mapping-asset-fetch/1.0'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r: return r.read()

def assets(kind='models'):
    return json.loads(get('%s/assets?t=%s' % (API, kind)).decode('utf-8'))

def download(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0: return 0
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = get(url)
    with open(path + '.part', 'wb') as f: f.write(data)
    os.replace(path + '.part', path)
    return len(data)

def pack(gltf_path, glb_path):
    """embed the .bin buffers and the images of a .gltf into one .glb (images become bufferViews with a mimeType)"""
    base = os.path.dirname(os.path.abspath(gltf_path))
    g = json.load(open(gltf_path, encoding='utf-8'))
    blob = bytearray()
    def add(data):
        while len(blob) % 4: blob.append(0)
        off = len(blob); blob.extend(data); return off
    offsets = []
    for b in g.get('buffers', []):
        offsets.append(add(open(os.path.join(base, b['uri']), 'rb').read()))
    for bv in g.get('bufferViews', []):
        bv['byteOffset'] = bv.get('byteOffset', 0) + offsets[bv.get('buffer', 0)]; bv['buffer'] = 0
    for im in g.get('images', []):
        uri = im.pop('uri')
        data = open(os.path.join(base, urllib.request.url2pathname(uri)), 'rb').read()
        off = add(data)
        im['bufferView'] = len(g['bufferViews']); im['mimeType'] = 'image/png' if uri.lower().endswith('.png') else 'image/jpeg'
        g['bufferViews'].append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data)})
    while len(blob) % 4: blob.append(0)
    g['buffers'] = [{'byteLength': len(blob)}]
    js = json.dumps(g, separators=(',', ':')).encode('utf-8')
    while len(js) % 4: js += b' '
    with open(glb_path, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(blob), 0x004E4942)); f.write(blob)
    return glb_path

def fetch(aid, work, res='4k', kind='models'):
    files = json.loads(get('%s/files/%s' % (API, aid)).decode('utf-8'))
    out = os.path.join(work, aid, res); n = 0
    if kind == 'models':
        g = files['gltf'].get(res) or files['gltf'][sorted(files['gltf'])[-1]]
        top = g['gltf']
        gpath = os.path.join(out, os.path.basename(top['url']))
        n += download(top['url'], gpath)
        for rel, inc in top.get('include', {}).items():
            n += download(inc['url'], os.path.join(out, *rel.split('/')))
        glb = pack(gpath, os.path.join(work, aid, '%s_%s.glb' % (aid, res)))
        print('%s: %.1f MB downloaded, %s' % (aid, n / 1e6, glb))
        return glb
    for mapname, by_res in files.items():
        if mapname in ('blend', 'gltf', 'mtlx') or not isinstance(by_res, dict) or res not in by_res: continue
        fmt = by_res[res].get('png') or by_res[res].get('jpg')
        if not fmt: continue
        n += download(fmt['url'], os.path.join(out, os.path.basename(fmt['url'])))
    print('%s: %.1f MB downloaded to %s' % (aid, n / 1e6, out))
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=('list', 'fetch', 'pack')); ap.add_argument('ids', nargs='*')
    ap.add_argument('--grep', default=''); ap.add_argument('--type', default='models'); ap.add_argument('--work', default='')
    ap.add_argument('--res', default='4k')
    a = ap.parse_args()
    if a.cmd == 'list':
        for k, v in sorted(assets(a.type).items()):
            if not a.grep or re.search(a.grep, k): print(k, [round(x) for x in v.get('dimensions', [])] if v.get('dimensions') else '', ','.join(v.get('categories', [])))
    elif a.cmd == 'pack':
        print(pack(a.ids[0], a.ids[1]))
    else:
        if not a.work: sys.exit('--work <folder outside the repo> is required')
        for aid in a.ids: fetch(aid, a.work, a.res, a.type)

if __name__ == '__main__':
    main()
