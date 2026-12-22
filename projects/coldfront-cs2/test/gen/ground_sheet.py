"""ground_sheet.py: several pictures on one sheet, to look at them together: python ground_sheet.py out.jpg columns a.jpg b.jpg ... AI-generated (Claude) for skink52."""
import os, sys
from PIL import Image, ImageDraw
out, n, F = sys.argv[1], int(sys.argv[2]), sys.argv[3:]; w, h = 1600 // n, 900 // n; S = Image.new('RGB', (w * n, h * -(-len(F) // n)))
for i, f in enumerate(F): S.paste(Image.open(f).resize((w, h), Image.LANCZOS), (i % n * w, i // n * h)); ImageDraw.Draw(S).text((i % n * w + 6, i // n * h + 4), os.path.basename(f),
        fill=(255, 40, 40))
S.save(out, quality=88)
