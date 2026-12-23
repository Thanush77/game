# A line-for-line copy of DriveCar.step (Experiments/JSNOWCells/Sources/Drive.swift) for trying the car without a phone.
import math
class Car:
    m=1320.0; iz=2100.0; a=1.30; b=1.38; h=0.44; g=9.81; track=1.85
    muDry=1.5; cf=150000.0; cr=177000.0; brakeMax=24000.0; cdA=0.55; clA=1.9; rollF=0.62
    ratios=[3.15,2.25,1.72,1.36,1.12,0.94]; finalDrive=3.65
    def __init__(s, P=None):
        s.pos=[0.0,0.0]; s.yaw=0.0; s.u=0.0; s.v=0.0; s.r=0.0; s.steer=0.0; s.ax=0.0; s.ay=0.0
        s.wet=0.0; s.surface=1.0; s.dragExtra=0.0; s.pull=0.0; s.assist=1.0; s.wheelR=0.345; s.gearNow=1; s.rpm=900.0; s.shiftT=0.0; s.blipT=0.0
        s.P=dict(steer0=0.5, steerV=10.0, steerPow=1.2, lim=0.10, rate0=2.4, rate1=2.6, esc=0.6, escAt=0.05, escOver=0.06, ebd=0.6); 
        if P: s.P.update(P)
    def axleGrip(s,fz,shift,mu0,rest):
        half=fz*0.5; d=min(shift,half*0.95); outer=half+d; inner=half-d; ref=max(rest*0.5,1)
        mo=mu0*max(0.7,min(1.12,1-0.14*(outer/ref-1))); mi=mu0*max(0.7,min(1.12,1-0.14*(inner/ref-1))); return mo*outer+mi*inner
    def tyre(s,x):
        t=max(0,min(1,(abs(x)-1.6)/2.6)); fall=1-0.1*t*t*(3-2*t); return math.tanh(x)*fall
    def step(s,dt,th,br,steerIn):
        P=s.P; L=s.a+s.b; sg=1 if s.u>=0 else -1; au=abs(s.u)
        maxSteer=P['steer0']/(1+(au/P['steerV'])**P['steerPow']); sIn=max(-1,min(1,steerIn)); target=sIn*maxSteer
        flow=math.atan2(s.v+s.a*s.r,max(au,3)); beta=abs(math.atan2(s.v,max(au,3))); w=max(0,min(1,(beta-0.05)/0.09)); w=w*w*(3-2*w)
        if s.u>6:
            into=max(-0.42,min(0.42,flow)); target+=(1-abs(sIn))*w*into*s.assist
            lim=P['lim']+0.10*(1-s.assist); target=max(flow-lim,min(flow+lim,target))
        rate=P['rate0']+P['rate1']*w; s.steer+=max(-rate*dt,min(rate*dt,target-s.steer))
        down=0.5*1.225*s.clA*s.u*s.u; dFz=s.m*s.ax*s.h/L; restF=s.m*s.g*s.b/L; restR=s.m*s.g*s.a/L
        fzf=max(600,restF+down*0.45-dFz); fzr=max(600,restR+down*0.55+dFz)
        side=s.m*abs(s.ay)*s.h/s.track; mu0=s.muDry*(1-0.22*s.wet)*s.surface
        capF=s.axleGrip(fzf,side*s.rollF,mu0,restF); capR=s.axleGrip(fzr,side*(1-s.rollF),mu0,restR)
        latF=min(abs(s.ay)*s.m*s.b/L,0.9*capF); latR=min(abs(s.ay)*s.m*s.a/L,0.9*capR)
        drive=0.0; bF=0.0; bR=0.0; s.blipT=max(0,s.blipT-dt)
        if br>0.1 and s.u<0.8 and th<0.1:
            drive=-4500*br if s.u>-8 else 0; s.engineTorque=0.0
        else:
            wheelRpm=au/s.wheelR*9.5493; s.shiftT=max(0,s.shiftT-dt)
            if s.shiftT==0:
                fd=s.finalDrive; up=wheelRpm*s.ratios[s.gearNow-1]*fd; dn=wheelRpm*s.ratios[s.gearNow-2]*fd if s.gearNow>1 else 0; nx=wheelRpm*s.ratios[s.gearNow]*fd if s.gearNow<6 else 0
                dnAt=6200 if br>0.1 else 4300
                if s.gearNow<6 and up>7700: s.gearNow+=1; s.shiftT=0.09
                elif s.gearNow>1 and dn<dnAt: s.gearNow-=1; s.shiftT=0.07; s.blipT=0.16
                elif s.gearNow<6 and th<0.4 and br<0.1 and up>5200 and nx>3000: s.gearNow+=1; s.shiftT=0.09
                elif s.gearNow>1 and th>0.85 and dn<6800: s.gearNow-=1; s.shiftT=0.07; s.blipT=0.16
            ratio=s.ratios[s.gearNow-1]*s.finalDrive; slipRpm=900+2600*th*max(0,1-au/9); rpmWant=max(slipRpm,wheelRpm*ratio)
            chase=30 if s.blipT>0 else 14; s.rpm+=(rpmWant-s.rpm)*min(1,dt*chase)
            xr=(s.rpm-5900)/5900; torque=0 if s.rpm>8200 else 570*max(0.4,1-0.55*xr*xr); cut=0.1 if s.shiftT>0 else 1
            asked=th*torque*ratio*0.9/s.wheelR*cut
            s.engineTorque=th*torque*cut
            roomSq=max(capR*capR-latR*latR,0.12*capR*capR); grip=0.97*math.sqrt(roomSq); drive=min(asked,grip)
            limFsq=max(capF*capF-latF*latF,0.2*capF*capF); limRsq=max(capR*capR-latR*latR,0.2*capR*capR)
            limF=0.96*math.sqrt(limFsq); limR=0.9*math.sqrt(limRsq); eng=0.0
            if s.u>1:
                closed=max(0,1-th/0.15); inCorner=1-0.8*min(1,abs(s.ay)/8); eng=min((25+0.011*s.rpm)*ratio/s.wheelR*closed*inCorner,limR)
            drive-=eng; dirB=sg*min(1,au/0.4); ebd=1-P['ebd']*min(1,abs(s.ay)/8); askF=br*s.brakeMax*0.62; askR=br*s.brakeMax*0.38*ebd; roomR=max(0,limR*ebd-eng)
            bF=min(askF,limF)*dirB; bR=min(askR,roomR)*dirB
        brakeF=bF+bR; rolling=(190+s.dragExtra)*sg*min(1,au/0.3); dragF=0.5*1.225*s.cdA*s.u*au
        fx=drive-brakeF-dragF-rolling; denom=max(au,2.5)
        af=math.atan2(s.v+s.a*s.r,denom)-s.steer*sg; ar=math.atan2(s.v-s.b*s.r,denom)
        rearX=drive-bR; frontX=-bF
        fyfMax=max(math.sqrt(max(capF*capF-frontX*frontX,0)),0.28*capF); fyrMax=max(math.sqrt(max(capR*capR-rearX*rearX,0)),0.28*capR)
        fyf=-fyfMax*s.tyre(s.cf*af/fyfMax); fyr=-fyrMax*s.tyre(s.cr*ar/fyrMax)
        dw=s.r*s.track/s.wheelR; lockM=(260+0.22*abs(rearX))*math.tanh(dw/1.2); mz=-lockM*s.track*0.5+s.pull
        past=max(0,min(1,(abs(ar)-P['escAt'])/P['escOver'])); fast=max(0,min(1,(au-8)/6)); e=past*fast*s.assist; escF=e*P['esc']*capF
        against=1 if ar>0 else -1; mz+=against*escF*s.track*0.5; fx-=escF*sg
        cs=math.cos(s.steer); ss=math.sin(s.steer)
        du=(fx-fyf*ss)/s.m+s.v*s.r; dv=(fyf*cs+fyr)/s.m-s.u*s.r; dr=(s.a*fyf*cs-s.b*fyr+mz)/s.iz
        s.u+=du*dt; s.v+=dv*dt; s.r+=dr*dt
        if abs(s.u)<4:
            k=1-abs(s.u)/4; s.r=s.r*(1-k)+(s.u*math.tan(s.steer)/L)*k; s.v*=(1-k*min(1,10*dt))
        if abs(s.u)<0.25 and th<0.05 and br<0.05: s.u*=max(0,1-3*dt)
        s.ax+=((fx/s.m)-s.ax)*min(1,dt*8); s.ay+=((dv+s.u*s.r)-s.ay)*min(1,dt*8)
        c=math.cos(s.yaw); sn=math.sin(s.yaw); s.pos[0]+=(c*s.u-sn*s.v)*dt; s.pos[1]+=(sn*s.u+c*s.v)*dt; s.yaw+=s.r*dt
        s.slipF=af; s.slipR=ar
    # ---- the body on its springs (DriveCar.suspension): heave, pitch and roll of the sprung mass on four corners
    ms=1180.0; ixx=420.0; iyy=1650.0; kF=38800.0; kR=43900.0; dF=3300.0; dR=3450.0; arbF=45000.0; kTyre=280000.0; hRoll=0.44; hPitch=0.44
    def suspension(s,dt,road):
        n=max(1,min(40,int(math.ceil(dt/0.01-1e-9)))); h=dt/n
        for _ in range(n): s.suspensionStep(h,road)
    def suspensionStep(s,dt,road):
        if not hasattr(s,'heave'):
            s.heave=0.0; s.heaveV=0.0; s.pitchB=0.0; s.pitchV=0.0; s.rollB=0.0; s.rollV=0.0; s.travel=[0.0]*4; s.squash=[0.0]*4; s.load=[0.0]*4
        hw=s.track*0.5; xs=(s.a,s.a,-s.b,-s.b); ys=(hw,-hw,hw,-hw); ks=(s.kF,s.kF,s.kR,s.kR); ds=(s.dF,s.dF,s.dR,s.dR)
        down=0.5*1.225*s.clA*s.u*s.u; L=s.a+s.b
        fz=-down; my=down*(0.55*s.b-0.45*s.a)+s.ms*s.ax*s.hPitch; mx=s.ms*s.ay*s.hRoll+getattr(s,'engineTorque',0.0)*0.9
        tilt=(road[0]-road[1])/s.track; bar=s.arbF*(s.rollB-tilt); mx-=bar
        rest=(s.m*s.g*s.b/L*0.5, s.m*s.g*s.b/L*0.5, s.m*s.g*s.a/L*0.5, s.m*s.g*s.a/L*0.5)
        for i in range(4):
            c=road[i]-(s.heave+xs[i]*s.pitchB+ys[i]*s.rollB); cv=-(s.heaveV+xs[i]*s.pitchV+ys[i]*s.rollV)
            f=ks[i]*c+ds[i]*cv
            if c>0.045: f+=3*ks[i]*(c-0.045)            # the bump rubber
            elif c<-0.06: f+=3*ks[i]*(c+0.06)           # the damper at its full length
            fz+=f; my+=xs[i]*f; mx+=ys[i]*f
            barF=(-bar/s.track if i==0 else (bar/s.track if i==1 else 0.0))
            s.travel[i]=c; s.load[i]=max(0.0,rest[i]+f+barF); s.squash[i]=max(-0.02,min(0.03,(s.load[i]-rest[i])/s.kTyre))
        s.heaveV+=fz/s.ms*dt; s.pitchV+=my/s.iyy*dt; s.rollV+=mx/s.ixx*dt
        s.heave=max(-0.09,min(0.09,s.heave+s.heaveV*dt)); s.pitchB=max(-0.07,min(0.07,s.pitchB+s.pitchV*dt)); s.rollB=max(-0.09,min(0.09,s.rollB+s.rollV*dt))
def lock_at(c, au): return c.P['steer0'] / (1 + (au / c.P['steerV']) ** c.P['steerPow'])
