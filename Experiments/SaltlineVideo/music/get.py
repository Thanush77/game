# Music that may be used under the film: Scott Buckley's library (CC BY 4.0, named in the film and under it). Each piece as a small ogg in OUT, with what its page says.
import urllib.request as U, re, os, sys, subprocess, json
O = sys.argv[1]; os.makedirs(O, exist_ok=True); H = {'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36'}; log = []
def get(u): return U.urlopen(U.Request(u, headers=H), timeout=120).read()
for n in ('emergent', 'resonance', 'red', 'nightfall', 'simulacra', 'neon', 'pursuit', 'escape-velocity', 'electric-dreams', 'icarus-2019', 'ascension', 'helios'):
    try:
        h = get(f'https://www.scottbuckley.com.au/library/{n}/').decode('utf8', 'ignore'); m = re.findall(r'href="([^"]+\.mp3[^"]*)"', h) + re.findall(r'src="([^"]+\.mp3[^"]*)"', h)
        log.append((n, m[:3], re.findall(r'CC-?BY[^<]{0,60}', h)[:1], re.findall(r'<title>([^<]*)</title>', h)[:1]))
        if m: open('/tmp/x.mp3', 'wb').write(get(m[0].replace('&amp;', '&'))); subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', '/tmp/x.mp3', '-c:a', 'libopus', '-b:a', '160k', f'{O}/music-{n}.ogg'], check=True)
    except Exception as e: log.append((n, str(e)[:200]))
json.dump(log, open(O + '/log.json', 'w'), indent=0); print(json.dumps(log, indent=0))
