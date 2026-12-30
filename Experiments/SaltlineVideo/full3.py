# The film after the trailer, second cut: faster, no slides. full3.py part OUT A B | times...
import part2 as P2, glob, json
from film import *
EX='/home/claude/w/ex/f/'; TE='/home/claude/w/ng/film/'; VX='/home/claude/w/voice/pick.json'
DUR=json.load(open(VX)) if os.path.exists(VX) else {}
class Seq:
    def __init__(s,pat,n,sp=1.0): s.f=sorted(glob.glob(pat)); s.k=-1; s.im=None; s.n=n; s.sp=sp; s.d={int(x[-8:-4]):x for x in s.f}
    def at(s,k):
        k=max(0,min(k,s.n-1))
        while k not in s.d and k>0: k-=1
        if k not in s.d: k=min(s.d)
        if k!=s.k: s.im=cv2.imread(s.d[k]); s.k=k
        return s.im
full=lambda im:cv2.resize(im,(W,H),interpolation=cv2.INTER_LANCZOS4)
def wide(im,z=1.0,dx=0,dy=0):
    h,w=im.shape[:2]; s=W/w*z; M=np.float32([[s,0,W/2-w/2*s+dx],[0,s,402-h/2*s+dy]]); b=np.zeros((H,W,3),np.uint8); b[138:942]=cv2.warpAffine(im,M,(W,804),flags=cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE); return b
# scenes in order: name, seconds, speed (picture seconds a film second)
ORD=[('X9',5.0,.915),('t5',1.5,0),('t6',1.3,0),('t7',1.4,0),('X1',3.6,1.02),('X2',4.3,1.02),('lights',1.7,0),('X3',8.0,1.02),('t9',3.7,0),('X5',7.2,1),('X6',7.2,.888),('X4',7.6,1.18),('t1',4.6,0),('X13',4.75,.965),('turn',2.9,0),('X10',6.0,1),('X11',5.5,1),('X7',4.4,.9),('t8',2.9,0),('X12',8.2,1),('t2',2.6,0),('end',8.6,0)]
FRN=dict(X1=111,X2=132,X3=246,X4=270,X5=216,X6=192,X7=120,X8=222,X9=138,X10=180,X11=165,X13=138,X12=246)
CL=('lights','turn','t1','t2','t5','t6','t7','t8','t9'); SC=[];t=36.0; AT={'pre':0.0}
for n,d,sp in ORD: SC.append((n,t,t+d,sp)); AT[n]=t; t+=d
END=t
# voice: line, scene, seconds into it, words on the picture, word to colour
VO=[('q0','pre',.35,None,None),('a1','X9',.8,'EVERYTHING YOU JUST SAW RAN ON AN IPHONE','IPHONE'),('q1','X9',3.75,'SOUNDS FAKE, RIGHT?','FAKE,'),('a2','t5',.15,'NO CLOUD. NO RENTED GPU.',None),('a3','t7',-.35,'AND THE PHONE BARELY NOTICED','BARELY'),('c1','X1',.4,'EVERY BIG GAME DOES THIS TO YOUR PHONE',None),('c2','X2',.35,'IT BURNS.','BURNS.'),('c3','X2',1.6,'IT STUTTERS.','STUTTERS.'),('c4','X2',2.95,'IT GIVES UP.','UP.'),
('m1','lights',.1,'SO WE CHANGED THE RULES','RULES'),('q2','X3',.15,'WHAT IF YOUR PHONE NEVER DID THE HARD WORK?','NEVER'),('m2','X3',3.0,'READY BEFORE YOU PRESS PLAY','READY'),('m3','X3',5.9,'YOUR PHONE JUST PLAYS','PLAYS'),('p1','t9',.2,"HERE'S THE PROOF: SALTLINE",'SALTLINE'),('d1','X5',.0,'SAME PHONE. SAME ROAD.',None),('d2','X5',1.75,None,None),('d3','X5',4.45,None,None),('e1','X6',.35,'20 MINUTES STRAIGHT','20'),('e2','X6',2.3,'ABOUT 120 FRAMES, EVERY SECOND','120'),('f4','X6',5.0,'AND IT STAYED COOL','COOL'),
('s1','X4',.2,'AND STORAGE?',None),('s2','X4',1.6,'YOUR GAMES WILL LIVE IN YOUR OWN PRIVATE SPACE AND FLOW IN AS YOU PLAY','PRIVATE'),('q3','t1',.05,'BUT HERE\'S THE CRAZY PART','CRAZY'),('q4','t1',1.75,'WHAT IF I TOLD YOU: YOU DON\'T NEED A CONSOLE?','CONSOLE?'),('b1','X13',.15,'NO CONSOLE. NO PC. NO CLOUD.',None),('b2','X13',2.95,'JUST THE CHIP IN YOUR POCKET','POCKET'),('w2','turn',.5,'GAMES THIS BIG WERE NEVER MADE FOR A PHONE',None),('w3','X10',.15,'UNTIL NOW.','NOW.'),('w1','X11',2.5,'A WHOLE WORLD, INSIDE YOUR PHONE','WORLD,'),('g1','X7',.25,None,None),('g2','X7',1.8,'A WHOLE CONSOLE. MADE OF SOFTWARE. FOR YOUR IPHONE.','SOFTWARE.'),('h2','t8',.75,'AND SALTLINE IS ONLY THE FIRST','FIRST'),('n3','X12',.12,'NEXT: THE BIG ONES','BIG'),('n4','X12',2.25,'A GIANT OPEN WORLD','OPEN'),('n5','X12',4.25,'AN EPIC ACTION ADVENTURE','EPIC'),('n8','X12',6.15,'BUILT FOR THE PHONE IN YOUR HAND','PHONE'),('j1','t2',.4,'SO HOW DOES IT REALLY WORK?',None),('k2','end',.45,None,None),('z1','end',2.75,None,None)]
VT=[(l,AT[s]+o,w,c) for l,s,o,w,c in VO]
if __name__=='__main__' and len(sys.argv)>1 and sys.argv[1]=='times': print(json.dumps(dict(end=END,at=AT,vo=[(l,round(a,2)) for l,a,_,_ in VT]))); sys.exit()
def cap(t,c):
    sz=58; fo=font('InterDisplay-Black',sz); d=ImageDraw.Draw(Image.new('RGBA',(8,8))); ws=t.split(' '); ls=[ws]
    if d.textlength(t,font=fo)>1500: k=min(range(1,len(ws)),key=lambda k:abs(d.textlength(' '.join(ws[:k]),font=fo)-d.textlength(' '.join(ws[k:]),font=fo))); ls=[ws[:k],ws[k:]]
    im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im); y=6; sp=d.textlength(' ',font=fo)
    for l in ls:
        x=(W-d.textlength(' '.join(l),font=fo))/2
        for w in l: d.text((x,y),w,font=fo,fill=(255,205,70) if c and w==c else (255,255,255)); x+=d.textlength(w,font=fo)+sp
        y+=int(sz*1.18)
    a=np.array(im)[:y+18]; al=cv2.GaussianBlur(a[...,3],(0,0),9).astype(np.float32); al2=np.clip(al*1.9,0,205); A=a[...,3].astype(np.float32); o=np.maximum(A,al2); rgb=a[...,:3].astype(np.float32)*(A/np.maximum(o,1))[...,None]; return np.dstack([rgb,o]).astype(np.uint8)
