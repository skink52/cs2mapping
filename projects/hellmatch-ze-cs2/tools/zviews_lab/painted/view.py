"""quick look: python view.py NAME [NAME...] -> view.png: each frame's quantised 320x200 at 3x over the Doom view,
cropped to the rows 60-200, stacked two per row"""
import sys, os
import numpy as np
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..'))
import zviews as ZV
bg = ZV.doom_bg()
ims = []
for n in sys.argv[1:]:
    a = np.array(Image.open(os.path.join(HERE, 'out', 'hi', n.lower() + '_full.png')))
    y0 = int(os.environ.get('Y0', 60))
    ims.append(Image.fromarray(ZV.composite(bg, a)[y0:]).resize((960, (200 - y0) * 3), Image.NEAREST))
cols = 2
W = 960 * cols + 8; h = ims[0].size[1]
out = Image.new('RGB', (W, ((len(ims) + 1) // cols) * (h + 8)), (20, 20, 24))
for i, im in enumerate(ims):
    out.paste(im, ((i % cols) * 968, (i // cols) * (h + 8)))
out.save(os.path.join(HERE, 'view.png'))
