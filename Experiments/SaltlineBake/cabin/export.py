"""SALTLINE: the whole car for the phone, lit live (24 December 2026, evening; Real.swift draws it): body, wing, mirrors, glass, the cabin, the steering wheel, the driver and his arms for every angle of the wheel.
  python3 export.py CAR.npz OUT      (MH: MakeHuman's files, RT_SO: rt.c built)      -> OUT/car3.bin, car3.json
A corner is 24 bytes: x y z in tenths of a millimetre and what it belongs to (16 bit; 0 body, 1 wing, 2 3 mirrors, 4 what holds the wheels, 12 to 15 tyres, 16 to 19 rims and discs, 20 to 23 calipers (front left, front right, rear left, rear right), 8 cabin and driver, 9 steering wheel, 10 arms, 11 helmet; plus 32 times its material); its normal (3 x 16 bit) and, for part 10, its
number in the frames; how much of the light round the car reaches it (3 x 8 bit, square root of a half) and how open it lies. Then the triangles (32 bit): solid, those that turn, glass. Then the arms: FRAMES times (x y z spare, normal 3 x 16 and spare)."""
import sys, os, math, json, ctypes, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..', 'playback'))
import man, view; from man import RT, fp, ip, D
import carmesh as cm
FRAMES = 17; MOST = math.radians(112); STRAIGHT = -15.0          # (the model's own wheel stands 15 degrees turned)
# name: base colour, roughness, metal, coat, coat's roughness, kind (0 lit, 1 glass, 2 its colour comes from the pictures: lamps, plate)
MATS = {'Paint 1 Carmine': (.030, .062, .130, .27, .92, 1, .008, 6), 'Paint 2 Carmine': (.07, .071, .075, .42, .4, .5, .12, 0), 'Material_2': (.012, .012, .013, .5, 0, 0, 0, 0), 'Mechanical': (.03, .03, .032, .45, .3, 0, 0, 0), 'Mirror': (.9, .9, .9, .02, 1, 0, 0, 0), 'Glass': (.78, .86, .82, 0, 0, 0, 0, 1),
        'Interior 1': (.030, .030, .033, .78, 0, 0, 0, 0), 'Interior 3 Carmine': (.40, .020, .012, .62, 0, 0, 0, 0), 'Hardware': (.3, .3, .31, .4, 1, 0, 0, 0), 'Floormat': (.02, .02, .021, .9, 0, 0, 0, 0), 'Panel Sides': (.025, .026, .03, .4, 0, 0, 0, 0), 'Interior 2': (.045, .045, .05, .8, 0, 0, 0, 0), 'Dashboard': (.02, .02, .022, .35, 0, 0, 0, 0),
        'skin_gap': (.004, .004, .004, .8, 0, 0, 0, 0), 'skin_frame': (.12, .121, .126, .38, .65, .3, .03, 0), 'skin_edge': (.07, .071, .076, .25, .7, 1, .03, 0), 'skin_amber': (.6, .2, .01, .2, 0, 1, .03, 0), 'skin_name': (.62, .62, .63, .28, 1, 0, 0, 0), 'carbon': (.014, .015, .017, .3, 0, 1, .04, 0)}
def field(k): c = man.MATS[k]; return (*c[:3], .28 if k in ('shell', 'stripe') else c[3], c[4], 1 if k in ('shell', 'stripe', 'visor') else 0, .02, 0)
def fine(P, N, m, longest):          # long triangles cut in two until none is longer
    for _ in range(12):
        L = np.stack([np.linalg.norm(P[:, (k + 1) % 3] - P[:, k], axis=1) for k in range(3)], 1); k = L.argmax(1); big = L.max(1) > (longest[m] if np.ndim(longest) else longest)
        if not big.any(): break
        a, b, c = P[big, k[big]], P[big, (k[big] + 1) % 3], P[big, (k[big] + 2) % 3]; na, nb, nc = N[big, k[big]], N[big, (k[big] + 1) % 3], N[big, (k[big] + 2) % 3]; q = (a + b) / 2; nq = na + nb; nq /= np.linalg.norm(nq, axis=1, keepdims=True) + 1e-9
        P = np.concatenate([P[~big], np.stack([a, q, c], 1), np.stack([q, b, c], 1)]); N = np.concatenate([N[~big], np.stack([na, nq, nc], 1), np.stack([nq, nb, nc], 1)]); m = np.concatenate([m[~big], m[big], m[big]])
        if np.ndim(longest) == 0: pass
    return P, N, m
