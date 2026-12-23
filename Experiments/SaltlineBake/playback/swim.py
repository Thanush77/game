"""How far do the two views mixed into a frame disagree (pixels)? That is what is seen as swimming when one takes over from the other."""
import sys, numpy as np, cv2, layers as L
V = L.Views(sys.argv[1]); ph = L.Phone(V, sys.argv[2]); W, H = 2868, 1320; f = W / 2 / 0.75
for k in (0, 4, 7):
    a, b = V.v[k], V.v[k + 1]; t = 0.5; mix = lambda n: np.array(a[n]) * (1 - t) + np.array(b[n]) * t
    fw = mix('forward'); fw /= np.linalg.norm(fw); r = np.array([fw[1], -fw[0], 0]); r /= np.linalg.norm(r); cam = dict(pos=mix('pos'), right=r, upv=np.cross(r, fw), forward=fw)
    ca, za, ha, _ = ph.one(k, cam, f, W, H); cb, zb, hb, _ = ph.one(k + 1, cam, f, W, H)
    g = [cv2.cvtColor(c.astype(np.uint8), cv2.COLOR_BGR2GRAY) for c in (ca, cb)]; d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM); fl = d.calc(g[0], g[1], None); m = np.linalg.norm(fl, axis=-1)
    both = (ha == 1) & (hb == 1); tex = cv2.blur(np.abs(cv2.Laplacian(g[0], cv2.CV_32F)), (9, 9)) > 2
    yy = np.mgrid[0:H, 0:W][0]
    for n, z in (('sky', za <= 2e-4), ('far 60+ m', (za > 2e-4) & (za < 1 / 60)), ('20-60 m', (za >= 1 / 60) & (za < 1 / 20)), ('8-20 m', (za >= 1 / 20) & (za < 1 / 8)), ('under 8 m', za >= 1 / 8)):
        q = both & tex & z; print(k, n, 'share %.2f' % q.mean(), 'median %.2f px, 90%% %.2f, 98%% %.2f' % tuple(np.percentile(m[q], (50, 90, 98))) if q.sum() > 500 else '', 'mean shift %.2f %.2f' % tuple(fl[q].mean(0)) if q.sum() > 500 else '')
