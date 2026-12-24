import os,sys; os.environ['VD']='/tmp/shadow/v/'; sys.path.insert(0,'/tmp/shadow'); from cpu import *; from data import place
for n in ['623700','625500','629100']:
    D=place(n); hit=D['P']; g=(np.abs(hit[...,0])<4)&(np.abs(hit[...,1])<1.8)&(np.abs(hit[...,2])<.3); A=np.c_[hit[g][:,:2],np.ones(g.sum())]; sl=np.linalg.lstsq(A,hit[g][:,2],rcond=None)[0]
    res={}
    for nm,lie in(('slope',sl),('slope',sl)):
        v=D['v'][...,::-1]/255.; o,_=lay(v,hit[...,:2],D['yaw'],D['E'],lie=tuple(lie)); road=np.abs(hit[...,2]-hit[...,0]*sl[0]-hit[...,1]*sl[1]-sl[2])<.04; out=(np.where(road[...,None],o,v)*255).clip(0,255).round()[...,::-1]; a=D['a'][...,None]/255.; d=cv2.imread(f'/tmp/shadow/v/d{n}.png',-1)[...,:3]; comp=(out*(1-a)+d*a).astype(np.uint8)
        vis=(cv2.dilate(D['a'],np.ones((3,3)))==0)&road&(np.abs(hit[...,0])<4)&(np.abs(hit[...,1])<2.6); c=D['c'].astype(float); e=comp-c; sh=vis&(c.mean(-1)<.75*D['v'].mean(-1)); print(n,sl.round(4),nm,sh.sum(),'mean %+.2f abs %.2f'%(e[sh].mean(),np.abs(e[sh]).mean()),np.percentile(np.abs(e[sh]),[50,95,99]).round(1)); 
        if nm=='slope': cv2.imwrite(f'/tmp/shadow/p{n}.png',np.vstack([D['c'][180:],comp[180:]]))
