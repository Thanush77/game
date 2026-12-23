"""Leave-one-out check without held-out frames: every inner view is worked out from its two neighbours (so the spacing is twice the
real one: an upper bound for the error) and compared with its own picture, cut to the game's camera.
  python3 leaveout.py FOLDER [OUT.jpg]"""
import sys, math, cv2, numpy as np, mirror as M
p = M.Pack(sys.argv[1]); allv = p.views; W, H = 1434, 660; tv = math.tan(math.radians(52.75) / 2); rows = []
for m in range(1, len(allv) - 1):
    p.views = allv; p.cache = {}; im = p.colour(m); v = allv[m]; cam = {k: np.array(v[k]) for k in ('pos', 'right', 'up', 'forward')}
    x, y = np.meshgrid(np.arange(W) + .5, np.arange(H) + .5); tx = (x / W * 2 - 1) * tv * W / H; ty = (y / H * 2 - 1) * tv
    truth = M.sample(im, np.stack([(tx / p.tanH + 1) / 2, (ty / p.tanV + 1) / 2], -1).astype(np.float32))
    p.views = [allv[m - 1], allv[m + 1]]; p.cache = {}
    out, holes, st, k = M.draw(p, cam, W, H, tv); e = np.abs(out.astype(np.float32) - truth).mean(-1)
    g = lambda q: cv2.Laplacian(cv2.cvtColor(q, cv2.COLOR_BGR2GRAY).astype(np.float32), cv2.CV_32F).var()
    rows.append((e.mean(), np.median(e), np.percentile(e, 95), holes * 100, st * 100, g(out) / g(truth)))
    print('%.0f m from 3 m behind and 3 m ahead: mean error %.2f of 255, median %.2f, 95th %.1f, holes %.2f%%, stretched %.2f%%, sharpness %.2f' % ((v['s'],) + rows[-1]), flush=True)
    if m == len(allv) // 2 and len(sys.argv) > 2: cv2.imwrite(sys.argv[2], np.vstack([truth, out]), [cv2.IMWRITE_JPEG_QUALITY, 93])
print('mean of all: error %.2f, median %.2f, 95th %.1f, holes %.2f%%, stretched %.2f%%, sharpness %.2f' % tuple(np.mean(rows, 0)))
