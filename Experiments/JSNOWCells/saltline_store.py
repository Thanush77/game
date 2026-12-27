#!/usr/bin/env python3
"""SALTLINE's files as one list (path, bytes, sha256), for three things: the store in Telegram (Sources/Store.swift has the same rules and cuts the
same packs), getting everything back after a fresh clone (restore_mac.sh), and checking what lies on the Mac. Needs python3, curl and git alone.

  saltline_store.py list STREAM OUT.json       the list of a level folder on this Mac (goes into the app; hashes are kept beside STREAM, so a second time is quick)
  saltline_store.py check STREAM [LIST] [quick]  what is missing or different against the list in git (quick: sizes alone)
  saltline_store.py restore STREAM [LIST] [GROUP ...]   fetches what is missing from the repository's branches, checks every file, keeps what is there
  saltline_store.py cloud OUT.json.gz          makes the list in git from the branches themselves (hashes 5 GB on the way through, keeps nothing on the disk);
                                               over a list that is there only the branches that have changed are read. After any push to one of those branches: run it, commit the list

LIST: Experiments/JSNOWCells/store/<level>.json.gz. GROUP: small, car, playback, ring. Nothing is ever deleted; a wrong file is replaced only by a right one."""
import concurrent.futures, gzip, hashlib, json, os, re, shutil, subprocess, sys, tarfile, tempfile, time
from pathlib import Path

REPO = 'Thanush77/game'; HERE = Path(__file__).resolve().parent; GROUPS = ('small', 'car', 'playback', 'ring'); PACK = 64 << 20
# what the level saltline047c416 is made of (25 December 2026). A later branch in this order replaces an earlier one's file of the same name.
STREAM_SHA = '047c416d09d73730f74a2d3260d53266566ffd5d'
VIEWS = '518757438793'; CARS_TOO = '51405502225514847302612'; CARS = '5140550222551405889627'; CAR_FILES = 'saltline-car-files-20261225'
RINGS = '2412245 2412246 2412247 2412243 2412250 2412252 2412260 2412261 2412264 2412265 2412266 2412267 2412268 2412269 2412271 2412272 2412273'
SMALL = ('manifest.json', 'base.jsnw', 'openworld-poses.json', 'openworld-extras.json', 'openworld.rules', 'prefetch-order.json', 'sky.jpg', 'sky.json')


def group(path):
    """small, car, playback, ring; None: not one of the game's files (marks of the fetching, half files, the old cut of the car's pictures)."""
    name = path.rsplit('/', 1)[-1]
    if name.startswith(('.', 'got-')) or name.endswith('.part') or name in ('km-run.txt', 'index.fetching.json'): return None
    if path in SMALL or re.fullmatch(r'car/[^/]+', path): return 'small'
    if re.fullmatch(r'playback-car/[^/]+', path): return 'car'
    if re.fullmatch(r'playback/[^/]+', path): return None if re.fullmatch(r'k\d+\.astc', name) else 'playback'
    if re.fullmatch(r'playback-ring/[^/]+', path): return 'ring'
    return None


def order(path): return (GROUPS.index(group(path)), path.encode())


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def write_list(out, level, files, more=None):
    """files: {path: (bytes, sha256[, source])}. The order of the list is the order of the bytes in the packs."""
    rows = [[p, *files[p]] for p in sorted(files, key=order)]
    d = dict(format='saltline-store-1', level=level, packBytes=PACK, files=rows, **(more or {}))
    text = json.dumps(d, separators=(',', ':')).encode(); out = Path(out); tmp = out.with_name(out.name + '.part')
    if out.suffix == '.gz':
        with open(tmp, 'wb') as f, gzip.GzipFile('', 'wb', 9, f, 0) as g: g.write(text)
    else: tmp.write_bytes(text)
    os.replace(tmp, out)
    for g in GROUPS: r = [f for f in rows if group(f[0]) == g]; print(f'  {g}: {len(r)} files, {sum(f[1] for f in r) / 1e6:.0f} MB')


def read_list(at=None, level='saltline' + STREAM_SHA[:7]):
    at = Path(at) if at else HERE / 'store' / (level + '.json.gz')
    return json.loads(gzip.open(at).read() if at.suffix == '.gz' else at.read_bytes())


def here(stream):
    for root, _, names in os.walk(stream):
        for n in names:
            p = os.path.relpath(os.path.join(root, n), stream).replace(os.sep, '/')
            if group(p): yield p


