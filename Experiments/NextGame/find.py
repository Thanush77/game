# Looks through Objaverse's list (Sketchfab models under Creative Commons) for animated fighters and beasts whose makers allow use with credit, and draws sheets of them
import json,gzip,urllib.request as U,re,os,io,concurrent.futures as F
from PIL import Image,ImageDraw
B='https://huggingface.co/datasets/allenai/objaverse/resolve/main/'; O=os.path.expanduser('~/out'); os.makedirs(O,exist_ok=True)
def get(u):
    for k in range(4):
        try: return U.urlopen(U.Request(u,headers={'User-Agent':'Mozilla/5.0'}),timeout=90).read()
        except Exception as e: err=e
    raise err
paths=json.loads(gzip.decompress(get(B+'object-paths.json.gz')))
G={'man':r'\b(man|male|guy|muscular|bodybuilder|handsome|detective|boxer|fighter|hero|soldier|agent|human|cop|biker|athlete|model man)\b','horror':r'horror|monster|creature|zombie|mutant|demon|scary|creepy|ghoul|alien|undead|abomination|parasite|flesh','city':r'\b(city|street|alley|downtown|cyberpunk|tokyo|new york|skyscraper|building|avenue|neon|urban|subway)\b'}
BAD=r'dark ?souls|elden|witcher|skyrim|warcraft|wow|league|dota|overwatch|zelda|link|mario|pokemon|star ?wars|marvel|dc|batman|game of thrones|got|drogon|toothless|night fury|godzilla|kong|monster hunter|bloodborne|sekiro|god of war|kratos|wukong|genshin|final fantasy|diablo|assassin.?s creed|for honor|fortnite|minecraft|roblox|lego|disney|naruto|berserk|guts|dragon ball|smaug|alduin|yugioh|yu-gi|digimon|spyro|how to train|lord of the rings|lotr|balrog|sauron|hobbit|harry potter|undertale|fnaf|halo|doom|destiny|clash|smite|paladins|mortal kombat|street fighter|tekken|soul ?calibur|rip|ripped|extracted|fan ?art|jojo|transformers|gundam|shadow of the colossus|ark|mu online|lineage|metin|dungeons|d&d|dnd'
R={g:[] for g in G}
def shard(k):
    d=json.loads(gzip.decompress(get(B+f'metadata/000-{k:03d}.json.gz'))); r=[]
    for u,a in d.items():
        if a.get('license') not in('by','cc0'): continue
        s=(a['name']+' '+' '.join(t['name'] for t in a.get('tags',[]))).lower(); full=s+' '+(a.get('description') or '').lower()
        for g,p in G.items():
            if g=='horror' and not a.get('animationCount'): continue
            if g=='man' and (a['faceCount']<4000 or re.search(r'cartoon|anime|low ?poly|stylized|chibi|statue|bust|robot|skeleton|sculpt|toon|skull|anatomy|ancient|woman|female|girl',s)): continue
            if g=='city' and a['faceCount']<15000: continue
            if re.search(p,a['name'].lower() if g!='horror' else s) and not re.search(r'\b('+BAD+r')\b',full): r.append((g,dict(uid=u,name=a['name'],by=a['user']['username'],lic=a['license'],likes=a['likeCount'],faces=a['faceCount'],anims=a.get('animationCount'),url=a.get('viewerUrl'),path=paths.get(u),desc=(a.get('description') or '')[:300],thumb=min(a['thumbnails']['images'],key=lambda i:abs(i['width']-420))['url']))); break
    return r
with F.ThreadPoolExecutor(8) as ex:
    for r in ex.map(shard,range(160)):
        for g,x in r: R[g].append(x)
for g in R:
    R[g]=sorted(R[g],key=lambda x:-x['likes'])[:144]; print(g,len(R[g]))
    def th(x):
        try: return Image.open(io.BytesIO(get(x['thumb']))).convert('RGB').resize((300,170))
        except Exception: return Image.new('RGB',(300,170))
    with F.ThreadPoolExecutor(12) as ex: T=list(ex.map(th,R[g]))
    for p in range(0,len(T),48):
        im=Image.new('RGB',(8*300,6*195),(20,20,20)); d=ImageDraw.Draw(im)
        for k,t in enumerate(T[p:p+48]): x=k%8*300; y=k//8*195; im.paste(t,(x,y)); q=R[g][p+k]; d.text((x+4,y+172),f"{p+k} {q['name'][:26]} a{q['anims']} {q['faces']//1000}k",fill=(255,255,255))
        im.save(f'{O}/{g}{p//48}.jpg',quality=82)
json.dump(R,open(f'{O}/found.json','w'),indent=0)
