# Cut 8: a picture from every second of the finished file, and the two pictures either side of every join.  check8.py FILE  ->  /tmp/c8_*.jpg
import cv2, numpy as np, sys, json, subprocess
J = json.loads(subprocess.run(['python3', '/home/claude/w/trailer/full8.py', 'times'], capture_output=True, text=True).stdout); c = cv2.VideoCapture(sys.argv[1]); N = int(c.get(7)); print('frames', N, 'fps', c.get(5), c.get(3), c.get(4))
want = {int(t * 60) + 30: '%ds' % t for t in range(0, 105)}
for n, a, b, k in J['seg']: want[max(0, int(round(a * 60)) - 1)] = '<' + n; want[int(round(a * 60))] = n + '>'
got = {}; i = 0
while True:
    ok, f = c.read()
    if not ok: break
    if i in want: g = cv2.resize(f, (480, 270)); cv2.putText(g, '%s %.2f' % (want[i], i / 60), (6, 22), 0, .6, (0, 255, 255), 2); got[i] = g
    i += 1
print('read', i)
A = [got[k] for k in sorted(got) if want[k].endswith('s')]; B = [got[k] for k in sorted(got) if not want[k].endswith('s')]
def sheet(L, name, cols=6, rows=6):
    for p in range(0, len(L), cols * rows):
        q = L[p:p + cols * rows]; q += [q[0] * 0] * (-len(q) % cols); cv2.imwrite('/tmp/c8_%s%d.jpg' % (name, p // (cols * rows)), np.vstack([np.hstack(q[i:i + cols]) for i in range(0, len(q), cols)]), [1, 80])
sheet(A, 's'); sheet(B, 'j')