def local_list(stream, out):
    stream = Path(stream).resolve(); keep = stream.parent / (stream.name + '.hashes.json')          # (path: size, time, sha256)
    try: known = json.loads(keep.read_text())
    except Exception: known = {}
    files = {}; new = {}; paths = sorted(here(stream), key=order)
    want = referenced(stream)
    for p in paths:
        if want is not None and group(p) == 'ring' and re.match(r'r\d', Path(p).name) and p not in want: continue          # (a picture no index names)
        s = (stream / p).stat(); k = known.get(p)
        new[p] = k if k and k[0] == s.st_size and k[1] == s.st_mtime_ns else [s.st_size, s.st_mtime_ns, sha(stream / p)]; files[p] = (new[p][0], new[p][2])
    keep.write_text(json.dumps(new)); write_list(out, stream.name.replace('.stream', ''), files); print('list written:', out, len(files), 'files')


def referenced(stream):
    try: ix = json.loads((Path(stream) / 'playback-ring/index.json').read_text())
    except Exception: return None
    return {f'playback-ring/{v["name"]}{e}' for v in ix['views'] for e in ('.astc', '-b.astc', '.q')}


def check(stream, lst, deep=True, only=GROUPS):
    stream = Path(stream); bad = []
    for f in lst['files']:
        if group(f[0]) not in only: continue
        p = stream / f[0]
        try: size = p.stat().st_size
        except OSError: bad.append((f[0], 'missing')); continue
        if size != f[1]: bad.append((f[0], f'{size} bytes, not {f[1]}'))
        elif deep and sha(p) != f[2]: bad.append((f[0], 'different inside'))
    return bad


def curl(url, to=None, header=None):
    c = ['curl', '-fsSL', '--retry', '4', '--retry-delay', '3', '--connect-timeout', '30'] + (['-H', header] if header else []) + [url]
    if to: return subprocess.run(c + ['-o', str(to)]).returncode == 0
    r = subprocess.run(c, capture_output=True); return r.stdout if r.returncode == 0 else None


def branch_tar(ref, take):
    """Every file of a branch as it streams by: take(path in the branch, size, reader). Nothing else touches the disk. True: it came whole."""
    for attempt in range(4):
        c = subprocess.Popen(['curl', '-fsSL', '--connect-timeout', '30', f'https://codeload.github.com/{REPO}/tar.gz/{ref}'], stdout=subprocess.PIPE); ok = False
        try:
            with tarfile.open(fileobj=c.stdout, mode='r|gz') as t:
                for m in t:
                    if m.isfile(): take(m.name.split('/', 1)[1], m.size, t.extractfile(m))
            ok = True
        except (tarfile.TarError, OSError, EOFError) as e: print('  broken off, again:', ref, type(e).__name__)
        c.stdout.close(); ok = c.wait() == 0 and ok
        if ok: return True
        time.sleep(3 * (attempt + 1))
    return False


def place(path):
    """A path in a branch -> where it belongs in the level folder."""
    return re.sub(r'^ring/', 'playback-ring/', re.sub(r'^saltline\.stream/', '', path))


def tree(ref): return [(x['path'], x['size']) for x in json.loads(curl(f'https://api.github.com/repos/{REPO}/git/trees/{ref}?recursive=1'))['tree'] if x['type'] == 'blob']


def heads(pattern):
    r = subprocess.run(['git', 'ls-remote', f'https://github.com/{REPO}.git', f'refs/heads/{pattern}'], capture_output=True, text=True, check=True).stdout.split()
    for c, b in zip(r[::2], r[1::2]): COMMITS[b[len('refs/heads/'):]] = c
    return sorted(b[len('refs/heads/'):] for b in r[1::2])


COMMITS = {}          # (branch: the commit it stands at)


