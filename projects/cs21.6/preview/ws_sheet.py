"""Contact sheet of a map's rendered Workshop shots: python3 preview/ws_sheet.py <map> [count]  ->  build/ws/sheet_<map>.png"""
import sys
from PIL import Image
m = sys.argv[1]; n = int(sys.argv[2]) if len(sys.argv) > 2 else 5
ims = [Image.open('build/ws/%s_%d.png' % (m, k)) for k in range(n)]
w, h = 640, 360
S = Image.new('RGB', (w * 2, h * ((n + 1) // 2)))
for k, im in enumerate(ims): S.paste(im.resize((w, h)), ((k % 2) * w, (k // 2) * h))
S.save('build/ws/sheet_%s.png' % m)
