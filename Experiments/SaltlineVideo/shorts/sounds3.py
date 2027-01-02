# Sounds for the two new paper Shorts (2 Jan 2027): a real car engine for the 4-second gameplay opening, and the kinds of effects big channels use
# (whoosh, riser, deep hit, pop, click). Only CC0 / public-domain recordings: OpenGameArt pages whose ONLY licence is CC0, and Wikimedia Commons audio marked CC0 or public domain.
#   python3 sounds3.py OUT  ->  OUT/<tag>--<name>.ogg (at most 25 s each), OUT/log.json (page, licence, files)
import urllib.request as U, urllib.parse as P, re, os, sys, subprocess, zipfile, json, html
O = sys.argv[1]; os.makedirs(O, exist_ok=True); H = {'User-Agent': 'SaltlineVideo/1.0 (https://github.com/Thanush77/game; credits kept) python-urllib'}; log = []; seen = set(); total = 0
def get(u, n=60_000_000): return U.urlopen(U.Request(u, headers=H), timeout=120).read(n)
def conv(src, tag, name):
    global total
    o = f"{O}/{tag}--{re.sub(r'[^A-Za-z0-9_-]', '_', name)[:60]}.ogg"
    if os.path.exists(o) or total >= 420: return 0
    r = subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', '25', '-i', src, '-ac', '1', '-ar', '48000', '-c:a', 'libopus', '-b:a', '96k', o]); ok = r.returncode == 0 and os.path.exists(o) and os.path.getsize(o) > 2000; total += ok; return int(ok)
AUD = ('.wav', '.ogg', '.mp3', '.flac', '.aif', '.aiff')
def oga(key, tag, pages=7):
    try: h = get('https://opengameart.org/art-search-advanced?' + P.urlencode({'keys': key, 'field_art_type_tid[]': 13, 'sort_by': 'count', 'sort_order': 'DESC', 'items_per_page': 24})).decode('utf8', 'ignore')
    except Exception as e: log.append(('oga search', key, str(e)[:160])); return
    slugs = []
    for s in re.findall(r'href="/content/([a-z0-9-]+)"', h):
        if s not in slugs: slugs.append(s)
    log.append(('oga search', key, slugs[:pages]))
    for n in slugs[:pages]:
        if n in seen: continue
        seen.add(n)
        try:
            h = get('https://opengameart.org/content/' + n).decode('utf8', 'ignore'); lic = re.findall(r'>(CC0|CC-BY[^<]*|GPL[^<]*|OGA-BY[^<]*|LGPL[^<]*)<', h)
            files = sorted(set(re.findall(r'https://opengameart\.org/sites/default/files/[^"\'<>\s]+\.(?:zip|7z|wav|ogg|mp3|flac)(?=["\'])', h)))
            if not lic or set(lic) != {'CC0'}: log.append(('oga skipped', n, sorted(set(lic)))); continue
            d = f'/tmp/o/{n}'; os.makedirs(d, exist_ok=True); k = 0
            for i, u in enumerate(files[:6]):
                ext = u.rsplit('.', 1)[1].lower(); f = d + f'/{i}.{ext}'; open(f, 'wb').write(get(u))
                if ext == 'zip':
                    try: zipfile.ZipFile(f).extractall(d + f'/z{i}')
                    except Exception: pass
                elif ext == '7z': subprocess.run(['7z', 'x', '-y', '-o' + d + f'/z{i}', f], stdout=subprocess.DEVNULL)
                else: k += conv(f, tag + '-' + n[:22], P.unquote(u.rsplit('/', 1)[1].rsplit('.', 1)[0]))
            for r_, _, F in os.walk(d):
                for x in sorted(F):
                    if x.lower().endswith(AUD) and r_ != d and k < 40: k += conv(os.path.join(r_, x), tag + '-' + n[:22], x.rsplit('.', 1)[0])
            log.append(('oga kept', n, 'CC0', 'https://opengameart.org/content/' + n, k))
        except Exception as e: log.append(('oga failed', n, str(e)[:160]))
def commons(q, tag, k=6):
    try:
        j = json.loads(get('https://commons.wikimedia.org/w/api.php?' + P.urlencode(dict(action='query', format='json', prop='imageinfo', iiprop='url|size|mime|extmetadata', generator='search', gsrsearch=q + ' filetype:audio', gsrnamespace=6, gsrlimit=20)))); n = 0
        for p in sorted(j.get('query', {}).get('pages', {}).values(), key=lambda p: p.get('index', 0)):
            ii = (p.get('imageinfo') or [None])[0]
            if not ii or n >= k or p['title'] in seen: continue
            em = ii.get('extmetadata', {}); lic = re.sub(r'<[^>]+>', '', em.get('LicenseShortName', {}).get('value', '')).strip()
            if not re.match(r'^(cc0|public domain|pd\b)', lic, re.I) or ii.get('size', 0) > 40_000_000: continue
            seen.add(p['title']); f = '/tmp/c_' + re.sub(r'[^A-Za-z0-9]', '_', p['title'])[:50]; open(f, 'wb').write(get(ii['url'])); ok = conv(f, tag, p['title'][5:].rsplit('.', 1)[0]); n += ok
            log.append(('commons kept' if ok else 'commons unreadable', p['title'], lic, html.unescape(re.sub(r'<[^>]+>', '', em.get('Artist', {}).get('value', '')))[:80], ii.get('descriptionurl')))
    except Exception as e: log.append(('commons failed', q, str(e)[:160]))
for key, tag in (('car engine', 'eng'), ('engine loop', 'eng'), ('racing car', 'eng'), ('car acceleration', 'eng'), ('tire screech', 'tyre'), ('whoosh', 'whoosh'), ('swoosh', 'whoosh'), ('riser', 'riser'), ('cinematic impact', 'boom'), ('boom', 'boom'), ('bass drop', 'boom'), ('pop', 'pop'), ('click', 'click'), ('wind', 'wind'), ('camera shutter', 'shutter'), ('stamp', 'stamp'), ('pencil', 'pen'), ('scissors', 'snip')): oga(key, tag)
for q, tag in (('car engine revving', 'ceng'), ('sports car acceleration', 'ceng'), ('car engine start rev', 'ceng'), ('car passing by', 'cpass'), ('racing car', 'ceng'), ('whoosh', 'cwhoosh'), ('ocean waves', 'csea')): commons(q, tag)
json.dump(log, open(O + '/log.json', 'w'), indent=0); print(json.dumps(log)[:6000]); print('files', total)