def cloud(out):
    order_ = heads(f'saltline-kmp-{CARS}-*') + heads(f'saltline-kmp-{CARS_TOO}-*') + heads(f'saltline-kmp-{VIEWS}-*') + heads(CAR_FILES); rings = [b for k in RINGS.split() for b in heads(f'saltline-ringp-{k}-*')]
    index_at = tempfile.mkdtemp(prefix='saltline-index-'); found = {}; same = {}; old = read_list(out) if os.path.exists(out) else {}
    if old.get('look360Km') == RINGS and old.get('playbackKm') == VIEWS:
        same = {b for b in order_ + rings if old.get('commits', {}).get(b) == COMMITS[b] and not b.startswith('saltline-ringp-')} | ({b for b in rings} if all(old.get('commits', {}).get(b) == COMMITS[b] for b in rings) else set())
    kept = {}
    for f in old.get('files', []): kept.setdefault(f[3], {})[f[0]] = (f[1], f[2])
    print(len(same), 'of', len(order_ + rings), 'branches as they were')
    def one(b):
        if b in same: return kept.get(b, {})
        got = {}
        def take(p, size, r):
            q = place(p); data = hashlib.sha256(); whole = b''
            for part in iter(lambda: r.read(1 << 20), b''):
                data.update(part)
                if p == 'ring/index.json': whole += part
            if p == 'ring/index.json': Path(index_at, 'got-' + b + '.json').write_bytes(whole); return
            if group(q): got[q] = (size, data.hexdigest())
        if not branch_tar(COMMITS[b], take): raise SystemExit('could not read ' + b)
        return got
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for k, (b, got) in enumerate(zip(order_ + rings, pool.map(one, order_ + rings))):
            for p, (n, h) in got.items():
                if b.startswith(('saltline-kmp-' + CARS + '-', 'saltline-kmp-' + CARS_TOO + '-')) and re.match(r'playback/(v|index)', p): continue          # (CARS_TOO: the pack before this one; its places of the car stay, its views do not)
                if b.startswith('saltline-kmp-' + VIEWS) and p.endswith('index.json'): continue
                found[p] = (n, h, b)
            if b not in same: print(k + 1, b, len(got), flush=True)
    if rings and rings[0] in same: found['playback-ring/index.json'] = (*kept['join']['playback-ring/index.json'], 'join')
    else: join_here(found, index_at)
    shutil.rmtree(index_at); parts = {}
    old_small = [f for f in old.get('files', []) if f[3].startswith('level:')] if old.get('streamSha') == STREAM_SHA else []
    for f in old_small: found[f[0]] = tuple(f[1:4])
    for p, n in ([] if old_small else tree(STREAM_SHA)):
        q = re.sub(r'\.part\d+$', '', place(p))
        if p.startswith('saltline.stream/') and group(q) == 'small': parts.setdefault(q, []).append(p)
    for q, ps in parts.items():
        h = hashlib.sha256(); n = 0
        for p in sorted(ps):
            d = piece(p); h.update(d); n += len(d)
        found[q] = (n, h.hexdigest(), 'level:' + ' '.join(sorted(ps)))
    write_list(out, 'saltline' + STREAM_SHA[:7], found, dict(made=time.strftime('%Y-%m-%d'), streamSha=STREAM_SHA, playbackKm=VIEWS, look360Km=RINGS, rings=rings, commits={b: COMMITS[b] for b in order_ + rings})); print('files', len(found), sum(v[0] for v in found.values()), 'bytes')


def join_here(found, index_at):
    """The ring's index.json as ring.py join makes it on the Mac, from the branches' own ones; pictures no index names are left out of found."""
    for p in {p for p in found if p.startswith('playback-ring/')}: Path(index_at, p.rsplit('/', 1)[1]).touch()          # (empty: the join only looks at the names)
    subprocess.run([sys.executable, HERE.parent / 'SaltlineBake/playback/ring.py', 'join', f'https://github.com/{REPO}.git', RINGS, index_at], check=True)
    left = {f'playback-ring/{f}' for f in os.listdir(index_at)}
    for p in [p for p in found if p.startswith('playback-ring/') and p not in left]: del found[p]
    ix = Path(index_at, 'index.json'); found['playback-ring/index.json'] = (ix.stat().st_size, sha(ix), 'join')


def piece(p):
    """One file of the level's commit: from the web folder, or else through GitHub's own interface."""
    d = curl(f'https://raw.githubusercontent.com/{REPO}/{STREAM_SHA}/{p}')
    return d if d is not None else blob(p)


def blob(p):
    global BLOBS
    try: BLOBS
    except NameError: BLOBS = {x['path']: x['sha'] for x in json.loads(curl(f'https://api.github.com/repos/{REPO}/git/trees/{STREAM_SHA}?recursive=1'))['tree']}
    d = curl(f'https://api.github.com/repos/{REPO}/git/blobs/{BLOBS[p]}', header='Accept: application/vnd.github.raw')
    if d is None: raise SystemExit('could not fetch ' + p)
    return d