def main(car, out):
    t0 = time.time(); os.makedirs(out, exist_ok=True); z = np.load(car, allow_pickle=True); P, N = z['P'].astype(np.float64), z['N'].astype(np.float64); mn = np.array([str(s) for s in z['matnames']])[z['mat']]; on = np.array([str(s) for s in z['objnames']])[z['obj']]
    _, K0, _ = cm.model(car); D_names = mn; is_ = lambda *k: np.isin(mn, k)
    names = list(MATS); extra = [n for n in np.unique(mn) if n not in names and not n.startswith('driver')]; tail = {}
    for n in extra: tail[n] = TAIL.get(n, (.02, .02, .021, .5, 0, 0, 0, 2 if n in ('License', 'Headlight', 'Signallight', 'tail_lens', 'tail_guide', 'tail_dot', 'tail_prism', 'tail_cup', 'tail_case') else 0))
    table = {**MATS, **tail, **{'dr_' + k: field(k) for k in man.MATS}}; order = list(table); num = {n: i for i, n in enumerate(order)}
    wheels = is_('tail_tread', 'tail_sidewall', 'Disc', 'Brake', 'Rim2', 'Rim1') | (np.char.find(on, 'Wheel') == 0) | is_('tail_wire') | np.isin(on, ['Axles', 'tail_arm', 'tail_shaft', 'tail_rubber']) | (np.char.find(on, 'driver') == 0); wheels &= ~(np.char.find(on, 'InteriorSteeringWheel') == 0)
    print('extra materials', extra)
    steer = np.char.startswith(on, 'InteriorSteeringWheel') | np.char.startswith(on, 'InteriorSteeringEmblem'); S = D.rot(D.AXIS, math.radians(STRAIGHT)); P[steer] = (P[steer] - D.WHEEL) @ S.T + D.WHEEL; N[steer] = N[steer] @ S.T
    G = []          # (triangles, normals, material, part)
    paint = is_('Paint 1 Carmine', 'Paint 2 Carmine') & ~wheels; mirror = np.char.find(on, 'Mirror') >= 0
    def add(sel, part): G.append((P[sel], N[sel], np.array([num[x] for x in mn[sel]]), np.full(sel.sum(), part) if np.isscalar(part) else part))
    for a in ('Paint 1 Carmine', 'Paint 2 Carmine'):          # the paint cut open where the tail's openings are; what is cut takes the normal of the corner it lies nearest to
        sel = paint & ~mirror & (mn == a); T = cm.cut_paint(P[sel]); from scipy.spatial import cKDTree
        fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-15; q = P[sel].reshape(-1, 3); qn = N[sel].reshape(-1, 3); tr = cKDTree(np.c_[q, qn * .02]); o = np.zeros((len(T) * 3, 3)); w = np.zeros(len(T) * 3) + 9
        for s in (1, -1): d, i = tr.query(np.c_[T.reshape(-1, 3), np.repeat(fn * s, 3, 0) * .02]); b = d < w; o[b] = qn[i[b]]; w[b] = d[b]
        G.append((T, o.reshape(-1, 3, 3), np.full(len(T), num[a]), np.zeros(len(T), int)))
    rest = ~paint & ~wheels; q = P[rest]; c = q.mean(1); part = np.zeros(rest.sum(), int); ro = on[rest]; part[(np.char.find(ro, 'Mirror') >= 0) & (c[:, 1] > 0)] = 2; part[(np.char.find(ro, 'Mirror') >= 0) & (c[:, 1] < 0)] = 3; part[np.char.startswith(ro, 'Interior')] = 8; part[steer[rest]] = 9
    wi = np.isin(mn[rest], ['tail_carbon', 'tail_bolt']) ; lo = q[:, :, 2].min(1); part[wi & (lo > .80) & (q[:, :, 0].max(1) < -1.15)] = 1; add(rest, part)
    m2 = paint & mirror; add(m2, np.where(P[m2].mean(1)[:, 1] > 0, 2, 3))
    body = man.PARTS['dr_body']; Tb = body[1]; angles = np.linspace(-MOST, MOST, FRAMES); A = [man.arms(a) for a in angles]; An = [man.normals(v, Tb) for v in A]; mid = FRAMES // 2; moves = np.max([np.linalg.norm(v - A[mid], axis=1) for v in A], 0) > 4e-4; tm = moves[Tb].any(1); kb = np.array([num['dr_' + k] for k in body[2]])
    for n, (v, t, k) in man.PARTS.items():
        if n == 'dr_body': continue
        G.append((v[t], man.normals(v, t)[t], np.array([num['dr_' + x] for x in k]), np.full(len(t), 11 if n == 'dr_helmet' else 8)))
    # the wheels: tyres with their tread (thinned), rims and brake discs (12 to 15, 16 to 19: they turn), calipers (20 to 23), and what holds them (4)
    WH = []; AX = []
    tyre = is_('tail_tread', 'tail_sidewall'); turning = is_('Disc', 'Rim1', 'Rim2') | ((np.char.find(on, 'Wheel') == 0) & ~is_('Brake') & ~tyre); cc = P.mean(1)
    for w in range(4):
        here = ((cc[:, 0] > 0) == (w < 2)) & ((cc[:, 1] > 0) == (w % 2 == 0)); t = P[is_('tail_tread') & here].reshape(-1, 3); ax = np.array([(t[:, 0].min() + t[:, 0].max()) / 2, 0, (t[:, 2].min() + t[:, 2].max()) / 2]); AX.append([ax[0], float((t[:, 1].min() + t[:, 1].max()) / 2), ax[2]])
        for nm, much in (('tail_tread', .16), ('tail_sidewall', .10)):
            v, _, f = cm.welded(P[is_(nm) & here], np.zeros((is_(nm) & here).sum(), int)); v = np.ascontiguousarray(v.astype(np.float64)); f = np.ascontiguousarray(f.astype(np.int32)); wo = ctypes.c_double(); n = cm.QEM.qem(v.ctypes.data_as(cm.dp), len(v), f.ctypes.data_as(cm.ip), len(f), int(len(f) * much), ctypes.c_double(1e9), ctypes.byref(wo)); f = f[:n]
            v2, k2, g2, n2 = cm.creased(v, np.zeros(len(v), int), f, 50); WH.append((v2[g2], n2[g2], np.full(len(g2), num[nm]), np.full(len(g2), 12 + w)))
        for sel, pt in ((turning & here, 16 + w), (is_('Brake') & here, 20 + w)): WH.append((P[sel], N[sel], np.array([num[x] for x in mn[sel]]), np.full(sel.sum(), pt)))
    hold_ = np.isin(on, ['Axles', 'tail_arm', 'tail_shaft', 'tail_rubber']) & ~turning & ~tyre & ~is_('Brake'); WH.append((P[hold_], N[hold_], np.array([num[x] for x in mn[hold_]]), np.full(hold_.sum(), 4))); G += WH; print('wheels', sum(len(w[0]) for w in WH), 'triangles', [round(a[1], 3) for a in AX])
    X = [np.concatenate([g[i] for g in G]) for i in range(4)]; X = [X[0].astype(np.float32), X[1].astype(np.float32), X[2].astype(np.int32), X[3]]
    mats = np.array([(*table[n][:3], table[n][3], 1.0 if table[n][4] > .5 else 0.0, 1.0 if table[n][7] == 1 else 0.0) for n in order], np.float32); hold = []
    def load(frame):
        tb = np.ascontiguousarray(np.concatenate([X[0], A[frame][Tb].astype(np.float32)])); nb = np.ascontiguousarray(np.concatenate([X[1], An[frame][Tb].astype(np.float32)])); mb = np.concatenate([X[2], kb]).astype(np.int32); hold[:] = [tb, nb, mb, mats]; RT.build(len(tb), fp(tb), fp(nb), ip(mb), fp(mats)); return tb
    # what can be seen from outside
    r = np.random.default_rng(4); n = 420; az = r.uniform(0, 2 * math.pi, n); d = r.uniform(3.2, 7, n); cams = np.ascontiguousarray(np.stack([.2 + d * np.cos(az), d * np.sin(az), r.uniform(.25, 3.0, n)], 1).astype(np.float32)); see = np.zeros(len(X[0]) + len(Tb), int)
    for f in (mid, 2, FRAMES - 3): tb = load(f); s = np.zeros(len(tb), np.int32); RT.seen(len(see), fp(tb), n, fp(cams), ip(s)); see += s[:len(see)]
    keep = (see[:len(X[0])] > 0) | (X[3] >= 12) & (X[3] < 16); keepb = np.ones(len(Tb), bool); print('seen', keep.sum(), 'of', len(keep), 'body', keepb.sum(), 'of', len(keepb), round(time.time() - t0), 's', flush=True)
    load(mid); C = {k: [] for k in 'pnmkf'}; tri = []; n0 = 0          # corners
    glass = np.array([table[n_][7] == 1 for n_ in order])
    for pt in np.unique(X[3]):
        s = keep & (X[3] == pt); p, q, m = fine(X[0][s].astype(np.float64), X[1][s].astype(np.float64), X[2][s], .14 if pt < 8 else .09 if pt < 12 else 9); key = np.c_[np.round(p.reshape(-1, 3) * 1e4), np.round(q.reshape(-1, 3) * 60), np.repeat(m, 3)].astype(np.int64); u, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
        C['p'].append(p.reshape(-1, 3)[i]); C['n'].append(q.reshape(-1, 3)[i]); C['m'].append(np.repeat(m, 3)[i]); C['k'].append(np.full(len(i), pt)); C['f'].append(np.full(len(i), -1)); t = inv.reshape(-1, 3) + n0; n0 += len(i); ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2]); tri.append((t[ok], glass[m[ok]]))
    arm = []; na = 0
    for sel, pt in ((keepb & ~tm, 8), (keepb & tm, 10)):
        key = np.c_[Tb[sel].reshape(-1), np.repeat(kb[sel], 3)]; u, inv = np.unique(key, axis=0, return_inverse=True); C['p'].append(A[mid][u[:, 0]]); C['n'].append(An[mid][u[:, 0]]); C['m'].append(u[:, 1]); C['k'].append(np.full(len(u), pt)); C['f'].append(np.arange(len(u)) if pt == 10 else np.full(len(u), -1)); tri.append((inv.reshape(-1, 3) + n0, np.zeros(sel.sum(), bool))); n0 += len(u)
        if pt == 10: arm = u[:, 0]
    p, q, m, k, f = (np.concatenate(C[x]) for x in 'pnmkf'); q = q / (np.linalg.norm(q, axis=1, keepdims=True) + 1e-12)
    # a normal looks out of its surface: as the triangles round it say when seen from where they are seen (the model's own are taken as they are)
    out4 = np.zeros((len(p), 4), np.float32); pf, qf = np.ascontiguousarray(p, np.float32), np.ascontiguousarray(q, np.float32); inside = np.ascontiguousarray(np.isin(k, (8, 9, 10, 11)), np.int32); t1 = time.time(); RT.reach(len(p), fp(pf), fp(qf), ip(inside), 160, fp(out4)); print('light', len(p), 'corners', round(time.time() - t1), 's', out4.mean(0), flush=True)
    for w in range(4):          # what turns gets the light of a whole turn
        i = np.isin(k, (12 + w, 16 + w)); c0 = np.array([AX[w][0], 0, AX[w][2]]); tot = np.zeros((i.sum(), 4), np.float32); z0 = np.zeros(i.sum(), np.int32)
        for a in range(10): R_ = D.rot([0, 1, 0], a * math.pi / 5); o_ = np.zeros((i.sum(), 4), np.float32); a1, a2 = np.ascontiguousarray((p[i] - c0) @ R_.T + c0, np.float32), np.ascontiguousarray(q[i] @ R_.T, np.float32); RT.reach(len(a1), fp(a1), fp(a2), ip(z0), 24, fp(o_)); tot += o_ / 10
        out4[i] = tot
    F = np.concatenate([t for t, _ in tri]); gl = np.concatenate([g for _, g in tri]); solid, clear = F[~gl], F[gl]
    def near(T):          # neighbours after one another
        c_ = p[T].mean(1); g_ = np.round((c_ - p.min(0)) / .05).astype(np.int64); return T[np.lexsort((T.min(1), g_[:, 0], g_[:, 1], g_[:, 2], k[T[:, 0]]))]
    kt = k[solid[:, 0]]; spin = (kt >= 12) & (kt < 20); turns = near(solid[spin]); solid, clear = near(solid[~spin]), near(clear); B = np.zeros(len(p), dtype=[('at', '<i2', 4), ('n', '<i2', 4), ('l', 'u1', 4), ('s', '<u4')]); B['at'][:, :3] = np.round(p * 1e4); B['at'][:, 3] = k + 32 * m; B['n'][:, :3] = np.round(q * 32767); B['n'][:, 3] = f; B['l'][:, :3] = np.round(np.sqrt(np.clip(out4[:, :3] / 2, 0, 1)) * 255); B['l'][:, 3] = np.round(np.clip(out4[:, 3], 0, 1) * 255)
    M = np.zeros((FRAMES, len(arm), 8), '<i2')
    for i in range(FRAMES): M[i, :, :3] = np.round(A[i][arm] * 1e4); M[i, :, 4:7] = np.round(An[i][arm] * 32767)
    with open(out + '/car3.bin', 'wb') as h: h.write(B.tobytes()); h.write(solid.astype('<u4').tobytes()); h.write(turns.astype('<u4').tobytes()); h.write(clear.astype('<u4').tobytes()); h.write(M.tobytes())
    hc = man.H['head']; json.dump(dict(corners=len(p), solid=int(solid.size), turns=int(turns.size), axles=[[float(x) for x in a] for a in AX], glass=int(clear.size), frames=FRAMES, arms=len(arm), most=MOST, wheel=D.WHEEL.tolist(), axis=D.AXIS.tolist(), head=[float(x) for x in hc], names=order, materials=[[round(float(v), 4) for v in table[n]] for n in order]), open(out + '/car3.json', 'w'))
    print('car3', len(p), 'corners', len(solid), 'solid', len(turns), 'turning', len(clear), 'glass', len(arm), 'arm corners', os.path.getsize(out + '/car3.bin') // 1024, 'KB', round(time.time() - t0), 's')
TAIL = {'tail_blade': (.075, .077, .082, .32, .6, .5, .03, 0), 'tail_duct': (.004, .004, .004, .9, 0, 0, 0, 0), 'tail_frame': (.05, .051, .055, .3, .6, .8, .06, 0), 'tail_lens': (.9, .86, .86, 0, 0, 0, 0, 1), 'tail_guide': (1, .03, .016, .3, 0, 0, 0, 3), 'tail_cup': (.55, .03, .025, .18, 1, 0, 0, 0), 'tail_dot': (1, .045, .025, .4, 0, 0, 0, 3),
        'tail_prism': (.4, .012, .01, .14, 0, 1, .03, 0), 'tail_case': (.02, .02, .021, .42, 0, .3, .1, 0), 'tail_steel': (.66, .63, .58, .16, 1, 0, 0, 0), 'tail_burnt': (.30, .25, .21, .36, 1, 0, 0, 0), 'tail_carbon': (.021, .022, .024, .33, 0, 1, .03, 5), 'tail_bolt': (.5, .5, .5, .3, 1, 0, 0, 0), 'tail_strap': (.36, .012, .01, .85, 0, 0, 0, 0), 'tail_cover': (.34, .02, .014, .38, .35, .3, .1, 0),
        'Headlight': (.55, .57, .60, .16, .8, 1, .02, 7), 'Signallight': (.45, .16, .01, .12, 0, 1, .02, 0), 'License': (.6, .6, .6, .35, 0, 1, .298, 4), 'Rim1': (.17, .173, .185, .38, .9, 0, 0, 0), 'Rim2': (.74, .74, .76, .2, 1, 0, 0, 0), 'Brake': (.5, .015, .012, .32, 0, 1, .03, 0), 'tail_tread': (.036, .0355, .035, .82, 0, 0, 0, 0), 'tail_sidewall': (.022, .022, .022, .6, 0, 0, 0, 0), 'Disc': (.45, .45, .45, .3, 1, 0, 0, 8)}
if __name__ == '__main__': main(*sys.argv[1:3])
