"""Renders Workshop-art shots with ws_view.html (sun shadows, haze, tone mapping), supersampled and downscaled.

usage: python3 preview/ws_shot.py <scene dir> <addon dir> <out_prefix> '<json list of shots>' [width height [supersample]]
A shot is {x,y,z,yaw,pitch,fov} plus optional sun [x,y,z] (towards the sun), haze (units), exp (exposure), nosky 1, shadow 0, bg [r,g,b].
Build the scene first: python3 preview/scene.py <map.vmap> <addon dir> <scene dir>. Writes <out_prefix>_<k>.png.
"""
import os, sys, json, time, subprocess
from urllib.parse import quote
from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
scene, addon, prefix = sys.argv[1:4]; shots = json.loads(sys.argv[4])
W, H = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (1920, 1080)
SS = int(sys.argv[7]) if len(sys.argv) > 7 else 2


def rel(p):     # path as the page sees it (preview/ is the page's folder)
    return '../' + os.path.relpath(os.path.abspath(p), ROOT).replace(os.sep, '/').rstrip('/') + '/'


srv = subprocess.Popen([sys.executable, '-m', 'http.server', '8772', '-d', ROOT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
try:
    with sync_playwright() as p:
        args = ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader']
        try:
            b = p.chromium.launch(args=args)
        except Exception:
            try: b = p.chromium.launch(channel='msedge', args=args)
            except Exception: b = p.chromium.launch(channel='chrome', args=args)
        pg = b.new_page(viewport=dict(width=W * SS, height=H * SS))
        for k, c in enumerate(shots):
            extra = ''.join('&%s=%s' % (key, quote(json.dumps(c[key]))) for key in ('sun', 'haze', 'exp', 'nosky', 'shadow', 'bg') if key in c)
            cam = {key: c[key] for key in ('x', 'y', 'z', 'yaw', 'pitch', 'fov')}
            t0 = time.time()
            pg.goto('http://localhost:8772/preview/ws_view.html?scene=%s&root=%s&cam=%s%s' % (rel(scene), rel(addon), quote(json.dumps(cam)), extra))
            pg.wait_for_function('document.title=="done"', timeout=int(os.environ.get("WS_TIMEOUT", "300")) * 1000)
            raw = '%s_%d_raw.png' % (prefix, k)
            pg.screenshot(path=raw)
            Image.open(raw).convert('RGB').resize((W, H), Image.LANCZOS).save('%s_%d.png' % (prefix, k))
            os.remove(raw)
            print('shot %d/%d %.0fs' % (k + 1, len(shots), time.time() - t0), flush=True)
        b.close()
finally:
    srv.terminate()
