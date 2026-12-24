"""Reads the phone's black box (drive-log.csv, DriveLog in Drive.swift): what was pressed, what the car did, and the moments that look wrong.
  python3 drive_log.py FILE [picture.png]"""
import gzip, sys, numpy as np
def read(p):
    L = (gzip.open(p, 'rt') if p.endswith('.gz') else open(p)).read().split('\n'); names = L[0].split(','); rows = [q.split(',') for q in L[1:] if q.count(',') == len(names) - 1]
    return {n: np.array([float(r[i]) for r in rows]) for i, n in enumerate(names)}
def moments(d):
    t = d['t']; dt = np.maximum(np.diff(t, prepend=t[0]), 1e-3); out = []; b = d['buttons'].astype(int); ang = np.gradient(d['yawrate_dps'], np.maximum(t, np.arange(len(t)) * 1e-6)) if len(t) > 3 else 0 * t
    def mark(name, where, value, gap=1.0):
        last = -9
        for i in np.nonzero(where)[0]:
            if t[i] - last > gap: out.append((t[i], name, value[i]))
            last = t[i]
    mark('a frame took ms', d['dtmax_ms'] > 25, d['dtmax_ms']); mark('hit the rail', d['hit'] > 0.15, d['hit']); mark('tail out, degrees', np.abs(d['slip_r_deg']) > 9, d['slip_r_deg']); mark('yaw rate, deg/s', np.abs(d['yawrate_dps']) > 45, d['yawrate_dps'])
    mark('yaw jerk, deg/s2', np.abs(ang) > 400, ang); mark('turns against the thumb', ((b & 3) == 1) & (d['yawrate_dps'] < -4) | ((b & 3) == 2) & (d['yawrate_dps'] > 4), d['yawrate_dps']); mark('screen steers', np.abs(d['screen_steer']) > 0.1, d['screen_steer'])
    mark('off the asphalt', d['gravel'] > 0, d['side_m']); mark('backwards, km/h', d['kmh'] < -2, d['kmh']); mark('facing away from the road, degrees', np.abs(d['heading_deg']) > 35, d['heading_deg']); mark('the join', d['join'] > 0, d['along_m']); mark('gas held, stands', (b & 4 > 0) & (np.abs(d['kmh']) < 2), d['side_m'], 2)
    return sorted(out)
def main():
    d = read(sys.argv[1]); t = d['t']; print('%d lines, %.0f s, top %.0f km/h, frames longer than 20 ms: %d' % (len(t), t[-1] - t[0], d['kmh'].max(), (d['dtmax_ms'] > 20).sum()))
    for m in moments(d): print('%8.2f s  %-36s %8.2f' % m)
    if len(sys.argv) > 2:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        f, ax = plt.subplots(7, 1, figsize=(max(14, (t[-1] - t[0]) / 5), 16), sharex=True); b = d['buttons'].astype(int)
        for k, n in enumerate(('left', 'right', 'gas', 'brake', 'look')): ax[0].fill_between(t, k, k + 0.8 * ((b >> k) & 1), step='pre', label=n)
        for i, ns in enumerate((('kmh',), ('wheel_deg', 'slip_f_deg', 'slip_r_deg'), ('yawrate_dps', 'heading_deg'), ('side_m', 'gravel', 'hit'), ('ask', 'lane_help'), ('nod_deg', 'lean_deg', 'cam_yaw_deg'))): [ax[i + 1].plot(t, d[n], lw=0.8, label=n) for n in ns]
        [a.legend(loc='upper right', fontsize=7) for a in ax]; [a.grid(alpha=0.3) for a in ax]; plt.tight_layout(); plt.savefig(sys.argv[2], dpi=70)
if __name__ == '__main__': main()
