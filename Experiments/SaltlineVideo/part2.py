from film import *
import csv
D=json.load(open('data.json'))      # on, off: rows [s, fps, heat] ; share_on, share_off, fps texts
T0=36.0
CL=[('t1',36,43,1.0,1.06),('t9',43,49,1.0,1.06),('t2',49,56,1.0,1.10),('t5',83,92,1.0,1.08),('t6',92,100,1.16,1.26),('t7',100,106,1.0,1.06),('t8',106,111,1.0,1.10)]
SUB=[(36.4,38.6,'That was an iPhone 17 Pro Max.'),(38.8,40.6,'No cloud. No rented GPU.'),(40.7,42.9,'Everything you saw ran on this phone.'),(43.2,45.4,"It's a beast. But here's the thing..."),(45.6,48.7,'the game barely uses it.'),(49.2,51.5,'Every big game on your phone ends the same way.'),
(56.2,58.8,"Don't believe me? Good. Same phone. Same road."),(59.0,62.0,D['line_off']),(62.2,67.6,'Now, HALLOW. Under a quarter.'),(68.2,70.6,'And not for ten seconds.'),(70.8,77.6,'For twenty minutes.'),(78.2,82.6,D['line_result']),
(83.3,85.6,'This is HALLOW.'),(85.7,87.4,'Not just a game. A whole console...'),(87.5,91.7,'built entirely in software, made for your iPhone.'),(92.2,95.0,"And this coastline? It's only the beginning."),(95.1,97.2,'Massive open worlds. Brutal boss fights.'),(97.3,99.8,'Games your phone was never meant to touch.'),
(100.2,102.8,"And we're not stopping at the newest phones."),(102.9,105.7,'Older iPhones are next.'),(106.2,110.8,'How? We solve the hardest part before you ever press play.')]
def sub(t):
    if not t: return None
    fo=font('InterDisplay-SemiBold',50); im=Image.new('RGBA',(W,H)); ls=[t]
    if ImageDraw.Draw(im).textlength(t,font=fo)>1500: w=t.split(' '); k=len(w)//2+1; ls=[' '.join(w[:k]),' '.join(w[k:])]
    return words(ls,'InterDisplay-SemiBold',50)
SU=[(a,b,sub(x)) for a,b,x in SUB]; BIG=[(51.6,'IT BURNS.'),(52.8,'IT STUTTERS.'),(54.0,'IT GIVES UP.')]; BG=[(a,words([x],'InterDisplay-Black',190,shadow=True)) for a,x in BIG]
LG=words(['HALLOW'],'InterDisplay-Bold',190,track=34,shadow=False); P2=words(['Want to see it in my hands? Where does the game live?'],'InterDisplay-Light',52,shadow=False); P3=words(["That's part 2."],'InterDisplay-SemiBold',64,shadow=False)
CAP=words(['Captured on iPhone 17 Pro Max'],'Inter-Medium',24,(215,220,228))
def text(f,x,y,s,fn,size,fill=(255,255,255),k=1.0,right=False,mid=False):
    fo=font(fn,size); w=int(fo.getlength(s))+8; im=Image.new('RGBA',(w,int(size*1.35)),(0,0,0,0)); ImageDraw.Draw(im).text((2,0),s,font=fo,fill=fill); a=np.array(im); x=int(x-(w if right else w/2 if mid else 0)); return over(f,a,int(y),k,x)
def box(f,x0,y0,x1,y1,c,k): f[y0:y1,x0:x1]=(f[y0:y1,x0:x1]*(1-k)+np.array(c[::-1])*k).astype(np.uint8)
ORANGE=(255,122,69); BLUE=(92,200,255)
def split(t,cl):
    for n in('off','on'):
        if n not in cl: cl[n]=Clip(n)
    k=int(round((t-56)*FPS)); f=np.zeros((H,W,3),np.uint8)
    for n,x0 in(('off',0),('on',960)):
        a=cl[n].at(k); z=max(960/a.shape[1],960/a.shape[0]); a=cv2.resize(a,None,fx=z,fy=z); q=(a.shape[1]-960)//2; a=a[:,q:q+960]; h=a.shape[0]; y=0; y0=max(0,y); f[y0:y0+min(h,H-y0),x0:x0+960]=a[y0-y:y0-y+min(h,H-y0)]
    f=grade(f,.6)
    foc=1 if 59<=t<62 else 2 if t>=62 else 0
    if foc==1: f[:,960:]=(f[:,960:]*(1-.55*ease((t-59)/.4))).astype(np.uint8)
    if foc==2: f[:,:960]=(f[:,:960]*(1-.55*ease((t-62)/.4))).astype(np.uint8); f[:,960:]=(f[:,960:]*(1-.55*(1-ease((t-62)/.4)))).astype(np.uint8)
    f[:930,958:962]=235; f[930:]=(f[930:]*.25).astype(np.uint8)
    for n,x,c,l,s in(('off',48,ORANGE,'Normal way',D['share_off']),('on',1008,BLUE,'HALLOW',D['share_on'])):
        box(f,x,44,x+560,262,(8,10,14),.62); text(f,x+28,60,l,'InterDisplay-SemiBold',38,c); text(f,x+28,108,s,'InterDisplay-Bold',72); text(f,x+28,200,"of the chip's full power",'Inter-Medium',28,(205,212,222))
    return f
