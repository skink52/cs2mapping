"""sheet.py out.jpg a b c: stacks pictures of renders/ for looking at (tool)"""
import sys, cv2
r = [cv2.imread('renders/%s.jpg' % k) if '/' not in k else cv2.imread(k) for k in sys.argv[2:]]; w = min(a.shape[1] for a in r + [cv2.imread('renders/fan_air.jpg')] if a is not None); w = min(w, 960); cv2.imwrite(sys.argv[1], cv2.vconcat([cv2.resize(a, (w, a.shape[0] * w // a.shape[1]), interpolation=cv2.INTER_AREA) for a in r]))