def restore(stream, lst, only=GROUPS):
    stream = Path(stream); stream.mkdir(parents=True, exist_ok=True); want = {f[0]: f for f in lst['files'] if group(f[0]) in only}
    bad = {p for p, _ in check(stream, lst, True, only)}; need = sum(want[p][1] for p in bad); free = shutil.disk_usage(stream).free
    print(f'{len(want) - len(bad)} of {len(want)} files are here and right; to fetch: {len(bad)} files, {need / 1e9:.2f} GB; free on this disk: {free / 1e9:.1f} GB', flush=True)
    if need + (1 << 30) > free: print(f'NOT ENOUGH ROOM: {(need + (1 << 30) - free) / 1e9:.1f} GB more are needed. Nothing was fetched.'); return 3
    marks = [b for b in lst.get('rings', []) if 'ring' in only and not (stream / 'playback-ring' / f'got-{b}.json').exists()]
    by = {}
    for p in bad: by.setdefault(want[p][3], set()).add(p)
    for b in marks: by.setdefault(b, set())
    by.pop('join', None); k = 0
    def keep(p, data_iter):          # (into a half file first; only a right one takes its place)
        t = stream / (p + '.part'); t.parent.mkdir(parents=True, exist_ok=True); h = hashlib.sha256()
        with open(t, 'wb') as f:
            for d in data_iter: f.write(d); h.update(d)
        if h.hexdigest() != want[p][2]: t.unlink(); return False
        os.replace(t, stream / p); bad.discard(p); return True
    for b in sorted(by, key=lambda b: (not b.startswith('level:'), b)):
        k += 1; print(f'{k}/{len(by)} {b[:70]} ({len(by[b])} files)', flush=True)
        if b.startswith('level:'):
            for p in by[b]: keep(p, (piece(x) for x in b[6:].split(' ')))
            continue
        def take(p, size, r):
            q = place(p)
            if p == 'ring/index.json' and 'ring' in only:
                m = stream / 'playback-ring' / f'got-{b}.json'; m.parent.mkdir(parents=True, exist_ok=True); m.write_bytes(r.read()); return
            if q in by[b] and q in bad: keep(q, iter(lambda: r.read(1 << 20), b''))
        # (the very commit the list was made from: a branch may have been written anew since)
        if not branch_tar(lst.get('commits', {}).get(b) or 'refs/heads/' + b, take): print('  could not be fetched:', b)
    if 'ring' in only and not any(p.startswith('playback-ring/') and p != 'playback-ring/index.json' for p in bad):
        ring = stream / 'playback-ring'; subprocess.run([sys.executable, str(HERE.parent / 'SaltlineBake/playback/ring.py'), 'join', f'https://github.com/{REPO}.git', lst['look360Km'], str(ring)], check=True)
        if sha(ring / 'index.json') == want['playback-ring/index.json'][2]: bad.discard('playback-ring/index.json')
    if 'playback' in only and not any(p.startswith('playback/') for p in bad): (stream / 'playback/km-run.txt').write_text(lst['playbackKm'])          # (fetch_playback.sh then knows it is here)
    if bad: print(len(bad), 'files are still missing or wrong, for example', sorted(bad)[:3], '- start it again, it goes on from here'); return 5
    print('all', len(want), 'files are here, each one checked by sha256'); return 0


if __name__ == '__main__':
    a = sys.argv[1:]
    if len(a) < 2: print(__doc__); sys.exit(2)
    if a[0] == 'list': local_list(a[1], a[2])
    elif a[0] == 'cloud': cloud(a[1])
    elif a[0] in ('check', 'restore'):
        rest = a[2:]; at = rest.pop(0) if rest and rest[0].endswith(('.json', '.gz')) else None; quick = 'quick' in rest; only = tuple(g for g in GROUPS if g in rest) or GROUPS; lst = read_list(at)
        if a[0] == 'restore': sys.exit(restore(a[1], lst, only))
        bad = check(a[1], lst, not quick, only); print('all there and right' if not bad else f'{len(bad)} files missing or different:'); [print('  ', *b) for b in bad[:20]]; sys.exit(1 if bad else 0)
    else: print(__doc__); sys.exit(2)
