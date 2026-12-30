"""depth plate check: prints metres at a few points and writes colour|depth side by side. usage: zcheck.py <plates dir> <view> <out.jpg>"""
import sys, json, numpy as np, cv2
D, v, o = sys.argv[1:4]
z = cv2.imread('%s/%s_0000_z.png' % (D, v), -1).astype(np.float32); m = json.load(open('%s/%s.json' % (D, v)))[0]; zs = m.get('zs', 1000)
zm = z / zs; h, w = z.shape
print(v, 'depth m: p5 %.2f median %.2f p95 %.2f  clipped %.1f%%' % (*np.percentile(zm[z < 65400], [5, 50, 95]), 100 * (z >= 65400).mean()))
c = cv2.imread('%s/%s_0000.jpg' % (D, v)); vis = cv2.applyColorMap(np.clip(255 - zm / 6 * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_TURBO)
cv2.imwrite(o, cv2.resize(np.hstack([c, cv2.resize(vis, (c.shape[1], c.shape[0]))]), None, fx=.5, fy=.5))
