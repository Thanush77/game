# Real photos for the paper-look Short, found on Wikimedia Commons with an open licence, and each one cut out by a background-removal model.
#   python fetch.py WANT.json OUT   ->  OUT/<name>_<n>.jpg (the photo), OUT/<name>_<n>.png (cut out), OUT/credits.json, OUT/sheet_<name>.jpg (to look at, on red)
import json, os, re, sys, html, io, urllib.request, urllib.parse
from PIL import Image
UA = {'User-Agent': 'SaltlineVideo/1.0 (https://github.com/Thanush77/game; photo credits kept) python-urllib'}; API = 'https://commons.wikimedia.org/w/api.php?'
WANT = json.load(open(sys.argv[1])); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True); K = 4
OK = re.compile(r'^(cc0|public domain|pd\b|cc by(-sa)? [0-9.]+)', re.I)
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90).read()
def info(**q): j = json.loads(get(API + urllib.parse.urlencode(dict(action='query', format='json', prop='imageinfo', iiprop='url|size|mime|extmetadata', iiurlwidth=2200, **q)))); return list(j.get('query', {}).get('pages', {}).values())
def plain(s): return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s or ''))).strip()[:160]
credits = []; seen = set()
for name, qs in WANT.items():
    n = 0
    for q in qs:
        try: pages = info(titles=q) if q.startswith('File:') else sorted(info(generator='search', gsrsearch=q + ' filetype:bitmap', gsrnamespace=6, gsrlimit=12), key=lambda p: p.get('index', 0))
        except Exception as e: print('search failed', q, e); continue
        for p in pages:
            if n >= K: break
            ii = (p.get('imageinfo') or [None])[0]
            if not ii or p['title'] in seen: continue
            em = ii.get('extmetadata', {}); lic = plain(em.get('LicenseShortName', {}).get('value', ''))
            if not OK.match(lic) or max(ii['width'], ii['height']) < 1500 or ii['mime'] not in ('image/jpeg', 'image/png'): continue
            try: im = Image.open(io.BytesIO(get(ii.get('thumburl') or ii['url']))).convert('RGB')
            except Exception as e: print('download failed', p['title'], e); continue
            seen.add(p['title']); f = f'{name}_{n}'; im.save(f'{OUT}/{f}.jpg', quality=92); n += 1
            credits.append(dict(file=f, title=p['title'], author=plain(em.get('Artist', {}).get('value', '')), licence=lic, link=ii['descriptionurl'], size=[ii['width'], ii['height']])); print(f, lic, '|', p['title'])
json.dump(credits, open(OUT + '/credits.json', 'w'), indent=1)
from rembg import remove, new_session
S = new_session('isnet-general-use')
for name in WANT:
    row = []
    for c in [c for c in credits if c['file'].startswith(name + '_')]:
        im = Image.open(f"{OUT}/{c['file']}.jpg"); cut = remove(im, session=S); cut.save(f"{OUT}/{c['file']}.png")
        a = im.copy(); a.thumbnail((420, 420)); b = Image.new('RGB', cut.size, (160, 36, 40)); b.paste(cut, mask=cut.split()[3]); b.thumbnail((420, 420)); t = Image.new('RGB', (860, 430), (40, 40, 40)); t.paste(a, (5, 5)); t.paste(b, (435, 5)); row.append(t)
    if row: sh = Image.new('RGB', (860 * len(row), 430)); [sh.paste(t, (860 * i, 0)) for i, t in enumerate(row)]; sh.save(f'{OUT}/sheet_{name}.jpg', quality=85)