CP=[]
for k,(l,a,w,c) in enumerate(VT):
    if w: nx=VT[k+1][1] if k+1<len(VT) else END; CP.append((a-.05,min(a+DUR.get(l,2.0)+.35,nx-.06),cap(w,c)))
FE=[(n,a,b,k,t) for n,k,t in(('X3','1','READY BEFORE YOU PLAY'),('X5','2','UNDER A QUARTER OF THE CHIP'),('X6','3','SMOOTH AND COOL'),('X4','4','YOUR OWN PRIVATE SPACE  ·  COMING'),('X13','5','NO EXTRA HARDWARE')) for q,a,b,_ in SC if q==n]
def tag(k,t):          # the feature's number and name, upper left
    im=Image.new('RGBA',(W,H),(0,0,0,0)); d=ImageDraw.Draw(im); f1,f2,f3=font('InterDisplay-Black',104),font('InterDisplay-Bold',40),font('InterDisplay-SemiBold',24); d.text((0,0),k,font=f1,fill=(90,175,255)); x=d.textlength(k,font=f1)+26; d.rectangle((x,20,x+4,110),fill=(90,175,255)); d.text((x+26,18),'HALLOW',font=f3,fill=(150,175,215),spacing=2); d.text((x+26,52),t,font=f2,fill=(255,255,255)); a=np.pad(np.array(im)[:130],((40,40),(0,0),(0,0))); a=np.roll(a,40,1); al=np.clip(cv2.GaussianBlur(a[...,3],(0,0),16).astype(np.float32)*2.2,0,215); A=a[...,3].astype(np.float32); o=np.maximum(A,al); return np.dstack([a[...,:3].astype(np.float32)*(A/np.maximum(o,1))[...,None],o]).astype(np.uint8)
