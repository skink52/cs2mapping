"""quick look: python view.py NAME [NAME...] -> view.png: each frame's quantised frame (whole wide canvas) at 3x over the Doom view,
cropped to the rows 60-200, stacked two per row"""
import sys, os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import zviews as ZV
bg = ZV.doom_bg(ZV.WX0, ZV.WX1)       # wide canvas (narrow frames are widened onto it)
ims = []
for n in sys.argv[1:]:
    a = ZV.widen(np.array(Image.open(os.path.join(HERE, 'out', 'hi', n.lower() + '_full.png'))))
    y0 = int(os.environ.get('Y0', 60))
    ims.append(Image.fromarray(ZV.composite(bg, a)[y0:]).resize((ZV.WW * 3, (200 - y0) * 3), Image.NEAREST))
cols = 2
W = (ZV.WW * 3 + 8) * cols; h = ims[0].size[1]
out = Image.new('RGB', (W, ((len(ims) + 1) // cols) * (h + 8)), (20, 20, 24))
for i, im in enumerate(ims):
    out.paste(im, ((i % cols) * (ZV.WW * 3 + 8), (i // cols) * (h + 8)))
out.save(os.path.join(HERE, 'view.png'))
