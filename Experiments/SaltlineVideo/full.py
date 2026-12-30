# The full film after the trailer: 36 s to the end, cut to the voice. full.py [times...] for a look, without for the file p3.mp4
import part2 as P2, glob, json
from film import *
D=P2.D; T0=36.0; END=157.0
EX='/home/claude/w/ex/f/'; TE='/home/claude/w/ng/film/'
class Seq:
    def __init__(s,pat,n): s.f=sorted(glob.glob(pat)); s.k=-1; s.im=None; s.n=n; s.d={int(x[-8:-4]):x for x in s.f}
    def at(s,k):
        k=max(0,min(k,s.n-1))
        while k not in s.d and k>0: k-=1
        if k!=s.k: s.im=cv2.imread(s.d[k]); s.k=k
        return s.im
def full(im): return cv2.resize(im,(W,H),interpolation=cv2.INTER_LANCZOS4)
def wide(im): b=np.zeros((H,W,3),np.uint8); b[138:942]=cv2.resize(im,(W,804),interpolation=cv2.INTER_LANCZOS4); return b
# clip, from, to, zoom
CL=[('t1',36,40.6,1.0,1.05),('t9',40.6,45.1,1.0,1.05),('t2',45.1,49.6,1.0,1.07),('t5',102.2,106.4,1.0,1.06),('t6',106.4,110.6,1.16,1.24),('t7',110.6,113.6,1.0,1.05),('t8',143.0,147.9,1.0,1.10)]
XS=[('X1',49.6,53.3,111),('X2',53.3,57.7,132),('X3',57.7,65.9,246),('X4',93.2,102.2,270)]
O='ABCDFEG'; LN=dict(A=3.4,B=2.6,C=2.4,D=2.4,E=3.2,F=1.8,G=2.4); TS=[]; t=113.6
for s in O: TS.append((s,t,t+LN[s],int(LN[s]*30))); t+=LN[s]
TEND=t
VO=[('a1',36.5,'That was an iPhone 17 Pro Max.'),('a2',39.6,'No cloud. No rented GPU.'),('a3',42.2,'Everything you just saw ran on this phone.'),('b1',45.4,"It's a beast. But here's the thing..."),('b2',47.7,'the game barely uses it.'),
('c1',50.0,'Every big game on your phone ends the same way.'),('c2',53.7,'It burns.'),('c3',55.0,'It stutters.'),('c4',56.4,'It gives up.'),('m1',58.0,'So we changed the rules.'),('m2',60.2,'The heavy work is ready before you press play.'),('m3',63.7,'Your phone just plays.'),
('d1',66.2,"Don't believe me? Good."),('d1b',68.0,'Same phone. Same road.'),('d2',70.2,D['line_off']),('d3',74.2,'Now, HALLOW.'),('d4',75.5,'Under a quarter.'),('e1',78.7,'And not for ten seconds.'),('e2',81.1,'For twenty minutes.'),('f1',87.5,'About 120 frames a second.'),('f2',90.6,'And the phone cooled down while it ran.'),
('s1',93.5,'Next, we fix storage.'),('s2',95.7,'Big games eat your phone. Ours will live in your own private space and flow in as you play.'),('g1',102.6,'This is HALLOW.'),('g2',104.4,'Not just a game. A whole console, built entirely in software, made for your iPhone.'),
('h1',110.9,'And that road? It was only the beginning.'),('h2',113.9,"This is what we're building next. For the iPhone."),('n2',132.7,None),('n0',135.9,None),('n1',137.5,None),('i1',143.4,'Older iPhones are next, too.'),('j1',146.0,'So how does it really work?'),('k2',148.4,None)]
DUR={r['line']:r['sec'] for r in json.load(open('/home/claude/w/voice/k3/takes.json')) if r['voice']=='deep'}
def sub(t):
    fo=font('InterDisplay-SemiBold',48); im=Image.new('RGBA',(W,H)); ls=[t]
    if ImageDraw.Draw(im).textlength(t,font=fo)>1450: w=t.split(' '); k=min(range(1,len(w)),key=lambda k:abs(len(' '.join(w[:k]))-len(' '.join(w[k:])))); ls=[' '.join(w[:k]),' '.join(w[k:])]
    return words(ls,'InterDisplay-SemiBold',48)
