"""plan.py: a plan of all overlays on the layout -> renders/plan_overlays.jpg. AI-generated (Claude) for skink52."""
import json, os, sys
import numpy as np, cv2, place as PL
H = os.path.dirname(os.path.abspath(__file__)); d = json.load(open(os.path.join(H, '..', '..', 'data', 'layout_blockout.json'))); K = .22; W, HH = int(10400 * K), int(8400 * K); a = np.full((HH, W, 3), (44, 62, 58), np.uint8); q = lambda p: [int((p[0] + 5200) * K * 8), int((4200 - p[1]) * K * 8)]
poly = lambda P, c: cv2.fillPoly(a, [np.array([q(p) for p in P], np.int32)], c, cv2.LINE_AA, 3); line = lambda L, c, w: cv2.polylines(a, [np.array([q(p) for p in L], np.int32)], False, c, max(1, int(w * K)), cv2.LINE_AA, 3)
for r in d['roads']: line(r['line'], dict(cobble=(80, 90, 96), asphalt=(92, 92, 92), slab=(140, 145, 147), dirt=(56, 72, 84), gravel=(90, 98, 102))[r['surface']], r['w'])
for w in d['water']: line(w['line'], (110, 90, 60), w.get('surface_w', w['w']))
for b in d['bridges']: line(b['line'], (110, 118, 122), b['w'])
for g in d['grounds']: g['poly'] and cv2.polylines(a, [np.array([q(p) for p in g['poly']], np.int32)], True, (120, 130, 140), 1, cv2.LINE_AA, 3)
COL = dict(cf_d_track=(40, 60, 200), cf_d_track_hard=(60, 110, 230), cf_d_track_old=(60, 80, 140), cf_d_gutter=(40, 130, 200), cf_d_mudedge=(30, 60, 90), cf_d_kerbstain=(70, 110, 70), cf_d_line=(255, 255, 255))
for s in PL.strips(d): line(s['line'], COL[s['part']], 20 if 'track' in s['part'] else 8)
for b in d['buildings']: poly(PL._foot(b), (150, 165, 175))
for o in PL.place(d): poly(PL._rect(o['pos'], [v * o['scale'] for v in o['size']], o['yaw']), (200, 150, 60) if 'puddle' in o['part'] else (20, 20, 20) if 'oil' in o['part'] else (30, 130, 190) if 'leaves' in o['part'] else (60, 60, 60))
for i, (n, c) in enumerate((('fresh tracks', COL['cf_d_track']), ('on paving', COL['cf_d_track_hard']), ('old tracks', COL['cf_d_track_old']), ('gutter dirt', COL['cf_d_gutter']), ('mud edge', COL['cf_d_mudedge']), ('border line', (255, 255, 255)), ('puddles', (200, 150, 60)), ('oil', (20, 20, 20)), ('leaves', (30, 130, 190)))): cv2.rectangle(a, (20, 20 + 26 * i), (40, 36 + 26 * i), c, -1); cv2.putText(a, n, (50, 35 + 26 * i), 0, .55, (240, 240, 240), 1, cv2.LINE_AA)
cv2.imwrite(os.path.join(H, 'renders', 'plan_overlays.jpg'), a, [cv2.IMWRITE_JPEG_QUALITY, 85])
