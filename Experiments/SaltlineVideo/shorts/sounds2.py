# Small clean sounds for the Shorts (no music): interface clicks, swishes, soft impacts. Only CC0 packs: Kenney (kenney.nl, CC0) and CC0 packs on OpenGameArt.
# Everything as small ogg in OUT, with log.json saying where each pack came from and under which licence.
import urllib.request as U, re, os, sys, subprocess, zipfile, json
O = sys.argv[1]; os.makedirs(O, exist_ok=True); H = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36'}; log = []
def get(u): return U.urlopen(U.Request(u, headers=H), timeout=120).read()
def keep(tag, d):
    k = 0
    for r, _, F in os.walk(d):
        for x in sorted(F):
            if x.lower().endswith(('.wav', '.ogg', '.mp3', '.flac')) and k < 200:
                k += 1; subprocess.run(['ffmpeg', '-v', 'error', '-y', '-t', '8', '-i', os.path.join(r, x), '-ac', '1', '-ar', '48000', '-c:a', 'libopus', '-b:a', '96k', f"{O}/{tag}--{re.sub(r'[^A-Za-z0-9_-]', '_', x.rsplit('.', 1)[0])}.ogg"])
    return k
for n in ('interface-sounds', 'ui-audio', 'impact-sounds', 'sci-fi-sounds', 'digital-audio'):
    try:
        h = get(f'https://kenney.nl/assets/{n}').decode('utf8', 'ignore'); m = [x for x in re.findall(r'href="([^"]+\.zip)"', h)]; log.append(('kenney ' + n, m[:2], 'CC0 (Kenney)' if re.search(r'CC0|Creative Commons Zero', h) else 'licence line not found'))
        if not m: continue
        u = m[0] if m[0].startswith('http') else 'https://kenney.nl' + m[0]; d = f'/tmp/k/{n}'; os.makedirs(d, exist_ok=True); open(d + '/a.zip', 'wb').write(get(u)); zipfile.ZipFile(d + '/a.zip').extractall(d); log.append(('kenney ' + n, 'files kept', keep('k-' + n, d)))
    except Exception as e: log.append(('kenney ' + n, str(e)[:200]))
for n in ('51-ui-sound-effects-buttons-switches-and-clicks', '63-digital-sound-effects-lasers-phasers-space-etc', '100-cc0-sfx', '100-cc0-sfx-2', 'interface-sounds-starter-pack', 'ui-sound-effects-library'):
    try:
        h = get('https://opengameart.org/content/' + n).decode('utf8', 'ignore'); lic = re.findall(r'>(CC0|CC-BY[^<]*|GPL[^<]*|OGA-BY[^<]*)<', h)[:3]
        m = sorted(set(x for x in re.findall(r'https://opengameart\.org/sites/default/files/[^"\'<>\s]+\.(?:zip|7z)(?=["\'])', h))); log.append(('oga ' + n, m[:3], lic))
        if lic != ['CC0'] and set(lic) != {'CC0'}: continue
        d = f'/tmp/o/{n}'; os.makedirs(d, exist_ok=True)
        for i, u in enumerate(m[:2]):
            f = d + f'/{i}.' + u.rsplit('.', 1)[1]; open(f, 'wb').write(get(u))
            if f.endswith('.zip'): zipfile.ZipFile(f).extractall(d)
            else: subprocess.run(['7z', 'x', '-y', '-o' + d, f], stdout=subprocess.DEVNULL)
        log.append(('oga ' + n, 'files kept', keep('o-' + n[:16], d)))
    except Exception as e: log.append(('oga ' + n, str(e)[:200]))
json.dump(log, open(O + '/log.json', 'w'), indent=0); print(json.dumps(log, indent=0))
