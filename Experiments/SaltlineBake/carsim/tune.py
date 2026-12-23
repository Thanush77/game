import sys, math, importlib, tests
import car
def trial(name, **kw):
    P = kw.pop('P', {})
    class C(car.Car):
        pass
    for k, v in kw.items(): setattr(C, k, v)
    import types
    m = types.ModuleType('trial'); 
    def mk(): 
        c = C(P); return c
    m.Car = mk; m.lock_at = car.lock_at
    sys.modules['trial'] = m
    r = tests.run('trial', 0.0)
    keys = ['0-100 s','0-200 s','top km/h','100-0 m','hold 60: g','hold 100: g','hold 150: g','hold 150: slip deg','lane change 100: sideways m','lane change 100: heading left over deg','lane change 100: worst slip deg','lift-off in a bend at 150: worst slip deg','brake in a bend at 150: worst slip deg','power in a bend from 40: worst slip deg','self-driving 200: worst off line m']
    print(name); print('   ' + '  '.join('%.2f' % r[k] for k in keys))
if __name__ == '__main__':
    trial('now')
    trial('mu 1.45', muDry=1.45)
    trial('mu 1.45 cf 130k cr 153k', muDry=1.45, cf=130000.0, cr=153000.0)
    trial('mu 1.45 cf 150k cr 177k', muDry=1.45, cf=150000.0, cr=177000.0)
    trial('mu 1.45 cf 150k cr 177k lim .12', muDry=1.45, cf=150000.0, cr=177000.0, P=dict(lim=0.12))
    trial('mu 1.5 cf 150k cr 177k brake 24k', muDry=1.5, cf=150000.0, cr=177000.0, brakeMax=24000.0)