TG=[(a+.15,min(b-.1,a+2.9),tag(k,t)) for n,a,b,k,t in FE]; NX=words(['C O M I N G   T O   H A L L O W'],'InterDisplay-SemiBold',34,(190,215,255)); REC=[words([x],'InterDisplay-SemiBold',34) for x in('Recorded on an iPhone 17 Pro Max','Measured on an iPhone 17 Pro Max. Heat level: normal, all 20 minutes')]; P3=words(['PART 2'],'InterDisplay-Black',150,shadow=False); LG=words(['HALLOW'],'InterDisplay-Bold',150,track=30,shadow=False)
CR=words(json.load(open('credits.json')) if os.path.exists('credits.json') else ['credits'],'Inter-Medium',23,(150,156,168),shadow=False,gap=1.55)
def punch(a,g,t,t0,y):       # the words land: a little big, then still
    u=min(1,(t-t0)/.13); z=1+.10*(1-u)**2
    if z>1.002: M=np.float32([[z,0,W/2*(1-z)],[0,z,g.shape[0]/2*(1-z)]]); g=cv2.warpAffine(g,M,(W,g.shape[0]))
    return over(a,g,y,ease(u*1.4))
def at(t,cl={}):
    n,a,b,sp=next((x for x in SC if x[1]<=t<x[2]),SC[-1]); q=t-a; f=np.zeros((H,W,3),np.uint8)
    if n not in cl: cl.clear(); cl[n]=Clip(n) if n in CL else Seq(EX+n+'_*.jpg',FRN[n]) if n in FRN else None
    c=cl[n]
    if n in CL: u=q/(b-a); f=grade(frame(c.at(min(int(round(q*FPS))+(110 if n=='turn' else 40),c.n-1)),1.02+.10*u,.95 if n=='t6' else .5,.6 if n=='t6' else .5),1.0,.62 if n=='t2' else 1.0)
    elif n in FRN:
        im=c.at(int(q*sp*30+1e-6))
        if 0:
            f=wide(im); f=over(f,TM,58,1.0 if t>AT['A']+.8 else ease((t-AT['A']-.3)/.4))
            if n in 'DFEG' and q<.06: f[138:942]=np.clip(f[138:942].astype(np.float32)+90*(1-q/.06),0,255).astype(np.uint8)
            if n=='A': f=(f*ease(q/.35)).astype(np.uint8)
        else:
            f=full(im)
            if n=='X11': g=f.astype(np.float32); b=cv2.GaussianBlur(cv2.resize(np.maximum(0,g-150),(480,270),interpolation=cv2.INTER_AREA),(0,0),9); f=np.clip(g+cv2.resize(b,(W,H))*.42,0,255).astype(np.uint8)
            if n=='X12': f=over(f,NX,64,ease((q-.5)/.4)*.95)
            if n=='X6': f=over(f,REC[1],1018,ease((q-5.0)/.3)*.85)
            if n=='X4' and q>6.0: P2.text(f,1330,104,'Your own private space','InterDisplay-SemiBold',40,(150,200,255),ease((q-6.0)/.3),mid=True)
    elif n=='end': f=over(f,P3,440,ease((q-.40)/.12)*(1-ease((q-1.9)/.25))); f=over(f,LG,330,ease((q-2.3)/.25)*(1-ease((q-8.2)/.35))); f=over(f,CR,600,ease((q-2.6)/.3)*(1-ease((q-8.2)/.35)))
    if n in('t5','t6','t7','t9','t1','lights','turn') and q<.05: f=np.clip(f.astype(np.float32)+70*(1-q/.05),0,255).astype(np.uint8)
    if n=='t9': f=over(f,REC[0],1012,ease((q-.3)/.25)*.9)
    for a_,b_,g in TG:
        if a_<=t<b_: k=ease((t-a_)/.22)*(1-ease((t-b_+.2)/.2)); f=over(f,g[:,:W-60],36,k,int(60-50*(1-ease((t-a_)/.3))))
    for a_,b_,g in CP:
        if a_<=t<b_: f=punch(f,g,t,a_,(1000-g.shape[0]) if n!='X6' else 990-g.shape[0])
    return f
if __name__=='__main__':
    if len(sys.argv)==5 and sys.argv[1]=='part':
        o=Out(sys.argv[2])
        for k in range(int(round(float(sys.argv[3])*FPS)),int(round(float(sys.argv[4])*FPS))): o.put(at(k/FPS))
        o.end()
    else:
        r=[cv2.resize(at(float(x)),(640,360),interpolation=cv2.INTER_AREA) for x in sys.argv[1:]]; r+=[r[0]*0]*(-len(r)%4); cv2.imwrite('/tmp/full3.jpg',np.vstack([np.hstack(r[k:k+4]) for k in range(0,len(r),4)]))
