# Real music and sounds that may be used: Scott Buckley (CC BY 4.0, named in the video) and OpenGameArt packs (CC0). Everything as small m4a/ogg in OUT, with a picture of each piece's loudness
import urllib.request as U,re,os,sys,subprocess,zipfile,io,json
O=sys.argv[1]; os.makedirs(O,exist_ok=True); H={'User-Agent':'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36'}; log=[]
def get(u): return U.urlopen(U.Request(u,headers=H),timeout=120).read()
for n in():
    for u in(f'https://www.scottbuckley.com.au/library/{n}/',):
        try:
            h=get(u).decode('utf8','ignore'); m=[x for x in re.findall(r'href="([^"]+\.mp3[^"]*)"',h)]+re.findall(r'src="([^"]+\.mp3[^"]*)"',h); log.append((n,m[:4],re.findall(r'CC-?BY[^<]{0,40}',h)[:1]))
            if m: open('/tmp/x.mp3','wb').write(get(m[0].replace('&amp;','&'))); subprocess.run(['ffmpeg','-v','error','-y','-i','/tmp/x.mp3','-c:a','libopus','-b:a','160k',f'{O}/music-{n}.ogg'],check=True); subprocess.run(['ffmpeg','-v','error','-y','-i','/tmp/x.mp3','-lavfi','showwavespic=s=1400x160:split_channels=0:colors=white',f'{O}/wave-{n}.png'])
        except Exception as e: log.append((n,str(e)[:200]))
for n in('80-cc0-creture-sfx-2','80-cc0-creature-sfx','80-cc0-rpg-sfx','rpg-sound-pack','swishes-sound-pack','20-sword-sound-effects-attacks-and-clashes','battle-sound-effects','cinematic-hits','100-cc0-metal-and-wood-sfx','big-explosion','dark-ambiences'):
    try:
        h=get('https://opengameart.org/content/'+n).decode('utf8','ignore'); lic=re.findall(r'>(CC0|CC-BY[^<]*|GPL[^<]*|OGA-BY[^<]*)<',h)[:3]; m=sorted(set(x for x in re.findall(r'https://opengameart\.org/sites/default/files/[^"\'<>\s]+\.(?:zip|7z|ogg|wav|mp3|flac)(?=["\'])',h) if '/styles/' not in x and 'preview' not in x and 'prev.' not in x)); log.append((n,m[:6],lic))
        if 'CC0' not in lic: continue
        for u in m[:3]:
            try: b=get(u)
            except Exception as e: log.append((u,str(e))); continue
            d=f'/tmp/s/{n}'; os.makedirs(d,exist_ok=True); f=d+'/'+os.path.basename(u); open(f,'wb').write(b)
            if f.endswith('.zip'): zipfile.ZipFile(f).extractall(d)
            elif f.endswith('.7z'): subprocess.run(['7z','x','-y','-o'+d,f],stdout=subprocess.DEVNULL)
        k=0
        for r,_,F in os.walk(f'/tmp/s/{n}'):
            for x in sorted(F):
                if x.lower().endswith(('.wav','.ogg','.mp3','.flac')) and k<130: k+=1; subprocess.run(['ffmpeg','-v','error','-y','-t','14','-i',os.path.join(r,x),'-ac','1','-ar','48000','-c:a','libopus','-b:a','80k',f"{O}/sfx-{n[:14]}-{re.sub(r'[^A-Za-z0-9_-]','_',x.rsplit('.',1)[0])}.ogg"])
    except Exception as e: log.append((n,str(e)[:200]))
json.dump(log,open(O+'/log.json','w'),indent=0); print(json.dumps(log,indent=0))
