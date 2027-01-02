# Sounds for the rebuilt paper Short 1 (2 Jan 2027, after Andrew called the first set "not nice at all" and asked for the kinds that trending Shorts and Reels use).
# The kinds editors use most (looked up): whoosh / swoosh on every move and cut, a riser into a deep hit for the hook and each reveal, pops for things that
# pop up, a bell ding for a tick, camera shutter, keyboard typing, clicks. Source: the Openverse API (open, no key), public-domain dedication only
# (CC0 / PDM), mostly recordings from Freesound. Nothing is taken from anybody's video.
#   python3 sounds4.py OUT  ->  OUT/<role>-<nn>.ogg, OUT/log.json (title, maker, licence, page)
import urllib.request as U, urllib.parse as P, os, sys, subprocess, json, time
O = sys.argv[1]; os.makedirs(O, exist_ok=True); H = {'User-Agent': 'SaltlineVideo/1.0 (https://github.com/Thanush77/game; CC0 sound effects for a video) python-urllib'}; API = 'https://api.openverse.org/v1/audio/?'
ROLES = dict(   # role: (searches, shortest s, longest s, how many to keep)
    whoosh=(['whoosh', 'swoosh', 'fast whoosh transition', 'swish'], .2, 1.6, 14), whooshlong=(['cinematic whoosh', 'long whoosh', 'whoosh pass by'], 1.2, 4.0, 8),
    riser=(['riser', 'cinematic riser', 'uplifter', 'reverse cymbal', 'tension rise'], 1.0, 6.0, 12), impact=(['cinematic impact', 'cinematic boom', 'deep impact', 'trailer hit', 'sub boom', 'bass drop'], .6, 7.0, 14),
    pop=(['pop', 'bubble pop', 'mouth pop', 'pop sound effect', 'cork pop'], .03, .6, 12), ding=(['ding', 'bell ding', 'chime ding', 'notification bell', 'success chime'], .2, 3.0, 12),
    click=(['mouse click', 'button click', 'ui click', 'switch click'], .02, .4, 10), typing=(['keyboard typing', 'typing on keyboard', 'typewriter'], .6, 8.0, 8),
    shutter=(['camera shutter', 'camera click'], .08, 1.5, 8), stamp=(['rubber stamp', 'stamp', 'thud', 'book drop'], .08, 1.2, 10), paper=(['paper slide', 'page turn', 'paper rustle', 'paper whoosh'], .15, 1.6, 10),
    scribble=(['pencil writing', 'marker pen writing', 'pen scribble', 'chalk writing'], .3, 4.0, 8), snip=(['scissors snip', 'scissors'], .1, 1.5, 6), tape=(['tape', 'sticker peel'], .1, 1.5, 4),
    engine=(['car engine rev', 'sports car acceleration', 'car accelerating', 'race car pass by', 'car pass by fast', 'engine revving'], 2.0, 14.0, 14), wind=(['wind loop', 'ocean waves'], 4.0, 30.0, 4),
    glitch=(['glitch', 'digital glitch'], .1, 1.5, 6), tick=(['clock tick', 'stopwatch'], .05, 2.0, 5), error=(['error buzz', 'wrong buzzer'], .1, 1.2, 5), sparkle=(['sparkle', 'magic chime', 'shimmer'], .3, 3.0, 6))
def get(u, t=60): return U.urlopen(U.Request(u, headers=H), timeout=t).read()
def search(q):
    for k in range(4):
        try: return json.loads(get(API + P.urlencode(dict(q=q, license='cc0,pdm', page_size=20)))).get('results', [])
        except Exception as e: log.append(dict(note='search failed', query=q, err=str(e)[:160])); time.sleep(12 * (k + 1))
    return []
log = []; seen = set()
for role, (qs, lo, hi, keep) in ROLES.items():
    n = 0
    for q in qs:
        if n >= keep: break
        res = search(q); time.sleep(3.3); took = 0
        for r in res:
            if n >= keep or took >= max(3, keep // len(qs) + 2): break
            d = (r.get('duration') or 0) / 1000
            if r.get('id') in seen or r.get('license') not in ('cc0', 'pdm') or not (lo <= d <= hi): continue
            src = r.get('url') or r.get('preview_url')
            if not src: continue
            f = f'{role}-{n:02d}'
            try: open('/tmp/a.bin', 'wb').write(get(src, 90))
            except Exception as e: log.append(dict(note='download failed', role=role, title=r.get('title'), err=str(e)[:120])); continue
            c = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', '16', '-i', '/tmp/a.bin', '-ac', '1', '-ar', '48000', '-c:a', 'libvorbis', '-q:a', '6', f'{O}/{f}.ogg'])
            if c.returncode or not os.path.exists(f'{O}/{f}.ogg') or os.path.getsize(f'{O}/{f}.ogg') < 1500: continue
            seen.add(r['id']); n += 1; took += 1; log.append(dict(file=f, role=role, query=q, title=r.get('title'), maker=r.get('creator'), licence=r.get('license'), page=r.get('foreign_landing_url'), source=r.get('source'), sec=round(d, 2), tags=[t.get('name') for t in (r.get('tags') or [])][:10]))
    print(role, n, flush=True)
json.dump(log, open(O + '/log.json', 'w'), indent=1); print(len([x for x in log if 'file' in x]), 'sounds;', len([x for x in log if 'note' in x]), 'problems')
