"""What a car's skin has besides paint: panel gaps with rolled edges, air intakes with slats, a bumper seam, reflectors, a rain
lamp, lamp strips, a fuel flap. Everything is laid on the body's own surface: hit(view, u, v) is a ray from outside
('rear': u = x, v = z; 'front': u = x, v = z; 'side+' / 'side-': u = y, v = z; 'top': u = y, v = x) that gives (point, outward normal) or None.
Metres in the model's own axes (forward is -Y, up is +Z). Plain numpy, so it runs outside Blender too (a drawing to check it by).
build(hit) returns [(name, material, vertices, faces)]."""
import numpy as np

def build(hit, skip=()):
    # skip: details left out by the first word of their name (the frames' tail, car/tail.py, brings its own grilles and lamps)
    out = []
    def face_out(V, N, F):
        # every face turned so that its front looks away from the body (the phone draws front faces)
        V = np.asarray(V, float); G = []
        for f in F:
            n = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); G.append(tuple(f) if np.dot(n, N[f[0]]) >= 0 else tuple(f[::-1]))
        return G
    def dense(pts, step=0.02, closed=False):
        P = [np.array(p, float) for p in pts]
        if closed: P.append(P[0])
        r = []
        for a, b in zip(P[:-1], P[1:]):
            n = max(1, int(np.ceil(np.linalg.norm(b - a) / step)))
            r += [a + (b - a) * k / n for k in range(n)]
        if not closed: r.append(P[-1])
        return r
    def runs(view, pts, closed):
        # the points that lie on the body, in unbroken runs (a jump in depth is another part of the car)
        R = [[]]; last = None
        for p in pts + ([pts[0]] if closed else []):
            h = hit(view, p[0], p[1])
            if h is None or (last is not None and np.linalg.norm(h[0] - last) > 0.09):
                R.append([]); last = None
                if h is None: continue
            R[-1].append(h); last = h[0]
        return [r for r in R if len(r) >= 2]
    def sweep(name, mat, view, pts, prof, step=0.02, closed=False):
        # a small section (metres across, metres out of the skin) carried along a line drawn on the body
        for r in runs(view, dense(pts, step, closed), closed):
            L = np.array([h[0] for h in r]); N = np.array([h[1] for h in r]); T = np.gradient(L, axis=0); V = []; F = []; m = len(prof)
            for l, n, t in zip(L, N, T):
                s = np.cross(t, n); s /= np.linalg.norm(s) + 1e-9
                V += [l + s * a + n * b for a, b in prof]
            for k in range(len(r) - 1):
                for j in range(m - 1): q = k * m + j; F.append((q, q + 1, q + m + 1, q + m))
            out.append((name, mat, np.array(V), face_out(V, np.repeat(N, m, 0), F)))
    def patch(name, mat, view, quad, lift=0.0024, step=0.025):
        # a four-cornered sheet lying on the body
        q = [np.array(p, float) for p in quad]
        nu = max(2, int(max(np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[2] - q[3])) / step)); nv = max(2, int(max(np.linalg.norm(q[3] - q[0]), np.linalg.norm(q[2] - q[1])) / step))
        V = []; NN = []; idx = {}; F = []
        for j in range(nv + 1):
            for i in range(nu + 1):
                a, b = i / nu, j / nv; p = (q[0] * (1 - a) + q[1] * a) * (1 - b) + (q[3] * (1 - a) + q[2] * a) * b
                h = hit(view, p[0], p[1])
                if h is not None: idx[i, j] = len(V); V.append(h[0] + h[1] * lift); NN.append(h[1])
        for j in range(nv):
            for i in range(nu):
                c = [idx.get(k) for k in ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))]
                if None not in c and max(np.linalg.norm(V[c[0]] - V[c[2]]), np.linalg.norm(V[c[1]] - V[c[3]])) < 0.12: F.append(tuple(c))
        if F: out.append((name, mat, np.array(V), face_out(V, NN, F)))
    def gap(name, view, pts, closed=False, w=0.0028):
        # a shut line: black between two rolled edges that catch the light
        for sg in (1, -1): sweep(name + '_edge', 'edge', view, pts, [(sg * a, b) for a, b in ((w, 0.0002), (w + 0.0008, 0.0013), (w + 0.0024, 0.0013), (w + 0.0045, 0.0001))], closed=closed)
        sweep(name + '_gap', 'gap', view, pts, [(-w, 0.0004), (w, 0.0004)], closed=closed)
    def lerp(a, b, t): return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    def intake(name, view, quad, slats, frame=0.011, deep=0.012, along='h'):
        # an opening: black behind, slats across it standing a little proud with a lit upper edge, a satin frame round it
        patch(name + '_dark', 'gap', view, quad)
        for k in range(1, slats + 1):
            t = k / (slats + 1)
            a, b = (lerp(quad[0], quad[3], t), lerp(quad[1], quad[2], t)) if along == 'h' else (lerp(quad[0], quad[1], t), lerp(quad[3], quad[2], t))
            sweep(name + '_slat', 'trim', view, [a, b], [(-0.005, 0.0012), (-0.004, deep), (0.003, deep * 0.75), (0.005, 0.0012)])
        sweep(name + '_frame', 'trim', view, quad, [(-frame, 0.0), (-frame * 0.7, 0.004), (frame * 0.4, 0.005), (frame * 0.6, 0.001)], closed=True)
    m = lambda pts: [(-a, b) for a, b in pts]
    # ---- the tail
    intake('grille', 'rear', [(-0.60, 0.605), (0.60, 0.605), (0.66, 0.765), (-0.66, 0.765)], 6)
    for sg in (1, -1):
        S = (lambda p: p) if sg == 1 else m
        intake('corner', 'rear', S([(0.80, 0.50), (0.955, 0.50), (0.985, 0.735), (0.775, 0.735)]), 5)
        gap('decklid', 'rear', S([(0.70, 0.835), (0.715, 0.90), (0.73, 0.955)]))
        gap('bumper', 'rear', S([(0.0, 0.822), (0.45, 0.822), (0.70, 0.835), (0.95, 0.80), (1.04, 0.775)]))
        sweep('seam', 'gap', 'rear', S([(0.0, 0.4305), (0.075, 0.4305), (0.15, 0.476), (0.68, 0.470), (0.825, 0.372), (1.03, 0.362)]), [(-0.004, 0.0006), (0.004, 0.0006)])
        sweep('seam_lip', 'trim', 'rear', S([(0.0, 0.4205), (0.079, 0.4205), (0.153, 0.466), (0.676, 0.460), (0.822, 0.362), (1.03, 0.352)]), [(-0.006, 0.0002), (-0.004, 0.005), (0.003, 0.005), (0.006, 0.0002)])
        sweep('reflector', 'reflector', 'rear', S([(0.335, 0.425), (0.445, 0.425)]), [(-0.012, 0.0005), (-0.010, 0.006), (0.010, 0.006), (0.012, 0.0005)])
        # strips of light inside the tail lamps
        sweep('lamp', 'led', 'lamp', S([(0.36, 0.9565), (0.46, 0.957), (0.58, 0.9665)]), [(-0.0028, 0.001), (-0.0018, 0.004), (0.0018, 0.004), (0.0028, 0.001)], step=0.01)
    sweep('rain_lamp', 'rain', 'rear', [(-0.055, 0.218), (0.055, 0.218)], [(-0.016, 0.001), (-0.014, 0.012), (0.014, 0.012), (0.016, 0.001)], step=0.01)
    # ---- the flanks: an intake behind the door, a fuel flap (left), side marker lamps, jacking plate marks
    for v in ('side+', 'side-'):
        intake('side', v, [(0.735, 0.575), (0.885, 0.60), (0.955, 0.735), (0.70, 0.765)], 4)
        sweep('marker', 'amber', v, [(1.79, 0.62), (1.79, 0.66)], [(-0.006, 0.0005), (-0.005, 0.003), (0.005, 0.003), (0.006, 0.0005)], step=0.01)
    gap('fuel', 'side+', [(0.98 + 0.062 * np.cos(a), 0.885 + 0.05 * np.sin(a)) for a in np.linspace(0, 2 * np.pi, 28, endpoint=False)], closed=True, w=0.0018)
    # ---- the nose: a mouth and two corner intakes, the bumper's shut line below the lamps
    intake('mouth', 'front', [(-0.52, 0.272), (0.52, 0.272), (0.58, 0.41), (-0.58, 0.41)], 4)
    for sg in (1, -1):
        S = (lambda p: p) if sg == 1 else m
        intake('brake_duct', 'front', S([(0.66, 0.25), (0.86, 0.27), (0.90, 0.40), (0.655, 0.40)]), 3)
    # ---- louvres over the front wheels let the arch's air out
    for sg in (1, -1):
        for k in range(5):
            y = -1.62 + k * 0.05; sweep('louvre', 'gap', 'top', [(y, sg * 0.93), (y + 0.015, sg * 1.03)], [(-0.012, 0.0008), (0.012, 0.0008)]); sweep('louvre_lip', 'trim', 'top', [(y + 0.015, sg * 0.93), (y + 0.03, sg * 1.03)], [(-0.005, 0.0005), (0.0, 0.008), (0.004, 0.0005)])
    return [o for o in out if o[0].split('_')[0] not in skip]
