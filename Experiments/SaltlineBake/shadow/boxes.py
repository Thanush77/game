import sys; sys.path.insert(0,'/tmp/shadow'); from truth import *; import subprocess
j,V,T,O,_=truth(); G=(-9.0,-9.0,60,1080,1080)
dirs=[]
for el in(9,16,25,36): 
    for a in np.arange(0,360,15): dirs.append((-math.cos(math.radians(a))/math.tan(math.radians(el)),-math.sin(math.radians(a))/math.tan(math.radians(el)),1))
dirs=np.array(dirs,np.float32); M=np.stack([(cast(V[T],d[None],*G,'m')>0) for d in dirs]).astype(np.uint8); M.tofile('m2.b'); dirs.tofile('g2.d')
def box(x0,x1,y0,y1,z0,z1):
    c=[(x,y,z) for x in(x0,x1) for y in(y0,y1) for z in(z0,z1)]; q=[(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(0,2,6,4),(1,5,7,3)]; return np.array([[c[f[k]] for k in t] for f in q for t in((0,1,2),(0,2,3))])
def bad(b):
    t=box(*b); t.astype(np.float32).tofile('g2.t'); subprocess.run(['./inside','g2.t',str(len(t)),'g2.d',str(len(dirs))]+[str(x) for x in G]+['m2.b','g2.k'],check=True); return int((np.fromfile('g2.k',np.uint8)==0).sum())
import itertools
def grow(b):       # each side out until it leaves the car
    b=list(b); assert bad(b)==0,(b,bad(b)); st=.04
    while st>.009:
        moved=False
        for k in range(6):
            q=b[:]; q[k]+=st*(-1 if k%2==0 else 1)
            if bad(q)==0: b=q; moved=True
        if not moved: st/=2
    return np.round(b,3)
for nm,b in dict(body=(-1.2,1.2,-.7,.7,.35,.65),tail=(-1.75,-1.2,-.5,.5,.45,.75),wheelL=(-1.35,-1.15,.84,1.0,.2,.5),flank=(-.6,.9,-.9,.9,.3,.6),cabin=(-.6,.3,-.4,.4,.7,.95),low=(-1.5,1.4,-.6,.6,.2,.4)).items():
    try: print(nm,grow(b).tolist())
    except AssertionError as e: print(nm,'no',e)