def small(t,s=27,c=(205,212,222),w='Inter-Medium'): return words([t],w,s,c,shadow=False)
if __name__=='__main__' or True:
    SU=[]
    for k,(l,a,x) in enumerate(VO):
        if x: nx=VO[k+1][1] if k+1<len(VO) else END; SU.append((a-.08,min(a+DUR[l]+.45,nx-.10),sub(x)))
C17=words(['Captured on iPhone 17 Pro Max'],'Inter-Medium',26,(225,230,236)); BR=words(['Ready before you press play.'],'InterDisplay-Bold',84)
TM=small('NEXT GAME  ·  COMING SOON  ·  CINEMATIC, IN DEVELOPMENT',24,(200,205,214)); PS1=words(['PROJECT'],'InterDisplay-Medium',44,(170,176,190),track=26,shadow=False); PS2=words(['SHADOWFALL'],'InterDisplay-Black',168,track=10,shadow=False); PS3=words(['Coming to HALLOW'],'InterDisplay-SemiBold',52,(150,130,255),shadow=False)
TG=words(['Our target on iPhone'],'InterDisplay-SemiBold',46,(170,176,190),shadow=False); LG=words(['HALLOW'],'InterDisplay-Bold',190,track=34,shadow=False); P3=words(["That's part 2."],'InterDisplay-SemiBold',84,shadow=False)
CR=words(['Next game scene made with free 3D models by BlakkMato, assetfactory, lauwersmathias, shedmon, bumstrum, akselmot,','jamie3d, herobrine_son, manoeldarochadeoliveira (Sketchfab, CC BY 4.0, changed), Car Concept (Khronos Group, CC BY 4.0) and Poly Haven (CC0).','Voice: computer voice (Kokoro). Music and sounds: our own.'],'Inter-Medium',25,(150,156,168),shadow=False,gap=1.6)
def map2(t):        # part2's own clock for its proof pictures
    if t<70.0: return 56+(t-65.9)*3.0/4.1
    if t<74.0: return 59+(t-70.0)*3.0/4.0
    if t<78.2: return 62+(t-74.0)*6.0/4.2
    if t<87.2: return 68+(t-78.2)*10/9.0
    return 78+(t-87.2)*5/6.0
