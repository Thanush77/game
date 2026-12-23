from car import *
import math
def drive(kmh, held, T, P=None, tau=None, lin=3.2, rel=3.2, th_fn=None, fps=120, wet=0.0):
    """held(t) -> -1/0/1 arrow; returns log"""
    c=Car(P); c.wet=wet; c.u=kmh/3.6; dt=1/fps; arrow=0.0; t=0; log=[]
    while t<T:
        want=held(t)
        if tau is None: arrow+=max(-dt*lin,min(dt*lin,want-arrow))
        else:
            if abs(want)>abs(arrow)+1e-6 and want*arrow>=0: arrow+=(want-arrow)*(1-math.exp(-dt/tau))
            else: arrow+=max(-dt*rel,min(dt*rel,want-arrow))
        if th_fn: th,br=th_fn(t,c)
        else: th=min(1,max(0,(kmh/3.6-c.u)*0.4)); br=0
        for _ in range(4): c.step(dt/4,th,br,arrow)
        t+=dt; log.append((t,c.u*3.6,math.degrees(c.yaw),math.degrees(math.atan2(c.v,max(abs(c.u),1))),c.ay/9.81,math.degrees(c.steer),math.degrees(c.r),c.pos[1]))
    return log
def table(name, **kw):
    print(name)
    print('  km/h | tap 0.25 s: heading, sideways after 1 s | hold: g at 0.5 s, 1 s, 2 s; yaw rate at 1 s; worst slip | lane change (tap L 0.4, tap R 0.4): sideways m, heading left over')
    for kmh in (20,30,50,80,120,160,200):
        tap=drive(kmh, lambda t: 1 if t<0.25 else 0, 2.0, **kw); hold=drive(kmh, lambda t: 1, 3.0, **kw)
        lc=drive(kmh, lambda t: 1 if t<0.4 else (-1 if 0.5<t<0.9 else 0), 3.0, **kw)
        print('  %4d | %5.1f deg %5.2f m | %4.2f %4.2f %4.2f g; %5.1f deg/s; %4.1f deg | %5.2f m %5.1f deg'%(kmh,tap[-1][2],tap[119][7],hold[59][4],hold[119][4],hold[239][4],hold[119][6],max(abs(x[3]) for x in hold),lc[-1][7],lc[-1][2]))
if __name__=='__main__':
    table('NOW (arrow to full lock in 0.31 s)')
    table('A: arrow eases in (tau 0.5 s), lets go at 5/s', tau=0.5, rel=5.0)
    table('B: A + fronts held nearer their best angle (lim 0.11) + lock falls faster with speed', tau=0.5, rel=5.0, P=dict(lim=0.11, steer0=0.5, steerV=11.0, steerPow=1.15))
    table('C: tau 0.4, lim 0.10, steerV 12 pow 1.2', tau=0.4, rel=5.0, P=dict(lim=0.10, steer0=0.5, steerV=12.0, steerPow=1.2))
