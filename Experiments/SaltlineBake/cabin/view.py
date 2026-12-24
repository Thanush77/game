"""SALTLINE: looks at the driver in the car without Blender (rt.c). view.py OUT [angle in degrees]"""
import sys, os, math, ctypes, numpy as np, cv2, time
import man; from man import RT, fp, D
CAR = os.environ.get('CAR', '/tmp/cab/car.npz')
LOOKS = {'Mechanical': (.05,.05,.055,.4,0), 'Paint 1 Carmine': (.32,.33,.35,.18,0), 'Paint 2 Carmine': (.32,.33,.35,.18,0), 'Material_2': (.014,.014,.016,.5,0), 'Mirror': (.8,.8,.8,.02,1), 'Glass': (.8,.8,.8,0,0,1), 'Interior 1': (.03,.03,.033,.75,0), 'Interior 3 Carmine': (.16,.012,.012,.6,0), 'Hardware': (.55,.55,.56,.3,1), 'Floormat': (.02,.02,.021,.9,0), 'Panel Sides': (.025,.026,.03,.4,0), 'Interior 2': (.045,.045,.05,.8,0), 'Dashboard': (.02,.02,.022,.3,0), 'carbon': (.014,.015,.017,.2,0)}
def car(angle=0.0, shell=True):
    z = np.load(CAR, allow_pickle=True); P, N, o, m = z['P'].copy(), z['N'].copy(), z['obj'], z['mat']; on = [str(x) for x in z['objnames']]; mn = [str(x) for x in z['matnames']]
    keep = np.array([not n.startswith('driver') and (shell or n.startswith('Interior')) for n in on])[o]
    W = D.rot(D.AXIS, -angle); s = np.isin(o, [i for i, n in enumerate(on) if n.startswith(('InteriorSteeringWheel', 'InteriorSteeringEmblem', 'InteriorSteeringHandle')) and 'Handle' not in n]); P[s] = (P[s] - D.WHEEL) @ W.T + D.WHEEL; N[s] = N[s] @ W.T
    mats = np.array([(LOOKS.get(n, (.05,.05,.055,.5,0)) + (0,))[:6] for n in mn], np.float32); return P[keep], N[keep], m[keep].astype(np.int32), mats
def shot(name, eye, at, tan, size, spp):
    e = np.array(eye, float); f = np.array(at) - e; f /= np.linalg.norm(f); r = np.cross(f, [0, 0, 1.]); r /= np.linalg.norm(r); d = np.cross(f, r); c = np.concatenate([e, r, d, f, [tan]]).astype(np.float32); W, H = size; out = np.zeros((H, W, 3), np.float32); t = time.time(); RT.pic(fp(c), W, H, spp, fp(out))
    x = out * 1.15; x = np.where(x < .6, x, .6 + .4 * (1 - np.exp(-(x - .6) / .4))); im = (np.clip(x, 0, 1) ** (1 / 2.2) * 255).astype(np.uint8)[:, :, ::-1]; cv2.imwrite(name, cv2.fastNlMeansDenoisingColored(im, None, 4, 6, 5, 11), [1, 90]); print(name, round(time.time() - t, 1), 's', flush=True)
if __name__ == '__main__':
    out = sys.argv[1]; a = math.radians(float(sys.argv[2]) if len(sys.argv) > 2 else 0); os.makedirs(out, exist_ok=True)
    parts = dict(man.PARTS); V, T, k = parts['dr_body']; parts['dr_body'] = (man.arms(a), T, k)
    hold = man.loaded(parts.values(), car(a, False)); S = (760, 560); shot(out + '/a.jpg', (2.6, .9, 1.25), (.6, 0, .58), .30, S, 24); shot(out + '/b.jpg', (.62, 2.6, .85), (.72, 0, .55), .33, S, 24); shot(out + '/c.jpg', (1.55, .35, 1.1), (.80, 0, .62), .36, S, 24)
    hold = man.loaded(parts.values(), car(a, True)); shot(out + '/d.jpg', (4.2, .8, 1.35), (.6, 0, .8), .22, S, 40)
    I = [cv2.imread(out + '/%s.jpg' % q) for q in 'abcd']; cv2.imwrite(out + '/all.jpg', np.vstack([np.hstack(I[:2]), np.hstack(I[2:])]), [1, 88])
