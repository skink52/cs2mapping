import sys, os
sys.path.insert(0, r'C:/source1/cs2mapping/projects/hellmatch-ze-cs2/tools')
import assets, numpy as np
from PIL import Image
names = sys.argv[2:]
ims = []
for n in names:
    try:
        a, o = assets.sprite(n)
    except Exception as e:
        print(n, e); continue
    ims.append(a)
sc = int(sys.argv[1])
W = sum(a.shape[1]*sc+8 for a in ims); H = max(a.shape[0] for a in ims)*sc
sheet = Image.new('RGB', (W, H), (60, 60, 70))
x = 0
for a in ims:
    im = Image.fromarray(a).resize((a.shape[1]*sc, a.shape[0]*sc), Image.NEAREST)
    sheet.paste(im, (x, 0), im); x += im.size[0]+8
sheet.save(os.environ.get('OUT','ref.png')); print(sheet.size)
