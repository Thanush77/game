"""The kilometre's views, fetched and put together. python3 km.py list RUN  |  fetch REPO RUN JOB dir  |  join REPO RUN out  |  keep OLD NEW
KM names the jobs (JOB S0 FROM TO STEP); a job's views lie on branch saltline-km-RUN-JOB; its phone files go to saltline-kmp-RUN-JOB."""
import json, os, subprocess, sys, glob, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); KM = os.path.join(HERE, '..', 'KMPACK')          # (the plan stands in KMPACK, so KM is free for the next pictures)
JOBS = [[float(q) for q in l.split()[1:5]] for l in open(KM) if l.startswith('JOB ')] if os.path.exists(KM) else []
def span(j): s0, a, b, st = JOBS[j]; return s0 + a, s0 + b, st
def get(url, branch, to, only=None):
    d = os.path.join(os.environ.get('KM_TMP', '/tmp'), 'km-' + branch); shutil.rmtree(d, ignore_errors=True); r = subprocess.run(['git', 'clone', '-q', '--depth', '1', '-b', branch, url, d], capture_output=True, text=True)
    if r.returncode: print('not there:', branch, r.stderr[-200:]); return False
    os.makedirs(to, exist_ok=True)
    for f in glob.glob(d + '/playback/*'):
        if only and os.path.basename(f)[0] not in only: continue
        shutil.move(f, os.path.join(to, os.path.basename(f)))
    shutil.rmtree(d); return True
if sys.argv[1] == 'list': print(json.dumps([dict(n=j, only='%g %g' % span(j)[:2]) for j in range(len(JOBS))]))
elif sys.argv[1] == 'fetch':
    url, run, j, to = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5]; a, b, st = span(j)
    more = os.environ.get('MORERUN')          # a run stopped half-way: what it had made lies on its branches, the rest was made by the run MORERUN, whose jobs stand in KM
    if not get(url, 'saltline-km-%s-%d' % (run, j), to) and not more: sys.exit(3)
    car = os.environ.get('CARRUN')          # the car's pictures come from a run of their own (PLAYBACK_CAR=1, the same jobs, the same scenery)
    if car: get(url, 'saltline-km-%s-%d' % (car, j), to, 'cd')
    for i in range(len(JOBS)):          # the jobs on both sides: the views next to this job's own help to see behind things, and carry the nearest car picture
        x, y, _ = span(i)
        if i != j and (0 < x - b <= st * 1.5 or 0 < a - y <= st * 1.5): get(url, 'saltline-km-%s-%d' % (run, i), to) or more or sys.exit(3); car and get(url, 'saltline-km-%s-%d' % (car, i), to, 'cd')
    if more:
        os.makedirs(to, exist_ok=True); K = [[float(q) for q in l.split()[1:5]] for l in open(os.path.join(HERE, '..', 'KM')) if l.startswith('JOB ')]
        for i, (s0, x, y, _) in enumerate(K):
            if s0 + x <= b + st * 1.5 and s0 + y >= a - st * 1.5: get(url, 'saltline-km-%s-%d' % (more, i), to)
        lack = [s for s in range(int(a), int(b) + 1, int(st)) if not os.path.exists(os.path.join(to, 'v%06d.json' % (s * 100)))]; print('asked for', a, b, 'lacking', lack, flush=True)
        if lack: sys.exit(5)
    for p in os.environ.get('PATCHRUN', '').split():          # later runs that made some of the views again: theirs replace the older ones
        t = to + '-patch'; r = subprocess.run(['git', 'ls-remote', url, 'refs/heads/saltline-km-%s-*' % p], capture_output=True, text=True, check=True).stdout.split(); n = 0
        for b in r:
            if '/saltline-km-' not in b: continue
            get(url, b.split('refs/heads/')[1], t)
        for f in glob.glob(t + '/*'):
            g = os.path.join(to, os.path.basename(f))
            if os.path.exists(g) and os.path.basename(f)[0] in 'vcd': shutil.move(f, g); n += 1
        shutil.rmtree(t, ignore_errors=True); print('run', p, 'replaced', n, 'files')
elif sys.argv[1] == 'keep':
    # keep OLD NEW: a pack of views alone (no car in it) takes everything else from the folder it replaces: linked, not copied, so it takes no room
    import re
    old, new = sys.argv[2:4]; a, b = (json.load(open(os.path.join(d, 'index.json'))) for d in (old, new)); n = 0
    for k in a:
        if k not in b and k != 'soft': b[k] = a[k]
    for root, _, files in os.walk(old):
        for f in files:
            r = os.path.relpath(os.path.join(root, f), old); t = os.path.join(new, r)
            if r in ('index.json', 'km-run.txt') or re.fullmatch(r'v\d+(-b)?\.(astc|q)', r) or os.path.exists(t): continue
            os.makedirs(os.path.dirname(t), exist_ok=True); n += 1
            try: os.link(os.path.join(root, f), t)
            except OSError: shutil.copy2(os.path.join(root, f), t)
    json.dump(b, open(os.path.join(new, 'index.json'), 'w')); print('taken over from the old pictures:', n, 'files; car places', len((b.get('car') or {}).get('views', [])))
elif sys.argv[1] == 'join':
    # (what is there is asked of the repository, so this also works where no KM file lies: on the Mac)
    url, run, out = sys.argv[2:5]; ix = None; miss = []; there = subprocess.run(['git', 'ls-remote', url, 'refs/heads/saltline-kmp-%s-*' % run], capture_output=True, text=True, check=True).stdout.split()
    there = sorted(int(b.rsplit('-', 1)[1]) for b in there if '/saltline-kmp-' in b); print(len(there), 'packs there', flush=True)
    if not there: sys.exit(4)
    for j in there:
        t = os.path.join(os.environ.get('KM_TMP', '/tmp'), 'kmj-%d' % j)
        if not get(url, 'saltline-kmp-%s-%d' % (run, j), t): miss.append(j); continue
        i = json.load(open(t + '/index.json')); os.remove(t + '/index.json'); os.makedirs(out, exist_ok=True)
        for f in glob.glob(t + '/*'): shutil.move(f, os.path.join(out, os.path.basename(f)))
        if ix is None: ix = i
        else:
            ix['views'] += i['views']
            if 'car' in i:
                if 'car' in ix: ix['car']['views'] += i['car']['views']
                else: ix['car'] = i['car']
    for part in (ix, ix.get('car') or {}):
        if 'views' in part: part['views'] = sorted({v['s']: v for v in part['views']}.values(), key=lambda v: v['s'])
    json.dump(ix, open(os.path.join(out, 'index.json'), 'w')); s = [v['s'] for v in ix['views']]
    print(len(s), 'views', s[0], 'to', s[-1], 'widest gap', max(b - a for a, b in zip(s, s[1:])), 'jobs missing', miss, round(sum(os.path.getsize(f) for f in glob.glob(out + '/*')) / 1e6), 'MB')