def graph(t):
    f=np.full((H,W,3),(18,13,10),np.uint8); u=ease((t-68)/.5); X0,X1,Y0,Y1=230,1690,250,800; g=np.clip((t-69.0)/7.2,0,1); lo,hi=55,130
    X=lambda s:X0+(X1-X0)*s/1200; Y=lambda v:Y1-(Y1-Y0)*(v-lo)/(hi-lo)
    text(f,X0,96,'Frames per second, 20 minutes of driving, same phone','InterDisplay-SemiBold',44,k=u)
    for v in(60,90,120): cv2.line(f,(X0,int(Y(v))),(X1,int(Y(v))),(62,52,46),2); text(f,X0-24,Y(v)-22,str(v),'Inter-Medium',34,(170,178,190),u,right=True)
    for m in(0,5,10,15,20): text(f,X(m*60),Y1+18,'%d min'%m,'Inter-Medium',30,(170,178,190),u,mid=True)
    for n,c,l in(('off',ORANGE,'Normal way'),('on',BLUE,'HALLOW')):
        r=[q for q in D[n] if q[0]<=1200*g]
        if len(r)>1: cv2.polylines(f,[np.array([[int(X(q[0])*8),int(Y(min(hi,max(lo,q[1])))*8)] for q in r],np.int32)],False,c[::-1],6,cv2.LINE_AA,3); x,y=X(r[-1][0]),Y(min(hi,max(lo,r[-1][1]))); cv2.circle(f,(int(x),int(y)),11,c[::-1],-1,cv2.LINE_AA)
        if len(r)>1 and x<X1+1: text(f,min(x+22,X1+20),y-20+(26 if n=='off' else -26 if abs(D['on'][len(r)-1][1]-D['off'][min(len(r),len(D['off']))-1][1])<9 else 0),l,'InterDisplay-SemiBold',32,c,ease((t-69.2)/.4))
    text(f,X1,96,'%02d:%02d'%(int(1200*g)//60,int(1200*g)%60),'InterDisplay-Bold',64,k=u,right=True); return f
def result(t):
    f=np.full((H,W,3),(18,13,10),np.uint8)
    for i,(a,b,c) in enumerate(D['cards']):
        k=ease((t-78.1-i*.35)/.4); x=330+i*630; text(f,x,360,a,'InterDisplay-Bold',D.get('size',120),c and BLUE,k,mid=True); text(f,x,540,b,'Inter-Medium',34,(205,212,222),k,mid=True)
    return f
def at(t,cl={}):
    f=None
    if 56<=t<68: f=split(t,cl)
    elif 68<=t<78: f=graph(t)
    elif 78<=t<83: f=result(t)
    for n,a,b,z0,z1 in CL:
        if a<=t<b:
            if n not in cl: cl.clear(); cl[n]=Clip(n)
            q=(t-a)/(b-a); c=cl[n]; f=frame(c.at(min(int(round((t-a)*FPS)),c.n-1)),z0+(z1-z0)*q,.95 if n=='t6' else .5,.6 if n=='t6' else .5); dk=1.0
            if n=='t2': dk=.62-.30*ease((t-51.4)/2.5)
            if n=='t8': dk=1-.5*ease((t-106)/5)
            f=grade(f,1.0,dk)
    if f is None:
        f=np.zeros((H,W,3),np.uint8); f=over(f,P2,470,ease((t-111.2)/.5)*(1-ease((t-114.6)/.4))); f=over(f,P3,560,ease((t-112.9)/.5)*(1-ease((t-114.6)/.4))); f=over(f,LG,430,ease((t-115.0)/.4)*(1-ease((t-117.4)/.5)))
    for (a,g),n in zip(BG,[52.75,53.95,55.9]):
        if a<=t<n: f=over(f,g,410,min(1,(t-a)/.06))
    for a,b,g in SU:
        if a<=t<b: f=over(f,g,1000-g.shape[0] if not 68<=t<83 else 1000-g.shape[0]+30,ease((t-a)/.15)*(1-ease((t-b+.15)/.15)))
    if t<36.5: f=(f*ease((t-36)/.5)).astype(np.uint8)
    return f
if __name__=='__main__':
    if len(sys.argv)>1:
        r=[cv2.resize(at(float(x)),(640,360),interpolation=cv2.INTER_AREA) for x in sys.argv[1:]]; r+=[r[0]*0]*(-len(r)%3); cv2.imwrite('/tmp/p2.jpg',np.vstack([np.hstack(r[k:k+3]) for k in range(0,len(r),3)]))
    else:
        o=Out('p2.mp4')
        for k in range(36*FPS,118*FPS): o.put(at(k/FPS))
        o.end()