def at(t,cl={}):
    f=None
    if 65.9<=t<93.2:
        q=map2(t); f=split2(t,q,cl) if t<78.2 else P2.graph(q) if t<87.2 else P2.result(q)
    for n,a,b,z0,z1 in CL:
        if a<=t<b:
            if n not in cl: cl.clear(); cl[n]=Clip(n)
            u=(t-a)/(b-a); c=cl[n]; f=grade(frame(c.at(min(int(round((t-a)*FPS)),c.n-1)),z0+(z1-z0)*u,.95 if n=='t6' else .5,.6 if n=='t6' else .5),1.0,1-.5*ease((t-143)/5) if n=='t8' else 1.0)
            if n=='t1': f=over(f,C17,60,ease((t-36.6)/.4)*(1-ease((t-40.1)/.4)))
    for n,a,b,k in XS:
        if a<=t<b:
            if n not in cl: cl.clear(); cl[n]=Seq(EX+n+'_*.jpg',k)
            f=full(cl[n].at(int((t-a)*30+1e-6)))
            if n=='X4': 
                k1=ease((t-93.7)/.4)*(1-ease((t-95.9)/.5)); pc=np.clip((t-93.5)/1.0,0,1)
                if k1>0: bar(f,90,150,440,pc,(255,90,60),k1); P2.text(f,90,84,'Phone storage','InterDisplay-SemiBold',40,k=k1); P2.text(f,530,84,'FULL' if pc>=1 else '','InterDisplay-Bold',40,(255,110,80),k1,right=True)
                k2=ease((t-99.3)/.4); 
                if k2>0: P2.text(f,1330,112,'Your own private space','InterDisplay-SemiBold',40,(150,200,255),k2,mid=True)
            if n=='X1': k1=ease((t-50.2)/.4); bar(f,200,150,520,.25+.75*ease((t-50.2)/2.8),(255,int(200-140*ease((t-50.2)/2.6)),50),k1); P2.text(f,200,84,'Chip heat','InterDisplay-SemiBold',40,k=k1)
            if n=='X3':
                k1=ease((t-63.5)/.4)
                if k1>0: bar(f,200,150,520,.22,(92,200,255),k1); P2.text(f,200,84,'Chip power used','InterDisplay-SemiBold',40,k=k1)
            if t-a<.12 and n!='X2': f=(f*ease((t-a)/.12+.15)).astype(np.uint8)
    for n,a,b,k in TS:
        if a<=t<b:
            if n not in cl: cl.clear(); cl[n]=Seq(TE+n+'_*.jpg',k)
            f=wide(cl[n].at(int((t-a)*30+1e-6))); f=over(f,TM,58,ease((t-114.2)/.5))
            if n in 'DFG' and t-a<.07: f[138:942]=np.clip(f[138:942].astype(np.float32)+60*(1-(t-a)/.07),0,255).astype(np.uint8)
            if n=='A': f=(f*ease((t-a)/.5)).astype(np.uint8)
    if f is None:
        f=np.zeros((H,W,3),np.uint8)
        if TEND<=t<143.0:
            k=ease((t-132.4)/.10)*(1-ease((t-135.5)/.35)); f=over(f,PS1,356,k); f=over(f,PS2,412,k); f=over(f,PS3,660,ease((t-133.7)/.4)*(1-ease((t-135.5)/.35)))
            o=1-ease((t-142.6)/.35); f=over(f,TG,250,ease((t-135.9)/.35)*o)
            for a,x,b1,b2 in((137.5,560,'120','frames per second'),(139.6,1360,'< 25 %',"of the chip's full power")): k=ease((t-a)/.3)*o; P2.text(f,x,410,b1,'InterDisplay-Bold',150,(255,255,255),k,mid=True); P2.text(f,x,620,b2,'Inter-Medium',36,(190,198,210),k,mid=True)
            f=over(f,small('A goal, not a result yet.',34,(150,156,168)),800,ease((t-141.2)/.35)*o)
        f=over(f,P3,480,ease((t-148.3)/.3)*(1-ease((t-150.0)/.3)))
        f=over(f,LG,430,ease((t-150.5)/.3)*(1-ease((t-153.0)/.4))); f=over(f,CR,460,ease((t-153.5)/.3)*(1-ease((t-156.5)/.4)))
    for a,b,g in SU:
        if a<=t<b: f=over(f,g,1010-g.shape[0] if not 113.6<=t<TEND else 1048-g.shape[0],ease((t-a)/.12)*(1-ease((t-b+.12)/.12)))
    if t<36.4: f=(f*ease((t-36)/.4)).astype(np.uint8)
    return f
def bar(f,x,y,w,v,c,k):
    if k<=0: return
    P2.box(f,x,y,x+w,y+16,(70,76,88),.75*k); P2.box(f,x,y,x+max(4,int(w*v)),y+16,c,k)
def split2(t,q,cl):
    # the two drives run in real time, whatever part2's clock says
    for n in('off','on'):
        if n not in cl: cl[n]=Clip(n)
    class S:            # the same frame number for both
        def __init__(s,c): s.c=c
        def at(s,k): return s.c.at(int(round((t-65.9)*FPS)))
    return P2.split(q,{n:S(cl[n]) for n in('off','on')})
if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='part':
        o=Out(sys.argv[2])
        for k in range(int(round(float(sys.argv[3])*FPS)),int(round(float(sys.argv[4])*FPS))): o.put(at(k/FPS))
        o.end()
    elif len(sys.argv)>1:
        r=[cv2.resize(at(float(x)),(640,360),interpolation=cv2.INTER_AREA) for x in sys.argv[1:]]; r+=[r[0]*0]*(-len(r)%4); cv2.imwrite('/tmp/full.jpg',np.vstack([np.hstack(r[k:k+4]) for k in range(0,len(r),4)]))
    else:
        pass
